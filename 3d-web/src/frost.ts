// Frosted translucent plastic, as on the Bondi Blue iMac: the inside shows through, blurred.
// Blender's glass/translucent shader does not survive glTF export (it arrives as plain 60% opacity,
// so the inside is sharp); three.js blurs what is behind a surface by its roughness when it is
// transmissive, so the exported material is swapped for a physical one.
import * as THREE from 'three';

export type Frost = {
  /** Fraction of light passing through (0..1). */
  transmission: number;
  /** Blur of what is seen through it (0 = clear, ~0.5 = very frosted). */
  frost: number;
  /** Moulded grain: tiles of the stipple texture per texture-coordinate unit (0 = smooth). */
  grainRepeat?: number;
  /** Depth of the grain on the plastic (normal map strength). */
  grain?: number;
  /** Roughness of the surface itself: blur of its reflections (0 = mirror-like gloss). */
  roughness: number;
};

export function frostParts(root: THREE.Object3D, names: string[], f: Frost) {
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh || !names.includes((o.userData?.name as string | undefined) ?? o.name)) return;
    const old = mesh.material as THREE.MeshStandardMaterial;
    const tint = new THREE.Color(0x0b5f70);   // Bondi blue: deep blue-teal
    const m = new THREE.MeshPhysicalMaterial({
      name: old.name,
      // The exported colour map is one flat green-grey teal: use a solid, bluer colour instead.
      color: 0x2a8a9c,
      metalness: 0,
      roughness: f.roughness,
      transmission: f.transmission,
      thickness: 0.004,                // thin: little refraction offset, so fine detail inside does not swim
      ior: 1.5,                       // three.js scales the blur by this: ~1.0 would remove the frost
      attenuationColor: tint,
      attenuationDistance: 0.06,
      envMapIntensity: 1.2,
      clearcoat: 1,                    // glossy outer layer: sharp reflections over the frosted body
      clearcoatRoughness: 0.14,
      side: THREE.FrontSide,
    });
    // three.js frosts by reading a coarse mip level of the scene behind (blocky at this much blur).
    // Instead: a 24-tap Gaussian disc read from a level two steps sharper, same blur radius.
    m.onBeforeCompile = (shader) => {
      shader.defines = { ...shader.defines, FROST_AMOUNT: f.frost.toFixed(4) };
      shader.fragmentShader = shader.fragmentShader.replace('#include <transmission_pars_fragment>',
        THREE.ShaderChunk.transmission_pars_fragment.replace(
          'return textureBicubic( transmissionSamplerMap, fragCoord.xy, lod );', FROST_SAMPLE))
        // Fade the grain out once a screen pixel covers more than a few grain texels (bumps are ~4-8 texels wide): smaller than that
        // it only makes highlights sparkle and twinkle in motion (reads as satin from afar instead).
        .replace('#include <normal_fragment_maps>', THREE.ShaderChunk.normal_fragment_maps.replace(
          'mapN.xy *= normalScale;', 'mapN.xy *= normalScale * grainFade( vNormalMapUv );'))
        .replace('#include <clearcoat_normal_fragment_maps>', THREE.ShaderChunk.clearcoat_normal_fragment_maps.replace(
          'clearcoatMapN.xy *= clearcoatNormalScale;', 'clearcoatMapN.xy *= clearcoatNormalScale * grainFade( vClearcoatNormalMapUv );'))
        .replace('void main() {', `float grainFade( vec2 uv ) {
          vec2 d = fwidth( uv ) * 256.0;                 // grain texels per screen pixel
          return 1.0 - smoothstep( 2.0, 6.0, max( d.x, d.y ) );
        }
        void main() {`);
    };
    m.customProgramCacheKey = () => `frost${f.frost}`;
    if (f.grainRepeat && f.grain) {
      const tex = grainTexture();
      tex.repeat.set(f.grainRepeat, f.grainRepeat);
      m.normalMap = tex;
      m.normalScale.set(f.grain, f.grain);
      // The gloss layer follows the grain less, so reflections are broken up but still bright.
      m.clearcoatNormalMap = tex;
      m.clearcoatNormalScale.set(f.grain * 0.15, f.grain * 0.15);
    }
    mesh.material = m;
    mesh.castShadow = false;
    old.dispose();
  });
}

const FROST_SAMPLE = `
    lod = log2( transmissionSamplerSize.x ) * FROST_AMOUNT;   // frost set apart from surface roughness
    float base = max( lod - 2.0, 0.0 );
    // A mip level at \`lod\` averages ~2^lod pixels; spread the taps over that radius.
    vec2 radius = 1.3 * exp2( lod ) / transmissionSamplerSize;
    vec4 sum = textureLod( transmissionSamplerMap, fragCoord.xy, base );
    float wsum = 1.0;
    for ( int i = 1; i <= 24; i ++ ) {
      float r = sqrt( float( i ) / 24.0 );            // even coverage of the disc
      float a = float( i ) * 2.39996323;               // golden angle
      float w = exp( -2.0 * r * r );                   // Gaussian falloff
      sum += w * textureLod( transmissionSamplerMap, fragCoord.xy + radius * r * vec2( cos( a ), sin( a ) ), base );
      wsum += w;
    }
    return sum / wsum;
`;

