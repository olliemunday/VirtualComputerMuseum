// PDP-7 emulator core, just enough machine to run Unix v0 (pdp7-unix).
//
// Pure ES module with no DOM / Node dependencies, so the same file runs in a
// Web Worker (browser) and in Node (tests).  Semantics are ported from
// open-simh PDP18B (pdp18b_cpu.c, pdp18b_stddev.c, pdp18b_rb.c), configured
// like pdp7-unix's unixv0.simh: 8K words, EAE, console in "Unix v0" mode,
// RB09 fixed-head disk (dev 071).
//
// Devices implemented: line clock (dev 00), console TTI (03) / TTO (04),
// RB09 disk (071).  All other IOTs (PTR, PTP, Graphic-2, ...) are accepted
// and do nothing: their flags never set, so the kernel's interrupt chain
// falls through to the devices that matter.
//
// Teletype interface (the part meant to be wired to real hardware later):
//   pdp7.keyIn(asciiCode)       character typed on the keyboard
//   pdp7.onOutput = (code7) =>  character the machine prints (7-bit ASCII)
//   pdp7.onEcho = (code7) =>    emulator-generated keyboard echo (default: onOutput)
//   pdp7.ttoManual = true       then output completion is host driven:
//                               call pdp7.ttoComplete() when the printer is
//                               done with the character (10 cps etc.)

const DMASK = 0o777777;
const LINK = 0o1000000;
const LACMASK = LINK | DMASK;
const SIGN = 0o400000;
const MEMSIZE = 8192;
const AMASK = 0o17777;

export const CLOCK_INTERVAL = 16000;   // instructions per 60 Hz tick (~1 MIPS)
const TTO_DELAY = 1000;                // instructions per output char (simh)
const RB_DELAY = 200;                  // instructions per disk transfer

// disk geometry
const RB_NUMWD = 64, RB_NUMSC = 80, RB_NUMTR = 200;
export const RB_WORDS = RB_NUMWD * RB_NUMSC * RB_NUMTR; // 1,024,000

// RB status bits
const RBS_ERR = 0o400000, RBS_ILA = 0o100000, RBS_NRY = 0o020000;
const RBS_DON = 0o010000, RBS_IE = 0o004000, RBS_BSY = 0o002000;
const RBS_WR = 0o001000;
const RBS_XOR = RBS_IE | RBS_BSY | RBS_WR;
const RBS_MBZ = 0o000777;
const RBS_EFLGS = 0o200000 | RBS_ILA | 0o040000 | RBS_NRY;

// interrupt flag bits
const INT_CLK = 1, INT_TTI = 2, INT_TTO = 4, INT_RB = 8;

const HIST = 128;

function bcd2bin(bcd) {
  let r = 0, mul = 1;
  for (; bcd !== 0; bcd >>= 4) {
    const d = bcd & 0xf;
    if (d >= 10) return -1;
    r += d * mul;
    mul *= 10;
  }
  return r;
}

export class PDP7 {
  constructor() {
    this.mem = new Uint32Array(MEMSIZE);
    this.disk = new Uint32Array(RB_WORDS);
    this.diskDirty = false;
    this.lac = 0;           // link (bit 18) + AC (bits 0..17)
    this.pc = 0;
    this.mq = 0;
    this.sc = 0;
    this.sr = 0;            // console switches
    this.ion = false;
    this.ionDefer = 0;
    this.halted = false;
    this.haltReason = '';
    this.icount = 0;

    // devices
    this.intFlags = 0;
    this.clkState = 0;
    this.ttiBuf = 0;
    this.ttoBuf = 0;
    this.inq = [];
    this.echo = true;        // simh default: half duplex, emulator echoes
    this.ttoManual = false;
    this.ttoBusy = false;
    this.onOutput = null;
    this.onEcho = null;      // keyboard echo goes here if set, else to onOutput
    this.rbSta = 0; this.rbDa = 0; this.rbWc = 0; this.rbMa = 0;

    // event times (absolute instruction counts); Infinity = idle
    this.nextTick = CLOCK_INTERVAL;
    this.ttoDue = Infinity;
    this.rbDue = Infinity;
    this.nextDue = this.nextTick;

    // debugging
    this.hist = new Int32Array(HIST * 3);
    this.histPos = 0;
    this.unknownIot = new Map();
    this.logUnknown = null;
  }

