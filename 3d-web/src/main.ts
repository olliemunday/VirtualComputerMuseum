import { createDeskPaper } from './desk-paper';
import * as THREE from 'three';
import { keySound } from './key-sound';
import glbVersions from './glb-versions.gen';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { frostParts, clearGlossParts, glassParts, glossEnvironment, screenGlassParts, crtGlassOverlay, setToneExposureScale } from './frost';
import { polishMetals, studioEnvironment, REFLECTION_LAYER, type MirrorProbe } from './metal';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { RGBELoader } from 'three/examples/jsm/loaders/RGBELoader.js';
import roomHdr from '../public/env/small_empty_room_3.hdr';   // Poly Haven, CC0 (public/env/CREDITS.txt)
import { initScreen, setScreenSource, markScreenDirty, clearScreen, powerOffScreen, setCrt, stepScreen, screenAnimating, restartWarmUp, armWarmUp, getScreenMesh } from './screen';
import { wake, isAwake } from './render-wake';
import { PostFx, type AoLevel } from './post';
import { AutoGraphics } from './gfx-auto';
import { installSoftShadows } from './soft-shadows';
installSoftShadows();   // before anything compiles
import { computeView, computeModelView, type View } from './camera';
import { initRig, type Rig } from './rig';
import { deleteNativeDisks } from './vm/native';
import { startVm, prefetchVm, eraseSavedDisk, eraseSavedByKeyPrefix, savedDiskBytes, type Vm } from './vm/host';
import { IMAC_G3_OS9, IMAC_G4_OSX, PC_P166_WIN95 } from './vms';
import { MACHINES, machineFromUrl, type CableSpec, type Machine, type ModelKeyboard, type ModelMouse, type Peripherals } from './machines';
import { initCapture, type Capture } from './capture';
import { initPower, type Power } from './power';
import { initTvPower, type TvPower } from './tv-power';
import { initTvLight, onTvLightShadowDirty, type TvLight } from './tv-light';
import { initDisplayPhysics, IPAD_LOOK, IPHONE_4_LOOK, IPHONE_18_PRO_LOOK, IPHONE_16_PRO_LOOK, type DisplayPhysics } from './display-physics';
import { initPhone, IPHONE, IPHONE_4, type Phone } from './phone';
import { initGameCube, pickDisc, captureGameCubeKeys, type GameCube } from './gamecube';
import { initPs2Leds, type Ps2Leds } from './ps2-leds';
import { initPs2, ps2SlotVm, PS2_VM_DEF, type Ps2, type Ps2Slot } from './ps2';
import { initTtyHover, type TtyHover } from './tty-hover';
import { initTeletype, type Teletype } from './teletype';
import { initIntellec8, type Intellec8 } from './intellec8';
import { initPdp7, PDP7_LOCAL_COPY, type Pdp7 } from './pdp7-machine';
import { initSwitcher } from './switcher';
import { initLanding } from './landing';
import { loadsHere, nativeOnlyPower, runsHere, showNativeOnly } from './platform';
import { initDeskMouse, type DeskMouse } from './desk-mouse';
import { initDeskKeyboard, APPLE_II_KEY_NAMES, type DeskKeyboard } from './desk-keyboard';
import { doorFrame, initIoDoor, type IoDoor } from './io-door';
import { initCable, type Cable } from './cable';
import { initOpticalDrive, type OpticalDrive } from './optical-drive';
import { initSlideDrive } from './slide-drive';
import { initHingedLid } from './hinged-lid';
import { initCaseCover, type CaseCover } from './case-cover';
import { initPlaystationPanel, type PlaystationPanel } from './playstation-panel';
import { initIpod, type Ipod } from './ipod';
import { initAppleDrives } from './apple2-drives';
import { chooseBios, defaultBios, forgetKeptBios, showBiosNotice } from './bios-picker';
import { initDeskproDrives } from './deskpro-drives';
import { choosePsp, defaultPsp, storeNandFiles } from './psp-picker';
import { ENVIRONMENTS, TABLE_TOP, captureEnvironment, setEnvironmentLevel, type Environment, type EnvironmentInstance } from './environments';
import { initTheme, setTheme, getTheme } from './theme';
import { initLiquidGlass } from './liquid-glass';
import { EXHIBITS, type Exhibit } from './exhibits';
import { createTour, createTourButton, type Tour } from './tour';
import { openExhibitCard, closeExhibitCard, isExhibitCardOpen } from './exhibit-card';
import { initAccessories, accessoryHooks, accessoriesLoaded } from './accessories';
import { initMediaScene } from './media/scene';
import { initAccessoriesMenu } from './accessories-menu';
import { initPackages } from './package/registry';
import { BUILTIN_PACKAGES } from './package/builtins';
import { makeSlider, initSettingsMenu } from './settings-menu';
import { initIspSettings } from './isp-settings';
import { assembleTower, towerSlots, type Tower } from './pc-build/assemble';
import { initFloppyDrives, type FloppyDrives } from './pc-build/floppy-drive';
import { initCdDrive } from './pc-build/cd-drive';
import { syncModemSlip } from './pc-build/modem-slip';
import { currentBuild, onBuildChanged, markApplied, monitorId, setMonitor, setActivePc, activePc, pcKeyFor, buildOf, monitorOf,
  isDraftActive, draftMissing, saveDraft, deletePc, findPc, listPcs, setName, onPcsChanged, machineIdFor, ADD_PC_ID, DRAFT } from './pc-build/state';
import { addPcMachine, isSavedPcMachine, syncPcMachines } from './pc-build/pc-machines';
import { savedPcExhibit } from './pc-build/exhibit';
import { findPart } from './pc-build/types';
import { applyMonitor } from './pc-build/monitors';
import { initPcSetup } from './pc-build/setup';
import { makeBuildVm, type BuildVm } from './pc-build/vm';
import { PC_VM_ID, buildSlotsDef, fddSlotId } from './pc-build/media-slots';
import { initFloppyBridge } from './pc-build/media-bridge';
import { slots as mediaSlots } from './media/slots';
import { setPart } from './pc-build/picker';

initTheme();
initLiquidGlass();
const canvas = document.getElementById('scene') as HTMLCanvasElement;
// ?aa=0 turns off the picture's MSAA (for comparing frame rates).
// The "Anti-aliasing" setting (saved in localStorage) is read here: the context can only be made with or without it.
let aaSaved = true;
try { aaSaved = localStorage.getItem('imac-aa') !== '0'; } catch { /* storage unavailable */ }
const aaParam = new URLSearchParams(location.search).get('aa');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: aaParam !== null ? aaParam !== '0' : aaSaved });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
// Exposure = the Room lights level's (roomExposure) x the tone mapping's own factor (toneExposureScale, Graphics > Tone mapping).
let roomExposure = 1, toneExposureScale = 1;
const applyExposure = () => { renderer.toneMappingExposure = roomExposure * toneExposureScale; };
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.shadowMap.autoUpdate = false; // redrawn only when the pose changes (see the animation loop)
// See-through materials (frosted shells, clear acrylic) make three.js draw the scene a second time into a
// buffer they sample. That buffer at full size but without MSAA (the picture's own edges keep theirs): about a
// third less GPU time on the G4, and what shows through the plastic looks the same. (A vendored three.js patch;
// renderer.transmissionResolutionScale can shrink the buffer further.)
renderer.transmissionSamples = 0;
// Only the screen area around the see-through parts is read, so that second draw covers just that area.
renderer.transmissionScissor = true;
// Ambient occlusion and glow (Graphics menu; post.ts). Off: the scene goes straight to the canvas.
const post = new PostFx(renderer, renderer.getContext().getContextAttributes()?.antialias ?? false);
const postSize = new THREE.Vector2();

const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
const simpleEnv = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environment = simpleEnv;
// Graphics > Room reflections: Photo swaps the simple box room for a real one (an HDRI, public/env/), loaded after
// start-up. envSourceScale evens out their brightness so the Room lights levels look the same.
let envSourceScale = 1;
let applyRoomLights = () => { /* set by the Room lights block */ };
const HDRS: Record<string, { url: string; scale: number }> = {
  photo: { url: roomHdr, scale: 1 },
};
const photoEnvs = new Map<string, Promise<THREE.Texture>>();
function photoEnv(id: string): Promise<THREE.Texture> {
  let p = photoEnvs.get(id);
  if (!p) {
    p = new RGBELoader().setDataType(THREE.HalfFloatType).loadAsync(HDRS[id].url).then((eq) => {
      eq.mapping = THREE.EquirectangularReflectionMapping;
      const t = pmrem.fromEquirectangular(eq).texture;
      eq.dispose();
      return t;
    });
    photoEnvs.set(id, p);
  }
  return p;
}
let envWanted = 'simple';
// An environment with a model reflects itself (environments.ts captureEnvironment): that wins over the
// Room reflections choice, which is kept for environments without one (Blank).
let envCapture: THREE.Texture | null = null;
let envChosen: THREE.Texture = simpleEnv, envChosenScale = 1;
function applyRoomEnv() {
  scene.environment = envCapture ?? envChosen;
  envSourceScale = envCapture ? 1 : envChosenScale;
  applyRoomLights();
}
async function setRoomEnv(id: string) {
  envWanted = id;
  if (id === 'simple') { envChosen = simpleEnv; envChosenScale = 1; }
  else {
    const t = await photoEnv(id);
    if (envWanted !== id) return;
    envChosen = t; envChosenScale = HDRS[id].scale;
  }
  applyRoomEnv();
}
// Lighting: a dim room with one warm lamp over the table. The environment only fills in the
// shadows and gives the plastics their reflections; the spotlight does the lighting, so light pools
// around the machine and falls off across the table.
scene.environmentIntensity = 0.3;
// Polished metal reflects a high-contrast photo studio instead, at full strength (metal.ts).
const metalEnv = studioEnvironment(pmrem);
const metalEnvDark = studioEnvironment(pmrem, true);   // for MetalSpec.env 'dark' (the iPod's mirror back)
const glossEnv = glossEnvironment(pmrem);
const sharedTextures = new Set<THREE.Texture>([metalEnv, metalEnvDark, glossEnv]);   // kept when a machine is disposed

// The backdrop and floor belong to the environment (environments.ts; see "Environments" below).

// The lamp: a warm spotlight above, in front and to the left, aimed at the machine. It (and its
// shadow) follows the camera's target, so each machine is lit the same way, including while the
// camera travels between them.
const KEY_OFFSET = new THREE.Vector3(-0.65, 1.55, 1.0);
const KEY_COLOR = 0xffe8cc, FILL_COLOR = 0xbcd0ff, RIM_COLOR = 0xfff4e8;
const key = new THREE.SpotLight(KEY_COLOR, 12, 0, 0.36, 1, 2);   // cone ~0.85 m across on the table, soft edge
// Aimed a little in front of the machine: the pool lights what faces the viewer, not the table behind it.
const KEY_AIM = new THREE.Vector3(0, 0, 0.3);
key.castShadow = shadowLevel > 0;
// Graphics > Shadows: 0 off, 1 low (1024), 2 high (2048), 3 soft (2048, contact-hardening: soft-shadows.ts). Saved in localStorage.
let shadowLevel = 3;
try { const raw = localStorage.getItem('imac-shadows'); const v = Number(raw); if (raw !== null && (v === 0 || v === 1 || v === 2 || v === 3)) shadowLevel = v; } catch { /* storage unavailable */ }   // (Number(null) is 0: unset is not Off)
key.shadow.mapSize.set(shadowLevel === 1 ? 1024 : 2048, shadowLevel === 1 ? 1024 : 2048);
key.shadow.camera.near = 0.5;
key.shadow.camera.far = 6;
key.shadow.bias = -0.0002;
key.shadow.normalBias = 0.01;
scene.add(key, key.target);
// The lamp's bulb: lights are invisible, so mirror reflections (metal.ts) would show no lamp at all.
// Only the reflection probe sees this (it is on a layer the main camera does not render).
const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.06, 16, 8),
  new THREE.MeshBasicMaterial({ color: new THREE.Color(1, 0.92, 0.8).multiplyScalar(40) }));
bulb.layers.set(REFLECTION_LAYER);
scene.add(bulb);

// Cool fill from the right, so the shadow side is bluish rather than flat grey.
const FILL_BASE = 0.25, RIM_BASE = 0.6;   // directional: they light the whole table, so kept low (the lamp's pool reads)
const fill = new THREE.DirectionalLight(FILL_COLOR, FILL_BASE);
const FILL_OFFSET = new THREE.Vector3(1.4, 0.8, 0.9);
scene.add(fill, fill.target);
// Rim light from behind, picking out the edges of the shells against the backdrop.
const rim = new THREE.DirectionalLight(RIM_COLOR, RIM_BASE);
const RIM_OFFSET = new THREE.Vector3(0.5, 1.2, -1.6);
scene.add(rim, rim.target);

const camera = new THREE.PerspectiveCamera(30, 1, 0.05, 50);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
// Pan with Shift + drag (OrbitControls also takes Ctrl/Cmd + drag, and two fingers on touch).
// Right-drag stays free for tilting the display (rig.ts), so it does not pan.
controls.enablePan = true;
controls.mouseButtons.RIGHT = null as unknown as THREE.MOUSE;
// WASD walks the camera (and its look-at point) around the scene; Q/E down/up. Pan limits still apply (controls 'change').
const wasd = new Set<string>();
const WASD_KEYS = new Set(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyQ', 'KeyE']);
window.addEventListener('keydown', (e) => {
  if (!WASD_KEYS.has(e.code) || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.target instanceof HTMLElement && e.target.closest('input, textarea, select, [contenteditable]')) return;
  wasd.add(e.code);
});
window.addEventListener('keyup', (e) => wasd.delete(e.code));
window.addEventListener('blur', () => wasd.clear());
const _wf = new THREE.Vector3(), _wr = new THREE.Vector3(), _wm = new THREE.Vector3();
/**
 * Two camera modes. Orbit (default): the view orbits a target near the machine. Free look: the pivot sits at the camera
 * (drag turns the view in place) and WASD flies it, FPS noclip style, with no pan/zoom/wall/floor limits.
 */
let freeLook = false;
/** The standing choice (kept across reloads and machine switches); `freeLook` is whether it is active right now. */
let freeLookWanted = false;
try { freeLookWanted = localStorage.getItem('imac-free-look') === '1'; } catch { /* storage unavailable */ }
const FREE_EPS = 0.01;   // how far ahead the (tiny) orbit target sits in free look
let freeSaved: { min: number; max: number; minPolar: number; maxPolar: number; near: number; pan: boolean; zoom: boolean } | null = null;
const freeLookListeners: (() => void)[] = [];

function enterFreeLook() {
  if (freeLook || tween) return;
  freeSaved = { min: controls.minDistance, max: controls.maxDistance, minPolar: controls.minPolarAngle, maxPolar: controls.maxPolarAngle,
    near: camera.near, pan: controls.enablePan, zoom: controls.enableZoom };
  freeLook = true;
  camera.getWorldDirection(_wf);
  controls.minDistance = controls.maxDistance = FREE_EPS;
  controls.minPolarAngle = 0.02; controls.maxPolarAngle = Math.PI - 0.02;
  controls.enablePan = false; controls.enableZoom = false;
  controls.target.copy(camera.position).addScaledVector(_wf, FREE_EPS);
  camera.near = 0.02; camera.updateProjectionMatrix();
  freeLookListeners.forEach((f) => f());
}
/** Put the orbit settings back (the camera stays where it is; callers move it home). */
function restoreFreeLook() {
  if (!freeLook || !freeSaved) return;
  const v = freeSaved;
  freeLook = false; freeSaved = null; wasd.clear();
  controls.minDistance = v.min; controls.maxDistance = v.max;
  controls.minPolarAngle = v.minPolar; controls.maxPolarAngle = v.maxPolar;
  controls.enablePan = v.pan; controls.enableZoom = v.zoom;
  camera.near = v.near; camera.updateProjectionMatrix();
  freeLookListeners.forEach((f) => f());
}
function toggleFreeLook() {
  freeLookWanted = !freeLookWanted;
  try { localStorage.setItem('imac-free-look', freeLookWanted ? '1' : '0'); } catch { /* ignore */ }
  if (freeLookWanted) enterFreeLook();
  else if (freeLook) { restoreFreeLook(); if (current) flyTo(current.home); }
  freeLookListeners.forEach((f) => f());
}

const collideRay = new THREE.Raycaster();
const _cd = new THREE.Vector3(), _cn = new THREE.Vector3();
const COLLIDE_RADIUS = 0.12;   // how close free look may get to a surface, m
/** The meshes free look cannot pass through: the machine and its parts, the table, and the environment's room. */
function colliders(): THREE.Object3D[] {
  const out: THREE.Object3D[] = [];
  if (current) {
    out.push(...stageParts(current), current.table);
  }
  const room = environment?.instance.root;
  if (room) out.push(room);
  return out;
}
function solidHit(from: THREE.Vector3, dir: THREE.Vector3, far: number, list: THREE.Object3D[]): THREE.Intersection | null {
  collideRay.set(from, dir); collideRay.near = 0; collideRay.far = far;
  for (const h of collideRay.intersectObjects(list, true)) {
    const m = h.object as THREE.Mesh;
    if (!m.isMesh || !h.face) continue;
    let shown = true;
    for (let o: THREE.Object3D | null = m; o; o = o.parent) if (!o.visible) { shown = false; break; }
    const mat = Array.isArray(m.material) ? m.material[h.face.materialIndex] : m.material;
    if (shown && mat && mat.visible && mat.colorWrite !== false) return h;
  }
  return null;
}
/** Shorten/slide the move `m` (world, from the camera) so the camera stays COLLIDE_RADIUS off any solid surface. */
function collide(m: THREE.Vector3) {
  const list = colliders();
  if (!list.length) return;
  for (let i = 0; i < 3; i++) {
    const len = m.length();
    if (len < 1e-6) { m.set(0, 0, 0); return; }
    _cd.copy(m).divideScalar(len);
    const hit = solidHit(camera.position, _cd, len + COLLIDE_RADIUS, list);
    if (!hit) return;
    _cn.copy(hit.face!.normal).transformDirection(hit.object.matrixWorld);
    if (_cn.dot(_cd) > 0) _cn.negate();   // face the camera, whichever side of the surface the ray struck
    const allowed = Math.max(0, hit.distance - COLLIDE_RADIUS);
    const rest = m.clone().addScaledVector(_cd, -allowed);   // what is left of the move after reaching the surface
    rest.addScaledVector(_cn, -rest.dot(_cn));               // slide along the surface
    m.copy(rest).addScaledVector(_cd, allowed);
  }
  // Still blocked after sliding round three surfaces (a corner): stay put.
  m.set(0, 0, 0);
}

function moveWasd(dt: number) {
  if (!freeLook || !wasd.size) return;
  const k = (c: string) => (wasd.has(c) ? 1 : 0);
  camera.getWorldDirection(_wf).normalize();
  _wr.crossVectors(_wf, camera.up);
  if (_wr.lengthSq() < 1e-6) return;
  _wr.normalize();
  _wm.set(0, k('KeyE') - k('KeyQ'), 0)
    .addScaledVector(_wf, k('KeyW') - k('KeyS'))
    .addScaledVector(_wr, k('KeyD') - k('KeyA'));
  if (_wm.lengthSq() === 0) return;
  _wm.normalize().multiplyScalar(1.5 * Math.min(dt, 0.1));   // 1.5 m/s
  collide(_wm);
  if (_wm.lengthSq() === 0) return;
  camera.position.add(_wm);
  controls.target.add(_wm);
}

/** How far panning may move the view's centre from the home view's, metres (a machine with `orbit` has its own: Stage.panLimit). */
const PAN_LIMIT = { x: 1.2, down: 0.4, up: 1.0, z: 1.2 };
type PanLimit = typeof PAN_LIMIT;

/** Keep the view's centre within `limit` of `home` (moving the camera with it, so it does not turn). */
function limitPan(home: THREE.Vector3, limit: PanLimit) {
  const t = controls.target;
  const x = THREE.MathUtils.clamp(t.x, home.x - limit.x, home.x + limit.x);
  const y = THREE.MathUtils.clamp(t.y, home.y - limit.down, home.y + limit.up);
  const z = THREE.MathUtils.clamp(t.z, home.z - limit.z, home.z + limit.z);
  if (x === t.x && y === t.y && z === t.z) return;
  camera.position.x += x - t.x; camera.position.y += y - t.y; camera.position.z += z - t.z;
  t.set(x, y, z);
}
// After every move of the controls (not during the fly between machines, which drives the camera itself).
controls.addEventListener('change', () => { if (current && !tween && !freeLook) limitPan(current.home.target, current.panLimit); });

/**
 * A room-sized machine (machine.orbit) may be panned over all of it: its half-size plus 1 m each way from the
 * home view's centre, and from the floor to 1 m above it. Others keep the desk's PAN_LIMIT.
 */
function panLimitFor(machine: Machine, model: THREE.Object3D, home: View): PanLimit {
  if (!machine.orbit) return PAN_LIMIT;
  const b = new THREE.Box3().setFromObject(model);
  const t = home.target;
  return { x: Math.max(t.x - b.min.x, b.max.x - t.x) + 1, z: Math.max(t.z - b.min.z, b.max.z - t.z) + 1, down: Math.max(0, t.y - 0.2), up: b.max.y - t.y + 1 };
}

/** Where the lamp, fill and rim sit for the machine (machine.light): further out, brighter, wider shadow. */
let lightScale = 1;
const lightAt = new THREE.Vector3();   // where the static lights aim (the current machine's home target, eased)
let lightInit = false;
onTvLightShadowDirty(() => { renderer.shadowMap.needsUpdate = true; });
let lampLevel = 1;   // 0: the room lights are off (see "Room lighting")
let tvLightStrength = 0;
function applyLight(machine: Machine) {
  lightScale = machine.light?.scale ?? 1;
  const lit = environment?.def.lighting;
  key.intensity = 12 * lightScale * lightScale * (machine.light?.brightness ?? 1) * lampLevel * (lit?.lamp ?? 1);   // the same light on the target from further out (decay 2)
  key.color.set(lit?.lampColor ?? KEY_COLOR);
  key.shadow.camera.far = 6 * lightScale;
  key.shadow.camera.updateProjectionMatrix();
  key.shadow.radius = lightScale;   // read as the light's scale by the Soft shadows shader (soft-shadows.ts)
  post.aoRadius = 0.12 * lightScale;
}
const lightOffset = new THREE.Vector3();
/** A light's offset from the target, scaled for the machine and turned `yaw` about up. */
function placeLight(offset: THREE.Vector3, yaw: number): THREE.Vector3 {
  return lightOffset.copy(offset).multiplyScalar(lightScale).applyAxisAngle(THREE.Object3D.DEFAULT_UP, yaw);
}

function resize() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return; // pane hidden/collapsed: avoid zero-size framebuffers
  renderer.setSize(w, h, false);
  renderer.getDrawingBufferSize(postSize);
  post.setSize(postSize.x, postSize.y);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(canvas);
resize();

// ---- Machines -------------------------------------------------------------------------------------

// The Apple Parsons table each machine stands on: 2.44 x 1.07 m, top 0.86 m up, long side along x.
const TABLE = { model: 'apple-parsons-table.glb', top: TABLE_TOP, length: 2.44, gap: 0.6, setBack: 0.08 };

/** A machine in the scene, and everything that runs for it. */
type Stage = {
  machine: Machine;
  model: THREE.Object3D;
  table: THREE.Object3D;
  peripherals: THREE.Object3D | null;
  /** The monitor standing beside the machine (see Machine.monitor). */
  monitor: THREE.Object3D | null;
  /** The speakers either side of the machine: solid to the mouse and the cables. */
  speakers: THREE.Object3D[];
  /** The speakers' puck: solid to the other cables. */
  puck: THREE.Object3D | null;
  /** The mains lead (machine.powerCord). Kept out of the model so it does not count in the machine's size or solids. */
  powerCord?: THREE.Object3D;
  /** The peripherals' cables; the mouse's (if any) also limits where the mouse can go. */
  cables: Cable[];
  mouseCable: Cable | null;
  /** A mouse that is part of the machine's model (machine.modelMouse): the mouse, what it cannot pass through, and the machine's own parts. */
  modelMouse?: { mouse: THREE.Object3D; blockers: THREE.Object3D[]; body: THREE.Object3D[]; buttons: { part: THREE.Object3D; button: number }[] };
  /** A keyboard that is part of the machine's model (machine.modelKeyboard). */
  modelKeyboard?: { keyboard: THREE.Object3D; body: THREE.Object3D[] };
  /** The mesh the machine's picture is drawn on; null for a machine that is only shown. */
  screen: THREE.Mesh | null;
  home: View;
  radius: number;
  rig?: Rig;
  probe?: MirrorProbe | null;
  power?: Power;
  deskMouse?: DeskMouse;
  deskKeyboard?: DeskKeyboard;
  drive?: OpticalDrive | null;
  ioDoor?: IoDoor;
  /** A PC tower's case cover, which comes off to show the inside (src/case-cover.ts). */
  cover?: CaseCover | null;
  /** The PlayStation's power LED and reset button. */
  panel?: PlaystationPanel | null;
  /** The iPod's working menu, wheel and buttons (src/ipod.ts). */
  ipod?: Ipod | null;
  /** The stand-alone TV's power button and LED (tv-power.ts). */
  tvPower?: TvPower | null;
  tvLight?: TvLight;
  /** A custom PC tower assembled from part models (machine.build; src/pc-build/assemble.ts). */
  tower?: Tower;
  /** The monitor the custom PC was mounted with (pc-build/monitors.ts). */
  monitorId?: string;
  /** The custom tower's floppy drives (eject buttons and LEDs), or the Apple II's Disk IIs (latches and IN USE lamps). */
  floppies?: FloppyDrives;
  /** The running custom PC's generated VM (Custom mode), for live floppy swaps. */
  buildVm?: BuildVm;
  vm?: Vm;
  capture?: Capture;
  phone?: Phone;
  /** Physics for a device that is only shown (the iPad, the iPhone 4 without its emulator). */
  body?: DisplayPhysics;
  /** The GameCube's emulator (src/gamecube.ts) and its keyboard capture. */
  gamecube?: GameCube;
  gamecubeKeys?: ReturnType<typeof captureGameCubeKeys>;
  /** The PlayStation 2's native emulator (src/ps2.ts, desktop app only); its keyboard capture is `capture`. */
  ps2?: Ps2;
  /** The PS2's front LEDs (ps2-leds.ts). */
  ps2Leds?: Ps2Leds | null;
  /** Its disc tray as a media slot (src/ps2.ts ps2SlotVm): listed with the VMs' slots while it is on show. */
  ps2Slot?: Ps2Slot;
  /** A teletype console (machine.teletype): the 33 (the `monitor` model), the machine behind it, and the keyboard it takes. */
  teletype?: Teletype;
  ttyHover?: TtyHover;
  /** The machine behind the teletype: the Intellec 8 or the PDP-7. */
  intellec?: Intellec8 | Pdp7;
  ttyKeys?: { readonly active: boolean; take(): void; dispose(): void };
  /** How far the view's centre may be panned from the home view's (panLimitFor). */
  panLimit: PanLimit;
  /** The machine's guided tour (machine.tour; src/tour.ts), while it is the current machine. */
  tour?: Tour;
};

let current: Stage | null = null;
/** The physics option (iPhone, iPad, iPhone 4) (off by default; the Options menu). */
let phonePhysics = false;
const query = new URLSearchParams(location.search);
// The saved custom PCs are machines of their own (pc-build/pc-machines.ts), in MACHINES before ?machine= is read.
syncPcMachines();
const loader = new GLTFLoader();
// Draco-compressed models: the decoder is copied from three into public/draco/ (served locally, no CDN).
const draco = new DRACOLoader().setDecoderPath(import.meta.env.BASE_URL + 'draco/');
loader.setDRACOLoader(draco);

// ?v=<content hash> lets the server mark the model cacheable forever; it changes whenever the file does.
function modelUrl(file: string): string {
  const v = glbVersions[file];
  return import.meta.env.BASE_URL + file + (v ? `?v=${v}` : '');
}

/**
 * Anisotropic filtering on a model's textures: wood grain, labels and keycaps stay sharp at grazing angles (the
 * table seen from a seated view) instead of blurring. Nearly free on any GPU; capped at 8.
 */
const TEXTURE_SLOTS = ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap', 'bumpMap', 'alphaMap', 'specularColorMap', 'clearcoatNormalMap'] as const;
function sharpenTextures(root: THREE.Object3D): THREE.Object3D {
  const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  root.traverse((o) => {
    const m = (o as THREE.Mesh).material;
    if (!m) return;
    for (const mat of Array.isArray(m) ? m : [m]) {
      for (const slot of TEXTURE_SLOTS) {
        const t = (mat as unknown as Record<string, THREE.Texture | null | undefined>)[slot];
        if (t && t.anisotropy < aniso) { t.anisotropy = aniso; t.needsUpdate = true; }
      }
    }
  });
  return root;
}

function loadGlb(file: string, onProgress?: (p: number) => void): Promise<THREE.Object3D> {
  return new Promise((resolve, reject) => loader.load(modelUrl(file),
    (gltf) => resolve(sharpenTextures(gltf.scene)),
    (e) => { if (e.lengthComputable && e.total) onProgress?.(e.loaded / e.total); },
    reject));
}

/**
 * elonex-monitor.glb is in metres, but its rear case screws are placed in millimetres (e.g. x = -143), which
 * puts them hundreds of metres away and wrecks the model's bounding box. Any node that far out is
 * pulled back by 1000. (Fixing it in the model would make this a no-op.)
 */
function fixMillimetreNodes(root: THREE.Object3D) {
  root.traverse((o) => { if (o !== root && o.position.length() > 20) o.position.multiplyScalar(0.001); });
}

/** What stands for a new custom PC before its case is picked: nothing to see, but the size of a monitor and tower. */
function emptyPcPlaceholder(): THREE.Object3D {
  const root = new THREE.Group();
  root.name = 'Custom PC placeholder';
  const box = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.42, 0.45), new THREE.MeshBasicMaterial({ visible: false }));
  box.position.y = 0.21;
  root.add(box);
  return root;
}

