// A library item as a physical thing on the table (docs/media-plan.md "Physical items in the scene"): an accessory
// (accessories/types.ts) whose whole body can be picked up, put down, and put into a drive (media/scene.ts decides
// what the drives take and moves it in and out). It is a reference to the library id: no bytes here.
//
// One GLB per kind (3.5-floppy.glb, 5.25-floppy.glb, cd-1.glb) is loaded once and cloned: clones share geometry
// and the model's own textures; each item has its own copies of the materials (its label, shell and disc look) and
// its own label CanvasTexture (label.ts), freed with it. Materials are found by material name, not node name (a mesh
// with two materials becomes a group).
//
// Orientation, from the exporter: Y up, label face +Y. The 3.5" label canvas runs left to right along +X with its
// top towards the shutter (-Z), so it reads from the front (+Z) as it lies. The CD's label runs along -X with its top
// towards +Z: the disc is turned half round inside the item so it reads from the front too. The 5.25" jacket has no
// label material (its label is painted in the jacket texture): a decal quad goes over that strip.
import * as THREE from 'three';
import type { Accessory, AccessoryAction, AccessoryContext, AccessoryInstance, AccessoryTarget, HandItem } from '../accessories/types';
import { Timeline } from '../accessories/anim';
import { kindDef, kindLabel } from './kinds';
import { drawLabel } from './label';
import type { MediaItem } from './types';

type Shape = 'floppy-3.5' | 'floppy-5.25' | 'disc';
const MODELS: Record<Shape, { file: string; footprint: { w: number; d: number; h: number } }> = {
  'floppy-3.5': { file: '3.5-floppy.glb', footprint: { w: 0.09, d: 0.094, h: 0.004 } },
  'floppy-5.25': { file: '5.25-floppy.glb', footprint: { w: 0.134, d: 0.134, h: 0.002 } },
  disc: { file: 'cd-1.glb', footprint: { w: 0.121, d: 0.121, h: 0.0013 } },
};
const shapeOf = (kind: string) => kindDef(kind)?.shape as Shape | undefined;
/** This kind has a model to show (cassettes do not yet). */
export const mediaHasModel = (kind: string) => { const s = shapeOf(kind); return !!s && s in MODELS; };

/**
 * A model that stands in for the kind's stock GLB for one item (a package object's own disk, registered by
 * src/package/accessory.ts while that object is on show). Returns a fresh clone each call, lying as it should on the
 * table with its origin in the middle; null falls back to the stock model.
 */
export type ItemModelProvider = () => THREE.Object3D | null;
const itemModels = new Map<string, ItemModelProvider>();
/** Register (or with null remove) the model an item takes when it is spawned. */
export function setItemModel(itemId: string, provider: ItemModelProvider | null) {
  if (provider) itemModels.set(itemId, provider); else itemModels.delete(itemId);
}

/** The 5.25" label strip on the jacket's top face (the trailing edge), metres in the model. */
const DECAL_525 = { x0: -0.059, x1: 0.0607, z0: 0.0285, z1: 0.0591, y: 0.0008 };
const DISC_TINT = { silver: 0xffffff, gold: 0xf2cf72, black: 0x2c2c30 } as const;
/** The 3.5" shell texture's own colour (a light grey, measured in the browser): a chosen colour scales it by chosen / this. */
const SHELL_3_5 = '#c8c4bc';
const UP = new THREE.Vector3(0, 1, 0);

const templates = new Map<string, Promise<THREE.Object3D>>();
function template(ctx: AccessoryContext, file: string): Promise<THREE.Object3D> {
  let t = templates.get(file);
  if (!t) {
    t = ctx.loadGlb(file);
    t.catch(() => templates.delete(file));
    templates.set(file, t);
  }
  return t;
}

let fontsReady: Promise<unknown> | null = null;

/**
 * The CD's own look (cd-1.glb has three materials: `Label` the printed face, `Disc` the opaque data side and edge,
 * `Hub` the clear centre). The data side becomes a physical material: a silver mirror with an anisotropic highlight
 * running round the tracks and a thin-film rainbow, the way a pressed disc catches a lamp. The hub is clear
 * polycarbonate: see-through, no shadow, glossy reflections only.
 */
