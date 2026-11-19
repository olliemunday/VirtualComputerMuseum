// PDP-7 exhibit (pdp-7.html): a DEC PDP-7 running the original PDP-7 Unix (1969), with a Teletype
// Model 33 ASR as its console. The machine is the plain-JS emulator from ../emulators/pdp7 (copied to
// src/pdp7/pdp7.js) in a worker (src/pdp7/pdp7-worker.ts); the teletype is the page: keys (real keyboard
// or clicked on the model) go to the machine, and everything it prints, plus the local copy of what is
// typed, comes out on the 33's paper at 10 characters a second, the carriage stepping across and the
// platen turning a line at a time. Units are metres; the floor is y = 0.
//
// Case: a 33 has no lower case. Its keys send upper case and Unix v0 folds A-Z to lower case on input
// (sys/s3.s rttyi), so `ken`/`ls` work as typed; on paper 0140-0176 print as their upper-case partners,
// as the 33's 64-character type cylinder does. Erase and kill are # and @ (cmd/init.s rline, used by
// login); Backspace types #. ESC is ALT MODE, which the kernel takes as interrupt (sys/s7.s).
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import glbVersions from './glb-versions.gen';
import { initTheme, setTheme, getTheme, onThemeChange } from './theme';
import { playKey } from './key-sound';

const query = new URLSearchParams(location.search);
const DEBUG = query.has('debug');
const CALIB = query.has('calib');

// ---- Teletype geometry (teletype-local metres) ------------------------------------------------------

/** 10 characters per inch, 72 columns, 6 lines per inch. */
const PITCH = 0.0254 / 10;
const LINE = 0.0254 / 6;
const COLS = 72;
/** Paper (8.5 in) spans x -0.121..0.095; 72 columns at 0.1 in leave 0.65 in margins. */
const PAPER_X0 = -0.121, PAPER_X1 = 0.095;
const COL0_X = PAPER_X0 + 0.65 * 0.0254 + PITCH / 2;
const printX = (c: number) => COL0_X + c * PITCH;
const PLATEN_R = 0.019;
const TTY_LIFT = 0.622;

/**
 * Paper texture mapping, calibrated from the TTY33_Paper mesh's UVs (see `fitPaper`): u runs along x,
 * v along the sheet. Filled in at load time from the geometry; the calibration pattern (?calib) shows it.
 */
const PAPER = { uA: 0, uB: 1, vPrint: 0.9, vPerM: 1, vUp: -1 };
const TEX = 2048;

// ---- Renderer, scene, lights ------------------------------------------------------------------------

initTheme();
const canvas = document.getElementById('scene') as HTMLCanvasElement;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.5;

const hemi = new THREE.HemisphereLight(0xffffff, 0x8a8170, 0.6);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xfff1dc, 2.4);
sun.position.set(-1.6, 4.2, 3.2);
sun.target.position.set(0.4, 0.6, 0.3);
scene.add(sun.target);
sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
Object.assign(sun.shadow.camera, { left: -2.6, right: 2.6, top: 2.6, bottom: -2.6, near: 0.5, far: 12 });
sun.shadow.bias = -0.0003;
sun.shadow.normalBias = 0.02;
scene.add(sun);
const rimLight = new THREE.DirectionalLight(0xc9dcff, 0.6);
rimLight.position.set(3, 2.5, -3);
scene.add(rimLight);

const camera = new THREE.PerspectiveCamera(35, 1, 0.02, 60);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.minDistance = 0.25;
controls.maxDistance = 9;
controls.maxPolarAngle = THREE.MathUtils.degToRad(88);

function resize() {
  const w = innerWidth, h = innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  const panel = document.querySelector<HTMLElement>('.p7');
  if (panel && w > 700) camera.setViewOffset(w, h, -(panel.offsetWidth + 16) / 2, 0, w, h);
  else camera.clearViewOffset();
  camera.updateProjectionMatrix();
}
addEventListener('resize', resize);

// ---- Room: floor, low plinth, back wall ------------------------------------------------------------

const M = {
  floor: new THREE.MeshStandardMaterial({ color: 0xcfd1d4, roughness: 0.95 }),
  wall: new THREE.MeshStandardMaterial({ color: 0xe4e5e7, roughness: 0.95 }),
  plinth: new THREE.MeshStandardMaterial({ color: 0x4a4e54, roughness: 0.7 }),
  plinthTop: new THREE.MeshStandardMaterial({ color: 0x8c9096, roughness: 0.85 }),
};
const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), M.floor);
floor.rotation.x = -Math.PI / 2;
floor.position.y = -0.04;
floor.receiveShadow = true;
scene.add(floor);
const wall = new THREE.Mesh(new THREE.PlaneGeometry(40, 8), M.wall);
wall.position.set(0, 4 - 0.04, -1.6);
wall.receiveShadow = true;
scene.add(wall);
// The exhibit stands on a low plinth (top at y = 0) with a dark skirt.
{
  const w = 3.9, d = 2.9, cx = 0.45, cz = 0.4;
  const top = new THREE.Mesh(new THREE.BoxGeometry(w, 0.012, d), M.plinthTop);
  top.position.set(cx, -0.006, cz);
  top.receiveShadow = true;
  const skirt = new THREE.Mesh(new THREE.BoxGeometry(w + 0.004, 0.03, d + 0.004), M.plinth);
  skirt.position.set(cx, -0.027, cz);
  skirt.receiveShadow = true;
  scene.add(top, skirt);
}

