// Type declarations for the script API of Computeum packages (.cpkg), API version 1.
// A package script is an ES module that exports `init(host)` and, optionally, `update(dt)` (dt in seconds).
// It runs in a sandbox: no DOM, network, storage, timers, Date or Math.random (use host.wait, host.now, host.random).
// Time limit per call: 20 ms (a manifest "limits.scriptMs" may ask for less; the app maximum is 50 ms), 500 ms for init.

type Vec3 = [number, number, number];
type Ease = 'linear' | 'easeIn' | 'easeOut' | 'easeInOut';
/** "#rrggbb", "#rgb" or a number such as 0xff8800. */
type Color = string | number;

/** A texture: a package image (host.texture), a script canvas (canvas.texture) or a media slot's label (host.media.label). */
interface Texture { readonly t: 'asset' | 'canvas' | 'label' }

interface HostNode {
  /** The role name used in the manifest "nodes" (or "model"). */
  readonly role: string;
  /** Position, rotation (Euler radians) and scale, in the node's parent frame. Assign a whole array to change it. */
  position: Vec3;
  rotation: Vec3;
  scale: Vec3;
  visible: boolean;
  /** Material of every mesh under the node (the node gets its own copy, so a lid can change without its box). */
  color: Color;
  emissive: Color;
  /** 0 to 1. */
  opacity: number;
  /** Set to host.texture(...), canvas.texture or host.media.label(slot); null clears. */
  map: Texture | null;
  /** Bounding box size when the script started, metres (world frame). Read only. */
  readonly size: Vec3;
  /** Animate position / rotation / scale; resolves when done. A later tween of the same field takes over. */
  tween(props: { position?: Vec3; rotation?: Vec3; scale?: Vec3 }, ms: number, ease?: Ease): Promise<void>;
  /**
   * Move this node under another node (null: the table) keeping where it is in the world. Resolves once the new
   * local position/rotation/scale are known, so tween from there. Use it for things that leave the object (held items).
   */
  reparent(parent: HostNode | null): Promise<void>;
}

interface TargetSpec {
  /** Text shown while the pointer is over the node. */
  hint?: string;
  click?: () => void | Promise<void>;
  /** The node that moves when the user drags (a node of this package). */
  drag?: HostNode;
  /** The node that lights up (default: the target node). */
  highlight?: HostNode;
  /** A click runs `click` even though a click would otherwise pick the object up (drag still moves it). */
  tap?: boolean;
}

interface HoldOptions {
  label?: string;
  /** Height of the held node's centre above the table when put down, metres (half its thickness). */
  rest?: number;
  /** How it lies in the hand, Euler radians: [-Math.PI / 2, 0, 0] is face up with the top edge away. */
  rotation?: Vec3;
  /** Put down on the table. */
  onPlace?: () => void;
  /** Escape pressed. Put it back yourself (reparent it under the model and tween it home). */
  onCancel?: () => void;
  /** Nodes the held node can be clicked into. */
  into?: { node: HostNode; hint?: string; fits?: boolean; onPut?: () => void }[];
}

interface ChooserRow { id: string; label: string; /** Inner SVG for a 16 x 16 icon. */ icon?: string; node: HostNode }
interface ChooserSpec {
  title?: string;
  /** The panel appears beside this node. */
  anchor?: HostNode;
  rows?: ChooserRow[];
  onPick?: (id: string) => void;
  all?: { label: string; onClick: () => void };
  actions?: { label: string; onClick: () => void }[];
}

interface MediaSlot {
  id: string;
  /** A media kind: 'floppy-3.5', 'floppy-5.25', 'cd', 'dvd', 'cassette' or 'hdd'. */
  kind: string;
  label: string;
  /** A library image is chosen for it. */
  bound: boolean;
  /** Name of that image. */
  name?: string;
  /** "in" still in the object, "out" in the hand, on the table or in a drive. */
  state: 'unbound' | 'in' | 'out';
  /** Out and in a drive (not on the table or in the hand). */
  inDrive?: boolean;
}

