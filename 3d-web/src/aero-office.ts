// The "Frutiger Aero" environment: a glossy white room with glass walls (back and left) looking out on a
// bright, clean world. The room and the world outside are a Blender model (models/scenes/frutiger-aero,
// public/frutiger-aero.glb): the room is baked (PBR atlases plus a baked lightmap as its emissive map) and
// the outside is a Cycles panorama on an unlit sphere, `SkyDome` (radius 38 m, inside the camera's 50 m).
// This file adds what moves: soap bubbles rising past the windows (all in a shader) and the fish in the
// fishbowl (`Fish_1`..`Fish_3`, swimming along their local +x round the bowl's axis).
import * as THREE from 'three';

/** Inside faces of the walls, the floor (y = 0) and the ceiling, metres. */
export const AERO_ROOM = { min: [-3.5, 0, -0.75] as [number, number, number], max: [3.5, 3, 6] as [number, number, number] };

export const AERO_MODEL = 'frutiger-aero.glb';

/** Where the panorama's sun is (it lights the bubbles' highlights). */
const SUN = new THREE.Vector3(-0.494, 0.829, 0.262).normalize();   // exterior.py SUN_EL 56, SUN_AZ 208
/** The fishbowl's axis (x, z) in the model. */
const BOWL = { x: 3.05, z: -0.3 };

function rng(seed: number) {
  return () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
}

