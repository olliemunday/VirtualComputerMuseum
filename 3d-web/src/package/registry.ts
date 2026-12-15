// Imported packages as accessories: import (picker or drop), the script consent, load at startup, remove.
// docs/package-plan.md section 5. The accessory list itself is accessories.ts registerAccessory; the records are store.ts.
import { registerAccessory, unregisterAccessory, type Accessories } from '../accessories';
import { library } from '../media/library';
import { clearRemoteReady, markRemoteReady, prepareItem, remoteOnDisk } from '../media/prepare';
import { slots as slotState } from '../media/slots';
import { sceneSpawner } from '../media/scene-hook';
import { deleteNativeDownloads, nativeStore } from '../vm/native';
import { ManifestError, modelBytes, openPackage, shipped, type OpenedPackage, type PackageManifest } from './manifest';
import { packageAccessory } from './accessory';
import { copiesOf, ensureTemplates, forgetPackage, localMissing, localReady, templateId, templateIds, templatesReady } from './media';
import { deletePackage, getPackage, listPackages, putPackage, type Consent, type PackageRecord } from './store';
import { readEntry, urlSource, ZipError } from './zip';

export type PackageStatus = 'ok' | 'needs-access' | 'error';
export interface PackageInfo {
  id: string;
  manifest: PackageManifest;
  consent: Consent;
  hasScript: boolean;
  /** Shipped with the app: always there, no script prompt, cannot be removed. */
  builtin?: boolean;
  status: PackageStatus;
  error?: string;
  /** Its media slots; `template`: the library item holding a shipped slot's bytes (each object on the table has its own copy). */
  slots: { id: string; label: string; kind: string; shipped: boolean; template: string | null }[];
  /** Only for a package with downloadable images (media[].url): it cannot go on the table until they are on disk. */
  download?: DownloadInfo;
  /**
   * Only for a package with local files (media[].local, a developer/testing feature): whether they are in the desktop
   * app's media folder. It cannot go on the table until they are; nothing is downloaded.
   */
  local?: { state: 'unavailable' | 'checking' | 'missing' | 'ready'; message?: string };
}
export interface DownloadInfo {
  /** unavailable: not the desktop app · checking · needed · loading · ready · error */
  state: 'unavailable' | 'checking' | 'needed' | 'loading' | 'ready' | 'error';
  /** Bytes downloaded and in all (while loading). */
  done: number;
  total: number;
  /** Total download size in bytes (distinct URLs). */
  bytes: number;
  error?: string;
}

const MAX_ICON = 256 << 10;
type Perm = { queryPermission?(o: { mode: 'read' }): Promise<PermissionState>; requestPermission?(o: { mode: 'read' }): Promise<PermissionState> };

async function sha256(bytes: Uint8Array): Promise<string> {
  const d = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes as BufferSource));
  return [...d].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** A data: URL for the icon art, or undefined (only PNG, JPEG and WebP by their first bytes; never SVG). */
async function iconUrl(pkg: OpenedPackage): Promise<string | undefined> {
  const art = pkg.manifest.icon?.art;
  const e = art && pkg.entries.get(art);
  if (!e || e.size > MAX_ICON) return undefined;
  const b = await readEntry(pkg.src, e, MAX_ICON);
  const mime = b[0] === 0x89 && b[1] === 0x50 ? 'image/png' : b[0] === 0xff && b[1] === 0xd8 ? 'image/jpeg'
    : b[0] === 0x52 && b[1] === 0x49 && b[8] === 0x57 ? 'image/webp' : null;
  if (!mime) return undefined;
  let bin = '';
  for (const x of b) bin += String.fromCharCode(x);
  return `data:${mime};base64,${btoa(bin)}`;
}

export const iconSvg = (url: string) => `<image href="${url}" x="4" y="4" width="40" height="40" preserveAspectRatio="xMidYMid meet"/>`;

