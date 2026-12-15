//! IRIS (SGI Indigo2) behind a C ABI for the Computeum emulator worker (src/sgi.js). See README.md.
//!
//! Threads: IRIS runs one host thread per device (CPU, SCSI, REX3, display refresh, timers...),
//! so the module is built for wasm32-wasip1-threads and sgi.js turns each `thread-spawn` into a
//! Worker on the shared memory. The page-side calls here are all short and never block on the
//! emulation; the display thread composes frames (`set_capture`) and `sgi_poll_frame` copies the
//! last one out.

use std::sync::atomic::{AtomicI32, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};

use iris::bench_runner::{self, BenchOptions, Progress};
use iris::config::MachineConfig;
use iris::dev::ps2::Ps2Controller;
use iris::gfx_display::GfxDisplay;
use iris::workstation::Workstation;
use winit_wasm_shim::keyboard::KeyCode;

mod keys;

struct Running {
    machine: Box<dyn Workstation>,
    display: Option<Arc<dyn GfxDisplay>>,
    ps2: Arc<Ps2Controller>,
}

static MACHINE: Mutex<Option<Running>> = Mutex::new(None);
static LAST_ERROR: Mutex<String> = Mutex::new(String::new());
static FRAME: Mutex<Frame> = Mutex::new(Frame { px: Vec::new(), w: 0, h: 0, seq: u64::MAX });
static BUTTONS: AtomicU64 = AtomicU64::new(0);

struct Frame {
    px: Vec<u32>,
    w: usize,
    h: usize,
    seq: u64,
}

fn fail(msg: impl Into<String>) -> i32 {
    let msg = msg.into();
    eprintln!("sgi: {msg}");
    *LAST_ERROR.lock().unwrap() = msg;
    -1
}

/// Allocate `len` bytes for the page to fill (the PROM, the config text). Freed with `sgi_free`.
#[no_mangle]
pub extern "C" fn sgi_alloc(len: usize) -> *mut u8 {
    let mut v = Vec::<u8>::with_capacity(len.max(1));
    let p = v.as_mut_ptr();
    std::mem::forget(v);
    p
}

#[no_mangle]
pub unsafe extern "C" fn sgi_free(ptr: *mut u8, len: usize) {
    drop(Vec::from_raw_parts(ptr, 0, len.max(1)));
}

/// The text of the last failure (pointer, length via `sgi_error_len`).
#[no_mangle]
pub extern "C" fn sgi_error_ptr() -> *const u8 {
    LAST_ERROR.lock().unwrap().as_ptr()
}

#[no_mangle]
pub extern "C" fn sgi_error_len() -> usize {
    LAST_ERROR.lock().unwrap().len()
}

/// Hand in the PROM image (the user's own file: the raw flash, an installer image or a
/// version-six container). Call before `sgi_init`.
#[no_mangle]
pub unsafe extern "C" fn sgi_set_prom(ptr: *const u8, len: usize) {
    iris::wasm_host::set_prom(std::slice::from_raw_parts(ptr, len).to_vec());
}

/// 0 while building (or before `sgi_init`), 1 once the machine is running, -1 if it failed.
static INIT: AtomicI32 = AtomicI32::new(0);

/// Start building the machine from an iris TOML config (UTF-8 at `cfg`) and return at once.
/// Building opens files (NVRAM) through WASI calls that the page's main worker answers, so that
/// worker must not wait here: poll `sgi_init_state` while serving them. A failure's reason is
/// in `sgi_error_*`. Disks are `host:N` paths served through the `iris_host` imports.
#[no_mangle]
pub unsafe extern "C" fn sgi_init(cfg: *const u8, len: usize) -> i32 {
    let text = match std::str::from_utf8(std::slice::from_raw_parts(cfg, len)) {
        Ok(t) => t.to_string(),
        Err(e) => return fail(format!("config is not UTF-8: {e}")),
    };
    let config = match MachineConfig::from_toml_str(&text) {
        Ok(c) => c,
        Err(e) => return fail(format!("config: {e}")),
    };
    iris::display::set_host_vsync(false);
    INIT.store(0, Ordering::SeqCst);
    // Machine::new puts a large part of the machine on the stack; 64 MB is what main.rs uses.
    let spawned = std::thread::Builder::new().name("sgi-build".into()).stack_size(64 * 1024 * 1024).spawn(move || {
        let mut machine = match iris::workstation::build(config) {
            Ok(m) => m,
            Err(e) => {
                fail(e);
                INIT.store(-1, Ordering::SeqCst);
                return;
            }
        };
        machine.register_system_controller();
        machine.start();
        let display = machine.get_display();
        if let Some(d) = &display {
            // No renderer is installed: keep the display's last composed frame readable.
            d.set_capture(true);
        }
        let ps2 = machine.get_ps2();
        *MACHINE.lock().unwrap() = Some(Running { machine, display, ps2 });
        INIT.store(1, Ordering::SeqCst);
    });
    match spawned {
        Ok(_) => 0,
        Err(e) => fail(format!("thread: {e}")),
    }
}