/** The exhibit behind a machine's info card: a saved custom PC's is made from its parts; "Add Custom PC" has none. */
function exhibitFor(machine: Machine): Exhibit | undefined {
  if (machine.id === ADD_PC_ID) return undefined;
  const pc = isSavedPcMachine(machine) ? findPc(pcKeyFor(machine.id)!) : undefined;
  if (pc) { const base = EXHIBITS[ADD_PC_ID]; return base && savedPcExhibit(base, { ...pc, name: machine.name }); }
  return EXHIBITS[machine.id];
}

/** Assembled custom towers by their root (loadModel -> activate). */
const towers = new WeakMap<THREE.Object3D, Tower>();

type Loaded = { model: THREE.Object3D; peripherals: THREE.Object3D | null; monitor: THREE.Object3D | null; speaker: THREE.Object3D | null; puck: THREE.Object3D | null };

/** Load a machine's model and its keyboard and mouse; progress counts both downloads. */
async function loadModel(machine: Machine, onProgress?: (p: number) => void): Promise<Loaded> {
  // A custom PC (the draft behind "Add Custom PC", or a saved one): its monitor and parts are its own (pc-build/state.ts),
  // read here by key rather than from the active PC, since the stage on the table may still be the previous one.
  const pcKey = machine.build ? pcKeyFor(machine.id) ?? DRAFT : null;
  const pcBuild = pcKey !== null ? buildOf(pcKey) : null;
  if (pcKey !== null) applyMonitor(machine, monitorOf(pcKey));
  const files = [machine.model, machine.peripherals?.model, machine.monitor?.model, machine.speakers?.model, machine.speakers?.puck.model].filter((f): f is string => !!f);
  const parts = files.map(() => 0);
  const report = () => onProgress?.(parts.reduce((a, b) => a + b, 0) / parts.length);
  // A custom PC: the tower is assembled from part models instead of machine.model.
  // A new PC with no case picked yet: an empty table (an invisible stand-in the size of a monitor and tower, to frame).
  const [model, ...rest] = await Promise.all(files.map((f, i) => i === 0 && pcBuild
    ? (findPart('case', pcBuild.case)
      ? assembleTower(pcBuild, (file) => loadGlb(file)).then((t) => { parts[0] = 1; report(); towers.set(t.root, t); return t.root; })
      : Promise.resolve(emptyPcPlaceholder()))
    : loadGlb(f, (p) => { parts[i] = p; report(); })));
  const peripherals = machine.peripherals ? rest.shift() ?? null : null;
  const monitor = machine.monitor ? rest.shift() ?? null : null;
  // The PlayStation model is saved with its lid propped open; shut it (the nodes pivot on the hinge).
  if (machine.id === 'playstation') model.traverse((o) => { if (o.name.startsWith('ps1_cap')) o.quaternion.identity(); });
  if (monitor && !machine.monitor?.scale) fixMillimetreNodes(monitor);   // only for models in metres
  const speaker = machine.speakers ? rest.shift() ?? null : null;
  const puck = machine.speakers ? rest.shift() ?? null : null;
  return { model, peripherals, monitor, speaker, puck };
}

// Loaded once; every stage gets a copy sharing its geometry and materials.
const tableTemplate = loadGlb(TABLE.model).then((t) => {
  t.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } });
  return t;
});

/**
 * Put a loaded model in the scene on a table centred at `at`, a little back from its front edge.
 * Not interactive yet.
 */
function mount(machine: Machine, { model, peripherals, monitor: monitorModel, speaker, puck: puckModel }: Loaded, table: THREE.Object3D, at: THREE.Vector3): Stage {
  // A floor-standing machine (the PDP-7) leaves the table where it is: switchTo slides it away, boot hides it.
  if (!machine.floor) table.position.set(at.x, 0, at.z);
  scene.add(table);
  model.scale.setScalar(machine.scale);
  if (machine.yaw) model.rotation.y = machine.yaw;   // front towards +z, before it is measured and placed
  if (machine.pitch) model.rotation.x = -machine.pitch;   // lean back (top away from the viewer)
  model.traverse((o) => {
    const m = o as THREE.Mesh;
    if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; }
  });
  model.updateMatrixWorld(true);
  const radius =new THREE.Box3().setFromObject(model).getSize(new THREE.Vector3()).length() / 2;
  // What is placed (centred, and set against its monitor): the whole model, or all but its mouse.
  const underTable = machine.underTable ? model.getObjectByName(THREE.PropertyBinding.sanitizeNodeName(machine.underTable.part)) : undefined;
  const box = underTable ? boxWithout(model, underTable) : machine.modelMouse?.outsideFrame ? boxWithout(model, model.getObjectByName(machine.modelMouse.mouse)) : new THREE.Box3().setFromObject(model);
  const centre = box.getCenter(new THREE.Vector3());
  // A machine with a part under the desk is stood on its desktop level, not on its lowest point.
  const baseY = underTable ? machine.underTable!.surface * machine.scale : box.min.y;
  const standY = machine.floor ? 0 : TABLE.top;   // what it stands on: the floor or the table top
  // With a monitor, the two are centred on the table together: the monitor on the left, a gap, then the machine.
  let monitor: THREE.Object3D | null = null;
  let machineX = at.x;
  let machineZ = at.z - TABLE.setBack;
  if (monitorModel && machine.monitor) {
    monitor = monitorModel;
    monitor.scale.setScalar(machine.monitor.scale ?? 1);
    monitor.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } });
    monitor.updateMatrixWorld(true);
    const mb = new THREE.Box3().setFromObject(monitor), mc = mb.getCenter(new THREE.Vector3());
    const mw = mb.max.x - mb.min.x, tw = box.max.x - box.min.x;
    if (machine.monitor.place) {
      // Placed by hand on the machine (the 33 on the PDP-7's operator table): set below, once the machine is.
    } else if (machine.monitor.behind) {
      // Machine in front, monitor behind it, both centred on the table.
      const md = mb.max.z - mb.min.z, td = box.max.z - box.min.z, total = md + machine.monitor.gap + td;
      const zc = at.z - TABLE.setBack;
      machineZ = zc + (total - td) / 2;
      monitor.position.set(at.x - mc.x, TABLE.top - mb.min.y, zc - (total - md) / 2 - mc.z);
    } else {
      const left = at.x - (mw + machine.monitor.gap + tw) / 2;
      machineX = left + mw + machine.monitor.gap + tw / 2;
      monitor.position.set(left + mw / 2 - mc.x, TABLE.top - mb.min.y, at.z - mc.z - TABLE.setBack);
    }
    scene.add(monitor);
    monitor.updateMatrixWorld(true);
  }
  model.position.set(machineX - centre.x, standY - baseY, machineZ - centre.z);
  scene.add(model);
  model.updateMatrixWorld(true);
  if (monitor && machine.monitor?.place) {
    // Its base centred on `at` in the machine's frame, turned `yaw`.
    const { at: [px, py, pz], yaw } = machine.monitor.place;
    monitor.rotation.y = yaw;
    monitor.position.set(0, 0, 0);
    monitor.updateMatrixWorld(true);
    const mb = new THREE.Box3().setFromObject(monitor), mc = mb.getCenter(new THREE.Vector3());
    const p = model.localToWorld(new THREE.Vector3(px, py, pz).divideScalar(machine.scale));
    monitor.position.set(p.x - mc.x, p.y - mb.min.y, p.z - mc.z);
    monitor.updateMatrixWorld(true);
  }
  if (underTable) {
    // Stand that part on the floor (y = 0) under the table.
    underTable.position.y -= new THREE.Box3().setFromObject(underTable).min.y / machine.scale;
    model.updateMatrixWorld(true);
  }
  if (machine.videoLead && monitor) addVideoLead(machine.videoLead, model, monitor);
  const powerCord = machine.powerCord ? addPowerCord(machine.powerCord, model, table, machine.cableColor) : undefined;
  if (peripherals && machine.peripherals) {
    placePeripherals(peripherals, machine.peripherals, model);
    clearGlossParts(peripherals, ['Emac_G4_mouse_shell'], glossEnv);
  }
  const speakers = speaker && machine.speakers ? placeSpeakers(speaker, machine.speakers.gap, machine.speakers.toeIn ?? 0, model) : [];
  let puck: THREE.Object3D | null = null;
  if (puckModel && machine.speakers && speakers.length) puck = placePuck(puckModel, machine.speakers.puck.port, model);

  if (machine.glass) glassParts(model, machine.glass.names, scene.environment!, machine.glass);
  if (machine.frosted) frostParts(model, machine.frosted.names, machine.frosted);
  if (machine.clearPlastic) screenGlassParts([model, ...(peripherals ? [peripherals] : []), ...speakers], machine.clearPlastic);
  const probe = machine.metals ? polishMetals(model, machine.metals, metalEnv, { renderer, scene, background: metalEnv }, metalEnvDark) : null;
  const screenRoot = machine.screenOn === 'monitor' && monitor ? monitor : model;
  // Tube glass over the picture as an overlay, not transmission (which blurs the picture on 1x displays).
  if (machine.crt) crtGlassOverlay(screenRoot, machine.glass?.names);
  const screen = machine.screenMesh ? initScreen(screenRoot, renderer, machine.screenMesh, machine.screenInset, machine.crt, machine.screenOptions) : null;
  if (screen) screen.castShadow = false;
  // A little above the screen and pulled back, so the table top shows in front of the machine.
  // With a keyboard and mouse, from higher up and centred lower, so they are in view too.
  // A machine with no screen is framed whole, from the front.
  const home = !screen
    ? computeModelView(model, camera, machine.screenNormal, machine.view?.elevation ?? 0.3, machine.view?.pullBack ?? 1.35, monitor)
    : peripherals
    ? computeView(screen, model, camera, 0, machine.screenNormal, 0.35, 1.05, peripherals)
    : computeView(screen, model, camera, 0, machine.screenNormal, 0.2, 1.15, machine.screenOn === 'monitor' ? monitor : null);
  if (machine.phone) {
    // The display mesh's own axes do not line up with `screenNormal`; the phone stands facing +z, so view it from there, a little above.
    const d = home.position.distanceTo(home.target);
    home.position.copy(home.target).addScaledVector(new THREE.Vector3(0, 0.07, 1).normalize(), d);
  }
  const cables: Cable[] = [];
  // A machine with a `cableColor` gets its own white glossy cable plastic (one material per cable: each disposes its own).
  const cableMat = machine.cableColor === undefined ? undefined : () => new THREE.MeshStandardMaterial({ color: machine.cableColor, roughness: 0.3 });
  let mouseCable: Cable | null = null;
  const spec = machine.peripherals;
  if (peripherals && spec) {
    for (const c of spec.cables ?? []) {
      const cable = connectCable(c, spec, peripherals, model, table, speakers, puck, cableMat);
      if (!cable) continue;
      cables.push(cable);
      if (c.from === spec.mouse) mouseCable = cable;
    }
  }
  // A mouse in the model itself: the static cord is hidden and a dynamic cable runs from the plug to the mouse.
  const modelMouse = machine.modelMouse ? connectModelMouse(machine.modelMouse, model, table, speakers, puck, monitor) : null;
  if (modelMouse) { cables.push(modelMouse.cable); mouseCable = modelMouse.cable; }
  const modelKeyboard = machine.modelKeyboard ? connectModelKeyboard(machine.modelKeyboard, model, table, speakers, puck) : null;
  if (modelKeyboard?.cable) cables.push(modelKeyboard.cable);
  // The speaker cables: each speaker's to the puck, and the puck's to the machine's speaker socket.
  if (puck && machine.speakers) {
    const cable = (c: Cable | null) => { if (c) cables.push(c); };
    const blockers = [...speakers, ...(peripherals && spec ? (spec.blockers ?? []).map((n) => peripherals.getObjectByName(n)).filter((o): o is THREE.Object3D => !!o) : [])];
    puck.updateMatrixWorld(true);
    const pb = new THREE.Box3().setFromObject(puck), pc = pb.getCenter(new THREE.Vector3());
    const r = (pb.max.x - pb.min.x) / 2, y = pb.min.y + (pb.max.y - pb.min.y) * 0.5;
    const dir = (x: number, z: number) => new THREE.Vector3(x, 0, z);
    for (const sp of speakers) {
      const side = Math.sign(sp.position.x - model.position.x) || 1;   // -1 left speaker, 1 right
      const grommet = driverGrommet(sp);
      cable(initCable(scene, sp, null, table, blockers.concat(puck), model, {
        target: { pos: new THREE.Vector3(pc.x + side * r, y, pc.z), normal: dir(side, 0) },
        // Out of the cable grommet on the back of the driver, the way the speaker faces.
        exitPoint: grommet.pos, exitDir: grommet.dir, plug: 'none', direct: true, material: cableMat?.(), outwardFaces: !!cableMat,
      }));
    }
    const port = findPort(model, machine.speakers.puck.port);
    if (port) cable(initCable(scene, puck, port, table, blockers, model, {
      mouth: findMouth(model, machine.speakers.puck.port), exitPoint: new THREE.Vector3(pc.x, y, pb.max.z), exitDir: dir(0, 1), plug: 'jack', direct: true, material: cableMat?.(), outwardFaces: !!cableMat,
    }));
  }
  for (const c of cables) c.avoid(cables);
  if (machine.deskPaper) {
    const sheet = createDeskPaper(machine.deskPaper.lines, renderer.capabilities.getMaxAnisotropy());
    sheet.position.set(...machine.deskPaper.at).divideScalar(machine.scale);
    sheet.rotation.y = machine.deskPaper.yaw;
    model.add(sheet);
  }
  return { machine, model, table, peripherals, monitor, speakers, puck, powerCord, cables, mouseCable, modelMouse: modelMouse ? { mouse: modelMouse.mouse, blockers: modelMouse.blockers, body: modelMouse.body, buttons: modelMouse.buttons } : undefined,
    modelKeyboard: modelKeyboard && machine.modelKeyboard ? { keyboard: modelKeyboard.keyboard, body: machine.modelKeyboard.body.map((n) => model.getObjectByName(n)).filter((o): o is THREE.Object3D => !!o) } : undefined, screen, home, radius, probe,
    panLimit: panLimitFor(machine, model, home) };
}

