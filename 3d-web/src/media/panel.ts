// The media library panel (2D, works without the scene). Sections down the left (All, then one per kind in the kinds
// registry: floppies, CDs, tapes, hard disks), a toolbar (search, sort, grid or list), the items in a virtual scroller
// (only the rows on screen are built, so thousands of images stay fast), and a detail pane for the selected item:
// rename, kind, look, put in scene, insert into a running VM's drive, delete. Several items can be selected for a
// bulk move or delete. Opened from the Objects menu, or with ?media=1 (which also exposes window.__media).
import { pickerEl, pickerOverlay } from '../bios-picker';
import { detect, formatSize } from './detect';
import { handlesFromDrop, importHandles, pickFiles, pickFolder, planImport } from './import';
import { mediaIo } from './io-client';
import { KINDS, kindDef, kindLabel } from './kinds';
import { drawThumbnail } from './label';
import { library, makeItem, mediaSupported } from './library';
import type { MediaItem, MediaPermission } from './types';
import { slots } from './slots';
import { compatibleSlots } from './slot-state';
import { onVmsChange } from '../vm/host';
import { nativeStore } from '../vm/native';
import { onSceneChange, sceneSpawner } from './scene-hook';

const CSS = `
.bp-back.mp-back { z-index: 25; }   /* above the landing page (?media=1 opens it on load) */
.bp.mp-card { --mp-soft: rgba(0,0,0,.04); --mp-soft2: rgba(0,0,0,.08); --mp-dim: #6e6e73; --mp-field: rgba(255,255,255,.7);
  width: min(1100px, 100%); height: min(740px, calc(100vh - 32px)); padding: 0; display: grid; grid-template-rows: auto minmax(0, 1fr);
  overflow: hidden; }
.mp-top { display: flex; align-items: center; gap: 12px; padding: 14px 18px 10px; }
.mp-top h2 { margin: 0; }
.mp-top h2 { flex: 1; }
.mp-store { padding: 8px 8px 2px; color: var(--mp-dim); font-size: 11.5px; line-height: 1.35; }
.mp-top .yes { flex: none; }
.mp-body { display: grid; grid-template-columns: 200px minmax(0, 1fr) 0; min-height: 0; border-top: .5px solid var(--mp-soft2); }
.mp-body[data-detail] { grid-template-columns: 200px minmax(0, 1fr) 300px; }
.mp-side { display: flex; flex-direction: column; gap: 2px; padding: 10px 8px; overflow-y: auto; border-right: .5px solid var(--mp-soft2); }
.mp-sec { display: flex; align-items: center; gap: 9px; width: 100%; padding: 6px 8px; border-radius: 10px; background: none; text-align: left; }
.mp-sec:hover { background: var(--mp-soft); }
.mp-sec[aria-current=true] { background: var(--mp-soft2); }
.mp-sec img { width: 28px; height: 28px; flex: none; }
.mp-sec .all { width: 28px; height: 28px; flex: none; display: grid; place-items: center; font-size: 15px; }
.mp-sec span.t { flex: 1; min-width: 0; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mp-sec span.n { color: var(--mp-dim); font-size: 11.5px; font-variant-numeric: tabular-nums; }
.mp-sec[data-empty] { opacity: .55; }
.mp-add { display: flex; flex-direction: column; gap: 4px; margin-top: auto; padding-top: 10px; }
.mp-add button, .mp-det button, .mp-tools button, .mp-bulk button { padding: 5px 10px; border-radius: 8px; background: var(--mp-soft2); font-size: 12px; font-weight: 600; }
.mp-add button.primary { background: #0a84ff; color: #fff; }
.mp-add button:disabled, .mp-det button:disabled { opacity: .45; cursor: default; }
.mp-main { display: flex; flex-direction: column; min-width: 0; min-height: 0; position: relative; }
.mp-tools { display: flex; align-items: center; gap: 8px; padding: 10px 12px; }
.mp-tools input[type=search], .mp-tools select, .mp-det input[type=text], .mp-det select, .mp-bulk select {
  font: inherit; color: inherit; min-width: 0; padding: 5px 8px; border-radius: 8px; border: 0; background: var(--mp-field); box-shadow: inset 0 0 0 .5px rgba(0,0,0,.15); }
.mp-tools input[type=search] { flex: 1; }
.mp-seg { display: flex; border-radius: 8px; overflow: hidden; background: var(--mp-soft2); }
.mp-seg button { border-radius: 0; background: none; }
.mp-seg button[aria-pressed=true] { background: rgba(10,132,255,.9); color: #fff; }
.mp-scroll { position: relative; flex: 1; min-height: 0; overflow-y: auto; }
.mp-sizer { position: relative; width: 100%; }
.mp-tile, .mp-row { position: absolute; box-sizing: border-box; cursor: default; user-select: none; border-radius: 12px; background: var(--mp-soft); }
.mp-tile { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 10px 8px 6px; text-align: center; }
.mp-tile img { width: 88px; height: 88px; margin-bottom: 4px; }
.mp-row { display: flex; align-items: center; gap: 12px; padding: 0 10px; border-radius: 8px; }
.mp-row img { width: 40px; height: 40px; flex: none; }
.mp-tile:hover, .mp-row:hover { background: var(--mp-soft2); }
.mp-tile[aria-selected=true], .mp-row[aria-selected=true] { background: rgba(10,132,255,.18); box-shadow: inset 0 0 0 1.5px #0a84ff; }
.mp-nm { min-width: 0; max-width: 100%; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mp-row .mp-nm { flex: 1; }
.mp-sub { color: var(--mp-dim); font-size: 11px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
.mp-row .mp-sub { flex: none; width: 76px; text-align: right; }
.mp-row .mp-sub.k { width: 84px; text-align: left; }
.mp-row .mp-sub.f { width: 44px; text-align: left; }
.mp-row .mp-nm { min-width: 80px; }
.mp-badges { display: flex; gap: 4px; justify-content: center; min-height: 16px; }
.mp-row .mp-badges { flex: none; width: 120px; justify-content: flex-start; overflow: hidden; }
.mp-scroll { container-type: inline-size; }
@container (max-width: 600px) { .mp-row .mp-sub.f { display: none; } }
@container (max-width: 470px) { .mp-row .mp-badges, .mp-row .mp-sub.k { display: none; } }
.mp-badge { font-size: 10.5px; font-weight: 600; padding: 1px 6px; border-radius: 6px; background: rgba(10,132,255,.14); color: #0a63c4; white-space: nowrap; }
.mp-badge.warn { background: rgba(255,159,10,.2); color: #8a5300; }
.mp-badge.bad { background: rgba(215,0,21,.12); color: #b0000f; }
.mp-empty { position: absolute; inset: 0; display: grid; place-content: center; gap: 6px; padding: 24px; text-align: center; color: var(--mp-dim); line-height: 1.4; pointer-events: none; }
.mp-empty b { color: inherit; font-size: 14px; }
.mp-det { display: none; flex-direction: column; gap: 10px; padding: 14px; overflow-y: auto; min-height: 0; border-left: .5px solid var(--mp-soft2); }
.mp-body[data-detail] .mp-det { display: flex; }
.mp-det .big { align-self: center; width: 120px; height: 120px; }
.mp-det h3 { margin: 0; font-size: 13px; }
.mp-det .facts { display: grid; grid-template-columns: auto 1fr; gap: 3px 10px; font-size: 12px; }
.mp-det .facts span:nth-child(odd) { color: var(--mp-dim); }
.mp-det .facts span:nth-child(even) { min-width: 0; overflow-wrap: anywhere; }
.mp-det .note { margin: 0; color: var(--mp-dim); font-size: 11.5px; line-height: 1.35; }
.mp-det .acts { display: flex; flex-wrap: wrap; gap: 6px; }
.mp-det .allow { background: #0a84ff; color: #fff; }
.mp-det .danger { color: #b0000f; }
.mp-look { display: grid; grid-template-columns: auto 1fr; gap: 6px 8px; align-items: center; font-size: 12px; }
.mp-look input[type=color] { width: 100%; height: 24px; padding: 0; border: 0; background: none; }
.mp-slot { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; font-size: 12px; }
.mp-slot .msg { flex-basis: 100%; color: #8a5300; }
.mp-confirm { display: flex; gap: 6px; align-items: center; font-size: 12px; }
.mp-bulk { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.mp-err { margin: 0; padding: 0 12px 6px; }
.mp-err:empty { display: none; }
.mp-over { position: absolute; inset: 6px; z-index: 3; display: none; place-content: center; border-radius: 14px; border: 2px dashed #0a84ff; background: rgba(10,132,255,.1); font-weight: 600; font-size: 14px; pointer-events: none; }
.mp-card[data-over] .mp-over { display: grid; }
.mp-warn { margin: 0 12px 8px; padding: 8px 10px; border-radius: 10px; background: rgba(255,159,10,.14); line-height: 1.35; }
@media (max-width: 820px) {
  .bp.mp-card { height: calc(100vh - 32px); }
  .mp-body, .mp-body[data-detail] { grid-template-columns: minmax(0, 1fr); grid-template-rows: auto minmax(0, 1fr) auto; }
  .mp-side { flex-direction: row; overflow-x: auto; overflow-y: hidden; border-right: 0; border-bottom: .5px solid var(--mp-soft2); }
  .mp-sec { width: auto; flex: none; }
  .mp-add { flex-direction: row; margin: 0 0 0 auto; padding: 0; }
  .mp-body[data-detail] .mp-det { max-height: 45vh; border-left: 0; border-top: .5px solid var(--mp-soft2); }
}
html[data-theme=dark] .bp.mp-card { --mp-soft: rgba(255,255,255,.06); --mp-soft2: rgba(255,255,255,.11); --mp-dim: #a1a1a6; --mp-field: rgba(0,0,0,.3); }
html[data-theme=dark] .mp-tools input[type=search], html[data-theme=dark] .mp-tools select, html[data-theme=dark] .mp-det input[type=text],
html[data-theme=dark] .mp-det select, html[data-theme=dark] .mp-bulk select { box-shadow: inset 0 0 0 .5px rgba(255,255,255,.15); }
html[data-theme=dark] .mp-badge { color: #6cb6ff; }
html[data-theme=dark] .mp-badge.warn { color: #ffc266; }
html[data-theme=dark] .mp-badge.bad, html[data-theme=dark] .mp-det .danger { color: #ff6961; }
html[data-theme=dark] .mp-slot .msg { color: #ffc266; }
.mp-card .mp-top .mp-x { width: 30px; height: 30px; padding: 0; display: grid; place-items: center; border-radius: 50%; background: rgba(128,128,128,.18); box-shadow: none; }
.mp-card .mp-top .mp-x:hover { background: rgba(128,128,128,.3); }
/* Glass: controls and tiles use the app's liquid-glass tokens (liquid-glass.ts) instead of flat grey. */
.bp.mp-card { --mp-soft: rgba(255,255,255,.22); --mp-soft2: rgba(255,255,255,.4); --mp-field: rgba(255,255,255,.35); }
html[data-theme=dark] .bp.mp-card { --mp-soft: rgba(255,255,255,.07); --mp-soft2: rgba(255,255,255,.15); --mp-field: rgba(255,255,255,.08); }
.mp-card :is(.mp-tile, .mp-row, .mp-seg, .mp-add button, .mp-det button, .mp-tools button, .mp-bulk button) {
  box-shadow: inset 1px 1px 0 -.5px rgba(255,255,255,.7), inset 0 0 0 .5px rgba(255,255,255,.28); transition: background .15s, box-shadow .15s; }
html[data-theme=dark] .mp-card :is(.mp-tile, .mp-row, .mp-seg, .mp-add button, .mp-det button, .mp-tools button, .mp-bulk button) {
  box-shadow: inset 1px 1px 0 -.5px rgba(255,255,255,.3), inset 0 0 0 .5px rgba(255,255,255,.12); }
.mp-card .mp-side .mp-sec:hover { background: rgba(255,255,255,.3); box-shadow: inset 0 0 0 .5px rgba(255,255,255,.5); }
html[data-theme=dark] .mp-card .mp-side .mp-sec:hover { background: rgba(255,255,255,.14); box-shadow: inset 0 0 0 .5px rgba(255,255,255,.18); }
.mp-card .mp-side .mp-sec[aria-current=true] { background: rgba(255,255,255,.4); box-shadow: inset 1px 1px 0 -.5px rgba(255,255,255,.8), inset 0 0 0 .5px rgba(255,255,255,.5); }
html[data-theme=dark] .mp-card .mp-side .mp-sec[aria-current=true] { background: rgba(255,255,255,.16); box-shadow: inset 1px 1px 0 -.5px rgba(255,255,255,.35), inset 0 0 0 .5px rgba(255,255,255,.2); }
.mp-card .mp-add button.primary, .mp-card .mp-det .allow, .mp-card .mp-seg button[aria-pressed=true] { background: rgba(10,132,255,.85); box-shadow: inset 1px 1px 0 -.5px rgba(255,255,255,.6), 0 2px 8px rgba(10,100,216,.35); }
.mp-card :is(.mp-tools input[type=search], .mp-tools select, .mp-det input[type=text], .mp-det select, .mp-bulk select) {
  background: var(--mp-field); box-shadow: inset 0 0 0 .5px rgba(255,255,255,.35), inset 1px 1px 0 -.5px rgba(255,255,255,.6); backdrop-filter: blur(4px); }
html[data-theme=dark] .mp-card :is(.mp-tools input[type=search], .mp-tools select, .mp-det input[type=text], .mp-det select, .mp-bulk select) {
  box-shadow: inset 0 0 0 .5px rgba(255,255,255,.16), inset 1px 1px 0 -.5px rgba(255,255,255,.25); }
.mp-card .mp-side, .mp-card .mp-body, .mp-card .mp-det { border-color: rgba(255,255,255,.25); }
.mp-card .mp-tile[aria-selected=true], .mp-card .mp-row[aria-selected=true] { background: rgba(10,132,255,.28); box-shadow: inset 0 0 0 1.5px #0a84ff, 0 0 14px rgba(10,132,255,.25); }
.mp-card .mp-over { backdrop-filter: blur(6px); }`;
let styled = false;
let openNow: Promise<void> | null = null;
/** The Objects section (packages): supplied by the app so this panel does not depend on the package code. */
type ObjectsView = () => { el: HTMLElement; dispose(): void };
let objectsView: ObjectsView | null = null;
export function setObjectsView(f: ObjectsView) { objectsView = f; }

