import * as THREE from 'three';
import { crtMapFragmentGlsl, crtUniforms, crtUniformsGlsl, setCrtUniforms, type CrtOptions, type CrtUniforms } from './crt';

// data must be backed by a regular ArrayBuffer (copy out of a SharedArrayBuffer heap first).
export type RawFrame = { data: Uint8Array<ArrayBuffer>; width: number; height: number };
export type ScreenSource = HTMLCanvasElement | RawFrame;

let screenMesh: THREE.Mesh | null = null;
let material: THREE.MeshBasicMaterial | null = null;
let current: ScreenSource | null = null;
let maxAniso = 1;
let gl: THREE.WebGLRenderer | null = null;
let uploadedVersion = -1; // texture version last sent to the GPU in full
let crt: CrtUniforms | null = null;
let crtOpts: CrtOptions | undefined;
let warmStart = -1;   // performance.now() when the picture came on, for the CRT warm-up
let nearest = false;   // magnify with NearestFilter: crisp 1-bit pixels

/** Per-machine screen options. */
export type ScreenOptions = {
  /** Crisp, unsmoothed pixels when magnified (a 512 x 342 1-bit picture). */
  nearest?: boolean;
  /**
   * Width / height of the picture. It is fitted inside the mesh (after `inset`) with black bars on the
   * sides that are too long, so the pixels stay square. Default: stretch to the mesh.
   */
  aspect?: number;
  /**
   * Generate texture coordinates by projecting the mesh's vertices on to a plane instead of using its own:
   * `right` and `down` are the directions of the picture's columns and rows, in the mesh's own coordinates.
   * For a mesh whose UVs are rotated, flipped or not laid out as one rectangle.
   */
  project?: { right: [number, number, number]; down: [number, number, number] };
  /**
   * An LCD with an LED backlight: black is never quite black. `lift` is how much of the backlight shows through
   * the darkest pixels (0..1) and `tint` its colour (linear). The backlight is switched with setScreenBacklight().
   */
  backlight?: { lift: number; tint: [number, number, number]; /** Soft bleed of bright areas into the dark around them (0..1). */ halo?: number; /** The picture's size in pixels, for the bleed's reach. */ size?: [number, number] };
  /**
   * The screen is not a mesh of its own but the part of the screen mesh that has this material: GLTFLoader loads a
   * mesh with several materials as a group with one child mesh per material, and the picture goes on that child.
   */
  material?: string;
};

const backlightLevel = { value: 0 };   // 0: backlight off (pure black glass), 1: on
/** Switch the LCD's LED backlight (see ScreenOptions.backlight) on or off, 0..1. */
export function setScreenBacklight(level: number) { backlightLevel.value = level; }

/**
 * Locate the screen mesh by name and swap its material for an unlit, un-tonemapped one.
 * With `crtOptions` the picture is drawn as on a CRT (see crt.ts).
 */