#[no_mangle]
pub extern "C" fn sgi_init_state() -> i32 {
    INIT.load(Ordering::SeqCst)
}

/// Copy the last composed frame out if it is new. Returns 1 when `sgi_frame_*` describe a new
/// frame, 0 when nothing changed since the last call (or there is no video mode yet).
#[no_mangle]
pub extern "C" fn sgi_poll_frame() -> i32 {
    let guard = MACHINE.lock().unwrap();
    let Some(run) = guard.as_ref() else { return 0 };
    let Some(display) = run.display.as_ref() else { return 0 };
    if !display.frame_available() {
        return 0;
    }
    let screen = display.screen().lock();
    let (w, h) = (screen.width, screen.height);
    let mut frame = FRAME.lock().unwrap();
    if w == 0 || h == 0 || (screen.frame_seq == frame.seq && w == frame.w && h == frame.h) {
        return 0;
    }
    if frame.px.len() != w * h {
        frame.px.resize(w * h, 0);
    }
    for y in 0..h {
        let row = y * iris::disp::FB_STRIDE;
        frame.px[y * w..(y + 1) * w].copy_from_slice(&screen.rgba[row..row + w]);
    }
    frame.w = w;
    frame.h = h;
    frame.seq = screen.frame_seq;
    1
}

/// The frame `sgi_poll_frame` last copied: RGBA bytes, `w * h * 4` of them, tightly packed.
#[no_mangle]
pub extern "C" fn sgi_frame_ptr() -> *const u8 {
    FRAME.lock().unwrap().px.as_ptr() as *const u8
}

#[no_mangle]
pub extern "C" fn sgi_frame_w() -> u32 {
    FRAME.lock().unwrap().w as u32
}

#[no_mangle]
pub extern "C" fn sgi_frame_h() -> u32 {
    FRAME.lock().unwrap().h as u32
}

/// A key event as an XT (set 1) scan code, E0-prefixed ones as 0x100 | code, as the page's
/// PC_KEY_CODES gives them. Returns 0 if the code is unknown.
#[no_mangle]
pub extern "C" fn sgi_key(xt: u32, down: i32) -> i32 {
    let guard = MACHINE.lock().unwrap();
    let (Some(run), Some(code)) = (guard.as_ref(), keys::from_xt(xt)) else { return 0 };
    run.ps2.push_kb(code, down != 0);
    1
}

/// Mouse: relative move, then button bits (1 left, 2 right, 4 middle), and wheel clicks.
#[no_mangle]
pub extern "C" fn sgi_mouse(dx: i32, dy: i32, buttons: i32, wheel: i32) {
    let guard = MACHINE.lock().unwrap();
    let Some(run) = guard.as_ref() else { return };
    BUTTONS.store(buttons as u64, Ordering::Relaxed);
    // PS/2 packets carry 9-bit deltas.
    let (mut dx, mut dy) = (dx, dy);
    loop {
        let (sx, sy) = (dx.clamp(-200, 200), dy.clamp(-200, 200));
        run.ps2.push_mouse_input(buttons as u8, sx, sy, if dx == sx && dy == sy { wheel } else { 0 });
        (dx, dy) = (dx - sx, dy - sy);
        if dx == 0 && dy == 0 {
            break;
        }
    }
}

/// The front-panel reset.
#[no_mangle]
pub extern "C" fn sgi_reset() {
    if let Some(run) = MACHINE.lock().unwrap().as_mut() {
        run.machine.reset();
    }
}

/// Guest CPU cycles retired so far (the page differences it for a MIPS figure).
#[no_mangle]
pub extern "C" fn sgi_cycles() -> u64 {
    MACHINE.lock().unwrap().as_ref().and_then(|r| r.display.as_ref()).map_or(0, |d| d.cycles().retired())
}

/// Run the embedded bare-metal benchmark suite (no PROM, no disk) on the interpreter.
/// Guest console lines go to stdout. Returns 0 on success.
#[no_mangle]
pub extern "C" fn sgi_bench(quick: i32) -> i32 {
    // The bare-metal suite is loaded as an ELF and never runs the PROM, but the machine
    // still wants one: a blank image does.
    iris::wasm_host::set_prom(vec![0u8; 512 * 1024]);
    let opts = BenchOptions { quick: quick != 0, ..BenchOptions::default() };
    match bench_runner::run(&opts, |p| {
        if let Progress::Line(l) = p {
            println!("{l}");
        }
    }) {
        Ok(run) => {
            println!("BENCH-DONE mips={:.1} accuracy={:.3} wall_s={:.1}", run.mips(), run.accuracy(), run.wall_s);
            0
        }
        Err(e) => {
            println!("BENCH-ERROR {e}");
            1
        }
    }
}

#[allow(dead_code)]
fn _keycode_is_the_shim_one(_: KeyCode) {}
