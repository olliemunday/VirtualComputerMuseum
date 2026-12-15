// Soft shadows (Graphics > Shadows > Soft): percentage-closer soft shadows (PCSS) for the lamp. Sharp where an
// object touches the table, softer the further the shadow falls from what casts it, as under a real lamp with a
// bulb of some size. three.js's soft PCF blurs every shadow edge by the same amount instead.
//
// How: three.js's plain PCF branch of getShadow() (used with renderer.shadowMap.type = PCFShadowMap, which nothing
// else here uses) is replaced at start-up with a blocker search and a variable-size filter. Choosing Soft switches
// the renderer to PCFShadowMap, so every material gets a program with this branch; the other levels keep
// PCFSoftShadowMap and three.js's own code.
//
// The lamp (a spot light) is the shadow caster this is for (others set shadow.radius 0, see pcssShadow). Its shadow camera is a perspective one, near 0.5 m, far 6 m and the
// cone's half angle 0.36 rad (main.ts: KEY_*, key.shadow.camera); far and the light's size scale per machine by machine.light.scale,
// which main.ts passes in key.shadow.radius (otherwise unused by this branch).

import * as THREE from 'three';

/** The lamp's shadow camera, at scale 1 (main.ts). */
const NEAR = 0.5, FAR = 6.0, HALF_ANGLE = 0.36;
/** Radius of the lamp's glowing part, metres at scale 1: the bigger, the softer the shadows far from their casters. */
const LIGHT_RADIUS = 0.07;

const PCSS_GLSL = /* glsl */`
#define PCSS_BLOCKER_SAMPLES 8
#define PCSS_FILTER_SAMPLES 16
vec2 pcssDisk( int i, int n, float spin ) {
  float r = sqrt( ( float( i ) + 0.5 ) / float( n ) );
  float a = float( i ) * 2.39996323 + spin;   // golden angle
  return vec2( cos( a ), sin( a ) ) * r;
}
// Distance from the lamp of a shadow-map depth (perspective, 0..1).
float pcssDist( float d, float near, float far ) { return near * far / ( far - d * ( far - near ) ); }
float pcssShadow( sampler2D shadowMap, vec2 shadowMapSize, float scale, vec4 c ) {
  // Other shadow-casting lights (the TV light's spots, tv-light.ts) set radius 0: a plain small soft filter.
  if ( scale <= 0.0 ) {
    float lit = 0.0;
    for ( int i = 0; i < 12; i ++ ) lit += texture2DCompare( shadowMap, c.xy + pcssDisk( i, 12, 0.0 ) * 1.5 / shadowMapSize, c.z );
    return lit / 12.0;
  }
  float near = ${NEAR.toFixed(3)}, far = ${FAR.toFixed(3)} * scale, R = ${LIGHT_RADIUS.toFixed(4)} * scale;   // near stays 0.5 (main.ts scales only far)
  float tanHalf = ${Math.tan(HALF_ANGLE).toFixed(5)};
  float zR = pcssDist( c.z, near, far );
  float spin = 6.2831853 * fract( 52.9829189 * fract( dot( gl_FragCoord.xy, vec2( 0.06711056, 0.00583715 ) ) ) );
  vec2 texel = 1.0 / shadowMapSize;
  // Blocker search: the part of the map where anything between here and the lamp's disc could be, down to blockers
  // half way to the lamp (closer ones are found only near the middle).
  float zMin = max( near, 0.5 * zR );
  float searchUv = clamp( R * ( zR - zMin ) / ( zR * zMin * 2.0 * tanHalf ), 2.0 * texel.x, 0.04 );
  float blockers = 0.0, zSum = 0.0;
  for ( int i = 0; i < PCSS_BLOCKER_SAMPLES; i ++ ) {
    float d = unpackRGBAToDepth( texture2D( shadowMap, c.xy + pcssDisk( i, PCSS_BLOCKER_SAMPLES, spin ) * searchUv ) );
    if ( d < c.z ) { blockers += 1.0; zSum += pcssDist( d, near, far ); }
  }
  if ( blockers == 0.0 ) return 1.0;   // nothing near: fully lit (most pixels stop here)
  // All of the search area blocked: the (never larger) filter area would be too, so fully shadowed.
  if ( blockers == float( PCSS_BLOCKER_SAMPLES ) ) return 0.0;
  float zB = zSum / blockers;
  // Penumbra on the receiver, in map units here: grows with the gap between blocker and receiver.
  float filterUv = clamp( R * ( zR - zB ) / zB / ( 2.0 * zR * tanHalf ), 1.5 * texel.x, 0.03 );
  float lit = 0.0;
  for ( int i = 0; i < PCSS_FILTER_SAMPLES; i ++ ) {
    lit += texture2DCompare( shadowMap, c.xy + pcssDisk( i, PCSS_FILTER_SAMPLES, spin + 1.3 ) * filterUv, c.z );
  }
  return lit / float( PCSS_FILTER_SAMPLES );
}
`;

let installed = false;

/** Patch three.js's shadow chunk (once, before anything compiles). */
export function installSoftShadows() {
  if (installed) return;
  installed = true;
  let chunk = THREE.ShaderChunk.shadowmap_pars_fragment;
  const branch = '#if defined( SHADOWMAP_TYPE_PCF )\n';
  const fn = 'float getShadow(';
  if (chunk.split(branch).length !== 2 || !chunk.includes(fn)) {
    console.warn('soft-shadows: three.js shadow chunk not as expected; Soft shadows fall back to plain PCF');
    return;
  }
  chunk = chunk.replace(fn, PCSS_GLSL + fn);
  // In getShadow: the PCF branch returns the PCSS result; its own 17-tap code is skipped (#elif 0).
  chunk = chunk.replace(branch, `${branch}\t\t\tshadow = pcssShadow( shadowMap, shadowMapSize, shadowRadius, shadowCoord );\n\t\t#elif 0\n`);
  THREE.ShaderChunk.shadowmap_pars_fragment = chunk;
}