// ---- Models -----------------------------------------------------------------------------------------

const loader = new GLTFLoader();
loader.setDRACOLoader(new DRACOLoader().setDecoderPath(import.meta.env.BASE_URL + 'draco/'));
const modelUrl = (file: string) => import.meta.env.BASE_URL + file + (glbVersions[file] ? `?v=${glbVersions[file]}` : '');
const loadGlb = (file: string) => new Promise<THREE.Object3D>((res, rej) => loader.load(modelUrl(file), (g) => res(g.scene), undefined, rej));

/** Where the teletype stands: right of the PDP-7, clear of its console shelf (z <= 1.207), turned towards the visitor. */
const TTY_POS = new THREE.Vector3(1.42, TTY_LIFT, 0.98);
const TTY_YAW = 0.22;
const ttyGroup = new THREE.Group();
ttyGroup.position.copy(TTY_POS);
ttyGroup.rotation.y = TTY_YAW;
scene.add(ttyGroup);

const parts: Record<string, THREE.Object3D> = {};
const keys = new Map<string, THREE.Object3D>();   // 'A', '1', 'RETURN', 'SPACE', ...
const keyNames = new Map<THREE.Object3D, string>();
const keyRest = new Map<THREE.Object3D, { pos: THREE.Vector3; dir: THREE.Vector3; depth: number; target: number }>();
let lampOn: THREE.MeshStandardMaterial | null = null;
let lampOff: THREE.MeshStandardMaterial | null = null;
const lampMeshes: THREE.Mesh[] = [];
let carriageRest = new THREE.Vector3();
let carriagePrintX0 = 0;   // teletype-local x of the print point with the carriage where the model has it

const paperCanvas = document.createElement('canvas');
paperCanvas.width = paperCanvas.height = TEX;
const pg = paperCanvas.getContext('2d')!;
const paperTex = new THREE.CanvasTexture(paperCanvas);
paperTex.flipY = false;
paperTex.colorSpace = THREE.SRGBColorSpace;
paperTex.anisotropy = renderer.capabilities.getMaxAnisotropy();
const PAPER_COLOUR = '#f1ede1';

function shadowAll(o: THREE.Object3D) {
  o.traverse((m) => { if ((m as THREE.Mesh).isMesh) m.castShadow = m.receiveShadow = true; });
}

/** Fit the paper's UVs against its positions: u = uA + uB * x; v measured along the sheet. */
function fitPaper(mesh: THREE.Mesh) {
  const g = mesh.geometry;
  const pos = g.attributes.position, uv = g.attributes.uv;
  mesh.updateWorldMatrix(true, false);
  // Positions in teletype-root space (the paper node has no transform of its own, but be safe).
  const toRoot = new THREE.Matrix4().copy(parts.root.matrixWorld).invert().multiply(mesh.matrixWorld);
  const p = new THREE.Vector3();
  let n = 0, sx = 0, su = 0, sxx = 0, sxu = 0;
  const pts: { x: number; y: number; z: number; u: number; v: number }[] = [];
  for (let i = 0; i < pos.count; i++) {
    p.fromBufferAttribute(pos, i).applyMatrix4(toRoot);
    const u = uv.getX(i), v = uv.getY(i);
    pts.push({ x: p.x, y: p.y, z: p.z, u, v });
    n++; sx += p.x; su += u; sxx += p.x * p.x; sxu += p.x * u;
  }
  const uB = (n * sxu - sx * su) / (n * sxx - sx * sx);
  const uA = (su - uB * sx) / n;
  // v along the sheet: the print line is where the paper meets the front of the platen.
  const py = parts.platen.position.y, pz = parts.platen.position.z + PLATEN_R;
  let best = pts[0], bd = Infinity;
  for (const q of pts) { const d = Math.hypot(q.y - py, q.z - pz); if (d < bd) { bd = d; best = q; } }
  // Metres of sheet per unit v: from the vertices above the platen (the flat, visible part).
  const above = pts.filter((q) => q.y > py + 0.01);
  let vLo = above[0], vHi = above[0];
  for (const q of above) { if (q.y < vLo.y) vLo = q; if (q.y > vHi.y) vHi = q; }
  const dist = Math.hypot(vHi.y - vLo.y, vHi.z - vLo.z);
  const vPerM = Math.abs(vHi.v - vLo.v) / dist;
  PAPER.uA = uA; PAPER.uB = uB;
  PAPER.vPrint = best.v;
  PAPER.vPerM = vPerM;
  PAPER.vUp = Math.sign(vHi.v - vLo.v) || -1;
  return { uA, uB, vPrint: best.v, printPt: best, vPerM, vUp: PAPER.vUp, bd, n, vLo, vHi };
}
let paperFit: unknown = null;

/** Texture pixel coordinates of column c on the line `linesAbove` lines above the print line. */
const colPx = (c: number) => (PAPER.uA + PAPER.uB * printX(c)) * TEX;
const pxPerLine = () => LINE * PAPER.vPerM * TEX;
const rowPx = (linesAbove: number) => (PAPER.vPrint + PAPER.vUp * linesAbove * LINE * PAPER.vPerM) * TEX;

