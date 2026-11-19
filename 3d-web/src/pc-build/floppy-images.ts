// Floppy disk images for the custom PC, kept in this browser (IndexedDB, as bios-picker.ts keeps the PS1 BIOS) and
// shared by every build. The manager dialog adds .img/.ima files (dropped or picked), labels and removes them.
// The VM sees image `id` as disks/fd-<id>.img (floppyFileName / floppyEmuPath), so ids are filename-safe.

import { pickerOverlay, pickerEl } from '../bios-picker';

export type FloppyImage = { id: string; name: string; data: ArrayBuffer };

const DB = 'computeum-floppies', STORE = 'images';
// The usual PC floppy sizes: 160/180/320/360 KB 5.25", 720 KB, 1.2 MB, 1.44 MB, 1.68 MB DMF, 2.88 MB.
const SIZES = [160, 180, 320, 360, 720, 1200, 1440, 1680, 1722, 2880].map((k) => k * 1024);

export const floppyFileName = (id: string) => `fd-${id}.img`;
export const floppyEmuPath = (id: string) => `disks/${floppyFileName(id)}`;

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE, { keyPath: 'id' });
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

const listeners = new Set<() => void>();
/** Called whenever an image is added, renamed or removed. */
export function onFloppyImagesChanged(cb: () => void): () => void { listeners.add(cb); return () => listeners.delete(cb); }
const changed = () => { for (const cb of listeners) cb(); };

/** Every kept image (empty if storage is unavailable). */
export function listFloppyImages(): Promise<FloppyImage[]> {
  return withStore('readonly', (s) => s.getAll() as IDBRequest<FloppyImage[]>).then((l) => l.sort((a, b) => a.name.localeCompare(b.name)), () => []);
}
export async function addFloppyImage(name: string, data: ArrayBuffer): Promise<FloppyImage> {
  const img = { id: `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`, name, data };
  await withStore('readwrite', (s) => s.put(img));
  changed();
  return img;
}
export async function renameFloppyImage(id: string, name: string) {
  const img = await withStore('readonly', (s) => s.get(id) as IDBRequest<FloppyImage | undefined>);
  if (!img) return;
  await withStore('readwrite', (s) => s.put({ ...img, name }));
  changed();
}
export async function removeFloppyImage(id: string) {
  await withStore('readwrite', (s) => s.delete(id));
  changed();
}

const CSS = `
.fi-list { display: grid; gap: 6px; max-height: 40vh; overflow-y: auto; margin-bottom: 10px; }
.fi-row { display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 11px; background: rgba(0,0,0,.04); }
.fi-row input { flex: 1; min-width: 0; font: inherit; color: inherit; background: transparent; border: 0; padding: 3px 4px; border-radius: 6px; }
.fi-row input:focus { outline: 2px solid #0a84ff; background: rgba(255,255,255,.6); }
.fi-row small { color: #6e6e73; white-space: nowrap; }
.fi-row button { padding: 4px 8px; border-radius: 7px; background: rgba(0,0,0,.07); font-weight: 600; }
.fi-empty { margin: 0 0 10px; color: #6e6e73; }
html[data-theme=dark] .fi-row { background: rgba(255,255,255,.06); }
html[data-theme=dark] .fi-row button { background: rgba(255,255,255,.1); }
html[data-theme=dark] .fi-row input:focus { background: rgba(0,0,0,.3); }
html[data-theme=dark] .fi-row small, html[data-theme=dark] .fi-empty { color: #a1a1a6; }`;
let styled = false;

/** The "Floppy images…" dialog: add (drop or choose), label and remove images. Resolves when closed. */
export function openFloppyImageManager(): Promise<void> {
  if (!styled) { const s = document.createElement('style'); s.textContent = CSS; document.head.appendChild(s); styled = true; }
  return new Promise((resolve) => {
    const o = pickerOverlay(() => close());
    const close = () => { o.close(); resolve(); };
    const { card } = o;
    card.append(pickerEl('h2', '', 'Floppy images'),
      pickerEl('p', '', 'Disk images (.img, .ima) kept in this browser for the custom PC\'s floppy drives. They never leave the page.'));
    const list = pickerEl('div', 'fi-list');
    const err = pickerEl('p', 'bp-err');
    const drop = pickerEl('div', 'bp-drop');
    drop.innerHTML = '<b>Drop disk images here</b><span>or</span>';
    const choose = pickerEl('button', 'bp-link', 'Choose files…') as HTMLButtonElement;
    drop.appendChild(choose);
    const input = Object.assign(document.createElement('input'), { type: 'file', multiple: true, accept: '.img,.ima,.vfd,.flp' });
    const row = pickerEl('div', 'bp-row');
    const done = pickerEl('button', 'yes', 'Done') as HTMLButtonElement;
    row.appendChild(done);
    card.append(list, drop, err, row);
    done.addEventListener('click', close);
    choose.addEventListener('click', () => input.click());

    const render = async () => {
      const imgs = await listFloppyImages();
      list.replaceChildren();
      if (!imgs.length) list.appendChild(pickerEl('p', 'fi-empty', 'No images yet.'));
      for (const img of imgs) {
        const r = pickerEl('div', 'fi-row');
        const name = Object.assign(document.createElement('input'), { value: img.name, title: 'Label' });
        name.addEventListener('change', () => void renameFloppyImage(img.id, name.value.trim() || img.name));
        const size = pickerEl('small', '', `${Math.round(img.data.byteLength / 1024)} KB`);
        const del = pickerEl('button', '', 'Remove') as HTMLButtonElement;
        del.addEventListener('click', () => void removeFloppyImage(img.id).then(render));
        r.append(name, size, del);
        list.appendChild(r);
      }
    };
    const add = async (files: FileList | File[]) => {
      err.textContent = '';
      for (const f of Array.from(files)) {
        if (!SIZES.includes(f.size)) { err.textContent = `${f.name} is ${Math.round(f.size / 1024)} KB, not a floppy image size.`; continue; }
        try { await addFloppyImage(f.name.replace(/\.(img|ima|vfd|flp)$/i, ''), await f.arrayBuffer()); }
        catch { err.textContent = 'This browser could not keep the image (storage unavailable).'; }
      }
      void render();
    };
    input.addEventListener('change', () => { if (input.files) void add(input.files); });
    drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.setAttribute('data-over', ''); });
    drop.addEventListener('dragleave', () => drop.removeAttribute('data-over'));
    drop.addEventListener('drop', (e) => { e.preventDefault(); drop.removeAttribute('data-over'); if (e.dataTransfer?.files) void add(e.dataTransfer.files); });
    void render();
  });
}