export function initScreen(root: THREE.Object3D, renderer: THREE.WebGLRenderer, meshName: string, inset = 0,
  crtOptions?: CrtOptions, options: ScreenOptions = {}): THREE.Mesh {
  nearest = !!options.nearest;
  maxAniso = renderer.capabilities.getMaxAnisotropy();
  const matches: THREE.Mesh[] = [];
  root.traverse((o) => {
    // GLTFLoader sanitises names (spaces -> underscores); the original is kept in userData.name.
    const name = (o.userData?.name as string | undefined) ?? o.name;
    if (name !== meshName) return;
    if (options.material) {
      o.traverse((m) => {
        const mat = (m as THREE.Mesh).material as THREE.Material | undefined;
        if ((m as THREE.Mesh).isMesh && !Array.isArray(mat) && mat?.name === options.material) matches.push(m as THREE.Mesh);
      });
    } else if ((o as THREE.Mesh).isMesh) matches.push(o as THREE.Mesh);
  });
  if (!matches.length) throw new Error(`Mesh "${meshName}"${options.material ? ` (material "${options.material}")` : ''} not found in model`);
  screenMesh = matches[0];

  // The picture fills the mesh: stretch its texture coordinates to the full 0..1 range (a model may
  // keep the screen in a corner of a shared texture layout).
  let uv = screenMesh.geometry.getAttribute('uv') as THREE.BufferAttribute | undefined;
  if (options.project) {
    const pos = screenMesh.geometry.getAttribute('position') as THREE.BufferAttribute;
    const r = new THREE.Vector3(...options.project.right).normalize(), d = new THREE.Vector3(...options.project.down).normalize();
    const p = new THREE.Vector3(), a = new Float32Array(pos.count * 2);
    for (let i = 0; i < pos.count; i++) { p.fromBufferAttribute(pos, i); a[2 * i] = p.dot(r); a[2 * i + 1] = p.dot(d); }
    uv = new THREE.BufferAttribute(a, 2);
    screenMesh.geometry.setAttribute('uv', uv);   // stretched to 0..1 just below
  } else if (!uv) {
    // No texture coordinates (elonex-monitor.glb): project the surface, which faces +z, onto its x/y plane,
    // in the orientation the other screens' coordinates have (see the screen texture below).
    const pos = screenMesh.geometry.getAttribute('position') as THREE.BufferAttribute;
    screenMesh.geometry.computeBoundingBox();
    const { min, max } = screenMesh.geometry.boundingBox!;
    const a = new Float32Array(pos.count * 2);
    for (let i = 0; i < pos.count; i++) {
      a[2 * i] = (pos.getX(i) - min.x) / (max.x - min.x);
      a[2 * i + 1] = (max.y - pos.getY(i)) / (max.y - min.y);   // v = 0 at the top: the picture's first row
    }
    uv = new THREE.BufferAttribute(a, 2);
    screenMesh.geometry.setAttribute('uv', uv);
  }
  if (uv) {
    let u0 = Infinity, u1 = -Infinity, v0 = Infinity, v1 = -Infinity;
    for (let i = 0; i < uv.count; i++) {
      u0 = Math.min(u0, uv.getX(i)); u1 = Math.max(u1, uv.getX(i));
      v0 = Math.min(v0, uv.getY(i)); v1 = Math.max(v1, uv.getY(i));
    }
    if (u1 > u0 && v1 > v0 && (u0 > 1e-4 || v0 > 1e-4 || u1 < 1 - 1e-4 || v1 < 1 - 1e-4)) {
      for (let i = 0; i < uv.count; i++) uv.setXY(i, (uv.getX(i) - u0) / (u1 - u0), (uv.getY(i) - v0) / (v1 - v0));
      uv.needsUpdate = true;
    }
    // Leave a black border of equal physical width on all four sides: `inset` is its width as a
    // fraction of the picture's width; the vertical fraction is scaled by the surface aspect.
    // The surface size per texture unit comes from regressing position on u and on v.
    if (inset > 0 || options.aspect) {
      const pos = screenMesh.geometry.getAttribute('position') as THREE.BufferAttribute;
      const n = uv.count;
      let mu = 0, mv = 0; const mp = new THREE.Vector3();
      for (let i = 0; i < n; i++) { mu += uv.getX(i); mv += uv.getY(i); mp.add(new THREE.Vector3().fromBufferAttribute(pos, i)); }
      mu /= n; mv /= n; mp.divideScalar(n);
      let vu = 0, vv = 0; const cu = new THREE.Vector3(), cv = new THREE.Vector3(), d = new THREE.Vector3();
      for (let i = 0; i < n; i++) {
        const du = uv.getX(i) - mu, dv = uv.getY(i) - mv;
        d.fromBufferAttribute(pos, i).sub(mp);
        cu.addScaledVector(d, du); cv.addScaledVector(d, dv); vu += du * du; vv += dv * dv;
      }
      const w = cu.length() / vu, h = cv.length() / vv;   // surface size of the whole picture
      let kx = 1 / (1 - 2 * inset), ky = 1 / (1 - 2 * inset * w / h);
      if (options.aspect) {
        // Picture size on the surface now is (w / kx) x (h / ky): shrink the side that is too long.
        const shape = (w / kx) / (h / ky);
        if (shape > options.aspect) kx *= shape / options.aspect; else ky *= options.aspect / shape;
      }
      for (let i = 0; i < n; i++) uv.setXY(i, (uv.getX(i) - 0.5) * kx + 0.5, (uv.getY(i) - 0.5) * ky + 0.5);
      uv.needsUpdate = true;
    }
  }

  // The screen is black (off) until a source is set.
  const old = screenMesh.material as THREE.MeshStandardMaterial;
  old.emissiveMap?.dispose();
  material = new THREE.MeshBasicMaterial({ color: 0x000000, toneMapped: false, side: THREE.DoubleSide });
  // Black outside the picture (texture coordinates beyond 0..1), with a smoothed edge.
  crt = crtOptions ? crtUniforms(crtOptions) : null;
  crtOpts = crtOptions;
  disposeTrail();
  warmStart = -1;
  // The shader differs by tube (three caches programs by this key, not by the code onBeforeCompile writes).
  material.customProgramCacheKey = () => crtOptions ? `crt-${crtOptions.mask}-${!!crtOptions.persistence}-${!!crtOptions.composite}` : `lcd-${JSON.stringify(options.backlight ?? null)}`;
  material.onBeforeCompile = (shader) => {
    if (crt && crtOptions) {
      Object.assign(shader.uniforms, crt);
      shader.fragmentShader = crtUniformsGlsl + shader.fragmentShader
        .replace('#include <map_fragment>', crtMapFragmentGlsl(crtOptions.mask, !!crtOptions.persistence, !!crtOptions.composite) + '\n#include <map_fragment_edge>');
    } else {
      // LCD: the backlight shines through the picture, so its blacks are lifted a little and tinted.
      const bl = options.backlight;
      if (bl) {
        shader.uniforms.uBacklight = backlightLevel;
        shader.fragmentShader = 'uniform float uBacklight;\n' + shader.fragmentShader;
      }
      const f = (n: number) => n.toFixed(4);
      const [tw, th] = bl?.size ?? [320, 480];
      const lcd = bl ? `
        #ifdef USE_MAP
          // Light spreading in the diffuser: bright areas bleed a little into the dark around them.
          vec2 hx = vec2(${f(2.2 / tw)}, 0.0), hy = vec2(0.0, ${f(2.2 / th)});
          vec3 halo = (texture2D(map, vMapUv + hx).rgb + texture2D(map, vMapUv - hx).rgb + texture2D(map, vMapUv + hy).rgb
            + texture2D(map, vMapUv - hy).rgb + texture2D(map, vMapUv + hx + hy).rgb + texture2D(map, vMapUv - hx - hy).rgb
            + texture2D(map, vMapUv + hx - hy).rgb + texture2D(map, vMapUv - hx + hy).rgb) * 0.125;
          vec2 bq = vMapUv - 0.5;
          float bleed = 1.0 - 0.45 * dot(bq, bq) * 2.0;   // LED backlight: a little brighter in the middle than at the corners
          float lift = ${f(bl.lift)} * bleed * uBacklight;
          diffuseColor.rgb = diffuseColor.rgb * (1.0 - lift) + vec3(${bl.tint.map(f).join(', ')}) * lift
            + halo * ${f(bl.halo ?? 0)} * uBacklight;
        #endif` : '';
      shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>', '#include <map_fragment>' + lcd + '\n#include <map_fragment_edge>');
    }
    shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment_edge>', `
      #ifdef USE_MAP
        vec2 edge = min(vMapUv, 1.0 - vMapUv) / max(fwidth(vMapUv), vec2(1e-6));
        diffuseColor.rgb *= clamp(min(edge.x, edge.y) + 0.5, 0.0, 1.0);
      #endif`);
  };
  screenMesh.material = material;
  gl = renderer;
  return screenMesh;
}