/**
 * The mouse that is part of the machine's model: hide its static cord and run a dynamic cable (same
 * material and thickness) from the tip of its plug, out of the back of the machine, to the mouse.
 */
/**
 * The video lead from the machine to its monitor (machine.videoLead): a phono plug in the machine's socket, a BNC
 * plug in the monitor's, and the cable between, lying on the table. Static (neither end moves); added to the
 * machine's model so it goes with it.
 */
function addVideoLead(spec: NonNullable<Machine['videoLead']>, model: THREE.Object3D, monitor: THREE.Object3D) {
  model.updateMatrixWorld(true); monitor.updateMatrixWorld(true);
  const r = spec.radius, top = TABLE.top + r, s = spec.side;
  const fromTip = model.localToWorld(new THREE.Vector3(...spec.from.at)), fromDir = new THREE.Vector3(...spec.from.dir).transformDirection(model.matrixWorld);
  const toTip = monitor.localToWorld(new THREE.Vector3(...spec.to.at)), toDir = new THREE.Vector3(...spec.to.dir).transformDirection(monitor.matrixWorld);
  const tv = new THREE.Box3().setFromObject(monitor);
  const group = new THREE.Group();
  const black = new THREE.MeshStandardMaterial({ color: 0x151516, roughness: 0.55 });
  const nickel = new THREE.MeshStandardMaterial({ color: 0xc9c9c4, roughness: 0.25, metalness: 1 });
  /** A cylinder along `dir` from `at`, `len` long. */
  const barrel = (at: THREE.Vector3, dir: THREE.Vector3, len: number, r0: number, r1: number, mat: THREE.Material) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(r1, r0, len, 20), mat);
    m.position.copy(at).addScaledVector(dir, len / 2);
    m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
    m.castShadow = m.receiveShadow = true;
    group.add(m);
  };
  // Phono plug: a nickel sleeve over the socket's barrel, then the moulded body tapering to the cable.
  barrel(fromTip.clone().addScaledVector(fromDir, -0.004), fromDir, 0.006, 0.0044, 0.0044, nickel);
  barrel(fromTip.clone().addScaledVector(fromDir, 0.002), fromDir, 0.016, 0.0052, 0.0048, black);
  barrel(fromTip.clone().addScaledVector(fromDir, 0.018), fromDir, 0.008, 0.0042, r * 1.2, black);
  // BNC plug: the knurled nickel bayonet sleeve over the socket, then a black boot.
  barrel(toTip.clone().addScaledVector(toDir, -0.006), toDir, 0.016, 0.0058, 0.0058, nickel);
  barrel(toTip.clone().addScaledVector(toDir, 0.010), toDir, 0.006, 0.0045, 0.0045, nickel);
  barrel(toTip.clone().addScaledVector(toDir, 0.016), toDir, 0.014, 0.004, r * 1.2, black);
  const a = fromTip.clone().addScaledVector(fromDir, 0.026), b = toTip.clone().addScaledVector(toDir, 0.03);
  // Plan route (corners rounded below): down out of the machine into the gap, along it to beyond the monitor's
  // side, back along that side to behind it, across behind it to under the socket, and up into the plug.
  const sideX = (s < 0 ? tv.min.x : tv.max.x) + s * 0.035;
  const gapZ = a.z + fromDir.z * 0.03;
  const behindZ = b.z + toDir.z * 0.012;   // just behind the plug's boot: the table ends a little further back
  const corners = [
    new THREE.Vector3(a.x, top, gapZ),
    new THREE.Vector3(sideX, top, gapZ),
    new THREE.Vector3(sideX, top, behindZ),
    new THREE.Vector3(sideX - s * 0.06, top, behindZ),
  ];
  // Round each inner corner with a quadratic curve 4 cm either side.
  const plan: THREE.Vector3[] = [corners[0]];
  for (let i = 1; i < corners.length - 1; i++) {
    const p = corners[i], pin = p.clone().add(corners[i - 1].clone().sub(p).setLength(0.04)), pout = p.clone().add(corners[i + 1].clone().sub(p).setLength(0.04));
    for (let k = 0; k <= 6; k++) {
      const t = k / 6;
      plan.push(pin.clone().multiplyScalar((1 - t) * (1 - t)).addScaledVector(p, 2 * t * (1 - t)).addScaledVector(pout, t * t));
    }
  }
  // From the monitor's back corner it hangs up to the plug across the monitor's back (there is no room on the
  // table behind it), sagging a little.
  const hang = corners[corners.length - 1];
  const up = (t: number) => new THREE.Vector3(THREE.MathUtils.lerp(hang.x, b.x, t), top + (b.y - top) * Math.pow(t, 1.8), behindZ + (b.z - behindZ) * t * 0.5);
  const pts = [a, a.clone().addScaledVector(fromDir, 0.01).setY((a.y + top) / 2), ...plan, hang, up(0.35), up(0.65), up(0.88),
    b.clone().addScaledVector(toDir, 0.006), b];
  const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
  const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 240, r, 10), black);
  tube.castShadow = tube.receiveShadow = true;
  group.add(tube);
  // Into the model's space (it is unrotated; its scale is undone so the sizes stay in metres).
  const inv = new THREE.Matrix4().copy(model.matrixWorld).invert();
  group.applyMatrix4(inv);
  model.add(group);
}

/**
 * The mains lead (machine.powerCord): a white plug seated in the AC inlet, its back flush with the machine's skirt,
 * a short boot, then the cable straight back across the table, over its back edge and down to the floor. Static;
 * in the scene (world space), moved with the stage.
 */
function addPowerCord(spec: NonNullable<Machine['powerCord']>, model: THREE.Object3D, table: THREE.Object3D, color?: number): THREE.Object3D {
  model.updateMatrixWorld(true); table.updateMatrixWorld(true);
  const tb = new THREE.Box3().setFromObject(table);
  const r = spec.radius, top = TABLE.top, edge = tb.min.z;
  // Socket (model space, metres): the middle of its opening on the skirt, and the way out of it.
  const c = model.localToWorld(new THREE.Vector3(...spec.socket.at));
  const out = new THREE.Vector3(...spec.socket.dir).transformDirection(model.matrixWorld);
  const group = new THREE.Group();
  const white = new THREE.MeshStandardMaterial({ color: color ?? 0xe9e9e4, roughness: color === undefined ? 0.42 : 0.3 });
  const shadow = (m: THREE.Mesh) => { m.castShadow = m.receiveShadow = true; group.add(m); };
  const bootLen = 0.018;
  if (!spec.bare) {
    const [w, h] = spec.socket.size ?? [0.025, 0.017], depth = spec.socket.depth ?? 0.011;
    // Plug: a rounded block filling the opening, its back face flush with the skirt.
    const cr = spec.socket.corner ?? 0.002, shape = new THREE.Shape();
    shape.moveTo(-w / 2 + cr, -h / 2);
    shape.lineTo(w / 2 - cr, -h / 2); shape.quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + cr);
    shape.lineTo(w / 2, h / 2 - cr); shape.quadraticCurveTo(w / 2, h / 2, w / 2 - cr, h / 2);
    shape.lineTo(-w / 2 + cr, h / 2); shape.quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - cr);
    shape.lineTo(-w / 2, -h / 2 + cr); shape.quadraticCurveTo(-w / 2, -h / 2, -w / 2 + cr, -h / 2);
    const bevel = 0.0005;
    const plugGeom = new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: true, bevelThickness: bevel, bevelSize: -bevel * 0.2, bevelOffset: 0, bevelSegments: 3, curveSegments: 8 });
    plugGeom.translate(0, 0, -depth - bevel);   // extrudes along +z: its outer face (bevel included) ends at z = 0
    const plug = new THREE.Mesh(plugGeom, white);
    plug.position.copy(c);
    plug.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), out);
    shadow(plug);
    // Strain-relief boot out of the plug's face: a smooth taper (lathe profile along its axis) down to the cable.
    const bootR = Math.min(h * 0.32, r * 1.5), prof: THREE.Vector2[] = [];
    for (let i = 0; i <= 16; i++) {
      const t = i / 16, k = t * t * (3 - 2 * t);
      prof.push(new THREE.Vector2(THREE.MathUtils.lerp(bootR, r * 1.06, k), t * bootLen));
    }
    const boot = new THREE.Mesh(new THREE.LatheGeometry(prof, 32), white);
    boot.position.copy(c).addScaledVector(out, -0.0005);
    boot.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), out);
    shadow(boot);
  }
  const y = top + r;
  let head: THREE.Vector3[], x: number, z0: number, z1: number;
  if (spec.bare) {
    // No plug (the iMac G3's): the cable starts inside the hole (its end hidden), comes straight out, and hangs in
    // a curve down to the table a little way out (the hole is high up and faces out and down), then turns back.
    const a = c.clone().addScaledVector(out, -0.008), drop = a.y - y;
    const oh = out.clone().setY(0).normalize();
    const at = (d: number, k: number, back = 0) => a.clone().addScaledVector(oh, d).setY(y + drop * k).add(new THREE.Vector3(0, 0, -back));
    const land = at(0.075, 0, 0.04);
    head = [a, a.clone().addScaledVector(out, 0.014), a.clone().addScaledVector(out, 0.032), at(0.05, 0.5, 0.004), at(0.066, 0.14, 0.018), land];
    z1 = edge + 0.04; z0 = (land.z + z1) / 2; x = land.x - 0.006;
  } else {
    // The cable starts inside the boot (its open end hidden) and leaves straight out before it sags to the table.
    const a = c.clone().addScaledVector(out, bootLen * 0.4);
    x = a.x;
    head = [
      a,
      a.clone().addScaledVector(out, 0.012),
      a.clone().addScaledVector(out, 0.026).setY(a.y - (a.y - y) * 0.2),
      new THREE.Vector3(x, (a.y + y) / 2 - 0.002, a.z + out.z * 0.05),
      new THREE.Vector3(x, y, a.z + out.z * 0.085),
    ];
    z0 = (a.z + edge) / 2 + 0.05; z1 = edge + 0.04;
  }
  const pts = [
    ...head,
    // Across the table with a slight drift, as a laid cable has.
    new THREE.Vector3(x + 0.012, y, z0),
    new THREE.Vector3(x + 0.02, y, z1),
    // Over the lip (kept off the corner by the cable's own radius), then straight down.
    new THREE.Vector3(x + 0.022, y, edge + 0.01),
    new THREE.Vector3(x + 0.022, top + r * 0.75, edge - r * 0.6),
    new THREE.Vector3(x + 0.022, top + 0.001, edge - r - 0.001),
    new THREE.Vector3(x + 0.022, top - 0.03, edge - r - 0.002),
    new THREE.Vector3(x + 0.022, top * 0.5, edge - r - 0.005),
    new THREE.Vector3(x + 0.024, 0.12, edge - r - 0.01),
    // Reaches the floor and curls away from the desk.
    new THREE.Vector3(x + 0.035, r * 1.3, edge - 0.06),
    new THREE.Vector3(x + 0.08, r, edge - 0.16),
    new THREE.Vector3(x + 0.14, r, edge - 0.2),
  ];
  const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
  shadow(new THREE.Mesh(new THREE.TubeGeometry(curve, 480, r, 16), white));
  scene.add(group);
  return group;
}

/** The world box of `root`'s meshes, leaving out `skip` and everything under it. */
function boxWithout(root: THREE.Object3D, skip: THREE.Object3D | undefined): THREE.Box3 {
  const box = new THREE.Box3(), b = new THREE.Box3();
  const visit = (o: THREE.Object3D) => {
    if (o === skip) return;
    const m = o as THREE.Mesh;
    if (m.isMesh) {
      if (!m.geometry.boundingBox) m.geometry.computeBoundingBox();
      box.union(b.copy(m.geometry.boundingBox!).applyMatrix4(m.matrixWorld));
    }
    o.children.forEach(visit);
  };
  root.updateMatrixWorld(true);
  visit(root);
  return box;
}

function connectModelMouse(m: ModelMouse, model: THREE.Object3D, table: THREE.Object3D, speakers: THREE.Object3D[], puck: THREE.Object3D | null, monitor: THREE.Object3D | null) {
  const find = (n: string) => model.getObjectByName(n) ?? null;
  const mouse = find(m.mouse), cord = find(m.cable) as THREE.Mesh | null, plug = find(m.plug);
  const body = m.body.map(find).filter((o): o is THREE.Object3D => !!o);
  // The cable is draped over these (the machine's own parts, unless it plugs into something else, like a keyboard).
  const cableBody = m.cableBody ? m.cableBody.map(find).filter((o): o is THREE.Object3D => !!o) : body;
  if (!mouse || !cord || !plug || !body.length || !cableBody.length) { console.warn(`Model mouse: "${m.mouse}", "${m.cable}", "${m.plug}" or the body not found`); return null; }
  // The monitor too: neither the mouse nor its cable goes under it.
  const blockers = (m.blockers ?? []).map(find).filter((o): o is THREE.Object3D => !!o).concat(speakers, puck ? [puck] : [], monitor ? [monitor] : []);
  // The plug's tip: the middle of the face of its box that points out of the machine.
  const dir = new THREE.Vector3(...(m.plugDir ?? [0, 0, -1])).normalize();
  const tip = tipOf(model, plug, dir);
  if (m.plugOffset) tip.add(new THREE.Vector3(...m.plugOffset));
  const material = cordMaterial(cord);
  if (!m.keepCable) cord.visible = false;
  const target = { pos: tip, normal: dir };
  const cable = initCable(scene, mouse, null, table, blockers, model, {
    target, plug: m.plugKind ?? 'none', plugColor: m.plugColor, upright: m.plugUpright, length: m.length, direct: m.direct, exitHeight: m.exitHeight, exitAlong: m.exitAlong, side: m.side,
    radius: m.radius, material, baseParts: cableBody, outwardFaces: true, box: m.boxBody, nodes: m.nodes,
  });
  if (m.splitButton) splitMouseButton(mouse, m.splitButton);
  // Its buttons, when they are parts of their own: each clicks its own button of the guest's mouse.
  const buttons = (m.buttons ?? []).map((b) => ({ part: find(b.name), button: b.button }))
    .filter((b): b is { part: THREE.Object3D; button: number } => !!b.part);
  return { mouse, blockers, body, cable, buttons };
}

/**
 * A keyboard that is part of the machine's model: its keys type, and a dynamic cable runs from the back
 * of it to the machine (the iMac G3's, which the mouse also plugs into).
 */
function connectModelKeyboard(k: ModelKeyboard, model: THREE.Object3D, table: THREE.Object3D, speakers: THREE.Object3D[], puck: THREE.Object3D | null) {
  const find = (n: string) => model.getObjectByName(n) ?? null;
  let keyboard = find(k.keyboard);
  if (!keyboard && k.collect && k.keys) {
    // Loose key nodes at the model's root: group them (the group has no transform, so each key stays where it was).
    const t = k.keys;
    const keys = model.children.filter((o) => (o as THREE.Mesh).isMesh && (o.name in t.names || /^[A-Za-z0-9]$/.test(o.name)));
    if (keys.length) { const g = new THREE.Group(); g.name = k.keyboard; model.add(g); for (const o of keys) g.add(o); keyboard = g; }
  }
  if (!keyboard) { console.warn(`Model keyboard: "${k.keyboard}" not found`); return null; }
  // No dynamic cable: the model's own stays (the NeXT's).
  if (!k.cable || !k.to || !k.gap) return { keyboard, cable: null };
  const look = find(k.cable) as THREE.Mesh | null, to = find(k.to), door = find(k.gap.door) as THREE.Mesh | null;
  const body = k.body.map(find).filter((o): o is THREE.Object3D => !!o);
  if (!look || !to || !door || !body.length) { console.warn(`Model keyboard: "${k.cable}", "${k.to}", "${k.gap.door}" or the body not found`); return null; }
  const material = cordMaterial(look);
  const radius = k.radius ?? 0.002;
  // The plug sits in the socket, pointing out of it.
  const dir = new THREE.Vector3(...(k.toDir ?? [1, 0, 0])).normalize();
  const tip = tipOf(model, to, dir);
  const plug = new THREE.Mesh(new THREE.BoxGeometry(0.016, 0.0055, 0.012), new THREE.MeshStandardMaterial({ color: 0xeeeeec, roughness: 0.35 }));
  plug.position.copy(model.worldToLocal(tip.clone().addScaledVector(dir, 0.004)));
  plug.scale.setScalar(1 / model.scale.x);   // the model is in centimetres
  plug.castShadow = true;
  // The cable leaves the machine through a notch cut in the bottom edge of the (shut) I/O door, at the hinge line.
  const f = doorFrame(door, new THREE.Vector3(...(k.gap.out ?? [1, 0, 0])));
  const at = (a: number, u: number, n: number) => f.centre.clone().addScaledVector(f.along, a).addScaledVector(f.up, u).addScaledVector(f.out, n);
  const a = THREE.MathUtils.lerp(f.a[0], f.a[1], k.gap.along), u = f.u[0] + (k.gap.up ?? 0.009);
  const gap = at(a, u, f.n[1] + 0.001);
  // Out of the notch and straight down the side (not out over the open door).
  const leave = f.out.clone().multiplyScalar(0.3).addScaledVector(f.up, -0.95).normalize();
  // From the plug: out of the socket, down inside the bay behind the door to the height of the notch, then out through it.
  const end = tip.clone().addScaledVector(dir, 0.012);
  const behind = at(a, u, f.n[0] - 0.006);
  // It carries on a little beyond the notch, along the way the cable leaves, and the cable outside starts exactly where it ends.
  const join = gap.clone().addScaledVector(leave, 0.008);
  const curve = new THREE.CatmullRomCurve3([end, end.clone().addScaledVector(dir, 0.01), behind.clone().lerp(end, 0.3).setY(behind.y + 0.012), behind, at(a, u, (f.n[0] + f.n[1]) / 2), gap, join]
    .map((v) => model.worldToLocal(v.clone())), false, 'centripetal');
  const inner = new THREE.Mesh(new THREE.TubeGeometry(curve, 60, radius / model.scale.x, 8), material);
  inner.castShadow = true;
  model.add(plug, inner);
  // ...and from the gap, a dynamic cable to the keyboard.
  const blockers = (k.blockers ?? []).map(find).filter((o): o is THREE.Object3D => !!o);
  const cable = initCable(scene, keyboard, null, table, blockers.concat(speakers, puck ? [puck] : []), model, {
    target: { pos: join.clone().addScaledVector(leave, -0.002), normal: leave }, plug: 'none', length: k.length, exitHeight: k.exitHeight, exitAlong: k.exitAlong, side: k.side,
    radius, material, baseParts: body, outwardFaces: true,
  });
  return { keyboard, cable };
}

/** Cut the mouse button out of the mesh it is merged into (see ModelMouse.splitButton): a mesh of its own, same material, same place. */
function splitMouseButton(mouse: THREE.Object3D, s: NonNullable<ModelMouse['splitButton']>) {
  if (mouse.getObjectByName(s.name)) return;
  let src: THREE.Mesh | null = null;
  mouse.traverse((o) => { const m = o as THREE.Mesh; if (!src && m.isMesh && (m.material as THREE.Material).name === s.material) src = m; });
  const mesh = src as THREE.Mesh | null;
  if (!mesh || !mesh.parent) { console.warn(`Model mouse: no "${s.material}" mesh to take the button from`); return; }
  const g = mesh.geometry, pos = g.getAttribute('position'), index = g.getIndex();
  const tri = index ? index.count / 3 : pos.count / 3;
  const at = (t: number, k: number) => index ? index.getX(t * 3 + k) : t * 3 + k;
  const rest: number[] = [], button: number[] = [];
  for (let t = 0; t < tri; t++) {
    const a = at(t, 0), b = at(t, 1), c = at(t, 2);
    const centre = (pos.getComponent(a, s.axis) + pos.getComponent(b, s.axis) + pos.getComponent(c, s.axis)) / 3;
    (centre < s.below ? button : rest).push(a, b, c);
  }
  if (!button.length) { console.warn('Model mouse: the button split found no triangles'); return; }
  const part = new THREE.BufferGeometry();
  for (const name of Object.keys(g.attributes)) part.setAttribute(name, g.getAttribute(name));
  part.setIndex(button);
  g.setIndex(rest);
  const piece = new THREE.Mesh(part, mesh.material);
  piece.name = s.name;
  piece.position.copy(mesh.position); piece.quaternion.copy(mesh.quaternion); piece.scale.copy(mesh.scale);
  piece.castShadow = mesh.castShadow; piece.receiveShadow = mesh.receiveShadow;
  mesh.parent.add(piece);
}

/** Where a cable plugs into `obj`: the middle of the face of its box that points along `dir`. */
function tipOf(model: THREE.Object3D, obj: THREE.Object3D, dir: THREE.Vector3): THREE.Vector3 {
  model.updateMatrixWorld(true);
  const pb = new THREE.Box3().setFromObject(obj), pc = pb.getCenter(new THREE.Vector3()), ph = pb.getSize(new THREE.Vector3()).multiplyScalar(0.5);
  return pc.clone().addScaledVector(dir, Math.abs(dir.x) * ph.x + Math.abs(dir.y) * ph.y + Math.abs(dir.z) * ph.z);
}

