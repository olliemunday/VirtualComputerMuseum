// Machine switcher: a frosted capsule at the bottom of the page.
//
//     [ home ] [ icon  iMac G3 ⌄ ]
//
// The home button goes back to the landing page. The machine button opens a grid of every machine,
// grouped by family, each an icon tile; picking one flies to it without reloading. While the next
// machine's model loads, a bar along the bottom of the capsule fills; if a Mac is running, the
// switcher asks before turning it off. The ← → keys still step through the machines.
import { FAMILIES, type Machine } from './machines';
import { machineIcon } from './icons';

const CSS = `
.ms { position: fixed; left: 50%; bottom: max(16px, env(safe-area-inset-bottom)); transform: translateX(-50%);
  z-index: 6; font: 13px -apple-system, system-ui, sans-serif; color: #1d1d1f; user-select: none; -webkit-user-select: none; max-width: calc(100vw - 24px); }
.ms-bar { position: relative; display: flex; align-items: center; gap: 2px; padding: 5px; border-radius: 16px;
  background: rgba(255,255,255,.72); backdrop-filter: blur(14px) saturate(1.4); -webkit-backdrop-filter: blur(14px) saturate(1.4);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 6px 24px rgba(0,0,0,.12); overflow: hidden; }
.ms [hidden] { display: none !important; }
.ms button { font: inherit; color: inherit; background: none; border: 0; margin: 0; cursor: pointer; -webkit-tap-highlight-color: transparent; }
.ms button:focus-visible { outline: 2px solid #0a84ff; outline-offset: 1px; }
.ms-home { width: 40px; height: 44px; display: grid; place-items: center; border-radius: 11px; padding: 0; transition: background .15s; }
.ms-home:hover { background: rgba(0,0,0,.06); }
.ms-title { min-width: 190px; padding: 4px 12px 4px 6px; border-radius: 11px; display: flex; align-items: center; gap: 10px; text-align: left; transition: background .15s; }
.ms-title:hover, .ms[data-open] .ms-title { background: rgba(0,0,0,.06); }
.ms-cur { display: grid; place-items: center; width: 36px; height: 36px; border-radius: 10px; color: #3a3a3f; background: linear-gradient(160deg, #f6f7f9, #e3e5ea); flex: none; }
.ms-text { display: grid; gap: 1px; flex: 1; }
.ms-name { font-weight: 600; font-size: 14px; letter-spacing: -.01em; }
.ms-sub { font-size: 11px; color: #6e6e73; }
.ms-caret { opacity: .45; transition: transform .2s; }
.ms[data-open] .ms-caret { transform: rotate(180deg); }
.ms-progress { position: absolute; left: 0; bottom: 0; height: 2px; width: 100%; background: #0a84ff;
  transform-origin: left; transform: scaleX(0); opacity: 0; transition: transform .2s, opacity .3s; }
.ms[data-busy] .ms-progress { opacity: 1; }
.ms[data-busy] .ms-title, .ms[data-busy] .ms-home, .ms[data-busy] .ms-btn { pointer-events: none; }
.ms-btn { width: 40px; height: 44px; display: grid; place-items: center; border-radius: 11px; padding: 0; transition: background .15s; }
.ms-btn:hover, .ms-btn[aria-expanded="true"] { background: rgba(0,0,0,.06); }
@media (max-width: 360px) { .ms-title { min-width: 0; } }

.ms-pop { position: absolute; left: 50%; bottom: calc(100% + 10px); transform: translate(-50%, 6px) scale(.98); transform-origin: bottom center;
  width: min(480px, calc(100vw - 24px)); box-sizing: border-box; max-height: min(70vh, 560px); overflow-y: auto; box-sizing: border-box; padding: 10px; border-radius: 18px; opacity: 0; visibility: hidden;
  background: rgba(255,255,255,.84); backdrop-filter: blur(18px) saturate(1.4); -webkit-backdrop-filter: blur(18px) saturate(1.4);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 10px 32px rgba(0,0,0,.16);
  transition: opacity .18s, transform .22s cubic-bezier(.3,.7,.2,1), visibility 0s .22s; }
.ms-pop[role=alertdialog] { width: max-content; }
.ms-pop[data-show] { opacity: 1; visibility: visible; transform: translate(-50%, 0) scale(1); transition: opacity .18s, transform .22s cubic-bezier(.3,.7,.2,1); }
.ms-fam { margin: 8px 4px 6px; font-size: 11px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: #6e6e73; }
.ms-fam:first-child { margin-top: 0; }
.ms-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(88px, 1fr)); gap: 6px; }
.ms-tile { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 10px 4px 8px; border-radius: 13px; text-align: center; transition: background .15s, transform .15s; }
.ms-tile .ico { display: grid; place-items: center; width: 52px; height: 52px; margin-bottom: 4px; border-radius: 15px; color: #3a3a3f;
  background: linear-gradient(160deg, #f6f7f9, #e3e5ea); box-shadow: inset 0 0 0 .5px rgba(0,0,0,.06); transition: color .15s, background .15s; }
.ms-tile b { font-weight: 600; font-size: 12px; line-height: 1.2; }
.ms-tile small { font-size: 10.5px; color: #8e8e93; }
.ms-tile:hover, .ms-tile:focus-visible { background: rgba(0,0,0,.05); outline: none; }
.ms-tile:active { transform: scale(.96); }
.ms-tile[aria-checked="true"] { background: rgba(10,132,255,.1); }
.ms-tile[aria-checked="true"] .ico { color: #fff; background: linear-gradient(160deg, #3b9bff, #0a64d8); }
.ms-sep { height: 1px; margin: 8px 4px 4px; background: rgba(0,0,0,.1); }
.ms-action { display: block; width: 100%; text-align: left; padding: 7px 10px; border-radius: 9px; white-space: nowrap; }
.ms-action:hover, .ms-action:focus-visible { background: rgba(0,0,0,.06); outline: none; }
.ms-confirm { white-space: normal; width: 250px; padding: 8px 8px 6px; text-align: center; }
.ms-confirm p { margin: 2px 4px 10px; line-height: 1.35; }
.ms-confirm div { display: flex; gap: 6px; }
.ms-confirm button { flex: 1; padding: 7px 0; border-radius: 8px; font-weight: 600; }
.ms-confirm .no { background: rgba(0,0,0,.07); }
.ms-confirm .yes { background: #0a84ff; color: #fff; }
@media (prefers-reduced-motion: reduce) { .ms *, .ms-pop { transition: none !important; } }
`;

