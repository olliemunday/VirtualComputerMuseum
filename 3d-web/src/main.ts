import * as THREE from 'three';
import { keySound } from './key-sound';
import glbVersions from './glb-versions.gen';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { frostParts, clearGlossParts, glassParts, glossEnvironment } from './frost';
import { polishMetals, studioEnvironment, REFLECTION_LAYER, type MirrorProbe } from './metal';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { initScreen, setScreenSource, markScreenDirty, clearScreen, setCrt, stepScreen, restartWarmUp, armWarmUp } from './screen';
import { computeView, computeModelView, type View } from './camera';
import { initRig, type Rig } from './rig';
import { startVm, eraseSavedDisk, savedDiskBytes, type Vm } from './vm/host';
import { IMAC_G3_OS9, IMAC_G4_OSX, PC_P166_WIN95 } from './vms';
import { MACHINES, machineFromUrl, type CableSpec, type Machine, type ModelKeyboard, type ModelMouse, type Peripherals } from './machines';
import { initCapture, type Capture } from './capture';
import { initPower, type Power } from './power';
import { initPhone, type Phone } from './phone';
import { initGameCube, pickDisc, captureGameCubeKeys, type GameCube } from './gamecube';
import { initSwitcher } from './switcher';
import { initLanding } from './landing';
import { initDeskMouse, type DeskMouse } from './desk-mouse';
import { initDeskKeyboard, type DeskKeyboard } from './desk-keyboard';
import { doorFrame, initIoDoor, type IoDoor } from './io-door';
import { initCable, type Cable } from './cable';
import { initOpticalDrive, type OpticalDrive } from './optical-drive';
import { initSlideDrive } from './slide-drive';
import { initHingedLid } from './hinged-lid';
import { initCaseCover, type CaseCover } from './case-cover';
import { initPlaystationPanel, type PlaystationPanel } from './playstation-panel';
import { chooseBios, defaultBios, forgetKeptBios, showBiosNotice } from './bios-picker';
import { choosePsp, defaultPsp, storeNandFiles } from './psp-picker';
import { ENVIRONMENTS, TABLE_TOP, environmentFromUrl, type Environment, type EnvironmentInstance } from './environments';
import { initEnvironmentPicker } from './environment-picker';
import { initTheme, setTheme, getTheme } from './theme';
import { initLiquidGlass } from './liquid-glass';
import { EXHIBITS } from './exhibits';
import { createPlacard, type Placard } from './placard';
import { openExhibitCard, closeExhibitCard, isExhibitCardOpen, exhibitCardCover } from './exhibit-card';
import { initAccessories, accessoryHooks } from './accessories';
import { initAccessoriesMenu } from './accessories-menu';
import { assembleTower, type Tower } from './pc-build/assemble';
import { initFloppyDrives, type FloppyDrives } from './pc-build/floppy-drive';
import { buildMode, currentBuild, onBuildChanged, markApplied, setMode, onDiskChanged, setDiskInDrive, type BuildMode } from './pc-build/state';
import { makeBuildVm, type BuildVm } from './pc-build/vm';
import { floppyFileName } from './pc-build/floppy-images';
import { initPcPicker, setPart } from './pc-build/picker';

initTheme();
initLiquidGlass();
const canvas = document.getElementById('scene') as HTMLCanvasElement;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.shadowMap.autoUpdate = false; // redrawn only when the pose changes (see the animation loop)

const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
// Lighting: a dim room with one warm lamp over the table. The environment only fills in the
// shadows and gives the plastics their reflections; the spotlight does the lighting, so light pools
// around the machine and falls off across the table.
scene.environmentIntensity = 0.3;
// Polished metal reflects a high-contrast photo studio instead, at full strength (metal.ts).
const metalEnv = studioEnvironment(pmrem);
const glossEnv = glossEnvironment(pmrem);
const sharedTextures = new Set<THREE.Texture>([metalEnv, glossEnv]);   // kept when a machine is disposed

// The backdrop and floor belong to the environment (environments.ts; see "Environments" below).

// The lamp: a warm spotlight above, in front and to the left, aimed at the machine. It (and its
// shadow) follows the camera's target, so each machine is lit the same way, including while the
// camera travels between them.
const KEY_OFFSET = new THREE.Vector3(-0.65, 1.55, 1.0);
const key = new THREE.SpotLight(0xffe8cc, 12, 0, 0.42, 1, 2);   // cone ~1 m across on the table, soft edge
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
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
const fill = new THREE.DirectionalLight(0xbcd0ff, 0.35);
const FILL_OFFSET = new THREE.Vector3(1.4, 0.8, 0.9);
scene.add(fill, fill.target);
// Rim light from behind, picking out the edges of the shells against the backdrop.
const rim = new THREE.DirectionalLight(0xfff4e8, 0.9);
const RIM_OFFSET = new THREE.Vector3(0.5, 1.2, -1.6);
scene.add(rim, rim.target);

const camera = new THREE.PerspectiveCamera(30, 1, 0.05, 50);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
// Pan with Shift + drag (OrbitControls also takes Ctrl/Cmd + drag, and two fingers on touch).
// Right-drag stays free for tilting the display (rig.ts), so it does not pan.
controls.enablePan = true;
controls.mouseButtons.RIGHT = null as unknown as THREE.MOUSE;
/** How far panning may move the view's centre from the home view's, metres. */
const PAN_LIMIT = { x: 1.2, down: 0.4, up: 1.0, z: 1.2 };

/** Keep the view's centre within PAN_LIMIT of `home` (moving the camera with it, so it does not turn). */
function limitPan(home: THREE.Vector3) {
  const t = controls.target;
  const x = THREE.MathUtils.clamp(t.x, home.x - PAN_LIMIT.x, home.x + PAN_LIMIT.x);
  const y = THREE.MathUtils.clamp(t.y, home.y - PAN_LIMIT.down, home.y + PAN_LIMIT.up);
  const z = THREE.MathUtils.clamp(t.z, home.z - PAN_LIMIT.z, home.z + PAN_LIMIT.z);
  if (x === t.x && y === t.y && z === t.z) return;
  camera.position.x += x - t.x; camera.position.y += y - t.y; camera.position.z += z - t.z;
  t.set(x, y, z);
}
// After every move of the controls (not during the fly between machines, which drives the camera itself).
controls.addEventListener('change', () => { if (current && !tween) limitPan(current.home.target); });

function resize() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return; // pane hidden/collapsed: avoid zero-size framebuffers
  renderer.setSize(w, h, false);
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
  /** A custom PC tower assembled from part models (machine.build in Custom mode; src/pc-build/assemble.ts). */
  tower?: Tower;
  /** Which mode the tower was mounted in (Stock: machine.model; Custom: the assembled tower). */
  towerMode?: BuildMode;
  /** The custom tower's floppy drives: eject buttons and LEDs. */
  floppies?: FloppyDrives;
  /** The running custom PC's generated VM (Custom mode), for live floppy swaps. */
  buildVm?: BuildVm;
  vm?: Vm;
  capture?: Capture;
  phone?: Phone;
  /** The GameCube's emulator (src/gamecube.ts) and its keyboard capture. */
  gamecube?: GameCube;
  gamecubeKeys?: ReturnType<typeof captureGameCubeKeys>;
  /** The museum placard beside the machine (src/placard.ts), for a machine with an exhibit, and its pointer handling. */
  placard?: Placard;
  placardInput?: { dispose(): void };
};

