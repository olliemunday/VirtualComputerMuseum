// Remote library images for packages (manifest media[].url): download into media/<itemId>/, check the checksum, and
// unpack a zip/7z/rar/tar/gz when the download is an archive (media[].member names the image inside). Desktop app only:
// the page cannot download from archive.org (no CORS on some hosts, and files run to hundreds of MB).
'use strict';
const fs = require('node:fs');
const fsp = require('node:fs/promises');
const crypto = require('node:crypto');
const path = require('node:path');
const { Readable } = require('node:stream');
const { pipeline } = require('node:stream/promises');
const { spawn } = require('node:child_process');

const ID = /^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/;
const NAME = /^[^/\\\0]+\.[A-Za-z0-9]+$/;
let sevenZipPath = null;
function sevenZip() {
  if (sevenZipPath) return sevenZipPath;
  const p = require('7zip-bin').path7za.replace('app.asar' + path.sep, 'app.asar.unpacked' + path.sep);
  try { fs.accessSync(p, fs.constants.X_OK); } catch { try { fs.chmodSync(p, 0o755); } catch { /* spawn reports it */ } }   // npm can drop the exec bit
  return (sevenZipPath = p);
}
const inflight = new Map();

/** Safe relative path inside an archive (no .., no absolute). */
const safeMember = (m) => typeof m === 'string' && m.length > 0 && m.length < 241 && !m.startsWith('/') && !m.split('/').includes('..') && !m.includes('\0');

function run7z(args, onLine) {
  return new Promise((resolve, reject) => {
    const p = spawn(sevenZip(), args, { stdio: ['ignore', 'pipe', 'pipe'] });
    let err = '';
    p.stdout.on('data', (d) => onLine?.(String(d)));
    p.stderr.on('data', (d) => { err += d; });
    p.on('error', reject);
    p.on('close', (code) => (code === 0 ? resolve() : reject(new Error(`Could not unpack the download (7-Zip exit ${code}). ${err.trim().split('\n')[0] ?? ''}`.trim()))));
  });
}

async function download(spec, dest, progress) {
  const u = new URL(spec.url);
  if (u.protocol !== 'https:') throw new Error('Only https downloads are allowed.');
  const res = await fetch(u, { redirect: 'follow' });
  if (!res.ok || !res.body) throw new Error(`Download failed (${res.status} ${res.statusText || 'error'}).`);
  const algo = spec.hash ? spec.hash.slice(0, spec.hash.indexOf(':')) : null;
  const h = algo ? crypto.createHash(algo) : null;
  let done = 0;
  const out = fs.createWriteStream(dest);
  const body = Readable.fromWeb(res.body);
  body.on('data', (c) => {
    done += c.length;
    h?.update(c);
    if (done > spec.size) body.destroy(new Error('The download is bigger than the package says.'));
    progress({ phase: 'download', done, total: spec.size });
  });
  await pipeline(body, out);
  if (done !== spec.size) throw new Error(`The download is ${done} bytes; the package says ${spec.size}.`);
  if (h && h.digest('hex') !== spec.hash.slice(algo.length + 1)) throw new Error('The download does not match the package\'s checksum, so it was thrown away.');
}

/** An archive shared by several images (a 22-disk 7z): downloaded once into media/.archives/, checked, and kept. */
const archives = new Map();
function archiveFor(mediaRoot, spec, progress) {
  const dir = path.join(mediaRoot, '.archives');
  const file = path.join(dir, crypto.createHash('sha256').update(spec.url).digest('hex').slice(0, 32));
  let p = archives.get(file);
  if (!p) {
    p = (async () => {
      try { if ((await fsp.stat(file)).size === spec.size) return file; } catch { /* download it */ }
      await fsp.mkdir(dir, { recursive: true });
      try { await download(spec, file + '.part', progress); await fsp.rename(file + '.part', file); }
      catch (e) { await fsp.rm(file + '.part', { force: true }).catch(() => {}); throw e; }
      return file;
    })().finally(() => archives.delete(file));
    archives.set(file, p);
  }
  return p;
}

