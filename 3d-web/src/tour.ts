// A guided tour of a machine (the ENIAC's): preset views, each with a short text about what is in view. A panel
// (real HTML, the exhibit card's look) lists the stops; picking one flies the camera there (main.ts flyTo). The
// visitor can still orbit freely at any stop. Esc or the close button leaves the tour; the camera stays where it is.
//
// Views are worked out from the model's own nodes when the tour is built (after the model is turned and placed), so
// they follow the machine: the look-at point is on the cells' front faces, the camera set off from there along the
// cells' front, along their run and up.
import * as THREE from 'three';
import type { View } from './camera';

/** A view of one or more cells, from their own nodes (each node's origin is at floor level, mid front face). */
export type NodeView = {
  /** Cells looked at (node names as in the model): the look-at point is the middle of their front faces. */
  nodes: string[];
  /** Height of the look-at point above the floor, metres (default 1.4). */
  height?: number;
  /** Move the look-at point along the run (the first node's +x), metres. */
  shift?: number;
  /** Move the look-at point this far back into the cells (their depth: to look at the backs), metres. */
  depth?: number;
  /** The camera: this far out from the front face (negative: behind the cells), metres... */
  out: number;
  /** ...this far along the run (the first node's +x)... */
  along?: number;
  /** ...and this far above the look-at point. */
  up?: number;
};

export type TourStop = {
  /** For ?tour=<id>. */
  id: string;
  title: string;
  /** Short paragraphs. */
  body: string[];
  /** 'home': the machine's home view. */
  view: 'home' | NodeView;
};

export type TourSpec = { title: string; stops: TourStop[] };

const CSS = `
.tour-card { position: fixed; z-index: 6; top: calc(max(16px, env(safe-area-inset-top)) + 48px); right: max(16px, env(safe-area-inset-right));
  width: min(360px, calc(100vw - 32px)); max-height: calc(100vh - 96px - max(16px, env(safe-area-inset-top))); box-sizing: border-box; overflow-y: auto; overscroll-behavior: contain;
  padding: 18px 20px 18px; border-radius: 26px;
  font: 14px/1.5 -apple-system, system-ui, sans-serif; color: #1d1d1f; background: rgba(250,250,252,.86);
  backdrop-filter: blur(18px) saturate(1.4); -webkit-backdrop-filter: blur(18px) saturate(1.4); box-shadow: 0 10px 32px rgba(0,0,0,.18);
  animation: tour-in .38s cubic-bezier(.3,1.1,.5,1) both; outline: none; }
@keyframes tour-in { from { opacity: 0; transform: translateX(24px); } to { opacity: 1; transform: none; } }
.tour-card button { font: inherit; color: inherit; cursor: pointer; -webkit-tap-highlight-color: transparent; }
.tour-card button:focus-visible { outline: 2px solid #0a84ff; outline-offset: 1px; }
.tour-close { position: sticky; top: 0; float: right; width: 30px; height: 30px; margin: -4px -6px 0 8px; display: grid; place-items: center; padding: 0; border: 0; border-radius: 50%;
  background: rgba(128,128,128,.18); }
.tour-close:hover { background: rgba(128,128,128,.3); }
.tour-kicker { margin: 0; font-size: 11px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: #6e6e73; }
.tour-card h2 { margin: 4px 0 8px; font-size: 21px; line-height: 1.2; font-weight: 700; letter-spacing: -.01em; }
.tour-card p { margin: 0 0 8px; }
.tour-nav { display: flex; gap: 8px; margin: 12px 0 4px; }
.tour-nav button { flex: 1; height: 34px; border: 0; border-radius: 10px; background: rgba(128,128,128,.16); font-weight: 600; }
.tour-nav button:hover:not(:disabled) { background: rgba(128,128,128,.28); }
.tour-nav button:disabled { opacity: .4; cursor: default; }
.tour-nav .tour-next { background: #0a84ff; color: #fff; }
.tour-nav .tour-next:hover:not(:disabled) { background: #0071e3; }
.tour-list { list-style: none; margin: 10px 0 0; padding: 10px 0 0; border-top: 1px solid rgba(128,128,128,.22); counter-reset: stop; }
.tour-list li { margin: 0; }
.tour-list button { display: flex; gap: 10px; width: 100%; padding: 5px 8px; border: 0; border-radius: 8px; background: none; text-align: left; font-size: 13px; }
.tour-list button::before { counter-increment: stop; content: counter(stop); min-width: 1.4em; color: #6e6e73; font-variant-numeric: tabular-nums; }
.tour-list button:hover { background: rgba(128,128,128,.14); }
.tour-list button[aria-current="step"] { background: rgba(10,132,255,.14); font-weight: 600; }
.tour-card[data-flying] .tour-list button, .tour-card[data-flying] .tour-nav button { cursor: progress; }
html[data-theme=dark] .tour-card { color: #f5f5f7; background: rgba(36,36,40,.86); }
html[data-theme=dark] :is(.tour-kicker, .tour-list button::before) { color: #98989f; }
html[data-theme=dark] .tour-list button::before { color: #98989f; }
@media (max-width: 720px) {
  .tour-card { top: auto; left: max(16px, env(safe-area-inset-left)); right: max(16px, env(safe-area-inset-right)); bottom: calc(max(16px, env(safe-area-inset-bottom)) + 64px);
    width: auto; max-height: 42vh; border-radius: 22px; padding: 14px 16px; animation-name: tour-up; }
  .tour-card h2 { font-size: 18px; }
  @keyframes tour-up { from { opacity: 0; transform: translateY(40px); } to { opacity: 1; transform: none; } }
}
@media (prefers-reduced-motion: reduce) { .tour-card { animation: none; } }
.ms-btn.ms-tour[hidden] { display: none; }
`;