let current: Stage | null = null;
/** The iPhone's physics option (off by default; the Options menu). */
let phonePhysics = false;
/** Whether the museum placards are shown (the Options menu; remembered). */
let showPlacards = true;
try { showPlacards = localStorage.getItem('imac-placards-off') !== '1'; } catch { /* storage unavailable */ }
const query = new URLSearchParams(location.search);
const loader = new GLTFLoader();
// Draco-compressed models: the decoder is copied from three into public/draco/ (served locally, no CDN).
const draco = new DRACOLoader().setDecoderPath(import.meta.env.BASE_URL + 'draco/');
loader.setDRACOLoader(draco);

// ?v=<content hash> lets the server mark the model cacheable forever; it changes whenever the file does.
function modelUrl(file: string): string {
  const v = glbVersions[file];
  return import.meta.env.BASE_URL + file + (v ? `?v=${v}` : '');
}

function loadGlb(file: string, onProgress?: (p: number) => void): Promise<THREE.Object3D> {
  return new Promise((resolve, reject) => loader.load(modelUrl(file),
    (gltf) => resolve(gltf.scene),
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

/** Assembled custom towers by their root (loadModel -> activate). */
const towers = new WeakMap<THREE.Object3D, Tower>();

type Loaded = { model: THREE.Object3D; peripherals: THREE.Object3D | null; monitor: THREE.Object3D | null; speaker: THREE.Object3D | null; puck: THREE.Object3D | null };

/** Load a machine's model and its keyboard and mouse; progress counts both downloads. */
async function loadModel(machine: Machine, onProgress?: (p: number) => void): Promise<Loaded> {
  const files = [machine.model, machine.peripherals?.model, machine.monitor?.model, machine.speakers?.model, machine.speakers?.puck.model].filter((f): f is string => !!f);
  const parts = files.map(() => 0);
  const report = () => onProgress?.(parts.reduce((a, b) => a + b, 0) / parts.length);
  // A custom PC tower (Custom mode): the tower is assembled from part models instead of machine.model.
  const custom = machine.build && buildMode() === 'custom';
  const [model, ...rest] = await Promise.all(files.map((f, i) => i === 0 && custom
    ? assembleTower(currentBuild(), (file) => loadGlb(file)).then((t) => { parts[0] = 1; report(); towers.set(t.root, t); return t.root; })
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
  table.position.set(at.x, 0, at.z);
  scene.add(table);
  model.scale.setScalar(machine.scale);
  model.traverse((o) => {
    const m = o as THREE.Mesh;
    if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; }
  });
  model.updateMatrixWorld(true);
  const radius = new THREE.Box3().setFromObject(model).getSize(new THREE.Vector3()).length() / 2;
  // What is placed (centred, and set against its monitor): the whole model, or all but its mouse.
  const box = machine.modelMouse?.outsideFrame ? boxWithout(model, model.getObjectByName(machine.modelMouse.mouse)) : new THREE.Box3().setFromObject(model);
  const centre = box.getCenter(new THREE.Vector3());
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
    if (machine.monitor.behind) {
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
  model.position.set(machineX - centre.x, TABLE.top - box.min.y, machineZ - centre.z);
  scene.add(model);
  model.updateMatrixWorld(true);
  if (machine.videoLead && monitor) addVideoLead(machine.videoLead, model, monitor);
  if (peripherals && machine.peripherals) {
    placePeripherals(peripherals, machine.peripherals, model);
    clearGlossParts(peripherals, ['Emac_G4_mouse_shell'], glossEnv);
  }
  const speakers = speaker && machine.speakers ? placeSpeakers(speaker, machine.speakers.gap, machine.speakers.toeIn ?? 0, model) : [];
  let puck: THREE.Object3D | null = null;
  if (puckModel && machine.speakers && speakers.length) puck = placePuck(puckModel, machine.speakers.puck.port, model);

  if (machine.glass) glassParts(model, machine.glass.names, scene.environment!, machine.glass);
  if (machine.frosted) frostParts(model, machine.frosted.names, machine.frosted);
  const probe = machine.metals ? polishMetals(model, machine.metals, metalEnv, { renderer, scene, background: metalEnv }) : null;
  const screenRoot = machine.screenOn === 'monitor' && monitor ? monitor : model;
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
  let mouseCable: Cable | null = null;
  const spec = machine.peripherals;
  if (peripherals && spec) {
    for (const c of spec.cables ?? []) {
      const cable = connectCable(c, spec, peripherals, model, table, speakers, puck);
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
        exitPoint: grommet.pos, exitDir: grommet.dir, plug: 'none', direct: true,
      }));
    }
    const port = findPort(model, machine.speakers.puck.port);
    if (port) cable(initCable(scene, puck, port, table, blockers, model, {
      mouth: findMouth(model, machine.speakers.puck.port), exitPoint: new THREE.Vector3(pc.x, y, pb.max.z), exitDir: dir(0, 1), plug: 'jack', direct: true,
    }));
  }
  for (const c of cables) c.avoid(cables);
  const placard = placePlacard(machine, [model, peripherals, monitor, ...speakers, puck], table, home);
  return { machine, model, table, peripherals, monitor, speakers, puck, cables, mouseCable, placard, modelMouse: modelMouse ? { mouse: modelMouse.mouse, blockers: modelMouse.blockers, body: modelMouse.body, buttons: modelMouse.buttons } : undefined,
    modelKeyboard: modelKeyboard && machine.modelKeyboard ? { keyboard: modelKeyboard.keyboard, body: machine.modelKeyboard.body.map((n) => model.getObjectByName(n)).filter((o): o is THREE.Object3D => !!o) } : undefined, screen, home, radius, probe };
}

/**
 * The machine's museum placard (src/placard.ts), if it has an exhibit, standing on the table where it can be
 * read from the home view without hiding the machine. It is scaled to the machine (a small card beside a
 * phone, full size beside a desktop) and tried in a few spots, best first; the first that is wholly in the
 * home view and covers little of the machine wins, else the least bad. The spots favour the left, because
 * the desk mouse sits on the right, where the visitor's hand is:
 *  1. beside the front-left corner of everything mounted for it (machine, keyboard and mouse, monitor, speakers);
 *  2. in front of the left-hand end;
 *  3. on the table seen towards the left of the view: low down (in the foreground) first, then higher up
 *     (beside or behind a small machine seen from close by);
 *  4. the same on the right, as a last resort.
 * "Covers little" is judged per part, so it does not hide a speaker either.
 * A spot where it would stand in a part (the keyboard, a speaker) is skipped. It is turned towards the home
 * view (up to 15°). The exhibit's `placard` nudges the result.
 */
function placePlacard(machine: Machine, parts: (THREE.Object3D | null)[], table: THREE.Object3D, home: View): Placard | undefined {
  const exhibit = EXHIBITS[machine.id];
  if (!exhibit) return undefined;
  const placard = createPlacard(exhibit, machine, renderer.capabilities.getMaxAnisotropy());
  const o = placard.object;
  const group = new THREE.Box3();   // everything mounted
  for (const p of parts) if (p) group.expandByObject(p);
  table.updateMatrixWorld(true);
  const tb = new THREE.Box3().setFromObject(table);
  // Scaled to the machine: full size once it is ~45 cm in its larger dimension, down to 55% for a phone.
  const gs = group.getSize(new THREE.Vector3());
  // (If nowhere suits it at that size, it tries again a quarter smaller.)
  const k0 = exhibit.placard?.scale ?? THREE.MathUtils.clamp(Math.max(gs.x, gs.y) / 0.45, 0.55, 1);
  const EDGE = 0.04;   // metres clear of the table's edges

  // The home view, to judge each spot by.
  const eye = camera.clone();
  eye.position.copy(home.position); eye.lookAt(home.target); eye.updateMatrixWorld(true);
  const rect = (b: THREE.Box3) => {   // a box's outline on screen (normalised coordinates)
    const r = new THREE.Box2();
    for (let i = 0; i < 8; i++) {
      const v = new THREE.Vector3(i & 1 ? b.max.x : b.min.x, i & 2 ? b.max.y : b.min.y, i & 4 ? b.max.z : b.min.z).project(eye);
      r.expandByPoint(new THREE.Vector2(v.x, v.y));
    }
    return r;
  };
  const area = (r: THREE.Box2) => { const d = r.getSize(new THREE.Vector2()); return d.x * d.y; };
  // What must not be hidden: each part's outline (the machine, the monitor, a speaker...).
  // (Only one nearer the camera than the placard: a placard behind a part hides nothing of it.)
  const outlines = parts.filter((p): p is THREE.Object3D => !!p).map((p) => {
    const b = new THREE.Box3().setFromObject(p);
    return { r: rect(b), far: eye.position.distanceTo(b.getCenter(new THREE.Vector3())) };
  });
  // Where a point of the screen falls on the table top.
  const onTable = (nx: number, ny: number) => {
    const ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2(nx, ny), eye);
    const t = (TABLE.top - ray.ray.origin.y) / ray.ray.direction.y;
    return t > 0 ? ray.ray.at(t, new THREE.Vector3()) : null;
  };
  // What it must not stand in: every part's meshes, a little enlarged (the keyboard, the mouse, a speaker...).
  const solids: THREE.Box3[] = [];
  for (const p of parts) p?.traverse((m) => { if ((m as THREE.Mesh).isMesh) solids.push(new THREE.Box3().setFromObject(m).expandByScalar(0.01)); });
  // Judged by: inside the view with a margin (and above the switcher at the bottom), covering at most 8% of any
  // part, and big enough on screen to read.
  const VIEW = new THREE.Box2(new THREE.Vector2(-0.94, -0.72), new THREE.Vector2(0.94, 0.9));
  let best: { name: string; k: number; x: number; z: number; yaw: number; bad: number } | null = null;
  for (const k of [k0, k0 * 0.75]) {
    o.scale.setScalar(k);
    const hx = placard.halfSize.x * k, hz = placard.halfSize.z * k;
    const MARGIN = 0.06 * k;   // clear of the machine
    const spots: [string, number, number][] = [
      ['beside', group.min.x - MARGIN - hx, group.max.z - hz],
      ['front', group.min.x + hx, group.max.z + MARGIN + hz],
    ];
    // The table seen towards the left of the view (then the right): low down first (the foreground), then higher up.
    for (const nx of [-0.62, -0.8, 0.62, 0.8]) for (const ny of [-0.45, -0.3, -0.58, -0.15, 0]) {
      const p = onTable(nx, ny);
      if (p) spots.push([`table ${nx < 0 ? 'left' : 'right'} ${nx}, ${ny}`, p.x, p.z]);
    }
    for (const [name, sx, sz] of spots) {
      const x = THREE.MathUtils.clamp(sx, tb.min.x + EDGE + hx, tb.max.x - EDGE - hx);
      const z = THREE.MathUtils.clamp(sz, tb.min.z + EDGE + hz, tb.max.z - EDGE - hz);
      const yaw = THREE.MathUtils.clamp(Math.atan2(home.position.x - x, home.position.z - z), -Math.PI / 12, Math.PI / 12);
      o.position.set(x, TABLE.top, z); o.rotation.y = yaw; o.updateMatrixWorld(true);
      const ob = new THREE.Box3().setFromObject(o);
      if (solids.some((b) => b.intersectsBox(ob))) continue;
      const r = rect(ob);
      const out = new THREE.Vector2().subVectors(r.max, VIEW.max).max(new THREE.Vector2()).length() + new THREE.Vector2().subVectors(VIEW.min, r.min).max(new THREE.Vector2()).length();
      let covered = 0;   // the most of any one part it covers
      const near = eye.position.distanceTo(ob.getCenter(new THREE.Vector3()));
      for (const ol of outlines) {
        if (ol.far < near) continue;
        const lap = r.clone().intersect(ol.r);
        if (!lap.isEmpty()) covered = Math.max(covered, area(lap) / Math.max(1e-6, area(ol.r)));
      }
      const small = Math.max(0, 0.22 - (r.max.x - r.min.x)) * 2;   // too far off to read
      const bad = out + Math.max(0, covered - 0.08) * 4 + small + (k < k0 ? 0.02 : 0);   // full size preferred
      if (!best || bad < best.bad) best = { name, k, x, z, yaw, bad };
      if (bad === 0) break;
    }
    if (best && best.bad <= 0.02) break;
  }
  best ??= { name: 'beside', k: k0, x: group.min.x - placard.halfSize.x * k0, z: group.max.z, yaw: Math.PI / 12, bad: Infinity };   // (nowhere free: unlikely)
  o.scale.setScalar(best.k);
  o.position.set(best.x, TABLE.top, best.z);
  o.rotation.y = best.yaw;
  o.userData.spot = `${best.name} @ ${best.k.toFixed(2)}`;   // which spot won, and the scale (for checking from the console: imac.stage.placard.object.userData)
  if (exhibit.placard?.offset) o.position.add(new THREE.Vector3(...exhibit.placard.offset));
  if (exhibit.placard?.yaw) o.rotation.y += THREE.MathUtils.degToRad(exhibit.placard.yaw);
  o.visible = showPlacards;
  scene.add(o);
  o.updateMatrixWorld(true);
  return placard;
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
    target, plug: m.plugKind ?? 'none', plugColor: m.plugColor, upright: m.plugUpright, length: m.length, exitHeight: m.exitHeight, exitAlong: m.exitAlong, side: m.side,
    radius: m.radius, material, baseParts: cableBody, outwardFaces: true, box: m.boxBody, nodes: m.nodes,
  });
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
  const keyboard = find(k.keyboard);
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
  const cable = initCable(scene, keyboard, null, table, speakers.concat(puck ? [puck] : []), model, {
    target: { pos: join.clone().addScaledVector(leave, -0.002), normal: leave }, plug: 'none', exitHeight: k.exitHeight, exitAlong: k.exitAlong, side: k.side,
    radius, material, baseParts: body, outwardFaces: true,
  });
  return { keyboard, cable };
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
function connectCable(c: CableSpec, spec: Peripherals, kit: THREE.Object3D, model: THREE.Object3D, table: THREE.Object3D, speakers: THREE.Object3D[], puck: THREE.Object3D | null): Cable | null {
  const from = kit.getObjectByName(c.from);
  const port = findPort(model, c.port);
  if (!from || !port) { console.warn(`Cable: "${c.from}" or "${c.port}" not found`); return null; }
  const blockers = (spec.blockers ?? []).map((n) => kit.getObjectByName(n)).filter((o): o is THREE.Object3D => !!o).concat(speakers, puck ? [puck] : []);
  return initCable(scene, from, port, table, blockers, model, { exitAlong: c.exitAlong, exitHeight: c.exitHeight, side: c.side, mouth: findMouth(model, c.port) });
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
}

