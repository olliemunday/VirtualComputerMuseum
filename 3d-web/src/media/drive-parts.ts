// The 3D side of a machine's media slots (docs/media-plan.md "Per-machine slot config format"): where a held item
// is aimed, where it hovers before it goes in (the mouth), where it lies once in (the seat), and the mechanism that
// takes it (a tray today). The logical slot (which kinds, which drive) is the VM's (VmDefinition.slots); this is the
// Machine's (Machine.slots in machines.ts), next to its slideDrive. media/scene.ts drives the items through these.
//
// Part kinds:
//  - 'tray': a tray-loading CD drive (slide-drive.ts, optical-drive.ts): the item lies on the tray and rides in and
//    out with it. Without named nodes the seat is found from the tray node: the spindle hub (by material) on the
//    drawer, and the drawer's floor around it (a ray down onto the drawer alone). A tray with no hub on it (the iMac
//    G4's: optical-drive.ts, door then tray) names the disc centre on it (`seatAt`) and its own way out / travel.
//    A tray on a drive `node` (the custom PC's CD-ROM, cd-drive-1.glb; pc-build/cd-drive.ts slides it) works in that
//    node's frame instead (front +z, top +y), so it follows the tower however it stands: `seatAt` is the disc centre
//    [x, z] with the tray in, `direction` its way out and `travel` how far, all in the drive's frame; the seat rides
//    out by how far cd-drive.ts says the tray is out.
//  - 'slot': a floppy drive (the custom PC's floppy-drive-1.glb): the item lines up in front of the mouth, label up
//    and its leading (shutter) edge first, slides in along the drive's -z out of sight, and an eject slides it half
//    out. The drive is a node of the model (`node`, the fitted part's handle); its +z is its front. Without named
//    nodes the mouth is the drive's door flap (`Shutter`) at the bezel's front face (`Bezel`), or else the middle of
//    the front face of the `aim` meshes (the Macintosh 128K's slot, a mesh of the whole model: no `node`). No power
//    is needed to put a floppy in, and there is no tray: `open` is always true. A drive with a door latch (the Apple
//    II's Disk II: `latch`, a mesh of the model) has no eject button: the latch lifts while a held disk is aimed at the
//    drive and while one goes in or comes out, and shuts over a disk once it is in (apple2-drives.ts animates it).
//  - 'lid': a top-loading console (the PlayStation's, hinged-lid.ts): a tray that does not move. `tray` is the node the
//    disc sits on (the spindle); the seat is on top of it. The lid opens before the disc goes down onto the spindle and
//    shuts after; a held disc hovers higher than over a tray, clear of the open lid. The lid works by hand (`byHand`).
import * as THREE from 'three';
import type { OpticalDrive } from '../optical-drive';
import type { SlideDriveSpec } from '../slide-drive';
import { setDriveState } from '../pc-build/floppy-drive';
import { cdTrayOut } from '../pc-build/cd-drive';

