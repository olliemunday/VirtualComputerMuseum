// Environment picker: a button in the bottom capsule (switcher.ts), beside the machine name. It opens the
// list of environments (environments.ts) as the capsule's popover, the same as the machine grid and the menu.
//
//     [ home ] [ icon  iMac G3 ⌄ ] [ tour ] [ accessories ] [ environment ] [ menu ]
//
// While an environment loads the button shows a busy bar; Esc or a click elsewhere closes the list.
import type { Environment } from './environments';
import type { Switcher } from './switcher';

const CSS = `
.env-btn { position: relative; }
.env-btn[data-busy] { pointer-events: none; }
.env-bar { position: absolute; left: 0; bottom: 0; height: 2px; width: 100%; background: #0a84ff;
  transform-origin: left; transform: scaleX(0); opacity: 0; transition: transform .2s, opacity .3s; }
.env-btn[data-busy] .env-bar { opacity: 1; }
@media (prefers-reduced-motion: reduce) { .env-bar { transition: none !important; } }
`;

// A picture frame with a sun and hills: a place to stand in, not a house.
const ICON = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="9.5" r="1.8"/><path d="M3 16l5.5-4.5 4 3.2 2.5-2 6 5"/></svg>';

export type EnvironmentPicker = {
  /** Show `e` as the current environment. */
  setCurrent(e: Environment): void;
  /** Loading progress of the environment being loaded (0..1), or null when none is. */
  setProgress(p: number | null): void;
};

export function initEnvironmentPicker(switcher: Switcher, environments: Environment[], initial: Environment, onPick: (e: Environment) => void): EnvironmentPicker {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);

  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'ms-btn env-btn';
  button.setAttribute('aria-haspopup', 'menu');
  button.setAttribute('aria-expanded', 'false');
  button.innerHTML = `${ICON}<span class="env-bar"></span>`;
  const bar = button.querySelector('.env-bar') as HTMLSpanElement;
  let current = initial;

  function openPop() {
    switcher.openMenu(button, environments.map((e) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'ms-item';
      b.setAttribute('role', 'menuitemradio');
      b.setAttribute('aria-checked', String(e === current));
      b.innerHTML = '<span class="ms-item-text"><b></b><small></small></span>';
      b.querySelector('b')!.textContent = e.name;
      b.querySelector('small')!.textContent = e.description;
      b.addEventListener('click', () => { switcher.closeMenu(); if (e !== current) onPick(e); });
      return b;
    }));
  }
  button.addEventListener('click', () => { if (switcher.menuOwner === button) switcher.closeMenu(); else openPop(); });

  const render = () => {
    button.setAttribute('aria-label', `Environment: ${current.name}. Choose environment`);
    button.title = `Environment: ${current.name}`;
  };
  render();
  switcher.addButton(button);

  return {
    setCurrent(e) { current = e; render(); },
    setProgress(p) {
      button.toggleAttribute('data-busy', p !== null);
      bar.style.transform = `scaleX(${p ?? 1})`;
      if (p === null) setTimeout(() => { if (!button.hasAttribute('data-busy')) bar.style.transform = 'scaleX(0)'; }, 300);
    },
  };
}
