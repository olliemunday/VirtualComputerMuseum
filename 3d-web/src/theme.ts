// Light/dark theme. The choice is kept in localStorage (first visit follows the system setting) and
// applied as `data-theme` on <html>. The DOM overlays are themed by the overrides below; the 3D scene
// listens through `onThemeChange` (dimmer lamp light and backdrop in dark mode).

export type Theme = 'light' | 'dark';
const KEY = 'imac-theme';

const CSS = `
:root { --cb-bg: rgba(255,255,255,.7); --cb-bg-hover: rgba(255,255,255,.9); --cb-fg: #333; --cb-active: #0a64d8; color-scheme: light; }
html[data-theme=dark] { --cb-bg: rgba(44,44,48,.72); --cb-bg-hover: rgba(66,66,72,.9); --cb-fg: #e8e8ed; --cb-active: #5eb0ff; color-scheme: dark; }
html[data-theme=dark], html[data-theme=dark] body { background: #1c1c1e !important; }

/* landing page */
html[data-theme=dark] .lp { color: #f5f5f7; background: radial-gradient(1200px 700px at 50% -10%, #2c2c30 0%, #1f1f22 60%, #161618 100%); }
html[data-theme=dark] .lp-lede, html[data-theme=dark] .lp h2, html[data-theme=dark] .lp-sub { color: #98989f; }
html[data-theme=dark] .lp-grid { --glow: 94,176,255; background: rgba(44,44,48,.78); box-shadow: inset 0 0 0 .5px rgba(255,255,255,.08), 0 1px 2px rgba(0,0,0,.3), 0 4px 16px rgba(0,0,0,.25); }
html[data-theme=dark] .lp-card + .lp-card::before { border-top-color: rgba(255,255,255,.1); }
html[data-theme=dark] .lp-card:focus-visible { box-shadow: inset 0 0 0 2px #0a84ff; }
html[data-theme=dark] .ms-cur, html[data-theme=dark] .ms-tile .ico { color: #d8d8de; background: linear-gradient(160deg, #46464b, #34343a); box-shadow: inset 0 0 0 .5px rgba(255,255,255,.08); }
html[data-theme=dark] .ms-tile[aria-checked="true"] .ico { color: #fff; background: linear-gradient(160deg, #3b9bff, #0a64d8); }
html[data-theme=dark] .lp-foot { color: #98989f; }
html[data-theme=dark] .lp-word { --crt: 74,255,128; --crt-dim: 30,150,70; --crt-glow: rgba(74,255,128,.55); }
html[data-theme=dark] .lp-theme { color: #f5f5f7; background: rgba(44,44,48,.78); box-shadow: inset 0 0 0 .5px rgba(255,255,255,.1), 0 1px 2px rgba(0,0,0,.3), 0 2px 8px rgba(0,0,0,.25); }
html[data-theme=dark] .lp-theme:hover { background: rgba(66,66,72,.9); }
html[data-theme=dark] .lp-foot a, html[data-theme=dark] .cr-back, html[data-theme=dark] .cr a.cr-link:hover, html[data-theme=dark] a.cr-lic:hover { color: #5eb0ff; }
html[data-theme=dark] .cr { color: #f5f5f7; background: radial-gradient(1200px 700px at 50% -10%, #2c2c30 0%, #1f1f22 60%, #161618 100%); }
html[data-theme=dark] .cr-lede, html[data-theme=dark] .cr h2, html[data-theme=dark] .cr-by, html[data-theme=dark] .cr-note { color: #98989f; }
html[data-theme=dark] .cr-list, html[data-theme=dark] .cr-p, html[data-theme=dark] .cr-back { background: rgba(58,58,62,.6); box-shadow: 0 1px 2px rgba(0,0,0,.3), 0 4px 16px rgba(0,0,0,.3); }
html[data-theme=dark] .cr-back:hover { background: rgba(78,78,84,.85); }
html[data-theme=dark] .cr-list li + li { border-top-color: rgba(255,255,255,.1); }
html[data-theme=dark] .cr-p { color: #d8d8de; }
html[data-theme=dark] .cr-lic { color: #d8d8de; background: rgba(255,255,255,.1); }
html[data-theme=dark] a.cr-lic:hover { background: rgba(10,132,255,.22); }

/* machine switcher + environment picker */
html[data-theme=dark] .ms, html[data-theme=dark] .env { color: #f5f5f7; }
html[data-theme=dark] .ms-bar, html[data-theme=dark] .env .env-btn { background: rgba(44,44,48,.72); box-shadow: 0 1px 2px rgba(0,0,0,.3), 0 6px 24px rgba(0,0,0,.4); }
html[data-theme=dark] .env-btn:hover { background: rgba(66,66,72,.86); }
html[data-theme=dark] .env[data-open] .env-btn { background: rgba(72,72,78,.92); }
html[data-theme=dark] .ms-pop, html[data-theme=dark] .env-pop { background: rgba(44,44,48,.88); box-shadow: 0 1px 2px rgba(0,0,0,.3), 0 10px 32px rgba(0,0,0,.5); }
html[data-theme=dark] .ms-sub, html[data-theme=dark] .ms-fam, html[data-theme=dark] .ms-tile small, html[data-theme=dark] .env-item small { color: #98989f; }
html[data-theme=dark] .ms-home:hover, html[data-theme=dark] .ms-title:hover, html[data-theme=dark] .ms[data-open] .ms-title,
html[data-theme=dark] .ms-action:hover, html[data-theme=dark] .ms-action:focus-visible,
html[data-theme=dark] .env-item:hover, html[data-theme=dark] .env-item:focus-visible { background: rgba(255,255,255,.1); }
html[data-theme=dark] .ms-tile:hover, html[data-theme=dark] .ms-tile:focus-visible { background: rgba(255,255,255,.08); }
html[data-theme=dark] .ms-tile[aria-checked="true"] { background: rgba(10,132,255,.22); }
html[data-theme=dark] .ms-sep { background: rgba(255,255,255,.14); }
html[data-theme=dark] .ms-confirm .no { background: rgba(255,255,255,.12); }

/* power hint ("Press to turn on") flips to a light label */
html[data-theme=dark] .ph-line { stroke: rgba(240,240,245,.9); }
html[data-theme=dark] .ph-dot { fill: rgba(240,240,245,.9); }
html[data-theme=dark] .ph-ring { border-color: rgba(240,240,245,.9); }
html[data-theme=dark] .ph-ring::after { border-color: rgba(240,240,245,.6); }
html[data-theme=dark] .ph-label { color: #1d1d1f; background: rgba(240,240,245,.9); }
`;

const listeners = new Set<(t: Theme) => void>();
let current: Theme = 'light';

function stored(): Theme | null {
  try { const v = localStorage.getItem(KEY); return v === 'dark' || v === 'light' ? v : null; } catch { return null; }
}

export function getTheme(): Theme { return current; }

export function onThemeChange(fn: (t: Theme) => void): void { listeners.add(fn); fn(current); }

export function setTheme(t: Theme): void {
  current = t;
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem(KEY, t); } catch { /* storage unavailable */ }
  listeners.forEach(fn => fn(t));
}

export function initTheme(): void {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
  current = stored() ?? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  document.documentElement.dataset.theme = current;
}
