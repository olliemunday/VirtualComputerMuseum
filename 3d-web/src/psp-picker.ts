// The PSP's start-up choice, asked when its HOME button switches it on: the XMB (the PSP's own menu, from an
// official firmware updater the user drops in) or the bundled PSPSDK cube demo. Like the PlayStation's BIOS
// (bios-picker.ts, whose dialog this reuses), the firmware never leaves the page: the emulator unpacks the updater
// into its NAND (flash0, flash1) once, and the unpacked NAND, with the XMB's later settings writes to flash1, is
// kept in this browser (IndexedDB), so it only has to be dropped once. Nothing of it is part of the app.
import { pickerOverlay, pickerEl } from './bios-picker';

export type PspChoice =
  | { kind: 'cube' }
  /** The XMB from the kept NAND (files: emulator path "nand/flash0/..." -> contents). */
  | { kind: 'xmb'; files: Record<string, ArrayBuffer>; version: string }
  /** The XMB, installing this updater first. keep: store the NAND in this browser. */
  | { kind: 'install'; name: string; data: ArrayBuffer; keep: boolean };

// ---- The kept NAND (IndexedDB): one record per file, keyed by its emulator path ("nand/flash1/...") ----------
const DB = 'computeum-psp-nand', STORE = 'files';

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

/** The kept NAND, or null (none, or storage is unavailable). */
export async function loadKeptNand(): Promise<Record<string, ArrayBuffer> | null> {
  try {
    const db = await openDb();
    try {
      const files: Record<string, ArrayBuffer> = {};
      await new Promise<void>((resolve, reject) => {
        const req = db.transaction(STORE, 'readonly').objectStore(STORE).openCursor();
        req.onsuccess = () => {
          const c = req.result;
          if (!c) { resolve(); return; }
          files[c.key as string] = c.value as ArrayBuffer;
          c.continue();
        };
        req.onerror = () => reject(req.error);
      });
      return files['nand/flash0/vsh/module/vshmain.prx'] ? files : null;
    } finally { db.close(); }
  } catch { return null; }
}

/** Adds or replaces files of the kept NAND (what the emulator wrote). */
export async function storeNandFiles(files: { path: string; data: ArrayBuffer }[]): Promise<boolean> {
  try {
    const db = await openDb();
    try {
      await new Promise<void>((resolve, reject) => {
        const tx = db.transaction(STORE, 'readwrite');
        const s = tx.objectStore(STORE);
        for (const f of files) s.put(f.data, f.path);
        tx.oncomplete = () => resolve();
        tx.onerror = () => reject(tx.error);
      });
      return true;
    } finally { db.close(); }
  } catch { return false; }
}

export async function forgetKeptNand(): Promise<void> {
  try {
    const db = await openDb();
    try {
      await new Promise<void>((resolve) => {
        const tx = db.transaction(STORE, 'readwrite');
        tx.objectStore(STORE).clear();
        tx.oncomplete = tx.onerror = () => resolve();
      });
    } finally { db.close(); }
  } catch { /* nothing kept */ }
}

/** "6.61", from flash0/vsh/etc/version.txt ("release:6.61:"). */
export function nandVersion(files: Record<string, ArrayBuffer>): string {
  const txt = files['nand/flash0/vsh/etc/version.txt'];
  const m = txt && /release:([\d.]+)/.exec(new TextDecoder().decode(txt));
  return m ? m[1] : '';
}

// ---- What HOME boots without asking ---------------------------------------------------------------------------
// With a NAND kept, the XMB, unless the cube was picked last time. With nothing kept, it asks each time.
const PREF = 'psp-boot';
const getPref = (): string | null => { try { return localStorage.getItem(PREF); } catch { return null; } };
const setPref = (v: 'cube' | 'xmb') => { try { localStorage.setItem(PREF, v); } catch { /* asks again next time */ } };

export async function defaultPsp(): Promise<PspChoice | null> {
  const kept = await loadKeptNand();
  if (!kept) return null;
  if (getPref() === 'cube') return { kind: 'cube' };
  return { kind: 'xmb', files: kept, version: nandVersion(kept) };
}

/** An official updater is an EBOOT.PBP ("\0PBP") holding a DATA.PSAR ("PSAR") of some 10-40 MB. */
function checkUpdater(data: ArrayBuffer, name: string): string | null {
  const v = new DataView(data);
  if (data.byteLength < 0x28 || v.getUint32(0, false) !== 0x00504250) return `${name} is not an EBOOT.PBP.`;
  const psar = v.getUint32(0x24, true);
  if (psar + 4 > data.byteLength || new TextDecoder().decode(new Uint8Array(data, psar, 4)) !== 'PSAR')
    return `${name} is an EBOOT.PBP, but not a firmware updater (it has no firmware archive). Use an official PSP update EBOOT.PBP.`;
  return null;
}

