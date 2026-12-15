// The light a lit TV throws on the room, built so that it costs little per pixel and still follows the picture:
//
//  - ONE rectangular area light the size of the tube, whose colour is read from the picture itself. The area light's
//    shader (patched below) finds where the picture's light reaches each surface from and reads a small, blurred
//    copy of the screen there (screen.ts updateScreenLightMap, drawn on the GPU every frame): blue sky over a
//    dark road lights the ceiling blue and the desk dark, a flash on the left lights the left side first, and a
//    polished surface mirrors the screen, sharply when it is close and smeared when it is rough or far.
//  - Shadows by a few "visibility" spots on the tube's face (they light nothing): the share of them that see a
//    point is how much of the tube it sees, so the console, cables and bezel throw soft shadows, sharp where they
//    touch and soft further off. The shadow maps are drawn only when the scene changes (main.ts).
//  - The bounce off the walls and ceiling: one light probe (spherical harmonics, no per-pixel lights) tinted by
//    the picture's average colour.
//
// Brightness is linear: the picture's own light times one constant. While the room is lit fully (strength 0) the
// whole rig is out of the scene, so it costs nothing then. Bringing it in or out needs other shaders: main.ts
// builds those when the machine is set up (`warm`), so the switch does not stall.
import * as THREE from 'three';
import { RectAreaLightUniformsLib } from 'three/examples/jsm/lights/RectAreaLightUniformsLib.js';
import { sampleScreenGrid, updateScreenLightMap } from './screen';

export type TvLight = {
  /** Call every frame; `strength` is 0 (the room is bright: the rig is out of the scene) to 1 (lights off). */
  update(dt: number, strength: number): void;
  /** Build the shaders that see the rig ahead of time (each material keeps both programs), so dimming the room
   *  later does not stall on a recompile: compile in the background, then draw one frame with the rig
   *  in (the shadow and light-map passes have shaders of their own). Does nothing while the rig is in. */
  warm(camera: THREE.Camera): Promise<void>;
  dispose(): void;
};

/** Radiance of a full-white picture, in the units of the lamp (a 12 cd spot ~2 m away): ~1 lux at 0.8 m. */
export const TV_RADIANCE = 14;
/** Radiance of the room's bounce light, as a share of the picture's average light. */
const BOUNCE = 0.06;
const SHADOW_SPOTS: [number, number][] = [[-0.32, 0.3], [0.32, 0.3], [0, -0.34]];   // on the face, share of width, height
const SPOT_TAG = 1000;            // a visibility spot is told apart in the shader by this decay
const SAMPLE_MS = 100;