/** Tileable fine stipple, as a normal map: blurred random height, two scales, Sobel normals. */
function grainTexture(): THREE.CanvasTexture {
  const N = 256;
  const blur = (src: Float32Array<ArrayBuffer>, r: number) => {
    // Box blur twice in each direction, wrapping at the edges (keeps the tile seamless).
    let a = src, b: Float32Array<ArrayBuffer> = new Float32Array(N * N);
    for (let pass = 0; pass < 2; pass++) for (const [dx, dy] of [[1, 0], [0, 1]]) {
      for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
        let sum = 0;
        for (let k = -r; k <= r; k++) sum += a[((y + k * dy + N) % N) * N + ((x + k * dx + N) % N)];
        b[y * N + x] = sum / (2 * r + 1);
      }
      [a, b] = [b, a];
    }
    return a;
  };
  const noise = () => { const n = new Float32Array(N * N); for (let i = 0; i < n.length; i++) n[i] = Math.random(); return n; };
  const fine = blur(noise(), 1), coarse = blur(noise(), 4);
  const h = new Float32Array(N * N);
  let lo = Infinity, hi = -Infinity;
  // Little fine noise: it glitters in highlights.
  for (let i = 0; i < h.length; i++) { h[i] = 0.3 * fine[i] + 2.5 * coarse[i]; lo = Math.min(lo, h[i]); hi = Math.max(hi, h[i]); }
  for (let i = 0; i < h.length; i++) h[i] = (h[i] - lo) / (hi - lo);
  const c = document.createElement('canvas'); c.width = c.height = N;
  const g = c.getContext('2d')!; const img = g.createImageData(N, N);
  const H = (x: number, y: number) => h[((y + N) % N) * N + ((x + N) % N)];
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const dx = (H(x + 1, y - 1) + 2 * H(x + 1, y) + H(x + 1, y + 1)) - (H(x - 1, y - 1) + 2 * H(x - 1, y) + H(x - 1, y + 1));
    const dy = (H(x - 1, y + 1) + 2 * H(x, y + 1) + H(x + 1, y + 1)) - (H(x - 1, y - 1) + 2 * H(x, y - 1) + H(x + 1, y - 1));
    const v = new THREE.Vector3(-dx * 4, -dy * 4, 1).normalize();
    const o = (y * N + x) * 4;
    img.data[o] = (v.x * 0.5 + 0.5) * 255; img.data[o + 1] = (v.y * 0.5 + 0.5) * 255; img.data[o + 2] = (v.z * 0.5 + 0.5) * 255; img.data[o + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.NoColorSpace;   // normals, not colours
  tex.anisotropy = 8;
  return tex;
}

/**
 * Reflections for clear plastic: mostly dark, with a few bright softboxes. A bright, even room
 * washes a clear surface out to white (it reads as frosted); against a dark one only the crisp
 * highlights show and the plastic stays see-through.
 */
export function glossEnvironment(pmrem: THREE.PMREMGenerator): THREE.Texture {
  const scene = new THREE.Scene();
  const room = new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16),
    new THREE.MeshBasicMaterial({ color: new THREE.Color(0.015, 0.015, 0.018), side: THREE.BackSide }));
  scene.add(room);
  const box = (w: number, h: number, at: [number, number, number], bright: number) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(1, 1, 1).multiplyScalar(bright), side: THREE.DoubleSide }));
    m.position.set(...at);
    m.lookAt(0, 0, 0);
    scene.add(m);
  };
  box(6, 3, [-4, 7, 3], 14);      // overhead, left of the viewer
  box(2.5, 5, [8, 3, 2], 10);     // tall strip on the right
  box(2.5, 4, [-8, 2, -2], 6);    // strip on the left
  box(5, 1.5, [0, 3, 8], 5);      // low front fill
  const env = pmrem.fromScene(scene, 0).texture;
  scene.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.geometry.dispose(); (m.material as THREE.Material).dispose(); } });
  return env;
}

/**
 * Clear, glossy plastic (the Apple Pro Mouse shell): fully see-through and sharp. three.js blurs
 * transmission by roughness, so it is zeroed; reflections come from a dark environment (glossEnvironment).
 */
export function clearGlossParts(root: THREE.Object3D, materialNames: string[], env: THREE.Texture) {
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    for (const m of [mesh.material].flat() as THREE.MeshPhysicalMaterial[]) {
      if (!m || !materialNames.includes(m.name)) continue;
      m.color.set(0xffffff);
      m.roughness = 0;
      m.transmission = 1;
      m.thickness = 0.002;
      m.ior = 1.5;
      m.specularIntensity = 1;
      m.clearcoat = 0;
      m.envMap = env;
      m.envMapIntensity = 1;
      m.needsUpdate = true;
    }
  });
}

/**
 * Clear, reflective tube glass in front of a CRT: sharp mirror-like reflections of a dark studio with a
 * few softboxes (glossEnvironment), and the picture seen straight through. Matched by mesh name.
 * `reflectivity` scales the reflections (1 = as the softboxes are); `tint` is a faint body colour.
 */
export function glassParts(root: THREE.Object3D, names: string[], env: THREE.Texture,
  o: { reflectivity?: number; tint?: number } = {}) {
  root.traverse((n) => {
    const mesh = n as THREE.Mesh;
    if (!mesh.isMesh || !names.includes((n.userData?.name as string | undefined) ?? n.name)) return;
    const old = mesh.material as THREE.Material;
    const m = new THREE.MeshPhysicalMaterial({
      name: old.name, color: o.tint ?? 0xf4f8f6, metalness: 0, roughness: 0.02,
      transmission: 1, thickness: 0.002, ior: 1.52, specularIntensity: 1,
      envMap: env, envMapIntensity: o.reflectivity ?? 1, side: THREE.DoubleSide,
    });
    mesh.material = m;
    mesh.renderOrder = 1;
    old.dispose();
  });
}
