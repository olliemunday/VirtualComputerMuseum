// Builds the custom tower's 3D model from a Build: the case GLB, the board at the case's Mount_Board, the CPU, SIMMs
// and cards at the board's Mount_* empties, and drives (the hard drive too, set back behind a blank) at the case's bay mounts. Each part's GLB has its root at
// the origin, so it is added to its mount with an identity transform (add(), not attach(): the mount carries the
// placement). That reproduces the merged pc-tower-3.glb exactly.
//
// The case keeps every slot bracket and bay blank; an occupied rear opening loses its bracket nodes (a card with no
// model too: the Decisions say a card always takes its bracket out; except a model-less card in an opening whose
// bracket the case models for that kind of card, CasePart.standIns, which keeps it), stand-in connectors show only
// with such a card, and a bay blank goes once a drive *model* is placed there (a model-less drive keeps its blank, so
// the front has no hole). Hidden nodes are taken out of the scene graph, not made invisible, because three's
// Raycaster still hits invisible objects (the 3.5" blank sits just in front of the floppy's eject button).
//
// Node names are kept (case-cover.ts, power.ts and main.ts look nodes up by userData.name ?? name). The SIMMs are
// renamed per slot as in pc-tower-3.glb (SIMM16_* -> SIMM1_16MB_*, SIMM2_16MB_*), so two modules don't share names.
//
// update(build) swaps only what changed. A case whose GLB differs from the loaded one can't be swapped in place:
// update() then resolves 'rebuild' and the caller makes a new tower.

import * as THREE from 'three';
import { type Build, type CardKind, type PartKind, CARD_KINDS, cardPart, catalog, findPart } from './types';
import { assignSlots } from './compat';
import type { SlotPart } from '../media/drive-parts';
import { CDROM_LABEL, CDROM_SLOT_ID, fddLabel, fddSlotId } from './media-slots';

export type Loader = (file: string) => Promise<THREE.Object3D>;

export type Tower = {
  /** The case's scene: the model main.ts mounts. */
  readonly root: THREE.Object3D;
  /** The case GLB this tower was built from. */
  readonly caseFile: string;
  /** Bring the parts in line with `build`. 'rebuild' when the case itself must change (make a new tower). */
  update(build: Build): Promise<'ok' | 'rebuild'>;
  /** The floppy drive model fitted as drive `i` (0 = A:, 1 = B:), or null. */
  drive(i: number): THREE.Object3D | null;
  /** The CD-ROM drive model fitted (`part:cdrom:<bay>`), or null. */
  cdrom(): THREE.Object3D | null;
  /** Called after any part is added or removed (for shadows, reflections and click targets). */
  onChange(cb: () => void): void;
};

/** Find a node by its original name (three turns spaces into underscores; the original stays in userData.name). */
export function named(root: THREE.Object3D, name: string): THREE.Object3D | undefined {
  const alt = name.replace(/\s/g, '_');
  let found: THREE.Object3D | undefined;
  root.traverse((o) => {
    if (found) return;
    const n = (o.userData?.name as string | undefined) ?? o.name;
    if (n === name || o.name === name || o.name === alt) found = o;
  });
  return found;
}

/** The case GLB for a build: its own, else (a case with no model yet) the first case that has one. */
export function caseFileFor(build: Build): string {
  const own = findPart('case', build.case)?.model;
  if (own) return own;
  return catalog.case.find((c) => c.model)!.model!;
}

// offset: the part's position in its mount's frame (glTF Y-up, metres); default the mount itself.
type Want = { file: string; parent: 'case' | 'board'; mount: string; offset?: [number, number, number]; rename?: (o: THREE.Object3D) => void };

// A hard drive sits in a 3.5" bay behind the bay's blank cover: 20 mm back from a front-panel drive's position, so
// its front is flush with the drive cage's front edge (Mount_Bay* puts a 148 mm drive flush with the bezel).
const HDD_SETBACK = 0.02;
// cd-drive-1.glb's origin is its centre but its bezel is 95.7 mm ahead of it; bay faces sit 74 mm ahead of the mount.
const CDROM_SETBACK = 0.0217;

