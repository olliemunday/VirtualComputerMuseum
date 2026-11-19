// The PlayStation's BIOS choice, asked each time its power button is pressed: the built-in OpenBIOS, or a Sony
// BIOS the user drops in (or picks with a file chooser). The Sony file is kept in this browser (IndexedDB) so it
// only has to be dropped once; it never leaves the page.

/** A Sony BIOS image is 512 KB (SwanStation also accepts PS2/PS3 dumps, which hold the PS1 BIOS). */
const BIOS_SIZES = [512 * 1024, 4 * 1024 * 1024, 4 * 1024 * 1024 + 256 * 1024];

export type BiosChoice = { kind: 'openbios' } | { kind: 'sony'; name: string; data: ArrayBuffer };

// ---- The kept Sony BIOS (IndexedDB) ---------------------------------------------------------------------------
type Kept = { name: string; data: ArrayBuffer };
const DB = 'computeum-bios', STORE = 'files', KEY = 'ps1';

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}
async function withStore<T>(mode: IDBTransactionMode, run: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await openDb();
  try {
    return await new Promise<T>((resolve, reject) => {
      const req = run(db.transaction(STORE, mode).objectStore(STORE));
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  } finally { db.close(); }
}
/** The kept Sony BIOS, or null (none, or storage is unavailable, as in some private windows). */
export const loadKeptBios = (): Promise<Kept | null> => withStore('readonly', (s) => s.get(KEY) as IDBRequest<Kept | undefined>).then((k) => k ?? null, () => null);
const keepBios = (k: Kept) => withStore('readwrite', (s) => s.put(k, KEY)).then(() => true, () => false);
export const forgetKeptBios = () => withStore('readwrite', (s) => s.delete(KEY)).then(() => undefined, () => undefined);

// ---- Which BIOS the power button boots without asking -----------------------------------------------------------
// Once a Sony BIOS is kept it is the default; picking OpenBIOS from the menu's "PlayStation BIOS…" makes that the
// default instead (the Sony file stays kept). With no Sony BIOS kept the power button asks each time.
const PREF = 'ps1-bios';
const getPref = (): string | null => { try { return localStorage.getItem(PREF); } catch { return null; } };
const setPref = (v: 'openbios' | 'sony') => { try { localStorage.setItem(PREF, v); } catch { /* private window: asks again next time */ } };

/** The BIOS to boot without asking, or null to ask (chooseBios). */
export async function defaultBios(): Promise<BiosChoice | null> {
  const kept = await loadKeptBios();
  if (!kept) return null;
  if (getPref() === 'openbios') return { kind: 'openbios' };
  return { kind: 'sony', name: kept.name, data: kept.data };
}

/** Remember the choice as the default (a Sony BIOS is the default only while it is kept). */
export function rememberChoice(c: BiosChoice) { setPref(c.kind); }

// ---- Styles ---------------------------------------------------------------------------------------------------
const css = `
.bp-back { position: fixed; inset: 0; z-index: 20; display: grid; place-items: center; padding: 16px; background: rgba(0,0,0,.25);
  opacity: 0; transition: opacity .18s; font: 13px -apple-system, system-ui, sans-serif; color: #1d1d1f; }
.bp-back[data-show] { opacity: 1; }
.bp { width: min(400px, 100%); box-sizing: border-box; padding: 18px; border-radius: 18px; background: rgba(255,255,255,.88);
  backdrop-filter: blur(18px) saturate(1.4); -webkit-backdrop-filter: blur(18px) saturate(1.4);
  box-shadow: 0 1px 2px rgba(0,0,0,.06), 0 10px 32px rgba(0,0,0,.2); transform: scale(.98); transition: transform .22s cubic-bezier(.3,.7,.2,1); }
.bp-back[data-show] .bp { transform: none; }
.bp h2 { margin: 0 0 4px; font-size: 15px; font-weight: 600; letter-spacing: -.01em; }
.bp > p { margin: 0 0 14px; color: #6e6e73; line-height: 1.35; }
.bp button { font: inherit; color: inherit; border: 0; cursor: pointer; }
.bp button:focus-visible { outline: 2px solid #0a84ff; outline-offset: 1px; }
.bp-opt { display: flex; align-items: center; gap: 12px; width: 100%; margin-bottom: 8px; padding: 12px; border-radius: 13px; text-align: left;
  background: rgba(0,0,0,.04); transition: background .15s, transform .15s; }
.bp-opt:hover { background: rgba(0,0,0,.08); }
.bp-opt:active { transform: scale(.98); }
.bp-opt .ico { display: grid; place-items: center; flex: none; width: 38px; height: 38px; border-radius: 11px; font-weight: 700; font-size: 11px; letter-spacing: .02em;
  color: #3a3a3f; background: linear-gradient(160deg, #f6f7f9, #e3e5ea); box-shadow: inset 0 0 0 .5px rgba(0,0,0,.06); }
.bp-opt b { display: block; font-weight: 600; font-size: 13.5px; }
.bp-opt small { display: block; margin-top: 1px; color: #6e6e73; font-size: 11.5px; line-height: 1.3; }
.bp-drop { display: grid; place-items: center; gap: 6px; padding: 26px 12px; margin-bottom: 10px; border-radius: 13px; text-align: center;
  border: 1.5px dashed rgba(0,0,0,.22); color: #6e6e73; transition: background .15s, border-color .15s; }
.bp-drop b { color: #1d1d1f; font-size: 13.5px; font-weight: 600; }
.bp-drop[data-over] { border-color: #0a84ff; background: rgba(10,132,255,.08); }
.bp-opt[aria-current] { background: rgba(10,132,255,.1); box-shadow: inset 0 0 0 1.5px rgba(10,132,255,.55); }
.bp-links { display: flex; justify-content: space-between; gap: 8px; }
.bp-link { padding: 2px 4px; border-radius: 6px; background: none; color: #0a64d8 !important; font-weight: 600; }
.bp-err { min-height: 1.35em; margin: 0 0 8px; color: #d70015; line-height: 1.35; }
.bp-row { display: flex; gap: 6px; }
.bp-row button { flex: 1; padding: 8px 0; border-radius: 8px; font-weight: 600; background: rgba(0,0,0,.07); }
.bp-row .yes { background: #0a84ff; color: #fff; }
.bp-keep { display: flex; align-items: center; gap: 6px; margin: 0 2px 12px; color: #6e6e73; }
html[data-theme=dark] .bp-back { color: #f5f5f7; background: rgba(0,0,0,.4); }
html[data-theme=dark] .bp { background: rgba(44,44,48,.9); }
html[data-theme=dark] .bp-opt { background: rgba(255,255,255,.06); }
html[data-theme=dark] .bp-opt:hover { background: rgba(255,255,255,.12); }
html[data-theme=dark] .bp-opt[aria-current] { background: rgba(10,132,255,.18); }
html[data-theme=dark] .bp-opt .ico { color: #e8e8ed; background: linear-gradient(160deg, #4a4a50, #38383d); }
html[data-theme=dark] .bp > p, html[data-theme=dark] .bp-opt small, html[data-theme=dark] .bp-drop, html[data-theme=dark] .bp-keep { color: #a1a1a6; }
html[data-theme=dark] .bp-drop { border-color: rgba(255,255,255,.25); }
html[data-theme=dark] .bp-drop b { color: #f5f5f7; }
html[data-theme=dark] .bp-link { color: #5eb0ff !important; }
html[data-theme=dark] .bp-row button { background: rgba(255,255,255,.1); }
html[data-theme=dark] .bp-row .yes { background: #0a84ff; }
html[data-theme=dark] .bp-err { color: #ff6961; }
@media (prefers-reduced-motion: reduce) { .bp-back, .bp { transition: none; } }`;
let styled = false;

/** One frosted card over the page, closed by Esc or a click outside it (both resolve `onCancel`). */
function overlay(onCancel: () => void) {
  if (!styled) { const s = document.createElement('style'); s.textContent = css; document.head.appendChild(s); styled = true; }
  const back = document.createElement('div');
  back.className = 'bp-back';
  const card = document.createElement('div');
  card.className = 'bp';
  card.setAttribute('role', 'dialog');
  card.setAttribute('aria-modal', 'true');
  back.appendChild(card);
  document.body.appendChild(back);
  requestAnimationFrame(() => back.setAttribute('data-show', ''));
  const listeners = new AbortController();
  // Keys and clicks stay in the dialog: the scene underneath must not act on them.
  window.addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.preventDefault(); onCancel(); } e.stopPropagation(); }, { capture: true, signal: listeners.signal });
  back.addEventListener('pointerdown', (e) => { e.stopPropagation(); if (e.target === back) onCancel(); });
  return {
    card,
    signal: listeners.signal,
    close() { listeners.abort(); back.remove(); },
  };
}