/**
 * Guest pixels per metre the desk mouse travels, both ways: dragging it moves the Mac's pointer,
 * and pointer movement sent to the Mac moves it. 8000: 13 cm across a 1024-pixel screen.
 */
const MOUSE_PX_PER_M = 8000;

/** Make a mounted machine usable: arm, power button, orbit limits. */
function activate(stage: Stage) {
  const { machine, model, screen } = stage;
  // Accessories can be put on its table now (accessories.ts).
  accessories.bind({ table: stage.table, home: stage.home, parts: () => stageParts(stage) });
  if (machine.rig) stage.rig = initRig(model, camera, canvas, controls);
  // The DVD drive's tray: the VM opens and closes it. Clicking it while it is out pushes it back in
  // (through the VM's drive while the Mac is running; by hand while it is off).
  // (The PlayStation and the Dreamcast have a hand-operated lid instead: the eject button pops it open.)
  const pushTray = () => {
    const vm = stage.vm;
    if (vm && vm.status !== 'stopped' && vm.status !== 'error') vm.cdromCloseTray();
    else drive?.setOpen(false);
  };
  const vmRunning = () => !!stage.vm && stage.vm.status === 'running';
  const drive = stage.drive = machine.lid ? initHingedLid(model, machine.lid, camera, canvas)
    : machine.slideDrive ? initSlideDrive(model, machine.slideDrive, camera, canvas, pushTray, () => stage.vm?.cdromEject(), vmRunning)
    : initOpticalDrive(model, camera, canvas, pushTray);
  probeDirty = true;   // the machine has arrived where it will stay: take its reflections
  // A hinged door over the ports (the iMac G3's): click or drag it.
  const doorSpec = machine.ioDoor, doorMesh = doorSpec ? model.getObjectByName(doorSpec.door) as THREE.Mesh | undefined : undefined;
  if (doorSpec && doorMesh) {
    const occluders = (doorSpec.occluders ?? []).map((n) => model.getObjectByName(n)).filter((o): o is THREE.Object3D => !!o);
    stage.ioDoor = initIoDoor(doorMesh, new THREE.Vector3(...(doorSpec.out ?? [1, 0, 0])), doorSpec.maxDegrees ?? 100, occluders, camera, canvas);
  }
  // A case cover that comes off (the PC tower's): click it. The monitor beside it takes clicks in front of it.
  if (machine.cover) stage.cover = initCaseCover(model, machine.cover, stage.monitor ? [stage.monitor] : [], camera, canvas, () => { probeDirty = true; });
  // A custom PC tower: parts swapped by the picker redraw shadows and reflections; its floppy drives' eject buttons
  // eject the disk while the VM runs.
  stage.towerMode = machine.build ? buildMode() : undefined;
  const tower = stage.tower = towers.get(model);
  if (tower) {
    tower.onChange(() => { shadowPose = ''; probeDirty = true; });
    stage.floppies = initFloppyDrives(tower, camera, canvas, (d) => {
      if (stage.vm && stage.vm.status === 'running') { stage.vm.floppyEject(d); setDiskInDrive(d, null); }
    });
  }
  // The placard: click it to read the exhibit. (Here, before the early returns below, so display-only machines get it too.)
  if (stage.placard) stage.placardInput = initPlacardInput(stage, stage.placard);

  const dist = stage.home.position.distanceTo(stage.home.target);
  controls.minDistance = dist * 0.3;
  // The near plane follows the closest the controls allow, so a small exhibit (a chip) is not clipped close up.
  camera.near = THREE.MathUtils.clamp(controls.minDistance * 0.5, 0.005, 0.05);
  camera.updateProjectionMatrix();
  controls.maxDistance = dist * 6;   // well back: the table, and a good part of the room
  controls.minPolarAngle = THREE.MathUtils.degToRad(5);
  controls.maxPolarAngle = THREE.MathUtils.degToRad(120);   // can look up from below the desk; the floor stops it (below)
  // Azimuth is left unlimited so the machine can be orbited a full 360°.
  controls.enabled = true;
  controls.update();

  // A machine that is only shown has no power button or VM yet: nothing more to wire up. (The Macintosh
  // 128K's screen, power rocker and CRT are set up in machines.ts, but come alive once its `vm` is linked.)
  const vmDef = machine.vmOptions?.find((v) => v.id === query.get('vm')) ?? machine.vm;
  if (machine.phone && screen) {
    stage.phone = initPhone(model, screen, camera, canvas, { table: new THREE.Box3().setFromObject(stage.table), room: () => environment?.instance.cameraBounds });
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
  if (!vmDef || !screen) {
    Object.assign(imac, { machine, rig: undefined, drive, power: undefined, deskMouse: undefined, deskKeyboard: undefined, vm: undefined, capture: undefined });
    return;
  }

  // The PlayStation's LED (dark until it is switched on) and reset button (resets it while it runs); the Dreamcast's
  // LED (its model has no reset button).
  const panel = stage.panel = machine.id === 'playstation' || machine.id === 'dreamcast' ? initPlaystationPanel(model, camera, canvas, () => {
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
    if (machine.build && buildMode() === 'custom') {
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
    if (machine.build) { markApplied(true); setTimeout(() => pcPicker.refresh()); }
    stage.buildVm = custom;
    const present = [false, false];
    const vm = stage.vm = startVm(custom?.def ?? vmDef, {
      extraFiles: custom ? { ...custom.extraFiles, ...extraFiles } : extraFiles,
      extraDisks: custom?.extraDisks,
      // The custom tower's drive LEDs follow the motors; a disk the guest (or the button) ejected leaves the picker.
      onFloppy: custom ? (d, st) => {
        stage.floppies?.setLed(d, st.motor);
        if (present[d] && !st.present) setDiskInDrive(d, null);
        present[d] = st.present;
      } : undefined,
      onNote,
      // ?vm_args=... appends emulator arguments (space separated); ?vm_debug_audio logs the sound buffer level.
      extraArgs: [...args, ...(query.get('vm_args')?.split(' ').filter(Boolean) ?? [])],
      onFiles,
      debugAudio: query.has('vm_debug_audio'),
      // Disk changes are saved in the browser; ?vm_no_save keeps them in memory (lost on reload).
      saveDisks: !query.has('vm_no_save'),
      onDiskStatus: (d) => { if (!d.saving) console.warn(`${vmDef.name}: disk changes not saved (${d.note})`); },
      onError: (message) => console.error('VM error:', message),
      onCdromTray: (open) => drive?.setOpen(open),
      // Shut down from the Mac: back to off, ready for the power button again.
      onExit: () => {
        capture.dispose();
        stage.vm = stage.capture = undefined;
        clearScreen();
        panel?.setLed(false);
        if (machine.build) { markApplied(false); stage.buildVm = undefined; pcPicker.refresh(); }
        power.off();
      },
    });
    // Click the screen to send mouse and keyboard to the VM; Esc releases them.
    // While captured, the desk mouse follows the hand: guest pixels back to metres on the table
    // (screen right = +x, screen down = towards the front of the table, +z).
    const capture = stage.capture = initCapture(canvas, camera, screen, vm,
      (dx, dy) => stage.deskMouse?.nudge(dx / MOUSE_PX_PER_M, dy / MOUSE_PX_PER_M),
      // ...and typing moves the desk keyboard's keys.
      (down, code) => stage.deskKeyboard?.show(code, down));
    Object.assign(imac, { vm, capture });
  };
  const power = stage.power = initPower(model, machine.powerParts, camera, canvas, onPower, machine.power, () => {
    // The switch was flicked down while running: pull the plug. No shutdown, the machine just stops.
    stage.capture?.dispose();
    stage.vm?.stop();
    stage.vm = stage.capture = undefined;
    Object.assign(imac, { vm: undefined, capture: undefined });
    clearScreen();
    panel?.setLed(false);
    if (machine.build) { markApplied(false); stage.buildVm = undefined; pcPicker.refresh(); }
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
        const vm = stage.vm;
        if (!vm || vm.status !== 'running' || stage.capture?.active) return;
        const button = own?.buttons[i]?.button ?? 0;
        vm.mouseButton(true, button);
        setTimeout(() => vm.mouseButton(false, button), 60);
      },
      buttons: own?.buttons.map((b) => b.part),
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
      // The eject key works the DVD drive even while the screen has the keyboard.
      if (code === 'Eject' || !stage.capture?.active) vm.key(down, code);
    }, machine.modelKeyboard?.keys);
  }
  Object.assign(imac, { machine, rig: stage.rig, drive, power, deskMouse: stage.deskMouse, deskKeyboard: stage.deskKeyboard, vm: undefined, capture: undefined });
}

/** Turn the machine off and stop listening to it. It stays in the scene. */
function deactivate(stage: Stage) {
  accessories.unbind();   // accessories go with the machine (the next one arrives on the same table)
  stage.capture?.dispose();
  stage.vm?.stop();
  stage.phone?.dispose();
  stage.phone = undefined;
  stage.gamecubeKeys?.dispose();
  stage.gamecube?.stop();
  stage.gamecube = stage.gamecubeKeys = undefined;
  stage.power?.dispose();
  stage.rig?.dispose();
  stage.deskMouse?.dispose();
  stage.deskKeyboard?.releaseAll();
  stage.deskKeyboard?.dispose();
  stage.drive?.dispose();
  stage.ioDoor?.dispose();
  stage.cover?.dispose();
  stage.floppies?.dispose();
  stage.floppies = undefined;
  stage.panel?.dispose();
  stage.placardInput?.dispose();
  stage.placardInput = undefined;
  endReading(false);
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
  camera.position.copy(current.home.position);
  controls.target.copy(current.home.target);
  controls.update();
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
    ...(stage.placard ? [stage.placard.object] : [])];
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
  if (switching) { wanted = machine; return; }
  const old = current;
  if (old.vm && old.vm.status !== 'stopped') {
    const ok = await switcher.confirm(`Switching turns off the ${old.machine.name}. Anything unsaved on it will be lost.`, `Turn Off & Switch`);
    if (!ok || current !== old) return;
  }
  switching = true;
  endReading(false);   // the card closes; the switch moves the camera itself
  const dir = Math.sign(MACHINES.indexOf(machine) - MACHINES.indexOf(old.machine)) || 1;
  switcher.setCurrent(machine, dir);
  if (opts.history !== 'none') {
    const url = new URL(location.href);
    url.searchParams.set('machine', machine.id);
    history.pushState({ machine: machine.id }, '', url);
  }

  // 1. Download the next machine completely, build it off to the side and warm up the GPU, all
  //    while the old one keeps running, so the slide itself has no work left to do.
  switcher.setProgress(0);
  let next: Stage;
  const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0).setY(0);
  if (right.lengthSq() < 1e-6) right.set(1, 0, 0);
  right.normalize();
  let slide = 0;
  try {
    const model = await loadModel(machine, (p) => switcher.setProgress(p * 0.8));
    next = mount(machine, model, old.table, new THREE.Vector3());
    // How far to go to be out of view: the visible half-width plus the machine, with plenty to spare.
    const hFov = 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * camera.aspect);
    const halfView = Math.tan(hFov / 2) * camera.position.distanceTo(controls.target);
    slide = Math.max(3, 2.5 * (halfView + Math.max(old.radius, next.radius)));   // well clear of the frame, even orbited or wide
    moveStage(next, right.clone().multiplyScalar(dir * slide));   // waits off-screen
    switcher.setProgress(0.9);
    await warmUp(next);
  } catch (e) {
    console.error(`Could not load ${machine.model}:`, e);
    switcher.setProgress(null);
    switcher.setCurrent(old.machine, -dir);
    switching = false;
    return;
  }
  switcher.setProgress(1);

  // 2. Slide: the old one leaves one way, the new one arrives from the other, the desk stays.
  deactivate(old);
  controls.enabled = false;
  const inVec = right.clone().multiplyScalar(dir * slide);    // where the new one waits
  const outVec = inVec.clone().negate();                      // where the old one goes
  let oldAt = 0, newAt = 1;                                   // fraction of the way along each path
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
      oldAt = o; newAt = n;
      const k = ease(u);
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

  // Arrived: drop the old machine; the table stays.
  old.probe?.dispose();
  disposeModel(old.model);
  if (old.peripherals) disposeModel(old.peripherals);
  if (old.monitor) disposeModel(old.monitor);
  for (const o of [...old.speakers, ...(old.puck ? [old.puck] : [])]) scene.remove(o);   // share the template's geometry
  for (const c of old.cables) c.dispose();
  old.placard?.dispose();
  current = next;
  activate(next);
  switcher.setProgress(null);
  switching = false;

  if (wanted && wanted !== machine) { const w = wanted; wanted = null; void switchTo(w); }
  wanted = null;
}

