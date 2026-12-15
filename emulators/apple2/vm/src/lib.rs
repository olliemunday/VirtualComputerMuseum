//! The web frontend for AppleWin-rs: one Apple //e (Enhanced) driven through a C ABI.
//!
//! The page-side loop (apple2.js) calls `a2_init` once, then once per 1/60 s `a2_key_event` for each queued
//! key, `a2_run_frame`, and reads the picture (`a2_fb_ptr`, 560 x 384 RGBA) and the sound
//! (`a2_audio_ptr`, mono 16-bit big-endian at 48 kHz) from wasm memory. No threads, no clock, no files.
//!
//! A Disk II controller sits in slot 6 with two drives. The page copies a whole disk image into `a2_disk_buf`
//! and calls `a2_disk_insert`; `a2_disk_status` gives each drive's motor (its in-use lamp) and disk-in bits.
//! Writes stay in memory until the disk is ejected (nothing is written back).
use apple2_core::{
    bus::MemMode,
    card::SLOT_AUX,
    cards::{col80::Extended80ColCard, disk2::Disk2Card},
    emulator::Emulator,
    model::{Apple2Model, CpuType},
};
use apple2_video::{
    framebuffer::{FB_HEIGHT, FB_WIDTH, Framebuffer},
    ntsc::{CharRom, NtscRenderer},
};
use std::cell::RefCell;
use std::collections::VecDeque;

mod keys;

/// Apple IIe Enhanced, 16 KB (AppleWin-rs's own default ROM).
static ROM: &[u8] =
    include_bytes!("../../../../external-sources/AppleWin-rs/roms/apple2e_enhanced.rom");
static VIDEO_ROM: &[u8] =
    include_bytes!("../../../../external-sources/AppleWin-rs/roms/Apple2e_Enhanced_Video.rom");

/// 1.023 MHz at 60 frames a second.
pub const CYCLES_PER_FRAME: u64 = 17_050;
const CPU_HZ: f64 = 1_023_000.0;
pub const SAMPLE_RATE: u32 = 48_000;
/// Scale of the speaker's +-0.5 square wave (1.0 puts the square wave at half of full scale).
const VOLUME: f32 = 1.0;
const AUDIO_MAX_SAMPLES: usize = SAMPLE_RATE as usize / 5;

unsafe extern "C" {
    /// Writes a message to the page's console.
    fn a2_log(ptr: *const u8, len: usize);
}

fn log(message: &str) {
    unsafe { a2_log(message.as_ptr(), message.len()) };
}

struct App {
    emu: Emulator,
    renderer: NtscRenderer,
    fb: Framebuffer,
    frame_no: u32,
    keys: keys::Keyboard,
    typed: VecDeque<u8>,
    /// Big-endian signed 16-bit samples made by the last frame.
    audio: Vec<u8>,
    last_audio_cycle: u64,
    spkr_cycle_rem: f64,
    speaker_state: bool,
    dc_filter_ctr: u32,
    /// A disk is in drive 1 / drive 2.
    disk_in: [bool; 2],
    /// Where the page puts a disk image before `a2_disk_insert`.
    disk_buf: Vec<u8>,
}

/// The Disk II controller's slot.
const DISK_SLOT: usize = 6;

thread_local! {
    static APP: RefCell<Option<App>> = const { RefCell::new(None) };
}

fn with_app<R>(default: R, f: impl FnOnce(&mut App) -> R) -> R {
    APP.with(|a| a.borrow_mut().as_mut().map_or(default, f))
}

/// Hi-res on a monochrome monitor: each set bit is a lit dot (two of the 560 columns), no artifact colour. A byte
/// with its high bit set is delayed by half a dot (one column), and the dot before it stretches into the gap, as
/// on the real video circuit. Writes rows 2y (the odd rows are blanked afterwards).
fn mono_hires(ram: &[u8; 65536], base: usize, lines: usize, fb: &mut Framebuffer) {
    let px = fb.pixels_mut();
    let mut dots = [false; FB_WIDTH + 1];
    for y in 0..lines {
        let row = (y & 7) * 0x0400 + ((y >> 3) & 7) * 0x0080 + (y >> 6) * 0x0028;
        let mut last = false;
        for bx in 0..40usize {
            let byte = ram[base + row + bx];
            let delay = usize::from(byte & 0x80 != 0);
            let x0 = bx * 14;
            if delay == 1 {
                dots[x0] = last;
            }
            for bit in 0..7usize {
                let on = byte & (1 << bit) != 0;
                let x = x0 + bit * 2 + delay;
                dots[x] = on;
                dots[x + 1] = on;
                last = on;
            }
        }
        let out = &mut px[y * 2 * FB_WIDTH..(y * 2 + 1) * FB_WIDTH];
        for (p, &on) in out.iter_mut().zip(dots.iter()) {
            *p = if on { 0xFFFF_FFFF } else { 0xFF00_0000 };
        }
    }
}

