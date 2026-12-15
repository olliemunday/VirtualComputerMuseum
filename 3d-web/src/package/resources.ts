// What a package's script may draw and play (docs/package-plan.md section 3): materials of its nodes, textures from its files,
// script canvases and media labels, and sounds. The script only sends data (Cmd in sandbox.ts); everything here checks it
// and replays it through a fixed list of canvas calls, so no script text ever reaches a canvas, a material or an audio node.
import * as THREE from 'three';
import { drawLabel } from '../media/label';
import { fitText } from '../media/label';
import type { MediaItem } from '../media/types';
import type { OpenedPackage } from './manifest';
import type { CanvasOp, Cmd, TexRef } from './sandbox';
import { readEntry } from './zip';

const IMAGE_EXT = /\.(png|jpe?g|webp)$/i;
const SOUND_EXT = /\.(ogg|mp3|wav|m4a)$/i;
const MAX_IMAGE = 8 << 20, MAX_SOUND = 4 << 20;
const STYLES = new Set(['fillStyle', 'strokeStyle', 'lineWidth', 'font', 'textAlign', 'textBaseline', 'globalAlpha']);
const NUM_OPS: Record<string, number> = { fillRect: 4, strokeRect: 4, clearRect: 4, moveTo: 2, lineTo: 2, translate: 2, scale: 2, rotate: 1, arc: 5, roundRect: 5 };
const NO_ARG_OPS = new Set(['beginPath', 'closePath', 'fill', 'stroke', 'save', 'restore']);

type Mat = THREE.Material & { color?: THREE.Color; emissive?: THREE.Color; map?: THREE.Texture | null };
type MatCmd = Extract<Cmd, { k: 'mat' }>;
type CanvasCmd = Extract<Cmd, { k: 'canvas' }>;

export class PackageResources {
  #pkg: OpenedPackage;
  #aniso: number;
  #items: () => Map<string, MediaItem>;
  #onChange: () => void;
  #assetTex = new Map<string, Promise<THREE.Texture>>();
  #canvases = new Map<number, { el: HTMLCanvasElement; tex: THREE.CanvasTexture; chain: Promise<void> }>();
  #labels = new Map<string, THREE.CanvasTexture>();
  #own = new Map<THREE.Object3D, Map<THREE.Material, THREE.Material>>();
  #buffers = new Map<string, Promise<AudioBuffer | null>>();
  #plays: number[] = [];
  #audio: AudioContext | null = null;
  #dead = false;

  constructor(pkg: OpenedPackage, o: { maxAnisotropy: number; items: () => Map<string, MediaItem>; onChange: () => void }) {
    this.#pkg = pkg; this.#aniso = o.maxAnisotropy; this.#items = o.items; this.#onChange = o.onChange;
  }

  #path(name: string, ext: RegExp, what: string): string {
    const path = this.#pkg.manifest.assets[name] ?? name;
    if (!this.#pkg.entries.has(path)) throw new Error(`${what} "${name}" is not in the package`);
    if (!ext.test(path)) throw new Error(`${what} "${name}" is not a supported file type`);
    return path;
  }

  #image(path: string): Promise<THREE.Texture> {
    let t = this.#assetTex.get(path);
    if (!t) {
      t = (async () => {
        const bytes = await readEntry(this.#pkg.src, this.#pkg.entries.get(path)!, MAX_IMAGE);
        const bmp = await createImageBitmap(new Blob([bytes as BlobPart]));
        const tex = new THREE.Texture(bmp as unknown as HTMLImageElement);
        tex.flipY = false; tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = this.#aniso; tex.needsUpdate = true;
        return tex;
      })();
      this.#assetTex.set(path, t);
      t.catch(() => this.#assetTex.delete(path));
    }
    return t;
  }

  #labelTexture(slot: string): THREE.CanvasTexture {
    let tex = this.#labels.get(slot);
    const item = this.#items().get(slot);
    const el = item ? drawLabel(item) : Object.assign(document.createElement('canvas'), { width: 4, height: 4 });
    if (!tex) {
      tex = new THREE.CanvasTexture(el);
      tex.flipY = false; tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = this.#aniso;
      this.#labels.set(slot, tex);
    } else {
      const resized = tex.image.width !== el.width || tex.image.height !== el.height;
      tex.image = el;
      if (resized) tex.dispose();   // (a texture's GPU storage is fixed at its first size: the 4x4 stand-in before the item loaded)
      tex.needsUpdate = true;
    }
    return tex;
  }