  // ---- loading -----------------------------------------------------------

  // disk image: simh "words as little-endian 32 bit ints" (4 bytes / word)
  loadDisk(bytes) {
    const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const n = Math.min(RB_WORDS, bytes.byteLength >> 2);
    for (let i = 0; i < n; i++) this.disk[i] = dv.getUint32(i * 4, true) & DMASK;
    this.diskDirty = false;
  }

  exportDisk() {
    const out = new Uint8Array(RB_WORDS * 4);
    const dv = new DataView(out.buffer);
    for (let i = 0; i < RB_WORDS; i++) dv.setUint32(i * 4, this.disk[i], true);
    return out;
  }

  // "rim"/ptr tape: each word is three frames 0x80|6bits, most significant first
  static parseTape(bytes) {
    const words = [];
    let acc = 0, n = 0;
    for (const b of bytes) {
      if (!(b & 0x80)) continue;
      acc = (acc << 6) | (b & 0x3f);
      if (++n === 3) { words.push(acc & DMASK); acc = 0; n = 0; }
    }
    return words;
  }

  // load the boot tape at 010000 and start there, like `load boot.rim 010000; go`
  loadBootTape(bytes, addr = 0o10000) {
    const w = PDP7.parseTape(bytes);
    for (let i = 0; i < w.length; i++) this.mem[addr + i] = w[i];
    this.pc = addr;
    this.halted = false;
  }

  // ---- keyboard / printer --------------------------------------------------

  keyIn(code) { this.inq.push(code & 0x7f); }

  ttoComplete() {            // host says the printer finished the character
    if (!this.ttoBusy) return;
    this.ttoBusy = false;
    this.intFlags |= INT_TTO;
  }

  // ---- devices -----------------------------------------------------------

  recomputeDue() {
    this.nextDue = Math.min(this.nextTick, this.ttoDue, this.rbDue);
  }

  serviceEvents() {
    const now = this.icount;
    if (now >= this.nextTick) {
      this.nextTick += CLOCK_INTERVAL;
      if (this.clkState) {
        const m = (this.mem[7] + 1) & DMASK;
        this.mem[7] = m;
        if (m === 0) this.intFlags |= INT_CLK;
      }
      // keyboard is polled in step with the clock
      if (this.inq.length && !(this.intFlags & INT_TTI)) this.deliverKey();
    }
    if (now >= this.ttoDue) {
      this.ttoDue = Infinity;
      if (this.onOutput) this.onOutput(this.ttoBuf & 0o177);
      this.ttoBusy = false;
      this.intFlags |= INT_TTO;
    }
    if (now >= this.rbDue) {
      this.rbDue = Infinity;
      this.rbTransfer();
    }
    this.recomputeDue();
  }

  deliverKey() {
    const ch = this.inq.shift();
    let c = ch | 0o200;         // mark parity
    let out = ch;
    if (c === 0o215) c = out = 0o212;        // cr -> lf
    else if (c === 0o212) c = out = 0o215;   // lf -> cr
    else if (c === 0o233) c = 0o375;         // esc -> altmode
    const echoTo = this.onEcho || this.onOutput;
    if (this.echo && out && echoTo) echoTo(out & 0o177);
    this.ttiBuf = c;
    this.intFlags |= INT_TTI;
  }

  rbUpdate(val) {
    let s = (this.rbSta | val) & ~(RBS_ERR | RBS_MBZ);
    if (s & RBS_EFLGS) s |= RBS_ERR;
    if (s & RBS_DON) s &= ~RBS_BSY;
    this.rbSta = s;
    if ((s & (RBS_ERR | RBS_DON)) && (s & RBS_IE)) this.intFlags |= INT_RB;
    else this.intFlags &= ~INT_RB;
  }

  rbTransfer() {
    let wc = this.rbWc, ma = this.rbMa, da = this.rbDa;
    const write = (this.rbSta & RBS_WR) !== 0;
    do {
      if (write) {
        this.disk[da] = (ma < MEMSIZE ? this.mem[ma] : 0);
        this.diskDirty = true;
      } else if (ma < MEMSIZE) this.mem[ma] = this.disk[da];
      wc = (wc + 1) & 0xffff;
      ma = (ma + 1) & 0o377777 & 0o177777;
      da++;
      if (da >= RB_WORDS) da = 0;
    } while (wc !== 0);
    this.rbWc = wc; this.rbMa = ma; this.rbDa = da;
    this.rbUpdate(RBS_DON);
  }

