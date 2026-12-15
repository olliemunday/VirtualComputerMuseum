// Click (or tap) the 3D screen to drive the VM.
//  - Mouse: the pointer is locked to the page; mouse and keyboard go to the guest until Ctrl+Alt+` (Esc too, unless fullscreen Keyboard Lock keeps it for the guest).
//    Where the browser refuses pointer lock (the Claude app's built-in browser: WrongDocumentError),
//    the mouse works the page as a trackpad instead, as touch does below.
//  - Touch (no pointer lock on phones): the whole page becomes a trackpad. Drag to move the
//    pointer, tap to click, double-tap-and-drag to drag; the Done button returns to the 3D view.
import * as THREE from 'three';
import type { Vm } from './vm/host';

const CLICK_MAX_MOVE = 5;    // px: more than this between down and up is a drag, not a click
const CLICK_MAX_MS = 500;
const TAP_MAX_MOVE = 10;     // touch is less precise than a mouse
const TAP_MAX_MS = 300;
const DOUBLE_TAP_MS = 350;   // a touch starting this soon after a tap holds the button (drag)
const TOUCH_SPEED = 1.5;     // trackpad gain on top of the screen-size scale

/** Shared look of the small message at the top of the page. */
export const HINT_CSS = 'position:fixed;left:50%;top:max(16px,env(safe-area-inset-top));transform:translateX(-50%);padding:6px 12px;border-radius:8px;font:12px -apple-system,system-ui,sans-serif;color:#333;background:rgba(255,255,255,.7);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);box-shadow:0 1px 6px rgba(0,0,0,.15);user-select:none;-webkit-user-select:none;pointer-events:none;display:flex;gap:10px;align-items:center;white-space:nowrap';

export type Capture = { readonly active: boolean; release(): void; /** Remove the hint and stop listening (the Mac is off). */ dispose(): void };

/**
 * @param onMove called with every pointer movement sent to the guest (guest pixels), so the desk
 *               mouse can follow the hand
 * @param onKeySent called with every key sent to the guest, so the desk keyboard's keys can move
 * @param onButtonSent called with every mouse button sent to the guest, so the desk mouse's button can move
 */
