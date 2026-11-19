// The Accessories button in the bottom capsule (beside the machine button) and its menu: a tile per accessory
// (accessories.ts), checked while it is on the table. Picking a tile puts it in the user's hand to put down on the
// table, or takes it away again; below the tiles, each one on the table has its own actions (Pack away) and Remove.
// The menu is the capsule's own popover (switcher.ts openMenu), so it looks, closes and takes the keyboard focus as the machine grid does.
import type { Switcher } from './switcher';
import { ACCESSORIES, accessoryIcon, type Accessories } from './accessories';

const CSS = `
html[data-theme=dark] .ms-btn:hover, html[data-theme=dark] .ms-btn[aria-expanded="true"] { background: rgba(255,255,255,.1); }
/* The liquid glass look (liquid-glass.ts), as on the home button. */
.ms-btn:hover, .ms-btn[aria-expanded="true"] { background: rgba(255,255,255,.3) !important; box-shadow: inset 0 0 0 .5px rgba(255,255,255,.5) !important; }
html[data-theme=dark] .ms-btn:hover, html[data-theme=dark] .ms-btn[aria-expanded="true"] { background: rgba(255,255,255,.14) !important; box-shadow: inset 0 0 0 .5px rgba(255,255,255,.18) !important; }
.ms-btn { transition: transform .45s cubic-bezier(.34,1.8,.5,1), background .2s !important; }
.ms-btn:active { transform: scale(.93); transition-duration: .1s !important; }
.ms-acc-badge { position: absolute; top: 7px; right: 6px; width: 7px; height: 7px; border-radius: 50%; background: #0a84ff; box-shadow: 0 0 0 1.5px rgba(255,255,255,.8); }
.ms-btn { position: relative; }
.ms-acc-empty { margin: 2px 4px 6px; font-size: 12px; color: #6e6e73; }
html[data-theme=dark] .ms-acc-empty { color: #98989f; }
@media (prefers-reduced-motion: reduce) { .ms-btn { transition: none !important; } }
`;

/** A parcel: the Accessories button's icon (as the home button's, 16 grid). */
const ICON = '<svg width="18" height="18" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 1.8l5.6 2.8v6.8L8 14.2l-5.6-2.8V4.6z"/><path d="M2.4 4.6L8 7.4l5.6-2.8M8 7.4v6.8M5.2 3.2l5.6 2.8"/></svg>';

export function initAccessoriesMenu(switcher: Switcher, accessories: Accessories): void {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);

  const button = document.createElement('button');
  button.className = 'ms-btn ms-acc';
  button.type = 'button';
  button.title = 'Accessories';
  button.setAttribute('aria-label', 'Accessories');
  button.setAttribute('aria-haspopup', 'menu');
  button.setAttribute('aria-expanded', 'false');
  button.innerHTML = `${ICON}<span class="ms-acc-badge" hidden></span>`;
  switcher.addButton(button);
  const badge = button.querySelector('.ms-acc-badge') as HTMLSpanElement;
  // A dot on the button while something is on the table.
  accessories.onChange(() => { badge.hidden = !accessories.list.length; });

  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text = '') => {
    const e = document.createElement(tag);
    e.className = className;
    if (text) e.textContent = text;
    return e;
  };

  function content(): HTMLElement[] {
    const out: HTMLElement[] = [el('div', 'ms-fam', 'Accessories')];
    if (!accessories.ready) out.push(el('p', 'ms-acc-empty', 'Choose a machine first.'));
    const grid = el('div', 'ms-grid');
    for (const a of ACCESSORIES) {
      const on = accessories.has(a.id);
      const b = el('button', 'ms-tile');
      b.type = 'button';
      b.setAttribute('role', 'menuitemcheckbox');
      b.setAttribute('aria-checked', String(on));
      b.title = on ? `Take ${a.name} off the table` : `Put ${a.name} on the table`;
      b.innerHTML = `<span class="ico">${accessoryIcon(a, 30)}</span><b></b><small></small>`;
      b.querySelector('b')!.textContent = a.name;
      b.querySelector('small')!.textContent = on ? 'On the table' : a.description;
      b.disabled = !accessories.ready;
      b.addEventListener('click', () => {
        switcher.closeMenu();
        if (accessories.has(a.id)) accessories.remove(a.id);
        else void accessories.spawn(a.id, { hand: true });   // in the user's hand, to put down where they click
      });
      grid.appendChild(b);
    }
    out.push(grid);
    const actions: HTMLButtonElement[] = [];
    const action = (label: string, run: () => void) => {
      const b = el('button', 'ms-action', label);
      b.type = 'button';
      b.setAttribute('role', 'menuitem');
      b.addEventListener('click', () => { switcher.closeMenu(); run(); });
      actions.push(b);
    };
    for (const { def, instance } of accessories.list) {
      for (const act of instance.actions()) action(act.label, act.run);
      action(`Remove ${def.name}`, () => accessories.remove(def.id));
    }
    if (accessories.list.length > 1) action('Clear accessories', () => accessories.clear());
    if (actions.length) out.push(el('div', 'ms-sep'), ...actions);
    return out;
  }

  button.addEventListener('click', () => {
    if (switcher.menuOwner === button) { switcher.closeMenu(); return; }
    switcher.openMenu(button, content());
  });
}
