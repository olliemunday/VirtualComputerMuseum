// "Press to turn on": a label beside the iMac with a straight line from the power button to it,
// following the button as the iMac is orbited.
//
// The label always sits clear of the model: to the left of its on-screen outline (measured each
// frame from a sample of the model's vertices, so it follows the arm and display too), or below or
// above it when the screen is too narrow for that. The line always starts at the button: solid with a
// pulsing ring when the button is in view, dashed when it is round the back.
import * as THREE from 'three';

const CSS = `
.ph-root { position: fixed; inset: 0; pointer-events: none; z-index: 5; transition: opacity .3s; }
.ph-root svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
.ph-line { fill: none; stroke: rgba(22,22,24,.82); stroke-width: 2; stroke-linecap: round; }
.ph-line.hidden { stroke-dasharray: 2 6; }
.ph-dot { fill: rgba(22,22,24,.82); }
.ph-label { position: absolute; left: 0; top: 0; padding: 7px 12px; border-radius: 999px; white-space: nowrap;
  font: 600 13px -apple-system, system-ui, sans-serif; color: #fff; background: rgba(22,22,24,.82);
  box-shadow: 0 2px 10px rgba(0,0,0,.18); user-select: none; -webkit-user-select: none; will-change: transform; }
.ph-label small { display: block; font-weight: 400; font-size: 11px; opacity: .75; margin-top: 1px; }
.ph-ring { position: absolute; left: 0; top: 0; width: 22px; height: 22px; margin: -13px 0 0 -13px; border-radius: 50%;
  border: 2px solid rgba(22,22,24,.82); will-change: transform; }
.ph-ring::after { content: ''; position: absolute; inset: -2px; border-radius: 50%; border: 2px solid rgba(22,22,24,.6);
  animation: ph-pulse 1.6s ease-out infinite; }
@keyframes ph-pulse { from { transform: scale(1); opacity: .9; } to { transform: scale(2.4); opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .ph-ring::after { animation: none; } }
`;

const GAP = 28;          // px between the model's outline and the label
const EDGE = 12;         // px kept clear of the window edges
const RING_GAP = 15;     // px the line stops short of the button when the ring is shown
const OUTLINE_POINTS = 3000;

export type PowerHint = { dispose(): void };

