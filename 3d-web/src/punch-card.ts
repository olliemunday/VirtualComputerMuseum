// Punch card exhibit (punch-card.html): how an 80-column card holds text, in 3D.
// A keypunch station punches a typed line into a blank card column by column (the dies fire, chads
// drop into a bin, the character is printed along the top edge), then a column-serial reader pulls
// the card over a lamp: light comes through the holes onto a row of 12 photocells, and each column's
// pattern of lit cells is decoded back into a character on the display.
// Everything is built in code (no models). Units are centimetres; the card is to scale.
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { initTheme, setTheme, getTheme, onThemeChange } from './theme';

// ---- The card and its code ------------------------------------------------------------------------

/** IBM 80-column card: 7 3/8 x 3 1/4 in, 80 columns at 0.087 in, 12 rows at 0.25 in, holes 0.055 x 0.125 in. */
const CARD_L = 18.7325, CARD_H = 8.255;
const COL0 = 0.6375, COL_PITCH = 0.22098;   // centre of column 1 from the left edge; column pitch
const ROW0 = 0.635, ROW_PITCH = 0.635;      // centre of the 12 row from the top edge; row pitch
const HOLE_W = 0.1397, HOLE_H = 0.3175;
const COLS = 80, ROWS = 12;
/** Rows from the top edge down. Index 0 is the 12 row. */
const ROW_NAMES = ['12', '11', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9'];

/** Hollerith code (as on the IBM 026/029 keypunches): characters -> punched row indices. */
const CODE = new Map<string, number[]>();
for (let d = 0; d <= 9; d++) CODE.set(String(d), [d === 0 ? 2 : 2 + d]);
for (let n = 1; n <= 9; n++) CODE.set(String.fromCharCode(64 + n), [0, 2 + n]);   // A-I: 12 + 1..9
for (let n = 1; n <= 9; n++) CODE.set(String.fromCharCode(73 + n), [1, 2 + n]);   // J-R: 11 + 1..9
for (let n = 2; n <= 9; n++) CODE.set(String.fromCharCode(81 + n), [2, 2 + n]);   // S-Z: 0 + 2..9
CODE.set(' ', []);
CODE.set('&', [0]); CODE.set('-', [1]); CODE.set('/', [2, 3]);
CODE.set('.', [0, 5, 10]); CODE.set('$', [1, 5, 10]); CODE.set('*', [1, 6, 10]); CODE.set(',', [2, 5, 10]);
const DECODE = new Map<string, string>();
for (const [ch, rows] of CODE) DECODE.set(rows.join(','), ch);
const CHART = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ&-/.,$*';

const decode = (rows: boolean[]) => DECODE.get(rows.flatMap((on, r) => (on ? [r] : [])).join(',')) ?? null;
const clean = (s: string) => [...s.toUpperCase()].filter((c) => CODE.has(c)).join('').slice(0, COLS);

/** Column centre and row centre in card coordinates (x from the card's middle, z from its middle, +z = bottom edge). */
const colX = (c: number) => -CARD_L / 2 + COL0 + c * COL_PITCH;
const rowZ = (r: number) => -CARD_H / 2 + ROW0 + r * ROW_PITCH;

/** Explanation of a column's punches, for the panel. */
function explain(rows: number[]): string {
  const ch = DECODE.get(rows.join(','));
  if (!rows.length) return 'No holes: a blank column reads as a space.';
  if (ch === undefined) return 'This pattern is not a character in the code: the reader would flag an error.';
  if (rows.length === 1) {
    if (rows[0] === 0) return 'A 12 punch on its own is the ampersand.';
    if (rows[0] === 1) return 'An 11 punch on its own is the minus sign.';
    return `Digits need one hole: a punch in row ${ROW_NAMES[rows[0]]} is the digit ${ch}.`;
  }
  if (rows.length === 2 && rows[0] <= 2) {
    if (ch === '/') return 'Zone 0 with digit 1 is the slash (S starts at 0-2).';
    const zone = ROW_NAMES[rows[0]], digit = ROW_NAMES[rows[1]];
    const group = rows[0] === 0 ? 'A–I' : rows[0] === 1 ? 'J–R' : 'S–Z';
    return `Letters take two holes: a zone punch (${zone}) picks the group ${group}, a digit punch (${digit}) picks the letter. ${zone} + ${digit} = ${ch}.`;
  }
  return `Punctuation takes three holes: a zone, a 3 or 4, and an 8. ${rows.map((r) => ROW_NAMES[r]).join('-')} = ${ch}.`;
}

// ---- Card drawing ---------------------------------------------------------------------------------

const PX_PER_CM = 100;
const TEX_W = Math.round(CARD_L * PX_PER_CM), TEX_H = Math.round(CARD_H * PX_PER_CM);
const CUT = 0.55 * PX_PER_CM;   // the corner cut at the top left

/** Card stock, drawn once: cream with faint fibres. */
const paper = (() => {
  const c = document.createElement('canvas');
  c.width = TEX_W; c.height = TEX_H;
  const g = c.getContext('2d')!;
  g.fillStyle = '#efe5c9';
  g.fillRect(0, 0, TEX_W, TEX_H);
  for (let i = 0; i < 9000; i++) {
    g.fillStyle = Math.random() < 0.5 ? 'rgba(120,96,60,0.06)' : 'rgba(255,255,255,0.10)';
    g.fillRect(Math.random() * TEX_W, Math.random() * TEX_H, 1 + Math.random() * 3, 1);
  }
  return c;
})();

function drawCard(g: CanvasRenderingContext2D, holes: boolean[][] | null, printed: string[] | null) {
  g.clearRect(0, 0, TEX_W, TEX_H);
  g.save();
  g.beginPath();
  g.moveTo(CUT, 0); g.lineTo(TEX_W, 0); g.lineTo(TEX_W, TEX_H); g.lineTo(0, TEX_H); g.lineTo(0, CUT); g.closePath();
  g.clip();
  g.drawImage(paper, 0, 0);
  // Printed digits in every cell of rows 0-9, and column numbers under rows 0 and 9.
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillStyle = '#7a6a55';
  g.font = '600 15px Menlo, Consolas, monospace';
  for (let c = 0; c < COLS; c++) {
    const x = (COL0 + c * COL_PITCH) * PX_PER_CM;
    for (let r = 2; r < ROWS; r++) g.fillText(ROW_NAMES[r], x, (ROW0 + r * ROW_PITCH) * PX_PER_CM);
  }
  g.font = '9px Menlo, Consolas, monospace';
  g.fillStyle = '#8d7d66';
  for (let c = 0; c < COLS; c++) {
    const x = (COL0 + c * COL_PITCH) * PX_PER_CM;
    g.fillText(String(c + 1), x, (ROW0 + 2.5 * ROW_PITCH) * PX_PER_CM);
    g.fillText(String(c + 1), x, (ROW0 + 11.5 * ROW_PITCH) * PX_PER_CM + 3);
  }
  // A rule above the 12 row, under the interpreting strip.
  g.fillStyle = 'rgba(150,120,80,0.35)';
  g.fillRect(CUT, 0.25 * PX_PER_CM + 20, TEX_W - CUT - 20, 1.5);
  // The keypunch prints each character along the top edge, over its column.
  if (printed) {
    g.fillStyle = '#211b14';
    g.font = 'bold 21px Menlo, Consolas, monospace';
    for (let c = 0; c < COLS; c++) if (printed[c] && printed[c] !== ' ') g.fillText(printed[c], (COL0 + c * COL_PITCH) * PX_PER_CM, 0.24 * PX_PER_CM);
  }
  g.restore();
  // Holes go right through: transparent pixels, cut out by alphaTest (in the shadow too).
  if (holes) {
    const w = HOLE_W * PX_PER_CM, h = HOLE_H * PX_PER_CM;
    for (let c = 0; c < COLS; c++) for (let r = 0; r < ROWS; r++) if (holes[c][r]) {
      g.clearRect((COL0 + c * COL_PITCH) * PX_PER_CM - w / 2, (ROW0 + r * ROW_PITCH) * PX_PER_CM - h / 2, w, h);
    }
  }
}

let maxAniso = 1;
/** Pulsing outlines on the cells the challenge wants punched next (one material, pulsed in frame()). */
const ghostMat = new THREE.MeshBasicMaterial({ color: 0xff7a00, transparent: true, opacity: 0.8, depthWrite: false, toneMapped: false });
const ghostGeo = new THREE.PlaneGeometry(COL_PITCH * 0.95, HOLE_H * 1.6);

class Card {
  readonly holes: boolean[][] = Array.from({ length: COLS }, () => new Array(ROWS).fill(false));
  readonly printed: string[] = new Array(COLS).fill(' ');
  readonly mesh: THREE.Mesh;
  private readonly g: CanvasRenderingContext2D;
  private readonly tex: THREE.CanvasTexture;
  state: 'feeding' | 'station' | 'reading' | 'stacked' = 'feeding';
  /** Highlight of the hovered column and cell (children of the mesh). */
  readonly colMark: THREE.Mesh;
  readonly cellMark: THREE.Mesh;
  readonly ghosts: THREE.Mesh[];

  constructor() {
    const canvas = document.createElement('canvas');
    canvas.width = TEX_W; canvas.height = TEX_H;
    this.g = canvas.getContext('2d')!;
    this.tex = new THREE.CanvasTexture(canvas);
    this.tex.colorSpace = THREE.SRGBColorSpace;
    this.tex.anisotropy = maxAniso;
    const mat = new THREE.MeshStandardMaterial({ map: this.tex, alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.82 });
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(CARD_L, CARD_H), mat);
    this.mesh.rotation.x = -Math.PI / 2;
    this.mesh.castShadow = this.mesh.receiveShadow = true;
    this.colMark = new THREE.Mesh(new THREE.PlaneGeometry(COL_PITCH, CARD_H - 0.25),
      new THREE.MeshBasicMaterial({ color: 0x0a84ff, transparent: true, opacity: 0.16, depthWrite: false }));
    this.cellMark = new THREE.Mesh(new THREE.PlaneGeometry(HOLE_W * 1.9, HOLE_H * 1.35),
      new THREE.MeshBasicMaterial({ color: 0x0a84ff, transparent: true, opacity: 0.45, depthWrite: false }));
    this.colMark.position.z = 0.004; this.cellMark.position.z = 0.006;
    this.colMark.visible = this.cellMark.visible = false;
    this.colMark.renderOrder = this.cellMark.renderOrder = 2;
    this.mesh.add(this.colMark, this.cellMark);
    this.ghosts = ROW_NAMES.map(() => {
      const g = new THREE.Mesh(ghostGeo, ghostMat);
      g.visible = false;
      g.renderOrder = 3;
      this.mesh.add(g);
      return g;
    });
    this.redraw();
  }
  redraw() { drawCard(this.g, this.holes, this.printed); this.tex.needsUpdate = true; }
  rowsOf(c: number) { return this.holes[c].flatMap((on, r) => (on ? [r] : [])); }
  lastUsedColumn() { for (let c = COLS - 1; c >= 0; c--) if (this.holes[c].some(Boolean)) return c; return -1; }
  blank() { return this.lastUsedColumn() < 0 && this.printed.every((p) => p === ' '); }
  mark(c: number, r: number) {
    this.colMark.visible = this.cellMark.visible = c >= 0;
    if (c < 0) return;
    // Plane coordinates: x along the card, y up = towards the top edge.
    this.colMark.position.set(colX(c), -0.125, 0.004);
    this.cellMark.position.set(colX(c), -rowZ(r), 0.006);
  }
  /** Show outlines on these rows of column c (or none). */
  setGhosts(c: number, rows: number[]) {
    this.ghosts.forEach((g, r) => {
      g.visible = c >= 0 && rows.includes(r);
      g.position.set(colX(Math.max(c, 0)), -rowZ(r), 0.008);
    });
  }
  dispose() {
    this.mesh.removeFromParent();
    this.tex.dispose();
    this.mesh.geometry.dispose();
    (this.mesh.material as THREE.Material).dispose();
  }
}

