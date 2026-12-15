// A package as an Accessory (src/accessories/types.ts): its GLB on the table, its script driving it.
// The script asks (targets, hold, chooser, actions); this file turns those requests into the accessories framework's own
// objects (AccessoryTarget, HandItem, AccessoryChooser) and sends the answers (clicks, put down, picks) back to the script.
import * as THREE from 'three';
import type { Accessory, AccessoryAction, AccessoryContext, AccessoryInstance, AccessoryTarget, SpawnInfo } from '../accessories/types';
import { LIMITS, modelBytes, type OpenedPackage } from './manifest';
import { setItemModel } from '../media/item';
import { itemAcceptors, itemHomes, sceneSpawner, type ItemHome, type ItemPose } from '../media/scene-hook';
import { bindSlot, boundId, hasCopy, newCopyMedia, releaseCopy, templatesReady, watchMedia } from './media';
import { PackageResources } from './resources';
import { drawLabel } from '../media/label';
import { kindDef } from '../media/kinds';
import type { Cmd, MediaSlotInfo } from './sandbox';
import type { MediaItem } from '../media/types';
import { startScript, type ScriptHandle } from './script-client';
import { readText } from './zip';

const DEFAULT_ROW_ICON = '<rect x="3" y="3" width="10" height="10" rx="2" fill="none" stroke="currentColor" stroke-width="1.5"/>';
const UP = new THREE.Vector3(0, 1, 0);

export interface PackageAccessoryOptions {
  /** The user allowed the script (consent, plan section 5). False: a static model. */
  scriptAllowed: boolean;
  /** Menu icon (the inside of a 48x48 SVG); a plain box when absent. */
  icon?: string;
}

export function packageAccessory(pkg: OpenedPackage, opt: PackageAccessoryOptions): Accessory {
  const m = pkg.manifest;
  return {
    id: `pkg:${m.id}`,
    name: m.name,
    description: [m.year, m.author].filter(Boolean).join(' · ') || 'Package',
    icon: opt.icon ?? '<path d="M8 16l16-8 16 8v16l-16 8-16-8z M8 16l16 8 16-8 M24 24v16" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>',
    model: m.model,
    // Measured when spawned if the manifest does not say; this is the guess the spot search uses until then.
    footprint: m.footprint ?? { w: 0.2, d: 0.2, h: 0.1 },
    clearance: m.clearance,
    // Every copy put down is its own object (its own disks and state): see package/media.ts.
    multi: true,
    spawn: (ctx, info) => spawn(pkg, opt, ctx, info),
  };
}

