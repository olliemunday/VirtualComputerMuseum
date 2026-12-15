// Teletype Model 33 ASR as a working console (teletype-model-33-asr*.glb, models/computers/teletype-model-33-asr/
// PAPER_RIG.md). Shared by the PDP-7 page (pdp7-exhibit.ts) and the museum's Intellec 8 (main.ts, intellec8.ts).
//
// Everything the machine sends, plus the local copy of what is typed when the line has one, comes out on the 33's
// paper at 10 characters a second: the carriage steps across, the platen turns a line at a time, glyphs are struck
// into a canvas texture on the paper mesh. Keys come from the real keyboard (handleKey) or from clicking the
// model's keys; both move the keys on the model. What a key sends is up to the host (TeletypeOptions).
import * as THREE from 'three';
import { playKey } from './key-sound';

// ---- Geometry (teletype-local metres) ---------------------------------------------------------------

/** 10 characters per inch, 72 columns, 6 lines per inch. */
const PITCH = 0.0254 / 10;
const LINE = 0.0254 / 6;
const COLS = 72;
/** Paper (8.5 in) spans x -0.121..0.095; 72 columns at 0.1 in leave 0.65 in margins. */
const PAPER_X0 = -0.121, PAPER_X1 = 0.095;
const COL0_X = PAPER_X0 + 0.65 * 0.0254 + PITCH / 2;
const printX = (c: number) => COL0_X + c * PITCH;
const PLATEN_R = 0.019;
/** Paper texture: 8.5 in across; a ring of RING_LINES lines of PX_LINE px each, 4096 px tall at most. */
const TEX_W = 1536;
const PX_LINE = 26;
const RING_LINES = Math.floor(4096 / PX_LINE);
const TEX_H = RING_LINES * PX_LINE;
const RING_M = RING_LINES * LINE;
/**
 * Paper further up than the high-resolution ring is drawn from a second, low-resolution ring: each line is copied
 * there as it leaves the first. Far enough off (behind the machine, down the table, on the floor) not to need more.
 */
const LO_W = 512;
const LO_PX = 6;
const LO_LINES = Math.floor(4096 / LO_PX);
const LO_M = LO_LINES * LINE;
const PAPER_COLOUR = '#f1ede1';
const CHAR_TIME = 0.1;         // 110 baud: 10 characters a second
const FAST_TIME = 0.004;

// ---- Key map ----------------------------------------------------------------------------------------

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

export type TeletypeOptions = {
  camera: THREE.Camera;
  canvas: HTMLCanvasElement;
  renderer: THREE.WebGLRenderer;
  /** A code typed on the 33 (keyboard or clicked key) goes down the line. Return false if nothing listens (off). */
  send: (code: number) => boolean;
  /**
   * What the 33 prints itself for a code it sends (its local copy), or null for nothing. Default: none, for a
   * machine that echoes (the Intellec's monitor and CP/M). The PDP-7's Unix v0 needs a local copy.
   */
  localCopy?: (code: number) => number | null;
  /** What Backspace on the PC keyboard types: RUBOUT (default) or '#' (Unix v0's erase). */
  backspace?: 'rubout' | '#';
  /** A character the machine sent has been printed (the line is free for the next one). */
  onPrinted?: () => void;
  /** Things that can hide the 33's keys from a click. */
  occluders?: () => THREE.Object3D[];
  /** What the 33 stands on (the table): the paper lies on it and falls off its edge to the floor (world y = 0). */
  ground?: THREE.Object3D[];
  /** Orbit controls to hold still while a key is clicked. */
  controls?: { enabled: boolean };
  /** A click on the 33 that is not a key (the host can take the keyboard). */
  onBodyClick?: () => void;
};

export type Teletype = {
  readonly root: THREE.Object3D;
  /** The machine sends a character (7-bit code). */
  print(code: number): void;
  /** Type a string as a person at the 33 would, keys moving. */
  type(text: string): void;
  /** A PC key: type it on the 33 if it maps to one. Returns true if handled (the caller then prevents default). */
  handleKey(e: KeyboardEvent): boolean;
  /** Advance the printer and the key animation. True while anything is moving or still to print. */
  step(dt: number): boolean;
  fast: boolean;
  /** Nothing printing or queued. */
  readonly idle: boolean;
  /** Fresh paper, carriage home. */
  clear(): void;
  /** The paper's text, upper case as printed (for tests). */
  paperText(): string;
  /** A view of the paper from in front and above, in world space. */
  paperView(): { position: THREE.Vector3; target: THREE.Vector3 };
  /** A view of the keyboard and the paper together, from in front and above, in world space. */
  typeView(): { position: THREE.Vector3; target: THREE.Vector3 };
  /** A point above the 33, in world space (where a hover button goes). */
  hoverPoint(): THREE.Vector3;
  /** Fit the paper texture to the paper mesh's UVs, and redraw the calibration pattern. */
  calibrate(): void;
  dispose(): void;
};