// ---- Renderer, scene, lights ----------------------------------------------------------------------

initTheme();
const canvas = document.getElementById('scene') as HTMLCanvasElement;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
maxAniso = renderer.capabilities.getMaxAnisotropy();

const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.45;

const hemi = new THREE.HemisphereLight(0xffffff, 0x8a8170, 0.6);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xfff1dc, 2.4);
sun.position.set(-25, 70, 45);
sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
Object.assign(sun.shadow.camera, { left: -62, right: 62, top: 30, bottom: -30, near: 10, far: 160 });
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.02;
scene.add(sun);
const rimLight = new THREE.DirectionalLight(0xc9dcff, 0.6);
rimLight.position.set(40, 30, -60);
scene.add(rimLight);

const camera = new THREE.PerspectiveCamera(35, 1, 1, 1200);
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.minDistance = 10;
controls.maxDistance = 450;
controls.maxPolarAngle = THREE.MathUtils.degToRad(86);

/** Centre the picture in the part of the window the panel leaves free (left column on wide windows, bottom sheet on narrow ones). */
function resize() {
  const w = innerWidth, h = innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  const panel = document.querySelector<HTMLElement>('.pc');
  if (panel && w > 700) camera.setViewOffset(w, h, -(panel.offsetWidth + 16) / 2, 0, w, h);
  else if (panel) camera.setViewOffset(w, h, 0, panel.offsetHeight / 2, w, h);
  else camera.clearViewOffset();
  camera.updateProjectionMatrix();
}
addEventListener('resize', resize);
resize();

// ---- The machine ----------------------------------------------------------------------------------

/** Where the punch dies and the reader's photocells are, along x. Cards travel towards -x, column 1 first. */
const PX = 14, RX = -16;
const HOPPER_X = 44, STACKER_X = -44;
const DECK_TOP = -0.05;
const BASE_TOP = -12;

const M = {
  base: new THREE.MeshStandardMaterial({ color: 0x3f4c58, roughness: 0.55, metalness: 0.15 }),
  deck: new THREE.MeshStandardMaterial({ color: 0x2c3237, roughness: 0.5, metalness: 0.2 }),
  housing: new THREE.MeshStandardMaterial({ color: 0x5f7b90, roughness: 0.42, metalness: 0.1 }),
  steel: new THREE.MeshStandardMaterial({ color: 0xc8ccd0, roughness: 0.25, metalness: 1 }),
  dark: new THREE.MeshStandardMaterial({ color: 0x1d2227, roughness: 0.5 }),
  glass: new THREE.MeshPhysicalMaterial({ color: 0xdfefff, roughness: 0.05, transparent: true, opacity: 0.16, depthWrite: false, side: THREE.DoubleSide }),
  floor: new THREE.MeshStandardMaterial({ color: 0xd2d4d7, roughness: 0.95 }),
};

function box(w: number, h: number, d: number, mat: THREE.Material, x: number, y: number, z: number, parent: THREE.Object3D = scene) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z);
  m.castShadow = m.receiveShadow = true;
  parent.add(m);
  return m;
}
/** A box from (x0,y0,z0) to (x1,y1,z1). */
const span = (x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, mat: THREE.Material) =>
  box(x1 - x0, y1 - y0, z1 - z0, mat, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);

/** A flat canvas-textured label lying on a top face (text upright as seen from the front) or standing on a front face. */
function label(w: number, h: number, draw: (g: CanvasRenderingContext2D, W: number, H: number) => void, flat: boolean) {
  const PX_CM = 64;
  const c = document.createElement('canvas');
  c.width = Math.round(w * PX_CM); c.height = Math.round(h * PX_CM);
  const g = c.getContext('2d')!;
  draw(g, c.width, c.height);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = maxAniso;
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ map: tex, transparent: true, roughness: 0.6 }));
  if (flat) m.rotation.x = -Math.PI / 2;
  scene.add(m);
  return m;
}

const floor = new THREE.Mesh(new THREE.PlaneGeometry(800, 800), M.floor);
floor.rotation.x = -Math.PI / 2;
floor.position.y = BASE_TOP - 10;
floor.receiveShadow = true;
scene.add(floor);

// Cabinet, pillars, the deck the card slides on (gaps at the punch and the reader) and its guide rails.
span(-56, 56, BASE_TOP - 10, BASE_TOP, -9, 9, M.base);
span(-56.2, 56.2, BASE_TOP - 0.3, BASE_TOP + 0.04, -9.3, 9.3, M.steel).castShadow = false;
for (const x of [-52, 0, 52]) span(x - 1.5, x + 1.5, BASE_TOP, DECK_TOP - 0.8, -8, -5.5, M.base);
const GAP = 1.1;
for (const [x0, x1] of [[-55, RX - GAP], [RX + GAP, PX - GAP], [PX + GAP, 55]]) {
  span(x0, x1, DECK_TOP - 0.8, DECK_TOP, -7.5, 6.5, M.deck);
  for (const z of [-CARD_H / 2 - 0.25, CARD_H / 2 + 0.25]) span(x0, x1, DECK_TOP, DECK_TOP + 0.28, z - 0.12, z + 0.12, M.steel);
}
// Back panel with the reader's display.
span(-36, 36, DECK_TOP - 0.8, 10, -8.8, -7.6, M.housing);
span(-31, 31, 5.4, 9.4, -7.62, -7.5, M.dark);