export function initCapture(canvas: HTMLCanvasElement, camera: THREE.Camera, screen: THREE.Mesh, vm: Vm,
  onMove?: (dx: number, dy: number) => void, onKeySent?: (down: boolean, code: string) => void, onButtonSent?: (down: boolean, button: number) => void): Capture {
  const sendButton = (down: boolean, button: number) => { vm.mouseButton(down, button); onButtonSent?.(down, button); };
  const sendKey = (down: boolean, code: string) => { vm.key(down, code); onKeySent?.(down, code); };
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const corner = new THREE.Vector3();
  let scale = 1;                       // guest pixels per CSS pixel of pointer travel
  let fracX = 0, fracY = 0;            // sub-pixel movement carried to the next event
  let down: { x: number; y: number; t: number } | null = null;
  const heldKeys = new Set<string>();
  const heldButtons = new Set<number>();

  // Touch trackpad state
  let touchMode = false;
  let lockRequested = false;   // a pointer lock was asked for and not answered yet
  let lockWanted = false;      // the pointer was locked at the last change
  let deliberate = false;      // the next unlock is our own release(), not Esc
  let lockRefused = false;     // the browser refused it: trackpad mode with the mouse
  let touch: { id: number; x: number; y: number; x0: number; y0: number; t: number; moved: boolean; dragging: boolean } | null = null;
  let lastTapAt = 0;

  const locked = () => document.pointerLockElement === canvas;
  const active = () => locked() || touchMode;

  const hint = document.createElement('div');
  hint.className = 'imac-hint';
  hint.style.cssText = HINT_CSS;
  hint.classList.add('hint-glass');
  const hintText = document.createElement('span');
  const done = document.createElement('button');
  done.textContent = 'Done';
  done.style.cssText = 'font:inherit;font-weight:600;padding:4px 12px;border-radius:6px;border:0;background:#0a84ff;color:#fff;pointer-events:auto';
  done.addEventListener('click', () => setTouchMode(false));
  hint.append(hintText, done);
  const coarse = matchMedia('(pointer: coarse)').matches;
  // What to call the machine in the hints: "the Mac", "the PC".
  const noun = vm.definition.emulator === '86box' ? 'PC' : vm.definition.emulator === 'swanstation' ? 'PlayStation' : vm.definition.emulator === 'ppsspp' ? 'PSP' : vm.definition.emulator === 'vice' ? 'C64' : vm.definition.emulator === 'xpet' ? 'PET' : vm.definition.emulator === 'apple2' ? 'Apple II' : vm.definition.emulator === 'alto' ? 'Alto' : vm.definition.emulator === 'flycast' ? 'Dreamcast' : vm.definition.emulator === 'bbc' ? 'BBC Micro' : vm.definition.emulator === 'sgi' ? 'Indigo2' : vm.definition.emulator === 'nes' ? 'NES' : vm.definition.emulator === 'snes' ? 'SNES' : vm.definition.emulator === 'genesis' ? 'Mega Drive' : vm.definition.emulator === 'ps2' ? 'PlayStation 2' : 'Mac';
  const showHint = () => {
    done.style.display = touchMode ? '' : 'none';
    hintText.textContent = touchMode ? (lockRefused ? 'Drag to move · click to click · keys go to the ' + noun : 'Drag to move · tap to click')
      : locked() ? 'Press Ctrl+Alt+` to release the mouse and keyboard'
      : `${coarse ? 'Tap' : 'Click'} the screen to use the ${noun}`;
  };
  showHint();
  document.body.appendChild(hint);

  // Until the Mac shows a picture, say what is happening; if it takes too long, show the details
  // on the page (phones have no console to look at).
  const diag = document.createElement('pre');
  diag.style.cssText = 'position:fixed;left:8px;right:8px;bottom:max(8px,env(safe-area-inset-bottom));margin:0;padding:8px 10px;border-radius:8px;font:10px ui-monospace,Menlo,monospace;color:#eee;background:rgba(0,0,0,.75);white-space:pre-wrap;word-break:break-word;pointer-events:none;display:none;z-index:10';
  document.body.appendChild(diag);
  const wantDiag = new URLSearchParams(location.search).has('debug');
  const startedAt = performance.now();
  const statusTimer = setInterval(() => {
    const waited = (performance.now() - startedAt) / 1000;
    if (vm.status === 'starting') hintText.textContent = `Starting the ${noun}…`;
    else if (vm.status === 'error') hintText.textContent = `The ${noun} could not start`;
    else showHint();
    const show = wantDiag || vm.status === 'error' || (vm.status === 'starting' && waited > 20);
    diag.style.display = show ? '' : 'none';
    if (show) diag.textContent = vm.diagnostics();
    if (vm.status === 'running' && !wantDiag) clearInterval(statusTimer);
  }, 1000);

  function onScreen(e: PointerEvent): boolean {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
    return raycaster.intersectObject(screen, false).length > 0;
  }

  /** Guest pixels per CSS pixel, from how wide the screen mesh currently appears. */
  function updateScale() {
    if (!vm.size.width) { scale = 1; return; }
    screen.geometry.computeBoundingBox();
    const b = screen.geometry.boundingBox!;
    const r = canvas.getBoundingClientRect();
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y]) for (const z of [b.min.z, b.max.z]) {
      screen.localToWorld(corner.set(x, y, z)).project(camera);
      minX = Math.min(minX, corner.x); maxX = Math.max(maxX, corner.x);
      minY = Math.min(minY, corner.y); maxY = Math.max(maxY, corner.y);
    }
    const w = ((maxX - minX) / 2) * r.width, h = ((maxY - minY) / 2) * r.height;
    scale = w > 1 && h > 1 ? Math.max(vm.size.width / w, vm.size.height / h) : 1;
  }

  function move(dxCss: number, dyCss: number, gain = 1) {
    fracX += dxCss * scale * gain; fracY += dyCss * scale * gain;
    const dx = Math.trunc(fracX), dy = Math.trunc(fracY);
    if (dx || dy) { fracX -= dx; fracY -= dy; vm.mouseMove(dx, dy); onMove?.(dx, dy); }
  }

  function releaseAll() {
    // Don't leave anything stuck down in the guest.
    for (const b of heldButtons) sendButton(false, b);
    for (const k of heldKeys) sendKey(false, k);
    heldButtons.clear(); heldKeys.clear();
    fracX = fracY = 0;
    touch = null;
  }

  function setTouchMode(on: boolean) {
    if (on === touchMode) return;
    touchMode = on;
    if (on) updateScale(); else releaseAll();
    showHint();
  }

  // Window capture-phase listeners run before the rig's and OrbitControls' handlers on the canvas.
  const listeners = new AbortController();   // dispose() removes every listener added below
  const { signal } = listeners;
  const opts = { capture: true, signal } as const;
  const swallow = (e: Event) => { e.preventDefault(); e.stopImmediatePropagation(); };
  const isUi = (e: Event) => e.target instanceof Node && hint.contains(e.target);

  window.addEventListener('pointerdown', (e) => {
    if (isUi(e)) return;
    if (touchMode) {
      swallow(e);
      if (touch) return;                               // one finger drives the pointer
      const now = performance.now();
      const dragging = now - lastTapAt < DOUBLE_TAP_MS;  // double-tap-and-hold: drag with the button down
      touch = { id: e.pointerId, x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, t: now, moved: false, dragging };
      if (dragging) { heldButtons.add(0); sendButton(true, 0); }
    } else if (locked()) {
      swallow(e);
      heldButtons.add(e.button);
      sendButton(true, e.button);
    } else if (e.target === canvas && e.button === 0 && !e.shiftKey && !e.altKey && onScreen(e)) {
      down = { x: e.clientX, y: e.clientY, t: performance.now() };
    }
  }, opts);

  const onUp = (e: PointerEvent) => {
    if (isUi(e)) return;
    if (touchMode) {
      swallow(e);
      if (!touch || e.pointerId !== touch.id) return;
      const t = touch; touch = null;
      const now = performance.now();
      if (t.dragging) {
        heldButtons.delete(0); sendButton(false, 0);
        lastTapAt = 0;
      } else if (!t.moved && now - t.t <= TAP_MAX_MS && e.type === 'pointerup') {
        sendButton(true, 0);
        setTimeout(() => sendButton(false, 0), 60);
        lastTapAt = now;
      }
      return;
    }
    if (locked()) {
      swallow(e);
      heldButtons.delete(e.button);
      sendButton(false, e.button);
      return;
    }
    const d = down; down = null;
    if (!d || e.button !== 0 || e.type !== 'pointerup') return;
    const isTouch = e.pointerType !== 'mouse';
    const moved = Math.hypot(e.clientX - d.x, e.clientY - d.y);
    if (moved > (isTouch ? TAP_MAX_MOVE : CLICK_MAX_MOVE) || performance.now() - d.t > CLICK_MAX_MS || !onScreen(e)) return;
    if (isTouch) {
      setTouchMode(true);
    } else {
      updateScale();
      lockRequested = true;
      // A promise in current browsers (its rejection is handled by pointerlockerror below).
      (canvas.requestPointerLock() as unknown as Promise<void> | undefined)?.catch?.(() => {});
    }
  };
  window.addEventListener('pointerup', onUp, opts);
  window.addEventListener('pointercancel', onUp, opts);

  window.addEventListener('pointermove', (e) => {
    if (touchMode) {
      if (isUi(e)) return;
      swallow(e);
      if (!touch || e.pointerId !== touch.id) return;
      // Touch pointer events have no reliable movementX/Y; use the position difference.
      const dx = e.clientX - touch.x, dy = e.clientY - touch.y;
      touch.x = e.clientX; touch.y = e.clientY;
      if (!touch.moved && Math.hypot(e.clientX - touch.x0, e.clientY - touch.y0) > TAP_MAX_MOVE) touch.moved = true;
      if (touch.moved || touch.dragging) move(dx, dy, TOUCH_SPEED);
      return;
    }
    if (!locked()) return;
    swallow(e);
    move(e.movementX, e.movementY);
  }, opts);

  const onKey = (e: KeyboardEvent) => {
    if (!active()) return;
    swallow(e);
    const isDown = e.type === 'keydown';
    // Ctrl+Alt+` releases the mouse and keyboard (Esc is kept for the guest where Keyboard Lock works).
    if (isDown && e.ctrlKey && e.altKey && e.code === 'Backquote') { release(); return; }
    if (isDown && e.repeat) return;      // the guest does its own key repeat
    if (isDown) heldKeys.add(e.code); else heldKeys.delete(e.code);
    sendKey(isDown, e.code);
  };
  window.addEventListener('keydown', onKey, opts);
  window.addEventListener('keyup', onKey, opts);
  window.addEventListener('contextmenu', (e) => { if (active()) swallow(e); }, opts);
  window.addEventListener('wheel', (e) => { if (active()) swallow(e); }, { capture: true, passive: false, signal });
  // Stop the browser scrolling or zooming the page while it is being used as a trackpad.
  window.addEventListener('touchmove', (e) => { if (touchMode && !isUi(e)) e.preventDefault(); }, { capture: true, passive: false, signal });

  document.addEventListener('pointerlockerror', () => {
    if (!lockRequested) return;
    lockRequested = false;
    lockRefused = true;
    setTouchMode(true);
  }, { signal });
  document.addEventListener('pointerlockchange', () => {
    lockRequested = false;
    const wasLocked = lockWanted;
    if (!locked()) releaseAll();
    native?.setCaptured(locked());
    lockWanted = locked();
    // Electron: the lock dropped without our release (Esc): give Esc to the guest and take the lock back.
    if (native && wasLocked && !locked() && !deliberate) {
      sendKey(true, 'Escape'); setTimeout(() => sendKey(false, 'Escape'), 60);
      native.relock?.();
    }
    deliberate = false;
    // Keyboard Lock (Chrome/Edge, fullscreen only) lets Esc reach the guest instead of leaving the capture.
    const kb = (navigator as any).keyboard;
    if (locked()) kb?.lock?.(['Escape']).catch?.(() => {}); else kb?.unlock?.();
    showHint();
  }, { signal });
  window.addEventListener('resize', () => { if (active()) updateScale(); }, { signal });

  // Electron: the shell swallows Esc while captured and hands it over here (desktop/main.js).
  const native = (window as any).computeumNative as { relock?(): void; setCaptured(on: boolean): void; onEsc(cb: (down: boolean) => void): void } | undefined;
  native?.onEsc?.((down) => {
    if (!active()) return;
    if (down) heldKeys.add('Escape'); else heldKeys.delete('Escape');
    sendKey(down, 'Escape');
  });

  (window as any).__computeumRelock = () => { updateScale(); (canvas.requestPointerLock() as unknown as Promise<void> | undefined)?.catch?.(() => {}); };
  const release = () => { if (locked()) { deliberate = true; document.exitPointerLock(); } setTouchMode(false); };
  return {
    get active() { return active(); },
    release,
    dispose() {
      release();
      listeners.abort();
      clearInterval(statusTimer);
      hint.remove();
      diag.remove();
    },
  };
}
