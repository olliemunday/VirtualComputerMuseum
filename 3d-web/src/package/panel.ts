// The Objects view of the library panel (docs/package-plan.md section 5): the packages as cards. Import a .cpkg, put an
// object on the table, allow or block its script, choose the library item for each media slot, remove it.
import * as THREE from 'three';
import type { PackageInfo, Packages } from './registry';

const CSS = `
.pk { flex: 1; min-height: 0; overflow: auto; font-size: 13px; line-height: 1.4; }
.pk header { display: flex; align-items: center; gap: 8px; padding: 14px 16px 10px; }
.pk header h2 { flex: 1; margin: 0; font-size: 15px; }
.pk button { font: inherit; border: 0; border-radius: 8px; padding: 5px 10px; cursor: pointer; background: var(--mp-soft2, rgba(0,0,0,.08)); color: inherit; }
.pk button.pri { background: #0a84ff; color: #fff; font-weight: 600; }
.pk button.bad { color: #d70015; }
.pk .body {  padding: 0 16px 16px; display: grid; gap: 10px; }
.pk .empty { color: var(--mp-dim, #6e6e73); padding: 18px 0; text-align: center; }
.pk .card { background: var(--mp-soft, rgba(0,0,0,.05)); border-radius: 10px; padding: 10px 12px; display: grid; gap: 6px; }
.pk .card h3 { margin: 0; font-size: 14px; }
.pk .card .sub { color: var(--mp-dim, #6e6e73); font-size: 12px; }
.pk .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 8px; }
.pk .tile { box-shadow: inset 1px 1px 0 -.5px rgba(255,255,255,.5), inset 0 0 0 .5px rgba(255,255,255,.2); }
.pk .tile .sq { box-shadow: inset 0 0 0 .5px rgba(255,255,255,.25); }
.pk .tile { display: flex; flex-direction: column; gap: 4px; padding: 6px; text-align: left; background: var(--mp-soft, rgba(0,0,0,.05)); border-radius: 12px; }
.pk .tile:hover { background: var(--mp-soft2, rgba(0,0,0,.08)); }
.pk .tile { position: relative; }
.pk .tile .sq { position: relative; }
.pk .tile .add, .pk .tile .del { position: absolute; top: 6px; width: 24px; height: 24px; padding: 0; border-radius: 50%; display: grid; place-items: center; font-size: 16px; line-height: 1; opacity: 0; transition: opacity .15s; background: rgba(30,30,34,.45); color: #fff; backdrop-filter: blur(6px); box-shadow: inset 0 0 0 .5px rgba(255,255,255,.4); }
.pk .tile .add { right: 6px; background: #0a84ff; }
.pk .tile .del { left: 6px; }
.pk .tile .add.dl { opacity: 1; width: auto; min-width: 24px; padding: 0 8px; border-radius: 12px; font-size: 12px; font-weight: 600; }
.pk .tile .add.dl:disabled { background: rgba(30,30,34,.45); cursor: default; }
.pk .tile .ring { position: absolute; inset: 0; display: grid; place-items: center; background: rgba(20,20,24,.45); backdrop-filter: blur(4px); color: #fff; }
.pk .tile .ring svg { position: absolute; width: 56px; height: 56px; }
.pk .tile .ring span { position: relative; font: 600 13px/1 system-ui; }
.pk .tile .ring .trk { fill: none; stroke: rgba(255,255,255,.3); stroke-width: 3; }
.pk .tile .ring .arc { fill: none; stroke: #fff; stroke-width: 3; stroke-linecap: round; transition: stroke-dasharray .25s; }
.pk .tile .ring svg.spin { animation: pkspin 1s linear infinite; }
@keyframes pkspin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .pk .tile .ring svg.spin { animation: none; } }
.pk .tile .rmdl { position: absolute; bottom: 6px; right: 6px; width: 24px; height: 24px; padding: 0; border-radius: 50%; display: grid; place-items: center; font-size: 13px; opacity: 0; transition: opacity .15s; background: rgba(30,30,34,.45); color: #fff; backdrop-filter: blur(6px); }
.pk .tile:hover .rmdl, .pk .tile:focus-within .rmdl { opacity: 1; }
.pk .tile .dlbar { position: absolute; left: 0; bottom: 0; height: 4px; background: #0a84ff; transition: width .25s; }
.pk .tile:hover .add, .pk .tile:hover .del, .pk .tile:focus-within .add, .pk .tile:focus-within .del { opacity: 1; }
.pk .tile .sq { aspect-ratio: 1; border-radius: 8px; background: var(--mp-soft2, rgba(0,0,0,.06)); overflow: hidden; }
.pk .tile img { width: 100%; height: 100%; object-fit: cover; display: block; }
.pk .tile b { font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pk .grp { font-size: 12px; font-weight: 600; margin: 12px 0 6px; color: var(--mp-dim, #6e6e73); }
.pk .row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.pk .row > span { min-width: 90px; }
.pk select { font: inherit; max-width: 260px; }
.pk .tag { font-size: 11px; padding: 1px 7px; border-radius: 99px; background: rgba(10,132,255,.14); color: #0a64d8; }
.pk .tag.warn { background: rgba(255,159,10,.2); color: #a05a00; }
.pk .err { color: #d70015; }
.pk .hint { padding: 0 16px 12px; font-size: 12px; color: var(--mp-dim, #6e6e73); }
`;