export type SlotPart = {
  /** The VM's slot id (VmDefinition.slots). */
  slot: string;
  /** The mechanism. */
  part: 'tray' | 'slot' | 'lid';
  /** Its name in hints ("the CD drive"; with `properName`, "Drive A:", no "the"). */
  label: string;
  properName?: boolean;
  /** 'slot': the drive's node (front +z), when it is not the whole model. */
  node?: string;
  /** 'slot': the item's length along the way in (m; default a 3.5" floppy's, 94 mm). */
  depth?: number;
  /** 'slot': how far an ejected item sticks out of the mouth (m; default 30 mm). */
  out?: number;
  /**
   * 'slot': the disk stays in sight all the way in (its back edge just inside the open slot, as in a Mac's drive).
   * Default: hidden once in (a PC drive's door flap closes over it).
   */
  showSeated?: boolean;
  /** 'slot': meshes whose front face's middle is the mouth (default: `aim`), when `aim` is bigger than the slot. */
  mouthAim?: string[];
  /** 'slot': the mouth is this far (m, + up) from the bottom of the `mouthAim` meshes instead of their middle (the Disk II's slit runs along the bottom of its latch). */
  mouthBottom?: number;
  /** 'slot': the door latch mesh (the Disk II's): it lifts while a disk is aimed at the drive or goes in or out. */
  latch?: string;
  /** 'slot': the eject button mesh, when the drive is the model and has no 'EjectButton' node (the Deskpro 386's 3.5"). */
  button?: string;
  /** Named nodes, when the model has them (empties added in its Blender script): insert point, seated pose. */
  mouth?: string;
  seated?: string;
  /** The node the item rides on (default: the machine's slideDrive tray[0]). */
  tray?: string;
  /** Materials of the spindle hub on the tray: the seat is centred on them. */
  seatMaterials?: string[];
  /** Nodes a held item is aimed at to put it in (default: the tray nodes). A big one (the case front) is easier on touch. */
  aim?: string[];
  /**
   * Where the disc's centre lies on the tray, [x, z] in the tray node's frame (metres), for a tray with no spindle
   * hub on it (the iMac G4's: the drive clamps from below) and no `seated` node: the height comes from the recess
   * floor under it (rays down onto the tray).
   */
  seatAt?: [number, number];
  /**
   * Where the disc's underside rests, [from, to] metres out from the centre: rays down onto the tray between these find
   * its floor (default 3.5 to 5 cm, a drawer's floor around the hub). A top-loader's spindle (the PlayStation's) holds the
   * disc on a platter just outside the 7.5 mm hole, so the hub at its middle stands through the hole, above the disc.
   */
  restRadius?: [number, number];
  /** Lowers the seat this far (m) below where the rays put it (a spindle whose hub should stand well proud of the disc). */
  seatDrop?: number;
  /** How far (m) over the seat a held item hovers before it goes down (default 3.5 cm; 'lid' 3 cm, under the open lid). */
  hover?: number;
  /** The tray's way out (world), how far (m) and how long opening takes (s; door and tray), for a drive without a slideDrive. */
  direction?: [number, number, number];
  travel?: number;
  seconds?: number;
  /**
   * 'tray': the tray opens and closes without power (the custom PC's CD-ROM: its eject button works the tray by hand
   * while the PC is off), so a disc can go on it with the machine off: it is recorded, and in at power on.
   */
  byHand?: boolean;
  /**
   * 'tray': only its eject button moves the tray (the PlayStation 2's): an item put on the tray while it is out stays on
   * it, out, and goes in when the tray is shut; one ejected, or taken off, leaves the tray out. (A tray the page had to
   * open for an item still goes back in with it.)
   */
  staysOpen?: boolean;
};

/** A slot part found on a mounted machine model. */
export type DrivePart = {
  spec: SlotPart;
  /** What a held item is aimed at. */
  aim: THREE.Object3D[];
  /** World point an item lies at once in (follows the tray as it moves). */
  seat(): THREE.Vector3;
  /** World point a held item hovers at before going in (over the open tray). */
  mouth(): THREE.Vector3;
  /** The tray is out (or going out). */
  readonly open: boolean;
  setOpen(open: boolean): void;
  /** Seconds the tray takes to go all the way out or in. */
  travelSeconds: number;
  /** 'slot': where an ejected item sticks out (world). Trays: the seat. */
  out(): THREE.Vector3;
  /** 'slot': the item's turn in the drive (world). Trays: none (it keeps its own). */
  quat?(): THREE.Quaternion;
  /** 'slot': a disk is all the way in (the eject button stands out). */
  disk?(on: boolean): void;
  /** 'slot' with a latch: a held disk that fits is aimed at the drive (the latch lifts), or no longer is. */
  aimed?(on: boolean): void;
};

/** "the CD drive", "Drive A:". */
export const partName = (s: SlotPart) => (s.properName ? s.label : `the ${s.label}`);

const DISC_HALF = 0.0006;   // m: half a disc's thickness (cd-1.glb is 1.2 mm)
const HOVER = 0.035;        // m: a held item hovers this far over the open seat
const LID_HOVER = 0.03;     // m: over a top-loader's spindle, under its open lid

/** The node called `name` (glTF node names are kept in userData.name; meshes inside a node are not nodes). */
function named(model: THREE.Object3D, name: string): THREE.Object3D | undefined {
  let f: THREE.Object3D | undefined;
  model.traverse((o) => { if (!f && (((o.userData?.name as string | undefined) ?? o.name) === name || o.name === name)) f = o; });
  return f;
}