// ---- Exhibits: the placard beside the machine, and the card it opens -------------------------------

/** While the exhibit card is open after a fly to the placard: the view to go back to, and the zoom limit to restore. */
let reading: { from: View; minDistance: number } | null = null;
let flyId = 0;   // a newer fly (or a machine switch) makes an older one's `done` stale

/** Ease the camera to `to` (or jump, with reduced motion), then run `done`. Uses the same tween as the machine switch. */
function flyTo(to: View, done?: () => void) {
  const id = ++flyId;
  // Drop any orbit momentum first (as resetView does), so it does not carry on afterwards.
  controls.enableDamping = false; controls.update(); controls.enableDamping = true;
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
    return false;
  };
}

/**
 * The view for reading the placard: straight at its card, close enough to read, and shifted so the
 * placard sits beside the exhibit card rather than under it.
 */
function readingView(placard: Placard): View {
  const cover = exhibitCardCover();
  const view = computeModelView(placard.card, camera, [0, 0, 1], 0.05, 1.25 / (1 - cover.fraction * 0.6));
  const d = view.position.distanceTo(view.target);
  const vHalf = Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * d;
  const look = view.target.clone().sub(view.position).normalize();
  const right = new THREE.Vector3().crossVectors(look, camera.up).normalize();
  const up = new THREE.Vector3().crossVectors(right, look);
  // Move the view's centre towards the card by half of what the card covers, so the placard is centred in what is left.
  const shift = cover.side === 'right' ? right.multiplyScalar(cover.fraction * vHalf * camera.aspect) : up.multiplyScalar(-cover.fraction * vHalf);
  view.position.add(shift); view.target.add(shift);
  return view;
}

