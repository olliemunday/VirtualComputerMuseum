// Accessories: things that can be put on the table beside the machine (the Accessories button in the bottom capsule,
// accessories-menu.ts), such as boxed software that can be unpacked. This file is the list of them and the manager
// that spawns them, places them, takes them away again, and handles the pointer for them.
//
// To add one: write an `Accessory` (src/accessories/types.ts) in its own module under src/accessories/ and add it to
// ACCESSORIES. Its `spawn` loads its model and returns an instance: a root to put on the table (origin at its bottom
// centre), what a pointer over each part can do (`target`), its menu actions, and a `dispose` that frees everything
// it made. The manager does the rest: picked in the menu, it is put in the user's hand (below) to be put down where
// they click; spawned from the console hook it is placed automatically on a free spot beside the machine in the home
// view (accessories/placement.ts). It raycasts the pointer (hover hints, highlight, clicks, dragging across the table
// without passing through the machine or other accessories), shows an accessory's contents chooser
// (accessories/chooser.ts), redraws shadows when anything moves, and disposes it on removal or a machine switch.
//
// The hand (AccessoryContext.hold): something held follows the pointer over the table, a little lifted over a soft
// contact shadow, tinted green where it can be put down (on the table, clear of the machine, its peripherals
// and other things) and red where it cannot. A click puts it down (a short settle); the wheel or Q / E turn
// it in 15 degree steps; Esc or a right-click gives it back. On touch: drag it, lift the finger to put it down.
//
// Rules: each thing on the table has a key (AccessoryInstance list `key`): the accessory's id, or for a `multi` one
// (a package object) `<id>#<copy>`, so every copy put down is its own thing with its own state and disks. Remove takes
// it away for good (AccessoryInstance.removed, then dispose); a machine switch only disposes them (the table is reused
// for the next machine, which could land on them) and media/scene.ts brings them back by key.
import { openPackage } from './package/manifest';
import { packageAccessory } from './package/accessory';
import { ensureTemplates } from './package/media';
import * as THREE from 'three';
import { TABLE_TOP } from './environments';
import { HINT_CSS } from './capture';
import type { View } from './camera';
import type { Accessory, AccessoryContext, AccessoryInstance, AccessoryTarget, SpawnInfo } from './accessories/types';
import { EDGE, findSpot, type TableScene } from './accessories/placement';
import { Timeline, tweenTo, easeOut, easeIn } from './accessories/anim';
import { createChooser } from './accessories/chooser';
import type { HandItem, IntoTarget } from './accessories/types';

export type { Accessory, AccessoryInstance } from './accessories/types';

/** The accessories on offer, in menu order: all from packages (the built-in boxes are packages/, loaded in main.ts). */
export const ACCESSORIES: Accessory[] = [];
/** Accessories from imported packages (src/package): added to or taken off the menu's list at run time. */
export function registerAccessory(def: Accessory) {
  const i = ACCESSORIES.findIndex((a) => a.id === def.id);
  if (i >= 0) ACCESSORIES[i] = def; else ACCESSORIES.push(def);
  for (const cb of [...registered]) cb();
}
const registered = new Set<() => void>();
let allLoaded = false;
/** The packages have all been opened (main.ts): an accessory not registered by now is not coming. */
export function accessoriesLoaded() {
  allLoaded = true;
  for (const cb of [...registered]) cb();
}
/** Resolves true once the accessory (a def id) is registered, false if every package has loaded without it. */
export function whenRegistered(defId: string): Promise<boolean> {
  return new Promise((resolve) => {
    const check = () => {
      const ok = ACCESSORIES.some((a) => a.id === defId);
      if (!ok && !allLoaded) return false;
      registered.delete(check);
      resolve(ok);
      return true;
    };
    if (!check()) registered.add(check);
  });
}
export function unregisterAccessory(id: string) {
  const i = ACCESSORIES.findIndex((a) => a.id === id);
  if (i >= 0) ACCESSORIES.splice(i, 1);
}

const S = 'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"';
/** An accessory's line icon. */
export function accessoryIcon(a: Accessory, size = 48): string {
  return `<svg width="${size}" height="${size}" viewBox="0 0 48 48" ${S} aria-hidden="true">${a.icon}</svg>`;
}

/** What the manager needs to know about the machine on show. */
export type AccessoryStage = {
  /** The table it stands on. */
  table: THREE.Object3D;
  /** Its home view: accessories are placed where this view sees them. */
  home: View;
  /** Everything of it standing on the table (machine, peripherals, monitor, speakers): accessories keep clear of them. */
  parts(): THREE.Object3D[];
};

/**
 * How to spawn: `hand` into the user's hand (what the menu does), `at` (world x, z, turn) instead of a free spot, `pose`
 * (with `hand`) the held part's world pose to start from (taken out of a box: it is lifted from where the box left it).
 */
export type SpawnOpts = {
  hand?: boolean; at?: { x: number; z: number; yaw: number }; pose?: { pos: THREE.Vector3; quat: THREE.Quaternion };
  /** Bring back the copy with this key as it was left (media/scene.ts restoring a table). Without it a new copy is put down. */
  restore?: string;
};
/** One thing on the table. */
export type AccessoryEntry = { key: string; def: Accessory; instance: AccessoryInstance };
/** The accessory id of a key (`pkg:x#copy` -> `pkg:x`). */
export const defIdOf = (key: string) => { const i = key.indexOf('#'); return i < 0 ? key : key.slice(0, i); };
const newCopyId = () => `${Date.now().toString(36)}${crypto.getRandomValues(new Uint32Array(1))[0].toString(36)}`;