function configure(tex: THREE.Texture) {
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.flipY = false; // glTF UVs: (0,0) is top-left
  tex.generateMipmaps = false;
  tex.minFilter = THREE.LinearFilter;
  tex.magFilter = nearest ? THREE.NearestFilter : THREE.LinearFilter;
  tex.anisotropy = maxAniso;
}

/** Point the screen at a 2D canvas or a raw RGBA buffer (e.g. a view on the emulator's framebuffer). */
export function setScreenSource(src: ScreenSource) {
  if (!material) throw new Error('initScreen() has not run');
  material.color.set(0xffffff);
  const sameKind = current && ((src instanceof HTMLCanvasElement) === (current instanceof HTMLCanvasElement));
  const sameSize = current && !(src instanceof HTMLCanvasElement) && !(current instanceof HTMLCanvasElement)
    && src.width === current.width && src.height === current.height;

  if (src instanceof HTMLCanvasElement) {
    if (current !== src) {
      material.map?.dispose();
      const tex = new THREE.CanvasTexture(src);
      configure(tex);
      material.map = tex;
      material.needsUpdate = true;
    }
  } else if (!sameKind || !sameSize) {
    material.map?.dispose();
    const tex = new THREE.DataTexture(src.data, src.width, src.height, THREE.RGBAFormat, THREE.UnsignedByteType);
    configure(tex);
    tex.needsUpdate = true;
    material.map = tex;
    material.needsUpdate = true;
  } else if (material.map) {
    (material.map as THREE.DataTexture).image.data = src.data as unknown as Uint8ClampedArray;
    material.map.needsUpdate = true;
  }
  current = src;
}

