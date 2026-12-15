// Polished metal: glossy and satin stainless steel, nickel.
//
// Metal shows nothing but its reflections. The scene's environment is deliberately dim and blurred
// (it only fills the shadows, see main.ts), and three.js applies scene.environmentIntensity to every
// material that uses it, which leaves chrome looking like grey plastic. Metal parts are given their
// own environment instead (studioEnvironment(): high contrast, bright softboxes, unblurred), set as the
// material's envMap so its envMapIntensity is used rather than the scene's.
//
// Mirror-polished parts go further: a MirrorProbe renders the real scene from the part's position
// into a cube map, so they reflect the actual display, base, table and room. It is re-rendered only
// when asked (the arm moved, a machine arrived), not every frame.
import * as THREE from 'three';

export type MetalSpec = {
  /** Material name in the model. Every mesh using it is affected. */
  material: string;
  /** Surface roughness: ~0.02 mirror, ~0.2 satin. */
  roughness: number;
  /** Strength of the reflections (1 = as bright as the room). */
  reflect: number;
  /** Tint of the reflections (linear RGB, as a hex colour). Chrome is near-white, slightly cool. */
  color?: number;
  /** Reflect the live scene (a MirrorProbe) seen from the centre of the mesh with this name. */
  mirror?: string;
  /** 'dark': a black studio with a few thin white strips (a mirror seen in a dark room), not the bright room. */
  env?: 'dark';
};

export type MirrorProbe = {
  /** Re-render what the mirror parts see. Call when something near them moved. */
  update(): void;
  dispose(): void;
};

/** Layer for things only reflections see (e.g. the lamp's bulb). */
export const REFLECTION_LAYER = 1;
const PROBE_SIZE = 256;   // px per cube face

/**
 * Apply `specs` to the model's materials. If a spec asks for a live mirror, returns the probe that
 * keeps its reflections current (the caller calls update() when needed and dispose() with the model).
 */
export function polishMetals(root: THREE.Object3D, specs: MetalSpec[], envMap: THREE.Texture,
  live?: { renderer: THREE.WebGLRenderer; scene: THREE.Scene; background: THREE.Color | THREE.Texture },
  darkEnv?: THREE.Texture): MirrorProbe | null {
  const done = new Set<THREE.Material>();
  const mirrored: THREE.MeshStandardMaterial[] = [];
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    for (const mat of ([] as THREE.Material[]).concat(mesh.material)) {
      const spec = specs.find((s) => s.material === mat.name);
      if (!spec || done.has(mat) || !(mat instanceof THREE.MeshStandardMaterial)) continue;
      done.add(mat);
      mat.metalness = 1;
      mat.roughness = spec.roughness;
      if (spec.color !== undefined) mat.color.setHex(spec.color, THREE.LinearSRGBColorSpace);
      mat.envMap = spec.env === 'dark' && darkEnv ? darkEnv : envMap;
      mat.envMapIntensity = spec.reflect;
      // A clear coat over metal only adds a second, softer reflection that washes the mirror out.
      if (mat instanceof THREE.MeshPhysicalMaterial) mat.clearcoat = 0;
      mat.needsUpdate = true;
      if (spec.mirror) mirrored.push(mat);
    }
  });

  const anchorName = specs.find((s) => s.mirror)?.mirror;
  if (!live || !anchorName || !mirrored.length) return null;
  let anchor: THREE.Object3D | undefined;
  root.traverse((o) => { if (((o.userData?.name as string | undefined) ?? o.name) === anchorName) anchor = o; });
  if (!anchor) return null;
  return createMirrorProbe(live.renderer, live.scene, root, anchor, mirrored, live.background);
}