/** The Objects view: cards for every package. `place` puts one on the table. Call `dispose` when it is no longer shown. */
export function packagesView(pk: Packages, place: (id: string) => void, parseGlb?: (bytes: ArrayBuffer) => Promise<THREE.Object3D>): { el: HTMLElement; dispose(): void } {
  const style = document.createElement('style');
  style.textContent = CSS;
  const box = document.createElement('div');
  box.className = 'pk';
  box.append(style);
  const view = document.createElement('div');
  box.append(view);

  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls = '', text = '') => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  };
  let message = '';

  const off = pk.onChange(() => render());
  pk.recheckLocal();

  const preview = (id: string) => parseGlb ? renderPreview(pk.modelKey(id) ?? id, () => pk.modelBytes(id), parseGlb) : Promise.resolve(null);

  const guard = async (f: () => Promise<unknown>) => {
    message = '';
    try { await f(); } catch (e) { message = e instanceof Error ? e.message : String(e); }
    render();
  };

  function tile(p: PackageInfo): HTMLElement {
    const t = el('div', 'tile');
    t.title = p.manifest.name;
    const sq = el('div', 'sq');
    const img = el('img') as HTMLImageElement;
    img.alt = '';
    img.hidden = true;
    void preview(p.id).then((u) => { if (u) { img.src = u; img.hidden = false; } });
    sq.appendChild(img);
    t.append(sq, el('b', '', p.manifest.name));
    const tag = [p.hasScript && p.consent !== 'allowed' && !p.builtin ? 'script blocked' : '', p.status === 'needs-access' ? 'needs access' : '', p.status === 'error' ? (p.error ?? 'could not load') : ''].filter(Boolean).join(', ');
    t.title = [p.manifest.name, p.manifest.description, tag].filter(Boolean).join(' · ');
    const dl = p.download, local = p.local;
    if (p.status === 'ok' && local && local.state !== 'ready') {
      // Local files (media[].local, a developer's test package): placeable only once they are in the app's media folder.
      const b = el('button', 'add dl', local.state === 'missing' ? 'File missing' : local.state === 'unavailable' ? 'Desktop app' : '…') as HTMLButtonElement;
      b.disabled = true;
      b.title = local.message ?? 'Checking for its local file…';
      t.title = [p.manifest.name, b.title].join(' · ');
      b.setAttribute('aria-label', b.title);
      sq.appendChild(b);
    } else if (p.status === 'ok' && dl && dl.state !== 'ready') {
      // Downloadable images: nothing can be done with the object until they are on disk.
      const mb = (n: number) => (n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : Math.max(1, Math.round(n / 1048576)) + ' MB');
      const b = el('button', 'add dl');
      b.style.display = dl.state === 'checking' ? 'none' : '';
      if (dl.state === 'loading') {
        // A ring that fills as the download goes, the percent in the middle; it turns while unpacking.
        const unpack = dl.done >= dl.total, frac = dl.total ? Math.min(1, dl.done / dl.total) : 0, C = 2 * Math.PI * 15;
        const wrap = el('div', 'ring');
        wrap.setAttribute('role', 'progressbar');
        wrap.setAttribute('aria-label', unpack ? 'Unpacking' : `Downloading ${Math.floor(frac * 100)}%`);
        wrap.innerHTML = `<svg viewBox="0 0 36 36"${unpack ? ' class="spin"' : ''}><circle cx="18" cy="18" r="15" class="trk"/><circle cx="18" cy="18" r="15" class="arc" stroke-dasharray="${unpack ? C * 0.25 : C * frac} ${C}" transform="rotate(-90 18 18)"/></svg><span>${unpack ? '' : Math.floor(frac * 100) + '%'}</span>`;
        wrap.title = unpack ? 'Unpacking the disk images…' : `Downloading ${Math.floor(frac * 100)}%`;
        sq.appendChild(wrap);
        t.title = wrap.title;
      } else if (dl.state === 'unavailable') {
        b.textContent = '↓'; b.disabled = true; b.title = 'Its disk images download in the Virtual Computer Museum desktop app.';
      } else {
        b.textContent = dl.state === 'error' ? 'Retry' : `↓ ${mb(dl.bytes)}`;
        b.title = dl.state === 'error' ? `${dl.error ?? 'Download failed.'} Click to try again.` : `Download the disk images (${mb(dl.bytes)}) to use ${p.manifest.name}`;
        b.onclick = (e) => { e.stopPropagation(); void guard(() => pk.download(p.id)); };
      }
      if (dl.state !== 'loading') { b.setAttribute('aria-label', b.title || b.textContent || ''); sq.appendChild(b); }
    } else if (p.status === 'ok' && dl) {
      const rm = el('button', 'rmdl');
      rm.innerHTML = '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 4h11M6 4V2.5h4V4M4 4l.6 9h6.8L12 4M6.8 6.5v4M9.2 6.5v4"/></svg>';
      rm.title = `Delete the downloaded disk images of ${p.manifest.name}`;
      rm.setAttribute('aria-label', rm.title);
      rm.onclick = (e) => { e.stopPropagation(); void guard(() => pk.deleteDownload(p.id)); };
      sq.appendChild(rm);
      const add = el('button', 'add', '+');
      add.title = `Add ${p.manifest.name} to the scene`;
      add.setAttribute('aria-label', add.title);
      add.onclick = (e) => { e.stopPropagation(); place(p.id); };
      sq.appendChild(add);
    } else if (p.status === 'ok') {
      const add = el('button', 'add', '+');
      add.title = `Add ${p.manifest.name} to the scene`;
      add.setAttribute('aria-label', add.title);
      add.onclick = (e) => { e.stopPropagation(); place(p.id); };
      sq.appendChild(add);
    }
    if (!p.builtin) {
      const del = el('button', 'del', '×');
      del.title = `Remove ${p.manifest.name}`;
      del.setAttribute('aria-label', del.title);
      del.onclick = (e) => { e.stopPropagation(); void guard(() => pk.remove(p.id)); };
      sq.appendChild(del);
    }
    t.onclick = () => { if (p.status === 'needs-access') void guard(() => pk.reauthorize(p.id)); };
    return t;
  }

  function render() {
    view.replaceChildren();
    const h = el('header');
    h.appendChild(el('h2', '', 'Objects'));
    const imp = el('button', 'pri', 'Import…');
    imp.onclick = () => void guard(() => pk.pick());
    h.append(imp);
    view.appendChild(h);
    const body = el('div', 'body');
    if (message) body.appendChild(el('div', 'err', message));
    const list = pk.list();
    if (!list.length) body.appendChild(el('div', 'empty', 'No objects yet.'));
    // Two groups: software (retail boxes, disk sets) and generic objects (an empty floppy case).
    const groups: [string, PackageInfo[]][] = [['Software', list.filter((p) => p.manifest.category !== 'generic')], ['Generic objects', list.filter((p) => p.manifest.category === 'generic')]];
    for (const [title, items] of groups) {
      if (!items.length) continue;
      body.appendChild(el('h3', 'grp', title));
      const grid = el('div', 'grid');
      for (const p of items) grid.appendChild(tile(p));
      body.appendChild(grid);
    }
    view.appendChild(body);
  }

  render();
  return { el: box, dispose: off };
}