/** Open the current machine's exhibit card: fly to its placard first (when it is shown), then open it. */
function openExhibit() {
  const stage = current, exhibit = stage && EXHIBITS[stage.machine.id];
  if (!stage || !exhibit || switching || tween || isExhibitCardOpen()) return;
  const show = () => { if (current === stage && !switching) openExhibitCard(stage.machine, exhibit, () => endReading(true)); };
  const placard = stage.placard?.object.visible ? stage.placard : null;
  if (!placard) { show(); return; }
  const view = readingView(placard);
  reading = { from: { position: camera.position.clone(), target: controls.target.clone() }, minDistance: controls.minDistance };
  controls.minDistance = Math.min(controls.minDistance, view.position.distanceTo(view.target) * 0.8);   // or the controls would push it back out
  flyTo(view, show);
}

/** The card has closed (or must): fly back to the view before it opened, if `restore`. */
function endReading(restore: boolean) {
  const r = reading;
  reading = null;
  if (!restore) { flyId++; closeExhibitCard(); }   // (closing runs endReading(true) again, which now finds nothing to do)
  if (!r) return;
  if (restore && current) flyTo(r.from, () => { controls.minDistance = r.minDistance; });
  else controls.minDistance = r.minDistance;
}

/**
 * Hover and click on the placard: a pointer cursor and a soft highlight while over it; a click (a press and
 * release without dragging, so orbiting is untouched) opens the exhibit. While the card is open, a click
 * anywhere else on the scene closes it.
 */
