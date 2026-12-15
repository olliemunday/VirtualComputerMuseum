// Types for the PC parts catalog (catalog.json) and for a user's build (the part chosen for each slot).
// 86Box names in the catalog are copied from external-sources/86Box/src; the comments on each field say where.
// A model is a GLB in public/, or null for a part that changes only the config ("no model yet" in the picker).

import catalogJson from './catalog.json';

// A file 86Box opens: `path` as 86Box asks for it (roms/... or nvr/...), `file` its flat name in
// vms/pc-parts/files/, `source` where package-pc-parts.sh copies it from (ROMs: under external-sources/86boxroms/;
// NVRAM: relative to the repository root).
export interface PartFile { path: string; file: string; source: string }

// A device's own config section, written as `[section]` then `key = value` in this order.
export interface DeviceSection { section: string; keys: Record<string, string | number> }

export type FormFactor = 'babyat' | 'atx';
export type Bus = 'isa8' | 'isa16' | 'vlb' | 'pci' | 'agp';
export type BaySize = '35' | '525';

export interface CasePart {
  id: string; name: string; model: string | null;
  formFactors: FormFactor[];
  boardMount: string | null;            // empty the board attaches to
  bays: { id: string; size: BaySize; mount: string | null; blank: string | null }[];   // blank: cover hidden when a drive is fitted
  hddMount?: string | null;             // the case's own internal hard disk bay; without one the drive takes a free front bay
  openings: { n: number; nodes: string[] }[];   // rear slot openings; nodes are the bracket objects a card replaces
  // Openings whose blank bracket is modelled as a card's (a VGA connector, a sound card's jacks): `nodes` are the
  // connectors on it. A card of that kind prefers the opening (compat.ts assignSlots); with no model it keeps the
  // modelled bracket as its own, with a model it replaces bracket and connectors; with no such card there the
  // connectors are hidden and the bracket is a plain blank (assemble.ts).
  standIns: { opening: number; kind: CardKind; nodes: string[] }[];
  // How its cover comes off (case-cover.ts CaseCoverSpec); without one, the machine entry's cover is used.
  cover?: { node: string; screws?: string[]; aside?: [number, number, number]; slide?: number; turn?: number; alsoOpens?: string[] };
}

export interface BoardSlot {
  id: string;
  buses: Bus[];                         // a shared ISA/VLB slot lists both and takes one card
  mounts: Partial<Record<Bus, string>>; // empty the card attaches to, per bus
  opening: number;                      // the case's rear opening (CasePart.openings[].n) this slot lines up with
}

export interface BoardPart {
  id: string; name: string; model: string | null;
  formFactor: FormFactor;
  machine: string;                      // machine_table.c .internal_name
  device: DeviceSection | null;         // machine device config (its .name and CONFIG_BIOS variant), or none
  nvrName: string | null;               // what 86Box writes under nvr/: the bios variant's name if there is one, else the machine's
  defaultNvr: PartFile | null;          // CMOS shipped with the board; null = the BIOS starts with a checksum error
  roms: PartFile[];
  cpu: {                                // machine_table.c .cpu, checked as cpu.c cpu_is_eligible() does
    sockets: string[]; mount: string | null;
    minBus: number; maxBus: number; minVoltage: number; maxVoltage: number; minMulti: number; maxMulti: number;
  };
  ram: { type: string; slots: number; bank: number; min: number; max: number; step: number; mounts: (string | null)[] };   // KB, from .ram
  slots: BoardSlot[];
  dynarec: boolean;                     // whether the browser build's dynarec may be used on this board
  dynarecNote?: string;
  ide: boolean;                         // onboard IDE (MACHINE_IDE_DUAL); without it no hard disk can be fitted
  onboardVideo?: string | null;         // built-in video's name (MACHINE_VIDEO; gfxcard = internal), used with no card
  hddBios: { lba: boolean; int13ext: boolean };   // lba false: 1024 cylinders / 504 MB; int13ext false: 8.4 GB
  input: { keyboard_type: string; mouse_type: string };
}

export interface CpuPart {
  id: string; name: string; model: string | null;
  socket: string;
  cpu_family: string;                   // cpu_table.c family .internal_name
  cpu_speed: number;                    // .rspeed
  cpu_multi: number;                    // .multi
  fpu_type: string;
  voltage: number;                      // .voltage (mV)
  dynarec: 'none' | 'supported' | 'required';   // CPU_SUPPORTS_DYNAREC / CPU_REQUIRES_DYNAREC
}

export interface RamPart { id: string; name: string; model: string | null; type: string; sizeKB: number }

export interface GpuPart {
  id: string; name: string; model: string | null;
  bus: Bus;
  gfxcard: string;                      // video device .internal_name
  device: DeviceSection | null;         // `[<device .name> #1]`
  roms: PartFile[];
}

export type CardKind = 'gpu' | 'sound' | 'modem';
export const CARD_KINDS: CardKind[] = ['gpu', 'sound', 'modem'];

// A modem card: a Hayes modem (86Box char_modem) on serial port `com`. Its PPP/TCP side is the host's job (desktop app).
export interface ModemPart { id: string; name: string; model: string | null; bus: Bus; com: number }

export interface SoundPart { id: string; name: string; model: string | null; bus: Bus; sndcard: string }

export interface HddPart {
  id: string; name: string; model: string | null;
  cylinders: number; heads: number; sectors: number;
  speed: string;                        // hdd.c speed preset .internal_name
}

export interface FddPart { id: string; name: string; model: string | null; type: string; size: BaySize }   // fdd.c drive type

export interface CdromPart { id: string; name: string; model: string | null; type: string; speed: number; bus: string; size: BaySize }

export interface Catalog {
  case: CasePart[]; board: BoardPart[]; cpu: CpuPart[]; ram: RamPart[];
  gpu: GpuPart[]; sound: SoundPart[]; modem: ModemPart[]; hdd: HddPart[]; fdd: FddPart[]; cdrom: CdromPart[];
}

export type PartKind = keyof Catalog;
export type PartOf<K extends PartKind> = Catalog[K][number];

// One custom PC. ram has one entry per board RAM slot (null = empty); fdd[0] is drive A:, fdd[1] drive B:.
export interface Build {
  buildId: string;
  case: string;
  board: string;
  cpu: string;
  ram: (string | null)[];
  gpu: string | null;
  sound: string | null;
  modem?: string | null;               // absent in builds saved before modems existed
  hdd: string | null;
  /** Library disk image (media item id, kind hdd, made by the app) used as the hard disk; null = the PC's own blank disk. */
  hddImage?: string | null;
  cdrom: string | null;
  fdd: [string | null, string | null];
}

export const catalog = catalogJson as unknown as Catalog;

export function findPart<K extends PartKind>(kind: K, id: string | null | undefined): PartOf<K> | undefined {
  if (!id) return undefined;
  return (catalog[kind] as PartOf<K>[]).find((p) => p.id === id);
}

/** The part in a card slot (video, sound or modem), whatever its kind. */
export function cardPart(build: Build, kind: CardKind): { id: string; name: string; model: string | null; bus: Bus } | undefined {
  return findPart(kind, build[kind] ?? null) as { id: string; name: string; model: string | null; bus: Bus } | undefined;
}

export function getPart<K extends PartKind>(kind: K, id: string): PartOf<K> {
  const p = findPart(kind, id);
  if (!p) throw new Error(`unknown ${kind} part: ${id}`);
  return p;
}
