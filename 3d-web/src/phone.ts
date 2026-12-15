// The original iPhone (see ../../external-sources/iphone-1-emulator): an S5L8900 emulator running the real
// iPhone OS 1.0. It runs in its own worker (public/iphone/emu-worker.js, copied from that project) and
// draws 320 x 480 frames, which this module puts on the model's display. Pointing at the display touches it;
// the Home and Lock buttons on the model press the phone's buttons. Starting the phone is the Lock button.
// The same handling drives the iPhone 4 (IPHONE_4), whose emulator is a native QEMU process of the desktop app
// (src/vm/native.ts); a PhoneSpec says which picture size, model parts, button numbers and emulator to use.
import * as THREE from 'three';
import { initPowerHint, type PowerHint } from './power-hint';
import { initPhonePhysics, type PhoneWorld } from './phone-physics';
import { initPhoneCracks, type PhoneCracks } from './phone-cracks';
import { initPhoneDamage, type PhoneDamage } from './phone-damage';
import { markScreenDirty, setScreenSource, setScreenBacklight, clearScreen } from './screen';
import { startNative } from './vm/native';

// The phone's own buttons; each spec maps them to its emulator's numbers.
const SLEEP = 0, HOME = 1, VOLUME_UP = 2, VOLUME_DOWN = 3;

/** What an emulator tells the phone. */
export type PhoneEvents = {
  frame(rgba: Uint8Array, width: number, height: number): void;
  audio(rate: number, pcm: ArrayBuffer): void;
  /** The emulator is up: its picture can replace the boot logo. */
  ready(): void;
  log(text: string): void;
  fatal(message: string): void;
  /** The guest switched itself off. */
  stopped(): void;
};
/** A running emulator, as the phone drives it. */
export type PhoneBackend = {
  /** The fingers on the screen, in picture pixels (none: all lifted). */
  touch(contacts: { id: number; x: number; y: number }[]): void;
  button(which: number, pressed: boolean): void;
  /** Everything let go (the window lost focus). */
  release(): void;
  stop(): void;
};
/** One kind of phone: its picture, model parts, buttons and emulator. */
export type PhoneSpec = {
  width: number; height: number;
  /** Model part names. The volume is one rocker (upper half up) or two buttons. */
  parts: { home: string; lock: string; volume?: string; volumeUp?: string; volumeDown?: string };
  /** The emulator's numbers for Sleep (Lock), Home, Volume up, Volume down. */
  buttons: [number, number, number, number];
  /** The screen mesh's texture coordinates are upside down. */
  flipUv: boolean;
  /** The picture shown while it boots, and for at least how long. */
  bootLogo?: string; bootMinMs: number;
  /** Knocks crack the glass and dent the shell (phone-cracks.ts / phone-damage.ts know the original iPhone's parts only). */
  damage: boolean;
  start(events: PhoneEvents): PhoneBackend;
};

/** The original iPhone: the S5L8900 emulator in its own worker (public/iphone/emu-worker.js). */
export const IPHONE: PhoneSpec = {
  width: 320, height: 480,
  parts: { home: 'Home Button', lock: 'Lock Button', volume: 'Object_22' },   // the rocker on the left edge
  buttons: [0, 1, 2, 3],   // emu_button() numbers, as in the emulator's own page
  flipUv: true, bootLogo: 'iphone/boot.jpeg', bootMinMs: 12000, damage: true,
  start(events) {
    const w = new Worker(new URL('iphone/emu-worker.js', document.baseURI));
    let serialTail = '';
    w.onerror = (e) => events.fatal(e.message || 'iPhone worker failed');
    w.onmessage = ({ data: m }) => {
      switch (m.type) {
        case 'frame':
          events.frame(new Uint8Array(m.buffer), 320, 480);
          w.postMessage({ type: 'recycle', buffer: m.buffer }, [m.buffer]);
          break;
        case 'audio': events.audio(m.rate, m.buffer); break;
        case 'ready': events.ready(); break;
        case 'metrics':
          // The guest's own shutdown ends with "CPU halted" on its serial line: the phone is off again.
          serialTail = (serialTail + (m.serial ?? '')).slice(-2000);
          events.log(m.serial ?? '');
          if (/CPU halted/.test(serialTail)) events.stopped();
          break;
        case 'fatal':
          // The guest powered itself off (slide to power off): the phone is simply off again.
          if (String(m.message).startsWith('Guest stopped')) events.stopped(); else events.fatal(m.message);
          break;
        case 'log':
          serialTail = (serialTail + m.message + '\n').slice(-2000);
          events.log(m.message + '\n');
          if (/CPU halted/.test(serialTail)) { events.stopped(); break; }
          if (new URLSearchParams(location.search).has('debug')) console.log('[iphone]', m.message); break;
      }
    };
    w.postMessage({ type: 'start', cpi: 1, checkpoint: null });
    return {
      touch: (contacts) => w.postMessage({ type: 'contacts', contacts }),
      button: (which, pressed) => w.postMessage({ type: 'button', which, pressed }),
      release: () => w.postMessage({ type: 'release' }),
      stop: () => w.terminate(),
    };
  },
};

