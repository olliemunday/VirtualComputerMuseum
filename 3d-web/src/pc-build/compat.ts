// Compatibility rules for a build. 86Box does not refuse a bad config, it quietly substitutes (config.c skips a CPU
// family the machine can't take, clamps mem_size to the machine's range, drops a card with no bus), so the picker
// must catch these up front. Each problem names the part kinds it involves; checkPart() tries a part in a build and
// returns the problems that involve that kind, validateBuild() returns all of them.
// The CPU rule follows cpu.c cpu_is_eligible(): package (Socket 3 boards also take Socket 1 CPUs), bus speed =
// rspeed / multi within the machine's min/max bus (0.84 MHz tolerance), voltage within 0.1 V, multiplier limits.

import { type Build, type BoardPart, type Bus, type CardKind, type PartKind, CARD_KINDS, cardPart, catalog, findPart, getPart } from './types';

export interface Problem { kinds: PartKind[]; reason: string }
export interface CheckResult { ok: boolean; reasons: string[]; notes: string[] }

const BUS_TOL = 840907;
const MAX_CHS_SECTORS = 1024 * 255 * 63;   // 8.4 GB: the most INT 13h can address without the extensions

function cardFits(bus: Bus, slotBuses: Bus[]): boolean {
  return bus === 'isa8' ? slotBuses.includes('isa8') || slotBuses.includes('isa16') : slotBuses.includes(bus);
}

// Places the build's cards in the board's slots, the most constrained first; an 8-bit card prefers an 8-bit slot.
// Returns card kind -> slot id, or null for a card that found no slot.
export function assignSlots(build: Build): Partial<Record<CardKind, string | null>> {
  const board = findPart('board', build.board);
  const kase = findPart('case', build.case);
  const out: Partial<Record<CardKind, string | null>> = {};
  if (!board) return out;
  const rank: Record<Bus, number> = { agp: 0, vlb: 0, pci: 1, isa16: 2, isa8: 3 };
  const cards = CARD_KINDS
    .map((kind) => ({ kind, bus: cardPart(build, kind)?.bus }))
    .filter((c): c is { kind: CardKind; bus: Bus } => !!c.bus)
    .sort((a, b) => rank[a.bus] - rank[b.bus]);
  const used = new Set<string>();
  for (const c of cards) {
    const free = board.slots.filter((s) => !used.has(s.id) && cardFits(c.bus, s.buses));
    // Keep shared ISA/VLB and 16-bit slots for cards that need them.
    // ...but first the opening whose case bracket is modelled for this kind of card (the Vionex's sound card bracket).
    const modelled = (slot: { opening: number }) => kase?.standIns.some((st) => st.kind === c.kind && st.opening === slot.opening) ? 0 : 1;
    free.sort((a, b) => modelled(a) - modelled(b) || a.buses.length - b.buses.length || (a.buses.includes('isa8') ? -1 : 0) - (b.buses.includes('isa8') ? -1 : 0));
    const slot = free[0];
    out[c.kind] = slot ? slot.id : null;
    if (slot) used.add(slot.id);
  }
  return out;
}