const HOME = '<svg width="18" height="18" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 7.5L8 2.5l6 5M3.5 6.5v7h3.2v-4h2.6v4h3.2v-7"/></svg>';
const CARET = '<svg class="ms-caret" width="12" height="12" viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 6.2L5 3.8l2.5 2.4"/></svg>';

export type Switcher = {
  /** Show `m` as the current machine; `dir` (+1 next, -1 previous) sets which way the name slides. */
  setCurrent(m: Machine, dir: number): void;
  /** Loading progress of the next machine (0..1), or null when no switch is under way. */
  setProgress(p: number | null): void;
  /** Ask before switching away (a Mac is running). Resolves true to go ahead. */
  confirm(message: string, action: string): Promise<boolean>;
  /**
   * Put another button in the capsule, after the machine button (the accessories menu, accessories-menu.ts). Give
   * it the class `ms-btn` for the home button's look. Off while a machine loads.
   */
  addButton(button: HTMLButtonElement): void;
  /**
   * Open the capsule's popover with `content` as a menu belonging to `owner` (a button added with addButton): it
   * closes as the machine grid does (Esc, a click elsewhere, opening the grid), and arrow keys move between its items.
   */
  openMenu(owner: HTMLButtonElement, content: HTMLElement[]): void;
  /** Close the popover, whoever's it is. */
  closeMenu(): void;
  /** The button whose menu is open (the machine button for the grid), or null. */
  readonly menuOwner: HTMLButtonElement | null;
};