interface Canvas2D {
  fillStyle: string | object; strokeStyle: string | object; lineWidth: number; font: string;
  textAlign: string; textBaseline: string; globalAlpha: number;
  fillRect(x: number, y: number, w: number, h: number): void;
  strokeRect(x: number, y: number, w: number, h: number): void;
  clearRect(x: number, y: number, w: number, h: number): void;
  fillText(text: string, x: number, y: number, maxWidth?: number): void;
  strokeText(text: string, x: number, y: number): void;
  drawImage(texture: Texture, x: number, y: number, w: number, h: number): void;
  roundRect(x: number, y: number, w: number, h: number, r: number): void;
  arc(x: number, y: number, r: number, a0: number, a1: number): void;
  moveTo(x: number, y: number): void; lineTo(x: number, y: number): void;
  beginPath(): void; closePath(): void; fill(): void; stroke(): void; save(): void; restore(): void;
  translate(x: number, y: number): void; rotate(a: number): void; scale(x: number, y: number): void;
  linearGradient(x0: number, y0: number, x1: number, y1: number, stops: [number, string][]): object;
  /** Text that shrinks and wraps to fit a box. */
  fitText(text: string, x: number, y: number, w: number, h: number, opts?: { maxLines?: number; color?: string; align?: 'left' | 'center' | 'right' }): void;
}

interface Host {
  /** A node by its manifest role. "model" is the whole GLB. */
  node(role: string): HostNode;
  /** Resolves after `ms` milliseconds of scene time. */
  wait(ms: number): Promise<void>;
  /** Milliseconds since the script started. */
  now(): number;
  /** Seeded random number in [0, 1). */
  random(): number;
  log(...args: unknown[]): void;
  /** A message shown to the user. */
  notice(text: string): void;
  /** What the pointer does over a node (and everything under it). The targets registered in one frame replace all earlier ones, so when anything changes call target() again for every node you still want to be live. */
  target(node: HostNode, spec: TargetSpec): void;
  untarget(node: HostNode): void;
  /** Pick a node up into the user's hand (it must be under the table frame: reparent(null) first if it was inside the model). */
  hold(node: HostNode, options?: HoldOptions): void;
  /** Drop whatever the user holds from this object. */
  letGo(): void;
  /** Open a list of things to take (null closes it). */
  chooser(spec: ChooserSpec | null): void;
  /** Entries in the accessories menu beside Remove (replaces the previous list). */
  actions(list: { label: string; onClick: () => void }[]): void;
  /** Take this object off the table. */
  /** Take the object off the table. Its disks lying about go with it, unless `keep` is true. */
  remove(options?: { keep?: boolean }): void;
  /** Keep state across reloads (JSON data, up to 16 KB; the latest call wins). */
  save(data: unknown): void;
  /** What was saved, when the scene brings the object back (otherwise undefined), with the poses of its nodes that were lying on the table (under the table frame), relative to it. */
  readonly saved?: { data: any; poses: Record<string, { position: Vec3; rotation: Vec3 }> };
  /** A texture from the package: an "assets" key or a path (png, jpg, webp up to 8 MB). */
  texture(name: string): Texture;
  /** Up to 16 canvases of at most 2048 px, 2000 drawing calls a frame. Draw with ctx, use `texture` as a node's map. */
  canvas(width: number, height: number): { width: number; height: number; ctx: Canvas2D; texture: Texture };
  /** A sound from the package (an "assets" key or a path: ogg, mp3, wav, m4a up to 4 MB; 8 plays a second). */
  sound(name: string): { play(options?: { volume?: number; rate?: number }): void };
  media: {
    list(): MediaSlot[];
    state(slot: string): MediaSlot['state'] | undefined;
    /** Put the slot's image in the user's hand (the app says why not, for example when none is chosen). */
    take(slot: string): void;
    /** Put every disk still in the object on the table where it lies (not the hand); `done` runs when they are all out. */
    spill(done?: () => void): void;
    /** Put the slot's disk back in the object (animated, from the table or the hand; one in a drive stays). */
    putAway(slot: string): void;
    /** While true, a disk the user holds can be aimed at this object and goes into its next free slot (a slot with no disk of its own). */
    accept(on: boolean): void;
    /** Called when a slot's state changes. */
    onChange(fn: (slot: string, state: MediaSlot['state']) => void): void;
    /** The slot's image name drawn like a disk label, as a texture for a node's map. */
    label(slot: string): Texture;
  };
}

export function init(host: Host): void;
export function update(dt: number): void;