/** The iPhone 4: iOS 4.2.1 in QEMU, as a native process of the desktop app (3d-web/desktop, src/vm/native.ts). */
export const IPHONE_4: PhoneSpec = {
  width: 640, height: 960,
  parts: { home: 'home button', lock: 'lock button', volumeUp: 'volume up', volumeDown: 'volume down' },
  buttons: [1, 0, 2, 3],   // IPodTouchButton: HOME 0, POWER 1, VOLUP 2, VOLDOWN 3 (hw/arm/ipod_touch_buttons.h)
  flipUv: false, bootMinMs: 0, damage: false,
  start(events) {
    const vm = startNative('iphone4');
    if (!vm) { setTimeout(() => events.fatal('no native iPhone 4 backend')); return { touch() {}, button() {}, release() {}, stop() {} }; }
    let ready = false, down: { x: number; y: number } | null = null, stopping = false;
    vm.onFrame((f) => {
      events.frame(f.data, f.width, f.height);
      if (!ready) { ready = true; events.ready(); }
    });
    vm.onLog((line) => events.log(line + '\n'));
    vm.onExit((e) => { if (stopping || (e.code === 0 && !e.error)) events.stopped(); else events.fatal(e.error ?? `iPhone 4 emulator exited (${e.code ?? e.signal})`); });
    const scale = (v: number, n: number) => Math.round((v + 0.5) / n * 32767);
    return {
      touch(contacts) {
        const c = contacts[0];
        if (c) {
          const x = scale(c.x, IPHONE_4.width), y = scale(c.y, IPHONE_4.height);
          vm.touch(down ? 1 : 0, x, y); down = { x, y };
        } else if (down) { vm.touch(2, down.x, down.y); down = null; }
      },
      button: (which, pressed) => vm.button(which, pressed),
      release() { if (down) { vm.touch(2, down.x, down.y); down = null; } },
      stop() { stopping = true; vm.stop(); },
    };
  },
};

export type Phone = {
  readonly status: 'off' | 'starting' | 'running' | 'error';
  /** The tail of the guest's console output (for debugging). */
  readonly serial: string;
  /** Rigid-body physics (off by default): the phone can be grabbed, moved about and thrown. */
  setPhysics(on: boolean): void;
  /** Back to the starting pose, at rest. */
  resetPose(): void;
  /** Bumped whenever physics moved the phone. */
  readonly version: number;
  /** Start (or restart) the phone. */
  start(): void;
  stop(): void;
  dispose(): void;
  /** Frames drawn since it started (for tests). */
  readonly frames: number;
  /** Tests: one finger at picture pixel (x, y), down or lifted; a button by name. */
  debugTouch(x: number, y: number, down: boolean): void;
  debugButton(name: 'home' | 'lock' | 'up' | 'down', pressed: boolean): void;
};

const GRAB_DRAG_PX = 7;      // with physics on, a press that moves this far picks the phone up
const HOLD_MS = 1000;        // hold Lock this long to switch on
const CRACK_SPEED = 2.2;     // m/s: the glass hitting a surface this hard (a drop of about 25 cm) cracks
// Knocks wear the screen out: it starts to glitch at GLITCH_AT and dies at DEAD_AT. A fall from the table on to its
// face adds about 0.75, on to a corner about 0.3.
const GLITCH_AT = 1.2;
const DEAD_AT = 3.4;
const CLICK_MAX_MOVE = 5;   // px between down and up: more is an orbit drag, not a press