const SLOT_DEPTH = 0.094;   // m: a 3.5" floppy, front to back (3.5-floppy.glb)
const SLOT_OUT = 0.03;      // m: an ejected floppy sticks out this far
const SLOT_HOVER = 0.03;    // m: a held floppy lines up this far in front of the mouth
const SLOT_IN = 0.003;      // m: and goes in until its back edge is this far behind the mouth

/** Mouth of a floppy drive in its own frame: centre of the door flap, at the bezel's front face. */
function slotMouth(model: THREE.Object3D, drive: THREE.Object3D, spec: SlotPart): THREE.Vector3 {
  const named0 = spec.mouth ? named(drive, spec.mouth) ?? named(model, spec.mouth) : undefined;
  drive.updateWorldMatrix(true, true);
  const inv = drive.matrixWorld.clone().invert();
  if (named0) return named0.getWorldPosition(new THREE.Vector3()).applyMatrix4(inv);
  const localBox = (o: THREE.Object3D | undefined) => {
    const b = new THREE.Box3();
    o?.traverse((n) => {
      const m = n as THREE.Mesh;
      if (!m.isMesh) return;
      m.geometry.computeBoundingBox();
      b.union(m.geometry.boundingBox!.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld)));
    });
    return b;
  };
  const aimBox = new THREE.Box3();
  for (const n of spec.mouthAim ?? spec.aim ?? []) { const b = localBox(named(drive, n) ?? named(model, n)); if (!b.isEmpty()) aimBox.union(b); }
  const all = aimBox.isEmpty() ? localBox(drive) : aimBox, flap = localBox(named(drive, 'Shutter')), bezel = localBox(named(drive, 'Bezel'));
  const c = (flap.isEmpty() ? all : flap).getCenter(new THREE.Vector3());
  if (spec.mouthBottom !== undefined && flap.isEmpty()) c.y = all.min.y + spec.mouthBottom;
  const front = Math.max(bezel.isEmpty() ? -Infinity : bezel.max.z, flap.isEmpty() ? -Infinity : flap.max.z);
  return new THREE.Vector3(c.x, c.y, Number.isFinite(front) ? front : all.max.z);
}

function slotPart(model: THREE.Object3D, spec: SlotPart): DrivePart | null {
  // The drive node is looked up again if it was swapped (a picker change) and the scene not rebound yet.
  let drive = spec.node ? named(model, spec.node) : model;
  if (!drive) { console.warn(`media: no drive node ${spec.node} for slot ${spec.slot}`); return null; }
  const attached = (o: THREE.Object3D) => { let p: THREE.Object3D | null = o; while (p && p !== model) p = p.parent; return !!p; };
  const node = () => { if (!attached(drive!) && spec.node) drive = named(model, spec.node) ?? drive; return drive!; };
  const mouth = slotMouth(model, drive, spec);
  const half = (spec.depth ?? SLOT_DEPTH) / 2;
  const at = (z: number) => node().localToWorld(new THREE.Vector3(mouth.x, mouth.y, mouth.z + z));
  const aim = (spec.aim ?? ['Front bezel', 'Shutter', 'Bezel']).map((n) => named(drive!, n) ?? named(model, n)).filter((o): o is THREE.Object3D => !!o);
  // The drive's moving parts are keyed by a node of theirs in floppy-drive.ts's state map: the eject button (and door
  // flap) of a PC drive, or a Disk II's latch.
  const latch = spec.latch ? named(model, spec.latch) : undefined;
  const button = spec.button ? named(model, spec.button) : undefined;
  const key = () => latch ?? button ?? named(node(), 'EjectButton');
  return {
    spec,
    aim: aim.length ? aim : [drive],
    seat: () => at(-half - SLOT_IN),
    mouth: () => at(half + SLOT_HOVER),
    out: () => at(-half + (spec.out ?? SLOT_OUT)),
    // The item in the drive's own frame: a floppy's shutter edge is its -z and its label side +y (3.5-floppy.glb), a
    // drive's front is +z and its top +y, so the item takes the drive's world turn as it is: shutter first into the
    // slot, label towards the drive's top, square to the face, however the drive or the tower is turned. (The held
    // item hovers in this same pose: scene.ts gives it as the target's `quat`.)
    quat: () => node().getWorldQuaternion(new THREE.Quaternion()),
    open: true,
    // The disk door swings in while a disk goes in or comes out (setOpen), and the eject button stands out while one
    // is in (disk). pc-build/floppy-drive.ts animates both from this state, keyed by the drive's EjectButton node.
    setOpen: (open) => { const k = key(); if (k) setDriveState(k, { flap: open }); },
    disk: (on) => { const k = key(); if (k) setDriveState(k, { disk: on }); },
    ...(latch ? { aimed: (on: boolean) => setDriveState(latch, { aim: on }) } : {}),
    travelSeconds: 0,
  };
}