const ico = (text: string) => `<span class="ico">${text}</span>`;

/** Asks what to start. Resolves null if the user backs out. settings: the menu's version (changes the default). */
export function choosePsp(settings = false): Promise<PspChoice | null> {
  return new Promise((resolve) => {
    let done = false;
    const finish = (c: PspChoice | null) => {
      if (done) return;
      done = true;
      if (c) setPref(c.kind === 'cube' ? 'cube' : 'xmb');
      ui.close();
      resolve(c);
    };
    const ui = pickerOverlay(() => finish(null));
    const { card } = ui;

    async function showChoice() {
      const kept = await loadKeptNand();
      if (done) return;
      card.replaceChildren();
      const current = kept ? (getPref() === 'cube' ? 'cube' : 'xmb') : null;
      card.append(pickerEl('h2', '', settings ? 'PSP start-up' : 'Start the PSP with…'),
        pickerEl('p', '', settings ? 'What the HOME button starts. A change takes effect the next time the PSP is switched on.' : 'Pick what the PSP starts.'));
      const xmb = pickerEl('button', 'bp-opt') as HTMLButtonElement;
      xmb.innerHTML = `${ico('XMB')}<span><b>XMB</b><small></small></span>`;
      const version = kept ? nandVersion(kept) : '';
      xmb.querySelector('small')!.textContent = kept
        ? `The PSP's own menu, firmware ${version || '(unknown version)'}, kept in this browser.`
        : 'The PSP\'s own menu. Drop your PSP firmware updater EBOOT.PBP next.';
      xmb.addEventListener('click', () => kept ? finish({ kind: 'xmb', files: kept, version }) : showDrop());
      if (current === 'xmb') xmb.setAttribute('aria-current', 'true');
      const cube = pickerEl('button', 'bp-opt') as HTMLButtonElement;
      cube.innerHTML = `${ico('DEMO')}<span><b>Cube demo</b><small>The PSPSDK's spinning cube sample. Built in, nothing to add.</small></span>`;
      cube.addEventListener('click', () => finish({ kind: 'cube' }));
      if (current === 'cube') cube.setAttribute('aria-current', 'true');
      card.append(xmb, cube);
      if (kept) {
        const links = pickerEl('div', 'bp-links');
        const other = pickerEl('button', 'bp-link', 'Install another firmware…');
        other.addEventListener('click', showDrop);
        const forget = pickerEl('button', 'bp-link', 'Forget this firmware');
        forget.addEventListener('click', () => void forgetKeptNand().then(showChoice));
        links.append(other, forget);
        card.append(links);
      }
      xmb.focus({ preventScroll: true });
    }

    function showDrop() {
      card.replaceChildren();
      card.append(pickerEl('h2', '', 'Add a PSP firmware'),
        pickerEl('p', '', 'An official PSP system software update, the EBOOT.PBP from PSP/GAME/UPDATE (6.61 is the last). The PSP unpacks it once; it stays on this device.'));
      const drop = pickerEl('div', 'bp-drop');
      drop.append(pickerEl('b', '', 'Drop the EBOOT.PBP here'), document.createTextNode('or'));
      const pick = pickerEl('button', 'bp-link', 'Choose a file…');
      drop.append(pick);
      const input = document.createElement('input');
      input.type = 'file';
      input.accept = '.pbp,.PBP,application/octet-stream';
      input.hidden = true;
      input.dataset.pspFirmware = '';
      const err = pickerEl('p', 'bp-err');
      err.setAttribute('role', 'alert');
      const keep = pickerEl('label', 'bp-keep');
      const box = document.createElement('input');
      box.type = 'checkbox';
      box.checked = true;
      keep.append(box, document.createTextNode('Remember it in this browser'));
      const row = pickerEl('div', 'bp-row');
      const backBtn = pickerEl('button', '', 'Back');
      const cancel = pickerEl('button', '', 'Cancel');
      row.append(backBtn, cancel);
      card.append(drop, input, err, keep, row);
      backBtn.addEventListener('click', () => void showChoice());
      cancel.addEventListener('click', () => finish(null));
      pick.addEventListener('click', () => input.click());
      input.addEventListener('change', () => { if (input.files?.[0]) void take(input.files[0]); });

      async function take(file: File) {
        if (file.size > 128 * 1024 * 1024) { err.textContent = `${file.name} is too big for a PSP updater.`; return; }
        const data = await file.arrayBuffer();
        const problem = checkUpdater(data, file.name);
        if (problem) { err.textContent = problem; return; }
        finish({ kind: 'install', name: file.name, data, keep: box.checked });
      }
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