// -- Hopper (blank cards) and stacker (read cards).
const blankTex = (() => {
  const c = document.createElement('canvas');
  c.width = TEX_W; c.height = TEX_H;
  drawCard(c.getContext('2d')!, null, null);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = maxAniso;
  return t;
})();
const edgeMat = new THREE.MeshStandardMaterial({ color: 0xe6dcc0, roughness: 0.9 });
const STACK_H = 2.2;
const hopperStack = new THREE.Mesh(new THREE.BoxGeometry(CARD_L, 1, CARD_H), [
  edgeMat, edgeMat, new THREE.MeshStandardMaterial({ map: blankTex, roughness: 0.82 }), edgeMat, edgeMat, edgeMat,
]);
hopperStack.castShadow = hopperStack.receiveShadow = true;
scene.add(hopperStack);
let hopperCount = 120;
function setHopper() {
  const h = Math.max(0.05, (hopperCount / 120) * STACK_H);
  hopperStack.scale.y = h;
  hopperStack.position.set(HOPPER_X, DECK_TOP + h / 2, 0);
}
setHopper();
const hopperTop = () => DECK_TOP + hopperStack.scale.y + 0.02;
for (const sx of [HOPPER_X, STACKER_X]) {
  const out = Math.sign(sx);
  span(sx + out * (CARD_L / 2 + 0.2), sx + out * (CARD_L / 2 + 0.6), DECK_TOP, 4, -5, 5, M.housing);
  span(sx - CARD_L / 2, sx + CARD_L / 2, DECK_TOP, 3.2, -5.1, -4.7, M.glass).castShadow = false;
}

// -- Punch station: a bridge over the deck with 12 dies behind a window, and a bin for the chads.
// Each head is an open C-frame: a column at the back and an arm over the card, so the punches and the
// reader's light path stay in view. The arm carries one indicator lamp per row on top.
const PUNCH_ARM = 4.4, READ_ARM = 2.4, ARM_T = 0.5;
function head(x: number, halfW: number, armY: number) {
  span(x - halfW, x + halfW, DECK_TOP, armY + ARM_T, -6.6, -5.2, M.housing);
  span(x - halfW, x + halfW, armY, armY + ARM_T, -5.2, 5.4, M.housing);
}
head(PX, 1.4, PUNCH_ARM);
// The die block the 12 punches slide in, hanging under the arm.
span(PX - 0.5, PX + 0.5, 2.6, PUNCH_ARM, -4.4, 4.4, M.dark);
const CAP = PUNCH_ARM;
const PIN_REST = 0.32, PIN_LEN = CAP - PIN_REST;
const pins = ROW_NAMES.map((_, r) => {
  const p = box(HOLE_W * 0.96, PIN_LEN, HOLE_H * 0.96, M.steel, PX, PIN_REST + PIN_LEN / 2, rowZ(r));
  return p;
});
const BIN = { x0: PX - 3, x1: PX + 3, z0: -4.8, z1: 4.8, y0: BASE_TOP, y1: -4 };
{
  const { x0, x1, z0, z1, y0, y1 } = BIN, t = 0.08;
  for (const [a, b, c, d, e, f] of [[x0, x1, y0, y1, z1 - t, z1], [x0, x1, y0, y1, z0, z0 + t], [x0, x0 + t, y0, y1, z0, z1], [x1 - t, x1, y0, y1, z0, z1]] as const)
    span(a, b, c, d, e, f, M.glass).castShadow = false;
  span(PX - 0.9, PX + 0.9, -4, DECK_TOP - 0.8, -4.6, -4.4, M.steel);   // a chute lip
}

// -- Reader: a lamp under the deck gap, photocells in the head above, a beam per lit cell.
head(RX, 1.4, READ_ARM);
const lampMat = new THREE.MeshStandardMaterial({ color: 0x302010, emissive: 0xffd9a0, emissiveIntensity: 2.4 });
span(RX - 0.35, RX + 0.35, -1.6, -1.2, -4.6, 4.6, lampMat).castShadow = false;
span(RX - 0.9, RX + 0.9, -2.3, -1.6, -5, 5, M.dark);
const lampLight = new THREE.PointLight(0xffd9a0, 30, 9, 2);
lampLight.position.set(RX, -1, 0);
scene.add(lampLight);
const cellMats: THREE.MeshStandardMaterial[] = [];
const beams: THREE.Mesh[] = [];
const beamGeo = new THREE.BoxGeometry(HOLE_W * 1.1, 1, HOLE_H);
for (let r = 0; r < ROWS; r++) {
  const mat = new THREE.MeshStandardMaterial({ color: 0x14202a, roughness: 0.2, emissive: 0x7dff9a, emissiveIntensity: 0 });
  cellMats.push(mat);
  const cell = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.12, 20), mat);
  cell.position.set(RX, READ_ARM - 0.05, rowZ(r));
  scene.add(cell);
  const beam = new THREE.Mesh(beamGeo, new THREE.MeshBasicMaterial({ color: 0xffe2b0, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
  beam.scale.y = READ_ARM - 0.1;
  beam.position.set(RX, 0.01 + (READ_ARM - 0.1) / 2, rowZ(r));
  scene.add(beam);
  beams.push(beam);
}

// Indicator lamps on top of each head, one per row, with the row names beside them.
function indicators(x: number, top: number, color: number) {
  const mats: THREE.MeshStandardMaterial[] = [];
  for (let r = 0; r < ROWS; r++) {
    const mat = new THREE.MeshStandardMaterial({ color: 0x2a2a2a, roughness: 0.3, emissive: color, emissiveIntensity: 0 });
    const led = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.1, 20), mat);
    led.position.set(x + 0.7, top + 0.05, rowZ(r));
    scene.add(led);
    mats.push(mat);
  }
  const l = label(1.3, 12.4, (g, W, H) => {
    g.fillStyle = '#e9eef2';
    g.font = `bold ${Math.round(0.36 * 64)}px Menlo, Consolas, monospace`;
    g.textAlign = 'right'; g.textBaseline = 'middle';
    for (let r = 0; r < ROWS; r++) g.fillText(ROW_NAMES[r], W - 4, ((rowZ(r) + 6) / 12.4) * H);
  }, true);
  l.position.set(x - 0.4, top + 0.01, 0.2);
  return mats;
}
const punchLeds = indicators(PX, PUNCH_ARM + ARM_T, 0xff5a3c);
const readLeds = indicators(RX, READ_ARM + ARM_T, 0x7dff9a);
for (const [x, w, text, y] of [[PX, 2.8, 'PUNCH', PUNCH_ARM + ARM_T / 2], [RX, 2.8, 'READ', READ_ARM + ARM_T / 2]] as const) {
  const l = label(w, 0.45, (g, W, H) => {
    g.fillStyle = '#e9eef2';
    g.font = `600 ${Math.round(H * 0.72)}px -apple-system, system-ui, sans-serif`;
    g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(text, W / 2, H / 2);
  }, false);
  l.position.set(x, y, 5.42);
}

// The reader's display: an amber VFD-style strip on the back panel.
const display = (() => {
  const c = document.createElement('canvas');
  c.width = 2048; c.height = 132;
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = maxAniso;
  const m = new THREE.Mesh(new THREE.PlaneGeometry(60, 3.87), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false }));
  m.position.set(0, 7.4, -7.48);
  scene.add(m);
  return { g: c.getContext('2d')!, tex, w: c.width, h: c.height };
})();
function drawDisplay(text: string, cursor: boolean) {
  const { g, w, h } = display;
  g.fillStyle = '#120c04';
  g.fillRect(0, 0, w, h);
  g.font = `${Math.round(h * 0.82)}px VT323, Menlo, monospace`;
  g.textBaseline = 'middle';
  g.shadowColor = 'rgba(255,170,40,0.8)';
  g.shadowBlur = 14;
  g.fillStyle = '#ffb43c';
  const line = `READ> ${text}${cursor ? '█' : ' '}`;
  const cw = g.measureText('M').width;
  const fit = Math.floor((w - 40) / cw);
  g.fillText(line.length > fit ? line.slice(line.length - fit) : line, 20, h / 2 + 4);
  g.shadowBlur = 0;
  display.tex.needsUpdate = true;
}

// ---- Chads ----------------------------------------------------------------------------------------