/** A cable's material: the look of the static cord it replaces (its colour, and its texture averaged over the cord's texture coordinates). */
function cordMaterial(cord: THREE.Mesh): THREE.MeshStandardMaterial {
  const src = (Array.isArray(cord.material) ? cord.material[0] : cord.material) as THREE.MeshStandardMaterial;
  // A translucent cord (the iMac G3's) stays translucent: the cable takes a copy of its material.
  if ((src as THREE.MeshPhysicalMaterial).transmission > 0) {
    const m = src.clone() as THREE.MeshPhysicalMaterial;
    m.thickness = 0.004;
    return m;
  }
  const material = new THREE.MeshStandardMaterial({ color: src.color, roughness: src.roughness, metalness: src.metalness });
  const uvs = cord.geometry.getAttribute('uv'), img = src.map?.image as CanvasImageSource & { width: number; height: number } | undefined;
  if (uvs && img) {
    const cv = document.createElement('canvas');
    cv.width = img.width; cv.height = img.height;
    const g = cv.getContext('2d', { willReadFrequently: true });
    if (g) {
      g.drawImage(img, 0, 0);
      const sum = [0, 0, 0], n = uvs.count;
      for (let i = 0; i < n; i++) {
        const x = Math.min(cv.width - 1, Math.max(0, Math.floor(THREE.MathUtils.euclideanModulo(uvs.getX(i), 1) * cv.width)));
        const y = Math.min(cv.height - 1, Math.max(0, Math.floor(THREE.MathUtils.euclideanModulo(uvs.getY(i), 1) * cv.height)));
        const px = g.getImageData(x, y, 1, 1).data;
        for (let k = 0; k < 3; k++) sum[k] += px[k] / 255;
      }
      // (glTF textures are not flipped: v runs down the image.) Texture pixels are sRGB; the material's colour is set in sRGB too, so it converts the same way.
      material.color.multiply(new THREE.Color().setRGB(sum[0] / n, sum[1] / n, sum[2] / n, THREE.SRGBColorSpace));
    }
  }
  return material;
}

/** A cable from a peripheral to its port on the machine. */
function connectCable(c: CableSpec, spec: Peripherals, kit: THREE.Object3D, model: THREE.Object3D, table: THREE.Object3D, speakers: THREE.Object3D[], puck: THREE.Object3D | null, makeMaterial?: () => THREE.Material): Cable | null {
  const from = kit.getObjectByName(c.from);
  const port = findPort(model, c.port);
  if (!from || !port) { console.warn(`Cable: "${c.from}" or "${c.port}" not found`); return null; }
  const blockers = (spec.blockers ?? []).map((n) => kit.getObjectByName(n)).filter((o): o is THREE.Object3D => !!o).concat(speakers, puck ? [puck] : []);
  return initCable(scene, from, port, table, blockers, model, { exitAlong: c.exitAlong, exitHeight: c.exitHeight, side: c.side, mouth: findMouth(model, c.port), material: makeMaterial?.(), outwardFaces: !!makeMaterial });
}

/**
 * Where the cable leaves a speaker, and the direction: the grommet at the back of its driver (its
 * rearmost point), straight out of the back. Found in the speaker's own frame, so it follows the
 * speaker however it is turned.
 */
function driverGrommet(speaker: THREE.Object3D): { pos: THREE.Vector3; dir: THREE.Vector3 } {
  const driver = (speaker.getObjectByName('ProSpeaker_Single_Driver') ?? speaker) as THREE.Mesh;
  speaker.updateMatrixWorld(true);
  const toLocal = speaker.matrixWorld.clone().invert();
  const back = new THREE.Vector3(0, 0, Infinity), v = new THREE.Vector3();
  driver.traverse((o) => {
    const m = o as THREE.Mesh, attr = m.isMesh ? m.geometry.attributes.position : undefined;
    if (!attr) return;
    const toSpeaker = toLocal.clone().multiply(m.matrixWorld);
    for (let i = 0; i < attr.count; i++) {
      v.fromBufferAttribute(attr, i).applyMatrix4(toSpeaker);
      if (v.z < back.z) back.copy(v);
    }
  });
  const q = speaker.getWorldQuaternion(new THREE.Quaternion());
  return { pos: back.applyMatrix4(speaker.matrixWorld), dir: new THREE.Vector3(0, 0, -1).applyQuaternion(q).setY(0).normalize() };
}

/** A port's opening ("<port> | molded opening edge"), from the name of the part the plug goes into ("<port> | ..."). */
function findMouth(model: THREE.Object3D, portName: string): THREE.Object3D | undefined {
  return findPort(model, `${portName.split(' | ')[0]} | molded opening edge`);
}

function findPort(model: THREE.Object3D, name: string): THREE.Object3D | undefined {
  let port: THREE.Object3D | undefined;
  model.traverse((o) => { if (((o.userData?.name as string | undefined) ?? o.name) === name) port = o; });
  return port;
}

/** Stand the puck on the table behind the machine, by its speaker socket. */
function placePuck(puck: THREE.Object3D, portName: string, model: THREE.Object3D): THREE.Object3D {
  const p = puck.clone();
  p.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } });
  p.position.set(0, 0, 0);
  p.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(p), c = box.getCenter(new THREE.Vector3());
  const machineBox = new THREE.Box3().setFromObject(model);
  const port = findPort(model, portName);
  const px = port ? new THREE.Box3().setFromObject(port).getCenter(new THREE.Vector3()).x : (machineBox.min.x + machineBox.max.x) / 2;
  p.position.set(px - c.x, TABLE.top - box.min.y, machineBox.min.z - 0.08 - c.z);
  scene.add(p);
  p.updateMatrixWorld(true);
  return p;
}

/** Stand a speaker on the table either side of the machine, a gap away from its widest points. */
function placeSpeakers(template: THREE.Object3D, gap: number, toeIn: number, model: THREE.Object3D): THREE.Object3D[] {
  const placed: THREE.Object3D[] = [];
  const machineBox = new THREE.Box3().setFromObject(model);
  const machineCentre = machineBox.getCenter(new THREE.Vector3());
  for (const side of [-1, 1]) {
    const sp = template.clone();
    sp.position.set(0, 0, 0);
    sp.rotation.y = -side * THREE.MathUtils.degToRad(toeIn);   // turned in towards the machine
    sp.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } });
    sp.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(sp);
    const c = box.getCenter(new THREE.Vector3());
    const x = side === -1 ? machineBox.min.x - gap - box.max.x : machineBox.max.x + gap - box.min.x;
    sp.position.set(x, TABLE.top - box.min.y, machineCentre.z - c.z);
    scene.add(sp);
    sp.updateMatrixWorld(true);
    placed.push(sp);
  }
  return placed;
}

/** Stand the keyboard and mouse on the table, centred in front of the machine. */
function placePeripherals(obj: THREE.Object3D, spec: Peripherals, model: THREE.Object3D) {
  obj.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } });
  obj.updateMatrixWorld(true);
  const all = new THREE.Box3().setFromObject(obj);
  const centreObj = spec.centreOn ? obj.getObjectByName(spec.centreOn) : undefined;
  const centre = new THREE.Box3().setFromObject(centreObj ?? obj).getCenter(new THREE.Vector3());
  const machineBox = new THREE.Box3().setFromObject(model);
  const machineCentre = machineBox.getCenter(new THREE.Vector3());
  obj.position.set(machineCentre.x - centre.x, TABLE.top - all.min.y, machineBox.max.z + spec.gap - all.min.z);
  scene.add(obj);
  obj.updateMatrixWorld(true);
  // The kit is stood on its lowest point; stand the keyboard and mouse each on the table too (one may sit higher
  // than the other in the file, as the G4's keyboard did, 8 mm up).
  for (const name of [spec.keyboard, spec.mouse]) {
    const part = name ? obj.getObjectByName(name) : undefined;
    if (!part?.parent) continue;
    const lift = new THREE.Box3().setFromObject(part).min.y - TABLE.top;
    if (Math.abs(lift) < 1e-5) continue;
    const at = part.getWorldPosition(new THREE.Vector3());
    part.position.copy(part.parent.worldToLocal(at.setY(at.y - lift)));
    obj.updateMatrixWorld(true);
  }
}

/**
 * Guest pixels per metre the desk mouse travels, both ways: dragging it moves the Mac's pointer,
 * and pointer movement sent to the Mac moves it. 8000: 13 cm across a 1024-pixel screen.
 */
const MOUSE_PX_PER_M = 8000;