/** Soap bubbles: rim-lit, iridescent, rising and swaying (all in the shader). Most are outside; a few small ones drift up inside. */
function bubbles(): THREE.Mesh {
  const r = rng(5);
  const [X0, , Z0] = AERO_ROOM.min;
  const OUT = 230, IN = 40, COUNT = OUT + IN;
  const sphere = new THREE.SphereGeometry(1, 28, 18);
  const g = new THREE.InstancedBufferGeometry();
  g.index = sphere.index; g.setAttribute('position', sphere.attributes.position); g.setAttribute('normal', sphere.attributes.normal);
  const off = new Float32Array(COUNT * 4), sc = new Float32Array(COUNT), wrap = new Float32Array(COUNT * 2);
  for (let i = 0; i < COUNT; i++) {
    let x: number, y: number, z: number, s_: number, w: number, base: number;
    if (i < OUT) {   // outside the back window or the left one; the big ones close to the glass
      const big = r() < 0.08;
      const near = big ? 1.2 + r() * 4 : 1.2 + Math.pow(r(), 1.5) * 18;
      if (r() < 0.6) { x = -16 + r() * 32; z = Z0 - near; } else { x = X0 - near; z = -6 + r() * 14; }
      y = r() * 14; base = -1; w = 14;
      s_ = big ? 0.55 + r() * 0.9 : 0.04 + Math.pow(r(), 2.2) * 0.3;
    } else {         // inside: along the left glass and the back corner, clear of the table
      if (r() < 0.7) { x = X0 + 0.25 + r() * 0.9; z = -0.4 + r() * 5.6; } else { x = 1.3 + r() * 1.9; z = Z0 + 0.2 + r() * 0.5; }
      y = r() * 3.2; base = 0; w = 3.2;
      s_ = 0.025 + Math.pow(r(), 2) * 0.07;
    }
    off.set([x, y, z, r()], i * 4); sc[i] = s_; wrap.set([w, base], i * 2);
  }
  g.setAttribute('aOffset', new THREE.InstancedBufferAttribute(off, 4));
  g.setAttribute('aScale', new THREE.InstancedBufferAttribute(sc, 1));
  g.setAttribute('aWrap', new THREE.InstancedBufferAttribute(wrap, 2));
  g.instanceCount = COUNT;
  const uTime = { value: 0 };
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: { uTime, uSun: { value: SUN }, uLevel: { value: 1 } },   // uLevel: daylight (setLevel below)
    vertexShader: /* glsl */ `
      attribute vec4 aOffset; attribute float aScale; attribute vec2 aWrap;
      uniform float uTime;
      varying vec3 vN; varying vec3 vW; varying float vFade; varying float vPh;
      void main() {
        vec3 o = aOffset.xyz;
        float ph = aOffset.w, H = aWrap.x;
        float t = mod(o.y + uTime * (0.18 + 0.22 * fract(ph * 7.3)) * (H < 5.0 ? 0.35 : 1.0), H);
        o.y = t + aWrap.y;
        float amp = min(0.5, H * 0.04);
        o.x += sin(uTime * 0.4 + ph * 6.283) * amp;
        o.z += cos(uTime * 0.33 + ph * 4.1) * amp * 0.6;
        vFade = smoothstep(0.0, H * 0.1, t) * (1.0 - smoothstep(H * 0.82, H, t));
        // A slight wobble, as a soap film does.
        vec3 p = position * (1.0 + 0.03 * sin(uTime * 2.0 + ph * 20.0 + position.y * 3.0));
        vec3 w = o + p * aScale;
        vW = w; vN = normalize(position); vPh = ph;
        gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uSun; uniform float uLevel; uniform float uTime;
      varying vec3 vN; varying vec3 vW; varying float vFade; varying float vPh;
      void main() {
        vec3 n = normalize(vN), v = normalize(cameraPosition - vW);
        float f = 1.0 - max(dot(n, v), 0.0);
        float rim = pow(f, 2.0);
        // Thin-film colours: they swirl slowly over the film.
        float film = f * 1.8 + 0.25 * sin(n.y * 5.0 + uTime * 0.6 + vPh * 30.0) + 0.15 * n.x;
        vec3 irid = 0.5 + 0.5 * cos(6.283 * (film + vec3(0.0, 0.33, 0.67)));
        vec3 h = normalize(uSun + v);
        float spec = pow(max(dot(n, h), 0.0), 220.0) * 3.0 + pow(max(dot(n, h), 0.0), 30.0) * 0.25;
        // The window behind the viewer, mirrored as a soft second highlight.
        spec += pow(max(dot(n, normalize(v + vec3(0.0, 0.6, 0.0))), 0.0), 60.0) * 0.35;
        vec3 c = mix(vec3(0.9, 0.97, 1.0), irid, 0.7) * rim * 1.15 + spec;
        float a = clamp(rim * 0.8 + spec, 0.0, 1.0) * 0.9 + 0.02;
        gl_FragColor = vec4(c * uLevel, a * vFade);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  const mesh = new THREE.Mesh(g, mat);
  mesh.name = 'Bubbles'; mesh.frustumCulled = false; mesh.renderOrder = 2;
  mesh.raycast = () => { /* not solid: the shader moves them, the geometry is one sphere at the origin */ };
  mesh.onBeforeRender = () => { uTime.value = performance.now() / 1000; };
  sphere.dispose();   // (its attributes live on in g)
  return mesh;
}

/**
 * The outside's colour grade, shared by the panorama and the near zone (so their seam stays hidden): brighter,
 * more saturated, sky pushed to cobalt and grass to lime, then tinted by the time of day (uTint).
 */
const GRADE = /* glsl */ `
  uniform vec3 uTint;
  vec3 aeroGrade(vec3 c) {
    c *= 1.18;
    float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float sat = max(max(c.r, c.g), c.b) - min(min(c.r, c.g), c.b);
    c = mix(vec3(l), c, 1.35 + 0.5 * (1.0 - clamp(sat * 2.0, 0.0, 1.0)));   // saturation plus vibrance
    float green = clamp((c.g - max(c.r, c.b)) * 6.0, 0.0, 1.0);
    c.r += green * c.g * 0.12; c.b -= green * c.b * 0.35;                   // grass: lime
    float blue = clamp((c.b - max(c.r, c.g)) * 4.0, 0.0, 1.0);
    c.r *= 1.0 - blue * 0.3; c.g *= 1.0 - blue * 0.06; c.b *= 1.0 + blue * 0.08;   // sky: cobalt
    return max(c, 0.0) * uTint;
  }
`;

function gradeMaterial(mat: THREE.Material, uTint: { value: THREE.Color }) {
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uTint = uTint;
    sh.fragmentShader = sh.fragmentShader
      .replace('void main() {', GRADE + 'void main() {')
      .replace('#include <tonemapping_fragment>', 'gl_FragColor.rgb = aeroGrade(gl_FragColor.rgb);\n#include <tonemapping_fragment>');
  };
  mat.customProgramCacheKey = () => 'aero-grade';
  mat.needsUpdate = true;
}

/** The outside's tint and the room's light at each Room lights notch (Lights off, Night, dusk between, Dimmed, Normal). */
const TIME_KEYS: { at: number; tint: number[]; room: number }[] = [
  { at: 0, tint: [0.05, 0.07, 0.16], room: 0.12 },
  { at: 1, tint: [0.09, 0.12, 0.26], room: 0.22 },
  { at: 1.5, tint: [0.85, 0.5, 0.38], room: 0.55 },
  { at: 2, tint: [1.0, 0.95, 0.88], room: 0.92 },
  { at: 3, tint: [1, 1, 1], room: 1 },
];

/**
 * Fit the loaded model for the scene and start what moves (the fish swim from the bubbles' per-frame hook).
 * Returns the bubbles' group, added to the model (they are not solid to free look).
 */
export function dressAeroModel(root: THREE.Object3D): { extras: THREE.Group; setLevel(level: number, max: number): void } {
  const uTint = { value: new THREE.Color(1, 1, 1) };
  const outside = /^(SkyDome|Near|Terrain|Water_Lake)/;
  const room: { mat: THREE.MeshStandardMaterial; base: number }[] = [];
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    m.castShadow = false;
    const mats = ([] as THREE.Material[]).concat(m.material);
    // (A name test on the mesh and its parents: glTF puts multi-material meshes under a group of the node's name.)
    let named: THREE.Object3D | null = o, isOut = false;
    while (named && named !== root) { if (outside.test(named.name)) { isOut = true; break; } named = named.parent; }
    for (const mat of mats) {
      if (isOut) gradeMaterial(mat, uTint);
      else if (mat instanceof THREE.MeshStandardMaterial && !room.some((x) => x.mat === mat)) room.push({ mat, base: mat.emissiveIntensity });
    }
    if (o.name.startsWith('SkyDome')) {
      // The panorama is final colour: no tone mapping, no shadows, drawn behind everything.
      for (const mat of mats) { mat.toneMapped = false; mat.depthWrite = false; }
      m.receiveShadow = false; m.renderOrder = -10; m.frustumCulled = false;
    } else {
      m.receiveShadow = !mats.some((mat) => mat.transparent);
    }
  });
  // The fish: each swims round the bowl's axis at its own radius, height bobbing a little.
  const fish = ['Fish_1', 'Fish_2', 'Fish_3'].map((n) => root.getObjectByName(n)).filter((f): f is THREE.Object3D => !!f);
  const swim = fish.map((f, i) => {
    const dx = f.position.x - BOWL.x, dz = f.position.z - BOWL.z;
    return { f, r: Math.hypot(dx, dz) || 0.08 + i * 0.045, a0: Math.atan2(-dz, dx), y: f.position.y, speed: 0.55 - i * 0.1, dir: i % 2 ? -1 : 1 };
  });
  // (The fish's parents are the model root, which sits at the origin, so these are world coordinates.)
  const extras = new THREE.Group(); extras.name = 'AeroExtras';
  const b = bubbles();
  extras.add(b);
  root.add(extras);
  const before = b.onBeforeRender;
  b.onBeforeRender = (...args) => {
    before.apply(b, args);
    const t = performance.now() / 1000;
    for (const s of swim) {
      const a = s.a0 + t * s.speed * s.dir;
      s.f.position.set(BOWL.x + Math.cos(a) * s.r, s.y + Math.sin(t * 0.8 + s.a0) * 0.012, BOWL.z - Math.sin(a) * s.r);
      s.f.rotation.set(0, a + (s.dir > 0 ? Math.PI / 2 : -Math.PI / 2), 0);   // local +x along the way it swims
      s.f.updateMatrixWorld();
    }
  };
  const setLevel = (level: number, max: number) => {
    const x = level / max * 3;
    let k = 0;
    while (k < TIME_KEYS.length - 2 && x > TIME_KEYS[k + 1].at) k++;
    const a = TIME_KEYS[k], c = TIME_KEYS[k + 1];
    const t = Math.min(1, Math.max(0, (x - a.at) / (c.at - a.at)));
    uTint.value.setRGB(...(a.tint.map((v, j) => v + (c.tint[j] - v) * t) as [number, number, number]));
    const lit = a.room + (c.room - a.room) * t;
    for (const { mat, base } of room) mat.emissiveIntensity = base * lit;
    (b.material as THREE.ShaderMaterial).uniforms.uLevel.value = Math.max(0.3, lit);
  };
  return { extras, setLevel };
}
