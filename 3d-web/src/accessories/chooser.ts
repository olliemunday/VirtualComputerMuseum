// The contents chooser: a small frosted panel beside an accessory (the open Windows 3.1 box, its disk packet) listing
// what is still inside, a row each, with a button below to take out everything. It is anchored to a point on the
// accessory, re-projected every frame (the camera orbits) and kept inside the viewport, clear of the bottom capsule.
// Hovering a row lights up that item in 3D (onHover); picking a row hands it to the accessory (AccessoryChooser.pick).
import * as THREE from 'three';
import type { AccessoryChooser } from './types';

const CSS = `
.acc-chooser { position: fixed; left: 0; top: 0; z-index: 6; width: 232px; box-sizing: border-box; padding: 6px; border-radius: 14px;
  font: 13px -apple-system, system-ui, sans-serif; color: #1d1d1f; user-select: none; -webkit-user-select: none;
  background: rgba(255,255,255,.84); backdrop-filter: blur(18px) saturate(1.4); -webkit-backdrop-filter: blur(18px) saturate(1.4);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 10px 32px rgba(0,0,0,.16); opacity: 0; transform: scale(.97); transition: opacity .15s, transform .18s cubic-bezier(.3,.7,.2,1); }
.acc-chooser[data-show] { opacity: 1; transform: none; }
.acc-chooser[hidden] { display: none; }
.acc-chooser h3 { margin: 4px 6px 6px; font-size: 11px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: #6e6e73; }
.acc-chooser button { font: inherit; color: inherit; background: none; border: 0; margin: 0; cursor: pointer; -webkit-tap-highlight-color: transparent;
  display: flex; align-items: center; gap: 9px; width: 100%; text-align: left; padding: 5px 6px; border-radius: 9px; }
.acc-chooser button:hover, .acc-chooser button:focus-visible { background: rgba(0,0,0,.06); outline: none; }
.acc-chooser .ico { display: grid; place-items: center; width: 26px; height: 26px; border-radius: 8px; flex: none; color: #3a3a3f;
  background: linear-gradient(160deg, #f6f7f9, #e3e5ea); box-shadow: inset 0 0 0 .5px rgba(0,0,0,.06); }
.acc-chooser .sep { height: 1px; margin: 5px 4px; background: rgba(0,0,0,.1); }
.acc-chooser .all { justify-content: center; font-weight: 600; color: #0a64d8; padding: 7px 6px; }
.acc-chooser .act { justify-content: center; padding: 6px 6px; }
html[data-theme=dark] .acc-chooser { color: #f5f5f7; background: rgba(40,40,44,.82); }
html[data-theme=dark] .acc-chooser h3 { color: #98989f; }
html[data-theme=dark] .acc-chooser button:hover, html[data-theme=dark] .acc-chooser button:focus-visible { background: rgba(255,255,255,.1); }
html[data-theme=dark] .acc-chooser .ico { color: #e5e5ea; background: linear-gradient(160deg, #4a4a50, #36363b); }
html[data-theme=dark] .acc-chooser .sep { background: rgba(255,255,255,.12); }
html[data-theme=dark] .acc-chooser .all { color: #4aa3ff; }
/* Above the machine's hints (power-hint.ts .ph-root, z-index 5), which are hidden anyway while the chooser is open or
   something is in the hand (accessories.ts sets body.acc-focus). */
body.acc-focus .ph-root { opacity: 0 !important; visibility: hidden; }
@media (prefers-reduced-motion: reduce) { .acc-chooser { transition: none; } }
`;

const MARGIN = 12;        // px kept from the viewport's edges
const BOTTOM = 90;        // px kept clear at the bottom (the capsule)
const OFFSET = 28;        // px from the anchor to the panel

export type Chooser = {
  readonly current: AccessoryChooser | null;
  readonly el: HTMLElement;
  show(c: AccessoryChooser): void;
  hide(): void;
  /** Follow the anchor (every frame). */
  place(camera: THREE.Camera, canvas: HTMLCanvasElement): void;
};

export function createChooser(onHover: (obj: THREE.Object3D | null) => void): Chooser {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
  const el = document.createElement('div');
  el.className = 'acc-chooser';
  el.setAttribute('role', 'menu');
  el.hidden = true;
  document.body.appendChild(el);
  let current: AccessoryChooser | null = null;
  const v = new THREE.Vector3();

  function hide() {
    if (!current) return;
    current = null;
    el.hidden = true;
    el.removeAttribute('data-show');
    el.replaceChildren();
    onHover(null);
  }

  function show(c: AccessoryChooser) {
    hide();
    if (!c.rows.length && !c.all && !c.actions?.length) return;
    current = c;
    const h = document.createElement('h3');
    h.textContent = c.title;
    el.setAttribute('aria-label', c.title);
    el.appendChild(h);
    for (const r of c.rows) {
      const b = document.createElement('button');
      b.type = 'button';
      b.setAttribute('role', 'menuitem');
      b.innerHTML = `<span class="ico"><svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${r.icon}</svg></span><span></span>`;
      (b.lastElementChild as HTMLElement).textContent = r.label;
      b.addEventListener('pointerenter', () => onHover(r.obj));
      b.addEventListener('pointerleave', () => onHover(null));
      b.addEventListener('focus', () => onHover(r.obj));
      b.addEventListener('blur', () => onHover(null));
      b.addEventListener('click', () => { hide(); c.pick(r.id); });
      el.appendChild(b);
    }
    const button = (cls: string, label: string, run: () => void) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = cls;
      b.setAttribute('role', 'menuitem');
      b.textContent = label;
      b.addEventListener('click', () => { hide(); run(); });
      return b;
    };
    const sep = () => { const d = document.createElement('div'); d.className = 'sep'; return d; };
    if (c.all) el.append(...(c.rows.length ? [sep()] : []), button('all', c.all.label, c.all.run));
    if (c.actions?.length) {
      if (c.rows.length || c.all) el.append(sep());
      for (const a of c.actions) el.append(button('act', a.label, a.run));
    }
    el.hidden = false;
    requestAnimationFrame(() => { if (current === c) el.setAttribute('data-show', ''); });
  }

  function place(camera: THREE.Camera, canvas: HTMLCanvasElement) {
    if (!current) return;
    v.copy(current.anchor()).project(camera);
    if (v.z > 1 || v.z < -1) { el.style.visibility = 'hidden'; return; }
    el.style.visibility = '';
    const r = canvas.getBoundingClientRect();
    const x = r.left + (v.x + 1) / 2 * r.width, y = r.top + (1 - v.y) / 2 * r.height;
    const w = el.offsetWidth, h = el.offsetHeight;
    let left = x + OFFSET;
    if (left + w > innerWidth - MARGIN) left = x - OFFSET - w;   // no room on the right: on the left of it
    left = THREE.MathUtils.clamp(left, MARGIN, Math.max(MARGIN, innerWidth - MARGIN - w));
    const top = THREE.MathUtils.clamp(y - h / 2, MARGIN, Math.max(MARGIN, innerHeight - BOTTOM - h));
    el.style.transform = '';
    el.style.left = `${Math.round(left)}px`;
    el.style.top = `${Math.round(top)}px`;
  }

  return { get current() { return current; }, el, show, hide, place };
}