/** Make a mounted machine usable: arm, power button, orbit limits. */
function activate(stage: Stage) {
  restoreFreeLook();   // (it sets the orbit limits below; free look goes back on at the end)
  const { machine, model, screen } = stage;
  // Accessories can be put on its table now (accessories.ts).
  // (Not for a floor-standing machine: its table has slid away.)
  if (!machine.floor) accessories.bind({ table: stage.table, home: stage.home, parts: () => stageParts(stage) });
  if (machine.rig) stage.rig = initRig(model, camera, canvas, controls);
  // A stand-alone TV with a power button starts off (dark picture, unlit LED) until it is pressed.
  if (machine.tvPower && stage.monitor) stage.tvPower = initTvPower(stage.monitor, machine.tvPower, camera, canvas);
  const tvScreen = getScreenMesh();
  if ((machine.tvPower || machine.screenLight) && tvScreen) {
    stage.tvLight = initTvLight(renderer, scene, tvScreen, machine.screenNormal);
    stage.tvLight.warm(camera).catch(() => { /* built on first use instead */ });   // so dimming the room does not stall
  }
  // The DVD drive's tray: the VM opens and closes it. Clicking it while it is out pushes it back in
  // (through the VM's drive while the Mac is running; by hand while it is off).
  // (The PlayStation and the Dreamcast have a hand-operated lid instead: the eject button pops it open.)
  const pushTray = () => {
    const vm = stage.vm;
    if (vm && vm.status !== 'stopped' && vm.status !== 'error') vm.cdromCloseTray();
    else drive?.setOpen(false);
  };
  const vmRunning = () => !!stage.vm && stage.vm.status === 'running';
  // Small button caps clicked anywhere over their bounding box (the PS2's RESET and EJECT: a cap and an icon decal
  // each, with gaps): an invisible box inside each node, before power.ts and slide-drive.ts take the nodes' meshes.
  for (const name of machine.hitBoxes ?? []) {
    const node = model.getObjectByName(name);
    if (!node || node.getObjectByName(`${name}_hit`)) continue;
    const box = new THREE.Box3();
    for (const c of node.children) {
      const m = c as THREE.Mesh;
      if (!m.isMesh) continue;
      m.geometry.computeBoundingBox();
      box.union(m.geometry.boundingBox!.clone().applyMatrix4(m.matrix));
    }
    if (box.isEmpty()) continue;
    const hit = new THREE.Mesh(new THREE.BoxGeometry(...box.getSize(new THREE.Vector3()).toArray()), new THREE.MeshBasicMaterial({ visible: false }));
    hit.name = `${name}_hit`;
    box.getCenter(hit.position);
    node.add(hit);
  }
  // A custom PC tower: its CD-ROM drive's tray (pc-build/cd-drive.ts), whichever drive the picker fits.
  const towerNow = towers.get(model);
  const drive = stage.drive = towerNow ? initCdDrive(towerNow, camera, canvas, () => stage.vm)
    // A top-loader's lid opened by hand takes the disc out of the drive (it then lies loose on the spindle, to be taken,
    // or goes back in when the lid shuts on it: media/scene.ts), whether the console runs or not.
    : machine.lid ? initHingedLid(model, machine.lid, camera, canvas, (open) => {
      const slot = machine.slots?.[0]?.slot, vmId = stage.vm?.definition.id ?? machine.vm?.id;
      if (open && slot && vmId && mediaSlots.list().some((r) => r.vmId === vmId && r.slot === slot)) mediaSlots.eject(vmId, slot);
    })
    : machine.slideDrive ? initSlideDrive(model, machine.slideDrive, camera, canvas, pushTray, () => {
      // A tray worked by hand (the PS2's EJECT, on or off): out, with the disc that was in it on it (the slot lets it
      // go: media/scene.ts brings it out on the tray), or in again (a disc on it goes in: media/scene.ts closedOn).
      if (machine.slideDrive!.byHand) {
        if (!drive) return;
        const slot = machine.slots?.[0]?.slot, vmId = stage.vm?.definition.id ?? (machine.ps2 ? PS2_VM_DEF.id : machine.vm?.id);
        if (!drive.open && slot && vmId && mediaSlots.list().some((r) => r.vmId === vmId && r.slot === slot)) mediaSlots.eject(vmId, slot);
        drive.setOpen(!drive.open);
        return;
      }
      // A library disc in the drive: eject it through the media slot, so a disc the Mac holds says why nothing happens.
      const slot = machine.slots?.[0]?.slot, vm = stage.vm;
      if (vm && slot && vm.mediaIn(slot) && !vm.mediaStatus(slot)?.trayOpen) vm.mediaEject(slot); else vm?.cdromEject();
    }, () => !!machine.slideDrive?.byHand || vmRunning())
    : initOpticalDrive(model, camera, canvas, pushTray);
  probeDirty = true;   // the machine has arrived where it will stay: take its reflections
  // A hinged door over the ports (the iMac G3's): click or drag it.
  const doorSpec = machine.ioDoor, doorMesh = doorSpec ? model.getObjectByName(doorSpec.door) : undefined;
  if (doorSpec && doorMesh) {
    const occluders = (doorSpec.occluders ?? []).map((n) => model.getObjectByName(n)).filter((o): o is THREE.Object3D => !!o);
    stage.ioDoor = initIoDoor(doorMesh, new THREE.Vector3(...(doorSpec.out ?? [1, 0, 0])), doorSpec.maxDegrees ?? 100, occluders, camera, canvas);
  }
  // A case cover that comes off (the PC tower's): click it. The monitor beside it takes clicks in front of it.
  // On the custom PC, taking the cover off opens the components picker and putting it back closes it.
  // The custom PC's case may have its own (pc-build/catalog.json: a different case model); a new PC with no case has none.
  // From here on the pickers act on this PC (pc-build/state.ts).
  if (machine.build) setActivePc(pcKeyFor(machine.id) ?? DRAFT);
  const pcCase = machine.build ? findPart('case', currentBuild().case) : undefined;
  const coverSpec = machine.build ? (pcCase ? pcCase.cover ?? machine.cover : undefined) : machine.cover;
  if (coverSpec) stage.cover = initCaseCover(model, coverSpec, stage.monitor ? [stage.monitor] : [], camera, canvas, () => { probeDirty = true; },
    machine.build ? (open) => { if (open && !pcSetup.isOpen) pcSetup.open(); } : undefined);
  // A custom PC tower: parts swapped by the picker redraw shadows and reflections; its floppy drives' eject buttons
  // eject the disk while the VM runs.
  stage.monitorId = machine.build ? monitorId() : undefined;
  // A new PC (Add Custom PC): its build panel (name, monitor, case, Save). Other machines have neither panel.
  if (machine.build) { if (isDraftActive()) pcSetup.open(); }
  else pcSetup.close();
  const tower = stage.tower = towers.get(model);
  if (tower) {
    tower.onChange(() => { shadowPose = ''; probeDirty = true; });
    // A floppy drive's eject button: out of the running VM, or just out (no power needed); media/scene.ts slides it out.
    stage.floppies = initFloppyDrives(tower, camera, canvas, (d) => mediaSlots.eject(PC_VM_ID, fddSlotId(d)));
    syncSlip(stage);
  }
  // The Apple II's Disk II drives: a click ejects the disk (running or not), the latch lifts for a disk, the lamps light.
  if (machine.id === 'apple-ii' && machine.vm) {
    const vmId = machine.vm.id;
    stage.floppies = initAppleDrives(model, scene, camera, canvas, (d) => mediaSlots.eject(vmId, `fd${d}`), () => !!accessories.hand);
  }
  applyLight(machine);
  // A guided tour (the ENIAC's): the bottom bar's tour button opens it; it opens by itself on arrival (?tour=<stop> picks the stop).
  // The Deskpro 386's drives: a click ejects (the 5.25"'s latch turns up, the 3.5"'s button goes in), the LEDs light.
  if (machine.id === 'compaq-deskpro-386' && machine.vm) {
    const vmId = machine.vm.id;
    stage.floppies = initDeskproDrives(model, scene, camera, canvas, (d) => mediaSlots.eject(vmId, `fd${d}`), () => !!accessories.hand);
  }
  tourButton.hidden = !machine.tour;
  if (machine.tour) {
    stage.tour = createTour({ spec: machine.tour, model, home: stage.home, camera, canvas,
      fly: (view, done) => { if (current === stage) flyTo(view, done); }, busy: () => !!tween || switching || current !== stage,
      onToggle: (open) => tourButton.setAttribute('aria-pressed', String(open)) });
    const stop = query.get('tour') ?? undefined;
    if (stop !== undefined) {   // (only the first time: not kept in the address for the next machine)
      query.delete('tour');
      const url = new URL(location.href);
      url.searchParams.delete('tour');
      history.replaceState(history.state, '', url);
    }
    setTimeout(() => { if (current === stage) stage.tour?.open(stop); });   // once the switch has finished (activate runs at its end)
  }

  const dist = stage.home.position.distanceTo(stage.home.target);
  // A teletype console zooms in much closer, to read the paper.
  controls.minDistance = machine.orbit?.minDistance ?? dist * (machine.teletype ? 0.08 : 0.3);
  // The near plane follows the closest the controls allow, so a small exhibit (a chip) is not clipped close up.
  camera.near = THREE.MathUtils.clamp(controls.minDistance * 0.5, 0.005, 0.05);
  camera.updateProjectionMatrix();
  controls.maxDistance = machine.orbit?.maxDistance ?? dist * 6;   // well back: the table, and a good part of the room
  controls.minPolarAngle = THREE.MathUtils.degToRad(5);
  controls.maxPolarAngle = THREE.MathUtils.degToRad(120);   // can look up from below the desk; the floor stops it (below)
  // Azimuth is left unlimited so the machine can be orbited a full 360°.
  controls.enabled = true;
  controls.update();

  // A machine that is only shown has no power button or VM yet: nothing more to wire up. (The Macintosh
  // 128K's screen, power rocker and CRT are set up in machines.ts, but come alive once its `vm` is linked.)
  const vmDef = machine.vmOptions?.find((v) => v.id === query.get('vm')) ?? machine.vm;
  // Fetch the disk chunks its boot reads (disk/hot.json) while it is only on show, so pressing power starts warm.
  if (vmDef) window.setTimeout(() => { if (current === stage) prefetchVm(vmDef); }, 1000);
  // The custom PC: its floppy and CD-ROM slots from the fitted drives (bound again when a drive model is swapped).
  // (The PS2 is not a wasm VM: its disc tray's slot adapter stands in, src/ps2.ts.)
  const bindMedia = () => mediaScene.bind({ machineId: machine.id, machineName: machine.name, model, drive, vm: () => stage.vm ?? stage.ps2Slot, table: machine.table,
    ...(machine.build && tower ? { slots: towerSlots(currentBuild(), tower), vmDef: buildSlotsDef(currentBuild(), machine.name) }
      : { slots: machine.slots, slideDrive: machine.slideDrive, vmDef: vmDef ?? (machine.ps2 ? PS2_VM_DEF : undefined) }) });
  bindMedia();
  if (machine.build && tower) {
    let drives = [tower.drive(0), tower.drive(1), tower.cdrom()];
    tower.onChange(() => {
      const now = [tower.drive(0), tower.drive(1), tower.cdrom()];
      if (current === stage && now.some((d, i) => d !== drives[i])) { drives = now; bindMedia(); }
    });
  }
  const bodyScreen = screen ?? (machine.physicsScreen ? model.getObjectByName(machine.physicsScreen) as THREE.Mesh | undefined : undefined);
  if (machine.physics && !machine.phone && bodyScreen) {
    stage.body = initDisplayPhysics(model, bodyScreen, camera, canvas, { table: new THREE.Box3().setFromObject(stage.table), room: () => environment?.instance.cameraBounds },
      machine.id === 'iphone-4' ? IPHONE_4_LOOK : machine.id === 'iphone-18-pro' ? IPHONE_18_PRO_LOOK : machine.id === 'iphone-16-pro' ? IPHONE_16_PRO_LOOK : IPAD_LOOK);
    stage.body.setPhysics(phonePhysics);
  }
  if (machine.phone && screen) {
    stage.phone = initPhone(model, screen, camera, canvas, { table: new THREE.Box3().setFromObject(stage.table), room: () => environment?.instance.cameraBounds },
      machine.phone === 'iphone-4' ? IPHONE_4 : IPHONE);
    stage.phone.setPhysics(phonePhysics);
    Object.assign(imac, { machine, rig: undefined, drive, power: undefined, deskMouse: undefined, deskKeyboard: undefined, vm: undefined, capture: undefined, phone: stage.phone });
    return;
  }
  // The GameCube runs Dolphin in an iframe of its own (src/gamecube.ts). Its power button asks for a disc (or uses
  // the configured one); click the TV to play with the keyboard, Esc gives it back. ?gc_<option>=<value> passes
  // any option to the engine.
  if (machine.gamecube && screen) {
    const config = machine.gamecube;
    const gc = stage.gamecube = initGameCube(config, {
      onStatus: (s, detail) => {
        if (s === 'error') { console.error('GameCube:', detail); stage.power?.off(); }
      },
    });
    const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
    stage.gamecubeKeys = captureGameCubeKeys(canvas, gc, (e) => {
      const r = canvas.getBoundingClientRect();
      ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
      ray.setFromCamera(ndc, camera);
      return ray.intersectObject(screen, false).length > 0;
    });
    const power = stage.power = initPower(model, machine.powerParts, camera, canvas, () => {
      armWarmUp();
      // The file picker only opens from the click itself, so it is asked for before anything is awaited.
      const disc = config.disc ? Promise.resolve(undefined) : pickDisc();
      void disc.then((file) => {
        if (!power.on) return;
        if (file === null) { power.off(); return; }
        void gc.start(file);
      });
    }, machine.power, () => gc.stop());
    Object.assign(imac, { machine, rig: undefined, drive, power, deskMouse: undefined, deskKeyboard: undefined, vm: undefined, capture: undefined, gamecube: gc });
    return;
  }
  // The PlayStation 2 runs natively in the desktop app (src/ps2.ts; machine.ps2 is set only there). Its front button
  // switches it on and off; click the TV to play with the keyboard (Esc gives it back), or use any gamepad.
  // Discs from the media library go in its tray (src/ps2.ts ps2SlotVm: the panel's "Insert into…", or by hand: EJECT, the
  // bottom front cap, opens and shuts the tray, slideDrive above), off or on: power on boots the one in the tray; a swap
  // while it runs restarts it. ?ps2_disc=<path under the app's media folder>
  // boots that disc instead.
  if (machine.ps2 && screen) {
    const ps2 = stage.ps2 = initPs2({
      onStatus: (s, detail) => {
        if (s === 'error') {
          console.error('PS2:', detail);
          endCapture();
          stage.power?.off();
          stage.ps2Leds?.set(false);
          // The emulator's own last word ("no PS2 BIOS image found in '...'"), so the user knows what to fix.
          void showBiosNotice('The PlayStation 2 stopped', detail ?? 'The emulator stopped.');
        }
      },
    });
    // The same click-to-capture as the computers (capture.ts: pointer lock, hint, Ctrl+Alt+` releases), made while
    // it runs. The PS2 takes only keys; the mouse is ignored.
    const ps2Vm = {
      get status() { return ps2.status; }, size: { width: 0, height: 0 }, definition: { emulator: 'ps2' },
      key: (down: boolean, code: string) => { ps2.key(down, code); }, mouseMove() {}, mouseButton() {}, diagnostics: () => '',
    } as unknown as Vm;
    const endCapture = () => { stage.capture?.dispose(); stage.capture = undefined; ps2.releaseKeys(); };
    // (The top front cap, RESET, is the power button: machines.ts powerParts, with a hit box over it: hitBoxes above.)
    stage.ps2Slot = ps2SlotVm(ps2, mediaSlots.bootMedia);
    // The front LEDs (ps2-leds.ts): RESET's green and EJECT's blue light while on; both dark while off.
    const leds = stage.ps2Leds = initPs2Leds(model);
    const power = stage.power = initPower(model, machine.powerParts, camera, canvas, () => {
      armWarmUp();
      leds?.set(true);
      stage.ps2Slot?.powerOn(new URLSearchParams(location.search).get('ps2_disc'));
      stage.capture = initCapture(canvas, camera, screen, ps2Vm);
      imac.capture = stage.capture;
    }, machine.power, () => { endCapture(); ps2.stop(); leds?.set(false); });
    Object.assign(imac, { machine, rig: undefined, drive, power, deskMouse: undefined, deskKeyboard: undefined, vm: undefined, capture: undefined, ps2, ps2Slot: stage.ps2Slot, ps2Leds: leds });
    return;
  }
  // A machine with a Teletype Model 33 for its console (the Intellec 8): no screen; it prints on the 33's paper
  // (src/teletype.ts). Switching it on, or clicking the 33, gives it the keyboard; Esc takes it back.
  // The PDP-7 the same way, with Unix v0 in a worker; it stands on the floor, the 33 on its operator table, and the
  // console POWER toggle (PDP7_Sw_POWER) switches it on.
  if (machine.teletype && stage.monitor) {
    const pdp7 = machine.teletype === 'pdp7-unix';
    const keys = captureTeletypeKeys(() => stage.teletype);
    const tty = initTeletype(stage.monitor, {
      camera, canvas, renderer, controls,
      send: (code) => intellec.key(code),
      onPrinted: () => intellec.printed(),
      occluders: () => [model],
      ground: [machine.floor ? model : stage.table],
      onBodyClick: () => keys.take(),
      ...(pdp7 ? { localCopy: PDP7_LOCAL_COPY, backspace: '#' as const } : {}),
    });
    const intellec: Intellec8 | Pdp7 = pdp7 ? initPdp7((c) => tty.print(c), model) : initIntellec8(tty, model);
    const start = () => {
      keys.take();
      void intellec.start().catch((e) => { console.error(`${machine.name}:`, e); power.off(); });
    };
    const power = stage.power = initPower(model, machine.powerParts, camera, canvas, start, machine.power, () => intellec.stop());
    // The hover button over the 33: fly to the keyboard and paper and give it the PC keyboard (no mouse capture).
    const hover = initTtyHover(camera, canvas, 'Type here', () => {
      keys.take();
      const v = tty.typeView();
      flyTo({ position: v.position, target: v.target });
    });
    stage.ttyHover = hover;
    Object.assign(stage, { teletype: tty, intellec, ttyKeys: keys });
    Object.assign(imac, { machine, rig: undefined, drive, power, deskMouse: undefined, deskKeyboard: undefined, vm: undefined, capture: undefined, teletype: tty, intellec });
    return;
  }
  // The iPod (1st generation): a working menu on its LCD, click wheel, buttons and hold switch (src/ipod.ts).
  // It has no VM, so it is wired before the display-only return below.
  if (machine.id === 'apple-ipod-1g') {
    stage.ipod = initIpod(model, camera, canvas, { wake });
    Object.assign(imac, { machine, rig: undefined, drive, power: undefined, deskMouse: undefined, deskKeyboard: undefined, vm: undefined, capture: undefined });
    return;
  }
  // A native-only machine on the website (the PS2, the iPhone 4; src/platform.ts): its power button only says the
  // desktop app runs it. (The custom PC keeps its own wiring below, with the same refusing button.)
  if (!runsHere(machine) && !machine.build && machine.powerParts.length) {
    const power = stage.power = initPower(model, machine.powerParts, camera, canvas, () => {}, nativeOnlyPower(machine));
    Object.assign(imac, { machine, rig: undefined, drive, power, deskMouse: undefined, deskKeyboard: undefined, vm: undefined, capture: undefined });
    return;
  }
  // (A new custom PC with a monitor but no case yet has no power button either.)
  if ((!vmDef && !machine.build) || !screen || (machine.build && !stage.tower)) {
    Object.assign(imac, { machine, rig: undefined, drive, power: undefined, deskMouse: undefined, deskKeyboard: undefined, vm: undefined, capture: undefined });
    return;
  }

  // The PlayStation's LED (dark until it is switched on) and reset button (resets it while it runs); the Dreamcast's
  // LED (its model has no reset button); the Apple II's monitor LED and keyboard POWER lamp; the BBC Micro's CAPS LOCK LED;
  // the SGI Indigo2's case and monitor power LEDs (its 'reset' node is not 'Reset Button', so it stays unwired: IRIS's reset fails in wasm);
  // the NES's red power LED and its reset button (resets the console).
  const panel = stage.panel = machine.id === 'playstation' || machine.id === 'dreamcast' || machine.id === 'apple-ii' || machine.id === 'bbc-micro-model-b' || machine.id === 'sgi-indigo2' || machine.id === 'nintendo-nes' ? initPlaystationPanel(model, camera, canvas, () => {
    const vm = stage.vm;
    if (vm && vm.status !== 'stopped' && vm.status !== 'error') vm.reset();
  }) : null;

  // The Mac stays off until its power button is pressed. The emulator runs on this page (src/vm/).
  // The PlayStation boots the Sony BIOS the user dropped in earlier, if one is kept; otherwise it asks which BIOS to
  // boot, the built-in OpenBIOS or a Sony BIOS dropped in now (bios-picker.ts). Backing out of the question leaves it
  // off. The menu's "PlayStation BIOS…" changes the default.
  const onPower = () => {
    if (machine.id === 'sony-psp') { powerPsp(); return; }
    // The custom PC: the VM is generated from the build (src/pc-build/vm.ts), with the kept floppy images.
    if (machine.build) {
      // A new PC is switched on only once saved: its disk and BIOS settings are kept under the saved PC's id.
      if (isDraftActive()) {
        setTimeout(() => power.off());
        pcSetup.open({ hint: 'Save this PC first, then switch it on. (Its hard disk and BIOS settings are kept with the saved PC.)' });
        return;
      }
      void makeBuildVm(currentBuild()).then((custom) => { if (power.on) boot(undefined, undefined, [], undefined, custom); },
        (e) => { console.error('Custom PC:', e); power.off(); });
      return;
    }
    if (machine.id !== 'playstation') { boot(); return; }
    // A kept Sony BIOS (or OpenBIOS picked from the menu) boots without asking; otherwise ask.
    void defaultBios().then((d) => d ?? chooseBios()).then((bios) => {
      if (!power.on) return;               // switched off again meanwhile
      if (!bios) { power.off(); return; }
      if (bios.kind === 'openbios') { boot(); return; }
      boot({ 'bios.bin': bios.data }, (text) => {
        // The emulator says which BIOS it booted; a file it does not recognise falls back to OpenBIOS.
        if (!text.startsWith('BIOS in use: OpenBIOS')) return;
        void forgetKeptBios();   // so the next power on asks again
        void showBiosNotice('BIOS not recognised', `${bios.name} is not a PlayStation BIOS SwanStation knows, so the console is running OpenBIOS instead. Next time, try another dump of your console's BIOS.`);
      });
    });
  };
  // The PSP starts the XMB from the firmware NAND kept in this browser, or the cube demo, or asks (psp-picker.ts).
  // For the XMB the emulator gets the kept NAND as files under nand/ (or installs a dropped updater into it first),
  // and passes back what it writes there (the installed firmware, then flash1's settings) to keep.
  const powerPsp = () => {
    void defaultPsp().then((d) => d ?? choosePsp()).then((c) => {
      if (!power.on) return;
      if (!c) { power.off(); return; }
      if (c.kind === 'cube') { boot(); return; }
      const keep = c.kind === 'xmb' || c.keep;
      const onFiles = keep ? (files: { path: string; data: ArrayBuffer }[]) => {
        void storeNandFiles(files).then((ok) => { if (!ok) console.warn('PSP: the NAND could not be kept in this browser'); });
      } : undefined;
      if (c.kind === 'xmb') boot(c.files, undefined, ['--xmb', '--nand=/nand'], onFiles);
      else boot({ 'firmware.pbp': c.data }, undefined, ['--xmb', '--nand=/nand', '--install-firmware=/firmware.pbp'], onFiles);
    });
  };
  const boot = (extraFiles?: Record<string, ArrayBuffer>, onNote?: (text: string) => void, args: string[] = [],
    onFiles?: (files: { path: string; data: ArrayBuffer }[]) => void, custom?: BuildVm) => {
    armWarmUp();             // the tube warms up once the first picture is drawn
    drive?.setOpen(false);   // the drive starts with its tray in
    panel?.setLed(true);
    if (machine.build) { markApplied(true); setTimeout(() => pcSetup.refresh()); }
    stage.buildVm = custom;
    const def = custom?.def ?? vmDef!;
    const vm = stage.vm = startVm(def, {
      extraFiles: custom ? { ...custom.extraFiles, ...extraFiles } : extraFiles,
      // The custom tower's drive LEDs, and the Apple II's IN USE lamps, follow the motors. (Their floppies are library media: media/slots.ts.)
      onFloppy: custom || machine.id === 'apple-ii' || machine.id === 'compaq-deskpro-386' ? (d, st) => stage.floppies?.setLed(d, st.motor) : undefined,
      onNote,
      // ?vm_args=... appends emulator arguments (space separated); ?vm_debug_audio logs the sound buffer level.
      extraArgs: [...args, ...(query.get('vm_args')?.split(' ').filter(Boolean) ?? [])],
      onFiles,
      debugAudio: query.has('vm_debug_audio'),
      // Disk changes are saved in the browser; ?vm_no_save keeps them in memory (lost on reload).
      saveDisks: !query.has('vm_no_save'),
      onDiskStatus: (d) => { if (!d.saving) console.warn(`${def.name}: disk changes not saved (${d.note})`); },
      onError: (message) => console.error('VM error:', message),
      onCdromTray: (open) => drive?.setOpen(open),
      // Shut down from the Mac: back to off, ready for the power button again.
      onExit: () => {
        capture.dispose();
        stage.vm = stage.capture = undefined;
        powerOffScreen();
        panel?.setLed(false);
        for (const d of [0, 1]) stage.floppies?.setLed(d, false);   // (the motors stop with it)
        if (machine.build) { markApplied(false); stage.buildVm = undefined; pcSetup.refresh(); }
        power.off();
      },
    });
    // Click the screen to send mouse and keyboard to the VM; Esc releases them.
    // While captured, the desk mouse follows the hand: guest pixels back to metres on the table
    // (screen right = +x, screen down = towards the front of the table, +z).
    const capture = stage.capture = initCapture(canvas, camera, screen, vm,
      (dx, dy) => stage.deskMouse?.nudge(dx / MOUSE_PX_PER_M, dy / MOUSE_PX_PER_M),
      // ...and typing moves the desk keyboard's keys.
      (down, code) => stage.deskKeyboard?.show(code, down),
      // ...and clicking moves the desk mouse's button, when it has one of its own.
      (down, button) => { const i = stage.modelMouse?.buttons.findIndex((b) => b.button === button) ?? -1; if (i >= 0) stage.deskMouse?.hold(i, down); });
    Object.assign(imac, { vm, capture });
  };
  const power = stage.power = initPower(model, machine.powerParts, camera, canvas, onPower, runsHere(machine) ? machine.power : nativeOnlyPower(machine), () => {
    // The switch was flicked down while running: pull the plug. No shutdown, the machine just stops.
    stage.capture?.dispose();
    stage.vm?.stop();
    stage.vm = stage.capture = undefined;
    Object.assign(imac, { vm: undefined, capture: undefined });
    powerOffScreen();
    panel?.setLed(false);
    for (const d of [0, 1]) stage.floppies?.setLed(d, false);   // (the motors stop with it)
    if (machine.build) { markApplied(false); stage.buildVm = undefined; pcSetup.refresh(); }
  });
  // The mouse on the desk can be dragged about. After the rig and power button, whose pointer
  // handlers set the cursor first.
  const spec = machine.peripherals, kit = stage.peripherals;
  const own = stage.modelMouse;   // a mouse that is part of the machine's model
  const deskMouse = own ? own.mouse : spec?.mouse ? kit?.getObjectByName(spec.mouse) : undefined;
  if ((kit || own) && deskMouse) {
    const blockers = own ? own.blockers : (spec?.blockers ?? []).map((n) => kit!.getObjectByName(n)).filter((o): o is THREE.Object3D => !!o).concat(stage.speakers, stage.puck ?? []);
    // Dragging it moves the Mac's pointer, while the Mac is running and not captured (when it is
    // captured the hand moves the pointer, and the desk mouse follows; see initCapture above).
    let fracX = 0, fracY = 0;
    stage.deskMouse = initDeskMouse(deskMouse, stage.table, blockers, model, camera, canvas, {
      onDrop: () => { probeDirty = true; fracX = fracY = 0; },
      // Clicking it clicks the Mac's mouse button (likewise only while running and not captured); a mouse
      // with buttons of its own (the Archimedes') clicks the one under the pointer.
      onClick: (i) => {
        if (i < 0 && own?.buttons.length) return;   // a mouse with buttons of its own clicks only on them
        const vm = stage.vm;
        if (!vm || vm.status !== 'running' || stage.capture?.active) return;
        const button = own?.buttons[i]?.button ?? 0;
        vm.mouseButton(true, button);
        setTimeout(() => vm.mouseButton(false, button), 60);
      },
      buttons: own?.buttons.map((b) => b.part),
      inertShell: !!own?.buttons.length,
      tether: stage.mouseCable?.tether,
      baseParts: own?.body,
      onMove: (dx, dz) => {
        const vm = stage.vm;
        if (!vm || vm.status !== 'running' || stage.capture?.active) return;
        fracX += dx * MOUSE_PX_PER_M; fracY += dz * MOUSE_PX_PER_M;
        const px = Math.trunc(fracX), py = Math.trunc(fracY);
        if (px || py) { fracX -= px; fracY -= py; vm.mouseMove(px, py); }
      },
    });
  }
  // Its keys can be clicked: they type on the Mac (while it is running and not captured).
  const ownKeyboard = stage.modelKeyboard;   // a keyboard that is part of the machine's model
  const keyboard = ownKeyboard ? ownKeyboard.keyboard : spec?.keyboard ? kit?.getObjectByName(spec.keyboard) : undefined;
  if ((kit || ownKeyboard) && keyboard) {
    // What can hide its keys: the machine (just its own parts, when the keyboard is in the same model) and the mouse.
    stage.deskKeyboard = initDeskKeyboard(keyboard, [...(ownKeyboard ? ownKeyboard.body : [model]), ...(deskMouse ? [deskMouse] : [])], camera, canvas, (down, code) => {
      const vm = stage.vm;
      if (!vm || vm.status !== 'running') return;
      // The Apple II's RESET key (APPLE_II_KEY_NAMES: Pause) is the reset button, not a key the guest reads.
      if (code === 'Pause' && machine.modelKeyboard?.keys === APPLE_II_KEY_NAMES) { if (down) vm.reset(); return; }
      // The eject key works the DVD drive even while the screen has the keyboard.
      if (code === 'Eject' || !stage.capture?.active) vm.key(down, code);
    }, machine.modelKeyboard?.keys);
  }
  Object.assign(imac, { machine, rig: stage.rig, drive, power, deskMouse: stage.deskMouse, deskKeyboard: stage.deskKeyboard, vm: undefined, capture: undefined });
  if (freeLookWanted) enterFreeLook();   // free look is a standing choice: back on for the new machine
}

/**
 * The PC keyboard typing on a teletype: taken (on power on, or a click on the 33), every key the 33 has goes to it,
 * in the capture phase so nothing else on the page sees it; Esc gives the keyboard back.
 */
function captureTeletypeKeys(tty: () => Teletype | undefined) {
  let active = false;
  const onKey = (e: KeyboardEvent) => {
    if (!active) return;
    if (e.target instanceof HTMLElement && e.target.closest('input, textarea, select, [contenteditable]')) return;
    if (e.key === 'Escape') { active = false; e.preventDefault(); e.stopImmediatePropagation(); return; }
    if (tty()?.handleKey(e)) { e.preventDefault(); e.stopImmediatePropagation(); }
  };
  window.addEventListener('keydown', onKey, { capture: true });
  return {
    get active() { return active; },
    take() { active = true; },
    dispose() { active = false; window.removeEventListener('keydown', onKey, { capture: true }); },
  };
}

/** Turn the machine off and stop listening to it. It stays in the scene. */
function deactivate(stage: Stage) {
  mediaScene.unbind();
  accessories.unbind();   // accessories go with the machine (the next one arrives on the same table)
  stage.capture?.dispose();
  stage.vm?.stop();
  stage.phone?.dispose();
  stage.phone = undefined;
  stage.body?.dispose();
  stage.body = undefined;
  stage.gamecubeKeys?.dispose();
  stage.gamecube?.stop();
  stage.gamecube = stage.gamecubeKeys = undefined;
  stage.ps2?.stop();
  stage.ps2Slot?.dispose();
  stage.ps2Leds?.dispose();
  stage.ps2 = stage.ps2Slot = stage.ps2Leds = undefined;
  stage.intellec?.stop();
  stage.ttyKeys?.dispose();
  stage.teletype?.dispose();
  stage.ttyHover?.dispose();
  stage.intellec = stage.ttyKeys = stage.teletype = stage.ttyHover = undefined;
  stage.power?.dispose();
  stage.tvPower?.dispose();
  stage.tvPower = undefined;
  stage.tvLight?.dispose();
  stage.tvLight = undefined;
  stage.rig?.dispose();
  stage.deskMouse?.dispose();
  stage.deskKeyboard?.releaseAll();
  stage.deskKeyboard?.dispose();
  stage.drive?.dispose();
  stage.ioDoor?.dispose();
  stage.cover?.dispose();
  if (stage.machine.build && !remounting) pcSetup.close();
  stage.floppies?.dispose();
  stage.floppies = undefined;
  stage.panel?.dispose();
  stage.ipod?.dispose();
  stage.ipod = undefined;
  stage.tour?.dispose();
  stage.tour = undefined;
  tourButton.hidden = true;
  closeExhibitCard();
  clearScreen();
  stage.drive = stage.panel = stage.ioDoor = stage.cover = undefined;
  stage.capture = stage.vm = stage.power = stage.rig = stage.deskMouse = stage.deskKeyboard = undefined;
}

function disposeModel(model: THREE.Object3D) {
  scene.remove(model);
  model.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    m.geometry.dispose();
    for (const mat of ([] as THREE.Material[]).concat(m.material)) {
      for (const v of Object.values(mat)) if (v instanceof THREE.Texture && !sharedTextures.has(v)) v.dispose();
      mat.dispose();
    }
  });
}

function resetView() {
  if (!current || tween) return;
  // Drop any orbit/pan momentum first (an undamped update uses it up), so the view stays put.
  controls.enableDamping = false;
  controls.update();
  controls.enableDamping = true;
  restoreFreeLook();   // back to the home view in orbit; free look re-enters on the next frame
  camera.position.copy(current.home.position);
  controls.target.copy(current.home.target);
  controls.update();
  current.body?.resetPose();
  current.phone?.resetPose();   // the iPhone goes back where it started
}

// ---- Switching: the desk stays put; the old machine slides out and the new one slides in -------

const FLY_MS = 1100;
let tween: ((now: number) => boolean) | null = null;   // returns false when finished
let switching = false;
let wanted: Machine | null = null;                       // a switch asked for while one was under way

