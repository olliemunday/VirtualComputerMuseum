// Cracked glass for the iPhone: a transparent film over the display onto which cracks are drawn each time the
// phone lands hard on its face. Like real glass:
//  - a crushed spot at the point of impact, with radial cracks running out from it, fairly straight, branching now
//    and then, often all the way to the edge of the glass;
//  - rings of short cracks joining neighbouring radials (the spider web);
//  - a crack that reaches an existing one stops there (the energy goes into the old crack), so a second hit joins
//    up with the first;
//  - a later hit also makes old cracks that ended in the open run on further.
// `clear()` mends it.
import * as THREE from 'three';
import { isPart } from './phone-damage';

const TEX_W = 1024;

export type PhoneCracks = {
  /** Crack the glass at `at` (a point in the model's rest-world frame, metres); `severity` 0..1.
   *  Returns where on the glass that is (0..1, v up). */
  add(at: THREE.Vector3, severity: number): { u: number; v: number; onScreen: boolean };
  clear(): void;
  dispose(): void;
};

type Seg = { x1: number; y1: number; x2: number; y2: number };
/** The end of a crack that stopped in the open (not at an edge or another crack): a later hit can make it run on. */
type Tip = { x: number; y: number; a: number; w: number };

/** `glass`: the glTF node of the front glass's black border; `corner`: the glass's corner radius (m). */
export function initPhoneCracks(model: THREE.Object3D, screen: THREE.Mesh, restWorldInverse: THREE.Matrix4, look: { glass: string; corner: number } = { glass: 'Object_5', corner: 0.0075 }): PhoneCracks {
  // The film's frame is the model's rest-world frame (the phone stands upright facing +z), so it is placed from
  // world bounding boxes at rest. It covers the whole front glass: the display and the glass's black border
  // round it (Object_5), up to the chrome bezel (which does not crack), with the glass's rounded corners.
  const display = new THREE.Box3().setFromObject(screen);
  const box = display.clone();
  // (Only Object_5's flat front face: the part runs on under the chrome.)
  model.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh || !isPart(m, look.glass)) return;
    const pos = m.geometry.getAttribute('position'), p = new THREE.Vector3();
    let front = -Infinity;
    for (let i = 0; i < pos.count; i++) front = Math.max(front, p.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld).z);
    for (let i = 0; i < pos.count; i++) {
      p.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
      if (p.z > front - 0.0002) box.expandByPoint(p);
    }
  });
  const size = box.getSize(new THREE.Vector3()), centre = box.getCenter(new THREE.Vector3());
  const w = size.x, h = size.y;
  const cornerRadius = look.corner;   // m: the front glass's corners

  const canvas = document.createElement('canvas');
  canvas.width = TEX_W; canvas.height = Math.round(TEX_W * h / w);
  const W = canvas.width, H = canvas.height;
  const ctx = canvas.getContext('2d')!;
  // Nothing is drawn outside the glass.
  {
    const r = cornerRadius / w * W;
    ctx.beginPath(); ctx.roundRect(0, 0, W, H, r); ctx.clip();
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  const material = new THREE.MeshBasicMaterial({ map: texture, transparent: true, depthWrite: false, toneMapped: false,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), material);
  // In front of the glass (the front-most thing on the phone), so nothing hides it.
  mesh.position.set(centre.x, centre.y, new THREE.Box3().setFromObject(model).max.z + 0.0004);
  mesh.renderOrder = 10;
  mesh.visible = false;
  mesh.raycast = () => {};   // the glass still takes the pointer, not this film
  const frame = new THREE.Group();
  frame.matrixAutoUpdate = false;
  frame.matrix.copy(restWorldInverse);
  frame.add(mesh);
  model.add(frame);

  const segs: Seg[] = [];
  let tips: Tip[] = [];
  const rnd = (a: number, b: number) => a + Math.random() * (b - a);

  /** Where segment (x1,y1)-(x2,y2) first meets an existing crack: the fraction along it, or null. */
  function meet(x1: number, y1: number, x2: number, y2: number): number | null {
    // (A crack's own previous segment, or the cracks it starts from, meet it only at its start: t = 0, not counted.)
    let best: number | null = null;
    const dx = x2 - x1, dy = y2 - y1;
    for (let i = 0; i < segs.length; i++) {
      const s = segs[i];
      const ex = s.x2 - s.x1, ey = s.y2 - s.y1;
      const den = dx * ey - dy * ex;
      if (Math.abs(den) < 1e-9) continue;
      const t = ((s.x1 - x1) * ey - (s.y1 - y1) * ex) / den;
      const u = ((s.x1 - x1) * dy - (s.y1 - y1) * dx) / den;
      if (t > 1e-3 && t <= 1 && u >= 0 && u <= 1 && (best === null || t < best)) best = t;
    }
    return best;
  }

  /** Draw one segment: a soft shadow under a bright core (glass seen edge-on catches the light), with the
   *  core's brightness varying along the crack. */
  function draw(x1: number, y1: number, x2: number, y2: number, width: number) {
    ctx.lineCap = 'round';
    ctx.strokeStyle = 'rgba(0,0,0,0.35)';
    ctx.lineWidth = width + 2.2;
    ctx.beginPath(); ctx.moveTo(x1 + 0.8, y1 + 0.8); ctx.lineTo(x2 + 0.8, y2 + 0.8); ctx.stroke();
    ctx.strokeStyle = `rgba(232,242,255,${rnd(0.5, 0.95).toFixed(2)})`;
    ctx.lineWidth = width;
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  }

  /**
   * Run a crack from (x, y) along `a` for up to `len` px. It wanders a little (glass breaks in nearly straight
   * runs), branches now and then, and stops at the edge or where it meets another crack. Returns its points.
   */
  function run(x: number, y: number, a: number, len: number, width: number, branchiness: number, depth = 0): [number, number][] {
    const pts: [number, number][] = [[x, y]];
    let done = 0;
    while (done < len) {
      const step = rnd(10, 28);
      a += rnd(-0.14, 0.14);
      let nx = x + Math.cos(a) * step, ny = y + Math.sin(a) * step;
      // Meets another crack (ignoring the one it is running along): it ends there.
      const t = meet(x, y, nx, ny);
      let stop = false;
      if (t !== null) { nx = x + (nx - x) * t; ny = y + (ny - y) * t; stop = true; }
      // Reaches the edge of the glass: it ends there.
      if (nx < 0 || nx > W || ny < 0 || ny > H) {
        const k = Math.min(nx < 0 ? x / (x - nx) : nx > W ? (W - x) / (nx - x) : 1, ny < 0 ? y / (y - ny) : ny > H ? (H - y) / (ny - y) : 1);
        nx = x + (nx - x) * k; ny = y + (ny - y) * k; stop = true;
      }
      // It thins out towards its end.
      const wNow = width * (0.55 + 0.45 * (1 - done / len));
      draw(x, y, nx, ny, wNow);
      segs.push({ x1: x, y1: y, x2: nx, y2: ny });
      done += step; x = nx; y = ny; pts.push([x, y]);
      if (stop) return pts;
      if (depth < 2 && Math.random() < branchiness) {
        const side = Math.random() < 0.5 ? -1 : 1;
        run(x, y, a + side * rnd(0.35, 0.8), (len - done) * rnd(0.3, 0.7), width * 0.7, branchiness * 0.6, depth + 1);
      }
    }
    tips.push({ x, y, a, w: width * 0.6 });
    return pts;
  }

  /** The point `dist` px along a crack's path from its start (or its end, if shorter). */
  function along(pts: [number, number][], dist: number): [number, number] {
    for (let i = 1; i < pts.length; i++) {
      const [ax, ay] = pts[i - 1], [bx, by] = pts[i];
      const l = Math.hypot(bx - ax, by - ay);
      if (dist <= l) return [ax + (bx - ax) * dist / l, ay + (by - ay) * dist / l];
      dist -= l;
    }
    return pts[pts.length - 1];
  }
  const pathLength = (pts: [number, number][]) => pts.reduce((l, p, i) => i ? l + Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) : 0, 0);

  return {
    add(at, severity) {
      const u = Math.min(Math.max((at.x - (centre.x - w / 2)) / w, 0.04), 0.96);
      const v = Math.min(Math.max((at.y - (centre.y - h / 2)) / h, 0.03), 0.97);
      // ...and on the display (for the LCD behind the break).
      const du = (centre.x - w / 2 + u * w - display.min.x) / (display.max.x - display.min.x);
      const dv = (centre.y - h / 2 + v * h - display.min.y) / (display.max.y - display.min.y);
      const x = u * W, y = (1 - v) * H;
      const s = Math.min(Math.max(severity, 0.1), 1);

      // Old cracks that ended in the open run on (the hit's shock travels through the glass to them).
      const old = tips; tips = [];
      for (const t of old) {
        if (Math.random() < 0.25 + 0.6 * s) run(t.x, t.y, t.a, W * rnd(0.1, 0.5) * (0.4 + s), t.w, 0.05);
        else tips.push(t);
      }

      // Radial cracks: harder hits make more of them and send them further (most then reach an edge or another crack).
      const rays = 5 + Math.round(s * 9);
      const reach = W * (0.25 + 1.1 * s);
      const spokes: [number, number][][] = [];
      const turn = Math.random() * Math.PI * 2;
      for (let i = 0; i < rays; i++) {
        const a = turn + (i / rays) * Math.PI * 2 + rnd(-0.6, 0.6) / rays * Math.PI;
        spokes.push(run(x, y, a, reach * rnd(0.35, 1), 2.4 + s * 1.2, 0.07 + 0.08 * s));
      }

      // The spider web: rings of short, slightly bowed cracks joining neighbouring radials.
      const rings = 1 + Math.round(s * 3);
      for (let k = 0; k < rings; k++) {
        const r = W * (0.03 + 0.07 * k) * (0.7 + s) * rnd(0.85, 1.15);
        for (let i = 0; i < spokes.length; i++) {
          if (Math.random() > 0.85 - k * 0.15) continue;
          const A = spokes[i], B = spokes[(i + 1) % spokes.length];
          if (pathLength(A) < r || pathLength(B) < r) continue;
          const [ax, ay] = along(A, r * rnd(0.85, 1.15)), [bx, by] = along(B, r * rnd(0.85, 1.15));
          // Bowed outwards a little, through a midpoint pushed away from the impact.
          const mx = (ax + bx) / 2, my = (ay + by) / 2;
          const ox = mx - x, oy = my - y, ol = Math.hypot(ox, oy) || 1;
          const bow = Math.hypot(bx - ax, by - ay) * rnd(0.05, 0.18);
          const cx = mx + ox / ol * bow, cy = my + oy / ol * bow;
          const wd = 1.6 + s * 0.6;
          for (const [x1, y1, x2, y2] of [[ax, ay, cx, cy], [cx, cy, bx, by]]) {
            // A ring piece stops at any crack it meets (other than at its own ends).
            const t = meet(x1, y1, x2, y2);
            const ex = t !== null && t < 0.98 ? x1 + (x2 - x1) * t : x2, ey = t !== null && t < 0.98 ? y1 + (y2 - y1) * t : y2;
            draw(x1, y1, ex, ey, wd);
            segs.push({ x1, y1, x2: ex, y2: ey });
            if (ex !== x2) break;
          }
        }
      }

      // The point of impact: crushed glass, a tangle of tiny cracks over a frosted spot.
      const rc = 10 + s * 22;
      const g = ctx.createRadialGradient(x, y, 0, x, y, rc * 1.3);
      g.addColorStop(0, 'rgba(235,242,255,0.75)'); g.addColorStop(0.5, 'rgba(235,242,255,0.3)'); g.addColorStop(1, 'rgba(235,242,255,0)');
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, rc * 1.3, 0, Math.PI * 2); ctx.fill();
      for (let i = 0; i < 26 + s * 40; i++) {
        const a = Math.random() * Math.PI * 2, r0 = Math.random() * rc, l = rnd(3, 10);
        const x1 = x + Math.cos(a) * r0, y1 = y + Math.sin(a) * r0, b = a + rnd(-1.5, 1.5);
        draw(x1, y1, x1 + Math.cos(b) * l, y1 + Math.sin(b) * l, 1.2);
      }

      texture.needsUpdate = true;
      mesh.visible = true;
      return { u: du, v: dv, onScreen: du >= 0 && du <= 1 && dv >= 0 && dv <= 1 };
    },
    clear() {
      ctx.clearRect(0, 0, W, H);   // (inside the clip: the whole film)
      segs.length = 0; tips = [];
      texture.needsUpdate = true; mesh.visible = false;
    },
    dispose() { frame.removeFromParent(); mesh.geometry.dispose(); material.dispose(); texture.dispose(); },
  };
}