  /** The media slots changed: redraw the label textures in use. */
  refreshLabels() { for (const slot of this.#labels.keys()) this.#labelTexture(slot); this.#onChange(); }

  /** A texture now, or null while an asset still loads (it is applied when ready). */
  async #texture(ref: TexRef): Promise<THREE.Texture | null> {
    if (ref.t === 'asset') return this.#image(this.#path(ref.path, IMAGE_EXT, 'texture'));
    if (ref.t === 'canvas') return this.#canvases.get(ref.id)?.tex ?? null;
    return this.#labelTexture(ref.slot);
  }

  // ---- Materials ----
  #materialsOf(node: THREE.Object3D): Mat[] {
    // Give this node its own copy of each material first: models share materials between parts (box and lid).
    let map = this.#own.get(node);
    if (!map) { map = new Map(); this.#own.set(node, map); }
    const out: Mat[] = [];
    node.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const swap = (m: THREE.Material) => { let c = map!.get(m); if (!c) { c = m.clone(); map!.set(m, c); } return c; };
      mesh.material = Array.isArray(mesh.material) ? mesh.material.map(swap) : swap(mesh.material);
      for (const m of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) if (!out.includes(m as Mat)) out.push(m as Mat);
    });
    return out;
  }

  material(node: THREE.Object3D, c: MatCmd) {
    const mats = this.#materialsOf(node);
    for (const m of mats) {
      if (c.color !== undefined && m.color) m.color.set(c.color);
      if (c.emissive !== undefined && m.emissive) m.emissive.set(c.emissive);
      if (c.opacity !== undefined) { m.transparent = c.opacity < 1 || m.transparent; m.opacity = c.opacity; m.needsUpdate = true; }
    }
    if (c.map !== undefined) {
      if (c.map === null) { for (const m of mats) { m.map = null; m.needsUpdate = true; } }
      else void this.#texture(c.map).then((tex) => { if (this.#dead || !tex) return; for (const m of mats) { m.map = tex; m.needsUpdate = true; } this.#onChange(); })
        .catch((e) => console.warn(`[${this.#pkg.manifest.name}] ${(e as Error).message}`));
    }
    this.#onChange();
  }

  // ---- Canvases ----
  canvas(c: CanvasCmd) {
    let cv = this.#canvases.get(c.id);
    if (!cv) {
      const el = document.createElement('canvas');
      el.width = c.w; el.height = c.h;
      const tex = new THREE.CanvasTexture(el);
      tex.flipY = false; tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = this.#aniso;
      cv = { el, tex, chain: Promise.resolve() };
      this.#canvases.set(c.id, cv);
    }
    const mine = cv;
    mine.chain = mine.chain.then(() => this.#replay(mine.el, c.ops)).then(() => { if (!this.#dead) { mine.tex.needsUpdate = true; this.#onChange(); } })
      .catch((e) => console.warn(`[${this.#pkg.manifest.name}] canvas: ${(e as Error).message}`));
  }

  async #replay(el: HTMLCanvasElement, ops: CanvasOp[]) {
    const g = el.getContext('2d')!;
    const gradient = (v: unknown): string | CanvasGradient => {
      if (typeof v === 'string') return v;
      const [x0, y0, x1, y1, stops] = (v as { grad: [number, number, number, number, [number, string][]] }).grad;
      const gr = g.createLinearGradient(x0, y0, x1, y1);
      for (const [o, col] of stops) gr.addColorStop(o, col);
      return gr;
    };
    for (const op of ops) {
      const name = op[0] as string;
      const a = op.slice(1);
      const nums = a.every((x) => typeof x === 'number' && Number.isFinite(x));
      if (name === 'set') {
        const p = a[0] as string;
        if (!STYLES.has(p)) continue;
        (g as unknown as Record<string, unknown>)[p] = p === 'fillStyle' || p === 'strokeStyle' ? gradient(a[1]) : a[1];
      } else if (name in NUM_OPS) {
        if (nums && a.length === NUM_OPS[name]) (g as unknown as Record<string, (...x: number[]) => void>)[name](...(a as number[]));
      } else if (NO_ARG_OPS.has(name)) (g as unknown as Record<string, () => void>)[name]();
      else if (name === 'fillText' || name === 'strokeText') {
        const [t, x, y, mw] = a as [string, number, number, number | null];
        if (name === 'fillText') { if (mw === null) g.fillText(t, x, y); else g.fillText(t, x, y, mw); } else g.strokeText(t, x, y);
      } else if (name === 'drawImage') {
        const [ref, x, y, w, h] = a as [TexRef, number, number, number, number];
        const tex = await this.#texture(ref);
        const img = tex?.image as CanvasImageSource | undefined;
        if (img) g.drawImage(img, x, y, w, h);
      } else if (name === 'fitText') {
        const [t, x, y, w, h, maxLines, color, align] = a as [string, number, number, number, number, number, string | null, 'left' | 'center' | 'right'];
        g.save();
        const { lines, px } = fitText(g, t, w, h, maxLines);
        if (color) g.fillStyle = color;
        g.textAlign = align; g.textBaseline = 'middle';
        const cx = align === 'left' ? x : align === 'right' ? x + w : x + w / 2;
        lines.forEach((l, i) => g.fillText(l, cx, y + h / 2 + (i - (lines.length - 1) / 2) * px * 1.2));
        g.restore();
      }
    }
  }

  // ---- Sound ----
  async sound(c: Extract<Cmd, { k: 'sound' }>) {
    const now = performance.now();
    this.#plays = this.#plays.filter((t) => now - t < 1000);
    if (this.#plays.length >= 8) return;
    this.#plays.push(now);
    let buf = this.#buffers.get(c.name);
    if (!buf) {
      buf = (async () => {
        const path = this.#path(c.name, SOUND_EXT, 'sound');
        const bytes = await readEntry(this.#pkg.src, this.#pkg.entries.get(path)!, MAX_SOUND);
        this.#audio ??= new AudioContext();
        return this.#audio.decodeAudioData(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer);
      })().catch((e) => { console.warn(`[${this.#pkg.manifest.name}] ${(e as Error).message}`); return null; });
      this.#buffers.set(c.name, buf);
    }
    const b = await buf;
    const ac = this.#audio;
    if (!b || !ac || this.#dead) return;
    if (ac.state === 'suspended') void ac.resume();
    const src = ac.createBufferSource(), gain = ac.createGain();
    src.buffer = b; src.playbackRate.value = c.rate; gain.gain.value = c.volume;
    src.connect(gain).connect(ac.destination);
    src.start();
  }

  dispose() {
    this.#dead = true;
    for (const p of this.#assetTex.values()) void p.then((t) => { (t.image as ImageBitmap | undefined)?.close?.(); t.dispose(); }).catch(() => {});
    for (const c of this.#canvases.values()) c.tex.dispose();
    for (const t of this.#labels.values()) t.dispose();
    for (const map of this.#own.values()) for (const m of map.values()) m.dispose();
    void this.#audio?.close().catch(() => {});
    this.#audio = null;
  }
}
