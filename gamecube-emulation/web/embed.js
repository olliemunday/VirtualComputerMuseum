// The GameCube emulator without dolphin_web's UI: its EmulatorHost (the engine, worker and prebuilt Dolphin
// core) with audio, keyboard (forwarded by the 3D page) and gamepad input, and disc loading from a File or a
// URL. 3d-web's src/gamecube.ts loads this page in a same-origin iframe and calls window.dolphinEmbed.
//
// Nothing here changes how the engine runs. Every engine option is read from this page's query string by
// the engine itself (core-host.js requested*()), so the defaults are dolphin_web's measured ones: the WebGPU
// hardware renderer when the GPU allows it, falling back to software; dual-core; the cached interpreter with
// the wasm JIT; display pacing. On top of those, a disc whose id is in game-profiles.js gets the renderer
// measured best for it (as dolphin_web's own page does), unless the query string names a renderer.
import { EmulatorHost } from "./src/core-host.js";
import { AudioController } from "./src/audio.js";
import { lookupGameProfile, readGameId } from "./src/game-profiles.js";
import {
  DEFAULT_KEY_BINDINGS,
  inputStateFromPressed,
  mergePressedSets,
  readGamepadInput,
  resolveKeyboardButton,
  selectPreferredGamepad,
} from "./src/input.js";

const params = new URLSearchParams(location.search);
const autoProfile = params.get("autoprofile") !== "0";

const listeners = { frame: new Set(), status: new Set() };
const emit = (kind, value) => { for (const fn of listeners[kind]) { try { fn(value); } catch (e) { console.error(e); } } };

let canvas = document.getElementById("screen");
let lastFrame = null;
const audio = new AudioController();
const host = new EmulatorHost({
  canvas,
  onFrame: (info) => { lastFrame = info; emit("frame", info); },
  onStatus: (text) => emit("status", String(text)),
  onMode: () => {},
  onCanvasChanged: (replacement) => { canvas = replacement; },
});
audio.setSource((frames) => host.mixAudio(frames));
audio.setTransportBridge((config) => host.configureAudioWorklet(config));
const ready = host.init();

// --- input: keys from the 3D page, plus the first standard gamepad
const keys = new Set();
let pad = { pressed: new Set(), state: {} };
function syncInput() {
  const pressed = mergePressedSets(keys, pad.pressed);
  host.setInputState(inputStateFromPressed(pressed, pad.state, keys));
}
function pollPad() {
  const gamepad = selectPreferredGamepad(navigator.getGamepads?.() ?? []);
  const next = gamepad ? readGamepadInput(gamepad) : { pressed: new Set(), state: {} };
  const changed = next.pressed.size !== pad.pressed.size || [...next.pressed].some((b) => !pad.pressed.has(b))
    || JSON.stringify(next.state) !== JSON.stringify(pad.state);
  pad = next;
  if (changed) syncInput();
}
let padTimer = 0;

// --- discs from a URL: streamed once into the origin-private file system, then read from disk (a GameCube
// disc is up to 1.4 GB, too big to hold in memory). The cache is keyed by URL and size.
async function cachedDisc(url, onProgress) {
  const response = await fetch(url);
  if (!response.ok || !response.body) throw new Error(`${url}: ${response.status} ${response.statusText}`);
  const size = Number(response.headers.get("content-length")) || 0;
  const name = new URL(url, location.href).pathname.split("/").pop() || "disc.iso";
  let dir = null;
  try {
    dir = await (await navigator.storage.getDirectory()).getDirectoryHandle("gamecube-discs", { create: true });
  } catch { /* no OPFS (private window): fall back to memory below */ }
  const key = `${encodeURIComponent(new URL(url, location.href).href)}-${size}`;
  if (dir) {
    try {
      const existing = await (await dir.getFileHandle(key)).getFile();
      if (!size || existing.size === size) { response.body.cancel(); return new File([existing], name); }
    } catch { /* not cached yet */ }
  }
  const reader = response.body.getReader();
  let done = 0;
  const progress = (n) => { done += n; onProgress?.(size ? done / size : 0); };
  if (dir) {
    const handle = await dir.getFileHandle(key, { create: true });
    const out = await handle.createWritable();
    try {
      for (;;) { const { value, done: end } = await reader.read(); if (end) break; await out.write(value); progress(value.byteLength); }
      await out.close();
    } catch (e) { await out.abort().catch(() => {}); await dir.removeEntry(key).catch(() => {}); throw e; }
    return new File([await handle.getFile()], name);
  }
  const parts = [];
  for (;;) { const { value, done: end } = await reader.read(); if (end) break; parts.push(value); progress(value.byteLength); }
  return new File(parts, name);
}

let booted = false;
async function boot(file) {
  await ready;
  if (booted) throw new Error("A disc is already running; reload the emulator to change it");
  booted = true;
  if (autoProfile && host.automaticVideo) {
    try {
      const profile = lookupGameProfile(await readGameId(file));
      if (profile) host.applyVideoBackend(profile.renderer === "hardware" ? "WebGPU-Real" : "Software Renderer");
    } catch { /* an unreadable header just gets no profile */ }
  }
  const game = await host.mountFile(file);
  if (host.mode !== "dolphin") throw new Error("The Dolphin core could not start");
  host.setAudioMuted(audio.muted);
  host.start();
  syncInput();
  padTimer = setInterval(pollPad, 8);
  return { name: game.name, gameId: game.gameId, platform: game.platform, region: game.region, videoBackend: host.videoBackend };
}

window.dolphinEmbed = {
  ready,
  /** The element the engine draws into (it may replace it once, before the first frame). */
  get canvas() { return canvas; },
  get running() { return booted && host.running; },
  /** Start a disc (.iso, .gcm, .rvz, .ciso, .gcz, .wbfs): a File, or a URL fetched into browser storage once. */
  boot: (disc, onProgress) => (typeof disc === "string" ? cachedDisc(disc, onProgress) : Promise.resolve(disc)).then(boot),
  pause: () => host.pause(),
  resume: () => host.start(),
  reset: () => host.reset(),
  /** Call from a user gesture in the parent page the first time (the iframe has allow="autoplay"). */
  setMuted: async (muted) => { await audio.setMuted(muted); host.setAudioMuted(audio.muted); },
  setWidescreen: (on) => host.setWidescreen(on),
  key(down, code) {
    const button = resolveKeyboardButton(code, DEFAULT_KEY_BINDINGS);
    if (!button) return false;
    if (down) keys.add(button); else keys.delete(button);
    syncInput();
    return true;
  },
  releaseKeys() { keys.clear(); syncInput(); },
  stats() {
    const f = lastFrame ?? {};
    return { coreFps: f.coreFps, presentationFps: f.presentationFps, gameSpeed: f.gameSpeed, videoBackend: host.videoBackend, cpuThread: host.cpuThread };
  },
  on(kind, fn) { listeners[kind].add(fn); return () => listeners[kind].delete(fn); },
  /** Stop everything (the iframe is about to be removed). */
  stop() { clearInterval(padTimer); try { host.pause(); } catch { /* not started */ } audio.setMuted(true).catch(() => {}); },
};