let style: HTMLStyleElement | null = null;
function addStyle() {
  if (style) return;
  style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
}

/** A map on a stand: the tour button's icon (16 grid, as the home button's). */
const ICON = '<svg width="18" height="18" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 3.5l4-1.5 4 1.5 4-1.5v10.5l-4 1.5-4-1.5-4 1.5z"/><path d="M6 2v10.5M10 3.5V14"/></svg>';

/** The button in the bottom bar (switcher addButton) that opens the tour; hidden for machines without one. */
export function createTourButton(onClick: () => void): HTMLButtonElement {
  addStyle();
  const b = document.createElement('button');
  b.className = 'ms-btn ms-tour';
  b.type = 'button';
  b.title = 'Guided tour';
  b.setAttribute('aria-label', 'Guided tour');
  b.innerHTML = ICON;
  b.hidden = true;
  b.addEventListener('click', onClick);
  return b;
}

/** A stop's node, by its model name (three.js sanitises node names on load). */
function node(model: THREE.Object3D, name: string): THREE.Object3D | undefined {
  return model.getObjectByName(THREE.PropertyBinding.sanitizeNodeName(name)) ?? model.getObjectByName(name);
}

/**
 * Each stop's view in world coordinates, for the model as it stands now. A cell's front is its node's -z (the model
 * keeps the back of each cell on +z); a node whose front does not face the middle of the model is reported.
 */
export function tourViews(spec: TourSpec, model: THREE.Object3D, home: View): View[] {
  model.updateMatrixWorld(true);
  const centre = new THREE.Box3().setFromObject(model).getCenter(new THREE.Vector3());
  const up = new THREE.Vector3(0, 1, 0);
  return spec.stops.map((s) => {
    if (s.view === 'home') return { position: home.position.clone(), target: home.target.clone() };
    const v = s.view;
    const nodes = v.nodes.map((n) => { const o = node(model, n); if (!o) console.warn(`tour ${s.id}: no node "${n}"`); return o; }).filter((o): o is THREE.Object3D => !!o);
    if (!nodes.length) return { position: home.position.clone(), target: home.target.clone() };
    const base = new THREE.Vector3();
    for (const o of nodes) base.add(o.getWorldPosition(new THREE.Vector3()));
    base.divideScalar(nodes.length);
    const m = nodes[0].matrixWorld;
    const front = new THREE.Vector3().setFromMatrixColumn(m, 2).negate().setY(0).normalize();
    const along = new THREE.Vector3().setFromMatrixColumn(m, 0).setY(0).normalize();
    if (front.dot(centre.clone().sub(base).setY(0)) <= 0) console.warn(`tour ${s.id}: ${v.nodes[0]} does not face the middle of the model`);
    const target = base.clone().addScaledVector(up, v.height ?? 1.4).addScaledVector(along, v.shift ?? 0).addScaledVector(front, -(v.depth ?? 0));
    const position = target.clone().addScaledVector(front, v.out).addScaledVector(along, v.along ?? 0).addScaledVector(up, v.up ?? 0);
    return { position, target };
  });
}