  iotRB(pulse, ac) {
    const sb = pulse & 0o60;
    let skip = false;
    if (pulse & 1) {
      if (sb === 0) this.rbSta &= ~(RBS_ERR | RBS_EFLGS | RBS_DON);   // DBCF
      if (sb === 0o20 && (this.rbSta & (RBS_ERR | RBS_DON))) skip = true; // DBSF
      if (sb === 0o40) this.rbSta = 0;                                // DBCS
    }
    if (pulse & 2) {
      if (sb === 0o20) ac |= this.rbSta;                              // DBRS
      if (sb === 0o40) this.rbMa = ac & AMASK;                        // DBLM
      // DBRD (sb==0) not needed by Unix
    }
    if (pulse & 4) {
      if (sb === 0) {                                                 // DBLD
        const t = bcd2bin((ac >> 8) & 0x1ff), s = bcd2bin(ac & 0xff);
        if (t >= RB_NUMTR || t < 0 || s >= RB_NUMSC || s < 0) this.rbUpdate(RBS_ILA);
        else this.rbDa = (t * RB_NUMSC + s) * RB_NUMWD;
      }
      if (sb === 0o20) this.rbWc = ac & 0xffff;                       // DBLW
      if (sb === 0o40) {                                              // DBLS
        this.rbSta = (this.rbSta & RBS_XOR) ^ (ac & ~RBS_MBZ & DMASK);
        if (this.rbSta & RBS_BSY) {
          if (this.rbDue === Infinity) this.rbDue = this.icount + RB_DELAY;
        } else this.rbDue = Infinity;
        this.recomputeDue();
      }
    }
    this.rbUpdate(0);
    return skip ? (ac | 0x40000000) : ac;     // bit 30 = skip request
  }

  // returns data to OR into AC; bit 30 requests a skip
  iot(ir, ac) {
    const dev = (ir >> 6) & 0o77;
    const pulse = ir & 0o67;
    const SKP = 0x40000000;
    switch (dev) {
      case 0:
        if (pulse === 0o02) { this.ion = false; return ac; }
        if (pulse === 0o42) { this.ion = true; this.ionDefer = 1; return ac; }
        if (pulse === 0o62) { this.ion = true; this.ionDefer = 1; return ac; }
        if (pulse & 1 && (this.intFlags & INT_CLK)) ac |= SKP;     // CLSF
        if (pulse & 4) {                                            // CLON/CLOF
          this.intFlags &= ~INT_CLK;
          this.clkState = (pulse & 0o40) ? 1 : 0;
        }
        return ac;
      case 0o03:                                                    // keyboard
        if ((pulse & 1) && (this.intFlags & INT_TTI)) ac |= SKP;    // KSF
        if (pulse & 2) {                                            // KRB
          this.intFlags &= ~INT_TTI;
          ac |= this.ttiBuf & 0xff;
        }
        return ac;
      case 0o04:                                                    // printer
        if ((pulse & 1) && (this.intFlags & INT_TTO)) ac |= SKP;    // TSF
        if (pulse & 2) this.intFlags &= ~INT_TTO;                   // TCF
        if (pulse & 4) {                                            // TLS
          this.ttoBuf = ac & 0xff;
          this.ttoBusy = true;
          if (this.ttoManual) {
            if (this.onOutput) this.onOutput(this.ttoBuf & 0o177);
          } else {
            this.ttoDue = this.icount + TTO_DELAY;
            this.recomputeDue();
          }
        }
        return ac;
      case 0o71:
        return this.iotRB(pulse, ac);
      case 0o33:                                                    // CPU control
        if (pulse === 1 || pulse === 0o41) ac |= SKP;
        else if (pulse === 2) this.cafReset();
        return ac;
      default: {
        const key = ir & 0o777777;
        if (!this.unknownIot.has(key)) {
          this.unknownIot.set(key, 1);
          if (this.logUnknown) this.logUnknown(key, this.pc);
        }
        return ac;
      }
    }
  }

