// The Macs this page can show: the 3D model, the parts of it the page drives, and the VM it runs.
// The page opens on ?machine=<id> (default: the first); the switcher (switcher.ts) changes it in place.
// The order here is the order in the switcher.
import type { SlideDriveSpec } from './slide-drive';
import type { SlotPart } from './media/drive-parts';
import type { HingedLidSpec } from './hinged-lid';
import type { CaseCoverSpec } from './case-cover';
import type { TourSpec } from './tour';
import { ENIAC_TOUR } from './eniac-tour';
import { IMAC_G3_OS9, IMAC_G4_OSX, MAC_128K_SYSTEM1, PC_DESKPRO386, PC_IBM5150, PS1_OPENBIOS, PSP_HOMEBREW, DREAMCAST_TEST, DREAMCAST_BIOS, DREAMCAST_SA2, C64_BASIC, PET_2001_BASIC, APPLE_II, ALTO_BRAVOX, NEXT_CUBE_NEXTSTEP, A3010_RISCOS311, BBC_MICRO_MODEL_B, TRS80_MODEL_I, SGI_INDIGO2, NES_GAME, type VmDefinition } from './vms';
import { IMAC_G3_CRT, MAC_128K_CRT, IBM_5151_CRT, COMPAQ_COLOR_CRT, COMMODORE_1702_CRT, PET_2001_CRT, APPLE_MONITOR_CRT, ALTO_CRT, NEXT_MEGAPIXEL_CRT, SGI_21IN_CRT, TRS80_CRT, type CrtOptions } from './crt';
import { tvFields } from './tvs';
import type { TvPowerSpec } from './tv-power';
import type { ScreenOptions } from './screen';
import type { PowerOptions } from './power';
import type { MetalSpec } from './metal';
import { GAMECUBE_DEFAULT, type GameCubeConfig } from './gamecube';
import { NEXT_KEY_NAMES, A3010_KEY_NAMES, MAC_128K_KEY_NAMES, APPLE_II_KEY_NAMES, TRS80_KEY_NAMES, type KeyNames } from './desk-keyboard';
import { hasNative } from './vm/native';
import glbVersions from './glb-versions.gen';

/** The groups the switcher offers first; a machine belongs to one. The order here is the switcher's order. */
export type FamilyId = 'apple' | 'acorn' | 'commodore' | 'next' | 'sgi' | 'nintendo' | 'sega' | 'sony' | 'pc' | 'intel' | 'dec' | 'xerox' | 'moore';
export const FAMILIES: { id: FamilyId; name: string }[] = [
  { id: 'apple', name: 'Apple' },
  { id: 'acorn', name: 'Acorn' },
  { id: 'commodore', name: 'Commodore' },
  { id: 'next', name: 'NeXT' },
  { id: 'sgi', name: 'Silicon Graphics' },
  { id: 'nintendo', name: 'Nintendo' },
  { id: 'sega', name: 'Sega' },
  { id: 'sony', name: 'Sony' },
  { id: 'pc', name: 'PC' },
  { id: 'intel', name: 'Intel' },
  { id: 'dec', name: 'DEC' },
  { id: 'xerox', name: 'Xerox' },
  { id: 'moore', name: 'Moore School' },
];

export type Machine = {
  id: string;
  /** Which group of the switcher it is in. */
  family: FamilyId;
  /** Name in the switcher, e.g. "iMac G3". */
  name: string;
  /** Second line in the switcher: what it runs. */
  os: string;
  /** Year the machine came out, when known. */
  year?: number;
  /** Model file in public/. */
  model: string;
  /** Model units -> metres. */
  scale: number;
  /**
   * Name of the mesh the machine's picture is drawn on. A machine without one (and without a `vm`)
   * is only shown: it has no screen, power button or VM yet.
   */
  screenMesh?: string;
  /** The screen mesh is in the `monitor` model rather than the machine's own (a PC tower). */
  screenOn?: 'monitor';
  /** Direction the screen faces, in the screen mesh's own coordinates. */
  screenNormal: [number, number, number];
  /** Black border inside the screen mesh, as a fraction of its width and height on each side. */
  screenInset: number;
  /** The display is a CRT: draw scanlines and a phosphor mask (see crt.ts). */
  crt?: CrtOptions;
  /** Extra screen settings: pixel filtering, picture aspect, generated texture coordinates (see screen.ts). */
  screenOptions?: ScreenOptions;
  /** The `monitor` has its own power button: it starts off and the picture stays dark until it is pressed (tvs.ts, tv-power.ts). */
  tvPower?: TvPowerSpec;
  /** A tube built into the machine that lights the room when it is dark (tv-light.ts); a stand-alone TV (tvPower) always does. */
  screenLight?: boolean;
  /** A tray-loading CD drive made of plain nodes that slide out, with an eject button on the front (slide-drive.ts). */
  slideDrive?: SlideDriveSpec;
  /** The 3D side of the VM's media slots: where a held disc or disk goes in (media/drive-parts.ts, media/scene.ts). */
  slots?: SlotPart[];
  /** Built-in package ids put on the table the first time the machine is shown (media/scene.ts); the user can take them away. */
  table?: string[];
  /** A top-loading disc lid that pops up on a hinge when its eject button is pressed (hinged-lid.ts). */
  lid?: HingedLidSpec;
  /** Names of the objects that make up the power button. */
  powerParts: string[];
  /**
   * Button nodes clicked anywhere over their bounding box (main.ts adds an invisible box inside each): small caps with a
   * gap or an icon decal (the PlayStation 2's RESET and EJECT).
   */
  hitBoxes?: string[];
  /** How the button moves and which way it faces, when not a push button facing out from the machine's axis (see power.ts). */
  power?: PowerOptions;
  /** The display hangs on a movable arm (src/rig.ts). */
  rig: boolean;
  /** Clear reflective glass over a CRT: meshes by name, reflection strength (see frost.ts glassParts). */
  glass?: { names: string[]; reflectivity?: number };
  /** Parts made of frosted translucent plastic (see frost.ts). */
  frosted?: { names: string[]; transmission: number; frost: number; roughness: number; grainRepeat?: number; grain?: number };
  /** Metal materials to render as polished chrome or steel (see metal.ts). */
  metals?: MetalSpec[];
  /** Thin clear plastic drawn over the scene instead of through transmission (see frost.ts screenGlassParts):
   *  materials by name on the machine, peripherals and speakers. */
  clearPlastic?: { material: string; darken?: number; reflect?: number }[];
  /** Keyboard and mouse, set on the table in front of the machine. */
  peripherals?: Peripherals;
  /**
   * One object of the model stands on the floor under the desk (the Alto's main unit), the rest on the desk: `part` is
   * its name, `surface` the height, in model units, of the desk level the rest is set on.
   */
  underTable?: { part: string; surface: number };
  /**
   * A mouse that is part of the machine's own model (no separate peripherals model): it slides on the
   * table like the peripherals' mouse (desk-mouse.ts), on a dynamic cable (cable.ts) in place of the
   * model's static one. Names are of objects in the model.
   */
  modelMouse?: ModelMouse;
  /**
   * A keyboard that is part of the machine's own model: its key_* children are clickable keys (see
   * desk-keyboard.ts), and a dynamic cable (cable.ts) runs from its back to the machine.
   */
  modelKeyboard?: ModelKeyboard;
  /** A hinged door over the machine's ports (the iMac G3's I/O door): click it or drag it open (src/io-door.ts). */
  ioDoor?: { door: string; /** Roughly the way it faces (world). Default [1, 0, 0]. */ out?: [number, number, number]; maxDegrees?: number; /** What can hide it from the pointer. */ occluders?: string[] };
  /**
   * A custom PC built from catalog parts (src/pc-build/): main.ts shows the tower assembled from part models
   * (assemble.ts) instead of `model`, boots the VM generated from the parts, and offers the setup and parts pickers.
   */
  build?: true;
  /** A case cover that comes off to show the inside (a PC tower's top-and-sides shell): click it off, click it back (src/case-cover.ts). */
  cover?: CaseCoverSpec;
  /** A speaker either side of the machine (the same model, mirrored side to side by position only), and their puck. */
  speakers?: { model: string; gap: number; /** Degrees each speaker is turned in towards the machine. */ toeIn?: number; puck: { model: string; port: string } };
  /**
   * A monitor standing on the table to the left of the machine, seen from the front (a separate model in
   * metres, standing on y = 0 with its front towards +z). `gap` is the space between them, metres.
   */
  monitor?: { model: string; gap: number; /** Stand it behind the machine (centred) instead of to its left; `gap` is then front to back. */ behind?: boolean; /** Model units -> metres, when the model is not in metres (default 1). */ scale?: number;
    /** Stand it here instead: its base centred on `at` (metres, in the machine's own frame), turned `yaw` radians about y. */
    place?: { at: [number, number, number]; yaw: number } };
  /**
   * A video lead from a socket on the machine to one on its monitor (the A3010's phono video out to the PVM's LINE A
   * BNC input), laid on the table: out of the machine's back, along the gap, round the monitor's `side` and up into
   * the socket from behind. Sockets are in each model's own coordinates (metres), `dir` the way the plug points out.
   */
  videoLead?: {
    from: { at: [number, number, number]; dir: [number, number, number] };
    to: { at: [number, number, number]; dir: [number, number, number] };
    /** The monitor's side it runs round, seen from the front: -1 left, 1 right. */
    side: number;
    /** Cable radius, metres. */
    radius: number;
  };
  /**
   * A mains lead: a plug seated flush in the machine's AC inlet, a cable running straight back along the table and
   * off its back edge, hanging down to the floor. Static. Socket in model coordinates (metres): `at` the middle of
   * the opening on the outer face, `dir` the way out, `size` the opening (width, height), `corner` its corner radius, `depth` how far the plug
   * goes in. `radius` is the cable's, metres.
   */
  /** Colour (sRGB hex) of the dynamic cables and power cord, where the default off-white reads grey. Glossy plastic. */
  cableColor?: number;
  /** `bare`: no plug, the cable comes straight out of a hole at `at` (`size`, `corner`, `depth` unused). */
  powerCord?: { socket: { at: [number, number, number]; dir: [number, number, number]; size?: [number, number]; corner?: number; depth?: number }; radius: number; bare?: boolean };
  /** How the home view frames a machine with no screen: height of the view direction (default 0.3) and how far back (default 1.35). */
  view?: { elevation?: number; pullBack?: number };
  /**
   * false: too heavy to emulate in a browser, so it runs only in the desktop app. On the website it shows a "Native
   * only" badge, and its power button says the native app is coming (src/platform.ts). 'blocked': on the website it
   * does not even load; picking it says it is a native-only feature. Default: runs on both.
   */
  web?: false | 'blocked';
  /** The VM it runs; none for a machine that is only shown. */
  vm?: VmDefinition;
  /** Other VMs it can run instead, picked with ?vm=<id> (the Dreamcast: the BIOS menu with an empty tray). */
  vmOptions?: VmDefinition[];
  /**
   * A phone whose screen is touched directly (src/phone.ts): 'iphone' runs the iPhone OS 1.0 emulator in a worker,
   * 'iphone-4' iOS 4.2.1 in QEMU as a native process of the desktop app (only there: see src/vm/native.ts).
   */
  phone?: 'iphone' | 'iphone-4';
  /** A device that is only shown but can still be grabbed and thrown (Enable Physics; src/display-physics.ts). */
  physics?: boolean;
  /** For a `physics` device with no `screenMesh`: the glTF node cracks are drawn over (its picture is left as modelled). */
  physicsScreen?: string;
  /** A Nintendo GameCube: runs Dolphin (src/gamecube.ts) with this configuration; the power button starts it. */
  gamecube?: GameCubeConfig;
  /** The PlayStation 2's native emulator (src/ps2.ts): set only inside the desktop app when it has the backend. */
  ps2?: true;
  /**
   * The machine's console is a Teletype Model 33 (src/teletype.ts), which is its `monitor` model on the table:
   * 'intellec8-cpm' runs the Intellec 8 emulator with 1975 CP/M (src/intellec8.ts); the power button starts it.
   * 'pdp7-unix' runs the PDP-7 with Unix v0 (src/pdp7-machine.ts); the console POWER toggle starts it.
   */
  teletype?: 'intellec8-cpm' | 'pdp7-unix';
  /**
   * Stands on the floor, not on the museum table: the table slides away as it arrives and back when it leaves
   * (main.ts switchTo). Its `monitor` then needs `place`.
   */
  floor?: boolean;
  /** A typed sheet lying on the machine's own table (desk-paper.ts): `at` in the model's frame (m), `yaw` about up (rad). */
  deskPaper?: { at: [number, number, number]; yaw: number; lines: string[] };
  /**
   * Turn the model this far about up (radians) before it is placed, so its front faces +z like the others (the
   * ENIAC's U opens towards its own +x). `screenNormal` stays in the model's own (unturned) coordinates.
   */
  yaw?: number;
  /**
   * Lean the model back this far (radians, about x: its top away from the viewer) before it is measured and placed,
   * for a thin slab stood on its edge (the iPad). `screenNormal` stays in the screen mesh's own coordinates.
   */
  pitch?: number;
  /**
   * Orbit limits for a room-sized exhibit, in metres, instead of the desk-sized ones scaled from the home view.
   * With this set, panning may also move the view's centre anywhere over the model (its half-size plus 1 m)
   * instead of the desk's PAN_LIMIT.
   */
  orbit?: { minDistance: number; maxDistance: number };
  /**
   * The lamp for a big exhibit: `scale` moves it that much further out (brighter to match, and a wider pool of
   * light); `brightness` multiplies its strength on top; `followView` turns it with the camera (in 30° steps), so it
   * stays front-left of whatever is looked at.
   */
  light?: { scale: number; brightness?: number; followView?: boolean };
  /** A guided tour of preset views with a short text each (src/tour.ts); a button in the bottom bar opens it. */
  tour?: TourSpec;
};

