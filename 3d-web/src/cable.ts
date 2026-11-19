// A cable from a peripheral (the desk mouse, the keyboard) to a USB port on the machine, simulated
// as a rope.
//
// The rope is a chain of points (Verlet integration): gravity pulls them down, distance constraints
// keep the links their length, softer ones stop it folding sharply (a cable has some stiffness),
// and the points rest on the table, the keyboard and the machine's base instead of
// passing through them. Points lying on a surface lose most of their sliding speed (friction), so
// the cable drags behind the mouse and stays where it is left. The ends are pinned: one in the
// peripheral (the mouse's front, the keyboard's back), one in a USB plug in the port.
//
// When nothing moves the rope goes to sleep: no simulation, no geometry upload, no shadow redraw.
import * as THREE from 'three';

const DEFAULT_NODES = 56;
const DEFAULT_RADIUS = 0.0018;   // metres (the Pro Mouse cable is ~3.5 mm thick)
const SLACK = 1.06;              // cable length / length of the tightest route round the dome...
const MIN_LENGTH = 0.85;         // ...but at least this, metres
const TETHER_PASSES = 3;         // drag/pull passes when the mouse pulls on the cable
const SUBSTEP = 1 / 120;         // s
const MAX_SUBSTEPS = 4;          // per frame; slower frames run the cable slower rather than stall
const ITERATIONS = 14;           // constraint passes per substep
// Damping is heavy: a real cable is heavy for its stiffness and does not whip about. The constraint
// corrections (the cable being dragged, pushed out of things) otherwise turn into speed.
const DAMPING = 0.96;            // velocity kept per substep (air)
const FRICTION = 0.85;           // share of sliding speed lost per substep on a surface
// Stiffness: points two, three and four links apart stay at least this many links apart, which
// limits how sharply the cable can bend (to a radius of ~5 cm), so slack forms gentle curves
// rather than loops and kinks.
const BEND2 = 1.96, BEND3 = 2.9, BEND4 = 3.8;
const BEND_STRENGTH = 0.8;       // share of a bend violation corrected per pass
// Points 8 and 16 links apart stay at least this many links apart, so the cable cannot curl into a
// loop (a half turn over 8 links still fits; a full turn does not).
const UNCURL8 = 5, UNCURL16 = 9;
const FLAT = 0.01;               // m above the table within which the cable counts as lying on it
const STATIC_SPEED = 0.0006;     // m per substep (7 cm/s): slower than this, a point on a surface sticks
const SETTLE_AFTER = 0.25;       // s after the mouse stops before the cable is calmed...
const SETTLE_TIME = 0.6;         // ...over this long, then it sleeps
const GRAVITY = -9.8;
const SAMPLES = 3;               // tube rings per link (Catmull-Rom between points)
const SIDES = 8;                 // tube sides
const JACK = { r: 0.0035, len: 0.016 };   // 3.5 mm audio plug
const PLUG = { w: 0.012, h: 0.0055, len: 0.016 };   // USB-A plug body, metres

export type Cable = {
  /**
   * Drag the cable's mouse end toward mouse position `to` (world). The cable does not stretch:
   * returns where the mouse can actually go (short of `to` once the cable is taut, along its
   * real path round the dome and keyboard), and commit() to make that the cable's shape.
   */
  tether(to: THREE.Vector3): { pos: THREE.Vector3; commit(): void };
  /** The cable's points (world), for other cables to keep clear of. */
  readonly points: readonly THREE.Vector3[];
  /** Cables this one does not pass through (it is pushed off them; they are not moved). */
  avoid(others: Cable[]): void;
  /** Changes whenever the cable is redrawn (for redrawing shadows). */
  readonly version: number;
  update(dt: number): void;
  /** Move everything by -offset (the scene is recentred after a machine switch). */
  shift(offset: THREE.Vector3): void;
  dispose(): void;
};

type Box = { min: THREE.Vector3; max: THREE.Vector3 };

