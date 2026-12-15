// The custom PC's media slots (docs/media-plan.md), from its build: one per fitted floppy drive (fd0 = A:, fd1 = B:;
// 3.5" or 5.25" from the part) and the CD-ROM drive (cd0). cd0 is hot: a disc goes in while the PC runs when its
// tray closes on it (the 3D tray, pc-build/cd-drive.ts; or the panel's Insert); with the PC off it is recorded and in
// at power on (a disc can lie on the tray without power: the tray is worked by hand then). Pure, so
// scripts/test-pc-config.mjs can check it. Every custom PC's VM is `pc-parts` (pc-build/vm.ts), so the slot state
// (media/slots.ts) is shared by the PCs, as the old picker's disks were.
import type { SlotSpec } from '../media/types';
import { type Build, findPart } from './types';

/** VmDefinition.id of every custom PC (pc-build/vm.ts). */
export const PC_VM_ID = 'pc-parts';

export const fddSlotId = (drive: number) => `fd${drive}`;
export const fddLabel = (drive: number) => `Drive ${drive ? 'B' : 'A'}:`;
export const CDROM_SLOT_ID = 'cd0';
export const CDROM_LABEL = 'CD-ROM drive';

export function buildSlots(build: Build): SlotSpec[] {
  const out: SlotSpec[] = [];
  build.fdd.forEach((id, drive) => {
    const part = findPart('fdd', id);
    if (!part) return;
    out.push({ id: fddSlotId(drive), accepts: [part.size === '525' ? 'floppy-5.25' : 'floppy-3.5'], drive, label: fddLabel(drive), hot: true });
  });
  if (findPart('cdrom', build.cdrom)) out.push({ id: CDROM_SLOT_ID, accepts: ['cd'], drive: 0, label: CDROM_LABEL, hot: true });
  return out;
}

/** What the media scene needs of the custom PC's VM while it is off (it has no VmDefinition until power on). */
export function buildSlotsDef(build: Build, name: string): { id: string; name: string; slots: SlotSpec[] } {
  return { id: PC_VM_ID, name, slots: buildSlots(build) };
}
