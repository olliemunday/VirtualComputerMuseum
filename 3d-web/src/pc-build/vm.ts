// The VM definition for a custom build: the generated 86box.cfg, the ROMs its parts need (all from the shared
// vms/pc-parts/files/), a blank hard disk of the HDD part's geometry, and the media slots of its drives
// (pc-build/media-slots.ts). Floppies come from the media library through those slots (media/slots.ts): in the drive
// at power on (86Box gets them on its first pass, before the BIOS looks), swapped while it runs. They are no longer
// copied in as extra disks. CD-ROM discs (single-file ISO / raw images) go the same way, into the ATAPI drive on the
// secondary IDE master (config.ts), which starts empty.
// Storage follows the plan's Decisions: disk changes under `${buildId}-hdd-${hddId}` (the installed OS survives
// swapping anything but the disk), NVRAM under `${buildId}-nvr-${boardId}`; a floppy's changes follow the floppy
// (the library's overlay, media/io-worker.ts).

import { PC_PVI486_WIN95, type VmDefinition, type VmDisk } from '../vms';
import type { Build } from './types';
import { findPart, getPart } from './types';
import { buildConfig, buildFiles } from './config';
import { library } from '../media/library';
import { nativeStore } from '../vm/native';
import { PC_VM_ID, buildSlots } from './media-slots';
import { phonebookFile } from './phone';

export type BuildVm = {
  def: VmDefinition;
  extraFiles: Record<string, ArrayBuffer>;
};

export async function makeBuildVm(build: Build): Promise<BuildVm> {
  const board = getPart('board', build.board);
  const hdd = findPart('hdd', build.hdd);
  // A library disk image (made in the desktop app) replaces the PC's own blank disk and brings its own geometry.
  const img = hdd && build.hddImage && nativeStore() ? await library.get(build.hddImage) : undefined;
  const imgFile = img?.files[0]?.source;
  const own = img?.geometry && imgFile?.type === 'native' ? { geometry: img.geometry, path: `media/${imgFile.path}` } : null;
  // A modem gets the phonebook with the museum ISP's number (phone.ts).
  const modem = !!findPart('modem', build.modem);
  const extraFiles: Record<string, ArrayBuffer> = {};
  if (modem) extraFiles['modem/phonebook.txt'] = new TextEncoder().encode(phonebookFile()).buffer as ArrayBuffer;
  const cfg = buildConfig(build, {
    hddFile: 'disks/hdd.img',
    ...(own ? { hddGeometry: own.geometry } : {}),
    ...(modem ? { modemPhonebook: '/modem/phonebook.txt' } : {}),
  });
  const disks: VmDisk[] = own
    ? [{ name: 'hdd.img', blank: own.geometry, storageKey: `${build.buildId}-img-${build.hddImage}`, native: own.path }]
    : hdd
    ? [{ name: 'hdd.img', blank: { cylinders: hdd.cylinders, heads: hdd.heads, sectors: hdd.sectors }, storageKey: `${build.buildId}-hdd-${hdd.id}`, native: `${build.buildId}/hdd-${hdd.id}.img` }]
    : [];
  const def: VmDefinition = {
    id: PC_VM_ID,
    storageKey: build.buildId,
    savedFilesKey: `${build.buildId}-nvr-${board.id}`,
    name: `Custom PC (${board.name})`,
    emulator: '86box',
    wasmUrl: PC_PVI486_WIN95.wasmUrl,
    ...(PC_PVI486_WIN95.singleThreaded ? { singleThreaded: PC_PVI486_WIN95.singleThreaded } : {}),
    files: buildFiles(build),
    disks,
    args: ['-P', '/', '-R', '/roms', '-N'],
    savedFiles: ['nvr/'],
    slots: buildSlots(build),
  };
  return { def, extraFiles: { ...extraFiles, '86box.cfg': new TextEncoder().encode(cfg).buffer as ArrayBuffer } };
}
