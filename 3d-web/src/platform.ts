// Web and Native. The same page runs on the website (Web) and in the desktop app (Native, 3d-web/desktop). Some
// machines are too heavy to emulate in a browser: they are marked `web: false` in machines.ts and run only in the
// desktop app (src/vm/native.ts). On the website every machine that runs gets small badges for where it runs
// (landing page and switcher), and pressing the power button of a native-only machine says the native app is coming
// instead of starting it.
import type { Machine } from './machines';
import type { PowerOptions } from './power';
import { showBiosNotice } from './bios-picker';

/** Running inside the desktop app: its preload puts the native bridge on the page (src/vm/native.ts). */
export const IS_NATIVE = typeof window !== 'undefined' && !!window.computeumNative;

/** The machine runs something (an emulator, a native backend), rather than only being on display. */
export const runsSomething = (m: Machine) => m.web === false || !!(m.vm || m.gamecube || m.phone || m.ps2 || m.teletype || m.build);

/** The machine can be switched on here: always in the desktop app; on the website unless it is native-only. */
export const runsHere = (m: Machine) => IS_NATIVE || m.web !== false;

const CSS = `
.pf-badges { display: inline-flex; gap: 3px; margin-left: 6px; vertical-align: 1px; }
.pf-badge { display: inline-block; padding: 1px 5px; border-radius: 5px; font: 600 9.5px/1.4 -apple-system, system-ui, sans-serif;
  letter-spacing: .02em; white-space: nowrap; }
.pf-badge.web { color: #0a64d8; background: rgba(10,132,255,.12); }
.pf-badge.native { color: #6b3fc4; background: rgba(120,70,220,.12); }
html[data-theme=dark] .pf-badge.web { color: #6cb6ff; background: rgba(10,132,255,.22); }
html[data-theme=dark] .pf-badge.native { color: #c3a6ff; background: rgba(150,110,255,.22); }
`;
let styled = false;

/**
 * Badges for where `m` runs ("Web" "Native", or "Native" alone), or null in the desktop app and for a machine that
 * is only on display.
 */
export function platformBadges(m: Machine): HTMLElement | null {
  if (IS_NATIVE || !runsSomething(m)) return null;
  if (!styled) {
    styled = true;
    const style = document.createElement('style');
    style.textContent = CSS;
    document.head.appendChild(style);
  }
  const box = document.createElement('span');
  box.className = 'pf-badges';
  const web = m.web !== false;
  box.title = web ? 'Runs in the browser and in the native app' : 'Runs in the native app only';
  for (const [cls, text] of web ? [['web', 'Web'], ['native', 'Native']] : [['native', 'Native']]) {
    const b = document.createElement('span');
    b.className = `pf-badge ${cls}`;
    b.textContent = text;
    box.appendChild(b);
  }
  return box;
}

/** Tell the user a native-only machine cannot be switched on in the browser. */
export function showNativeOnly(m: Machine): Promise<void> {
  return showBiosNotice('Native app only',
    `The ${m.name} is too demanding to emulate in a web browser. A native Computeum app is being developed that will let you use it. Until then, it is on display here.`);
}

/** The power button options for a native-only machine on the website: every press is refused and says why. */
export function nativeOnlyPower(m: Machine): PowerOptions {
  return { ...m.power, depth: 0, refuse: () => { void showNativeOnly(m); return true; } };
}
