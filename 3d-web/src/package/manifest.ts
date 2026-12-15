// .cpkg manifest: types, validation, and opening a package file (docs/package-plan.md). No DOM, no three.
import { kindDef } from '../media/kinds';
import { asSource, checkPath, readEntry, readText, readZip, storedSlice, ZipError, type ByteSource, type ZipEntry, type ZipInput } from './zip';

export const API_VERSION = 1;
/** A media[].local path: one folder (the desktop app's media id rules, fetch-media.js ID) and a plain file name with an extension. */
const LOCAL = /^[A-Za-z0-9][A-Za-z0-9._-]{0,79}\/[^/\\\0]+\.[A-Za-z0-9]+$/;
/** The slot comes with its disk (stored, downloaded or a local file), as opposed to an empty place. */
export const shipped = (s: PackageMedia) => !!(s.file || s.url || s.local);
export const LIMITS = { manifestBytes: 256 << 10, scriptBytes: 512 << 10, glbBytes: 30 << 20, scriptMs: 50 };

export interface PackageMedia {
  id: string;
  /** 'item': the slot's node shows the bound disk's own look (the stock 3.5" floppy with its label and colour) in place of the model's own disk. */
  look?: 'item';
  /**
   * 'own': taken out, the disk keeps the object's own model of it (a clone of its node: Windows 3.1's printed disks).
   * Default: the stock model of its kind (generic floppy, CD) with the disk's label.
   */
  model?: 'own';
  kind: string;
  label: string;
  /** Path of a shipped image; absent = an empty slot the user binds an image to. */
  file?: string;
  /** Instead of `file`: an https URL the desktop app downloads the image from on first use (e.g. archive.org/download/...). Needs `size`. */
  url?: string;
  /**
   * Instead of `file`/`url` (developer and testing feature, desktop app only): a file already on disk, as
   * "<folder>/<file>" under the app's media folder (<userData>/media; a symlink is fine). Never downloaded or packed.
   * Needs `size`. On the website the slot shows but cannot be used.
   */
  local?: string;
  /** Download size in bytes (required with `url` and `local`). */
  size?: number;
  /** Checksum of the download, "sha1:<hex>" or "sha256:<hex>" (archive.org lists sha1); checked after it finishes. */
  hash?: string;
  /** The download is a zip/7z/etc.: path of the image inside it. Extracted by the desktop app. */
  member?: string;
  /** Size of the image after extraction (shown before it is downloaded; `size` when not an archive). */
  unpackedSize?: number;
  /** File name of the image, with extension (default: `member`'s name, else the last part of the URL). */
  name?: string;
  /** Role (key of `nodes`) of the model node that shows it. */
  node?: string;
}

export interface PackageManifest {
  format: 'computeum-package';
  version: 1;
  api: number;
  id: string;
  name: string;
  year?: number;
  author?: string;
  description?: string;
  /** Library group: 'generic' (plain objects such as an empty case) or software (default). */
  category?: 'generic';
  icon?: { art?: string };
  model: string;
  scale: number;
  nodes: Record<string, string>;
  media: PackageMedia[];
  assets: Record<string, string>;
  script?: string;
  limits: { scriptMs: number };
  footprint?: { w: number; d: number; h: number };
  clearance?: { w: number; d: number };
  suggest?: { notes?: string };
}

export class ManifestError extends Error {}

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
const ID = /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/;

function str(o: Record<string, unknown>, k: string, max: number, required = false): string | undefined {
  const v = o[k];
  if (v === undefined || v === null) { if (required) throw new ManifestError(`manifest: "${k}" is required.`); return undefined; }
  if (typeof v !== 'string' || v.length > max || (required && !v.length)) throw new ManifestError(`manifest: "${k}" must be a string of up to ${max} characters.`);
  return v;
}

function num(v: unknown, what: string, min: number, max: number): number {
  if (typeof v !== 'number' || !Number.isFinite(v) || v < min || v > max) throw new ManifestError(`manifest: ${what} must be a number from ${min} to ${max}.`);
  return v;
}

