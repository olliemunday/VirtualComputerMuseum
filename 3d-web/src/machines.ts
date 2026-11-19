// The Macs this page can show: the 3D model, the parts of it the page drives, and the VM it runs.
// The page opens on ?machine=<id> (default: the first); the switcher (switcher.ts) changes it in place.
// The order here is the order in the switcher.
import type { SlideDriveSpec } from './slide-drive';
import type { HingedLidSpec } from './hinged-lid';
import type { CaseCoverSpec } from './case-cover';
import { IMAC_G3_OS9, IMAC_G4_OSX, MAC_128K_SYSTEM1, PC_DESKPRO386, PC_IBM5150, PC_P166_WIN95, PC_PVI486_WIN95, PS1_OPENBIOS, PSP_HOMEBREW, DREAMCAST_TEST, DREAMCAST_BIOS, DREAMCAST_SA2, C64_BASIC, PET_2001_BASIC, APPLE_II, NEXT_CUBE_NEXTSTEP, A3010_RISCOS311, type VmDefinition } from './vms';
import { IMAC_G3_CRT, MAC_128K_CRT, IBM_5151_CRT, COMPAQ_COLOR_CRT, PVM_1341_CRT, PVM_1341_COMPOSITE_CRT, COMMODORE_1702_CRT, PET_2001_CRT, APPLE_MONITOR_CRT, NEXT_MEGAPIXEL_CRT, PANASONIC_TV_CRT, type CrtOptions } from './crt';
import type { ScreenOptions } from './screen';
import type { PowerOptions } from './power';
import type { MetalSpec } from './metal';
import { GAMECUBE_DEFAULT, type GameCubeConfig } from './gamecube';
import { NEXT_KEY_NAMES, A3010_KEY_NAMES, type KeyNames } from './desk-keyboard';
import glbVersions from './glb-versions.gen';

/** The groups the switcher offers first; a machine belongs to one. The order here is the switcher's order. */
export type FamilyId = 'apple' | 'acorn' | 'commodore' | 'next' | 'nintendo' | 'sega' | 'sony' | 'pc' | 'intel';
export const FAMILIES: { id: FamilyId; name: string }[] = [
  { id: 'apple', name: 'Apple' },
  { id: 'acorn', name: 'Acorn' },
  { id: 'commodore', name: 'Commodore' },
  { id: 'next', name: 'NeXT' },
  { id: 'nintendo', name: 'Nintendo' },
  { id: 'sega', name: 'Sega' },
  { id: 'sony', name: 'Sony' },
  { id: 'pc', name: 'PC' },
  { id: 'intel', name: 'Intel' },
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
  /** A tray-loading CD drive made of plain nodes that slide out, with an eject button on the front (slide-drive.ts). */
  slideDrive?: SlideDriveSpec;
  /** A top-loading disc lid that pops up on a hinge when its eject button is pressed (hinged-lid.ts). */
  lid?: HingedLidSpec;
  /** Names of the objects that make up the power button. */
  powerParts: string[];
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
  /** Keyboard and mouse, set on the table in front of the machine. */
  peripherals?: Peripherals;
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
   * The tower can also be a custom PC built from catalog parts (src/pc-build/): in Custom mode main.ts shows the
   * tower assembled from part models (assemble.ts) instead of `model`, and the parts picker is offered.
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
  monitor?: { model: string; gap: number; /** Stand it behind the machine (centred) instead of to its left; `gap` is then front to back. */ behind?: boolean; /** Model units -> metres, when the model is not in metres (default 1). */ scale?: number };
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
  /** How the home view frames a machine with no screen: height of the view direction (default 0.3) and how far back (default 1.35). */
  view?: { elevation?: number; pullBack?: number };
  /** The VM it runs; none for a machine that is only shown. */
  vm?: VmDefinition;
  /** Other VMs it can run instead, picked with ?vm=<id> (the Dreamcast: the BIOS menu with an empty tray). */
  vmOptions?: VmDefinition[];
  /** The original iPhone: runs the iPhone OS 1.0 emulator (src/phone.ts); the screen is touched directly. */
  phone?: boolean;
  /** A Nintendo GameCube: runs Dolphin (src/gamecube.ts) with this configuration; the power button starts it. */
  gamecube?: GameCubeConfig;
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
};

