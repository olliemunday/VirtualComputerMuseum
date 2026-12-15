import * as THREE from 'three';
import { drawOsdText } from './osd-font';
import { wake } from './render-wake';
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
let offAt = -1;       // performance.now() when the picture last went off: a tube switched back on soon is still warm
let collapseStart = -1;   // performance.now() when the switch-off collapse began (powerOffScreen), -1 when none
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
   * A flat panel with a fixed grid of pixels (a desktop TFT): its scaler stretches whatever mode arrives to
   * `pixels` (columns, rows), each panel pixel shows one colour, split into R, G, B vertical stripes with a dark
   * matrix between them. `black` is the light a lit panel leaks at black (CCFL backlight, linear; default 0).
   */
  panel?: { pixels: [number, number]; black?: number };
  /**
   * The screen is not a mesh of its own but the part of the screen mesh that has this material: GLTFLoader loads a
   * mesh with several materials as a group with one child mesh per material, and the picture goes on that child.
   */
  material?: string;
};

const backlightLevel = { value: 0 };   // 0: backlight off (pure black glass), 1: on
/** Switch the LCD's LED backlight (see ScreenOptions.backlight) on or off, 0..1. */
export function setScreenBacklight(level: number) { if (level !== backlightLevel.value) wake(SCREEN_WAKE_MS); backlightLevel.value = level; }
/** How long the loop keeps drawing after the picture changes (the phosphor afterglow fades meanwhile). */
const SCREEN_WAKE_MS = 300;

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
    // (A projection always is: in a model with big units, as the TRS-80's, its values lie far outside 0..1.)
    if (u1 > u0 && v1 > v0 && (!!options.project || u0 > 1e-4 || v0 > 1e-4 || u1 < 1 - 1e-4 || v1 < 1 - 1e-4)) {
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
  warmStart = -1; offAt = -1; collapseStart = -1;   // another machine's tube: cold
  tvOn = true; tvManaged = false; osdUntil = 0;
  osdTex?.dispose();
  osdTex = null;
  if (crt) {
    osdTex = new THREE.CanvasTexture(osdCanvas);
    configure(osdTex);
    crt.crtOsd.value = osdTex;
  }
  // The shader differs by tube (three caches programs by this key, not by the code onBeforeCompile writes).
  material.customProgramCacheKey = () => crtOptions ? `crt-${crtOptions.mask}-${!!crtOptions.persistence}-${!!crtOptions.composite}` : `lcd-${JSON.stringify(options.backlight ?? null)}-${JSON.stringify(options.panel ?? null)}`;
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
      const pn = options.panel;
      const mapFragment = pn ? `
        #ifdef USE_MAP
          // Panel pixels: the scaler gives each one a single colour (the source read at its centre, bilinear, as a
          // scaler interpolates), with the step between pixels smoothed over one screen pixel so it does not alias.
          vec2 pnSize = vec2(${f(pn.pixels[0])}, ${f(pn.pixels[1])});
          vec2 pnCell = vMapUv * pnSize;
          vec2 pnFw = max(fwidth(pnCell), vec2(1e-4));   // panel pixels per screen pixel
          vec2 pnUv = (floor(pnCell) + 0.5 + clamp((fract(pnCell) - 0.5) / pnFw, -0.5, 0.5)) / pnSize;
          // Once panel pixels are smaller than screen pixels, read the source plainly (no stair-stepping).
          pnUv = mix(pnUv, vMapUv, smoothstep(0.5, 1.0, max(pnFw.x, pnFw.y)));
          vec3 pnCol = texture2D(map, pnUv).rgb;
          // Sub-pixels: R, G, B stripes a third of a pixel wide, and the black matrix between rows. A sum of cosines
          // with mean 1, each damped by its frequency per screen pixel, so far away it fades to the plain picture.
          float pnAx = 0.75 * exp(-2.6 * pnFw.x * pnFw.x);
          float pnAy = 0.3 * exp(-2.6 * pnFw.y * pnFw.y);
          vec3 pnPhase = 6.28318531 * (pnCell.x - (vec3(0.0, 1.0, 2.0) + 0.5) / 3.0);
          vec3 pnMask = (1.0 + pnAx * cos(pnPhase)) * (1.0 + pnAy * cos(6.28318531 * (pnCell.y - 0.5)));
          diffuseColor.rgb *= pnCol * pnMask + ${f(pn.black ?? 0)};
        #endif` : '#include <map_fragment>';
      shader.fragmentShader = shader.fragmentShader.replace('#include <map_fragment>', mapFragment + lcd + '\n#include <map_fragment_edge>');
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
  wake(SCREEN_WAKE_MS);
  if (!material) throw new Error('initScreen() has not run');
  if (collapseStart >= 0) endCollapse();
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
  wake(SCREEN_WAKE_MS);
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
  wake(SCREEN_WAKE_MS);
  if (!material) return;
  material.map?.dispose();
  material.map = null;
  material.color.set(0x000000);
  material.needsUpdate = true;
  current = null;
  uploadedVersion = -1;
  if (!tvManaged) { if (warmStart !== -1 || collapseStart >= 0) offAt = performance.now(); warmStart = -1; }   // a TV's tube keeps warming whatever the machine does
  endCollapse();
  disposeTrail();
  ensureIdleMap();
}