  cafReset() {
    this.ion = false;
    this.intFlags = 0;
    this.rbSta = 0; this.rbDue = Infinity;
    this.ttoDue = Infinity; this.ttoBusy = false;
    this.recomputeDue();
  }

  // ---- CPU ----------------------------------------------------------------

  // run up to n instructions; returns null, or a halt reason string
  run(n) {
    const end = this.icount + n;
    while (this.icount < end) {
      if (this.halted) return this.haltReason;
      this.step();
    }
    return this.halted ? this.haltReason : null;
  }

  halt(reason) {
    this.halted = true;
    this.haltReason = reason;
  }

  step() {
    const mem = this.mem;

    if (this.icount >= this.nextDue) this.serviceEvents();

    // priority interrupt
    if (this.intFlags && this.ion && !this.ionDefer) {
      mem[0] = ((this.lac & LINK) >> 1) | (this.pc & AMASK);
      this.ion = false;
      this.ionDefer = 2;
      this.pc = 1;
    }

    const hp = this.histPos;
    this.hist[hp] = this.pc;
    this.hist[hp + 2] = this.lac;

    let ir = mem[this.pc];
    this.hist[hp + 1] = ir;
    this.histPos = (hp + 3) % (HIST * 3);
    const instrPc = this.pc;
    this.pc = (this.pc + 1) & AMASK;
    this.icount++;

    let xct = 0;
    for (;;) {
      if (this.ionDefer) this.ionDefer--;
      let ma = ir & AMASK;
      const op = (ir >> 13) & 0o37;
      switch (op) {
        case 0o11: ma = this.ia(ma);                 // LAC i
        case 0o10:
          this.lac = (this.lac & LINK) | mem[ma];
          return;
        case 0o03: ma = this.ia(ma);                 // DAC i
        case 0o02:
          mem[ma] = this.lac & DMASK;
          return;
        case 0o07: ma = this.ia(ma);                 // DZM i
        case 0o06:
          mem[ma] = 0;
          return;
        case 0o13: ma = this.ia(ma);                 // XOR i
        case 0o12:
          this.lac ^= mem[ma];
          return;
        case 0o15: ma = this.ia(ma);                 // ADD i
        case 0o14: {
          const lac = this.lac, mb = mem[ma];
          let t = (lac & DMASK) + mb;
          if (t > DMASK) t = (t + 1) & DMASK;
          if (((~lac ^ mb) & (lac ^ t)) & SIGN) this.lac = LINK | t;
          else this.lac = (lac & LINK) | t;
          return;
        }
        case 0o17: ma = this.ia(ma);                 // TAD i
        case 0o16:
          this.lac = (this.lac + mem[ma]) & LACMASK;
          return;
        case 0o23: ma = this.ia(ma);                 // ISZ i
        case 0o22: {
          const mb = (mem[ma] + 1) & DMASK;
          mem[ma] = mb;
          if (mb === 0) this.pc = (this.pc + 1) & AMASK;
          return;
        }
        case 0o25: ma = this.ia(ma);                 // AND i
        case 0o24:
          this.lac = (this.lac & LINK) | (this.lac & mem[ma]);
          return;
        case 0o27: ma = this.ia(ma);                 // SAD i
        case 0o26:
          if ((this.lac & DMASK) !== mem[ma]) this.pc = (this.pc + 1) & AMASK;
          return;
        case 0o21: ma = this.ia(ma);                 // XCT i
        case 0o20:
          if (++xct >= 32) { this.halt('XCT chain'); return; }
          ir = mem[ma];
          continue;
        case 0o01:                                   // CAL i
        case 0o00: {
          ma = 0o20;
          if (ir & 0o20000) ma = this.ia(ma);
          mem[ma] = ((this.lac & LINK) >> 1) | (this.pc & AMASK);
          this.pc = (ma + 1) & AMASK;
          return;
        }
        case 0o05: ma = this.ia(ma);                 // JMS i
        case 0o04:
          mem[ma] = ((this.lac & LINK) >> 1) | (this.pc & AMASK);
          this.pc = (ma + 1) & AMASK;
          return;
        case 0o31: ma = this.ia(ma);                 // JMP i
        case 0o30:
          this.pc = ma;
          return;
        case 0o37:                                   // LAW
          this.lac = (this.lac & LINK) | ir;
          return;
        case 0o36:
          this.opr(ir);
          return;
        case 0o32: case 0o33:
          this.eae(ir);
          return;
        case 0o34: {                                 // IOT
          if (ir & 0o10) this.lac &= LINK;
          const r = this.iot(ir, this.lac & DMASK);
          this.lac |= r & DMASK;
          if (r & 0x40000000) this.pc = (this.pc + 1) & AMASK;
          return;
        }
        default:                                     // 035: undefined on PDP-7
          this.halt('undefined instruction ' + ir.toString(8));
          return;
      }
    }
  }