// ---- Shader patches ------------------------------------------------------------------------------------
// three.js shades a RectAreaLight as a flat colour. These changes make it read the picture instead (tvLtc), and
// scale it by the visibility spots' shadows (tvVisGlobal). They run once, before the first shader is compiled.
const TVLTC = /* glsl */ `
// The LTC area light (LTC_Evaluate) with the colour of the picture where its light comes from. Everything here is
// in the space the LTC transform makes: the mean direction of the light (the form factor's vector) meets the
// light's plane at the point the picture is read; the blur grows with the distance to the light over its size,
// and with the roughness of a reflection.
vec3 tvLtc( const in vec3 N, const in vec3 V, const in vec3 P, const in mat3 mInv, const in vec3 rectCoords[ 4 ], const in float spread ) {
	vec3 v1 = rectCoords[ 1 ] - rectCoords[ 0 ];
	vec3 v2 = rectCoords[ 3 ] - rectCoords[ 0 ];
	vec3 lightNormal = cross( v1, v2 );
	if ( dot( lightNormal, P - rectCoords[ 0 ] ) < 0.0 ) return vec3( 0.0 );
	vec3 T1 = normalize( V - N * dot( V, N ) );
	vec3 T2 = - cross( N, T1 );
	mat3 mat = mInv * transposeMat3( mat3( T1, T2, N ) );
	vec3 c0 = mat * ( rectCoords[ 0 ] - P );
	vec3 c1 = mat * ( rectCoords[ 1 ] - P );
	vec3 c2 = mat * ( rectCoords[ 2 ] - P );
	vec3 c3 = mat * ( rectCoords[ 3 ] - P );
	vec3 vff = LTC_EdgeVectorFormFactor( normalize( c0 ), normalize( c1 ) )
		+ LTC_EdgeVectorFormFactor( normalize( c1 ), normalize( c2 ) )
		+ LTC_EdgeVectorFormFactor( normalize( c2 ), normalize( c3 ) )
		+ LTC_EdgeVectorFormFactor( normalize( c3 ), normalize( c0 ) );
	float result = LTC_ClippedSphereFormFactor( vff );
	if ( result <= 0.0 ) return vec3( 0.0 );
	// Where the mean direction meets the light's plane, as coordinates (a, b) along its edges c0->c1 and c0->c3.
	vec3 dir = normalize( vff );
	vec3 e1 = c1 - c0;
	vec3 e3 = c3 - c0;
	vec3 pn = cross( e1, e3 );
	float den = dot( pn, dir );
	den = abs( den ) < 1e-6 ? 1e-6 : den;
	vec3 d = dir * ( dot( pn, c0 ) / den ) - c0;
	float g11 = dot( e1, e1 ), g12 = dot( e1, e3 ), g22 = dot( e3, e3 );
	float b1 = dot( d, e1 ), b2 = dot( d, e3 );
	float det = max( g11 * g22 - g12 * g12, 1e-12 );
	vec2 ab = vec2( b1 * g22 - b2 * g12, b2 * g11 - b1 * g12 ) / det;
	// a runs left to right across the face, b bottom to top; the picture's v runs top to bottom.
	vec2 uv = clamp( vec2( ab.x, 1.0 - ab.y ), 0.0, 1.0 );
	float res = float( textureSize( tvLightMap, 0 ).x );
	float planeDist = abs( dot( P - rectCoords[ 0 ], normalize( lightNormal ) ) );
	float footprint = res * spread * planeDist / max( length( v1 ), length( v2 ) );
	float lod = clamp( log2( max( footprint, 1.0 ) ), 0.0, log2( res ) );
	return result * textureLod( tvLightMap, uv, lod ).rgb;
}
`;