async function loadModels() {
  const [pdp, tty] = await Promise.all([loadGlb('dec-pdp-7.glb'), loadGlb('teletype-model-33-asr.glb')]);
  shadowAll(pdp); shadowAll(tty);
  scene.add(pdp);
  pdp.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    for (const m of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as THREE.MeshStandardMaterial[]) {
      if (m.name === 'PDP7_lamp_on') { lampOn = m; if (!lampMeshes.includes(mesh)) lampMeshes.push(mesh); }
      if (m.name === 'PDP7_lamp_off') lampOff = m;
    }
  });
  ttyGroup.add(tty);
  tty.traverse((o) => {
    if (o.name.startsWith('TTY33_Key_') && !keys.has(o.name.slice(10)) && !/^.+_\d+$/.test(o.name.slice(10))) keys.set(o.name.slice(10), o);
    else if (o.name === 'TTY33_SpaceBar') keys.set('SPACE', o);
    const short: Record<string, string> = { TTY33_Root: 'root', TTY33_Carriage: 'carriage', TTY33_Platen: 'platen', TTY33_PlatenKnob: 'knob',
      TTY33_PaperRoll: 'roll', TTY33_Paper: 'paper', TTY33_Keyboard: 'keyboard', TTY33_Lid: 'lid' };
    if (short[o.name] && !parts[short[o.name]]) parts[short[o.name]] = o;
  });
  for (const [name, k] of keys) keyNames.set(k, name);
  for (const k of keys.values()) {
    k.updateMatrix();
    const dir = new THREE.Vector3(0, 1, 0).applyQuaternion(k.quaternion).normalize();
    keyRest.set(k, { pos: k.position.clone(), dir, depth: 0, target: 0 });
  }
  carriageRest = parts.carriage.position.clone();
  carriagePrintX0 = carriageRest.x;
  // Paper: swap the printed sample sheet for our own canvas.
  let paperMesh: THREE.Mesh | null = null;
  parts.paper.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const mat = mesh.material as THREE.MeshStandardMaterial;
    if (mat.name === 'TTY33_paper_print') {
      mat.map = paperTex;
      mat.needsUpdate = true;
      paperMesh = mesh;
    }
  });
  scene.updateMatrixWorld(true);
  if (paperMesh) paperFit = fitPaper(paperMesh);
  clearPaper();
  if (CALIB) drawCalibration();
  setLamps();
}

// ---- Paper ------------------------------------------------------------------------------------------

/** What is on the paper, line by line (as printed: upper case), and the raw character stream. */
const paperLines: string[][] = [[]];
let raw = '';
let col = 0;
const FONT_PX = () => Math.max(8, LINE * PAPER.vPerM * TEX * 0.62);

function clearPaper() {
  pg.fillStyle = PAPER_COLOUR;
  pg.fillRect(0, 0, TEX, TEX);
  for (let i = 0; i < 2500; i++) {
    pg.fillStyle = Math.random() < 0.5 ? 'rgba(120,100,70,0.035)' : 'rgba(255,255,255,0.08)';
    pg.fillRect(Math.random() * TEX, Math.random() * TEX, 1 + Math.random() * 3, 1);
  }
  paperTex.needsUpdate = true;
}

function drawCalibration() {
  const y0 = rowPx(0), lp = pxPerLine();
  pg.save();
  pg.strokeStyle = '#d00'; pg.fillStyle = '#d00'; pg.lineWidth = 2;
  pg.beginPath(); pg.moveTo(0, y0); pg.lineTo(TEX, y0); pg.stroke();   // the print line
  pg.font = `${Math.round(lp * 0.7)}px Menlo, monospace`;
  pg.textAlign = 'center';
  for (let c = 0; c < COLS; c++) {
    const x = colPx(c);
    const h = c % 10 === 0 ? lp * 2 : c % 5 === 0 ? lp * 1.2 : lp * 0.6;
    pg.beginPath(); pg.moveTo(x, y0); pg.lineTo(x, y0 + PAPER.vUp * h); pg.stroke();
    if (c % 10 === 0) pg.fillText(String(c), x, y0 + PAPER.vUp * lp * 2.6);
  }
  // An up arrow (towards the top of the sheet) at column 36.
  const ax = colPx(36), ay = y0 + PAPER.vUp * lp * 4;
  pg.beginPath(); pg.moveTo(ax, ay + PAPER.vUp * lp * 6); pg.lineTo(ax, ay); pg.stroke();
  pg.beginPath(); pg.moveTo(ax, ay + PAPER.vUp * lp * 6); pg.lineTo(ax - lp, ay + PAPER.vUp * lp * 4.5); pg.lineTo(ax + lp, ay + PAPER.vUp * lp * 4.5); pg.fill();
  pg.fillText('UP', ax + lp * 2.5, ay + PAPER.vUp * lp * 5);
  pg.restore();
  paperTex.needsUpdate = true;
}

