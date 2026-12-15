//! Intel 8080 CPU core (documented + undocumented aliases, 8080 flag rules).

pub trait Bus {
    fn read(&mut self, addr: u16) -> u8;
    fn write(&mut self, addr: u16, val: u8);
    fn inp(&mut self, port: u8) -> u8;
    fn out(&mut self, port: u8, val: u8);
}

pub const S: u8 = 0x80;
pub const Z: u8 = 0x40;
pub const AC: u8 = 0x10;
pub const P: u8 = 0x04;
pub const CY: u8 = 0x01;

// register indexes: B C D E H L M A
const RA: usize = 7;

#[derive(Clone, Debug)]
pub struct Cpu {
    pub r: [u8; 8],
    pub sp: u16,
    pub pc: u16,
    pub f: u8,
    pub ie: bool,
    pub halted: bool,
    pub cycles: u64,
}

fn parity(v: u8) -> bool {
    v.count_ones() % 2 == 0
}

impl Cpu {
    pub fn new() -> Self {
        Cpu { r: [0; 8], sp: 0, pc: 0, f: 2, ie: false, halted: false, cycles: 0 }
    }

    pub fn reset(&mut self) {
        *self = Cpu::new();
    }

    #[inline]
    fn flag(&self, m: u8) -> bool {
        self.f & m != 0
    }

    fn set_flag(&mut self, m: u8, v: bool) {
        if v {
            self.f |= m
        } else {
            self.f &= !m
        }
    }

    fn szp(&mut self, v: u8) {
        self.set_flag(S, v & 0x80 != 0);
        self.set_flag(Z, v == 0);
        self.set_flag(P, parity(v));
    }

    fn hl(&self) -> u16 {
        (self.r[4] as u16) << 8 | self.r[5] as u16
    }

    fn rp(&self, i: u8) -> u16 {
        match i {
            0 => (self.r[0] as u16) << 8 | self.r[1] as u16,
            1 => (self.r[2] as u16) << 8 | self.r[3] as u16,
            2 => self.hl(),
            _ => self.sp,
        }
    }

    fn set_rp(&mut self, i: u8, v: u16) {
        let (h, l) = ((v >> 8) as u8, v as u8);
        match i {
            0 => {
                self.r[0] = h;
                self.r[1] = l
            }
            1 => {
                self.r[2] = h;
                self.r[3] = l
            }
            2 => {
                self.r[4] = h;
                self.r[5] = l
            }
            _ => self.sp = v,
        }
    }

    fn get<B: Bus>(&self, bus: &mut B, i: u8) -> u8 {
        if i == 6 {
            bus.read(self.hl())
        } else {
            self.r[i as usize]
        }
    }

    fn put<B: Bus>(&mut self, bus: &mut B, i: u8, v: u8) {
        if i == 6 {
            let a = self.hl();
            bus.write(a, v)
        } else {
            self.r[i as usize] = v
        }
    }

    fn fetch<B: Bus>(&mut self, bus: &mut B) -> u8 {
        let v = bus.read(self.pc);
        self.pc = self.pc.wrapping_add(1);
        v
    }

    fn fetch16<B: Bus>(&mut self, bus: &mut B) -> u16 {
        let l = self.fetch(bus) as u16;
        let h = self.fetch(bus) as u16;
        h << 8 | l
    }

    fn push<B: Bus>(&mut self, bus: &mut B, v: u16) {
        self.sp = self.sp.wrapping_sub(1);
        bus.write(self.sp, (v >> 8) as u8);
        self.sp = self.sp.wrapping_sub(1);
        bus.write(self.sp, v as u8);
    }

    fn pop<B: Bus>(&mut self, bus: &mut B) -> u16 {
        let l = bus.read(self.sp) as u16;
        self.sp = self.sp.wrapping_add(1);
        let h = bus.read(self.sp) as u16;
        self.sp = self.sp.wrapping_add(1);
        h << 8 | l
    }