function createMirrorProbe(renderer: THREE.WebGLRenderer, scene: THREE.Scene, root: THREE.Object3D,
  anchor: THREE.Object3D, materials: THREE.MeshStandardMaterial[], background: THREE.Color | THREE.Texture): MirrorProbe {
  const target = new THREE.WebGLCubeRenderTarget(PROBE_SIZE, { type: THREE.HalfFloatType, generateMipmaps: false });
  const cubeCamera = new THREE.CubeCamera(0.005, 20, target);
  cubeCamera.layers.enable(REFLECTION_LAYER);
  // The cube is filtered for rough reflections here, between frames. Left to three.js, the filtering
  // runs in the middle of the next frame, inside the transmission pass, and disturbs what the see-through
  // parts (dome, drive, bezel edge) draw that frame.
  const pmrem = new THREE.PMREMGenerator(renderer);
  let filtered: THREE.WebGLRenderTarget | null = null;
  for (const m of materials) { m.envMap = target.texture; m.needsUpdate = true; }

  // The mirror parts must not see themselves (they would reflect the inside of the probe).
  const own: THREE.Object3D[] = [];
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (mesh.isMesh && ([] as THREE.Material[]).concat(mesh.material).some((m) => materials.includes(m as THREE.MeshStandardMaterial))) own.push(mesh);
  });

  const box = new THREE.Box3();
  return {
    update() {
      box.setFromObject(anchor);
      box.getCenter(cubeCamera.position);
      // three.js r170 draws transmissive (see-through) materials in an extra pass that afterwards
      // returns to cube face 0, so every later face would be drawn over face 0 and left black.
      // The probe leaves them out (here: the G4's thin acrylic bezel edge).
      const hidden: THREE.Object3D[] = [...own];
      scene.traverse((o) => {
        const mesh = o as THREE.Mesh;
        if (mesh.isMesh && mesh.visible && ([] as THREE.Material[]).concat(mesh.material)
          .some((m) => (m as THREE.MeshPhysicalMaterial).transmission > 0)) hidden.push(mesh);
      });
      for (const o of hidden) o.visible = false;
      // The page's backdrop is a flat 2D gradient: drawn into each cube face it would tile, so the
      // probe sees `background` (a colour or an environment map) beyond the scene instead.
      const bg = scene.background;
      scene.background = background;
      const shadowUpdate = renderer.shadowMap.needsUpdate;
      cubeCamera.update(renderer, scene);
      renderer.shadowMap.needsUpdate = shadowUpdate;
      scene.background = bg;
      for (const o of hidden) o.visible = true;
      const first = !filtered;
      filtered = pmrem.fromCubemap(target.texture, filtered);
      if (first) for (const m of materials) { m.envMap = filtered.texture; m.needsUpdate = true; }
    },
    dispose() { target.dispose(); filtered?.dispose(); pmrem.dispose(); },
  };
}

/**
 * What chrome reflects: the room, with more contrast than the soft one the rest of the scene uses
 * (mostly mid grey, which makes chrome look like matt silver): wood below, a dark horizon band,
 * light walls, and a few bright softbox strips for crisp highlights.
 */
export function studioEnvironment(pmrem: THREE.PMREMGenerator, dark = false): THREE.Texture {
  const scene = new THREE.Scene();
  // The room: a sphere seen from inside. Below the horizon, warm wood (the table the machine
  // stands on); a dark band at the horizon, which gives chrome its crisp dark line; light grey walls
  // and ceiling above.
  const room = new THREE.SphereGeometry(10, 64, 32);
  const pos = room.getAttribute('position');
  const colors = new Float32Array(pos.count * 3);
  const wood = new THREE.Color(0.27, 0.2, 0.14), band = new THREE.Color(0.04, 0.04, 0.045);
  let wall = new THREE.Color(0.42, 0.42, 0.44), ceiling = new THREE.Color(0.75, 0.75, 0.78);
  if (dark) { wood.multiplyScalar(0.5); wall = new THREE.Color(0.16, 0.16, 0.17); ceiling = new THREE.Color(0.38, 0.38, 0.4); }
  const c = new THREE.Color();
  for (let i = 0; i < pos.count; i++) {
    const y = pos.getY(i) / 10;   // -1 (floor) .. 1 (ceiling)
    if (y < -0.08) c.copy(wood).multiplyScalar(THREE.MathUtils.lerp(0.5, 1, (y + 1) / 0.92));
    else if (y < 0.06) c.copy(band);
    else if (y < 0.2) c.lerpColors(band, wall, (y - 0.06) / 0.14);
    else c.lerpColors(wall, ceiling, (y - 0.2) / 0.8);
    colors.set([c.r, c.g, c.b], i * 3);
  }
  room.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  scene.add(new THREE.Mesh(room, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide })));

  // Softboxes: emissive panels facing the centre. Brightness is in linear units (> 1 is HDR).
  const box = (w: number, h: number, at: [number, number, number], bright: number, tint = 0xffffff) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(tint).multiplyScalar(bright), side: THREE.DoubleSide }));
    m.position.set(...at);
    m.lookAt(0, 0, 0);
    scene.add(m);
  };
  box(6, 1.6, [0, 8.5, 1], 9);              // long overhead strip
  box(1.2, 6, [-8, 2.5, 3], 7);              // tall strip front left
  box(1.2, 6, [8, 2.5, -2], 5, 0xe8f0ff);    // tall strip right, cool
  box(5, 2.5, [1, 3, 8.5], 4, 0xfff1dd);     // broad warm panel in front (the lamp side)
  box(3, 1, [-3, 4, -8.5], 3);               // small kicker behind

  const tex = pmrem.fromScene(scene, 0).texture;
  scene.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.geometry.dispose(); (m.material as THREE.Material).dispose(); } });
  return tex;
}
