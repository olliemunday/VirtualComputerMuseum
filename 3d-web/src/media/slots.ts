// Per-VM slot state (what library item is in which drive), kept in localStorage, and insert/eject on the running
// VMs. A VM that is not running keeps its media: it goes in at the next power on (host.ts setBootMediaProvider).
// Keyed by VmDefinition.id (each machine has its own VM).
import { onVmMedia, setBootMediaProvider, vmsWithSlots, type MediaResult, type Vm } from '../vm/host';
import { library } from './library';
import { clearIf, findItem, parseSlotState, setSlot, slotEntries, type SlotRef, type SlotState } from './slot-state';
import type { MediaItem } from './types';

const KEY = 'computeum-media-slots';
const OWNER_KEY = 'computeum-media-slot-owners';   // vmId -> the machine whose drives hold the state (the custom PCs share one VM id)
let state: SlotState = load();
const listeners = new Set<() => void>();
/** Last thing to say about an item (refused, locked, ejected), until it next moves. */
const messages = new Map<string, string>();

/** A package's template item (package/media.ts `pkg-<package>-<slot>`): only bytes for its objects' disks, never in a drive. */
const isTemplate = (itemId: string) => itemId.startsWith('pkg-');

function load(): SlotState {
  try {
    let s = parseSlotState(localStorage.getItem(KEY));
    // (From before each object had its own disks, a package's shared disk could be in a drive: it is taken out once.)
    for (const r of slotEntries(s)) if (isTemplate(r.itemId)) s = setSlot(s, r.vmId, r.slot, null);
    return s;
  } catch { return {}; }
}
function save(next: SlotState) {
  state = next;
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private window: state lasts this page */ }
  for (const cb of listeners) cb();
}
const running = (vm: Vm) => vm.status === 'starting' || vm.status === 'running';

export const slots = {
  onChange(cb: () => void): () => void { listeners.add(cb); return () => listeners.delete(cb); },
  list: (): SlotRef[] => slotEntries(state),
  where: (itemId: string) => findItem(state, itemId),
  message: (itemId: string) => messages.get(itemId),
  /** Running VMs that have slots (and slot adapters that take media while off: the PS2's). */
  vms: () => vmsWithSlots().filter((v) => running(v) || v.insertWhileOff),
  /** What is recorded in a VM's slots (for power on): slot id -> library item. Items gone from the library are taken out. */
  bootMedia,

  async insert(vm: Vm, slot: string, item: MediaItem): Promise<MediaResult> {
    if (isTemplate(item.id)) return { ok: false, error: 'This is a package\'s master copy: use the disk from its object.' };
    const at = findItem(state, item.id);
    // Recorded in this very slot but not in the drive (not opened at power on): put it in now.
    const stale = at && at.vmId === vm.definition.id && at.slot === slot && !vm.mediaIn(slot);
    if (at && !stale) return { ok: false, error: `It is in ${at.vmName} (${at.label}): eject it first.` };
    const spec = vm.slots.find((s) => s.id === slot);
    if (!spec) return { ok: false, error: `No slot ${slot}.` };
    messages.delete(item.id);
    const before = state[vm.definition.id]?.[slot];
    save(setSlot(state, vm.definition.id, slot, { itemId: item.id, vmName: vm.definition.name, label: spec.label }));
    const r = await vm.mediaInsert(slot, item);
    if (!r.ok) {
      messages.set(item.id, r.error);
      save(setSlot(state, vm.definition.id, slot, before ?? null));
    }
    return r;
  },

  /** Records an item in a drive of a VM that is not running (the 3D tray closed by hand on it): it goes in at power on. */
  record(vmId: string, vmName: string, slot: string, label: string, item: MediaItem) {
    if (isTemplate(item.id) || findItem(state, item.id)) return;
    messages.delete(item.id);
    save(setSlot(state, vmId, slot, { itemId: item.id, vmName, label }));
  },

  /**
   * A machine is on show. Slot state is kept per VM id, which every custom PC shares: so a disk left in one PC is taken
   * out when another PC (another machine id) takes the VM over. The same machine again (a reload, a drive swap) keeps it.
   */
  claim(vmId: string, machineId: string) {
    let owners: Record<string, string> = {};
    try { owners = JSON.parse(localStorage.getItem(OWNER_KEY) ?? '{}') as Record<string, string>; } catch { /* none */ }
    if (owners[vmId] === machineId) return;
    if (owners[vmId]) for (const slot of Object.keys(state[vmId] ?? {})) slots.eject(vmId, slot);
    owners[vmId] = machineId;
    try { localStorage.setItem(OWNER_KEY, JSON.stringify(owners)); } catch { /* private window */ }
  },

  /** Ejects from a running VM (the state follows its 'ejected' event), or just takes it out of a stopped one. */
  eject(vmId: string, slot: string) {
    const vm = slots.vms().find((v) => v.definition.id === vmId);
    if (vm?.mediaIn(slot)) { vm.mediaEject(slot); return; }
    save(setSlot(state, vmId, slot, null));
  },
};

onVmMedia((vm, e) => {
  const vmId = vm.definition.id;
  const inSlot = state[vmId]?.[e.slot]?.itemId;
  if (e.type === 'rejected' || e.type === 'ejected') {
    const id = e.item?.id ?? (vm.mediaIn(e.slot) ? undefined : inSlot);
    if (!id) return;
    if (e.type === 'rejected') messages.set(id, e.reason); else messages.delete(id);
    // Not opened at power on (say, access to the file needs granting again): it stays in the drive for next time.
    if (e.type === 'rejected' && e.boot) { for (const cb of listeners) cb(); return; }
    // A refused swap leaves the old disc in: record it again.
    const still = e.type === 'rejected' ? vm.mediaIn(e.slot) : undefined;
    const spec = vm.slots.find((x) => x.id === e.slot);
    if (still && spec) save(setSlot(state, vmId, e.slot, { itemId: still.id, vmName: vm.definition.name, label: spec.label }));
    else save(clearIf(state, vmId, e.slot, id));
  } else if (inSlot) {
    if (e.locked) {
      messages.set(inSlot, vm.definition.emulator === '86box' ? 'Locked: the PC is using it. Eject it from inside the PC.'
        : vm.definition.emulator === 'snow' ? 'In use: the Mac has it. Eject it from the Mac (File > Eject, or drag it to the Trash).'
        : 'Locked: the Mac is using it. Eject it from the Mac (Put Away).');
    }
    else messages.delete(inSlot);
    for (const cb of listeners) cb();
  }
});

async function bootMedia(vmId: string): Promise<{ slot: string; item: MediaItem }[]> {
  const out: { slot: string; item: MediaItem }[] = [];
  for (const [slot, e] of Object.entries(state[vmId] ?? {})) {
    const item = await library.get(e.itemId);
    if (item) out.push({ slot, item });
    else save(setSlot(state, vmId, slot, null));   // deleted from the library meanwhile
  }
  return out;
}
setBootMediaProvider((def) => bootMedia(def.id));