export type CableOptions = {
  /** Where along the peripheral's -z side the cable leaves it, 0 (left) .. 1 (right). Default 0.5. */
  exitAlong?: number;
  /** Height of the exit above the peripheral's underside, metres. Default 0.007. */
  exitHeight?: number;
  /** Side of the dome it is first laid round: -1 left, 1 right. Default: the side the peripheral is on. */
  side?: number;
  /** Where the cable leaves `end` (world point at construction), default: its -z side as above. */
  exitPoint?: THREE.Vector3;
  /** Direction it leaves in, default -z. */
  exitDir?: THREE.Vector3;
  /**
   * The port's opening (e.g. its "molded opening edge"): the plug sits in the opening, pointing
   * straight out of it level with the table (from the port's floor to its opening), instead of along
   * the dome's normal. For ports set in the base's vertical skirt.
   */
  mouth?: THREE.Object3D;
  /** Plug into a fixed point instead of a port object: world position and the direction the cable arrives from. */
  target?: { pos: THREE.Vector3; normal: THREE.Vector3 };
  /** The plug at the far end: a USB-A plug (default), a 3.5 mm jack, or none (the cable is fixed to it). */
  plug?: 'usb' | 'jack' | 'none';
  /** The plug's colour (default near white, the iMacs' USB plugs). */
  plugColor?: number;
  /** A USB plug going into a fixed point (`target`) is turned upright (its wide side vertical), for a socket that is a vertical slot. */
  upright?: boolean;
  /** Cable length, metres. Default: the tightest route plus slack. */
  length?: number;
  /**
   * The machine is a long, low box (the A3010, its plug on its back): the cable keeps out of the box round
   * its parts touching the table, not a dome over it, and is first laid round the box's back corner on the
   * peripheral's side and along its back to the plug, the slack bulging out to the side.
   */
  box?: boolean;
  /** A simple cable between two nearby things (no dome routing): it hangs in a loop between them. */
  direct?: boolean;
  /**
   * Points along the rope (default 56). The stiffness is set in links (see BEND2...), so more points make
   * shorter links and let the cable bend tighter: for a thin cord that must turn in a narrow gap.
   */
  nodes?: number;
  /** Cable radius, metres. Default 1.8 mm. */
  radius?: number;
  /** Material for the tube (plain, untextured: the tube has no texture coordinates; disposed with the cable). */
  material?: THREE.Material;
  /**
   * Meshes that form the machine (instead of everything under `base`): the dome and the cable's
   * ground contact are taken from these only. For a machine whose keyboard, mouse and cables are
   * part of the same model.
   */
  baseParts?: THREE.Object3D[];
  /**
   * Wind the tube's triangles so the outside faces out. The default winding is inside out (the
   * outside is lit as a back face, so a dark cable looks near black); kept for the existing cables,
   * whose look it sets, but a cable with a real colour needs this.
   */
  outwardFaces?: boolean;
};

/**
 * @param end      the peripheral; the cable leaves it from its side facing -z (towards the machine)
 * @param port     the USB port's cavity: the plug goes in along the base's surface normal
 * @param table    the table (top and edges)
 * @param blockers solid objects the cable lies on rather than passes through (the keyboard)
 * @param base     the machine: its parts touching the table form the dome the cable drapes over
 */
