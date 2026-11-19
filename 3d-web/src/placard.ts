// The museum placard that stands on the table beside a machine: a small angled reading stand, like the
// lectern cards next to objects in a gallery. Built procedurally (a dark satin-metal wedge with a
// card on its sloping face), so no model file is needed.
//
// The card is a canvas texture drawn once from the machine's exhibit (src/exhibits.ts): the name,
// maker and year, a one-line tagline, a few key facts and a "Tap for the full story" footer. It is a
// lit material like everything else on the table, with a little emissive so it stays readable when
// the room is dark. Its origin is the middle of its footprint on the table; it faces +z.
import * as THREE from 'three';
import type { Exhibit } from './exhibits';
import type { Machine } from './machines';

/** The card on the face, metres. */
const CARD_W = 0.2, CARD_H = 0.14;
/** How far the face leans back from upright, towards a viewer looking down at it. */
const TILT = THREE.MathUtils.degToRad(25);
/** The ledge under the card, the frame around it, and the wedge's thickness behind the face. */
const LEDGE = 0.012, FRAME = 0.004, BACK = 0.012;
/** The canvas: the card's proportions, big enough to stay sharp close up. */
const TEX_W = 2048, TEX_H = Math.round(TEX_W * CARD_H / CARD_W);
const EMISSIVE = 0.18, EMISSIVE_HOVER = 0.34;

const FONT = '-apple-system, "SF Pro Text", system-ui, "Helvetica Neue", Helvetica, Arial, sans-serif';
const INK = '#1f1e1c', MUTED = '#6b675f', RULE = '#cfc9bd', PAPER = '#f3f0e8';

export type Placard = {
  object: THREE.Object3D;
  /** Half its footprint on the table (x across, z deep) and its height, metres at scale 1, for placing it. (main.ts scales it to the machine.) */
  readonly halfSize: { x: number; z: number; y: number };
  /** The card's mesh: frame the reading view on it. */
  readonly card: THREE.Mesh;
  /** Whether the ray hits the placard (never while it is hidden). */
  hitTest(raycaster: THREE.Raycaster): THREE.Intersection | null;
  setHighlight(on: boolean): void;
  dispose(): void;
};

export function createPlacard(exhibit: Exhibit, machine: Machine, anisotropy = 1): Placard {
  const canvas = document.createElement('canvas');
  canvas.width = TEX_W; canvas.height = TEX_H;
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = anisotropy;
  draw(canvas, exhibit, machine);
  let disposed = false;
  // System fonts are normally ready at once; redraw when the page's fonts settle, in case they were not.
  void document.fonts?.ready.then(() => { if (disposed) return; draw(canvas, exhibit, machine); texture.needsUpdate = true; });

  const metal = new THREE.MeshStandardMaterial({ color: 0x2b2c30, metalness: 0.85, roughness: 0.42, emissive: 0x000000 });
  const cardMat = new THREE.MeshStandardMaterial({ map: texture, roughness: 0.6, metalness: 0, emissive: 0xffffff, emissiveMap: texture, emissiveIntensity: EMISSIVE });

  // The wedge, in profile (back from the front edge, up): a ledge at the front, the sloping face, a flat top, and a vertical back.
  const sin = Math.sin(TILT), cos = Math.cos(TILT);
  const depth = CARD_H * sin + BACK, top = LEDGE + CARD_H * cos;
  const shape = new THREE.Shape([
    new THREE.Vector2(0, 0), new THREE.Vector2(depth, 0), new THREE.Vector2(depth, top),
    new THREE.Vector2(CARD_H * sin, top), new THREE.Vector2(0, LEDGE),
  ]);
  const wedgeW = CARD_W - 0.02;
  const wedgeGeo = new THREE.ExtrudeGeometry(shape, { depth: wedgeW, bevelEnabled: true, bevelSize: 0.0015, bevelThickness: 0.0015, bevelSegments: 2 });
  // Profile x runs backwards (-z), the extrusion across (x); centred on the footprint.
  wedgeGeo.rotateY(Math.PI / 2).translate(-wedgeW / 2, 0.0015, depth / 2);   // (lifted by the bevel, which grows it downwards)
  const wedge = new THREE.Mesh(wedgeGeo, metal);

  // The face: a thin metal frame lying on the slope, and the card on it.
  const normal = new THREE.Vector3(0, sin, cos);
  const slopeMid = new THREE.Vector3(0, LEDGE + CARD_H / 2 * cos, depth / 2 - CARD_H / 2 * sin);
  const frameGeo = new THREE.BoxGeometry(CARD_W + 2 * FRAME, CARD_H + 2 * FRAME, FRAME);
  const frame = new THREE.Mesh(frameGeo, metal);
  frame.position.copy(slopeMid).addScaledVector(normal, FRAME / 2);
  const cardGeo = new THREE.PlaneGeometry(CARD_W, CARD_H);
  const card = new THREE.Mesh(cardGeo, cardMat);
  card.position.copy(slopeMid).addScaledVector(normal, FRAME + 0.0004);
  frame.rotation.x = card.rotation.x = -TILT;
  wedge.castShadow = frame.castShadow = true;
  wedge.receiveShadow = frame.receiveShadow = card.receiveShadow = true;

  const object = new THREE.Group();
  object.name = 'placard';
  object.add(wedge, frame, card);
  const meshes = [wedge, frame, card];

  return {
    object, card,
    halfSize: { x: CARD_W / 2 + FRAME, z: depth / 2 + 0.002, y: top / 2 },
    hitTest(raycaster) {
      if (!object.visible) return null;
      return raycaster.intersectObjects(meshes, false)[0] ?? null;
    },
    setHighlight(on) {
      cardMat.emissiveIntensity = on ? EMISSIVE_HOVER : EMISSIVE;
      metal.emissive.setHex(on ? 0x1a1d24 : 0x000000);
    },
    dispose() {
      disposed = true;
      object.removeFromParent();
      for (const g of [wedgeGeo, frameGeo, cardGeo]) g.dispose();
      metal.dispose(); cardMat.dispose(); texture.dispose();
    },
  };
}