/**
 * Turn a view (the camera stays put) so what it looks at sits in the middle of the part of the canvas the tour panel
 * leaves free: the panel docks on the right of a wide screen and at the bottom of a narrow one.
 */
function framedBeside(view: View, panel: HTMLElement, canvas: HTMLElement, camera: THREE.PerspectiveCamera): View {
  const p = panel.getBoundingClientRect(), c = canvas.getBoundingClientRect();
  if (!c.width || !c.height) return view;
  const right = p.left > c.left + c.width / 2;
  const fraction = right ? (c.right - p.left) / c.width : (c.bottom - p.top) / c.height;
  // The free area's centre is `fraction` (in NDC, -1..1) off the canvas centre.
  const f = THREE.MathUtils.clamp(fraction, 0, 0.6);
  if (f <= 0.01) return view;
  const dir = view.target.clone().sub(view.position);
  const d = dir.length();
  dir.normalize();
  const tanV = Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2);
  if (right) {
    const a = Math.atan(f * tanV * camera.aspect);
    dir.applyAxisAngle(new THREE.Vector3(0, 1, 0), -a);   // look right of it, so it shows left of centre
  } else {
    const a = Math.atan(f * tanV);
    const side = new THREE.Vector3().crossVectors(dir, new THREE.Vector3(0, 1, 0)).normalize();
    dir.applyAxisAngle(side, -a);   // look below it, so it shows above centre
  }
  return { position: view.position.clone(), target: view.position.clone().addScaledVector(dir, d) };
}

/**
 * For checking from the console (imac.stage.tour.check()): per stop, whether the camera stands inside a part of the
 * model (in any mesh's bounds) and how far short of the look-at point the line of sight first meets the model.
 */
function checkViews(spec: TourSpec, model: THREE.Object3D, views: View[]) {
  model.updateMatrixWorld(true);
  const boxes: { name: string; box: THREE.Box3 }[] = [];
  model.traverse((o) => { if ((o as THREE.Mesh).isMesh) boxes.push({ name: o.parent?.name ?? o.name, box: new THREE.Box3().setFromObject(o) }); });
  const ray = new THREE.Raycaster();
  return views.map((v, i) => {
    const inside = boxes.filter((b) => b.box.containsPoint(v.position)).map((b) => b.name);
    const d = v.target.distanceTo(v.position);
    ray.set(v.position, v.target.clone().sub(v.position).normalize());
    ray.far = d;
    const hit = ray.intersectObject(model, true)[0];
    return { id: spec.stops[i].id, distance: +d.toFixed(2), inside, blockedShort: hit ? +(d - hit.distance).toFixed(2) : 0, blockedBy: hit?.object.parent?.name ?? '' };
  });
}

export type Tour = {
  readonly isOpen: boolean;
  /** Each stop's view (unframed), in stop order. */
  readonly views: View[];
  /** See checkViews. */
  check(): ReturnType<typeof checkViews>;
  /** Open the panel at the stop with this id (default: the first, or where it was left), flying there. */
  open(stopId?: string): void;
  close(): void;
  dispose(): void;
};