/// The 4 KB video ROM as 128 glyphs of 8 rows, bit 7 the leftmost pixel (the same conversion as the desktop app's).
fn build_font_from_rom(rom: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(128 * 8);
    for idx in 0usize..128 {
        let base = if idx < 64 {
            0x0400 + idx * 8
        } else {
            0x0600 + (idx - 64) * 8
        };
        for row in 0..8 {
            let mut n = rom[base + row] ^ 0xFF;
            let mut d = 0u8;
            for _ in 0..7 {
                d = (d << 1) | (n & 1);
                n >>= 1;
            }
            out.push(d << 1);
        }
    }
    out
}

impl App {
    fn new() -> Self {
        let mut emu = Emulator::new(ROM.to_vec(), Apple2Model::AppleIIeEnh, CpuType::Cpu65C02);
        // 80 columns and 128 KB, and a Disk II controller in slot 6. As on the real machine, power on with no disk
        // and the boot ROM spins drive 1 until one goes in (RESET then drops to Applesoft).
        emu.bus
            .cards
            .insert_aux(Box::new(Extended80ColCard::new(SLOT_AUX)));
        emu.bus.cards.insert(Box::new(Disk2Card::new(DISK_SLOT)));
        emu.reset_with_pattern(true, 0);
        let char_rom = CharRom::new(build_font_from_rom(VIDEO_ROM));
        let mut renderer = NtscRenderer::new(char_rom, false, true);
        // A green-screen monitor (the 3D Apple II's): one phosphor, no colour. The renderer's own frame comes out
        // grey (the page's CRT tints it green); hi-res is redrawn as the bits themselves (mono_hires).
        renderer.mono_tint = Some([255, 255, 255]);
        let last_audio_cycle = emu.cpu.cycles;
        Self {
            emu,
            renderer,
            fb: Framebuffer::new(),
            frame_no: 0,
            keys: keys::Keyboard::default(),
            typed: VecDeque::new(),
            audio: Vec::new(),
            last_audio_cycle,
            spkr_cycle_rem: 0.0,
            speaker_state: false,
            dc_filter_ctr: 0,
            disk_in: [false; 2],
            disk_buf: Vec::new(),
        }
    }

    /// Puts `data` in drive 0 or 1. `ext` picks the sector order ("dsk"/"do", "po", "nib", "woz"; WOZ is also found
    /// by its magic). An image already in the drive comes out first. False: the image was refused (drive empty).
    fn insert_disk(&mut self, drive: usize, data: &[u8], ext: &str) -> bool {
        if drive > 1 {
            return false;
        }
        self.eject_disk(drive);
        let ok = self.emu.bus.load_disk(DISK_SLOT, drive, data, ext);
        self.disk_in[drive] = ok;
        // The controller only starts a drive's disk turning when its motor goes on with a disk in. A disk put into a
        // drive whose motor is already on (the boot ROM waiting at power on) is touched by the motor-on switch again
        // ($C0E9), as the real disk starts turning under the spinning hub.
        if ok && self.emu.bus.disk_motor_on() {
            let cycles = self.emu.cpu.cycles;
            self.emu.bus.read(0xC089 + (DISK_SLOT as u16) * 0x10, cycles);
        }
        ok
    }

    fn eject_disk(&mut self, drive: usize) {
        if drive > 1 {
            return;
        }
        self.emu.bus.eject_disk(DISK_SLOT, drive);
        self.disk_in[drive] = false;
    }

    /// Bit 2i: drive i's motor is on (its IN USE lamp); bit 2i+1: a disk is in it.
    fn disk_status(&self) -> u32 {
        (0..2).fold(0, |w, d| {
            let motor = self.emu.bus.disk_drive_activity(DISK_SLOT, d).motor_on;
            w | (u32::from(motor) << (d * 2)) | (u32::from(self.disk_in[d]) << (d * 2 + 1))
        })
    }

    fn reset(&mut self) {
        self.emu.reset_with_pattern(false, 0);
        self.typed.clear();
        self.last_audio_cycle = self.emu.cpu.cycles;
        self.speaker_state = false;
        self.dc_filter_ctr = 0;
        self.spkr_cycle_rem = 0.0;
    }

