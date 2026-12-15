//! Intellec 8/80 emulator: 8080 CPU, 12K RAM (0000-2FFF), 4K monitor ROM (3000-3FFF),
//! TTY console on ports 0/1 (data inverted, status active-low). Built for wasm32 with a
//! plain C ABI (no wasm-bindgen): see the `i8_*` exports at the bottom.

pub mod cpu;
pub mod floppy;
use cpu::{Bus, Cpu};
use floppy::Floppy;
use std::collections::VecDeque;

/// Monitor ROM image in socket order (chip N lives at 3000h + N*100h).
pub static MONITOR_ROM: &[u8] = include_bytes!("../rom/intellec8-monitor.bin");

/// Boot loader for the 1975 CP/M configuration (ROM at 0000h, see cpm/mkboot.py).
pub static CPM_BOOT_ROM: &[u8] = include_bytes!("../rom/cpm-boot.bin");
pub const ROM_BASE: usize = 0x3000;
pub const ROM_END: usize = 0x4000;
pub const MONITOR_ENTRY: u16 = 0x3800;
pub const CLOCK_HZ: u64 = 2_000_000;

pub struct Machine {
    pub cpu: Cpu,
    pub mem: Box<[u8; 65536]>,
    pub rx: VecDeque<u8>, // keyboard -> CPU
    pub tx: Vec<u8>,      // CPU -> screen
    pub panel: u8,        // front panel lights (OUT FFh)
    pub io_trace: bool,
    /// CP/M configuration: 64K RAM, boot ROM at 0000h, floppy controller on ports 125-127.
    pub cpm: bool,
    pub fd: Floppy,
    /// Opt-in TX pacing: each OUT to the TTY marks the transmitter busy (status bit 2 = 1) until the
    /// host says the character has printed (`tx_done`). Off: always ready (tests, the plain web page).
    pub pace: bool,
    pub tx_busy: bool,
}

struct View<'a> {
    mem: &'a mut [u8; 65536],
    rx: &'a mut VecDeque<u8>,
    tx: &'a mut Vec<u8>,
    panel: &'a mut u8,
    cpm: bool,
    fd: &'a mut Floppy,
    pace: bool,
    tx_busy: &'a mut bool,
}

impl Bus for View<'_> {
    fn read(&mut self, a: u16) -> u8 {
        let a = a as usize;
        if self.cpm || a < ROM_END { self.mem[a] } else { 0xff }
    }
    fn write(&mut self, a: u16, v: u8) {
        let a = a as usize;
        if self.cpm {
            if a >= CPM_BOOT_ROM.len() {
                self.mem[a] = v
            }
        } else if a < ROM_BASE {
            self.mem[a] = v
        }
    }
    fn inp(&mut self, port: u8) -> u8 {
        if self.cpm && port >= floppy::PORT_DMAL {
            return self.fd.inp(port);
        }
        match port {
            // TTY (0/1) and the alternate console (4/5) share one channel here
            0 | 4 => match self.rx.pop_front() {
                Some(c) => !c,
                None => 0xff,
            },
            // status, active low: bit0 = 0 char waiting, bit2 = 0 transmitter ready
            1 | 5 => {
                let busy = if *self.tx_busy { 0x04 } else { 0 };
                (if self.rx.is_empty() { 0xfb } else { 0xfa }) | busy
            }
            _ => 0xff,
        }
    }
    fn out(&mut self, port: u8, v: u8) {
        if self.cpm && port >= floppy::PORT_DMAL && port <= floppy::PORT_DISK {
            return self.fd.out(port, v, self.mem);
        }
        match port {
            0 | 4 => {
                self.tx.push(!v & 0x7f);
                if self.pace { *self.tx_busy = true }
            }
            0xff => *self.panel = v,
            _ => {}
        }
    }
}

impl Machine {
    pub fn new() -> Self {
        let mut m = Machine {
            cpu: Cpu::new(),
            mem: vec![0u8; 65536].into_boxed_slice().try_into().unwrap(),
            rx: VecDeque::new(),
            tx: Vec::new(),
            panel: 0,
            io_trace: false,
            cpm: false,
            fd: Floppy::new(),
            pace: false,
            tx_busy: false,
        };
        m.reset();
        m
    }