/** Strike one glyph at the current column on the print line, over whatever is there. */
function strike(ch: string) {
  const x = colPx(col), y = rowPx(0);
  const fs = FONT_PX();
  pg.save();
  pg.font = `700 ${fs.toFixed(1)}px Menlo, "DejaVu Sans Mono", Consolas, monospace`;
  pg.textAlign = 'center';
  pg.textBaseline = 'alphabetic';
  // The sheet's "up" is -y on the canvas when vUp < 0: draw upright in that frame.
  pg.translate(x, y);
  // The 33's type is broad and square: widen the font to fill most of the 0.1 in pitch.
  pg.scale(1.3, PAPER.vUp > 0 ? -1 : 1);
  const ink = 0.72 + Math.random() * 0.22;
  const jx = (Math.random() - 0.5) * fs * 0.04, jy = (Math.random() - 0.5) * fs * 0.06;
  pg.fillStyle = `rgba(28,26,30,${ink.toFixed(2)})`;
  // Baseline a little above the print line so the glyph's body sits centred on it.
  pg.fillText(ch, jx, jy - fs * 0.02 + fs * 0.36);
  // A second, fainter impression slightly offset: ribbon ink is never even.
  pg.fillStyle = `rgba(28,26,30,${(ink * 0.25).toFixed(2)})`;
  pg.fillText(ch, jx + fs * 0.03, jy + fs * 0.36 + fs * 0.02);
  pg.restore();
  paperTex.needsUpdate = true;
}

/** Feed one line: the sheet moves up by a line pitch. */
function feedPaper() {
  const lp = pxPerLine();
  // Content moves away from the print line, towards the top of the sheet (vUp).
  pg.drawImage(paperCanvas, 0, PAPER.vUp * lp);
  // Fresh paper comes up at the print line side.
  pg.fillStyle = PAPER_COLOUR;
  if (PAPER.vUp < 0) pg.fillRect(0, TEX + PAPER.vUp * lp - 1, TEX, -PAPER.vUp * lp + 2);
  else pg.fillRect(0, 0, TEX, lp + 1);
  paperTex.needsUpdate = true;
}

// ---- Printer mechanism ------------------------------------------------------------------------------

type Job = { code: number; fromMachine: boolean };
const queue: Job[] = [];
let busy: { job: Job; t: number; dur: number } | null = null;
let fast = false;
const CHAR_TIME = 0.1;         // 110 baud: 10 characters a second
const FAST_TIME = 0.004;
/** Animated carriage x target and platen angle. */
let carriageX = 0, carriageTarget = 0, strikeT = 1;
let platenAngle = 0, platenTarget = 0;
let worker: Worker | null = null;

function carriageFor(c: number) { return carriageRest.x + (printX(c) - carriagePrintX0); }

function startJob(job: Job) {
  const c = job.code & 0x7f;
  raw += String.fromCharCode(c);
  if (c === 13) { col = 0; carriageTarget = carriageFor(0); }
  else if (c === 10) {
    paperLines.push([]);
    platenTarget -= LINE / PLATEN_R;
    feedPaper();
  } else if (c === 7) ding();
  else if (c >= 0x20 && c < 0x7f) {
    const ch = String.fromCharCode(c >= 0x60 ? c - 0x20 : c);   // the type cylinder has the 64-character upper-case set
    const line = paperLines[paperLines.length - 1];
    while (line.length <= col) line.push(' ');
    // Overstrikes pile up on the paper; the text buffer keeps the last character struck.
    if (ch !== ' ') { line[col] = ch; strike(ch); strikeT = 0; playKey(true, 0.45); }
    if (col < COLS - 1) col++;          // at the right margin it keeps striking the last column
    carriageTarget = carriageFor(col);
  }
}

function finishJob(job: Job) { if (job.fromMachine && worker) worker.postMessage({ type: 'ttoDone' }); }

/**
 * Time the printer has sat idle since its last character (capped). The machine's next character
 * arrives a frame and a worker round trip after the flag; on the real line it would have followed at
 * once, so that wait is counted towards the next character instead of slowing the line below 10 cps.
 */
let idle = 0;
function stepPrinter(dt: number) {
  let budget = dt;
  for (let guard = 0; guard < 400; guard++) {
    if (!busy) {
      const job = queue.shift();
      if (!job) { idle = Math.min(0.04, idle + budget); break; }
      startJob(job);
      const dur = fast ? FAST_TIME : CHAR_TIME;
      busy = { job, t: Math.min(idle, dur * 0.4), dur };
      idle = 0;
    }
    const need = busy.dur - busy.t;
    if (budget < need) { busy.t += budget; break; }
    budget -= need;
    finishJob(busy.job);
    busy = null;
  }
  // Carriage: steps quickly to the next column; a carriage return sweeps back in ~0.2 s.
  const dx = carriageTarget - carriageX;
  const speed = dx < 0 ? 1.0 : 0.25;                      // m/s
  carriageX += Math.sign(dx) * Math.min(Math.abs(dx), speed * dt * (fast ? 4 : 1));
  strikeT = Math.min(1, strikeT + dt / 0.06);
  if (parts.carriage) {
    parts.carriage.position.x = carriageX;
    parts.carriage.position.z = carriageRest.z - Math.sin(strikeT * Math.PI) * 0.0015;
  }
  const da = platenTarget - platenAngle;
  platenAngle += Math.sign(da) * Math.min(Math.abs(da), (LINE / PLATEN_R) * dt * (fast ? 40 : 12));
  for (const k of ['platen', 'knob', 'roll']) if (parts[k]) parts[k].rotation.x = platenAngle;
}

