// Builds that reproduce the hand-written PC VMs (src/vms.ts PC_PVI486_WIN95, PC_P166_WIN95) from catalog parts;
// scripts/test-pc-config.mjs checks buildConfig() against their 86box.cfg.
// DEFAULT_BUILD is what a new custom tower starts with: the stock PVI-486 parts under a new buildId.

import type { Build } from './types';

export const PRESETS: Record<string, Build> = {
  'pc-pvi486-win95': {
    buildId: 'preset-pvi486',
    case: 'vionex-babyat', board: 'asus-pvi486sp3', cpu: 'i486-dx4-100',
    ram: ['simm72-16mb', 'simm72-16mb'],
    gpu: 'cl-gd5428-sspro-vlb', sound: 'sb16', hdd: 'ide-540mb-win95', cdrom: '86cd-4x',
    fdd: ['fdd35-1.44-mpf920', null],
  },
  'pc-p166-win95': {
    buildId: 'preset-p166',
    case: 'vionex-babyat', board: 'msi-ms5119', cpu: 'pentium-166',
    ram: ['simm72-8mb', 'simm72-8mb', null, null],
    gpu: 's3-trio64vp-stealth64v-pci', sound: 'sb16', hdd: 'ide-540mb-win95', cdrom: null,
    fdd: ['fdd35-1.44-mpf920', null],
  },
  'pc-v12p-pentium': {
    buildId: 'preset-v12p',
    case: 'vionex-babyat', board: 'acer-v12p', cpu: 'pentium-od-133',
    ram: ['simm72-16mb', 'simm72-16mb', null, null],
    gpu: 's3-trio64vp-stealth64v-pci', sound: 'sb16', hdd: 'ide-540mb-win95', cdrom: '86cd-4x',
    fdd: ['fdd35-1.44-mpf920', null],
  },
  'pc-v60n-pentiumpro': {
    buildId: 'preset-v60n',
    case: 'generic-atx-tower', board: 'acer-v60n', cpu: 'pentiumpro-133',
    ram: ['dimm168-64mb', 'dimm168-64mb', null, null],
    gpu: 's3-trio64vp-stealth64v-pci', sound: null, hdd: 'ide-1.2gb', cdrom: '86cd-4x',
    fdd: ['fdd35-1.44-mpf920', null],
  },
  'pc-v62x-pentium2': {
    buildId: 'preset-v62x',
    case: 'generic-atx-tower', board: 'acer-v62x', cpu: 'pentium2-233',
    ram: ['dimm168-64mb', 'dimm168-64mb', null, null],
    gpu: 's3-trio64vp-stealth64v-pci', sound: null, hdd: 'ide-1.2gb', cdrom: '86cd-4x',
    fdd: ['fdd35-1.44-mpf920', null],
  },
  'pc-cubx-celeron': {
    buildId: 'preset-cubx',
    case: 'generic-atx-tower', board: 'asus-cubx', cpu: 'celeron-233',
    ram: ['dimm168-128mb', 'dimm168-128mb', null, null],
    gpu: 'virge-gx2-agp', sound: null, hdd: 'ide-1.2gb', cdrom: '86cd-4x',
    fdd: ['fdd35-1.44-mpf920', null],
  },
};

export function newBuildId(): string {
  return `pc-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
}

export function defaultBuild(buildId = newBuildId()): Build {
  const p = PRESETS['pc-pvi486-win95'];
  return { ...p, ram: [...p.ram], fdd: [...p.fdd], buildId };
}
