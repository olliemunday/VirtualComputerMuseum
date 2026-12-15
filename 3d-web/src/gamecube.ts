// The Nintendo GameCube: Dolphin (external-sources/dolphin_web, its prebuilt WebAssembly core and engine)
// running in a hidden same-origin iframe (public/gamecube/embed.html, installed by
// ../emulators/gamecube/package.sh). The engine renders into its own worker-owned canvas; each frame it
// presents is copied (on the GPU) into a canvas here, which is the model's screen texture.
//
// Why an iframe rather than importing the engine: dolphin_web reads every option from its page's query
// string and keeps page-wide state (globals, storage keys, relative URLs for its core and workers). In its own
// document it runs exactly as on its own site, and the config below becomes that query string.
//
// Performance comes from configuration, not code: leave GameCubeConfig empty and the engine picks its
// measured defaults (WebGPU hardware renderer where available with a software fallback, dual-core, cached
// interpreter + wasm JIT, display pacing, per-game renderer profiles). The page must be cross-origin isolated
// (SharedArrayBuffer), which server/ already does for every response, the iframe included.
import { clearScreen, markScreenDirty, setScreenSource } from './screen';

export type GameCubeConfig = {
  /**
   * The disc to start: a URL (under /vms/, say), streamed once into the browser's private file system and read
   * from there afterwards. Without one, powering on asks for a disc file (.iso, .gcm, .rvz, .ciso, .gcz).
   */
  disc?: string;
  /** Renderer. 'auto' (default): WebGPU hardware if the GPU allows it, else software; per-game profiles apply. */
  video?: 'auto' | 'wgpu' | 'software';
  /** 'dual' (default) runs the GPU thread beside the CPU thread; 'single' for debugging. */
  cpu?: 'dual' | 'single';
  /** Emulation speed: 1 = real time (default), 'unlimited' to run unthrottled. */
  speed?: number | 'unlimited';
  /** Apply the measured per-game renderer (game-profiles.js) when `video` is 'auto'. Default true. */
  autoProfile?: boolean;
  /** Audio path: 'legacy' (default; the engine's own pump) or 'worklet' (an AudioWorklet fed from a SharedArrayBuffer). */
  audioTransport?: 'legacy' | 'worklet';
  /** 16:9 output for games that support it. */
  widescreen?: boolean;
  /** Any other engine query parameter (see external-sources/dolphin_web/web/src/core-host.js requested*()). */
  engine?: Record<string, string>;
};

/** The defaults: nothing set, so the engine's own measured choices apply. */
export const GAMECUBE_DEFAULT: GameCubeConfig = {};

/** The engine's query string for a config. ?gc_<name>=<value> on the 3D page adds or overrides any engine option. */
export function engineQuery(config: GameCubeConfig, page: URLSearchParams = new URLSearchParams(location.search)): URLSearchParams {
  const q = new URLSearchParams();
  if (config.video && config.video !== 'auto') q.set('video', config.video === 'wgpu' ? 'wgpu' : 'software');
  if (config.cpu) q.set('cpu', config.cpu);
  if (config.speed !== undefined && config.speed !== 1) q.set('speed', String(config.speed));
  if (config.autoProfile === false) q.set('autoprofile', '0');
  if (config.audioTransport === 'worklet') q.set('audiotransport', 'worklet');
  for (const [k, v] of Object.entries(config.engine ?? {})) q.set(k, v);
  for (const [k, v] of page) if (k.startsWith('gc_') && k.length > 3) q.set(k.slice(3), v);
  return q;
}

/** What public/gamecube/embed.js puts on its window. */
type Embed = {
  ready: Promise<void>;
  readonly canvas: HTMLCanvasElement;
  readonly running: boolean;
  boot(disc: File | string, onProgress?: (fraction: number) => void): Promise<{ name: string; gameId?: string; videoBackend: string }>;
  pause(): void;
  resume(): void;
  reset(): void;
  setMuted(muted: boolean): Promise<void>;
  setWidescreen(on: boolean): void;
  key(down: boolean, code: string): boolean;
  releaseKeys(): void;
  stats(): { coreFps?: number; presentationFps?: number; gameSpeed?: number; videoBackend: string; cpuThread: boolean };
  on(kind: 'frame' | 'status', fn: (value: unknown) => void): () => void;
  stop(): void;
};

export type GameCubeStatus = 'stopped' | 'starting' | 'running' | 'error';

export type GameCube = {
  readonly status: GameCubeStatus;
  /** Start with the configured disc, or the given file. Call from the power button's click (it unlocks audio). */
  start(disc?: File): Promise<void>;
  stop(): void;
  reset(): void;
  /** Keyboard codes (KeyboardEvent.code): X/Z = A/B, V/B = X/Y, Enter = Start, Q/E = L/R, C = Z, WASD = stick, IJKL = C-stick, arrows = D-pad. */
  key(down: boolean, code: string): boolean;
  releaseKeys(): void;
  stats(): ReturnType<Embed['stats']> | null;
};