const previews = new Map<string, Promise<string | null>>();
let pr: THREE.WebGLRenderer | null = null;

// Pictures drawn before are kept (IndexedDB, keyed by the model's crc and size): the library opens with them at once.
const PDB = 'computeum-previews';
let pdb: Promise<IDBDatabase | null> | null = null;
const previewDb = () => pdb ??= new Promise((res) => {
  const r = indexedDB.open(PDB, 1);
  r.onupgradeneeded = () => r.result.createObjectStore('p');
  r.onsuccess = () => res(r.result);
  r.onerror = () => res(null);
});
async function savedPreview(key: string): Promise<Blob | null> {
  const d = await previewDb();
  if (!d) return null;
  return new Promise((res) => {
    try {
      const q = d.transaction('p').objectStore('p').get(key);
      q.onsuccess = () => res(q.result instanceof Blob ? q.result : null);
      q.onerror = () => res(null);
    } catch { res(null); }
  });
}
async function savePreview(key: string, png: Blob) {
  const d = await previewDb();
  if (!d) return;
  try {
    const st = d.transaction('p', 'readwrite').objectStore('p');
    // (Older pictures of the same package go: the key starts with its id.)
    const id = key.split(':')[0];
    const all = st.getAllKeys();
    all.onsuccess = () => { for (const k of all.result) if (typeof k === 'string' && k !== key && k.split(':')[0] === id) st.delete(k); st.put(png, key); };
  } catch { /* best effort */ }
}

