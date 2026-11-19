// The Microsoft Windows 3.1 retail box (models/windows-31-box, public/windows-31-box.glb), and unboxing it.
//
// It arrives in the user's hand (the manager's hand mode, accessories.ts) and is put down where they click. Then:
//   closed  -> click: the lid swings open on its back hinge, the dust flaps fold out, and a chooser beside the box
//              (chooser.ts) lists what is inside. Picking a row, or clicking an item in the open box, lifts it up out of
//              the box into the hand, lying face up, to be put down on the table (Esc puts it back in the box).
//              "Unbox everything" lays out whatever is still inside automatically: beside, in front of or behind the
//              box, wherever the home view sees it best (the HCL booklet on Getting Started, the coupon on the card;
//              the packet opens in the air and the six disks are laid in a grid or a cascade). The insert stays in.
//   open    -> clicking the box shows the chooser again; once it is empty, a click closes the lid.
// The disk packet, once on the table: a click opens its flap and shows a chooser of the disks still in it (each can be
// taken into the hand; "Take out all disks" lays them in a grid beside it). "Pack away" (accessories menu) puts every
// part back, wherever it is, and closes the box. The box, and every part on the table, can be dragged.
//
// Parts are found by their node names (see models/windows-31-box/README.md). Every part keeps its name wherever it
// is parented, so a later interaction (putting a disk in a drive) can find, say, `root.getObjectByName('Win31_Disk_3')`
// (see `WIN31_DISKS`; `instance.state().parts` says where each is).
import * as THREE from 'three';
import type { Accessory, AccessoryChooser, AccessoryContext, AccessoryInstance, AccessoryTarget, HandItem } from './types';
import { Timeline, tweenTo, turnTo, easeOut, easeIn } from './anim';

const MODEL = 'windows-31-box.glb';
/** The books and cards, front of the box to the back (the order they come out). */
const PAPERS = ['Win31_UsersGuide', 'Win31_GettingStarted', 'Win31_HCL', 'Win31_RegCard', 'Win31_Coupon'];
/** The six floppy disks, children of the packet while packed (each has _Shutter and _Label children). */
export const WIN31_DISKS = [1, 2, 3, 4, 5, 6].map((i) => `Win31_Disk_${i}`);

const BOX_RIM = 0.2905;          // m: top of the box's walls (inside the lid)
const CLEAR = 0.03;              // m: lifted items clear the rim by this much
const LID_OPEN = -2.0;           // rad about x (README)
const DUST_FLAP_OPEN = Math.PI / 2;
const PACKET_FLAP_OPEN = -2.8;   // rad about x: wide open, while the packet is held up
const PACKET_FLAP_LAID = -1.6;   // rad: opened, standing up, once the packet lies flat (wider would dip into the table)
const DISK_RISE = 0.115;         // m a disk moves up out of the held packet (its centre to clear the opening)
const GAP = 0.012;               // m between laid-out items
const DISK_GAP = 0.006;
const LAY = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), -Math.PI / 2);   // front (+z) up, top edge away
const UP = new THREE.Vector3(0, 1, 0);

/** Where a part is: in the box (a disk: in the packet), going up out of it, in the hand, or out on the table. */
type Where = 'in' | 'lifting' | 'hand' | 'out';
type Rest = { parent: THREE.Object3D; pos: THREE.Vector3; quat: THREE.Quaternion; scale: THREE.Vector3 };

const ICON = `<path d="M8 16l7-8h25l-7 8z"/><path d="M33 16l7-8v25l-7 8"/><rect x="8" y="16" width="25" height="25" rx="1"/>`
  + `<path d="M14 22.5h5.5v5H14zM21.5 22.5H27v5h-5.5zM14 29.5h5.5v5H14zM21.5 29.5H27v5h-5.5z"/>`;

/** Chooser rows: name and a 16-grid line icon for each part. */
const LABELS: Record<string, { label: string; icon: string }> = {
  Win31_UsersGuide: { label: "User's Guide", icon: '<path d="M3.5 2.5h8a1.5 1.5 0 0 1 1.5 1.5v9.5H5A1.5 1.5 0 0 1 3.5 12z"/><path d="M3.5 12A1.5 1.5 0 0 1 5 10.5h8"/>' },
  Win31_GettingStarted: { label: 'Getting Started', icon: '<rect x="3.5" y="2.5" width="9" height="11" rx="1"/><path d="M6 6h4M6 8.5h4"/>' },
  Win31_HCL: { label: 'Hardware Compatibility List', icon: '<path d="M8 4.2C6.5 3.2 4.5 2.9 2.5 3.2v9.6c2-.3 4 0 5.5 1 1.5-1 3.5-1.3 5.5-1V3.2c-2-.3-4 0-5.5 1zM8 4.2v9.6"/>' },
  Win31_RegCard: { label: 'Registration Card', icon: '<rect x="2" y="4" width="12" height="8" rx="1"/><path d="M4.5 7h4M4.5 9.5h2.5"/><path d="M10.5 6.2h1.6v1.6h-1.6z"/>' },
  Win31_Coupon: { label: 'Low-Density Disk Coupon', icon: '<path d="M2 5h12v2a1 1 0 0 0 0 2v2H2V9a1 1 0 0 0 0-2z"/><path d="M6.5 5.5v1M6.5 7.5v1M6.5 9.5v1"/>' },
  Win31_DiskPacket: { label: 'Disk Packet', icon: '<rect x="2" y="4" width="12" height="9" rx="1"/><path d="M2.5 4.8L8 8.6l5.5-3.8"/>' },
};
const DISK_ICON = '<path d="M3 2.5h8.5L13 4v9.5H3z"/><path d="M5.5 2.5V6h5V2.5M5 13.5v-4h6v4"/>';