/**
 * Rows [top, bottom) of a RawFrame changed: upload just those rows.
 * Does a full upload instead while the frame's texture is not on the GPU yet.
 */
export function updateScreenRows(frame: RawFrame, top: number, bottom: number) {
  const tex = material?.map;
  const glTex = tex && gl ? (gl.properties.get(tex) as { __webglTexture?: WebGLTexture }).__webglTexture : undefined;
  if (!gl || !tex || !glTex || current !== frame || tex.version !== uploadedVersion) {
    setScreenSource(frame);
    uploadedVersion = material!.map!.version;
    return;
  }
  const c = gl.getContext();
  gl.state.bindTexture(c.TEXTURE_2D, glTex);
  c.pixelStorei(c.UNPACK_FLIP_Y_WEBGL, false);
  c.pixelStorei(c.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
  c.pixelStorei(c.UNPACK_ALIGNMENT, 4);
  const w = frame.width;
  c.texSubImage2D(c.TEXTURE_2D, 0, 0, top, w, bottom - top, c.RGBA, c.UNSIGNED_BYTE,
    frame.data.subarray(top * w * 4, bottom * w * 4));
}

/** Back to a black screen, as when the Mac is off. */
export function clearScreen() {
  if (!material) return;
  material.map?.dispose();
  material.map = null;
  material.color.set(0x000000);
  material.needsUpdate = true;
  current = null;
  uploadedVersion = -1;
  warmStart = -1;
  disposeTrail();
}

/** Call when the source content changed (e.g. emulator fb_seq advanced). */
export function markScreenDirty() {
  if (material?.map) material.map.needsUpdate = true;
}

export function getScreenMesh() { return screenMesh; }

/** Adjust the CRT look live (e.g. from the console: imac.setCrt({ maskStrength: 0.5 })). */
export function setCrt(o: Partial<CrtOptions>) {
  if (crt) setCrtUniforms(crt, o);
}

// --- CRT: warm-up and phosphor persistence -------------------------------------------------------------
// The trail is a pair of float textures the size of the picture: each frame the new picture is added to
// what is left of the last one, a colour at a time (the red phosphor lingers, blue and green do not).
let trailA: THREE.WebGLRenderTarget | null = null, trailB: THREE.WebGLRenderTarget | null = null;
let trailMat: THREE.ShaderMaterial | null = null;
let trailScene: THREE.Scene | null = null;
const trailCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

function disposeTrail() {
  trailA?.dispose(); trailB?.dispose(); trailMat?.dispose();
  trailA = trailB = null; trailMat = null; trailScene = null;
  if (crt) crt.crtTrail.value = null;
}

function stepTrail(dt: number) {
  const map = material?.map;
  if (!gl || !crt || !crtOpts?.persistence || !map) return;
  const img = map.image as { width: number; height: number };
  if (!trailA || trailA.width !== img.width || trailA.height !== img.height) {
    disposeTrail();
    const make = () => new THREE.WebGLRenderTarget(img.width, img.height, {
      type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: nearest ? THREE.NearestFilter : THREE.LinearFilter,
      depthBuffer: false, generateMipmaps: false });
    trailA = make(); trailB = make();
    trailMat = new THREE.ShaderMaterial({
      uniforms: { src: { value: null }, prev: { value: null }, keep: { value: new THREE.Vector3() } },
      depthTest: false, depthWrite: false,
      vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
      // The trail keeps the source's own layout (flipY is off, row 0 first), so uv maps straight across.
      fragmentShader: 'uniform sampler2D src; uniform sampler2D prev; uniform vec3 keep; varying vec2 vUv; void main() {'
        + ' vec3 now = texture2D(src, vUv).rgb; vec3 old = texture2D(prev, vUv).rgb;'
        + ' gl_FragColor = vec4(max(now, old * keep), 1.0); }',
    });
    trailScene = new THREE.Scene();
    trailScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), trailMat));
  }
  // One frame at 60 Hz leaves `persistence`; other frame times decay by the matching power.
  const k = Math.min(Math.max(dt * 60, 0), 4), p = crtOpts.persistence;
  (trailMat!.uniforms.keep.value as THREE.Vector3).set(Math.pow(p[0], k), Math.pow(p[1], k), Math.pow(p[2], k));
  trailMat!.uniforms.src.value = map;
  trailMat!.uniforms.prev.value = trailB!.texture;
  const prevTarget = gl.getRenderTarget();
  gl.setRenderTarget(trailA);
  gl.render(trailScene!, trailCam);
  gl.setRenderTarget(prevTarget);
  [trailA, trailB] = [trailB!, trailA!];
  crt.crtTrail.value = trailB!.texture;
}