export function cpuProblem(board: BoardPart, cpuId: string): string | null {
  const cpu = getPart('cpu', cpuId), c = board.cpu;
  if (!c.sockets.includes(cpu.socket)) return `${cpu.name} (${cpu.socket}) does not fit the ${board.name} (${c.sockets.join('/')})`;
  const bus = cpu.cpu_speed / cpu.cpu_multi;
  const mhz = (n: number) => `${(n / 1e6).toFixed(1)} MHz`;
  if (c.minBus && bus < c.minBus - BUS_TOL) return `${cpu.name} needs a ${mhz(bus)} bus; the board runs ${mhz(c.minBus)}-${mhz(c.maxBus)}`;
  if (c.maxBus && bus > c.maxBus + BUS_TOL) return `${cpu.name} needs a ${mhz(bus)} bus; the board runs at most ${mhz(c.maxBus)}`;
  if (c.minVoltage && cpu.voltage < c.minVoltage - 100) return `${cpu.name} runs at ${cpu.voltage / 1000} V; the board supplies ${c.minVoltage / 1000}-${c.maxVoltage / 1000} V`;
  if (c.maxVoltage && cpu.voltage > c.maxVoltage + 100) return `${cpu.name} runs at ${cpu.voltage / 1000} V; the board supplies at most ${c.maxVoltage / 1000} V`;
  if (cpu.cpu_multi < c.minMulti) return `${cpu.name} needs a ${cpu.cpu_multi}x multiplier; the board's minimum is ${c.minMulti}x`;
  if (c.maxMulti && cpu.cpu_multi > c.maxMulti) return `${cpu.name} needs a ${cpu.cpu_multi}x multiplier; the board's maximum is ${c.maxMulti}x`;
  if (cpu.dynarec === 'required' && !board.dynarec) return `${cpu.name} needs the dynarec, which is off on this board${board.dynarecNote ? ` (${board.dynarecNote})` : ''}`;
  return null;
}

export function problems(build: Build): Problem[] {
  const out: Problem[] = [];
  const add = (kinds: PartKind[], reason: string) => out.push({ kinds, reason });
  const kase = findPart('case', build.case), board = findPart('board', build.board);
  if (!kase) add(['case'], 'no case');
  if (!board) { add(['board'], 'no board'); return out; }

  if (kase && !kase.formFactors.includes(board.formFactor))
    add(['case', 'board'], `the ${board.name} is ${board.formFactor}; the ${kase.name} takes ${kase.formFactors.join('/')}`);

  // Video: a card, or the board's built-in video (a hard disk is optional: it can boot from a floppy).
  if (!findPart('gpu', build.gpu) && !board.onboardVideo) add(['gpu'], `no video: the ${board.name} has no built-in video, so fit a video card`);

  // CPU
  if (!findPart('cpu', build.cpu)) add(['cpu'], 'no CPU');
  else { const p = cpuProblem(board, build.cpu); if (p) add(['cpu', 'board'], p); }

  // RAM
  const r = board.ram;
  build.ram.forEach((id, i) => {
    const part = findPart('ram', id);
    if (!part) return;
    if (i >= r.slots) add(['ram', 'board'], `the board has ${r.slots} RAM slots; slot ${i + 1} is not there`);
    else if (part.type !== r.type) add(['ram', 'board'], `${part.name} (${part.type}) does not fit the board's ${r.type} slots`);
  });
  const sizes = Array.from({ length: r.slots }, (_, i) => findPart('ram', build.ram[i])?.sizeKB ?? 0);
  const total = sizes.reduce((a, b) => a + b, 0);
  if (total === 0) add(['ram'], 'no RAM fitted');
  else {
    if (total < r.min) add(['ram', 'board'], `${total} KB is below the board's minimum of ${r.min} KB`);
    if (total > r.max) add(['ram', 'board'], `${total} KB is above the board's maximum of ${r.max} KB`);
    if (total % r.step) add(['ram', 'board'], `the board takes RAM in steps of ${r.step} KB (${total} KB fitted)`);
  }
  if (r.bank > 1) {
    for (let b = 0; b < r.slots; b += r.bank) {
      const bank = sizes.slice(b, b + r.bank);
      if (bank.some((s) => s) && !bank.every((s) => s === bank[0]))
        add(['ram', 'board'], `slots ${b + 1}-${b + r.bank} form a bank: fill them with ${r.bank} matching modules`);
    }
  }

  // Cards
  const slots = assignSlots(build);
  for (const kind of CARD_KINDS) {
    const part = cardPart(build, kind);
    if (!part) continue;
    const slotId = slots[kind];
    if (!slotId) {
      const any = board.slots.some((s) => cardFits(part.bus, s.buses));
      add([kind, 'board'], any ? `no free ${part.bus.toUpperCase()} slot left for the ${part.name}` : `the board has no ${part.bus.toUpperCase()} slot for the ${part.name}`);
    } else if (kase) {
      const opening = board.slots.find((s) => s.id === slotId)!.opening;
      if (!kase.openings.some((o) => o.n === opening)) add([kind, 'case'], `the ${kase.name} has no rear opening for slot ${slotId}`);
    }
  }

  // Hard disk
  const hdd = findPart('hdd', build.hdd);
  if (hdd) {
    if (!board.ide) add(['hdd', 'board'], `the ${board.name} has no IDE controller`);
    else {
      if (hdd.heads > 16 || hdd.sectors > 63 || hdd.cylinders > 16383) add(['hdd'], `${hdd.name}: not a valid IDE geometry`);
      const sectors = hdd.cylinders * hdd.heads * hdd.sectors;
      if (!board.hddBios.lba && hdd.cylinders > 1024)
        add(['hdd', 'board'], `${hdd.name} has ${hdd.cylinders} cylinders; this BIOS has no LBA mode and stops at 1024 (504 MB)`);
      else if (!board.hddBios.int13ext && sectors > MAX_CHS_SECTORS)
        add(['hdd', 'board'], `${hdd.name} is over 8.4 GB; this BIOS has no INT 13h extensions`);
    }
  }

  // Drive bays: a 3.5" drive also fits a 5.25" bay.
  if (kase) {
    const drives = [...build.fdd.map((id) => findPart('fdd', id)), findPart('cdrom', build.cdrom)].filter((d) => !!d);
    const need525 = drives.filter((d) => d.size === '525').length, need35 = drives.length - need525;
    const bays525 = kase.bays.filter((b) => b.size === '525').length, bays35 = kase.bays.length - bays525;
    if (need525 > bays525) add(['fdd', 'cdrom', 'case'], `${need525} 5.25" drives but the ${kase.name} has ${bays525} 5.25" bays`);
    else if (need35 > bays35 + bays525 - need525) add(['fdd', 'cdrom', 'case'], `not enough drive bays in the ${kase.name}`);
  }
  return out;
}