export function createTour(opts: {
  spec: TourSpec;
  model: THREE.Object3D;
  home: View;
  camera: THREE.PerspectiveCamera;
  canvas: HTMLElement;
  /** Fly the camera to a view, then run `done` (main.ts flyTo). */
  fly: (view: View, done: () => void) => void;
  /** True while the camera is moving by itself (a fly, a switch): clicks are ignored then. */
  busy: () => boolean;
  /** The panel opened or closed. */
  onToggle?: (open: boolean) => void;
}): Tour {
  addStyle();
  const { spec } = opts;
  const views = tourViews(spec, opts.model, opts.home);
  let panel: HTMLElement | null = null;
  let index = 0;
  let flying = false;

  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, className = '', text = '') => {
    const e = document.createElement(tag);
    if (className) e.className = className;
    if (text) e.textContent = text;
    return e;
  };

  let kicker: HTMLElement, title: HTMLElement, body: HTMLElement, prev: HTMLButtonElement, next: HTMLButtonElement, items: HTMLButtonElement[] = [];

  function build(): HTMLElement {
    const root = el('div', 'tour-card');
    root.tabIndex = -1;
    root.setAttribute('role', 'dialog');
    root.setAttribute('aria-label', spec.title);
    const close = el('button', 'tour-close');
    close.type = 'button';
    close.title = 'Leave the tour';
    close.setAttribute('aria-label', 'Leave the tour');
    close.innerHTML = '<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M2 2l8 8M10 2l-8 8"/></svg>';
    close.addEventListener('click', () => tour.close());
    kicker = el('p', 'tour-kicker');
    title = el('h2');
    title.id = 'tour-title';
    body = el('div', 'tour-body');
    body.setAttribute('aria-live', 'polite');
    const nav = el('div', 'tour-nav');
    prev = el('button', 'tour-prev', 'Back');
    next = el('button', 'tour-next', 'Next');
    prev.type = next.type = 'button';
    prev.addEventListener('click', () => go(index - 1));
    next.addEventListener('click', () => go(index + 1));
    nav.append(prev, next);
    const list = el('ol', 'tour-list');
    list.setAttribute('aria-label', 'Stops');
    items = spec.stops.map((s, i) => {
      const li = el('li');
      const b = el('button', '', s.title);
      b.type = 'button';
      b.addEventListener('click', () => go(i));
      li.append(b);
      list.append(li);
      return b;
    });
    root.append(close, kicker, title, body, nav, list);
    return root;
  }

  function show(i: number) {
    const s = spec.stops[i];
    kicker.textContent = `${spec.title} · ${i + 1} of ${spec.stops.length}`;
    title.textContent = s.title;
    body.replaceChildren(...s.body.map((t) => el('p', '', t)));
    prev.disabled = i === 0;
    next.disabled = i === spec.stops.length - 1;
    items.forEach((b, j) => { if (j === i) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current'); });
  }

  function go(i: number) {
    if (!panel || i < 0 || i >= spec.stops.length) return;
    if (flying || opts.busy()) return;   // one fly at a time
    index = i;
    show(i);
    const p = panel;
    const view = framedBeside(views[i], p, opts.canvas, opts.camera);
    flying = true;
    p.setAttribute('data-flying', '');
    opts.fly(view, () => { flying = false; p.removeAttribute('data-flying'); });
    // (A fly cut short by a switch never calls back: the tour is disposed then anyway.)
  }

  const onKey = (e: KeyboardEvent) => {
    if (e.key !== 'Escape' || e.defaultPrevented || !panel) return;
    e.stopPropagation();
    tour.close();
  };

  const tour: Tour = {
    get isOpen() { return !!panel; },
    views,
    check: () => checkViews(spec, opts.model, views),
    open(stopId) {
      const i = stopId ? Math.max(0, spec.stops.findIndex((s) => s.id === stopId)) : index;   // (reopened: where it was left)
      if (!panel) {
        panel = build();
        document.body.appendChild(panel);
        addEventListener('keydown', onKey, true);
        opts.onToggle?.(true);
      }
      flying = false;
      index = i;
      go(i);
      if (!flying) show(i);   // (busy: show the stop's text anyway; the camera stays)
    },
    close() {
      if (!panel) return;
      removeEventListener('keydown', onKey, true);
      panel.remove();
      panel = null;
      flying = false;
      opts.onToggle?.(false);
    },
    dispose() { tour.close(); },
  };
  return tour;
}
