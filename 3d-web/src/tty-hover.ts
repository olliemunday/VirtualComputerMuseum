// A button that hovers in 3D over a teletype: an HTML button pinned to a world point each frame. Pressing it is the
// caller's business (fly the camera to the keyboard and paper, give the 33 the PC keyboard).
import * as THREE from 'three';

const CSS = `
.tty-hover { position: fixed; left: 0; top: 0; z-index: 5; display: flex; align-items: center; gap: 7px; height: 30px; padding: 0 13px;
  border: 0; border-radius: 15px; cursor: pointer; white-space: nowrap; transform: translate(-50%, -100%);
  font: 600 13px -apple-system, system-ui, sans-serif; color: var(--cb-fg); background: var(--cb-bg);
  backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px); box-shadow: 0 2px 10px rgba(0,0,0,.25); }
.tty-hover:hover { background: var(--cb-bg-hover); }
.tty-hover:focus-visible { outline: 2px solid var(--cb-active); outline-offset: 2px; }
.tty-hover::after { content: ''; position: absolute; left: 50%; bottom: -5px; width: 10px; height: 10px; background: inherit; transform: translateX(-50%) rotate(45deg); z-index: -1; }
.tty-hover[hidden] { display: none; }`;

export type TtyHover = {
  /** Pin the button above `world` (hidden if `show` is false or the point is behind the camera). */
  update(world: THREE.Vector3, show: boolean): void;
  dispose(): void;
};

export function initTtyHover(camera: THREE.Camera, canvas: HTMLElement, label: string, onPress: () => void): TtyHover {
  const style = document.createElement('style');
  style.textContent = CSS;
  const el = document.createElement('button');
  el.type = 'button';
  el.className = 'tty-hover';
  el.textContent = label;
  el.hidden = true;
  el.addEventListener('click', () => { onPress(); el.blur(); });
  el.addEventListener('keydown', (e) => e.stopPropagation());
  document.head.appendChild(style);
  document.body.appendChild(el);
  const v = new THREE.Vector3();
  return {
    update(world, show) {
      v.copy(world).project(camera);
      if (!show || v.z > 1) { el.hidden = true; return; }
      const r = canvas.getBoundingClientRect();
      el.style.left = `${r.left + (v.x * 0.5 + 0.5) * r.width}px`;
      el.style.top = `${r.top + (-v.y * 0.5 + 0.5) * r.height}px`;
      el.hidden = false;
    },
    dispose() { el.remove(); style.remove(); },
  };
}
