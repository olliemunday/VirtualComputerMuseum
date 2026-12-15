// Settings menu: the cog in the bottom capsule (switcher.ts) opens a panel with a tab per section.
//
//     ┌ Machine ┐  ┌ Graphics ──────────────┐
//     │ View    │  │ Anti-aliasing      ●   │
//     │ Look    │  ├ Render scale ──────────┤
//     │ Sound   │  │ Default            ✓   │
//     │ Data    │  │ 1x                 ○   │
//                  └────────────────────────┘
//
// To add a setting, call `item` with the section (and optionally a titled group) it belongs to. To add a section,
// give it an entry in SECTIONS (its tab order and icon); a section no entry names still works, after the others.
// A section, or a group, with nothing visible is hidden, so machine-specific items can come and go.
import type { Switcher } from './switcher';

const ICON_ATTRS = 'width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"';
const SECTIONS: Record<string, { label: string; icon: string }> = {
  machine: { label: 'Machine', icon: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>' },
  view: { label: 'View', icon: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>' },
  appearance: { label: 'Appearance', icon: '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/>' },
  graphics: { label: 'Graphics', icon: '<rect x="4" y="6" width="16" height="12" rx="1.5"/><path d="M8 10h3v4H8zM14 10h2M14 14h2"/>' },
  sound: { label: 'Sound', icon: '<path d="M4 9v6h4l5 4V5L8 9H4z"/><path d="M16.5 8.5a5 5 0 0 1 0 7"/>' },
  network: { label: 'Network', icon: '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>' },
  data: { label: 'Data', icon: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>' },
};
const TAB_KEY = 'imac-settings-tab';

const CSS = `
.ms-pop:has(> .ms-set) { width: min(560px, calc(100vw - 24px)); }
.ms-set { display: grid; grid-template-columns: 148px minmax(0, 1fr); gap: 14px; height: 400px; }
.ms-set-nav { display: flex; flex-direction: column; gap: 2px; align-self: start; }
.set-tab { display: flex; align-items: center; gap: 10px; padding: 9px 10px; border-radius: 10px; font-weight: 500; font-size: 14px; text-align: left; white-space: nowrap; transition: background .15s; }
.set-tab svg { flex: none; opacity: .8; }
.set-tab:hover { background: rgba(0,0,0,.06); }
.set-tab[aria-selected="true"] { background: rgba(10,132,255,.14); color: #0a64d8; }
.ms-set-body { min-width: 0; overflow-y: auto; }
.ms-set-group { margin-bottom: 14px; }
.ms-set-group:last-child { margin-bottom: 0; }
.set-row { position: relative; display: flex; align-items: center; justify-content: space-between; gap: 12px; width: 100%; min-height: 42px; padding: 0 12px; text-align: left; transition: background .15s; }
.set-row:not([hidden]) ~ .set-row:not([hidden])::before { content: ''; position: absolute; top: 0; left: 12px; right: 0; border-top: .5px solid rgba(0,0,0,.12); }
.set-row:hover, .set-row:focus-visible { background: rgba(10,132,255,.1); }
.set-field { cursor: text; }
.set-field input { flex: 0 1 200px; min-width: 0; height: 28px; padding: 0 8px; border: .5px solid rgba(0,0,0,.2); border-radius: 7px; background: rgba(255,255,255,.7); font: inherit; font-size: 13px; color: inherit; }
.set-field input:focus { outline: 2px solid rgba(10,132,255,.5); outline-offset: 0; }
html[data-theme=dark] .set-field input { background: rgba(255,255,255,.08); border-color: rgba(255,255,255,.2); }
.set-name { font-weight: 500; font-size: 14px; letter-spacing: -.01em; }
.set-ctl { flex: none; position: relative; }
.set-row[role="menuitemcheckbox"] .set-ctl { width: 34px; height: 20px; border-radius: 10px; background: rgba(120,120,128,.32); transition: background .2s; }
.set-row[role="menuitemcheckbox"] .set-ctl::after { content: ''; position: absolute; top: 2px; left: 2px; width: 16px; height: 16px; border-radius: 50%; background: #fff; box-shadow: 0 1px 2px rgba(0,0,0,.3); transition: transform .2s; }
.set-row[role="menuitemcheckbox"][aria-checked="true"] .set-ctl { background: #0a84ff; }
.set-row[role="menuitemcheckbox"][aria-checked="true"] .set-ctl::after { transform: translateX(14px); }
.set-row[role="menuitemradio"][aria-checked="true"] .set-ctl { width: 14px; height: 14px; }
.set-row[role="menuitemradio"][aria-checked="true"] .set-ctl::after { content: ''; position: absolute; left: 4px; top: 0; width: 5px; height: 10px; border: solid #0a84ff; border-width: 0 2px 2px 0; transform: rotate(45deg); }
.set-row[aria-expanded] .set-ctl { width: 8px; height: 8px; border: solid currentColor; border-width: 0 1.6px 1.6px 0; opacity: .5; transform: translateY(-2px) rotate(45deg); transition: transform .2s; }
.set-row[aria-expanded="true"] .set-ctl { transform: translateY(1px) rotate(225deg); }
.ms-pop:has(> .ms-light) { width: min(340px, calc(100vw - 24px)); }
.set-slider { box-sizing: border-box; flex-direction: column; align-items: stretch; justify-content: center; gap: 2px; padding: 8px 12px 6px; cursor: default; }
.set-slider:hover, html[data-theme=dark] .set-row.set-slider:hover { background: none; }   /* a slider is not a clickable row */
.set-slider-head { display: flex; justify-content: space-between; align-items: baseline; }
.set-slider-val { font-size: 13px; opacity: .65; font-variant-numeric: tabular-nums; }
.set-slider-track { position: relative; margin: 0 8px; }
.set-slider input { display: block; width: calc(100% + 16px); margin: 4px -8px 0; accent-color: #0a84ff; cursor: pointer; }
.set-slider-notches { position: relative; height: 26px; }
.set-slider-notch { position: absolute; top: 0; transform: translateX(-50%); display: flex; flex-direction: column; align-items: center; gap: 3px; padding: 0 2px; font-size: 11.5px; white-space: nowrap; opacity: .6; cursor: pointer; }
.set-slider-notch::before { content: ''; width: 1.5px; height: 6px; border-radius: 1px; background: currentColor; }
.set-slider-notch:first-child { transform: none; align-items: flex-start; }
.set-slider-notch:last-child { transform: translateX(-100%); align-items: flex-end; }
.set-slider-notch[aria-current="true"] { opacity: 1; color: #0a64d8; font-weight: 500; }
html[data-theme=dark] .set-slider-notch[aria-current="true"] { color: #7cc0ff; }
@media (max-width: 520px) {
  .ms-set { grid-template-columns: minmax(0, 1fr); grid-template-rows: auto minmax(0, 1fr); gap: 10px; }
  .ms-set-nav { flex-direction: row; overflow-x: auto; }
}
html[data-theme=dark] .set-tab:hover { background: rgba(255,255,255,.1); }
html[data-theme=dark] .set-tab[aria-selected="true"] { background: rgba(10,132,255,.3); color: #7cc0ff; }
html[data-theme=dark] .set-row:hover, html[data-theme=dark] .set-row:focus-visible { background: rgba(10,132,255,.24); }
html[data-theme=dark] .set-row:not([hidden]) ~ .set-row:not([hidden])::before { border-top-color: rgba(255,255,255,.14); }
html[data-theme=dark] .set-row[role="menuitemcheckbox"] .set-ctl { background: rgba(255,255,255,.26); }
html[data-theme=dark] .set-row[role="menuitemcheckbox"][aria-checked="true"] .set-ctl { background: #0a84ff; }
html[data-theme=dark] .set-row[role="menuitemradio"][aria-checked="true"] .set-ctl::after { border-color: #7cc0ff; }
@media (prefers-reduced-motion: reduce) { .set-tab, .set-row, .set-ctl, .set-ctl::after { transition: none !important; } }
`;

type Role = 'menuitem' | 'menuitemcheckbox' | 'menuitemradio';
export type SettingsItemOpts = {
  /** The tab it goes in (a key of SECTIONS above, or a new one). */
  section: string;
  /** A titled list within the tab; none: the tab's first, untitled list. */
  group?: string;
  checked?: () => boolean;
  /** Offered only while this is true (worked out each time the menu opens, and after each click). */
  visible?: () => boolean;
  label?: () => string;
  /** Leave the menu open after the click (a toggle). */
  keepOpen?: boolean;
};

export type SettingsMenu = {
  /** Add a row. Its button is returned, to tweak (an `aria-expanded` row shows a chevron). */
  item(label: string, role: Role, onClick: () => void, opts: SettingsItemOpts): HTMLButtonElement;
  /** Run `fn` each time the menu opens, before its rows are brought up to date. */
  onOpen(fn: () => void): void;
  /** Add a row with a text box. `onChange` gets the new text when it is committed (Enter, or the box loses focus). */
  field(label: string, opts: SettingsItemOpts & { value: () => string; onChange: (v: string) => void; placeholder?: string }): HTMLInputElement;
};
export type SliderOpts = {
  min: number; max: number; step: number; snap?: number;
  notches: { value: number; label: string }[];
  value: () => number;
  onInput: (v: number) => void;
  text?: (v: number) => string;
};

type Group = { box: HTMLElement; list: HTMLElement };
type Section = { id: string; tab: HTMLButtonElement; panel: HTMLElement; groups: Map<string, Group> };

export function initSettingsMenu(switcher: Switcher, button: HTMLButtonElement): SettingsMenu {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);

  const root = document.createElement('div');
  root.className = 'ms-set';
  const nav = document.createElement('div');
  nav.className = 'ms-set-nav';
  nav.setAttribute('role', 'tablist');
  const body = document.createElement('div');
  body.className = 'ms-set-body';
  root.append(nav, body);

  const sections = new Map<string, Section>();
  const rows: { el: HTMLElement; sync: () => void }[] = [];
  const openers: (() => void)[] = [];
  let active = '';
  try { active = localStorage.getItem(TAB_KEY) ?? ''; } catch { /* storage unavailable */ }

  function makeSection(id: string): Section {
    const def = SECTIONS[id];
    const tab = document.createElement('button');
    tab.type = 'button';
    tab.className = 'set-tab';
    tab.setAttribute('role', 'tab');
    tab.innerHTML = `${def ? `<svg ${ICON_ATTRS}>${def.icon}</svg>` : ''}<span></span>`;
    tab.querySelector('span')!.textContent = def?.label ?? id;
    tab.addEventListener('click', () => select(id));
    const panel = document.createElement('div');
    panel.className = 'ms-set-panel';
    panel.setAttribute('role', 'tabpanel');
    const sec: Section = { id, tab, panel, groups: new Map() };
    sections.set(id, sec);
    // Tabs keep the order of SECTIONS; any other section goes last.
    const order = (s: Section) => { const i = Object.keys(SECTIONS).indexOf(s.id); return i < 0 ? 1e9 : i; };
    const sorted = [...sections.values()].sort((a, b) => order(a) - order(b));
    nav.replaceChildren(...sorted.map((s) => s.tab));
    body.replaceChildren(...sorted.map((s) => s.panel));
    return sec;
  }
  Object.keys(SECTIONS).forEach(makeSection);

  function groupFor(sec: Section, title: string): Group {
    let g = sec.groups.get(title);
    if (g) return g;
    const box = document.createElement('div');
    box.className = 'ms-set-group';
    if (title) {
      const h = document.createElement('div');
      h.className = 'ms-fam';
      h.textContent = title;
      box.appendChild(h);
    }
    const list = document.createElement('div');
    list.className = 'ms-list';
    box.appendChild(list);
    sec.panel.appendChild(box);
    g = { box, list };
    sec.groups.set(title, g);
    return g;
  }

  const shown = (sec: Section) => !sec.tab.hidden;
  function select(id: string) {
    active = id;
    try { localStorage.setItem(TAB_KEY, id); } catch { /* ignore */ }
    for (const s of sections.values()) {
      const on = s.id === id;
      s.tab.setAttribute('aria-selected', String(on));
      s.tab.tabIndex = on ? 0 : -1;
      s.panel.hidden = !on;
    }
  }
  /** Bring every row up to date, then hide the groups and tabs left empty. */
  function syncAll() {
    rows.forEach((r) => r.sync());
    for (const s of sections.values()) {
      for (const g of s.groups.values()) g.box.hidden = !g.list.querySelector('.set-row:not([hidden])');
      s.tab.hidden = !s.panel.querySelector('.set-row:not([hidden])');
    }
  }
  const currentSection = () => {
    const open = [...sections.values()].filter(shown);
    return open.find((s) => s.id === active) ?? open[0];
  };

  button.addEventListener('click', () => {
    if (switcher.menuOwner === button) { switcher.closeMenu(); return; }
    openers.forEach((fn) => fn());
    syncAll();
    const sec = currentSection();
    if (sec) select(sec.id);
    switcher.openMenu(button, [root]);
    sec?.tab.focus({ preventScroll: true });   // (the popover focused its first checked row, which may be in another tab)
  });

  // Arrow keys: up and down move through the tabs, or the rows of the open tab; right goes from a tab to its rows,
  // left back to the tab. (The popover would walk every row in every tab.)
  root.addEventListener('keydown', (e) => {
    if (!['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.key)) return;
    if (e.target instanceof HTMLInputElement && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) { e.stopPropagation(); return; }   // move the caret
    const sec = currentSection();
    if (!sec) return;
    e.preventDefault(); e.stopPropagation();
    const target = e.target as HTMLElement;
    if (target.closest('.ms-set-nav')) {
      const tabs = [...sections.values()].filter(shown);
      const i = tabs.findIndex((s) => s.tab === target);
      if (e.key === 'ArrowRight') { visibleRows(sec)[0]?.focus({ preventScroll: true }); return; }
      const d = e.key === 'ArrowDown' ? 1 : e.key === 'ArrowUp' ? -1 : 0;
      if (!d || i < 0) return;
      const next = tabs[(i + d + tabs.length) % tabs.length];
      select(next.id);
      next.tab.focus({ preventScroll: true });
      return;
    }
    if (e.key === 'ArrowLeft') { sec.tab.focus({ preventScroll: true }); return; }
    const list = visibleRows(sec);
    const i = list.indexOf(target);
    const d = e.key === 'ArrowUp' ? -1 : 1;
    list[i < 0 ? 0 : (i + d + list.length) % list.length]?.focus({ preventScroll: true });
  });
  // The focusable thing in each shown row: the row's button, or a field row's text box.
  const visibleRows = (sec: Section) => [...sec.panel.querySelectorAll<HTMLElement>('.set-row')]
    .filter((r) => r.offsetParent !== null)
    .map((r) => r.querySelector<HTMLElement>('input') ?? r);

  return {
    item(label, role, onClick, opts) {
      const sec = sections.get(opts.section) ?? makeSection(opts.section);
      const el = document.createElement('button');
      el.type = 'button';
      el.className = 'set-row';
      el.setAttribute('role', role);
      el.innerHTML = '<span class="set-name"></span><span class="set-ctl"></span>';
      const name = el.querySelector('.set-name') as HTMLSpanElement;
      name.textContent = label;
      const sync = () => {
        if (opts.checked) el.setAttribute('aria-checked', String(opts.checked()));
        if (opts.visible) el.hidden = !opts.visible();
        if (opts.label) name.textContent = opts.label();
      };
      el.addEventListener('click', () => { onClick(); syncAll(); if (!opts.keepOpen) switcher.closeMenu(); });
      groupFor(sec, opts.group ?? '').list.appendChild(el);
      rows.push({ el, sync });
      sync();
      return el;
    },
    onOpen(fn) { openers.push(fn); },
    field(label, opts) {
      const sec = sections.get(opts.section) ?? makeSection(opts.section);
      const el = document.createElement('label');
      el.className = 'set-row set-field';
      el.innerHTML = '<span class="set-name"></span><input type="text" spellcheck="false" autocomplete="off">';
      const name = el.querySelector('.set-name') as HTMLSpanElement;
      name.textContent = label;
      const input = el.querySelector('input') as HTMLInputElement;
      if (opts.placeholder) input.placeholder = opts.placeholder;
      const sync = () => {
        if (opts.visible) el.hidden = !opts.visible();
        if (opts.label) name.textContent = opts.label();
        // Keep text being typed; otherwise show the current value (which another row may have just changed).
        if (document.activeElement !== input || input.value === written) input.value = written = opts.value();
      };
      let written = '';
      const commit = () => { if (input.value !== opts.value()) { written = input.value; opts.onChange(input.value); syncAll(); } };
      input.addEventListener('change', commit);
      input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); commit(); } });
      groupFor(sec, opts.group ?? '').list.appendChild(el);
      rows.push({ el, sync });
      sync();
      return input;
    },
  };
}

