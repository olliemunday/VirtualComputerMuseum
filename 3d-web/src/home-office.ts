// The "Home Office" environment: a small, plainly furnished room built in code (no model file).
// Room coordinates are world coordinates: the table's centre is near the origin, its back edge about
// 0.3 m from the back wall. Oak floor, painted walls with skirting, a window (a real hole) on the left
// looking out on a garden, a door on the right, a bookcase, a plant, a rug, a picture and a clock.
//
// Lighting is the scene's own (the table's lamp, fill and rim; see main.ts): the room adds no lights,
// so the machines look the same as in any other environment. Walls and ceiling carry a little emissive
// so the sides the lights miss do not go black. No part casts shadows (the lamp hangs near the
// ceiling); all of them receive them.
import * as THREE from 'three';

/** Inside faces of the walls, the floor (y = 0) and the ceiling, metres. */
export const HOME_OFFICE_ROOM = { min: [-3, 0, -0.75] as [number, number, number], max: [3, 2.7, 6.25] as [number, number, number] };

const [X0, , Z0] = HOME_OFFICE_ROOM.min;
const [X1, H, Z1] = HOME_OFFICE_ROOM.max;
const WALL = 0.15;   // wall thickness (behind the inside faces)
const WIN = { z: 2.0, width: 1.6, sill: 0.85, top: 2.25 };   // window in the left wall (x = X0)
const DOOR = { z: 5.05, width: 0.9, height: 2.05 };          // door in the right wall (x = X1)

/** A seeded random, so the room looks the same on every load. */
function rng(seed: number) {
  return () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
}

function canvasTexture(w: number, h: number, draw: (g: CanvasRenderingContext2D) => void, renderer: THREE.WebGLRenderer, repeat?: [number, number]) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  draw(c.getContext('2d')!);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); }
  return t;
}

/** Oak boards running front to back: 8 boards across a 1.6 m tile, staggered joints, grain lines. */
function floorTexture(renderer: THREE.WebGLRenderer) {
  const r = rng(7);
  return canvasTexture(1024, 1024, (g) => {
    const boards = 8, bw = 1024 / boards;
    for (let i = 0; i < boards; i++) {
      // Two lengths per board column, joints staggered.
      const joint = Math.floor(r() * 1024);
      for (const [y0, y1] of [[joint - 1024, joint], [joint, joint + 1024]]) {
        const l = 52 + r() * 12, s = 38 + r() * 10, hue = 30 + r() * 6;
        g.fillStyle = `hsl(${hue} ${s}% ${l}%)`;
        g.fillRect(i * bw, y0, bw, y1 - y0);
        // Grain: long, slightly wavy darker lines.
        for (let k = 0; k < 14; k++) {
          const x = i * bw + 4 + r() * (bw - 8);
          g.strokeStyle = `hsla(${hue - 4} ${s + 10}% ${l - 14 - r() * 10}% / ${0.25 + r() * 0.3})`;
          g.lineWidth = 0.6 + r() * 1.4;
          g.beginPath(); g.moveTo(x, y0);
          for (let y = y0; y <= y1; y += 64) g.lineTo(x + Math.sin(y * 0.01 + k) * 2.5, y);
          g.stroke();
        }
        g.fillStyle = 'rgba(40,25,12,0.7)';
        g.fillRect(i * bw, ((y1 % 1024) + 1024) % 1024 - 1, bw, 2);   // butt joint
      }
      g.fillStyle = 'rgba(40,25,12,0.75)';
      g.fillRect(i * bw, 0, 2, 1024);   // gap between boards
    }
  }, renderer, [(X1 - X0) / 1.6, (Z1 - Z0) / 1.6]);
}

