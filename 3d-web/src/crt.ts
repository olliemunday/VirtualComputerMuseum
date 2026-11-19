// CRT look for a screen material: Gaussian scanline beams, a phosphor shadow mask, slight halation and
// corner falloff, all in the screen material's own fragment shader (one pass, six texture reads, no
// render targets). Every periodic pattern is band-limited against the pixel's footprint on the tube,
// so it fades smoothly to its average instead of aliasing (moiré) when the camera is far away.
import * as THREE from 'three';

export type CrtOptions = {
  /** Phosphor layout: 'shadow' = delta-triad dots (the iMac G3's tube), 'aperture' = vertical stripes. */
  mask: 'shadow' | 'aperture';
  /** Phosphor dot columns across the picture (3 per triad). */
  maskColumns: number;
  /** Phosphor dot rows down the picture (shadow mask only). */
  maskRows: number;
  /** Mask contrast, 0..1. */
  maskStrength: number;
  /** Beam radius (Gaussian sigma, in scanlines) for dark and for full-brightness pixels. */
  beamMin: number;
  beamMax: number;
  /** Glow spread from bright areas, 0..~0.2. */
  halation: number;
  /** Brightness lost at the corners, 0..1. */
  vignette: number;
  /** Linear RGB multiplier for a single-phosphor tube (a mono tube is not neutral white); default none. */
  tint?: [number, number, number];
  /** Faint light level of the unlit tube (linear), before the tint; default 0. */
  floor?: number;
  /**
   * Phosphor persistence: the share of each colour's light still there one 1/60 s frame later (R, G, B).
   * Only for tubes whose afterglow is visible at the frame rate; needs the trail pass in screen.ts.
   */
  persistence?: [number, number, number];
  /** Seconds a cold tube takes to come up to a full picture. Default 0: no warm-up. */
  warmUp?: number;
  /** The picture arrives as PAL composite video (see CompositeOptions); default: clean RGB. */
  composite?: CompositeOptions;
};

/**
 * Composite video: brightness and colour share one signal, colour on a 4.43 MHz subcarrier (PAL). The monitor
 * separates them again with filters, so luma comes out a little soft, colour is smeared over several pixels
 * (it has a fraction of the bandwidth), fine luma detail at the subcarrier's frequency is taken for colour
 * (rainbow fringes on text and dithering: cross-colour), and colour left in the luma shows as fine dots that
 * crawl along coloured edges (dot crawl). Widths are in source pixels.
 */
export type CompositeOptions = {
  /** Luma blur (Gaussian sigma, source pixels). */
  lumaSigma: number;
  /** Chroma blur (Gaussian sigma, source pixels). */
  chromaSigma: number;
  /** Subcarrier period in source pixels (PAL 4.43 MHz over a 52 us line of 640 pixels: about 2.8). */
  subcarrier: number;
  /** Strength of colour left in the luma (dot crawl), 0..1. */
  crawl: number;
  /** Strength of fine luma detail decoded as colour (cross-colour), 0..1. */
  crossColour: number;
  /** Colour saturation after decoding (composite loses a little), default 1. */
  saturation?: number;
};

// Bondi iMac: 15" shadow-mask tube, 0.28 mm dot pitch, ~280 x 210 mm picture. Phosphors in a row sit
// 0.28/sqrt(3) = 0.162 mm apart; rows are 0.14 mm apart, each offset by half a triad.
export const IMAC_G3_CRT: CrtOptions = {
  mask: 'shadow', maskColumns: 1730, maskRows: 1460, maskStrength: 0.7,
  beamMin: 0.2, beamMax: 0.4, halation: 0.07, vignette: 0.18,
  // P22 phosphors: green and blue die away in well under a millisecond, but the red one (Y2O2S:Eu)
  // glows for a few ms, so over a 16.7 ms frame it leaves a faint warm trail behind moving bright areas.
  persistence: [0.17, 0.07, 0.04],
  warmUp: 10,
};

// Macintosh 128K: 9" black-and-white tube (512 x 342 on ~181 x 121 mm). One white phosphor, so no
// colour mask (maskStrength 0) and no fringing; sharp, fairly thin scanlines, a little glow around
// white, and corner falloff. The faceplate's curvature comes from the model's own glass.
export const MAC_128K_CRT: CrtOptions = {
  mask: 'aperture', maskColumns: 512, maskRows: 342, maskStrength: 0,
  beamMin: 0.36, beamMax: 0.52, halation: 0.1, vignette: 0.28,
  tint: [0.9, 0.96, 1],
};

