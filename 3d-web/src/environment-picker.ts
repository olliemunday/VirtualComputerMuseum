// Environment picker: a frosted button in the top-left corner of the page (the corner buttons are
// top right; the left middle is where the "Press to turn on" hint lands) that opens a list of the
// environments (environments.ts) to the right of it.
//
//   ┌──────┐
//   │  ⌂   │   [✓ Blank          ]
//   │ Blank│   [  Another        ]
//   └──────┘
//
// While an environment loads the button shows a busy bar; Esc or a click elsewhere closes the list.
import type { Environment } from './environments';

const CSS = `
.env { position: fixed; left: max(16px, env(safe-area-inset-left)); top: max(16px, env(safe-area-inset-top)); z-index: 6;
  font: 13px -apple-system, system-ui, sans-serif; color: #1d1d1f; user-select: none; -webkit-user-select: none; }
.env button { font: inherit; color: inherit; background: none; border: 0; margin: 0; cursor: pointer; -webkit-tap-highlight-color: transparent; }
.env button:focus-visible { outline: 2px solid #0a84ff; outline-offset: 1px; }
.env .env-btn { position: relative; display: grid; justify-items: center; gap: 3px; min-width: 64px; padding: 9px 10px 7px; border-radius: 16px; overflow: hidden;
  background: rgba(255,255,255,.72); backdrop-filter: blur(14px) saturate(1.4); -webkit-backdrop-filter: blur(14px) saturate(1.4);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 6px 24px rgba(0,0,0,.12); transition: background .15s; }
.env-btn:hover { background: rgba(255,255,255,.86); }
.env[data-open] .env-btn { background: rgba(255,255,255,.92); }
.env-label { font-size: 11px; font-weight: 600; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.env-bar { position: absolute; left: 0; bottom: 0; height: 2px; width: 100%; background: #0a84ff;
  transform-origin: left; transform: scaleX(0); opacity: 0; transition: transform .2s, opacity .3s; }
.env[data-busy] .env-bar { opacity: 1; }
.env[data-busy] .env-btn { pointer-events: none; }

.env-pop { position: absolute; left: calc(100% + 10px); top: 0; transform: translate(-6px, 0) scale(.98); transform-origin: left center;
  min-width: 190px; box-sizing: border-box; padding: 6px; border-radius: 14px; opacity: 0; visibility: hidden;
  background: rgba(255,255,255,.82); backdrop-filter: blur(18px) saturate(1.4); -webkit-backdrop-filter: blur(18px) saturate(1.4);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 10px 32px rgba(0,0,0,.16);
  transition: opacity .18s, transform .22s cubic-bezier(.3,.7,.2,1), visibility 0s .22s; }
.env-pop[data-show] { opacity: 1; visibility: visible; transform: translate(0, 0) scale(1); transition: opacity .18s, transform .22s cubic-bezier(.3,.7,.2,1); }
.env-item { display: grid; grid-template-columns: 18px 1fr; align-items: center; gap: 8px; width: 100%; text-align: left;
  padding: 8px 12px 8px 8px; border-radius: 9px; white-space: nowrap; }
.env-item:hover, .env-item:focus-visible { background: rgba(0,0,0,.06); outline: none; }
.env-item b { font-weight: 600; }
.env-item small { display: block; font-size: 11px; color: #6e6e73; }
.env-item svg { visibility: hidden; color: #0a84ff; }
.env-item[aria-checked="true"] svg { visibility: visible; }
@media (prefers-reduced-motion: reduce) { .env *, .env-pop { transition: none !important; } }
`;

const ICON = '<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 9.2L10 3l7 6.2"/><path d="M4.8 8.2V16.5h10.4V8.2"/><path d="M8.3 16.5v-4.3h3.4v4.3"/></svg>';
const CHECK = '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8.5l3.2 3L13 4.5"/></svg>';

export type EnvironmentPicker = {
  /** Show `e` as the current environment. */
  setCurrent(e: Environment): void;
  /** Loading progress of the environment being loaded (0..1), or null when none is. */
  setProgress(p: number | null): void;
};

export function initEnvironmentPicker(environments: Environment[], initial: Environment, onPick: (e: Environment) => void): EnvironmentPicker {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);

  const root = document.createElement('nav');
  root.className = 'env';
  root.setAttribute('aria-label', 'Environment');
  root.innerHTML = `
    <div class="env-pop" role="menu" aria-label="Environments"></div>
    <button class="env-btn" type="button" aria-haspopup="menu" aria-expanded="false">
      ${ICON}<span class="env-label"></span><span class="env-bar"></span>
    </button>`;
  document.body.appendChild(root);

  const pop = root.querySelector('.env-pop') as HTMLDivElement;
  const button = root.querySelector('.env-btn') as HTMLButtonElement;
  const label = root.querySelector('.env-label') as HTMLSpanElement;
  const bar = root.querySelector('.env-bar') as HTMLSpanElement;
  let current = initial;

  function closePop() {
    pop.removeAttribute('data-show');
    root.removeAttribute('data-open');
    button.setAttribute('aria-expanded', 'false');
  }
  function openPop() {
    pop.replaceChildren(...environments.map((e) => {
      const b = document.createElement('button');
      b.className = 'env-item';
      b.type = 'button';
      b.setAttribute('role', 'menuitemradio');
      b.setAttribute('aria-checked', String(e === current));
      b.innerHTML = `${CHECK}<span><b></b><small></small></span>`;
      b.querySelector('b')!.textContent = e.name;
      b.querySelector('small')!.textContent = e.description;
      b.addEventListener('click', () => { closePop(); if (e !== current) onPick(e); });
      return b;
    }));
    pop.setAttribute('data-show', '');
    root.setAttribute('data-open', '');
    button.setAttribute('aria-expanded', 'true');
    (pop.querySelector('[aria-checked="true"]') as HTMLElement | null)?.focus({ preventScroll: true });
  }
  button.addEventListener('click', () => (root.hasAttribute('data-open') ? closePop() : openPop()));

  // Arrow keys move within the open list.
  pop.addEventListener('keydown', (e) => {
    const items = Array.from(pop.querySelectorAll<HTMLButtonElement>('.env-item'));
    const i = items.indexOf(document.activeElement as HTMLButtonElement);
    if (i < 0 || (e.key !== 'ArrowDown' && e.key !== 'ArrowUp')) return;
    e.preventDefault(); e.stopPropagation();
    items[(i + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length].focus();
  });
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && root.hasAttribute('data-open')) { closePop(); button.focus({ preventScroll: true }); }
  });
  document.addEventListener('pointerdown', (e) => { if (!root.contains(e.target as Node)) closePop(); }, true);

  const render = () => {
    label.textContent = current.name;
    button.setAttribute('aria-label', `Environment: ${current.name}. Choose environment`);
    button.title = `Environment: ${current.name}`;
  };
  render();

  return {
    setCurrent(e) { current = e; render(); },
    setProgress(p) {
      root.toggleAttribute('data-busy', p !== null);
      bar.style.transform = `scaleX(${p ?? 1})`;
      if (p === null) setTimeout(() => { if (!root.hasAttribute('data-busy')) bar.style.transform = 'scaleX(0)'; }, 300);
    },
  };
}