/** A wool rug: muted red field, a cream border and a darker inner band. */
function rugTexture(renderer: THREE.WebGLRenderer) {
  const r = rng(3);
  return canvasTexture(1024, 768, (g) => {
    g.fillStyle = '#7a3b30'; g.fillRect(0, 0, 1024, 768);
    g.fillStyle = '#e4d6bb'; g.fillRect(28, 28, 968, 712);
    g.fillStyle = '#2f3c4c'; g.fillRect(52, 52, 920, 664);
    g.fillStyle = '#8c4536'; g.fillRect(84, 84, 856, 600);
    // A simple lozenge medallion and corner motifs.
    g.fillStyle = '#c9a66b';
    g.beginPath(); g.moveTo(512, 220); g.lineTo(700, 384); g.lineTo(512, 548); g.lineTo(324, 384); g.closePath(); g.fill();
    g.fillStyle = '#2f3c4c';
    g.beginPath(); g.moveTo(512, 280); g.lineTo(630, 384); g.lineTo(512, 488); g.lineTo(394, 384); g.closePath(); g.fill();
    for (const [x, y] of [[150, 150], [874, 150], [150, 618], [874, 618]]) {
      g.fillStyle = '#c9a66b'; g.beginPath(); g.arc(x, y, 34, 0, Math.PI * 2); g.fill();
    }
    // Pile: speckle.
    for (let i = 0; i < 24000; i++) {
      g.fillStyle = r() < 0.5 ? 'rgba(0,0,0,0.07)' : 'rgba(255,255,255,0.05)';
      g.fillRect(r() * 1024, r() * 768, 2, 2);
    }
  }, renderer);
}

/** An abstract painting: blocks of colour on a warm ground. */
function paintingTexture(renderer: THREE.WebGLRenderer) {
  return canvasTexture(768, 512, (g) => {
    g.fillStyle = '#e9e1d0'; g.fillRect(0, 0, 768, 512);
    const blocks: [string, number, number, number, number][] = [
      ['#c4502f', 60, 70, 300, 220], ['#2c4a6b', 400, 60, 300, 140], ['#e0b13c', 400, 230, 140, 220],
      ['#3e6b4f', 570, 230, 130, 220], ['#1f1f22', 60, 320, 300, 130],
    ];
    for (const [c, x, y, w, h] of blocks) { g.fillStyle = c; g.fillRect(x, y, w, h); }
    g.strokeStyle = 'rgba(0,0,0,0.12)'; g.lineWidth = 2;
    for (let i = 0; i < 160; i++) { const x = (i * 97) % 768, y = (i * 53) % 512; g.beginPath(); g.moveTo(x, y); g.lineTo(x + 14, y + 3); g.stroke(); }
  }, renderer);
}

/** What the window looks out on: sky, a far line of hills and trees, a lawn. Unlit. */
function gardenTexture(renderer: THREE.WebGLRenderer) {
  const r = rng(11);
  return canvasTexture(2048, 1024, (g) => {
    const sky = g.createLinearGradient(0, 0, 0, 640);
    sky.addColorStop(0, '#7fa8d6'); sky.addColorStop(1, '#d9e7f2');
    g.fillStyle = sky; g.fillRect(0, 0, 2048, 1024);
    // Clouds.
    for (let i = 0; i < 14; i++) {
      const cx = r() * 2048, cy = 80 + r() * 260;
      for (let k = 0; k < 7; k++) {
        g.fillStyle = 'rgba(255,255,255,0.55)';
        g.beginPath(); g.ellipse(cx + (r() - 0.5) * 160, cy + (r() - 0.5) * 30, 50 + r() * 60, 18 + r() * 16, 0, 0, Math.PI * 2); g.fill();
      }
    }
    // Far hills.
    g.fillStyle = '#8fa98c';
    g.beginPath(); g.moveTo(0, 640);
    for (let x = 0; x <= 2048; x += 32) g.lineTo(x, 560 + Math.sin(x * 0.003) * 30 + Math.sin(x * 0.011) * 12);
    g.lineTo(2048, 1024); g.lineTo(0, 1024); g.fill();
    // Trees.
    for (let i = 0; i < 160; i++) {
      const x = r() * 2048, y = 615 + r() * 45, s = 10 + r() * 26;
      g.fillStyle = `hsl(${100 + r() * 30} ${25 + r() * 20}% ${22 + r() * 14}%)`;
      g.beginPath(); g.ellipse(x, y - s * 0.6, s * 0.55, s, 0, 0, Math.PI * 2); g.fill();
    }
    // Lawn.
    const lawn = g.createLinearGradient(0, 660, 0, 1024);
    lawn.addColorStop(0, '#7f9f55'); lawn.addColorStop(1, '#5b7c39');
    g.fillStyle = lawn; g.fillRect(0, 660, 2048, 364);
  }, renderer);
}