let audio: AudioContext | null = null;
function ding() {
  try {
    audio ??= new AudioContext();
    const t = audio.currentTime, o = audio.createOscillator(), g = audio.createGain();
    o.frequency.value = 1760; o.type = 'sine';
    g.gain.setValueAtTime(0.18, t); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.9);
    o.connect(g).connect(audio.destination); o.start(t); o.stop(t + 1);
  } catch { /* no audio */ }
}

// ---- The machine ------------------------------------------------------------------------------------

let powered = false;
let status = 'Off';
function power() {
  if (powered) return;
  powered = true;
  worker = new Worker(new URL('pdp7-worker.js', import.meta.url), { type: 'module' });
  worker.onmessage = (e) => {
    const d = e.data;
    if (d.type === 'out') for (const c of d.codes as number[]) queue.push({ code: c, fromMachine: true });
    else if (d.type === 'debug') (window as unknown as { __pdp7dbg: unknown }).__pdp7dbg = d;
    else if (d.type === 'status') { status = d.text; ui?.sync(); if (d.halted) console.warn('PDP-7', d.text); }
  };
  worker.postMessage({ type: 'mips', mips: fast ? 4 : 1 });
  worker.postMessage({ type: 'start' });
  status = 'Booting';
  setLamps();
  ui?.sync();
}

function setLamps() {
  if (!lampOn || !lampOff) return;
  for (const m of lampMeshes) {
    if (Array.isArray(m.material)) m.material = m.material.map((x) => (x === lampOn || x === lampOff ? (powered ? lampOn! : lampOff!) : x));
    else m.material = powered ? lampOn : lampOff;
  }
}
const lampBase = { v: -1 };
function flickerLamps() {
  if (!lampOn || !powered) return;
  if (lampBase.v < 0) lampBase.v = lampOn.emissiveIntensity || 1;
  if (Math.random() < 0.5) lampOn.emissiveIntensity = lampBase.v * (0.55 + Math.random() * 0.6);
}

// ---- Keyboard ---------------------------------------------------------------------------------------

/**
 * The 33's shifted characters, from the keycap legends (the model's atlas): every one is the key's own
 * code with bit 0x10 flipped (ASCII bit pairing): 1-9 -> ! " # $ % & ' ( ), : -> *, ; -> +, , -> <,
 * - -> =, . -> >, / -> ?, N -> ^ (up arrow), O -> _ (left arrow), P -> @. K, L, M give [ \ ] by the
 * same rule (the 33 prints them; their caps carry only the VT/FORM control legends). 0 has none.
 */
const SHIFTED_KEYS = '123456789:;,-./KLMNOP';
const KEY_NAME: Record<string, string> = { ':': 'COLON', ';': 'SEMICOLON', ',': 'COMMA', '-': 'MINUS', '.': 'PERIOD', '/': 'SLASH', ' ': 'SPACE' };
const keyNameOf = (ch: string) => KEY_NAME[ch] ?? ch;
/** Character -> how to type it on the 33. */
const TYPE_MAP = new Map<string, { key: string; shift: boolean }>();
for (let c = 0x41; c <= 0x5a; c++) TYPE_MAP.set(String.fromCharCode(c), { key: String.fromCharCode(c), shift: false });
for (const ch of '0123456789:;,-./ ') TYPE_MAP.set(ch, { key: keyNameOf(ch), shift: false });
for (const ch of SHIFTED_KEYS) TYPE_MAP.set(String.fromCharCode(ch.charCodeAt(0) ^ 0x10), { key: keyNameOf(ch), shift: true });
/** Key name -> its unshifted code. */
const KEY_CODE: Record<string, number> = { RETURN: 13, LINEFEED: 10, ESC: 27, RUBOUT: 127, SPACE: 32 };
for (const [ch, t] of TYPE_MAP) if (!t.shift) KEY_CODE[t.key] = ch.charCodeAt(0);

const latched = new Set<'SHIFT' | 'CTRL'>();
function pressKey(name: string, hold = false) {
  const k = keys.get(name);
  if (!k) return;
  const r = keyRest.get(k)!;
  r.target = 1;
  playKey(true, name === 'SPACE' ? 1.2 : 1);
  if (!hold) setTimeout(() => releaseKey(name), 110);
}
function releaseKey(name: string) {
  const k = keys.get(name);
  if (!k) return;
  if ((name === 'SHIFT_L' || name === 'SHIFT_R') && latched.has('SHIFT')) return;
  if (name === 'CTRL' && latched.has('CTRL')) return;
  keyRest.get(k)!.target = 0;
  playKey(false);
}
function stepKeys(dt: number) {
  for (const [k, r] of keyRest) {
    if (r.depth === r.target) continue;
    const d = r.target - r.depth;
    r.depth += Math.sign(d) * Math.min(Math.abs(d), dt * (d > 0 ? 40 : 18));
    k.position.copy(r.pos).addScaledVector(r.dir, -0.004 * r.depth);
  }
}