function initPlacardInput(stage: Stage, placard: Placard): { dispose(): void } {
  const CLICK_MAX_MOVE = 5;   // px, as power.ts
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
  const occluders = stageParts(stage).filter((o) => o !== placard.object);
  const over = (e: PointerEvent): boolean => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const hit = placard.hitTest(ray);
    if (!hit) return false;
    const first = ray.intersectObjects(occluders, true)[0];   // not through the machine or a speaker
    return !first || first.distance > hit.distance;
  };
  const listeners = new AbortController(), { signal } = listeners;
  let hover = false;
  let down: { x: number; y: number; onPlacard: boolean } | null = null;
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    down = { x: e.clientX, y: e.clientY, onPlacard: over(e) };
  }, { signal });
  window.addEventListener('pointerup', (e) => {
    const d = down; down = null;
    if (!d || Math.hypot(e.clientX - d.x, e.clientY - d.y) > CLICK_MAX_MOVE) return;
    if (isExhibitCardOpen()) { if (e.target === canvas) closeExhibitCard(); return; }
    if (d.onPlacard && over(e)) openExhibit();
  }, { signal });
  window.addEventListener('pointercancel', () => { down = null; }, { signal });
  // After the rig's pointermove handler, which sets the cursor for the display.
  canvas.addEventListener('pointermove', (e) => {
    const o = !down && !e.buttons && !tween && over(e);
    if (o) canvas.style.cursor = 'pointer';
    else if (hover && canvas.style.cursor === 'pointer') canvas.style.cursor = '';
    if (o !== hover) { hover = o; placard.setHighlight(o); }
  }, { signal });
  return {
    dispose() {
      listeners.abort();
      if (hover) { canvas.style.cursor = ''; placard.setHighlight(false); }
    },
  };
}

const initial = machineFromUrl();
const switcher = initSwitcher(MACHINES, initial, (m) => void switchTo(m), () => void goHome(), [
  { label: () => 'Build your PC…', enabled: (m) => !!m.build, onClick: () => pcPicker.open() },
]);