/**
 * A slider row from `min` to `max` (styled by this file's CSS, so after initSettingsMenu). Named `notches` sit under
 * it (click one to jump there); a drag that comes within `snap` of one lands on it. `onInput` runs on every move;
 * `text` is the reading at the top right. `sync` shows `value()` again.
 */
export function makeSlider(label: string, opts: SliderOpts): { el: HTMLElement; input: HTMLInputElement; sync: () => void } {
  const el = document.createElement('div');
  el.className = 'set-row set-slider';
  el.innerHTML = '<div class="set-slider-head"><span class="set-name"></span><span class="set-slider-val"></span></div>'
    + '<div class="set-slider-track"><input type="range"><div class="set-slider-notches"></div></div>';
  (el.querySelector('.set-name') as HTMLSpanElement).textContent = label;
  const val = el.querySelector('.set-slider-val') as HTMLSpanElement;
  const input = el.querySelector('input') as HTMLInputElement;
  input.min = String(opts.min); input.max = String(opts.max); input.step = String(opts.step);
  input.setAttribute('aria-label', label);
  const pct = (v: number) => (v - opts.min) / (opts.max - opts.min) * 100;
  const notchEls = opts.notches.map((n) => {
    const b = document.createElement('span');
    b.className = 'set-slider-notch';
    b.textContent = n.label;
    b.style.left = `${pct(n.value)}%`;
    b.addEventListener('click', () => set(n.value));
    return b;
  });
  el.querySelector('.set-slider-notches')!.append(...notchEls);
  const show = (v: number) => {
    input.value = String(v);
    const hit = opts.notches.find((n) => Math.abs(n.value - v) < 1e-6);
    notchEls.forEach((b, i) => b.setAttribute('aria-current', String(opts.notches[i] === hit)));
    val.textContent = opts.text ? opts.text(v) : hit?.label ?? '';
    input.setAttribute('aria-valuetext', val.textContent || String(v));
  };
  const set = (v: number) => { show(v); opts.onInput(v); };
  input.addEventListener('input', () => {
    let v = Number(input.value);
    const near = opts.notches.find((n) => Math.abs(n.value - v) <= (opts.snap ?? 0));
    if (near) v = near.value;
    set(v);
  });
  const sync = () => show(opts.value());
  sync();
  return { el, input, sync };
}