// Where each part goes for this build, keyed by role ('board', 'cpu', 'ram0', 'gpu', 'fdd0', 'cdrom', ...).
function plan(build: Build): { wants: Map<string, Want>; hide: Set<string> } {
  const wants = new Map<string, Want>();
  const hide = new Set<string>();
  const kase = findPart('case', build.case) ?? catalog.case.find((c) => c.model)!;
  const board = findPart('board', build.board);
  if (board?.model && kase.boardMount) wants.set('board', { file: board.model, parent: 'case', mount: kase.boardMount });
  const onBoard = !!wants.get('board');
  if (board && onBoard) {
    const cpu = findPart('cpu', build.cpu);
    if (cpu?.model && board.cpu.mount) wants.set('cpu', { file: cpu.model, parent: 'board', mount: board.cpu.mount });
    build.ram.forEach((id, i) => {
      const ram = findPart('ram', id), mount = board.ram.mounts[i];
      if (!ram?.model || !mount || i >= board.ram.slots) return;
      const mb = Math.round(ram.sizeKB / 1024);
      wants.set(`ram${i}:${ram.id}`, { file: ram.model, parent: 'board', mount, rename: (o) => renameSimm(o, i + 1, mb) });
    });
  }
  const cardAt = new Map<number, { kind: CardKind; modelled: boolean }>();
  // Cards: their slot's mount for the card's bus; the rear opening's bracket comes out (see standIns above).
  if (board) {
    const slots = assignSlots(build);
    for (const kind of CARD_KINDS) {
      const part = cardPart(build, kind);
      const slotId = slots[kind];
      if (!part || !slotId) continue;
      const slot = board.slots.find((s) => s.id === slotId)!;
      cardAt.set(slot.opening, { kind, modelled: !!part.model });
      // A model-less card in an opening whose bracket is modelled for its kind keeps that bracket as its own.
      const own = kase.standIns.some((st) => st.opening === slot.opening && st.kind === kind);
      if (part.model || !own) for (const n of kase.openings.find((o) => o.n === slot.opening)?.nodes ?? []) hide.add(n);
      const mount = slot.mounts[part.bus];
      if (part.model && mount && onBoard) wants.set(`${kind}:${slotId}`, { file: part.model, parent: 'board', mount });
    }
  }
  // Stand-in connectors stay only with a model-less card of their kind in their opening.
  for (const st of kase.standIns) {
    const c = cardAt.get(st.opening);
    if (!c || c.kind !== st.kind || c.modelled) for (const n of st.nodes) hide.add(n);
  }
  // Drives: a 5.25" drive (or the CD-ROM) in a 5.25" bay; a 3.5" drive in a 3.5" bay, else a spare 5.25" one.
  const free = [...kase.bays];
  const take = (size: '35' | '525') => {
    let i = free.findIndex((b) => b.size === size);
    if (i < 0 && size === '35') i = free.findIndex((b) => b.size === '525');
    return i < 0 ? undefined : free.splice(i, 1)[0];
  };
  const drives: { role: string; kind: PartKind; id: string | null }[] = [
    { role: 'cdrom', kind: 'cdrom', id: build.cdrom },
    ...build.fdd.map((id, i) => ({ role: `fdd${i}`, kind: 'fdd' as PartKind, id })),
  ];
  // 5.25" drives choose first, so a 3.5" drive doesn't take the only 5.25" bay.
  const sizeOf = (d: (typeof drives)[number]) => (findPart(d.kind as 'fdd' | 'cdrom', d.id) as { size?: string } | undefined)?.size;
  for (const d of [...drives.filter((d) => sizeOf(d) === '525'), ...drives.filter((d) => sizeOf(d) === '35')]) {
    const part = findPart(d.kind as 'fdd' | 'cdrom', d.id);
    if (!part) continue;
    const bay = take(part.size);
    if (!bay || !bay.mount || !part.model) continue;
    wants.set(`${d.role}:${bay.id}`, { file: part.model, parent: 'case', mount: bay.mount, offset: d.kind === 'cdrom' ? [0, 0, -CDROM_SETBACK] : undefined });
    if (bay.blank) hide.add(bay.blank);
  }
  // The hard drive goes in the case's internal bay if it has one (CasePart.hddMount); else it takes a bay the
  // front-panel drives left free, and keeps that bay's blank cover.
  const hdd = findPart('hdd', build.hdd);
  if (hdd?.model) {
    if (kase.hddMount) wants.set('hdd:internal', { file: hdd.model, parent: 'case', mount: kase.hddMount });
    else {
      const bay = take('35');
      if (bay?.mount) wants.set(`hdd:${bay.id}`, { file: hdd.model, parent: 'case', mount: bay.mount, offset: [0, 0, -HDD_SETBACK] });
    }
  }
  return { wants, hide };
}

