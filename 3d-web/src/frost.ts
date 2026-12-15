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
 * Clear, thin, polished plastic drawn straight over what is already on screen behind it, instead of through
 * three.js's transmission pass (which redraws the scene into a buffer every frame: ~2 ms per frame on the
 * G4 at 3024x1800 while any such part is in view). For parts with no thickness or roughness the result is
 * nearly the same: what is behind, dimmed by the Fresnel reflectance, plus the reflections.
 *
 * Fitted against the transmission look (G4 mouse and speaker shells): the reflections are added in display
 * space through a soft curve (`reflect`), standing in for the tone mapping they would share with the scene
 * behind, and what is behind is dimmed by `darken` x the Fresnel reflectance. three.js tone-maps the backdrop
 * a second time when seen through transmission, so a clear edge in front of it showed as a darker band; a
 * larger `darken` keeps that look (the G4 display's acrylic rim).
 */
/**
 * How much the renderer's exposure is scaled for the chosen tone mapping (Graphics > Tone mapping, main.ts), so
 * the screen glass's reflections stay as tuned. Read when the shaders compile; a tone mapping change recompiles them.
 */
let toneExposureScale = 1;
export function setToneExposureScale(s: number) { toneExposureScale = s; }

/** `milk`: share of white the plastic lays over what is behind (a frosted, milky skin); `soft`: blur its reflections. */
export function screenGlassParts(roots: THREE.Object3D[],
  parts: { material: string; darken?: number; reflect?: number; milk?: number; soft?: { blur: number; tapRoughness: number; edge: number } }[]) {
  for (const root of roots) root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const convert = (old: THREE.Material) => {
      const spec = parts.find((p) => p.material === old.name);
      if (!spec || !(old as THREE.MeshPhysicalMaterial).isMeshPhysicalMaterial) return old;
      return overlayGlass(old as THREE.MeshPhysicalMaterial, spec.darken ?? 0.45, spec.reflect ?? 1.5, spec.soft, spec.milk ?? 0);
    };
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(convert) : convert(mesh.material);
  });
}

/**
 * The glass in front of a CRT, drawn as an overlay (as screenGlassParts) instead of through transmission.
 * Transmission samples the picture from a mip-mapped copy of the scene, blurred by the glass's roughness by
 * a whole mip level or so: on a 1x display that smears text on the tube past reading (2x hides most of it).
 * Clear tube glass barely refracts, so the overlay looks the same with the picture sharp. Matched by mesh
 * name (`names`, or any name containing "glass"); only see-through physical materials are converted.
 */
/**
 * CRT tube glass reflections: soft and diffuse (curve, dust, anti-glare etch). Rough PMREM reads tiny, blocky
 * mip levels of the room, so the blur is done by many taps from a smoother level instead (see GLASS_BLUR_GLSL).
 * `blur`: cone half-width (radians-ish); `tapRoughness`: pre-blur of each tap; `edge`: reflection left at grazing edges.
 */
const CRT_GLASS = { roughness: 0.3, blur: 0.55, tapRoughness: 0.3, edge: 0.3 };

export function crtGlassOverlay(root: THREE.Object3D, names: string[] = []) {
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    const name = (o.userData?.name as string | undefined) ?? o.name;
    if (!mesh.isMesh || !(names.includes(name) || /glass/i.test(name))) return;
    const convert = (old: THREE.Material) => {
      const p = old as THREE.MeshPhysicalMaterial;
      if (!(p as THREE.MeshStandardMaterial).isMeshStandardMaterial) return old;
      if (p.isMeshPhysicalMaterial && p.transmission > 0) {
        const m = overlayGlass(p, 1, 1, CRT_GLASS);
        m.roughness = Math.max(m.roughness, CRT_GLASS.roughness);   // the lamp's glint, soft too
        return m;
      }
      // Plain glass (e.g. the PVM 1341's alpha-blended 'CRT Glass'): keep the material, soften what it reflects.
      const m = old.clone() as THREE.MeshStandardMaterial;
      m.onBeforeCompile = (shader) => softReflections(shader, CRT_GLASS);
      m.customProgramCacheKey = () => `softGlass${JSON.stringify(CRT_GLASS)}`;
      old.dispose();
      return m;
    };
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(convert) : convert(mesh.material);
  });
}

