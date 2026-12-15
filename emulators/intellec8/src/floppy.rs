//! Floppy controller for the 1975 CP/M (FDOS LLL V.3) BDOS/BIOS, as documented in BDOS.PLM.
//!
//! Ports: 127 = status in / command out, 126 = DMA address high, 125 = DMA address low.
//! 8" IBM-format disks: 77 tracks x 26 sectors x 128 bytes, up to 4 drives.
//!
//! DIN (port 127 in):  0 FIF file inoperative, 1 SRF step ready, 2 TZF track zero, 3 IOF I/O finished,
//!                     4 TER track error / sector > 26, 5 ICE ID CRC, 6 DCE data CRC, 7 HUL head unloaded.
//! DOU (port 127 out): 0 FIR reset FIF, 1 STT step strobe (rising edge), 2 DIR (1 = toward track 76),
//!                     3 SDK select disk (disk number latched from bits 4-5), 6 RDS read, 7 WRS write.
//!
//! A transfer uses a 131-byte area at the DMA address: track, sector, data mark (0FBh = normal),
//! then 128 data bytes. The controller checks track against the head position (physical track).

pub const TRACKS: usize = 77;
pub const SPT: usize = 26;
pub const SECTOR: usize = 128;
pub const DISK_BYTES: usize = TRACKS * SPT * SECTOR;
pub const DRIVES: usize = 4;

pub const PORT_DMAL: u8 = 125;
pub const PORT_DMAH: u8 = 126;
pub const PORT_DISK: u8 = 127;

const FIR: u8 = 0x01;
const STT: u8 = 0x02;
const DIR: u8 = 0x04;
const SDK: u8 = 0x08;
const RDS: u8 = 0x40;
const WRS: u8 = 0x80;

pub struct Floppy {
    pub img: [Vec<u8>; DRIVES],
    /// Set when a drive's image was written to since the last `take_dirty`.
    pub dirty: [bool; DRIVES],
    sel: usize,
    head: [u8; DRIVES],
    dmah: u8,
    dmal: u8,
    dou: u8,
    fif: bool,
    iof: bool,
    ter: bool,
    pub trace: bool,
}

impl Floppy {
    pub fn new() -> Self {
        Floppy {
            img: std::array::from_fn(|_| vec![0xe5; DISK_BYTES]),
            dirty: [false; DRIVES],
            sel: 0,
            head: [0; DRIVES],
            dmah: 0,
            dmal: 0,
            dou: 0,
            fif: false,
            iof: false,
            ter: false,
            trace: false,
        }
    }

    pub fn load(&mut self, drive: usize, data: &[u8]) {
        let d = &mut self.img[drive];
        d.clear();
        d.extend_from_slice(&data[..data.len().min(DISK_BYTES)]);
        d.resize(DISK_BYTES, 0xe5);
        self.head[drive] = 0;
    }

    pub fn reset(&mut self) {
        self.sel = 0;
        self.head = [0; DRIVES];
        self.dou = 0;
        self.fif = false;
        self.iof = false;
        self.ter = false;
    }

    pub fn inp(&mut self, port: u8) -> u8 {
        match port {
            PORT_DISK => {
                let mut s = 0x02; // SRF: always ready to step
                if self.fif {
                    s |= 0x01;
                }
                if self.head[self.sel] == 0 {
                    s |= 0x04;
                }
                if self.iof {
                    s |= 0x08;
                }
                if self.ter {
                    s |= 0x10;
                }
                s
            }
            _ => 0xff,
        }
    }

    pub fn out(&mut self, port: u8, v: u8, mem: &mut [u8; 65536]) {
        match port {
            PORT_DMAL => self.dmal = v,
            PORT_DMAH => self.dmah = v,
            PORT_DISK => self.command(v, mem),
            _ => {}
        }
    }

    fn command(&mut self, v: u8, mem: &mut [u8; 65536]) {
        if v & FIR != 0 {
            self.fif = false;
        }
        if v & SDK != 0 {
            self.sel = ((v >> 4) & 3) as usize;
        }
        if v & STT != 0 && self.dou & STT == 0 {
            let h = &mut self.head[self.sel];
            if v & DIR != 0 {
                if (*h as usize) < TRACKS - 1 {
                    *h += 1;
                }
            } else if *h > 0 {
                *h -= 1;
            }
        }
        self.dou = v;
        if v & (RDS | WRS) != 0 {
            self.transfer(v & WRS != 0, mem);
        }
    }

    fn transfer(&mut self, write: bool, mem: &mut [u8; 65536]) {
        self.iof = false;
        self.ter = false;
        let dma = ((self.dmah as usize) << 8) | self.dmal as usize;
        let track = mem[dma & 0xffff];
        let sector = mem[(dma + 1) & 0xffff] as usize;
        if self.trace {
            eprintln!(
                "fdc: {} drive {} head {} track {} sector {} dma {:04x}",
                if write { "write" } else { "read" },
                self.sel,
                self.head[self.sel],
                track,
                sector,
                dma
            );
        }
        if track != self.head[self.sel] || sector == 0 || sector > SPT {
            self.ter = true;
            return;
        }
        let off = (track as usize * SPT + sector - 1) * SECTOR;
        let data = (dma + 3) & 0xffff;
        if write {
            for i in 0..SECTOR {
                self.img[self.sel][off + i] = mem[(data + i) & 0xffff];
            }
            self.dirty[self.sel] = true;
        } else {
            mem[(dma + 2) & 0xffff] = 0xfb;
            for i in 0..SECTOR {
                mem[(data + i) & 0xffff] = self.img[self.sel][off + i];
            }
        }
        self.iof = true;
    }
}
