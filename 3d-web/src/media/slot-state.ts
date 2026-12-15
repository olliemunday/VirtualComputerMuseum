// What is in which slot, per VM (pure; slots.ts keeps it in localStorage and drives the VMs).
import type { MediaKind, SlotSpec } from './types';

export type SlotEntry = { itemId: string; vmName: string; label: string };
/** vmId -> slot id -> entry. */
export type SlotState = Record<string, Record<string, SlotEntry>>;

export type SlotRef = { vmId: string; slot: string } & SlotEntry;

export function slotEntries(state: SlotState): SlotRef[] {
  return Object.entries(state).flatMap(([vmId, slots]) => Object.entries(slots).map(([slot, e]) => ({ vmId, slot, ...e })));
}

/** Where an item is (one physical disc is in one drive at most). */
export function findItem(state: SlotState, itemId: string): SlotRef | undefined {
  return slotEntries(state).find((r) => r.itemId === itemId);
}

export function setSlot(state: SlotState, vmId: string, slot: string, e: SlotEntry | null): SlotState {
  const vm = { ...(state[vmId] ?? {}) };
  if (e) vm[slot] = e; else delete vm[slot];
  const next = { ...state, [vmId]: vm };
  if (!Object.keys(vm).length) delete next[vmId];
  return next;
}

/** Clears the slot only if `itemId` is still the one in it (a swap's eject of the old item must not clear the new). */
export function clearIf(state: SlotState, vmId: string, slot: string, itemId: string): SlotState {
  return state[vmId]?.[slot]?.itemId === itemId ? setSlot(state, vmId, slot, null) : state;
}

/** Slots of these VMs that take this kind of media, hot-pluggable ones only. */
export function compatibleSlots<V extends { slots: SlotSpec[] }>(vms: V[], kind: MediaKind): { vm: V; slot: SlotSpec }[] {
  return vms.flatMap((vm) => vm.slots.filter((s) => s.hot && s.accepts.includes(kind)).map((slot) => ({ vm, slot })));
}

/** Parses stored state, dropping anything malformed. */
export function parseSlotState(text: string | null): SlotState {
  try {
    const raw = JSON.parse(text ?? '{}') as unknown;
    if (!raw || typeof raw !== 'object') return {};
    let state: SlotState = {};
    for (const [vmId, slots] of Object.entries(raw as Record<string, unknown>)) {
      if (!slots || typeof slots !== 'object') continue;
      for (const [slot, e] of Object.entries(slots as Record<string, Partial<SlotEntry>>))
        if (e && typeof e.itemId === 'string') state = setSlot(state, vmId, slot, { itemId: e.itemId, vmName: String(e.vmName ?? vmId), label: String(e.label ?? slot) });
    }
    return state;
  } catch { return {}; }
}