/** A tray on a drive node (the custom PC's CD-ROM): seat, mouth and way out in the drive's own frame. */
function nodeTrayPart(model: THREE.Object3D, spec: SlotPart, drive: OpticalDrive): DrivePart | null {
  let node = named(model, spec.node!);
  const tray = node && spec.tray ? named(node, spec.tray) : undefined;
  if (!node || !tray) { console.warn(`media: no drive node / tray for slot ${spec.slot}`); return null; }
  const attached = (o: THREE.Object3D) => { let p: THREE.Object3D | null = o; while (p && p !== model) p = p.parent; return !!p; };
  const at = () => { if (!attached(node!)) node = named(model, spec.node!) ?? node; return node!; };
  const dir = new THREE.Vector3(...(spec.direction ?? [0, 0, 1])).normalize();
  const travel = spec.travel ?? 0.12;
  const [cx, cz] = spec.seatAt ?? [0, 0];
  // The floor under the disc's rim: rays down (the drive's -y) onto the tray alone, 3.5 to 5 cm out from the centre
  // (where it is now: the tray may be out); the highest floor found holds the disc.
  node.updateWorldMatrix(true, true);
  const out0 = dir.clone().multiplyScalar(cdTrayOut(node));
  const down = node.localToWorld(new THREE.Vector3(0, -1, 0)).sub(node.localToWorld(new THREE.Vector3())).normalize();
  const ray = new THREE.Raycaster();
  let floor = -Infinity;
  for (let r = 0.035; r <= 0.05; r += 0.005) {
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2;
      ray.set(node.localToWorld(new THREE.Vector3(cx + r * Math.cos(a), 0.2, cz + r * Math.sin(a)).add(out0)), down);
      const hit = ray.intersectObject(tray, true)[0];
      if (hit) floor = Math.max(floor, node.worldToLocal(hit.point.clone()).y);
    }
  }
  if (!Number.isFinite(floor)) floor = new THREE.Box3().setFromObject(tray).max.y - node.getWorldPosition(new THREE.Vector3()).y;
  const closed = new THREE.Vector3(cx, floor + DISC_HALF + 0.0003, cz);
  const seatAt = (out: number) => at().localToWorld(closed.clone().addScaledVector(dir, out));
  return {
    spec,
    aim: (spec.aim ?? [spec.tray!]).map((n) => named(node!, n)).filter((o): o is THREE.Object3D => !!o),
    seat: () => seatAt(cdTrayOut(at())),
    out: () => seatAt(cdTrayOut(at())),
    mouth: () => seatAt(travel).add(new THREE.Vector3(0, HOVER, 0)),
    get open() { return drive.open; },
    setOpen: (open) => drive.setOpen(open),
    travelSeconds: spec.seconds ?? 1.3,
  };
}