export function initPackages(o: {
  acc: Accessories;
  /** The app's confirm dialog (switcher.confirm): true = the confirm button. */
  confirm(message: string, label: string): Promise<boolean>;
}) {
  const state = new Map<string, { rec: PackageRecord; status: PackageStatus; error?: string }>();
  const builtins = new Map<string, PackageInfo>();
  const opened = new Map<string, OpenedPackage>();
  const listeners = new Set<() => void>();
  const changed = () => { for (const cb of listeners) cb(); };

  // ---- Downloadable images (media[].url): the object cannot be added until they are on disk ----
  const downloads = new Map<string, DownloadInfo>();
  const remoteSlots = (m: PackageManifest) => m.media.filter((x) => x.url);
  const distinctBytes = (m: PackageManifest) => [...new Map(remoteSlots(m).map((x) => [x.url!, x.size!])).values()].reduce((a, b) => a + b, 0);
  const locals = new Map<string, NonNullable<PackageInfo['local']>>();
  const attachDownloads = (l: PackageInfo[]): PackageInfo[] => l.map((p) => ({
    ...p, ...(downloads.has(p.id) ? { download: { ...downloads.get(p.id)! } } : {}), ...(locals.has(p.id) ? { local: { ...locals.get(p.id)! } } : {}),
  }));

  /** Are a package's local files (media[].local) in the desktop app's media folder? Checked at startup and after an import. */
  async function checkLocal(m: PackageManifest) {
    const want = m.media.filter((x) => x.local);
    if (!want.length) { locals.delete(m.id); return; }
    if (!nativeStore()) { locals.set(m.id, { state: 'unavailable', message: localMissing(want[0]) }); changed(); return; }
    if (locals.get(m.id)?.state !== 'ready') { locals.set(m.id, { state: 'checking' }); changed(); }   // (a recheck of a found file shows no flicker)
    for (const x of want) {
      if (!(await localReady(x))) { locals.set(m.id, { state: 'missing', message: localMissing(x) }); changed(); return; }
    }
    locals.set(m.id, { state: 'ready' }); changed();
  }
  const remoteItems = async (m: PackageManifest) => (await Promise.all(remoteSlots(m).map((x) => library.get(templateId(m.id, x.id))))).filter((i): i is NonNullable<typeof i> => !!i);

  /** Work out whether a package's images are on disk already (at startup, after an import). */
  async function checkDownload(m: PackageManifest) {
    if (!remoteSlots(m).length) { downloads.delete(m.id); return; }
    const bytes = distinctBytes(m), base = { done: 0, total: bytes, bytes };
    if (!nativeStore()) { downloads.set(m.id, { ...base, state: 'unavailable' }); changed(); return; }
    downloads.set(m.id, { ...base, state: 'checking' }); changed();
    await templatesReady(m.id);   // (a built-in's are written in the background)
    const items = await remoteItems(m);
    let ok = items.length === remoteSlots(m).length;
    for (const i of items) if (ok && !(await remoteOnDisk(i))) ok = false;
    if (ok) for (const i of items) markRemoteReady(i.id);
    downloads.set(m.id, { ...base, state: ok ? 'ready' : 'needed' }); changed();
  }

  /** Delete a package's downloaded images (and the shared archive); the button goes back to Download. */
  async function deleteDownload(id: string) {
    const m = opened.get(id)?.manifest, cur = downloads.get(id);
    if (!m || cur?.state !== 'ready') return;
    if (o.acc.has(`pkg:${id}`)) throw new Error(`Take ${m.name} off the table first.`);
    const items = await remoteItems(m);
    // (Its objects' disks read the downloaded files: none may be in use.)
    if ((await copiesOf(templateIds(m))).some((i) => slotState.where(i.id) || sceneSpawner()?.holds(i.id))) throw new Error('A disk from it is in a drive or on the table. Put it away first.');
    if (!(await o.confirm(`Delete the downloaded disk images of "${m.name}" (${Math.max(1, Math.round(cur.bytes / 1048576))} MB)? You can download them again.`, 'Delete'))) return;
    await deleteNativeDownloads(items.map((i) => i.id), [...new Set(remoteSlots(m).map((x) => x.url!))]);
    for (const i of items) clearRemoteReady(i.id);
    downloads.set(id, { ...cur, state: 'needed', done: 0 });
    changed();
  }

  /** Download (and unpack) every remote image of a package; progress shows on its tile. */
  async function download(id: string) {
    const m = opened.get(id)?.manifest, cur = downloads.get(id);
    if (!m || !cur || (cur.state !== 'needed' && cur.state !== 'error')) return;
    const got = new Map<string, number>();
    const set = (patch: Partial<DownloadInfo>) => { downloads.set(id, { ...downloads.get(id)!, ...patch }); changed(); };
    set({ state: 'loading', done: 0, error: undefined });
    for (const item of await remoteItems(m)) {
      const r = await prepareItem(item, () => {}, (p) => {
        if (p.phase !== 'download') return;
        got.set(p.url, p.done);
        const done = [...got.values()].reduce((a, b) => a + b, 0), pct = (n: number) => Math.floor((n / cur.bytes) * 100);
        if (pct(done) !== pct(downloads.get(id)!.done)) set({ done });   // redraw the tile once per percent
      });
      if (typeof r === 'string') { set({ state: 'error', error: r }); return; }
      markRemoteReady(item.id);
    }
    set({ state: 'ready', done: cur.bytes });
  }

  async function fileOf(rec: PackageRecord, request = false): Promise<Blob | 'needs-access'> {
    if (rec.blob) return rec.blob;
    const h = rec.handle as (FileSystemFileHandle & Perm) | undefined;
    if (!h) throw new Error('The package file is gone.');
    let p = (await h.queryPermission?.({ mode: 'read' })) ?? 'granted';
    if (p !== 'granted' && request) p = (await h.requestPermission?.({ mode: 'read' })) ?? 'denied';
    if (p !== 'granted') return 'needs-access';
    return h.getFile();
  }

  /** Make the accessory for a record. Returns the opened package. */
  async function register(rec: PackageRecord, file: Blob): Promise<OpenedPackage> {
    const pkg = await openPackage(file);
    opened.set(rec.id, pkg);
    let consent = rec.consent;
    if (pkg.manifest.script) {
      // The script on disk must be the one the user allowed.
      const hash = await sha256(await readEntry(pkg.src, pkg.entries.get(pkg.manifest.script)!));
      if (consent === 'allowed' && rec.scriptHash !== hash) consent = 'none';
      rec.scriptHash = hash;
    }
    rec.consent = consent;
    await ensureTemplates(pkg, rec.handle);
    void checkDownload(pkg.manifest);
    void checkLocal(pkg.manifest);
    registerAccessory(packageAccessory(pkg, { scriptAllowed: consent === 'allowed', icon: rec.icon ? iconSvg(rec.icon) : undefined }));
    return pkg;
  }

  async function activate(rec: PackageRecord, request = false) {
    try {
      const f = await fileOf(rec, request);
      if (f === 'needs-access') { state.set(rec.id, { rec, status: 'needs-access' }); unregisterAccessory(`pkg:${rec.id}`); }
      else { await register(rec, f); state.set(rec.id, { rec, status: 'ok' }); }
    } catch (e) {
      unregisterAccessory(`pkg:${rec.id}`);
      state.set(rec.id, { rec, status: 'error', error: e instanceof Error ? e.message : String(e) });
    }
    changed();
  }

  async function load() {
    await Promise.all((await listPackages()).map((rec) => activate(rec)));
  }

  /** Items the package's own files made: its templates and every object's copy of them (wherever they are). */
  async function removeShipped(m: PackageManifest) {
    const ts = templateIds(m);
    for (const c of await copiesOf(ts)) await library.remove(c.id).catch(() => { /* in use or already gone */ });
    for (const id of ts) await library.remove(id).catch(() => { /* in use or already gone */ });
  }

  async function importFile(file: Blob & { name?: string }, handle?: FileSystemFileHandle): Promise<PackageInfo> {
    let pkg: OpenedPackage;
    try { pkg = await openPackage(file); }
    catch (e) {
      if (e instanceof ZipError || e instanceof ManifestError) throw new Error(`${file.name ?? 'This file'} is not a usable package: ${e.message}`);
      throw e;
    }
    const m = pkg.manifest;
    const old = await getPackage(m.id);
    let consent: Consent = 'none';
    let scriptHash: string | null = null;
    if (m.script) {
      scriptHash = await sha256(await readEntry(pkg.src, pkg.entries.get(m.script)!));
      if (old && old.consent === 'allowed' && old.scriptHash === scriptHash) consent = 'allowed';
      else {
        const by = m.author ? ` by ${m.author}` : '';
        const ok = await o.confirm(
          `"${m.name}"${by} comes with a script. Scripts run in a sandbox with time and memory limits: they can move, recolour and draw on this object, play its sounds and take its disks out, and nothing else. They cannot reach the network, your files or other packages. Allow it? (Without it, the object is added as a plain model.)`,
          'Allow Script');
        consent = ok ? 'allowed' : 'declined';
      }
    }
    if (old) {   // the same package again replaces it (and what its old file made)
      if (o.acc.has(`pkg:${m.id}`)) o.acc.remove(`pkg:${m.id}`);
      await removeShipped(old.manifest);
      forgetPackage(m.id);
    }
    const rec: PackageRecord = {
      id: m.id, manifest: m, scriptHash, consent, added: Date.now(),
      ...(handle ? { handle } : { blob: file as Blob }),
      icon: await iconUrl(pkg),
    };
    await putPackage(rec);
    await activate(rec);
    return info(m.id)!;
  }

  async function remove(id: string) {
    const s = state.get(id);
    if (!s) return false;
    const hasMedia = s.rec.manifest.media.some(shipped);
    const ok = await o.confirm(`Remove "${s.rec.manifest.name}"?${hasMedia ? ' The disks and discs it brought are removed from your library too.' : ''} Your own files are never touched.`, 'Remove');
    if (!ok) return false;
    if (o.acc.has(`pkg:${id}`)) o.acc.remove(`pkg:${id}`);
    unregisterAccessory(`pkg:${id}`);
    await removeShipped(s.rec.manifest);
    forgetPackage(id);
    await deletePackage(id);
    downloads.delete(id);
    locals.delete(id);
    state.delete(id);
    changed();
    return true;
  }

  async function setConsent(id: string, allowed: boolean) {
    const s = state.get(id);
    if (!s) return;
    s.rec.consent = allowed ? 'allowed' : 'declined';
    await putPackage(s.rec);
    if (o.acc.has(`pkg:${id}`)) o.acc.remove(`pkg:${id}`);   // it respawns with (or without) its script
    await activate(s.rec);
  }

  const info = (id: string): PackageInfo | undefined => {
    const s = state.get(id);
    if (!s) return undefined;
    const m = s.rec.manifest;
    return {
      id, manifest: m, consent: s.rec.consent, hasScript: !!m.script, status: s.status, error: s.error,
      slots: m.media.map((x) => ({ id: x.id, label: x.label, kind: x.kind, shipped: shipped(x), template: shipped(x) ? templateId(id, x.id) : null })),
    };
  };

  /** Packages dropped on the page (a .cpkg file), linked through their handle where the browser has one. */
  function acceptDrops(report: (e: unknown) => void) {
    const hasPkg = (dt: DataTransfer | null) => !!dt && [...dt.items].some((i) => i.kind === 'file' && (i.type === '' || i.type === 'application/octet-stream' || i.type === 'application/zip'));
    addEventListener('dragover', (e) => { if (hasPkg(e.dataTransfer)) e.preventDefault(); });
    addEventListener('drop', (e) => {
      if (!hasPkg(e.dataTransfer)) return;
      const items = [...e.dataTransfer!.items].filter((i) => i.kind === 'file');
      // Handles must be asked for during the event.
      const jobs = items.map((i) => ({ h: (i as unknown as { getAsFileSystemHandle?(): Promise<FileSystemHandle | null> }).getAsFileSystemHandle?.(), f: i.getAsFile() }));
      let any = false;
      for (const j of jobs) if (j.f && /\.cpkg$/i.test(j.f.name)) any = true;
      if (!any) return;
      e.preventDefault();
      void (async () => {
        for (const j of jobs) {
          if (!j.f || !/\.cpkg$/i.test(j.f.name)) continue;
          try {
            const h = await j.h?.catch(() => null);
            await importFile(j.f, h && h.kind === 'file' ? h as FileSystemFileHandle : undefined);
          } catch (err) { report(err); }
        }
      })();
    });
  }

  /** The file picker (a click). Resolves the imported packages; throws the first failure. */
  async function pick(): Promise<PackageInfo[]> {
    const w = window as unknown as { showOpenFilePicker?(o: unknown): Promise<FileSystemFileHandle[]> };
    const out: PackageInfo[] = [];
    if (w.showOpenFilePicker) {
      let hs: FileSystemFileHandle[];
      try { hs = await w.showOpenFilePicker({ multiple: true, types: [{ description: 'Virtual Computer Museum package', accept: { 'application/octet-stream': ['.cpkg'] } }] }); }
      catch { return out; }   // cancelled
      for (const h of hs) out.push(await importFile(await h.getFile(), h));
      return out;
    }
    const input = Object.assign(document.createElement('input'), { type: 'file', accept: '.cpkg', multiple: true });
    const files = await new Promise<File[]>((res) => { input.onchange = () => res([...(input.files ?? [])]); input.oncancel = () => res([]); input.click(); });
    for (const f of files) out.push(await importFile(f));
    return out;
  }

  /**
   * Packages shipped with the app (public/packages/): no consent (they are the app's own), not stored, not removable.
   * All at once, each read by range (a few small requests: a big one's disk images are not fetched); each object is in
   * the library as soon as its package is open. Its disk templates are written in the background (on a first run that
   * reads the images once; a spawn waits for them).
   */
  async function loadBuiltIns(list: { file: string; icon?: string }[]) {
    await Promise.all(list.map(async (b) => {
      try {
        const pkg = await openPackage(await urlSource(`/packages/${b.file}`));
        const m = pkg.manifest;
        void ensureTemplates(pkg).catch(() => undefined);
        void checkLocal(m);
        void checkDownload(m);   // (says 'checking' at once: no "+" before its images are known to be on disk)
        registerAccessory(packageAccessory(pkg, { scriptAllowed: true, icon: b.icon }));
        opened.set(m.id, pkg);
        builtins.set(m.id, { id: m.id, manifest: m, consent: 'allowed', hasScript: !!m.script, builtin: true, status: 'ok',
          slots: m.media.map((x) => ({ id: x.id, label: x.label, kind: x.kind, shipped: shipped(x), template: shipped(x) ? templateId(m.id, x.id) : null })) });
        changed();
      } catch (e) { console.warn(`[package] built-in ${b.file}:`, e instanceof Error ? e.message : e); }
    }));
  }

  const api = {
    loadBuiltIns,
    /** The package's GLB bytes (for a preview), or null if it is not loaded. */
    async modelBytes(id: string): Promise<ArrayBuffer | null> {
      const p = opened.get(id);
      return p ? modelBytes(p) : null;
    },
    /** A key that changes when the package's model does (for a saved preview). */
    modelKey(id: string): string | null {
      const p = opened.get(id), e = p?.entries.get(p.manifest.model);
      return e ? `${id}:${e.crc}:${e.size}` : null;
    },
    list: (): PackageInfo[] => attachDownloads([...[...builtins.values()], ...[...state.keys()].map((id) => info(id)!)].sort((a, b) => a.manifest.name.localeCompare(b.manifest.name))),
    onChange(cb: () => void) { listeners.add(cb); return () => listeners.delete(cb); },
    /** Look again for every package's local files (the panel opening: the developer may have put one in place since). */
    recheckLocal() { for (const p of opened.values()) if (p.manifest.media.some((x) => x.local)) void checkLocal(p.manifest); },
    download, deleteDownload, importFile, pick, remove, setConsent, acceptDrops,
    /** Ask for access to a package file the browser forgot permission for (needs a click). */
    async reauthorize(id: string) { const s = state.get(id); if (s) await activate(s.rec, true); },
    load,
  };
  return api;
}
export type Packages = ReturnType<typeof initPackages>;
