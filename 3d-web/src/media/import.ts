// Import into the media library: files or a folder from the picker, or dropped. Files are linked (their File System
// Access handles are kept), never copied. A .cue/.gdi pulls in its tracks as one item (cue.ts); a sheet with missing
// tracks is refused with their names. Each item's kind and format are guessed (detect.ts) and shown for override.
import { pickerEl, pickerOverlay } from '../bios-picker';
import { groupImport, isSheet } from './cue';
import { detect, DETECT_HEAD_BYTES, extensionOf, formatSize, type Detection } from './detect';
import { KINDS, kindLabel } from './kinds';
import { library, makeItem, mediaSupported } from './library';
import type { MediaFile, MediaItem } from './types';

type FsWindow = Window & {
  showOpenFilePicker?(o?: { multiple?: boolean }): Promise<FileSystemFileHandle[]>;
  showDirectoryPicker?(o?: { mode?: 'read' }): Promise<FileSystemDirectoryHandle>;
};
type DirIter = { values(): AsyncIterable<FileSystemHandle> };
type DropItem = DataTransferItem & { getAsFileSystemHandle?(): Promise<FileSystemHandle | null> };

const isAbort = (e: unknown) => e instanceof DOMException && e.name === 'AbortError';

/** The file picker; [] if cancelled. */
export async function pickFiles(): Promise<FileSystemFileHandle[]> {
  try { return await (window as FsWindow).showOpenFilePicker!({ multiple: true }); }
  catch (e) { if (isAbort(e)) return []; throw e; }
}

/** The folder picker: every file in it (3 levels deep); null if cancelled. */
export async function pickFolder(): Promise<FileSystemFileHandle[] | null> {
  try { return await walk(await (window as FsWindow).showDirectoryPicker!({ mode: 'read' })); }
  catch (e) { if (isAbort(e)) return null; throw e; }
}

async function walk(dir: FileSystemDirectoryHandle, depth = 0): Promise<FileSystemFileHandle[]> {
  const out: FileSystemFileHandle[] = [];
  for await (const h of (dir as unknown as DirIter).values()) {
    if (h.name.startsWith('.')) continue;
    if (h.kind === 'file') out.push(h as FileSystemFileHandle);
    else if (depth < 2) out.push(...await walk(h as FileSystemDirectoryHandle, depth + 1));
  }
  return out;
}

/**
 * Handles of dropped files and folders. Must be called synchronously inside the drop handler: the items are dead
 * once the event returns. `folder` is true when a folder was dropped (unknown files are then skipped).
 */
export function handlesFromDrop(dt: DataTransfer): Promise<{ files: FileSystemFileHandle[]; folder: boolean }> {
  const pending = [...dt.items].filter((i) => i.kind === 'file').map((i) => (i as DropItem).getAsFileSystemHandle?.() ?? Promise.resolve(null));
  return (async () => {
    const files: FileSystemFileHandle[] = [];
    let folder = false;
    for (const h of await Promise.all(pending)) {
      if (!h) continue;
      if (h.kind === 'file') files.push(h as FileSystemFileHandle);
      else { folder = true; files.push(...await walk(h as FileSystemDirectoryHandle)); }
    }
    return { files, folder };
  })();
}

export interface PlannedItem { files: { handle: FileSystemFileHandle; file: File }[]; missing: string[]; guess: Detection }

/** Groups and guesses. With `skipUnknown` (folder imports) files nothing recognises are left out. */
export async function planImport(handles: FileSystemFileHandle[], skipUnknown: boolean): Promise<PlannedItem[]> {
  const entries = await Promise.all(handles.map(async (handle) => ({ handle, file: await handle.getFile() })));
  const byName = new Map(entries.map((e) => [e.file.name, e]));
  const groups = groupImport(await Promise.all(entries.map(async (e) => ({
    name: e.file.name,
    text: isSheet(e.file.name) && e.file.size < 1048576 ? await e.file.text() : undefined,
  }))));
  const out: PlannedItem[] = [];
  for (const g of groups) {
    const files = g.files.map((n) => byName.get(n)!);
    const main = files[0].file;
    // A sheet's signature is in its first track.
    const probe = files[1]?.file ?? main;
    const head = new Uint8Array(await probe.slice(0, DETECT_HEAD_BYTES).arrayBuffer());
    const total = files.reduce((s, f) => s + f.file.size, 0);
    const guess = detect(main.name, files.length > 1 ? total : main.size, head);
    if (skipUnknown && guess.confidence === 0) continue;
    out.push({ files, missing: g.missing, guess });
  }
  return out;
}