/** A code goes down the line to the machine; the 33 prints its local copy at the same time. */
function send(code: number) {
  if (!powered || !worker) return;
  worker.postMessage({ type: 'key', code });
  // Local copy: what the line carries (Unix v0 console mode turns RETURN into LF, LINE FEED into CR;
  // the kernel answers a typed newline with a CR). ESC (ALT MODE) and RUBOUT print nothing.
  const local = code === 13 ? 10 : code === 10 ? 13 : code;
  if (local !== 27 && local !== 127) queue.push({ code: local, fromMachine: false });
}

/** Type one character as a person at the 33 would, keys moving. */
function typeChar(ch: string) {
  if (ch === '\r' || ch === '\n') { pressKey('RETURN'); send(13); return; }
  if (ch === '\x1b') { pressKey('ESC'); send(27); return; }
  const up = ch >= 'a' && ch <= 'z' ? ch.toUpperCase() : ch;
  const t = TYPE_MAP.get(up);
  if (!t) return;
  if (t.shift) { pressKey('SHIFT_L'); }
  pressKey(t.key);
  send(up.charCodeAt(0));
}

addEventListener('keydown', (e) => {
  if (e.metaKey || e.altKey) return;
  if ((e.target as HTMLElement)?.closest?.('input, textarea, select')) return;
  let handled = true;
  if (e.key === 'Enter') { pressKey('RETURN'); send(13); }
  else if (e.key === 'Backspace') { pressKey('SHIFT_L'); pressKey('3'); send(0x23); }      // erase: #
  else if (e.key === 'Escape') { pressKey('ESC'); send(27); }
  else if (e.key === 'Delete') { pressKey('RUBOUT'); send(127); }
  else if (e.ctrlKey && /^[a-zA-Z]$/.test(e.key)) { pressKey('CTRL'); pressKey(e.key.toUpperCase()); send(e.key.toUpperCase().charCodeAt(0) & 0x1f); }
  else if (e.key.length === 1 && !e.ctrlKey && TYPE_MAP.has(e.key >= 'a' && e.key <= 'z' ? e.key.toUpperCase() : e.key)) typeChar(e.key);
  else handled = false;
  if (handled) e.preventDefault();
});

// Clicking the model's keys. Registered before OrbitControls sees the pointer, so a key click doesn't orbit.
const raycaster = new THREE.Raycaster();
const ndc = new THREE.Vector2();
function keyAt(e: PointerEvent): string | null {
  const r = canvas.getBoundingClientRect();
  ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  raycaster.setFromCamera(ndc, camera);
  if (!parts.keyboard) return null;
  const hit = raycaster.intersectObject(parts.keyboard, true)[0];
  // (Multi-material keys load as a group with TTY33_Key_X_1, _2 meshes: walk up to the named key.)
  for (let o: THREE.Object3D | null = hit?.object ?? null; o; o = o.parent) {
    const name = keyNames.get(o);
    if (name) return name;
  }
  return null;
}
let clicked: string | null = null;
canvas.addEventListener('pointerdown', (e) => {
  if (e.button !== 0) return;
  const name = keyAt(e);
  if (!name) return;
  controls.enabled = false;
  e.stopImmediatePropagation();
  if (name === 'SHIFT_L' || name === 'SHIFT_R' || name === 'CTRL') {
    const m = name === 'CTRL' ? 'CTRL' : 'SHIFT';
    const both = m === 'SHIFT' ? ['SHIFT_L', 'SHIFT_R'] : ['CTRL'];
    if (latched.delete(m)) both.forEach(releaseKey);
    else { latched.add(m); pressKey(name, true); }
    return;
  }
  clicked = name;
  pressKey(name, true);
  let code = KEY_CODE[name];
  if (code === undefined) return;            // HERE IS, BREAK, REPT: not wired
  if (latched.has('SHIFT') && SHIFTED_KEYS.includes(String.fromCharCode(code))) code ^= 0x10;
  if (latched.has('CTRL') && code >= 0x40 && code < 0x60) code &= 0x1f;
  send(code);
  // The modifiers apply to this one key, then spring back.
  const had = [...latched];
  latched.clear();
  if (had.includes('SHIFT')) { releaseKey('SHIFT_L'); releaseKey('SHIFT_R'); }
  if (had.includes('CTRL')) releaseKey('CTRL');
}, { capture: true });
addEventListener('pointerup', () => {
  if (clicked) releaseKey(clicked);
  clicked = null;
  controls.enabled = true;
});
canvas.addEventListener('pointermove', (e) => {
  if (e.pointerType === 'mouse' && !e.buttons) canvas.style.cursor = keyAt(e) ? 'pointer' : '';
});

// ---- Camera -----------------------------------------------------------------------------------------