export function initPowerHint(model: THREE.Object3D, parts: THREE.Object3D[], camera: THREE.Camera,
  canvas: HTMLCanvasElement, facing?: [number, number, number],
  labels: { on: string; hidden: string } = { on: 'Press to turn on', hidden: 'The power button is on the back' }): PowerHint {
  const style = document.createElement('style');
  style.textContent = CSS;
  const root = document.createElement('div');
  root.className = 'ph-root';
  root.style.opacity = '0';   // until the first frame has placed the label (it would flash at the top left)
  root.innerHTML = `<svg><path class="ph-line"/><circle class="ph-dot" r="3"/></svg>
    <div class="ph-ring"></div><div class="ph-label"></div>`;
  document.head.appendChild(style);
  document.body.appendChild(root);
  const line = root.querySelector('.ph-line') as SVGPathElement;
  const dot = root.querySelector('.ph-dot') as SVGCircleElement;
  const ring = root.querySelector('.ph-ring') as HTMLDivElement;
  const label = root.querySelector('.ph-label') as HTMLDivElement;

  model.updateWorldMatrix(true, true);
  const button = new THREE.Box3().setFromObject(parts[0]).getCenter(new THREE.Vector3());
  // Remembered in the model's own space, so the hint follows the model if it is moved (a phone that is thrown about).
  const buttonLocal = button.clone().applyMatrix4(model.matrixWorld.clone().invert());
  // The base is round about the model's own vertical axis (its origin), wherever it stands.
  const axis = model.getWorldPosition(new THREE.Vector3());
  // (or the way the button faces, when the machine says: a rocker on the back of a Macintosh 128K).
  const normal0 = facing ? new THREE.Vector3(...facing).normalize() : new THREE.Vector3(button.x - axis.x, 0, button.z - axis.z).normalize();

  const normal = normal0.clone();
  const q = new THREE.Quaternion(), q0Inv = model.getWorldQuaternion(new THREE.Quaternion()).invert();

  // An even sample of the model's vertices (local coordinates per mesh), for its on-screen outline.
  const samples: { mesh: THREE.Mesh; points: Float32Array }[] = [];
  {
    const meshes: THREE.Mesh[] = [];
    let total = 0;
    model.traverse((o) => {
      const m = o as THREE.Mesh;
      if (m.isMesh && m.geometry.attributes.position) { meshes.push(m); total += m.geometry.attributes.position.count; }
    });
    const step = Math.max(1, Math.floor(total / OUTLINE_POINTS));
    for (const mesh of meshes) {
      const pos = mesh.geometry.attributes.position;
      const n = Math.ceil(pos.count / step), points = new Float32Array(n * 3);
      for (let i = 0, j = 0; i < pos.count; i += step, j += 3) points.set([pos.getX(i), pos.getY(i), pos.getZ(i)], j);
      samples.push({ mesh, points });
    }
  }

  const v = new THREE.Vector3();
  const r = { left: 0, top: 0, width: 0, height: 0 };
  const toScreen = (p: THREE.Vector3) => {
    v.copy(p).project(camera);
    return { x: r.left + (v.x + 1) / 2 * r.width, y: r.top + (1 - v.y) / 2 * r.height };
  };
  function outline() {
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const { mesh, points } of samples) {
      for (let i = 0; i < points.length; i += 3) {
        v.set(points[i], points[i + 1], points[i + 2]).applyMatrix4(mesh.matrixWorld).project(camera);
        if (v.z > 1) continue;
        minX = Math.min(minX, v.x); maxX = Math.max(maxX, v.x); minY = Math.min(minY, v.y); maxY = Math.max(maxY, v.y);
      }
    }
    return { left: r.left + (minX + 1) / 2 * r.width, right: r.left + (maxX + 1) / 2 * r.width,
      top: r.top + (1 - maxY) / 2 * r.height, bottom: r.top + (1 - minY) / 2 * r.height };
  }

  // Is anything in front of the button? Ray cast only when the camera has moved, at most ~7 times a second.
  const raycaster = new THREE.Raycaster();
  let blocked = false, lastCast = 0;
  const lastPose = new THREE.Matrix4(), lastModel = new THREE.Matrix4();
  function checkBlocked(now: number) {
    if (now - lastCast < 150 || (lastPose.equals(camera.matrixWorld) && lastModel.equals(model.matrixWorld))) return;
    lastCast = now;
    lastPose.copy(camera.matrixWorld);
    lastModel.copy(model.matrixWorld);
    const dir = button.clone().sub(camera.position);
    const dist = dir.length();
    raycaster.set(camera.position, dir.normalize());
    raycaster.far = dist;
    const hit = raycaster.intersectObject(model, true)[0];
    blocked = !!hit && !parts.includes(hit.object) && hit.distance < dist - 0.004;
  }

  let shown = '';
  let disposed = false;
  let raf = 0;
  function frame(now: number) {
    raf = requestAnimationFrame(frame);
    const c = canvas.getBoundingClientRect();
    if (!c.width || !c.height) return;
    Object.assign(r, { left: c.left, top: c.top, width: c.width, height: c.height });
    button.copy(buttonLocal).applyMatrix4(model.matrixWorld);
    model.getWorldQuaternion(q);
    normal.copy(normal0).applyQuaternion(q.multiply(q0Inv));
    checkBlocked(now);

    // Facing: the button looks along the base's radius; it is round the back when that points away.
    const toCam = camera.position.clone().sub(button).normalize();
    const visible = normal.dot(toCam) > 0.12 && !blocked;
    const text = visible ? labels.on : `${labels.on}<small>${labels.hidden}</small>`;
    if (shown !== text) { shown = text; label.innerHTML = text; }

    const b = toScreen(button);
    const box = outline();
    const w = label.offsetWidth, h = label.offsetHeight;
    let lx: number, ly: number;
    if (box.left - GAP - w >= c.left + EDGE) {
      // Left of the iMac, level with the button where the window allows.
      lx = box.left - GAP - w;
      ly = Math.min(Math.max(b.y - h / 2, c.top + EDGE), c.bottom - h - EDGE);
    } else {
      // No room on the left (narrow window): below the iMac (nearer the button, in the base), else above.
      lx = Math.min(Math.max(b.x - w / 2, c.left + EDGE), c.right - w - EDGE);
      ly = box.bottom + GAP + h <= c.bottom - EDGE ? box.bottom + GAP : Math.max(box.top - GAP - h, c.top + EDGE);
    }
    label.style.transform = `translate(${lx}px, ${ly}px)`;

    // Straight line from the button to the nearest point of the label.
    const tx = Math.min(Math.max(b.x, lx), lx + w), ty = Math.min(Math.max(b.y, ly), ly + h);
    const dx = tx - b.x, dy = ty - b.y, len = Math.hypot(dx, dy) || 1;
    const startGap = visible ? RING_GAP : 0;
    const sx = b.x + dx / len * startGap, sy = b.y + dy / len * startGap;
    line.setAttribute('d', len > startGap + 4 ? `M${sx},${sy} L${tx},${ty}` : '');
    line.classList.toggle('hidden', !visible);
    ring.style.display = visible ? '' : 'none';
    ring.style.transform = `translate(${b.x}px, ${b.y}px)`;
    dot.style.display = visible ? 'none' : '';
    dot.setAttribute('cx', String(b.x));
    dot.setAttribute('cy', String(b.y));
    if (root.style.opacity === '0' && !disposed) root.style.opacity = '';
  }
  raf = requestAnimationFrame(frame);

  return {
    dispose() {
      disposed = true;
      cancelAnimationFrame(raf);
      root.style.opacity = '0';
      setTimeout(() => { root.remove(); style.remove(); }, 300);
    },
  };
}
