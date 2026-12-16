// Machine switcher: a frosted capsule at the bottom of the page.
//
//     [ home ] [ iMac G3 ⌄ ] [ added buttons… ]
//
// Compact (setCompact, the default): only the machine button shows until the pointer comes over the capsule.
// The home button goes back to the landing page. The machine button opens a grid of every machine,
// grouped by family, a row each; picking one flies to it without reloading. While the next
// machine's model loads, a bar along the bottom of the capsule fills; if a Mac is running, the
// switcher asks before turning it off. The ← → keys still step through the machines.
import { FAMILIES, isListed, type Machine } from './machines';
import { platformBadges } from './platform';

const CSS = `
.ms { position: fixed; left: 50%; bottom: max(16px, env(safe-area-inset-bottom)); transform: translateX(-50%);
  z-index: 6; font: 13px -apple-system, system-ui, sans-serif; color: #1d1d1f; user-select: none; -webkit-user-select: none; max-width: calc(100vw - 24px); --ms-btn-w: 40px; }
.ms-bar { position: relative; isolation: isolate; display: flex; align-items: center; gap: 2px; padding: 5px; }
/* The frosted capsule, behind the buttons: its own layer, so the compact bar can grow it without moving them. */
.ms-bg { position: absolute; z-index: -1; top: 0; bottom: 0; left: 0; right: 0; border-radius: 16px; overflow: hidden;
  background: rgba(255,255,255,.72); backdrop-filter: blur(14px) saturate(1.4); -webkit-backdrop-filter: blur(14px) saturate(1.4);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 6px 24px rgba(0,0,0,.12); }
.ms [hidden] { display: none !important; }
.ms button { font: inherit; color: inherit; background: none; border: 0; margin: 0; cursor: pointer; -webkit-tap-highlight-color: transparent; }
.ms button:focus-visible { outline: 2px solid #0a84ff; outline-offset: 1px; }
.ms-home { width: var(--ms-btn-w); height: 44px; display: grid; place-items: center; border-radius: 11px; padding: 0; transition: background .15s; }
.ms-home:hover { background: rgba(0,0,0,.06); }
.ms-title { min-width: 190px; padding: 4px 12px 4px 14px; border-radius: 11px; display: flex; align-items: center; gap: 10px; text-align: left; transition: background .15s; }
.ms-title:hover, .ms[data-open] .ms-title { background: rgba(0,0,0,.06); }
.ms-text { display: grid; gap: 1px; flex: 1; }
.ms-name { font-weight: 600; font-size: 14px; letter-spacing: -.01em; }
.ms-sub { font-size: 12px; font-weight: 500; color: #3a3a3f; font-variant-numeric: tabular-nums; }
.ms-caret { opacity: .45; transition: transform .2s; }
.ms[data-open] .ms-caret { transform: rotate(180deg); }
.ms-progress { position: absolute; left: 0; bottom: 0; height: 2px; width: 100%; background: #0a84ff;
  transform-origin: left; transform: scaleX(0); opacity: 0; transition: transform .2s, opacity .3s; }
.ms[data-busy] .ms-progress { opacity: 1; }
.ms[data-busy] .ms-title, .ms[data-busy] .ms-home, .ms[data-busy] .ms-btn { pointer-events: none; }
.ms-btn { position: relative; overflow: hidden; width: var(--ms-btn-w); height: 44px; display: grid; place-items: center; border-radius: 11px; padding: 0; transition: background .15s; }
.ms-btn:hover, .ms-btn[aria-expanded="true"] { background: rgba(0,0,0,.06); }
.ms-item { display: flex; align-items: center; justify-content: space-between; gap: 16px; width: 100%; padding: 7px 10px; border-radius: 9px; text-align: left; white-space: nowrap; }
.ms-item:hover, .ms-item:focus-visible { background: rgba(0,0,0,.06); outline: none; }
.ms-item[aria-checked="true"]::after { content: ''; flex: none; width: 5px; height: 9px; margin-right: 2px; border: solid #0a84ff; border-width: 0 2px 2px 0; transform: translateY(-1px) rotate(45deg); }
.ms-item-text { display: grid; gap: 1px; }
.ms-item-text small { font-size: 11px; color: #6e6e73; }
.ms-item.indent { padding-left: 22px; }
@media (max-width: 480px) { .ms { --ms-btn-w: 36px; } .ms-title { min-width: 0; } }
/* Compact (default, where there is a pointer that hovers): only the machine button shows until the pointer is over
   the capsule, a menu of it is open, or the keyboard is in it; then the rest fade in either side and the frosted
   capsule grows out to hold them. It folds back after a short pause. Nothing is laid out again: every button keeps
   its place all along. The bar is shifted (--ms-shift) so the machine button sits mid-screen, and the capsule is
   inset (--ms-l, --ms-r) to just that button while folded; JS measures those. Each button slides in from the
   machine button's side (--ms-from) and fades in --ms-i steps after the one nearer it. */
@media (hover: hover) {
  .ms[data-compact] { --ms-ease: cubic-bezier(.32,.72,0,1); transform: translateX(calc(-50% + var(--ms-shift, 0px))); }
  .ms[data-compact] .ms-bar { pointer-events: none; }
  .ms[data-compact] :is(.ms-title, .ms-bg) { pointer-events: auto; }
  .ms[data-compact] .ms-bg { left: var(--ms-l, 0px); right: var(--ms-r, 0px);
    transition: left .36s var(--ms-ease) .25s, right .36s var(--ms-ease) .25s, background .2s; }
  /* (!important: liquid-glass.ts gives the bar's buttons a springy transition that way) */
  .ms[data-compact] :is(.ms-home, .ms-btn) { pointer-events: none; opacity: 0; transform: translateX(var(--ms-from, 0px)) scale(.86);
    transition: opacity .14s .25s, transform .3s var(--ms-ease) .25s, background .2s !important; }
  .ms[data-compact]:is(:hover, [data-menu], :has(:focus-visible)) .ms-bg { left: 0; right: 0;
    transition: left .46s var(--ms-ease), right .46s var(--ms-ease), background .2s; }
  .ms[data-compact]:is(:hover, [data-menu], :has(:focus-visible)) :is(.ms-home, .ms-btn) { pointer-events: auto; opacity: 1; transform: none;
    transition: opacity .26s calc(.04s + var(--ms-i, 0) * 32ms), transform .46s var(--ms-ease), background .2s !important; }
  .ms[data-compact]:is(:hover, [data-menu], :has(:focus-visible)) :is(.ms-home, .ms-btn):active { transform: scale(.93);
    transition: transform .1s, background .2s !important; }
}
@media (max-width: 360px) { .ms-title { min-width: 0; } }

.ms-pop { position: absolute; left: 50%; bottom: calc(100% + 10px); transform: translate(-50%, 6px) scale(.98); transform-origin: bottom center;
  width: min(760px, calc(100vw - 24px)); box-sizing: border-box; max-height: min(70vh, 560px); overflow-y: auto; box-sizing: border-box; padding: 10px; border-radius: 18px; opacity: 0; visibility: hidden;
  background: rgba(255,255,255,.84); backdrop-filter: blur(18px) saturate(1.4); -webkit-backdrop-filter: blur(18px) saturate(1.4);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 10px 32px rgba(0,0,0,.16);
  transition: opacity .18s, transform .22s cubic-bezier(.3,.7,.2,1), visibility 0s .22s; }
.ms-pop[role=alertdialog] { width: max-content; }
.ms-pop:has(> .ms-item) { width: min(240px, calc(100vw - 24px)); }
.ms-pop[data-show] { opacity: 1; visibility: visible; transform: translate(-50%, 0) scale(1); transition: opacity .18s, transform .22s cubic-bezier(.3,.7,.2,1); }
.ms-cols { column-width: 250px; column-gap: 16px; }
.ms-sec { break-inside: avoid; padding-bottom: 14px; }
.ms-fam { margin: 2px 4px 6px; font-size: 12px; font-weight: 500; color: #6e6e73; }
.ms-list { display: flex; flex-direction: column; border-radius: 14px; overflow: hidden; background: rgba(255,255,255,.78);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 2px 8px rgba(0,0,0,.05); }
.ms-row { position: relative; display: flex; align-items: center; gap: 10px; width: 100%; height: 42px; padding: 0 12px 0 14px; text-align: left; transition: background .15s; }
.ms-row + .ms-row::before { content: ''; position: absolute; top: 0; left: 14px; right: 0; border-top: .5px solid rgba(0,0,0,.12); }
.ms-row:hover, .ms-row:focus-visible { background: rgba(10,132,255,.1); outline: none; }
.ms-row:active { background: rgba(10,132,255,.18); }
.ms-row[aria-checked="true"] { background: rgba(10,132,255,.14); }
.ms-row-name { flex: 1; min-width: 0; font-weight: 500; font-size: 14px; letter-spacing: -.01em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ms-row-sub { font-size: 12.5px; color: #6e6e73; font-variant-numeric: tabular-nums; white-space: nowrap; }
.ms-row[aria-checked="true"] .ms-row-name { color: #0a64d8; }
.ms-sep { height: 1px; margin: 8px 4px 4px; background: rgba(0,0,0,.1); }
.ms-action { display: block; width: 100%; text-align: left; padding: 7px 10px; border-radius: 9px; white-space: nowrap; }
.ms-action:hover, .ms-action:focus-visible { background: rgba(0,0,0,.06); outline: none; }
.ms-confirm-back { position: fixed; inset: 0; z-index: 100; display: grid; place-items: center; padding: 16px; background: rgba(0,0,0,.25); }
.ms-confirm-back .ms-confirm { box-sizing: border-box; border-radius: 16px; background: rgba(255,255,255,.9); color: #1d1d1f; backdrop-filter: blur(18px) saturate(1.4); -webkit-backdrop-filter: blur(18px) saturate(1.4); box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 14px 40px rgba(0,0,0,.28); font: 13px/1.35 system-ui, sans-serif; }
.ms-confirm-back .ms-confirm button { border: 0; cursor: pointer; font: inherit; font-weight: 600; color: inherit; }
.ms-confirm-back .ms-confirm .yes { color: #fff; }
html[data-theme=dark] .ms-confirm-back .ms-confirm { background: rgba(40,40,46,.92); color: #f5f5f7; }
html[data-theme=dark] .ms-confirm .no { background: rgba(255,255,255,.12); }
.ms-confirm { white-space: normal; width: 250px; padding: 8px 8px 6px; text-align: center; }
.ms-confirm p { margin: 2px 4px 10px; line-height: 1.35; }
.ms-confirm div { display: flex; gap: 6px; }
.ms-confirm button { flex: 1; padding: 7px 0; border-radius: 8px; font-weight: 600; }
.ms-confirm .no { background: rgba(0,0,0,.07); }
.ms-confirm .yes { background: #0a84ff; color: #fff; }
/* Dark mode: light text on dark glass, the rows a step lighter than the panel. */
html[data-theme=dark] .ms { color: #f5f5f7; }
html[data-theme=dark] .ms-bg { background: rgba(34,34,40,.62); }
html[data-theme=dark] .ms-pop { background: rgba(30,30,36,.8); box-shadow: 0 1px 2px rgba(0,0,0,.3), 0 10px 32px rgba(0,0,0,.45); }
html[data-theme=dark] .ms-home:hover, html[data-theme=dark] .ms-title:hover, html[data-theme=dark] .ms[data-open] .ms-title,
html[data-theme=dark] .ms-btn:hover, html[data-theme=dark] .ms-btn[aria-expanded="true"] { background: rgba(255,255,255,.1); }
html[data-theme=dark] .ms-sub { color: #e2e2e8; }
html[data-theme=dark] .ms-name { color: #ffffff; }
html[data-theme=dark] .ms-fam, html[data-theme=dark] .ms-row-sub, html[data-theme=dark] .ms-item-text small { color: #a1a1a8; }
html[data-theme=dark] .ms-list { background: rgba(255,255,255,.07); box-shadow: 0 1px 2px rgba(0,0,0,.25); }
html[data-theme=dark] .ms-row + .ms-row::before { border-top-color: rgba(255,255,255,.14); }
html[data-theme=dark] .ms-row:hover, html[data-theme=dark] .ms-row:focus-visible, html[data-theme=dark] .ms-item:hover, html[data-theme=dark] .ms-item:focus-visible { background: rgba(10,132,255,.24); }
html[data-theme=dark] .ms-row[aria-checked="true"] { background: rgba(10,132,255,.3); }
html[data-theme=dark] .ms-row[aria-checked="true"] .ms-row-name { color: #7cc0ff; }
html[data-theme=dark] .ms-sep { background: rgba(255,255,255,.14); }
html[data-theme=dark] .ms-action:hover, html[data-theme=dark] .ms-action:focus-visible { background: rgba(255,255,255,.1); }
html[data-theme=dark] .ms-confirm .no { background: rgba(255,255,255,.12); color: inherit; }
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
   * Put another button in the capsule, after the buttons already added (the tour, accessories, environment and menu
   * buttons). Give it the class `ms-btn` for the home button's look. Off while a machine loads.
   */
  addButton(button: HTMLButtonElement): void;
  /**
   * Open the capsule's popover with `content` as a menu belonging to `owner` (a button added with addButton): it
   * closes as the machine grid does (Esc, a click elsewhere, opening the grid), and arrow keys move between its items.
   */
  openMenu(owner: HTMLButtonElement, content: HTMLElement[]): void;
  /** Redraw the current machine's name and detail (a custom PC renamed, or its parts changed). */
  refresh(): void;
  /** Close the popover, whoever's it is. */
  closeMenu(): void;
  /** The button whose menu is open (the machine button for the grid), or null. */
  readonly menuOwner: HTMLButtonElement | null;
  /** Compact: only the machine button shows until the pointer is over the capsule (on a device that can hover). */
  setCompact(on: boolean): void;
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
      <div class="ms-bg"><div class="ms-progress"></div></div>
      <button class="ms-home" aria-label="All machines (home)" title="Home">${HOME}</button>
      <button class="ms-title" aria-haspopup="menu" aria-expanded="false">
        <span class="ms-text"><span class="ms-name"></span><span class="ms-sub"></span></span>
        ${CARET}
      </button>
    </div>`;
  document.body.appendChild(root);

  const pop = root.querySelector('.ms-pop') as HTMLDivElement;
  const bar = root.querySelector('.ms-bar') as HTMLDivElement;
  const title = root.querySelector('.ms-title') as HTMLButtonElement;
  const nameEl = root.querySelector('.ms-name') as HTMLSpanElement;
  const subEl = root.querySelector('.ms-sub') as HTMLSpanElement;
  const progress = root.querySelector('.ms-progress') as HTMLDivElement;
  root.querySelector('.ms-home')!.addEventListener('click', () => { closePop(); onHome(); });

  let current = initial;
  let lastAdded: HTMLButtonElement | null = null;   // the last button put in the capsule (addButton)
  // (Worked out each time: saved custom PCs come and go in `machines` while the page is open.)
  const ordered = () => FAMILIES.flatMap((f) => machines.filter((m) => m.family === f.id && isListed(m)));

  // ← → step through the machines (unless typing, or the Mac has the keyboard: capture.ts swallows
  // keys in the capture phase then, so they never reach this listener).
  window.addEventListener('keydown', (e) => {
    if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || root.hasAttribute('data-busy')) return;
    if (e.target instanceof HTMLElement && e.target.closest('input, textarea, select, [contenteditable]')) return;
    if (e.key === 'Escape') { closePop(); return; }
    const d = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0;
    const list = ordered();
    const to = d && list[list.indexOf(current) + d];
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
      root.setAttribute('data-menu', '');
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
    root.removeAttribute('data-menu');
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
    if (e.target instanceof HTMLInputElement) { e.stopPropagation(); return; }   // a slider or text box uses the arrows itself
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
    // Like the landing page: a column per family, each a rounded list of rows (icon, name, year), oldest first.
    const cols = document.createElement('div');
    cols.className = 'ms-cols';
    for (const f of FAMILIES) {
      const list = machines.filter((m) => m.family === f.id && isListed(m)).sort((a, b) => (a.year ?? Infinity) - (b.year ?? Infinity));
      if (!list.length) continue;
      const sec = document.createElement('section');
      sec.className = 'ms-sec';
      const h = document.createElement('div');
      h.className = 'ms-fam';
      h.textContent = f.name;
      const grid = document.createElement('div');
      grid.className = 'ms-list';
      for (const m of list) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'ms-row';
        b.setAttribute('role', 'menuitemradio');
        b.setAttribute('aria-checked', String(m === current));
        b.innerHTML = `<span class="ms-row-name"></span><span class="ms-row-sub"></span>`;
        b.querySelector('.ms-row-name')!.textContent = m.name;
        b.querySelector('.ms-row-sub')!.textContent = m.year ? String(m.year) : m.build ? m.os : '';
        const badges = platformBadges(m);
        if (badges) b.querySelector('.ms-row-sub')!.before(badges);
        b.addEventListener('click', () => { closePop(); if (m !== current) onPick(m); });
        grid.appendChild(b);
      }
      sec.append(h, grid);
      cols.appendChild(sec);
    }
    content.push(cols);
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

  // ---- Compact bar (CSS above): where the machine button sits, and where each other button comes in from ----------
  function measure() {
    const pad = parseFloat(getComputedStyle(bar).paddingLeft) || 0;
    const bw = bar.offsetWidth, tl = title.offsetLeft, tw = title.offsetWidth;
    root.style.setProperty('--ms-shift', `${bw / 2 - (tl + tw / 2)}px`);
    root.style.setProperty('--ms-l', `${tl - pad}px`);
    root.style.setProperty('--ms-r', `${bw - tl - tw - pad}px`);
    const kids = Array.from(bar.children);
    const at = kids.indexOf(title);
    const btns = kids.filter((el): el is HTMLElement => el instanceof HTMLButtonElement && el !== title && !el.hidden);
    const left = btns.filter((el) => kids.indexOf(el) < at).reverse();
    const right = btns.filter((el) => kids.indexOf(el) > at);
    left.forEach((el, i) => { el.style.setProperty('--ms-i', String(i)); el.style.setProperty('--ms-from', '10px'); });
    right.forEach((el, i) => { el.style.setProperty('--ms-i', String(i)); el.style.setProperty('--ms-from', '-10px'); });
  }
  // Buttons come and go (hidden per machine), and the name changes width: measure again whenever the bar resizes.
  new ResizeObserver(measure).observe(bar);
  new ResizeObserver(measure).observe(title);

  // ---- Current machine -------------------------------------------------------------------------
  function render() {
    nameEl.textContent = current.name;
    const detail = current.year ? String(current.year) : '';
    subEl.textContent = detail;
    const badges = platformBadges(current);
    if (badges) subEl.append(badges);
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
      // A modal over everything (the media panel and landing page sit above the capsule's popovers): Esc or a click outside cancels.
      return new Promise((resolve) => {
        const back = document.createElement('div');
        back.className = 'ms-confirm-back';
        const box = document.createElement('div');
        box.className = 'ms-confirm';
        box.setAttribute('role', 'alertdialog');
        box.setAttribute('aria-modal', 'true');
        box.innerHTML = '<p></p><div><button class="no">Cancel</button><button class="yes"></button></div>';
        box.querySelector('p')!.textContent = message;
        box.querySelector('.yes')!.textContent = action;
        back.append(box);
        const done = (ok: boolean) => { removeEventListener('keydown', onKey, true); back.remove(); resolve(ok); };
        const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done(false); } };
        addEventListener('keydown', onKey, true);
        box.querySelector('.no')!.addEventListener('click', () => done(false));
        box.querySelector('.yes')!.addEventListener('click', () => done(true));
        back.addEventListener('pointerdown', (e) => { if (e.target === back) done(false); });
        document.body.append(back);
        (box.querySelector('.yes') as HTMLButtonElement).focus();
      });
    },
    addButton(button) {
      (lastAdded ?? title).after(button);
      lastAdded = button;
    },
    openMenu(by, content) {
      closePop();
      openPop(content, true, by);
    },
    refresh: render,
    closeMenu: closePop,
    get menuOwner() { return owner; },
    setCompact(on) { root.toggleAttribute('data-compact', on); if (on) measure(); },
  };
}