    fn run_frame(&mut self, cycles: u64) {
        // One typed character at a time, once the program has read the last one.
        if self.emu.bus.keyboard_data & 0x80 == 0
            && let Some(k) = self.typed.pop_front()
        {
            self.emu.bus.key_press(k);
        }
        self.emu.bus.gamepad.buttons = self.keys.buttons();
        self.emu.execute(cycles);
        self.frame_no = self.frame_no.wrapping_add(1);
        self.render();
        self.synth_audio();
    }

    fn render(&mut self) {
        let bus = &self.emu.bus;
        self.renderer.render(
            &bus.main_ram,
            &bus.aux_ram,
            bus.mode,
            self.frame_no,
            &mut self.fb,
        );
        let mode = bus.mode;
        let graphics = mode.contains(MemMode::MF_GRAPHICS);
        let hires = mode.contains(MemMode::MF_HIRES);
        let double = mode.contains(MemMode::MF_DHIRES) && mode.contains(MemMode::MF_VID80);
        if graphics && hires && !double {
            // The renderer's page choice: PAGE2 picks page 2 only while 80STORE is off.
            let page2 = mode.contains(MemMode::MF_PAGE2) && !mode.contains(MemMode::MF_80STORE);
            let base = if page2 { 0x4000 } else { 0x2000 };
            let lines = if mode.contains(MemMode::MF_MIXED) {
                160
            } else {
                192
            };
            mono_hires(&bus.main_ram, base, lines, &mut self.fb);
        }
        // The tube's 192 lines: every second framebuffer row (the doubled line) left dark, so the page's
        // CRT draws a beam per Apple line with the gaps between them.
        let px = self.fb.pixels_mut();
        for y in (1..FB_HEIGHT).step_by(2) {
            px[y * FB_WIDTH..(y + 1) * FB_WIDTH].fill(0xFF00_0000);
        }
    }

    /// Speaker toggles to samples: the desktop app's duty-cycle averaging and DC filter (gui/audio.rs).
    fn synth_audio(&mut self) {
        self.audio.clear();
        let toggles = std::mem::take(&mut self.emu.bus.speaker_toggles);
        let end_cycle = self.emu.cpu.cycles;
        let start_cycle = self.last_audio_cycle;
        self.last_audio_cycle = end_cycle;
        let clks_per_sample = CPU_HZ / SAMPLE_RATE as f64;
        let delta = end_cycle.saturating_sub(start_cycle) as f64 + self.spkr_cycle_rem;
        let n = ((delta / clks_per_sample) as usize).min(AUDIO_MAX_SAMPLES);
        self.spkr_cycle_rem = delta - (delta / clks_per_sample).floor() * clks_per_sample;
        if n == 0 {
            if toggles.len() % 2 == 1 {
                self.speaker_state = !self.speaker_state;
            }
            if !toggles.is_empty() {
                self.dc_filter_ctr = 32_768 + 10_000;
            }
            self.emu.bus.speaker_toggles = toggles;
            self.emu.bus.speaker_toggles.clear();
            return;
        }
        let cycles_per_sample = delta / n as f64;
        let mut t = 0usize;
        self.audio.reserve(n * 2);
        for i in 0..n {
            let sample_start = start_cycle as f64 + i as f64 * cycles_per_sample;
            let sample_end = sample_start + cycles_per_sample;
            let mut acc = 0.0f64;
            let mut seg_start = sample_start;
            while t < toggles.len() && (toggles[t] as f64) < sample_end {
                let tc = (toggles[t] as f64).max(sample_start);
                let level = if self.speaker_state { 0.5 } else { -0.5 };
                acc += (tc - seg_start) / cycles_per_sample * level;
                self.speaker_state = !self.speaker_state;
                self.dc_filter_ctr = 32_768 + 10_000;
                seg_start = tc;
                t += 1;
            }
            let level = if self.speaker_state { 0.5 } else { -0.5 };
            acc += (sample_end - seg_start) / cycles_per_sample * level;
            let raw = acc as f32;
            let out = if self.dc_filter_ctr == 0 {
                0.0
            } else if self.dc_filter_ctr >= 32_768 {
                self.dc_filter_ctr -= 1;
                raw
            } else {
                let gain = self.dc_filter_ctr as f32 / 32_768.0;
                self.dc_filter_ctr -= 1;
                raw * gain
            };
            let s = (out * VOLUME * i16::MAX as f32) as i16;
            self.audio.extend_from_slice(&s.to_be_bytes());
        }
        while t < toggles.len() {
            self.speaker_state = !self.speaker_state;
            self.dc_filter_ctr = 32_768 + 10_000;
            t += 1;
        }
        // Hand the Vec back (cleared) so the bus keeps its capacity.
        self.emu.bus.speaker_toggles = toggles;
        self.emu.bus.speaker_toggles.clear();
    }
}