async function job(mediaRoot, itemId, spec, progress) {
  const dir = path.join(mediaRoot, itemId);
  const final = path.join(dir, spec.name);
  const want = spec.unpackedSize ?? (spec.member ? null : spec.size);
  try { const st = await fsp.stat(final); if (st.isFile() && (want === null || st.size === want)) return `${itemId}/${spec.name}`; } catch { /* not there yet */ }

  await fsp.mkdir(dir, { recursive: true });
  const tmp = path.join(dir, '.unpack');
  try {
    if (spec.member) {
      const arc = await archiveFor(mediaRoot, spec, progress);
      progress({ phase: 'unpack', done: 0, total: 0 });
      await fsp.rm(tmp, { recursive: true, force: true });
      // -spd: no wildcards, so a member name with [ ] * ? is taken literally.
      await run7z(['x', '-y', '-spd', `-o${tmp}`, arc, spec.member]);
      const got = path.join(tmp, ...spec.member.split('/'));
      if (!(await fsp.stat(got).catch(() => null))?.isFile()) throw new Error(`"${spec.member}" is not in the downloaded archive.`);
      await fsp.rm(final, { force: true });
      await fsp.rename(got, final);
    } else {
      const part = path.join(dir, '.download');
      try { await download(spec, part, progress); await fsp.rm(final, { force: true }); await fsp.rename(part, final); }
      finally { await fsp.rm(part, { force: true }).catch(() => {}); }
    }
  } finally {
    await fsp.rm(tmp, { recursive: true, force: true }).catch(() => {});
  }
  return `${itemId}/${spec.name}`;
}

/** Make media/<itemId>/<spec.name> exist (download + unpack once; later calls return at once). Resolves to its path under media/. */
function fetchMedia(mediaRoot, itemId, spec, progress) {
  if (!ID.test(itemId)) throw new Error('bad id');
  if (!spec || typeof spec.url !== 'string' || !NAME.test(spec.name) || spec.name.startsWith('.')) throw new Error('bad spec');
  if (!Number.isFinite(spec.size) || spec.size < 1) throw new Error('bad size');
  if (spec.hash !== undefined && !/^(sha1:[0-9a-f]{40}|sha256:[0-9a-f]{64})$/.test(spec.hash)) throw new Error('bad hash');
  if (spec.member !== undefined && !safeMember(spec.member)) throw new Error('bad member');
  const key = `${itemId}/${spec.name}`;
  let p = inflight.get(key);
  if (!p) { p = job(mediaRoot, itemId, spec, progress).finally(() => inflight.delete(key)); inflight.set(key, p); }
  return p;
}

/** Whether media/<itemId>/<spec.name> is already on disk (so no download is needed). */
async function mediaReady(mediaRoot, itemId, spec) {
  if (!ID.test(itemId) || !spec || !NAME.test(spec.name) || spec.name.startsWith('.')) return false;
  try {
    const st = await fsp.stat(path.join(mediaRoot, itemId, spec.name));
    const want = spec.unpackedSize ?? (spec.member ? null : spec.size);
    return st.isFile() && (want === null || st.size === want);
  } catch { return false; }
}

/** Delete downloaded images: media/<itemId>/ for each id, and the shared archives of the given URLs. */
async function deleteDownloads(mediaRoot, itemIds, urls) {
  for (const id of itemIds) {
    if (!ID.test(id)) throw new Error('bad id');
    if (inflightFor(id)) throw new Error('A download is still running.');
    await fsp.rm(path.join(mediaRoot, id), { recursive: true, force: true });
  }
  for (const u of urls) {
    const file = path.join(mediaRoot, '.archives', crypto.createHash('sha256').update(String(u)).digest('hex').slice(0, 32));
    await fsp.rm(file, { force: true });
  }
}
const inflightFor = (id) => [...inflight.keys()].some((k) => k.startsWith(id + '/'));

module.exports = { fetchMedia, mediaReady, deleteDownloads };