function overlayGlass(old: THREE.MeshPhysicalMaterial, darken: number, reflect: number,
  soft?: { blur: number; tapRoughness: number; edge: number }, milk = 0): THREE.MeshPhysicalMaterial {
  const m = old.clone();
  m.transmission = 0;
  m.color.set(0x000000);            // no diffuse: only the reflections are drawn
  m.side = THREE.FrontSide;         // the transmission look showed only the front faces too
  m.transparent = true;
  m.depthWrite = true;
  // colour: reflections + behind x (1 - alpha); alpha: the canvas keeps its own.
  m.blending = THREE.CustomBlending;
  m.blendSrc = THREE.OneFactor;
  m.blendDst = THREE.OneMinusSrcAlphaFactor;
  m.blendSrcAlpha = THREE.ZeroFactor;
  m.blendDstAlpha = THREE.OneFactor;
  m.onBeforeCompile = (shader) => {
    if (soft) softReflections(shader, soft);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <opaque_fragment>', `#include <opaque_fragment>
      vec3 glassFv = EnvironmentBRDF( normal, geometryViewDir, material.specularColor, material.specularF90, material.roughness );
      float glassF = clamp( ( glassFv.r + glassFv.g + glassFv.b ) / 3.0, 0.0, 1.0 );
      vec3 glassReflections = outgoingLight;`)
      .replace('#include <colorspace_fragment>', `#include <colorspace_fragment>
      #ifdef TONE_MAPPING
        float glassExposure = toneMappingExposure * ${(1 / toneExposureScale).toFixed(4)};
      #else
        float glassExposure = 1.0;
      #endif
      gl_FragColor = vec4( 1.0 - exp( - ${reflect.toFixed(3)} * glassExposure * glassReflections ) + ${milk.toFixed(3)} * vec3( 0.93 ),
        clamp( ${darken.toFixed(3)} * glassF + ${milk.toFixed(3)}, 0.0, 1.0 ) );`);
  };
  m.customProgramCacheKey = () => `screenGlass${darken}_${reflect}_${milk}_${toneExposureScale}_${soft ? JSON.stringify(soft) : ''}`;
  old.dispose();
  return m;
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

/** Swap the room reflection for the blurred one (GLASS_BLUR_GLSL), faded at grazing edges. */
function softReflections(shader: Parameters<THREE.Material["onBeforeCompile"]>[0], soft: { blur: number; tapRoughness: number; edge: number }) {
  shader.defines = { ...shader.defines, GLASS_BLUR: soft.blur.toFixed(4), GLASS_TAP_ROUGHNESS: soft.tapRoughness.toFixed(4),
    GLASS_EDGE: soft.edge.toFixed(4) };
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <lights_fragment_maps>', THREE.ShaderChunk.lights_fragment_maps.replace(
      'radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );',
      'radiance += glassBlurRadiance( geometryViewDir, geometryNormal );'))
    .replace('void main() {', GLASS_BLUR_GLSL + '\nvoid main() {');
}

// Blurred room reflection: 48 taps over a Gaussian disc around the mirror direction, each read at a smooth
// (not blocky) roughness level of the PMREM.
const GLASS_BLUR_GLSL = `
vec3 glassBlurRadiance( const in vec3 viewDir, const in vec3 n ) {
  #ifdef ENVMAP_TYPE_CUBE_UV
    vec3 r = normalize( inverseTransformDirection( reflect( - viewDir, n ), viewMatrix ) );
    vec3 t = normalize( cross( abs( r.y ) < 0.99 ? vec3( 0.0, 1.0, 0.0 ) : vec3( 1.0, 0.0, 0.0 ), r ) );
    vec3 b = cross( r, t );
    vec3 sum = vec3( 0.0 );
    float wsum = 0.0;
    for ( int i = 0; i < 48; i ++ ) {
      float fi = float( i ) + 0.5;
      float rr = sqrt( fi / 48.0 );                     // even coverage of the disc
      float a = fi * 2.39996323;                        // golden angle
      float w = exp( -2.0 * rr * rr );                  // Gaussian falloff
      vec3 d = normalize( r + float( GLASS_BLUR ) * rr * ( cos( a ) * t + sin( a ) * b ) );
      sum += w * textureCubeUV( envMap, envMapRotation * d, float( GLASS_TAP_ROUGHNESS ) ).rgb;
      wsum += w;
    }
    float edge = mix( float( GLASS_EDGE ), 1.0, smoothstep( 0.15, 0.7, saturate( dot( n, viewDir ) ) ) );
    return sum / wsum * envMapIntensity * edge;
  #else
    return vec3( 0.0 );
  #endif
}`;