export type Accessories = {
  /** The machine on show is ready (accessories can be spawned). */
  bind(stage: AccessoryStage): void;
  /** It is going: take every accessory away (and drop any still loading). */
  unbind(): void;
  /**
   * Put one on the table: in the user's hand to put down (`hand`: what the menu does), or placed automatically.
   * Resolves false when it cannot (already there and not `multi`, no machine, a switch meanwhile).
   */
  spawn(id: string, o?: SpawnOpts): Promise<boolean>;
  /**
   * Put one that is not in the menu on the table (a media item: media/item.ts), as `spawn`. `at`: stand it there
   * (world x, z, turn) instead of on a free spot.
   */
  spawnDef(def: Accessory, o?: SpawnOpts): Promise<boolean>;
  /** Say something in the hint line for a few seconds. */
  notice(text: string, ms?: number): void;
  /** Take it off the table for good (a key, or an accessory id: every copy of it). */
  remove(id: string): void;
  /** Take everything away for a while (dispose only: nothing is forgotten). */
  clear(): void;
  /** On the table (or loading): a key, or an accessory id (any copy of it). */
  has(id: string): boolean;
  readonly ready: boolean;
  /** The ones on the table, in the order spawned. */
  readonly list: AccessoryEntry[];
  /** Advance their animations (every frame). */
  update(dt: number): void;
  /** Changes whenever one moves, comes or goes (shadows). */
  readonly version: string;
  /** Called when the list changes. */
  onChange(cb: () => void): void;
  /** What is in the user's hand, if anything: its node name, target spot (world x, z), turn and whether it can go there. */
  readonly hand: { accessory: string; name: string; x: number; z: number; yaw: number; valid: boolean; settling: boolean } | null;
  /** Put what is held down at world (x, z), as a click there would (at once, no settle). False if it cannot go there. */
  dropAt(x: number, z: number): boolean;
  /** Turn what is held by `steps` x 15 degrees. */
  turnHand(steps: number): void;
  /** Give back what is held (as Esc). */
  cancelHand(): void;
  /** Put what is held into where it can go back (a disk into its packet), as a click over it would. */
  putBack(): boolean;
};

const CLICK_MAX_MOVE = 5;    // px, as desk-mouse.ts
const CLICK_MAX_MS = 500;
const STEP = 0.004;          // m per collision step while dragging
const GLOW = new THREE.Color(0.09, 0.08, 0.06);
const LIFT = 0.015;          // m something held floats above the table
const TURN = Math.PI / 12;   // rad per turn step (15 degrees)
const OK_TINT = new THREE.Color(0.02, 0.09, 0.03), BAD_TINT = new THREE.Color(0.32, 0.02, 0.02);
const coarse = () => matchMedia('(pointer: coarse)').matches;
const HOLD_HINT = () => (coarse() ? 'Drag to a free spot · lift to place' : 'Click to place · Scroll to turn · Esc to cancel');
const BAD_HINT = () => (coarse() ? 'No room here · drag to a free spot' : 'No room here · Scroll to turn · Esc to cancel');
/** HandItem.into as a list. */
const intoList = (item: HandItem): IntoTarget[] => (item.into ? (Array.isArray(item.into) ? item.into : [item.into]) : []);

/**
 * Give the meshes under `obj` their own copies of their (lit, opaque) materials while it is tinted: the GLB shares
 * materials between parts (the six disks share one mesh), so tinting the originals would light the others too.
 */
function ownMaterials(obj: THREE.Object3D) {
  const meshes = new Map<THREE.Mesh, THREE.Material | THREE.Material[]>(), assigned = new Map<THREE.Mesh, THREE.Material | THREE.Material[]>(), copies = new Map<THREE.Material, THREE.MeshStandardMaterial>();
  obj.traverse((n) => {
    const m = n as THREE.Mesh;
    if (!m.isMesh) return;
    const swap = (mat: THREE.Material) => {
      if (!(mat as THREE.MeshStandardMaterial).emissive || mat.transparent) return mat;
      if (!copies.has(mat)) copies.set(mat, mat.clone() as THREE.MeshStandardMaterial);
      return copies.get(mat)!;
    };
    meshes.set(m, m.material);
    m.material = Array.isArray(m.material) ? m.material.map(swap) : swap(m.material);
    assigned.set(m, m.material);
  });
  const base = new Map([...copies.values()].map((c) => [c, c.emissive.clone()]));
  return {
    /** Its own emissive plus `c` (null: as it was). */
    tint(c: THREE.Color | null) { for (const [m, b] of base) { m.emissive.copy(b); if (c) m.emissive.add(c); } },
    /** The shared materials back; the copies freed (not their textures, which are the originals'). */
    restore() {
      for (const [m, mat] of meshes) {
        if (m.material === assigned.get(m)) { m.material = mat; continue; }
        // A package script swapped this mesh's material while it glowed (it copied our glowing copy, or put its own, e.g.
        // a label texture): keep that one, never the old shared one, and take our glow off it.
        for (const x of Array.isArray(m.material) ? m.material : [m.material]) {
          const e = (x as THREE.MeshStandardMaterial).emissive;
          if (e && !copies.has(x)) { e.sub(GLOW); e.r = Math.max(0, e.r); e.g = Math.max(0, e.g); e.b = Math.max(0, e.b); }
        }
      }
      copies.forEach((c) => c.dispose());
    },
  };
}
type Owned = ReturnType<typeof ownMaterials>;

/** A soft round shadow texture (black, fading out), for the contact shadow under something held. */
function contactShadow(): THREE.Mesh {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d')!, grad = g.createRadialGradient(32, 32, 4, 32, 32, 32);
  grad.addColorStop(0, 'rgba(0,0,0,0.55)');
  grad.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, toneMapped: false }));
  m.name = 'Accessory_HandShadow';
  m.renderOrder = 2;
  m.castShadow = m.receiveShadow = false;
  return m;
}

/**
 * GLTFLoader makes a mesh with several primitives a group of meshes named after the glTF mesh, made unique with _1,
 * _2... without checking those against node names: the six floppies share a 4-primitive mesh `Win31_Disk`, so each
 * disk node had children called `Win31_Disk_1`..`_3`, and getObjectByName('Win31_Disk_2') found a piece of disk 1.
 * Those children (no `userData.name`: they are not glTF nodes) are renamed `<parent>_part<i>`, so node names find nodes.
 */
function uniqueNodeNames(root: THREE.Object3D): THREE.Object3D {
  const nodes = new Set<string>();
  root.traverse((n) => { if (n.userData.name) nodes.add(n.name); });
  root.traverse((n) => { if (!n.userData.name && n.parent && nodes.has(n.name)) n.name = `${n.parent.name}_part${n.parent.children.indexOf(n)}`; });
  return root;
}

/** Visible, and so are all its ancestors. */
const shown = (o: THREE.Object3D | null): boolean => { for (; o; o = o.parent) if (!o.visible) return false; return true; };