const el = (tag: string, cls: string, text?: string) => { const e = document.createElement(tag); e.className = cls; if (text) e.textContent = text; return e; };
/** The same dialog for the PSP's start-up choice (psp-picker.ts). */
export { overlay as pickerOverlay, el as pickerEl };
const sizeOk = (n: number) => BIOS_SIZES.includes(n);

/**
 * Asks which BIOS to start with. Resolves null if the user backs out (Esc, a click outside, Cancel).
 * A dropped Sony BIOS is kept in this browser unless the user unticks "Remember".
 */
export function chooseBios(settings = false): Promise<BiosChoice | null> {
  return new Promise((resolve) => {
    let done = false;
    const finish = (c: BiosChoice | null) => { if (done) return; done = true; if (c) rememberChoice(c); ui.close(); resolve(c); };
    const ui = overlay(() => finish(null));
    const { card } = ui;

    async function showChoice() {
      const kept = await loadKeptBios();
      if (done) return;
      card.replaceChildren();
      const current = kept ? (getPref() === 'openbios' ? 'openbios' : 'sony') : null;
      card.append(el('h2', '', settings ? 'PlayStation BIOS' : 'Start the PlayStation with…'),
        el('p', '', settings ? 'The BIOS the power button boots. A change takes effect the next time the console is switched on.' : 'Pick the BIOS the console boots.'));
      const open = el('button', 'bp-opt') as HTMLButtonElement;
      open.innerHTML = '<span class="ico">OPEN</span><span><b>OpenBIOS</b><small>Free, open-source replacement. Built in, nothing to add.</small></span>';
      open.addEventListener('click', () => finish({ kind: 'openbios' }));
      if (current === 'openbios') open.setAttribute('aria-current', 'true');
      const sony = el('button', 'bp-opt') as HTMLButtonElement;
      sony.innerHTML = '<span class="ico">SONY</span><span><b>Sony BIOS</b><small></small></span>';
      sony.querySelector('small')!.textContent = kept
        ? `${kept.name}, kept in this browser.`
        : 'Your own BIOS file (e.g. SCPH1001.BIN). You drop it in next.';
      sony.addEventListener('click', () => kept ? finish({ kind: 'sony', name: kept.name, data: kept.data }) : showDrop());
      if (current === 'sony') sony.setAttribute('aria-current', 'true');
      card.append(open, sony);
      if (kept) {
        const links = el('div', 'bp-links');
        const other = el('button', 'bp-link', 'Use a different file…');
        other.addEventListener('click', showDrop);
        const forget = el('button', 'bp-link', 'Forget this Sony BIOS');
        forget.addEventListener('click', () => void forgetKeptBios().then(showChoice));
        links.append(other, forget);
        card.append(links);
      }
      sony.focus({ preventScroll: true });
    }

    function showDrop() {
      card.replaceChildren();
      card.append(el('h2', '', 'Add your Sony BIOS'), el('p', '', 'A dump of your own console\'s BIOS, usually SCPH1001.BIN, SCPH5501.BIN or SCPH7502.BIN (512 KB). It stays on this device.'));
      const drop = el('div', 'bp-drop');
      drop.append(el('b', '', 'Drop the BIOS file here'), document.createTextNode('or'));
      const pick = el('button', 'bp-link', 'Choose a file…');
      drop.append(pick);
      const input = document.createElement('input');
      input.type = 'file';
      input.accept = '.bin,.rom,application/octet-stream';
      input.hidden = true;
      const err = el('p', 'bp-err');
      err.setAttribute('role', 'alert');
      const keep = el('label', 'bp-keep');
      const box = document.createElement('input');
      box.type = 'checkbox';
      box.checked = true;
      keep.append(box, document.createTextNode('Remember it in this browser'));
      const row = el('div', 'bp-row');
      const backBtn = el('button', '', 'Back');
      const cancel = el('button', '', 'Cancel');
      row.append(backBtn, cancel);
      card.append(drop, input, err, keep, row);
      backBtn.addEventListener('click', () => void showChoice());
      cancel.addEventListener('click', () => finish(null));
      pick.addEventListener('click', () => input.click());
      input.addEventListener('change', () => { if (input.files?.[0]) void take(input.files[0]); });

      async function take(file: File) {
        if (!sizeOk(file.size)) {
          err.textContent = `${file.name} is ${file.size < 1024 * 1024 ? `${Math.round(file.size / 1024)} KB` : `${(file.size / 1048576).toFixed(1)} MB`}. A PlayStation BIOS is 512 KB.`;
          return;
        }
        const data = await file.arrayBuffer();
        // OpenBIOS carries its name at 0x78; someone may drop a copy of it.
        if (new TextDecoder().decode(new Uint8Array(data, 0x78, 8)) === 'OpenBIOS') { err.textContent = 'That is OpenBIOS, not a Sony BIOS. Choose OpenBIOS on the previous screen instead.'; return; }
        if (box.checked) await keepBios({ name: file.name, data: data.slice(0) });
        finish({ kind: 'sony', name: file.name, data });
      }
      // The whole window takes the drop while this is showing (a near miss should still work).
      const { signal } = ui;
      const over = (e: DragEvent) => { if (!e.dataTransfer?.types.includes('Files')) return; e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; drop.setAttribute('data-over', ''); };
      window.addEventListener('dragenter', over, { signal });
      window.addEventListener('dragover', over, { signal });
      window.addEventListener('dragleave', (e) => { if (!e.relatedTarget) drop.removeAttribute('data-over'); }, { signal });
      window.addEventListener('drop', (e) => {
        e.preventDefault();
        drop.removeAttribute('data-over');
        if (card.contains(drop) && e.dataTransfer?.files[0]) void take(e.dataTransfer.files[0]);
      }, { signal });
      pick.focus({ preventScroll: true });
    }

    void showChoice();
  });
}

/** A short message with one OK button (e.g. the dropped file was not a BIOS the emulator knows). */
export function showBiosNotice(title: string, message: string): Promise<void> {
  return new Promise((resolve) => {
    const ui = overlay(() => { ui.close(); resolve(); });
    const ok = el('button', 'yes', 'OK');
    ok.addEventListener('click', () => { ui.close(); resolve(); });
    const row = el('div', 'bp-row');
    row.append(ok);
    ui.card.append(el('h2', '', title), el('p', '', message), row);
    ok.focus({ preventScroll: true });
  });
}