// IBM 5151 monochrome display: 12" tube, P39 green phosphor (long persistence, so a soft glow), driven by
// the MDA at 720 x 350 (18.43 kHz). One phosphor: no mask. 350 lines on a ~4:3 face are fine, so the
// scanlines are only a gentle modulation; the tint is P39's yellow-green with a trace of tube grey
// in the black (the 'floor' is a faint level added before the tint).
export const IBM_5151_CRT: CrtOptions = {
  mask: 'aperture', maskColumns: 720, maskRows: 350, maskStrength: 0,
  beamMin: 0.42, beamMax: 0.62, halation: 0.16, vignette: 0.32,
  tint: [0.27, 1.5, 0.45], floor: 0.012,
};

// Compaq Color Monitor (with the Deskpro 386): 14" shadow-mask colour tube, ~0.31 mm dot pitch, ~245 x 184 mm
// picture, driven by the Compaq EGA at 640 x 350 (21.85 kHz). Phosphors in a row sit 0.31/sqrt(3) = 0.179 mm
// apart and rows 0.155 mm apart. 350 lines on the face leave visible but soft scanlines.
export const COMPAQ_COLOR_CRT: CrtOptions = {
  mask: 'shadow', maskColumns: 1370, maskRows: 1190, maskStrength: 0.6,
  beamMin: 0.32, beamMax: 0.52, halation: 0.08, vignette: 0.22,
};

// Sony PVM-1341 (with the PlayStation): 13" Trinitron, an aperture grille (vertical stripes) of ~0.25 mm pitch
// on a ~265 mm wide picture, about 1060 triads. The PlayStation draws 224/240 lines (448/480 interlaced), so the
// scanlines are clear but soft.
export const PVM_1341_CRT: CrtOptions = {
  mask: 'aperture', maskColumns: 3180, maskRows: 0, maskStrength: 0.5,
  beamMin: 0.3, beamMax: 0.5, halation: 0.08, vignette: 0.2,
};

// Panasonic 14" colour TV (with the Dreamcast): a consumer shadow-mask tube, ~0.6 mm dot pitch over a ~285 mm
// picture, so the mask is about as coarse as the 1702's and the scanlines show.
export const PANASONIC_TV_CRT: CrtOptions = {
  mask: 'shadow', maskColumns: 820, maskRows: 700, maskStrength: 0.45,
  beamMin: 0.35, beamMax: 0.55, halation: 0.1, vignette: 0.25,
};

// Commodore 1702 (with the Commodore 64): 13" shadow-mask colour TV-style monitor, coarse ~0.64 mm dot pitch, about
// 250 x 185 mm of picture. Phosphors in a row sit 0.64/sqrt(3) = 0.37 mm apart and rows 0.32 mm apart. The C64's
// 200 visible lines (plus border) leave clear scanlines.
export const COMMODORE_1702_CRT: CrtOptions = {
  mask: 'shadow', maskColumns: 676, maskRows: 578, maskStrength: 0.5,
  beamMin: 0.35, beamMax: 0.55, halation: 0.1, vignette: 0.25,
};

// Apple Monitor (with the Apple II): a 12" colour monitor, fairly fine shadow mask, ~0.43 mm pitch over a ~230 mm
// picture. The //e's 560 x 192 (doubled to 384 lines) picture leaves clear scanlines.
export const APPLE_MONITOR_CRT: CrtOptions = {
  mask: 'shadow', maskColumns: 760, maskRows: 600, maskStrength: 0.4,
  beamMin: 0.4, beamMax: 0.6, halation: 0.1, vignette: 0.25,
};

// Commodore PET 2001: its built-in 9" monochrome tube (about 190 x 140 mm of picture), a white phosphor with a
// bluish cast (VICE's 2001-blueish.vpl; here VICE draws white and the tint does it). One phosphor, so no mask.
// 200 text lines (plus border) on a small face: clear, fairly thick scanlines, some glow around the characters.
export const PET_2001_CRT: CrtOptions = {
  mask: 'aperture', maskColumns: 384, maskRows: 216, maskStrength: 0,
  beamMin: 0.4, beamMax: 0.6, halation: 0.12, vignette: 0.3,
  tint: [0.82, 0.9, 1.08], floor: 0.006,
};

