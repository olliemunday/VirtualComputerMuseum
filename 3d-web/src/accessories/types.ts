// The shapes shared by the accessories registry (src/accessories.ts) and each accessory's own module.
import type * as THREE from 'three';

/** What an accessory gets to build itself with. */
export type AccessoryContext = {
  /** Load a model from public/ (fresh geometry and materials each time: the instance owns and disposes them). */
  loadGlb(file: string): Promise<THREE.Object3D>;
  /** Parse a GLB held in memory (a package's model): the same loader and node-name fix as loadGlb. */
  parseGlb(bytes: ArrayBuffer): Promise<THREE.Object3D>;
  /** The scene's shared glossy-reflection map (frost.ts glossEnvironment) for clear film and plastics. Shared: never dispose it. */
  glossEnv: THREE.Texture;
  /** The renderer's highest texture anisotropy (for print read at a glancing angle). */
  maxAnisotropy: number;
  /**
   * Would something lying at this world box stand in anything (the machine, its peripherals, another
   * accessory) or hang off the table? `self` (the asking accessory's root) is not counted; `also` are more solids
   * to count (e.g. its own box).
   */
  blocked(box: THREE.Box3, self: THREE.Object3D, also?: THREE.Box3[]): boolean;
  /**
   * Put `item.obj` in the user's hand: it follows the pointer over the table (tinted by whether it can be put down
   * there) until a click or a lifted finger puts it down (`place`), or Esc / right-click gives it back (`cancel`).
   */
  hold(item: HandItem): void;
  /** End any hold of one of `root`'s parts at once, calling neither `place` nor `cancel` (pack away, removal). */
  letGo(root: THREE.Object3D): void;
  /** Show a contents chooser beside the accessory (replacing any shown), or close it (null). */
  choose(c: AccessoryChooser | null): void;
  /** Take this accessory (its root) off the table. */
  remove(root: THREE.Object3D): void;
  /** Say something in the hint line for a few seconds ("The drive is locked"). */
  notice(text: string, ms?: number): void;
};

/** Something held in the user's hand (AccessoryContext.hold). */
export type HandItem = {
  /** What is held: a child of the accessory's root (level and unscaled). It keeps its node name. */
  obj: THREE.Object3D;
  /** Its name in hints ("the User's Guide"). */
  label: string;
  /** Height of `obj`'s origin above the table top while it lies or stands on it, metres. */
  rest: number;
  /** Its orientation (in the root's frame) when turned `yaw` radians about the vertical. */
  quat(yaw: number): THREE.Quaternion;
  /** Where it starts (world x, z) until the pointer moves, and its starting turn. */
  start: { x: number; z: number; yaw: number };
  /** It has been put down (after a short settle). */
  place(): void;
  /** Given back (Esc, right-click): put it back where it came from, or take the accessory away. */
  cancel(): void;  /** Somewhere it can go back into instead of the table (a disk into its packet): pointing at `obj` (or its children)
   *  while holding shows `hint`, and a click there calls `put` (the hold ends without `place`). Several: the one
   *  nearest under the pointer counts (a disc held near two drives). */
  into?: IntoTarget | IntoTarget[];
};

/** Where something held can go in (HandItem.into). */
export type IntoTarget = {
  obj: THREE.Object3D;
  hint: string;
  put(): void;
  /** False: it does not go in there (the wrong kind of drive). Pointing at it shows `hint` tinted red; a click does nothing. Default true. */
  fits?: boolean;
  /** World point the held thing hovers at while aimed here (default: over obj's origin at table height). */
  hover?(): THREE.Vector3;
  /** Its turn while it hovers there (world; default: the hand's own yaw), e.g. square to a floppy drive's slot. */
  quat?(): THREE.Quaternion | null | undefined;
  /** The held thing is now aimed here (true), or no longer is (false): a Disk II lifts its latch. */
  aim?(on: boolean): void;
};

/** A small panel beside an accessory listing what can be taken out of it (the box's contents, the packet's disks). */
export type AccessoryChooser = {
  /** Panel heading. */
  title: string;
  /** The accessory's root (the chooser closes when it goes). */
  owner: THREE.Object3D;
  /** World point the panel is anchored beside (projected each frame). */
  anchor(): THREE.Vector3;
  /** What is still in it: a row each. `icon` is the inside of a 16x16 SVG drawn with currentColor strokes. */
  rows: { id: string; label: string; icon: string; obj: THREE.Object3D }[];
  /** A row was picked. */
  pick(id: string): void;
  /** The button below the rows ("Take out all disks"), if any. */
  all?: { label: string; run(): void };
  /** More buttons at the bottom ("Pack away", "Remove from table"). */
  actions?: { label: string; run(): void }[];
};