    fn cond(&self, c: u8) -> bool {
        match c {
            0 => !self.flag(Z),
            1 => self.flag(Z),
            2 => !self.flag(CY),
            3 => self.flag(CY),
            4 => !self.flag(P),
            5 => self.flag(P),
            6 => !self.flag(S),
            _ => self.flag(S),
        }
    }

    fn alu(&mut self, op: u8, v: u8) {
        let a = self.r[RA];
        match op {
            0 | 1 | 2 | 3 | 7 => {
                let sub = op >= 2 && op != 4;
                let cy = self.flag(CY);
                let (rhs, cin) = match op {
                    0 => (v, 0u16),
                    1 => (v, cy as u16),
                    2 | 7 => (!v, 1),
                    _ => (!v, !cy as u16),
                };
                let t = a as u16 + rhs as u16 + cin;
                let res = t as u8;
                let ac = (a & 0xf) + (rhs & 0xf) + cin as u8 > 0xf;
                let co = t > 0xff;
                self.set_flag(CY, if sub { !co } else { co });
                self.set_flag(AC, ac);
                self.szp(res);
                if op != 7 {
                    self.r[RA] = res;
                }
            }
            4 => {
                let res = a & v;
                self.f = 2;
                self.set_flag(AC, (a | v) & 8 != 0);
                self.szp(res);
                self.r[RA] = res;
            }
            5 | 6 => {
                let res = if op == 5 { a ^ v } else { a | v };
                self.f = 2;
                self.szp(res);
                self.r[RA] = res;
            }
            _ => unreachable!(),
        }
        self.f = (self.f & 0xd5) | 2;
    }

    fn daa(&mut self) {
        let a = self.r[RA];
        let mut t = a as u16;
        let mut cy = self.flag(CY);
        let mut ac = false;
        if (a & 0xf) > 9 || self.flag(AC) {
            ac = (a & 0xf) + 6 > 0xf;
            t += 6;
            if t > 0xff {
                cy = true;
            }
        }
        if ((t as u8) >> 4) > 9 || cy {
            t += 0x60;
            if t > 0xff {
                cy = true;
            }
        }
        let res = t as u8;
        self.r[RA] = res;
        self.set_flag(CY, cy);
        self.set_flag(AC, ac);
        self.szp(res);
    }

    fn base_cycles(op: u8) -> u64 {
        match op {
            0x76 => 7,
            0x40..=0x7f => if op & 7 == 6 || (op >> 3) & 7 == 6 { 7 } else { 5 },
            0x80..=0xbf => if op & 7 == 6 { 7 } else { 4 },
            0x01 | 0x11 | 0x21 | 0x31 | 0x09 | 0x19 | 0x29 | 0x39 => 10,
            0x02 | 0x12 | 0x0a | 0x1a => 7,
            0x03 | 0x13 | 0x23 | 0x33 | 0x0b | 0x1b | 0x2b | 0x3b => 5,
            0x34 | 0x35 => 10,
            0x04 | 0x0c | 0x14 | 0x1c | 0x24 | 0x2c | 0x3c | 0x05 | 0x0d | 0x15 | 0x1d | 0x25 | 0x2d | 0x3d => 5,
            0x06 | 0x0e | 0x16 | 0x1e | 0x26 | 0x2e | 0x3e => 7,
            0x36 => 10,
            0x22 | 0x2a => 16,
            0x32 | 0x3a => 13,
            0xc0 | 0xc8 | 0xd0 | 0xd8 | 0xe0 | 0xe8 | 0xf0 | 0xf8 => 5,
            0xc1 | 0xd1 | 0xe1 | 0xf1 | 0xc2 | 0xca | 0xd2 | 0xda | 0xe2 | 0xea | 0xf2 | 0xfa => 10,
            0xc3 | 0xcb | 0xc9 | 0xd9 | 0xd3 | 0xdb => 10,
            0xc4 | 0xcc | 0xd4 | 0xdc | 0xe4 | 0xec | 0xf4 | 0xfc => 11,
            0xc5 | 0xd5 | 0xe5 | 0xf5 => 11,
            0xc6 | 0xce | 0xd6 | 0xde | 0xe6 | 0xee | 0xf6 | 0xfe => 7,
            0xc7 | 0xcf | 0xd7 | 0xdf | 0xe7 | 0xef | 0xf7 | 0xff => 11,
            0xcd | 0xdd | 0xed | 0xfd => 17,
            0xe3 => 18,
            0xe9 | 0xf9 => 5,
            _ => 4,
        }
    }