/** Wire up a loaded 33 (the GLB's scene, already placed in the scene). */
export function initTeletype(tty: THREE.Object3D, opts: TeletypeOptions): Teletype {
  const { camera, canvas, renderer } = opts;
  const localCopy = opts.localCopy ?? (() => null);

  const parts: Record<string, THREE.Object3D> = {};
  const keys = new Map<string, THREE.Object3D>();   // 'A', '1', 'RETURN', 'SPACE', ...
  const keyNames = new Map<THREE.Object3D, string>();
  const keyRest = new Map<THREE.Object3D, { pos: THREE.Vector3; dir: THREE.Vector3; depth: number; target: number }>();
  tty.traverse((o) => {
    const name = (o.userData?.name as string | undefined) ?? o.name;
    if (name.startsWith('TTY33_Key_') && !keys.has(name.slice(10)) && !/^.+_\d+$/.test(name.slice(10))) keys.set(name.slice(10), o);
    else if (name === 'TTY33_SpaceBar') keys.set('SPACE', o);
    const short: Record<string, string> = { TTY33_Root: 'root', TTY33_Carriage: 'carriage', TTY33_Platen: 'platen', TTY33_PlatenKnob: 'knob',
      TTY33_PaperRoll: 'roll', TTY33_Paper: 'paper', TTY33_Keyboard: 'keyboard', TTY33_Lid: 'lid' };
    if (short[name] && !parts[short[name]]) parts[short[name]] = o;
  });
  parts.root ??= tty;
  for (const [name, k] of keys) keyNames.set(k, name);
  for (const k of keys.values()) {
    k.updateMatrix();
    const dir = new THREE.Vector3(0, 1, 0).applyQuaternion(k.quaternion).normalize();
    keyRest.set(k, { pos: k.position.clone(), dir, depth: 0, target: 0 });
  }
  const carriageRest = parts.carriage ? parts.carriage.position.clone() : new THREE.Vector3();
  const carriagePrintX0 = carriageRest.x;   // teletype-local x of the print point with the carriage where the model has it
  const carriageFor = (c: number) => carriageRest.x + (printX(c) - carriagePrintX0);

  // ---- Paper ----
  // The model's printed sheet is fixed in shape; it is hidden and replaced by our own strip, which spools: it comes up
  // from the platen along the model's sheet, stands up a little further, curls back under its own weight, drapes over
  // the lid and down the back to the desk. The path is fixed (worked out once, below); the paper slides along it, so
  // the strip gets longer and its print moves up with every line feed (the texture's offset). The texture is a ring of
  // RING_LINES lines: line n is drawn in row n % RING_LINES, and the strip is never longer than the ring.
  const paperCanvas = document.createElement('canvas');
  paperCanvas.width = TEX_W;
  paperCanvas.height = TEX_H;
  const pg = paperCanvas.getContext('2d')!;
  const paperTex = new THREE.CanvasTexture(paperCanvas);
  paperTex.flipY = false;
  paperTex.colorSpace = THREE.SRGBColorSpace;
  paperTex.wrapT = THREE.RepeatWrapping;
  paperTex.anisotropy = renderer.capabilities.getMaxAnisotropy();

  // The model's sheet (the TTY33_paper_print mesh): its centreline, in teletype-root space, from the bottom up.
  let sheetMat: THREE.MeshStandardMaterial | null = null;
  let sheet: THREE.Mesh | null = null;
  parts.paper?.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (mesh.isMesh && (mesh.material as THREE.Material).name === 'TTY33_paper_print') { sheet = mesh; sheetMat = mesh.material as THREE.MeshStandardMaterial; }
  });
  tty.updateWorldMatrix(true, true);
  const toRoot = new THREE.Matrix4().copy(parts.root.matrixWorld).invert();
  const base: THREE.Vector2[] = [];   // (y, z) points along the sheet, bottom to top
  if (sheet) {
    const mesh = sheet as THREE.Mesh;
    const m = toRoot.clone().multiply(mesh.matrixWorld);
    const pos = mesh.geometry.attributes.position, uv = mesh.geometry.attributes.uv;
    const pts: { p: THREE.Vector3; v: number }[] = [];
    const p = new THREE.Vector3();
    let minX = Infinity;
    for (let i = 0; i < pos.count; i++) { p.fromBufferAttribute(pos, i).applyMatrix4(m); minX = Math.min(minX, p.x); pts.push({ p: p.clone(), v: uv.getY(i) }); }
    // One edge of the sheet, ordered along it by v; then turned so it runs upwards.
    const edge = pts.filter((q) => q.p.x < minX + 0.002).sort((a, b) => a.v - b.v);
    if (edge.length > 1 && edge[0].p.y > edge[edge.length - 1].p.y) edge.reverse();
    for (const q of edge) {
      const last = base[base.length - 1];
      const pt = new THREE.Vector2(q.p.y, q.p.z);
      if (!last || last.distanceTo(pt) > 0.0005) base.push(pt);
    }
    mesh.visible = false;
  }
  if (base.length < 2) {   // no sheet in the model: straight up from in front of the platen
    const py = parts.platen?.position.y ?? 0.17, pz = (parts.platen?.position.z ?? 0) + PLATEN_R;
    base.push(new THREE.Vector2(py - 0.01, pz), new THREE.Vector2(py + 0.15, pz - 0.01));
  }
  // The print line: where the sheet passes the front of the platen.
  const platenYZ = new THREE.Vector2(parts.platen?.position.y ?? 0, (parts.platen?.position.z ?? 0) + PLATEN_R);
  let printIdx = 0;
  base.forEach((b, i) => { if (b.distanceTo(platenYZ) < base[printIdx].distanceTo(platenYZ)) printIdx = i; });

  // What the paper can lie on: a height field along z (the paper runs back from the 33) of the teletype's top (lid,
  // paper roll, ...), what it stands on, and the floor (world y = 0) beyond that; sampled once. (Root space; the 33
  // is not moved once wired up.)
  const box = new THREE.Box3().setFromObject(tty).applyMatrix4(toRoot);
  const ground = opts.ground ?? [];
  const solids: THREE.Object3D[] = [];
  tty.traverse((o) => { const mm = o as THREE.Mesh; if (mm.isMesh && mm.visible && !keyNames.has(mm) && o !== sheet) solids.push(mm); });
  const ray = new THREE.Raycaster();
  const down = new THREE.Vector3(0, -1, 0).transformDirection(parts.root.matrixWorld);
  const floorY = (z: number) => {
    // World y = 0 under this point, in root space (the 33 on its own: as low as its feet).
    const w = new THREE.Vector3(0, 0, z).applyMatrix4(parts.root.matrixWorld);
    w.y = 0;
    return Math.min(box.min.y, w.applyMatrix4(toRoot).y);
  };
  const HZ0 = box.min.z - 3.6, HZ1 = box.max.z + 0.2, HDZ = 0.003;
  const heights = new Float32Array(Math.ceil((HZ1 - HZ0) / HDZ) + 1);
  for (let i = 0; i < heights.length; i++) {
    const z = HZ0 + i * HDZ;
    let y = floorY(z);
    for (const x of [-0.08, 0, 0.08]) {
      ray.set(new THREE.Vector3(x, box.max.y + 0.5, z).applyMatrix4(parts.root.matrixWorld), down);
      // (The 33's own parts only where it is.)
      const hit = ray.intersectObjects(z >= box.min.z - 0.01 && z <= box.max.z + 0.01 ? [...solids, ...ground] : ground, true)[0];
      if (hit) y = Math.max(y, hit.point.clone().applyMatrix4(toRoot).y);
    }
    heights[i] = y;
  }
  const floorAt = (z: number) => {
    const f = (z - HZ0) / HDZ;
    if (f <= 0 || f >= heights.length - 1) return heights[f <= 0 ? 0 : heights.length - 1];
    const i = Math.floor(f), t = f - i;
    // A drop (the table's edge, the back of the case) stays a sharp step; slopes are smooth.
    if (Math.abs(heights[i + 1] - heights[i]) > 0.02) return t < 0.5 ? heights[i] : heights[i + 1];
    return heights[i] * (1 - t) + heights[i + 1] * t;
  };

  /** The model's sheet, sampled every DS metres of paper from its bottom; `printS` is the print line's distance along it. */
  const DS = 0.004;
  const path: THREE.Vector2[] = [];
  let printS = 0;
  /** Where the model's sheet ends: the paper sticking out before anything is printed. Beyond it the paper is free. */
  let sheetTop = 0;
  {
    let acc = 0;
    const cum = [0];
    for (let i = 1; i < base.length; i++) cum.push(acc += base[i].distanceTo(base[i - 1]));
    printS = cum[printIdx];
    sheetTop = acc;
    for (let s = 0, j = 0; s < acc; s += DS) {
      while (j < base.length - 2 && cum[j + 1] < s) j++;
      const t = (s - cum[j]) / Math.max(1e-9, cum[j + 1] - cum[j]);
      path.push(base[j].clone().lerp(base[j + 1], Math.min(1, t)));
    }
  }
  // The model's sheet stands straight up well above the lid. Only the part through the lid is held: past the first
  // point clear of the lid (and at least 4 cm above the print line) the paper is free, the model's paper beyond it too
  // (`preFree`), so it bends under its own weight from the start.
  let cut = path.length - 1;
  for (let i = Math.ceil((printS + 0.04) / DS); i < path.length; i++) {
    let lid = -Infinity;
    for (let dz = -0.03; dz <= 0.03; dz += 0.005) lid = Math.max(lid, floorAt(path[i].y + dz));
    if (path[i].x > lid + 0.008) { cut = i; break; }
  }
  cut = Math.max(1, Math.min(cut, path.length - 1));
  path.length = cut + 1;
  const cutS = cut * DS;
  const preFree = Math.max(0, sheetTop - cutS);
  const pathS = (i: number) => i * DS;   // distance along the sheet of path[i]
  /** Where paper comes out free (the cut) and the way it comes out. */
  const anchor = path[cut].clone();
  const outDir = path[cut].clone().sub(path[cut - 1]).normalize();

  // Paper is stiff enough to bridge small gaps, so it never drops into them (and then has to climb out up a wall).
  // On the surface it rests on: (1) from the slot, a straight line to the point it would touch first (the top of the
  // paper roll); (2) valleys narrower than BRIDGE on the 33 filled to the lower rim.
  {
    const raw = heights.slice();
    const BRIDGE = Math.round(0.08 / HDZ);
    for (let i = 0; i < raw.length; i++) {
      if (raw[i] < box.min.y + 0.01) continue;   // not on the 33 (the table, the floor)
      let l = -Infinity, r = -Infinity;
      for (let j = Math.max(0, i - BRIDGE); j <= i; j++) l = Math.max(l, raw[j]);
      for (let j = i; j <= Math.min(raw.length - 1, i + BRIDGE); j++) r = Math.max(r, raw[j]);
      heights[i] = Math.max(raw[i], Math.min(l, r));
    }
    // Falling off the back, paper hangs clear of small ledges: each point of the 33 shades a steep slope behind it
    // (towards -z, down to the table), so the paper slants down in one go rather than catching on each lip.
    {
      const filled = heights.slice(), K = 2.5 * HDZ, D = Math.round(0.12 / HDZ), tableTop = box.min.y + 0.01;
      for (let i = 0; i < filled.length; i++) {
        let e = filled[i];
        for (let d = 1; d <= D && i + d < filled.length; d++) {
          const src = filled[i + d];
          if (src < tableTop) continue;
          e = Math.max(e, src - d * K);
        }
        heights[i] = e < tableTop && filled[i] < tableTop ? filled[i] : e;
      }
    }
    // The tangent from the slot: of the points up to 30 cm behind it, the one seen at the steepest angle up.
    const iA = Math.round((anchor.y - HZ0) / HDZ);
    let best = -Infinity, iT = -1;
    for (let i = iA - 1; i >= Math.max(0, iA - Math.round(0.3 / HDZ)); i--) {
      const run = anchor.y - (HZ0 + i * HDZ);
      const k = (heights[i] - anchor.x) / run;
      if (k > best) { best = k; iT = i; }
    }
    if (iT >= 0 && best > -1) {
      for (let i = iT + 1; i < iA; i++) {
        const t = (iA - i) / (iA - iT);
        heights[i] = Math.max(heights[i], anchor.x - 0.004 + (heights[iT] - anchor.x + 0.004) * t);
      }
    }
  }

  /** Rows ahead of the print line kept blank: the strip starts printS below it. */
  const AHEAD = Math.ceil(printS / LINE) + 1;
  /** The free paper beyond the sheet is torn off past this length, so the whole strip fits in the texture's ring. */
  /** Lines kept in the high-resolution ring above the print line; above them the low-resolution ring. */
  const HI_KEEP = RING_LINES - AHEAD - 3;
  const MAX_FREE = (HI_KEEP + LO_LINES - 2) * LINE - (cutS - printS);
  /** The first bit out is held straight by the paper guide. */
  const GUIDE = 0.012;

  // ---- The free paper: a drape worked out from its length, no dynamics (so nothing can jump or flip).
  // Marched from the slot in steps of DS with a heading phi (from straight up, turning towards the rear): the
  // paper's own curl, plus the weight of the paper beyond each point bending it like a cantilever (only the last
  // LEVER of it still flexes; behind that the path stays put and the paper slides along it); resting on what is
  // below (height field), arriving tangent; capped at straight down, so it never comes forward again.
  const RMIN = 0.02, LEVER = 0.1, RLAND = 0.03, H0 = 0.0015, CURL = 3;
  const pts: THREE.Vector2[] = [];           // pts[k]: paper k * DS beyond the slot (x = y, y = z); the last may be closer
  function drape(L: number) {
    const n = Math.floor(L / DS);
    let y = anchor.x, z = anchor.y, phi = Math.atan2(-outDir.y, outDir.x);
    const set = (k: number) => (pts[k] ??= new THREE.Vector2()).set(y, z);
    set(0);
    for (let k = 1; k <= n + 1; k++) {
      const s = k * DS, step = k <= n ? DS : L - n * DS;      // the last: a part step, to the tip
      if (step < 1e-6) { pts.length = k; return; }
      if (s > GUIDE) {
        const u = Math.min(1, Math.max(0, L - s) / LEVER);
        phi += (CURL + u * u / RMIN) * step;
        const f0 = floorAt(z) + H0, f1 = floorAt(z - DS) + H0;
        const drop = f0 - f1;
        const slope = drop > 0 && drop < 0.02 ? Math.atan(drop / DS) : 0;   // follow slopes, not steps
        const h = Math.max(0, y - f0);
        phi = Math.min(phi, Math.PI / 2 + slope + Math.acos(1 - Math.min(1, h / RLAND)), Math.PI);
      }
      let ny = y + Math.cos(phi) * step, nz = z - Math.sin(phi) * step;
      for (let it = 0; it < 3; it++) {                        // rest on the surface, keeping the step's length
        const f = floorAt(nz) + H0;
        if (ny >= f) break;
        const dy = f - y;
        if (dy >= step) { ny = y + step; nz = z; break; }     // a wall ahead: climb it
        ny = f; nz = z - Math.sqrt(step * step - dy * dy);
      }
      if (s > GUIDE) phi = Math.atan2(z - nz, ny - y);       // the heading of the step actually taken
      y = ny; z = nz; set(k);
    }
    pts.length = n + 2;
    smooth();
  }
  // Marching against a sampled surface leaves small ripples (curl into the surface, clamp, curl again): real paper is
  // too stiff for those, so relax the free part to a smooth curve (about 2.5 cm), kept on top of the surface.
  const SMOOTH_PASSES = 40;
  let sy = new Float32Array(0), sz = new Float32Array(0);
  function smooth() {
    const m = pts.length, k0 = Math.ceil(GUIDE / DS) + 1;
    if (m - k0 < 3) return;
    if (sy.length < m) { sy = new Float32Array(m * 2); sz = new Float32Array(m * 2); }
    for (let pass = 0; pass < SMOOTH_PASSES; pass++) {
      for (let k = 0; k < m; k++) { sy[k] = pts[k].x; sz[k] = pts[k].y; }
      for (let k = k0; k < m - 1; k++) {
        const y = 0.25 * sy[k - 1] + 0.5 * sy[k] + 0.25 * sy[k + 1];
        const z = 0.25 * sz[k - 1] + 0.5 * sz[k] + 0.25 * sz[k + 1];
        pts[k].set(Math.max(y, floorAt(z) + H0), z);
      }
    }
  }

  // The strip: the sheet's path, then the free paper from the guide to the tip; two vertices across (the edges of the
  // 8.5 in sheet). Printed on the front face only; the back is plain paper.
  const maxNodes = Math.ceil(MAX_FREE / DS) + 4;   // free paper rows
  const maxRows = path.length + maxNodes + 1;
  const strip = new THREE.BufferGeometry();
  const sPos = new Float32Array(maxRows * 2 * 3), sUv = new Float32Array(maxRows * 2 * 2);
  {
    const idx: number[] = [];
    for (let i = 1; i < maxRows; i++) idx.push((i - 1) * 2, (i - 1) * 2 + 1, i * 2, (i - 1) * 2 + 1, i * 2 + 1, i * 2);
    strip.setAttribute('position', new THREE.BufferAttribute(sPos, 3).setUsage(THREE.DynamicDrawUsage));
    strip.setAttribute('uv', new THREE.BufferAttribute(sUv, 2).setUsage(THREE.DynamicDrawUsage));
    strip.setIndex(idx);
  }
  // The shape shown eases towards the drape (time constant SETTLE): each new length gives a slightly different drape
  // where the tip meets the case, and stiff paper does not snap between them.
  const SETTLE = 0.3;
  const disp: THREE.Vector2[] = [];
  let settling = 0;   // largest gap left between shown and target shape (m)
  function buildStrip(fedM: number, ease = 1) {
    let r = 0;
    // v: line n is centred on (n + 0.5) * LINE of paper; paper at distance s above the print line, after fedM fed,
    // is at (fedM + 0.5 * LINE - s).
    // Rows above `split` (paper below a = split) are drawn from the low-resolution ring: a row is put in exactly there.
    const split = (lineNo - HI_KEEP) * LINE;
    let splitRow = -1, py = 0, pz = 0, pa = Infinity;
    const put = (y: number, z: number, a: number) => {
      sPos.set([PAPER_X0, y, z, PAPER_X1, y, z], r * 6);
      sUv.set([0, a / RING_M, 1, a / RING_M], r * 4);
      r++;
    };
    const row = (y: number, z: number, a: number) => {
      if (splitRow < 0 && a < split && pa !== Infinity) {
        const t = (pa - split) / (pa - a);
        splitRow = r;
        put(py + (y - py) * t, pz + (z - pz) * t, split);
      } else if (splitRow < 0 && a < split) splitRow = r;
      put(y, z, a);
      py = y; pz = z; pa = a;
    };
    for (let i = 0; i < path.length; i++) row(path[i].x, path[i].y, fedM + 0.5 * LINE - (pathS(i) - printS));
    // Free paper: L beyond the slot (torn off past MAX_FREE: the tip's paper goes with it). Paper e beyond the slot is
    // L - e behind the first paper out.
    const L = fedM + preFree, shown = Math.min(L, MAX_FREE);
    drape(shown);
    settling = 0;
    for (let k = 0; k < pts.length; k++) {
      const d = disp[k];
      if (!d || ease >= 1) { (disp[k] ??= new THREE.Vector2()).copy(pts[k]); continue; }
      const gap = d.distanceTo(pts[k]);
      settling = Math.max(settling, gap);
      d.lerp(pts[k], ease);
      d.x = Math.max(d.x, floorAt(d.y) + H0);
    }
    disp.length = pts.length;
    for (let k = 1; k < pts.length; k++) {
      const e = Math.min(k * DS, shown);
      row(disp[k].x, disp[k].y, 0.5 * LINE - (sheetTop - printS) + (L - e));
    }
    const segs = Math.max(0, r - 1), hiSegs = splitRow < 0 ? segs : Math.min(segs, splitRow);
    strip.clearGroups();
    strip.addGroup(0, hiSegs * 6, 0);
    if (segs > hiSegs) strip.addGroup(hiSegs * 6, (segs - hiSegs) * 6, 1);
    strip.attributes.position.needsUpdate = true;
    strip.attributes.uv.needsUpdate = true;
    strip.computeVertexNormals();
  }
  const paperMat = (sheetMat ? (sheetMat as THREE.MeshStandardMaterial).clone() : new THREE.MeshStandardMaterial({ roughness: 0.9 }));
  paperMat.map = paperTex;
  paperMat.side = THREE.FrontSide;
  paperMat.needsUpdate = true;
  const backMat = paperMat.clone();
  backMat.map = null;
  backMat.color.set(PAPER_COLOUR).convertSRGBToLinear().multiplyScalar(0.94);
  backMat.side = THREE.BackSide;
  // The low-resolution ring (same v as the first, scaled by the texture's repeat).
  const loCanvas = document.createElement('canvas');
  loCanvas.width = LO_W;
  loCanvas.height = LO_LINES * LO_PX;
  const lg = loCanvas.getContext('2d')!;
  const loTex = new THREE.CanvasTexture(loCanvas);
  loTex.flipY = false;
  loTex.colorSpace = THREE.SRGBColorSpace;
  loTex.wrapT = THREE.RepeatWrapping;
  loTex.repeat.set(1, RING_M / LO_M);
  loTex.anisotropy = paperTex.anisotropy;
  const loMat = paperMat.clone();
  loMat.map = loTex;
  const paperMesh = new THREE.Mesh(strip, [paperMat, loMat]);
  const paperBack = new THREE.Mesh(strip, [backMat, backMat]);
  paperMesh.name = 'TTY33_PaperStrip';
  for (const m of [paperMesh, paperBack]) { m.castShadow = m.receiveShadow = true; m.frustumCulled = false; parts.root.add(m); }
  const showLength = (fedM: number, dt?: number) => buildStrip(fedM, dt === undefined ? 1 : 1 - Math.exp(-dt / SETTLE));

  const pxPerIn = TEX_W / 8.5;
  const colPx = (c: number) => (printX(c) - PAPER_X0) / (PAPER_X1 - PAPER_X0) * TEX_W;
  const rowTop = (n: number) => (((n % RING_LINES) + RING_LINES) % RING_LINES) * PX_LINE;
  const fontPx = PX_LINE * 0.62;
  /** The 33's type is broad and square: wide enough to fill most of the 0.1 in pitch (the texture's px are not square). */
  const glyphScaleX = 1.3 * pxPerIn / (PX_LINE * 6);

  /** What is on the paper, line by line (as printed: upper case). */
  let paperLines: string[][] = [[]];
  let lineNo = 0;     // line feeds so far
  let col = 0;
  /** Paper fed (metres) and where the animation has got to. */
  let fed = 0, fedShown = 0;

  function blankRows(y: number, h: number) {
    pg.fillStyle = PAPER_COLOUR;
    pg.fillRect(0, y, TEX_W, h);
    for (let i = 0; i < (TEX_W * h) / 2600; i++) {
      pg.fillStyle = Math.random() < 0.5 ? 'rgba(120,100,70,0.035)' : 'rgba(255,255,255,0.08)';
      pg.fillRect(Math.random() * TEX_W, y + Math.random() * h, 1 + Math.random() * 3, 1);
    }
    paperTex.needsUpdate = true;
  }
  function clearPaper() {
    blankRows(0, TEX_H);
    lg.fillStyle = PAPER_COLOUR;
    lg.fillRect(0, 0, loCanvas.width, loCanvas.height);
    loTex.needsUpdate = true;
    fed = fedShown = 0;
    lineNo = 0;
    showLength(0);
  }

  function drawCalibration() {
    const y0 = rowTop(lineNo) + PX_LINE / 2;
    pg.save();
    pg.strokeStyle = '#d00'; pg.lineWidth = 2;
    pg.beginPath(); pg.moveTo(0, y0); pg.lineTo(TEX_W, y0); pg.stroke();
    for (let c = 0; c < COLS; c += 5) { const x = colPx(c); pg.beginPath(); pg.moveTo(x, y0); pg.lineTo(x, y0 - PX_LINE * (c % 10 ? 0.4 : 0.9)); pg.stroke(); }
    pg.restore();
    paperTex.needsUpdate = true;
  }

  /** Strike one glyph at the current column on the current line, over whatever is there. */
  function strike(ch: string) {
    const x = colPx(col), y = rowTop(lineNo) + PX_LINE / 2;
    pg.save();
    pg.font = `700 ${fontPx.toFixed(1)}px Menlo, "DejaVu Sans Mono", Consolas, monospace`;
    pg.textAlign = 'center';
    pg.textBaseline = 'middle';
    pg.translate(x, y);
    pg.scale(glyphScaleX, 1);
    const ink = 0.72 + Math.random() * 0.22;
    const jx = (Math.random() - 0.5) * fontPx * 0.04, jy = (Math.random() - 0.5) * fontPx * 0.06;
    pg.fillStyle = `rgba(28,26,30,${ink.toFixed(2)})`;
    pg.fillText(ch, jx, jy);
    // A second, fainter impression slightly offset: ribbon ink is never even.
    pg.fillStyle = `rgba(28,26,30,${(ink * 0.25).toFixed(2)})`;
    pg.fillText(ch, jx + fontPx * 0.03, jy + fontPx * 0.02);
    pg.restore();
    paperTex.needsUpdate = true;
  }

  /** Feed one line: the paper moves up a line pitch; the row coming up AHEAD lines below the print line is cleaned. */
  function feedPaper() {
    lineNo++;
    fed += LINE;
    // The line now leaving the high-resolution ring goes on in the low-resolution one.
    const n = lineNo - HI_KEEP;
    if (n >= 0) {
      lg.drawImage(paperCanvas, 0, rowTop(n), TEX_W, PX_LINE, 0, (n % LO_LINES) * LO_PX, LO_W, LO_PX);
      loTex.needsUpdate = true;
    }
    blankRows(rowTop(lineNo + AHEAD), PX_LINE);
  }

  // ---- Printer mechanism ----
  type Job = { code: number; fromMachine: boolean };
  const queue: Job[] = [];
  let busy: { job: Job; t: number; dur: number } | null = null;
  let carriageX = carriageFor(0), carriageTarget = carriageX, strikeT = 1;

  function startJob(job: Job) {
    const c = job.code & 0x7f;
    if (c === 13) { col = 0; carriageTarget = carriageFor(0); }
    else if (c === 10) {
      paperLines.push([]);
      if (paperLines.length > 400) paperLines.shift();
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

  /**
   * Time the printer has sat idle since its last character (capped). The machine's next character arrives a frame
   * after the line is free; on the real line it would have followed at once, so that wait counts towards it.
   */
  let idleT = 0;
  function stepPrinter(dt: number) {
    let budget = dt;
    for (let guard = 0; guard < 400; guard++) {
      if (!busy) {
        const job = queue.shift();
        if (!job) { idleT = Math.min(0.04, idleT + budget); break; }
        startJob(job);
        const dur = api.fast ? FAST_TIME : CHAR_TIME;
        busy = { job, t: Math.min(idleT, dur * 0.4), dur };
        idleT = 0;
      }
      const need = busy.dur - busy.t;
      if (budget < need) { busy.t += budget; break; }
      budget -= need;
      if (busy.job.fromMachine) opts.onPrinted?.();
      busy = null;
    }
    // Carriage: steps quickly to the next column; a carriage return sweeps back in ~0.2 s.
    const dx = carriageTarget - carriageX;
    const speed = dx < 0 ? 1.0 : 0.25;                      // m/s
    carriageX += Math.sign(dx) * Math.min(Math.abs(dx), speed * dt * (api.fast ? 4 : 1));
    strikeT = Math.min(1, strikeT + dt / 0.06);
    if (parts.carriage) {
      parts.carriage.position.x = carriageX;
      parts.carriage.position.z = carriageRest.z - Math.sin(strikeT * Math.PI) * 0.0015;
    }
    // The paper (and with it the platen and the roll) moves up to what has been fed, a line in about 1/12 s.
    const df = fed - fedShown;
    if (df) {
      fedShown += Math.sign(df) * Math.min(Math.abs(df), LINE * dt * (api.fast ? 40 : 12));
      for (const k of ['platen', 'knob', 'roll']) if (parts[k]) parts[k].rotation.x = -fedShown / PLATEN_R;
    }
    if (df || settling > 2e-4) showLength(fedShown, dt);
    return !!busy || queue.length > 0 || dx !== 0 || df !== 0 || strikeT < 1 || settling > 2e-4;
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

  // ---- Keys ----
  const latched = new Set<'SHIFT' | 'CTRL'>();
  function pressKey(name: string, hold = false) {
    const k = keys.get(name);
    if (!k) return;
    keyRest.get(k)!.target = 1;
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
    let moving = false;
    for (const [k, r] of keyRest) {
      if (r.depth === r.target) continue;
      moving = true;
      const d = r.target - r.depth;
      r.depth += Math.sign(d) * Math.min(Math.abs(d), dt * (d > 0 ? 40 : 18));
      k.position.copy(r.pos).addScaledVector(r.dir, -0.004 * r.depth);
    }
    return moving;
  }

  /** A code goes down the line; the 33 prints its local copy (if the line has one) at the same time. */
  function send(code: number) {
    if (!opts.send(code)) return;
    const local = localCopy(code);
    if (local !== null) queue.push({ code: local, fromMachine: false });
  }

  function typeChar(ch: string) {
    if (ch === '\r' || ch === '\n') { pressKey('RETURN'); send(13); return; }
    if (ch === '\x1b') { pressKey('ESC'); send(27); return; }
    const up = ch >= 'a' && ch <= 'z' ? ch.toUpperCase() : ch;
    const t = TYPE_MAP.get(up);
    if (!t) return;
    if (t.shift) pressKey('SHIFT_L');
    pressKey(t.key);
    send(up.charCodeAt(0));
  }

  function handleKey(e: KeyboardEvent): boolean {
    if (e.metaKey || e.altKey) return false;
    if (e.key === 'Enter') { pressKey('RETURN'); send(13); }
    else if (e.key === 'Backspace') {
      if (opts.backspace === '#') { pressKey('SHIFT_L'); pressKey('3'); send(0x23); }
      else { pressKey('RUBOUT'); send(127); }
    }
    else if (e.key === 'Delete') { pressKey('RUBOUT'); send(127); }
    else if (e.ctrlKey && /^[a-zA-Z]$/.test(e.key)) { pressKey('CTRL'); pressKey(e.key.toUpperCase()); send(e.key.toUpperCase().charCodeAt(0) & 0x1f); }
    else if (e.key.length === 1 && !e.ctrlKey && TYPE_MAP.has(e.key >= 'a' && e.key <= 'z' ? e.key.toUpperCase() : e.key)) typeChar(e.key);
    else return false;
    return true;
  }

  // Clicking the model's keys. Capture phase, so OrbitControls never sees a key click.
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const aim = (e: PointerEvent) => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    raycaster.setFromCamera(ndc, camera);
  };
  /** The 33 under the pointer, unless something else is in front: the hit and the named key on it, if any. */
  function hitAt(e: PointerEvent): { key: string | null } | null {
    aim(e);
    const hit = raycaster.intersectObject(tty, true)[0];
    if (!hit) return null;
    const occ = opts.occluders?.() ?? [];
    const first = occ.length ? raycaster.intersectObjects(occ, true)[0] : undefined;
    if (first && first.distance < hit.distance) return null;
    // (Multi-material keys load as a group of meshes: walk up to the named key.)
    for (let o: THREE.Object3D | null = hit.object; o && o !== tty; o = o.parent) {
      const name = keyNames.get(o);
      if (name) return { key: name };
    }
    return { key: null };
  }
  const listeners = new AbortController();
  const { signal } = listeners;
  let clicked: string | null = null;
  canvas.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    const hit = hitAt(e);
    if (!hit) return;
    const name = hit.key;
    if (!name) { opts.onBodyClick?.(); return; }
    if (opts.controls) opts.controls.enabled = false;
    e.stopImmediatePropagation();
    e.preventDefault();
    opts.onBodyClick?.();
    if (name === 'SHIFT_L' || name === 'SHIFT_R' || name === 'CTRL') {
      const m = name === 'CTRL' ? 'CTRL' : 'SHIFT';
      const both = m === 'SHIFT' ? ['SHIFT_L', 'SHIFT_R'] : ['CTRL'];
      if (latched.delete(m)) both.forEach(releaseKey);
      else { latched.add(m); pressKey(name, true); }
      return;
    }
    clicked = name;
    pressKey(name, true);
    // LINE FEED feeds the paper a line here at the 33, printing nothing (and sends nothing to the machine).
    if (name === 'LINEFEED') { queue.push({ code: 10, fromMachine: false }); return; }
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
  }, { capture: true, signal });
  window.addEventListener('pointerup', () => {
    if (clicked) releaseKey(clicked);
    if (clicked && opts.controls) opts.controls.enabled = true;
    clicked = null;
  }, { signal });
  let hover = false;
  canvas.addEventListener('pointermove', (e) => {
    if (e.pointerType !== 'mouse' || e.buttons) return;
    const over = !!hitAt(e)?.key;
    if (over) canvas.style.cursor = 'pointer';
    else if (hover && canvas.style.cursor === 'pointer') canvas.style.cursor = '';
    hover = over;
  }, { signal });

  clearPaper();
  if (parts.carriage) parts.carriage.position.x = carriageX;

  const api: Teletype = {
    root: tty,
    print(code) { queue.push({ code, fromMachine: true }); },
    type(text) { for (const ch of text) typeChar(ch); },
    handleKey,
    step(dt) {
      const printing = stepPrinter(dt);
      const keysMoving = stepKeys(dt);
      return printing || keysMoving;
    },
    fast: false,
    get idle() { return !busy && queue.length === 0; },
    clear() {
      queue.length = 0; busy = null; col = 0; paperLines = [[]];
      for (const k of ['platen', 'knob', 'roll']) if (parts[k]) parts[k].rotation.x = 0;
      carriageTarget = carriageFor(0);
      clearPaper();
    },
    paperText: () => paperLines.map((l) => l.join('').replace(/\s+$/, '')).join('\n'),
    paperView() {
      tty.updateWorldMatrix(true, false);
      const m = parts.root.matrixWorld;
      return {
        position: new THREE.Vector3(0.0, 0.44, 0.36).applyMatrix4(m),
        target: new THREE.Vector3(-0.01, 0.215, -0.02).applyMatrix4(m),
      };
    },
    typeView() {
      tty.updateWorldMatrix(true, false);
      const m = parts.root.matrixWorld;
      return {
        position: new THREE.Vector3(0.0, 0.8, 0.8).applyMatrix4(m),
        target: new THREE.Vector3(-0.01, 0.2, 0.02).applyMatrix4(m),
      };
    },
    hoverPoint() {
      tty.updateWorldMatrix(true, false);
      return new THREE.Vector3(0.0, 0.3, 0.0).applyMatrix4(parts.root.matrixWorld);
    },
    calibrate() { drawCalibration(); },
    dispose() {
      listeners.abort();
      if (hover && canvas.style.cursor === 'pointer') canvas.style.cursor = '';
      void audio?.close();
      paperTex.dispose();
      paperMesh.removeFromParent();
      paperBack.removeFromParent();
      strip.dispose();
      paperMat.dispose();
      backMat.dispose();
      loMat.dispose();
      loTex.dispose();
      if (sheet) (sheet as THREE.Mesh).visible = true;
    },
  };
  return api;
}
