// Builds that reproduce the four hand-written PC VMs (src/vms.ts PC_PVI486_WIN95, PC_P166_WIN95, PC_IBM5150,
// PC_DESKPRO386) from catalog parts; scripts/test-pc-config.mjs checks buildConfig() against their 86box.cfg.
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
  'pc-ibm5150-basic': {
    buildId: 'preset-ibm5150',
    case: 'ibm5150-unit', board: 'ibm5150-board', cpu: 'i8088-4.77',
    ram: ['ibm5150-bank-16kb', 'ibm5150-bank-16kb', 'ibm5150-bank-16kb', 'ibm5150-bank-16kb'],
    gpu: 'ibm-mda', sound: null, hdd: null, cdrom: null,
    fdd: ['fdd525-360', null],
  },
  'pc-deskpro386': {
    buildId: 'preset-deskpro386',
    case: 'deskpro386-chassis', board: 'deskpro386-board', cpu: 'i386dx-16',
    ram: ['cpq386-1mb', 'cpq386-1mb', 'cpq386-1mb', 'cpq386-1mb'],
    gpu: 'compaq-ega', sound: null, hdd: null, cdrom: null,
    fdd: ['fdd525-1.2', 'fdd35-1.44-mpf920'],
  },
};

export function newBuildId(): string {
  return `pc-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
}

export function defaultBuild(buildId = newBuildId()): Build {
  const p = PRESETS['pc-pvi486-win95'];
  return { ...p, ram: [...p.ram], fdd: [...p.fdd], buildId };
}