  // indirect address with autoincrement in 010..017
  ia(ma) {
    let t;
    if ((ma & ~7) === 0o10) {
      t = (this.mem[ma] + 1) & DMASK;
      this.mem[ma] = t;
    } else t = this.mem[ma];
    return t & AMASK;
  }

  opr(ir) {
    let lac = this.lac;
    let skp = false;
    switch ((ir >> 6) & 0o17) {
      case 0o0: break;
      case 0o1: skp = (lac & SIGN) !== 0; break;
      case 0o2: skp = (lac & DMASK) === 0; break;
      case 0o3: skp = (lac & DMASK) === 0 || (lac & SIGN) !== 0; break;
      case 0o4: skp = lac >= LINK; break;
      case 0o5: skp = lac >= SIGN; break;
      case 0o6: skp = lac >= LINK || lac === 0; break;
      case 0o7: skp = lac >= SIGN || lac === 0; break;
      case 0o10: skp = true; break;
      case 0o11: skp = (lac & SIGN) === 0; break;
      case 0o12: skp = (lac & DMASK) !== 0; break;
      case 0o13: skp = (lac & DMASK) !== 0 && (lac & SIGN) === 0; break;
      case 0o14: skp = lac < LINK; break;
      case 0o15: skp = lac < SIGN; break;
      case 0o16: skp = lac < LINK && lac !== 0; break;
      case 0o17: skp = lac < SIGN && lac !== 0; break;
    }
    switch (((ir >> 9) & 0o14) | (ir & 3)) {
      case 0: break;
      case 1: lac ^= DMASK; break;
      case 2: lac ^= LINK; break;
      case 3: lac ^= LACMASK; break;
      case 4: lac &= DMASK; break;
      case 5: lac = (lac & DMASK) ^ DMASK; break;
      case 6: lac |= LINK; break;
      case 7: lac = (lac | LINK) ^ DMASK; break;
      case 8: lac &= LINK; break;
      case 9: lac |= DMASK; break;
      case 10: lac = (lac & LINK) ^ LINK; break;
      case 11: lac = (lac | DMASK) ^ LINK; break;
      case 12: lac = 0; break;
      case 13: lac = DMASK; break;
      case 14: lac = LINK; break;
      case 15: lac = LACMASK; break;
    }
    if (ir & 0o4) lac |= this.sr;                      // OAS
    switch (((ir >> 8) & 4) | ((ir >> 3) & 3)) {
      case 1: lac = ((lac << 1) | (lac >> 18)) & LACMASK; break;   // RAL
      case 2: lac = ((lac >> 1) | (lac << 18)) & LACMASK; break;   // RAR
      case 3: this.lac = lac; this.halt('undefined OPR (ral rar)'); return;
      case 5: lac = ((lac << 2) | (lac >> 17)) & LACMASK; break;   // RTL
      case 6: lac = ((lac >> 2) | (lac << 17)) & LACMASK; break;   // RTR
      case 7: this.lac = lac; this.halt('undefined OPR (rtl rtr)'); return;
    }
    this.lac = lac;
    if (ir & 0o40) this.halt('HLT');
    if (skp) this.pc = (this.pc + 1) & AMASK;
  }