export function initPhone(model: THREE.Object3D, screen: THREE.Mesh, camera: THREE.Camera, canvas: HTMLCanvasElement, world: PhoneWorld, spec: PhoneSpec = IPHONE): Phone {
  let W = spec.width, H = spec.height;
  const BOOT_MIN_MS = spec.bootMinMs;
  model.updateWorldMatrix(true, true);
  const restWorldInverse = model.matrixWorld.clone().invert();
  const physics = initPhonePhysics(model, camera, canvas, world);
  // Knocks: landing hard on the glass cracks it, the shell scuffs and dents, and enough of them wear out the
  // screen (Reset view mends it all).
  const cracks: PhoneCracks = spec.damage ? initPhoneCracks(model, screen, restWorldInverse)
    : { add: () => ({ onScreen: false, u: 0, v: 0 }), clear() {}, dispose() {} };
  const damage: PhoneDamage = spec.damage ? initPhoneDamage(model) : { hit: () => null, scrape() {}, reset() {}, dispose() {} };
  const restCentre = new THREE.Box3().setFromObject(model).getCenter(new THREE.Vector3());
  const restMatrix = restWorldInverse.clone().invert();
  physics.onScrape = (sc) => damage.scrape(sc.world, sc.normal, sc.slide);
  physics.onImpact = (hit) => {
    const struck = damage.hit({ point: hit.world, normal: hit.normal, speed: hit.speed, corners: hit.corners, edge: hit.edge, slide: hit.slide });
    const crack = (local: THREE.Vector3, speed: number) => {
      const at = cracks.add(local, Math.min(1, (speed - 2) / 5));
      wearScreen((speed - 2) * 0.36, at.onScreen ? at : undefined);
    };
    const g = hit.glass;
    if (g && g.speed > CRACK_SPEED) crack(g.local.clone().add(restCentre), g.speed);
    // A corner or edge of the front glass hit (its black border): cracks from there.
    else if (struck?.glass && hit.speed > CRACK_SPEED) {
      const local = struck.point.clone().applyMatrix4(model.matrixWorld.clone().invert()).applyMatrix4(restMatrix);
      crack(local, hit.speed);
    } else wearScreen(Math.max(0, hit.speed - 2) * 0.15);
  };
  const named = (name: string) => {
    const found: THREE.Mesh[] = [];
    model.traverse((o) => {
      if (((o.userData?.name as string | undefined) ?? o.name) !== name) return;
      o.traverse((m) => { if ((m as THREE.Mesh).isMesh) found.push(m as THREE.Mesh); });
    });
    return found;
  };
  const home = named(spec.parts.home), lock = named(spec.parts.lock);
  // A rocker (its upper half is Up, the lower Down), or two buttons.
  const volUp = spec.parts.volumeUp ? named(spec.parts.volumeUp) : [], volDown = spec.parts.volumeDown ? named(spec.parts.volumeDown) : [];
  const volume = spec.parts.volume ? named(spec.parts.volume) : [...volUp, ...volDown];
  const [B_SLEEP, B_HOME, B_UP, B_DOWN] = spec.buttons;
  const emuButton = (which: number) => [B_SLEEP, B_HOME, B_UP, B_DOWN][which];

  // Buttons that move when pressed (metres, world space: the phone stands upright facing +z).
  const wp = new THREE.Vector3(), wq = new THREE.Quaternion(), pq = new THREE.Quaternion();
  const mover = (parts: THREE.Mesh[]) => {
    const rest = parts.map((p) => ({ pos: p.position.clone(), quat: p.quaternion.clone() }));
    const reset = () => parts.forEach((p, i) => { p.position.copy(rest[i].pos); p.quaternion.copy(rest[i].quat); });
    return {
      /** Sink along `dir` (world) by `depth`; false: back at rest. */
      sink(down: boolean, dir: THREE.Vector3, depth: number) {
        reset();
        parts.forEach((p) => {
          if (down && p.parent) {
            p.parent.updateWorldMatrix(true, false);
            p.position.copy(p.parent.worldToLocal(p.getWorldPosition(wp).add(dir.clone().multiplyScalar(depth))));
          }
          p.updateMatrixWorld(true);
        });
      },
      /** Tip about `axis` (world) through the parts' centre by `deg` (0: back at rest). */
      tip(deg: number, axis: THREE.Vector3) {
        reset();
        const centre = new THREE.Box3();
        parts.forEach((p) => { p.updateWorldMatrix(true, false); centre.expandByObject(p); });
        const c = centre.getCenter(new THREE.Vector3());
        const q = new THREE.Quaternion().setFromAxisAngle(axis, THREE.MathUtils.degToRad(deg));
        parts.forEach((p) => {
          if (deg && p.parent) {
            p.updateWorldMatrix(true, false);
            p.getWorldPosition(wp); p.getWorldQuaternion(wq);
            wp.sub(c).applyQuaternion(q).add(c); wq.premultiply(q);
            p.position.copy(p.parent.worldToLocal(wp));
            p.parent.getWorldQuaternion(pq);
            p.quaternion.copy(pq.invert().multiply(wq));
          }
          p.updateMatrixWorld(true);
        });
      },
    };
  };
  const homeMove = mover(home), lockMove = mover(lock), volMove = mover(volume), upMove = mover(volUp), downMove = mover(volDown);
  const pushHome = (down: boolean) => homeMove.sink(down, new THREE.Vector3(0, 0, -1), 0.0005);
  const pushLock = (down: boolean) => lockMove.sink(down, new THREE.Vector3(0, -1, 0), 0.0008);
  // Up pushes the rocker's top end in (towards +x from the left edge), Down its bottom end.
  const pushVolume = (zone: 'up' | 'down' | null) => {
    if (spec.parts.volume) { volMove.tip(zone === 'up' ? -8 : zone === 'down' ? 8 : 0, new THREE.Vector3(0, 0, 1)); return; }
    const inward = new THREE.Vector3(1, 0, 0);   // two buttons on the left edge
    upMove.sink(zone === 'up', inward, 0.0004); downMove.sink(zone === 'down', inward, 0.0004);
  };
  const volumeCentreY = () => { const b = new THREE.Box3(); volume.forEach((p) => b.expandByObject(p)); return b.getCenter(new THREE.Vector3()).y; };

  // The display's texture coordinates come out upside down: flip them back, once per geometry.
  const uv = screen.geometry.getAttribute('uv') as THREE.BufferAttribute;
  if (spec.flipUv && uv && !screen.geometry.userData.phoneUv) {
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i), 1 - uv.getY(i));
    uv.needsUpdate = true;
    screen.geometry.userData.phoneUv = true;
  }

  // The LED backlight: while the LCD is lit its blacks are lifted and the picture glows a little (see the machine's
  // `backlight` and screen.ts). It fades on and off with the LCD.
  let backlightTarget = 0, backlightLevel = 0, raf = 0;
  let lastFrame = performance.now();
  const animate = () => {
    raf = requestAnimationFrame(animate);
    const now = performance.now();
    physics.update((now - lastFrame) / 1000);
    lastFrame = now;
    // A failing screen keeps glitching even when the picture is still; a dying one goes black after its last frames.
    if (dyingUntil && now > dyingUntil) { dyingUntil = 0; dead = true; if (showing) present(); }
    if (showing && !dead && (wear >= GLITCH_AT || dyingUntil) && now - lastPresent > (dyingUntil ? 40 : 90 + Math.random() * 120)) present();
    backlightLevel += (backlightTarget - backlightLevel) * 0.2;
    if (Math.abs(backlightTarget - backlightLevel) < 0.002) backlightLevel = backlightTarget;
    setScreenBacklight(backlightLevel);
  };
  raf = requestAnimationFrame(animate);
  /** The backlight is on unless the LCD is off (a frame of pure black). */
  function lightFrom(d: Uint8ClampedArray) {
    let sum = 0;
    for (let i = 0; i < d.length; i += 4 * 61) sum += d[i] + d[i + 1] + d[i + 2];
    backlightTarget = sum > 6 ? 1 : 0;
  }

  const picture = document.createElement('canvas');
  picture.width = W; picture.height = H;
  const ctx = picture.getContext('2d', { alpha: false })!;
  let pixels = ctx.createImageData(W, H);
  /** A frame of another size (the native emulator says its own): resize the picture to match. */
  const resize = (w: number, h: number) => {
    W = picture.width = w; H = picture.height = h;
    pixels = ctx.createImageData(W, H); damaged = new ImageData(W, H);
  };
  let frames = 0;

  // "Press and hold to turn on", pointing at the Lock button while the phone is off (hidden with the other hints).
  let powerHint: PowerHint | null = null;
  const showHint = () => { powerHint ??= initPowerHint(model, lock, camera, canvas, [0, 1, 0], { on: 'Press and hold to turn on', hidden: 'The Lock button is on the top edge' }); };
  const hideHint = () => { powerHint?.dispose(); powerHint = null; };

  let status: Phone['status'] = 'off';
  let backend: PhoneBackend | null = null;
  const contacts = new Map<number, { id: number; x: number; y: number }>();
  let audio: AudioContext | null = null, audioTime = 0;

  const sendContacts = () => backend?.touch([...contacts.values()]);
  const button = (which: number, pressed: boolean) => { if (status === 'running') backend?.button(emuButton(which), pressed); };
  const tap = (which: number) => {
    button(which, true); setTimeout(() => button(which, false), 180);
  };
  /** Press a button on the phone and its visual in step, for the keyboard and the pointer alike. */
  const visual = (which: number, down: boolean) => {
    if (which === HOME) pushHome(down); else if (which === SLEEP) pushLock(down);
    else pushVolume(down ? (which === VOLUME_UP ? 'up' : 'down') : null);
  };

  function playAudio(rate: number, buffer: ArrayBuffer) {
    if (!audio || audio.state !== 'running') return;
    const pcm = new Int16Array(buffer), frames = pcm.length >> 1;
    if (!frames || !rate) return;
    const out = audio.createBuffer(2, frames, rate);
    const l = out.getChannelData(0), r = out.getChannelData(1);
    for (let i = 0; i < frames; i++) { l[i] = pcm[2 * i] / 32768; r[i] = pcm[2 * i + 1] / 32768; }
    const now = audio.currentTime;
    if (audioTime < now + 0.01 || audioTime > now + 0.5) audioTime = now + 0.04;
    const source = audio.createBufferSource();
    source.buffer = out; source.connect(audio.destination); source.start(audioTime);
    audioTime += frames / rate;
  }
  const unlockAudio = () => {
    const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!audio && Ctx) audio = new Ctx({ latencyHint: 'interactive' });
    if (audio?.state === 'suspended') audio.resume().catch(() => {});
  };

  function start() {
    stop();
    status = 'starting';
    hideHint();   // no loading text: the Apple logo is all there is to see
    unlockAudio();
    serialTail = '';
    showing = false; loaded = false; frames = 0; bootedAt = performance.now();
    drawLogo();
    bootTimer = setTimeout(reveal, BOOT_MIN_MS);
    let mine: PhoneBackend | null = null;
    const live = () => backend === mine;
    mine = backend = spec.start({
      frame(rgba, width, height) {
        if (!live()) return;
        if (width !== W || height !== H) resize(width, height);
        pixels.data.set(rgba.subarray(0, pixels.data.length));
        frames++;
        if (showing) present();
      },
      audio(rate, pcm) { if (live()) playAudio(rate, pcm); },
      ready() { if (live()) { loaded = true; reveal(); } },
      log(text) { if (live()) serialTail = (serialTail + text).slice(-2000); },
      fatal(message) { if (live()) fail(message); },
      stopped() { if (live()) stop(); },
    });
  }
  // The boot logo (the iPhone's own Apple logo picture) is shown from the moment Lock has been held until
  // the emulator has loaded the disk, but for at least BOOT_MIN_MS; then the emulator's picture takes over.
  const logo = new Image();
  if (spec.bootLogo) logo.src = new URL(spec.bootLogo, document.baseURI).href;
  let serialTail = '';
  let showing = false, loaded = false, bootedAt = 0, bootTimer = 0;
  function present() {
    if (dead) {
      // A dead LCD: no picture and no backlight (the phone itself carries on).
      ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
      backlightTarget = 0;
    } else {
      lightFrom(pixels.data);
      if (wear >= GLITCH_AT || dyingUntil) { glitch(); ctx.putImageData(damaged, 0, 0); } else ctx.putImageData(pixels, 0, 0);
    }
    setScreenSource(picture);
    markScreenDirty();
    lastPresent = performance.now();
  }

  // --- a worn-out screen ---
  // Persistent faults (ink leaking out from where the glass was hit, stuck columns of pixels) and, every time the
  // picture is drawn, fresh ones at random (rows torn sideways, the colours slipping apart, the picture dimming):
  // more and more of them as the knocks add up, until the LCD dies.
  let wear = 0, dyingUntil = 0, dead = false, lastPresent = 0;
  const leaks: { x: number; y: number; r: number; seed: number }[] = [];
  const stuck: { x: number; w: number; y0: number; y1: number; rgb: [number, number, number] }[] = [];
  let damaged = new ImageData(W, H);
  const level = () => dyingUntil ? 1 : Math.min(1, Math.max(0, (wear - GLITCH_AT) / (DEAD_AT - GLITCH_AT)));
  function wearScreen(amount: number, at?: { u: number; v: number }) {
    if (amount <= 0 || dead) return;
    wear += amount;
    if (wear < GLITCH_AT) return;
    const g = level();
    // Where the glass broke, the LCD behind it bleeds (once it is failing).
    if (at && leaks.length < 6) leaks.push({ x: at.u * W, y: (1 - at.v) * H, r: W * (0.05 + 0.12 * g + Math.random() * 0.06), seed: Math.random() * 100 });
    const colours: [number, number, number][] = [[255, 0, 255], [0, 255, 0], [255, 255, 255], [0, 255, 255], [255, 40, 40]];
    while (stuck.length < Math.round(1 + g * 7)) {
      const y0 = Math.random() < 0.6 ? 0 : Math.floor(Math.random() * H * 0.7);
      stuck.push({ x: Math.floor(Math.random() * W), w: Math.random() < 0.3 ? 2 : 1, y0, y1: Math.random() < 0.6 ? H : y0 + Math.floor(Math.random() * (H - y0)),
        rgb: colours[Math.floor(Math.random() * colours.length)] });
    }
    if (wear >= DEAD_AT && !dyingUntil) dyingUntil = performance.now() + 900;   // a last few frames of chaos, then black
    if (showing) present();
  }
  function glitch() {
    const g = level();
    const src = pixels.data, out = damaged.data;
    out.set(src);
    const rnd = Math.random;
    // Rows torn sideways.
    if (rnd() < 0.2 + 0.7 * g) {
      for (let b = 0, n = 1 + Math.floor(rnd() * (1 + 4 * g)); b < n; b++) {
        const y0 = Math.floor(rnd() * H), h = 1 + Math.floor(rnd() * (4 + 40 * g)), shift = Math.round((rnd() - 0.5) * (10 + 120 * g));
        for (let y = y0; y < Math.min(H, y0 + h); y++) {
          for (let x = 0; x < W; x++) {
            const sx = ((x - shift) % W + W) % W, o = (y * W + x) * 4, so = (y * W + sx) * 4;
            out[o] = src[so]; out[o + 1] = src[so + 1]; out[o + 2] = src[so + 2];
          }
        }
      }
    }
    // The red channel slipping out of register.
    if (rnd() < 0.15 + 0.5 * g) {
      const k = 1 + Math.floor(rnd() * (2 + 6 * g));
      for (let y = 0; y < H; y++) for (let x = W - 1; x >= k; x--) { const o = (y * W + x) * 4; out[o] = src[o - k * 4]; }
    }
    // Ink leaking from the breaks: black in the middle, a blue-violet fringe, a ragged edge.
    for (const l of leaks) {
      const R = l.r * (0.8 + 0.4 * g);
      for (let y = Math.max(0, Math.floor(l.y - R * 1.5)); y < Math.min(H, l.y + R * 1.5); y++) {
        for (let x = Math.max(0, Math.floor(l.x - R * 1.5)); x < Math.min(W, l.x + R * 1.5); x++) {
          const dx = x - l.x, dy = y - l.y, a = Math.atan2(dy, dx);
          const edge = R * (1 + 0.28 * Math.sin(3 * a + l.seed) + 0.16 * Math.sin(7 * a + l.seed * 2) + 0.08 * Math.sin(13 * a + l.seed * 3));
          const d = Math.sqrt(dx * dx + dy * dy) / edge;
          if (d >= 1) continue;
          const f = d < 0.55 ? 0 : (d - 0.55) / 0.45, o = (y * W + x) * 4;
          out[o] = out[o] * f; out[o + 1] = out[o + 1] * f * f; out[o + 2] = Math.min(255, out[o + 2] * f + 90 * f * (1 - f) * 4);
        }
      }
    }
    // Stuck columns.
    for (const c of stuck) {
      for (let y = c.y0; y < Math.min(H, c.y1); y++) for (let x = c.x; x < Math.min(W, c.x + c.w); x++) {
        const o = (y * W + x) * 4; out[o] = c.rgb[0]; out[o + 1] = c.rgb[1]; out[o + 2] = c.rgb[2];
      }
    }
    // The picture dimming for a moment.
    if (rnd() < 0.05 + 0.25 * g) {
      const k = 0.35 + rnd() * 0.5;
      for (let i = 0; i < out.length; i += 4) { out[i] *= k; out[i + 1] *= k; out[i + 2] *= k; }
    }
  }
  /** Back to a working screen (Reset view). */
  function mendScreen() {
    wear = 0; dyingUntil = 0; dead = false; leaks.length = 0; stuck.length = 0;
    if (showing) present(); else if (status === 'starting') drawLogo();
  }
  function drawLogo() {
    const paint = () => {
      ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H);
      if (dead) { setScreenSource(picture); markScreenDirty(); return; }   // a dead screen shows nothing
      const k = Math.max(W / logo.naturalWidth, H / logo.naturalHeight);   // cover
      ctx.drawImage(logo, (W - logo.naturalWidth * k) / 2, (H - logo.naturalHeight * k) / 2, logo.naturalWidth * k, logo.naturalHeight * k);
      if (!showing) { backlightTarget = 1; setScreenSource(picture); markScreenDirty(); }
    };
    if (!spec.bootLogo) { ctx.fillStyle = '#000'; ctx.fillRect(0, 0, W, H); setScreenSource(picture); markScreenDirty(); return; }   // black until the first frame
    if (logo.complete && logo.naturalWidth) paint(); else logo.addEventListener('load', paint, { once: true });
  }
  function reveal() {
    if (showing || status !== 'starting' || !loaded || performance.now() - bootedAt < BOOT_MIN_MS) return;
    showing = true; status = 'running';
    present();
    // The lock screen times out while the logo is up: if the phone has gone dark, wake it.
    const d = pixels.data;
    let lit = false;
    for (let i = 0; i < d.length; i += 4 * 37) if (d[i] | d[i + 1] | d[i + 2]) { lit = true; break; }
    if (!lit) tap(HOME);
  }
  function fail(message: string) {
    console.error('iPhone:', message);
    status = 'error';
    showHint();
    const b = backend; backend = null; b?.stop();
  }
  function stop() {
    contacts.clear();
    const b = backend; backend = null; b?.stop();
    clearTimeout(bootTimer); showing = false;
    backlightTarget = 0;
    status = 'off';
    showHint();
    clearScreen();
  }
  showHint();

  // --- pointer input: window capture-phase listeners run before OrbitControls' ---
  const raycaster = new THREE.Raycaster(), ndc = new THREE.Vector2();
  const ray = (e: PointerEvent) => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
  };
  const hitsOf = (meshes: THREE.Object3D[]) => raycaster.intersectObjects(meshes, false)[0];
  /** Which of the phone's parts the ray reaches first (the glass, bezel, etc. block those behind). */
  function pick(e: PointerEvent): { part: 'screen' | 'home' | 'lock' | 'volume'; uv?: THREE.Vector2; zone?: 'up' | 'down' } | null {
    ray(e);
    const first = raycaster.intersectObject(model, true)[0];
    if (!first) return null;
    if (first.object === screen) return { part: 'screen', uv: first.uv };
    // The glass is transparent: a screen hit behind it still counts.
    const s = hitsOf([screen]);
    const solid = raycaster.intersectObject(model, true).find((h) => h.object !== screen && !/glass/i.test(h.object.name));
    if (s && (!solid || s.distance <= solid.distance + 1e-4)) return { part: 'screen', uv: s.uv };
    if (home.includes(first.object as THREE.Mesh)) return { part: 'home' };
    if (lock.includes(first.object as THREE.Mesh)) return { part: 'lock' };
    if (volume.includes(first.object as THREE.Mesh)) return { part: 'volume', zone: first.point.y >= volumeCentreY() ? 'up' : 'down' };
    return null;
  }
  const toPixel = (uv: THREE.Vector2) => ({
    x: Math.max(0, Math.min(W - 1, Math.floor(uv.x * W))),
    y: Math.max(0, Math.min(H - 1, Math.floor(uv.y * H))),
  });

  const ac = new AbortController();
  const opts = { capture: true, signal: ac.signal } as const;
  const swallow = (e: Event) => { e.preventDefault(); e.stopImmediatePropagation(); };
  let touching: number | null = null;                          // pointer id driving the screen
  let holdTimer = 0;
  // Physics on: a press on the screen or a button that turns into a drag takes hold of the phone instead.
  let maybeGrab: { id: number; x: number; y: number } | null = null;
  let pressed: { forwarded?: boolean; id: number; part: 'home' | 'lock' | 'volume'; zone?: 'up' | 'down'; x: number; y: number } | null = null;

  window.addEventListener('pointerdown', (e) => {
    if (e.target !== canvas || (e.pointerType === 'mouse' && e.button !== 0)) return;
    const hit = pick(e);
    if (!hit) {
      // Physics on: the bezel, the back and the edges take hold of the phone.
      if (physics.enabled && physics.grab(e)) swallow(e);
      return;
    }
    // Physics on: a press that turns into a drag picks the phone up, except on the screen of a running phone, where it is the phone's own touch.
    if (physics.enabled && !(hit.part === 'screen' && status === 'running')) maybeGrab = { id: e.pointerId, x: e.clientX, y: e.clientY };
    if (hit.part === 'screen') {
      if (status !== 'running' || !hit.uv || touching !== null) return;
      touching = e.pointerId;
      contacts.set(e.pointerId, { id: 1, ...toPixel(hit.uv) });
      sendContacts();
      canvas.setPointerCapture(e.pointerId);
      swallow(e);
    } else {
      pressed = { id: e.pointerId, part: hit.part, zone: hit.zone, x: e.clientX, y: e.clientY };
      // Running: Lock is held down in the guest for as long as it is held here (a long hold brings up "slide to power off").
      if (hit.part === 'lock' && status === 'running') { pressed.forwarded = true; button(SLEEP, true); }
      if (hit.part === 'home') pushHome(true); else if (hit.part === 'lock') pushLock(true); else pushVolume(hit.zone!);
      // Off: Lock has to be held for a second before the phone starts.
      if (hit.part === 'lock' && (status === 'off' || status === 'error')) holdTimer = setTimeout(() => { holdTimer = 0; start(); }, HOLD_MS);
      swallow(e);
    }
  }, opts);
  window.addEventListener('pointermove', (e) => {
    if (physics.grabbing) { physics.moveGrab(e); swallow(e); return; }
    if (maybeGrab && maybeGrab.id === e.pointerId && physics.enabled && Math.hypot(e.clientX - maybeGrab.x, e.clientY - maybeGrab.y) > GRAB_DRAG_PX) {
      maybeGrab = null;
      // It was not a touch after all: let the phone's finger go (off to the side, so it is not a tap), then pick the phone up.
      if (touching === e.pointerId) {
        const t = contacts.get(e.pointerId);
        if (t) { contacts.set(e.pointerId, { ...t, y: t.y < H / 2 ? H - 1 : 0 }); sendContacts(); }
        touching = null; contacts.delete(e.pointerId); sendContacts();
      }
      if (pressed && pressed.id === e.pointerId) {
        if (pressed.forwarded) button(SLEEP, false);
        if (holdTimer) { clearTimeout(holdTimer); holdTimer = 0; }
        pressed = null;
        pushHome(false); pushLock(false); pushVolume(null);
      }
      if (physics.grab(e)) { swallow(e); return; }
    }
    if (touching !== e.pointerId) return;
    ray(e);
    const s = hitsOf([screen]);
    if (s?.uv) { contacts.set(e.pointerId, { id: 1, ...toPixel(s.uv) }); sendContacts(); }
    swallow(e);
  }, opts);
  const lift = (e: PointerEvent) => {
    if (maybeGrab?.id === e.pointerId) maybeGrab = null;
    if (physics.grabbing) { physics.release(); swallow(e); return; }
    if (touching === e.pointerId) {
      touching = null; contacts.delete(e.pointerId); sendContacts(); swallow(e);
    }
    if (pressed && pressed.id === e.pointerId) {
      const p = pressed; pressed = null;
      pushHome(false); pushLock(false); pushVolume(null);
      if (p.forwarded) button(SLEEP, false);
      else if (holdTimer) { clearTimeout(holdTimer); holdTimer = 0; }   // let go too soon: nothing happens
      else if (p.part === 'lock' && status === 'starting') { /* the hold that started it */ }
      else if (e.type === 'pointerup' && Math.hypot(e.clientX - p.x, e.clientY - p.y) <= CLICK_MAX_MOVE) {
        if (status === 'off' || status === 'error') { /* needs a hold */ }
        else if (p.part === 'home') tap(HOME);
        else if (p.forwarded) { /* already sent */ }
        else if (p.part === 'volume') tap(p.zone === 'up' ? VOLUME_UP : VOLUME_DOWN);
        else tap(SLEEP);
      }
      swallow(e);
    }
  };
  window.addEventListener('pointerup', lift, opts);
  window.addEventListener('pointercancel', lift, opts);

  // Keyboard, as on the emulator's own page: Esc / H home, P sleep, + / - volume.
  const keyButtons = new Map([['escape', HOME], ['h', HOME], ['p', SLEEP], ['+', VOLUME_UP], ['=', VOLUME_UP], ['-', VOLUME_DOWN], ['_', VOLUME_DOWN]]);
  const held = new Map<string, number>();
  window.addEventListener('keydown', (e) => {
    if (status !== 'running' || e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
    if ((e.target as HTMLElement | null)?.closest?.('input,textarea,[contenteditable="true"]')) return;
    const which = keyButtons.get(e.key.toLowerCase());
    if (which === undefined) return;
    held.set(e.code, which); button(which, true); visual(which, true); e.preventDefault();
  }, { signal: ac.signal });
  window.addEventListener('keyup', (e) => {
    const which = held.get(e.code);
    if (which === undefined) return;
    held.delete(e.code); button(which, false); visual(which, false); e.preventDefault();
  }, { signal: ac.signal });
  window.addEventListener('blur', () => { contacts.clear(); touching = null; if (status === 'running') backend?.release(); }, { signal: ac.signal });

  return {
    get status() { return status; },
    get serial() { return serialTail; },
    get frames() { return frames; },
    debugTouch(x, y, down) {
      if (status !== 'running') return;
      if (down) contacts.set(-1, { id: 1, x: Math.round(x), y: Math.round(y) }); else contacts.delete(-1);
      sendContacts();
    },
    debugButton(name, pressed) {
      const which = { home: HOME, lock: SLEEP, up: VOLUME_UP, down: VOLUME_DOWN }[name];
      button(which, pressed); visual(which, pressed);
    },
    get version() { return physics.version; },
    setPhysics(on: boolean) { physics.setEnabled(on); if (!on) { cracks.clear(); damage.reset(); mendScreen(); } },
    resetPose() { physics.reset(); cracks.clear(); damage.reset(); mendScreen(); },
    start, stop,
    dispose() {
      ac.abort();
      const b = backend; backend = null; b?.stop();
      hideHint();
      cancelAnimationFrame(raf);
      cracks.dispose();
      damage.dispose();
      setScreenBacklight(0);
      audio?.close().catch(() => {});
      clearScreen();
    },
  };
}