const ease = (t: number) => t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;
const easeIn = (t: number) => t * t * t;
const easeOut = (t: number) => 1 - (1 - t) ** 3;

/** Everything of a stage that stands on the table (the table itself stays where it is). */
function stageParts(stage: Stage): THREE.Object3D[] {
  return [stage.model, ...(stage.peripherals ? [stage.peripherals] : []), ...(stage.monitor ? [stage.monitor] : []), ...stage.speakers, ...(stage.puck ? [stage.puck] : []),
    ...(stage.powerCord ? [stage.powerCord] : [])];
}

/** Move a stage's machine, peripherals, speakers and cables by `delta` (world). */
function moveStage(stage: Stage, delta: THREE.Vector3) {
  for (const o of stageParts(stage)) { o.position.add(delta); o.updateMatrixWorld(true); }
  const back = delta.clone().negate();   // Cable.shift moves by -offset
  for (const c of stage.cables) c.shift(back);
}

/** Upload a stage's textures and compile its shaders now, so nothing stalls when it first shows. */
async function warmUp(stage: Stage) {
  for (const o of stageParts(stage)) {
    o.traverse((n) => {
      const m = n as THREE.Mesh;
      if (!m.isMesh) return;
      for (const mat of ([] as THREE.Material[]).concat(m.material)) {
        for (const v of Object.values(mat)) if (v instanceof THREE.Texture) renderer.initTexture(v);
      }
    });
  }
  try { await renderer.compileAsync(scene, camera); } catch { renderer.compile(scene, camera); }
}

async function switchTo(machine: Machine, opts: { history?: 'push' | 'none' } = {}) {
  if (!current || machine === current.machine) return;
  // A machine blocked on the website (the custom PC) is never loaded: say it is native only and stay put.
  if (!loadsHere(machine)) { void showNativeOnly(machine); return; }
  if (switching) { wanted = machine; return; }
  const old = current;
  if (old.vm && old.vm.status !== 'stopped') {
    const ok = await switcher.confirm(`Switching turns off the ${old.machine.name}. Anything unsaved on it will be lost.`, `Turn Off & Switch`);
    if (!ok || current !== old) return;
  }
  switching = true;
  closeExhibitCard();   // the card closes; the switch moves the camera itself
  old.tour?.close();   // so does the tour
  const dir = Math.sign(MACHINES.indexOf(machine) - MACHINES.indexOf(old.machine)) || 1;
  switcher.setCurrent(machine, dir);
  if (opts.history !== 'none') {
    const url = new URL(location.href);
    url.searchParams.set('machine', machine.id);
    history.pushState({ machine: machine.id }, '', url);
  }

  // 1. Download the next machine completely, build it off to the side and warm up the GPU, all
  //    while the old one keeps running, so the slide itself has no work left to do.
  // Centre the camera on the old machine first, so nothing is seen sliding from the side. Controls
  // stay locked from here until the new machine is active.
  controls.enabled = false;
  if (camera.position.distanceTo(old.home.position) > 1e-3 || controls.target.distanceTo(old.home.target) > 1e-3) {
    await new Promise<void>((r) => flyTo(old.home, r));
    controls.enabled = false;   // flyTo re-enables controls when it lands
  }
  switcher.setProgress(0);
  let next: Stage;
  const right = new THREE.Vector3(1, 0, 0);   // fixed world axis: machines always leave and arrive the same way, whatever the camera angle
  let slide = 0;
  try {
    const model = await loadModel(machine, (p) => switcher.setProgress(p * 0.8));
    next = mount(machine, model, old.table, new THREE.Vector3());
    // How far to go to be out of view: the visible half-width plus the machine, with plenty to spare.
    const hFov = 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * camera.aspect);
    const halfView = Math.tan(hFov / 2) * camera.position.distanceTo(controls.target);
    slide = Math.max(3, 2.5 * (halfView + Math.max(old.radius, next.radius)));   // well clear of the frame, even orbited or wide
    moveStage(next, right.clone().multiplyScalar(-slide));   // waits off-screen
    switcher.setProgress(0.9);
    await warmUp(next);
  } catch (e) {
    console.error(`Could not load ${machine.model}:`, e);
    switcher.setProgress(null);
    switcher.setCurrent(old.machine, -dir);
    controls.enabled = true;
    switching = false;
    return;
  }
  switcher.setProgress(1);

  // 2. Slide: the old one leaves one way, the new one arrives from the other, the desk stays.
  //    Unless one of them stands on the floor (the PDP-7): then the table leaves with the old machine, or comes in
  //    with the new one.
  const table = old.table;
  const tableGoes = !old.machine.floor && !!machine.floor;
  const tableComes = !!old.machine.floor && !machine.floor;
  if (tableComes) { table.position.set(-slide, 0, 0); table.visible = true; }
  restoreFreeLook();
  deactivate(old);
  controls.enabled = false;
  const inVec = right.clone().multiplyScalar(-slide);       // where the new one waits (left)
  const outVec = inVec.clone().negate();                      // where the old one goes
  let oldAt = 0, newAt = 1;                                   // fraction of the way along each path
  // Parts fully outside the view are hidden each frame, so the GPU never draws two machines at once
  // unless both are really on screen.
  const frustum = new THREE.Frustum(), pv = new THREE.Matrix4(), sph = new THREE.Sphere();
  const bounds = (stage: Stage) => stageParts(stage).map((obj) => ({ obj, sphere: new THREE.Box3().setFromObject(obj).getBoundingSphere(new THREE.Sphere()) }));
  const oldB = bounds(old), newB = bounds(next);
  const cull = (list: { obj: THREE.Object3D; sphere: THREE.Sphere }[], shift: THREE.Vector3) => {
    for (const b of list) { sph.copy(b.sphere); sph.center.add(shift); b.obj.visible = frustum.intersectsSphere(sph); }
  };
  // The camera only moves if the new machine's home view differs from where it is now.
  const t0 = controls.target.clone(), t1 = next.home.target.clone();
  const s0 = new THREE.Spherical().setFromVector3(camera.position.clone().sub(t0));
  const s1 = new THREE.Spherical().setFromVector3(next.home.position.clone().sub(t1));
  s0.theta += Math.round((s1.theta - s0.theta) / (2 * Math.PI)) * 2 * Math.PI;   // shortest way round
  const s = new THREE.Spherical();
  const start = performance.now();
  const duration = matchMedia('(prefers-reduced-motion: reduce)').matches ? 1 : FLY_MS;
  await new Promise<void>((done) => {
    tween = (now) => {
      const u = Math.min(1, (now - start) / duration);
      // Old: first 55%, accelerating away. New: from 35%, easing into place.
      const o = easeIn(THREE.MathUtils.clamp(u / 0.55, 0, 1));
      const n = 1 - easeOut(THREE.MathUtils.clamp((u - 0.35) / 0.65, 0, 1));
      moveStage(old, outVec.clone().multiplyScalar(o - oldAt));
      moveStage(next, inVec.clone().multiplyScalar(n - newAt));
      if (tableGoes) table.position.set(slide * o, 0, 0);
      if (tableComes) table.position.set(-slide * n, 0, 0);
      oldAt = o; newAt = n;
      const k = ease(u);
      camera.updateMatrixWorld();
      frustum.setFromProjectionMatrix(pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
      cull(oldB, outVec.clone().multiplyScalar(o));
      cull(newB, inVec.clone().multiplyScalar(n - 1));
      controls.target.lerpVectors(t0, t1, k);
      s.set(THREE.MathUtils.lerp(s0.radius, s1.radius, k), THREE.MathUtils.lerp(s0.phi, s1.phi, k), THREE.MathUtils.lerp(s0.theta, s1.theta, k));
      camera.position.setFromSpherical(s).add(controls.target);
      camera.lookAt(controls.target);
      if (u < 1) return true;
      done();
      return false;
    };
  });
  tween = null;
  moveStage(next, inVec.clone().multiplyScalar(-newAt));   // exactly home (n is 0 by now)
  if (tableGoes || tableComes) table.position.set(0, 0, 0);
  if (tableGoes) table.visible = false;
  for (const b of newB) b.obj.visible = true;

  // Arrived: drop the old machine; the table stays. Let a frame render first so the hand-over has no spike.
  await new Promise<void>((r) => requestAnimationFrame(() => r()));
  old.probe?.dispose();
  disposeModel(old.model);
  if (old.peripherals) disposeModel(old.peripherals);
  if (old.monitor) disposeModel(old.monitor);
  if (old.powerCord) disposeModel(old.powerCord);
  for (const o of [...old.speakers, ...(old.puck ? [old.puck] : [])]) scene.remove(o);   // share the template's geometry
  for (const c of old.cables) c.dispose();
  current = next;
  activate(next);
  switcher.setProgress(null);
  switching = false;

  if (wanted && wanted !== machine) { const w = wanted; wanted = null; void switchTo(w); }
  wanted = null;
}

// ---- Exhibits: the info card ----------------------------------------------------------------------

let flyId = 0;   // a newer fly (or a machine switch) makes an older one's `done` stale

/** Ease the camera to `to` (or jump, with reduced motion), then run `done`. Uses the same tween as the machine switch. */
function flyTo(to: View, done?: () => void) {
  const id = ++flyId;
  // Drop any orbit momentum first (as resetView does), so it does not carry on afterwards.
  controls.enableDamping = false; controls.update(); controls.enableDamping = true;
  restoreFreeLook();
  const t0 = controls.target.clone(), t1 = to.target.clone();
  const s0 = new THREE.Spherical().setFromVector3(camera.position.clone().sub(t0));
  const s1 = new THREE.Spherical().setFromVector3(to.position.clone().sub(t1));
  s0.theta += Math.round((s1.theta - s0.theta) / (2 * Math.PI)) * 2 * Math.PI;   // shortest way round
  const s = new THREE.Spherical();
  const start = performance.now();
  const duration = matchMedia('(prefers-reduced-motion: reduce)').matches ? 1 : FLY_MS * 0.8;
  controls.enabled = false;
  tween = (now) => {
    const k = ease(Math.min(1, (now - start) / duration));
    controls.target.lerpVectors(t0, t1, k);
    s.set(THREE.MathUtils.lerp(s0.radius, s1.radius, k), THREE.MathUtils.lerp(s0.phi, s1.phi, k), THREE.MathUtils.lerp(s0.theta, s1.theta, k));
    camera.position.setFromSpherical(s).add(controls.target);
    camera.lookAt(controls.target);
    if (k < 1) return true;
    tween = null;
    controls.enabled = true;
    controls.update();
    if (id === flyId) done?.();
    if (freeLookWanted && id === flyId) enterFreeLook();
    return false;
  };
}

/** Open the current machine's exhibit card (the info button, or I). */
function openExhibit() {
  // ("Add Custom PC" has no saved exhibit, but the card still tells about custom PCs.)
  const stage = current, exhibit = stage && (exhibitFor(stage.machine) ?? EXHIBITS[stage.machine.id]);
  if (!stage || !exhibit || switching || tween || isExhibitCardOpen()) return;
  openExhibitCard(stage.machine, exhibit);
}

// While the exhibit card is open, a click (a press and release without dragging, so orbiting is untouched) on the scene closes it.
{
  const CLICK_MAX_MOVE = 5;   // px, as power.ts
  let down: { x: number; y: number } | null = null;
  canvas.addEventListener('pointerdown', (e) => { if (e.button === 0) down = { x: e.clientX, y: e.clientY }; });
  window.addEventListener('pointerup', (e) => {
    const d = down; down = null;
    if (!d || Math.hypot(e.clientX - d.x, e.clientY - d.y) > CLICK_MAX_MOVE) return;
    if (isExhibitCardOpen() && e.target === canvas) closeExhibitCard();
  });
  window.addEventListener('pointercancel', () => { down = null; });
}

const initial = machineFromUrl();
const switcher = initSwitcher(MACHINES, initial, (m) => void switchTo(m), () => void goHome(), [
  { label: (m) => m.id === ADD_PC_ID ? 'Name, monitor & case…' : 'Monitor & case…', enabled: (m) => !!m.build, onClick: () => pcSetup.open() },
  // The parts are inside: take the cover off, which opens the components picker (or just reopen it if it is off).
  { label: () => 'Components…', enabled: (m) => !!m.build, onClick: () => openComponents() },
  { label: () => 'Rename…', enabled: isSavedPcMachine, onClick: () => pcSetup.open({ focusName: true }) },
  { label: () => 'Delete PC', enabled: isSavedPcMachine, onClick: () => void deleteCurrentPc() },
]);
// The exhibit card's button, right of the machine button: "About this machine" (also the I key). Always there; every machine has an exhibit.
const infoButton = document.createElement('button');
infoButton.type = 'button';
infoButton.className = 'ms-btn';
infoButton.title = 'About this machine';
infoButton.setAttribute('aria-label', 'About this machine');
infoButton.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5.2M12 7.9h.01"/></svg>';
infoButton.addEventListener('click', () => { if (isExhibitCardOpen()) closeExhibitCard(); else openExhibit(); });
switcher.addButton(infoButton);
// The guided tour's button (machine.tour), beside the machine button: opens the tour, or closes it if open.
const tourButton = createTourButton(() => {
  const t = current?.tour;
  if (!t || switching) return;
  if (t.isOpen) t.close(); else t.open();
});
switcher.addButton(tourButton);
// A saved PC renamed or changed (its spec line), added or deleted: the machine list follows.
onPcsChanged(() => {
  syncPcMachines();
  switcher.refresh();
});

/** The modem slip beside a custom PC's tower (pc-build/modem-slip.ts): there with a modem card. */
function syncSlip(stage: Stage) {
  if (!stage.machine.build || !stage.tower) return;
  syncModemSlip(stage.model, currentBuild(), renderer.capabilities.getMaxAnisotropy());
  shadowPose = ''; probeDirty = true;
}

/** Take the custom PC's cover off (which opens the components picker), or reopen the picker if it is off. */
function openComponents() {
  if (current?.cover?.open) pcSetup.open();
  else if (current?.cover) current.cover.setOpen(true);
  else pcSetup.open({ hint: 'Choose a case first: the parts go inside it.' });
}

/** Save the new PC (the draft on the table) to the list and carry on with it as that saved PC. */
async function saveCurrentDraft() {
  const stage = current;
  if (!stage || stage.machine.id !== ADD_PC_ID || switching || remounting) return;
  const pc = saveDraft();
  if (!pc) return;
  syncPcMachines();
  const m = MACHINES.find((x) => x.id === machineIdFor(pc.id));
  if (!m) return;
  pcSetup.close();
  // The stage on the table becomes the saved PC's: same models, rebuilt in place.
  stage.machine = m;
  switcher.setCurrent(m, 1);
  switcher.refresh();
  const url = new URL(location.href);
  url.searchParams.set('machine', m.id);
  history.replaceState({ machine: m.id }, '', url);
  imac.machine = m;
  await remountCurrent();
}

/** Delete the saved PC on the table, after asking: its entry, and its hard disk and NVRAM in the browser. */
async function deleteCurrentPc() {
  const stage = current;
  if (!stage || !isSavedPcMachine(stage.machine)) return;
  const id = pcKeyFor(stage.machine.id)!, pc = findPc(id);
  if (!pc) return;
  const running = vmOn();
  const ok = await switcher.confirm(`Delete "${pc.name}"? Its parts, saved hard disk and BIOS settings are erased. This can't be undone.`, running ? 'Turn Off & Delete' : 'Delete PC');
  if (!ok || current !== stage) return;
  if (stage.vm && stage.vm.status !== 'stopped') {
    stage.capture?.dispose();
    stage.vm.stop();
    stage.vm = stage.capture = undefined;
    clearScreen();
    markApplied(false);
    stage.power?.off();
  }
  pcSetup.close();
  await switchTo(addPcMachine());
  deletePc(id);
  await deleteNativeDisks(id).catch((e) => console.error('Could not erase the PC\'s disk file:', e));
  // The stopped worker's file locks can take a moment to go away.
  for (let attempt = 0; ; attempt++) {
    try { await eraseSavedByKeyPrefix(id); break; } catch (e) {
      if (attempt >= 25) { console.error('Could not erase the PC\'s saved disk:', e); break; }
      await new Promise((r) => setTimeout(r, 200));
    }
  }
}

// ---- The custom PC (src/pc-build/): the parts picker, and the tower re-assembled as parts change ----------------
const vmOn = () => !!current?.vm && current.vm.status !== 'stopped' && current.vm.status !== 'error';
/** The one custom-PC build form (name, monitor, case, parts), shown on the first visit and from the menu (pc-build/setup.ts). */
const pcSetup = initPcSetup({
  onSave: () => void saveCurrentDraft(),
  vmRunning: vmOn,
  // Off, then on again with the new parts (the power button's own handlers do the work).
  restart: () => {
    const stage = current, p = stage?.power;
    if (!stage || !p || !stage.machine.build) return;
    stage.capture?.dispose();
    stage.vm?.stop();
    stage.vm = stage.capture = undefined;
    Object.assign(imac, { vm: undefined, capture: undefined });
    clearScreen();
    markApplied(false);
    p.off();
    setTimeout(() => { if (current === stage) p.press(); }, 400);
  },
});

// While a custom-PC panel is open, the picture moves into the part of the canvas it leaves free and shrinks to
// fit there, so the open case is not under the panel. Only the projection changes (camera.setViewOffset and
// zoom), so the camera, the orbit controls and the cover's turn are left alone. Eased in and out.
let panelShift = 0;
let panelCover: { side: 'right' | 'bottom'; px: number } | null = null;
function updatePanelView(dt: number) {
  const el = pcSetup.isOpen ? document.querySelector<HTMLElement>('.pcb[data-show]') : null;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (el && w && h) {
    const c = canvas.getBoundingClientRect(), r = el.getBoundingClientRect();
    // A side panel (wide screens) or a bottom sheet (narrow ones, pc-build/picker.ts's media query).
    panelCover = r.width < c.width * 0.8
      ? { side: 'right', px: Math.max(0, c.right - r.left + 8) }
      : { side: 'bottom', px: Math.max(0, c.bottom - r.top) };
  }
  const want = el ? 1 : 0;
  if (panelShift === want && !el) return;
  const step = matchMedia('(prefers-reduced-motion: reduce)').matches ? 1 : dt / 0.45;
  panelShift = want > panelShift ? Math.min(want, panelShift + step) : Math.max(want, panelShift - step);
  if (!panelShift || !panelCover || !w || !h) {
    if (camera.view?.enabled || camera.zoom !== 1) { camera.clearViewOffset(); camera.zoom = 1; camera.updateProjectionMatrix(); }
    return;
  }
  const k = ease(panelShift);
  const full = panelCover.side === 'right' ? w : h;
  const free = THREE.MathUtils.clamp((full - panelCover.px) / full, 0.45, 1);
  camera.zoom = THREE.MathUtils.lerp(1, free, k);
  const shift = k * Math.min(panelCover.px, full * 0.55) / 2;
  if (panelCover.side === 'right') camera.setViewOffset(w, h, shift, 0, w, h);
  else camera.setViewOffset(w, h, 0, shift, w, h);   // (setViewOffset updates the projection)
}

let remounting = false, remountAgain = false;
/** Rebuild the current stage in place (a monitor or case change): same table, same view, the cover as it was. */
async function remountCurrent() {
  const old = current;
  if (!old || switching) return;
  if (remounting) { remountAgain = true; return; }
  remounting = true;
  const coverOff = !!old.cover?.open;
  try {
    deactivate(old);
    const loaded = await loadModel(old.machine);
    old.probe?.dispose();
    disposeModel(old.model);
    if (old.peripherals) disposeModel(old.peripherals);
    if (old.monitor) disposeModel(old.monitor);
    if (old.powerCord) disposeModel(old.powerCord);
    for (const o of [...old.speakers, ...(old.puck ? [old.puck] : [])]) scene.remove(o);
    for (const c of old.cables) c.dispose();
      const next = mount(old.machine, loaded, old.table, new THREE.Vector3());
    current = next;
    activate(next);
    if (coverOff) next.cover?.setOpen(true);
    shadowPose = '';
  } catch (e) {
    console.error('Could not rebuild the tower:', e);
  } finally {
    remounting = false;
  }
  // Changed again while this one was being built (e.g. two monitors picked quickly): catch up.
  if (remountAgain) { remountAgain = false; void remountCurrent(); }
}
// The old floppy picker (pc-build/picker.ts) and the library's slots stay in step (pc-build/media-bridge.ts).
initFloppyBridge(() => 'Custom PC');
onBuildChanged(async (build, what) => {
  const stage = current;
  if (!stage?.machine.build || (pcKeyFor(stage.machine.id) ?? DRAFT) !== activePc()) return;
  if (what.monitor && stage.monitorId !== monitorId()) {
    // A new monitor is a new stage: turn the running PC off first.
    if (vmOn()) {
      const ok = await switcher.confirm(`Changing the monitor turns off the ${stage.machine.name}. Anything unsaved on it will be lost.`, 'Turn Off & Change');
      if (!ok) { if (stage.monitorId) setMonitor(stage.monitorId); return; }
    }
    void remountCurrent();
    return;
  }
  // A new PC's first case: the empty table gets its tower.
  if (what.parts && !stage.tower) { if (findPart('case', build.case)) void remountCurrent(); return; }
  if (what.parts && stage.tower) {
    const r = await stage.tower.update(build);
    if (r === 'rebuild' && current === stage) void remountCurrent();
    else if (current === stage) syncSlip(stage);
  }
});

