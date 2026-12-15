// The Objects button in the bottom capsule (beside the machine button): it opens the library, whose Objects view has a
// tile per package. Its "+" puts a new copy in the user's hand to put down on the table (any number of copies, each
// with its own disks and state). Pack away and Remove live on the object itself (right-click it).
// The menu is the capsule's own popover (switcher.ts openMenu), so it looks, closes and takes the keyboard focus as the machine grid does.
import type { Switcher } from './switcher';
import type { Accessories } from './accessories';
import { initMediaDebug, openMediaPanel, setObjectsView } from './media/panel';
import type { Packages } from './package/registry';
import { packagesView } from './package/panel';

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
.ms-media { display: block; margin: 8px auto 0; padding: 4px 10px; border-radius: 8px; font-size: 12px; font-weight: 600; color: #0a64d8; background: none; }
.ms-media:hover { background: rgba(10,132,255,.1); }
html[data-theme=dark] .ms-media { color: #5eb0ff; }
`;

/** A parcel: the Accessories button's icon (as the home button's, 16 grid). */
const ICON = '<svg width="18" height="18" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 1.8l5.6 2.8v6.8L8 14.2l-5.6-2.8V4.6z"/><path d="M2.4 4.6L8 7.4l5.6-2.8M8 7.4v6.8M5.2 3.2l5.6 2.8"/></svg>';

export function initAccessoriesMenu(switcher: Switcher, accessories: Accessories, packages?: Packages, parseGlb?: (bytes: ArrayBuffer) => Promise<import('three').Object3D>): void {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);

  const button = document.createElement('button');
  button.className = 'ms-btn ms-acc';
  button.type = 'button';
  button.title = 'Library';
  button.setAttribute('aria-label', 'Library');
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

  if (packages) {
    setObjectsView(() => packagesView(packages, (id) => {
      document.querySelector<HTMLElement>('.mp-card .yes')?.click();   // Done: close the library
      // Each pick puts a new copy in the hand (its own disks and state); say why when it cannot.
      if (!accessories.ready) { accessories.notice('Choose a machine first: objects go on its table.'); return; }
      void accessories.spawn(`pkg:${id}`, { hand: true }).then((ok) => { if (!ok) accessories.notice('Could not add that object (see the console).', 5000); });
    }, parseGlb));
  }
  initMediaDebug();

  button.addEventListener('click', () => { switcher.closeMenu(); void openMediaPanel(); });
}