export type Peripherals = {
  /** Model file in public/, in metres, standing on y = 0 with its front towards +z. */
  model: string;
  /** Object centred in front of the machine (e.g. the keyboard); default: the whole model. */
  centreOn?: string;
  /** Space between the front of the machine and the back of the peripherals, in metres. */
  gap: number;
  /** Object that can be dragged around the table (see desk-mouse.ts). */
  mouse?: string;
  /** Object whose key_* children are clickable keys (see desk-keyboard.ts). */
  keyboard?: string;
  /** Objects the mouse cannot be dragged through. */
  blockers?: string[];
  /** Cables from the peripherals to ports on the machine (see cable.ts). */
  cables?: CableSpec[];
};

export type ModelMouse = {
  /** The mouse (moved on the table). */
  mouse: string;
  /** The model's static cable, hidden and replaced by the dynamic one (whose material and thickness it takes). */
  cable: string;
  /** The `cable` object stays (a short boot at the mouse, say): it only gives the dynamic cable its look. */
  keepCable?: boolean;
  /** The connector the cable ends in: static, on the machine (or the keyboard). The cable plugs into its tip. */
  plug: string;
  /** The plug on the cable's end: 'usb', 'jack' (a round plug), or 'none' (the default: the static connector is the plug). */
  plugKind?: 'usb' | 'jack' | 'none';
  /** The plug's colour (default near white). */
  plugColor?: number;
  /**
   * Metres (world) from the middle of `plug`'s face to the socket, for a socket that is not an object of its own
   * (the NeXT keyboard's mouse socket, on the back of its case).
   */
  plugOffset?: [number, number, number];
  /** The socket is a vertical slot: the plug is turned upright to fit. */
  plugUpright?: boolean;
  /** Cable length, metres (default: the route round the machine plus slack; too long for a socket right by the mouse). */
  length?: number;
  /** The socket is right by the mouse (on the keyboard): no routing round the machine, the cable hangs in one loop between them (cable.ts `direct`). */
  direct?: boolean;
  /** Direction the plug points out of the machine (world), where the cable leaves it. Default [0, 0, -1]. */
  plugDir?: [number, number, number];
  /** Where the cable leaves the mouse, along its back (0 left .. 1 right) and height above its underside, metres. */
  exitAlong?: number;
  exitHeight?: number;
  /** Cable radius, metres (default: the static cable's, taken from its size). */
  radius?: number;
  /** Points along the cable (cable.ts `nodes`): more let it bend tighter. */
  nodes?: number;
  /** Side of the machine the cable is first laid round: -1 left, 1 right. Default: the side of the mouse. */
  side?: number;
  /** The objects that make up the machine itself (its footprint is what the mouse keeps clear of). */
  body: string[];
  /** What the cable is draped over, when it does not plug into the machine itself (the keyboard it plugs into). Default: `body`. */
  cableBody?: string[];
  /** Other objects the mouse cannot be dragged through (the keyboard). */
  blockers?: string[];
  /**
   * The machine is a long, low box (the A3010): the cable keeps out of its bounding box rather than a dome
   * over it, and is laid round its corner and along its back to a plug there (see cable.ts `box`).
   */
  boxBody?: boolean;
  /** The mouse is no part of the machine's frame: the machine is centred (and set against its monitor) by its other parts. */
  outsideFrame?: boolean;
  /**
   * Buttons that are parts of their own (children of `mouse`): clicking one presses just it and clicks
   * `button` of the guest's mouse (VmHandle.mouseButton: 0 left, 2 right, 1 middle).
   */
  buttons?: { name: string; button: number }[];
  /**
   * The button is no part of its own in the model: cut it out of the mesh in code. Triangles of the mesh with
   * material `material` whose centre is below `below` on `axis` (0 x, 1 y, 2 z, in the mesh's own space) become
   * the part `name` (list it in `buttons`). Then only that part clicks, and only it dips; the shell just drags.
   */
  splitButton?: { material: string; axis: 0 | 1 | 2; below: number; name: string };
};

export type ModelKeyboard = {
  /** The keyboard: its key_* children are the keys (or those `keys` names). */
  keyboard: string;
  /** Keys named other than key_<name> (see desk-keyboard.ts). */
  keys?: KeyNames;
  /** The keys are loose nodes at the model's root (no keyboard object): gather those named in `keys` into a new group called `keyboard`. */
  collect?: boolean;
  /*
   * The dynamic cable (the iMac G3's). Without `cable`, `to` and `gap` the model's own static keyboard cable
   * stays: the keyboard is not dragged about, so its cable never has to follow it.
   */
  /** The model's cable boot at the keyboard, kept: it gives the dynamic cable its look. */
  cable?: string;
  /** The socket the cable plugs into on the machine; it goes in at the face of this object that points along `toDir`. */
  to?: string;
  /** Where the cable leaves the machine: a gap along the bottom (hinge) edge of its shut door; the cable runs on inside from the plug. */
  gap?: {
    door: string;
    /** Along the bottom edge, 0 at the back .. 1 at the front. */
    along: number;
    /** Height above the bottom edge, metres: in the notch cut out of the door's bottom edge at that end. */
    up?: number;
    /** Roughly the way the door faces (world). Default [1, 0, 0]. */
    out?: [number, number, number];
    /** Metres further out of the door's face (default 0). */
    out_by?: number;
  };
  /** Direction that face points out of the machine (world). Default [1, 0, 0]. */
  toDir?: [number, number, number];
  /** The plug on the cable's end: 'usb', or 'none' (the default: the cable goes straight into the socket). */
  plugKind?: 'usb' | 'none';
  /** Where the cable leaves the keyboard, along its back (0 left .. 1 right) and height above its underside, metres. */
  exitAlong?: number;
  exitHeight?: number;
  /** Cable radius, metres. */
  radius?: number;
  /** Side of the machine the cable is first laid round: -1 left, 1 right. */
  side?: number;
  /** Cable length, metres (default: the route round the machine plus slack, at least 0.85 m). */
  length?: number;
  /** Parts of the machine the cable keeps out of as boxes (where the dome over its footprint does not cover them). */
  blockers?: string[];
  /** The objects that make up the machine itself (what the cable is draped over). */
  body: string[];
};