const MAX_CHADS = 900;
const chadMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(HOLE_W, 0.018, HOLE_H), new THREE.MeshStandardMaterial({ color: 0xece2c4, roughness: 0.85 }), MAX_CHADS);
chadMesh.count = 0;
chadMesh.castShadow = true;
chadMesh.frustumCulled = false;
scene.add(chadMesh);
type Chad = { p: THREE.Vector3; v: THREE.Vector3; q: THREE.Quaternion; w: THREE.Vector3; resting: boolean };
const chads: Chad[] = [];
let chadNext = 0;
const HEAP_N = 12;
const heap = new Float32Array(HEAP_N * HEAP_N);
function spawnChad(r: number) {
  const ch: Chad = {
    p: new THREE.Vector3(PX, DECK_TOP - 0.1, rowZ(r)),
    v: new THREE.Vector3((Math.random() - 0.5) * 6, -25 - Math.random() * 15, (Math.random() - 0.5) * 6),
    q: new THREE.Quaternion(),
    w: new THREE.Vector3((Math.random() - 0.5) * 30, (Math.random() - 0.5) * 30, (Math.random() - 0.5) * 30),
    resting: false,
  };
  if (chads.length < MAX_CHADS) chads.push(ch); else chads[chadNext] = ch;
  chadNext = (chadNext + 1) % MAX_CHADS;
  chadMesh.count = chads.length;
}
const _m = new THREE.Matrix4(), _dq = new THREE.Quaternion(), _e = new THREE.Euler(), ONE = new THREE.Vector3(1, 1, 1);
function stepChads(dt: number) {
  const pad = 0.15;
  for (let i = 0; i < chads.length; i++) {
    const c = chads[i];
    if (!c.resting) {
      c.v.y -= 320 * dt;
      c.v.multiplyScalar(1 - 1.5 * dt);   // air drag: a chad is light
      c.p.addScaledVector(c.v, dt);
      _dq.setFromEuler(_e.set(c.w.x * dt, c.w.y * dt, c.w.z * dt));
      c.q.multiply(_dq);
      if (c.p.y < -4) {   // inside the bin: keep off its walls
        if (c.p.x < BIN.x0 + pad || c.p.x > BIN.x1 - pad) { c.p.x = THREE.MathUtils.clamp(c.p.x, BIN.x0 + pad, BIN.x1 - pad); c.v.x *= -0.4; }
        if (c.p.z < BIN.z0 + pad || c.p.z > BIN.z1 - pad) { c.p.z = THREE.MathUtils.clamp(c.p.z, BIN.z0 + pad, BIN.z1 - pad); c.v.z *= -0.4; }
      }
      const hx = Math.min(HEAP_N - 1, Math.max(0, Math.floor(((c.p.x - BIN.x0) / (BIN.x1 - BIN.x0)) * HEAP_N)));
      const hz = Math.min(HEAP_N - 1, Math.max(0, Math.floor(((c.p.z - BIN.z0) / (BIN.z1 - BIN.z0)) * HEAP_N)));
      const restY = BIN.y0 + 0.02 + heap[hx * HEAP_N + hz];
      if (c.p.y <= restY) {
        c.p.y = restY;
        c.resting = true;
        heap[hx * HEAP_N + hz] = Math.min(2.5, heap[hx * HEAP_N + hz] + 0.012);
        // Settle flat-ish, at a random turn.
        c.q.setFromEuler(_e.set((Math.random() - 0.5) * 0.5, Math.random() * Math.PI * 2, (Math.random() - 0.5) * 0.5));
      }
    }
    _m.compose(c.p, c.q, ONE);
    chadMesh.setMatrixAt(i, _m);
  }
  chadMesh.instanceMatrix.needsUpdate = true;
}

// ---- Animation sequencing -------------------------------------------------------------------------

let speed = 1;
let generation = 0;
class Aborted extends Error {}
type Anim = { dur: number; t: number; fn: (k: number) => void; done: () => void; fail: (e: Error) => void };
const anims: Anim[] = [];
/** Runs fn(0..1) over `dur` seconds of demo time (scaled by the speed slider). */
function animate(dur: number, fn: (k: number) => void): Promise<void> {
  const gen = generation;
  return new Promise((done, fail) => {
    if (gen !== generation) return fail(new Aborted());
    anims.push({ dur: Math.max(dur, 1e-4), t: 0, fn, done, fail });
  });
}
function stepAnims(dt: number) {
  for (let i = anims.length - 1; i >= 0; i--) {
    const a = anims[i];
    a.t += dt * speed;
    const k = Math.min(1, a.t / a.dur);
    a.fn(k);
    if (k >= 1) { anims.splice(i, 1); a.done(); }
  }
}
const ease = (k: number) => (k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2);
const lerp = THREE.MathUtils.lerp;

// ---- State ----------------------------------------------------------------------------------------

let card: Card | null = null;
const stacked: Card[] = [];
let busy = false;
let phase: 'idle' | 'punch' | 'read' = 'idle';
let readLine = '';
const readLines: string[] = [];
/** The column whose code the panel shows (being punched, being read, or hovered). */
let focus: { card: Card; col: number } | null = null;

/** Card x that puts column c under the punch dies / over the reader's cells. */
const atPunch = (c: number) => PX - colX(c);
const atReader = (c: number) => RX - colX(c);

async function feedCard(at = atPunch(0)) {
  const c = new Card();
  scene.add(c.mesh);
  card = c;
  hopperCount = hopperCount > 1 ? hopperCount - 1 : 120;   // the hopper is refilled when it runs out
  setHopper();
  const y0 = hopperTop(), x1 = at;
  c.mesh.position.set(HOPPER_X, y0, 0);
  await animate(1.0, (k) => {
    const e = ease(k);
    c.mesh.position.x = lerp(HOPPER_X, x1, e);
    c.mesh.position.y = lerp(y0, 0, Math.min(1, k * 2.2));
  });
  c.state = 'station';
}

async function toStacker(c: Card, dur: number) {
  c.state = 'reading';
  const x0 = c.mesh.position.x, y1 = DECK_TOP + 0.03 + stacked.length * 0.025;
  await animate(dur, (k) => {
    c.mesh.position.x = lerp(x0, STACKER_X, ease(k));
    c.mesh.position.y = lerp(0, y1, k);
  });
  c.state = 'stacked';
  c.mark(-1, 0);
  stacked.push(c);
  while (stacked.length > 10) stacked.shift()!.dispose();
}

function setLeds(mats: THREE.MeshStandardMaterial[], rows: number[], on: number) {
  mats.forEach((m, r) => (m.emissiveIntensity = rows.includes(r) ? on : 0));
}

async function punchText(text: string) {
  if (!card || card.state !== 'station' || !card.blank()) {
    if (card && card.state === 'station') await toStacker(card, 0.8);
    await feedCard();
  }
  const c = card!;
  for (let col = 0; col < text.length; col++) {
    const ch = text[col];
    const rows = CODE.get(ch) ?? [];
    focus = { card: c, col };
    ui.status(`Punching column ${col + 1} of ${text.length}: “${ch === ' ' ? 'space' : ch}”`);
    updateCodePanel(rows, ch);
    const x0 = c.mesh.position.x, x1 = atPunch(col);
    await animate(rows.length ? 0.09 : 0.06, (k) => (c.mesh.position.x = lerp(x0, x1, ease(k))));
    if (!rows.length) continue;
    await animate(0.07, (k) => {
      for (const r of rows) pins[r].position.y = PIN_REST + PIN_LEN / 2 - k * 0.85;
      setLeds(punchLeds, rows, 3 * k);
    });
    for (const r of rows) { c.holes[col][r] = true; spawnChad(r); }
    c.printed[col] = ch;
    c.redraw();
    await animate(0.09, (k) => {
      for (const r of rows) pins[r].position.y = PIN_REST + PIN_LEN / 2 - (1 - k) * 0.85;
      setLeds(punchLeds, rows, 3 * (1 - k));
    });
  }
  // Release: the card runs out past the dies.
  ui.status('Card released. Feed it to the reader, or click a cell to punch it by hand.');
  const x0 = c.mesh.position.x, x1 = atPunch(COLS - 1) - 1.2;
  await animate(0.7, (k) => (c.mesh.position.x = lerp(x0, x1, ease(k))));
  setLeds(punchLeds, [], 0);
}