export function initGameCube(config: GameCubeConfig, callbacks: { onStatus?: (s: GameCubeStatus, detail?: string) => void } = {}): GameCube {
  let status: GameCubeStatus = 'stopped';
  let frame: HTMLIFrameElement | null = null;
  let embed: Embed | null = null;
  let unsubscribe: (() => void) | null = null;
  // The screen texture: same document as three.js, so CanvasTexture takes it as is.
  const picture = document.createElement('canvas');
  picture.width = 640; picture.height = 480;
  const ctx = picture.getContext('2d', { alpha: false })!;
  const set = (s: GameCubeStatus, detail?: string) => { status = s; callbacks.onStatus?.(s, detail); };

  // Each presented frame: one GPU copy from the engine's canvas (a placeholder for its worker's OffscreenCanvas;
  // Chrome reads it across same-origin documents for both its WebGPU and 2D paths) into ours.
  let pending = false;
  const present = () => {
    pending = false;
    const src = embed?.canvas;
    if (!src || !src.width || !src.height) return;
    if (picture.width !== src.width || picture.height !== src.height) { picture.width = src.width; picture.height = src.height; }
    ctx.drawImage(src, 0, 0);
    markScreenDirty();
  };

  async function start(disc?: File) {
    if (status === 'starting' || status === 'running') return;
    const source = disc ?? config.disc;
    if (!source) throw new Error('GameCube: no disc');
    set('starting');
    const url = new URL('gamecube/embed.html', document.baseURI);
    url.search = engineQuery(config).toString();
    const f = frame = document.createElement('iframe');
    f.src = url.href;
    f.title = 'GameCube emulator';
    f.allow = 'autoplay; gamepad';
    f.tabIndex = -1;
    // In the layout and on screen (behind the 3D canvas, invisible) so the browser does not throttle its rendering.
    f.style.cssText = 'position:fixed;left:0;top:0;width:640px;height:480px;border:0;opacity:0;pointer-events:none;z-index:-1';
    document.body.appendChild(f);
    try {
      await new Promise<void>((resolve, reject) => { f.onload = () => resolve(); f.onerror = () => reject(new Error('GameCube page failed to load')); });
      const win = f.contentWindow as (Window & { dolphinEmbed?: Embed }) | null;
      for (let i = 0; !win?.dolphinEmbed && i < 200; i++) await new Promise((r) => setTimeout(r, 25));
      if (frame !== f) return;   // stopped meanwhile
      const e = embed = win?.dolphinEmbed ?? null;
      if (!e) throw new Error('GameCube emulator did not load');
      await e.ready;
      await e.setMuted(false).catch(() => {});   // the power click's activation reaches it through allow="autoplay"
      if (config.widescreen) e.setWidescreen(true);
      unsubscribe = e.on('frame', () => { if (!pending) { pending = true; requestAnimationFrame(present); } });
      setScreenSource(picture);
      const game = await e.boot(source, (p) => callbacks.onStatus?.('starting', `Copying disc… ${Math.round(p * 100)}%`));
      if (frame !== f) return;
      console.info(`GameCube: ${game.name}${game.gameId ? ` (${game.gameId})` : ''}, ${game.videoBackend}`);
      set('running');
    } catch (err) {
      if (frame !== f) return;
      const message = err instanceof Error ? err.message : String(err);
      console.error('GameCube:', message);
      stop();
      set('error', message);
    }
  }

  function stop() {
    unsubscribe?.(); unsubscribe = null;
    try { embed?.stop(); } catch { /* already gone */ }
    embed = null;
    frame?.remove(); frame = null;   // ends its workers and audio
    if (status !== 'error') set('stopped');
    clearScreen();
  }

  return {
    get status() { return status; },
    start,
    stop,
    reset: () => embed?.reset(),
    key: (down, code) => embed?.key(down, code) ?? false,
    releaseKeys: () => embed?.releaseKeys(),
    stats: () => embed?.stats() ?? null,
  };
}

/** Ask for a disc file (from a click: browsers only open the picker from a user gesture). Null if none was chosen. */
export function pickDisc(): Promise<File | null> {
  return new Promise((resolve) => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.iso,.gcm,.rvz,.ciso,.gcz,.wbfs,.wia,.dol,.elf';
    input.addEventListener('change', () => resolve(input.files?.[0] ?? null), { once: true });
    input.addEventListener('cancel', () => resolve(null), { once: true });
    input.click();
  });
}

/**
 * Keyboard capture for the GameCube: click the screen to play (keys go to the console), Esc gives them back.
 * There is no mouse to capture, so no pointer lock. `isScreenHit` says whether a click landed on the screen.
 */
export function captureGameCubeKeys(canvas: HTMLCanvasElement, gc: Pick<GameCube, 'status' | 'key' | 'releaseKeys'>, isScreenHit: (e: PointerEvent) => boolean) {
  let active = false;
  const held = new Set<string>();
  const release = () => { active = false; for (const c of held) gc.key(false, c); held.clear(); gc.releaseKeys(); };
  const onPointer = (e: PointerEvent) => { if (gc.status === 'running' && isScreenHit(e)) active = true; };
  const onKey = (e: KeyboardEvent) => {
    if (!active) return;
    if (e.code === 'Escape') { if (e.type === 'keydown') release(); return; }
    if (e.metaKey || e.ctrlKey) return;   // leave browser shortcuts alone
    const down = e.type === 'keydown';
    if (down && e.repeat) { e.preventDefault(); return; }
    if (gc.key(down, e.code)) {
      e.preventDefault();
      if (down) held.add(e.code); else held.delete(e.code);
    }
  };
  canvas.addEventListener('pointerdown', onPointer);
  window.addEventListener('keydown', onKey, true);
  window.addEventListener('keyup', onKey, true);
  window.addEventListener('blur', release);
  return {
    get active() { return active; },
    release,
    dispose() {
      release();
      canvas.removeEventListener('pointerdown', onPointer);
      window.removeEventListener('keydown', onKey, true);
      window.removeEventListener('keyup', onKey, true);
      window.removeEventListener('blur', release);
    },
  };
}