function renameSimm(root: THREE.Object3D, slot: number, mb: number) {
  root.traverse((o) => {
    const fix = (s: string) => s.replace(/^SIMM\d*_(?:\d+MB_)?/, `SIMM${slot}_${mb}MB_`);
    if (o.name.startsWith('SIMM')) o.name = fix(o.name);
    if (typeof o.userData?.name === 'string' && o.userData.name.startsWith('SIMM')) o.userData.name = fix(o.userData.name);
  });
}

function shadows(o: THREE.Object3D) {
  o.traverse((n) => { const m = n as THREE.Mesh; if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } });
}

export async function assembleTower(build: Build, load: Loader): Promise<Tower> {
  const caseFile = caseFileFor(build);
  const root = await load(caseFile);
  // Each GLB is downloaded once per tower; every use is a clone sharing its geometry and materials.
  const templates = new Map<string, Promise<THREE.Object3D>>();
  const part = (file: string) => {
    let t = templates.get(file);
    if (!t) { t = load(file); templates.set(file, t); }
    return t.then((o) => o.clone(true));
  };
  // Every node any build may hide, with the parent to put it back under.
  const hideable = new Map<string, { node: THREE.Object3D; parent: THREE.Object3D }>();
  for (const c of catalog.case) {
    for (const n of [...c.openings.flatMap((o) => o.nodes), ...c.bays.map((b) => b.blank), ...c.standIns.flatMap((st) => st.nodes)]) {
      if (!n || hideable.has(n)) continue;
      const node = named(root, n);
      if (node?.parent) hideable.set(n, { node, parent: node.parent });
    }
  }
  const placed = new Map<string, { obj: THREE.Object3D; want: Want }>();
  const listeners: (() => void)[] = [];
  let chain: Promise<unknown> = Promise.resolve();
  let latest = build;

  const sameWant = (a: Want, b: Want) => a.file === b.file && a.parent === b.parent && a.mount === b.mount;

  async function apply(b: Build): Promise<'ok' | 'rebuild'> {
    if (caseFileFor(b) !== caseFile) return 'rebuild';
    const { wants, hide } = plan(b);
    let changed = false;
    // Remove what no longer matches (a board change takes everything on the board with it).
    const boardOut = placed.has('board') && (!wants.has('board') || !sameWant(placed.get('board')!.want, wants.get('board')!));
    for (const [role, p] of [...placed]) {
      const w = wants.get(role);
      if (w && sameWant(w, p.want) && !(boardOut && p.want.parent === 'board')) continue;
      p.obj.removeFromParent();
      placed.delete(role);
      changed = true;
    }
    // Board first, then what goes on it.
    const order = [...wants].sort((x, y) => (x[0] === 'board' ? -1 : y[0] === 'board' ? 1 : 0));
    for (const [role, w] of order) {
      if (placed.has(role)) continue;
      const host = w.parent === 'case' ? root : placed.get('board')?.obj;
      const mount = host && named(host, w.mount);
      if (!mount) { console.warn(`pc-build: no mount ${w.mount} for ${role}`); continue; }
      let obj: THREE.Object3D;
      try { obj = await part(w.file); } catch (e) { console.error(`pc-build: could not load ${w.file}`, e); continue; }
      if (b !== latest) return 'ok';   // a newer build came in meanwhile; it will be applied next
      // The GLB's scene is a group at the origin: its children keep their names; the group is the part's handle.
      obj.name = `part:${role}`;
      w.rename?.(obj);
      shadows(obj);
      if (w.offset) obj.position.fromArray(w.offset);
      mount.add(obj);
      placed.set(role, { obj, want: w });
      changed = true;
    }
    for (const [name, h] of hideable) {
      const out = hide.has(name);
      if (out && h.node.parent) { h.node.removeFromParent(); changed = true; }
      else if (!out && !h.node.parent) { h.parent.add(h.node); changed = true; }
    }
    root.updateMatrixWorld(true);
    if (changed) for (const cb of listeners) cb();
    return 'ok';
  }

  await apply(build);
  return {
    root,
    caseFile,
    update(b) {
      latest = b;
      const run = chain.then(() => (b === latest ? apply(b) : 'ok' as const));
      chain = run.catch(() => undefined);
      return run;
    },
    drive(i) {
      for (const [role, p] of placed) if (role.startsWith(`fdd${i}:`)) return p.obj;
      return null;
    },
    cdrom() {
      for (const [role, p] of placed) if (role.startsWith('cdrom:')) return p.obj;
      return null;
    },
    onChange(cb) { listeners.push(cb); },
  };
}

