// Media items in the 3D scene (docs/media-plan.md "Scene interaction"): library items on the table (media/item.ts
// accessories), put into a machine's drives by hand (media/drive-parts.ts), and kept in step with the slot state
// (media/slots.ts), which stays the one source of truth for what is in which drive:
//  - recorded in this machine's slot  -> the item lies on the tray, in the drive (spawned there if not on the table);
//  - no longer recorded (Put Away, eject, refused) -> it comes out on the open tray, to be taken;
//  - recorded in another machine      -> not on this table.
// So the panel's Insert/Eject, the guest's Put Away, a drop from the hand and a reload all go one way.
// A floppy drive ('slot' part) has no tray: the item slides into the mouth and out of sight, an eject slides it half
// out, and it can go in while the machine is off (recorded; it is in the drive at power on).
//
// Putting in: hold an item and point at a drive. A drive that takes it glows green ("Click to put ... in"), one that
// does not says why ("Does not fit", "Turn on ...", "There is something in ..."). A click: the tray comes out (unless
// the VM has it out already), the item goes onto it, the tray goes in, then slots.insert. A drive the VM refuses
// (media_rejected) puts it back out on the tray with the reason. Taking an item off a tray the page opened closes
// the tray again; a tray pushed in with an item on it puts the item in. A tray worked by hand (`byHand`: the custom
// PC's CD-ROM) takes an item with the machine off too, as a floppy drive does (recorded; in at power on).
//
// Kept across reloads: what is in a drive (slots.ts), and the items on each machine's table (positions, here:
// localStorage computeum-media-scene, a list of ids per machine; accessories themselves keep nothing).
import * as THREE from 'three';
import { whenRegistered, type Accessories } from '../accessories';
import type { AccessoryTarget, IntoTarget } from '../accessories/types';
import { easeInOut, tweenTo } from '../accessories/anim';
import type { OpticalDrive } from '../optical-drive';
import type { SlideDriveSpec } from '../slide-drive';
import { onVmMedia, type Vm } from '../vm/host';
import type { VmDefinition } from '../vms';
import { findDriveParts, partName, type DrivePart, type SlotPart } from './drive-parts';
import { mediaAccessory, mediaAccessoryId, mediaHasModel, type MediaHooks, type MediaInstance } from './item';
import { kindDef, kindLabel } from './kinds';
import { library } from './library';
import { itemAcceptors, itemHomes, sceneChanged, setSceneSpawner } from './scene-hook';
import { slots } from './slots';
import { isTemplateId, sweepOrphans, unbindItem } from '../package/media';
import type { MediaItem } from './types';

/** What the scene needs of the machine on show (main.ts activate). */
export type MediaStage = {
  machineId: string;
  machineName: string;
  model: THREE.Object3D;
  slots?: SlotPart[];
  slideDrive?: SlideDriveSpec;
  drive?: OpticalDrive | null;
  vm(): Vm | undefined;
  /** The VM's slots (and the id its slot state is kept under), also while it is off. */
  vmDef?: Pick<VmDefinition, 'id' | 'name' | 'slots'>;
  /** Built-in package ids for the table the first time this machine is shown (Machine.table). */
  table?: string[];
};

const KEY = 'computeum-media-scene';
type SavedItem = { id: string; x?: number; z?: number; yaw?: number };
type Saved = Record<string, SavedItem[]>;
function loadSaved(): Saved {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? '{}') as unknown;
    if (!v || typeof v !== 'object' || Array.isArray(v)) return {};
    const out: Saved = {};
    for (const [machine, list] of Object.entries(v as Record<string, unknown>)) {
      if (!Array.isArray(list)) continue;
      out[machine] = (list as SavedItem[]).filter((e) => e && typeof e.id === 'string' && !isTemplateId(e.id))
        // An object saved before each copy had its own key (one per package): it comes back as a copy of its own, fresh.
        .map((e) => (e.id.startsWith('pkg:') && !e.id.includes('#') ? { ...e, id: `${e.id}#old` } : e));
    }
    return out;
  } catch { return {}; }
}
/** Every id kept on some machine's table (objects' keys and disks). */
const savedIds = () => new Set(Object.values(loadSaved()).flatMap((l) => l.map((e) => e.id)));
function storeSaved(s: Saved) { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* private window */ } }

const coarse = () => matchMedia('(pointer: coarse)').matches;
const verb = () => (coarse() ? 'Tap' : 'Click');
const EJECT_SETTLE_MS = 400;   // the VM's tray event and its ejected event arrive close together: wait for both
const SLIDE_SECONDS = 0.55;    // a floppy sliding into or out of its drive
const isSlot = (p: DrivePart | undefined) => p?.spec.part === 'slot';