/** Call every frame: runs the CRT's warm-up and afterglow. */
export function stepScreen(dt: number) {
  if (!crt || !crtOpts) return;
  crt.crtTime.value += dt;
  const warm = crtOpts.warmUp ?? 0;
  if (warm > 0 && warmStart === -3) {
    if (pictureLit()) warmStart = performance.now(); else { crt.crtGain.value = 0; crt.crtFocus.value = 0; }
  }
  if (warm > 0 && warmStart >= 0) {
    const t = Math.min((performance.now() - warmStart) / 1000 / warm, 1);
    // The heater takes a moment before anything shows; then brightness climbs, and focus settles last.
    const heat = Math.min(Math.max((t - 0.06) / 0.94, 0), 1);
    crt.crtGain.value = heat * heat * (3 - 2 * heat) * (0.25 + 0.75 * heat);
    crt.crtFocus.value = Math.pow(heat, 1.6);
    if (t >= 1) { crt.crtGain.value = 1; crt.crtFocus.value = 1; warmStart = -2; }
  } else if (warmStart === -1 || warm <= 0) { crt.crtGain.value = 1; crt.crtFocus.value = 1; }
  stepTrail(dt);
}

/** Run the CRT warm-up again from cold (for console tests). */
export function restartWarmUp() { warmStart = performance.now(); }

/** Switch-on: the tube stays dark until the first lit picture arrives, then warms up. */
export function armWarmUp() { warmStart = -3; }

function pictureLit(): boolean {
  if (!current) return false;
  if (current instanceof HTMLCanvasElement) return true;
  const d = current.data;
  for (let i = 0; i < d.length; i += 4 * 211) if (d[i] | d[i + 1] | d[i + 2]) return true;
  return false;
}