// ---- C ABI ---------------------------------------------------------------------------------------

/// Creates the machine (and installs the panic hook that reports to the console). Returns 1.
#[unsafe(no_mangle)]
pub extern "C" fn a2_init() -> i32 {
    std::panic::set_hook(Box::new(|info| log(&format!("panic: {info}"))));
    APP.with(|a| *a.borrow_mut() = Some(App::new()));
    1
}

/// Runs one frame's worth of cycles (`cycles`; 0 = 17,050), draws the picture, makes the sound.
#[unsafe(no_mangle)]
pub extern "C" fn a2_run_frame(cycles: u32) {
    let cycles = if cycles == 0 {
        CYCLES_PER_FRAME
    } else {
        cycles as u64
    };
    with_app((), |app| app.run_frame(cycles));
}

/// A PC key (scan code set 1, extended keys as 0x100 | code: the page's PC_KEY_CODES) went down or up.
#[unsafe(no_mangle)]
pub extern "C" fn a2_key_event(code: u32, down: u32) {
    with_app((), |app| {
        if let Some(ascii) = app.keys.event(code, down != 0) {
            app.typed.push_back(ascii);
        }
    });
}

/// Reset button (Ctrl+Reset on a real //e): a warm reset.
#[unsafe(no_mangle)]
pub extern "C" fn a2_reset() {
    with_app((), |app| app.reset());
}

/// The 560 x 384 RGBA picture.
#[unsafe(no_mangle)]
pub extern "C" fn a2_fb_ptr() -> *const u8 {
    with_app(std::ptr::null(), |app| app.fb.pixels_as_bytes().as_ptr())
}

#[unsafe(no_mangle)]
pub extern "C" fn a2_fb_len() -> usize {
    FB_WIDTH * FB_HEIGHT * 4
}

/// The last frame's sound: mono signed 16-bit big-endian at 48 kHz.
#[unsafe(no_mangle)]
pub extern "C" fn a2_audio_ptr() -> *const u8 {
    with_app(std::ptr::null(), |app| app.audio.as_ptr())
}

#[unsafe(no_mangle)]
pub extern "C" fn a2_audio_len() -> usize {
    with_app(0, |app| app.audio.len())
}

/// A buffer of `len` bytes for the next disk image (valid until the next call). The page writes the image here.
#[unsafe(no_mangle)]
pub extern "C" fn a2_disk_buf(len: usize) -> *mut u8 {
    with_app(std::ptr::null_mut(), |app| {
        app.disk_buf.clear();
        app.disk_buf.resize(len, 0);
        app.disk_buf.as_mut_ptr()
    })
}

/// Puts the image in the disk buffer into drive 0 or 1. `fmt`: 0 DOS order (.dsk/.do), 1 ProDOS order (.po),
/// 2 nibbles (.nib), 3 WOZ. Returns 1 if the drive took it, 0 if not (the drive is empty then).
#[unsafe(no_mangle)]
pub extern "C" fn a2_disk_insert(drive: u32, fmt: u32) -> i32 {
    let ext = match fmt {
        1 => "po",
        2 => "nib",
        3 => "woz",
        _ => "dsk",
    };
    with_app(0, |app| {
        let data = std::mem::take(&mut app.disk_buf);
        let ok = app.insert_disk(drive as usize, &data, ext);
        i32::from(ok)
    })
}

/// Takes the disk out of drive 0 or 1.
#[unsafe(no_mangle)]
pub extern "C" fn a2_disk_eject(drive: u32) {
    with_app((), |app| app.eject_disk(drive as usize));
}

/// The drives' state: bit 2i drive i's motor (IN USE lamp), bit 2i+1 a disk is in it.
#[unsafe(no_mangle)]
pub extern "C" fn a2_disk_status() -> u32 {
    with_app(0, |app| app.disk_status())
}