// ---- The custom PC (src/pc-build/): the parts picker, and the tower re-assembled as parts change ----------------
const vmOn = () => !!current?.vm && current.vm.status !== 'stopped' && current.vm.status !== 'error';
const pcPicker = initPcPicker({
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
let remounting = false;
/** Rebuild the current stage in place (Stock <-> Custom, or a case change): same table, same view. */
async function remountCurrent() {
  const old = current;
  if (!old || switching || remounting) return;
  remounting = true;
  try {
    deactivate(old);
    const loaded = await loadModel(old.machine);
    old.probe?.dispose();
    disposeModel(old.model);
    if (old.peripherals) disposeModel(old.peripherals);
    if (old.monitor) disposeModel(old.monitor);
    for (const o of [...old.speakers, ...(old.puck ? [old.puck] : [])]) scene.remove(o);
    for (const c of old.cables) c.dispose();
    old.placard?.dispose();
    const next = mount(old.machine, loaded, old.table, new THREE.Vector3());
    current = next;
    activate(next);
    shadowPose = '';
  } catch (e) {
    console.error('Could not rebuild the tower:', e);
  } finally {
    remounting = false;
  }
}
// A disk picked for a drive while the custom PC runs goes straight into its drive.
onDiskChanged((d, id) => {
  const stage = current, vm = stage?.vm;
  if (!stage?.buildVm || !vm || vm.status === 'stopped' || vm.status === 'error') return;
  vm.floppyEject(d);
  if (id && stage.buildVm.images.has(id)) vm.floppyInsert(d, floppyFileName(id));
  else if (id) console.warn('This floppy image was added after the PC started: restart it to use the image.');
});
onBuildChanged(async (build, mode, what) => {
  const stage = current;
  if (!stage?.machine.build) return;
  if (what.mode && stage.towerMode !== mode) {
    // Stock and Custom are different PCs: turn the running one off first.
    if (vmOn()) {
      const ok = await switcher.confirm(`Switching to ${mode === 'custom' ? 'your custom PC' : 'the stock PC'} turns off the ${stage.machine.name}. Anything unsaved on it will be lost.`, 'Turn Off & Switch');
      if (!ok) { setMode(stage.towerMode ?? 'stock'); return; }
    }
    void remountCurrent();
    return;
  }
  if (what.parts && stage.tower) {
    const r = await stage.tower.update(build);
    if (r === 'rebuild' && current === stage) void remountCurrent();
  }
});

// Accessories on the table beside the machine (accessories.ts), from the Accessories button in the capsule.
const accessories = initAccessories({ scene, camera, canvas, loadGlb, glossEnv, maxAnisotropy: renderer.capabilities.getMaxAnisotropy() });
initAccessoriesMenu(switcher, accessories);

/** Back to the landing page. A reload is the cleanest way to drop the running machine, so ask first if one is on. */
async function goHome() {
  if (current?.vm && current.vm.status !== 'stopped') {
    const ok = await switcher.confirm(`Going home turns off the ${current.machine.name}. Anything unsaved on it will be lost.`, 'Turn Off & Go Home');
    if (!ok) return;
  }
  const url = new URL(location.href);
  url.searchParams.delete('machine');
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
    (running ? ` The ${stage!.machine.family === 'pc' ? 'PC' : 'Mac'} is turned off first.` : ''), running ? 'Turn Off & Erase' : 'Erase');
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

function boot(machine: Machine) {
  Promise.all([loadModel(machine), tableTemplate]).then(([model, table]) => {
    current = mount(machine, model, table.clone(), new THREE.Vector3());
    camera.position.copy(current.home.position);
    controls.target.copy(current.home.target);
    activate(current);
  });
}

// Without ?machine= the page opens on the landing page; the scene loads once a machine is chosen.
if (query.has('machine')) {
  boot(initial);
} else {
  const landing = initLanding(MACHINES, (m) => {
    const url = new URL(location.href);
    url.searchParams.set('machine', m.id);
    history.replaceState({ machine: m.id }, '', url);
    landing.hide();
    switcher.setCurrent(m, 1);
    boot(m);
  });
  landing.show();
}

// ---- Environments: what is around the table (environments.ts), picked on the left ------------------

let environment: { def: Environment; instance: EnvironmentInstance } | null = null;
let environmentLoads = 0;   // counts requests, so a slow load that was overtaken is dropped

async function setEnvironment(def: Environment, opts: { history?: 'replace' | 'none' } = {}) {
  if (environment?.def === def) return;
  const load = ++environmentLoads;
  envPicker.setCurrent(def);
  envPicker.setProgress(0);
  let instance: EnvironmentInstance;
  try {
    instance = await def.load({ scene, renderer, loadGlb, onProgress: (p) => { if (load === environmentLoads) envPicker.setProgress(p); } });
  } catch (e) {
    console.error(`Could not load environment ${def.id}:`, e);
    if (load === environmentLoads) {
      envPicker.setProgress(null);
      if (environment) envPicker.setCurrent(environment.def);
    }
    return;
  }
  if (load !== environmentLoads) { instance.dispose(); return; }   // asked for another meanwhile
  environment?.instance.dispose();
  environment = { def, instance };
  envPicker.setProgress(null);
  shadowPose = '';      // redraw the shadows and the reflections with the new surroundings
  probeDirty = true;
  if (opts.history !== 'none') {
    const url = new URL(location.href);
    url.searchParams.set('environment', def.id);
    history.replaceState(history.state, '', url);
  }
}

const envPicker = initEnvironmentPicker(ENVIRONMENTS, environmentFromUrl(), (e) => void setEnvironment(e));
void setEnvironment(environmentFromUrl(), { history: 'none' });

// ---- Options menu, top right: one button that opens a simple list (same frosted style as the machine switcher) ----
const menuCss = document.createElement('style');
menuCss.textContent = `
.opt-btn { position: fixed; top: max(16px, env(safe-area-inset-top)); right: max(16px, env(safe-area-inset-right)); width: 32px; height: 32px; display: grid; place-items: center; padding: 0; border: 0; border-radius: 9px;
  color: var(--cb-fg); background: var(--cb-bg); backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px); box-shadow: 0 1px 6px rgba(0,0,0,.15); cursor: pointer; z-index: 6; }
.opt-btn:hover, .opt-btn[aria-expanded=true] { background: var(--cb-bg-hover); }
.opt-menu { position: fixed; top: calc(max(16px, env(safe-area-inset-top)) + 40px); right: max(16px, env(safe-area-inset-right)); z-index: 7; min-width: 190px; padding: 5px; border-radius: 12px;
  font: 13px -apple-system, system-ui, sans-serif; background: var(--cb-bg-hover); color: var(--cb-fg); backdrop-filter: blur(14px) saturate(1.4); -webkit-backdrop-filter: blur(14px) saturate(1.4);
  box-shadow: 0 1px 2px rgba(0,0,0,.1), 0 8px 24px rgba(0,0,0,.2); }
.opt-menu[hidden] { display: none; }
.opt-menu button { display: flex; align-items: center; justify-content: space-between; gap: 16px; width: 100%; padding: 7px 10px; border: 0; border-radius: 8px; background: none; color: inherit; font: inherit; text-align: left; cursor: pointer; }
.opt-menu button:hover, .opt-menu button:focus-visible { background: rgba(128,128,128,.2); outline: none; }
.opt-menu button[aria-checked=true]::after { content: ''; width: 5px; height: 9px; margin-right: 2px; border: solid var(--cb-active); border-width: 0 2px 2px 0; transform: translateY(-1px) rotate(45deg); }
.opt-menu hr { height: 1px; margin: 5px 6px; border: 0; background: rgba(128,128,128,.3); }`;
document.head.appendChild(menuCss);

const optBtn = document.createElement('button');
optBtn.type = 'button';
optBtn.className = 'opt-btn';
optBtn.title = optBtn.ariaLabel = 'Menu';
optBtn.setAttribute('aria-haspopup', 'menu');
optBtn.setAttribute('aria-expanded', 'false');
optBtn.innerHTML = '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M2.5 4h11M2.5 8h11M2.5 12h11"/></svg>';
const optMenu = document.createElement('div');
optMenu.className = 'opt-menu';
optMenu.setAttribute('role', 'menu');
optMenu.hidden = true;
document.body.append(optBtn, optMenu);

let eraseOpen = false;
type MenuItem = { el: HTMLButtonElement; sync: () => void };
const menuItems: MenuItem[] = [];
const closeOptMenu = () => { optMenu.hidden = true; optBtn.setAttribute('aria-expanded', 'false'); };
function addMenuItem(label: string, role: 'menuitem' | 'menuitemcheckbox' | 'menuitemradio', onClick: () => void, opts: { checked?: () => boolean; visible?: () => boolean; label?: () => string; keepOpen?: boolean } = {}): HTMLButtonElement {
  const el = document.createElement('button');
  el.type = 'button';
  el.textContent = label;
  el.setAttribute('role', role);
  const sync = () => {
    if (opts.checked) el.setAttribute('aria-checked', String(opts.checked()));
    if (opts.visible) el.hidden = !opts.visible();
    if (opts.label) el.textContent = opts.label();
  };
  el.addEventListener('click', () => { onClick(); sync(); if (!opts.keepOpen) closeOptMenu(); });
  optMenu.appendChild(el);
  menuItems.push({ el, sync });
  sync();
  return el;
}
const addMenuSeparator = () => optMenu.appendChild(document.createElement('hr'));
optBtn.addEventListener('click', (e) => {
  e.stopPropagation();
  if (!optMenu.hidden) { closeOptMenu(); return; }
  eraseOpen = false;
  menuItems.forEach((m) => m.sync());
  optMenu.hidden = false;
  optBtn.setAttribute('aria-expanded', 'true');
  (optMenu.querySelector('button:not([hidden])') as HTMLElement | null)?.focus();
});
document.addEventListener('click', (e) => { if (!optMenu.hidden && !optMenu.contains(e.target as Node)) closeOptMenu(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !optMenu.hidden) { closeOptMenu(); optBtn.focus(); } });

addMenuItem('Reset view', 'menuitem', resetView);
addMenuItem('About this machine', 'menuitem', openExhibit, { visible: () => !!current && !!EXHIBITS[current.machine.id] });   // the exhibit card; also the I key
addMenuItem('Phone physics', 'menuitemcheckbox', () => { phonePhysics = !phonePhysics; current?.phone?.setPhysics(phonePhysics); }, { checked: () => phonePhysics, visible: () => !!current?.phone, keepOpen: true });   // grab and throw the iPhone
addMenuItem('Dance', 'menuitem', () => current?.rig?.dance(10), { visible: () => !!current?.rig });   // iMac G4 only
addMenuItem('PlayStation BIOS…', 'menuitem', () => void chooseBios(true), { visible: () => current?.machine.id === 'playstation' });
addMenuItem('PSP start-up…', 'menuitem', () => void choosePsp(true), { visible: () => current?.machine.id === 'sony-psp' });   // XMB or the cube demo   // OpenBIOS or a Sony BIOS
addMenuSeparator();

// Light/dark theme (the UI only; the room's lighting is the Lighting group below).
addMenuItem('Dark mode', 'menuitemcheckbox', () => setTheme(getTheme() === 'dark' ? 'light' : 'dark'), { checked: () => getTheme() === 'dark', keepOpen: true });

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
  addMenuItem('Hints', 'menuitemcheckbox', () => { on = !on; apply(); }, { checked: () => on, keepOpen: true });
  apply();
}

// Show/hide the museum placards beside the machines (src/placard.ts). The choice is remembered.
{
  const apply = () => {
    if (current?.placard) current.placard.object.visible = showPlacards;
    renderer.shadowMap.needsUpdate = true;   // its shadow comes or goes
    try { localStorage.setItem('imac-placards-off', showPlacards ? '0' : '1'); } catch { /* ignore */ }
  };
  addMenuItem('Show placards', 'menuitemcheckbox', () => { showPlacards = !showPlacards; apply(); }, { checked: () => showPlacards, keepOpen: true });
}

// I opens the exhibit card (and closes it again). Not while typing, nor while the machine has the keyboard:
// capture.ts swallows keys in the capture phase then; the GameCube's capture only claims the keys it maps, so ask it.
window.addEventListener('keydown', (e) => {
  if (e.key !== 'i' && e.key !== 'I') return;
  if (e.defaultPrevented || e.repeat || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.target instanceof HTMLElement && e.target.closest('input, textarea, select, [contenteditable]')) return;
  if (current?.capture?.active || current?.gamecubeKeys?.active) return;
  if (isExhibitCardOpen()) closeExhibitCard(); else openExhibit();
});

// Keyboard sounds (key clacks when keys are pressed on the desk keyboard or typed into the VM).
{
  let on = true;
  try { on = localStorage.getItem('imac-key-sound') !== '0'; } catch { /* storage unavailable */ }
  const apply = () => {
    keySound.enabled = on;
    try { localStorage.setItem('imac-key-sound', on ? '1' : '0'); } catch { /* ignore */ }
  };
  addMenuItem('Keyboard sounds', 'menuitemcheckbox', () => { on = !on; apply(); }, { checked: () => on, keepOpen: true });
  apply();
}

// Erase saved disk changes: "Erase disk" expands to this machine / all machines.
addMenuSeparator();
addMenuItem('Erase disk', 'menuitem', () => { eraseOpen = !eraseOpen; optMenu.querySelector<HTMLElement>('[data-erase]')?.setAttribute('aria-expanded', String(eraseOpen)); }, { keepOpen: true }).setAttribute('data-erase', '');
addMenuItem('', 'menuitem', () => void eraseDisks([current!.machine], false), { visible: () => eraseOpen && !!current?.machine.vm, label: () => `Erase ${current?.machine.name ?? ''}` }).style.paddingLeft = '22px';
addMenuItem('Erase all machines', 'menuitem', () => void eraseDisks(MACHINES, true), { visible: () => eraseOpen }).style.paddingLeft = '22px';

// Room lighting: three levels, independent of the light/dark theme. Normal (the dim room) is the default.
{
  const LEVELS = [
    { name: 'Night',  exposure: 0.3,  env: 0.3,  backdrop: 0.2 },
    { name: 'Normal', exposure: 0.55, env: 0.6,  backdrop: 0.35 },
    { name: 'Bright', exposure: 1.0,  env: 1.0,  backdrop: 1.0 },
  ];
  const baseEnv = scene.environmentIntensity;
  let level = 1;
  try { const raw = localStorage.getItem('imac-light-level'); const v = Number(raw); if (raw !== null && Number.isInteger(v) && v >= 0 && v < LEVELS.length) level = v; } catch { /* storage unavailable */ }
  const apply = () => {
    const l = LEVELS[level];
    renderer.toneMappingExposure = l.exposure;
    scene.environmentIntensity = baseEnv * l.env;
    scene.backgroundIntensity = l.backdrop;
    renderer.shadowMap.needsUpdate = true;
    try { localStorage.setItem('imac-light-level', String(level)); } catch { /* ignore */ }
  };
  addMenuSeparator();
  const radios = LEVELS.map((l, i) => addMenuItem(l.name, 'menuitemradio', () => { level = i; apply(); }, { checked: () => level === i, keepOpen: true }));
  // Radios share one selection, so refresh the whole group after a pick.
  radios.forEach((r) => r.addEventListener('click', () => menuItems.forEach((m) => m.sync())));
  apply();
}

// ---- Render loop ------------------------------------------------------------------------------------
let shadowPose = '';
let lastFrame = 0;
// Mirror reflections are re-rendered when the arm moves, at most every PROBE_MS while it moves,
// and once more when it stops; never during the fly between machines.
const PROBE_MS = 50;
let probeDirty = false, probePose = '', lastProbe = 0;
renderer.setAnimationLoop((now) => {
  const dt = lastFrame ? (now - lastFrame) / 1000 : 0;
  lastFrame = now;
  if (tween) tween(now); else {
    controls.update();
    // The environment's walls and ceiling stop the camera (not during the fly between machines).
    const bounds = environment?.instance.cameraBounds;
    if (bounds && !bounds.containsPoint(camera.position)) {
      camera.position.clamp(bounds.min, bounds.max);
      camera.lookAt(controls.target);
    }
    // Never through the floor, nor up into the table from underneath.
    let floor = 0.1;
    if (current && camera.position.y < TABLE_TOP) {
      const tb = new THREE.Box3().setFromObject(current.table);
      if (camera.position.x > tb.min.x && camera.position.x < tb.max.x && camera.position.z > tb.min.z && camera.position.z < tb.max.z) floor = TABLE_TOP + 0.03;
    }
    if (camera.position.y < floor) { camera.position.y = floor; camera.lookAt(controls.target); }
  }
  current?.rig?.update(dt);
  current?.drive?.update(dt);
  current?.ioDoor?.update(dt);
  current?.cover?.update(dt);
  current?.floppies?.update(dt);
  if (!tween) for (const c of current?.cables ?? []) c.update(dt);
  accessories.update(dt);
  key.target.position.copy(controls.target);
  key.position.copy(controls.target).add(KEY_OFFSET);
  for (const [l, o] of [[fill, FILL_OFFSET], [rim, RIM_OFFSET]] as const) {
    l.target.position.copy(controls.target);
    l.position.copy(controls.target).add(o);
  }
  bulb.position.copy(key.position);
  // The light and models are static apart from the arm, the desk mouse, keys and cables, and the fly
  // between machines, so the shadow map only needs redrawing when one of those moves.
  const rig = current?.rig;
  const pose = `${environment?.def.id} ${current?.machine.id} ${tween ? now : ''} ${key.target.position.toArray()} ${rig ? JSON.stringify(rig.getPose()) : ''} ${current?.deskMouse?.pose ?? ''} ${current?.cables.map((c) => c.version).join(',') ?? ''} ${current?.deskKeyboard?.version ?? ''} ${current?.drive?.version ?? ''} ${current?.ioDoor?.version ?? ''} ${current?.cover?.version ?? ''} ${current?.floppies?.version ?? ''} ${current?.phone?.version ?? ''} ${accessories.version}`;
  if (pose !== shadowPose) { shadowPose = pose; renderer.shadowMap.needsUpdate = true; }
  if (current?.probe && !tween) {
    const p = `${rig ? JSON.stringify(rig.getPose()) : ''} ${current.phone?.version ?? ''}`;   // the arm moved, or the phone did
    if (p !== probePose) { probePose = p; probeDirty = true; }
    if (probeDirty && now - lastProbe >= PROBE_MS) { probeDirty = false; lastProbe = now; current.probe.update(); }
  }
  stepScreen(dt);
  renderer.render(scene, camera);
});

// Hooks for console smoke tests. machine/rig/power/vm/capture follow the machine on show.
const imac: Record<string, unknown> = {
  setScreenSource, markScreenDirty, setCrt, restartWarmUp, resetView, scene, camera, controls, renderer, startVm,
  switchTo: (id: string) => { const m = MACHINES.find((x) => x.id === id); if (m) void switchTo(m); },
  setEnvironment: (id: string) => { const e = ENVIRONMENTS.find((x) => x.id === id); if (e) void setEnvironment(e); },
  machine: initial, vms: { IMAC_G4_OSX, IMAC_G3_OS9, PC_P166_WIN95 }, accessories,
  // The custom PC: imac.pcBuild.setPart('gpu', null), .setMode('custom'), .currentBuild(), .picker.open().
  pcBuild: { setPart, setMode, currentBuild, picker: pcPicker },
};
Object.defineProperty(imac, 'stage', { get: () => current });
(window as any).imac = imac;
// Accessories without the pointer: __accessories.spawn('win31-box'[, {hand: true}]), .pick(name), .drop(x, z), .unboxAll(), .step(),
// .packAway(), .state(), .advance(s) (accessories.ts accessoryHooks).
(window as any).__accessories = accessoryHooks(accessories);