let patched = false;
function patchShaders() {
  if (patched) return;
  patched = true;
  const chunks = THREE.ShaderChunk as unknown as Record<string, string>;
  const sub = (name: string, find: string | RegExp, replace: string) => {
    const before = chunks[name];
    const after = before.replace(find, replace);
    if (after === before) console.warn(`tv-light: shader chunk ${name} did not match; the TV light is flat`, find);
    chunks[name] = after;
  };
  sub('lights_pars_begin', 'uniform sampler2D ltc_2;', 'uniform sampler2D ltc_2;\n\tuniform sampler2D tvLightMap;');
  chunks.lights_pars_begin += '\nfloat tvVisGlobal = 1.0;\n';   // the share of the tube a point sees (set per fragment below)
  sub('lights_physical_pars_fragment', '#if NUM_RECT_AREA_LIGHTS > 0\n\tvoid RE_Direct_RectArea_Physical', `#if NUM_RECT_AREA_LIGHTS > 0\n${TVLTC}\n\tvoid RE_Direct_RectArea_Physical`);
  sub('lights_physical_pars_fragment', 'lightColor * fresnel * LTC_Evaluate( normal, viewDir, position, mInv, rectCoords )',
    'lightColor * fresnel * tvLtc( normal, viewDir, position, mInv, rectCoords, max( roughness, 0.03 ) ) * tvVisGlobal');
  sub('lights_physical_pars_fragment', 'lightColor * material.diffuseColor * LTC_Evaluate( normal, viewDir, position, mat3( 1.0 ), rectCoords )',
    'lightColor * material.diffuseColor * tvLtc( normal, viewDir, position, mat3( 1.0 ), rectCoords, 1.0 ) * tvVisGlobal');
  sub('lights_fragment_begin', 'IncidentLight directLight;', 'IncidentLight directLight;\n\tfloat tvVisSum = 0.0;\n\tfloat tvVisN = 0.0;');
  // A visibility spot adds its shadow to the tally and lights nothing (and skips the lighting maths).
  sub('lights_fragment_begin', 'spotLightShadow = spotLightShadows[ i ];',
    `spotLightShadow = spotLightShadows[ i ];
		if ( spotLight.decay > ${SPOT_TAG}.0 ) {
			tvVisSum += receiveShadow ? getShadow( spotShadowMap[ i ], spotLightShadow.shadowMapSize, spotLightShadow.shadowIntensity, spotLightShadow.shadowBias, spotLightShadow.shadowRadius, vSpotLightCoord[ i ] ) : 1.0;
			tvVisN += 1.0;
			directLight.color = vec3( 0.0 );
			directLight.visible = false;
		}`);
  sub('lights_fragment_begin', /(vSpotLightCoord\[ i \] \) : 1\.0;\s*#endif\s*)(RE_Direct\([^;]*\);)/, '$1if ( directLight.visible ) $2');
  sub('lights_fragment_begin', 'RectAreaLight rectAreaLight;', 'RectAreaLight rectAreaLight;\n\ttvVisGlobal = tvVisN > 0.0 ? tvVisSum / tvVisN : 1.0;');
}
patchShaders();

// ---- The rig -------------------------------------------------------------------------------------------
let areaLightsReady = false;

/**
 * `screen`: the picture mesh; `normal`: the way it faces, in its own coordinates (Machine.screenNormal). Works for a
 * stand-alone TV and for a built-in tube alike (the iMac G3); the picture is taken to stand upright.
 */
export function initTvLight(renderer: THREE.WebGLRenderer, scene: THREE.Scene, screen: THREE.Object3D, normal: [number, number, number]): TvLight {
  if (!areaLightsReady) { RectAreaLightUniformsLib.init(); areaLightsReady = true; }
  screen.updateWorldMatrix(true, true);
  const box = new THREE.Box3().setFromObject(screen);
  const centre = box.getCenter(new THREE.Vector3());
  const front = new THREE.Vector3(...normal).transformDirection(screen.matrixWorld);
  const right = new THREE.Vector3().crossVectors(THREE.Object3D.DEFAULT_UP, front).normalize();   // front +z: +x
  const up = new THREE.Vector3().crossVectors(front, right).normalize();
  // The face's width and height along those: the box's corners projected on them.
  let width = 0, height = 0;
  for (let i = 0; i < 8; i++) {
    const d = new THREE.Vector3(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).sub(centre);
    width = Math.max(width, Math.abs(d.dot(right)) * 2); height = Math.max(height, Math.abs(d.dot(up)) * 2);
  }
  // The rig stands in the screen's own frame (x right, y up, z out of the face) and follows it each frame: the
  // iMac G4's screen tilts and swings on its arm.
  const localCentre = screen.worldToLocal(centre.clone());
  const group = new THREE.Group();
  group.matrixAutoUpdate = false;
  const basis = new THREE.Matrix4();
  const place = () => {
    screen.updateWorldMatrix(true, false);
    const c = screen.localToWorld(localCentre.clone());
    front.set(...normal).transformDirection(screen.matrixWorld);
    right.crossVectors(THREE.Object3D.DEFAULT_UP, front).normalize();
    up.crossVectors(front, right).normalize();
    group.matrix.copy(basis.makeBasis(right, up, front).setPosition(c));
    group.matrixWorldNeedsUpdate = true;
  };

  // The picture's light: white at full radiance; its colour comes from the picture (the shader patch above).
  // The light faces along its own -z, so +halfWidth is the viewer's left (a runs left to right in the shader).
  const area = new THREE.RectAreaLight(0xffffff, 0, width * 0.98, height * 0.98);
  area.position.set(0, 0, 0.004);
  area.rotation.y = Math.PI;   // faces local +z
  group.add(area);

  const spots: THREE.SpotLight[] = SHADOW_SPOTS.map(([x, y]) => {
    const s = new THREE.SpotLight(0xffffff, 1e-4, 0, 1.2, 0, SPOT_TAG + 1);
    s.position.set(x * width, y * height, 0.04);
    s.target.position.set(x * width, y * height, 1.04);
    s.castShadow = true;
    s.shadow.mapSize.set(512, 512);
    s.shadow.camera.near = 0.02;
    s.shadow.camera.far = 4;
    s.shadow.bias = -0.0004;
    s.shadow.normalBias = 0.015;
    s.shadow.radius = 0;   // tells the Soft shadows shader this is not the lamp (soft-shadows.ts)
    group.add(s, s.target);
    return s;
  });

  const probe = new THREE.LightProbe();
  group.add(probe);

  const sample = [new THREE.Color()];
  const mean = new THREE.Color();
  let sampled = -1e9, inScene = false;
  const sh = probe.sh.coefficients;

  return {
    update(dt, strength) {
      const lit = strength > 0;
      if (lit !== inScene) {   // out of the scene while the room is lit: no per-pixel cost at all
        inScene = lit;
        if (lit) scene.add(group); else scene.remove(group);
        onShadowDirty?.();
      }
      if (lit) place();
      if (!lit) { (renderer as unknown as { tvLightMap: THREE.Texture | null }).tvLightMap = null; return; }
      (renderer as unknown as { tvLightMap: THREE.Texture | null }).tvLightMap = updateScreenLightMap();
      area.intensity = TV_RADIANCE * strength;
      // The room's bounce: the average colour, as a hemisphere of light from the TV's side (spherical harmonics:
      // the constant term and the three first-order terms along the TV's front).
      const now = performance.now();
      if (now - sampled >= SAMPLE_MS) { sampled = now; sampleScreenGrid(1, 1, sample); }
      mean.lerp(sample[0], 1 - Math.exp(-dt * 12));
      const L = BOUNCE * TV_RADIANCE * strength;
      const c0 = 1.7725 * L, c1 = 1.5354 * L;   // the hemisphere's projection on Y00 and Y1m
      sh[0].set(mean.r * c0, mean.g * c0, mean.b * c0);
      // coefficients 1, 2, 3 are the y, z and x directions
      for (const [i, v] of [[1, front.y], [2, front.z], [3, front.x]] as const) sh[i].set(mean.r * c1 * v, mean.g * c1 * v, mean.b * c1 * v);
    },
    async warm(camera) {
      if (inScene) return;
      scene.add(group); place();
      const compiled = renderer.compileAsync(scene, camera);   // (its compile() runs now, with the rig in)
      scene.remove(group);
      await compiled;
      if (inScene) return;
      // Drawn to the canvas itself: a render target would build other (linear-output) programs. The rig's lights
      // are at zero (it has not been used yet), so this frame looks like any other.
      const r = renderer as unknown as { tvLightMap: THREE.Texture | null };
      scene.add(group); place();
      try {
        r.tvLightMap = updateScreenLightMap();
        renderer.shadowMap.needsUpdate = true;
        renderer.render(scene, camera);
      } finally {
        r.tvLightMap = null;
        scene.remove(group);
        onShadowDirty?.();
      }
    },
    dispose() {
      if (inScene) scene.remove(group);
      inScene = false;
      (renderer as unknown as { tvLightMap: THREE.Texture | null }).tvLightMap = null;
      spots.forEach((s) => s.dispose()); area.dispose();
    },
  };
}

let onShadowDirty: (() => void) | undefined;
/** main.ts: how to ask for the shadow maps to be drawn again (the rig has just entered or left the scene). */
export function onTvLightShadowDirty(fn: () => void) { onShadowDirty = fn; }