/// CPU cycles run so far (for the speed readout).
#[unsafe(no_mangle)]
pub extern "C" fn a2_cycles() -> f64 {
    with_app(0.0, |app| app.emu.cpu.cycles as f64)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn text_row(app: &App, row: usize) -> String {
        let base = 0x400 + (row & 7) * 0x80 + (row >> 3) * 0x28;
        (0..40)
            .map(|c| (app.emu.bus.main_ram[base + c] & 0x7f) as char)
            .collect()
    }
    fn screen(app: &App) -> String {
        (0..24).map(|r| text_row(app, r)).collect::<Vec<_>>().join("\n")
    }

    /// With no disk, the banner shows and drive 1 spins (the boot ROM waits for a disk); RESET drops to Applesoft.
    #[test]
    fn no_disk_spins_then_reset_to_applesoft() {
        let mut app = App::new();
        let mut audio = 0;
        for _ in 0..120 {
            app.run_frame(CYCLES_PER_FRAME);
            audio += app.audio.iter().filter(|&&b| b != 0).count();
        }
        assert!(!app.emu.cpu.jammed);
        assert!(text_row(&app, 0).contains("Apple //e"), "{}", screen(&app));
        assert_eq!(app.disk_status() & 3, 1, "drive 1 motor on, no disk");
        assert!(audio > 0, "no beep");
        app.reset();
        for _ in 0..60 {
            app.run_frame(CYCLES_PER_FRAME);
        }
        assert!(screen(&app).contains(']'), "no prompt:\n{}", screen(&app));
    }

    /// Powered on with no disk, the boot ROM waits; a disk put in then boots (ProDOS, which is quick at 1x).
    #[test]
    fn disk_in_while_waiting_boots() {
        let po = include_bytes!("../../../../external-sources/AppleWin-rs/bin/ProDOS_2_4_3.po");
        let mut app = App::new();
        for _ in 0..60 {
            app.run_frame(CYCLES_PER_FRAME);
        }
        assert!(app.insert_disk(0, po, "po"));
        for _ in 0..900 {
            app.run_frame(CYCLES_PER_FRAME);
        }
        assert!(screen(&app).contains("PRODOS"), "{}", screen(&app));
    }

    /// The DOS 3.3 System Master (AppleWin's copy) boots from drive 1 (at 1x it takes over a minute of emulated time,
    /// so the page runs flat out while a drive spins).
    #[test]
    fn boots_dos33() {
        let dsk = include_bytes!(
            "../../../../external-sources/AppleWin-rs/bin/DOS 3.3 System Master - 680-0210-A.dsk"
        );
        let mut app = App::new();
        assert!(app.insert_disk(0, dsk, "dsk"));
        assert_eq!(app.disk_status() & 2, 2);
        let mut motor = false;
        for _ in 0..9000 {
            app.run_frame(CYCLES_PER_FRAME);
            motor |= app.disk_status() & 1 != 0;
        }
        assert!(motor, "drive 1 never spun");
        // DOS is in: the $3D0 warm-start vector is JMP $9DBF (48K DOS 3.3), and the drive has stopped.
        let ram = &app.emu.bus.main_ram;
        assert_eq!((ram[0x3D0], ram[0x3D1], ram[0x3D2]), (0x4C, 0xBF, 0x9D), "{}", screen(&app));
        assert_eq!(app.disk_status() & 1, 0, "drive still spinning");
        app.eject_disk(0);
        assert_eq!(app.disk_status() & 2, 0);
    }

    /// Drive 2: DOS booted from drive 1, the disk moved to drive 2, `CATALOG,D2` spins drive 2 (status bits 2-3) and lists it.
    #[test]
    fn catalog_drive2() {
        let dsk = include_bytes!(
            "../../../../external-sources/AppleWin-rs/bin/DOS 3.3 System Master - 680-0210-A.dsk"
        );
        let mut app = App::new();
        assert!(app.insert_disk(0, dsk, "dsk"));
        for _ in 0..9000 {
            app.run_frame(CYCLES_PER_FRAME);
        }
        app.eject_disk(0);
        assert!(app.insert_disk(1, dsk, "dsk"));
        assert_eq!(app.disk_status() & 0b1010, 0b1000, "disk in drive 2 only");
        app.typed.extend(b"CATALOG,D2\r".iter().copied());
        let mut motor2 = false;
        for _ in 0..3000 {
            app.run_frame(CYCLES_PER_FRAME);
            motor2 |= app.disk_status() & 4 != 0;
            assert_eq!(app.disk_status() & 1, 0, "drive 1 spun");
        }
        assert!(motor2, "drive 2 never spun");
        let sc = screen(&app);
        assert!(sc.contains("DISK VOLUME") && sc.contains("HELLO"), "{sc}");
    }
}