/** The label itself, museum style: name, maker and year, tagline, a few facts, and the footer. */
function draw(canvas: HTMLCanvasElement, exhibit: Exhibit, machine: Machine) {
  const g = canvas.getContext('2d')!;
  const W = canvas.width, H = canvas.height, pad = 140;
  g.fillStyle = PAPER;
  g.fillRect(0, 0, W, H);
  // A hairline border inset from the edge, as printed labels have.
  g.strokeStyle = RULE; g.lineWidth = 4;
  g.strokeRect(48, 48, W - 96, H - 96);
  g.textBaseline = 'alphabetic';
  g.textAlign = 'left';

  let y = pad + 150;
  g.fillStyle = INK;
  fitFont(g, machine.name, 700, 180, W - 2 * pad);
  g.fillText(machine.name, pad, y);

  y += 96;
  g.fillStyle = MUTED;
  g.font = `500 64px ${FONT}`;
  g.fillText(`${exhibit.maker} · ${exhibit.released}`, pad, y);

  y += 110;
  g.fillStyle = INK;
  g.font = `italic 400 70px ${FONT}`;
  for (const line of wrap(g, exhibit.tagline, W - 2 * pad).slice(0, 2)) { g.fillText(line, pad, y); y += 88; }

  y += 10;
  g.fillStyle = RULE;
  g.fillRect(pad, y, W - 2 * pad, 4);
  y += 92;

  // Facts: label on the left in small capitals, value on the right.
  const facts = exhibit.facts.slice(0, 4);
  const rowH = 104;
  for (const [label, value] of facts) {
    g.fillStyle = MUTED;
    g.font = `600 50px ${FONT}`;
    g.fillText(label.toUpperCase(), pad, y);
    g.fillStyle = INK;
    g.textAlign = 'right';
    fitFont(g, value, 500, 62, W - 2 * pad - 560);
    g.fillText(value, W - pad, y);
    g.textAlign = 'left';
    y += rowH;
  }

  g.fillStyle = MUTED;
  g.font = `500 54px ${FONT}`;
  g.textAlign = 'right';
  g.fillText('Tap for the full story ›', W - pad, H - pad + 20);
  g.textAlign = 'left';
}

/** Set the font at `size`, or smaller until `text` fits in `max` pixels. */
function fitFont(g: CanvasRenderingContext2D, text: string, weight: number, size: number, max: number) {
  for (let s = size; s > 24; s -= 4) {
    g.font = `${weight} ${s}px ${FONT}`;
    if (g.measureText(text).width <= max) break;
  }
}

function wrap(g: CanvasRenderingContext2D, text: string, max: number): string[] {
  const lines: string[] = [];
  let line = '';
  for (const word of text.split(/\s+/)) {
    const next = line ? `${line} ${word}` : word;
    if (line && g.measureText(next).width > max) { lines.push(line); line = word; } else line = next;
  }
  if (line) lines.push(line);
  return lines;
}