/** The slot parts of a machine (those whose nodes are found); `drive` is its tray mechanism. */
export function findDriveParts(model: THREE.Object3D, specs: SlotPart[], slide: SlideDriveSpec | undefined, drive: OpticalDrive | null | undefined): DrivePart[] {
  const out: DrivePart[] = [];
  model.updateWorldMatrix(true, true);
  for (const spec of specs) {
    if (spec.part === 'slot') { const p = slotPart(model, spec); if (p) out.push(p); continue; }
    if ((spec.part !== 'tray' && spec.part !== 'lid') || !drive) continue;
    const lid = spec.part === 'lid';
    if (spec.node) { const p = nodeTrayPart(model, spec, drive); if (p) out.push(p); continue; }
    const trayName = spec.tray ?? slide?.tray[0];
    const tray = trayName ? named(model, trayName) : undefined;
    if (!tray) { console.warn(`media: no tray node for slot ${spec.slot}`); continue; }
    const trayAt = () => tray.getWorldPosition(new THREE.Vector3());
    const dir = new THREE.Vector3(...(spec.direction ?? slide?.direction ?? [0, 0, 1])).normalize();
    const travel = lid ? 0 : spec.travel ?? slide?.travel ?? 0.12;
    // Measured with the tray where it is now; `phase` says how far out that is (the stage starts it closed).
    const offset = seatOffset(model, tray, spec);
    const closedTray = trayAt();
    const mouthNode = spec.mouth ? named(model, spec.mouth) : undefined;
    const aim = (spec.aim ?? slide?.tray ?? [trayName!]).map((n) => named(model, n)).filter((o): o is THREE.Object3D => !!o);
    out.push({
      spec, aim,
      seat: () => trayAt().add(offset),
      out: () => trayAt().add(offset),
      mouth: () => mouthNode ? mouthNode.getWorldPosition(new THREE.Vector3())
        : closedTray.clone().add(offset).addScaledVector(dir, travel).add(new THREE.Vector3(0, spec.hover ?? (lid ? LID_HOVER : HOVER), 0)),
      get open() { return drive.open; },
      setOpen: (open) => drive.setOpen(open),
      travelSeconds: spec.seconds ?? (lid ? 0.45 : 1.3),   // hinged-lid.ts OPEN_SECONDS, slide-drive.ts TRAY_SECONDS
    });
  }
  return out;
}

/** World offset from the tray node's origin to where an item lies on it. */
function seatOffset(model: THREE.Object3D, tray: THREE.Object3D, spec: SlotPart): THREE.Vector3 {
  const origin = tray.getWorldPosition(new THREE.Vector3());
  const seatNode = spec.seated ? named(model, spec.seated) : undefined;
  if (seatNode) return seatNode.getWorldPosition(new THREE.Vector3()).sub(origin);
  // The hub: meshes of the tray with a seat material (else the whole tray).
  const hub = new THREE.Box3(), all = new THREE.Box3();
  tray.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    all.expandByObject(m);
    const mats = Array.isArray(m.material) ? m.material : [m.material];
    if (mats.some((x) => spec.seatMaterials?.includes(x.name))) hub.expandByObject(m);
  });
  const box = hub.isEmpty() ? all : hub;
  const c = spec.seatAt ? tray.localToWorld(new THREE.Vector3(spec.seatAt[0], 0, spec.seatAt[1])) : box.getCenter(new THREE.Vector3());
  // The drawer's floor around the hub, where a disc's rim rests: rays straight down onto the tray alone (so the case
  // around a closed tray does not count), 3.5 to 5 cm out from the centre (or `restRadius`); the highest floor found
  // holds the disc.
  const ray = new THREE.Raycaster();
  let floor = -Infinity;
  const [r0, r1] = spec.restRadius ?? [0.035, 0.05];
  for (let r = r0; r <= r1 + 1e-9; r += (r1 - r0) / 3 || 1) {
    for (let i = 0; i < 8; i++) {
      const a = (i / 8) * Math.PI * 2;
      ray.set(new THREE.Vector3(c.x + r * Math.cos(a), all.max.y + 0.05, c.z + r * Math.sin(a)), new THREE.Vector3(0, -1, 0));
      const hit = ray.intersectObject(tray, true)[0];
      if (hit) floor = Math.max(floor, hit.point.y);
    }
  }
  // On the floor, or on the hub if that stands higher.
  const under = [floor, hub.isEmpty() ? -Infinity : hub.max.y].filter(Number.isFinite);
  const y = (under.length ? Math.max(...under) : all.max.y) + DISC_HALF + 0.0003 - (spec.seatDrop ?? 0);
  return new THREE.Vector3(c.x, y, c.z).sub(origin);
}
