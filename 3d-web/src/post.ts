// Post-processing: ambient occlusion (contact darkening in corners, under machines, between keys) and a soft glow
// around bright things (screens, highlights). Both are optional (Graphics menu); with both off the scene is drawn
// straight to the canvas as before and this costs nothing.
//
// How: the scene is drawn into an offscreen target exactly as it would be on the canvas (tone mapped and sRGB
// encoded in the materials, via three.js's XR target path), so see-through plastic, screen glass and the
// untone-mapped emulator pictures look the same. Its depth buffer feeds a screen-space AO pass (SAO-style, from
// depth only: no second scene draw), blurred with a depth-aware filter. The bloom is a small mip chain. A last pass
// puts them together onto the canvas.

import * as THREE from 'three';

const VERT = /* glsl */`
varying vec2 vUv;
void main() { vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

const AO_FRAG = /* glsl */`
precision highp float;
varying vec2 vUv;
uniform sampler2D tDepth;
uniform vec2 depthTexel;    // 1 / depth texture size
uniform mat4 projInv;
uniform float projScale;    // pixels per metre at 1 m away (of the AO target)
uniform float radius;       // metres
uniform float bias;
uniform float intensity;
uniform vec2 aoSize;
#ifndef SAMPLES
#define SAMPLES 12
#endif
vec3 viewPos(vec2 uv, float d) {
  vec4 p = projInv * vec4(uv * 2.0 - 1.0, d * 2.0 - 1.0, 1.0);
  return p.xyz / p.w;
}
// Depth is read unfiltered, so rebuild each point at the centre of the texel it came from: at a texel corner (where a
// half-size AO pixel lands) or a random sample offset the depth belongs elsewhere, and on surfaces seen edge-on that
// half-texel mismatch lifts points off the plane, reading as false occlusion (streaky noise).
vec2 snapUv(vec2 uv) { return (floor(uv / depthTexel) + 0.5) * depthTexel; }
vec3 viewAt(vec2 uv) { uv = snapUv(uv); return viewPos(uv, texture2D(tDepth, uv).x); }
void main() {
  vec2 uv0 = snapUv(vUv);
  float d = texture2D(tDepth, uv0).x;
  if (d >= 1.0) { gl_FragColor = vec4(1.0); return; }
  vec3 p = viewPos(uv0, d);
  // Normal from neighbouring depths, taking the nearer side on each axis so edges do not smear.
  vec3 l = viewAt(uv0 - vec2(depthTexel.x, 0.0)), r = viewAt(uv0 + vec2(depthTexel.x, 0.0));
  vec3 b = viewAt(uv0 - vec2(0.0, depthTexel.y)), t = viewAt(uv0 + vec2(0.0, depthTexel.y));
  vec3 dx = abs(r.z - p.z) < abs(p.z - l.z) ? r - p : p - l;
  vec3 dy = abs(t.z - p.z) < abs(p.z - b.z) ? t - p : p - b;
  vec3 n = normalize(cross(dx, dy));
  // Screen radius of the world radius here; tiny when far away (skip), capped when very near.
  float sr = min(radius * projScale / -p.z, 120.0);
  if (sr < 1.0) { gl_FragColor = vec4(1.0); return; }
  // Per-pixel spin (interleaved gradient noise), blurred away afterwards.
  float spin = 6.2831853 * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
  float sum = 0.0;
  float r2 = radius * radius;
  for (int i = 0; i < SAMPLES; i++) {
    float a = (float(i) + 0.5) / float(SAMPLES);
    float ang = a * 6.2831853 * 2.6180339 + spin;   // golden-ratio spiral
    vec2 off = vec2(cos(ang), sin(ang)) * (a * sr) / aoSize;
    vec3 v = viewAt(uv0 + off) - p;
    float vv = dot(v, v);
    // How far above this surface's horizon the sample is (cosine, bias against depth noise on flat surfaces),
    // fading out towards the radius: bounded, so close occluders darken without going black.
    float cosA = dot(v, n) * inversesqrt(vv + 1e-8);
    sum += max(cosA - bias, 0.0) * clamp(1.0 - vv / r2, 0.0, 1.0);
  }
  float ao = clamp(1.0 - intensity * 1.6 * sum / float(SAMPLES), 0.0, 1.0);
  gl_FragColor = vec4(ao, ao, ao, 1.0);
}`;

/** Depth-aware blur along `dir` (one of two passes). */
const BLUR_FRAG = /* glsl */`
precision highp float;
varying vec2 vUv;
uniform sampler2D tAo;
uniform sampler2D tDepth;
uniform vec2 dir;       // texel step
uniform mat4 projInv;
float viewZ(vec2 uv) {
  vec4 p = projInv * vec4(uv * 2.0 - 1.0, texture2D(tDepth, uv).x * 2.0 - 1.0, 1.0);
  return p.z / p.w;
}
void main() {
  float z0 = viewZ(vUv);
  // Depth step per tap along this surface (the nearer side, so an edge next door does not count): taps are compared
  // with the surface's own plane, not with z0, else a face seen edge-on rejects them all and blurs one way only.
  float zl = viewZ(vUv - dir), zr = viewZ(vUv + dir);
  float slope = abs(zr - z0) < abs(z0 - zl) ? zr - z0 : z0 - zl;
  float sum = 0.0, wsum = 0.0;
  for (int i = -4; i <= 4; i++) {
    vec2 uv = vUv + dir * float(i);
    float w = exp(-float(i * i) / 8.0);
    float dz = abs(viewZ(uv) - (z0 + slope * float(i))) / max(-z0, 0.01);
    w *= max(0.0, 1.0 - dz * 40.0);
    sum += texture2D(tAo, uv).x * w; wsum += w;
  }
  float ao = sum / max(wsum, 1e-4);
  gl_FragColor = vec4(ao, ao, ao, 1.0);
}`;

/** Bloom: the bright part of the picture, at half size (soft threshold). */
const BRIGHT_FRAG = /* glsl */`
precision highp float;
varying vec2 vUv;
uniform sampler2D tColor;
uniform vec2 texel;
uniform float threshold;
void main() {
  vec3 c = 0.25 * (texture2D(tColor, vUv + texel * vec2(-0.5, -0.5)).rgb + texture2D(tColor, vUv + texel * vec2(0.5, -0.5)).rgb
                 + texture2D(tColor, vUv + texel * vec2(-0.5, 0.5)).rgb + texture2D(tColor, vUv + texel * vec2(0.5, 0.5)).rgb);
  float br = max(c.r, max(c.g, c.b));
  float knee = 0.15;
  float s = clamp(br - threshold + knee, 0.0, 2.0 * knee);
  s = s * s / (4.0 * knee + 1e-4);
  float w = max(s, br - threshold) / max(br, 1e-4);
  gl_FragColor = vec4(c * w, 1.0);
}`;

/** Bloom down (4 taps, half-texel offsets: a 4x4 box) and up (tent, added to the level above). */
const DOWN_FRAG = /* glsl */`
precision highp float;
varying vec2 vUv;
uniform sampler2D tSrc;
uniform vec2 texel;   // source texel
void main() {
  vec3 c = texture2D(tSrc, vUv + texel * vec2(-1.0, -1.0)).rgb + texture2D(tSrc, vUv + texel * vec2(1.0, -1.0)).rgb
         + texture2D(tSrc, vUv + texel * vec2(-1.0, 1.0)).rgb + texture2D(tSrc, vUv + texel * vec2(1.0, 1.0)).rgb;
  gl_FragColor = vec4(c * 0.25, 1.0);
}`;
const UP_FRAG = /* glsl */`
precision highp float;
varying vec2 vUv;
uniform sampler2D tSrc;
uniform vec2 texel;
void main() {
  vec3 c = texture2D(tSrc, vUv + texel * vec2(-1.0, -1.0)).rgb + texture2D(tSrc, vUv + texel * vec2(1.0, -1.0)).rgb
         + texture2D(tSrc, vUv + texel * vec2(-1.0, 1.0)).rgb + texture2D(tSrc, vUv + texel * vec2(1.0, 1.0)).rgb
         + 2.0 * (texture2D(tSrc, vUv + texel * vec2(0.0, -1.0)).rgb + texture2D(tSrc, vUv + texel * vec2(0.0, 1.0)).rgb
                + texture2D(tSrc, vUv + texel * vec2(-1.0, 0.0)).rgb + texture2D(tSrc, vUv + texel * vec2(1.0, 0.0)).rgb)
         + 4.0 * texture2D(tSrc, vUv).rgb;
  gl_FragColor = vec4(c / 16.0, 1.0);
}`;

const COMPOSE_FRAG = /* glsl */`
precision highp float;
varying vec2 vUv;
uniform sampler2D tColor;
uniform sampler2D tAo;
uniform sampler2D tBloom;
uniform float aoOn;
uniform float bloomStrength;
void main() {
  vec3 c = texture2D(tColor, vUv).rgb;
  if (aoOn > 0.5) c *= texture2D(tAo, vUv).x;
  if (bloomStrength > 0.0) c += texture2D(tBloom, vUv).rgb * bloomStrength;
  // A touch of noise against banding in the 8-bit buffer's smooth gradients.
  float n = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5;
  gl_FragColor = vec4(c + n / 255.0, 1.0);
}`;

const BLOOM_LEVELS = 5;

export type AoLevel = 0 | 1 | 2;   // off, low (half size, 10 samples), high (full size, 16 samples)

export class PostFx {
  ao: AoLevel = 0;
  bloom = false;
  /** World radius of the AO, metres (scaled with the machine: see main.ts applyLight). */
  aoRadius = 0.1;
  aoIntensity = 1.5;
  bloomStrength = 0.25;
  bloomThreshold = 0.9;

  private readonly scene: THREE.WebGLRenderTarget;
  private readonly depth: THREE.WebGLRenderTarget;
  private readonly aoA = target();
  private readonly aoB = target();
  private readonly bright = target();
  private readonly down: THREE.WebGLRenderTarget[] = [];
  private readonly up: THREE.WebGLRenderTarget[] = [];
  private readonly quad: THREE.Mesh;
  private readonly quadScene = new THREE.Scene();
  private readonly quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  private readonly aoMat: THREE.ShaderMaterial;
  private readonly blurMat: THREE.ShaderMaterial;
  private readonly brightMat: THREE.ShaderMaterial;
  private readonly downMat: THREE.ShaderMaterial;
  private readonly upMat: THREE.ShaderMaterial;
  private readonly composeMat: THREE.ShaderMaterial;
  private readonly black: THREE.DataTexture;
  private w = 1; private h = 1;
  private aoSamples = 0;

  constructor(private readonly renderer: THREE.WebGLRenderer, msaa: boolean) {
    this.scene = new THREE.WebGLRenderTarget(1, 1, { type: THREE.UnsignedByteType, samples: msaa ? 4 : 0 });
    // The AO's depth: copied out of the scene's depth buffer once the opaque objects are drawn (renderer.afterOpaque,
    // a vendored three.js patch), so see-through shells, which write depth too, cast no AO halos.
    const depth = new THREE.DepthTexture(1, 1, THREE.UnsignedIntType);
    this.depth = new THREE.WebGLRenderTarget(1, 1, { type: THREE.UnsignedByteType, depthTexture: depth });
    // Drawn into as if it were the canvas: materials tone map and sRGB-encode, stored as is (no sRGB texture format).
    this.scene.texture.colorSpace = THREE.SRGBColorSpace;
    // Plain RGBA8 for both the MSAA buffer and its resolve texture: three.js would make the texture SRGB8_ALPHA8 but
    // the XR-path buffer RGBA8, and the MSAA resolve between the two fails (INVALID_OPERATION, black picture).
    this.scene.texture.internalFormat = 'RGBA8';
    (this.scene as { isXRRenderTarget?: boolean }).isXRRenderTarget = true;
    for (let i = 0; i < BLOOM_LEVELS; i++) { this.down.push(target(THREE.HalfFloatType)); this.up.push(target(THREE.HalfFloatType)); }
    this.black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1);
    this.black.needsUpdate = true;
    const mat = (frag: string, uniforms: Record<string, THREE.IUniform>) => new THREE.ShaderMaterial({
      vertexShader: VERT, fragmentShader: frag, uniforms, depthTest: false, depthWrite: false, toneMapped: false,
    });
    this.aoMat = mat(AO_FRAG, {
      tDepth: { value: depth }, depthTexel: { value: new THREE.Vector2() }, projInv: { value: new THREE.Matrix4() },
      projScale: { value: 1 }, radius: { value: 0.1 }, bias: { value: 0.12 }, intensity: { value: 1 }, aoSize: { value: new THREE.Vector2() },
    });
    this.blurMat = mat(BLUR_FRAG, { tAo: { value: null }, tDepth: { value: depth }, dir: { value: new THREE.Vector2() }, projInv: { value: new THREE.Matrix4() } });
    this.brightMat = mat(BRIGHT_FRAG, { tColor: { value: this.scene.texture }, texel: { value: new THREE.Vector2() }, threshold: { value: 0.8 } });
    this.downMat = mat(DOWN_FRAG, { tSrc: { value: null }, texel: { value: new THREE.Vector2() } });
    this.upMat = mat(UP_FRAG, { tSrc: { value: null }, texel: { value: new THREE.Vector2() } });
    this.upMat.blending = THREE.AdditiveBlending;
    this.composeMat = mat(COMPOSE_FRAG, {
      tColor: { value: this.scene.texture }, tAo: { value: this.black }, tBloom: { value: this.black },
      aoOn: { value: 0 }, bloomStrength: { value: 0 },
    });
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
    this.quad = new THREE.Mesh(geo, this.composeMat);
    this.quad.frustumCulled = false;
    this.quadScene.add(this.quad);
  }

  get active() { return this.ao > 0 || this.bloom; }

  /** The canvas's drawing-buffer size (pixels). */
  setSize(w: number, h: number) {
    w = Math.max(1, Math.round(w)); h = Math.max(1, Math.round(h));
    this.w = w; this.h = h;
    this.scene.setSize(w, h);
    this.depth.setSize(w, h);
    this.sizeAo();
    let bw = Math.max(1, w >> 1), bh = Math.max(1, h >> 1);
    this.bright.setSize(bw, bh);
    for (let i = 0; i < BLOOM_LEVELS; i++) {
      bw = Math.max(1, bw >> 1); bh = Math.max(1, bh >> 1);
      this.down[i].setSize(bw, bh); this.up[i].setSize(bw, bh);
    }
  }

  private sizeAo() {
    const s = this.ao === 2 ? 1 : 2;
    const aw = Math.max(1, Math.round(this.w / s)), ah = Math.max(1, Math.round(this.h / s));
    this.aoA.setSize(aw, ah); this.aoB.setSize(aw, ah);
  }

  setAo(level: AoLevel) {
    this.ao = level;
    const samples = level === 2 ? 16 : 10;
    if (samples !== this.aoSamples) { this.aoSamples = samples; this.aoMat.defines = { SAMPLES: samples }; this.aoMat.needsUpdate = true; }
    this.sizeAo();
  }

  private pass(m: THREE.Material, out: THREE.WebGLRenderTarget | null) {
    this.quad.material = m;
    this.renderer.setRenderTarget(out);
    this.renderer.render(this.quadScene, this.quadCam);
  }

  render(scene: THREE.Scene, camera: THREE.PerspectiveCamera) {
    const r = this.renderer;
    const prevTarget = r.getRenderTarget();
    const prevAutoClear = r.autoClear;
    r.setRenderTarget(this.scene);
    if (this.ao > 0) {
      r.initRenderTarget(this.depth);
      r.afterOpaque = (t: THREE.WebGLRenderTarget | null) => { if (t === this.scene) this.copyDepth(); };
    }
    r.render(scene, camera);
    r.afterOpaque = null;
    r.autoClear = true;

    if (this.ao > 0) {
      const u = this.aoMat.uniforms;
      u.depthTexel.value.set(1 / this.w, 1 / this.h);
      u.projInv.value.copy(camera.projectionMatrixInverse);
      u.aoSize.value.set(this.aoA.width, this.aoA.height);
      u.projScale.value = camera.projectionMatrix.elements[5] * 0.5 * this.aoA.height;
      u.radius.value = this.aoRadius;
      u.intensity.value = this.aoIntensity;
      this.pass(this.aoMat, this.aoA);
      const b = this.blurMat.uniforms;
      b.projInv.value.copy(camera.projectionMatrixInverse);
      b.tAo.value = this.aoA.texture; b.dir.value.set(1 / this.aoA.width, 0);
      this.pass(this.blurMat, this.aoB);
      b.tAo.value = this.aoB.texture; b.dir.value.set(0, 1 / this.aoA.height);
      this.pass(this.blurMat, this.aoA);
    }

    if (this.bloom) {
      this.brightMat.uniforms.texel.value.set(1 / this.w, 1 / this.h);
      this.brightMat.uniforms.threshold.value = this.bloomThreshold;
      this.pass(this.brightMat, this.bright);
      let src = this.bright;
      for (let i = 0; i < BLOOM_LEVELS; i++) {
        this.downMat.uniforms.tSrc.value = src.texture;
        this.downMat.uniforms.texel.value.set(1 / src.width, 1 / src.height);
        this.pass(this.downMat, this.down[i]);
        src = this.down[i];
      }
      // Up: up[i] = down[i] + tent(up[i+1]); the smallest level starts as its own copy.
      for (let i = BLOOM_LEVELS - 1; i >= 0; i--) {
        const into = this.up[i];
        this.downMat.uniforms.tSrc.value = this.down[i].texture;
        this.downMat.uniforms.texel.value.set(0, 0);
        this.pass(this.downMat, into);   // copy
        if (i < BLOOM_LEVELS - 1) {
          r.autoClear = false;
          this.upMat.uniforms.tSrc.value = this.up[i + 1].texture;
          this.upMat.uniforms.texel.value.set(1 / this.up[i + 1].width, 1 / this.up[i + 1].height);
          this.pass(this.upMat, into);
          r.autoClear = true;
        }
      }
    }

    const c = this.composeMat.uniforms;
    c.aoOn.value = this.ao > 0 ? 1 : 0;
    c.tAo.value = this.ao > 0 ? this.aoA.texture : this.black;
    c.bloomStrength.value = this.bloom ? this.bloomStrength : 0;
    c.tBloom.value = this.bloom ? this.up[0].texture : this.black;
    this.pass(this.composeMat, prevTarget);
    r.autoClear = prevAutoClear;
  }

  /** Blit the scene target's depth (as drawn so far) into the AO's depth texture, then put the bindings back. */
  private copyDepth() {
    const r = this.renderer, gl = r.getContext() as WebGL2RenderingContext;
    const sp = r.properties.get(this.scene) as { __webglMultisampledFramebuffer?: WebGLFramebuffer; __webglFramebuffer: WebGLFramebuffer };
    const src = this.scene.samples > 0 ? sp.__webglMultisampledFramebuffer! : sp.__webglFramebuffer;
    const dst = (r.properties.get(this.depth) as { __webglFramebuffer: WebGLFramebuffer }).__webglFramebuffer;
    const scissor = gl.isEnabled(gl.SCISSOR_TEST);
    if (scissor) gl.disable(gl.SCISSOR_TEST);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, src);
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, dst);
    gl.blitFramebuffer(0, 0, this.w, this.h, 0, 0, this.w, this.h, gl.DEPTH_BUFFER_BIT, gl.NEAREST);
    gl.bindFramebuffer(gl.FRAMEBUFFER, src);   // as three.js left it (its state cache still says src)
    if (scissor) gl.enable(gl.SCISSOR_TEST);
  }

  dispose() {
    for (const t of [this.scene, this.depth, this.aoA, this.aoB, this.bright, ...this.down, ...this.up]) t.dispose();
    for (const m of [this.aoMat, this.blurMat, this.brightMat, this.downMat, this.upMat, this.composeMat]) m.dispose();
    this.black.dispose();
    this.quad.geometry.dispose();
  }
}

function target(type: THREE.TextureDataType = THREE.UnsignedByteType) {
  return new THREE.WebGLRenderTarget(1, 1, { type, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
}