const HOME = { pos: new THREE.Vector3(2.5, 1.66, 3.95), target: new THREE.Vector3(0.72, 0.76, 0.58) };
let camTween: { t: number; from: THREE.Vector3; to: THREE.Vector3; tFrom: THREE.Vector3; tTo: THREE.Vector3 } | null = null;
const VIEWS = {
  home: HOME,
  paper: { pos: new THREE.Vector3(), target: new THREE.Vector3() },
};
function paperView() {
  // In front of and above the teletype's paper, looking down at the print line.
  const t = new THREE.Vector3(-0.01, 0.215, -0.02).applyEuler(new THREE.Euler(0, TTY_YAW, 0)).add(TTY_POS);
  const p = new THREE.Vector3(0.0, 0.44, 0.36).applyEuler(new THREE.Euler(0, TTY_YAW, 0)).add(TTY_POS);
  VIEWS.paper.pos.copy(p); VIEWS.paper.target.copy(t);
  return VIEWS.paper;
}
function flyTo(v: { pos: THREE.Vector3; target: THREE.Vector3 }, instant = false) {
  if (instant) { camera.position.copy(v.pos); controls.target.copy(v.target); camTween = null; return; }
  camTween = { t: 0, from: camera.position.clone(), to: v.pos.clone(), tFrom: controls.target.clone(), tTo: v.target.clone() };
}
const ease = (t: number) => t * t * (3 - 2 * t);

// ---- Panel ------------------------------------------------------------------------------------------

const SUN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
const MOON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>';
const CSS = `
@font-face { font-family: 'VT323'; src: url('/fonts/VT323-Regular.ttf') format('truetype'); font-display: swap; }
:root { --p7-panel: rgba(255,255,255,.82); --p7-fg: #1d1d1f; --p7-dim: #6e6e73; --p7-line: rgba(0,0,0,.1); --p7-accent: #0a64d8;
  --p7-shadow: 0 1px 2px rgba(0,0,0,.06), 0 6px 24px rgba(0,0,0,.12); }
html[data-theme=dark] { --p7-panel: rgba(36,36,40,.84); --p7-fg: #f5f5f7; --p7-dim: #98989f; --p7-line: rgba(255,255,255,.1); --p7-accent: #5eb0ff;
  --p7-shadow: inset 0 0 0 .5px rgba(255,255,255,.08), 0 6px 24px rgba(0,0,0,.4); }
.p7 { position: fixed; top: 16px; left: 16px; width: 300px; max-height: calc(100vh - 32px); overflow-y: auto; box-sizing: border-box;
  padding: 16px 18px 18px; border-radius: 16px; background: var(--p7-panel); color: var(--p7-fg); box-shadow: var(--p7-shadow);
  -webkit-backdrop-filter: blur(18px) saturate(1.4); backdrop-filter: blur(18px) saturate(1.4); font: 13px/1.4 -apple-system, system-ui, sans-serif; }
.p7-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; gap: 6px; }
.p7 a.p7-back { color: var(--p7-accent); text-decoration: none; font-weight: 500; margin-right: auto; }
.p7 a.p7-back:hover { text-decoration: underline; }
.p7-icon { display: grid; place-items: center; width: 30px; height: 30px; padding: 0; border: 0; border-radius: 50%; cursor: pointer; color: var(--p7-fg); background: var(--p7-line); }
.p7-icon svg { width: 16px; height: 16px; }
.p7 h1 { margin: 2px 0 4px; font: 400 38px/1 VT323, ui-monospace, Menlo, monospace; }
.p7 p { margin: 0 0 10px; color: var(--p7-dim); }
.p7 kbd { font: 11px Menlo, monospace; padding: 1px 4px; border-radius: 4px; background: var(--p7-line); color: var(--p7-fg); }
.p7-row { display: flex; gap: 8px; margin-top: 10px; }
.p7 button.p7-btn { flex: 1; padding: 8px 6px; border: 0; border-radius: 9px; cursor: pointer; font: 600 13px -apple-system, system-ui, sans-serif; color: var(--p7-fg); background: var(--p7-line); }
.p7 button.p7-btn.p7-primary { color: #fff; background: #0a64d8; }
.p7 button.p7-btn:disabled { opacity: .45; cursor: default; }
.p7 button.p7-btn[aria-pressed=true] { color: #fff; background: #0a64d8; }
.p7 button:focus-visible { outline: 2px solid var(--p7-accent); outline-offset: 2px; }
.p7-status { margin-top: 10px; padding: 8px 10px; border-radius: 9px; background: var(--p7-line); font-size: 12.5px; }
.p7-status b { font-weight: 600; }
@media (max-width: 700px) { .p7 { top: auto; bottom: 12px; left: 12px; right: 12px; width: auto; max-height: 44vh; } }
`;