// Non-blocking facts the user should know about a working build.
export function notes(build: Build): string[] {
  const out: string[] = [];
  const board = findPart('board', build.board), hdd = findPart('hdd', build.hdd);
  if (board && hdd && board.ide && !board.hddBios.int13ext)
    out.push('This BIOS has no INT 13h extensions: partition with a CHS type (FAT16, or FAT32 type 0x0B), not an LBA type (0x0C/0x0E).');
  if (board && !board.defaultNvr && board.nvrName)
    out.push('The board starts with a blank CMOS ("CMOS checksum error"): enter setup and auto-detect the hard disk.');
  return out;
}

export function validateBuild(build: Build): CheckResult {
  const reasons = problems(build).map((p) => p.reason);
  return { ok: reasons.length === 0, reasons, notes: notes(build) };
}

// Would this part work in this build? `slot` is the RAM slot or floppy drive index for those kinds.
export function checkPart(build: Build, kind: PartKind, partId: string | null, slot = 0): CheckResult {
  const b: Build = { ...build, ram: [...build.ram], fdd: [...build.fdd] };
  if (kind === 'ram') {
    const board = findPart('board', b.board);
    if (board && b.ram.length < board.ram.slots) b.ram.length = board.ram.slots;
    for (let i = 0; i < b.ram.length; i++) b.ram[i] ??= null;
    b.ram[slot] = partId;
  } else if (kind === 'fdd') b.fdd[slot] = partId;
  else (b as unknown as Record<string, string | null>)[kind] = partId;
  const all = problems(b).filter((p) => p.kinds.includes(kind));
  // While the RAM slots are being filled one by one, an incomplete total is not this module's fault.
  const reasons = all.filter((p) => !(kind === 'ram' && /below the board's minimum|steps of|form a bank|no RAM/.test(p.reason))).map((p) => p.reason);
  return { ok: reasons.length === 0, reasons, notes: [] };
}

// All parts of a kind with their result for this build, for the picker's dropdowns.
export function partOptions(build: Build, kind: PartKind, slot = 0) {
  return catalog[kind].map((p) => ({ part: p, ...checkPart(build, kind, p.id, slot) }));
}