export const WIN31_BOX: Accessory = {
  id: 'win31-box',
  name: 'Windows 3.1',
  description: '1992 · boxed',
  icon: ICON,
  model: MODEL,
  footprint: { w: 0.24, d: 0.075, h: 0.3 },
  clearance: { w: 0.4, d: 0.37 },   // the compact arrangement (arrange() below); spread out when there is room
  spawn: spawnWin31Box,
};

async function spawnWin31Box(ctx: AccessoryContext): Promise<AccessoryInstance> {
  const scene = await ctx.loadGlb(MODEL);
  const root = new THREE.Group();
  root.name = 'Accessory_win31-box';
  // Everything that sits in or on the box moves with it: the carton (its origin is the box's bottom centre).
  const carton = new THREE.Group();
  carton.name = 'Win31_Carton';
  root.add(carton);
  carton.add(...scene.children.slice());

  /** The glTF node called `name` (its original name is kept in userData.name; meshes inside it are not nodes). */
  const get = (name: string) => {
    let found: THREE.Object3D | undefined;
    carton.traverse((o) => { if (!found && o.userData.name === name) found = o; });
    found ??= carton.getObjectByName(name);
    if (!found) throw new Error(`windows-31-box.glb: no node named ${name}`);
    return found;
  };
  get('Win31_Box');   // (checked: the carton itself)
  const lid = get('Win31_Box_Lid'), flapL = get('Win31_Box_DustFlap_L'), flapR = get('Win31_Box_DustFlap_R');
  const papers = PAPERS.map(get);
  const packet = get('Win31_DiskPacket'), packetFlap = get('Win31_DiskPacket_Flap');
  const disks = WIN31_DISKS.map(get);
  for (const d of disks) {
    if (d.parent !== packet || !d.getObjectByName(`${d.name}_Label`) || !d.getObjectByName(`${d.name}_Shutter`) || carton.getObjectByName(d.name) !== d) {
      throw new Error(`windows-31-box.glb: ${d.name} is not a disk in the packet with its label and shutter`);
    }
  }
  /** What comes out of the box, in chooser order. */
  const items = [...papers, packet];

  // ---- Look --------------------------------------------------------------------------------------------------
  const mats = new Set<THREE.Material>();
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    m.castShadow = m.receiveShadow = true;
    for (const mat of ([] as THREE.Material[]).concat(m.material)) mats.add(mat);
  });
  for (const mat of mats) {
    const p = mat as THREE.MeshPhysicalMaterial;
    // Printed board and paper: matte. Blender's specular export makes the glossy highlight read as washed-out print.
    if (p.isMeshPhysicalMaterial && p.metalness < 0.5) p.specularIntensity = Math.min(p.specularIntensity, 0.4);
    for (const v of Object.values(mat)) if (v instanceof THREE.Texture) { v.anisotropy = Math.max(v.anisotropy, Math.min(8, ctx.maxAnisotropy)); v.needsUpdate = true; }
  }

  // ---- Rest pose (packed): pack away returns every part to it ------------------------------------------------
  const rest = new Map<THREE.Object3D, Rest>();
  for (const o of [lid, flapL, flapR, ...papers, packet, packetFlap, ...disks]) {
    rest.set(o, { parent: o.parent!, pos: o.position.clone(), quat: o.quaternion.clone(), scale: o.scale.clone() });
  }
  // Sizes of each item (x across, y up, z thick), measured as packed (no rotations: README).
  root.updateMatrixWorld(true);
  const size = new Map<THREE.Object3D, THREE.Vector3>();
  for (const o of [...papers, packet, ...disks]) size.set(o, new THREE.Box3().setFromObject(o).getSize(new THREE.Vector3()));
  const packetHeld = () => rest.get(packet)!.pos.clone().setY(BOX_RIM + size.get(packet)!.y / 2 + CLEAR);   // carton frame
  /** An item's slot, lifted clear of the box (carton frame). */
  const lifted = (o: THREE.Object3D) => rest.get(o)!.pos.clone().setY(BOX_RIM + size.get(o)!.y / 2 + CLEAR);

  const where = new Map<THREE.Object3D, Where>([...items, ...disks].map((o) => [o, 'in']));
  const isIn = (o: THREE.Object3D) => where.get(o) === 'in';
  const tl = new Timeline();
  let lidOpen = false, packetOpen = false;
  let version = 0;
  const verb = matchMedia('(pointer: coarse)').matches ? 'Tap' : 'Click';

  /** A point in the carton's frame, in the root's (the carton may be turned towards the camera, and moved). */
  const inRoot = (v: THREE.Vector3) => v.clone().applyQuaternion(carton.quaternion).add(carton.position);
  const [ug, gs, hcl, reg, coupon] = papers;

  type Shape = 'wide' | 'tall' | 'compact' | 'pile' | 'stack' | 'heap';
  type Layout = { at: Map<THREE.Object3D, THREE.Vector3>; onto: Map<THREE.Object3D, THREE.Object3D> };
  /**
   * The laid-out arrangement as a block, positions from its back left corner (x right, z towards the front, y up),
   * and what lies on what (`onto`: it is carried along when what it lies on is dragged):
   *  - wide: the User's Guide over the packet; Getting Started with the HCL booklet on it over the registration card
   *    with the coupon on it; the disks in a 2 x 3 grid beside them;
   *  - tall: the same, with the disks in a 3 x 2 grid below;
   *  - compact (for a crowded or close-up view): Getting Started and the HCL on the User's Guide, the card with the
   *    coupon below them; the packet, and the disks in a cascade below it;
   *  - pile / stack (the smallest, where nothing else is in view): the books and cards in one pile, each a little
   *    further right and forward so an edge of each shows, and the packet beside it (pile) or in front (stack) with
   *    the six disks fanned out on it; heap (the last resort): all of it in one pile, the packet on top.
   * Only the parts in `set` are laid (the rest keep their places in the block, empty); something lies on another
   * only if both are in it.
   */
  function arrange(shape: Shape, set: Set<THREE.Object3D>): Layout & { w: number; d: number } {
    const at = new Map<THREE.Object3D, THREE.Vector3>(), onto = new Map<THREE.Object3D, THREE.Object3D>();
    const sz = (o: THREE.Object3D) => size.get(o)!;   // x across, y becomes depth when laid, z thickness
    const lay = (o: THREE.Object3D, x: number, z: number, on?: THREE.Object3D) => {
      if (on && !set.has(on)) on = undefined;
      const under = on ? at.get(on)!.y + sz(on).z / 2 - 0.0004 : 0;
      at.set(o, new THREE.Vector3(x + sz(o).x / 2, under + sz(o).z / 2 + 0.0004, z + sz(o).y / 2));
      if (on) onto.set(o, on);
    };
    const zOf = (o: THREE.Object3D) => at.get(o)!.z - sz(o).y / 2;
    const dw = sz(disks[0]).x + DISK_GAP, dd = sz(disks[0]).y + DISK_GAP;
    let w: number, d: number;
    if (shape === 'pile' || shape === 'stack' || shape === 'heap') {
      let under: THREE.Object3D | undefined;
      [ug, gs, hcl, reg, coupon].forEach((o, i) => { lay(o, i * 0.007, i * 0.012, under); if (set.has(o)) under = o; });
      const pw = sz(ug).x + 4 * 0.007, pd = sz(ug).y + 4 * 0.012;
      const [px, pz] = shape === 'pile' ? [pw + GAP, 0] : shape === 'stack' ? [0, pd + GAP] : [0.012, pd - sz(packet).y - 0.004];
      lay(packet, px, pz, shape === 'heap' ? under : undefined);
      disks.forEach((dk, i) => lay(dk, px + 0.006 + i * 0.018, pz + 0.004 + i * 0.0015, i ? disks[i - 1] : packet));
      w = shape === 'pile' ? px + sz(packet).x : Math.max(pw, px + sz(packet).x);
      d = shape === 'pile' ? Math.max(pd, sz(packet).y) : Math.max(pd, pz + sz(packet).y);
    } else if (shape === 'compact') {
      lay(ug, 0, 0);
      lay(gs, 0, 0, ug);                                                          // on the guide, its front edge showing
      lay(hcl, sz(gs).x - sz(hcl).x - 0.006, 0.006, gs);
      const zr = sz(ug).y + GAP;
      lay(reg, 0, zr);
      lay(coupon, sz(reg).x - sz(coupon).x - 0.006, zr + sz(reg).y - sz(coupon).y - 0.004, reg);
      const x2 = Math.max(sz(ug).x, sz(reg).x) + GAP;
      lay(packet, x2, 0);
      const z2 = sz(packet).y + GAP + 0.008, sx = 0.016, sd = 0.02;              // each disk on the last, a step right and forward
      disks.forEach((dk, i) => lay(dk, x2 + i * sx, z2 + i * sd, i ? disks[i - 1] : undefined));
      w = x2 + Math.max(sz(packet).x, sz(disks[0]).x + 5 * sx);
      d = Math.max(zr + sz(reg).y, z2 + sz(disks[0]).y + 5 * sd);
    } else {
      const col1 = Math.max(sz(ug).x, sz(packet).x), col2 = Math.max(sz(gs).x, sz(reg).x);
      lay(ug, 0, 0);
      lay(packet, 0, sz(ug).y + GAP + 0.01);                                       // (room for its flap, which stands up at its back edge)
      const x2 = col1 + GAP;
      lay(gs, x2, 0);
      lay(hcl, x2 + sz(gs).x - sz(hcl).x - 0.006, 0.006, gs);                    // on Getting Started, its left edge showing
      const zr = sz(gs).y + GAP;
      lay(reg, x2, zr);
      lay(coupon, x2 + sz(reg).x - sz(coupon).x - 0.006, zr + sz(reg).y - sz(coupon).y - 0.004, reg);   // on the card
      const depth = Math.max(zOf(packet) + sz(packet).y, zr + sz(reg).y);
      if (shape === 'wide') {
        const x3 = x2 + col2 + GAP;
        disks.forEach((dk, i) => lay(dk, x3 + (i % 2) * dw, (i >> 1) * dd));
        w = x3 + 2 * dw - DISK_GAP;
        d = Math.max(depth, 3 * dd - DISK_GAP);
      } else {
        w = x2 + col2;
        const x0 = (w - (3 * dw - DISK_GAP)) / 2;
        disks.forEach((dk, i) => lay(dk, x0 + (i % 3) * dw, depth + GAP + Math.floor(i / 3) * dd));
        d = depth + GAP + 2 * dd - DISK_GAP;
      }
    }
    for (const o of [...at.keys()]) if (!set.has(o)) at.delete(o);
    return { at, onto, w, d };
  }

  /** World boxes of the parts already out on the table (laid-out arrangements keep clear of them). */
  const outBoxes = () => [...items, ...disks].filter((o) => where.get(o) === 'out').map((o) => new THREE.Box3().setFromObject(o));
  /** The world box of part `o` laid at `q` (root frame). */
  const laidBox = (o: THREE.Object3D, q: THREE.Vector3) => {
    const s = size.get(o)!, w = root.localToWorld(q.clone());
    return new THREE.Box3(new THREE.Vector3(w.x - s.x / 2, w.y - s.z / 2, w.z - s.y / 2), new THREE.Vector3(w.x + s.x / 2, w.y + s.z / 2, w.z + s.y / 2));
  };
  /**
   * Cost of laying the parts of `at` (root frame) where they are given. Standing in something (the machine, the box,
   * what is already out) or off the table is worst, then out of the home view (never, while any visible spot will
   * do), then hidden from the camera (behind the box, the machine, the placard).
   */
  const layCost = (at: Map<THREE.Object3D, THREE.Vector3>, also: THREE.Box3[]) => {
    let cost = 0;
    for (const [o, q] of at) {
      const b = laidBox(o, q);
      b.max.y += 0.01;
      const v = ctx.view(b, root, also);
      cost += (v.out > 0 ? 40 + Math.min(v.out, 1) * 10 : 0) + (ctx.blocked(b, root, also) ? 60 : 0) + v.hidden * 8;
    }
    return cost;
  };

  /**
   * Nudge whatever of a chosen arrangement would still stand in something (or hang off the table) to the nearest
   * free spot that is as much in view: each pile (a part and what lies on it) as one, in order, each keeping clear of
   * those before it.
   */
  function unblock(at: Map<THREE.Object3D, THREE.Vector3>, onto: Map<THREE.Object3D, THREE.Object3D>, also: THREE.Box3[]) {
    root.updateMatrixWorld(true);
    const base = (o: THREE.Object3D) => { while (onto.has(o) && at.has(onto.get(o)!)) o = onto.get(o)!; return o; };
    const piles = new Map<THREE.Object3D, THREE.Object3D[]>();
    for (const o of at.keys()) { const b = base(o); piles.set(b, [...(piles.get(b) ?? []), o]); }
    const taken = [...also];
    for (const pile of piles.values()) {
      const box = (dx: number, dz: number) => pile.reduce((u, o) => u.union(laidBox(o, at.get(o)!.clone().add(new THREE.Vector3(dx, 0, dz)))), new THREE.Box3());
      const seen = ctx.view(box(0, 0), root, taken, true).out === 0;
      const ok = (b: THREE.Box3) => !ctx.blocked(b, root, taken) && (!seen || ctx.view(b, root, taken, true).out === 0);
      let d: [number, number] | null = ok(box(0, 0)) ? [0, 0] : null;
      for (let r = 0.02; !d && r <= 0.5; r += 0.02) {
        for (let i = 0; i < 16 && !d; i++) {
          const dx = r * Math.cos(i * Math.PI / 8), dz = r * Math.sin(i * Math.PI / 8);
          if (ok(box(dx, dz))) d = [dx, dz];
        }
      }
      // (Nowhere free in view: anywhere free rather than in something.)
      for (let r = 0.02; !d && seen && r <= 0.6; r += 0.02) {
        for (let i = 0; i < 16 && !d; i++) {
          const dx = r * Math.cos(i * Math.PI / 8), dz = r * Math.sin(i * Math.PI / 8);
          if (!ctx.blocked(box(dx, dz), root, taken)) d = [dx, dz];
        }
      }
      d ??= [0, 0];
      for (const o of pile) at.get(o)!.add(new THREE.Vector3(d[0], 0, d[1]));
      taken.push(box(0, 0).expandByScalar(0.004));
    }
  }

  /**
   * Where the parts in `set` go, in the root's frame. Each arrangement (wide, tall, compact, then pile and stack, the
   * smallest) is tried beside, in front of and behind the box, and anywhere on the table where the whole block is in
   * the home view and clear of everything; the best few of those (nearest the box, the middle of the view and the
   * camera) are then scored part by part (layCost): wholly in view first, then free, then not hidden. So it is never
   * laid out of view while any visible spot will take it, and shrinks to a pile where the view is tight.
   */
  function chooseLayout(set: Set<THREE.Object3D>): Layout {
    root.updateMatrixWorld(true);
    const c = carton.position, yaw = carton.rotation.y, rp = root.position;
    const hw = (0.235 * Math.abs(Math.cos(yaw)) + 0.07 * Math.abs(Math.sin(yaw))) / 2, hd = (0.235 * Math.abs(Math.sin(yaw)) + 0.07 * Math.abs(Math.cos(yaw))) / 2;
    const bx = { minX: c.x - hw, maxX: c.x + hw, minZ: c.z - hd, maxZ: c.z + hd };
    const out = Math.sign(rp.x + c.x) || 1;   // the machine stands at x = 0
    const own = new THREE.Box3(root.localToWorld(new THREE.Vector3(bx.minX, 0, bx.minZ)), root.localToWorld(new THREE.Vector3(bx.maxX, 0.3, bx.maxZ)));   // the box, open
    const also = [own, ...outBoxes()];
    const tb = ctx.table();
    const centre = own.getCenter(new THREE.Vector3());
    const PEN: Record<Shape, number> = { wide: 0, tall: 0, compact: 0.4, pile: 0.8, stack: 0.8, heap: 1.2 };
    type Cand = { a: ReturnType<typeof arrange>; x0: number; z0: number; pre: number; near: boolean };
    const cands: Cand[] = [];
    for (const shape of ['wide', 'tall', 'compact', 'pile', 'stack', 'heap'] as const) {
      const a = arrange(shape, set);
      if (!a.at.size) continue;
      /** Preference before scoring the parts: near the box, the middle of the view, the camera; spread out. */
      const pre = (block: THREE.Box3, v = ctx.view(block, root, also)) =>
        PEN[shape] + v.hidden * 6 + v.off * 0.8 + v.dist * 0.4 + block.getCenter(new THREE.Vector3()).distanceTo(centre) * 0.8;
      const blockAt = (x0: number, z0: number) => new THREE.Box3(new THREE.Vector3(rp.x + x0, rp.y, rp.z + z0), new THREE.Vector3(rp.x + x0 + a.w, rp.y + 0.04, rp.z + z0 + a.d));
      // Beside, in front of and behind the box.
      const anchors: [number, number][] = [];
      for (const side of [out, -out]) {
        const x0 = side > 0 ? bx.maxX + 0.03 : bx.minX - 0.03 - a.w;
        for (const z0 of [c.z - a.d / 2, bx.minZ - 0.02, bx.maxZ + 0.02 - a.d]) anchors.push([x0, z0]);
        for (const x0f of [c.x - a.w / 2, side > 0 ? bx.minX : bx.maxX - a.w]) anchors.push([x0f, bx.maxZ + 0.03]);
      }
      for (const x0 of [bx.minX + 0.06, bx.maxX - 0.06 - a.w]) anchors.push([x0, bx.minZ - 0.03 - a.d]);
      for (const [x0, z0] of anchors) cands.push({ a, x0, z0, pre: pre(blockAt(x0, z0)), near: true });
      // Anywhere on the table the whole block is in view and clear.
      for (let x0 = tb.min.x + 0.03 - rp.x; x0 + a.w <= tb.max.x - 0.03 - rp.x; x0 += 0.03) {
        for (let z0 = tb.min.z + 0.03 - rp.z; z0 + a.d <= tb.max.z - 0.03 - rp.z; z0 += 0.03) {
          const block = blockAt(x0, z0);
          if (ctx.view(block, root, undefined, true).out > 0 || ctx.blocked(block, root, also)) continue;
          const v = ctx.view(block, root, also);
          if (v.hidden > 0.25) continue;   // (behind the box, the machine or the placard from the camera)
          cands.push({ a, x0, z0, pre: pre(block, v), near: false });
        }
      }
    }
    // The best few open spots, and every spot by the box, scored part by part.
    const open = cands.filter((k) => !k.near).sort((p, q) => p.pre - q.pre).slice(0, 24);
    let best: Layout & { cost: number } | null = null;
    for (const k of [...open, ...cands.filter((q) => q.near)]) {
      const at = new Map<THREE.Object3D, THREE.Vector3>();
      for (const [o, p] of k.a.at) at.set(o, new THREE.Vector3(k.x0 + p.x, p.y, k.z0 + p.z));
      const cost = k.pre * 0.5 + layCost(at, also);
      if (!best || cost < best.cost) best = { at, onto: k.a.onto, cost };
    }
    unblock(best!.at, best!.onto, also);
    return best!;
  }

  /** The disks in a 3 x 2 (or 2 x 3) grid beside the packet on the table, wherever it is most free and in view (root frame). */
  function chooseDiskGrid(set: THREE.Object3D[]): Map<THREE.Object3D, THREE.Vector3> {
    root.updateMatrixWorld(true);
    const pb = new THREE.Box3().setFromObject(packet);
    const lo = root.worldToLocal(pb.min.clone()), hi = root.worldToLocal(pb.max.clone());
    const s = size.get(disks[0])!, dw = s.x + DISK_GAP, dd = s.y + DISK_GAP, y = s.z / 2 + 0.0004;
    const also = [pb, ...outBoxes()];
    let best: { at: Map<THREE.Object3D, THREE.Vector3>; cost: number } | null = null;
    let i = 0;
    for (const [cols, rows] of [[3, 2], [2, 3]]) {
      const w = cols * dw - DISK_GAP, d = rows * dd - DISK_GAP, cx = (lo.x + hi.x) / 2, cz = (lo.z + hi.z) / 2;
      const anchors: [number, number][] = [];
      for (const far of [0.02, 0.12, 0.24]) {
        anchors.push([hi.x + far, cz - d / 2], [lo.x - far - w, cz - d / 2], [cx - w / 2, hi.z + far], [cx - w / 2, lo.z - far - d]);
        anchors.push([hi.x + far, lo.z], [hi.x + far, hi.z - d], [lo.x - far - w, lo.z], [lo.x - far - w, hi.z - d]);
      }
      for (const [x0, z0] of anchors) {
        const at = new Map<THREE.Object3D, THREE.Vector3>();
        set.forEach((dk, k) => at.set(dk, new THREE.Vector3(x0 + (k % cols) * dw + s.x / 2, y, z0 + Math.floor(k / cols) * dd + s.y / 2)));
        const cost = i++ * 0.003 + layCost(at, also);
        if (!best || cost < best.cost) best = { at, cost };
      }
    }
    unblock(best!.at, new Map(), also);
    return best!.at;
  }

  // ---- Choosers ----------------------------------------------------------------------------------------------
  function boxChooser(): AccessoryChooser {
    return {
      title: 'In the box', owner: root,
      anchor: () => carton.localToWorld(new THREE.Vector3(0, 0.3, 0)),
      rows: items.filter(isIn).map((o) => ({ id: o.name, label: LABELS[o.name].label, icon: LABELS[o.name].icon, obj: o })),
      pick: (id) => { const o = items.find((x) => x.name === id); if (o) pickItem(o, true); },
      all: { label: 'Unbox everything', run: () => { unboxAll(); } },
    };
  }
  function packetChooser(): AccessoryChooser {
    return {
      title: 'In the disk packet', owner: root,
      anchor: () => packet.localToWorld(new THREE.Vector3(0, 0, 0.03)),
      rows: disks.filter(isIn).map((d, _i) => ({ id: d.name, label: `Disk ${disks.indexOf(d) + 1}`, icon: DISK_ICON, obj: d })),
      pick: (id) => { const d = disks.find((x) => x.name === id); if (d) pickDisk(d, true); },
      all: { label: 'Take out all disks', run: () => { takeAllDisks(); } },
    };
  }
  const showBoxChooser = () => { if (lidOpen && items.some(isIn)) ctx.choose(boxChooser()); else ctx.choose(null); };
  const showPacketChooser = () => { if (packetOpen && where.get(packet) === 'out' && disks.some(isIn)) ctx.choose(packetChooser()); else ctx.choose(null); };

  // ---- Steps -------------------------------------------------------------------------------------------------
  function openBox(chooser = true) {
    lidOpen = true;
    turnTo(tl, lid, 0, 0.6, 'x', LID_OPEN);
    turnTo(tl, flapL, 0.35, 0.45, 'z', DUST_FLAP_OPEN);
    tl.add(0.4, 0.45, () => {}, { end: chooser ? showBoxChooser : undefined });
    turnTo(tl, flapR, 0.4, 0.45, 'z', -DUST_FLAP_OPEN);
    version++;
  }

  function closeBox(t: number): number {
    lidOpen = false;
    turnTo(tl, flapL, t, 0.4, 'z', 0);
    turnTo(tl, flapR, t + 0.05, 0.4, 'z', 0);
    turnTo(tl, lid, t + 0.3, 0.55, 'x', 0);
    version++;
    return t + 0.85;
  }

  /** The hand item for a part lying face up (papers, the packet, disks). */
  function handFor(o: THREE.Object3D, label: string, start: THREE.Vector3, fromChooser: boolean, back: () => void, after: () => void): HandItem {
    return {
      obj: o, label, rest: size.get(o)!.z / 2 + 0.0004,
      quat: (yaw) => new THREE.Quaternion().setFromAxisAngle(UP, yaw).multiply(LAY),
      start: { x: start.x, z: start.z, yaw: carton.rotation.y },
      place: () => { where.set(o, 'out'); version++; if (fromChooser) after(); },
      cancel: () => { back(); version++; },
    };
  }

  /** Lift a paper or the packet out of the open box into the hand. */
  function pickItem(o: THREE.Object3D, fromChooser: boolean): boolean {
    if (tl.busy || !lidOpen || !isIn(o)) return false;
    ctx.choose(null);
    where.set(o, 'lifting');
    // Starts beside the box, where "Unbox everything" would lay it, until the pointer moves.
    const spot = root.localToWorld(chooseLayout(new Set([o])).at.get(o)!.clone());
    tweenTo(tl, o, 0, 0.4, { pos: inRoot(lifted(o)) }, {
      yEase: easeOut, begin: () => root.attach(o),
      end: () => {
        where.set(o, 'hand');
        ctx.hold(handFor(o, LABELS[o.name].label, spot, fromChooser, () => returnItem(o, fromChooser), showBoxChooser));
      },
    });
    version++;
    return true;
  }

  /** Back into its slot in the box (Esc while holding it). */
  function returnItem(o: THREE.Object3D, reopen: boolean) {
    where.set(o, 'in');
    const r = rest.get(o)!;
    tweenTo(tl, o, 0, 0.45, { pos: lifted(o), quat: r.quat }, { yEase: easeOut, begin: () => carton.attach(o) });
    tweenTo(tl, o, 0.45, 0.4, { pos: r.pos }, { end: reopen ? showBoxChooser : undefined });
  }

  /** Where a disk is when slid out of the packet's opening (packet frame). */
  const slidOut = (d: THREE.Object3D) => rest.get(d)!.pos.clone().add(new THREE.Vector3(0, DISK_RISE, 0.03));

  /** Slide a disk out of the open packet on the table into the hand. */
  function pickDisk(d: THREE.Object3D, fromChooser: boolean): boolean {
    if (tl.busy || !packetOpen || where.get(packet) !== 'out' || !isIn(d)) return false;
    ctx.choose(null);
    where.set(d, 'lifting');
    const spot = root.localToWorld(chooseDiskGrid([d]).get(d)!.clone());
    tweenTo(tl, d, 0, 0.4, { pos: slidOut(d) }, {
      ease: easeOut,
      end: () => {
        root.attach(d);
        where.set(d, 'hand');
        ctx.hold(handFor(d, `Disk ${disks.indexOf(d) + 1}`, spot, fromChooser, () => returnDisk(d, fromChooser), showPacketChooser));
      },
    });
    version++;
    return true;
  }

  function returnDisk(d: THREE.Object3D, reopen: boolean) {
    where.set(d, 'in');
    const r = rest.get(d)!;
    tweenTo(tl, d, 0, 0.45, { pos: slidOut(d), quat: r.quat }, { yEase: easeOut, begin: () => packet.attach(d) });
    tweenTo(tl, d, 0.45, 0.35, { pos: r.pos }, { end: reopen ? showPacketChooser : undefined });
  }

  function setPacketFlap(open: boolean, then?: () => void) {
    packetOpen = open;
    turnTo(tl, packetFlap, 0, 0.45, 'x', open ? PACKET_FLAP_LAID : 0);
    if (then) tl.add(0, 0.45, () => {}, { end: then });
    version++;
  }

  /** Lay out everything still in the box ("Unbox everything"). */
  function unboxAll(): boolean {
    if (tl.busy || !items.some(isIn)) return false;
    ctx.choose(null);
    if (!lidOpen) { openBox(false); tl.finish(); }
    const set = new Set<THREE.Object3D>(items.filter(isIn));
    if (set.has(packet)) disks.forEach((d) => set.add(d));
    const { at, onto } = chooseLayout(set);
    // About 3 s in all, everything overlapping. The books and cards, one after another: straight up out of the box,
    // then out and down, turning face up (whatever lies on another lands after it, and then goes with it when dragged).
    const PS = 0.22, UP_T = 0.45, LAY_T = 0.6;
    const out = papers.filter((o) => set.has(o));
    out.forEach((o, j) => {
      const t = j * PS, on = onto.get(o);
      where.set(o, 'out');
      tweenTo(tl, o, t, UP_T, { pos: inRoot(lifted(o)) }, { begin: () => root.attach(o) });
      tweenTo(tl, o, t + UP_T, LAY_T, { pos: at.get(o), quat: LAY }, { yEase: easeIn, end: on ? () => on.attach(o) : undefined });
    });
    if (set.has(packet)) {
      // The packet, while the papers are still coming out: up out of the box, flap open in the air, the disks rise out
      // of it together (a small stagger), it is laid down, then the disks are laid (on it, if they go on it).
      const t0 = Math.min(0.8, out.length * PS);
      const held = inRoot(packetHeld());
      where.set(packet, 'out');
      tweenTo(tl, packet, t0, 0.45, { pos: held }, { begin: () => root.attach(packet) });
      turnTo(tl, packetFlap, t0 + 0.45, 0.3, 'x', PACKET_FLAP_OPEN);
      const td = t0 + 0.75, DS = 0.06;
      disks.forEach((d, i) => {
        const r = rest.get(d)!, rise = held.clone().add(r.pos.clone().applyQuaternion(carton.quaternion)).add(new THREE.Vector3(0, DISK_RISE, 0));
        const on = onto.get(d);
        where.set(d, 'out');
        tweenTo(tl, d, td + i * DS, 0.25, { pos: rise }, { ease: easeOut, begin: () => root.attach(d) });
        tweenTo(tl, d, td + 0.4 + i * DS, 0.6, { pos: at.get(d), quat: LAY }, { yEase: easeIn, end: on ? () => on.attach(d) : undefined });
      });
      const tp = td + (disks.length - 1) * DS + 0.05;   // once the last disk has started out of it
      const onP = onto.get(packet);
      tweenTo(tl, packet, tp, 0.45, { pos: at.get(packet), quat: LAY }, { yEase: easeIn, end: onP ? () => onP.attach(packet) : undefined });
      turnTo(tl, packetFlap, tp, 0.45, 'x', PACKET_FLAP_LAID);
      packetOpen = true;
    }
    version++;
    return true;
  }

  /** Every disk still in the packet on the table, out into a grid beside it ("Take out all disks"). */
  function takeAllDisks(): boolean {
    if (tl.busy || where.get(packet) !== 'out' || !disks.some(isIn)) return false;
    ctx.choose(null);
    let t = 0;
    if (!packetOpen) { setPacketFlap(true); t = 0.45; }
    const set = disks.filter(isIn), at = chooseDiskGrid(set);
    set.forEach((d, i) => {
      const s = t + i * 0.07;
      where.set(d, 'out');
      tweenTo(tl, d, s, 0.35, { pos: slidOut(d) }, { ease: easeOut });
      tweenTo(tl, d, s + 0.35, 0.55, { pos: at.get(d), quat: LAY }, { yEase: easeIn, begin: () => root.attach(d) });
    });
    version++;
    return true;
  }

  /** Every part back in the box, wherever it is, and the box closed. */
  function packAway() {
    tl.finish();               // (a lift ending here hands its part over: let go of it next)
    ctx.letGo(root);
    ctx.choose(null);
    const away = (o: THREE.Object3D) => where.get(o) !== 'in';
    if (![...items, ...disks].some(away) && !lidOpen && !packetOpen) return;
    let t0 = 0;
    if (!lidOpen) { turnTo(tl, lid, 0, 0.4, 'x', LID_OPEN); t0 = 0.3; }   // (closed over an empty box: open it to put things in)
    let end = t0;
    // The packet first (it goes in at the back): up above the box, flap open, the disks back in, flap shut, down in.
    if (away(packet) || disks.some(away)) {
      const held = packetHeld(), pr = rest.get(packet)!;
      tweenTo(tl, packet, t0, 0.6, { pos: held, quat: pr.quat }, { yEase: easeOut, begin: () => carton.attach(packet) });
      turnTo(tl, packetFlap, t0, 0.6, 'x', PACKET_FLAP_OPEN);
      [...disks].reverse().forEach((d, i) => {   // (the top of a cascade first)
        if (!away(d)) return;
        const r = rest.get(d)!, t = t0 + 0.65 + i * 0.1;
        tweenTo(tl, d, t, 0.5, { pos: r.pos.clone().add(new THREE.Vector3(0, DISK_RISE, 0)), quat: r.quat }, { yEase: easeOut, begin: () => packet.attach(d) });
        tweenTo(tl, d, t + 0.5, 0.35, { pos: r.pos });
      });
      const tf = t0 + 0.65 + (disks.length - 1) * 0.1 + 0.85;
      turnTo(tl, packetFlap, tf, 0.3, 'x', 0);
      tweenTo(tl, packet, tf + 0.3, 0.45, { pos: pr.pos });
      end = tf + 0.75;
    } else if (packetOpen) {
      turnTo(tl, packetFlap, t0, 0.3, 'x', 0);
    }
    // The books and cards, each in its own slot (back ones first): up above the box, upright, then down in.
    [...papers].reverse().forEach((o, k) => {
      if (!away(o)) return;
      const r = rest.get(o)!, t = t0 + 0.2 + k * 0.18;
      tweenTo(tl, o, t, 0.6, { pos: lifted(o), quat: r.quat }, { yEase: easeOut, begin: () => carton.attach(o) });
      tweenTo(tl, o, t + 0.6, 0.45, { pos: r.pos });
      end = Math.max(end, t + 1.05);
    });
    for (const o of [...items, ...disks]) where.set(o, 'in');
    packetOpen = false;
    closeBox(end);
    version++;
  }

  /** The next step, as clicks would do it: open the box, then unbox everything. */
  function step(): boolean {
    if (tl.busy) return false;
    if (!lidOpen) { openBox(); return true; }
    return unboxAll();
  }

  /** The child of the root that `o` is in (what a drag moves). */
  const topOf = (o: THREE.Object3D): THREE.Object3D | null => {
    for (let n: THREE.Object3D | null = o; n; n = n.parent) if (n.parent === root) return n;
    return null;
  };
  /** The part (item or disk) that `hit` belongs to, if any. */
  const partOf = (hit: THREE.Object3D): THREE.Object3D | null => {
    for (let n: THREE.Object3D | null = hit; n && n !== root; n = n.parent) if (where.has(n)) return n;
    return null;
  };

  const r3 = (v: THREE.Vector3) => v.toArray().map((x) => Math.round(x * 10000) / 10000);
  const names = (f: (o: THREE.Object3D) => boolean, of = [...items, ...disks]) => of.filter(f).map((o) => o.name);
  return {
    root,
    get version() { return version; },
    get busy() { return tl.busy; },
    face(yaw) { carton.rotation.y = yaw; carton.updateMatrixWorld(true); version++; },
    body: {
      obj: carton, rest: 0,
      quat: (yaw) => new THREE.Quaternion().setFromAxisAngle(UP, yaw),
    },
    update(dt) { if (tl.update(dt)) version++; },
    target(hit): AccessoryTarget | null {
      if (tl.busy) return null;
      let part = partOf(hit);
      const w = part ? where.get(part) : undefined;
      if (w === 'lifting' || w === 'hand') return null;
      // A disk still in a closed packet (or one in the box) counts as the packet.
      if (part && disks.includes(part) && w === 'in' && !(packetOpen && where.get(packet) === 'out')) part = packet;
      if (part && isIn(part) && !disks.includes(part)) {
        // In the box: picked out of it once the box is open; otherwise a click on the box.
        if (lidOpen) return { hint: `${verb} to take out the ${LABELS[part.name].label}`, click: () => { pickItem(part!, false); }, highlight: part };
        part = null;
      }
      if (part === packet) {
        const hint = !packetOpen ? `${verb} to open the disk packet · drag to move` : disks.some(isIn) ? `${verb} for the disks · drag to move` : `${verb} to close the disk packet · drag to move`;
        const click = () => { if (!packetOpen) setPacketFlap(true, showPacketChooser); else if (disks.some(isIn)) showPacketChooser(); else setPacketFlap(false); };
        return { hint, click, drag: topOf(packet) ?? undefined, highlight: packet };
      }
      if (part && disks.includes(part) && isIn(part)) {
        return { hint: `${verb} to take out Disk ${disks.indexOf(part) + 1}`, click: () => { pickDisk(part!, false); }, highlight: part };
      }
      if (part) { const top = topOf(part); return top ? { hint: 'Drag to move', drag: top } : null; }
      // The box itself.
      if (!lidOpen) return { hint: `${verb} to open the box · drag to move`, click: () => { if (!tl.busy) openBox(); }, drag: carton, highlight: carton };
      if (items.some(isIn)) return { hint: `${verb} for the contents · drag to move`, click: showBoxChooser, drag: carton, highlight: carton };
      return { hint: `${verb} to close the box · drag to move`, click: () => { if (!tl.busy) closeBox(0); }, drag: carton, highlight: carton };
    },
    actions() {
      const touched = lidOpen || packetOpen || [...items, ...disks].some((o) => !isIn(o));
      return touched ? [{ label: 'Pack away Windows 3.1', run: packAway }] : [];
    },
    step,
    pick(name) {
      const o = [...items, ...disks].find((x) => x.name === name);
      if (!o || tl.busy) return false;
      // (Scripted: open what it is in first, the box or the packet on the table.)
      if (!disks.includes(o) && !lidOpen) { openBox(false); tl.finish(); }
      if (disks.includes(o) && where.get(packet) === 'out' && !packetOpen) { setPacketFlap(true); tl.finish(); }
      return disks.includes(o) ? pickDisk(o, false) : pickItem(o, false);
    },
    unboxAll,
    reset: packAway,
    finish() { tl.finish(); version++; },
    state() {
      root.updateMatrixWorld(true);
      const parts: Record<string, unknown> = {};
      for (const o of [...items, ...disks]) {
        parts[o.name] = {
          where: where.get(o), parent: o.parent?.name, world: r3(o.getWorldPosition(new THREE.Vector3())),
          // The way the item's front (its +z) faces: y near 1 when it lies face up.
          front: r3(new THREE.Vector3(0, 0, 1).transformDirection(o.matrixWorld)),
        };
      }
      return {
        state: lidOpen ? 'open' : 'closed', busy: tl.busy, root: r3(root.position), carton: r3(carton.position),
        cartonYaw: Math.round(carton.rotation.y * 1000) / 1000,
        lid: Math.round(lid.rotation.x * 1000) / 1000, packetOpen, packetFlap: Math.round(packetFlap.rotation.x * 1000) / 1000,
        inBox: names((o) => isIn(o), items), inPacket: names((o) => isIn(o), disks),
        inHand: names((o) => where.get(o) === 'hand')[0] ?? null, lifting: names((o) => where.get(o) === 'lifting'),
        placed: names((o) => where.get(o) === 'out'), parts,
      };
    },
    dispose() {
      tl.clear();
      const geos = new Set<THREE.BufferGeometry>(), materials = new Set<THREE.Material>(), textures = new Set<THREE.Texture>();
      root.traverse((o) => {
        const m = o as THREE.Mesh;
        if (!m.isMesh) return;
        geos.add(m.geometry);
        for (const mat of ([] as THREE.Material[]).concat(m.material)) materials.add(mat);
      });
      for (const mat of materials) for (const v of Object.values(mat)) if (v instanceof THREE.Texture && v !== ctx.glossEnv) textures.add(v);
      geos.forEach((g) => g.dispose());
      materials.forEach((m) => m.dispose());
      textures.forEach((t) => t.dispose());
    },
  };
}