/** Call when the source content changed (e.g. emulator fb_seq advanced). */
export function markScreenDirty() {
  wake(SCREEN_WAKE_MS);
  if (material?.map) material.map.needsUpdate = true;
}

export function getScreenMesh() { return screenMesh; }

/** Adjust the CRT look live (e.g. from the console: imac.setCrt({ maskStrength: 0.5 })). */
export function setCrt(o: Partial<CrtOptions>) {
  wake(SCREEN_WAKE_MS);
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

// --- A stand-alone TV (tv-power.ts) ------------------------------------------------------------------
// It has its own power switch: while off the tube shows nothing, whatever the machine sends. Switched on, a cold
// tube warms up (CrtOptions.warmUp), and then glows faintly (CrtOptions.floor) even with no picture; so a TV's
// screen always has a texture (a black one when the machine sends nothing), which keeps the CRT shader running.
// The TV's input label (its OSD) shows on the tube for a while after it comes on.
let tvOn = true, tvManaged = false;
let idleMap: THREE.DataTexture | null = null;
let osdTex: THREE.CanvasTexture | null = null;
let osdUntil = 0;
const OSD_FADE_MS = 600;
const osdCanvas = document.createElement('canvas');
osdCanvas.width = 640; osdCanvas.height = 480;   // the 4:3 of the picture: texture coordinates are the picture's

function ensureIdleMap() {
  if (!tvManaged || !material || material.map) return;
  idleMap ??= new THREE.DataTexture(new Uint8Array(4 * 3 * 4).map((_, i) => i % 4 === 3 ? 255 : 0), 4, 3, THREE.RGBAFormat, THREE.UnsignedByteType);
  configure(idleMap);
  idleMap.needsUpdate = true;
  material.map = idleMap;
  material.color.set(0xffffff);
  material.needsUpdate = true;
}

export function setTvPowered(on: boolean) {
  tvManaged = true; tvOn = on;
  wake(SCREEN_WAKE_MS);
  ensureIdleMap();
  if (!crt) return;
  if (!on) { crt.crtGain.value = 0; osdUntil = 0; return; }
  if ((crtOpts?.warmUp ?? 0) > 0) { crt.crtGain.value = 0; warmStart = performance.now(); }
  else { crt.crtGain.value = 1; }
}

/** The TV is gone (another machine, or a remount): its tube goes back to being an ordinary screen. */
export function releaseTv() {
  tvOn = true; tvManaged = false; osdUntil = 0;
  if (crt) { crt.crtGain.value = 1; crt.crtOsdLevel.value = 0; }
}

/**
 * Show `text` (the input, e.g. "AV 1") in green at the top left of the picture: for `seconds` once the tube has
 * warmed up, fading out at the end. null hides it.
 */
export function showTvOsd(text: string | null, seconds = 10) {
  wake(SCREEN_WAKE_MS);
  if (!crt || !osdTex) return;
  if (!text) { osdUntil = 0; return; }
  const c = osdCanvas.getContext('2d')!;
  c.fillStyle = '#000';
  c.fillRect(0, 0, osdCanvas.width, osdCanvas.height);
  c.fillStyle = '#3dff5e';
  c.shadowColor = '#3dff5e';
  c.shadowBlur = 5;
  drawOsdText(c, text, 52, 56, 7);   // the TV's own blocky font, top left
  osdTex.needsUpdate = true;
  osdUntil = performance.now() + ((crtOpts?.warmUp ?? 0) + seconds) * 1000;
}

/** Call every frame: runs the CRT's warm-up and afterglow. */
export function stepScreen(dt: number) {
  if (!crt || !crtOpts) return;
  crt.crtTime.value += dt;
  const osdLeft = tvOn ? osdUntil - performance.now() : 0;
  crt.crtOsdLevel.value = Math.min(Math.max(osdLeft / OSD_FADE_MS, 0), 1);
  if (osdLeft > 0) wake(SCREEN_WAKE_MS);
  if (!tvOn) { crt.crtGain.value = 0; return; }
  const warm = crtOpts.warmUp ?? 0;
  if (collapseStart >= 0) { stepCollapse(); stepTrail(dt); return; }
  if (warm > 0 && warmStart === -3) {
    if (pictureLit()) {
      // Switched off only a little while ago, the cathode is still hot: the warm-up starts part way in.
      const offFor = offAt >= 0 ? (performance.now() - offAt) / 1000 : Infinity;
      warmStart = performance.now() - warm * 1000 * Math.exp(-offFor / WARM_KEEP_S);
    } else { crt.crtGain.value = 0; }
  }
  const focus = crtOpts.warmFocus ?? 1;
  if (warm > 0 && warmStart >= 0) {
    const t = Math.min((performance.now() - warmStart) / 1000 / warm, 1);
    // The heater takes a moment before anything shows; then brightness climbs, and focus settles last.
    const heat = Math.min(Math.max((t - 0.06) / 0.94, 0), 1);
    crt.crtGain.value = heat * heat * (3 - 2 * heat) * (0.25 + 0.75 * heat);
    const sharp = Math.min(Math.max((t - 0.3) / 0.7, 0), 1);
    crt.crtFocus.value = 1 + (focus - 1) * (1 - sharp * sharp * (3 - 2 * sharp));
    if (t >= 1) { crt.crtGain.value = 1; crt.crtFocus.value = 1; warmStart = -2; }
  } else if (warmStart === -1 || warm <= 0) { crt.crtGain.value = 1; crt.crtFocus.value = 1; }
  else if (warmStart === -3) { crt.crtFocus.value = focus; }
  stepTrail(dt);
}

/** True while the tube changes with no new picture: warming up, or composite dot crawl on a live picture. */
export function screenAnimating(): boolean {
  if (!crt || !crtOpts) return false;
  if (tvManaged) {
    if (!tvOn) return false;
    if (osdUntil > performance.now() || ((crtOpts.warmUp ?? 0) > 0 && warmStart >= 0)) return true;
  }
  if (collapseStart >= 0) return true;
  if (!current || !tvOn) return false;
  if ((crtOpts.warmUp ?? 0) > 0 && warmStart >= 0) return true;
  return (crtOpts.composite?.crawl ?? 0) > 0;
}

const SAMPLE_W = 24, SAMPLE_H = 18;
let sampleCanvas: HTMLCanvasElement | null = null;
let sampleCtx: CanvasRenderingContext2D | null = null;
const lin = (v: number) => Math.pow(v / 255, 2.2);

/**
 * The colour of the picture on the tube right now, in linear light, averaged over a `cols` x `rows` grid
 * (row 0 at the top) into `out`: what the TV throws on the room from each part of its face. Dimmed by the tube's
 * warm-up; black while it is off or has no picture. Reads a small sample, so call it a few times a second.
 * Returns false (and leaves `out` black) when there is nothing to show.
 */
export function sampleScreenGrid(cols: number, rows: number, out: THREE.Color[]): boolean {
  for (const c of out) c.setRGB(0, 0, 0);
  if (!tvOn || !current) return false;   // (a screen without a tube model, e.g. an LCD, has no warm-up gain: 1)
  const sum = new Float32Array(cols * rows * 3), count = new Uint16Array(cols * rows);
  try {
    let data: ArrayLike<number>, at: (x: number, y: number) => number;
    if (current instanceof HTMLCanvasElement) {
      if (!sampleCanvas) {
        sampleCanvas = document.createElement('canvas');
        sampleCanvas.width = SAMPLE_W; sampleCanvas.height = SAMPLE_H;
        sampleCtx = sampleCanvas.getContext('2d', { willReadFrequently: true });
      }
      if (!sampleCtx || !current.width || !current.height) return false;
      sampleCtx.drawImage(current, 0, 0, SAMPLE_W, SAMPLE_H);
      data = sampleCtx.getImageData(0, 0, SAMPLE_W, SAMPLE_H).data;
      at = (x, y) => (y * SAMPLE_W + x) * 4;
    } else {
      const f = current;
      data = f.data;
      at = (x, y) => (Math.min(f.height - 1, Math.floor(((y + 0.5) / SAMPLE_H) * f.height)) * f.width
        + Math.min(f.width - 1, Math.floor(((x + 0.5) / SAMPLE_W) * f.width))) * 4;
    }
    for (let y = 0; y < SAMPLE_H; y++) for (let x = 0; x < SAMPLE_W; x++) {
      const i = at(x, y), cell = Math.min(rows - 1, Math.floor(y * rows / SAMPLE_H)) * cols + Math.min(cols - 1, Math.floor(x * cols / SAMPLE_W));
      sum[cell * 3] += lin(data[i]); sum[cell * 3 + 1] += lin(data[i + 1]); sum[cell * 3 + 2] += lin(data[i + 2]);
      count[cell]++;
    }
  } catch { return false; }   // a source that cannot be read: no light
  const gain = crt ? crt.crtGain.value * crt.crtGain.value : 1;
  const t = crt?.crtTint.value;   // a mono tube's phosphor colour: the frame itself is grey
  for (let c = 0; c < cols * rows; c++) {
    const k = count[c] ? gain / count[c] : 0;
    out[c].setRGB(sum[c * 3] * k * (t?.x ?? 1), sum[c * 3 + 1] * k * (t?.y ?? 1), sum[c * 3 + 2] * k * (t?.z ?? 1));
  }
  return true;
}

// The picture as a light source (tv-light.ts): a small copy of what the tube shows, in linear light and with its
// warm-up gain applied, with a full mip chain so the light can read it blurred (a rough surface, a far one) or
// sharp (a polished one up close). Drawn on the GPU each frame the light is on: no readback, no lag.
const LIGHT_MAP_W = 64, LIGHT_MAP_H = 48;
let lightMapRt: THREE.WebGLRenderTarget | null = null;
let lightMapMat: THREE.ShaderMaterial | null = null;
let lightMapScene: THREE.Scene | null = null;
const lightMapCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

/** Redraw the picture's light map from the tube's current state and return it (the same texture every call). */
export function updateScreenLightMap(): THREE.Texture | null {
  if (!gl) return null;
  if (!lightMapRt) {
    lightMapRt = new THREE.WebGLRenderTarget(LIGHT_MAP_W, LIGHT_MAP_H, {
      type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false,
      generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter,
      wrapS: THREE.ClampToEdgeWrapping, wrapT: THREE.ClampToEdgeWrapping,
    });
    lightMapMat = new THREE.ShaderMaterial({
      uniforms: { map: { value: null }, gain: { value: 0 }, tint: { value: new THREE.Vector3(1, 1, 1) } },
      vertexShader: 'void main() { gl_Position = vec4( position.xy, 0.0, 1.0 ); }',
      // The render target's texel (u, v) takes the picture's (u, v): the same orientation the screen mesh reads it in.
      fragmentShader: 'uniform sampler2D map; uniform float gain; uniform vec3 tint; void main() { vec2 uv = gl_FragCoord.xy / vec2( '
        + `${LIGHT_MAP_W}.0, ${LIGHT_MAP_H}.0 ); gl_FragColor = vec4( texture2D( map, uv ).rgb * tint * gain, 1.0 ); }`,
      depthTest: false, depthWrite: false, toneMapped: false,
    });
    lightMapScene = new THREE.Scene();
    lightMapScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), lightMapMat));
  }
  const map = material?.map ?? null;
  const g = !tvOn ? 0 : crt ? crt.crtGain.value * crt.crtGain.value : 1;
  lightMapMat!.uniforms.map.value = map;
  lightMapMat!.uniforms.gain.value = map ? g : 0;
  lightMapMat!.uniforms.tint.value.copy(crt?.crtTint.value ?? new THREE.Vector3(1, 1, 1));   // a mono tube lights the room its phosphor's colour
  const prev = gl.getRenderTarget();
  const xr = gl.xr.enabled; gl.xr.enabled = false;
  gl.setRenderTarget(lightMapRt);
  gl.render(lightMapScene!, lightMapCam);
  gl.setRenderTarget(prev);
  gl.xr.enabled = xr;
  return lightMapRt.texture;
}