    /// Execute one instruction (or idle 4 T-states if halted). Returns T-states used.
    pub fn step<B: Bus>(&mut self, bus: &mut B) -> u64 {
        if self.halted {
            self.cycles += 4;
            return 4;
        }
        let op = self.fetch(bus);
        self.exec(bus, op)
    }

    /// Raise an interrupt with the given instruction (usually RST n = 0xC7|n<<3).
    pub fn interrupt<B: Bus>(&mut self, bus: &mut B, op: u8) -> bool {
        if !self.ie {
            return false;
        }
        self.ie = false;
        self.halted = false;
        self.exec(bus, op);
        true
    }

    fn exec<B: Bus>(&mut self, bus: &mut B, op: u8) -> u64 {
        let mut cyc = Self::base_cycles(op);
        match op {
            0x00 | 0x08 | 0x10 | 0x18 | 0x20 | 0x28 | 0x30 | 0x38 => {}
            0x01 | 0x11 | 0x21 | 0x31 => {
                let v = self.fetch16(bus);
                self.set_rp(op >> 4 & 3, v)
            }
            0x02 | 0x12 => {
                let a = self.rp(op >> 4 & 3);
                bus.write(a, self.r[RA])
            }
            0x0a | 0x1a => {
                let a = self.rp(op >> 4 & 3);
                self.r[RA] = bus.read(a)
            }
            0x03 | 0x13 | 0x23 | 0x33 => {
                let i = op >> 4 & 3;
                let v = self.rp(i).wrapping_add(1);
                self.set_rp(i, v)
            }
            0x0b | 0x1b | 0x2b | 0x3b => {
                let i = op >> 4 & 3;
                let v = self.rp(i).wrapping_sub(1);
                self.set_rp(i, v)
            }
            0x04 | 0x0c | 0x14 | 0x1c | 0x24 | 0x2c | 0x34 | 0x3c => {
                let i = op >> 3 & 7;
                let v = self.get(bus, i);
                let res = v.wrapping_add(1);
                self.set_flag(AC, v & 0xf == 0xf);
                self.szp(res);
                self.put(bus, i, res)
            }
            0x05 | 0x0d | 0x15 | 0x1d | 0x25 | 0x2d | 0x35 | 0x3d => {
                let i = op >> 3 & 7;
                let v = self.get(bus, i);
                let res = v.wrapping_sub(1);
                self.set_flag(AC, v & 0xf != 0);
                self.szp(res);
                self.put(bus, i, res)
            }
            0x06 | 0x0e | 0x16 | 0x1e | 0x26 | 0x2e | 0x36 | 0x3e => {
                let v = self.fetch(bus);
                self.put(bus, op >> 3 & 7, v)
            }
            0x07 => {
                let a = self.r[RA];
                self.set_flag(CY, a & 0x80 != 0);
                self.r[RA] = a.rotate_left(1)
            }
            0x0f => {
                let a = self.r[RA];
                self.set_flag(CY, a & 1 != 0);
                self.r[RA] = a.rotate_right(1)
            }
            0x17 => {
                let a = self.r[RA];
                let c = self.flag(CY) as u8;
                self.set_flag(CY, a & 0x80 != 0);
                self.r[RA] = a << 1 | c
            }
            0x1f => {
                let a = self.r[RA];
                let c = self.flag(CY) as u8;
                self.set_flag(CY, a & 1 != 0);
                self.r[RA] = a >> 1 | c << 7
            }
            0x09 | 0x19 | 0x29 | 0x39 => {
                let t = self.hl() as u32 + self.rp(op >> 4 & 3) as u32;
                self.set_flag(CY, t > 0xffff);
                self.set_rp(2, t as u16)
            }
            0x22 => {
                let a = self.fetch16(bus);
                bus.write(a, self.r[5]);
                bus.write(a.wrapping_add(1), self.r[4])
            }
            0x2a => {
                let a = self.fetch16(bus);
                self.r[5] = bus.read(a);
                self.r[4] = bus.read(a.wrapping_add(1))
            }
            0x32 => {
                let a = self.fetch16(bus);
                bus.write(a, self.r[RA])
            }
            0x3a => {
                let a = self.fetch16(bus);
                self.r[RA] = bus.read(a)
            }
            0x27 => self.daa(),
            0x2f => self.r[RA] = !self.r[RA],
            0x37 => self.set_flag(CY, true),
            0x3f => {
                let c = self.flag(CY);
                self.set_flag(CY, !c)
            }
            0x76 => {
                self.halted = true;
            }
            0x40..=0x7f => {
                let v = self.get(bus, op & 7);
                self.put(bus, op >> 3 & 7, v)
            }
            0x80..=0xbf => {
                let v = self.get(bus, op & 7);
                self.alu(op >> 3 & 7, v)
            }
            0xc6 | 0xce | 0xd6 | 0xde | 0xe6 | 0xee | 0xf6 | 0xfe => {
                let v = self.fetch(bus);
                self.alu(op >> 3 & 7, v)
            }
            0xc0 | 0xc8 | 0xd0 | 0xd8 | 0xe0 | 0xe8 | 0xf0 | 0xf8 => {
                if self.cond(op >> 3 & 7) {
                    self.pc = self.pop(bus);
                    cyc += 6;
                }
            }
            0xc9 | 0xd9 => self.pc = self.pop(bus),
            0xc1 | 0xd1 | 0xe1 => {
                let v = self.pop(bus);
                self.set_rp(op >> 4 & 3, v)
            }
            0xf1 => {
                let v = self.pop(bus);
                self.r[RA] = (v >> 8) as u8;
                self.f = (v as u8 & 0xd5) | 2
            }
            0xc5 | 0xd5 | 0xe5 => {
                let v = self.rp(op >> 4 & 3);
                self.push(bus, v)
            }
            0xf5 => {
                let v = (self.r[RA] as u16) << 8 | ((self.f & 0xd5) | 2) as u16;
                self.push(bus, v)
            }
            0xc2 | 0xca | 0xd2 | 0xda | 0xe2 | 0xea | 0xf2 | 0xfa => {
                let a = self.fetch16(bus);
                if self.cond(op >> 3 & 7) {
                    self.pc = a
                }
            }
            0xc3 | 0xcb => self.pc = self.fetch16(bus),
            0xc4 | 0xcc | 0xd4 | 0xdc | 0xe4 | 0xec | 0xf4 | 0xfc => {
                let a = self.fetch16(bus);
                if self.cond(op >> 3 & 7) {
                    let pc = self.pc;
                    self.push(bus, pc);
                    self.pc = a;
                    cyc += 6;
                }
            }
            0xcd | 0xdd | 0xed | 0xfd => {
                let a = self.fetch16(bus);
                let pc = self.pc;
                self.push(bus, pc);
                self.pc = a
            }
            0xc7 | 0xcf | 0xd7 | 0xdf | 0xe7 | 0xef | 0xf7 | 0xff => {
                let pc = self.pc;
                self.push(bus, pc);
                self.pc = (op & 0x38) as u16
            }
            0xd3 => {
                let p = self.fetch(bus);
                bus.out(p, self.r[RA])
            }
            0xdb => {
                let p = self.fetch(bus);
                self.r[RA] = bus.inp(p)
            }
            0xe3 => {
                let v = self.pop(bus);
                let hl = self.hl();
                self.push(bus, hl);
                self.set_rp(2, v)
            }
            0xe9 => self.pc = self.hl(),
            0xeb => {
                let (d, e) = (self.r[2], self.r[3]);
                self.r[2] = self.r[4];
                self.r[3] = self.r[5];
                self.r[4] = d;
                self.r[5] = e
            }
            0xf3 => self.ie = false,
            0xf9 => self.sp = self.hl(),
            0xfb => self.ie = true,
        }
        self.cycles += cyc;
        cyc
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Ram([u8; 65536], Vec<(u8, u8)>);
    impl Bus for Ram {
        fn read(&mut self, a: u16) -> u8 { self.0[a as usize] }
        fn write(&mut self, a: u16, v: u8) { self.0[a as usize] = v }
        fn inp(&mut self, _: u8) -> u8 { 0xff }
        fn out(&mut self, p: u8, v: u8) { self.1.push((p, v)) }
    }

    fn run(code: &[u8]) -> (Cpu, Ram) {
        let mut m = Ram([0; 65536], vec![]);
        m.0[..code.len()].copy_from_slice(code);
        let mut c = Cpu::new();
        c.sp = 0x8000;
        while !c.halted {
            c.step(&mut m);
        }
        (c, m)
    }

    #[test]
    fn hex_digit_daa() {
        // monitor nibble->ascii: ADI 90h / DAA / ACI 40h / DAA
        for n in 0u8..16 {
            let (c, _) = run(&[0x3e, n, 0xc6, 0x90, 0x27, 0xce, 0x40, 0x27, 0x76]);
            assert_eq!(c.r[RA], b"0123456789ABCDEF"[n as usize], "nibble {n}");
        }
    }

    #[test]
    fn daa_bcd_add() {
        // 0x19 + 0x28 = 0x47 BCD
        let (c, _) = run(&[0x3e, 0x19, 0xc6, 0x28, 0x27, 0x76]);
        assert_eq!(c.r[RA], 0x47);
        // 0x99 + 0x01 = 0x00 carry
        let (c, _) = run(&[0x3e, 0x99, 0xc6, 0x01, 0x27, 0x76]);
        assert_eq!(c.r[RA], 0x00);
        assert!(c.f & CY != 0);
    }

    #[test]
    fn sub_flags() {
        // 0x10 - 0x01 = 0x0F: no carry, AC clear (8080)
        let (c, _) = run(&[0x3e, 0x10, 0xd6, 0x01, 0x76]);
        assert_eq!(c.r[RA], 0x0f);
        assert_eq!(c.f & (CY | AC), 0);
        // 0x00 - 0x01 = 0xFF: carry set, S set
        let (c, _) = run(&[0x3e, 0x00, 0xd6, 0x01, 0x76]);
        assert_eq!(c.r[RA], 0xff);
        assert!(c.f & CY != 0 && c.f & S != 0);
        // CMP equal sets Z
        let (c, _) = run(&[0x3e, 0x42, 0xfe, 0x42, 0x76]);
        assert!(c.f & Z != 0 && c.f & CY == 0);
    }

    #[test]
    fn stack_and_calls() {
        // CALL 0010; HLT ; at 10: MVI B,5 ; RET
        let mut code = vec![0u8; 0x20];
        code[0] = 0xcd; code[1] = 0x10; code[2] = 0x00; code[3] = 0x76;
        code[0x10] = 0x06; code[0x11] = 0x05; code[0x12] = 0xc9;
        let (c, _) = run(&code);
        assert_eq!(c.r[0], 5);
        assert_eq!(c.pc, 4);
        assert_eq!(c.sp, 0x8000);
    }

    #[test]
    fn psw_roundtrip_and_dad() {
        let (c, _) = run(&[0x21, 0xff, 0xff, 0x01, 0x01, 0x00, 0x09, 0x76]);
        assert_eq!(c.hl(), 0);
        assert!(c.f & CY != 0);
        // PUSH PSW / POP PSW keeps bit1 set, bits 3,5 clear
        let (c, _) = run(&[0x3e, 0xff, 0xc6, 0x01, 0xf5, 0xf1, 0x76]);
        assert_eq!(c.f & 0x2a, 0x02);
    }
}