// Accessories on the table beside the machine (accessories.ts), from the Accessories button in the capsule.
const accessories = initAccessories({ scene, camera, canvas, loadGlb, parseGlb: (bytes) => loader.parseAsync(bytes, '').then((g) => sharpenTextures(g.scene)), glossEnv, maxAnisotropy: renderer.capabilities.getMaxAnisotropy() });
const packages = initPackages({ acc: accessories, confirm: (msg, label) => switcher.confirm(msg, label) });
initAccessoriesMenu(switcher, accessories, packages, (bytes) => loader.parseAsync(bytes, '').then((g) => g.scene));
packages.acceptDrops((e) => console.warn('[package]', e instanceof Error ? e.message : e));
// Built-in and imported packages open together; a saved table waits for its objects' packages (accessoriesLoaded).
// The website ships no built-in packages (deploy/build-site.py leaves public/packages/ out).
void Promise.all([packages.loadBuiltIns(import.meta.env.WEB_RELEASE ? [] : BUILTIN_PACKAGES), packages.load()]).catch((e) => console.warn('[package] load failed', e)).finally(accessoriesLoaded);
// Library media as things on the table, put into the drives by hand (media/scene.ts).
const mediaScene = initMediaScene(accessories);

/** Back to the landing page. A reload is the cleanest way to drop the running machine, so ask first if one is on. */
async function goHome() {
  if (current?.vm && current.vm.status !== 'stopped') {
    const ok = await switcher.confirm(`Going home turns off the ${current.machine.name}. Anything unsaved on it will be lost.`, 'Turn Off & Go Home');
    if (!ok) return;
  }
  const url = new URL(location.href);
  url.searchParams.delete('machine');
  // The scene blurs and dissolves into the landing page's own background, then the reload hands over to the page fading up.
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
    const dark = getTheme() === 'dark';
    const veil = document.createElement('div');
    veil.style.cssText = 'position:fixed;inset:0;z-index:99999;opacity:0;pointer-events:all;' +
      'transition:opacity .45s cubic-bezier(.2,0,0,1),backdrop-filter .45s cubic-bezier(.2,0,0,1),-webkit-backdrop-filter .45s cubic-bezier(.2,0,0,1);' +
      `background:${dark ? 'radial-gradient(1200px 700px at 50% -10%,#2c2c30 0%,#1f1f22 60%,#161618 100%)' : 'radial-gradient(1200px 700px at 50% -10%,#ffffff 0%,#eceef2 60%,#d9dadc 100%)'};`;
    document.body.appendChild(veil);
    void veil.offsetWidth;
    veil.style.opacity = '1';
    veil.style.backdropFilter = veil.style.webkitBackdropFilter = 'blur(16px)';
    canvas.style.transition = 'transform .45s cubic-bezier(.2,0,0,1)';
    canvas.style.transform = 'scale(1.03)';
    try { sessionStorage.setItem('computeum-from-home', '1'); } catch { /* ignore */ }
    await new Promise((r) => setTimeout(r, 470));
  }
  location.href = url.toString();
}

/** Deletes the disk changes saved in the browser (src/vm/disk-overlay.ts) for the given machines, after asking. */
async function eraseDisks(machines: Machine[], all: boolean) {
  const targets = machines.filter((m) => m.vm);
  if (!targets.length) return;
  let bytes = 0;
  for (const m of targets) bytes += await savedDiskBytes(m.vm!);
  const stage = current && targets.includes(current.machine) ? current : null;
  const running = !!stage?.vm && stage.vm.status !== 'stopped';
  const size = bytes ? ` (${bytes >= 1048576 ? `${Math.round(bytes / 1048576)} MB` : `${Math.ceil(bytes / 1024)} KB`})` : '';
  const ok = await switcher.confirm(
    (all ? `Erase everything changed on the disks of all machines${size}? They start` : `Erase everything changed on the ${targets[0].name}'s disk${size}? It starts`) + ' from the original disk next time.' +
    (targets.some((m) => m.vm!.savedFiles?.length) ? ' Saved settings (BIOS setup) are reset too.' : '') +
    (running ? ` The ${stage!.machine.family === 'pc' ? 'PC' : stage!.machine.family === 'apple' ? 'Mac' : stage!.machine.name} is turned off first.` : ''), running ? 'Turn Off & Erase' : 'Erase');
  if (!ok) return;
  if (stage && stage.vm && stage.vm.status !== 'stopped') {
    stage.capture?.dispose();
    stage.vm.stop();
    stage.vm = stage.capture = undefined;
    clearScreen();
    stage.power?.off();
  }
  for (const m of targets) {
    // The stopped worker's file locks can take a moment to go away.
    for (let attempt = 0; ; attempt++) {
      try { await eraseSavedDisk(m.vm!); break; } catch (e) {
        if (attempt >= 25) { console.error('Could not erase saved disk changes:', e); alert(e instanceof Error ? e.message : String(e)); return; }
        await new Promise((r) => setTimeout(r, 200));
      }
    }
  }
}
window.addEventListener('popstate', () => void switchTo(machineFromUrl(), { history: 'none' }));

/**
 * Load a machine onto the table and activate it. With `reveal` (picking from the landing page) the table is shown
 * empty first, as the page fades out, and the machine then slides in the way it does when switching machines.
 */
function boot(machine: Machine, reveal?: () => void) {
  Promise.all([loadModel(machine), tableTemplate]).then(async ([model, table]) => {
    const stage = current = mount(machine, model, table.clone(), new THREE.Vector3());
    stage.table.visible = !machine.floor;   // a floor-standing machine has no table (switchTo brings it back)
    restoreFreeLook();
    camera.position.copy(stage.home.position);
    controls.target.copy(stage.home.target);
    if (!reveal) { activate(stage); return; }

    const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const hFov = 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * camera.aspect);
    const halfView = Math.tan(hFov / 2) * camera.position.distanceTo(controls.target);
    const slide = Math.max(3, 2.5 * (halfView + stage.radius));
    const inVec = new THREE.Vector3(-slide, 0, 0);   // waits off-screen left, like a machine arriving from a switch
    switching = true;
    controls.enabled = false;
    if (!still) moveStage(stage, inVec);
    await warmUp(stage);
    reveal();   // the landing page fades away onto the bare table
    if (!still) {
      await new Promise((r) => setTimeout(r, 320));
      let at = 1;
      const start = performance.now(), duration = FLY_MS;
      await new Promise<void>((done) => {
        tween = (now) => {
          const u = Math.min(1, (now - start) / duration);
          const n = 1 - easeOut(u);
          moveStage(stage, inVec.clone().multiplyScalar(n - at));
          at = n;
          if (u < 1) return true;
          done();
          return false;
        };
      });
      tween = null;
      moveStage(stage, inVec.clone().multiplyScalar(-at));   // exactly home
    }
    switching = false;
    activate(stage);
  });
}

// Without ?machine= the page opens on the landing page; the scene loads once a machine is chosen. A machine blocked on
// the website (?machine=custom-pc) opens the landing page too, and says it is native only.
if (query.has('machine') && loadsHere(initial)) {
  boot(initial);
} else {
  if (query.has('machine')) void showNativeOnly(initial);
  const landing = initLanding(MACHINES, (m) => {
    if (!loadsHere(m)) { void showNativeOnly(m); return; }
    const url = new URL(location.href);
    url.searchParams.set('machine', m.id);
    history.replaceState({ machine: m.id }, '', url);
    switcher.setCurrent(m, 1);
    boot(m, () => landing.hide());
  });
  landing.show();
}

// ---- Environment: what is around the table (environments.ts). One for now, no picker ------------------

let environment: { def: Environment; instance: EnvironmentInstance } | null = null;
let environmentLoads = 0;   // counts requests, so a slow load that was overtaken is dropped

async function setEnvironment(def: Environment) {
  if (environment?.def === def) return;
  const load = ++environmentLoads;
  let instance: EnvironmentInstance;
  try {
    instance = await def.load({ scene, renderer, loadGlb });
  } catch (e) {
    console.error(`Could not load environment ${def.id}:`, e);
    return;
  }
  if (load !== environmentLoads) { instance.dispose(); return; }   // asked for another meanwhile
  environment?.instance.dispose();
  environment = { def, instance };
  envCapture?.dispose();
  envCapture = captureEnvironment(renderer, instance, scene.background instanceof THREE.Color ? scene.background : null);
  applyRoomEnv();   // (and the environment's lighting, through the Room lights)
  shadowPose = '';      // redraw the shadows and the reflections with the new surroundings
  probeDirty = true;
}

void setEnvironment(ENVIRONMENTS[0]);

// ---- Room lights: a bulb just before Settings in the bottom capsule; its slider opens as the capsule's popover
// (wired up in "Room lighting" below) ----
const lightBtn = document.createElement('button');
lightBtn.type = 'button';
lightBtn.className = 'ms-btn';
lightBtn.title = 'Room lights';
lightBtn.setAttribute('aria-label', 'Room lights');
lightBtn.setAttribute('aria-haspopup', 'menu');
lightBtn.setAttribute('aria-expanded', 'false');
lightBtn.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.6 10.8c.7.6 1.1 1.4 1.1 2.2v.5h5V16c0-.8.4-1.6 1.1-2.2A6 6 0 0 0 12 3z"/></svg>';
switcher.addButton(lightBtn);

// ---- Options menu: a button at the end of the bottom capsule; its list opens as the capsule's popover (switcher.ts) ----
const optBtn = document.createElement('button');
optBtn.type = 'button';
optBtn.className = 'ms-btn';
optBtn.title = 'Settings';
optBtn.setAttribute('aria-label', 'Settings');
optBtn.setAttribute('aria-haspopup', 'menu');
optBtn.setAttribute('aria-expanded', 'false');
// A cog: settings.
optBtn.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>';
switcher.addButton(optBtn);

// The panel has a tab per section (src/settings-menu.ts): give each item a `section`, and a `group` to title a list within it.
const settings = initSettingsMenu(switcher, optBtn);
const addMenuItem = settings.item;
let eraseOpen = false;
settings.onOpen(() => { eraseOpen = false; });

addMenuItem('Reset view', 'menuitem', resetView, { section: 'view' });

// Bottom bar: compact by default (only the machine button until hovered, switcher.ts); off keeps every button shown.
{
  let compact = true;
  try { compact = localStorage.getItem('imac-bar-compact') !== '0'; } catch { /* storage unavailable */ }
  const apply = () => {
    switcher.setCompact(compact);
    try { localStorage.setItem('imac-bar-compact', compact ? '1' : '0'); } catch { /* ignore */ }
  };
  addMenuItem('Expand bar on hover', 'menuitemcheckbox', () => { compact = !compact; apply(); }, { section: 'view', checked: () => compact, keepOpen: true });
  apply();
}
// Network: the dial-up ISP's route (Protoweb, TheOldNet, live Internet) and the modem line speed (desktop app only).
initIspSettings(settings);
addMenuItem('Enable Physics', 'menuitemcheckbox', () => { phonePhysics = !phonePhysics; current?.phone?.setPhysics(phonePhysics); current?.body?.setPhysics(phonePhysics); }, { section: 'machine', checked: () => phonePhysics, visible: () => !!(current?.phone || current?.body), keepOpen: true });   // grab and throw the iPhone, iPad or iPhone 4
addMenuItem('Dance', 'menuitem', () => current?.rig?.dance(10), { section: 'machine', visible: () => !!current?.rig });   // iMac G4 only
addMenuItem('PlayStation BIOS…', 'menuitem', () => void chooseBios(true), { section: 'machine', visible: () => current?.machine.id === 'playstation' });
addMenuItem('PSP start-up…', 'menuitem', () => void choosePsp(true), { section: 'machine', visible: () => current?.machine.id === 'sony-psp' });   // XMB or the cube demo   // OpenBIOS or a Sony BIOS

// Light/dark theme (the UI only; the room's lighting is the Lighting group in the same tab).
addMenuItem('Dark mode', 'menuitemcheckbox', () => setTheme(getTheme() === 'dark' ? 'light' : 'dark'), { section: 'appearance', checked: () => getTheme() === 'dark', keepOpen: true });

// Hide/show the on-screen hints ("Press to turn on", the mouse-capture tip). The choice is remembered.
{
  const css = document.createElement('style');
  css.textContent = 'body.hints-off .ph-root, body.hints-off .imac-hint { display: none !important; }';
  document.head.appendChild(css);
  let on = true;
  try { on = localStorage.getItem('imac-hints-off') !== '1'; } catch { /* storage unavailable */ }
  const apply = () => {
    document.body.classList.toggle('hints-off', !on);
    try { localStorage.setItem('imac-hints-off', on ? '0' : '1'); } catch { /* ignore */ }
  };
  addMenuItem('Hints', 'menuitemcheckbox', () => { on = !on; apply(); }, { section: 'view', checked: () => on, keepOpen: true });
  apply();
}

// I opens the exhibit card (and closes it again). Not while typing, nor while the machine has the keyboard:
// capture.ts swallows keys in the capture phase then; the GameCube's capture only claims the keys it maps, so ask it.
window.addEventListener('keydown', (e) => {
  if (e.key !== 'i' && e.key !== 'I') return;
  if (e.defaultPrevented || e.repeat || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.target instanceof HTMLElement && e.target.closest('input, textarea, select, [contenteditable]')) return;
  if (current?.capture?.active || current?.gamecubeKeys?.active || current?.ttyKeys?.active) return;
  if (isExhibitCardOpen()) closeExhibitCard(); else openExhibit();
});

// Free look (FPS noclip): menu item and F key.
{
  const item = addMenuItem('Free look (WASD)', 'menuitemcheckbox', () => toggleFreeLook(), { section: 'view', checked: () => freeLookWanted, keepOpen: true });
  void item;
  window.addEventListener('keydown', (e) => {
    if (e.code !== 'KeyF' || e.defaultPrevented || e.repeat || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.target instanceof HTMLElement && e.target.closest('input, textarea, select, [contenteditable]')) return;
    if (current?.capture?.active || current?.gamecubeKeys?.active || current?.ttyKeys?.active) return;
    toggleFreeLook();
  });
}

// Keyboard sounds (key clacks when keys are pressed on the desk keyboard or typed into the VM).
{
  let on = true;
  try { on = localStorage.getItem('imac-key-sound') !== '0'; } catch { /* storage unavailable */ }
  const apply = () => {
    keySound.enabled = on;
    try { localStorage.setItem('imac-key-sound', on ? '1' : '0'); } catch { /* ignore */ }
  };
  addMenuItem('Keyboard sounds', 'menuitemcheckbox', () => { on = !on; apply(); }, { section: 'sound', checked: () => on, keepOpen: true });
  apply();
}

// Erase saved disk changes: "Erase disk" expands to this machine / all machines.
const eraseRow = addMenuItem('Erase disk', 'menuitem', () => { eraseOpen = !eraseOpen; eraseRow.setAttribute('aria-expanded', String(eraseOpen)); }, { section: 'data', keepOpen: true });
eraseRow.setAttribute('aria-expanded', 'false');
settings.onOpen(() => eraseRow.setAttribute('aria-expanded', 'false'));
addMenuItem('', 'menuitem', () => void eraseDisks([current!.machine], false), { section: 'data', visible: () => eraseOpen && !!current?.machine.vm, label: () => `Erase ${current?.machine.name ?? ''}` }).style.paddingLeft = '28px';
addMenuItem('Erase all machines', 'menuitem', () => void eraseDisks(MACHINES, true), { section: 'data', visible: () => eraseOpen }).style.paddingLeft = '28px';

// Room lighting: a slider through four notches, opened by the bulb in the bottom capsule, independent of the
// light/dark theme; between two notches every setting is a blend of the two. Normal is the default.
{
  // `lamp`: the table lamp, fill and rim lights (0: off); `tv`: how much a lit TV lights the room (tv-light.ts).
  const LEVELS = [
    { name: 'Lights off', short: 'Off', exposure: 0.8,  env: 0.04, backdrop: 0.03, lamp: 0,   tv: 1 },
    { name: 'Night',      short: 'Night', exposure: 0.45, env: 0.12, backdrop: 0.08, lamp: 0.4, tv: 0.5 },
    { name: 'Dimmed',     short: 'Dimmed', exposure: 0.3,  env: 0.3,  backdrop: 0.2,  lamp: 1,   tv: 0.1 },
    { name: 'Normal',     short: 'Normal', exposure: 0.55, env: 0.6,  backdrop: 0.35, lamp: 1,   tv: 0 },
  ];
  const MAX = LEVELS.length - 1;
  const baseEnv = scene.environmentIntensity;
  let level = MAX;   // 0 (Lights off) .. MAX (Normal); fractions blend the two notches either side
  try {
    // 'imac-lighting': the slider's position, or a notch's name (as saved before the slider). The older
    // 'imac-light-level' key's "Night" is today's Dimmed and "Bright" is gone; its oldest saves are the position
    // in the Night / Normal / Bright list.
    const raw = localStorage.getItem('imac-lighting');
    const legacy: Record<string, string> = { 'Lights off': 'Lights off', Night: 'Dimmed', Normal: 'Normal', Bright: 'Normal', 0: 'Dimmed', 1: 'Normal', 2: 'Normal' };
    const n = Number(raw);
    if (raw !== null && raw !== '' && Number.isFinite(n)) level = Math.min(MAX, Math.max(0, n));
    else {
      const name = raw ?? legacy[localStorage.getItem('imac-light-level') ?? ''];
      const i = LEVELS.findIndex((l) => l.name === name);
      if (i >= 0) level = i;
    }
  } catch { /* storage unavailable */ }
  const apply = () => {
    const i = Math.min(MAX - 1, Math.floor(level)), t = level - i;
    const a = LEVELS[i], b = LEVELS[i + 1];
    const lit = environment?.def.lighting ?? {};   // the environment's own light (environments.ts)
    const mix = (k: 'exposure' | 'env' | 'backdrop' | 'lamp' | 'tv') => {
      const own = k === 'exposure' || k === 'env' || k === 'backdrop' ? lit.levels?.[k] : undefined;
      return own ? own[i] + (own[i + 1] - own[i]) * t : a[k] + (b[k] - a[k]) * t;
    };
    const env = mix('env');
    roomExposure = mix('exposure') * (lit.exposure ?? 1); applyExposure();
    scene.environmentIntensity = baseEnv * env * envSourceScale * (lit.env ?? 1);
    scene.backgroundIntensity = mix('backdrop');
    // The room itself: its glow and its sky follow the level too (1 at Normal).
    if (environment?.instance.setLevel) environment.instance.setLevel(level, MAX);
    else if (environment?.instance.root) setEnvironmentLevel(environment.instance.root, mix('backdrop') / LEVELS[MAX].backdrop);
    lampLevel = mix('lamp'); tvLightStrength = mix('tv');
    if (tvLightStrength < 1e-3) tvLightStrength = 0;
    renderer.transmissionClearLevel = Math.min(1, env / 0.6);   // what see-through plastic sees of the empty parts of the room
    bulb.visible = lampLevel > 0;   // an unlit lamp does not shine in the polished metal either
    // (The lamp's shadow stays on when it is off: turning it off and on would recompile every shader, a stall.)
    fill.intensity = FILL_BASE * lampLevel * (lit.fill ?? 1); rim.intensity = RIM_BASE * lampLevel * (lit.rim ?? 1);
    fill.color.set(lit.fillColor ?? FILL_COLOR); rim.color.set(lit.rimColor ?? RIM_COLOR);
    if (current) applyLight(current.machine);
    renderer.shadowMap.needsUpdate = true;
    wake();
  };
  let saveTimer = 0;
  const slider = makeSlider('Room lights', {
    min: 0, max: MAX, step: 0.01, snap: 0.06,
    notches: LEVELS.map((l, i) => ({ value: i, label: l.short })),
    value: () => level,
    text: (v) => LEVELS.find((_, i) => i === v)?.name ?? `${Math.round(v / MAX * 100)}%`,
    onInput: (v) => {
      level = v; apply();
      clearTimeout(saveTimer);
      saveTimer = window.setTimeout(() => { try { localStorage.setItem('imac-lighting', String(level)); } catch { /* ignore */ } }, 250);
    },
  });
  const panel = document.createElement('div');
  panel.className = 'ms-light';   // straight on the popover's glass (no list card)
  panel.appendChild(slider.el);
  lightBtn.addEventListener('click', () => {
    if (switcher.menuOwner === lightBtn) { switcher.closeMenu(); return; }
    // Things put on the table since the machine was set up have no shaders for the TV's light rig yet: build them
    // as the slider opens, before it can bring the rig in.
    current?.tvLight?.warm(camera).catch(() => { /* built on first use instead */ });
    slider.sync();
    switcher.openMenu(lightBtn, [panel]);
    slider.input.focus({ preventScroll: true });
  });
  applyRoomLights = apply;
  apply();
}

// Anti-aliasing: fixed when the context is made, so changing it reloads the page.
addMenuItem('Anti-aliasing (reloads)', 'menuitemcheckbox', () => {
  try { localStorage.setItem('imac-aa', aaSaved ? '0' : '1'); } catch { /* ignore */ }
  const u = new URL(location.href); u.searchParams.delete('aa');
  location.href = u.toString();
}, { section: 'graphics', group: 'Quality', checked: () => renderer.getContext().getContextAttributes()?.antialias ?? aaSaved });

// Render scale: pixels drawn per CSS pixel. Auto (saved as 0, the old Default) starts at the display's ratio (capped
// at 2x) and is moved by auto graphics to hold the frame rate; 1x / 1.5x / 2x fix it and switch auto graphics off.
let autoGfx: AutoGraphics | null = null;   // made once the settings it steps exist (below)
let renderScale = 0;
const setRatio = (r: number) => {
  if (renderer.getPixelRatio() === r) return;
  renderer.setPixelRatio(r);
  resize();
  wake();
};
{
  const OPTIONS: { name: string; ratio: number }[] = [
    { name: 'Auto', ratio: 0 },
    { name: '1x', ratio: 1 },
    { name: '1.5x', ratio: 1.5 },
    { name: '2x', ratio: 2 },
  ];
  try {
    const r = Number(localStorage.getItem('imac-render-scale'));
    if (OPTIONS.some((o) => o.ratio === r)) renderScale = r;
  } catch { /* storage unavailable */ }
  const apply = () => {
    autoGfx?.setEnabled(renderScale === 0);
    if (renderScale || !autoGfx) setRatio(renderScale || Math.min(window.devicePixelRatio, 2));
    try { localStorage.setItem('imac-render-scale', String(renderScale)); } catch { /* ignore */ }
  };
  OPTIONS.forEach((o) => addMenuItem(o.name, 'menuitemradio', () => { renderScale = o.ratio; apply(); }, { section: 'graphics', group: 'Render scale', checked: () => renderScale === o.ratio, keepOpen: true }));
  addMenuItem('Re-measure auto', 'menuitem', () => { autoGfx?.redetect(); }, { section: 'graphics', group: 'Render scale', keepOpen: true });
  apply();
}