type View = 'grid' | 'list';
type Sort = 'added' | 'name' | 'size';
/** The panel's choices, kept for the page's lifetime (and across reloads for section, sort and view). */
const ui = {
  section: load('section', 'all'),
  sort: load('sort', 'added') as Sort,
  view: load('view', 'grid') as View,
  query: '',
};
function load(key: string, fallback: string): string {
  try { return localStorage.getItem(`media-panel:${key}`) ?? fallback; } catch { return fallback; }
}
function save(key: string, value: string) {
  try { localStorage.setItem(`media-panel:${key}`, value); } catch { /* private window: not remembered */ }
}

const button = (text: string, cls = '') => pickerEl('button', cls, text) as HTMLButtonElement;
const total = (item: MediaItem) => item.files.reduce((s, f) => s + f.size, 0);

/** Thumbnails as small cached data URLs (drawn once per look; the scroller rebuilds tiles as they scroll by). */
const thumbs = new Map<string, string>();
function thumbUrl(item: MediaItem, size: number): string {
  const key = `${item.kind}|${item.name}|${item.look.shell}|${item.look.label}|${item.look.labelText}|${item.look.disc}|${size}`;
  let url = thumbs.get(key);
  if (url === undefined) {
    url = drawThumbnail(item, size, 2).toDataURL();
    if (thumbs.size > 600) thumbs.delete(thumbs.keys().next().value as string);
    thumbs.set(key, url);
  }
  return url;
}
const image = (src: string, cls = '') => Object.assign(document.createElement('img'), { src, className: cls, alt: '', draggable: false });