/** The model drawn once into a picture (one small shared renderer, so many cards do not each hold a GL context). */
function renderPreview(key: string, bytes: () => Promise<ArrayBuffer | null>, parse: (b: ArrayBuffer) => Promise<THREE.Object3D>): Promise<string | null> {
  let p = previews.get(key);
  if (!p) {
    p = (async () => {
      try {
        const kept = await savedPreview(key);
        if (kept) return URL.createObjectURL(kept);
        const b = await bytes();
        if (!b) return null;
        const obj = await parse(b);
        const W = 320, H = 320;
        if (!pr) { pr = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true }); pr.setSize(W, H, false); pr.outputColorSpace = THREE.SRGBColorSpace; }
        const scene = new THREE.Scene();
        scene.add(new THREE.HemisphereLight(0xffffff, 0x777788, 2.2));
        const sun = new THREE.DirectionalLight(0xffffff, 2.5); sun.position.set(2, 4, 3); scene.add(sun);
        scene.add(obj);
        const box = new THREE.Box3().setFromObject(obj), size = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
        const cam = new THREE.PerspectiveCamera(30, W / H, 0.01, 100);
        const r = Math.max(size.x, size.y, size.z) * 0.5 || 0.1;
        const d = r / Math.tan(THREE.MathUtils.degToRad(15)) * 1.5;
        cam.position.set(c.x + d * 0.6, c.y + d * 0.45, c.z + d * 0.8);
        cam.lookAt(c);
        pr.render(scene, cam);
        const png = await new Promise<Blob | null>((res) => pr!.domElement.toBlob(res, 'image/png'));
        scene.remove(obj);
        disposeObject(obj);   // (drawn: its geometry and textures are not needed again)
        if (!png) return null;
        if (key.includes(':')) void savePreview(key, png);
        return URL.createObjectURL(png);
      } catch { return null; }
    })();
    previews.set(key, p);
  }
  return p;
}

function disposeObject(root: THREE.Object3D) {
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    m.geometry?.dispose();
    for (const mat of Array.isArray(m.material) ? m.material : m.material ? [m.material] : []) {
      for (const v of Object.values(mat)) if (v instanceof THREE.Texture) v.dispose();
      mat.dispose();
    }
  });
}