function discLook(ctx: AccessoryContext, inner: THREE.Object3D, own: Map<THREE.Material, THREE.MeshStandardMaterial>) {
  inner.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const m = mesh.material as THREE.MeshStandardMaterial;
    if (m.name === 'Hub') {
      m.transparent = true; m.depthWrite = false; m.roughness = 0.05;
      m.envMap = ctx.glossEnv; m.envMapIntensity = 1;
      mesh.castShadow = false;
      mesh.renderOrder = 1;
    } else if (m.name === 'Disc') {
      const p = new THREE.MeshPhysicalMaterial({
        name: 'Disc', color: m.color, metalness: 1, roughness: 0.16, normalMap: m.normalMap, normalScale: m.normalScale,
        side: THREE.DoubleSide,
        anisotropy: 0.8, anisotropyMap: tangentMap(mesh.geometry),
        iridescence: 1, iridescenceIOR: 1.45, iridescenceThicknessRange: [180, 560],
        envMap: ctx.glossEnv, envMapIntensity: 1.6,
      });
      const key = [...own.entries()].find(([, v]) => v === m)?.[0];
      if (key) own.set(key, p);
      m.dispose();
      mesh.material = p;
    }
  });
}

/**
 * A three.js anisotropy map (rg = direction in the surface's uv tangent frame, b = strength) that runs round the
 * disc's centre: the data side is mapped flat, so uv is fitted as a linear function of the position on the face
 * and each texel's circumferential direction is carried into uv space (a mirrored or turned map stays right).
 * Shared by every disc (cached on the template geometry).
 */