async function readCard() {
  const c = card;
  if (!c || c.state !== 'station') return;
  c.state = 'reading';
  c.mark(-1, 0);
  const last = c.lastUsedColumn();
  readLine = '';
  drawDisplay(readLine, true);
  const x0 = c.mesh.position.x, xs = atReader(0) + 0.6;
  ui.status('Feeding the card to the reader…');
  await animate(0.9, (k) => (c.mesh.position.x = lerp(x0, xs, ease(k))));
  // Constant speed over the columns: the photocells (stepReader) see whatever is over them each frame;
  // the character is latched as each column's centre passes the read line.
  for (let col = 0; col <= last; col++) {
    const a = c.mesh.position.x, b = atReader(col);
    await animate(col === 0 ? 0.25 : 0.13, (k) => (c.mesh.position.x = lerp(a, b, k)));
    const rows = c.rowsOf(col);
    const ch = decode(c.holes[col]) ?? '�';
    readLine += ch;
    focus = { card: c, col };
    updateCodePanel(rows, ch);
    ui.status(`Reading column ${col + 1}: cells ${rows.length ? rows.map((r) => ROW_NAMES[r]).join(', ') : 'none'} lit → “${ch === ' ' ? 'space' : ch}”`);
    drawDisplay(readLine, true);
  }
  readLines.push(last < 0 ? '(blank card)' : readLine.trimEnd());
  ui.output();
  drawDisplay(readLine.trimEnd(), false);
  ui.status(last < 0 ? 'A blank card: no light got through anywhere.' : `Read “${readLine.trimEnd()}”. The card goes to the stacker.`);
  await toStacker(c, 1.0);
  card = null;
}

/** Lights the photocells (and the beams) under whatever part of a card is over the reader right now. */
function stepReader() {
  const lit = new Array(ROWS).fill(false);
  const c = card && card.state === 'reading' ? card : null;
  if (c) {
    const lx = RX - c.mesh.position.x;   // the read line in card coordinates
    const col = Math.round((lx + CARD_L / 2 - COL0) / COL_PITCH);
    if (col >= 0 && col < COLS && Math.abs(lx - colX(col)) < HOLE_W / 2) for (let r = 0; r < ROWS; r++) lit[r] = c.holes[col][r];
  }
  // With no card over the lamp, all 12 cells see light.
  const cardOver = c ? Math.abs(RX - c.mesh.position.x) < CARD_L / 2 : false;
  for (let r = 0; r < ROWS; r++) {
    // Over a card: only the cells under holes see the lamp. With nothing over the lamp they all do (shown dimmed).
    const v = cardOver ? (lit[r] ? 1 : 0) : 0.3;
    const beam = beams[r].material as THREE.MeshBasicMaterial;
    cellMats[r].emissiveIntensity = lerp(cellMats[r].emissiveIntensity, v * 3, 0.5);
    beam.opacity = lerp(beam.opacity, v * 0.85, 0.5);
    readLeds[r].emissiveIntensity = cellMats[r].emissiveIntensity;
  }
}

async function run(job: () => Promise<void>, which: 'idle' | 'punch' | 'read') {
  if (busy) return;
  busy = true; phase = which;
  ui.tip(null);
  card?.mark(-1, 0);
  ui.sync();
  cameraAuto();
  try { await job(); } catch (e) { if (!(e instanceof Aborted)) throw e; }
  busy = false; phase = 'idle';
  ui.sync();
  gameUpdate();
  cameraAuto();
}

// ---- Challenge ------------------------------------------------------------------------------------
// Punch a given word by hand, cell by cell, then feed the card to the reader to check it. Deliberately
// easy: outlines show the next holes, each letter box turns green as its column comes right, and a
// failed card is duplicated (its correct columns copied onto a fresh card, as a keypunch could).

const ROUNDS = ['7', 'HI', 'CAT', '42', 'PUNCH'];
/** The card waits clear of the punch head, where every cell can be clicked. */
const CHALLENGE_X = PX + 1.6 + CARD_L / 2;
let game: { round: number; won: boolean; done: boolean } | null = null;
let showGhosts = true;

type ColState = 'ok' | 'bad' | 'todo';
const sameRows = (a: number[], b: number[]) => a.length === b.length && a.every((r, i) => r === b[i]);
const rowList = (rows: number[]) => rows.map((r) => ROW_NAMES[r]).join(rows.length === 2 ? ' and ' : ', ');

function gameUpdate() {
  if (!game) return;
  const target = ROUNDS[game.round];
  const c = card && card.state === 'station' ? card : null;
  const states: ColState[] = [...target].map((ch, i) => {
    if (game!.won) return 'ok';
    if (!c) return 'todo';
    const have = c.rowsOf(i), want = CODE.get(ch)!;
    if (sameRows(have, want)) return 'ok';
    return have.every((r) => want.includes(r)) ? 'todo' : 'bad';
  });
  // Holes past the end of the word count as mistakes too.
  let stray = -1;
  if (c) for (let i = target.length; i < COLS; i++) if (c.holes[i].some(Boolean)) { stray = i; break; }
  const bad = states.indexOf('bad');
  const cur = states.indexOf('todo');
  let task: string;
  let ghostCol = -1, ghostRows: number[] = [];
  if (game.done) task = 'You punched every word. That is the whole idea: digits are one hole, letters are a zone hole plus a digit hole, and the reader turns light through the holes back into text.';
  else if (game.won) task = `The reader read “${target}”. Well punched!`;
  else if (!c) task = busy ? '' : 'Waiting for a card…';
  else if (bad >= 0 || stray >= 0) {
    const col = bad >= 0 ? bad : stray;
    const extra = c.rowsOf(col).filter((r) => bad < 0 || !CODE.get(target[col])!.includes(r));
    task = `Column ${col + 1} has a hole that shouldn't be there (row ${rowList(extra)}). Click it again to fill it in. On a real card you'd have to start a new one!`;
    ghostCol = col; ghostRows = extra;
  } else if (cur >= 0) {
    const ch = target[cur], want = CODE.get(ch)!, have = c.rowsOf(cur);
    const left = want.filter((r) => !have.includes(r));
    const how = want.length === 1 ? `A digit is a single hole, in row ${ROW_NAMES[want[0]]}.`
      : `A letter is two holes: zone row ${ROW_NAMES[want[0]]} and digit row ${ROW_NAMES[want[1]]}.`;
    task = `Column ${cur + 1}: punch “${ch}”. ${how}${have.length ? ` Now row ${rowList(left)}.` : ''}`;
    ghostCol = cur; ghostRows = left;
  } else task = 'Every column matches. Press Read card to check it in the reader.';
  if (c) c.setGhosts(showGhosts && !busy ? ghostCol : -1, ghostRows);
  ui.game(target, states, bad >= 0 ? bad : cur, task);
}

function startRound(round: number) {
  game = { round, won: false, done: false };
  run(async () => {
    if (card && card.state === 'station') await toStacker(card, 0.8);
    await feedCard(CHALLENGE_X);
  }, 'idle');
  ui.status(`Round ${round + 1} of ${ROUNDS.length}. Click the cells on the card to punch holes.`);
}

async function gameRead() {
  if (!game || !card) return;
  const target = ROUNDS[game.round];
  const old = card;
  const good = [...target].map((ch, i) => sameRows(old.rowsOf(i), CODE.get(ch)!));
  old.setGhosts(-1, []);
  await readCard();
  const got = readLine.trimEnd();
  if (got === target) {
    game.won = true;
    game.done = game.round === ROUNDS.length - 1;
    drawDisplay(`${got}   MATCH!`, false);
    ui.status(game.done ? 'All five words read correctly.' : `Correct! The reader read “${got}”.`);
    return;
  }
  ui.status(`The reader read “${got || 'nothing'}”, not “${target}”. A keypunch can duplicate a card, so your correct columns are copied onto a fresh one.`);
  await feedCard(CHALLENGE_X);
  const c = card!;
  good.forEach((ok, i) => { if (ok) c.holes[i] = [...old.holes[i]]; });
  c.redraw();
}

function setMode(mode: 'free' | 'game') {
  if (busy) return;
  ui.mode(mode);
  view = 'auto';
  ui.syncView();
  if (mode === 'game') startRound(0);
  else {
    game = null;
    card?.setGhosts(-1, []);
    ui.status('Free play: type a line and press Punch, or click cells to punch them by hand.');
    cameraAuto();
  }
}

// ---- Camera ---------------------------------------------------------------------------------------