// NeXT MegaPixel Display (with the NeXTcube): 17" monochrome tube, 1120 x 832 at 92 dpi on about 310 x 230 mm, a white
// phosphor with a slightly cool cast. One phosphor, so no mask. 832 lines on that face are fine: the scanlines are
// a faint modulation, with a little glow round white and gentle corner falloff.
// Its white is a blend of a blue and a yellow phosphor (P4-type): the blue dies away at once, the yellow lingers
// a little, so the pointer and moving windows leave a faint warm smear that fades in a few frames. A big mono
// tube takes a while to come up: about 12 s from dark, brightness first, focus last.
export const NEXT_MEGAPIXEL_CRT: CrtOptions = {
  mask: 'aperture', maskColumns: 1120, maskRows: 832, maskStrength: 0,
  beamMin: 0.42, beamMax: 0.6, halation: 0.06, vignette: 0.2,
  tint: [0.94, 0.97, 1.02], floor: 0.004,
  persistence: [0.12, 0.11, 0.04],
  warmUp: 12,
};

// The PVM-1341 fed composite video on its LINE A input (the Archimedes A3010's phono video lead): the same tube,
// with RISC OS's 640-pixel desktop going through PAL composite. Its luma is good for ~5 MHz (a little soft at
// 640 across), its chroma for ~1.3 MHz (colour smears over ~3 pixels), and the PVM's notch filter leaves some
// dot crawl and rainbow fringing on fine detail such as the desktop's text and dithered greys.
export const PVM_1341_COMPOSITE_CRT: CrtOptions = {
  ...PVM_1341_CRT,
  halation: 0.1,
  composite: { lumaSigma: 0.8, chromaSigma: 3.2, subcarrier: 2.8, crawl: 0.22, crossColour: 0.65, saturation: 0.9 },
};

export type CrtUniforms = ReturnType<typeof crtUniforms>;

export function crtUniforms(o: CrtOptions) {
  return {
    crtMaskCells: { value: new THREE.Vector2(o.maskColumns, o.maskRows) },
    crtMaskStrength: { value: o.maskStrength },
    crtBeam: { value: new THREE.Vector2(o.beamMin, o.beamMax) },
    crtHalation: { value: o.halation },
    crtVignette: { value: o.vignette },
    crtFloor: { value: o.floor ?? 0 },
    crtGain: { value: 1 },
    crtFocus: { value: 1 },
    crtTrail: { value: null as THREE.Texture | null },
    crtTint: { value: new THREE.Vector3(...(o.tint ?? [1, 1, 1])) },
    /** Seconds since start: moves the composite dot crawl. */
    crtTime: { value: 0 },
    /** Composite: luma sigma, chroma sigma, subcarrier period (source pixels). */
    crtComposite: { value: new THREE.Vector3(o.composite?.lumaSigma ?? 0, o.composite?.chromaSigma ?? 0, o.composite?.subcarrier ?? 2.8) },
    /** Composite: crawl, cross-colour, saturation. */
    crtComposite2: { value: new THREE.Vector3(o.composite?.crawl ?? 0, o.composite?.crossColour ?? 0, o.composite?.saturation ?? 1) },
  };
}

export function setCrtUniforms(u: CrtUniforms, o: Partial<CrtOptions>) {
  if (o.maskColumns !== undefined) u.crtMaskCells.value.x = o.maskColumns;
  if (o.maskRows !== undefined) u.crtMaskCells.value.y = o.maskRows;
  if (o.maskStrength !== undefined) u.crtMaskStrength.value = o.maskStrength;
  if (o.beamMin !== undefined) u.crtBeam.value.x = o.beamMin;
  if (o.beamMax !== undefined) u.crtBeam.value.y = o.beamMax;
  if (o.halation !== undefined) u.crtHalation.value = o.halation;
  if (o.vignette !== undefined) u.crtVignette.value = o.vignette;
  if (o.tint !== undefined) u.crtTint.value.set(...o.tint);
}

export const crtUniformsGlsl = /* glsl */ `
uniform vec2 crtMaskCells;
uniform float crtMaskStrength;
uniform vec2 crtBeam;
uniform float crtHalation;
uniform float crtVignette;
uniform vec3 crtTint;
uniform float crtFloor;
uniform float crtGain;    // brightness while warming up, 0..1
uniform float crtFocus;   // 0: soft and colourless .. 1: sharp, full colour
uniform sampler2D crtTrail;
uniform float crtTime;
uniform vec3 crtComposite;
uniform vec3 crtComposite2;
`;

