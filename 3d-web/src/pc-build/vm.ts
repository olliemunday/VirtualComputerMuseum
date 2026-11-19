// The VM definition for a custom build: the generated 86box.cfg, the ROMs its parts need (all from the shared
// vms/pc-parts/files/), a blank hard disk of the HDD part's geometry, and every kept floppy image as an extra disk.
// Storage follows the plan's Decisions: disk changes under `${buildId}-hdd-${hddId}` (the installed OS survives
// swapping anything but the disk), NVRAM under `${buildId}-nvr-${boardId}`, floppy images under `floppy-${id}`.

import { PC_PVI486_WIN95, type VmDefinition, type VmDisk } from '../vms';
import type { Build } from './types';
import { findPart, getPart } from './types';
import { buildConfig, buildFiles } from './config';
import { diskInDrive } from './state';
import { floppyEmuPath, floppyFileName, listFloppyImages } from './floppy-images';

export type BuildVm = {
  def: VmDefinition;
  extraFiles: Record<string, ArrayBuffer>;
  extraDisks: (VmDisk & { data: ArrayBuffer })[];
  /** Image ids available to floppyInsert while this VM runs (those kept when it started). */
  images: Set<string>;
};

export async function makeBuildVm(build: Build): Promise<BuildVm> {
  const board = getPart('board', build.board);
  const hdd = findPart('hdd', build.hdd);
  const images = await listFloppyImages();
  const ids = new Set(images.map((i) => i.id));
  const inserted = [0, 1].map((d) => { const id = diskInDrive(d); return id && ids.has(id) && build.fdd[d] ? floppyEmuPath(id) : undefined; });
  const cfg = buildConfig(build, { hddFile: 'disks/hdd.img', floppyFn: inserted });
  const disks: VmDisk[] = hdd
    ? [{ name: 'hdd.img', blank: { cylinders: hdd.cylinders, heads: hdd.heads, sectors: hdd.sectors }, storageKey: `${build.buildId}-hdd-${hdd.id}` }]
    : [];
  const def: VmDefinition = {
    id: 'pc-parts',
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
  };
  return {
    def,
    extraFiles: { '86box.cfg': new TextEncoder().encode(cfg).buffer as ArrayBuffer },
    extraDisks: images.map((i) => ({ name: floppyFileName(i.id), data: i.data, storageKey: `floppy-${i.id}` })),
    images: ids,
  };
}