export function initMediaScene(acc: Accessories) {
  let bound: (MediaStage & { parts: DrivePart[] }) | null = null;
  let restoring = false;
  /** Objects of this table that could not be brought back (their package not loaded, its file needs access again): kept in the saved list for next time. */
  let missed: SavedItem[] = [];
  const spawning = new Set<string>();
  const notify = sceneChanged;

  const insts = (): MediaInstance[] => acc.list.filter((a) => a.def.id.startsWith('media:')).map((a) => a.instance as MediaInstance);
  const instOf = (id: string) => insts().find((i) => i.media.item.id === id);
  const vmOn = () => { const vm = bound?.vm(); return vm && vm.status === 'running' ? vm : undefined; };
  const slotSpec = (p: DrivePart) => bound?.vmDef?.slots?.find((s) => s.id === p.spec.slot);
  const recorded = (p: DrivePart) => { const id = bound?.vmDef?.id; return id ? slots.list().find((r) => r.vmId === id && r.slot === p.spec.slot) : undefined; };
  /** The VM has the tray out (its own state, not the page's animation). */
  const vmTrayOpen = (p: DrivePart) => !!vmOn()?.mediaStatus(p.spec.slot)?.trayOpen;
  const toRoot = (inst: MediaInstance, world: THREE.Vector3) => world.clone().sub(inst.root.position);
  const notice = (text: string, ms?: number) => acc.notice(text, ms);

  // ---- Table persistence ----------------------------------------------------------------------------------------
  let saveTimer = 0;
  function save() {
    clearTimeout(saveTimer);
    if (!bound || restoring) return;
    const all = loadSaved(), here: SavedItem[] = [];
    for (const inst of insts()) {
      const m = inst.media;
      if (m.where === 'seated' || m.where === 'inserting') continue;   // (slots.ts keeps those)
      if (m.where === 'table') {
        const p = m.obj.getWorldPosition(new THREE.Vector3());
        here.push({ id: m.item.id, x: +p.x.toFixed(4), z: +p.z.toFixed(4), yaw: +m.yaw().toFixed(3) });
      } else here.push({ id: m.item.id });   // (in the hand, on a tray: a free spot next time)
    }
    // The machine's package objects (software boxes) stay too, each copy by its own key.
    for (const a of acc.list) {
      if (!a.def.id.startsWith('pkg:')) continue;
      // (Dragged and turned objects move their model inside the root, so measure the model.)
      const f = a.instance.body?.obj ?? a.instance.root, p = f.getWorldPosition(new THREE.Vector3());
      here.push({ id: a.key, x: +p.x.toFixed(4), z: +p.z.toFixed(4), yaw: +new THREE.Euler().setFromQuaternion(f.quaternion, 'YXZ').y.toFixed(3) });
    }
    for (const e of missed) if (!acc.has(e.id)) here.push(e);
    const ids = new Set(here.map((e) => e.id));
    for (const k of Object.keys(all)) all[k] = all[k].filter((e) => !ids.has(e.id));   // one physical item, one table
    all[bound.machineId] = here;
    for (const k of Object.keys(all)) if (!all[k].length) delete all[k];
    storeSaved(all);
  }
  const saveSoon = () => { clearTimeout(saveTimer); saveTimer = window.setTimeout(save, 600); };
  const sigs = new WeakMap<MediaInstance, string>();

  // ---- Hooks for each item --------------------------------------------------------------------------------------
  const hooks: MediaHooks = {
    packAway: (inst) => goHome(inst),
    canPackAway: (inst) => { const m = inst.media, home = itemHomes.get(m.item.id); return !!home && !!home.seat() && (m.where === 'hand' || m.where === 'table' || m.where === 'out'); },
    // A disk that belongs to an object (its box, or a case it was put in) has "Pack away" as its first entry; this takes
    // it off the table for good instead: it leaves the object (an object's own copy is then deleted; a disk of the
    // user's library stays in the library).
    actions: (inst) => {
      const m = inst.media;
      if (!itemHomes.has(m.item.id) || m.tl.busy || (m.where !== 'hand' && m.where !== 'table' && m.where !== 'out')) return [];
      return [{ label: `Remove ${m.item.name} from the table`, run: () => { m.ctx.letGo(inst.root); unbindItem(m.item.id); removeItem(m.item.id); sweepSoon(); } }];
    },
    target(inst): AccessoryTarget | null {
      const m = inst.media;
      if (m.tl.busy) return null;
      if (m.where === 'table') return { hint: `${verb()} to pick up ${m.item.name} · drag to move`, click: () => pickUp(inst), drag: m.obj, highlight: m.obj };
      if (m.where === 'out') return { hint: `${verb()} to take ${m.item.name} out`, click: () => pickUp(inst), highlight: m.obj };
      return null;
    },
    into: (item) => intoTargets(item),
    tick(inst) {
      const m = inst.media;
      // A swap (the panel put another disc in while this tray's disc was not in use): the old one comes out on the
      // tray while the new one is already in the drive. Show only the one on the tray until it is taken.
      // A floppy all the way in its drive is out of sight (behind the door flap), unless the slot stays open (a Mac's).
      const sp = bound?.parts[m.part];
      const hide = m.where === 'seated' && ((isSlot(sp) && !sp?.spec.showSeated) ||
        insts().some((x) => x !== inst && x.media.part === m.part && (x.media.where === 'out' || x.media.where === 'ejecting')));
      if (m.obj.visible === hide) { m.obj.visible = !hide; m.bump(); }
      // A floppy drive's eject button stands out while a disk is all the way in.
      const dp = m.part >= 0 ? bound?.parts[m.part] : undefined;
      if (dp && isSlot(dp) && m.where !== 'table' && m.where !== 'hand') {
        dp.disk?.(insts().some((x) => x.media.part === m.part && x.media.where === 'seated'));
      }
      if (!bound || m.tl.busy) return;
      if (m.where === 'out') {
        const p = bound.parts[m.part];
        if (p && !p.open) closedOn(inst, m.part);   // the tray went in with it on: it is in
      } else if (m.where === 'table') {
        const p = m.obj.getWorldPosition(new THREE.Vector3());
        const sig = `${p.x.toFixed(3)},${p.z.toFixed(3)},${m.yaw().toFixed(2)}`;
        if (sigs.get(inst) !== sig) { if (sigs.has(inst)) saveSoon(); sigs.set(inst, sig); }
      }
    },
  };

  /** Into the hand: from the table, or off a tray. */
  function pickUp(inst: MediaInstance) {
    const m = inst.media;
    if (m.tl.busy || !bound) return;
    const from = m.where, part = m.part, follow = m.follow;
    const pos0 = m.obj.position.clone(), q0 = m.obj.quaternion.clone();
    const w = m.obj.getWorldPosition(new THREE.Vector3());
    m.where = 'hand';
    m.follow = null;
    const doorPart = from === 'out' && bound.parts[part] && isSlot(bound.parts[part]) ? bound.parts[part] : null;
    doorPart?.setOpen(false);   // it is off the drive: the door shuts
    m.ctx.hold({
      obj: m.obj, label: m.item.name, rest: m.rest, quat: m.quat,
      start: { x: w.x, z: w.z, yaw: m.yaw() },
      place: () => {
        m.where = 'table';
        m.part = -1;
        if (from === 'out') tookOff(m.closeAfterPick, part);
        m.closeAfterPick = false;
        save();
      },
      cancel: () => {
        m.obj.position.copy(pos0);
        m.obj.quaternion.copy(q0);
        m.obj.updateMatrixWorld(true);
        m.where = from;
        m.follow = follow;
        doorPart?.setOpen(true);
        m.bump();
      },
      get into() { return intoTargets(m.item); },   // (each time: a case opened while the disk is held takes it too)
    });
  }

  /** Taken off a tray the page opened: put the tray back in. */
  function tookOff(close: boolean, part: number) {
    const p = bound?.parts[part];
    if (p && isSlot(p)) { p.setOpen(false); return; }   // a floppy drive's door
    // (A top-loader's lid stays open: the user shuts it, with or without another disc in.)
    if (close && p && p.spec.part !== 'lid' && !vmTrayOpen(p)) p.setOpen(false);
  }

  /** Off the table (deleted, taken off, gone into another machine): a tray the page opened for it goes back in. */
  function removeItem(id: string) {
    const m = instOf(id)?.media;
    if (m && m.where === 'out') tookOff(m.closeAfterPick, m.part);
    acc.remove(mediaAccessoryId(id));
  }

  /** Is something other than `id` in or on drive part i? */
  function occupied(i: number, id: string): boolean {
    const rec = bound && recorded(bound.parts[i]);
    if (rec && rec.itemId !== id) return true;
    return insts().some((x) => x.media.item.id !== id && x.media.part === i && x.media.where !== 'table' && x.media.where !== 'hand');
  }

  /**
   * Back into its box (a disk from a package object, while that object is on the table): up over the box, turned to how
   * it stands in there, and down into its own place; its model in the box shows again as this one goes.
   */
  function goHome(inst: MediaInstance): boolean {
    const m = inst.media, home = itemHomes.get(m.item.id), seat = home?.seat();
    if (!home || !seat) return false;
    if ((m.where !== 'hand' && m.where !== 'table' && m.where !== 'out') || m.tl.busy) return false;
    m.ctx.letGo(inst.root);   // (held: from the hand. A disk just taken from its box is held while still marked 'table'.)
    if (m.where === 'out') { tookOff(m.closeAfterPick, m.part); m.closeAfterPick = false; m.part = -1; }   // (ejected, sticking out of the drive: off it, the door shuts)
    m.where = 'inserting';
    m.follow = null;
    const id = m.item.id, w = m.obj.getWorldPosition(new THREE.Vector3());
    const above = seat.pos.clone().setY(Math.max(seat.clear, w.y) + 0.03);
    tweenTo(m.tl, m.obj, 0, 0.4, { pos: toRoot(inst, above), quat: seat.quat }, { ease: easeInOut });
    tweenTo(m.tl, m.obj, 0.4, 0.3, { pos: toRoot(inst, seat.pos) }, { ease: easeInOut, end: () => { itemHomes.get(id)?.arrived?.(); removeItem(id); saveSoon(); } });
    m.bump();
    return true;
  }

  /** Just above a seat in an object, clear of its rim: where a held disk hovers before it goes in. */
  const overSeat = (s: { pos: THREE.Vector3; clear: number } | null) => (s ? s.pos.clone().setY(Math.max(s.clear + 0.05, s.pos.y)) : null);

  /** A held disk with a place in an object on the table (its box, or the case it was put in) can be aimed at it and put back. */
  function homeTargets(item: MediaItem): IntoTarget[] {
    const home = itemHomes.get(item.id);
    if (!home) return [];
    return home.aims().map((a) => ({
      obj: a.obj, hint: `${verb()} to put ${item.name} back in ${home.name}`, fits: true,
      // Held over its own place, standing as it stands in there (not lying flat as on the table).
      hover: () => overSeat(home.seat()) ?? a.hover(), quat: () => home.seat()?.quat.clone(),
      put: () => { const inst = instOf(item.id); if (inst) { inst.media.where = 'table'; if (!goHome(inst)) removeItem(item.id); } },
    }));
  }

  /** A held disk can be aimed at an open object that takes loose disks (an empty floppy case) and goes into its next free slot. */
  function acceptTargets(item: MediaItem): IntoTarget[] {
    const out: IntoTarget[] = [];
    for (const a of itemAcceptors.values()) {
      if (itemHomes.get(item.id)?.owner === a.owner) continue;   // (the object it already has a place in: homeTargets)
      const why = a.check(item);
      for (const x of a.aims()) {
        out.push({
          obj: x.obj, fits: why === null,
          // (Over the place it would go into, standing as it would stand there.)
          hover: () => (why === null ? overSeat(a.seat?.(item) ?? null) : null) ?? x.hover(),
          quat: () => (why === null ? a.seat?.(item)?.quat.clone() : undefined),
          hint: why ?? `${verb()} to put ${item.name} in ${a.name}`,
          put: () => {
            const inst = instOf(item.id);
            if (!inst) return;
            const home = why === null ? a.accept(item) : null;
            if (!home) { inst.media.where = 'table'; pickUp(inst); return; }   // (it filled up meanwhile: back in the hand)
            itemHomes.set(item.id, home);
            inst.media.where = 'table';
            if (!goHome(inst)) removeItem(item.id);
          },
        });
      }
    }
    return out;
  }
  function intoTargets(item: MediaItem): IntoTarget[] {
    const b = bound;
    if (!b) return [];
    return [...homeTargets(item), ...acceptTargets(item), ...intoTargets0(item, b)];
  }
  function intoTargets0(item: MediaItem, b: NonNullable<typeof bound>): IntoTarget[] {
    return b.parts.flatMap((p, i) => {
      const spec = slotSpec(p), label = partName(p.spec);
      let fits = true, hint = `${verb()} to put ${item.name} in ${label}`;
      if (!spec || !spec.accepts.includes(item.kind)) {
        fits = false;
        hint = `Does not fit: ${label} takes ${(spec?.accepts ?? []).map((k) => kindLabel(k)).join(' or ') || 'nothing'} only`;
      } else if (!vmOn() && !isSlot(p) && !p.spec.byHand) {
        fits = false;
        hint = `Turn on the ${b.machineName} to open ${label}`;
      } else if (occupied(i, item.id)) {
        fits = false;
        hint = `Take out what is in ${label} first`;
      }
      // A floppy drive: it lines up square to the slot (the same turn it goes in with), not at the hand's angle.
      // A Disk II's latch lifts while a disk that fits is aimed at it.
      const aim = fits && p.aimed ? { aim: (on: boolean) => p.aimed!(on) } : {};
      return p.aim.map((obj) => ({ obj, hint, fits, hover: () => p.mouth(), ...(p.quat ? { quat: () => p.quat!() } : {}), ...aim, put: () => putIn(item.id, i, true) }));
    });
  }

  /**
   * Into drive part i: the tray out (if it is not), the item over it and down onto it, the tray in (unless the VM has
   * it out: then inserting closes it). `commit`: then tell the VM (false: it is in already, put in from the panel).
   */
  function putIn(id: string, i: number, commit: boolean) {
    const inst = instOf(id), p = bound?.parts[i];
    if (!inst || !p || !bound) return;
    const m = inst.media;
    const vm = vmOn();
    if (commit && !vm && !isSlot(p) && !p.spec.byHand) { notice(`Turn on the ${bound.machineName} first`); pickUp(inst); return; }
    // (The targets were worked out when it was picked up: something may have gone in or onto the tray since.)
    if (commit && occupied(i, id)) { notice(`Take out what is in ${partName(p.spec)} first`); pickUp(inst); return; }
    // Put in from the panel or picker while another disk sticks half out of this slot: that one goes back on the table.
    if (isSlot(p)) {
      for (const x of insts()) {
        const xm = x.media;
        if (xm.item.id === id || xm.part !== i || (xm.where !== 'out' && xm.where !== 'ejecting')) continue;
        const item = xm.item;
        removeItem(item.id);
        void acc.spawnDef(mediaAccessory(item, hooks)).then(() => saveSoon());
      }
    }
    // Asking for the file again needs this click (a user gesture): ask now, the insert waits for the answer.
    const access = commit ? library.permission(m.item).then((x) => (x === 'prompt' ? library.requestAccess(m.item) : x)).catch(() => 'prompt') : Promise.resolve('granted');
    m.where = 'inserting';
    m.part = i;
    m.follow = null;
    m.closeAfterPick = false;
    if (isSlot(p)) { slideIn(inst, i, id, commit, access); return; }
    const vmOpen = vmTrayOpen(p);
    // A tray its eject button opened (staysOpen) keeps the item on it, out, until the tray is shut (tick: closedOn).
    const handOpen = commit && !!p.spec.staysOpen && p.open;
    let wait = 0;
    if (!p.open) { p.setOpen(true); wait = p.travelSeconds; }
    const over = Math.max(0.4, wait);
    tweenTo(m.tl, m.obj, 0, over, { pos: toRoot(inst, p.mouth()), quat: m.quat(0) }, { ease: easeInOut });
    // Down onto the tray (where it is by then).
    const p0 = new THREE.Vector3();
    m.tl.add(over, 0.35, (k) => { m.obj.position.lerpVectors(p0, toRoot(inst, p.seat()), k); }, {
      begin: () => p0.copy(m.obj.position),
      end: () => {
        m.follow = () => p.seat();
        if (handOpen) { m.where = 'out'; m.bump(); notify(); saveSoon(); return; }
        m.where = 'seated';
        if (!vmOpen) p.setOpen(false);
        if (!commit) { reconcile(); return; }   // (taken out again while it went in: back out)
        if (p.spec.byHand) { void access.then(() => intoDrive(inst, i)); return; }   // (the tray closed on it, by hand or not)
        void (async () => {
          await access;
          const item = (await library.get(id)) ?? m.item;
          const v = vmOn();
          if (!v) { notice(`The ${bound?.machineName ?? 'machine'} is not running`); ejectOut(inst, i); return; }
          const r = await slots.insert(v, p.spec.slot, item);
          if (!r.ok) notice(r.error, 5000);   // (the slot state is put back: reconcile brings it out)
        })();
      },
    });
    m.bump();
  }

  /** Into a floppy drive: lined up in front of the mouth (label up, leading edge first), then in along it. */
  function slideIn(inst: MediaInstance, i: number, id: string, commit: boolean, access: Promise<unknown>) {
    const m = inst.media, p = bound!.parts[i], b = bound!;
    const q = p.quat?.() ?? m.quat(0);
    p.setOpen(true);   // the disk door swings in as the disk comes to it
    // Turn square to the slot first (quickly), then travel: it never comes at the mouth at a slant.
    tweenTo(m.tl, m.obj, 0, 0.2, { quat: q }, { ease: easeInOut });
    tweenTo(m.tl, m.obj, 0, 0.45, { pos: toRoot(inst, p.mouth()) }, { ease: easeInOut });
    const p0 = new THREE.Vector3();
    m.tl.add(0.45, SLIDE_SECONDS, (k) => { m.obj.position.lerpVectors(p0, toRoot(inst, p.seat()), k); }, {
      begin: () => { m.obj.quaternion.copy(p.quat?.() ?? q); p0.copy(m.obj.position); },   // (square, whatever moved meanwhile)
      end: () => {
        p.setOpen(false);   // it is in: the door shuts behind it
        m.where = 'seated';
        m.follow = () => p.seat();
        m.bump();
        if (!commit) { reconcile(); return; }   // (taken out again while it slid in: back out)
        void (async () => {
          await access;
          const item = (await library.get(id)) ?? m.item;
          const v = b.vm(), spec = slotSpec(p);
          if (v && (v.status === 'running' || v.status === 'starting')) { const r = await slots.insert(v, p.spec.slot, item); if (!r.ok) notice(r.error, 5000); }
          else if (b.vmDef && spec) slots.record(b.vmDef.id, b.vmDef.name, spec.id, spec.label, item);   // in at power on
        })();
      },
    });
    m.bump();
  }

  /** It is no longer in the drive: out on the tray (the VM's, or one the page opens), or half out of a floppy drive. */
  function ejectOut(inst: MediaInstance, i: number) {
    const m = inst.media;
    m.where = 'ejecting';
    m.bump();
    setTimeout(() => {
      const p = bound?.parts[i];
      if (instOf(m.item.id) !== inst || m.where !== 'ejecting' || !p) return;
      if (isSlot(p)) {
        m.follow = null;
        m.closeAfterPick = true;   // (the door stays swung in while the disk sticks out; taking it off shuts it)
        p.setOpen(true);
        m.where = 'out';
        m.obj.visible = true;
        m.obj.quaternion.copy(p.quat?.() ?? m.obj.quaternion);
        m.obj.position.copy(toRoot(inst, p.seat()));
        tweenTo(m.tl, m.obj, 0, 0.35, { pos: toRoot(inst, p.out()) }, { ease: easeInOut });
        const msg = slots.message(m.item.id);
        if (msg) notice(msg, 5000);
        m.bump();
        notify();
        saveSoon();   // (out of the drive: this table keeps it again, or a reload would lose it)
        return;
      }
      const vmOpen = vmTrayOpen(p);
      m.closeAfterPick = !vmOpen && !p.spec.staysOpen;
      if (!p.open) p.setOpen(true);
      m.where = 'out';   // (still following the seat: it rides out with the tray)
      const msg = slots.message(m.item.id);
      if (msg) notice(msg, 5000);
      m.bump();
      notify();
      saveSoon();
    }, EJECT_SETTLE_MS);
  }

  /** The tray went in with the item on it (pushed in): it is in the drive now. */
  function closedOn(inst: MediaInstance, i: number) {
    const m = inst.media, p = bound?.parts[i];
    if (!p || !bound) return;
    m.where = 'seated';
    m.closeAfterPick = false;
    void intoDrive(inst, i);
  }

  /**
   * An item on a tray that went in: into the running VM, else recorded (in at power on). A tray worked by hand
   * (`byHand`, the custom PC's) counts a VM that is starting as running, as a floppy does: a disc recorded once the
   * boot media were handed out would only go in at the next power on.
   */
  async function intoDrive(inst: MediaInstance, i: number) {
    const m = inst.media, p = bound?.parts[i], b = bound;
    if (!p || !b) return;
    const spec = slotSpec(p);
    const item = (await library.get(m.item.id)) ?? m.item;
    const vm = b.vm();
    const v = p.spec.byHand ? (vm && (vm.status === 'running' || vm.status === 'starting') ? vm : undefined) : vmOn();
    if (v) { const r = await slots.insert(v, p.spec.slot, item); if (!r.ok) notice(r.error, 5000); }
    else if (b.vmDef && spec) slots.record(b.vmDef.id, b.vmDef.name, spec.id, spec.label, item);
  }

  /** An item that is in one of this machine's drives but not on the table (put in from the panel, or a reload). */
  async function spawnSeated(id: string, i: number) {
    if (spawning.has(id) || instOf(id)) return;
    spawning.add(id);
    try {
      const item = await library.get(id), b = bound;
      if (!item || !b || !mediaHasModel(item.kind)) return;
      if (!(await acc.spawnDef(mediaAccessory(item, hooks))) || bound !== b) return;
      const inst = instOf(id), p = b.parts[i];
      if (!inst || !p) return;
      const m = inst.media;
      m.where = 'seated';
      m.part = i;
      m.follow = () => p.seat();
      m.obj.quaternion.copy(p.quat?.() ?? m.quat(0));
      m.obj.position.copy(toRoot(inst, p.seat()));
      m.obj.updateMatrixWorld(true);
      m.bump();
    } finally { spawning.delete(id); }
  }

  /** Bring the scene in line with the slot state. */
  function reconcile() {
    const b = bound;
    if (!b || restoring) return;
    const vmId = b.vmDef?.id;
    for (const inst of insts()) {
      const at = slots.where(inst.media.item.id);
      if (at && at.vmId !== vmId && inst.media.where !== 'hand') removeItem(inst.media.item.id);
    }
    b.parts.forEach((p, i) => {
      const rec = recorded(p);
      for (const inst of insts()) {
        const m = inst.media;
        if (m.part !== i) continue;
        if (m.where === 'seated' && m.item.id !== rec?.itemId) ejectOut(inst, i);
        else if ((m.where === 'out' || m.where === 'ejecting') && m.item.id === rec?.itemId) {
          m.where = 'seated';
          m.closeAfterPick = false;
          if (isSlot(p)) { m.tl.clear(); m.follow = () => p.seat(); }
        }
      }
      if (rec) {
        const inst = instOf(rec.itemId);
        if (!inst) void spawnSeated(rec.itemId, i);
        else if (inst.media.where === 'table' && !inst.media.tl.busy) putIn(rec.itemId, i, false);   // put in from the panel
      }
    });
    notify();
  }

  // Boxes are moved without a callback: keep the table saved when they settle, and when the page goes.
  const pkgSig = () => acc.list.filter((a) => a.def.id.startsWith('pkg:')).map((a) => { const f = a.instance.body?.obj ?? a.instance.root, p = f.getWorldPosition(new THREE.Vector3()); return `${a.key}:${p.x.toFixed(3)},${p.z.toFixed(3)},${f.rotation.y.toFixed(2)}`; }).join('|');
  let lastPkg = '';
  window.setInterval(() => { if (!bound || restoring) return; const g = pkgSig(); if (g !== lastPkg) { lastPkg = g; saveSoon(); } }, 1500);
  window.addEventListener('pagehide', () => { if (bound && !restoring) save(); });
  slots.onChange(reconcile);
  acc.onChange(() => { save(); notify(); sweepSoon(); });

  // Object disk copies that belong to nothing and are nowhere any more (a loose one removed from the table, one ejected
  // after its object went) are deleted a moment later; so are the bindings of objects that no longer exist anywhere.
  let sweepTimer = 0;
  function sweepSoon() {
    clearTimeout(sweepTimer);
    sweepTimer = window.setTimeout(() => {
      if (restoring) { sweepSoon(); return; }
      const kept = savedIds();
      void sweepOrphans({
        alive: (key) => acc.has(key) || kept.has(key),
        referenced: (id) => acc.has(mediaAccessoryId(id)) || spawning.has(id) || kept.has(id),
      });
    }, 2000);
  }

  // A library item deleted: off the table. Renamed or restyled: a new label. A new kind: the new model, same spot.
  library.onChange(() => void (async () => {
    for (const inst of insts()) {
      const m = inst.media, item = await library.get(m.item.id);
      if (!item) { removeItem(m.item.id); continue; }
      if (kindDef(item.kind)?.shape !== kindDef(m.item.kind)?.shape) {
        const p = m.obj.getWorldPosition(new THREE.Vector3()), yaw = m.yaw(), wasTable = m.where === 'table';
        removeItem(item.id);
        if (wasTable && mediaHasModel(item.kind)) await acc.spawnDef(mediaAccessory(item, hooks), { at: { x: p.x, z: p.z, yaw } });
        continue;
      }
      if (item.name !== m.item.name || item.kind !== m.item.kind || JSON.stringify(item.look) !== JSON.stringify(m.item.look)) m.restyle(item);
    }
    notify();
  })());

  // The drive locked by the guest: the eject button does nothing (say why once).
  const lockedNow = new Set<string>();
  onVmMedia((vm, e) => {
    if (!bound || vm !== bound.vm() || e.type !== 'status') return;
    const floppy = !!bound.vmDef?.slots?.find((x) => x.id === e.slot)?.accepts.some((k) => k.startsWith('floppy'));
    if (e.locked && !lockedNow.has(e.slot)) {
      notice(floppy ? 'The Mac is using the disk: eject it from the Mac (File > Eject, or drag it to the Trash)'
        : 'The Mac is using the disc: eject it from the Mac (Put Away)', 4500);
    }
    if (e.locked) lockedNow.add(e.slot); else lockedNow.delete(e.slot);
  });

  setSceneSpawner({
    ready: () => !!bound && acc.ready,
    shows: mediaHasModel,
    has: (id) => { const m = instOf(id)?.media; return !!m && m.where !== 'seated' && m.where !== 'inserting' && m.where !== 'ejecting'; },
    holds: (id) => acc.has(mediaAccessoryId(id)) || spawning.has(id),
    async put(item, from, onTable) {
      // (A package's template is only bytes for its objects' disks: never a disk of its own.)
      if (!bound || !acc.ready || isTemplateId(item.id) || instOf(item.id) || slots.where(item.id) || !mediaHasModel(item.kind)) return false;
      return acc.spawnDef(mediaAccessory(item, hooks), onTable ? { at: onTable } : from ? { hand: true, at: { x: from.pos.x, z: from.pos.z, yaw: from.yaw }, pose: from } : { hand: true });
    },
    remove: (id) => removeItem(id),
    home: (id) => { const inst = instOf(id); if (!inst) return false; if (goHome(inst)) return true; if (inst.media.where === 'table' || inst.media.where === 'hand') { removeItem(id); return true; } return false; },
  });

  const api = {
    /** The machine on show (after accessories.bind): its drive parts, and its items brought back. */
    bind(s: MediaStage) {
      const prev = (bound?.parts ?? []).map((p) => p.spec.slot);
      api.unbind();
      if (s.vmDef) slots.claim(s.vmDef.id, s.machineId);   // (a disk left in another PC's drive does not come along)
      const parts = s.slots?.length ? findDriveParts(s.model, s.slots, s.slideDrive, s.drive) : [];
      const b = bound = { ...s, parts };
      missed = [];
      // Bound again on the same table (the custom PC's drive swapped): items in a drive follow the new part of the
      // same slot (its index moves when a drive before it comes or goes: the CD-ROM's is after the floppies').
      for (const inst of insts()) {
        const m = inst.media;
        if (m.part < 0) continue;
        m.part = parts.findIndex((x) => x.spec.slot === prev[m.part]);
        const p = parts[m.part];
        if (!p) { if (m.where === 'seated' || m.where === 'out') { m.part = -1; m.follow = null; } continue; }
        if (m.follow) m.follow = () => p.seat();
      }
      if (!acc.ready) { notify(); return; }
      restoring = true;
      void (async () => {
        try {
          // Package objects first, all at once, each copy by its key and as it was left: the disks that came from them
          // find their homes. Each waits for its package to be open (they load at startup alongside).
          // A table never saved before gets the machine's default objects; once saved (even empty) they are the user's.
          const saved = loadSaved()[s.machineId] ?? (s.table ?? []).map((id) => ({ id: `pkg:${id}` }));
          const at = (e: SavedItem) => (typeof e.x === 'number' && typeof e.z === 'number' ? { at: { x: e.x, z: e.z, yaw: e.yaw ?? 0 } } : {});
          await Promise.all(saved.filter((x) => x.id.startsWith('pkg:')).map(async (e) => {
            if (await whenRegistered(e.id.split('#')[0]) && bound === b && !acc.has(e.id)) await acc.spawn(e.id, { ...at(e), restore: e.id });
            // (Not back: kept on this table's list, so its disks and state wait for next time instead of being swept.)
            if (bound === b && !acc.has(e.id)) missed.push(e);
          }));
          if (bound !== b) return;
          for (const [i, p] of parts.entries()) { const rec = recorded(p); if (rec) await spawnSeated(rec.itemId, i); }
          await Promise.all(saved.filter((e) => !e.id.startsWith('pkg:')).map(async (e) => {
            if (bound !== b || slots.where(e.id) || instOf(e.id)) return;
            const item = await library.get(e.id);
            if (!item || !mediaHasModel(item.kind) || bound !== b || instOf(e.id)) return;
            await acc.spawnDef(mediaAccessory(item, hooks), at(e));
          }));
        } finally {
          if (bound === b) { restoring = false; reconcile(); sweepSoon(); }
        }
      })();
    },
    /** It is going (before accessories.unbind, so the table is not saved empty). */
    unbind() {
      clearTimeout(saveTimer);
      if (bound && !restoring) save();
      bound = null;
      restoring = false;
      lockedNow.clear();
      notify();
    },
    get parts() { return bound?.parts ?? []; },
  };

  /** Console and test hooks (window.__mediaScene). */
  (window as unknown as { __mediaScene: unknown }).__mediaScene = {
    list: () => insts().map((i) => i.state()),
    instance: (id: string) => instOf(id) ?? null,
    put: (item: MediaItem) => acc.spawnDef(mediaAccessory(item, hooks)),
    pickUp: (id: string) => { const i = instOf(id); if (!i) return false; pickUp(i); return true; },
    parts: () => api.parts.map((p) => ({ slot: p.spec.slot, open: p.open, seat: p.seat().toArray(), mouth: p.mouth().toArray(), aim: p.aim.map((o) => o.name) })),
    into: (id: string) => { const i = instOf(id); return i ? intoTargets(i.media.item).map((t) => ({ obj: t.obj.name, hint: t.hint, fits: t.fits })) : []; },
    finish: () => { for (const i of insts()) i.finish(); },
    /** The library and slot state, as the panel uses them (the desktop self test inserts a package's disc with slots.insert). */
    library, slots,
    /** Out of a drive of the machine on show (as its eject button). */
    eject: (slot: string) => { const id = bound?.vmDef?.id; if (id) slots.eject(id, slot); },
  };
  return api;
}