export function disposeScreenLightMap() {
  lightMapRt?.dispose(); lightMapMat?.dispose();
  lightMapRt = null; lightMapMat = null; lightMapScene = null;
}

// --- CRT: switch-off ----------------------------------------------------------------------------------
// A tube that loses power stops deflecting before its anode has discharged: the last picture folds down to a bright
// horizontal line, the line shrinks to a dot in the middle, and the dot fades (CrtOptions.offCollapse). The picture
// texture is kept until the dot is gone, then the screen is cleared as usual.
const WARM_KEEP_S = 25;   // s: how long a switched-off tube takes to cool (the warm-up left grows back over this)
const COLLAPSE_FOLD = 0.12, COLLAPSE_SHRINK = 0.3;   // shares of offCollapse: to a line, then to a dot; the dot fades for the rest

/** The machine was switched off: the CRT's switch-off collapse if it has one, else black at once (clearScreen). */
export function powerOffScreen() {
  const secs = crtOpts?.offCollapse ?? 0;
  if (!crt || secs <= 0 || !material?.map || !current || tvManaged || (crt.crtGain.value <= 0.05)) { clearScreen(); return; }
  wake(SCREEN_WAKE_MS);
  collapseStart = performance.now();
}

function endCollapse() {
  collapseStart = -1;
  if (crt) crt.crtRaster.value.set(1, 1, 1);
}