/** A saved radio list in the Graphics tab: `apply` runs with the saved (or chosen) value at start-up and on each click.
 *  The handle lets auto graphics (gfx-auto.ts) change a setting the user never picked; a pick is theirs from then on. */
type GraphicsHandle<T> = { setAuto(v: T): void };
function graphicsChoice<T extends number>(group: string, key: string, options: { name: string; value: T }[], initial: T, apply: (v: T) => void): GraphicsHandle<T> {
  let cur = initial, userSet = false;
  try {
    const raw = localStorage.getItem(key);
    const hit = options.find((o) => String(o.value) === raw);
    if (hit) { cur = hit.value; userSet = true; }
  } catch { /* storage unavailable */ }
  options.forEach((o) => addMenuItem(o.name, 'menuitemradio', () => {
    cur = o.value; userSet = true; apply(cur);
    try { localStorage.setItem(key, String(cur)); } catch { /* ignore */ }
  }, { section: 'graphics', group, checked: () => cur === o.value, keepOpen: true }));
  apply(cur);
  return { setAuto(v) { if (!userSet && v !== cur) { cur = v; apply(v); } } };
}

// Frame rate cap: how often the scene is drawn at most (0: as fast as the display allows). Lower saves heat and battery.
let frameCapMs = 0, capDue = 0;
graphicsChoice('Frame rate cap', 'imac-fps-cap', [
  { name: 'Display rate', value: 0 }, { name: '120 fps', value: 120 }, { name: '90 fps', value: 90 }, { name: '60 fps', value: 60 }, { name: '30 fps', value: 30 },
], 0, (fps) => { frameCapMs = fps ? 1000 / fps : 0; });

// Shadows: the lamp's shadow map. Off is the biggest saving on a weak GPU; low halves each side of the map.
// Soft: sharp at contact, softer further from the caster (soft-shadows.ts); a little more work in every lit pixel.
const shadowsChoice = graphicsChoice('Shadows', 'imac-shadows', [
  { name: 'Soft', value: 3 }, { name: 'High', value: 2 }, { name: 'Low', value: 1 }, { name: 'Off', value: 0 },
], shadowLevel, (lv) => {
  shadowLevel = lv;
  key.castShadow = lv > 0;
  const type = lv === 3 ? THREE.PCFShadowMap : THREE.PCFSoftShadowMap;
  if (renderer.shadowMap.type !== type) {
    renderer.shadowMap.type = type;
    // Every lit material needs a program with the other shadow code (a one-off stall).
    scene.traverse((o) => {
      const m = (o as THREE.Mesh).material;
      if (m) for (const x of Array.isArray(m) ? m : [m]) x.needsUpdate = true;
    });
  }
  const n = lv === 1 ? 1024 : 2048;
  if (key.shadow.mapSize.x !== n) {
    key.shadow.mapSize.set(n, n);
    key.shadow.map?.dispose();
    (key.shadow as { map: unknown }).map = null;   // three.js makes a new one, at the new size, on the next draw
  }
  renderer.shadowMap.needsUpdate = true;
  wake();
});

// Tone mapping: how the lit scene's brightness is squeezed into the screen's range. The Room lights levels were tuned
// for ACES, which brightens by 1/0.6 inside the curve; the others get a factor so the room is about as bright.
// Neutral (Khronos PBR Neutral) keeps the plastics' true colours; AgX handles bright highlights gently; ACES is the old look.
{
  const OPTIONS = [
    { name: 'Neutral', value: 1, mapping: THREE.NeutralToneMapping, scale: 1 / 0.6 * 0.95 },
    { name: 'AgX', value: 2, mapping: THREE.AgXToneMapping, scale: 1 / 0.6 * 1.05 },
    { name: 'ACES (classic)', value: 0, mapping: THREE.ACESFilmicToneMapping, scale: 1 },
  ];
  graphicsChoice('Tone mapping', 'imac-tonemap', OPTIONS.map(({ name, value }) => ({ name, value })), 1, (v) => {
    const o = OPTIONS.find((x) => x.value === v) ?? OPTIONS[0];
    if (renderer.toneMapping === o.mapping && toneExposureScale === o.scale) return;
    renderer.toneMapping = o.mapping;   // every material recompiles on the next draw (a one-off stall)
    toneExposureScale = o.scale;
    setToneExposureScale(o.scale);
    applyExposure();
    renderer.shadowMap.needsUpdate = true;
    wake();
  });
}

// Room reflections: what the plastics reflect and the soft fill in the shadows. Photo is a real room (an HDRI,
// loaded in the background); Simple is three.js's built-in box room.
graphicsChoice('Room reflections', 'imac-room-env', [
  { name: 'Photo', value: 1 }, { name: 'Simple', value: 0 },
], 1, (v) => { void setRoomEnv(v ? 'photo' : 'simple').catch(() => { /* keeps the simple room */ }); });

// Ambient occlusion: contact shadows in corners, under the machine and between keys (post.ts). Costs a few passes
// over the screen; Low works at half size.
const aoChoice = graphicsChoice('Ambient occlusion', 'imac-ao', [
  { name: 'High', value: 2 }, { name: 'Low', value: 1 }, { name: 'Off', value: 0 },
], 1, (v) => {
  post.setAo(v as AoLevel);
  renderer.getDrawingBufferSize(postSize);
  post.setSize(postSize.x, postSize.y);
  wake();
});

// Glow: a soft bloom around the bright parts of the picture, mostly lit screens (post.ts).
graphicsChoice('Screen glow', 'imac-bloom', [
  { name: 'On', value: 1 }, { name: 'Off', value: 0 },
], 0, (v) => { post.bloom = v === 1; wake(); });

// Reflections: the glossy parts (the iMac G4's arm, the phone's screen) mirror the room through a probe that is redrawn as they move.
// Static keeps the picture from when the machine arrived: cheaper while the arm moves, but the reflections go stale.
let reflectionsLive = true;
const reflectionsChoice = graphicsChoice('Reflections', 'imac-reflections', [
  { name: 'Live', value: 1 }, { name: 'Static', value: 0 },
], 1, (v) => { reflectionsLive = v === 1; });

// See-through plastic: the size of the buffer the frosted and clear shells sample, as a share of the screen's.
const transmissionChoice = graphicsChoice('See-through quality', 'imac-transmission', [
  { name: 'Full', value: 1 }, { name: 'Half', value: 0.5 }, { name: 'Quarter', value: 0.25 },
], 0.5, (v) => { renderer.transmissionResolutionScale = v; wake(); });

// Auto graphics (gfx-auto.ts): with Render scale on Auto, holds the frame rate at the cap (or the display's rate) by moving
// the scale, then by these quality steps, cheapest look first. Each step only changes settings the user never picked.
autoGfx = new AutoGraphics({
  maxRatio: () => Math.min(window.devicePixelRatio, 2),
  setRatio,
  capMs: () => frameCapMs,
  steps: 5,
  setStep: (n) => {
    shadowsChoice.setAuto(n >= 4 ? 1 : n >= 1 ? 2 : 3);
    aoChoice.setAuto(n >= 2 ? 0 : 1);
    transmissionChoice.setAuto(n >= 3 ? 0.25 : 0.5);
    reflectionsChoice.setAuto(n >= 5 ? 0 : 1);
  },
});
autoGfx.setEnabled(renderScale === 0);

// ---- Render loop ------------------------------------------------------------------------------------
let shadowPose = '';
let lastFrame = 0;
// Mirror reflections are re-rendered when the arm moves, at most every PROBE_MS while it moves,
// and once more when it stops; never during the fly between machines.
const PROBE_MS = 50;
let probeDirty = false, probePose = '', lastProbe = 0;
// Render on demand: the scene is drawn every frame while something changes (the camera, a pose, the screen,
// recent input, a wake() from elsewhere) and at IDLE_MS otherwise, so changes nobody reports (a drive light,
// a texture that finished loading) still show. Switch it off from the console to compare:
// imac.renderMode.onDemand = false; imac.renderMode.renders counts frames.
const IDLE_MS = 100;
const renderMode = { onDemand: true, renders: 0 };
let lastRender = 0, screenDt = 0;
const lastView = new Float64Array(32);
const VIEW_EPS = 1e-5;
/** How far the camera's view (pose or projection) moved since the last time it changed (0: not at all). */
function viewChange(): number {
  camera.updateMatrixWorld();
  const m = camera.matrixWorld.elements, p = camera.projectionMatrix.elements;
  let d = 0;
  for (let i = 0; i < 16; i++) d = Math.max(d, Math.abs(m[i] - lastView[i]), Math.abs(p[i] - lastView[16 + i]));
  if (d <= VIEW_EPS) return 0;
  lastView.set(m); lastView.set(p, 16);
  return d;
}
for (const type of ['pointerdown', 'pointermove', 'pointerup', 'wheel', 'keydown', 'keyup'] as const) {
  window.addEventListener(type, () => wake(1000), { capture: true, passive: true });
}
new ResizeObserver(() => wake()).observe(canvas);

// FPS counter, top left under the environment button: frames drawn per second, the pixel ratio they are
// drawn at, and the browser's own frame rate (the refresh rate, or less when the page is throttled or slow).
// On by default; "Show FPS" in the options menu hides it. Its last line is the average cost of a drawn frame:
// main-thread time of the loop (cpu) and GPU time of the draw (gpu, when the browser offers a GPU timer).
let rafTicks = 0;
const frameTiming = (() => {
  const gl = renderer.getContext() as WebGL2RenderingContext;
  const ext = gl.getExtension('EXT_disjoint_timer_query_webgl2');
  const pending: WebGLQuery[] = [];
  let query: WebGLQuery | null = null;
  const t = {
    on: false, cpuSum: 0, cpuN: 0, gpuSum: 0, gpuN: 0, hasGpu: !!ext,
    begin() {
      if (!(t.on || autoGfx?.enabled) || !ext || query || pending.length > 4) return;
      query = gl.createQuery();
      if (query) gl.beginQuery(ext.TIME_ELAPSED_EXT, query);
    },
    end() {
      if (!query || !ext) return;
      gl.endQuery(ext.TIME_ELAPSED_EXT);
      pending.push(query);
      query = null;
    },
    poll() {
      while (ext && pending.length && gl.getQueryParameter(pending[0], gl.QUERY_RESULT_AVAILABLE)) {
        const q = pending.shift()!;
        if (!gl.getParameter(ext.GPU_DISJOINT_EXT)) {
          const ms = gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6;
          t.gpuSum += ms; t.gpuN++;
          autoGfx?.gpu(ms);
        }
        gl.deleteQuery(q);
      }
    },
  };
  return t;
})();
{
  const el = document.createElement('div');
  el.className = 'fps';
  el.setAttribute('aria-hidden', 'true');
  el.innerHTML = '<b>– fps</b><span></span><span></span>';
  const style = document.createElement('style');
  style.textContent = `
.fps { position: fixed; left: max(16px, env(safe-area-inset-left)); top: calc(max(16px, env(safe-area-inset-top)) + 64px); z-index: 5;
  display: grid; gap: 1px; min-width: 64px; box-sizing: border-box; padding: 6px 10px; border-radius: 12px; pointer-events: none;
  background: rgba(255,255,255,.72); backdrop-filter: blur(14px) saturate(1.4); -webkit-backdrop-filter: blur(14px) saturate(1.4);
  box-shadow: 0 1px 3px rgba(0,0,0,.12); color: #1d1d1f; font: 500 10px/1.3 ui-monospace, SFMono-Regular, Menlo, monospace; }
.fps b { font-size: 13px; font-weight: 600; }
.fps span { color: #6e6e73; white-space: nowrap; }
.fps[hidden] { display: none; }`;
  document.head.append(style);
  document.body.append(el);
  const big = el.querySelector('b')!, [small, cost] = el.querySelectorAll('span');
  let on = true;
  try { on = localStorage.getItem('imac-fps') !== '0'; } catch { /* storage unavailable */ }
  let t0 = performance.now(), renders0 = renderMode.renders, ticks0 = rafTicks, timer = 0;
  const sample = () => {
    const now = performance.now(), s = (now - t0) / 1000;
    big.textContent = `${Math.round((renderMode.renders - renders0) / s)} fps`;
    small.textContent = `${+renderer.getPixelRatio().toFixed(2)}× · ${Math.round((rafTicks - ticks0) / s)} Hz`;
    const ms = (sum: number, n: number) => (n ? (sum / n).toFixed(1) : '–');
    cost.textContent = `cpu ${ms(frameTiming.cpuSum, frameTiming.cpuN)}${frameTiming.hasGpu ? ` · gpu ${ms(frameTiming.gpuSum, frameTiming.gpuN)}` : ''} ms`;
    frameTiming.cpuSum = frameTiming.cpuN = frameTiming.gpuSum = frameTiming.gpuN = 0;
    t0 = now; renders0 = renderMode.renders; ticks0 = rafTicks;
  };
  const apply = () => {
    el.hidden = !on;
    frameTiming.on = on;
    clearInterval(timer);
    if (on) { t0 = performance.now(); renders0 = renderMode.renders; ticks0 = rafTicks; timer = window.setInterval(sample, 500); }
    try { localStorage.setItem('imac-fps', on ? '1' : '0'); } catch { /* ignore */ }
  };
  addMenuItem('Show FPS', 'menuitemcheckbox', () => { on = !on; apply(); }, { section: 'graphics', group: 'Overlay', checked: () => on, keepOpen: true });
  apply();
}

let drewLastTick = false, lastDrawCpu = 0;
renderer.setAnimationLoop((now) => {
  rafTicks++;
  const loopStart = performance.now();
  if (lastFrame) autoGfx?.tick(now, now - lastFrame, drewLastTick, lastDrawCpu);
  drewLastTick = false;
  const dt = lastFrame ? (now - lastFrame) / 1000 : 0;
  lastFrame = now;
  updatePanelView(dt);
  if (tween) tween(now); else {
    // Free look is a standing choice: whatever path left it off (a remount, a reset, a fly), it comes back once things settle.
    if (freeLookWanted && !freeLook && current && !switching && !remounting) enterFreeLook();
    if (!current?.capture?.active && !current?.gamecubeKeys?.active && !current?.ttyKeys?.active) moveWasd(dt); else wasd.clear();
    controls.update();
    // The environment's walls and ceiling stop the camera (not during the fly between machines).
    const bounds = environment?.instance.cameraBounds;
    if (bounds && !bounds.containsPoint(camera.position)) {
      if (freeLook) {   // the view's pivot is the camera: move it as one
        const before = camera.position.clone();
        camera.position.clamp(bounds.min, bounds.max);
        controls.target.add(camera.position).sub(before);
      } else {
        camera.position.clamp(bounds.min, bounds.max);
        camera.lookAt(controls.target);
      }
    }
    // Never through the floor, nor up into the table from underneath.
    let floor = 0.1;
    if (!freeLook && current && !current.machine.floor && camera.position.y < TABLE_TOP) {
      const tb = new THREE.Box3().setFromObject(current.table);
      if (camera.position.x > tb.min.x && camera.position.x < tb.max.x && camera.position.z > tb.min.z && camera.position.z < tb.max.z) floor = TABLE_TOP + 0.03;
    }
    if (camera.position.y < floor) {
      if (freeLook) controls.target.y += floor - camera.position.y;
      camera.position.y = floor;
      if (!freeLook) camera.lookAt(controls.target);
    }
  }
  current?.rig?.update(dt);
  current?.drive?.update(dt);
  current?.ioDoor?.update(dt);
  current?.cover?.update(dt);
  current?.floppies?.update(dt);
  // A teletype console: run its machine, then the printer; draw at full rate while it prints.
  if (current?.teletype) {
    current.intellec?.step(dt);
    if (current.teletype.step(Math.min(dt, 0.5))) wake();
  }
  // The hover button shows while the keyboard is not the 33's, and not mid-fly.
  current?.ttyHover?.update(current.teletype!.hoverPoint(), !current.ttyKeys?.active && !tween);
  if (!tween) for (const c of current?.cables ?? []) c.update(dt);
  accessories.update(dt);
  // The lights are static: fixed to the machine's home view, whatever the camera does (orbit, pan, free look).
  // They hold still through the slide between machines, then ease across to the new machine's spot.
  if (current && !lightInit) { lightAt.copy(current.home.target); lightInit = true; }
  else if (current && !switching) {
    const goal = current.home.target;
    if (lightAt.distanceToSquared(goal) < 1e-8) lightAt.copy(goal); else lightAt.lerp(goal, 1 - Math.exp(-dt * 8));
  }
  const lightYaw = 0;
  key.target.position.copy(lightAt).add(placeLight(KEY_AIM, lightYaw));
  key.position.copy(lightAt).add(placeLight(KEY_OFFSET, lightYaw));
  for (const [l, o] of [[fill, FILL_OFFSET], [rim, RIM_OFFSET]] as const) {
    l.target.position.copy(lightAt);
    l.position.copy(lightAt).add(placeLight(o, lightYaw));
  }
  bulb.position.copy(key.position);
  // The light and models are static apart from the arm, the desk mouse, keys and cables, and the fly
  // between machines, so the shadow map only needs redrawing when one of those moves.
  const rig = current?.rig;
  const pose = `${environment?.def.id} ${current?.machine.id} ${tween ? now : ''} ${key.target.position.toArray()} ${lightYaw} ${rig ? JSON.stringify(rig.getPose()) : ''} ${current?.phone?.version ?? current?.body?.version ?? ''} ${current?.deskMouse?.pose ?? ''} ${current?.cables.map((c) => c.version).join(',') ?? ''} ${current?.deskKeyboard?.version ?? ''} ${current?.drive?.version ?? ''} ${current?.ioDoor?.version ?? ''} ${current?.cover?.version ?? ''} ${current?.floppies?.version ?? ''} ${current?.phone?.version ?? ''} ${accessories.version}`;
  let changed = false;
  if (pose !== shadowPose) { shadowPose = pose; renderer.shadowMap.needsUpdate = true; changed = true; }
  if (current?.probe && !tween) {
    const p = `${rig ? JSON.stringify(rig.getPose()) : ''} ${current.phone?.version ?? current.body?.version ?? ''}`;   // the arm moved, or the phone did
    if (p !== probePose) { probePose = p; if (reflectionsLive) probeDirty = true; }
    if (probeDirty && now - lastProbe >= PROBE_MS) { probeDirty = false; lastProbe = now; current.probe.update(); changed = true; }
  }
  screenDt += dt;
  const draw = !renderMode.onDemand || changed || viewChange() > 0 || !!tween || renderer.shadowMap.needsUpdate || isAwake(now)
    || screenAnimating() || now - lastRender >= IDLE_MS;
  if (!draw) return;
  // Graphics > Frame rate cap. Draws land on display ticks, so a cap that is no divisor of the refresh rate (90 on 120 Hz)
  // is kept by schedule, not by gap since the last draw: that rounds 90 up to the next tick (60). A draw is due every
  // frameCapMs on average (3 of every 4 ticks at 90 on 120 Hz); a tick a little early still counts, for timestamp jitter.
  if (frameCapMs) {
    if (now < capDue - 1.5) return;
    capDue = now - capDue > frameCapMs ? now + frameCapMs : capDue + frameCapMs;
  }
  stepScreen(screenDt);
  current?.tvLight?.update(screenDt, tvLightStrength);
  screenDt = 0;
  frameTiming.begin();
  if (post.active) post.render(scene, camera); else renderer.render(scene, camera);
  frameTiming.end();
  lastRender = now;
  renderMode.renders++;
  drewLastTick = true;
  lastDrawCpu = performance.now() - loopStart;
  if (frameTiming.on) { frameTiming.cpuSum += lastDrawCpu; frameTiming.cpuN++; }
  if (frameTiming.on || autoGfx?.enabled) frameTiming.poll();
});

// Hooks for console smoke tests. machine/rig/power/vm/capture follow the machine on show.
const imac: Record<string, unknown> = {
  autoGfx, setScreenSource, markScreenDirty, setCrt, restartWarmUp, powerOffScreen, resetView, scene, camera, controls, renderer, post, setRoomEnv, startVm,
  Raycaster: THREE.Raycaster, Vector2: THREE.Vector2, Box3: THREE.Box3,   // for the desktop self test's hit probes and clicks
  switchTo: (id: string) => { const m = MACHINES.find((x) => x.id === id); if (m) void switchTo(m); },
  machine: initial, vms: { IMAC_G4_OSX, IMAC_G3_OS9, PC_P166_WIN95 }, accessories, renderMode,
  // The custom PC on the table: imac.pcBuild.setPart('gpu', null), .setMonitor('panasonic'), .currentBuild(), .listPcs(), .setName('draft', 'My PC'), .save(), .picker.open(), .setup.open().
  pcBuild: { setPart, setMonitor, currentBuild, listPcs, setName, draftMissing, save: () => saveCurrentDraft(), remove: () => deleteCurrentPc(), setup: pcSetup },
};
Object.defineProperty(imac, 'stage', { get: () => current });
(window as any).imac = imac;
// Accessories without the pointer: __accessories.spawn('pkg:windows-31-box'[, {hand: true}]), .pick(name), .drop(x, z), .step(),
// .packAway(), .state(), .advance(s) (accessories.ts accessoryHooks).
(window as any).__accessories = accessoryHooks(accessories);