/** The world box of each visible mesh under `roots` (each on its own, not with its children), skipping `skip`'s subtree. */
function meshBoxes(roots: THREE.Object3D[], skip?: THREE.Object3D): THREE.Box3[] {
  const out: THREE.Box3[] = [];
  const visit = (o: THREE.Object3D) => {
    if (o === skip || !o.visible) return;
    const m = o as THREE.Mesh;
    if (m.isMesh && m.geometry) {
      if (!m.geometry.boundingBox) m.geometry.computeBoundingBox();
      out.push(m.geometry.boundingBox!.clone().applyMatrix4(m.matrixWorld));
    }
    for (const c of o.children) visit(c);
  };
  for (const r of roots) { r.updateMatrixWorld(true); visit(r); }
  return out;
}

export function initAccessories(o: {
  scene: THREE.Scene; camera: THREE.PerspectiveCamera; canvas: HTMLCanvasElement;
  loadGlb: (file: string) => Promise<THREE.Object3D>; parseGlb: (bytes: ArrayBuffer) => Promise<THREE.Object3D>; glossEnv: THREE.Texture; maxAnisotropy: number;
}): Accessories {
  const { scene, camera, canvas } = o;
  let stage: AccessoryStage | null = null;
  let generation = 0;
  const list: AccessoryEntry[] = [];
  const loading = new Set<string>();
  let counter = 0;
  const listeners: (() => void)[] = [];
  const changed = () => { counter++; listeners.forEach((f) => f()); };

  // ---- Where things are -------------------------------------------------------------------------------------
  const tableBox = () => new THREE.Box3().setFromObject(stage!.table);
  /** Solid boxes on the table, for dragging: the machine's parts (a little enlarged) and the accessories but `skip`. */
  const solids = (skip?: THREE.Object3D) => [
    ...meshBoxes(stage!.parts()).map((b) => b.expandByScalar(0.01)),
    ...meshBoxes(list.map((a) => a.instance.root).filter((r) => r !== skip), skip),
  ];
  /** The table as placement sees it (accessories/placement.ts), leaving out `skip` (an accessory's own root). */
  const tableScene = (skip?: THREE.Object3D): TableScene => {
    const eye = camera.clone();
    eye.position.copy(stage!.home.position);
    eye.lookAt(stage!.home.target);
    eye.updateMatrixWorld(true);
    const parts = stage!.parts().filter((p) => p.visible);
    const group = new THREE.Box3();
    for (const p of parts) group.expandByObject(p);
    return {
      table: tableBox(), top: TABLE_TOP, eye, group,
      machine: parts.length ? new THREE.Box3().setFromObject(parts[0]) : new THREE.Box3(),
      solids: [...meshBoxes(parts), ...meshBoxes(list.map((a) => a.instance.root).filter((r) => r !== skip))],
    };
  };

  let costCache: { self: THREE.Object3D; at: number; scene: TableScene } | null = null;
  /** The table as placement sees it, leaving out `self`. (Asked several times in a row while an accessory looks for a free spot: gathered once.) */
  const sceneFor = (self: THREE.Object3D) => {
    const now = performance.now();
    if (!costCache || costCache.self !== self || now - costCache.at > 100) costCache = { self, at: now, scene: tableScene(self) };
    return costCache.scene;
  };
  const ctx: AccessoryContext = {
    loadGlb: (file) => o.loadGlb(file).then(uniqueNodeNames), parseGlb: (bytes) => o.parseGlb(bytes).then(uniqueNodeNames), glossEnv: o.glossEnv, maxAnisotropy: o.maxAnisotropy,
    blocked(box, self, also) {
      if (!stage) return false;
      const sc = sceneFor(self), b = box.clone().expandByScalar(-0.001);
      if (b.min.x < sc.table.min.x + EDGE || b.max.x > sc.table.max.x - EDGE || b.min.z < sc.table.min.z + EDGE || b.max.z > sc.table.max.z - EDGE) return true;
      return [...sc.solids, ...(also ?? [])].some((s) => s.max.y > b.min.y && s.min.y < b.max.y && s.intersectsBox(b));
    },
    hold: (item) => hold(item),
    letGo: (root) => { if (hand && hand.root === root) endHold(); },
    choose: (c) => { if (c && !hand) chooser.show(c); else chooser.hide(); },
    remove: (root) => { const a = list.find((x) => x.instance.root === root); if (a) api.remove(a.key); },
    notice: (text, ms = 3500) => showHint(text, ms),
  };

  // ---- Spawning and removing ----------------------------------------------------------------------------------
  function disposeOne(i: number, forget: boolean) {
    const [a] = list.splice(i, 1);
    if (hand?.root === a.instance.root) endHold();
    if (chooser.current?.owner === a.instance.root) chooser.hide();
    for (let n = litObject; n; n = n.parent) if (n === a.instance.root) { setHighlight(null); break; }
    if (hovered && list.every((x) => x !== hovered)) setHover(null);
    if (press?.inst === a.instance) { press = null; dragging = false; }
    a.instance.root.removeFromParent();
    if (forget) { try { a.instance.removed?.(); } catch (e) { console.error(`Accessory ${a.key}: removed() failed:`, e); } }
    a.instance.dispose();
  }

  async function spawn(id: string | Accessory, opts: SpawnOpts = {}): Promise<boolean> {
    const def = typeof id === 'string' ? ACCESSORIES.find((a) => a.id === defIdOf(id)) : id;
    if (!def || !stage) return false;
    // A copy brought back keeps its key; a new one of a `multi` accessory gets its own.
    const key = opts.restore ?? (def.multi ? `${def.id}#${newCopyId()}` : def.id);
    if (loading.has(key) || list.some((a) => a.key === key)) return false;
    const info: SpawnInfo = { key, restore: !!opts.restore };
    const gen = generation;
    loading.add(key);
    changed();
    let instance: AccessoryInstance;
    try {
      instance = await def.spawn(ctx, info);
    } catch (e) {
      console.error(`Could not load accessory ${key}:`, e);
      loading.delete(key);
      changed();
      return false;
    }
    loading.delete(key);
    if (gen !== generation || !stage) {   // the machine changed meanwhile: a new copy never got to the table (forget it)
      if (!info.restore) { try { instance.removed?.(); } catch { /* best effort */ } }
      instance.dispose(); changed(); return false;
    }
    // A free spot in the home view: where it goes (console hook), or where the hand starts (the menu).
    const at = opts.at ?? findSpot(def, tableScene());
    instance.root.position.set(at.x, TABLE_TOP + 0.0003, at.z);
    const body = opts.hand ? instance.body : undefined;
    if (!body) instance.face?.(at.yaw);
    scene.add(instance.root);
    if (body && opts.pose) {   // (taken out of something: it starts exactly where that left it, and the hand lifts it from there)
      body.obj.position.copy(opts.pose.pos).sub(instance.root.position);
      body.obj.quaternion.copy(opts.pose.quat);
    }
    instance.root.updateMatrixWorld(true);
    list.push({ key, def, instance });
    changed();
    if (body) {
      hold({
        ...body, label: def.name, start: { x: at.x, z: at.z, yaw: at.yaw },
        get into() { return body.into?.(); },   // (looked at each time: a case opened while the disk is held takes it too)
        place: () => {},
        cancel: () => { if (!instance.packAway?.()) api.remove(key); },   // (a disk from a box goes back into it)
      });
    }
    return true;
  }

  // ---- The hand -------------------------------------------------------------------------------------------------
  type Hand = {
    item: HandItem; root: THREE.Object3D; inst: AccessoryInstance;
    x: number; z: number; yaw: number;
    valid: boolean; box: THREE.Box3; obstacles: THREE.Box3[]; tb: THREE.Box3;
    press: number | null; settling: boolean; wheel: number;
    own: Owned;
    /** Aimed at one of `item.into` (a click puts it in there, not on the table). */
    inside: IntoTarget | null;
  };
  let hand: Hand | null = null;
  const handTl = new Timeline();
  let shadow: THREE.Mesh | null = null;

  /** Where the held thing is going (root frame): over the target spot, lifted unless `down`. */
  const handPose = (h: Hand, down = false) => {
    const over = h.inside?.hover?.();   // (aimed at a drive: in front of its mouth)
    return {
      pos: over ? over.sub(h.root.position) : new THREE.Vector3(h.x - h.root.position.x, h.item.rest + (down ? 0 : LIFT), h.z - h.root.position.z),
      quat: h.inside?.quat?.() ?? h.item.quat(h.yaw),   // (a floppy drive: square to its slot, shutter first)
    };
  };

  /** Can it be put down at its target? Measured with it lying there (not lifted). Updates tint, hint and shadow size. */
  function evaluate(h: Hand) {
    const obj = h.item.obj, p0 = obj.position.clone(), q0 = obj.quaternion.clone();
    const to = handPose(h, true);
    obj.position.copy(to.pos);
    obj.quaternion.copy(to.quat);
    obj.updateMatrixWorld(true);
    h.box = new THREE.Box3().setFromObject(obj);
    obj.position.copy(p0);
    obj.quaternion.copy(q0);
    obj.updateMatrixWorld(true);
    const b = h.box.clone().expandByScalar(-0.001), tb = h.tb;
    h.valid = b.min.x >= tb.min.x + EDGE && b.max.x <= tb.max.x - EDGE && b.min.z >= tb.min.z + EDGE && b.max.z <= tb.max.z - EDGE
      && !h.obstacles.some((s) => s.max.y > b.min.y && s.min.y < b.max.y && s.intersectsBox(b));
    const inside = h.inside;
    h.own.tint(inside ? (inside.fits === false ? BAD_TINT : OK_TINT) : h.valid ? OK_TINT : BAD_TINT);
    if (!h.settling) showHint(inside ? inside.hint : h.valid ? HOLD_HINT() : BAD_HINT());
    counter++;
  }

  function hold(item: HandItem) {
    if (hand) cancelHold();
    let root: THREE.Object3D | null = item.obj;
    while (root && !list.some((a) => a.instance.root === root)) root = root.parent;
    const inst = list.find((a) => a.instance.root === root)?.instance;
    if (!root || !inst || !stage) return;
    chooser.hide();
    setHover(null);
    hand = {
      item, root, inst, x: item.start.x, z: item.start.z, yaw: item.start.yaw,
      valid: false, box: new THREE.Box3(), obstacles: solids(item.obj), tb: tableBox(),
      press: null, settling: false, wheel: 0, own: ownMaterials(item.obj),   // (tinted on its own while held)
      inside: null,
    };
    shadow ??= contactShadow();
    scene.add(shadow);
    setCursor(coarse() ? '' : 'grabbing');
    evaluate(hand);
    // Start where it can be put down (so a tap, or a click without moving, works): the nearest free spot around.
    const h = hand, x0 = h.x, z0 = h.z;
    for (let r = 0.02; !h.valid && r <= 0.4; r += 0.02) {
      for (let i = 0; i < 16 && !h.valid; i++) {
        h.x = x0 + r * Math.cos(i * Math.PI / 8);
        h.z = z0 + r * Math.sin(i * Math.PI / 8);
        evaluate(h);
      }
    }
    if (!h.valid) { h.x = x0; h.z = z0; evaluate(h); }
    follow(0);
  }

  /** Aims the held thing at `t` (or at nothing): the old target hears it is left, the new one that it is aimed at. */
  function aimAt(h: Hand, t: IntoTarget | null) {
    if (h.inside === t) return;
    h.inside?.aim?.(false);
    h.inside = t;
    t?.aim?.(true);
  }

  /** End the hold (no callbacks): its own materials back, the shadow away. */
  function endHold(): Hand | null {
    const h = hand;
    if (!h) return null;
    hand = null;
    handTl.clear();
    h.own.restore();
    if (h.settling) {   // (let go mid-settle: where it was going)
      const to = handPose(h, true);
      h.item.obj.position.copy(to.pos);
      h.item.obj.quaternion.copy(to.quat);
      h.item.obj.updateMatrixWorld(true);
    }
    aimAt(h, null);
    shadow?.removeFromParent();
    showHint(undefined);
    setCursor('');
    counter++;
    return h;
  }
  function cancelHold() { const h = endHold(); h?.item.cancel(); counter++; }

  /** Put it down if it can go where it is aimed: a short settle, then `place`. */
  function drop(): boolean {
    const h = hand;
    if (!h || h.settling) return false;
    if (h.inside) { if (h.inside.fits === false) { showHint(h.inside.hint, 2500); return false; } putIn(); return true; }
    if (!h.valid) { showHint(BAD_HINT()); return false; }
    h.settling = true;
    h.own.tint(null);
    showHint(undefined);
    const to = handPose(h, true);
    tweenTo(handTl, h.item.obj, 0, 0.18, to, {
      ease: easeOut, yEase: easeIn,
      end: () => { if (hand === h) { endHold(); h.item.place(); changed(); } },
    });
    return true;
  }

  /** Put what is held into its `into` (the hold ends; the accessory animates it in). */
  function putIn(): boolean {
    const h = hand;
    const t = h && !h.settling ? (h.inside ?? intoList(h.item).find((x) => x.fits !== false)) : undefined;
    if (!h || !t || t.fits === false) return false;
    const put = t.put;
    endHold();
    put();
    changed();
    return true;
  }

  /** Move the held thing towards its target (k = 1: there at once), and its shadow under it. */
  function follow(k: number) {
    const h = hand;
    if (!h) return;
    const obj = h.item.obj;
    if (!h.settling) {
      const to = handPose(h);
      // (Still, once there: no redraw of the shadow map.)
      if (k > 0 && obj.position.distanceToSquared(to.pos) < 1e-10 && Math.abs(obj.quaternion.dot(to.quat)) > 1 - 1e-9) return;
      obj.position.lerp(to.pos, k);
      obj.quaternion.slerp(to.quat, k);
      obj.updateMatrixWorld(true);
    }
    if (shadow) {
      const p = obj.getWorldPosition(new THREE.Vector3()), s = h.box.getSize(new THREE.Vector3());
      shadow.position.set(p.x, TABLE_TOP + 0.0008, p.z);
      shadow.scale.set(s.x * 1.25 + 0.02, 1, s.z * 1.25 + 0.02);
      (shadow.material as THREE.MeshBasicMaterial).opacity = h.settling ? 0.6 : 1;
    }
    counter++;
  }

  /** Aim the held thing at the table point under the pointer. */
  function aim(e: { clientX: number; clientY: number }) {
    const h = hand;
    if (!h || h.settling) return;
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    // Over where it can go back into (the disk packet, a drive): hover above it, and a click puts it in.
    let into: IntoTarget | null = null, near = Infinity;
    for (const t of intoList(h.item)) {
      const hit = raycaster.intersectObject(t.obj, true).find((x) => shown(x.object));
      if (hit && hit.distance < near) { near = hit.distance; into = t; }
    }
    if (into) {
      const w = into.obj.getWorldPosition(new THREE.Vector3());
      h.x = w.x;
      h.z = w.z;
      aimAt(h, into);
      evaluate(h);
      return;
    }
    aimAt(h, null);
    const p = new THREE.Vector3();
    if (!raycaster.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 1, 0), -TABLE_TOP), p)) return;
    h.x = p.x;
    h.z = p.z;
    evaluate(h);
  }
  function turn(steps: number) {
    if (!hand || hand.settling) return;
    hand.yaw += steps * TURN;
    evaluate(hand);
  }

  // ---- Pointer: hover hints and highlight, click, drag ---------------------------------------------------------
  const hint = document.createElement('div');
  hint.className = 'imac-hint hint-glass acc-hint';
  hint.style.cssText = HINT_CSS + ';top:auto;bottom:calc(max(16px, env(safe-area-inset-bottom)) + 66px);transition:opacity .15s;opacity:0';
  document.body.appendChild(hint);
  let hintTimer = 0;
  const showHint = (text: string | undefined, ms = 0) => {
    clearTimeout(hintTimer);
    if (text) hint.textContent = text;
    hint.style.opacity = text ? '1' : '0';
    if (text && ms) hintTimer = window.setTimeout(() => { hint.style.opacity = '0'; }, ms);
  };

  // The contents chooser: hovering a row lights up that part.
  const chooser = createChooser((obj) => setHighlight(obj));

  const raycaster = new THREE.Raycaster(), ndc = new THREE.Vector2();
  type Hit = { inst: AccessoryInstance; target: AccessoryTarget; point: THREE.Vector3 };
  function pick(e: PointerEvent): Hit | null {
    if (!stage || !list.length) return null;
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const roots = list.map((a) => a.instance.root);
    const hit = raycaster.intersectObjects(roots, true).find((h) => shown(h.object));
    if (!hit) return null;
    // Not if part of the machine is in front of it.
    const block = raycaster.intersectObjects(stage.parts(), true).find((h) => shown(h.object));
    if (block && block.distance < hit.distance) return null;
    let root: THREE.Object3D | null = hit.object;
    while (root && !roots.includes(root)) root = root.parent;
    const inst = list.find((a) => a.instance.root === root)?.instance;
    const target = inst?.target(hit.object);
    return inst && target ? { inst, target, point: hit.point } : null;
  }

  // The hovered target's highlight: a faint glow on its materials (put back on leaving).
  let hovered: { def: Accessory; instance: AccessoryInstance } | null = null;
  let lit: Owned | null = null;
  let litObject: THREE.Object3D | null = null;
  function setHighlight(obj: THREE.Object3D | null) {
    if (obj === litObject) return;
    lit?.restore();
    litObject = obj;
    lit = obj ? ownMaterials(obj) : null;   // (its own copies: hovering one disk does not light all six)
    lit?.tint(GLOW);
    counter++;
  }
  let myCursor = '';
  const setCursor = (c: string) => {
    if (c) { canvas.style.cursor = c; myCursor = c; }
    else if (myCursor) { if (canvas.style.cursor === myCursor) canvas.style.cursor = ''; myCursor = ''; }
  };
  // Every object works the same: a click on the object itself picks the whole of it up (move, turn with the wheel or
  // Q / E, click to put it down), and what the object does (open the lid) is in the right-click menu. A part that only
  // does something and moves nothing of its own (a disk or a manual to take out: a click, no drag) does it on a plain
  // click; dragging it still moves the whole object. A finger has no right button, so a tap runs a part's own click.
  // Only package objects: disks and other media items have their own pick-up (a click on them: pickUp, with the
  // drives and the box to put them back in), so their clicks stay as they are.
  const isPkg = (inst: AccessoryInstance) => !!list.find((a) => a.instance === inst)?.def.id.startsWith('pkg:');
  const grabOf = (inst: AccessoryInstance, t: AccessoryTarget) => (isPkg(inst) ? (t.click && !t.drag ? undefined : t.drag ?? inst.body?.obj) : t.click ? undefined : t.drag);
  /** What dragging moves: the target's own, for a package object the whole of it. */
  const dragOf = (inst: AccessoryInstance, t: AccessoryTarget) => (isPkg(inst) ? t.drag ?? inst.body?.obj : t.drag);
  /** The menu entry for a part's click, from its hint ("Click to open the box · drag to move" -> "Open the box"). */
  const actionLabel = (t: AccessoryTarget) => {
    const x = (t.hint ?? '').split(' · ')[0].replace(/^click for /i, 'show ').replace(/^click to /i, '').trim();
    return x ? x[0].toUpperCase() + x.slice(1) : 'Use';
  };
  const hoverHint = (inst: AccessoryInstance, t: AccessoryTarget) =>
    t.tap ? t.hint : grabOf(inst, t) ? (t.click ? `Click to pick up · Right-click to ${actionLabel(t).toLowerCase()}` : t.hint ?? 'Click to pick up') : t.hint;
  function setHover(h: Hit | null) {
    hovered = h ? list.find((a) => a.instance === h.inst) ?? null : null;
    setHighlight(h?.target.highlight ?? null);
    setCursor(h ? (grabOf(h.inst, h.target) ? 'grab' : h.target.click ? 'pointer' : '') : '');
    showHint(h ? hoverHint(h.inst, h.target) : undefined);
  }

  let press: { x: number; y: number; t: number; inst: AccessoryInstance; target: AccessoryTarget; point: THREE.Vector3; moved: boolean; touch: boolean } | null = null;
  let dragging = false;
  /** The pointer's last spot over the canvas (to show the next step's hint once an animation ends). */
  let last: { e: PointerEvent; touch: boolean } | null = null;
  let drag: { obj: THREE.Object3D; plane: THREE.Plane; offset: THREE.Vector3; start: THREE.Vector3; box: THREE.Box3; obstacles: THREE.Box3[]; stuck: Set<number>; tb: THREE.Box3 } | null = null;

  /** Can the dragged object stand at world position `p`? (Not through anything it was not already in.) */
  const free = (p: THREE.Vector3) => {
    const d = drag!, b = d.box.clone().translate(new THREE.Vector3(p.x - d.start.x, 0, p.z - d.start.z));
    // On the table (or no further off it than it started).
    if (b.min.x < Math.min(d.box.min.x, d.tb.min.x + EDGE) || b.max.x > Math.max(d.box.max.x, d.tb.max.x - EDGE)
      || b.min.z < Math.min(d.box.min.z, d.tb.min.z + EDGE) || b.max.z > Math.max(d.box.max.z, d.tb.max.z - EDGE)) return false;
    for (let i = 0; i < d.obstacles.length; i++) {
      const s = d.obstacles[i];
      if (d.stuck.has(i) || s.max.y <= b.min.y + 0.001 || s.min.y >= b.max.y) continue;
      if (s.intersectsBox(b)) return false;
    }
    return true;
  };
  /** Slide the dragged object towards world point `to` in small steps, along whatever is in the way. */
  function dragTo(to: THREE.Vector3) {
    const d = drag!, obj = d.obj;
    const cur = obj.getWorldPosition(new THREE.Vector3());
    const steps = Math.min(200, Math.ceil(Math.hypot(to.x - cur.x, to.z - cur.z) / STEP));
    const p = cur.clone();
    for (let i = 1; i <= steps; i++) {
      const k = 1 / (steps - i + 1);
      const q = new THREE.Vector3(p.x + (to.x - p.x) * k, p.y, p.z + (to.z - p.z) * k);
      if (free(q)) { p.copy(q); continue; }
      const qx = new THREE.Vector3(q.x, p.y, p.z), qz = new THREE.Vector3(p.x, p.y, q.z);
      if (free(qx)) p.copy(qx); else if (free(qz)) p.copy(qz); else break;
    }
    if (p.equals(cur)) return;
    obj.position.add(new THREE.Vector3(p.x - cur.x, 0, p.z - cur.z));   // its parent (the accessory's root) is level and unscaled
    obj.updateMatrixWorld(true);
    counter++;
  }

  const locked = () => document.pointerLockElement === canvas;
  const { signal } = new AbortController();   // (the manager lives as long as the page)
  canvas.addEventListener('pointerdown', (e) => {
    if (hand && !locked()) {
      // Holding something: every press is the hand's (a right-click gives it back; a release puts it down).
      e.stopImmediatePropagation();
      e.preventDefault();
      if (hand.settling) return;
      if (e.button === 2) { cancelHold(); return; }
      if (e.button !== 0) return;
      hand.press = e.pointerId;
      try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic pointer */ }
      aim(e);
      return;
    }
    if (e.button !== 0 || locked()) return;
    const h = pick(e);
    if (!h || (!h.target.click && !h.target.drag)) return;
    e.stopImmediatePropagation();   // keep OrbitControls (and the arm...) out of it
    e.preventDefault();
    try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic pointer */ }
    press = { x: e.clientX, y: e.clientY, t: performance.now(), inst: h.inst, target: h.target, point: h.point, moved: false, touch: e.pointerType === 'touch' };
    if (press.touch) setHover(h);
  }, { capture: true, signal });

  canvas.addEventListener('pointermove', (e) => {
    last = { e, touch: e.pointerType === 'touch' };
    if (hand) {
      // A mouse aims wherever it is; a finger only while it is down.
      if (!locked() && (e.pointerType !== 'touch' || hand.press === e.pointerId)) aim(e);
      return;
    }
    if (!press) {
      if (e.buttons || locked()) return;
      const h = pick(e);
      if (h?.target !== undefined || hovered) setHover(h);
      return;
    }
    if (!press.moved && Math.hypot(e.clientX - press.x, e.clientY - press.y) <= CLICK_MAX_MOVE) return;
    press.moved = true;
    const obj = dragOf(press.inst, press.target);
    if (!obj || press.inst.busy) return;
    if (!dragging) {
      dragging = true;
      const start = obj.getWorldPosition(new THREE.Vector3());
      const box = new THREE.Box3().setFromObject(obj);
      const obstacles = solids(obj);
      drag = {
        obj, start, box, obstacles, tb: tableBox(),
        plane: new THREE.Plane(new THREE.Vector3(0, 1, 0), -press.point.y),
        offset: start.clone().sub(press.point),
        stuck: new Set(obstacles.map((s, i) => (s.intersectsBox(box) ? i : -1)).filter((i) => i >= 0)),
      };
      setHighlight(null);
      showHint(undefined);
      setCursor('grabbing');
    }
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const p = new THREE.Vector3();
    if (raycaster.ray.intersectPlane(drag!.plane, p)) dragTo(p.add(drag!.offset));
  }, { signal });

  const end = (e: PointerEvent) => {
    if (hand && hand.press === e.pointerId) {
      hand.press = null;
      if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
      if (e.type === 'pointerup') { aim(e); drop(); }
      return;
    }
    if (!press) return;
    if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    const p = press;
    press = null;
    drag = null;
    const wasDrag = dragging;
    dragging = false;
    const grab = grabOf(p.inst, p.target);
    const quick = !wasDrag && !p.moved && e.type === 'pointerup' && performance.now() - p.t <= CLICK_MAX_MS;
    if (quick && p.target.click && (p.touch || !grab || p.target.tap)) {
      p.target.click();
      counter++;
    } else if (quick && grab && !p.inst.busy) {
      // A click picks it up (put it down with a click, Esc gives it back).
      const obj = grab, pos0 = obj.position.clone(), q0 = obj.quaternion.clone();
      const w = obj.getWorldPosition(new THREE.Vector3());
      setHighlight(null);
      hold({
        obj, label: 'it', rest: pos0.y,
        quat: (yaw) => new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), yaw).multiply(q0),
        start: { x: w.x, z: w.z, yaw: 0 },
        place: () => {},
        cancel: () => { obj.position.copy(pos0); obj.quaternion.copy(q0); obj.updateMatrixWorld(true); counter++; },
      });
      return;
    }
    last = e.type === 'pointerup' ? { e, touch: p.touch } : null;
    // What is under the pointer now (the next step's hint; on touch, shown for a moment).
    const h = e.type === 'pointerup' ? pick(e) : null;
    setHover(h);
    if (p.touch) { setHighlight(null); setCursor(''); showHint(h?.target.hint, 2500); }
  };
  canvas.addEventListener('pointerleave', () => { last = null; if (!press && hovered) setHover(null); }, { signal });
  // While holding: the wheel turns it (not the camera), no context menu, and Q / E turn it, Esc gives it back.
  let wheelAt = -Infinity;
  canvas.addEventListener('wheel', (e) => {
    if (!hand) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    // A wheel notch is one step; a trackpad's stream of small deltas is summed (and steps at most every 120 ms).
    const dy = e.deltaMode === 1 ? e.deltaY * 40 : e.deltaY;
    if (Math.sign(dy) !== Math.sign(hand.wheel)) hand.wheel = 0;
    hand.wheel += dy;
    const now = performance.now();
    if (Math.abs(hand.wheel) >= 40 && now - wheelAt > 120) {
      turn(hand.wheel > 0 ? -1 : 1);
      hand.wheel = 0;
      wheelAt = now;
    }
  }, { capture: true, passive: false, signal });
  // Right-click an object on the table: a small menu (Remove now; room for more entries).
  let ctxMenu: HTMLElement | null = null;
  const closeCtx = () => { ctxMenu?.remove(); ctxMenu = null; };
  canvas.addEventListener('contextmenu', (e) => {
    if (hand) { e.preventDefault(); return; }
    closeCtx();
    if (locked() || !stage || !list.length) return;
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    const roots = list.map((a) => a.instance.root);
    const hit = raycaster.intersectObjects(roots, true).find((h) => shown(h.object));
    if (!hit) return;
    const block = raycaster.intersectObjects(stage.parts(), true).find((h) => shown(h.object));
    if (block && block.distance < hit.distance) return;
    let root: THREE.Object3D | null = hit.object;
    while (root && !roots.includes(root)) root = root.parent;
    const entry = list.find((a) => a.instance.root === root);
    if (!entry) return;
    e.preventDefault();
    const m = document.createElement('div');
    m.setAttribute('role', 'menu');
    m.className = 'ctx-pop';
    m.style.cssText = `position:fixed;z-index:50;left:${Math.min(e.clientX, innerWidth - 170)}px;top:${Math.min(e.clientY, innerHeight - 60)}px;min-width:150px;padding:5px;font:13px -apple-system,system-ui,sans-serif;color:var(--ctx-fg, #1d1d1f)`;
    m.style.setProperty('--ctx-fg', document.documentElement.dataset.theme === 'dark' ? '#f5f5f7' : '#1d1d1f');
    const item = (label: string, fn: () => void) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.setAttribute('role', 'menuitem');
      b.textContent = label;
      b.className = 'ms-item';
      b.style.cssText = 'color:inherit;font:inherit;cursor:pointer;border:0;background:none';
      b.onclick = () => { closeCtx(); fn(); };
      m.appendChild(b);
    };
    // What this part does (a lid opens, a disk comes out), then the object's own actions, then putting it away.
    const hitTarget = entry.instance.target(hit.object);
    const first = entry.instance.removeLabel?.() ?? `Remove ${entry.def.name}`;
    const seen = new Set<string>([first.toLowerCase()]);
    const add = (label: string, fn: () => void) => { if (seen.has(label.toLowerCase())) return; seen.add(label.toLowerCase()); item(label, fn); };
    if (hitTarget?.click && isPkg(entry.instance)) { const c = hitTarget.click; add(actionLabel(hitTarget), () => { if (!entry.instance.busy) { c(); counter++; } }); }
    for (const a of entry.instance.actions()) add(a.label, a.run);
    item(first, () => { if (!entry.instance.packAway?.()) api.remove(entry.key); });
    document.body.appendChild(m);
    ctxMenu = m;
  }, { signal });
  window.addEventListener('pointerdown', (e) => { if (ctxMenu && !(e.target instanceof Node && ctxMenu.contains(e.target))) closeCtx(); }, { capture: true, signal });
  window.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeCtx(); }, { signal });
  window.addEventListener('keydown', (e) => {
    if (!hand && !chooser.current) return;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.target instanceof HTMLElement && e.target.closest('input, textarea, select, [contenteditable]')) return;
    const k = e.key.toLowerCase();
    if (k === 'escape') { if (hand) cancelHold(); else chooser.hide(); }
    else if (hand && (k === 'q' || k === 'e')) turn(k === 'q' ? 1 : -1);
    else return;
    e.preventDefault();
    e.stopPropagation();
  }, { capture: true, signal });
  // The chooser closes on a press anywhere else (a press on the accessory can reopen it: target().click).
  window.addEventListener('pointerdown', (e) => {
    if (chooser.current && !(e.target instanceof Node && chooser.el.contains(e.target))) chooser.hide();
  }, { capture: true, signal });
  canvas.addEventListener('pointerup', end, { signal });
  canvas.addEventListener('pointercancel', end, { signal });

  // Once an animation ends, the part under the pointer may offer the next step: show its hint (on touch, for a moment).
  let wasBusy = false;
  let focused = false;

  const api: Accessories = {
    bind(s) { stage = s; generation++; },
    unbind() {
      generation++;
      endHold();
      chooser.hide();
      if (focused) { focused = false; document.body.classList.toggle('acc-focus', false); }
      api.clear();
      stage = null;
    },
    spawn: (id, o) => spawn(id, o),
    spawnDef: (def, o) => spawn(def, o),
    notice: (text, ms = 3500) => showHint(text, ms),
    remove(id) {
      // (Collected first: taking an object away can take its disks off the table too, changing the list.)
      const gone = list.filter((a) => a.key === id || a.def.id === id);
      for (const a of gone) { const i = list.indexOf(a); if (i >= 0) disposeOne(i, true); }
      if (gone.length) changed();
    },
    clear() {
      if (!list.length) return;
      setHover(null);
      while (list.length) disposeOne(list.length - 1, false);
      changed();
    },
    has(id) { return [...loading].some((k) => k === id || defIdOf(k) === id) || list.some((a) => a.key === id || a.def.id === id); },
    get ready() { return !!stage; },
    get list() { return list.slice(); },
    update(dt) {
      let busy = false;
      for (const a of list) { a.instance.update(dt); busy ||= a.instance.busy; }
      if (handTl.update(dt)) counter++;
      if (hand) follow(1 - Math.exp(-dt * 18));
      chooser.place(camera, canvas);
      // The machine's own hints ("Press to turn on") step aside while the chooser is open or something is held.
      const focus = !!hand || !!chooser.current;
      if (focus !== focused) { focused = focus; document.body.classList.toggle('acc-focus', focus); }
      if (wasBusy && !busy && !press && !hand && last && !locked()) {
        const h = pick(last.e);
        if (last.touch) showHint(h?.target.hint, 2500); else setHover(h);
      }
      wasBusy = busy;
    },
    get version() { return `${counter}:${list.map((a) => a.instance.version).join(',')}`; },
    onChange(cb) { listeners.push(cb); },
    get hand() {
      if (!hand) return null;
      const h = hand;
      return {
        accessory: list.find((a) => a.instance === h.inst)?.key ?? '', name: h.item.obj.name,
        x: h.x, z: h.z, yaw: h.yaw, valid: h.valid, settling: h.settling,
      };
    },
    dropAt(x, z) {
      if (!hand || hand.settling) return false;
      aimAt(hand, null);
      hand.x = x;
      hand.z = z;
      evaluate(hand);
      follow(1);
      if (!drop()) return false;
      handTl.finish();
      return true;
    },
    turnHand: turn,
    cancelHand() { if (hand) cancelHold(); },
    putBack: () => putIn(),
  };
  return api;
}