/**
 * cd-drive-1.glb's tray, in the drive's own frame (front +z, top +y; pc-build/cd-drive.ts slides it, media/drive-parts.ts
 * seats a disc on it): the disc well's centre [x, z] with the tray in (its 120 mm recess spans z -0.038..0.081, the
 * floor under the disc's rim is found by rays), and how far the tray comes out: 145 mm leaves the whole well, and a
 * disc on it, clear of the bezel (face at z 0.0957), with the tray's back end still 25 mm inside the drive.
 */
export const CD_TRAY = { node: 'Drive Tray', button: 'Eject Button', face: 'Drive Face', seatAt: [0, 0.0218] as [number, number], travel: 0.145, seconds: 1.2 };

/**
 * The 3D side of the custom PC's media slots (media/drive-parts.ts): a floppy 'slot' part per fitted floppy drive
 * model, on the drive's own node (`part:fdd<i>:<bay>`; its mouth comes from the drive's Shutter / Bezel), and a 'tray'
 * part on the fitted CD-ROM drive (`part:cdrom:<bay>`; its tray slides out along the drive's +z, CD_TRAY). Only 3.5"
 * floppy drives: the 5.25" slot (pc-build/media-slots.ts) has no drive model or animation yet.
 */
export function towerSlots(build: Build, tower: Tower): SlotPart[] {
  const out: SlotPart[] = [];
  build.fdd.forEach((id, i) => {
    const part = findPart('fdd', id), node = tower.drive(i);
    if (!part || part.size !== '35' || !node) return;
    out.push({ slot: fddSlotId(i), part: 'slot', label: fddLabel(i), properName: true, node: node.name });
  });
  const cd = tower.cdrom();
  if (findPart('cdrom', build.cdrom) && cd) {
    out.push({ slot: CDROM_SLOT_ID, part: 'tray', label: CDROM_LABEL, node: cd.name, tray: CD_TRAY.node, aim: [CD_TRAY.node, CD_TRAY.face],
      seatAt: CD_TRAY.seatAt, direction: [0, 0, 1], travel: CD_TRAY.travel, seconds: CD_TRAY.seconds, byHand: true });
  }
  return out;
}