function stepCollapse() {
  const c = crt!, secs = crtOpts!.offCollapse!;
  const t = (performance.now() - collapseStart) / 1000 / secs;
  if (t >= 1) { clearScreen(); return; }
  wake(SCREEN_WAKE_MS);
  // The smallest the raster gets, as shares of the picture (4:3-ish face): the line about 1.5% of the height, and the
  // undeflected spot, blooming and out of focus, a round blob about 2% of the width across.
  const LINE = 0.012, SPOT_X = 0.018, SPOT_Y = SPOT_X * 1.5;
  const ease = (a: number) => a * a * (3 - 2 * a);
  const fold = ease(Math.min(t / COLLAPSE_FOLD, 1));
  const shrink = ease(Math.min(Math.max((t - COLLAPSE_FOLD) / (COLLAPSE_SHRINK - COLLAPSE_FOLD), 0), 1));
  const sy = 1 + (LINE - 1) * fold + (SPOT_Y - LINE) * shrink, sx = 1 + (SPOT_X - 1) * shrink;
  // The beam current falls as the anode discharges; squeezed onto less phosphor, what is left glows brighter (capped:
  // the phosphor saturates). The dot then fades out.
  const charge = Math.exp(-1.2 * t);
  const fade = t <= COLLAPSE_SHRINK ? 1 : Math.pow(1 - (t - COLLAPSE_SHRINK) / (1 - COLLAPSE_SHRINK), 2);
  c.crtRaster.value.set(sx, sy, Math.min(Math.sqrt(1 / (sx * sy)), 24) * charge * fade);
  c.crtFocus.value = 1;
}

/** Run the CRT warm-up again from cold (for console tests). */
export function restartWarmUp() { wake(SCREEN_WAKE_MS); warmStart = performance.now(); }

/** Switch-on: the tube stays dark until the first lit picture arrives, then warms up. */
export function armWarmUp() { wake(SCREEN_WAKE_MS); if (!tvManaged) warmStart = -3; }   // a TV warms up when it is switched on, not with the machine

function pictureLit(): boolean {
  if (!current) return false;
  if (current instanceof HTMLCanvasElement) return true;
  const d = current.data;
  for (let i = 0; i < d.length; i += 4 * 211) if (d[i] | d[i + 1] | d[i + 2]) return true;
  return false;
}