async function spawn(pkg: OpenedPackage, opt: PackageAccessoryOptions, ctx: AccessoryContext, info: SpawnInfo): Promise<AccessoryInstance> {
  const m = pkg.manifest;
  const key = info.key;
  // Put down new: its own fresh disks, nothing of any earlier copy. Brought back: the disks it had (made new only if
  // it never had any, e.g. after the move to per-object storage).
  // The model loads while its disks are got ready (on a first run, a built-in's templates may still be being written).
  const modelLoad = modelBytes(pkg).then((b) => ctx.parseGlb(b));
  modelLoad.catch(() => { /* (thrown below) */ });
  try {
    await templatesReady(m.id);
    if (m.media.length && (!info.restore || !hasCopy(key))) await newCopyMedia(m, key);
  } catch (e) { void modelLoad.then(disposeTree, () => undefined); throw e; }
  const model = await modelLoad;
  const root = new THREE.Group();
  root.name = m.id;
  model.scale.multiplyScalar(m.scale);
  root.add(model);

  const nodes: Record<string, THREE.Object3D> = {};
  const missing: string[] = [];
  for (const [role, name] of Object.entries(m.nodes)) {
    const n = model.getObjectByName(name);
    if (n) nodes[role] = n; else missing.push(`${role} -> ${name}`);
  }
  if (missing.length) {
    const have: string[] = [];
    model.traverse((o) => { if (o.userData.name && have.length < 40) have.push(o.name); });
    disposeTree(root);
    throw new Error(`${m.name}: nodes not found in the model: ${missing.join(', ')}. The model has: ${have.join(', ')}`);
  }
  // `model` is the whole GLB: scripts can name it (drag it, anchor on it, reparent items back under it).
  if (!nodes.model) nodes.model = model;
  const rest = new Map<THREE.Object3D, { parent: THREE.Object3D; p: THREE.Vector3; q: THREE.Quaternion; s: THREE.Vector3; v: boolean }>();
  for (const n of Object.values(nodes)) rest.set(n, { parent: n.parent!, p: n.position.clone(), q: n.quaternion.clone(), s: n.scale.clone(), v: n.visible });

  const box = new THREE.Box3().setFromObject(root);
  const size = box.getSize(new THREE.Vector3());
  void size; // footprint comes from the manifest or the guess in packageAccessory; the measured box is for the console

  let version = 0;
  // Disk models handed out for items out of the object are clones of its slot node. The script (and the label
  // textures) swap the node's materials in after the clone may already exist (a disk left on the table is rebuilt on
  // load, before the script starts), so each clone takes the node's current materials again on every change.
  const clones = new Set<{ src: THREE.Object3D; dst: THREE.Object3D }>();
  const resyncClones = () => {
    for (const c of clones) {
      const a: THREE.Object3D[] = [], b: THREE.Object3D[] = [];
      c.src.traverse((o) => a.push(o)); c.dst.traverse((o) => b.push(o));
      if (a.length !== b.length) continue;
      a.forEach((o, i) => { const x = o as THREE.Mesh, y = b[i] as THREE.Mesh; if (x.isMesh && y.isMesh && y.material !== x.material) y.material = x.material; });
    }
  };
  const bump = () => { version++; resyncClones(); };
  // What the script last asked for.
  let targets: Extract<Cmd, { k: 'targets' }>['t'] = {};
  let actions: AccessoryAction[] = [];
  let failed: string | null = null;
  let handle: ScriptHandle | null = null;
  const send = (h: number | undefined, a?: string) => { if (h !== undefined) handle?.send({ h, a }); };

  // Media slots: the library items bound to them. An item out of the object (in the hand, on the table, in a drive) hides its node.
  let slotInfos: MediaSlotInfo[] = [];
  let slotItems = new Map<string, MediaItem>();
  const res = new PackageResources(pkg, { maxAnisotropy: ctx.maxAnisotropy, items: () => slotItems, onChange: bump });
  const slotNode = (slotId: string) => { const r = m.media.find((x) => x.id === slotId)?.node; return r ? nodes[r] : undefined; };
  // A disk taken out of the object keeps the object's own model for it (not the stock floppy/CD). The library item's
  // frame is the stock models' (media/item.ts): label face up (+y), a floppy's shutter away (-z), origin in the middle.
  // The package's disk node is put in that frame from its own parts: up is the side its label (a child or material named
  // "label"/"front") is on, forward is towards its shutter (a child named "shutter"); without them, the node's +z and -y.
  const modelled = new Set<string>();
  const diskFrame = (slotId: string): { q: THREE.Quaternion; c: THREE.Vector3; s: THREE.Vector3 } | null => {
    const n = slotNode(slotId);
    if (!n) return null;
    root.updateMatrixWorld(true);
    const inv = n.matrixWorld.clone().invert();
    const boxOf = (match: (o: THREE.Object3D) => boolean) => {
      const b = new THREE.Box3();
      n.traverse((o) => {
        const mesh = o as THREE.Mesh;
        if (!mesh.isMesh || !mesh.geometry) return;
        let hit = false;
        for (let x: THREE.Object3D | null = o; x && x !== n.parent; x = x.parent) if (x !== n && match(x)) hit = true;
        const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
        if (!hit && !mats.some((mt) => mt && match({ name: mt.name } as THREE.Object3D))) return;
        if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
        b.union(mesh.geometry.boundingBox!.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, mesh.matrixWorld)));
      });
      return b;
    };
    const all = boxOf(() => true);
    if (all.isEmpty()) return null;
    const c = all.getCenter(new THREE.Vector3()), dim = all.getSize(new THREE.Vector3());
    const thin = dim.x <= dim.y && dim.x <= dim.z ? new THREE.Vector3(1, 0, 0) : dim.y <= dim.z ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(0, 0, 1);
    const label = boxOf((o) => /label|front/i.test(o.name));
    const up = thin.clone();
    if (!label.isEmpty() ? label.getCenter(new THREE.Vector3()).sub(c).dot(up) < 0 : new THREE.Vector3(0, 0, 1).dot(up) < 0) up.negate();
    const shutter = boxOf((o) => /shutter/i.test(o.name));
    const fwd = (shutter.isEmpty() ? new THREE.Vector3(0, -1, 0) : shutter.getCenter(new THREE.Vector3()).sub(c));
    fwd.addScaledVector(up, -fwd.dot(up));
    if (fwd.lengthSq() < 1e-10) fwd.set(0, 0, -1).addScaledVector(up, -up.z);
    fwd.normalize();
    // Columns: where the item's x, y, z are in the node's frame; its inverse turns the node into the item's frame.
    const yAx = up, zAx = fwd.clone().negate(), xAx = new THREE.Vector3().crossVectors(yAx, zAx);
    const q = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(xAx, yAx, zAx)).invert();
    const s = new THREE.Vector3();
    new THREE.Matrix4().copy(root.matrixWorld).invert().multiply(n.matrixWorld).decompose(new THREE.Vector3(), new THREE.Quaternion(), s);
    return { q, c, s };
  };
  const diskModel = (slotId: string): THREE.Object3D | null => {
    const n = slotNode(slotId), f = diskFrame(slotId);
    if (!n || !f) return null;
    const piece = n.clone(true);
    piece.visible = true;   // (the node is hidden while its disk is out)
    piece.position.copy(f.c).negate(); piece.quaternion.identity(); piece.scale.set(1, 1, 1);
    const wrap = new THREE.Group();
    wrap.scale.copy(f.s);
    wrap.quaternion.copy(f.q);
    wrap.add(piece);
    clones.add({ src: n, dst: piece });
    if (clones.size > 48) clones.delete(clones.values().next().value!);
    return wrap;
  };
  /** Where the item's body is when it lies exactly as the slot's node does now (taken out at this pose, put back to it). */
  const nodePose = (slotId: string): ItemPose | null => {
    const n = slotNode(slotId), f = diskFrame(slotId);
    if (!n || !f) return null;
    const qn = new THREE.Quaternion();
    n.matrixWorld.decompose(new THREE.Vector3(), qn, new THREE.Vector3());
    return { pos: n.localToWorld(f.c.clone()), quat: qn.multiply(f.q.clone().invert()) };
  };
  const modelYaw = () => new THREE.Euler().setFromQuaternion(model.getWorldQuaternion(new THREE.Quaternion()), 'YXZ').y;
  // What a held disk aims at to go back: the box, and the thing it came in when that is out on the table (a packet).
  const overOf = (o: THREE.Object3D) => () => { const b = new THREE.Box3().setFromObject(o), c = b.getCenter(new THREE.Vector3()); return new THREE.Vector3(c.x, b.max.y + 0.05, c.z); };
  /** What the slot's node is in: the box, or a packet out of it on the table. */
  const holderOf = (slotId: string): THREE.Object3D => {
    let top = slotNode(slotId) ?? null;
    while (top && top.parent && top.parent !== root) top = top.parent;
    return top && top.parent === root ? top : model;
  };
  let sealed = false;   // the script closed it (host.media.seal): a held disk cannot go back in
  const homeAims = (slotId: string) => {
    if (sealed) return [];
    const out = [{ obj: model as THREE.Object3D, hover: overOf(model) }], h = holderOf(slotId);
    if (h !== model) out.push({ obj: h, hover: overOf(h) });
    return out;
  };
  // The homes this object set (a disk that moved to another object meanwhile has that one's home: not ours to drop).
  const myHomes = new Map<string, ItemHome>();
  const dropHomes = () => {
    for (const id of modelled) setItemModel(id, null);
    modelled.clear();
    for (const [id, h] of myHomes) if (itemHomes.get(id) === h) itemHomes.delete(id);
    myHomes.clear();
  };
  const syncModels = () => {
    dropHomes();
    for (const slot of m.media) {
      const id = slot.node ? boundId(key, slot.id) : null;
      if (!id) continue;
      // Taken out, a disk is the stock model of its kind, unless the slot says `model: "own"`: then it keeps this
      // object's own model of it (a clone of the slot's node; only while this object is on show to hand it out).
      modelled.add(id);
      setItemModel(id, slot.model === 'own' ? () => diskModel(slot.id) : null);
      const h = homeFor(slot.id);
      myHomes.set(id, h);
      itemHomes.set(id, h);
    }
  };
  // A slot with `look: 'item'` shows the bound disk itself: the stock 3.5" floppy with that item's label and shell colour, standing
  // where the model's own disk stands (that disk's meshes are hidden while it is there).
  const looks = new Map<string, { key: string; obj: THREE.Object3D }>();
  // (Loaded up front: a disk put in for the first time must already wear its look when it lands.)
  let floppyTpl: Promise<THREE.Object3D> | null = m.media.some((s) => s.look === 'item') ? ctx.loadGlb('3.5-floppy.glb') : null;
  const ownMeshes = (n: THREE.Object3D, keep: THREE.Object3D | null, on: boolean) => n.traverse((o) => { if ((o as THREE.Mesh).isMesh && (!keep || !isUnder(o, keep))) o.visible = on; });
  const isUnder = (o: THREE.Object3D, anc: THREE.Object3D) => { for (let p: THREE.Object3D | null = o; p; p = p.parent) if (p === anc) return true; return false; };
  const syncLooks = (items: Map<string, MediaItem>) => {
    for (const slot of m.media) {
      if (slot.look !== 'item') continue;
      const n = slotNode(slot.id);
      if (!n) continue;
      const item = items.get(slot.id), cur = looks.get(slot.id);
      if (!item) { if (cur) { cur.obj.removeFromParent(); looks.delete(slot.id); ownMeshes(n, null, true); } continue; }
      const lookKey = item.id + '|' + item.name + '|' + JSON.stringify(item.look);
      if (cur?.key === lookKey) continue;
      floppyTpl ??= ctx.loadGlb('3.5-floppy.glb');
      void floppyTpl.then((tpl) => {
        if (disposed || looks.get(slot.id)?.key === lookKey) return;
        looks.get(slot.id)?.obj.removeFromParent();
        const disk = tpl.clone(true);
        const own = new Map<THREE.Material, THREE.MeshStandardMaterial>();
        disk.traverse((o) => {
          const mesh = o as THREE.Mesh;
          if (!mesh.isMesh) return;
          mesh.castShadow = mesh.receiveShadow = true;
          const swap = (mt: THREE.Material) => { if (!own.has(mt)) own.set(mt, mt.clone() as THREE.MeshStandardMaterial); return own.get(mt)!; };
          mesh.material = Array.isArray(mesh.material) ? mesh.material.map(swap) : swap(mesh.material);
        });
        const mats = [...own.values()];
        const tex = new THREE.CanvasTexture(drawLabel(item));
        tex.flipY = false; tex.colorSpace = THREE.SRGBColorSpace;
        for (const mt of mats.filter((x) => x.name === 'Label')) { mt.map = tex; mt.color.set(0xffffff); mt.needsUpdate = true; }
        const want = item.look.shell, dflt = kindDef(item.kind)?.look.shell;
        if (want && want.toLowerCase() !== dflt?.toLowerCase()) {
          const a = new THREE.Color(want), b = new THREE.Color('#c8c4bc');
          for (const mt of mats.filter((x) => x.name === 'Shell')) mt.color.multiply(new THREE.Color(Math.min(a.r / b.r, 4), Math.min(a.g / b.g, 4), Math.min(a.b / b.b, 4)));
        }
        // The stock floppy lies face up with its shutter away: stood up (face to the front, shutter up), centred on the node.
        const c = new THREE.Box3().setFromObject(disk).getCenter(new THREE.Vector3());
        disk.position.sub(c);
        const wrap = new THREE.Group();
        wrap.rotation.x = Math.PI / 2;
        wrap.add(disk);
        ownMeshes(n, null, false);
        n.add(wrap);
        looks.set(slot.id, { key: lookKey, obj: wrap });
        bump();
      });
    }
  };
  // An object that takes loose disks (its script asked: `host.media.accept(true)`, the case is open): the next free slot of the
  // disk's kind, with a node, gets bound to it.
  const freeSlot = (item: MediaItem) => m.media.find((s) => s.node && s.kind === item.kind && !boundId(key, s.id));
  /** Where a disk in this object's slot goes back to (aimed at with the disk held, or Pack away). */
  function homeFor(slotId: string): ItemHome {
    return {
      owner: key,
      name: m.name,
      aims: () => homeAims(slotId),
      seat: () => { const p = nodePose(slotId); return p && { ...p, clear: new THREE.Box3().setFromObject(holderOf(slotId)).max.y }; },
      // Swap in the same frame: the object's disk shows as the flying one goes, never both, never neither.
      arrived: () => { const n = slotNode(slotId); if (n && !disposed) { n.visible = true; bump(); } },
    };
  }
  const setAccept = (on: boolean) => {
    if (!on) { itemAcceptors.delete(key); return; }
    itemAcceptors.set(key, {
      owner: key,
      name: m.name,
      aims: () => homeAims(''),
      check: (item) => (freeSlot(item) ? null : `${m.name} has no free place for ${item.name}`),
      seat: (item) => { const s = freeSlot(item); return s ? homeFor(s.id).seat() : null; },
      // (bindSlot takes it out of whatever object had it: one disk, one place)
      accept: (item) => { const s = freeSlot(item); if (!s) return null; bindSlot(key, s.id, item.id); return homeFor(s.id); },
    });
  };
  // A slot's node is hidden while its disk is out: on the table, in the hand, flying back in, in a drive (package/media.ts
  // counts it out for as long as the scene has a model of it, so there is no moment with two disks or none). A disk
  // flying home is shown here the moment it lands (homeFor().arrived).
  const applyVisible = (infos: MediaSlotInfo[]) => {
    for (const i of infos) {
      const n = slotNode(i.id);
      if (n) n.visible = i.state === 'in';   // (unbound: an empty place in the object, no disk to show)
    }
  };
  const media = m.media.length ? watchMedia(m, key, (infos, items) => {
    if (disposed) return;   // (a push queued just before it went)
    syncModels();
    slotInfos = infos; slotItems = items; res.refreshLabels(); syncLooks(items);
    applyVisible(infos);
    handle?.setMedia(infos);
    bump();
  }) : null;

  // The framework needs held and dragged things to be children of the root.
  const toRoot = (o: THREE.Object3D) => { if (o.parent !== root) root.attach(o); return o; };
  const world = (role: string | undefined) => (role && nodes[role] ? nodes[role].getWorldPosition(new THREE.Vector3()) : root.getWorldPosition(new THREE.Vector3()));

  const onCommand = (c: Cmd) => {
    switch (c.k) {
      case 'targets': targets = c.t; break;
      case 'actions': actions = c.list.map((a) => ({ label: a.label, run: () => send(a.run) })); break;
      case 'remove':   // off the table for good, as Remove in its menu (removed() below); `keep`: its loose disks stay
        keepLoose = !!c.keep;
        ctx.remove(root);
        break;
      case 'mat': if (nodes[c.role]) res.material(nodes[c.role], c); break;
      case 'canvas': res.canvas(c); break;
      case 'sound': void res.sound(c); break;
      case 'accept': setAccept(c.on); break;
      case 'seal': sealed = c.on; break;
      case 'putaway': { const id = boundId(key, c.id); const sp = sceneSpawner(); if (id && sp?.has(id)) sp.home(id); break; }
      case 'spill': void (async () => {   // every disk still in it onto the table, each where it lies now
        const ids = slotInfos.filter((i) => i.bound && i.state === 'in').map((i) => i.id);
        const yaw = modelYaw();
        for (const id of ids) {
          const p = nodePose(id) ?? { pos: root.getWorldPosition(new THREE.Vector3()) };
          const at = { x: p.pos.x, z: p.pos.z, yaw };
          await media?.take(id, (t) => ctx.notice(t), undefined, at);
        }
        send(c.done);
      })(); break;
      case 'take': void media?.take(c.id, (t) => ctx.notice(t), () => { const p = nodePose(c.id); return p && { ...p, yaw: modelYaw() }; }); break;
      case 'save': saved.data = c.data; persistSoon(); break;
      case 'letgo': ctx.letGo(root); break;
      case 'reparent': {
        const n = nodes[c.role], p = c.parent === null ? root : nodes[c.parent];
        // (Never a node under itself.)
        if (n && p && n !== p) { let up: THREE.Object3D | null = p, bad = false; while (up) { if (up === n) bad = true; up = up.parent; } if (!bad) p.attach(n); }
        handle?.reparented(c.token, c.role);
        break;
      }
      case 'chooser':
        if (!c.c) { ctx.choose(null); break; }
        {
          const ch = c.c;
          ctx.choose({
            title: ch.title, owner: root, anchor: () => world(ch.anchor),
            rows: ch.rows.map((r) => ({ id: r.id, label: r.label, icon: r.icon ?? DEFAULT_ROW_ICON, obj: nodes[r.role] })),
            pick: (id) => send(ch.pick, id),
            all: ch.all ? { label: ch.all.label, run: () => send(ch.all!.run) } : undefined,
            actions: ch.actions?.map((a) => ({ label: a.label, run: () => send(a.run) })),
          });
        }
        break;
      case 'hold': {
        held = c.role;
        const obj = toRoot(nodes[c.role]);
        const base = new THREE.Quaternion().setFromEuler(new THREE.Euler(...c.rot));
        const p = obj.getWorldPosition(new THREE.Vector3());
        ctx.hold({
          obj, label: c.label, rest: c.rest,
          quat: (yaw) => new THREE.Quaternion().setFromAxisAngle(UP, yaw).multiply(base),
          start: { x: p.x, z: p.z, yaw: 0 },
          place: () => { held = null; bump(); send(c.onPlace); persistSoon(); },
          cancel: () => { held = null; bump(); send(c.onCancel); },
          into: c.into.length ? c.into.map((t) => ({ obj: nodes[t.role], hint: t.hint, fits: t.fits, put: () => { held = null; bump(); send(t.put); } })) : undefined,
        });
        break;
      }
    }
    bump();
  };

  // ---- Saved state (lid, contents out on the table): localStorage, one entry per object (its key). ----
  // The script keeps its own state (host.save); the poses of its parts lying on the table are kept here, relative to
  // the box, and handed back to the script (host.saved) when the scene brings the box back.
  let held: string | null = null, removed = false, disposed = false, keepLoose = false;
  let whenPlaced: (() => void) | null = null;
  const saved: { data?: unknown } = {};
  const restoring = info.restore;
  if (!restoring) clearState(); else saved.data = loadState(key)?.data;
  let persistTimer = 0;
  function persistSoon() { clearTimeout(persistTimer); persistTimer = window.setTimeout(persist, 300); }
  function persist() {
    clearTimeout(persistTimer);
    if (removed || saved.data === undefined) return;
    model.updateMatrixWorld(true);
    const inv = model.matrixWorld.clone().invert(), poses: SavedState['poses'] = {};
    for (const [role, n] of Object.entries(nodes)) {
      if (n === model || n.parent !== root || role === held) continue;
      const mt = new THREE.Matrix4().multiplyMatrices(inv, n.matrixWorld), p = new THREE.Vector3(), q = new THREE.Quaternion();
      mt.decompose(p, q, new THREE.Vector3());
      poses[role] = { p: p.toArray().map((v) => +v.toFixed(5)) as Vec3, q: q.toArray().map((v) => +v.toFixed(5)) as [number, number, number, number] };
    }
    storeState(key, { data: saved.data, poses });
  }
  function clearState() { storeState(key, null); }
  /** What the script gets back: its data, and its parts' poses on the table in the root's frame (as node.position/rotation). */
  function savedForScript() {
    const st = restoring ? loadState(key) : null;
    if (!st) return undefined;
    root.updateMatrixWorld(true);
    const poses: Record<string, { position: Vec3; rotation: Vec3 }> = {};
    for (const [role, ps] of Object.entries(st.poses ?? {})) {
      if (!nodes[role]) continue;
      const mt = new THREE.Matrix4().compose(new THREE.Vector3(...ps.p), new THREE.Quaternion(...ps.q), new THREE.Vector3(1, 1, 1));
      // (The node's own scale stays: only where it is and how it is turned.)
      const local = new THREE.Matrix4().multiplyMatrices(model.matrix, mt), p = new THREE.Vector3(), q = new THREE.Quaternion();
      local.decompose(p, q, new THREE.Vector3());
      const e = new THREE.Euler().setFromQuaternion(q);
      poses[role] = { position: p.toArray() as Vec3, rotation: [e.x, e.y, e.z] };
    }
    return { data: st.data, poses };
  }
  const onHide = () => persist();
  window.addEventListener('pagehide', onHide);

  const boot = () => {
    handle?.dispose();
    handle = null;
    failed = null;
    targets = {}; actions = [];
    syncModels();
    void media?.read().then((r) => { syncModels(); slotInfos = r.infos; slotItems = r.items; res.refreshLabels(); applyVisible(r.infos); bump(); });
    if (!opt.scriptAllowed || !m.script) return;
    const placed = new Promise<void>((r) => { whenPlaced = r; });
    void Promise.all([readText(pkg.src, pkg.entries.get(m.script)!, LIMITS.scriptBytes), media?.read(), placed]).then(([script, mr]) => {
      if (disposed) return;
      handle = startScript({
        script, nodes, media: mr?.infos, saved: savedForScript(), scriptMs: m.limits.scriptMs, onCommand, onChange: bump,
        onLog: (t) => console.info(`[${m.name}] ${t}`),
        onNotice: (t) => ctx.notice(t),
        onFail: (e) => { failed = e; ctx.notice(`${m.name}: the script stopped (${e})`, 8000); console.warn(`[${m.name}] ${e}`); bump(); },
      });
    });
  };
  boot();

  const roleAbove = (hit: THREE.Object3D): string | null => {
    const byNode = new Map(Object.entries(nodes).map(([r, n]) => [n, r]));
    for (let o: THREE.Object3D | null = hit; o && o !== root.parent; o = o.parent) { const r = byNode.get(o); if (r && targets[r]) return r; }
    return null;
  };

  // A slot with a node and no script target of its own: click it to take what it holds.
  const slotTarget = (hit: THREE.Object3D): AccessoryTarget | null => {
    for (const slot of m.media) {
      const n = slotNode(slot.id);
      if (!n || !n.visible) continue;
      for (let o: THREE.Object3D | null = hit; o && o !== root.parent; o = o.parent) if (o === n) {
        const info = slotInfos.find((i) => i.id === slot.id);
        if (!info || info.state === 'out') return null;
        return { hint: info.bound ? `Click to take ${slot.label}` : `${slot.label}: no disk image chosen`, highlight: n, click: () => void media!.take(slot.id, (t) => ctx.notice(t)) };
      }
    }
    return null;
  };

  return {
    root,
    get version() { return version; },
    busy: false,
    body: { obj: model, rest: 0, quat: (yaw) => new THREE.Quaternion().setFromAxisAngle(UP, yaw) },
    face(yaw) { model.rotation.y = yaw; model.updateMatrixWorld(true); bump(); },
    update() { if (whenPlaced) { const r = whenPlaced; whenPlaced = null; r(); } },
    target(hit): AccessoryTarget | null {
      const role = roleAbove(hit);
      if (!role) return slotTarget(hit);
      const t = targets[role];
      return {
        hint: t.hint,
        click: t.click === undefined ? undefined : () => send(t.click),
        tap: t.tap,
        drag: t.drag && nodes[t.drag] ? toRoot(nodes[t.drag]) : undefined,
        highlight: nodes[t.highlight ?? role],
      };
    },
    actions: () => actions,
    step: () => false,
    reset() {
      ctx.letGo(root); ctx.choose(null); clearState(); saved.data = undefined;
      for (const [n, r] of rest) { r.parent.add(n); n.position.copy(r.p); n.quaternion.copy(r.q); n.scale.copy(r.s); n.visible = r.v; }
      boot(); bump();
    },
    finish() {},
    state: () => ({ package: m.id, key, script: !!m.script && opt.scriptAllowed, failed, targets: Object.keys(targets), media: slotInfos }),
    // Off the table for good: its state and its disks are let go (package/media.ts releaseCopy).
    removed() { removed = true; clearState(); void releaseCopy(key, keepLoose); },
    dispose() {
      persist(); disposed = true;
      if (itemAcceptors.get(key)) itemAcceptors.delete(key);
      clones.clear();
      window.removeEventListener('pagehide', onHide);
      handle?.dispose(); handle = null; media?.dispose();
      dropHomes();
      res.dispose(); disposeTree(root);
    },
  };
}