// Replaces three's <map_fragment>. Colours are linear (the texture is sRGB-decoded), which is the
// space light from the phosphors adds up in.
export function crtMapFragmentGlsl(mask: CrtOptions['mask'], persist = false, composite = false) {
  /**
   * One source row through composite: encode to Y U V (gamma-encoded, as the signal is), blur luma and chroma
   * to their bandwidths, add the crosstalk the decoder leaves (both ride the subcarrier, whose phase steps on
   * each line and frame, so the patterns crawl), and decode. Thirteen texture reads along the row.
   */
  const compositeRow = (out: string, v: string) => /* glsl */ `
  vec3 ${out};
  {
    float ySum = 0.0, wY = 0.0, wC = 0.0, yMid = 0.0;
    vec2 cSum = vec2(0.0);
    for (int k = -6; k <= 6; k++) {
      float fk = float(k);
      vec3 s = pow(max(CRT_TEX(vec2(uv.x + fk / texSize.x, ${v})).rgb, 0.0), vec3(1.0 / 2.2));
      float Y = dot(s, vec3(0.299, 0.587, 0.114));
      vec2 C = vec2(dot(s, vec3(-0.147, -0.289, 0.436)), dot(s, vec3(0.615, -0.515, -0.100)));
      float gY = exp(-0.5 * fk * fk / (crtComposite.x * crtComposite.x));
      float gC = exp(-0.5 * fk * fk / (crtComposite.y * crtComposite.y));
      ySum += Y * gY; wY += gY; cSum += C * gC; wC += gC;
      if (k == 0) yMid = Y;
    }
    float Y = ySum / wY;
    vec2 C = cSum / wC;
    // Subcarrier phase here: along the line, a quarter turn per line (PAL), and onwards each frame.
    float rowN = floor(${v} * texSize.y);
    float th = 2.0 * CRT_PI * (uv.x * texSize.x / crtComposite.z) + rowN * 0.5 * CRT_PI + floor(crtTime * 25.0) * 0.5 * CRT_PI;
    vec2 carrier = vec2(cos(th), sin(th));
    Y += crtComposite2.x * dot(C, carrier);                    // dot crawl
    C += crtComposite2.y * (yMid - Y) * carrier;               // cross-colour
    C *= crtComposite2.z;
    vec3 rgb = vec3(Y + 1.140 * C.y, Y - 0.395 * C.x - 0.581 * C.y, Y + 2.032 * C.x);
    ${out} = pow(clamp(rgb, 0.0, 1.0), vec3(2.2));
  }`;
  return /* glsl */ `
#ifdef USE_MAP
  // With persistence the picture comes from the trail texture (the source with the afterglow added).
  #define CRT_TEX(p) texture2D(${persist ? 'crtTrail' : 'map'}, p)
  #define CRT_PI 3.14159265
  // Amplitude left of a cosine of 'f' cycles per pixel after a Gaussian pixel filter
  // (sigma = 0.45 px: exp(-2 pi^2 sigma^2 f^2); about 0.45 at the Nyquist limit, so no moire).
  #define CRT_DAMP(f) exp(-4.0 * dot(f, f))

  vec2 texSize = vec2(textureSize(map, 0));
  vec2 uv = vMapUv;

  // --- Scanlines: the two nearest source rows, each drawn as a Gaussian beam --------------------
  float y = uv.y * texSize.y - 0.5;          // in rows, 0 at the centre of the first row
  float row0 = floor(y);
  float d = y - row0;                        // distance below row0's centre
  ${composite ? compositeRow('c0', '(row0 + 0.5) / texSize.y') + compositeRow('c1', '(row0 + 1.5) / texSize.y') : /* glsl */ `
  vec3 c0 = CRT_TEX(vec2(uv.x, (row0 + 0.5) / texSize.y)).rgb;
  vec3 c1 = CRT_TEX(vec2(uv.x, (row0 + 1.5) / texSize.y)).rgb;`}

  // Pixel footprint in rows. The beam is convolved with the pixel filter (variances add), so
  // scanlines blur out exactly as fast as the screen can no longer show them.
  float rowsPerPx = length(vec2(dFdx(y), dFdy(y)));
  float sigPx = 0.4 * rowsPerPx;
  // Brighter beams are wider (spot bloom): bright areas close their scanline gaps, as on a real tube.
  vec3 s0 = sqrt(pow(mix(vec3(crtBeam.x), vec3(crtBeam.y), sqrt(c0)), vec3(2.0)) + sigPx * sigPx);
  vec3 s1 = sqrt(pow(mix(vec3(crtBeam.x), vec3(crtBeam.y), sqrt(c1)), vec3(2.0)) + sigPx * sigPx);
  // Each beam carries the row's average brightness: peak = colour / (sigma * sqrt(2 pi)).
  vec3 scan = c0 * exp(-0.5 * d * d / (s0 * s0)) / (s0 * 2.5066)
            + c1 * exp(-0.5 * (1.0 - d) * (1.0 - d) / (s1 * s1)) / (s1 * 2.5066);
  // Once the beams are much wider than a row, two rows no longer sum to the right level: hand over
  // to plain interpolation.
  scan = mix(scan, mix(c0, c1, d), smoothstep(0.35, 0.7, sigPx));

  // --- Halation: light scattered in the faceplate glass around bright areas --------------------
  vec2 h = 2.5 / texSize;
  vec3 glow = CRT_TEX(uv + vec2(h.x, h.y)).rgb + CRT_TEX(uv + vec2(-h.x, h.y)).rgb
            + CRT_TEX(uv + vec2(h.x, -h.y)).rgb + CRT_TEX(uv + vec2(-h.x, -h.y)).rgb;
  vec3 col = scan + crtHalation * 0.25 * glow;

  // --- Warming up: a cold tube is dim, defocused and washed of colour until it settles ---------------
  if (crtFocus < 1.0) {
    float soft = (1.0 - crtFocus) * (1.0 - crtFocus);
    vec2 b = (1.0 + 14.0 * soft) / texSize;
    vec3 bl = (CRT_TEX(uv + vec2(b.x, 0.0)).rgb + CRT_TEX(uv - vec2(b.x, 0.0)).rgb + CRT_TEX(uv + vec2(0.0, b.y)).rgb
             + CRT_TEX(uv - vec2(0.0, b.y)).rgb + CRT_TEX(uv + b).rgb + CRT_TEX(uv - b).rgb
             + CRT_TEX(uv + vec2(b.x, -b.y)).rgb + CRT_TEX(uv + vec2(-b.x, b.y)).rgb) * 0.125;
    col = mix(col, bl, clamp(soft * 1.6, 0.0, 1.0));
    float lum = dot(col, vec3(0.299, 0.587, 0.114));
    col = mix(vec3(lum) * vec3(0.8, 0.92, 1.0), col, smoothstep(0.15, 0.95, crtFocus));
  }

  // --- Phosphor mask: a sum of cosines with mean 1, each damped by its frequency per pixel ------
  vec2 cell = uv * crtMaskCells;             // x: phosphor columns, y: dot rows
  vec2 cellPerPxX = vec2(dFdx(cell.x), dFdy(cell.x));
  vec2 cellPerPxY = vec2(dFdx(cell.y), dFdy(cell.y));
  float wx = length(cellPerPxX), wy = length(cellPerPxY);
  vec3 phase = 2.0 * CRT_PI * (cell.x / 3.0 - vec3(0.0, 1.0, 2.0) / 3.0);   // R, G, B columns
  ${mask === 'shadow' ? /* glsl */ `
  // Delta triads: the colour triplet flips by half a triad on alternate rows (cos(pi y)), and a
  // second term darkens the gaps between dot rows.
  float aTri = crtMaskStrength * CRT_DAMP(vec2(wx / 3.0, wy * 0.5));
  float aGap = 0.5 * crtMaskStrength * CRT_DAMP(vec2(0.0, wy));
  vec3 maskRgb = (1.0 + aTri * cos(phase) * cos(CRT_PI * cell.y)) * (1.0 + aGap * cos(2.0 * CRT_PI * cell.y));
  ` : /* glsl */ `
  float aTri = crtMaskStrength * CRT_DAMP(vec2(wx / 3.0, 0.0));
  vec3 maskRgb = 1.0 + aTri * cos(phase);
  `}
  col *= maskRgb;

  // --- Corner falloff ----------------------------------------------------------------------------
  vec2 q = uv * 2.0 - 1.0;
  col *= 1.0 - crtVignette * pow(dot(q, q) * 0.5, 1.5);

  diffuseColor.rgb *= (max(col, 0.0) + crtFloor * (1.0 - 0.6 * pow(dot(q, q) * 0.5, 1.5))) * crtTint * crtGain;
#endif
`;
}