  eae(ir) {
    let lac = this.lac, mq = this.mq;
    if (ir & 0o20000) lac = ((lac << 1) & LINK) | (lac & DMASK);
    if (ir & 0o10000) mq = 0;
    const eaeSign = ((ir & 0o4000) && (lac & SIGN)) ? LINK : 0;
    if (ir & 0o2000) mq = (mq | lac) & DMASK;
    else if (eaeSign) lac ^= DMASK;
    if (ir & 0o1000) lac &= LINK;
    const linkInit = lac & LINK;
    const fill = linkInit ? DMASK : 0;
    const esc = ir & 0o77;
    const mem = this.mem;
    let sc = this.sc;
    switch ((ir >> 6) & 7) {
      case 0:
        if (ir & 4) mq ^= DMASK;
        if (ir & 2) lac |= mq;
        if (ir & 1) lac |= (-sc) & 0o77;
        break;
      case 1: {                                        // multiply
        const mb = mem[this.pc];
        this.pc = (this.pc + 1) & AMASK;
        if (eaeSign) mq ^= DMASK;
        lac &= DMASK;
        sc = esc;
        do {
          if (mq & 1) lac += mb;
          mq = (mq >> 1) | ((lac & 1) << 17);
          lac >>= 1;
          sc = (sc - 1) & 0o77;
        } while (sc !== 0);
        if (eaeSign ^ linkInit) { lac ^= DMASK; mq ^= DMASK; }
        break;
      }
      case 3: {                                        // divide
        const mb = mem[this.pc];
        this.pc = (this.pc + 1) & AMASK;
        if (eaeSign) mq ^= DMASK;
        if ((lac & DMASK) >= mb) {
          lac = (lac - mb) | LINK;
          break;
        }
        lac &= DMASK;
        let t = 0;
        sc = esc;
        do {
          if (t) lac = (lac + mb) & LACMASK;
          else lac = (lac - mb) & LACMASK;
          t = (lac >> 18) & 1;
          if (sc > 1) lac = ((lac << 1) | (mq >> 17)) & LACMASK;
          mq = ((mq << 1) | (t ^ 1)) & DMASK;
          sc = (sc - 1) & 0o77;
        } while (sc !== 0);
        if (t) lac = (lac + mb) & LACMASK;
        if (eaeSign) lac ^= DMASK;
        if (eaeSign ^ linkInit) mq ^= DMASK;
        break;
      }
      case 4: {                                        // normalize
        sc = esc;
        while ((lac & SIGN) === ((lac << 1) & SIGN)) {
          lac = (lac << 1) | ((mq >> 17) & 1);
          mq = (mq << 1) | (linkInit >> 18);
          sc = (sc - 1) & 0o77;
          if (sc === 0) break;
        }
        lac = linkInit | (lac & DMASK);
        mq &= DMASK;
        sc &= 0o77;
        break;
      }
      case 5:                                          // long right shift
        if (esc < 18) {
          mq = ((lac << (18 - esc)) | (mq >> esc)) & DMASK;
          lac = ((fill << (18 - esc)) | (lac >> esc)) & LACMASK;
        } else {
          if (esc < 36) mq = ((fill << (36 - esc)) | (lac >> (esc - 18))) & DMASK;
          else mq = fill;
          lac = linkInit | fill;
        }
        sc = 0;
        break;
      case 6:                                          // long left shift
        if (esc < 18) {
          lac = linkInit | (((lac << esc) | (mq >> (18 - esc))) & DMASK);
          mq = ((mq << esc) | (fill >> (18 - esc))) & DMASK;
        } else {
          if (esc < 36) lac = linkInit | (((mq << (esc - 18)) | (fill >> (36 - esc))) & DMASK);
          else lac = linkInit | fill;
          mq = fill;
        }
        sc = 0;
        break;
      case 7:                                          // AC left shift
        if (esc < 18) lac = linkInit | (((lac << esc) | (fill >> (18 - esc))) & DMASK);
        else lac = linkInit | fill;
        sc = 0;
        break;
    }
    this.lac = lac; this.mq = mq; this.sc = sc;
  }

  // ---- debugging ----------------------------------------------------------

  dumpHistory(count = 40) {
    const lines = [];
    for (let i = HIST - count; i < HIST; i++) {
      const p = ((this.histPos / 3 + i) % HIST) * 3;
      lines.push(
        `${this.hist[p].toString(8).padStart(5, '0')}  ${this.hist[p + 1].toString(8).padStart(6, '0')}  LAC=${this.hist[p + 2].toString(8).padStart(7, '0')}`);
    }
    return lines.join('\n');
  }

  state() {
    return `PC=${this.pc.toString(8)} AC=${(this.lac & DMASK).toString(8)} L=${this.lac >> 18} MQ=${this.mq.toString(8)} ion=${this.ion} icount=${this.icount}`;
  }
}