type ViewId = 'auto' | 'machine' | 'punch' | 'reader' | 'card';
const VIEWS: Record<Exclude<ViewId, 'auto'>, { pos: [number, number, number]; target: [number, number, number] }> = {
  machine: { pos: [16, 50, 80], target: [0, -3, 0] },
  punch: { pos: [PX - 13, 11, 19], target: [PX - 2.5, 0.8, 0] },
  reader: { pos: [RX - 12, 8, 18], target: [RX - 0.5, 0.8, 0] },
  // The first columns of the challenge card, close up (the words are at most 5 letters).
  card: { pos: [CHALLENGE_X - CARD_L / 2 + 2.6, 30, 5], target: [CHALLENGE_X - CARD_L / 2 + 2.6, 0, 0] },
};
let view: ViewId = 'auto';
let camTween: { from: THREE.Vector3; to: THREE.Vector3; tFrom: THREE.Vector3; tTo: THREE.Vector3; t: number } | null = null;
function flyTo(v: Exclude<ViewId, 'auto'>, instant = false) {
  const to = new THREE.Vector3(...VIEWS[v].pos), tTo = new THREE.Vector3(...VIEWS[v].target);
  // Stand back far enough that the subject's width fits the part of the window the panel leaves free.
  const panel = document.querySelector<HTMLElement>('.pc');
  const freeW = innerWidth > 700 && panel ? innerWidth - panel.offsetWidth - 32 : innerWidth;
  const freeH = innerWidth > 700 || !panel ? innerHeight : innerHeight - panel.offsetHeight;
  const halfW = v === 'machine' ? 57 : 10;
  const tanH = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * (freeW / freeH) * (freeH / innerHeight);
  const tanV = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * (freeH / innerHeight);
  const need = v === 'card' ? Math.max(3.6 / tanH, 5.6 / tanV) : halfW / tanH + (v === 'machine' ? 0 : 4);
  const dir = to.clone().sub(tTo);
  to.copy(tTo).addScaledVector(dir.normalize(), need);
  if (instant) { camera.position.copy(to); controls.target.copy(tTo); camTween = null; return; }
  camTween = { from: camera.position.clone(), to, tFrom: controls.target.clone(), tTo, t: 0 };
}
function cameraAuto() {
  if (view !== 'auto') return;
  flyTo(phase === 'punch' ? 'punch' : phase === 'read' ? 'reader' : game && !game.won ? 'card' : 'machine');
}
// Dragging or zooming takes the camera over (a plain click, such as punching a cell, does not).
let dragFrom: { x: number; y: number } | null = null;
function takeCamera() {
  camTween = null;
  if (view === 'auto') { view = 'machine'; ui.syncView(); }
}
canvas.addEventListener('pointerdown', (e) => { dragFrom = { x: e.clientX, y: e.clientY }; });
canvas.addEventListener('pointermove', (e) => {
  if (dragFrom && e.buttons && Math.hypot(e.clientX - dragFrom.x, e.clientY - dragFrom.y) > 5) { dragFrom = null; takeCamera(); }
});
addEventListener('pointerup', () => { dragFrom = null; });
canvas.addEventListener('wheel', takeCamera, { passive: true });

// ---- Panel ----------------------------------------------------------------------------------------

const CSS = `
@font-face { font-family: 'VT323'; src: url('/fonts/VT323-Regular.ttf') format('truetype'); font-display: swap; }
:root { --pc-panel: rgba(255,255,255,.82); --pc-fg: #1d1d1f; --pc-dim: #6e6e73; --pc-line: rgba(0,0,0,.1); --pc-field: #fff;
  --pc-accent: #0a64d8; --pc-cell: #efe5c9; --pc-cell-ink: #8a7a62; --pc-hole: #1d1d1f; --pc-shadow: 0 1px 2px rgba(0,0,0,.06), 0 6px 24px rgba(0,0,0,.12); }
html[data-theme=dark] { --pc-panel: rgba(36,36,40,.84); --pc-fg: #f5f5f7; --pc-dim: #98989f; --pc-line: rgba(255,255,255,.1); --pc-field: #1c1c1f;
  --pc-accent: #5eb0ff; --pc-cell: #3a362c; --pc-cell-ink: #a99a80; --pc-hole: #0b0b0c; --pc-shadow: inset 0 0 0 .5px rgba(255,255,255,.08), 0 6px 24px rgba(0,0,0,.4); }
.pc { position: fixed; top: 16px; left: 16px; width: 330px; max-height: calc(100vh - 32px); overflow-y: auto; box-sizing: border-box;
  padding: 16px 18px 18px; border-radius: 16px; background: var(--pc-panel); color: var(--pc-fg); box-shadow: var(--pc-shadow);
  -webkit-backdrop-filter: blur(18px) saturate(1.4); backdrop-filter: blur(18px) saturate(1.4); font: 13px/1.4 -apple-system, system-ui, sans-serif; }
.pc-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; }
.pc a.pc-back { color: var(--pc-accent); text-decoration: none; font-weight: 500; }
.pc a.pc-back:hover { text-decoration: underline; }
.pc-icon { display: grid; place-items: center; width: 30px; height: 30px; padding: 0; border: 0; border-radius: 50%; cursor: pointer; color: var(--pc-fg); background: var(--pc-line); }
.pc-icon svg { width: 16px; height: 16px; }
.pc h1 { margin: 2px 0 4px; font: 400 38px/1 VT323, ui-monospace, Menlo, monospace; }
.pc p { margin: 0 0 10px; color: var(--pc-dim); }
.pc label.pc-lab { display: flex; justify-content: space-between; font-size: 11px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--pc-dim); margin: 12px 0 5px; }
.pc input[type=text] { width: 100%; box-sizing: border-box; padding: 8px 10px; border: 1px solid var(--pc-line); border-radius: 9px; background: var(--pc-field);
  color: var(--pc-fg); font: 15px Menlo, Consolas, monospace; text-transform: uppercase; }
.pc input[type=text]:focus { outline: none; border-color: var(--pc-accent); box-shadow: 0 0 0 3px color-mix(in srgb, var(--pc-accent) 25%, transparent); }
.pc-hint { font-size: 11.5px; color: var(--pc-dim); margin-top: 4px; }
.pc-row { display: flex; gap: 8px; margin-top: 10px; }
.pc button.pc-btn { flex: 1; padding: 8px 6px; border: 0; border-radius: 9px; cursor: pointer; font: 600 13px -apple-system, system-ui, sans-serif;
  color: var(--pc-fg); background: var(--pc-line); }
.pc button.pc-btn.pc-primary { color: #fff; background: #0a64d8; }
.pc button.pc-btn:disabled { opacity: .4; cursor: default; }
.pc button:focus-visible { outline: 2px solid var(--pc-accent); outline-offset: 2px; }
.pc-speed { display: flex; align-items: center; gap: 8px; margin-top: 10px; color: var(--pc-dim); font-size: 12px; }
.pc-speed input { flex: 1; }
.pc-status { min-height: 2.8em; margin-top: 10px; padding: 8px 10px; border-radius: 9px; background: var(--pc-line); font-size: 12.5px; }
.pc-code { display: flex; gap: 14px; align-items: stretch; margin-top: 4px; }
.pc-strip { display: grid; grid-template-columns: auto 18px; gap: 2px 5px; align-items: center; padding: 6px 8px; border-radius: 6px; background: var(--pc-cell); }
.pc-strip span { font: 10px Menlo, monospace; color: var(--pc-cell-ink); text-align: right; }
.pc-strip i { display: block; width: 7px; height: 12px; margin: 0 auto; border-radius: 1.5px; background: rgba(120,100,70,.18); }
.pc-strip i.on { background: var(--pc-hole); box-shadow: 0 0 0 1px rgba(0,0,0,.2); }
.pc-big { font: 400 64px/1 VT323, ui-monospace, Menlo, monospace; min-width: 40px; }
.pc-expl { font-size: 12.5px; color: var(--pc-fg); }
.pc-out { margin-top: 2px; padding: 8px 10px; border-radius: 9px; background: #120c04; color: #ffb43c; font: 20px/1.1 VT323, Menlo, monospace; min-height: 1.2em;
  text-shadow: 0 0 6px rgba(255,170,40,.6); word-break: break-all; }
.pc details { margin-top: 12px; }
.pc summary { cursor: pointer; font-size: 11px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--pc-dim); }
.pc-chart { overflow-x: auto; margin-top: 8px; padding-bottom: 4px; }
.pc-chart table { border-collapse: collapse; font: 10px Menlo, monospace; background: var(--pc-cell); border-radius: 6px; }
.pc-chart th { padding: 3px 0 2px; width: 10px; color: var(--pc-fg); font-weight: 700; }
.pc-chart td { padding: 1px 0; text-align: center; color: var(--pc-cell-ink); }
.pc-chart td.l { padding: 0 4px 0 6px; text-align: right; }
.pc-chart td b { display: inline-block; width: 5px; height: 9px; border-radius: 1px; background: var(--pc-hole); vertical-align: middle; }
.pc-chart .cur { background: color-mix(in srgb, var(--pc-accent) 22%, transparent); }
.pc-views, .pc-modes { display: flex; margin-top: 12px; padding: 2px; border-radius: 9px; background: var(--pc-line); }
.pc-views button, .pc-modes button { flex: 1; padding: 5px 0; border: 0; border-radius: 7px; cursor: pointer; font: 500 12px -apple-system, system-ui, sans-serif; color: var(--pc-fg); background: none; }
.pc-views button[aria-pressed=true], .pc-modes button[aria-pressed=true] { background: var(--pc-field); box-shadow: 0 1px 2px rgba(0,0,0,.15); }
.pc-tip { position: fixed; z-index: 5; pointer-events: none; padding: 6px 9px; border-radius: 8px; background: rgba(20,20,22,.88); color: #f5f5f7;
  font: 12px/1.35 -apple-system, system-ui, sans-serif; white-space: pre; transform: translate(14px, 14px); }
.pc-tip[hidden] { display: none; }
.pc-modes { margin: 4px 0 2px; }
.pc[data-mode=game] .pc-free, .pc[data-mode=free] .pc-game { display: none; }
.pc-target { display: flex; flex-wrap: wrap; gap: 6px; margin: 2px 0 10px; }
.pc-target b { display: grid; place-items: center; width: 36px; height: 44px; border-radius: 8px; border: 2px solid transparent; box-sizing: border-box;
  font: 400 32px/1 VT323, ui-monospace, Menlo, monospace; color: var(--pc-fg); background: var(--pc-cell); transition: background .2s, border-color .2s; }
.pc-target b.cur { border-color: #ff9f0a; }
.pc-target b.ok { color: #fff; background: #2f9e57; }
.pc-target b.bad { color: #fff; background: #d9453b; }
.pc-task { min-height: 2.8em; padding: 8px 10px; border-radius: 9px; font-size: 13px; background: color-mix(in srgb, #ff9f0a 16%, transparent); }
.pc-check { display: flex; align-items: center; gap: 6px; margin-top: 8px; font-size: 12.5px; color: var(--pc-dim); cursor: pointer; }
@media (max-width: 700px) {
  .pc { top: auto; bottom: 0; left: 0; width: 100%; max-height: 48vh; border-radius: 16px 16px 0 0; padding: 12px 16px calc(16px + env(safe-area-inset-bottom)); }
  .pc h1 { font-size: 30px; }
  .pc-lede { display: none; }
}
`;