interface Ui { sync(): void }
let ui: Ui | null = null;
function buildUi(): Ui {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
  const root = document.createElement('div');
  root.className = 'p7';
  root.innerHTML = `
    <div class="p7-top"><a class="p7-back" href="/">← Computeum</a>
      <button type="button" class="p7-icon p7-reset" aria-label="Reset view" title="Reset view"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg></button>
      <button type="button" class="p7-icon p7-theme"></button></div>
    <h1>PDP-7 Unix</h1>
    <p>In 1969 Ken Thompson wrote the first Unix on a little-used DEC PDP-7 at Bell Labs, in assembler, typing at a Teletype Model 33. This is that system, rebuilt from the surviving listings, on an emulated PDP-7.</p>
    <p>Switch it on, then type on your keyboard or click the teletype's keys. Log in as <kbd>ken</kbd>, password <kbd>ken</kbd>, and try <kbd>ls</kbd>. The 33 prints capitals only; <kbd>#</kbd> (Backspace) erases a character and <kbd>@</kbd> the line at the login prompt.</p>
    <div class="p7-row"><button type="button" class="p7-btn p7-primary p7-power">Power on</button><button type="button" class="p7-btn p7-fast" aria-pressed="false">Fast print</button></div>
    <div class="p7-row"><button type="button" class="p7-btn p7-vpaper">View paper</button><button type="button" class="p7-btn p7-vhome">View machine</button></div>
    <div class="p7-status"></div>`;
  document.body.appendChild(root);
  const $ = <T extends HTMLElement>(s: string) => root.querySelector<T>(s)!;
  const themeBtn = $<HTMLButtonElement>('.p7-theme');
  themeBtn.addEventListener('click', () => setTheme(getTheme() === 'dark' ? 'light' : 'dark'));
  onThemeChange((t) => { themeBtn.innerHTML = t === 'dark' ? SUN : MOON; themeBtn.setAttribute('aria-label', t === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'); });
  $('.p7-reset').addEventListener('click', () => flyTo(HOME));
  $('.p7-vhome').addEventListener('click', () => flyTo(HOME));
  $('.p7-vpaper').addEventListener('click', () => flyTo(paperView()));
  const powerBtn = $<HTMLButtonElement>('.p7-power');
  powerBtn.addEventListener('click', () => { power(); powerBtn.blur(); });
  const fastBtn = $<HTMLButtonElement>('.p7-fast');
  fastBtn.addEventListener('click', () => { setFast(!fast); fastBtn.blur(); });
  const statusEl = $('.p7-status');
  // Buttons must not swallow the keys meant for the teletype.
  root.addEventListener('keydown', (e) => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); } });
  return {
    sync() {
      powerBtn.disabled = powered;
      powerBtn.textContent = powered ? 'Running' : 'Power on';
      fastBtn.setAttribute('aria-pressed', String(fast));
      statusEl.innerHTML = powered ? `<b>${status === 'running' ? 'Running' : status}</b> · 33 ASR at ${fast ? 'fast print' : '10 characters/s'}` : 'The machine is off. Press Power on.';
    },
  };
}
function setFast(on: boolean) {
  fast = on;
  worker?.postMessage({ type: 'mips', mips: fast ? 4 : 1 });
  ui?.sync();
}

// ---- Theme, loop, debug -----------------------------------------------------------------------------

onThemeChange((t) => {
  const bg = t === 'dark' ? 0x1b1c1f : 0xdfe1e4;
  scene.background = new THREE.Color(bg);
  M.floor.color.set(t === 'dark' ? 0x26272b : 0xd2d4d7);
  M.wall.color.set(t === 'dark' ? 0x2b2c30 : 0xe6e7e9);
  M.plinthTop.color.set(t === 'dark' ? 0x55585e : 0x9a9ea4);
  hemi.intensity = t === 'dark' ? 0.35 : 0.6;
  sun.intensity = t === 'dark' ? 1.8 : 2.4;
  document.body.style.background = `#${bg.toString(16).padStart(6, '0')}`;
});

ui = buildUi();
ui.sync();
resize();
flyTo(HOME, true);
controls.update();

const ready = loadModels().then(() => { carriageX = carriageTarget = carriageFor(0); }).catch((err) => { console.error(err); status = 'Could not load the models'; ui?.sync(); });

function frame(dt: number) {
  stepPrinter(dt);
  stepKeys(dt);
  flickerLamps();
  if (camTween) {
    camTween.t = Math.min(1, camTween.t + dt / 1.2);
    const k = ease(camTween.t);
    camera.position.lerpVectors(camTween.from, camTween.to, k);
    controls.target.lerpVectors(camTween.tFrom, camTween.tTo, k);
    if (camTween.t >= 1) camTween = null;
  }
  controls.update();
  renderer.render(scene, camera);
}
const clock = new THREE.Clock();
renderer.setAnimationLoop(() => frame(Math.min(clock.getDelta(), 0.05)));

// ?debug: window.__pdp7 drives it by hand (a hidden tab gets no animation frames).
if (DEBUG) {
  const yieldTask = () => new Promise((r) => { const ch = new MessageChannel(); ch.port1.onmessage = r; ch.port2.postMessage(0); });
  (window as unknown as { __pdp7: object }).__pdp7 = {
    ready,
    power,
    setFast,
    async advance(sec: number) { for (let t = 0; t < sec; t += 1 / 60) { frame(1 / 60); await yieldTask(); } },
    type(s: string) { for (const ch of s) typeChar(ch); },
    paperText: () => paperLines.map((l) => l.join('').replace(/\s+$/, '')).join('\n'),
    rawText: () => raw,
    state: () => ({ powered, status, col, queue: queue.length, busy: !!busy, lines: paperLines.length, carriageX, platenAngle }),
    paper: () => ({ ...PAPER, fit: paperFit, colPx: [colPx(0), colPx(71)], rowPx0: rowPx(0), pxPerLine: pxPerLine() }),
    workerDebug: () => worker?.postMessage({ type: 'debug' }),
    flyPaper: () => flyTo(paperView(), true),
    calib: drawCalibration,
    camera, controls, parts, keys, scene,
  };
}