/**
 * Console and test hooks (window.__accessories): drive the accessories without the pointer. `id` defaults to the
 * first one on the table. `step()` finishes any running animation first, so a test can step through without waiting;
 * `advance(seconds)` runs the animations by that much time (they only move with frames, which a hidden tab does not draw).
 *
 * The hand: `spawn(id, { hand: true })` puts it in the hand as the menu does (`spawn(id)` places it automatically);
 * `pick(name)` takes a part out (the box must be open; a disk: the packet must be out and open) straight into the
 * hand; `hand()` says what is held and whether it can go where it is aimed; `drop(x, z)` puts it down at world x, z
 * (false, still held, if it cannot go there); `turn(n)` turns it by n x 15 degrees; `cancel()` gives it back (Esc);
 * `putBack()` puts it into where it can go back (a disk into its packet).
 */
export function accessoryHooks(a: Accessories) {
  const find = (id?: string) => (id ? a.list.find((x) => x.key === id) ?? a.list.find((x) => x.def.id === id) : a.list[0])?.instance;
  return {
    ids: () => ACCESSORIES.map((x) => x.id),
    /** Developer hook until the import UI exists: register a .cpkg (Blob/File) as an accessory and put it on the table. */
    addPackage: async (blob: Blob, o: { script?: boolean } = {}) => {
      const pkg = await openPackage(blob);
      await ensureTemplates(pkg);
      const def = packageAccessory(pkg, { scriptAllowed: o.script !== false });
      registerAccessory(def);
      return { id: def.id, spawned: await a.spawn(def.id) };
    },
    list: () => a.list.map((x) => x.key),
    spawn: (id = ACCESSORIES[0].id, o?: { hand?: boolean }) => a.spawn(id, o),
    remove: (id = ACCESSORIES[0].id) => a.remove(id),
    clear: () => a.clear(),
    /** The instance itself (its `root` holds every part by name, e.g. root.getObjectByName('Win31_Disk_1')). */
    instance: (id?: string) => find(id) ?? null,
    step: (id?: string) => { const i = find(id); if (!i) return false; i.finish(); return i.step(); },
    /** Take a part out by node name into the hand (finishing animations first, and the lift, so it is held on return). */
    pick: (name: string, id?: string) => {
      const i = find(id);
      if (!i?.pick) return false;
      i.finish();
      if (!i.pick(name)) return false;
      i.finish();
      return !!a.hand;
    },
    hand: () => a.hand,
    drop: (x: number, z: number) => a.dropAt(x, z),
    turn: (steps = 1) => a.turnHand(steps),
    cancel: () => a.cancelHand(),
    putBack: () => a.putBack(),
    packAway: (id?: string) => { find(id)?.reset(); },
    finish: () => { for (const x of a.list) x.instance.finish(); },
    state: (id?: string) => find(id)?.state() ?? null,
    advance: (seconds: number) => { for (let t = 0; t < seconds; t += 1 / 60) a.update(1 / 60); },
  };
}