    /// CP/M configuration: boot ROM, full RAM, floppy. `disk0` is the system disk image.
    pub fn new_cpm(disk0: &[u8]) -> Self {
        let mut m = Machine::new();
        m.cpm = true;
        m.fd.load(0, disk0);
        m.reset();
        m
    }
    pub fn reset(&mut self) {
        self.mem.fill(0);
        if self.cpm {
            self.mem[..CPM_BOOT_ROM.len()].copy_from_slice(CPM_BOOT_ROM);
            self.fd.reset();
            self.cpu.reset();
            self.cpu.pc = 0;
            self.rx.clear();
            self.tx.clear();
            self.tx_busy = false;
            return;
        }
        let n = MONITOR_ROM.len().min(ROM_END - ROM_BASE);
        self.mem[ROM_BASE..ROM_BASE + n].copy_from_slice(&MONITOR_ROM[..n]);
        self.cpu.reset();
        self.cpu.pc = MONITOR_ENTRY;
        self.rx.clear();
        self.tx.clear();
        self.tx_busy = false;
    }

    /// Run until `tstates` T-states elapsed (or CPU halted). Returns T-states used.
    pub fn run(&mut self, tstates: u64) -> u64 {
        let mut used = 0;
        let mut v = View { mem: &mut self.mem, rx: &mut self.rx, tx: &mut self.tx, panel: &mut self.panel, cpm: self.cpm, fd: &mut self.fd, pace: self.pace, tx_busy: &mut self.tx_busy };
        while used < tstates && !self.cpu.halted {
            used += self.cpu.step(&mut v);
        }
        used
    }

    pub fn send_key(&mut self, c: u8) {
        self.rx.push_back(c.to_ascii_uppercase() & 0x7f);
    }

    pub fn take_output(&mut self) -> Vec<u8> {
        std::mem::take(&mut self.tx)
    }
}

// ---------------------------------------------------------------- C ABI (wasm)

#[allow(static_mut_refs)]
mod abi {
    use super::*;
    static mut M: Option<Machine> = None;

    fn m() -> &'static mut Machine {
        unsafe { M.get_or_insert_with(Machine::new) }
    }

    #[no_mangle] pub extern "C" fn i8_reset() { m().reset() }
    /// Run for `tstates` T-states (2 MHz clock => 2000 per ms). Returns T-states used.
    #[no_mangle] pub extern "C" fn i8_run(tstates: u32) -> u32 { m().run(tstates as u64) as u32 }
    #[no_mangle] pub extern "C" fn i8_key(c: u32) { m().send_key(c as u8) }
    /// Pending output bytes (7-bit ASCII). Read, then call i8_tx_clear.
    #[no_mangle] pub extern "C" fn i8_tx_ptr() -> *const u8 { m().tx.as_ptr() }
    #[no_mangle] pub extern "C" fn i8_tx_len() -> u32 { m().tx.len() as u32 }
    #[no_mangle] pub extern "C" fn i8_tx_clear() { m().tx.clear() }
    #[no_mangle] pub extern "C" fn i8_mem_ptr() -> *mut u8 { m().mem.as_mut_ptr() }
    #[no_mangle] pub extern "C" fn i8_pc() -> u32 { m().cpu.pc as u32 }
    #[no_mangle] pub extern "C" fn i8_set_pc(pc: u32) { let c = &mut m().cpu; c.pc = pc as u16; c.halted = false }
    #[no_mangle] pub extern "C" fn i8_halted() -> u32 { m().cpu.halted as u32 }
    #[no_mangle] pub extern "C" fn i8_panel() -> u32 { m().panel as u32 }
    /// CP/M configuration on/off (resets). Fill the drive image via `i8_disk_ptr` first, then call i8_cpm(1).
    #[no_mangle] pub extern "C" fn i8_cpm(on: u32) { let m = m(); m.cpm = on != 0; m.reset() }
    /// Drive image buffer (`i8_disk_len` bytes, 77x26x128), drive 0-3.
    #[no_mangle] pub extern "C" fn i8_disk_ptr(drive: u32) -> *mut u8 { m().fd.img[(drive & 3) as usize].as_mut_ptr() }
    /// TX pacing on/off (see `Machine::pace`). With it on, call i8_tx_done once each character has printed.
    #[no_mangle] pub extern "C" fn i8_pace(on: u32) { let m = m(); m.pace = on != 0; m.tx_busy = false }
    #[no_mangle] pub extern "C" fn i8_tx_done() { m().tx_busy = false }
    #[no_mangle] pub extern "C" fn i8_disk_len() -> u32 { floppy::DISK_BYTES as u32 }
}
