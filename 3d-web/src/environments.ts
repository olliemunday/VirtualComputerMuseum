// The environments the scene can be set in: what is around the table (backdrop, floor, props).
// The table, the machine on it and the lamp over it stay the same in every environment.
// The page opens on ?environment=<id> (default: the first); the picker (environment-picker.ts)
// changes it in place. The order here is the order in the picker.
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
};

export type Environment = {
  id: string;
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

/** How far the camera stays from the walls of a model environment, metres (the camera's near plane is 0.05). */
const CAMERA_MARGIN = 0.15;

/**
 * A model (public/<file>), floor at y = 0, standing in the scene. `at` is the point of the model's floor
 * (x, z, metres) where the table stands, i.e. that point is moved to the origin. `room` is the open space
 * the camera may move in, in the model's own coordinates (the walls' faces and the ceiling): the camera
 * stays CAMERA_MARGIN inside it.
 */
function modelEnvironment(opts: Pick<Environment, 'id' | 'name' | 'description'> & {
  file: string; background: THREE.ColorRepresentation;
  at?: [number, number];
  /** Parts of the model to take out (by the names they have in the model; e.g. its own furniture). */
  hide?: string[];
  room?: { min: [number, number, number]; max: [number, number, number] };
}): Environment {
  const [atX, atZ] = opts.at ?? [0, 0];
  return {
    id: opts.id, name: opts.name, description: opts.description,
    async load({ scene, loadGlb, onProgress }) {
      const root = await loadGlb(opts.file, onProgress);
      const hidden = new Set((opts.hide ?? []).map((n) => THREE.PropertyBinding.sanitizeNodeName(n)));
      const gone: THREE.Object3D[] = [];
      root.traverse((o) => { if (hidden.has(o.name)) gone.push(o); });
      for (const o of gone) o.removeFromParent();
      for (const n of hidden) if (!gone.some((o) => o.name === n)) console.warn(`${opts.id}: no part named "${n}" to hide`);
      root.position.set(-atX, 0, -atZ);
      root.updateMatrixWorld(true);
      const cameraBounds = opts.room && new THREE.Box3(
        new THREE.Vector3(...opts.room.min).add(new THREE.Vector3(CAMERA_MARGIN - atX, CAMERA_MARGIN, CAMERA_MARGIN - atZ)),
        new THREE.Vector3(...opts.room.max).add(new THREE.Vector3(-CAMERA_MARGIN - atX, -CAMERA_MARGIN, -CAMERA_MARGIN - atZ)));
      // The room is lit by the table's lamp, which hangs above the ceiling: surfaces receive its light and
      // shadows but do not cast them, or the ceiling would put the whole room in shadow.
      root.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.castShadow = false; m.receiveShadow = true; } });
      const previous = scene.background;
      const background = new THREE.Color(opts.background);
      scene.background = background;
      scene.add(root);
      return {
        cameraBounds,
        dispose() {
          scene.remove(root);
          if (scene.background === background) scene.background = previous instanceof THREE.Texture ? null : previous;
          root.traverse((o) => {
            const m = o as THREE.Mesh;
            if (!m.isMesh) return;
            m.geometry.dispose();
            for (const mat of ([] as THREE.Material[]).concat(m.material)) {
              for (const v of Object.values(mat)) if (v instanceof THREE.Texture) v.dispose();
              mat.dispose();
            }
          });
        },
      };
    },
  };
}

/** "Original Backrooms" by Huuxloc (CC BY 4.0, https://skfb.ly/o9REH): see public/backrooms-credits.txt. */
const BACKROOMS = modelEnvironment({ id: 'backrooms', name: 'Backrooms', description: 'Yellow wallpaper, damp carpet', file: 'backrooms.glb', background: 0x1a1710,
  // The table stands in the bay whose walls are at x = 1.20 and 6.27 (room coordinates), about 0.3 m
  // from the wall at z = -3.21; the ceiling is at y = 2.17. The bay is open to the south, so that side is
  // bounded by the next wall (z = 9.2), far beyond where the camera goes.
  at: [3.733, -2.37], room: { min: [1.199, 0, -3.208], max: [6.267, 2.166, 9.238] } });

/** The environments on offer, in picker order. */
/**
 * A conference room (10.3 x 13.1 m, ceiling 3.64 m, floor at y = 0.02) with a marble table and chairs. The
 * marble table (and the block under it) is taken out, as our own table stands in its place. The table goes
 * against the back wall (its panelling is at z = -7.32), clear of the chairs. Camera: inside the walls.
 */
const STUDIO_OFFICE = modelEnvironment({ id: 'studio-office', name: 'Studio Office', description: 'Conference room', file: 'studio-office.glb', background: 0x1a1a1a,
  hide: ['Plane', 'Box323536.001'],
  at: [0, -6.5], room: { min: [-5.1, 0.02, -7.32], max: [5.1, 3.64, 5.69] } });

export const ENVIRONMENTS: Environment[] = [BLANK, BACKROOMS, STUDIO_OFFICE];

/** The environment named by ?environment=<id> in the address, else the first. */
export function environmentFromUrl(): Environment {
  const id = new URLSearchParams(location.search).get('environment');
  return ENVIRONMENTS.find((e) => e.id === id) ?? ENVIRONMENTS[0];
}
