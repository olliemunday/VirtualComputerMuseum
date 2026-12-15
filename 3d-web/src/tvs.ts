// The stand-alone displays a machine plugs into: a TV or monitor that is its own model. A machine only chooses
// one (tvFields) and how its picture arrives (RGB or composite); the display's own tube settings (CRT mask,
// scanlines, glow), its screen mesh, black border and picture shape come from here, so every machine on the
// same TV looks the same. Machines with a built-in display (iMacs, the Mac 128K, the PET...) keep their own
// `crt` in machines.ts: they only ever show on that one tube.
//
// To add one: the model in public/ (metres standing on y = 0, front towards +z, or give `scale`), the mesh the
// picture is drawn on, and its settings, as below. A machine uses it with `...tvFields('<id>')`.
import type { Machine } from './machines';
import { DELL_M780_CRT, ELONEX_CRT, PANASONIC_TV_CRT, PVM_1341_COMPOSITE_CRT, PVM_1341_CRT, type CrtOptions } from './crt';
import type { TvPowerSpec } from './tv-power';

/** How the machine's picture reaches the display. */
export type VideoInput = 'rgb' | 'composite';

export type TvDisplay = {
  id: string;
  /** Name in the Custom PC setup panel. */
  name: string;
  /** One line under the name in that panel. */
  note: string;
  monitor: { model: string; /** Model units -> metres, when the model is not in metres. */ scale?: number };
  /** Space between machine and display by default, metres. */
  gap: number;
  screenMesh: string;
  screenNormal: Machine['screenNormal'];
  /** Black border inside the screen mesh. */
  screenInset: number;
  /** The tube, for a clean RGB picture; none for a display drawn plain. */
  crt?: CrtOptions;
  /** The tube again with its composite decoder, for machines that feed it composite video. */
  compositeCrt?: CrtOptions;
  screenOptions?: Machine['screenOptions'];
  /** Its power button (and LED): the TV starts off until the button is pressed (tv-power.ts). None: always on. */
  power?: Omit<TvPowerSpec, 'osd'>;
  /** The input label it shows on coming on, by how the picture arrives (composite falls back to the RGB one). */
  osd?: { rgb: string; composite?: string };
};

// The 'Display' mesh of the PVM and the Panasonic has UVs turned a quarter turn (u runs bottom to top), so the
// picture is projected from the mesh's own x (right) and -y (down) instead, at the 4:3 of a TV picture.
const TUBE_4_3: NonNullable<Machine['screenOptions']> = { aspect: 4 / 3, project: { right: [1, 0, 0], down: [0, -1, 0] } };

export const TVS: TvDisplay[] = [
  {
    id: 'elonex', name: 'Elonex CRT', note: '14-inch SVGA monitor',
    monitor: { model: 'elonex-monitor.glb' }, gap: 0.08,
    screenMesh: 'Display', screenNormal: [0, 0, 1], screenInset: 0.03,
    crt: ELONEX_CRT,
  },
  {
    id: 'dell-m780', name: 'Dell M780', note: '17-inch SVGA monitor',
    monitor: { model: 'dell-m780.glb' }, gap: 0.08,
    screenMesh: 'Display', screenNormal: [0, 0, 1], screenInset: 0.03,
    crt: DELL_M780_CRT,
  },
  {
    // A 15" TFT (2002-03): no tube, so no CRT look. The panel is 1024 x 768 and its scaler stretches every mode to
    // fill it, so lower resolutions come out soft and the pixel grid shows up close. CCFL backlight: blacks a bit grey.
    id: 'lcd-display-1', name: 'Arvent LX-15T', note: '15-inch XGA LCD monitor',
    monitor: { model: 'lcd-display-1.glb' }, gap: 0.08,
    screenMesh: 'Display', screenNormal: [0, 0, 1], screenInset: 0,
    screenOptions: { panel: { pixels: [1024, 768], black: 0.012 } },
  },
  {
    id: 'panasonic', name: 'Panasonic CRT TV', note: 'Living-room television',
    monitor: { model: 'panasonic-crt-1.glb', scale: 0.01 }, gap: 0.06,
    screenMesh: 'Display', screenNormal: [0, 0, 1], screenInset: 0.03,
    crt: PANASONIC_TV_CRT, screenOptions: TUBE_4_3,
    power: { button: 'Power Button', inward: [0, 0, -1], depth: 0.002 },   // no LED in the model
    osd: { rgb: 'AV 1' },
  },
  {
    id: 'sony-pvm-1341', name: 'Sony Trinitron PVM-1341', note: '13-inch broadcast monitor',
    monitor: { model: 'sony-trinitron-pvm-1341.glb' }, gap: 0.05,
    screenMesh: 'Display', screenNormal: [0, 0, 1], screenInset: 0.03,
    crt: PVM_1341_CRT, compositeCrt: PVM_1341_COMPOSITE_CRT, screenOptions: TUBE_4_3,
    power: { button: 'Power Button', led: 'Power LED', inward: [0, 0, -1], depth: 0.002 },
    osd: { rgb: 'RGB', composite: 'LINE A' },
  },
];

export const findTv = (id: string | null | undefined): TvDisplay | undefined => TVS.find((t) => t.id === id);

/** What a machine says about where its display stands and how the picture reaches it. */
export type TvPlacement = {
  /** Space between machine and display, metres (the display's own default if left out). */
  gap?: number;
  /** Stand it behind the machine (centred) instead of to its left; `gap` is then front to back. */
  behind?: boolean;
  place?: NonNullable<Machine['monitor']>['place'];
  /** Default 'rgb'. A display without a composite decoder shows composite as RGB. */
  input?: VideoInput;
  /** Black border, if this machine's picture needs more than the display's (its edges would meet the bezel). */
  inset?: number;
  /** Replaces the display's picture settings (e.g. a 16:9 picture on the TV). */
  screenOptions?: Machine['screenOptions'];
};

export type TvFields = Pick<Machine, 'screenMesh' | 'screenOn' | 'screenNormal' | 'screenInset' | 'crt' | 'screenOptions' | 'monitor' | 'tvPower' | 'screenLight'>;

/** The machine fields that put display `id` beside a machine: spread them into the machine's entry. */
export function tvFields(id: string, p: TvPlacement = {}): TvFields {
  const t = findTv(id);
  if (!t) throw new Error(`Unknown TV display "${id}"`);
  const screenOptions = p.screenOptions ?? t.screenOptions;
  const crt = (p.input === 'composite' ? t.compositeCrt : undefined) ?? t.crt;
  const osd = (p.input === 'composite' && t.osd?.composite) || t.osd?.rgb;
  return {
    screenMesh: t.screenMesh,
    screenOn: 'monitor',
    screenLight: true,   // its picture lights the room when dark (tv-light.ts)
    screenNormal: t.screenNormal,
    screenInset: p.inset ?? t.screenInset,
    ...(crt && { crt }),
    ...(screenOptions && { screenOptions }),
    ...(t.power && { tvPower: { ...t.power, ...(osd && { osd }) } }),
    monitor: {
      ...t.monitor, gap: p.gap ?? t.gap,
      ...(p.behind && { behind: true }), ...(p.place && { place: p.place }),
    },
  };
}