export function initCable(scene: THREE.Scene, end: THREE.Object3D, port: THREE.Object3D | null, table: THREE.Object3D,
  blockers: THREE.Object3D[], base: THREE.Object3D, opts: CableOptions = {}): Cable {
  blockers = blockers.filter((b) => b !== end);
  const NODES = opts.nodes ?? DEFAULT_NODES;
  const RADIUS = opts.radius ?? DEFAULT_RADIUS;
  const tbox = new THREE.Box3().setFromObject(table);
  const top = tbox.max.y;

  // The dome: an ellipsoid over the footprint of everything of the machine touching the table.
  const dome = new THREE.Box3(), b = new THREE.Box3();
  for (const root of opts.baseParts ?? [base]) root.traverse((o) => {
    if (!(o as THREE.Mesh).isMesh) return;
    b.setFromObject(o);
    if (b.min.y < top + 0.01) dome.union(b);
  });
  const dc = dome.getCenter(new THREE.Vector3()), ds = dome.getSize(new THREE.Vector3());
  const domeR = Math.max(ds.x, ds.z) / 2 + RADIUS, domeH = dome.max.y - top + RADIUS;
  // The box (opts.box), from below the table top to the machine's top, a cable's radius all round.
  const bodyMin = dome.min.clone().subScalar(RADIUS).setY(top - 0.01), bodyMax = dome.max.clone().addScalar(RADIUS);
  const solid: Box[] = blockers.map((o) => {
    const r = new THREE.Box3().setFromObject(o);
    // Down to the table: the cable must not slip under something standing on little feet.
    r.min.y = Math.min(r.min.y, top - 0.01);
    return { min: r.min.clone().subScalar(RADIUS), max: r.max.clone().addScalar(RADIUS) };
  });

  // The peripheral: where the cable leaves it, and its own box (the cable does not pass through it).
  end.updateMatrixWorld(true);
  const mbox = new THREE.Box3().setFromObject(end);
  const mpos = end.getWorldPosition(new THREE.Vector3());
  const exitOffset = (opts.exitPoint ?? new THREE.Vector3(THREE.MathUtils.lerp(mbox.min.x, mbox.max.x, opts.exitAlong ?? 0.5),
    mbox.min.y + (opts.exitHeight ?? 0.007), mbox.min.z + 0.003)).clone().sub(mpos);
  mbox.min.y = Math.min(mbox.min.y, top - 0.01);
  const endMin = mbox.min.clone().sub(mpos).subScalar(RADIUS), endMax = mbox.max.clone().sub(mpos).addScalar(RADIUS);
  const exitDir = (opts.exitDir ?? new THREE.Vector3(0, 0, -1)).clone().normalize();

  // The port: the plug sits in it along the dome's normal there.
  const plugKind = opts.plug ?? 'usb';
  let portPos: THREE.Vector3, normal: THREE.Vector3, upright = opts.upright ?? false;
  if (opts.target || !port) {
    portPos = opts.target!.pos.clone();
    normal = opts.target!.normal.clone().normalize();
  } else {
    const portBox = new THREE.Box3().setFromObject(port);
    portPos = portBox.getCenter(new THREE.Vector3());
    const portSize = portBox.getSize(new THREE.Vector3());
    upright = portSize.y > Math.hypot(portSize.x, portSize.z);   // slot taller than it is wide
    const mouth = opts.mouth ? new THREE.Box3().setFromObject(opts.mouth).getCenter(new THREE.Vector3()) : null;
    const out = mouth?.clone().sub(portPos).setY(0);
    if (mouth && out && out.lengthSq() > 1e-8) {
      // Out of the opening, level: the plug's body starts at the opening's face.
      normal = out.normalize();
      portPos = mouth.setY(portPos.y);
    } else normal = new THREE.Vector3((portPos.x - dc.x) / domeR, (portPos.y - top) / domeH, (portPos.z - dc.z) / domeR)
      .multiply(new THREE.Vector3(1 / domeR, 1 / domeH, 1 / domeR)).normalize();
  }
  const plugLen = plugKind === 'jack' ? JACK.len : plugKind === 'none' ? 0.002 : PLUG.len;
  const plugEnd = portPos.clone().addScaledVector(normal, plugLen);

  const plug = new THREE.Mesh(
    plugKind === 'jack' ? new THREE.CylinderGeometry(JACK.r, JACK.r, JACK.len, 12).rotateX(Math.PI / 2)
      : plugKind === 'none' ? new THREE.BufferGeometry()
      : new THREE.BoxGeometry(upright ? PLUG.h : PLUG.w, upright ? PLUG.w : PLUG.h, PLUG.len),
    new THREE.MeshStandardMaterial({ color: opts.plugColor ?? 0xeeeeec, roughness: 0.35 }));
  plug.position.copy(portPos).addScaledVector(normal, plugLen / 2);
  plug.lookAt(plugEnd.clone().add(normal));
  plug.castShadow = plug.receiveShadow = true;
  plug.visible = plugKind !== 'none';
  scene.add(plug);

  // ---- The rope -----------------------------------------------------------------------------------
  const p = Array.from({ length: NODES }, () => new THREE.Vector3());
  const prev = Array.from({ length: NODES }, () => new THREE.Vector3());
  const exit = () => end.getWorldPosition(new THREE.Vector3()).add(exitOffset);

  // Laid round the side of the dome the mouse is on, along a route widened until it is the
  // cable's full length, so the slack starts out as one broad loop.
  const a = exit();
  const side = opts.side ?? (Math.sign(a.x - dc.x) || 1);
  // Round a box, the cable's turn out of the plug is held in shape (its points pinned): out of the plug, down
  // to the table and a quarter turn into the gap behind the box, towards the peripheral's side. A rope pinned
  // in a raised plug and left to turn as it drops does not settle cleanly (it hooks round the other way).
  const plugTurn: THREE.Vector3[] = [];
  if (opts.box) {
    const R = 0.035, s0 = plugEnd.clone().addScaledVector(normal, 0.006);
    plugTurn.push(plugEnd.clone(), s0);
    for (let k = 1; k <= 12; k++) {
      const t = (k / 12) * Math.PI / 2;
      plugTurn.push(new THREE.Vector3(s0.x + side * R * (1 - Math.cos(t)), THREE.MathUtils.lerp(s0.y, top + RADIUS, Math.min(1, k / 7)),
        s0.z + normal.z * R * Math.sin(t)));
    }
  }
  const routeAt = (wide: number) => {
    if (opts.direct) {
      // Out of the peripheral, a loop sideways (and up), into the plug.
      const s0 = a.clone().addScaledVector(exitDir, 0.02), s1 = plugEnd.clone().addScaledVector(normal, 0.02);
      const mid = s0.clone().add(s1).multiplyScalar(0.5);
      const along = s1.clone().sub(s0).setY(0);
      const sideways = new THREE.Vector3(-along.z, 0, along.x).normalize();
      if (sideways.dot(exitDir) < 0 && !exitDir.equals(new THREE.Vector3(0, 0, 0))) sideways.negate();
      mid.addScaledVector(sideways, wide).y = top + RADIUS;
      return [a, s0, mid, s1, plugEnd];
    }
    if (opts.box) {
      // Out of the peripheral straight back past the box's corner, a broad turn into the gap behind the box,
      // along it, and a quarter circle into the plug, which points back out of the box. The turns are as
      // broad as the cable's stiffness bends it: laid any tighter, the cable cuts them as it settles and the
      // length saved gathers in a wiggle by the plug. Any slack (`wide`) moves the run past the corner out.
      const R2 = 0.05, y = top + RADIUS;
      const nz = Math.sign(normal.z) || -1;   // which way along z the gap is from the box
      const turnEnd = plugTurn[plugTurn.length - 1];
      const back = turnEnd.z;                 // the run along the gap
      const runX = (side > 0 ? Math.max(a.x, dome.max.x + 0.015) : Math.min(a.x, dome.min.x - 0.015)) + side * wide;
      // The corner: about (runX - side R2, back - nz R2), from heading back past the box to heading along the gap.
      const c2x = runX - side * R2, c2z = back - nz * R2;
      const turn2 = Array.from({ length: 7 }, (_, k) => {
        const t = (k / 6) * Math.PI / 2;
        return new THREE.Vector3(c2x + side * R2 * Math.cos(t), y, c2z + nz * R2 * Math.sin(t));
      });
      const ahead = nz < 0 ? Math.max(a.z - 0.03, c2z) : Math.min(a.z + 0.03, c2z);
      return [a, a.clone().addScaledVector(exitDir, 0.02), new THREE.Vector3(runX, y, ahead), ...turn2, ...[...plugTurn].reverse()];
    }
    const out = domeR + 0.03 + wide;
    return [
      a, a.clone().addScaledVector(exitDir, 0.03 + wide * 0.3),
      new THREE.Vector3(dc.x + side * out, top + RADIUS, dc.z + domeR * 0.6),
      new THREE.Vector3(dc.x + side * out, top + RADIUS, dc.z - domeR * 0.4 - wide * 0.5),
      new THREE.Vector3(plugEnd.x + normal.x * 0.1, top + RADIUS, plugEnd.z + normal.z * 0.1 - wide * 0.3),
      plugEnd.clone().addScaledVector(normal, 0.02), plugEnd,
    ];
  };
  const lengthOf = (r: THREE.Vector3[]) => r.slice(1).reduce((s, v, i) => s + v.distanceTo(r[i]), 0);
  // Round a box the route is already the way it lies (no dome to drape over), and its corners are cut by the
  // cable's stiffness: its length is enough (more only gathers in a wiggle by the plug, where nothing pulls it out).
  const length = opts.length ?? (opts.direct ? lengthOf(routeAt(0)) * 1.12 : opts.box ? lengthOf(routeAt(0)) * 1.01 : Math.max(lengthOf(routeAt(0)) * SLACK, MIN_LENGTH));
  let wide = 0;
  while (wide < 0.8 && lengthOf(routeAt(wide)) < length) wide += 0.005;
  // Laid round a box, the cable starts out as it lies: never longer than the cable, or it starts out taut and
  // pulls its corners in.
  if (opts.box && wide > 0 && lengthOf(routeAt(wide)) > length) wide -= 0.005;
  const route = routeAt(wide), routeLen = lengthOf(route);
  const link = length / (NODES - 1);
  for (let i = 0; i < NODES; i++) {
    // Spread the points along the route (the extra length bunches up and settles as slack).
    let d = (i / (NODES - 1)) * routeLen, k = 0;
    while (k < route.length - 2 && d > route[k].distanceTo(route[k + 1])) { d -= route[k].distanceTo(route[k + 1]); k++; }
    p[i].lerpVectors(route[k], route[k + 1], Math.min(1, d / route[k].distanceTo(route[k + 1])));
    prev[i].copy(p[i]);
  }

  // The far end's pinned points: the plug's two, or (round a box) as many as lie along the held turn out of it.
  const turnLen = lengthOf(plugTurn);
  const TAIL = plugTurn.length ? Math.max(2, Math.floor(turnLen / link) + 1) : 2;
  const LAST = NODES - 1 - TAIL;   // the last free point
  const tailAt = (k: number) => {   // point k links along the held turn from the plug
    let d = k * link;
    for (let j = 0; j < plugTurn.length - 1; j++) {
      const l = plugTurn[j].distanceTo(plugTurn[j + 1]);
      if (d <= l) return plugTurn[j].clone().lerp(plugTurn[j + 1], d / l);
      d -= l;
    }
    return plugTurn[plugTurn.length - 1].clone();
  };
  const tail = Array.from({ length: TAIL }, (_, k) => plugTurn.length ? tailAt(k) : plugEnd.clone().addScaledVector(normal, k * link));
  const pinned = (i: number) => i <= 1 || i > LAST;
  const pin = () => {
    const e = exit();
    p[0].copy(e); p[1].copy(e).addScaledVector(exitDir, link);
    for (let k = 0; k < TAIL; k++) { p[NODES - 1 - k].copy(tail[k]); prev[NODES - 1 - k].copy(tail[k]); }
    for (const i of [0, 1]) prev[i].copy(p[i]);
  };

  const v = new THREE.Vector3(), q = new THREE.Vector3();
  const onSurface = new Uint8Array(NODES);
  // Contacts are inelastic: a point pushed out of something is moved with its previous position, so
  // the push does not turn into speed (the cable would bounce and crawl about on its own).
  const before = new THREE.Vector3();
  const collide = (i: number, endAt: THREE.Vector3 | null) => {
    before.copy(p[i]);
    onSurface[i] = collidePoint(p[i], endAt && i > 3 ? endAt : null);
    if (onSurface[i]) prev[i].add(before.subVectors(p[i], before));
  };
  /** Push `x` out of the table, dome and boxes (and the mouse at `endAt`). Returns 1 if it hit. */
  const collidePoint = (x: THREE.Vector3, endAt: THREE.Vector3 | null) => {
    let hit = 0;
    // Table top (only over the table; past its edge the cable hangs), and the floor.
    if (x.x > tbox.min.x && x.x < tbox.max.x && x.z > tbox.min.z && x.z < tbox.max.z && x.y < top + RADIUS && x.y > top - 0.05) { x.y = top + RADIUS; hit = 1; }
    if (x.y < RADIUS) { x.y = RADIUS; hit = 1; }
    // The dome (or the box).
    if (opts.box) hit |= outOfBox(x, bodyMin, bodyMax);
    q.set((x.x - dc.x) / domeR, (x.y - top) / domeH, (x.z - dc.z) / domeR);
    const l = q.length();
    if (!opts.box && l < 1 && x.y > top - 0.01) {
      q.multiplyScalar(1 / Math.max(l, 1e-6));
      x.set(dc.x + q.x * domeR, top + q.y * domeH, dc.z + q.z * domeR);
      hit = 1;
    }
    // Boxes (the keyboard, the mouse): out through the nearest face.
    for (const s of solid) hit |= outOfBox(x, s.min, s.max);
    if (endAt) hit |= outOfBox(x, v.copy(endAt).add(endMin), q.copy(endAt).add(endMax));
    return hit;
  };

  // ---- The mouse pulling on the cable ---------------------------------------------------------
  // A rope solved end to end (FABRIK): drag the free points after the mouse end (each kept within
  // a link of the one before; slack points do not move), then pull them back from the fixed plug
  // end (each within a link of the one after), which takes the mouse end back too if the cable is
  // taut. Points are kept out of obstacles on the way, so a cable wrapped round the dome runs out
  // sooner than a straight one.
  const trial = Array.from({ length: NODES }, () => new THREE.Vector3());
  const t = new THREE.Vector3();
  /** Bring `a` within a link of `b` (moving `a` only). */
  const clampLink = (a: THREE.Vector3, b: THREE.Vector3) => {
    t.subVectors(a, b);
    const d = t.length();
    if (d > link) a.copy(b).addScaledVector(t, link / d);
  };
  // The first few points are not kept out of obstacles here: with the mouse right against the
  // keyboard they would be pushed out of it and tug the mouse back although the cable is slack.
  const FREE_END = 6;
  const follow = (a: THREE.Vector3, b: THREE.Vector3, i: number) => {
    t.subVectors(a, b);
    const d = t.length();
    if (d > link) a.copy(b).addScaledVector(t, link / d);
    if (i >= FREE_END) collidePoint(a, null);
  };
  const tether = (to: THREE.Vector3) => {
    for (let i = 0; i < NODES; i++) trial[i].copy(p[i]);
    const end = to.clone().add(exitOffset).addScaledVector(exitDir, link);   // where point 1 wants to be
    for (let pass = 0; pass < TETHER_PASSES; pass++) {
      trial[1].copy(end);
      for (let i = 2; i <= LAST; i++) follow(trial[i], trial[i - 1], i);
      for (let i = LAST; i >= 1; i--) {
        t.subVectors(trial[i], trial[i + 1]);
        const d = t.length();
        if (d > link) trial[i].copy(trial[i + 1]).addScaledVector(t, link / d);
        if (i >= FREE_END) collidePoint(trial[i], null);
      }
    }
    const pos = trial[1].clone().addScaledVector(exitDir, -link).sub(exitOffset);
    pos.y = to.y;
    return {
      pos,
      commit() {
        for (let i = 2; i <= LAST; i++) {
          // Keep each point's velocity: it moves with the drag rather than gaining a kick from it.
          prev[i].add(t.subVectors(trial[i], p[i]));
          p[i].copy(trial[i]);
        }
        asleep = false; still = 0; idle = 0;
      },
    };
  };

  let asleep = false, still = 0, version = 0;
  let idle = 0;   // s since the mouse last moved
  let calm = 0;   // extra damping as the cable comes to rest (0..1)
  /** clampLink for point i, without the correction becoming speed (these passes are not physics). */
  const clampLinkStill = (i: number, j: number) => {
    before.copy(p[i]);
    clampLink(p[i], p[j]);
    prev[i].add(before.subVectors(p[i], before));
  };
  let lastExit = exit();

  // ---- Other cables ---------------------------------------------------------------------------
  // Each free point is pushed off the other cables' segments (to two radii from their centre
  // line), so cables lie against and over each other rather than through. Once per substep.
  let others: Cable[] = [];
  const seg = new THREE.Vector3(), rel = new THREE.Vector3(), near = new THREE.Vector3();
  const lo = new THREE.Vector3(), hi = new THREE.Vector3();
  const keepClear = () => {
    const gap = RADIUS * 2;
    for (const o of others) {
      const q = o.points;
      lo.set(Infinity, Infinity, Infinity); hi.set(-Infinity, -Infinity, -Infinity);
      for (const x of q) { lo.min(x); hi.max(x); }
      lo.subScalar(gap); hi.addScalar(gap);
      for (let i = 2; i <= LAST; i++) {
        const x = p[i];
        if (x.x < lo.x || x.x > hi.x || x.y < lo.y || x.y > hi.y || x.z < lo.z || x.z > hi.z) continue;
        for (let k = 0; k < q.length - 1; k++) {
          seg.subVectors(q[k + 1], q[k]);
          const t = THREE.MathUtils.clamp(rel.subVectors(x, q[k]).dot(seg) / Math.max(seg.lengthSq(), 1e-12), 0, 1);
          near.copy(q[k]).addScaledVector(seg, t);
          rel.subVectors(x, near);
          const d = rel.length();
          if (d >= gap) continue;
          // Out sideways or up, whichever the point is already more towards (never down into the table).
          if (d < 1e-6) rel.set(0, 1, 0); else rel.multiplyScalar(1 / d);
          if (rel.y < 0) { rel.y = 0; if (rel.lengthSq() < 1e-8) rel.set(0, 1, 0); rel.normalize(); }
          before.copy(x);
          x.addScaledVector(rel, gap - d);
          prev[i].add(before.subVectors(x, before));
          onSurface[i] = 1;
        }
      }
    }
  };

  const step = () => {
    const h2 = SUBSTEP * SUBSTEP;
    const endAt = end.getWorldPosition(new THREE.Vector3());
    let moved = 0;
    for (let i = 0; i < NODES; i++) {
      if (pinned(i)) continue;
      v.subVectors(p[i], prev[i]).multiplyScalar(DAMPING * (1 - calm));
      prev[i].copy(p[i]);
      if (onSurface[i]) {
        // Resting on something: static friction holds it (on the dome's slope too) unless it is
        // being pulled along; moving, it slides with kinetic friction.
        if (v.lengthSq() < STATIC_SPEED * STATIC_SPEED) continue;
        v.multiplyScalar(1 - FRICTION);
      }
      p[i].add(v);
      p[i].y += GRAVITY * h2;
    }
    pin();
    for (let it = 0; it < ITERATIONS; it++) {
      for (let i = 0; i < NODES - 1; i++) relax(i, i + 1, link, false);
      for (let i = 0; i < NODES - 2; i++) relax(i, i + 2, link * BEND2, true);
      for (let i = 0; i < NODES - 3; i++) relax(i, i + 3, link * BEND3, true);
      for (let i = 0; i < NODES - 4; i++) relax(i, i + 4, link * BEND4, true);
      // No curling back on itself: over 8 and 16 links the cable can turn, but not round.
      for (let i = 0; i < NODES - 8; i++) relax(i, i + 8, link * UNCURL8, true);
      for (let i = 0; i < NODES - 16; i++) relax(i, i + 16, link * UNCURL16, true);
      for (let i = 0; i < NODES; i++) if (!pinned(i)) collide(i, endAt);
    }
    // The soft constraints above give a little under load; a cable does not stretch at all. Finish
    // with strict passes from each end (the mouse never goes further than the cable allows; see
    // tether()), so no link ends up longer than it is.
    if (others.length) keepClear();
    for (let pass = 0; pass < 2; pass++) {
      for (let i = LAST; i >= 2; i--) clampLinkStill(i, i + 1);
      for (let i = 2; i <= LAST; i++) clampLinkStill(i, i - 1);
    }
    for (let i = 0; i < NODES; i++) moved = Math.max(moved, p[i].distanceToSquared(prev[i]));
    return moved;
  };

  /** Pull points i and j to `rest` apart (or only apart, if `minOnly`); pinned points do not move. */
  const relax = (i: number, j: number, rest: number, minOnly: boolean) => {
    v.subVectors(p[j], p[i]);
    const d = v.length();
    if (d < 1e-9 || (minOnly && d >= rest)) return;
    const wi = pinned(i) ? 0 : 1, wj = pinned(j) ? 0 : 1;
    if (!wi && !wj) return;
    v.multiplyScalar(((d - rest) / d) / (wi + wj) * (minOnly ? BEND_STRENGTH : 1));
    // Lying on the table, stiffness pushes the cable sideways, never up: otherwise slack stands
    // up in arches and loops instead of spreading out flat.
    if (minOnly && p[i].y < top + FLAT && p[j].y < top + FLAT) v.y = 0;
    if (wi) p[i].addScaledVector(v, wi);
    if (wj) p[j].addScaledVector(v, -wj);
  };

  // ---- The tube -----------------------------------------------------------------------------------
  const rings = (NODES - 1) * SAMPLES + 1;
  const pos = new Float32Array(rings * SIDES * 3), nor = new Float32Array(rings * SIDES * 3);
  const index: number[] = [];
  for (let r = 0; r < rings - 1; r++) for (let s = 0; s < SIDES; s++) {
    const a0 = r * SIDES + s, a1 = r * SIDES + (s + 1) % SIDES, b0 = a0 + SIDES, b1 = a1 + SIDES;
    if (opts.outwardFaces) index.push(a0, a1, b0, a1, b1, b0); else index.push(a0, b0, a1, a1, b0, b1);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setIndex(index);
  const posAttr = new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage);
  const norAttr = new THREE.BufferAttribute(nor, 3).setUsage(THREE.DynamicDrawUsage);
  geometry.setAttribute('position', posAttr);
  geometry.setAttribute('normal', norAttr);
  const tube = new THREE.Mesh(geometry, opts.material ?? new THREE.MeshStandardMaterial({ color: 0xf2f2f0, roughness: 0.4 }));
  tube.castShadow = tube.receiveShadow = true;
  tube.frustumCulled = false;   // its bounds change every frame
  scene.add(tube);

  const centre = Array.from({ length: rings }, () => new THREE.Vector3());
  const tan = new THREE.Vector3(), n = new THREE.Vector3(), bn = new THREE.Vector3(), dir = new THREE.Vector3();
  const rebuild = () => {
    // Catmull-Rom through the points.
    for (let i = 0; i < NODES - 1; i++) {
      const p0 = p[Math.max(0, i - 1)], p1 = p[i], p2 = p[i + 1], p3 = p[Math.min(NODES - 1, i + 2)];
      for (let s = 0; s < SAMPLES; s++) {
        const t = s / SAMPLES, t2 = t * t, t3 = t2 * t;
        centre[i * SAMPLES + s].set(0, 0, 0)
          .addScaledVector(p0, -0.5 * t3 + t2 - 0.5 * t)
          .addScaledVector(p1, 1.5 * t3 - 2.5 * t2 + 1)
          .addScaledVector(p2, -1.5 * t3 + 2 * t2 + 0.5 * t)
          .addScaledVector(p3, 0.5 * t3 - 0.5 * t2);
      }
    }
    centre[rings - 1].copy(p[NODES - 1]);
    // Rings around it, with frames carried along the curve (parallel transport: no twisting).
    n.set(0, 1, 0);
    for (let r = 0; r < rings; r++) {
      tan.subVectors(centre[Math.min(rings - 1, r + 1)], centre[Math.max(0, r - 1)]).normalize();
      n.addScaledVector(tan, -n.dot(tan));
      if (n.lengthSq() < 1e-8) n.set(1, 0, 0).addScaledVector(tan, -tan.x);
      n.normalize();
      bn.crossVectors(tan, n);
      for (let s = 0; s < SIDES; s++) {
        const ang = (s / SIDES) * Math.PI * 2;
        dir.copy(n).multiplyScalar(Math.cos(ang)).addScaledVector(bn, Math.sin(ang));
        const o = (r * SIDES + s) * 3;
        nor[o] = dir.x; nor[o + 1] = dir.y; nor[o + 2] = dir.z;
        pos[o] = centre[r].x + dir.x * RADIUS; pos[o + 1] = centre[r].y + dir.y * RADIUS; pos[o + 2] = centre[r].z + dir.z * RADIUS;
      }
    }
    posAttr.needsUpdate = norAttr.needsUpdate = true;
    version++;
  };

  pin();
  // Let it fall into place, calming it at the end as when the mouse stops, so it is first seen at
  // rest and stays so until the mouse moves.
  const settle = () => {
    for (let i = 0; i < 480; i++) { calm = Math.max(0, (i - 360) / 120); step(); }
    calm = 0;
    asleep = true;
    rebuild();
  };
  settle();

  let acc = 0;
  return {
    tether,
    points: p,
    avoid(list) { others = list.filter((c) => c.points !== p); if (others.length) settle(); },
    get version() { return version; },
    update(dt) {
      const e = exit();
      // Woken only by the mouse sliding, not by it dipping as it is clicked.
      if (Math.hypot(e.x - lastExit.x, e.z - lastExit.z) > 1e-6) { asleep = false; still = 0; idle = 0; lastExit.copy(e); }
      if (asleep) return;
      // A cable left alone stops: once the mouse has been still a moment, damp it out completely,
      // so it never keeps moving on its own.
      idle += dt;
      calm = THREE.MathUtils.clamp((idle - SETTLE_AFTER) / SETTLE_TIME, 0, 1);
      acc = Math.min(acc + dt, SUBSTEP * MAX_SUBSTEPS);
      let moved = 0;
      while (acc >= SUBSTEP) { acc -= SUBSTEP; moved = Math.max(moved, step()); }
      // Asleep after half a second with no point moving more than ~0.05 mm per substep.
      if (moved < 2.5e-9) { if (++still > 60) asleep = true; } else still = 0;
      if (calm >= 1) asleep = true;
      rebuild();
    },
    shift(offset) {
      for (const x of [...p, ...prev, ...tail, dc, portPos, plugEnd, lastExit, bodyMin, bodyMax]) x.sub(offset);
      dome.translate(offset.clone().negate());
      for (const s of solid) { s.min.sub(offset); s.max.sub(offset); }
      tbox.translate(offset.clone().negate());
      plug.position.sub(offset);
      rebuild();
    },
    dispose() {
      scene.remove(tube, plug);
      geometry.dispose(); (tube.material as THREE.Material).dispose();
      plug.geometry.dispose(); (plug.material as THREE.Material).dispose();
    },
  };
}

/** Push `x` out of the box through its nearest face. Returns 1 if it was inside. */
function outOfBox(x: THREE.Vector3, min: THREE.Vector3, max: THREE.Vector3): number {
  if (x.x <= min.x || x.x >= max.x || x.y <= min.y || x.y >= max.y || x.z <= min.z || x.z >= max.z) return 0;
  const d = [x.x - min.x, max.x - x.x, x.y - min.y, max.y - x.y, x.z - min.z, max.z - x.z];
  let k = 0;
  for (let i = 1; i < 6; i++) if (d[i] < d[k]) k = i;
  if (k === 0) x.x = min.x; else if (k === 1) x.x = max.x;
  else if (k === 2) x.y = min.y; else if (k === 3) x.y = max.y;
  else if (k === 4) x.z = min.z; else x.z = max.z;
  return 1;
}