export type CableSpec = {
  /** Peripheral the cable leaves (an object in the peripherals model). */
  from: string;
  /** Object in the machine model it plugs into. */
  port: string;
  /** Where along the peripheral's back (the side facing the machine) it leaves, 0 left .. 1 right. */
  exitAlong?: number;
  /** Height of the exit above the peripheral's underside, metres. */
  exitHeight?: number;
  /** Side of the dome it runs round: -1 left, 1 right. */
  side?: number;
};

export const MACHINES: Machine[] = [
  {
    id: 'g4', family: 'apple', name: 'iMac G4', os: 'Mac OS X 10.1', year: 2002, model: 'imac_g4.glb', scale: 1,
    screenMesh: 'Display Output', screenNormal: [0, 0, 1], screenInset: 0, screenLight: true,
    powerParts: ['Power | white push button', 'Power | printed standby symbol'],
    rig: true, vm: IMAC_G4_OSX,
    // The DVD drive in the dome's front (optical-drive.ts): the door swings up, then the tray slides 140 mm out
    // towards +z. A held CD lies in the tray's 120 mm recess, centred 68 mm behind the tray's front (the model's
    // note; the tray node sits at its front edge). Point at the tray, the door or the dome.
    slots: [{ slot: 'cd0', part: 'tray', label: 'DVD drive', tray: 'Optical drive | tray | slide local Y', seatAt: [0, -0.0665],
      direction: [0, 0, 1], travel: 0.14, seconds: 1.75,
      aim: ['Optical drive | tray | slide local Y', 'Optical drive | door hinge | rotate local X', 'Base | flowing hemispherical polycarbonate shell'] }],
    cableColor: 0xffffff,
    // The display's acrylic rim, the Pro Mouse shell and the Pro Speaker shells: drawn as overlaid glass so
    // only the frosted base needs the transmission pass. The rim's larger darken keeps its dark band.
    clearPlastic: [
      { material: '18 | Clear polished acrylic perimeter', darken: 5 },
      { material: 'Emac_G4_mouse_shell' },
      { material: 'ProSpk_ClearAcrylic_GLB' },
    ],
    // The AC inlet's opening (inside its bezel) on the base's back skirt.
    powerCord: { socket: { at: [0, 0.0161, -0.1346], dir: [0, 0, -1], size: [0.0250, 0.0170], corner: 0.0022, depth: 0.011 }, radius: 0.0036 },
    speakers: { model: 'apple-pro-speaker-single.glb', gap: 0.02, toeIn: 15,
      // The puck behind the machine joins the speakers' cables and runs one to the machine's speaker socket.
      puck: { model: 'apple-pro-speakers-puck.glb', port: 'Audio 2 speaker | black bore' } },
    metals: [
      // The arm, its hinges, the emblems and the bezel screws: mirror-polished stainless steel. It
      // reflects the live scene (display, base, table, room) seen from the arm. Stainless is a little
      // darker and warmer than chrome. Colours here are linear.
      { material: '07b | Mirror-polished arm casting', roughness: 0.03, reflect: 1, color: 0xb4b2ae,
        mirror: 'Arm | continuous tapered polished casting' },
      { material: '08b | Satin stainless pivot covers', roughness: 0.18, reflect: 1, color: 0x9ea6ad },
      { material: '10 | Connector nickel surrounds', roughness: 0.15, reflect: 1, color: 0xb4b9be },
      { material: '08 | Satin brushed stainless steel', roughness: 0.22, reflect: 1, color: 0xa8aeb4 },
    ],
    peripherals: { model: 'apple-pro-keyboard-mouse.glb', centreOn: 'Emac_G4_keyboard', gap: 0.11,
      mouse: 'Emac_G4_mouse', keyboard: 'Emac_G4_keyboard', blockers: ['Emac_G4_keyboard'],
      cables: [
        // The USB ports are left of centre at the back (seen from the front). The mouse to the one
        // nearest the middle, round the right of the dome; the keyboard from the middle of its back
        // edge to the outermost one, round the left.
        { from: 'Emac_G4_mouse', port: 'USB 1 | black cavity floor' },
        { from: 'Emac_G4_keyboard', port: 'USB 3 | black cavity floor', exitAlong: 0.5, exitHeight: 0.012, side: -1 },
      ] },
  },
  {
    // Modelled in centimetres, Z up (its meshes are turned upright by their nodes).
    id: 'g3', family: 'apple', name: 'iMac G3', os: 'Mac OS 9.2', year: 1998, model: 'imac-g3.glb', scale: 0.01,
    screenMesh: 'iMac_G3_Screen_Display', screenNormal: [0, 1, 0], screenInset: 0.0325, crt: IMAC_G3_CRT, screenLight: true,
    powerParts: ['iMac_G3_Power_Button'],
    // The tray comes out of the front (+z) about 12 cm: the drawer, the plate on its front, and the face panel
    // behind the plate (a piece of the case mesh, by its material).
    slideDrive: { tray: ['iMac_G3_CD_Tray_Drawer', 'iMac_G3_CD_Tray'], trayMaterials: ['drive_inner_mat'], button: 'iMac_G3_CD_Eject_Button', direction: [0, 0, 1], travel: 0.12 },
    // A held CD goes onto the drawer (centred on its spindle hub); point at the tray or anywhere on the front.
    slots: [{ slot: 'cd0', part: 'tray', label: 'CD drive', seatMaterials: ['cd_turntable_black_mat', 'cd_hub_silver_mat', 'cd_hub_gold_mat'],
      aim: ['iMac_G3_CD_Tray', 'iMac_G3_CD_Tray_Drawer', 'iMac_G3_CD_Eject_Button', 'iMac_G3_Body'] }],
    rig: false, vm: IMAC_G3_OS9,
    // The keyboard and mouse are nodes of the model (modelled in cm too, standing on y = 0, front towards +z). The mouse
    // cable plugs into the USB socket on the keyboard's right-hand end and the keyboard's goes to the I/O door on the
    // iMac's right side: it runs from the socket behind the door out through the gap along the door's bottom edge.
    ioDoor: { door: 'iMac_G3_IO_Door', maxDegrees: 100, occluders: ['iMac_G3_Base', 'iMac_G3_Rear_Shell', 'iMac_G3_Keyboard', 'iMac_G3_Mouse'] },
    modelMouse: { mouse: 'iMac_G3_Mouse', cable: 'iMac_G3_Mouse_Cable_Boot', keepCable: true,
      plug: 'iMac_G3_Keyboard_USB_Ports', plugDir: [1, 0, 0], plugKind: 'usb', plugUpright: true, exitHeight: 0.003, radius: 0.0017,
      // One loop out behind the mouse, not laid round the keyboard beside it.
      direct: true, length: 0.5,
      body: ['iMac_G3'], cableBody: ['iMac_G3_Keyboard'], blockers: ['iMac_G3_Keyboard', 'iMac_G3_Base'] },
    // Round the right of the iMac (the door's side), kept out of the base's box: the dome over the footprint misses its corners.
    modelKeyboard: { keyboard: 'iMac_G3_Keyboard', cable: 'iMac_G3_Keyboard_Cable_Boot', to: 'iMac_G3_IO_USB_2', toDir: [1, 0, 0], gap: { door: 'iMac_G3_IO_Door', along: 0.855, up: 0.0085 },
      exitHeight: 0.0095, radius: 0.0022, side: 1, length: 0.6, blockers: ['iMac_G3_Base'], body: ['iMac_G3'] },
    // The mains lead out of the round hole low on the back's right-hand corner (model space, cm), which faces out
    // and down; no plug modelled, then back off the desk as the G4's.
    powerCord: { socket: { at: [9.6, 10.2, -18.0], dir: [0.67, -0.42, -0.55] }, radius: 0.0035, bare: true },
    frosted: { names: ['iMac_G3_Rear_Shell'], transmission: 0.85, frost: 0.4, roughness: 0.15,
      grainRepeat: 40, grain: 0.025 },   // texture units ~113 cm: one 256 px grain tile per ~2.8 cm,
  },
  {
    // Modelled in metres (about 24 x 35 cm, as the real one), keyboard and mouse included, as nodes of
    // one model. The picture is on the "Display" mesh (the tube face; "CRT Glass" is the clear glass
    // in front of it). Its UVs are rotated a quarter turn and cover only 0..0.757 of u, so the picture
    // is projected from the mesh's x (right) and z (down) instead, then fitted at 512:342 inside it.
    // The mesh is in the model's Z-up space, turned upright by its node (front = local +y, tilted
    // back at the top). The power switch is a rocker on the back, left of centre.
    id: 'mac-128k', family: 'apple', name: 'Macintosh 128K', os: 'System 1.0', year: 1984, model: 'apple-macintosh-128k.glb', scale: 1,
    screenMesh: 'Display', screenNormal: [0, 1, -0.1], screenInset: 0.022, crt: MAC_128K_CRT,
    screenOptions: { nearest: true, aspect: 512 / 342, project: { right: [1, 0, 0], down: [0, 0, 1] } },
    powerParts: ['Power Button'],
    // Faces out of the back (-z). It rocks about the world x axis: the top goes in (towards +z).
    power: { facing: [0, 0, -1], rocker: { axis: [1, 0, 0], degrees: 9 } },
    vm: MAC_128K_SYSTEM1,
    // The floppy slot is the 'Floppy Drive 1' mesh, in the model's own frame (front +z, top +y): the mouth is the
    // middle of its front face, and a floppy slides in along -z. The slot has no door: the disk's back edge shows in it.
    slots: [{ slot: 'fd0', part: 'slot', label: 'floppy drive', aim: ['Floppy Drive 1'], showSeated: true }],
    // The System 1.0 disk lies beside it to start it with (packages/mac-system-1-floppy).
    table: ['mac-system-1-floppy'],
    rig: false,
    // The mouse is a node of the model, plugged into the port on the back, left of centre (as seen from
    // the front: x ~ +0.077). The static cord ('Mousechord') runs from the plug out the back and round
    // the right of the machine to the mouse; the dynamic cable replaces it. The cord is ~4 mm thick and
    // leaves the mouse 9 mm above the desk.
    modelMouse: { mouse: 'Mouse', cable: 'Mousechord', plug: 'Mouseplug', plugDir: [0, 0, -1], exitHeight: 0.0093, radius: 0.002,
      body: ['Computer', 'CRT Glass', 'Display', 'Display Seal', 'Floppy Drive 1', 'Power Button'], blockers: ['Keyboard'],
      // The button is the dark-plastic square at the front of the top; the rest of that material is the cord's strain relief.
      splitButton: { material: 'Darkplastic', axis: 2, below: -0.5, name: 'Mouse Button' }, buttons: [{ name: 'Mouse Button', button: 0 }] },
    // The keys are loose root nodes: gathered into a group in code, then clicked like the NeXT's.
    modelKeyboard: { keyboard: 'Keyboard keys', keys: MAC_128K_KEY_NAMES, collect: true, body: ['Computer', 'CRT Glass', 'Display', 'Display Seal', 'Floppy Drive 1', 'Power Button'] },
  },
  {
    // Modelled in metres (about 65 cm wide, as the 27-inch one). Only shown for now: no screen mesh,
    // power button or VM.
    id: 'imac-2009', family: 'apple', name: 'iMac 27"', os: 'Display only', year: 2009, model: 'apple-imac-2009.glb', scale: 1,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false,
  },
  {
    // The original 2007 iPhone (115 mm tall), modelled 12.24 units tall. Runs iPhone OS 1.0 in the
    // S5L8900 emulator (src/phone.ts). The picture is on the 'display' mesh; the Lock button starts it.
    id: 'iphone', family: 'apple', name: 'iPhone', os: 'iPhone OS 1.0', year: 2007, model: 'iphone.glb', scale: 0.0094,
    screenMesh: 'display', screenNormal: [0, 0, 1], screenInset: 0.03,
    screenOptions: { backlight: { lift: 0.016, tint: [0.78, 0.88, 1], halo: 0.1, size: [320, 480] } },   // LED backlit LCD: blacks are a faint blue-grey
      // a little bezel: the picture runs off the mesh's edges otherwise
    glass: { names: ['Glass'], reflectivity: 0.25 },   // its own texture is a still home screen: replaced by clear glass
    powerParts: ['Lock Button'], rig: false, phone: 'iphone',
    metals: [
      // Object_32 and the chrome bezel round the outside (Object_13): the iMac G4's mirror-polished arm
      // finish, reflecting the live scene seen from the middle of the phone (the bezel's centre).
      { material: 'Material.014', roughness: 0.03, reflect: 1, color: 0xb4b2ae },
      { material: 'Material.015', roughness: 0.12, reflect: 1, color: 0xb4b2ae, mirror: 'Object_13' },
    ],
  },
  {
    // iPhone 4 (115 mm tall), modelled 4.86 units tall. Native only: in the desktop app (3d-web/desktop) it runs
    // iOS 4.2.1 in QEMU (src/phone.ts IPHONE_4), the picture on 'display'. On the website the Lock button says so.
    id: 'iphone-4', family: 'apple', name: 'iPhone 4', os: 'iOS 4.2.1', year: 2010, model: 'apple-iphone-4.glb', scale: 0.0237, web: false,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: hasNative('iphone4') ? [] : ['lock button'], rig: false, physics: true,
    power: { facing: [0, 1, 0], hiddenHint: 'The Lock button is on the top edge' },
    screenMesh: 'display',
    ...(hasNative('iphone4') ? { phone: 'iphone-4' as const } : {}),
  },
  {
    // iPad (1st generation, 2010), 243 mm tall, modelled in metres. Only shown: no VM, so the 'display' mesh stays
    // dark and the Sleep Button is not wired. 'Glass' is the clear window over the display. Leant back a little,
    // as it would rest against something, rather than balanced on its 13.4 mm edge.
    id: 'apple-ipad', family: 'apple', name: 'iPad', os: 'Display only', year: 2010, model: 'apple-ipad.glb', scale: 1,
    screenMesh: 'display', screenNormal: [0, 0, 1], screenInset: 0,
    screenOptions: { aspect: 3 / 4 },   // 768 x 1024, portrait
    glass: { names: ['Glass'] },
    powerParts: [], rig: false, pitch: 0.18, physics: true,
  },
  {
    // iPod (1st generation, M8541, 2001), modelled in metres (62 x 102 x 20 mm), standing upright facing +z with its base
    // at y = 0 (public/apple-ipod-1g.glb, models/mobile/apple-ipod-1g/). Only shown: standing upright on its bottom
    // edge facing +z, like the iPhones. No screen mesh: initScreen would
    // turn the 'Screen' quad black, and the LCD's plain grey-green material reads better (with a VM: screenMesh 'Screen',
    // screenOptions { nearest: true, aspect: 160 / 128 }). 'Front_Clear' is the acrylic face over the white front: drawn
    // as an overlay.
    id: 'apple-ipod-1g', family: 'apple', name: 'iPod', os: 'Display only', year: 2001, model: 'apple-ipod-1g.glb', scale: 1,
    screenNormal: [0, 0, 1], screenInset: 0,
    // Frosted clear skin: a milky white veil over the white core, with soft reflections.
    clearPlastic: [
      { material: 'iPod_Clear_Acrylic', milk: 0.62, soft: { blur: 0.25, tapRoughness: 0.2, edge: 0.4 } },
      // The edge skin also covers the steel lip at the top and sides: only a faint veil there, so the metal stays metal.
      { material: 'iPod_Clear_Acrylic_Edge', milk: 0, darken: 0.08, reflect: 0.25 },
    ],
    // Mirror-polished stainless back, like the iMac G4's arm. The baked maps stay, so the etched print still shows.
    metals: [{ material: 'iPod_Body_Back', roughness: 0.02, reflect: 1.6, color: 0xd8d8dc, env: 'dark' }],
    powerParts: [], rig: false,
  },
  {
    // iPhone 16 Pro in black titanium (2024), modelled in metres (150 mm tall), standing on its bottom edge facing +z.
    // Only shown, like the iPhone 18 Pro Max: the picture is left as modelled; grab and throw it with Enable Physics.
    id: 'iphone-16-pro', family: 'apple', name: 'iPhone 16 Pro', os: 'Display only', year: 2024, model: 'apple-iphone-16-pro.glb', scale: 1,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false, physics: true, physicsScreen: 'Screen',
  },
  {
    // iPhone 18 Pro Max in burgundy, modelled in metres (163 mm tall), standing on its bottom edge facing +z. Only
    // shown: its picture (a still wallpaper) is left as modelled, so there is no screen mesh. It can be grabbed and
    // thrown (Enable Physics), and cracks and dents like the others.
    id: 'iphone-18-pro', family: 'apple', name: 'iPhone 18 Pro Max', os: 'Display only', year: 2026, model: 'apple-iphone-18-pro.glb', scale: 1,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false, physics: true, physicsScreen: 'Front_Screen',
  },
  {
    // Apple I (1976) with its keyboard, monitor, cassette player and manual, modelled in decimetres (the
    // motherboard is 4.5 units long). Only shown for now: no VM. Model by dnslv, CC BY 4.0.
    id: 'apple-i', family: 'apple', name: 'Apple I', os: 'Display only', year: 1976, model: 'apple-i.glb', scale: 0.1,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false,
  },
  {
    // "Apple II Computer" by dark_igorek, CC BY 4.0 (see credits). Modelled in metres. Runs an Apple //e (Enhanced) in
    // AppleWin-rs (vms.ts APPLE_II): no Apple II / II+ ROM ships with it. 'Display' is the picture surface of the
    // monitor on top, with the clear 'screen' glass just in front of it. The monitor's 'Power Button' (on top, front
    // right) is push-push: it stays down while on, and a second press pops it up and switches off; its 'Power LED' (just behind the button) and the keyboard's POWER lamp
    // ('Keyboard Power LED') light while it runs (playstation-panel.ts). The keys (key_* under 'keyboard') click and
    // type (APPLE_II_KEY_NAMES; RESET resets). The two Disk II drives on the right (Drive 1 the lower) take 5.25" disks
    // (VM slots fd0 / fd1): a disk lines up with the slit along the bottom of the latch ('Floppy Drive N Slot Cover', the
    // flap above it), which lifts while the disk is aimed at it and goes in; a click on the drive ejects it; the red IN USE
    // lamp ('Floppy Drive N Indicator') follows the drive motor (apple2-drives.ts). The drive roots are scaled, so the
    // slots work in the model's own frame (metres), as the Macintosh 128K's.
    id: 'apple-ii', family: 'apple', name: 'Apple II', os: 'Applesoft BASIC', year: 1977, model: 'apple-ii.glb', scale: 1,
    screenMesh: 'screen', screenNormal: [0, 0, 1], screenInset: 0.045, crt: APPLE_MONITOR_CRT, screenLight: true,
    powerParts: ['Power Button'], rig: false, vm: APPLE_II,
    power: { inward: [0, -1, 0], depth: 0.006, latch: true, stayDown: true },
    slots: [1, 2].map((n) => ({
      slot: `fd${n - 1}`, part: 'slot' as const, label: `Drive ${n}`, properName: true,
      aim: [`Floppy Drive ${n}`, `Floppy Drive ${n} Slot Cover`], mouthAim: [`Floppy Drive ${n} Slot Cover`],
      mouthBottom: 0.008, latch: `Floppy Drive ${n} Slot Cover`, depth: 0.133, out: 0.05,
    })),
    // The DOS 3.3 System Master lies beside it (packages/apple-ii-dos33-floppy).
    table: ['apple-ii-dos33-floppy'],
    modelKeyboard: { keyboard: 'keyboard', keys: APPLE_II_KEY_NAMES, body: ['appleII_body', 'monitor_base', 'Floppy Drive 1', 'Floppy Drive 2'] },
  },
  {
    // Xerox Alto II, modelled in metres (xerox-alto.glb, models/computers/xerox-alto/): the main unit, the portrait monitor, the
    // keyboard and the mouse. Runs ContrAlto (vms.ts ALTO_BRAVOX). 'Display' is the picture surface, with the clear 'CRT Glass'
    // in front of it and a black 'CRT Seal' ring between them. The main switch's label ('Power Switch', on top of the main
    // unit) is the power button. The main unit stands on the floor under the table (underTable), the monitor, keyboard and mouse on it.
    // The keyboard and mouse are only part of the model: the PC's keyboard and mouse type and point.
    id: 'xerox-alto', family: 'xerox', name: 'Xerox Alto', os: 'Bravo X (ContrAlto)', year: 1973, model: 'xerox-alto.glb', scale: 1,
    screenMesh: 'Display', screenNormal: [0, 0, 1], screenInset: 0.06, crt: ALTO_CRT, screenOptions: { aspect: 608 / 808 },
    underTable: { part: 'Main Unit', surface: 0.56 },
    powerParts: ['Power Switch'], rig: false, vm: ALTO_BRAVOX,
    power: { inward: [0, -1, 0], depth: 0.0008, latch: true },
  },
  {
    // Modelled in metres (90 x 148 mm, as the real one). Only shown for now: no screen mesh, power button or VM.
    id: 'gameboy', family: 'nintendo', name: 'Game Boy', os: 'Display only', year: 1989, model: 'nintendo-gameboy.glb', scale: 1,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false,
  },
  {
    // Modelled in metres, lying flat with the screen up (public/nintendo-gameboy-color.glb, models/game-consoles/nintendo-gameboy-color/).
    id: 'gameboy-color', family: 'nintendo', name: 'Game Boy Color', os: 'Display only', year: 1998, model: 'nintendo-gameboy-color.glb', scale: 1,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false,
  },
  // The Nintendo GameCube, in Dolphin (src/gamecube.ts, emulators/gamecube/). Listed once its model is in public/
  // (build.sh records every public/*.glb). Ready except for the names below, which depend on the model: set
  // `scale`, the TV's screen mesh and the console's power button. As the PlayStation, it plays on the Trinitron
  // PVM; the picture is 640x480 (4:3), or 16:9 with `gamecube: { widescreen: true }` (and `aspect: 16 / 9`).
  ...(glbVersions['nintendo-gamecube.glb'] ? [{
    id: 'gamecube', family: 'nintendo', name: 'GameCube', os: 'Dolphin', year: 2001, model: 'nintendo-gamecube.glb', scale: 1,
    ...tvFields('sony-pvm-1341'),
    powerParts: ['Power Button'], rig: false,
    power: { inward: [0, -1, 0], depth: 0.0018, latch: true },
    gamecube: GAMECUBE_DEFAULT,
  } satisfies Machine] : []),
  {
    // The front-loading NES-001, modelled in metres (256 x 89 x 203 mm, front +z, floor y = 0; models/game-consoles,
    // Draco + WebP). Runs the user's own game (vms/nes/files/game.nes) in Nestopia (vms.ts NES_GAME). It feeds the
    // Trinitron PVM composite video, as a real NES did a TV. 'power_button' (front) is push-push and switches it on and off;
    // the red 'status_led' lights while it runs and 'reset_button' resets it (playstation-panel.ts). The cartridge
    // flap lifts on its back edge ('cartridge_flap_pivot' turns about its X, hinged-lid.ts freeDrag): drag it to any
    // angle up to 90 degrees and it stays there; a click swings it fully open, or shut when it is open at all.
    // The controller ports are only shown (no pads modelled); play with the keyboard or a gamepad.
    id: 'nintendo-nes', family: 'nintendo', name: 'Nintendo Entertainment System', os: 'Nestopia', year: 1985,
    model: 'nintendo-nes.glb', scale: 1,
    ...tvFields('sony-pvm-1341', { input: 'composite' }),
    powerParts: ['power_button'], rig: false, vm: NES_GAME,
    power: { facing: [0, 0, 1], inward: [0, 0, -1], depth: 0.002, latch: true, stayDown: true },
    lid: { nodes: ['cartridge_flap_pivot'], button: 'cartridge_flap', openDegrees: 90, pressDepth: 0, freeDrag: true },
  },
  {
    // Modelled in metres (190 x 195 mm, as the real one). Runs Flycast with no disc in: the HLE BIOS test pattern
    // (vms.ts DREAMCAST_TEST), which needs no BIOS or game. As the PlayStation, it stands beside a TV, a small Panasonic CRT
    // (modelled in centimetres) whose 'Display' mesh is the tube face ('CRT Glass' is the glass in front of it).
    // The console's 'Power Button' switches it on and off and its 'Power LED' shows it is on (playstation-panel.ts).
    // Its 'Eject Button' (top, right) pops the lid: 'Door Axis' sits on the hinge at the back and carries the 'Door'.
    id: 'dreamcast', family: 'sega', name: 'Dreamcast', os: 'Test pattern', year: 1998, model: 'dreamcast.glb', scale: 1,
    ...tvFields('panasonic'),
    // Local only, with the user's own media (emulators/dreamcast/vm/link-media.py links it into vms/; never published):
    // ?vm=dreamcast-bios: the real BIOS menu with an empty tray; ?vm=dreamcast-sa2: Sonic Adventure 2.
    powerParts: ['Power Button'], rig: false, vm: DREAMCAST_TEST, vmOptions: [DREAMCAST_TEST, DREAMCAST_BIOS, DREAMCAST_SA2],
    // On top of the console, front left: it sinks straight down, and pressing it again switches the console off.
    power: { inward: [0, -1, 0], depth: 0.0012, latch: true },
    lid: { nodes: ['Door Axis'], button: 'Eject Button', openDegrees: 60, pressDepth: 0.0012 },
  },
  {
    // Modelled in metres (about 26 cm wide). Only shown for now: no VM (Ymir is not in 3d-web yet), so no power button.
    // Beside a small Panasonic CRT, as the PlayStation. Its 'Open Button' (top, front) pops the lid: 'Saturn Lid' is
    // hinged at its back edge (hinged-lid.ts).
    id: 'saturn', family: 'sega', name: 'Saturn', os: 'Display only', year: 1994, model: 'sega-saturn.glb', scale: 1,
    ...tvFields('panasonic', { gap: 0.05 }),
    powerParts: [], rig: false,
    lid: { nodes: ['Saturn Lid'], button: 'Saturn Open Button', openDegrees: 60, pressDepth: 0.0012 },
  },
  {
    // Modelled in metres (about 17 cm wide, as the real one). Runs the PSPSDK cube sample in PPSSPP (vms.ts
    // PSP_HOMEBREW). The picture is on the 'Display' mesh (facing +z, 480x272); 'Plastic Screen Overlay' is the
    // clear cover in front of it. The model has no power switch of its own (the real one is on the side), so the
    // HOME button below the screen ('button9_low') switches it on and off.
    id: 'sony-psp', family: 'sony', name: 'PSP', os: 'Homebrew', year: 2004, model: 'sony-psp.glb', scale: 1,
    screenMesh: 'Display', screenNormal: [0, 0, 1], screenInset: 0,
    screenOptions: { aspect: 480 / 272 },
    glass: { names: ['Plastic Screen Overlay'] },
    powerParts: ['button9_low'], rig: false, vm: PSP_HOMEBREW,
    power: { inward: [0, 0, -1], depth: 0.0006, latch: true },
  },
  {
    // Modelled in metres. Runs OpenBIOS (no Sony BIOS) in SwanStation (vms.ts PS1_OPENBIOS). The picture is
    // on the monitor's 'Display' mesh (the tube face, facing +z; 'CRT Glass' is the glass in front of it); the
    // console's own 'Power Button' switches it on and off, its 'Reset Button' resets it and its 'Power LED' shows it is on
    // (playstation-panel.ts). Discs from the media library go in under the lid, onto the spindle ('laser_disc_rotor').
    id: 'playstation', family: 'sony', name: 'PlayStation', os: 'OpenBIOS', year: 1994, model: 'playstation.glb', scale: 1,
    ...tvFields('sony-pvm-1341'),
    powerParts: ['Power Button'], rig: false, vm: PS1_OPENBIOS,
    // On top of the console: it sinks straight down, and pressing it again switches the console off.
    power: { inward: [0, -1, 0], depth: 0.0018, latch: true },
    // The lid (cap and its decals) pops up when the eject button (top, right) is pressed (hinged-lid.ts).
    lid: { nodes: ['ps1_cap', 'ps1_cap_decals'], button: 'Eject Button', openDegrees: 50, pressDepth: 0.012 },
    // A held disc is aimed at the drive bay (not the lid: hinged-lid.ts takes clicks on the open lid to shut it). The lid
    // opens for it and shuts after; it works with the console off too (in at power on). Opening the lid takes the disc
    // out (main.ts).
    // The spindle: a hub 7 mm across the middle (3.7 mm tall) on a platter out to 14 mm (1.9 mm): the disc rests on the
    // platter (`restRadius`) with the hub through its hole, lowered 1.2 mm more (`seatDrop`) so the hub stands clearly
    // proud of it (the platter hides inside the disc). A held disc hovers 3 cm over it, under the open lid.
    slots: [{ slot: 'cd0', part: 'lid', label: 'CD drive', tray: 'laser_disc_rotor', aim: ['laser_disc_rotor', 'laser_plate', 'body_inner'], byHand: true,
      restRadius: [0.009, 0.012], seatDrop: 0.0012, hover: 0.03 }],
  },
  {
    // Sketchfab model (Artem P, CC BY) in millimetres, off origin, front towards -x: `yaw` turns it to face +z and
    // `scale` brings its 419 mm long side to the real console's 301 mm. In the desktop app it runs a PCSX2-family core
    // natively (src/ps2.ts, docs/native-app-protocol.md); on the website it is only shown. The disc tray, RESET and
    // EJECT come from models/game-consoles/sony-playstation-2/scripts/build_tray.py: 'PS2_Tray' (the front plate, logo and the
    // black tray with its 120 mm recess) slides 13 cm out of the front; the top cap 'front_but_reset' is the power button
    // here, the bottom cap 'front_but_eject' opens and shuts the tray by hand, on or off (slideDrive.byHand). There is no
    // LED part of its own. Beside the PVM, as the PlayStation.
    id: 'ps2', family: 'sony', name: 'PlayStation 2', os: 'PS2 BIOS', year: 2000, model: 'playstation-2.glb', scale: 0.00072, web: false,
    yaw: Math.PI / 2,
    ...tvFields('sony-pvm-1341'),
    // (On the website the button only says the PS2 runs in the desktop app: src/platform.ts.)
    powerParts: ['front_but_reset'], rig: false,
    hitBoxes: ['front_but_reset', 'front_but_eject'],
    // On the front, right: it sinks straight in; pressed while running it switches the console off.
    power: { facing: [0, 0, 1], inward: [0, 0, -1], depth: 0.0012, latch: true },
    // On the website the tray only opens and shuts (no slot to put a disc in).
    slideDrive: { tray: ['PS2_Tray'], button: 'front_but_eject', byHand: true, direction: [0, 0, 1], travel: 0.13 },
    // A disc goes on the open tray (the recess centre is the 'PS2_Tray_Seat' empty) and in when EJECT shuts the tray: the
    // PS2's slot adapter (src/ps2.ts ps2SlotVm) records it while off (it boots at power on), or restarts with it.
    ...(hasNative('ps2') ? { ps2: true as const, slots: [{ slot: 'disc0', part: 'tray' as const, label: 'disc tray', seated: 'PS2_Tray_Seat', byHand: true, staysOpen: true,
      aim: ['PS2_Tray', 'main'] }] } : {}),
  },
  {
    // Modelled in metres (monitor about 38 cm wide), keyboard and mouse included. Only shown for now: no
    // screen mesh, power button or VM.
    id: 'lisa-ii', family: 'apple', name: 'Lisa 2', os: 'Display only', year: 1983, model: 'apple-lisa-ii.glb', scale: 1,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false,
  },
  {
    // NeXTcube with its MegaPixel Display, keyboard, mouse and cables, modelled in metres (Y up, front towards +z).
    // Runs NeXTStep 2.2 in Previous (vms.ts NEXT_CUBE_NEXTSTEP). 'NeXT_Monitor_Display' is the tube face and
    // 'NeXT_Monitor_CRT_Glass' the clear glass in front of it. The picture is projected from the face's x (right)
    // and -y (down), as on the Compaq; the 1120 x 832 picture has square pixels, so `aspect` keeps it so.
    // A NeXTcube has no power switch on the front: it is switched on from the keyboard's Power key (top right).
    id: 'next-cube', family: 'next', name: 'NeXTcube', os: 'NeXTStep 2.2', year: 1990, model: 'next-cube.glb', scale: 1,
    screenMesh: 'NeXT_Monitor_Display', screenNormal: [0, 0, 1], screenInset: 0.02, crt: NEXT_MEGAPIXEL_CRT,
    screenOptions: { aspect: 1120 / 832, project: { right: [1, 0, 0], down: [0, -1, 0] } },
    glass: { names: ['NeXT_Monitor_CRT_Glass'], reflectivity: 0.25 },
    powerParts: ['NeXT_Keyboard_Key_Power'], rig: false, vm: NEXT_CUBE_NEXTSTEP,
    power: { facing: [0, 1, 0], inward: [0, -1, 0], depth: 0.002 },
    // The keyboard's keys type (NeXT_Keyboard_Key_*; Power stays the power button). Its cable to the monitor is
    // the model's own: the keyboard is not dragged, so the cable stays as modelled.
    modelKeyboard: { keyboard: 'NeXT_Keyboard', keys: NEXT_KEY_NAMES, body: ['NeXT_Cube', 'NeXT_Monitor'] },
    // The mouse slides on the table. Its cable leaves from the boot at its back (towards the machine) and plugs
    // into the keyboard, as on the real one: a round mini-DIN plug in the back of the keyboard case, right of
    // the keyboard's own cable. The model has no socket object there, so it is placed by offset from the
    // middle of the case's back face. The boot gives the cable its look.
    modelMouse: { mouse: 'NeXT_Mouse', cable: 'NeXT_Mouse_Cable_Boot', keepCable: true,
      plug: 'NeXT_Keyboard_Case', plugDir: [0, 0, -1], plugOffset: [0.17, 0, 0], plugKind: 'jack', plugColor: 0x1a1a1a,
      exitHeight: 0.0105, radius: 0.0018, length: 0.45,
      body: ['NeXT_Cube', 'NeXT_Monitor'], cableBody: ['NeXT_Keyboard'], blockers: ['NeXT_Keyboard', 'NeXT_Cube', 'NeXT_Monitor'] },
  },
  {
    // SGI Indigo2 (teal R4x00 base unit) with its 21" CRT standing on the lid, keyboard, mouse and cables, all in one model
    // (models/computers/sgi-indigo2, built in Blender: see its NOTES.md). In metres, front towards +z, floor y = 0 at the case
    // footprint; it stands on the table like the Deskpro. Runs IRIX in IRIS (vms.ts SGI_INDIGO2). The PROM and the IRIX
    // disk are the user's own (vms/sgi-indigo2/files/prom.bin, disk/). Without the disk the page fails to fetch
    // disk/manifest.json before the module starts: the machine switches on (LEDs lit, black screen) and the page says "The
    // Indigo2 could not start" with the error in its diagnostics (with a disk but no PROM, the module reports "SGI PROM not found").
    // 'monitor_screen' is a separate 4:3 mesh with upright UVs. Newport draws 1280 x 1024 (5:4; sometimes 1282 x 1024)
    // with square pixels: `aspect` keeps them square, with thin black bars at the sides (as the NeXT's MegaPixel picture).
    // The power button is the case's push button (pressed again while running, it stops the machine hard: the reset
    // button is not wired, IRIS's reset does not work in wasm). The monitor's own power button is not wired (every
    // power part would sink together). The keyboard and mouse are static parts of the model (no clickable keys); the
    // PC keyboard and mouse type into the VM once the screen is clicked.
    id: 'sgi-indigo2', family: 'sgi', name: 'SGI Indigo2', os: 'IRIX', year: 1993, model: 'sgi-indigo2.glb', scale: 1,
    screenMesh: 'monitor_screen', screenNormal: [0, 0, 1], screenInset: 0.03, crt: SGI_21IN_CRT,
    screenOptions: { aspect: 1280 / 1024 },
    powerParts: ['power_button'], rig: false, vm: SGI_INDIGO2,
    power: { facing: [0, 0, 1], inward: [0, 0, -1], latch: true, hiddenHint: 'It is behind the front flap: click the flap to open it' },
    // The power and reset buttons sit behind the hinged front flap ('bezel', hinged along its bottom edge): click or drag
    // it open (it falls forward, to 55 degrees: further, it dips into the table and the keyboard's back edge), then press the power button.
    ioDoor: { door: 'bezel', out: [0, 0, 1], maxDegrees: 55, occluders: ['case', 'keyboard', 'mouse', 'monitor'] },
  },
  {
    // Commodore 64 with its 1702 monitor, joystick, power adapter and cables, all in one model
    // (about 0.1 m per unit: the 1702 is ~39 cm wide). "Commodore 64 || Computer (Full Pack)" by dark_igorek,
    // CC BY 4.0 (see credits). Runs BASIC V2 in VICE's x64sc (vms.ts C64_BASIC). The tube face is not a mesh of
    // its own: it is the 'monitor_screen' part of the 'video monitor 1702' mesh (screenOptions.material). The
    // C64 shows 384 x 272 with its border, a 4:3 TV picture, so no `aspect`.
    // The model's power switch is part of the one 'commodore 64' mesh (on its right side, not a separate object),
    // so the power adapter brick is the power button: clicking it switches the C64 on (it barely moves), and
    // clicking it again while it runs pulls the plug.
    id: 'commodore-64', family: 'commodore', name: 'Commodore 64', os: 'BASIC V2', year: 1982, model: 'commodore-64.glb', scale: 0.1,
    screenMesh: 'video monitor 1702', screenNormal: [0, 0, 1], screenInset: 0.03, crt: COMMODORE_1702_CRT,
    // Its UVs are turned a quarter turn, so the picture is projected from the face's x (right) and -y (down).
    screenOptions: { material: 'monitor_screen', project: { right: [1, 0, 0], down: [0, -1, 0] } },
    powerParts: ['power adapter'], rig: false, vm: C64_BASIC,
    power: { inward: [0, -1, 0], depth: 0.0008, latch: true },
  },
  {
    // Commodore PET 2001: the all-in-one with its built-in monitor, chiclet keyboard and cassette deck.
    // Modelled 5.6 units wide for the ~42 cm case, so 0.075 m per unit. "Commodore PET 2001" by
    // denisstephane, CC BY 4.0 (see credits); decimated in models/computers/commodore-pet. Runs BASIC 1 in VICE's xpet
    // (vms.ts PET_2001_BASIC). 'screen_Mat.9_0' is the curved tube face (x right, y up, facing +z, no UVs, so
    // screen.ts projects it on to its x/y plane, the right way up). It is the only mesh under 'CRT Glass', so
    // there is no separate glass to make clear. The 384 x 216 picture (40 x 25 characters and the CRTC's
    // border) is stretched to the face, as the 2001's own tube did with its non-square pixels.
    // The keys (Key_R*_C*) are not clickable: the PC keyboard types (vice_web.c maps it by character).
    id: 'commodore-pet', family: 'commodore', name: 'Commodore PET 2001', os: 'BASIC 1.0', year: 1977, model: 'commodore-pet.glb', scale: 0.075,
    screenMesh: 'screen_Mat.9_0', screenNormal: [0, 0, 1], screenInset: 0.02, crt: PET_2001_CRT,
    // The power switch, 'on', is a rocker at the back left, under the case (as on the real 2001). It tips about
    // the vertical axis: one way for on, the other for off (clicking it while the PET runs stops it hard).
    powerParts: ['on'], rig: false, vm: PET_2001_BASIC,
    power: { facing: [0, 0, -1], toggle: { axis: [0, 1, 0], onDegrees: 10, offDegrees: -10 } },
  },
  {
    // IBM PC 5150 with its monitor (an IBM 5151: MDA card, 720x350 text, green P39 phosphor) and keyboard, all in
    // one model. Modelled with a unit of 0.1618 m (the system unit is ~51 cm wide). Boots PC DOS 1.00 from a
    // 160 KB floppy in 86Box (vms.ts PC_IBM5150). 86Box draws the MDA in neutral grey; the green is the CRT shader's tint.
    // The 720x350 picture is shown 4:3 on the tube face, as on a real 5151 (non-square pixels), so no `aspect`.
    // 'CRT Glass' is the clear, reflective glass in front of the tube.
    id: 'ibm-pc-5150', family: 'pc', name: 'IBM PC 5150', os: 'PC DOS 1.00', year: 1981, model: 'ibm-pc-5150.glb', scale: 0.1618,
    screenMesh: 'Display', screenNormal: [0, 1, 0], screenInset: 0.04, crt: IBM_5151_CRT,
    glass: { names: ['CRT Glass'], reflectivity: 0.25 },
    // The power switch is a lever on the right side: it flicks up for on and down for off (clicking it down while
    // running stops the machine hard). It hinges at its inner end, about the front-back axis.
    powerParts: ['Power Switch'], rig: false, vm: PC_IBM5150,
    power: { facing: [1, 0, 0], toggle: { axis: [0, 0, 1], onDegrees: 28, offDegrees: -28, pivot: [-0.01, 0, 0] } },
  },
  {
    // Compaq Deskpro 386 with its monitor, keyboard and mouse, all in one model (models/computers/compaq-deskpro-386,
    // built and baked in Blender). In metres, Y up, front towards +z, standing on y = 0. Runs in 86Box in its
    // standard configuration (vms.ts PC_DESKPRO386), DOS and Windows on its fixed disk. 'DP386_Monitor_Display' is the tube face and
    // 'DP386_Monitor_CRT_Glass' the clear glass in front of it. The picture is projected from the face's x
    // (right) and -y (down) rather than its UVs, whose rounded corners are squeezed; VGA's modes all fill the
    // 4:3 tube (640 x 480 with square pixels), so no `aspect`.
    id: 'compaq-deskpro-386', family: 'pc', name: 'Compaq Deskpro 386', os: 'MS-DOS 4.01, Windows 3.0', year: 1986,
    model: 'compaq-deskpro-386.glb', scale: 1,
    screenMesh: 'DP386_Monitor_Display', screenNormal: [0, 0, 1], screenInset: 0.03, crt: COMPAQ_COLOR_CRT,
    screenOptions: { project: { right: [1, 0, 0], down: [0, -1, 0] } },
    glass: { names: ['DP386_Monitor_CRT_Glass'], reflectivity: 0.25 },
    // The power switch is a rocker on the back of the power supply (left of centre, seen from the front). The
    // model has it in the on position ('I' end at the top pressed in); off tips it 12 degrees about the world
    // x axis, so the top comes out of the back. Clicking it while running switches off hard, as on the real one.
    powerParts: ['DP386_Power_Switch_Rocker', 'DP386_Label_PowerSwitch'], rig: false, vm: PC_DESKPRO386,
    power: { facing: [0, 0, -1], toggle: { axis: [1, 0, 0], onDegrees: 0, offDegrees: -12 } },
    // The two floppy drives in the front bays (front +z): drive A: the 5.25" ('DP386_Floppy_*'), drive B: the
    // 3.5" ('DP386_Floppy35_*'). A disk goes in at the middle of the slot channel's front face. The 5.25"'s latch
    // turns down over a disk that is in and a click turns it up and ejects; the 3.5"'s eject button stands out while
    // a disk is in and a click ejects (deskpro-drives.ts).
    slots: [
      { slot: 'fd0', part: 'slot', label: 'Drive A:', properName: true, aim: ['DP386_Floppy_Bezel', 'DP386_Floppy_Slot_Channel', 'DP386_Floppy_Latch'],
        mouthAim: ['DP386_Floppy_Slot_Channel'], latch: 'DP386_Floppy_Latch', depth: 0.133, out: 0.05 },
      { slot: 'fd1', part: 'slot', label: 'Drive B:', properName: true, aim: ['DP386_Floppy35_Bezel', 'DP386_Floppy35_Slot_Channel', 'DP386_Floppy35_Door'],
        mouthAim: ['DP386_Floppy35_Slot_Channel'], button: 'DP386_Floppy35_Eject' },
    ],
  },
  {
    // MITS Altair 8800 with its disk drive. The model is 3.8 units wide (the real case is 43 cm), and its root
    // node already scales by 0.0595. Only shown for now: no screen mesh, power button or VM.
    id: 'altair-8800', family: 'pc', name: 'Altair 8800', os: 'Display only', year: 1975, model: 'altair-8800.glb', scale: 1.92,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false,
  },
  {
    // TRS-80 Model I with its monitor, keyboard and cables (models/computers/radioshack-trs-80). Modelled 17 units wide for
    // the 41 cm keyboard, so 0.0238 m per unit. Runs Level II BASIC in lkesteloot/trs80 (vms.ts TRS80_MODEL_I; Tandy's ROM is the
    // user's own, files/level2.rom). The picture is on the monitor's 'Display' mesh (the tube face, single-sided, facing +z;
    // 'CRT Glass' is the clear glass in front of it). The mesh is the face's x/z plane (the units' parent turns it a
    // quarter about x, so the mesh's +z is down in the scene and its +y, the way the face looks, is the scene's +z: screenNormal
    // is in the mesh's frame, [0, 1, 0]): the picture is projected from x (right) and z (down) rather than the UVs. Its 1012 x 760 (4:3) face takes the 384 x 192 picture stretched, as the real tube did (non-square dots).
    // The keyboard is 'clavier': its key_* keys click and type (TRS80_KEY_NAMES; BREAK is Pause, CLEAR is Home). The power switch,
    // 'trs80_power_button', is at the back of the keyboard unit (faces -z): a push button that sinks towards +z and, as the
    // real one, latches (pressing it while the machine runs switches it off hard).
    id: 'trs-80', family: 'pc', name: 'TRS-80 Model I', os: 'Level II BASIC', year: 1977, model: 'radioshack-trs-80.glb', scale: 0.0238,
    screenMesh: 'Display', screenNormal: [0, 1, 0], screenInset: 0.05, crt: TRS80_CRT,
    screenOptions: { project: { right: [1, 0, 0], down: [0, 0, 1] } },
    glass: { names: ['CRT Glass'] },
    powerParts: ['trs80_power_button'], rig: false, vm: TRS80_MODEL_I,
    power: { facing: [0, 0, -1], inward: [0, 0, 1], depth: 0.003, latch: true },
    modelKeyboard: { keyboard: 'clavier', keys: TRS80_KEY_NAMES, body: ['monitor'] },
  },
  {
    // Acorn BBC Microcomputer Model B with a Cumana twin 5.25" drive to its right (models/computers/bbc-micro-model-b,
    // in metres, origin on the floor between the two: the BBC's root 'bbc_micro' at x -0.185, 'cumana_drive' at +0.2325).
    // Runs BASIC II and DFS 1.2 in jsbeeb (vms.ts BBC_MICRO_MODEL_B; the ROMs are the user's own, in files/). The model has
    // no monitor, so the Sony Trinitron PVM-1341 stands on the table behind the BBC and the drive (centred behind the pair,
    // as with the A3010), not on the lid. jsbeeb's 896 x 600 picture is stretched to the 4:3 tube.
    // The power switch is the rocker on the back plate, left end seen from the front ('bbc_power_switch', origin on its
    // pivot): modelled off (the On half at the top proud); on tips it 13.6 degrees about x, pressing the On half in.
    // The keys are not clickable: the PC keyboard types (F12 BREAK, F10 f0, End COPY, Home SHIFT LOCK).
    id: 'bbc-micro-model-b', family: 'acorn', name: 'BBC Micro Model B', os: 'BASIC II', year: 1981, model: 'bbc-micro-model-b.glb', scale: 1,
    ...tvFields('sony-pvm-1341', { gap: 0.09, behind: true, input: 'composite', inset: 0.072 }),
    powerParts: ['bbc_power_switch'], rig: false, vm: BBC_MICRO_MODEL_B,
    power: { facing: [0, 0, -1], toggle: { axis: [1, 0, 0], onDegrees: 13.6, offDegrees: 0, atOrigin: true } },
  },
  {
    // Acorn Archimedes A3010 (485 mm wide, modelled in metres), with the Sony PVM-1341 standing behind it. Runs
    // RISC OS 3.11 in Arculator (vms.ts A3010_RISCOS311; the ROM is the user's own, files/ROM311). The picture is
    // on the monitor's 'Display' mesh (the tube face, as with the PlayStation): RISC OS's 640 x 256 desktop
    // (mode 12) comes line-doubled, 640 x 512, shown at the 4:3 of the TV picture, with a wider black border than the
    // other PVM machines (screenInset 0.072) so the picture's edges (the icon bar and the * command line below it)
    // clear the curved bezel. The power switch is the rocker on the back, at the left end seen from the front
    // ('A3010_Power_Switch_Rocker', marked I / O). The model has it off (-8 degrees in Blender, O end pressed in);
    // on tips it 16 degrees about the vertical axis through its hinge (1 mm behind its box centre), pressing the
    // I end in. Clicking it while running switches off hard, as on the real one. Its key_* keys can be clicked
    // and type (A3010_KEY_NAMES; the keys are in the same model as the case, so the case's shells are what hide them).
    // The three-button mouse (Acorn's Logitech M-PG15) slides on the table to the right, on a dynamic cord from the
    // boot at its front to the static plug in the mini-DIN socket on the back (A3010_Mouse_Plug, its cord end
    // pointing out of the back). Its buttons click RISC OS's Select, Menu and Adjust: Arculator takes the left
    // button as Select, the right as Menu and the middle (an input word of its own) as Adjust. The case is the body
    // it keeps clear of (not A3010_Root, which holds the mouse itself). The cord runs round the case's back right corner and
    // along the gap behind it, which is 9 cm wide to leave room for the monitor's cables. The monitor blocks the cord and the mouse.
    id: 'a3010', family: 'acorn', name: 'Archimedes A3010', os: 'RISC OS 3.11', year: 1992, model: 'acorn-a3010.glb', scale: 1,
    ...tvFields('sony-pvm-1341', { gap: 0.09, behind: true, input: 'composite', inset: 0.072 }),
    powerParts: ['A3010_Power_Switch_Rocker'], rig: false, vm: A3010_RISCOS311,
    power: { facing: [0, 0, -1], toggle: { axis: [0, 1, 0], onDegrees: 16, offDegrees: 0, pivot: [-0.00013, 0, 0.00092] } },
    // Composite video: a phono-to-BNC lead from the phono socket on the A3010's back (x -119.2 mm, 17.3 mm up; its
    // barrel ends 2 mm out of the back face) to the PVM's LINE A VIDEO IN (on its back panel, top left seen from
    // behind), round the monitor's left. The picture goes through PAL composite (PVM_1341_COMPOSITE_CRT).
    videoLead: { from: { at: [-0.1192, 0.0173, -0.136], dir: [0, 0, -1] }, to: { at: [0.0774, 0.0975, -0.2041], dir: [0, 0, -1] }, side: -1, radius: 0.0025 },
    modelKeyboard: { keyboard: 'A3010_Root', keys: A3010_KEY_NAMES, body: ['A3010_Top_Shell', 'A3010_Bottom_Shell', 'A3010_Key_Switches'] },
    modelMouse: { mouse: 'A3010_Mouse', cable: 'A3010_Mouse_Cable_Boot', keepCable: true,
      plug: 'A3010_Mouse_Plug', plugDir: [0, 0, -1], exitHeight: 0.008, radius: 0.002, length: 0.7, nodes: 100, boxBody: true, outsideFrame: true,
      buttons: [{ name: 'A3010_Mouse_Button_Select', button: 0 }, { name: 'A3010_Mouse_Button_Menu', button: 2 }, { name: 'A3010_Mouse_Button_Adjust', button: 1 }],
      body: ['A3010_Top_Shell', 'A3010_Bottom_Shell'] },
  },
  {
    // "Add Custom PC": a PC you build yourself (src/pc-build/), starting from an empty table. The tower is assembled
    // from catalog part models (assemble.ts) and its 86Box VM generated from the same parts (pc-build/vm.ts), so it
    // has no `model` file or `vm` of its own (`model` names the case shown for a case with no model yet). The monitor
    // beside it, and so the screen settings below, are the one picked (pc-build/monitors.ts applyMonitor). This entry
    // is also the template for each saved PC's entry ('custom-pc-<buildId>', pc-build/pc-machines.ts).
    id: 'custom-pc', family: 'pc', name: 'Add Custom PC', os: 'Build your own', model: 'pc-case-vionex.glb', scale: 1,
    ...tvFields('elonex'),
    powerParts: ['Power button placeholder', 'Power button'], rig: false,
    // Once the cover is off the tower turns 25° so its open (left) side faces the viewer; the cover is set down further right to make room.
    cover: { node: 'One-piece top and side panel', screws: ['Case Screw - Left', 'Case Screw - Right', 'Case Screw - Top'], turn: 25, aside: [0.40, 0, -0.12] },
    build: true,
    // Native only: on the website it does not load at all; picking it says it is a native-only feature.
    web: 'blocked',
  },
  {
    // Intel Intellec 8 (Mod 80, 1974), modelled in metres (models/computers/intel-intellec-8/), with a Teletype
    // Model 33 ASR off its stand beside it as the console (the `monitor` slot puts it on the table to the left).
    // Runs the 1975 CP/M built from the PL/M sources (src/intellec8.ts, emulators/intellec8/); everything comes out
    // on the 33's paper at 10 characters a second. Power is the key in the front-panel lock: it turns a quarter turn.
    id: 'intellec-8', family: 'intel', name: 'Intellec 8', os: 'CP/M (1975)', year: 1974, model: 'intel-intellec-8.glb', scale: 1,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: ['INT8_Key'], rig: false,
    power: { facing: [0, 0, 1], toggle: { axis: [0, 0, 1], onDegrees: -60, offDegrees: 0 } },
    monitor: { model: 'teletype-model-33-asr-no-stand.glb', gap: 0.12 },
    view: { elevation: 0.35, pullBack: 1.25 },
    teletype: 'intellec8-cpm',
  },
  {
    // DEC PDP-7 (1964-65), modelled in metres (models/computers/dec-pdp-7/): the 3-bay cabinet with its curved
    // operator table, standing on the floor in place of the museum table. Its console is a Teletype Model 33 ASR
    // off its stand, on the right wing of the operator table (top 0.697 m up), square to the wing's back edge (33°). Runs the original PDP-7 Unix (1969)
    // (src/pdp7-machine.ts). The console POWER toggle switches it on.
    id: 'pdp-7', family: 'dec', name: 'PDP-7', os: 'Unix (1969)', year: 1965, model: 'dec-pdp-7.glb', scale: 1,
    screenNormal: [0, 0, 1], screenInset: 0,
    rig: false,
    monitor: { model: 'teletype-model-33-asr-no-stand.glb', gap: 0, place: { at: [0.476, 0.697, 0.841], yaw: -0.584 } },
    view: { elevation: 0.3, pullBack: 1.1 },
    powerParts: ['PDP7_Sw_POWER'],
    // The console POWER toggle (modelled up = on): tips down 44° to off.
    power: { facing: [0, 0, 1], toggle: { axis: [1, 0, 0], onDegrees: 0, offDegrees: 44, atOrigin: true } },
    teletype: 'pdp7-unix',
    floor: true,
    deskPaper: {
      at: [0, 0.702, 0.88], yaw: 0.12,
      lines: [
        '# PDP-7 UNIX  -  OPERATOR NOTE',
        '',
        'START',
        ' 1. Flip the POWER toggle on the console.',
        ' 2. LOGIN:    ken   RETURN',
        '    PASSWORD: ken   RETURN',
        ' 3. The prompt is @',
        '',
        'KEYS',
        ' The 33 has no lower case. Type',
        ' capitals; Unix folds them for you.',
        ' #   rub out the last character',
        '     (Backspace types it)',
        ' @   throw away the whole line',
        ' Esc gives your keyboard back; click',
        ' the 33\'s own ESC key to send ESC.',
        '',
        'COMMANDS (kept in /system)',
        ' LS [DIR]    list a directory',
        ' CAT FILE    print a file',
        ' CP A B      copy      MV A B  move',
        ' RM FILE     delete    STAT FILE',
        ' ED FILE     line editor',
        ' AS FILE     assembler',
        ' DATE        (clock reads 1970)',
        ' MOO         a number-guessing game',
        ' TTT         noughts and crosses',
        '',
        'TRY',
        ' LS SYSTEM',
        ' CAT SYS.RC',
        ' CP SYS.RC X   then   CAT X',
        '',
        'One user, one terminal, 8K words.',
      ],
    },
  },
  {
    // ENIAC (Moore School, 1946), modelled in metres (models/computers/eniac/): the 40-panel U in its 1946 Moore School
    // order, about 10.5 x 6.8 m, 2.59 m tall, floor at y = 0, its U opening towards its own +x (turned by `yaw` to face
    // +z). Display only: no screen, power or emulator; a guided tour (src/eniac-tour.ts) explains the units.
    id: 'eniac', family: 'moore', name: 'ENIAC', os: 'Guided tour', year: 1946, model: 'eniac.glb', scale: 1,
    yaw: -Math.PI / 2,
    screenNormal: [1, 0, 0], screenInset: 0,
    powerParts: [], rig: false,
    view: { elevation: 0.6, pullBack: 0.95 },
    floor: true,
    orbit: { minDistance: 0.6, maxDistance: 32 },
    light: { scale: 3.5, brightness: 1.8, followView: true },
    tour: ENIAC_TOUR,
  },
];

// The Custom PC Builder (and so its saved PCs) is for the desktop app: the website build leaves it out.
if (import.meta.env.WEB_RELEASE) MACHINES.splice(0, MACHINES.length, ...MACHINES.filter((m) => !m.build));

/** The machines in a family, in switcher order. */
export const machinesIn = (family: FamilyId) => MACHINES.filter((m) => m.family === family);

/** The machine named by ?machine=<id> in the address, else the first. */
export function machineFromUrl(): Machine {
  const id = new URLSearchParams(location.search).get('machine');
  // 'pc-tower' was the Vionex Tower, which the Custom PC replaced; both now open "Add Custom PC".
  // (Saved PCs, 'custom-pc-<buildId>', are added to MACHINES by pc-build/pc-machines.ts first.)
  return MACHINES.find((m) => m.id === (id === 'pc-tower' ? 'custom-pc' : id)) ?? MACHINES[0];
}