/** A plain clock face reading ten past ten. */
function clockTexture(renderer: THREE.WebGLRenderer) {
  return canvasTexture(256, 256, (g) => {
    g.fillStyle = '#f6f3ec'; g.beginPath(); g.arc(128, 128, 126, 0, Math.PI * 2); g.fill();
    g.fillStyle = '#222';
    for (let i = 0; i < 12; i++) {
      const a = (i / 12) * Math.PI * 2;
      g.save(); g.translate(128, 128); g.rotate(a); g.fillRect(-3, -112, 6, i % 3 ? 14 : 24); g.restore();
    }
    const hand = (a: number, len: number, w: number) => { g.save(); g.translate(128, 128); g.rotate(a); g.fillRect(-w / 2, -len, w, len + 12); g.restore(); };
    hand((10 + 10 / 60) / 12 * Math.PI * 2, 62, 8);
    hand(10 / 60 * Math.PI * 2, 96, 5);
    g.beginPath(); g.arc(128, 128, 7, 0, Math.PI * 2); g.fill();
  }, renderer);
}

export type HomeOffice = { root: THREE.Group };

export function buildHomeOffice(renderer: THREE.WebGLRenderer): HomeOffice {
  const root = new THREE.Group();
  root.name = 'HomeOffice';
  const r = rng(42);

  // Every surface is faintly self-lit (its own colour), so the sides the scene's lights miss stay readable.
  const std = (color: THREE.ColorRepresentation, roughness = 0.8, extra: THREE.MeshStandardMaterialParameters = {}) =>
    new THREE.MeshStandardMaterial({ color, roughness, metalness: 0, emissive: new THREE.Color(color).multiplyScalar(0.12), emissiveMap: extra.map, ...extra });
  // Paint: the same colour faintly self-lit, so walls the scene's lights miss stay readable.
  const paint = (color: number, glow: number) => std(color, 0.92, { emissive: new THREE.Color(color).multiplyScalar(glow) });

  const box = (name: string, size: [number, number, number], pos: [number, number, number], mat: THREE.Material | THREE.Material[], parent: THREE.Object3D = root) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(...size), mat);
    m.name = name; m.position.set(...pos); parent.add(m);
    return m;
  };

  // ---- Shell ----
  const floorMat = std(0xffffff, 0.55, { map: floorTexture(renderer) });
  box('Floor', [X1 - X0 + 2 * WALL, 0.05, Z1 - Z0 + 2 * WALL], [(X0 + X1) / 2, -0.025, (Z0 + Z1) / 2], floorMat);
  const wallMat = paint(0xebe4d6, 0.3);
  const ceilMat = paint(0xf4f2ee, 0.35);
  box('Ceiling', [X1 - X0 + 2 * WALL, 0.05, Z1 - Z0 + 2 * WALL], [(X0 + X1) / 2, H + 0.025, (Z0 + Z1) / 2], ceilMat);
  const midX = (X0 + X1) / 2, spanX = X1 - X0 + 2 * WALL, midZ = (Z0 + Z1) / 2;
  box('WallBack', [spanX, H, WALL], [midX, H / 2, Z0 - WALL / 2], wallMat);
  box('WallFront', [spanX, H, WALL], [midX, H / 2, Z1 + WALL / 2], wallMat);
  // Left wall, in four pieces around the window opening.
  const wz0 = WIN.z - WIN.width / 2, wz1 = WIN.z + WIN.width / 2, lx = X0 - WALL / 2;
  box('WallLeftBack', [WALL, H, wz0 - Z0], [lx, H / 2, (Z0 + wz0) / 2], wallMat);
  box('WallLeftFront', [WALL, H, Z1 - wz1], [lx, H / 2, (wz1 + Z1) / 2], wallMat);
  box('WallLeftBelow', [WALL, WIN.sill, WIN.width], [lx, WIN.sill / 2, WIN.z], wallMat);
  box('WallLeftAbove', [WALL, H - WIN.top, WIN.width], [lx, (H + WIN.top) / 2, WIN.z], wallMat);
  // Right wall, around the door (the door leaf fills the opening).
  const dz0 = DOOR.z - DOOR.width / 2, dz1 = DOOR.z + DOOR.width / 2, rx = X1 + WALL / 2;
  box('WallRightBack', [WALL, H, dz0 - Z0], [rx, H / 2, (Z0 + dz0) / 2], wallMat);
  box('WallRightFront', [WALL, H, Z1 - dz1], [rx, H / 2, (dz1 + Z1) / 2], wallMat);
  box('WallRightAbove', [WALL, H - DOOR.height, DOOR.width], [rx, (H + DOOR.height) / 2, DOOR.z], wallMat);

  // Skirting boards: 10 cm tall, 1.8 cm proud of the wall.
  const trim = std(0xf3f1ec, 0.5);
  const SK = { h: 0.1, t: 0.018 };
  box('SkirtingBack', [X1 - X0, SK.h, SK.t], [midX, SK.h / 2, Z0 + SK.t / 2], trim);
  box('SkirtingFront', [X1 - X0, SK.h, SK.t], [midX, SK.h / 2, Z1 - SK.t / 2], trim);
  box('SkirtingLeft', [SK.t, SK.h, Z1 - Z0 - 2 * SK.t], [X0 + SK.t / 2, SK.h / 2, midZ], trim);
  box('SkirtingRightBack', [SK.t, SK.h, dz0 - 0.07 - Z0 - SK.t], [X1 - SK.t / 2, SK.h / 2, (Z0 + SK.t + dz0 - 0.07) / 2], trim);
  box('SkirtingRightFront', [SK.t, SK.h, Z1 - SK.t - dz1 - 0.07], [X1 - SK.t / 2, SK.h / 2, (dz1 + 0.07 + Z1 - SK.t) / 2], trim);

  // ---- Window ----
  const frameMat = std(0xf5f4f0, 0.4);
  const win = new THREE.Group(); win.name = 'Window'; root.add(win);
  const fx = X0 - WALL / 2, FT = 0.06;   // frame sits mid-wall
  box('WindowFrameTop', [WALL, FT, WIN.width], [fx, WIN.top - FT / 2, WIN.z], frameMat, win);
  box('WindowFrameBottom', [WALL, FT, WIN.width], [fx, WIN.sill + FT / 2, WIN.z], frameMat, win);
  box('WindowFrameBack', [WALL, WIN.top - WIN.sill, FT], [fx, (WIN.top + WIN.sill) / 2, wz0 + FT / 2], frameMat, win);
  box('WindowFrameFront', [WALL, WIN.top - WIN.sill, FT], [fx, (WIN.top + WIN.sill) / 2, wz1 - FT / 2], frameMat, win);
  box('WindowMullion', [0.05, WIN.top - WIN.sill, 0.04], [fx, (WIN.top + WIN.sill) / 2, WIN.z], frameMat, win);
  box('WindowTransom', [0.05, 0.04, WIN.width], [fx, WIN.sill + (WIN.top - WIN.sill) * 0.72, WIN.z], frameMat, win);
  const glass = new THREE.Mesh(new THREE.PlaneGeometry(WIN.width - 2 * FT, WIN.top - WIN.sill - 2 * FT),
    std(0xdfeef5, 0.05, { transparent: true, opacity: 0.12, depthWrite: false, side: THREE.DoubleSide }));
  glass.name = 'WindowGlass'; glass.rotation.y = Math.PI / 2; glass.position.set(fx - 0.01, (WIN.top + WIN.sill) / 2, WIN.z); win.add(glass);
  box('WindowSill', [0.2, 0.03, WIN.width + 0.16], [X0 + 0.035, WIN.sill - 0.015, WIN.z], trim, win);
  // The view: a big unlit picture well outside.
  const garden = new THREE.Mesh(new THREE.PlaneGeometry(28, 14), new THREE.MeshBasicMaterial({ map: gardenTexture(renderer) }));
  garden.name = 'WindowView'; garden.rotation.y = Math.PI / 2; garden.position.set(X0 - 8, 2.9, WIN.z); root.add(garden);
  // Radiator under the window: a row of columns on two brackets.
  const rad = new THREE.Group(); rad.name = 'Radiator'; root.add(rad);
  const radMat = std(0xf1f0ec, 0.35);
  const RW = 1.2, RH = 0.55, cols = 20;
  for (let i = 0; i < cols; i++) {
    const z = WIN.z - RW / 2 + (i + 0.5) * (RW / cols);
    box(`RadiatorColumn${i}`, [0.07, RH, RW / cols * 0.7], [X0 + 0.06, 0.15 + RH / 2, z], radMat, rad);
  }
  box('RadiatorTop', [0.07, 0.03, RW], [X0 + 0.06, 0.15 + RH - 0.04, WIN.z], radMat, rad);
  box('RadiatorBottom', [0.07, 0.03, RW], [X0 + 0.06, 0.15 + 0.04, WIN.z], radMat, rad);

  // ---- Door ----
  const door = new THREE.Group(); door.name = 'Door'; root.add(door);
  const doorMat = std(0xf2efe8, 0.45);
  box('DoorLeaf', [0.04, DOOR.height, DOOR.width], [X1 + 0.02, DOOR.height / 2, DOOR.z], doorMat, door);
  // Panels: raised slabs a few mm proud of the leaf.
  for (const [y, h] of [[0.55, 0.75], [1.45, 0.85]]) {
    for (const s of [-1, 1]) box('DoorPanel', [0.012, h, 0.32], [X1 - 0.006, y, DOOR.z + s * 0.2], doorMat, door);
  }
  const arch = 0.07;   // architrave
  box('DoorArchBack', [0.02, DOOR.height + arch, arch], [X1 - 0.01, (DOOR.height + arch) / 2, dz0 - arch / 2], trim, door);
  box('DoorArchFront', [0.02, DOOR.height + arch, arch], [X1 - 0.01, (DOOR.height + arch) / 2, dz1 + arch / 2], trim, door);
  box('DoorArchTop', [0.02, arch, DOOR.width + 2 * arch], [X1 - 0.01, DOOR.height + arch / 2, DOOR.z], trim, door);
  const brass = std(0xb8964f, 0.3, { metalness: 1 });
  const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.01, 0.12, 12), brass);
  handle.name = 'DoorHandle'; handle.rotation.x = Math.PI / 2; handle.position.set(X1 - 0.06, 1.0, dz0 + 0.12); door.add(handle);
  const rose = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, 0.012, 20), brass);
  rose.name = 'DoorRose'; rose.rotation.z = Math.PI / 2; rose.position.set(X1 - 0.006, 1.0, dz0 + 0.07); door.add(rose);
  const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.009, 0.009, 0.05, 10), brass);
  stem.name = 'DoorHandleStem'; stem.rotation.z = Math.PI / 2; stem.position.set(X1 - 0.035, 1.0, dz0 + 0.07); door.add(stem);

  // ---- Bookcase (back wall, right of the table) ----
  const shelf = new THREE.Group(); shelf.name = 'Bookcase'; root.add(shelf);
  const wood = std(0x6b4a2f, 0.6);
  const BC = { x: 2.3, w: 0.9, h: 2.0, d: 0.32, t: 0.02 };
  const bz = Z0 + BC.d / 2 + 0.01;
  box('BookcaseSideL', [BC.t, BC.h, BC.d], [BC.x - BC.w / 2 + BC.t / 2, BC.h / 2, bz], wood, shelf);
  box('BookcaseSideR', [BC.t, BC.h, BC.d], [BC.x + BC.w / 2 - BC.t / 2, BC.h / 2, bz], wood, shelf);
  box('BookcaseBack', [BC.w, BC.h, 0.008], [BC.x, BC.h / 2, Z0 + 0.014], wood, shelf);
  const levels = [0.06, 0.45, 0.84, 1.23, 1.62, BC.h - BC.t / 2];
  for (const y of levels) box('BookcaseShelf', [BC.w - 2 * BC.t, BC.t, BC.d - 0.01], [BC.x, y, bz + 0.005], wood, shelf);
  box('BookcasePlinth', [BC.w - 2 * BC.t, 0.06, 0.015], [BC.x, 0.03, bz + BC.d / 2 - 0.008], wood, shelf);
  const bookColours = [0x7b2d26, 0x2b4a6f, 0x3f5e3a, 0xc9a24a, 0x5a3d5c, 0x1f2a33, 0xb35a33, 0xd9d2c0, 0x8a8f94, 0x24533f];
  const bookMats = bookColours.map((c) => std(c, 0.75));
  for (let s = 0; s < levels.length - 1; s++) {
    const y0 = levels[s] + BC.t / 2;
    let x = BC.x - BC.w / 2 + BC.t + 0.01;
    const end = BC.x + BC.w / 2 - BC.t - 0.01 - (s === 2 ? 0.3 : 0);   // a gap on one shelf for a little stack
    while (true) {
      const w = 0.018 + r() * 0.03, h = 0.2 + r() * 0.12, d = 0.16 + r() * 0.08;
      if (x + w > end) break;
      const lean = x + w > end - 0.04 && r() < 0.5 ? 0.12 : 0;   // the last book sometimes leans
      const b = box('Book', [w, h, d], [x + w / 2, y0 + h / 2, bz + BC.d / 2 - d / 2 - 0.02], bookMats[Math.floor(r() * bookMats.length)], shelf);
      b.rotation.z = -lean;
      x += w + 0.002;
    }
    if (s === 2) {   // books lying flat in the gap
      let y = y0;
      for (let k = 0; k < 3; k++) {
        const h = 0.025 + r() * 0.02;
        box('BookFlat', [0.22 - k * 0.02, h, 0.16], [end + 0.16, y + h / 2, bz + 0.04], bookMats[(k * 3 + 1) % bookMats.length], shelf);
        y += h;
      }
    }
  }

  // ---- Plant (back left corner) ----
  const plant = new THREE.Group(); plant.name = 'Plant'; plant.position.set(X0 + 0.42, 0, Z0 + 0.4); root.add(plant);
  const pot = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.13, 0.36, 28), std(0xd9d4cc, 0.6));
  pot.name = 'PlantPot'; pot.position.y = 0.18; plant.add(pot);
  const soil = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.01, 28), std(0x3a2a1c, 1));
  soil.name = 'PlantSoil'; soil.position.y = 0.34; plant.add(soil);
  const trunkMat = std(0x5b4430, 0.9);
  const leafMat = std(0x46783a, 0.6, { side: THREE.DoubleSide, emissive: 0x0c1a08 });
  const leafGeom = new THREE.SphereGeometry(1, 10, 6);
  leafGeom.scale(0.075, 0.004, 0.14);
  leafGeom.translate(0, 0, 0.12);   // pivot at the leaf's stalk
  for (let t = 0; t < 4; t++) {
    const a = (t / 4) * Math.PI * 2, lean = 0.1 + r() * 0.08, len = 1.0 + r() * 0.4;
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.015, len, 8), trunkMat);
    trunk.name = 'PlantTrunk';
    trunk.position.set(Math.cos(a) * lean * len / 2, 0.34 + len / 2, Math.sin(a) * lean * len / 2);
    trunk.rotation.set(Math.sin(a) * lean, 0, -Math.cos(a) * lean);
    plant.add(trunk);
    for (let k = 0; k < 18; k++) {
      const f = 0.3 + (k / 18) * 0.72;
      const leaf = new THREE.Mesh(leafGeom, leafMat);
      leaf.name = 'PlantLeaf';
      leaf.position.set(Math.cos(a) * lean * len * f, 0.34 + len * f, Math.sin(a) * lean * len * f);
      leaf.rotation.set(-0.5 + r() * 0.6, r() * Math.PI * 2, 0, 'YXZ');
      plant.add(leaf);
    }
  }

  // ---- Rug (under the table, 12 mm thick) ----
  const rugMat = std(0xffffff, 0.95, { map: rugTexture(renderer) });
  const rugSide = std(0x6b342a, 0.95);
  box('Rug', [3.0, 0.012, 2.25], [0, 0.006, 0.75], [rugSide, rugSide, rugMat, rugSide, rugSide, rugSide]);

  // ---- Picture (back wall, above the table) ----
  const pic = new THREE.Group(); pic.name = 'Picture'; root.add(pic);
  const PIC = { w: 0.9, h: 0.6, y: 1.95, d: 0.03, f: 0.035 };
  const picFrame = std(0x1d1b19, 0.5);
  box('PictureFrameTop', [PIC.w + 2 * PIC.f, PIC.f, PIC.d], [0, PIC.y + PIC.h / 2 + PIC.f / 2, Z0 + PIC.d / 2], picFrame, pic);
  box('PictureFrameBottom', [PIC.w + 2 * PIC.f, PIC.f, PIC.d], [0, PIC.y - PIC.h / 2 - PIC.f / 2, Z0 + PIC.d / 2], picFrame, pic);
  box('PictureFrameLeft', [PIC.f, PIC.h, PIC.d], [-PIC.w / 2 - PIC.f / 2, PIC.y, Z0 + PIC.d / 2], picFrame, pic);
  box('PictureFrameRight', [PIC.f, PIC.h, PIC.d], [PIC.w / 2 + PIC.f / 2, PIC.y, Z0 + PIC.d / 2], picFrame, pic);
  const canvasMat = std(0xffffff, 0.85, { map: paintingTexture(renderer) });
  box('PictureCanvas', [PIC.w, PIC.h, 0.012], [0, PIC.y, Z0 + 0.012], [picFrame, picFrame, picFrame, picFrame, canvasMat, picFrame], pic);

  // ---- Clock (right wall) ----
  const clock = new THREE.Group(); clock.name = 'Clock'; root.add(clock);
  const rimMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.04, 40, 1, true), std(0x2a2a2a, 0.4, { side: THREE.DoubleSide }));
  rimMesh.name = 'ClockRim'; rimMesh.rotation.z = Math.PI / 2; rimMesh.position.set(X1 - 0.02, 1.95, 2.2); clock.add(rimMesh);
  const face = new THREE.Mesh(new THREE.CircleGeometry(0.168, 40), std(0xffffff, 0.6, { map: clockTexture(renderer) }));
  face.name = 'ClockFace'; face.rotation.y = -Math.PI / 2; face.position.set(X1 - 0.012, 1.95, 2.2); clock.add(face);
  const back = new THREE.Mesh(new THREE.CircleGeometry(0.17, 40), std(0x2a2a2a, 0.6));
  back.name = 'ClockBack'; back.rotation.y = -Math.PI / 2; back.position.set(X1 - 0.003, 1.95, 2.2); clock.add(back);

  // ---- Ceiling light: a flush opal disc ----
  const lamp = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.24, 0.05, 40),
    new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xfff3dd, emissiveIntensity: 1.6, roughness: 0.6 }));
  lamp.name = 'CeilingLight'; lamp.position.set(0, H - 0.025, 2.4); root.add(lamp);

  // ---- Front wall: a low sideboard with a lamp, so the room has something behind the camera ----
  const side = new THREE.Group(); side.name = 'Sideboard'; root.add(side);
  const SB = { x: -0.6, w: 1.6, h: 0.75, d: 0.42 };
  const sz = Z1 - SB.d / 2 - 0.01;
  box('SideboardBody', [SB.w, SB.h - 0.1, SB.d], [SB.x, 0.1 + (SB.h - 0.1) / 2, sz], wood, side);
  for (const s of [-1, 1]) for (const t of [-1, 1]) {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.012, 0.1, 10), wood);
    leg.name = 'SideboardLeg'; leg.position.set(SB.x + s * (SB.w / 2 - 0.06), 0.05, sz + t * (SB.d / 2 - 0.06)); side.add(leg);
  }
  const doorFace = std(0x7a5636, 0.55);
  for (let i = 0; i < 3; i++) {
    const dw = (SB.w - 0.04) / 3;
    box('SideboardDoor', [dw - 0.01, SB.h - 0.16, 0.012], [SB.x - SB.w / 2 + 0.02 + dw * (i + 0.5), 0.1 + (SB.h - 0.1) / 2, sz - SB.d / 2 - 0.006], doorFace, side);
    const knob = new THREE.Mesh(new THREE.SphereGeometry(0.012, 10, 8), brass);
    knob.name = 'SideboardKnob'; knob.position.set(SB.x - SB.w / 2 + 0.02 + dw * (i + 0.5), 0.1 + (SB.h - 0.1) * 0.7, sz - SB.d / 2 - 0.02); side.add(knob);
  }
  // Table lamp on it.
  const lampBase = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.09, 0.3, 24), std(0x335c67, 0.35));
  lampBase.name = 'SideLampBase'; lampBase.position.set(SB.x - 0.5, SB.h + 0.15, sz); side.add(lampBase);
  const shade = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.18, 0.22, 28, 1, true),
    std(0xf3e8d2, 0.9, { side: THREE.DoubleSide, emissive: 0xffe1b0, emissiveIntensity: 0.35 }));
  shade.name = 'SideLampShade'; shade.position.set(SB.x - 0.5, SB.h + 0.42, sz); side.add(shade);
  // A few books standing upright.
  for (let i = 0; i < 6; i++) {
    const w = 0.025 + r() * 0.02, h = 0.2 + r() * 0.07;
    box('SideboardBook', [w, h, 0.17], [SB.x + 0.25 + i * 0.045, SB.h + h / 2, sz], bookMats[(i * 7) % bookMats.length], side);
  }

  // Receive the lamp's shadow everywhere; cast none (see the header).
  root.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.castShadow = false; m.receiveShadow = true; } });
  garden.receiveShadow = false;
  return { root };
}

/** Free everything under `root` (geometries, materials and their textures). */
export function disposeTree(root: THREE.Object3D) {
  const seen = new Set<unknown>();
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    if (!seen.has(m.geometry)) { seen.add(m.geometry); m.geometry.dispose(); }
    for (const mat of ([] as THREE.Material[]).concat(m.material)) {
      if (seen.has(mat)) continue;
      seen.add(mat);
      for (const v of Object.values(mat)) if (v instanceof THREE.Texture) v.dispose();
      mat.dispose();
    }
  });
}