export type ModelKeyboard = {
  /** The keyboard: its key_* children are the keys (or those `keys` names). */
  keyboard: string;
  /** Keys named other than key_<name> (see desk-keyboard.ts). */
  keys?: KeyNames;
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
    screenMesh: 'Display Output', screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: ['Power | white push button', 'Power | printed standby symbol'],
    rig: true, vm: IMAC_G4_OSX,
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
    screenMesh: 'iMac_G3_Screen_Display', screenNormal: [0, 1, 0], screenInset: 0.0325, crt: IMAC_G3_CRT,
    powerParts: ['iMac_G3_Power_Button'],
    // The tray comes out of the front (+z) about 12 cm: the drawer, the plate on its front, and the face panel
    // behind the plate (a piece of the case mesh, by its material).
    slideDrive: { tray: ['iMac_G3_CD_Tray_Drawer', 'iMac_G3_CD_Tray'], trayMaterials: ['drive_inner_mat'], button: 'iMac_G3_CD_Eject_Button', direction: [0, 0, 1], travel: 0.12 },
    rig: false, vm: IMAC_G3_OS9,
    // The keyboard and mouse are nodes of the model (modelled in cm too, standing on y = 0, front towards +z). The mouse
    // cable plugs into the USB socket on the keyboard's right-hand end and the keyboard's goes to the I/O door on the
    // iMac's right side: it runs from the socket behind the door out through the gap along the door's bottom edge.
    ioDoor: { door: 'iMac_G3_IO_Door', maxDegrees: 100, occluders: ['iMac_G3_Base', 'iMac_G3_Rear_Shell', 'iMac_G3_Keyboard', 'iMac_G3_Mouse'] },
    modelMouse: { mouse: 'iMac_G3_Mouse', cable: 'iMac_G3_Mouse_Cable_Boot', keepCable: true,
      plug: 'iMac_G3_Keyboard_USB_Ports', plugDir: [1, 0, 0], plugKind: 'usb', plugUpright: true, exitHeight: 0.003, radius: 0.0017,
      body: ['iMac_G3'], cableBody: ['iMac_G3_Keyboard'], blockers: ['iMac_G3_Keyboard', 'iMac_G3_Base'] },
    modelKeyboard: { keyboard: 'iMac_G3_Keyboard', cable: 'iMac_G3_Keyboard_Cable_Boot', to: 'iMac_G3_IO_USB_2', toDir: [1, 0, 0], gap: { door: 'iMac_G3_IO_Door', along: 0.855, up: 0.0085 },
      exitHeight: 0.0095, radius: 0.0022, body: ['iMac_G3'] },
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
    rig: false,
    // The mouse is a node of the model, plugged into the port on the back, left of centre (as seen from
    // the front: x ~ +0.077). The static cord ('Mousechord') runs from the plug out the back and round
    // the right of the machine to the mouse; the dynamic cable replaces it. The cord is ~4 mm thick and
    // leaves the mouse 9 mm above the desk.
    modelMouse: { mouse: 'Mouse', cable: 'Mousechord', plug: 'Mouseplug', plugDir: [0, 0, -1], exitHeight: 0.0093, radius: 0.002,
      body: ['Computer', 'CRT Glass', 'Display', 'Display Seal', 'Floppy Drive 1', 'Power Button'], blockers: ['Keyboard'] },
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
    powerParts: ['Lock Button'], rig: false, phone: true,
    metals: [
      // Object_32 and the chrome bezel round the outside (Object_13): the iMac G4's mirror-polished arm
      // finish, reflecting the live scene seen from the middle of the phone (the bezel's centre).
      { material: 'Material.014', roughness: 0.03, reflect: 1, color: 0xb4b2ae },
      { material: 'Material.015', roughness: 0.12, reflect: 1, color: 0xb4b2ae, mirror: 'Object_13' },
    ],
  },
  {
    // iPhone 4 (115 mm tall), modelled 4.86 units tall. Only shown for now: no VM.
    id: 'iphone-4', family: 'apple', name: 'iPhone 4', os: 'Display only', year: 2010, model: 'apple-iphone-4.glb', scale: 0.0237,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false,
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
    // monitor on top, with the clear 'screen' glass just in front of it. The power supply block ('power_block',
    // behind the machine) is the power button, as the C64's adapter is. Its disk drives are decoration.
    id: 'apple-ii', family: 'apple', name: 'Apple II', os: 'Applesoft BASIC', year: 1977, model: 'apple-ii.glb', scale: 1,
    screenMesh: 'screen', screenNormal: [0, 0, 1], screenInset: 0.03, crt: APPLE_MONITOR_CRT,
    powerParts: ['power_block'], rig: false, vm: APPLE_II,
    power: { inward: [0, -1, 0], depth: 0.0008, latch: true },
  },
  {
    // Modelled in metres (90 x 148 mm, as the real one). Only shown for now: no screen mesh, power button or VM.
    id: 'gameboy', family: 'nintendo', name: 'Game Boy', os: 'Display only', year: 1989, model: 'nintendo-gameboy.glb', scale: 1,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false,
  },
  // The Nintendo GameCube, in Dolphin (src/gamecube.ts, emulators/gamecube/). Listed once its model is in public/
  // (build.sh records every public/*.glb). Ready except for the names below, which depend on the model: set
  // `scale`, the TV's screen mesh and the console's power button. As the PlayStation, it plays on the Trinitron
  // PVM; the picture is 640x480 (4:3), or 16:9 with `gamecube: { widescreen: true }` (and `aspect: 16 / 9`).
  ...(glbVersions['nintendo-gamecube.glb'] ? [{
    id: 'gamecube', family: 'nintendo', name: 'GameCube', os: 'Dolphin', year: 2001, model: 'nintendo-gamecube.glb', scale: 1,
    screenMesh: 'Display', screenOn: 'monitor', screenNormal: [0, 0, 1], screenInset: 0.03, crt: PVM_1341_CRT,
    screenOptions: { aspect: 4 / 3, project: { right: [1, 0, 0], down: [0, -1, 0] } },
    powerParts: ['Power Button'], rig: false,
    power: { inward: [0, -1, 0], depth: 0.0018, latch: true },
    monitor: { model: 'sony-trinitron-pvm-1341.glb', gap: 0.05 },
    gamecube: GAMECUBE_DEFAULT,
  } satisfies Machine] : []),
  {
    // Modelled in metres (190 x 195 mm, as the real one). Runs Flycast with the real BIOS and Sonic Adventure 2
    // (vms.ts DREAMCAST_SA2: the user's own media, linked into vms/ by emulators/dreamcast/vm/link-media.py). As the PlayStation, it stands beside a TV, a small Panasonic CRT
    // (modelled in centimetres) whose 'Display' mesh is the tube face ('CRT Glass' is the glass in front of it).
    // The console's 'Power Button' switches it on and off and its 'Power LED' shows it is on (playstation-panel.ts).
    // Its 'Eject Button' (top, right) pops the lid: 'Door Axis' sits on the hinge at the back and carries the 'Door'.
    id: 'dreamcast', family: 'sega', name: 'Dreamcast', os: 'Sonic Adventure 2', year: 1998, model: 'dreamcast.glb', scale: 1,
    screenMesh: 'Display', screenOn: 'monitor', screenNormal: [0, 0, 1], screenInset: 0.03, crt: PANASONIC_TV_CRT,
    screenOptions: { aspect: 4 / 3, project: { right: [1, 0, 0], down: [0, -1, 0] } },
    // ?vm=dreamcast-bios: the BIOS menu with an empty tray; ?vm=dreamcast-test: the HLE BIOS test pattern
    // (needs no media).
    powerParts: ['Power Button'], rig: false, vm: DREAMCAST_SA2, vmOptions: [DREAMCAST_BIOS, DREAMCAST_SA2, DREAMCAST_TEST],
    // On top of the console, front left: it sinks straight down, and pressing it again switches the console off.
    power: { inward: [0, -1, 0], depth: 0.0012, latch: true },
    lid: { nodes: ['Door Axis'], button: 'Eject Button', openDegrees: 60, pressDepth: 0.0012 },
    monitor: { model: 'panasonic-crt-1.glb', gap: 0.06, scale: 0.01 },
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
    // Modelled in metres. Runs OpenBIOS (no BIOS, no disc) in SwanStation (vms.ts PS1_OPENBIOS). The picture is
    // on the monitor's 'Display' mesh (the tube face, facing +z; 'CRT Glass' is the glass in front of it); the
    // console's own 'Power Button' switches it on and off, its 'Reset Button' resets it and its 'Power LED' shows it is on
    // (playstation-panel.ts).
    id: 'playstation', family: 'sony', name: 'PlayStation', os: 'OpenBIOS', year: 1994, model: 'playstation.glb', scale: 1,
    screenMesh: 'Display', screenOn: 'monitor', screenNormal: [0, 0, 1], screenInset: 0.03, crt: PVM_1341_CRT,
    // The Display mesh's UVs are turned a quarter turn (u runs bottom to top), so the picture is projected from the
    // mesh's own x (right) and -y (down) instead, and kept at the 4:3 of a TV picture.
    screenOptions: { aspect: 4 / 3, project: { right: [1, 0, 0], down: [0, -1, 0] } },
    powerParts: ['Power Button'], rig: false, vm: PS1_OPENBIOS,
    // On top of the console: it sinks straight down, and pressing it again switches the console off.
    power: { inward: [0, -1, 0], depth: 0.0018, latch: true },
    // The lid (cap and its decals) pops up when the eject button (top, right) is pressed (hinged-lid.ts).
    lid: { nodes: ['ps1_cap', 'ps1_cap_decals'], button: 'Eject Button', openDegrees: 50, pressDepth: 0.012 },
    // The Sony Trinitron PVM-1341 CRT.
    monitor: { model: 'sony-trinitron-pvm-1341.glb', gap: 0.05 },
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
    // denisstephane, CC BY 4.0 (see credits); decimated in models/commodore-pet. Runs BASIC 1 in VICE's xpet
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
    // one model. Modelled with a unit of 0.1618 m (the system unit is ~51 cm wide). Runs ROM Cassette BASIC (no
    // disks) in 86Box (vms.ts PC_IBM5150). 86Box draws the MDA in neutral grey; the green is the CRT shader's tint.
    // The 720x350 picture is shown 4:3 on the tube face, as on a real 5151 (non-square pixels), so no `aspect`.
    // 'CRT Glass' is the clear, reflective glass in front of the tube.
    id: 'ibm-pc-5150', family: 'pc', name: 'IBM PC 5150', os: 'Cassette BASIC', year: 1981, model: 'ibm-pc-5150.glb', scale: 0.1618,
    screenMesh: 'Display', screenNormal: [0, 1, 0], screenInset: 0.04, crt: IBM_5151_CRT,
    glass: { names: ['CRT Glass'], reflectivity: 0.25 },
    // The power switch is a lever on the right side: it flicks up for on and down for off (clicking it down while
    // running stops the machine hard). It hinges at its inner end, about the front-back axis.
    powerParts: ['Power Switch'], rig: false, vm: PC_IBM5150,
    power: { facing: [1, 0, 0], toggle: { axis: [0, 0, 1], onDegrees: 28, offDegrees: -28, pivot: [-0.01, 0, 0] } },
  },
  {
    // Compaq Deskpro 386 with its monitor, keyboard and mouse, all in one model (models/compaq-deskpro-386,
    // built and baked in Blender). In metres, Y up, front towards +z, standing on y = 0. Runs in 86Box in its
    // standard configuration (vms.ts PC_DESKPRO386), no disks yet. 'DP386_Monitor_Display' is the tube face and
    // 'DP386_Monitor_CRT_Glass' the clear glass in front of it. The picture is projected from the face's x
    // (right) and -y (down) rather than its UVs, whose rounded corners are squeezed; EGA's 640 x 350 fills the
    // 4:3 tube (non-square pixels), so no `aspect`.
    id: 'compaq-deskpro-386', family: 'pc', name: 'Compaq Deskpro 386', os: 'No disk', year: 1986,
    model: 'compaq-deskpro-386.glb', scale: 1,
    screenMesh: 'DP386_Monitor_Display', screenNormal: [0, 0, 1], screenInset: 0.03, crt: COMPAQ_COLOR_CRT,
    screenOptions: { project: { right: [1, 0, 0], down: [0, -1, 0] } },
    glass: { names: ['DP386_Monitor_CRT_Glass'], reflectivity: 0.25 },
    // The power switch is a rocker on the back of the power supply (left of centre, seen from the front). The
    // model has it in the on position ('I' end at the top pressed in); off tips it 12 degrees about the world
    // x axis, so the top comes out of the back. Clicking it while running switches off hard, as on the real one.
    powerParts: ['DP386_Power_Switch_Rocker', 'DP386_Label_PowerSwitch'], rig: false, vm: PC_DESKPRO386,
    power: { facing: [0, 0, -1], toggle: { axis: [1, 0, 0], onDegrees: 0, offDegrees: -12 } },
  },
  {
    // MITS Altair 8800 with its disk drive. The model is 3.8 units wide (the real case is 43 cm), and its root
    // node already scales by 0.0595. Only shown for now: no screen mesh, power button or VM.
    id: 'altair-8800', family: 'pc', name: 'Altair 8800', os: 'Display only', year: 1975, model: 'altair-8800.glb', scale: 1.92,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false,
  },
  {
    // TRS-80 Model I with its monitor, keyboard and cables. Modelled 17 units wide for the 41 cm keyboard, so
    // 0.0238 m per unit. Only shown for now: no screen mesh, power button or VM.
    id: 'trs-80', family: 'pc', name: 'TRS-80 Model I', os: 'Display only', year: 1977, model: 'radioshack-trs-80.glb', scale: 0.0238,
    screenNormal: [0, 0, 1], screenInset: 0,
    powerParts: [], rig: false,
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
    screenMesh: 'Display', screenOn: 'monitor', screenNormal: [0, 0, 1], screenInset: 0.072, crt: PVM_1341_COMPOSITE_CRT,
    screenOptions: { aspect: 4 / 3, project: { right: [1, 0, 0], down: [0, -1, 0] } },
    powerParts: ['A3010_Power_Switch_Rocker'], rig: false, vm: A3010_RISCOS311,
    power: { facing: [0, 0, -1], toggle: { axis: [0, 1, 0], onDegrees: 16, offDegrees: 0, pivot: [-0.00013, 0, 0.00092] } },
    monitor: { model: 'sony-trinitron-pvm-1341.glb', gap: 0.09, behind: true },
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
    // A beige tower, in metres, Y up, front towards +z, with the Elonex CRT beside it showing the
    // picture. Runs Windows 95 in 86Box on the ASUS PVI-486SP3 DX4-100 its 3D parts show (vms.ts
    // PC_PVI486_WIN95); ?vm=pc-p166-win95 picks the Pentium 166 VM instead.
    id: 'pc-tower', family: 'pc', name: 'Vionex Tower', os: 'Windows 95', model: 'pc-tower-3.glb', scale: 1,
    screenMesh: 'Display', screenOn: 'monitor', screenNormal: [0, 0, 1], screenInset: 0.03,
    powerParts: ['Power button placeholder'], rig: false, vm: PC_PVI486_WIN95, vmOptions: [PC_PVI486_WIN95, PC_P166_WIN95],
    monitor: { model: 'elonex-monitor.glb', gap: 0.08 },
    // Once the cover is off the tower turns 25° so its open (left) side faces the viewer; the cover is set down further right to make room.
    cover: { node: 'One-piece top and side panel', screws: ['Case Screw - Left', 'Case Screw - Right', 'Case Screw - Top'], turn: 25, aside: [0.40, 0, -0.12] },
    build: true,
  },
  // ---- Intel processors, shown at their real size on the table (models/intel-*, sized in Blender). Only shown:
  // no screen, power button or VM. They lie flat (the Celeron and Pentium II cartridges stand on its edge connector), so the
  // home view looks down on them from well back, with room for the placard beside them.
  ...([
    ['intel-8088', 'Intel 8088 & 8087', 'CPU + maths co-processor', 1979, 'intel-8088.glb'],
    ['intel-80186', 'Intel 80186', '16-bit embedded CPU', 1982, 'intel-80186.glb'],
    ['intel-80286', 'Intel 80286', '16-bit CPU', 1982, 'intel-80286.glb'],
    ['intel-i386', 'Intel 386', '32-bit CPU', 1985, 'intel-i386-pga132.glb'],
    ['intel-486dx-50', 'Intel 486DX-50', '32-bit CPU', 1991, 'intel-486dx-50mhz-cpu.glb'],
    ['intel-486-dx2', 'Intel 486DX2', 'Clock-doubled CPU', 1992, 'intel-486-dx2.glb'],
    ['intel-overdrive', 'Intel486 OverDrive', 'Upgrade CPU', 1992, 'intel-overdrive-66-pga168.glb'],
    ['intel-pentium', 'Intel Pentium 133', 'Superscalar CPU', 1995, 'intel-pentium.glb'],
    ['intel-pentium-ii', 'Intel Pentium II', 'Slot 1 cartridge CPU', 1997, 'intel-pentium-ii.glb'],
    ['intel-celeron-333', 'Intel Celeron 333', 'Slot 1 CPU', 1998, 'intel-celeron-333-slot-1.glb'],
  ] as const).map(([id, name, os, year, model]): Machine => ({
    id, family: 'intel', name, os, year, model, scale: 1,
    screenNormal: [0, 0, 1], screenInset: 0, powerParts: [], rig: false,
    view: id === 'intel-celeron-333' || id === 'intel-pentium-ii' ? { elevation: 0.35, pullBack: 2.2 } : { elevation: 0.9, pullBack: 3.6 },
  })),
];

/** The machines in a family, in switcher order. */
export const machinesIn = (family: FamilyId) => MACHINES.filter((m) => m.family === family);

/** The machine named by ?machine=<id> in the address, else the first. */
export function machineFromUrl(): Machine {
  const id = new URLSearchParams(location.search).get('machine');
  return MACHINES.find((m) => m.id === id) ?? MACHINES[0];
}