const tangentMaps = new WeakMap<THREE.BufferGeometry, THREE.DataTexture>();
function tangentMap(geo: THREE.BufferGeometry): THREE.DataTexture | null {
  const have = tangentMaps.get(geo);
  if (have) return have;
  const pos = geo.getAttribute('position'), uv = geo.getAttribute('uv');
  if (!pos || !uv) return null;
  // Least squares u, v = a x + b z + c over the data face (its lowest vertices).
  let minY = Infinity;
  for (let i = 0; i < pos.count; i++) minY = Math.min(minY, pos.getY(i));
  const N = new Float64Array(9), U = new Float64Array(3), V = new Float64Array(3);
  let n = 0;
  for (let i = 0; i < pos.count; i++) {
    if (pos.getY(i) > minY + 1e-5) continue;
    const r = [pos.getX(i), pos.getZ(i), 1];
    for (let a = 0; a < 3; a++) { for (let b = 0; b < 3; b++) N[a * 3 + b] += r[a] * r[b]; U[a] += r[a] * uv.getX(i); V[a] += r[a] * uv.getY(i); }
    n++;
  }
  if (n < 3) return null;
  const inv = new THREE.Matrix3().fromArray(Array.from(N)).invert().elements;   // symmetric: layout does not matter
  const solve = (y: Float64Array) => [0, 1, 2].map((a) => inv[a] * y[0] + inv[a + 3] * y[1] + inv[a + 6] * y[2]);
  const [ax, az, ac] = solve(U), [bx, bz, bc] = solve(V);
  const det = ax * bz - az * bx;
  if (!Number.isFinite(det) || Math.abs(det) < 1e-9) return null;
  const S = 256, data = new Uint8Array(S * S * 4);
  for (let j = 0; j < S; j++) {
    for (let i = 0; i < S; i++) {
      const du = (i + 0.5) / S - ac, dv = (j + 0.5) / S - bc;
      const x = (bz * du - az * dv) / det, z = (ax * dv - bx * du) / det;   // the face point at this texel
      const r = Math.hypot(x, z) || 1;
      const tx = -z / r, tz = x / r;                                       // round the centre
      let u = ax * tx + az * tz, v = bx * tx + bz * tz;
      const l = Math.hypot(u, v) || 1;
      u /= l; v /= l;
      const k = (j * S + i) * 4;
      data[k] = Math.round((u * 0.5 + 0.5) * 255);
      data[k + 1] = Math.round((v * 0.5 + 0.5) * 255);
      data[k + 2] = 255;
      data[k + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, S, S, THREE.RGBAFormat);
  tex.colorSpace = THREE.NoColorSpace;
  tex.magFilter = THREE.LinearFilter;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.generateMipmaps = true;
  tex.needsUpdate = true;
  tangentMaps.set(geo, tex);
  return tex;
}

/** Where the item is, as media/scene.ts moves it. */
export type MediaWhere = 'table' | 'hand' | 'inserting' | 'seated' | 'out' | 'ejecting';

export type MediaState = {
  item: MediaItem;
  /** The accessories context it was spawned with (hold, notice). */
  ctx: AccessoryContext;
  /** The whole item (child of the accessory root): picked up, moved, put in. */
  obj: THREE.Object3D;
  /** Height of obj's origin above the table while it lies on it. */
  rest: number;
  /** Its own animations (into and out of a drive). */
  tl: Timeline;
  where: MediaWhere;
  /** The drive part it is in or on (media/scene.ts), -1 for none. */
  part: number;
  /** While in a drive: the world point it lies at (it rides the tray). */
  follow: (() => THREE.Vector3) | null;
  /** It came out onto a tray the page opened (not the VM): close the tray once it is taken. */
  closeAfterPick: boolean;
  quat(yaw: number): THREE.Quaternion;
  /** Its current turn about the vertical. */
  yaw(): number;
  /** Redraw the label and look (renamed, new look). */
  restyle(item: MediaItem): void;
  /** Something moved (redraw shadows). */
  bump(): void;
};
export type MediaInstance = AccessoryInstance & { media: MediaState };

export type MediaHooks = {
  /** What a pointer over it does (by where it is). */
  target(inst: MediaInstance): AccessoryTarget | null;
  /** The drives it could go into, while held. */
  into(item: MediaItem): HandItem['into'];
  /** Every frame (watch the tray it lies on). */
  tick(inst: MediaInstance): void;
  /** "Pack away" from its menu: back into its box, animated (false: just taken off the table). */
  packAway?(inst: MediaInstance): boolean;
  /** More right-click entries (a disk that belongs to an object: take it off the table for good). */
  actions?(inst: MediaInstance): AccessoryAction[];
  /** Is there a box it could go back into right now? (decides the menu text and whether Esc packs away) */
  canPackAway?(inst: MediaInstance): boolean;
};

export const mediaAccessoryId = (itemId: string) => `media:${itemId}`;

/** The accessory for one library item (not in the menu: spawned by media/scene.ts). */
export function mediaAccessory(item: MediaItem, hooks: MediaHooks): Accessory {
  const shape = shapeOf(item.kind) ?? 'floppy-3.5';
  const model = MODELS[shape] ?? MODELS['floppy-3.5'];
  return {
    id: mediaAccessoryId(item.id), name: item.name, description: kindLabel(item.kind), icon: '',
    model: model.file, footprint: model.footprint,
    spawn: (ctx) => spawnMedia(ctx, item, shape, hooks),
  };
}

async function spawnMedia(ctx: AccessoryContext, item: MediaItem, shape: Shape, hooks: MediaHooks): Promise<MediaInstance> {
  const custom = itemModels.get(item.id)?.() ?? null;
  const tpl = custom ?? await template(ctx, MODELS[shape].file);
  fontsReady ??= document.fonts?.ready ?? Promise.resolve();
  await fontsReady;

  const root = new THREE.Group();
  root.name = `Accessory_media_${item.id}`;
  const obj = new THREE.Group();
  obj.name = `Media_${item.id}`;
  root.add(obj);
  const inner = custom ?? tpl.clone(true);
  if (shape === 'disc' && !custom) inner.rotation.y = Math.PI;   // label reads from the front (see top)
  obj.add(inner);

  // ---- Look: own copies of the materials ------------------------------------------------------------------------
  const own = new Map<THREE.Material, THREE.MeshStandardMaterial>();
  const byName = (name: string) => [...own.values()].filter((m) => m.name === name);
  inner.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    m.castShadow = m.receiveShadow = true;
    const swap = (mat: THREE.Material) => {
      if (!own.has(mat)) own.set(mat, mat.clone() as THREE.MeshStandardMaterial);
      return own.get(mat)!;
    };
    m.material = Array.isArray(m.material) ? m.material.map(swap) : swap(m.material);
  });
  if (shape === 'disc' && !custom) discLook(ctx, inner, own);

  const canvas = document.createElement('canvas');
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = ctx.maxAnisotropy;
  let decal: THREE.Mesh | null = null;
  if (custom) {
    // The package's own model: its look is its own (no shell or disc restyle), but a part named *Label wears this item's
    // own label (not whatever the package script last put on the slot's node, which may be stale or missing).
    tex.flipY = false;
    inner.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh || !/label/i.test(o.name) || /shutter/i.test(o.name)) return;
      for (const mt of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
        const sm = mt as THREE.MeshStandardMaterial;
        sm.map = tex; sm.color.set(0xffffff); sm.needsUpdate = true;
      }
    });
  } else if (shape === 'floppy-5.25') {
    // A label strip over the painted one (lifted a little, and pulled forward in depth, so it never flickers).
    const d = DECAL_525;
    const geo = new THREE.PlaneGeometry(d.x1 - d.x0, d.z1 - d.z0).rotateX(-Math.PI / 2);
    tex.flipY = true;   // (plane UVs: canvas top towards -z, the jacket's middle)
    decal = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map: tex, roughness: 0.85, metalness: 0, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
    decal.name = 'Floppy525_LabelDecal';
    decal.position.set((d.x0 + d.x1) / 2, d.y + 0.00012, (d.z0 + d.z1) / 2);
    decal.receiveShadow = true;
    inner.add(decal);
  } else {
    tex.flipY = false;   // glTF UVs
    for (const l of byName('Label')) { l.map = tex; l.color.set(0xffffff); l.needsUpdate = true; }
  }

  const shellBase = new Map(byName('Shell').map((m) => [m, m.color.clone()]));
  const discBase = new Map(byName('Disc').map((m) => [m, m.color.clone()]));
  function restyle(next: MediaItem) {
    state.item = next;
    const drawn = drawLabel(next);
    canvas.width = drawn.width;
    canvas.height = drawn.height;
    canvas.getContext('2d')!.drawImage(drawn, 0, 0);
    tex.needsUpdate = true;
    const def = kindDef(next.kind);
    // Shell colour, only once one is chosen (the kind's default look leaves the model's own colour): the 3.5" shell
    // texture is scaled by chosen / its own colour (linear light), so its moulding detail stays. Not the 5.25"
    // jacket: it is near black, and scaling that up only brings out noise.
    for (const [m, base] of shellBase) {
      const want = next.look.shell, dflt = def?.look.shell;
      m.color.copy(base);
      if (shape === 'floppy-3.5' && want && want.toLowerCase() !== dflt?.toLowerCase()) {
        const a = new THREE.Color(want), b = new THREE.Color(SHELL_3_5);
        m.color.multiply(new THREE.Color(Math.min(a.r / b.r, 4), Math.min(a.g / b.g, 4), Math.min(a.b / b.b, 4)));
      }
    }
    for (const [m, base] of discBase) m.color.copy(base).multiply(new THREE.Color(DISC_TINT[next.look.disc ?? 'silver']));
    state.bump();
  }

  obj.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(obj);
  const rest = -box.min.y;
  obj.position.y = rest;
  const quat = (yaw: number) => new THREE.Quaternion().setFromAxisAngle(UP, yaw);
  let version = 0;
  const state: MediaState = {
    item, ctx, obj, rest, tl: new Timeline(), where: 'table', part: -1, follow: null, closeAfterPick: false,
    quat,
    yaw: () => new THREE.Euler().setFromQuaternion(obj.quaternion, 'YXZ').y,
    restyle,
    bump: () => { version++; },
  };
  restyle(item);

  const inst: MediaInstance = {
    root,
    media: state,
    get version() { return version; },
    get busy() { return state.tl.busy; },
    face(yaw) { obj.quaternion.copy(quat(yaw)); obj.updateMatrixWorld(true); version++; },
    body: { obj, rest, quat, into: () => hooks.into(state.item) },
    update(dt) {
      let moved = state.tl.update(dt);
      if (state.follow) {
        const p = state.follow().sub(root.position);
        if (p.distanceToSquared(obj.position) > 1e-12) { obj.position.copy(p); moved = true; }
      }
      if (moved) { obj.updateMatrixWorld(true); version++; }
      hooks.tick(inst);
    },
    target: () => hooks.target(inst),
    // "Pack away" only while there is a box to go back into; otherwise it is a plain removal.
    // (Any disk with a place in an object on the table goes back there: its own box, or the case it was put in.)
    removeLabel: () => (hooks.canPackAway?.(inst) ? `Pack away ${state.item.name}` : undefined),
    packAway: () => !!hooks.canPackAway?.(inst) && !!hooks.packAway?.(inst),
    actions: () => hooks.actions?.(inst) ?? [],
    step: () => false,
    reset() {},
    finish() { state.tl.finish(); version++; },
    state() {
      const p = obj.getWorldPosition(new THREE.Vector3());
      return { item: state.item.id, name: state.item.name, kind: state.item.kind, where: state.where, part: state.part, x: p.x, y: p.y, z: p.z, yaw: state.yaw() };
    },
    dispose() {
      state.tl.clear();
      tex.dispose();
      own.forEach((m) => m.dispose());
      if (decal) { decal.geometry.dispose(); (decal.material as THREE.Material).dispose(); }
      // (Geometry and the model's own textures are the shared template's: kept.)
    },
  };
  return inst;
}
