//! The web frontend for AppleWin-rs: one Apple //e (Enhanced) driven through a C ABI.
//!
//! The page-side loop (apple2.js) calls `a2_init` once, then once per 1/60 s `a2_key_event` for each queued
//! key, `a2_run_frame`, and reads the picture (`a2_fb_ptr`, 560 x 384 RGBA) and the sound
//! (`a2_audio_ptr`, mono 16-bit big-endian at 48 kHz) from wasm memory. No threads, no clock, no files.
use apple2_core::{
    card::SLOT_AUX,
    cards::col80::Extended80ColCard,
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
}

thread_local! {
    static APP: RefCell<Option<App>> = const { RefCell::new(None) };
}

fn with_app<R>(default: R, f: impl FnOnce(&mut App) -> R) -> R {
    APP.with(|a| a.borrow_mut().as_mut().map_or(default, f))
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
        // 80 columns and 128 KB. No Disk II yet: with nothing to boot the monitor starts Applesoft.
        emu.bus
            .cards
            .insert_aux(Box::new(Extended80ColCard::new(SLOT_AUX)));
        emu.reset_with_pattern(true, 0);
        let char_rom = CharRom::new(build_font_from_rom(VIDEO_ROM));
        let mut renderer = NtscRenderer::new(char_rom, false, true);
        renderer.color_vertical_blend = true;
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
        }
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

/// CPU cycles run so far (for the speed readout).
#[unsafe(no_mangle)]
pub extern "C" fn a2_cycles() -> f64 {
    with_app(0.0, |app| app.emu.cpu.cycles as f64)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The monitor boots, prints its banner and the Applesoft prompt, and the speaker beeps.
    #[test]
    fn boots_to_applesoft() {
        let mut app = App::new();
        let mut audio = 0;
        for _ in 0..300 {
            app.run_frame(CYCLES_PER_FRAME);
            audio += app.audio.iter().filter(|&&b| b != 0).count();
        }
        assert!(!app.emu.cpu.jammed);
        // Text page 1, first line: "Apple //e" (normal text has bit 7 set).
        let row0: String = (0..40)
            .map(|c| (app.emu.bus.main_ram[0x400 + c] & 0x7f) as char)
            .collect();
        assert!(row0.contains("Apple //e"), "{row0:?}");
        // The ] prompt starts row 1 or 2 ($480, $500).
        assert!(
            (1..3).any(|r| app.emu.bus.main_ram[0x400 + r * 0x80] & 0x7f == b']'),
            "no prompt"
        );
        assert!(audio > 0, "no beep");
    }
}