/** An entry below the machines in the list; it acts on the current machine. */
export type SwitcherAction = { label: (m: Machine) => string; onClick: (m: Machine) => void; /** Only offered when this is true for the current machine; default: always. */ enabled?: (m: Machine) => boolean };

export function initSwitcher(machines: Machine[], initial: Machine, onPick: (m: Machine) => void, onHome: () => void, actions: SwitcherAction[] = []): Switcher {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);

  const root = document.createElement('nav');
  root.className = 'ms';
  root.setAttribute('aria-label', 'Machine');
  root.innerHTML = `
    <div class="ms-pop" role="menu" aria-label="Machines"></div>
    <div class="ms-bar">
      <button class="ms-home" aria-label="All machines (home)" title="Home">${HOME}</button>
      <button class="ms-title" aria-haspopup="menu" aria-expanded="false">
        <span class="ms-cur"></span>
        <span class="ms-text"><span class="ms-name"></span><span class="ms-sub"></span></span>
        ${CARET}
      </button>
      <div class="ms-progress"></div>
    </div>`;
  document.body.appendChild(root);

  const pop = root.querySelector('.ms-pop') as HTMLDivElement;
  const title = root.querySelector('.ms-title') as HTMLButtonElement;
  const curIcon = root.querySelector('.ms-cur') as HTMLSpanElement;
  const nameEl = root.querySelector('.ms-name') as HTMLSpanElement;
  const subEl = root.querySelector('.ms-sub') as HTMLSpanElement;
  const progress = root.querySelector('.ms-progress') as HTMLDivElement;
  root.querySelector('.ms-home')!.addEventListener('click', () => { closePop(); onHome(); });

  let current = initial;
  const ordered = FAMILIES.flatMap((f) => machines.filter((m) => m.family === f.id));

  // ← → step through the machines (unless typing, or the Mac has the keyboard: capture.ts swallows
  // keys in the capture phase then, so they never reach this listener).
  window.addEventListener('keydown', (e) => {
    if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || root.hasAttribute('data-busy')) return;
    if (e.target instanceof HTMLElement && e.target.closest('input, textarea, select, [contenteditable]')) return;
    if (e.key === 'Escape') { closePop(); return; }
    const d = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0;
    const to = d && ordered[ordered.indexOf(current) + d];
    if (to) onPick(to);
  });

  // ---- Popover: the grid of machines, or a confirmation -------------------------------------
  let resolveConfirm: ((ok: boolean) => void) | null = null;
  /** The button whose menu the popover shows (the machine button, or one added with addButton). */
  let owner: HTMLButtonElement | null = null;
  function openPop(content: HTMLElement[], isMenu: boolean, by: HTMLButtonElement = title) {
    pop.replaceChildren(...content);
    pop.setAttribute('role', isMenu ? 'menu' : 'alertdialog');
    pop.setAttribute('data-show', '');
    if (isMenu) {
      owner = by;
      if (by === title) root.setAttribute('data-open', '');
      by.setAttribute('aria-expanded', 'true');
    }
    // (An added button's menu may have nothing checked: its first item then.)
    const focus = pop.querySelector('[aria-checked="true"], .yes') ?? (by !== title ? pop.querySelector('[role^="menuitem"]') : null);
    (focus as HTMLElement | null)?.focus({ preventScroll: true });
  }
  function closePop() {
    if (!pop.hasAttribute('data-show')) return;
    pop.removeAttribute('data-show');
    root.removeAttribute('data-open');
    title.setAttribute('aria-expanded', 'false');
    owner?.setAttribute('aria-expanded', 'false');
    owner = null;
    resolveConfirm?.(false);
    resolveConfirm = null;
  }
  // In an added button's menu, arrow keys move between its items (and do not switch machines); Esc gives the
  // focus back to the button.
  pop.addEventListener('keydown', (e) => {
    if (!owner || owner === title) return;
    if (e.key === 'Escape') { const o = owner; closePop(); o.focus({ preventScroll: true }); e.stopPropagation(); return; }
    const d = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0;
    if (!d) return;
    const items = Array.from(pop.querySelectorAll<HTMLElement>('[role^="menuitem"]'));
    const i = items.indexOf(document.activeElement as HTMLElement);
    e.preventDefault(); e.stopPropagation();
    items[i < 0 ? 0 : (i + d + items.length) % items.length]?.focus({ preventScroll: true });
  });
  title.addEventListener('click', () => {
    if (owner === title) { closePop(); return; }
    closePop();
    const content: HTMLElement[] = [];
    for (const f of FAMILIES) {
      const list = machines.filter((m) => m.family === f.id);
      if (!list.length) continue;
      const h = document.createElement('div');
      h.className = 'ms-fam';
      h.textContent = f.name;
      const grid = document.createElement('div');
      grid.className = 'ms-grid';
      for (const m of list) {
        const b = document.createElement('button');
        b.className = 'ms-tile';
        b.setAttribute('role', 'menuitemradio');
        b.setAttribute('aria-checked', String(m === current));
        b.innerHTML = `<span class="ico">${machineIcon(m.id, 30)}</span><b></b><small></small>`;
        b.querySelector('b')!.textContent = m.name;
        b.querySelector('small')!.textContent = m.year ? String(m.year) : '';
        b.addEventListener('click', () => { closePop(); if (m !== current) onPick(m); });
        grid.appendChild(b);
      }
      content.push(h, grid);
    }
    const acts = actions.filter((a) => a.enabled?.(current) ?? true);
    if (acts.length) content.push(Object.assign(document.createElement('div'), { className: 'ms-sep' }));
    for (const a of acts) {
      const b = document.createElement('button');
      b.className = 'ms-action';
      b.setAttribute('role', 'menuitem');
      b.textContent = a.label(current);
      b.addEventListener('click', () => { closePop(); a.onClick(current); });
      content.push(b);
    }
    openPop(content, true);
  });
  document.addEventListener('pointerdown', (e) => { if (!root.contains(e.target as Node)) closePop(); }, true);

  // ---- Current machine -------------------------------------------------------------------------
  function render() {
    nameEl.textContent = current.name;
    const detail = [current.os, current.year].filter(Boolean).join(' · ');
    subEl.textContent = detail;
    curIcon.innerHTML = machineIcon(current.id, 24);
    title.setAttribute('aria-label', `${current.name}, ${detail}. Choose machine`);
  }
  render();

  return {
    setCurrent(m) {
      if (m === current) return;
      current = m;
      render();
    },
    setProgress(p) {
      root.toggleAttribute('data-busy', p !== null);
      progress.style.transform = `scaleX(${p ?? 1})`;
      if (p === null) setTimeout(() => { if (!root.hasAttribute('data-busy')) progress.style.transform = 'scaleX(0)'; }, 300);
    },
    confirm(message, action) {
      closePop();
      return new Promise((resolve) => {
        const box = document.createElement('div');
        box.className = 'ms-confirm';
        box.innerHTML = '<p></p><div><button class="no">Cancel</button><button class="yes"></button></div>';
        box.querySelector('p')!.textContent = message;
        box.querySelector('.yes')!.textContent = action;
        box.querySelector('.no')!.addEventListener('click', () => closePop());
        box.querySelector('.yes')!.addEventListener('click', () => { resolveConfirm = null; closePop(); resolve(true); });
        resolveConfirm = resolve;
        openPop([box], false);
      });
    },
    addButton(button) {
      title.after(button);
    },
    openMenu(by, content) {
      closePop();
      openPop(content, true, by);
    },
    closeMenu: closePop,
    get menuOwner() { return owner; },
  };
}