/** What the pointer is over: what a click does, what a drag moves, the hint and highlight shown while hovering. */
export type AccessoryTarget = {
  /** Short text shown while the pointer is over it ("Click to open the box"). */
  hint?: string;
  /** A click (press and release without moving) runs this. */
  click?: () => void;
  /** True: a click runs `click` even though the object could be picked up (a pile whose top disk comes off); drag still moves it. */
  tap?: boolean;
  /** A drag slides this object across the table. Its parent must be the accessory's root (level, unscaled). */
  drag?: THREE.Object3D;
  /** Lit up while hovered (its meshes' materials get a faint glow). */
  highlight?: THREE.Object3D;
};

export type AccessoryAction = { label: string; run: () => void };

/** One accessory on the table. */
export type AccessoryInstance = {
  /** Everything of it. Placed by the registry: its origin stands on the table top. Moves with no rotation or scale. */
  root: THREE.Object3D;
  /** Changes whenever anything of it moves (shadows are redrawn on change). */
  readonly version: number;
  /** An animation is running (clicks are ignored meanwhile). */
  readonly busy: boolean;
  /** Turn it `yaw` radians about the vertical (placement turns it towards the camera). Optional. */
  face?(yaw: number): void;
  /**
   * The whole of it as one thing to hold (a child of `root` that carries everything): picking it in the menu puts
   * it in the user's hand (HandItem) instead of placing it automatically. Optional.
   */
  body?: { obj: THREE.Object3D; rest: number; quat(yaw: number): THREE.Quaternion; into?(): HandItem['into'] };
  /** Advance its animations. */
  update(dt: number): void;
  /** What a pointer over `hit` (one of its meshes) can do; null for nothing. */
  target(hit: THREE.Object3D): AccessoryTarget | null;
  /** The right-click menu's first entry instead of "Remove <name>" (a disk from a box: "Pack away"). Optional. */
  removeLabel?(): string | undefined;
  /** That first entry was picked: put it away itself (animated, e.g. back into its box). False: removed at once as usual. */
  packAway?(): boolean;
  /** Entries for the accessories menu (beside "Remove"), e.g. "Pack away". */
  actions(): AccessoryAction[];
  /** The next step, as a click would do it (opening the box). False when there is none or it is busy. */
  step(): boolean;
  /** Back to how it was spawned (everything packed, closed). */
  reset(): void;
  /** Jump every running animation to its end. */
  finish(): void;
  /** Take one part out by node name into the user's hand (as picking it in the chooser does), opening what it is in first. False if it cannot be now. */
  pick?(name: string): boolean;
  /** Its state, for tests and the console. */
  state(): Record<string, unknown>;
  /**
   * It is being taken off the table for good (Remove, its script's host.remove, a cancelled first hold), just before
   * dispose: forget what it kept (its saved state, its disks). Not called when it only leaves the scene for a while
   * (the machine switched, the page closed): then only dispose runs, and it comes back as it was. Optional.
   */
  removed?(): void;
  /** Free its geometry, materials and textures (the registry takes it out of the scene). */
  dispose(): void;
};

/** How one copy is spawned. */
export type SpawnInfo = {
  /** This copy's key on the table (Accessory.id, or for a `multi` accessory `<id>#<copy>`): what it keeps is kept under it. */
  key: string;
  /** Brought back as it was left (a reload, a machine switched back), not put down new. */
  restore: boolean;
};

/** An accessory that can be put on the table (one entry of ACCESSORIES in src/accessories.ts). */
export type Accessory = {
  id: string;
  /** Name in the menu. */
  name: string;
  /** Second line in the menu (a year, a kind). */
  description: string;
  /** Line icon: the inside of an SVG on a 48x48 grid, drawn with currentColor strokes (as src/icons.ts). */
  icon: string;
  /** Model file in public/. */
  model: string;
  /** Size as spawned, metres: width (x), depth (z), height (y), about its origin (bottom centre). */
  footprint: { w: number; d: number; h: number };
  /** Room it needs beside itself once in use (room for a box's contents), metres. Spawning prefers spots with it free. */
  clearance?: { w: number; d: number };
  /** Any number of copies can be on the table, each its own thing (a package object); otherwise one at most. */
  multi?: boolean;
  spawn(ctx: AccessoryContext, info: SpawnInfo): Promise<AccessoryInstance>;
};