function disposeTree(root: THREE.Object3D) {
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    mesh.geometry?.dispose();
    for (const mat of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
      if (!mat) continue;
      for (const v of Object.values(mat)) if (v && (v as THREE.Texture).isTexture) (v as THREE.Texture).dispose();
      mat.dispose();
    }
  });
}

type Vec3 = [number, number, number];
type SavedState = { data: unknown; poses: Record<string, { p: Vec3; q: [number, number, number, number] }> };
const STATE_KEY = 'computeum-object-state';   // object key -> its state (was computeum-package-state, one per package)
let oldDropped = false;
function loadAllState(): Record<string, SavedState> {
  if (!oldDropped) { oldDropped = true; try { localStorage.removeItem('computeum-package-state'); } catch { /* private window */ } }
  try { const v = JSON.parse(localStorage.getItem(STATE_KEY) ?? '{}') as unknown; return v && typeof v === 'object' && !Array.isArray(v) ? v as Record<string, SavedState> : {}; }
  catch { return {}; }
}
function loadState(id: string): SavedState | null { return loadAllState()[id] ?? null; }
function storeState(id: string, st: SavedState | null) {
  const all = loadAllState();
  if (st) all[id] = st; else if (id in all) delete all[id]; else return;
  try { localStorage.setItem(STATE_KEY, JSON.stringify(all)); } catch { /* private window */ }
}