/** What each section says when it is empty. */
const EMPTY: Record<string, string> = {
  'floppy-3.5': 'Images of 3.5" floppy disks (.img, .ima, .dsk, .adf, .woz...).',
  'floppy-5.25': 'Images of 5.25" floppy disks (.img, .dsk, .d64, .woz...).',
  'cd': 'CD images (.iso, or a .cue with its .bin tracks).',
  'dvd': 'DVD images (.iso bigger than a CD, e.g. PlayStation 2 games).',
  'cassette': 'Tape images (.wav, .tap, .cas, .uef, .tzx...).',
  'hdd': 'Hard disk images (.img, .hdf, .vhd). A PC uses one as its hard disk. Writes are kept apart, the file itself is never changed.',
};

/** Opens the library panel (once at a time). Resolves when it closes. */
export function openMediaPanel(section?: string): Promise<void> {
  if (section) ui.section = section;
  if (!styled) { const s = document.createElement('style'); s.textContent = CSS; document.head.appendChild(s); styled = true; }
  openNow ??= show().finally(() => { openNow = null; });
  return openNow;
}

function show(): Promise<void> {
  return new Promise((resolve) => {
    const o = pickerOverlay(() => close());
    let closed = false;
    const offs = [library.onChange(() => void render()), slots.onChange(() => void render()), onVmsChange(() => void render()), onSceneChange(() => void render())];
    const close = () => { if (closed) return; closed = true; for (const off of offs) off(); o.close(); resolve(); };
    const { card } = o;
    card.classList.add('mp-card');
    card.parentElement?.classList.add('mp-back');

    let all: MediaItem[] = [];
    let list: MediaItem[] = [];
    const selected = new Set<string>();
    let anchor: string | null = null;
    const perms = new Map<string, Promise<MediaPermission>>();
    const permOf = (item: MediaItem) => { let p = perms.get(item.id); if (!p) { p = library.permission(item); perms.set(item.id, p); } return p; };

    // ---- Frame ----
    const supported = mediaSupported();
    const store = pickerEl('div', 'mp-store');
    const done = button('', 'yes mp-x');
    done.title = 'Close';
    done.setAttribute('aria-label', 'Close');
    done.innerHTML = '<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M2 2l8 8M10 2l-8 8"/></svg>';
    done.addEventListener('click', close);
    const top = pickerEl('div', 'mp-top');
    top.append(pickerEl('h2', '', 'Library'), done);

    const side = pickerEl('nav', 'mp-side');
    side.ariaLabel = 'Media sections';
    const main = pickerEl('div', 'mp-main');
    const det = pickerEl('aside', 'mp-det');
    const body = pickerEl('div', 'mp-body');
    body.append(side, main, det);
    const over = pickerEl('div', 'mp-over', 'Drop images to add them');
    card.append(top, body, over);

    // ---- Main: toolbar, errors, scroller ----
    const search = Object.assign(document.createElement('input'), { type: 'search', placeholder: 'Search this section', value: ui.query, ariaLabel: 'Search' });
    const sort = document.createElement('select');
    sort.ariaLabel = 'Sort';
    for (const [v, t] of [['added', 'Newest first'], ['name', 'Name'], ['size', 'Largest first']] as const) sort.append(Object.assign(document.createElement('option'), { value: v, textContent: t, selected: ui.sort === v }));
    const seg = pickerEl('div', 'mp-seg');
    const gridBtn = button('Grid'), listBtn = button('List');
    seg.append(gridBtn, listBtn);
    const tools = pickerEl('div', 'mp-tools');
    tools.append(search, sort, seg);
    const err = pickerEl('p', 'bp-err mp-err');
    const scroll = pickerEl('div', 'mp-scroll');
    const sizer = pickerEl('div', 'mp-sizer');
    const empty = pickerEl('div', 'mp-empty');
    scroll.append(sizer, empty);
    main.append(tools);
    if (!supported) main.append(pickerEl('p', 'mp-warn', (navigator as unknown as { brave?: unknown }).brave
      ? 'Brave turns off the File System Access API by default. Open brave://flags/#file-system-access-api, set it to Enabled, relaunch, then reopen this panel.'
      : 'Adding media needs Chrome or Edge (it links your files with the File System Access API). Safari and Firefox are not supported.'));
    main.append(err, scroll);
    const objPane = pickerEl('div', 'mp-objs');
    objPane.style.cssText = 'display:none;flex:1;min-height:0;flex-direction:column;padding:0 12px';
    main.append(objPane);
    let objView: { el: HTMLElement; dispose(): void } | null = null;
    offs.push(() => objView?.dispose());
    const showObjects = (on: boolean) => {
      for (const e of [tools, err, scroll]) e.style.display = on ? 'none' : '';
      objPane.style.display = on ? 'flex' : 'none';
      if (on && !objView && objectsView) { objView = objectsView(); objPane.append(objView.el); }
    };

    // ---- Importing (the import dialog is a dialog of its own: close the panel while it shows, then come back) ----
    const runImport = async (get: () => Promise<{ files: FileSystemFileHandle[]; folder: boolean } | null>) => {
      err.textContent = '';
      try {
        const got = await get();
        if (!got || !got.files.length) return;
        close();
        await importHandles(got.files, got.folder).catch((e) => console.error('media import failed:', e));
        void openMediaPanel();
      } catch (e) {
        err.textContent = `Could not add: ${e instanceof Error ? e.message : String(e)}`;
      }
    };
    const addFiles = button('Add files…', 'primary'), addFolder = button('Add folder…');
    addFiles.disabled = addFolder.disabled = !supported;
    addFiles.addEventListener('click', () => void runImport(async () => ({ files: await pickFiles(), folder: false })));
    addFolder.addEventListener('click', () => void runImport(async () => { const f = await pickFolder(); return f && { files: f, folder: true }; }));
    card.addEventListener('dragover', (e) => { if (!supported) return; e.preventDefault(); card.setAttribute('data-over', ''); });
    card.addEventListener('dragleave', (e) => { if (!card.contains(e.relatedTarget as Node)) card.removeAttribute('data-over'); });
    card.addEventListener('drop', (e) => {
      if (!supported || !e.dataTransfer) return;
      e.preventDefault();
      card.removeAttribute('data-over');
      const pending = handlesFromDrop(e.dataTransfer);   // synchronously, inside the event
      void runImport(() => pending);
    });

    // ---- Toolbar behaviour ----
    const setView = (v: View) => { ui.view = v; save('view', v); gridBtn.setAttribute('aria-pressed', String(v === 'grid')); listBtn.setAttribute('aria-pressed', String(v === 'list')); relayout(true); };
    gridBtn.addEventListener('click', () => setView('grid'));
    listBtn.addEventListener('click', () => setView('list'));
    sort.addEventListener('change', () => { ui.sort = sort.value as Sort; save('sort', ui.sort); refilter(); });
    let searchTimer = 0;
    search.addEventListener('input', () => { clearTimeout(searchTimer); searchTimer = window.setTimeout(() => { ui.query = search.value; refilter(); }, 120); });

    // ---- Sections ----
    function renderSide() {
      const sections: { id: string; label: string; items: MediaItem[]; icon: HTMLElement }[] = [
        ...(objectsView ? [{ id: 'objects', label: 'Objects', items: [] as MediaItem[], icon: Object.assign(pickerEl('span', 'all'), { textContent: '📦' }) }] : []),
        { id: 'all', label: 'All media', items: all, icon: Object.assign(pickerEl('span', 'all'), { textContent: '▦' }) },
        ...KINDS.map((k) => {
          const items = all.filter((i) => i.kind === k.id);
          return { id: k.id, label: k.label, items, icon: image(thumbUrl(makeItem('', k.id, k.defaultFormat, []), 28)) };
        }),
      ];
      if (!sections.some((s) => s.id === ui.section)) ui.section = 'all';
      const btns = sections.map((s) => {
        const b = button('', 'mp-sec');
        b.setAttribute('aria-current', String(s.id === ui.section));
        if (!s.items.length && s.id !== 'objects') b.setAttribute('data-empty', '');
        const bytes = s.items.reduce((n, i) => n + total(i), 0);
        b.title = s.items.length ? `${s.items.length} · ${formatSize(bytes)}` : '';
        b.append(s.icon, pickerEl('span', 't', s.label), pickerEl('span', 'n', s.id === 'objects' ? '' : String(s.items.length)));
        b.addEventListener('click', () => { ui.section = s.id; save('section', s.id); selected.clear(); renderSide(); refilter(); });
        return b;
      });
      const add = pickerEl('div', 'mp-add');
      add.append(addFiles, addFolder);
      side.replaceChildren(...btns, add, store);
    }

    // ---- The list ----
    function refilter() {
      showObjects(ui.section === 'objects');
      if (ui.section === 'objects') { list = []; selected.clear(); relayout(true); renderDetail(); return; }
      const q = ui.query.trim().toLowerCase().split(/\s+/).filter(Boolean);
      list = all.filter((i) => (ui.section === 'all' || i.kind === ui.section) && q.every((t) =>
        i.name.toLowerCase().includes(t) || i.format.toLowerCase().includes(t) || kindLabel(i.kind).toLowerCase().includes(t) || i.files.some((f) => f.name.toLowerCase().includes(t))));
      list.sort(ui.sort === 'name' ? (a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' })
        : ui.sort === 'size' ? (a, b) => total(b) - total(a) : (a, b) => b.added - a.added);
      for (const id of [...selected]) if (!list.some((i) => i.id === id)) selected.delete(id);
      empty.replaceChildren();
      if (!list.length) {
        if (!all.length) empty.append(pickerEl('b', '', 'Nothing here yet'), pickerEl('span', '', supported ? 'Add image files, or drop them anywhere on this window.' : ''));
        else if (ui.query.trim()) empty.append(pickerEl('b', '', 'No matches'), pickerEl('span', '', 'Try a different search, or choose All media.'));
        else empty.append(pickerEl('b', '', `No ${kindLabel(ui.section).toLowerCase()} images yet`), pickerEl('span', '', EMPTY[ui.section] ?? ''));
      }
      relayout(true);
      renderDetail();
    }

    const nodes = new Map<string, HTMLElement>();
    const GAP = 8, PAD = 8;
    const metrics = () => {
      const w = Math.max(100, scroll.clientWidth - PAD * 2);
      if (ui.view === 'list') return { cols: 1, rowH: 52, itemW: w, itemH: 46 };
      const cols = Math.max(1, Math.floor((w + GAP) / (150 + GAP)));
      return { cols, rowH: 156 + GAP, itemW: (w - (cols - 1) * GAP) / cols, itemH: 156 };
    };
    function relayout(rebuild = false) {
      if (rebuild) { nodes.clear(); sizer.replaceChildren(); }
      const m = metrics();
      sizer.style.height = `${Math.ceil(list.length / m.cols) * m.rowH + PAD}px`;
      paint();
    }
    function paint() {
      const m = metrics();
      const rows = Math.ceil(list.length / m.cols);
      const r0 = Math.max(0, Math.floor(scroll.scrollTop / m.rowH) - 2);
      const r1 = Math.min(rows, Math.ceil((scroll.scrollTop + scroll.clientHeight) / m.rowH) + 2);
      const want = new Set<string>();
      for (let i = r0 * m.cols; i < Math.min(list.length, r1 * m.cols); i++) {
        const item = list[i];
        want.add(item.id);
        let n = nodes.get(item.id);
        if (!n) { n = tile(item); nodes.set(item.id, n); sizer.append(n); }
        const row = Math.floor(i / m.cols), col = i % m.cols;
        n.style.cssText = `left:${PAD + col * (m.itemW + GAP)}px;top:${PAD + row * m.rowH}px;width:${m.itemW}px;height:${m.itemH}px`;
      }
      for (const [id, n] of nodes) if (!want.has(id)) { n.remove(); nodes.delete(id); }
    }
    let raf = 0;
    const schedule = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; if (!closed) paint(); }); };
    scroll.addEventListener('scroll', schedule, { passive: true });
    const ro = new ResizeObserver(() => { if (!closed) relayout(); });
    ro.observe(scroll);
    offs.push(() => ro.disconnect());

    function tile(item: MediaItem): HTMLElement {
      const list_ = ui.view === 'list';
      const t = pickerEl('div', list_ ? 'mp-row' : 'mp-tile');
      t.dataset.id = item.id;
      t.setAttribute('role', 'option');
      t.setAttribute('aria-selected', String(selected.has(item.id)));
      const files = item.files.length > 1 ? ` · ${item.files.length} files` : '';
      const badges = pickerEl('div', 'mp-badges');
      const where = slots.where(item.id);
      if (where) badges.append(pickerEl('span', 'mp-badge', `In ${where.vmName}`));
      if (sceneSpawner()?.has(item.id)) badges.append(pickerEl('span', 'mp-badge', 'On table'));
      void permOf(item).then((p) => {
        if (p === 'prompt' || p === 'denied') badges.append(pickerEl('span', p === 'denied' ? 'mp-badge bad' : 'mp-badge warn', p === 'denied' ? 'Access denied' : 'Needs permission'));
      });
      const nm = pickerEl('div', 'mp-nm', item.name);
      nm.title = item.name;
      if (list_) {
        t.append(image(thumbUrl(item, 40)), nm, ...(ui.section === 'all' ? [pickerEl('span', 'mp-sub k', kindLabel(item.kind))] : []), pickerEl('span', 'mp-sub f', item.from ? `${item.format} · ${item.from}` : item.format),
          pickerEl('span', 'mp-sub', formatSize(total(item))), badges);
      } else {
        t.append(image(thumbUrl(item, 88)), nm, pickerEl('span', 'mp-sub', `${ui.section === 'all' ? kindDef(item.kind)?.short ?? item.kind : item.format} · ${formatSize(total(item))}${files}${item.from ? ` · from ${item.from}` : ''}`), badges);
      }
      t.addEventListener('click', (e) => choose(item, e));
      return t;
    }
    function choose(item: MediaItem, e: MouseEvent) {
      if (e.shiftKey && anchor) {
        const a = list.findIndex((i) => i.id === anchor), b = list.findIndex((i) => i.id === item.id);
        if (a >= 0 && b >= 0) { selected.clear(); for (const i of list.slice(Math.min(a, b), Math.max(a, b) + 1)) selected.add(i.id); }
      } else if (e.metaKey || e.ctrlKey) {
        if (!selected.delete(item.id)) selected.add(item.id);
        anchor = item.id;
      } else {
        const only = selected.size === 1 && selected.has(item.id);
        selected.clear();
        if (!only) selected.add(item.id);
        anchor = item.id;
      }
      for (const [id, n] of nodes) n.setAttribute('aria-selected', String(selected.has(id)));
      renderDetail();
    }

    // ---- Detail pane ----
    const row_ = (label: string, value: string) => [pickerEl('span', '', label), pickerEl('span', '', value)];
    function renderDetail() {
      const picked = list.filter((i) => selected.has(i.id));
      body.toggleAttribute('data-detail', picked.length > 0);
      if (!picked.length) { det.replaceChildren(); return; }
      det.replaceChildren(...(picked.length === 1 ? detailOne(picked[0]) : detailMany(picked)));
    }

    function confirmDelete(items: MediaItem[], anchorEl: HTMLElement) {
      if (anchorEl.parentElement?.querySelector('.mp-confirm')) return;
      const c = pickerEl('div', 'mp-confirm');
      const yes = button('Delete'), no = button('Keep');
      c.append(items.length === 1 ? (items[0].writable ? 'Delete it and its changes?' : 'Delete it?') : `Delete ${items.length} items?`, yes, no);
      c.title = 'The image files themselves are not touched.';
      anchorEl.after(c);
      no.addEventListener('click', () => c.remove());
      yes.addEventListener('click', () => void Promise.all(items.map((i) => library.remove(i.id).catch((e) => { err.textContent = `${i.name}: ${e instanceof Error ? e.message : e}`; }))).then(() => selected.clear()));
    }

    function kindSelect(current: string | null, onPick: (kind: string) => void): HTMLSelectElement {
      const kind = document.createElement('select');
      if (current === null) kind.append(Object.assign(document.createElement('option'), { value: '', textContent: 'Move to…' }));
      for (const k of KINDS) kind.append(Object.assign(document.createElement('option'), { value: k.id, textContent: k.label, selected: k.id === current }));
      kind.addEventListener('change', () => { if (kind.value) onPick(kind.value); });
      return kind;
    }

    function detailMany(items: MediaItem[]): HTMLElement[] {
      const bulk = pickerEl('div', 'mp-bulk');
      const del = button('Delete…', 'danger');
      del.addEventListener('click', () => confirmDelete(items, bulk));
      bulk.append(kindSelect(null, (k) => void Promise.all(items.map((i) => library.setKind(i.id, k)))), del);
      const clear = button('Clear selection');
      clear.addEventListener('click', () => { selected.clear(); for (const n of nodes.values()) n.setAttribute('aria-selected', 'false'); renderDetail(); });
      return [pickerEl('h3', '', `${items.length} selected`), pickerEl('p', 'note', `${formatSize(items.reduce((n, i) => n + total(i), 0))} in all. Shift-click selects a range, Cmd or Ctrl-click adds one.`), bulk, clear];
    }

    function detailOne(item: MediaItem): HTMLElement[] {
      const def = kindDef(item.kind);
      const out: HTMLElement[] = [image(thumbUrl(item, 120), 'big')];
      const name = Object.assign(document.createElement('input'), { type: 'text', value: item.name, title: 'Rename', ariaLabel: 'Name' });
      name.addEventListener('change', () => void library.rename(item.id, name.value));
      name.addEventListener('keydown', (e) => { if (e.key === 'Enter') name.blur(); });
      out.push(name);

      const facts = pickerEl('div', 'facts');
      facts.append(...row_('Kind', kindLabel(item.kind)), ...row_('Size', formatSize(total(item))), ...row_('Format', item.format), ...(item.from ? row_('From package', item.from) : []),
        ...row_('Added', new Date(item.added).toLocaleDateString()));
      for (const f of item.files) facts.append(...row_(item.files.length > 1 ? 'File' : 'File', `${f.name} · ${formatSize(f.size)}`));
      out.push(facts);
      if (def?.fixed) out.push(pickerEl('p', 'note', 'A hard disk: a PC uses it as its disk, it does not go in a drive.'));
      if (item.writable) out.push(pickerEl('p', 'note', 'Changes made by the machine are kept apart. The file itself is never written.'));

      const acts = pickerEl('div', 'acts');
      const scene = sceneSpawner();
      if (scene?.shows(item.kind)) {
        const on = scene.has(item.id);
        const put = button(on ? 'Off table' : 'Put in scene');
        const inDrive = !on && !!slots.where(item.id);
        put.disabled = !on && (!scene.ready() || inDrive);
        put.title = on ? 'Take it off the table' : inDrive ? 'It is in a drive: eject it first' : scene.ready() ? 'Put it on the table, then into a drive' : 'Choose a machine first';
        put.addEventListener('click', () => {
          if (scene.has(item.id)) { scene.remove(item.id); return; }
          close();
          void scene.put(item);
        });
        acts.append(put);
      }
      void permOf(item).then((p) => {
        if (p !== 'prompt' && p !== 'denied') return;
        const allow = button('Allow access', 'allow');
        allow.title = 'Let this page read the file again (browsers ask once per session)';
        allow.addEventListener('click', () => void library.requestAccess(item).then(() => { perms.delete(item.id); void render(); }));
        acts.prepend(allow);
      });
      out.push(acts, slotRow(item));

      out.push(pickerEl('h3', '', 'Move to'), kindSelect(item.kind, (k) => void library.setKind(item.id, k)));
      out.push(pickerEl('h3', '', 'Look'), lookEditor(item));
      const del = button('Delete…', 'danger');
      del.addEventListener('click', () => confirmDelete([item], del));
      out.push(del);
      return out;
    }

    function lookEditor(item: MediaItem): HTMLElement {
      const def = kindDef(item.kind);
      const ed = pickerEl('div', 'mp-look');
      const field = (label: string, input: HTMLElement) => ed.append(pickerEl('span', '', label), input);
      const text = Object.assign(document.createElement('input'), { type: 'text', value: item.look.labelText ?? '', placeholder: item.name });
      text.addEventListener('change', () => void library.setLook(item.id, { labelText: text.value }));
      field('Label', text);
      if (def?.shape === 'disc') {
        const disc = document.createElement('select');
        for (const d of ['silver', 'gold', 'black'] as const) disc.appendChild(Object.assign(document.createElement('option'), { value: d, textContent: d, selected: (item.look.disc ?? 'silver') === d }));
        disc.addEventListener('change', () => void library.setLook(item.id, { disc: disc.value as 'silver' | 'gold' | 'black' }));
        field('Disc', disc);
      } else {
        const shell = Object.assign(document.createElement('input'), { type: 'color', value: item.look.shell ?? def?.look.shell ?? '#2e2e32' });
        shell.addEventListener('change', () => void library.setLook(item.id, { shell: shell.value }));
        field('Shell', shell);
      }
      const label = Object.assign(document.createElement('input'), { type: 'color', value: item.look.label ?? def?.look.label ?? '#ffffff' });
      label.addEventListener('change', () => void library.setLook(item.id, { label: label.value }));
      field('Paper', label);
      return ed;
    }

    /** Where the item is (with Eject), or "Insert into…" listing the running VMs' drives that take it. */
    function slotRow(item: MediaItem): HTMLElement {
      const row = pickerEl('div', 'mp-slot');
      const where = slots.where(item.id);
      if (where) {
        const vm = slots.vms().find((v) => v.definition.id === where.vmId);
        const on = !!vm && (vm.status === 'running' || vm.status === 'starting');   // (the PS2's tray is listed while off too)
        row.append(pickerEl('span', '', `In ${where.vmName} · ${where.label}${on ? '' : ' (goes in at power on)'}`));
        const eject = button(on ? 'Eject' : 'Take out');
        eject.addEventListener('click', () => slots.eject(where.vmId, where.slot));
        row.append(eject);
      } else {
        const targets = compatibleSlots(slots.vms(), item.kind);
        if (targets.length) {
          const pick = document.createElement('select');
          pick.append(Object.assign(document.createElement('option'), { value: '', textContent: 'Insert into…' }));
          targets.forEach((t, i) => pick.append(Object.assign(document.createElement('option'), { value: String(i), textContent: `${t.vm.definition.name} · ${t.slot.label}` })));
          pick.addEventListener('change', () => {
            const t = targets[Number(pick.value)];
            if (!t) return;
            pick.disabled = true;
            void (async () => {
              // The change is a user gesture: ask again for access to the file now, if needed.
              if (await library.permission(item) === 'prompt') await library.requestAccess(item).catch(() => 'prompt');
              const r = await slots.insert(t.vm, t.slot.id, item);
              if (!r.ok) void render();
            })();
          });
          row.append(pick);
        }
      }
      const msg = slots.message(item.id);
      if (msg) row.append(pickerEl('span', 'msg', msg));
      return row;
    }

    // ---- Store line and the full refresh ----
    /** What is stored: the browser's storage in the website, the library and kept changes in the desktop app (no free space: not relevant there). */
    async function renderStore() {
      let text: string;
      if (nativeStore()) {
        const u = await mediaIo.usage();
        const kept = u.ok ? (u.bytes as number) : 0;
        text = `Storage used ${formatSize(all.reduce((n, i) => n + total(i), 0) + kept)}`;
      } else {
        const est = await navigator.storage?.estimate?.().catch(() => undefined);
        text = est ? `Browser storage ${formatSize(est.usage ?? 0)}` : '';
      }
      if (!closed) store.textContent = text;
    }

    async function render() {
      if (closed) return;
      all = (await library.list()).filter((i) => !i.from);   // disks that come with an object belong to it
      perms.clear();
      if (closed) return;
      renderSide();
      refilter();
      void renderStore();
    }

    setView(ui.view);
    void render();
  });
}
/** ?media=1: open the panel on load and expose the library for debugging (window.__media). */
export function initMediaDebug() {
  if (!new URLSearchParams(location.search).has('media')) return;
  (window as unknown as { __media: unknown }).__media = { library, importHandles, planImport, mediaIo, detect, openMediaPanel, slots, makeItem, scene: sceneSpawner };
  void openMediaPanel();
}
