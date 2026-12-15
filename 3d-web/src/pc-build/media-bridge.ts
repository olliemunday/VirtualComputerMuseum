// Keeps the parts picker's floppy choosers (picker.ts, state.ts diskInDrive) in step with the media library's slots
// (media/slots.ts), which now say what is in the custom PC's drives. The picker's images are the old
// computeum-floppies ones; the library copied them in with the same ids (media/library.ts migrate), so an id means
// the same floppy on both sides.
//  - Picked in the picker: into the running PC (slots.insert), else recorded for power on (slots.record); "none"
//    ejects. A refusal (say, it is in the other drive) puts the picker back.
//  - Slot state changed (the 3D drive, the library panel, an eject, the guest): the picker shows it.
//  - Disks chosen before the library existed (diskInDrive kept in localStorage) are recorded once.
import { library } from '../media/library';
import { slots } from '../media/slots';
import { PC_VM_ID, fddLabel, fddSlotId } from './media-slots';
import { diskInDrive, onDiskChanged, setDiskInDrive } from './state';

export function initFloppyBridge(pcName: () => string) {
  let mirroring = false;
  const inDrive = (d: number) => slots.list().find((r) => r.vmId === PC_VM_ID && r.slot === fddSlotId(d))?.itemId ?? null;
  const mirror = () => {
    mirroring = true;
    try { for (const d of [0, 1]) setDiskInDrive(d, inDrive(d)); } finally { mirroring = false; }
  };

  async function pick(d: number, id: string | null) {
    if (inDrive(d) === id) return;
    const slot = fddSlotId(d);
    if (!id) { slots.eject(PC_VM_ID, slot); mirror(); return; }
    await library.list();   // (copies in images the old manager added since)
    const item = await library.get(id);
    if (!item) { console.warn('pc-build: that floppy is not in the media library'); mirror(); return; }
    const vm = slots.vms().find((v) => v.definition.id === PC_VM_ID && v.slots.some((s) => s.id === slot));
    if (vm) {
      const r = await slots.insert(vm, slot, item);
      if (!r.ok) console.warn(`pc-build: ${r.error}`);
    } else {
      const at = slots.where(id);
      if (at && !(at.vmId === PC_VM_ID && at.slot === slot)) console.warn(`pc-build: it is in ${at.vmName} (${at.label}): eject it first`);
      else slots.record(PC_VM_ID, pcName(), slot, fddLabel(d), item);
    }
    mirror();
  }

  onDiskChanged((d, id) => { if (!mirroring) void pick(d, id); });
  slots.onChange(mirror);
  void (async () => {
    await library.list();
    for (const d of [0, 1]) {
      const id = diskInDrive(d);
      if (!id || inDrive(d) || slots.where(id)) continue;
      const item = await library.get(id);
      if (item) slots.record(PC_VM_ID, pcName(), fddSlotId(d), fddLabel(d), item);
    }
    mirror();
  })();
}