/** Validate parsed JSON into a manifest (defaults filled in). `files` are the zip's member names. */
export function parseManifest(json: unknown, files: ReadonlySet<string>): PackageManifest {
  if (!isObj(json)) throw new ManifestError('manifest: must be a JSON object.');
  if (json.format !== 'computeum-package') throw new ManifestError('manifest: "format" must be "computeum-package".');
  if (json.version !== 1) throw new ManifestError('manifest: "version" must be 1.');
  const api = json.api === undefined ? 1 : num(json.api, '"api"', 1, 1e6);
  if (api > API_VERSION) throw new ManifestError(`This package needs script API ${api}; this app has ${API_VERSION}. Update the app.`);
  const id = str(json, 'id', 64, true)!;
  if (!ID.test(id)) throw new ManifestError('manifest: "id" may use letters, digits, ".", "_" and "-" only.');
  const need = (path: string | undefined, what: string): string | undefined => {
    if (path === undefined) return undefined;
    try { checkPath(path); } catch (e) { throw new ManifestError(`manifest: ${what}: ${(e as Error).message}`); }
    if (!files.has(path)) throw new ManifestError(`manifest: ${what} "${path}" is not in the package.`);
    return path;
  };
  const model = need(str(json, 'model', 240, true), '"model"')!;
  if (!model.toLowerCase().endsWith('.glb')) throw new ManifestError('manifest: "model" must be a .glb file.');

  const nodes: Record<string, string> = {};
  if (json.nodes !== undefined) {
    if (!isObj(json.nodes)) throw new ManifestError('manifest: "nodes" must be an object of role -> node name.');
    const entries = Object.entries(json.nodes);
    if (entries.length > 256) throw new ManifestError('manifest: too many nodes (max 256).');
    for (const [role, name] of entries) {
      if (!ID.test(role)) throw new ManifestError(`manifest: node role "${role}" is not a plain name.`);
      if (typeof name !== 'string' || !name || name.length > 128) throw new ManifestError(`manifest: node "${role}" needs a GLB node name.`);
      nodes[role] = name;
    }
  }

  const media: PackageMedia[] = [];
  if (json.media !== undefined) {
    if (!Array.isArray(json.media)) throw new ManifestError('manifest: "media" must be a list.');
    if (json.media.length > 64) throw new ManifestError('manifest: too many media slots (max 64).');
    const ids = new Set<string>();
    for (const m of json.media) {
      if (!isObj(m)) throw new ManifestError('manifest: each media entry must be an object.');
      const mid = str(m, 'id', 64, true)!;
      if (!ID.test(mid)) throw new ManifestError(`manifest: media id "${mid}" is not a plain name.`);
      if (ids.has(mid)) throw new ManifestError(`manifest: media id "${mid}" is used twice.`);
      ids.add(mid);
      const kind = str(m, 'kind', 40, true)!;
      if (!kindDef(kind)) throw new ManifestError(`manifest: media "${mid}" has an unknown kind "${kind}".`);
      const node = str(m, 'node', 64);
      if (node !== undefined && !(node in nodes)) throw new ManifestError(`manifest: media "${mid}" names node role "${node}" that is not in "nodes".`);
      const file = need(str(m, 'file', 240), `media "${mid}" file`);
      const url = str(m, 'url', 1000);
      const local = str(m, 'local', 200);
      let size: number | undefined, hash: string | undefined, member: string | undefined, unpackedSize: number | undefined, dlName: string | undefined;
      if (url !== undefined) {
        if (file) throw new ManifestError(`manifest: media "${mid}" has both "file" and "url"; use one.`);
        let u: URL;
        try { u = new URL(url); } catch { throw new ManifestError(`manifest: media "${mid}" url is not a valid URL.`); }
        if (u.protocol !== 'https:') throw new ManifestError(`manifest: media "${mid}" url must be https.`);
        size = num(m.size, `media "${mid}" "size"`, 1, 1e11);
        hash = str(m, 'hash', 140)?.toLowerCase();
        if (hash !== undefined && !/^(sha1:[0-9a-f]{40}|sha256:[0-9a-f]{64})$/.test(hash)) throw new ManifestError(`manifest: media "${mid}" hash must be "sha1:<40 hex>" or "sha256:<64 hex>".`);
        member = str(m, 'member', 240);
        if (member !== undefined) { try { checkPath(member); } catch (e) { throw new ManifestError(`manifest: media "${mid}" member: ${(e as Error).message}`); } }
        unpackedSize = m.unpackedSize === undefined ? undefined : num(m.unpackedSize, `media "${mid}" "unpackedSize"`, 1, 1e11);
        const tail = (member ?? decodeURIComponent(u.pathname)).split('/').pop()!;
        dlName = str(m, 'name', 120) ?? tail;
        if (!/^[^/\\\0]+\.[A-Za-z0-9]+$/.test(dlName) || dlName.startsWith('.')) throw new ManifestError(`manifest: media "${mid}" needs a plain file "name" with an extension.`);
      }
      if (local !== undefined) {
        if (file || url !== undefined) throw new ManifestError(`manifest: media "${mid}" has "local" with "file" or "url"; use one.`);
        if (!LOCAL.test(local) || local.split('/').some((p) => p.startsWith('.'))) throw new ManifestError(`manifest: media "${mid}" local must be "<folder>/<file.ext>" under the app's media folder.`);
        size = num(m.size, `media "${mid}" "size"`, 1, 1e11);
        dlName = str(m, 'name', 120) ?? local.split('/')[1];
        if (!/^[^/\\\0]+\.[A-Za-z0-9]+$/.test(dlName) || dlName.startsWith('.')) throw new ManifestError(`manifest: media "${mid}" needs a plain file "name" with an extension.`);
      }
      media.push({ id: mid, look: str(m, 'look', 20) === 'item' ? 'item' : undefined, model: str(m, 'model', 20) === 'own' ? 'own' : undefined, kind, label: str(m, 'label', 80) ?? mid, file, url, local, size, hash, member, unpackedSize, name: dlName, node });
    }
  }

  const assets: Record<string, string> = {};
  if (json.assets !== undefined) {
    if (!isObj(json.assets)) throw new ManifestError('manifest: "assets" must be an object of name -> path.');
    for (const [k, p] of Object.entries(json.assets)) {
      if (typeof p !== 'string') throw new ManifestError(`manifest: asset "${k}" must be a path.`);
      assets[k] = need(p, `asset "${k}"`)!;
    }
  }

  let icon: PackageManifest['icon'];
  if (json.icon !== undefined) {
    if (!isObj(json.icon)) throw new ManifestError('manifest: "icon" must be an object.');
    icon = { art: need(str(json.icon, 'art', 240), '"icon.art"') };
  }

  const script = need(str(json, 'script', 240), '"script"');
  let scriptMs = LIMITS.scriptMs / 2.5;
  if (json.limits !== undefined) {
    if (!isObj(json.limits)) throw new ManifestError('manifest: "limits" must be an object.');
    if (json.limits.scriptMs !== undefined) scriptMs = Math.min(LIMITS.scriptMs, num(json.limits.scriptMs, '"limits.scriptMs"', 1, 1e4));
  }

  const box = (v: unknown, what: string, keys: string[]): Record<string, number> | undefined => {
    if (v === undefined) return undefined;
    if (!isObj(v)) throw new ManifestError(`manifest: "${what}" must be an object.`);
    return Object.fromEntries(keys.map((k) => [k, num(v[k], `"${what}.${k}"`, 0, 10)]));
  };
  const suggest = isObj(json.suggest) ? { notes: str(json.suggest, 'notes', 1000) } : undefined;

  return {
    format: 'computeum-package', version: 1, api, id,
    name: str(json, 'name', 80, true)!,
    year: json.year === undefined ? undefined : num(json.year, '"year"', 1900, 2200),
    author: str(json, 'author', 80), description: str(json, 'description', 400),
    category: json.category === 'generic' ? 'generic' : undefined,
    icon, model, scale: json.scale === undefined ? 1 : num(json.scale, '"scale"', 1e-3, 1e3),
    nodes, media, assets, script, limits: { scriptMs },
    footprint: box(json.footprint, 'footprint', ['w', 'd', 'h']) as PackageManifest['footprint'],
    clearance: box(json.clearance, 'clearance', ['w', 'd']) as PackageManifest['clearance'],
    suggest,
  };
}

