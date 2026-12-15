// How the library panel (no three, works without the scene) reaches the 3D scene: media/scene.ts registers itself here.
import type { MediaItem } from './types';

export type SceneSpawner = {
  /** A machine is on show with a table to put things on. */
  ready(): boolean;
  /** This kind has a 3D model. */
  shows(kind: string): boolean;
  /** The item is on this table (or in its hand, or on a tray). */
  has(id: string): boolean;
  /** The scene has a model for it at all (also while it goes into or sits in a drive, or is still loading). */
  holds(id: string): boolean;
  /** Put it in the user's hand over the table (or, with `onTable`, straight down at that spot); `from`: its world pose to start from (where its box left it). */
  put(item: MediaItem, from?: ItemPose & { yaw: number }, onTable?: { x: number; z: number; yaw: number }): Promise<boolean>;
  /** Take it off the table. */
  remove(id: string): void;
  /** Put it back in its box (itemHomes): out of the hand or off the table, animated. False when it cannot (in a drive). */
  home(id: string): boolean;
};

/** A world pose for an item's body (media/item.ts: its origin is the disk's centre). */
export type ItemPose = { pos: import('three').Vector3; quat: import('three').Quaternion };

/** Where a disk from a package object goes back in, while that object is on the table (package/accessory.ts keeps it). */
export type ItemHome = {
  /** The object's key on the table (accessories.ts): which copy this is. */
  owner: string;
  name: string;
  /** What a held disk can be aimed at to put it back (the box; the packet it came in, out on the table), with a point over each. */
  aims(): { obj: import('three').Object3D; hover(): import('three').Vector3 }[];
  /** The disk's own place in the object (world pose for the item's body), and the height it must clear to get there. */
  seat(): (ItemPose & { clear: number }) | null;
  /** It has landed in its place: the object shows its disk there now (just before the flying one is taken away). */
  arrived?(): void;
};
export const itemHomes = new Map<string, ItemHome>();
/**
 * A package object that takes any held disk of a kind it has a free slot for (an empty floppy case). `accept` binds a free
 * slot to the item and returns the disk's home there, or the reason it cannot (`error`).
 */
export type ItemAcceptor = {
  /** The object's key on the table. */
  owner: string;
  name: string;
  aims(): { obj: import('three').Object3D; hover(): import('three').Vector3 }[];
  /** Is there a free slot for this item (and the object open)? A string says why not. */
  check(item: MediaItem): string | null;
  /** Where the item would stand in the slot it would go into (as ItemHome.seat), to hold it over that place. */
  seat?(item: MediaItem): (ItemPose & { clear: number }) | null;
  accept(item: MediaItem): ItemHome | null;
};
/** Keyed by the object's key on the table. */
export const itemAcceptors = new Map<string, ItemAcceptor>();

let spawner: SceneSpawner | null = null;
const listeners = new Set<() => void>();
export const setSceneSpawner = (s: SceneSpawner) => { spawner = s; sceneChanged(); };
/** The scene, once registered (the panel may open first, with ?media=1). */
export const sceneSpawner = () => spawner;
/** What ready/has say may have changed. */
export const sceneChanged = () => { for (const cb of listeners) cb(); };
export function onSceneChange(cb: () => void): () => void { listeners.add(cb); return () => listeners.delete(cb); }