const SUN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/></svg>';
const MOON = '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M20.3 14.6A8.5 8.5 0 0 1 9.4 3.7a8.5 8.5 0 1 0 10.9 10.9z"/></svg>';

const ui = (() => {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
  const root = document.createElement('aside');
  root.className = 'pc';
  root.innerHTML = `
    <div class="pc-top"><a class="pc-back" href="/">← Virtual Computer Museum</a><button type="button" class="pc-icon pc-theme"></button></div>
    <h1>Punch cards</h1>
    <div class="pc-modes" role="group" aria-label="Mode"><button type="button" data-m="free" aria-pressed="true">Free play</button><button type="button" data-m="game" aria-pressed="false">Challenge</button></div>
    <p class="pc-lede">Before screens and disks, text went into a computer on cards. An 80-column card holds one character per column, as a pattern of holes in 12 rows. Punch a line, then feed it to the reader: light through the holes tells it what you typed.</p>
    <div class="pc-free">
    <label class="pc-lab" for="pc-text"><span>Your line</span><span class="pc-count"></span></label>
    <input id="pc-text" type="text" maxlength="80" autocomplete="off" spellcheck="false" value="HELLO, WORLD 1928" />
    <div class="pc-hint">Letters, digits, space and &amp; - / . , $ *</div>
    <div class="pc-row">
      <button type="button" class="pc-btn pc-primary pc-punch">Punch</button>
      <button type="button" class="pc-btn pc-read">Read</button>
      <button type="button" class="pc-btn pc-new">New card</button>
    </div>
    </div>
    <div class="pc-game">
      <label class="pc-lab"><span>Punch this word</span><span class="pc-round"></span></label>
      <div class="pc-target"></div>
      <div class="pc-task"></div>
      <label class="pc-check"><input type="checkbox" class="pc-ghosts" checked /> Show where to punch</label>
      <div class="pc-row">
        <button type="button" class="pc-btn pc-primary pc-gread">Read card</button>
        <button type="button" class="pc-btn pc-gnew">Start over</button>
      </div>
    </div>
    <div class="pc-speed"><span>Speed</span><input type="range" min="-2" max="2" step="0.25" value="0" aria-label="Speed" /><span class="pc-speedv">1×</span></div>
    <div class="pc-status"></div>
    <label class="pc-lab"><span>Column code</span><span class="pc-colno"></span></label>
    <div class="pc-code"><div class="pc-strip"></div><div><div class="pc-big"></div><div class="pc-expl"></div></div></div>
    <label class="pc-lab"><span>Reader output</span></label>
    <div class="pc-out"></div>
    <details><summary>Code chart</summary><div class="pc-chart"></div></details>
    <div class="pc-views" role="group" aria-label="Camera">
      <button type="button" data-v="auto">Auto</button><button type="button" data-v="machine">Machine</button><button type="button" data-v="punch">Punch</button><button type="button" data-v="reader">Reader</button>
    </div>`;
  root.dataset.mode = 'free';
  document.body.appendChild(root);
  const $ = <T extends HTMLElement>(s: string) => root.querySelector<T>(s)!;
  const input = $<HTMLInputElement>('#pc-text');
  const count = $('.pc-count');
  const punchBtn = $<HTMLButtonElement>('.pc-punch'), readBtn = $<HTMLButtonElement>('.pc-read'), newBtn = $<HTMLButtonElement>('.pc-new');
  const statusEl = $('.pc-status'), out = $('.pc-out');
  const tip = document.createElement('div');
  tip.className = 'pc-tip';
  tip.hidden = true;
  document.body.appendChild(tip);

  const themeBtn = $<HTMLButtonElement>('.pc-theme');
  themeBtn.addEventListener('click', () => setTheme(getTheme() === 'dark' ? 'light' : 'dark'));
  onThemeChange((t) => {
    themeBtn.innerHTML = t === 'dark' ? SUN : MOON;
    themeBtn.setAttribute('aria-label', t === 'dark' ? 'Switch to light mode' : 'Switch to dark mode');
  });

  const syncInput = () => {
    const v = clean(input.value);
    if (v !== input.value.toUpperCase()) {
      const pos = input.selectionStart;
      input.value = v;
      if (pos !== null) input.setSelectionRange(Math.min(pos, v.length), Math.min(pos, v.length));
    }
    count.textContent = `${v.length} / 80`;
  };
  input.addEventListener('input', syncInput);
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') punchBtn.click(); });
  syncInput();

  punchBtn.addEventListener('click', () => {
    const text = clean(input.value).replace(/\s+$/, '');
    if (!text) { statusEl.textContent = 'Type something to punch first.'; return; }
    run(() => punchText(text), 'punch');
  });
  readBtn.addEventListener('click', () => run(readCard, 'read'));
  newBtn.addEventListener('click', () => run(async () => {
    if (card && card.state === 'station') await toStacker(card, 0.8);
    await feedCard();
    statusEl.textContent = 'A blank card is at the punch. Click its cells to punch holes by hand, or type a line and press Punch.';
  }, 'punch'));

  // Challenge controls.
  const modeBtns = Array.from(root.querySelectorAll<HTMLButtonElement>('.pc-modes button'));
  for (const b of modeBtns) b.addEventListener('click', () => setMode(b.dataset.m as 'free' | 'game'));
  const gReadBtn = $<HTMLButtonElement>('.pc-gread'), gNewBtn = $<HTMLButtonElement>('.pc-gnew');
  const targetEl = $('.pc-target'), taskEl = $('.pc-task'), roundEl = $('.pc-round');
  gReadBtn.addEventListener('click', () => {
    if (!game) return;
    if (game.done) startRound(0);
    else if (game.won) startRound(game.round + 1);
    else run(gameRead, 'read');
  });
  gNewBtn.addEventListener('click', () => { if (game && !busy) startRound(game.round); });
  $<HTMLInputElement>('.pc-ghosts').addEventListener('change', (e) => { showGhosts = (e.target as HTMLInputElement).checked; gameUpdate(); });

  const speedIn = $<HTMLInputElement>('.pc-speed input'), speedV = $('.pc-speedv');
  speedIn.addEventListener('input', () => {
    speed = 2 ** Number(speedIn.value);
    speedV.textContent = `${speed < 1 ? speed.toFixed(2).replace(/0$/, '') : speed.toFixed(speed % 1 ? 1 : 0)}×`;
  });

  // The 12-row strip for the focused column.
  const strip = $('.pc-strip');
  const stripCells: HTMLElement[] = [];
  for (let r = 0; r < ROWS; r++) {
    const s = document.createElement('span'); s.textContent = ROW_NAMES[r];
    const i = document.createElement('i');
    strip.append(s, i);
    stripCells.push(i);
  }

  // Code chart: every character's column, side by side.
  const table = document.createElement('table');
  const head = document.createElement('tr');
  head.innerHTML = '<td class="l"></td>' + [...CHART].map((c) => `<th>${c}</th>`).join('');
  table.appendChild(head);
  for (let r = 0; r < ROWS; r++) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td class="l">${ROW_NAMES[r]}</td>` + [...CHART].map((c) => `<td>${CODE.get(c)!.includes(r) ? '<b></b>' : ''}</td>`).join('');
    table.appendChild(tr);
  }
  $('.pc-chart').appendChild(table);
  let chartCur = -1;
  const highlightChart = (ch: string) => {
    const i = CHART.indexOf(ch);
    if (i === chartCur) return;
    for (const tr of Array.from(table.rows)) {
      if (chartCur >= 0) tr.cells[chartCur + 1].classList.remove('cur');
      if (i >= 0) tr.cells[i + 1].classList.add('cur');
    }
    chartCur = i;
  };

  const viewBtns = Array.from(root.querySelectorAll<HTMLButtonElement>(".pc-views button"));
  for (const b of viewBtns) b.addEventListener('click', () => {
    view = b.dataset.v as ViewId;
    syncView();
    if (view === 'auto') cameraAuto(); else flyTo(view);
  });
  function syncView() { for (const b of viewBtns) b.setAttribute('aria-pressed', String(b.dataset.v === view)); }
  syncView();

  return {
    status(s: string) { statusEl.textContent = s; },
    sync() {
      punchBtn.disabled = newBtn.disabled = busy;
      readBtn.disabled = busy || !card || card.state !== 'station';
      const readNext = !readBtn.disabled && !card!.blank();
      readBtn.classList.toggle('pc-primary', readNext);
      punchBtn.classList.toggle('pc-primary', !readNext);
      for (const b of modeBtns) b.disabled = busy;
      gNewBtn.disabled = busy || !!game?.won;
      gReadBtn.disabled = busy || (!game?.won && (!card || card.state !== 'station'));
      gReadBtn.textContent = game?.done ? 'Play again' : game?.won ? 'Next word' : 'Read card';
    },
    mode(m: 'free' | 'game') {
      root.dataset.mode = m;
      for (const b of modeBtns) b.setAttribute('aria-pressed', String(b.dataset.m === m));
    },
    game(target: string, states: ColState[], cur: number, task: string) {
      roundEl.textContent = game ? `word ${game.round + 1} of ${ROUNDS.length}` : '';
      if (targetEl.childElementCount !== target.length || targetEl.textContent !== target) {
        targetEl.replaceChildren(...[...target].map((ch) => { const b = document.createElement('b'); b.textContent = ch; return b; }));
      }
      Array.from(targetEl.children).forEach((b, i) => {
        b.className = states[i] === 'todo' ? (i === cur ? 'cur' : '') : states[i];
        b.setAttribute('title', `Column ${i + 1}`);
      });
      taskEl.textContent = task;
      this.sync();
    },
    syncView,
    code(rows: number[], ch: string, col: number | null) {
      stripCells.forEach((c, r) => c.classList.toggle('on', rows.includes(r)));
      $('.pc-big').textContent = ch === ' ' ? '␣' : ch;
      $('.pc-expl').textContent = explain(rows);
      $('.pc-colno').textContent = col === null ? '' : `column ${col + 1}`;
      highlightChart(ch);
    },
    output() { out.textContent = readLines.slice(-6).join('\n') || ''; out.style.whiteSpace = 'pre-wrap'; },
    tip(text: string | null, x = 0, y = 0) {
      tip.hidden = !text;
      if (text) { tip.textContent = text; tip.style.left = `${x}px`; tip.style.top = `${y}px`; }
    },
  };
})();

function updateCodePanel(rows: number[], ch: string) {
  ui.code(rows, ch, focus ? focus.col : null);
}

// ---- Hover and click: inspect a column, punch or unpunch a cell by hand ----------------------------

const ray = new THREE.Raycaster();
const ndc = new THREE.Vector2();
let hover: { col: number; row: number } | null = null;
let downAt: { x: number; y: number } | null = null;

function pick(e: PointerEvent): { col: number; row: number } | null {
  if (!card || card.state !== 'station') return null;
  ndc.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
  ray.setFromCamera(ndc, camera);
  const hit = ray.intersectObject(card.mesh, false)[0];
  if (!hit || !hit.uv) return null;
  const col = Math.round((hit.uv.x * CARD_L - COL0) / COL_PITCH);
  const row = Math.round(((1 - hit.uv.y) * CARD_H - ROW0) / ROW_PITCH);
  if (col < 0 || col >= COLS || row < 0 || row >= ROWS) return null;
  return { col, row };
}
function showHover(e: PointerEvent) {
  hover = busy ? null : pick(e);
  if (!card) return;
  if (!hover) { card.mark(-1, 0); ui.tip(null); canvas.style.cursor = ''; return; }
  const { col, row } = hover;
  card.mark(col, row);
  canvas.style.cursor = 'pointer';
  const rows = card.rowsOf(col);
  const ch = decode(card.holes[col]);
  ui.tip(`Column ${col + 1}, row ${ROW_NAMES[row]}: ${card.holes[col][row] ? 'punched' : 'not punched'} · reads ${ch === null ? 'invalid' : ch === ' ' ? 'space' : `“${ch}”`}\nClick to ${card.holes[col][row] ? 'fill' : 'punch'} it`, e.clientX, e.clientY);
  focus = { card, col };
  updateCodePanel(rows, ch ?? '?');
}
canvas.addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse' && !e.buttons) showHover(e); });
canvas.addEventListener('pointerleave', () => { ui.tip(null); card?.mark(-1, 0); });
canvas.addEventListener('pointerdown', (e) => { downAt = { x: e.clientX, y: e.clientY }; });
canvas.addEventListener('pointerup', (e) => {
  if (!downAt || Math.hypot(e.clientX - downAt.x, e.clientY - downAt.y) > 5 || busy) return;
  downAt = null;
  const p = pick(e);
  if (!p || !card) return;
  const c = card;
  c.holes[p.col][p.row] = !c.holes[p.col][p.row];
  if (c.holes[p.col][p.row]) {
    // A chad falls only if the card is over the bin; otherwise it is just gone (into a pocket).
    if (Math.abs(c.mesh.position.x + colX(p.col) - PX) < 2.5) spawnChad(p.row);
  }
  c.redraw();
  ui.sync();
  gameUpdate();
  showHover(e);
});

// ---- Loop -----------------------------------------------------------------------------------------

onThemeChange((t) => {
  const bg = t === 'dark' ? 0x1b1c1f : 0xdfe1e4;
  scene.background = new THREE.Color(bg);
  M.floor.color.set(t === 'dark' ? 0x26272b : 0xd2d4d7);
  hemi.intensity = t === 'dark' ? 0.35 : 0.6;
  sun.intensity = t === 'dark' ? 1.8 : 2.4;
  document.body.style.background = `#${bg.toString(16).padStart(6, '0')}`;
});

resize();
flyTo('machine', true);
controls.update();
drawDisplay('', true);
document.fonts.load('40px VT323').then(() => drawDisplay(readLine, !readLines.length || busy), () => {});
ui.code(CODE.get('H')!, 'H', null);
ui.status('A blank card is ready at the punch. Press Punch to punch your line into it.');
// Start with a blank card already fed to the punch.
run(feedCard, 'idle');

const clock = new THREE.Clock();
renderer.setAnimationLoop(() => frame(Math.min(clock.getDelta(), 0.05)));
// ?debug: window.__pc.advance(seconds) steps the demo by hand (a hidden tab gets no animation frames).
if (new URLSearchParams(location.search).has('debug')) {
  const yieldTask = () => new Promise((r) => { const ch = new MessageChannel(); ch.port1.onmessage = r; ch.port2.postMessage(0); });
  (window as unknown as { __pc: object }).__pc = { async advance(sec: number) { for (let t = 0; t < sec; t += 1 / 60) { frame(1 / 60); await yieldTask(); } } };
}
function frame(dt: number) {
  ghostMat.opacity = 0.7 + 0.25 * Math.sin(performance.now() / 180);
  stepAnims(dt);
  stepChads(dt * Math.min(speed, 2));
  stepReader();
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