export interface OpenedPackage {
  manifest: PackageManifest;
  entries: Map<string, ZipEntry>;
  /** The package file, read by range (a Blob, or a built-in on the server: zip.ts urlSource). */
  src: ByteSource;
  /** Byte range of a stored member (a disk image) inside the package file. */
  range(path: string): Promise<{ offset: number; size: number }>;
}

/** Open a .cpkg: read the directory, validate the manifest, check sizes. Throws ZipError or ManifestError with a plain message. */
export async function openPackage(input: ZipInput): Promise<OpenedPackage> {
  const blob = asSource(input);
  const list = await readZip(blob);
  const entries = new Map(list.map((e) => [e.name, e]));
  const m = entries.get('manifest.json');
  if (!m) throw new ZipError('manifest.json is missing.');
  if (m.size > LIMITS.manifestBytes) throw new ManifestError('manifest.json is too large.');
  let json: unknown;
  try { json = JSON.parse(await readText(blob, m, LIMITS.manifestBytes)); }
  catch (e) { throw new ManifestError(`manifest.json is not valid JSON: ${(e as Error).message}`); }
  const manifest = parseManifest(json, new Set(entries.keys()));
  if (entries.get(manifest.model)!.size > LIMITS.glbBytes) throw new ManifestError(`The model is over ${LIMITS.glbBytes >> 20} MB.`);
  if (manifest.script && entries.get(manifest.script)!.size > LIMITS.scriptBytes) throw new ManifestError('The script is over 512 KB.');
  for (const mm of manifest.media)
    if (mm.file && entries.get(mm.file)!.method !== 0) throw new ManifestError(`media "${mm.id}": ${mm.file} must be stored uncompressed (zip -0).`);
  return {
    manifest, entries, src: blob,
    range: (path) => {
      const e = entries.get(path);
      if (!e) throw new ZipError(`${path} is not in the package.`);
      return storedSlice(blob, e);
    },
  };
}

const models = new WeakMap<OpenedPackage, Promise<Uint8Array>>();
/** The package's GLB, read once (every copy on the table and the library preview share it): a fresh buffer each call. */
export function modelBytes(pkg: OpenedPackage): Promise<ArrayBuffer> {
  let p = models.get(pkg);
  if (!p) {
    p = readEntry(pkg.src, pkg.entries.get(pkg.manifest.model)!, LIMITS.glbBytes);
    p.catch(() => models.delete(pkg));
    models.set(pkg, p);
  }
  return p.then((b) => b.slice().buffer as ArrayBuffer);
}
