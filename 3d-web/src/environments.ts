// The environment the scene is set in: what is around the table (backdrop, floor, props).
// The table, the machine on it and the lamp over it stay the same in every environment.
// For now there is one (BLANK) and no picker; the Home Office, Frutiger Aero, Backrooms and Studio Office
// rooms and the picker were taken out on 2026-12-15 (in git history before that date).
//
// To add one: write an `Environment` below and add it to ENVIRONMENTS. Its `load` puts whatever it
// needs in the scene and returns an instance whose `dispose` takes all of it out again (and frees
// geometry, materials and textures it made). Notes for authors:
//   - The table's top is at y = TABLE_TOP, and the machine on it stands at the origin. While the
//     camera flies between machines the tables move, then everything is shifted back; so keep an
//     environment's props near the origin or far enough away not to notice, rather than relying on
//     them lining up with a particular table.
//   - Only change scene state you restore in `dispose` (background, fog, environment lighting...), and
//     only if it is still yours (the next environment loads before the last one is disposed).
//   - Shadows are only redrawn when the pose changes (see main.ts): props that move must be part of it.
import * as THREE from 'three';

/** Height of the table top above the floor, metres. */
export const TABLE_TOP = 0.86;

export type EnvironmentContext = {
  scene: THREE.Scene;
  renderer: THREE.WebGLRenderer;
  /** Load a model from public/ (in the same way as the machines'). */
  loadGlb: (file: string, onProgress?: (p: number) => void) => Promise<THREE.Object3D>;
  /** Report loading progress, 0..1. */
  onProgress?: (p: number) => void;
};

export type EnvironmentInstance = {
  /** Take the environment out of the scene and free what it made. */
  dispose(): void;
  /**
   * Where the camera may go (world coordinates, machine at the origin): it is kept inside this box,
   * so it stops at the walls and ceiling instead of passing through them. None: unrestricted.
   */
  cameraBounds?: THREE.Box3;
  /** The environment's model, so free look can collide with it. */
  root?: THREE.Object3D;
  /**
   * The Room lights slider moved (level: 0 Lights off .. max Normal, fractions between notches). An environment
   * with this sets its own look for each level (e.g. time of day); without it setEnvironmentLevel dims the model.
   */
  setLevel?(level: number, max: number): void;
};

/**
 * How an environment lights the machine (multipliers on main.ts's lamp, fill, rim, reflections and exposure,
 * and the lights' colours). The Room lights slider still scales all of it, so each level looks the same kind
 * of light in every environment. Leave out what stays as it is.
 */
export type EnvironmentLighting = {
  lamp?: number; fill?: number; rim?: number;
  /** Reflections and ambient light from the environment (scene.environmentIntensity). */
  env?: number;
  exposure?: number;
  lampColor?: THREE.ColorRepresentation; fillColor?: THREE.ColorRepresentation; rimColor?: THREE.ColorRepresentation;
  /** Replace the slider's own values at each notch (Lights off, Night, Dimmed, Normal) for this environment. */
  levels?: { exposure?: number[]; env?: number[]; backdrop?: number[] };
};

export type Environment = {
  id: string;
  /** How it lights the machine; none: main.ts's own lighting. */
  lighting?: EnvironmentLighting;
  /** Name in the picker. */
  name: string;
  /** Second line in the picker. */
  description: string;
  load(ctx: EnvironmentContext): Promise<EnvironmentInstance> | EnvironmentInstance;
};

/**
 * An invisible floor (y = 0) that only shows the shadows falling on it. Any environment with no floor
 * of its own can use it to keep the table's shadow.
 */
export function shadowFloor(scene: THREE.Scene): EnvironmentInstance {
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(16, 16), new THREE.ShadowMaterial({ opacity: 0.3 }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.0005;
  floor.receiveShadow = true;
  scene.add(floor);
  return {
    dispose() {
      scene.remove(floor);
      floor.geometry.dispose();
      (floor.material as THREE.Material).dispose();
    },
  };
}

/** Nothing around the table: a dim, warm backdrop, lighter behind the machine and darker towards the edges. */
const BLANK: Environment = {
  id: 'blank',
  name: 'Blank',
  description: 'Just the table',
  load({ scene }) {
    const c = document.createElement('canvas'); c.width = 512; c.height = 512;
    const g = c.getContext('2d')!;
    const grad = g.createRadialGradient(256, 200, 20, 256, 230, 400);
    grad.addColorStop(0, '#c9c4bd'); grad.addColorStop(0.55, '#9e9992'); grad.addColorStop(1, '#5e5a55');
    g.fillStyle = grad; g.fillRect(0, 0, 512, 512);
    const backdrop = new THREE.CanvasTexture(c);
    backdrop.colorSpace = THREE.SRGBColorSpace;
    scene.background = backdrop;
    const floor = shadowFloor(scene);
    return {
      dispose() {
        if (scene.background === backdrop) scene.background = null;
        backdrop.dispose();
        floor.dispose();
      },
    };
  },
};

/** Where the reflections are captured from: about where a desk machine's middle is. */
const CAPTURE_AT = new THREE.Vector3(0, TABLE_TOP + 0.3, 0.1);

/**
 * The environment's own reflection map: its model rendered round the machine's place into a PMREM cube
 * (main.ts uses it as scene.environment), so machines reflect, and are lit by, the room they stand in. The
 * model is lit for the capture by a soft even light (for rooms whose materials are lit, not baked).
 * Returns null for an environment with no model.
 */
export function captureEnvironment(renderer: THREE.WebGLRenderer, instance: EnvironmentInstance, background: THREE.Color | null): THREE.Texture | null {
  const root = instance.root;
  if (!root) return null;
  const parent = root.parent, at = root.position.clone();
  const temp = new THREE.Scene();
  temp.background = background;
  const hemi = new THREE.HemisphereLight(0xffffff, 0x8a8070, 1.6);
  temp.add(hemi, root);
  root.position.sub(CAPTURE_AT);   // fromScene renders from the origin
  root.updateMatrixWorld(true);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const tex = pmrem.fromScene(temp, 0.02, 0.05, 60).texture;
  pmrem.dispose();
  root.position.copy(at);
  if (parent) parent.add(root); else temp.remove(root);
  root.updateMatrixWorld(true);
  return tex;
}

/**
 * The Room lights level on the environment itself: its glow (emissive) and its unlit parts (a sky dome,
 * a view out of a window) scaled by `k` (1: as modelled). Lit surfaces follow the scene's lights anyway.
 */
export function setEnvironmentLevel(root: THREE.Object3D, k: number) {
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    for (const mat of ([] as THREE.Material[]).concat(m.material)) {
      const d = mat.userData as { baseEmissive?: number; baseColor?: THREE.Color };
      if (mat instanceof THREE.MeshStandardMaterial) {
        d.baseEmissive ??= mat.emissiveIntensity;
        mat.emissiveIntensity = d.baseEmissive * k;
      } else if (mat instanceof THREE.MeshBasicMaterial) {
        d.baseColor ??= mat.color.clone();
        mat.color.copy(d.baseColor).multiplyScalar(k);
      } else if (mat instanceof THREE.ShaderMaterial && mat.uniforms.uLevel) {
        mat.uniforms.uLevel.value = k;   // a shader that takes the level itself
      }
    }
  });
}

/** Only the blank room for now. More environments (and the picker) may come back later: see git history. */
export const ENVIRONMENTS: Environment[] = [BLANK];