const CSS = `
.bp-back.mi-back { z-index: 25; }
.bp.mi-card { width: min(560px, 100%); }
.mi-list { display: grid; gap: 8px; max-height: 50vh; overflow-y: auto; margin-bottom: 12px; }
.mi-row { display: grid; grid-template-columns: 1fr auto auto; gap: 6px; align-items: center; padding: 10px; border-radius: 12px; background: rgba(0,0,0,.04); }
.mi-row input, .mi-row select { font: inherit; color: inherit; min-width: 0; padding: 5px 7px; border-radius: 7px; border: 0; background: rgba(255,255,255,.7); box-shadow: inset 0 0 0 .5px rgba(0,0,0,.15); }
.mi-row input.fmt { width: 56px; }
.mi-row small { grid-column: 1 / -1; color: #6e6e73; font-size: 11.5px; line-height: 1.3; }
.mi-row[data-bad] { background: rgba(215,0,21,.07); }
.mi-row[data-bad] small { color: #d70015; }
.mi-row label { display: flex; align-items: center; gap: 6px; grid-column: 1 / -1; color: #6e6e73; font-size: 12px; }
html[data-theme=dark] .mi-row { background: rgba(255,255,255,.06); }
html[data-theme=dark] .mi-row input, html[data-theme=dark] .mi-row select { background: rgba(0,0,0,.3); box-shadow: inset 0 0 0 .5px rgba(255,255,255,.15); }
html[data-theme=dark] .mi-row small, html[data-theme=dark] .mi-row label { color: #a1a1a6; }
html[data-theme=dark] .mi-row[data-bad] small { color: #ff6961; }`;
let styled = false;

/** Shows the planned items with their guesses; resolves the items to add (empty if cancelled). */
export function confirmImport(plan: PlannedItem[]): Promise<MediaItem[]> {
  if (!styled) { const s = document.createElement('style'); s.textContent = CSS; document.head.appendChild(s); styled = true; }
  return new Promise((resolve) => {
    const o = pickerOverlay(() => finish([]));
    const finish = (items: MediaItem[]) => { o.close(); resolve(items); };
    o.card.classList.add('mi-card');
    o.card.parentElement?.classList.add('mi-back');
    const good = plan.filter((p) => !p.missing.length);
    o.card.append(pickerEl('h2', '', good.length === 1 ? 'Add 1 item' : `Add ${good.length} items`),
      pickerEl('p', '', 'The files stay where they are; the library keeps a link to them. Check the guessed kind.'));
    const list = pickerEl('div', 'mi-list');
    const rows: (() => MediaItem)[] = [];
    for (const p of plan) {
      const r = pickerEl('div', 'mi-row');
      const main = p.files[0].file;
      if (p.missing.length) {
        r.setAttribute('data-bad', '');
        r.append(pickerEl('b', '', main.name), pickerEl('small', '', `Missing: ${p.missing.join(', ')}. Add them together with the sheet.`));
        list.appendChild(r);
        continue;
      }
      const name = Object.assign(document.createElement('input'), { value: main.name.replace(/\.[^.]+$/, ''), title: 'Name', ariaLabel: 'Name' });
      const kind = document.createElement('select');
      kind.ariaLabel = 'Kind';
      for (const k of KINDS) kind.appendChild(Object.assign(document.createElement('option'), { value: k.id, textContent: k.label, selected: k.id === p.guess.kind }));
      const fmt = Object.assign(document.createElement('input'), { value: p.guess.format, className: 'fmt', title: 'Format', ariaLabel: 'Format' });
      const total = p.files.reduce((s, f) => s + f.file.size, 0);
      const why = p.guess.confidence > 0 ? `guess: ${p.guess.reasons.join(', ')}` : 'not recognised: choose the kind';
      const alts = p.guess.alternatives.length ? `; could be ${p.guess.alternatives.map((a) => kindLabel(a.kind)).join(' or ')}` : '';
      const tracks = p.files.length > 1 ? `${p.files.length} files, ` : '';
      const include = Object.assign(document.createElement('input'), { type: 'checkbox', checked: true });
      const inc = document.createElement('label');
      inc.append(include, `Add · ${tracks}${formatSize(total)} · ${why}${alts}`);
      r.append(name, kind, fmt, inc);
      list.appendChild(r);
      rows.push(() => {
        if (!include.checked) return null as unknown as MediaItem;
        const files: MediaFile[] = p.files.map((f) => ({ name: f.file.name, size: f.file.size, lastModified: f.file.lastModified, source: { type: 'handle', handle: f.handle } }));
        return makeItem(name.value.trim() || main.name, kind.value, fmt.value.trim().toLowerCase() || extensionOf(main.name), files);
      });
    }
    if (!plan.length) list.appendChild(pickerEl('p', 'fi-empty', 'No disk, disc or tape images found.'));
    const row = pickerEl('div', 'bp-row');
    const cancel = pickerEl('button', '', 'Cancel') as HTMLButtonElement;
    const ok = pickerEl('button', 'yes', 'Add') as HTMLButtonElement;
    ok.disabled = !rows.length;
    row.append(cancel, ok);
    o.card.append(list, row);
    cancel.addEventListener('click', () => finish([]));
    ok.addEventListener('click', () => finish(rows.map((f) => f()).filter(Boolean)));
  });
}

/** Plan, confirm and add. Resolves the items added. */
export async function importHandles(handles: FileSystemFileHandle[], fromFolder = false): Promise<MediaItem[]> {
  if (!handles.length) return [];
  const items = await confirmImport(await planImport(handles, fromFolder));
  for (const item of items) await library.add(item);
  return items;
}

export { mediaSupported };
