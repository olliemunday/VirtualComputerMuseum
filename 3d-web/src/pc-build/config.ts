// Writes the 86box.cfg for a build, in the same sections, keys and order as the hand-written configs
// (vms/pc-pvi486-win95/files/86box.cfg and emulators/pc/vm/web/*/86box.cfg): [General], [Machine], the machine's
// device section, [Video], the video card's section, [Input devices], [Sound], [Network], [Hard disks] (only with
// a disk), [Floppy and CD-ROM drives]. No [Storage controllers]: every board here uses its onboard IDE.
// buildFiles() lists the ROMs and default NVRAM the build needs, as emulator path -> path under vms/pc-parts/.

import { type Build, type DeviceSection, type PartFile, getPart, findPart } from './types';

export interface ConfigOptions {
  hddFile?: string;                     // hdd_01_fn (default disks/hdd.img)
  hddGeometry?: { cylinders: number; heads: number; sectors: number };   // a library disk's CHS, instead of the part's
  floppyFn?: (string | undefined)[];    // fdd_0N_fn: image inserted in drive N at power-on
  modemPhonebook?: string;              // the modem's phonebook file (phone.ts)
}

// 86Box prints doubles with %g, so 3 is "3" and 2.5 is "2.5".
const num = (n: number) => String(n);

function section(out: string[], name: string, keys: [string, string | number][]) {
  out.push(`[${name}]`);
  for (const [k, v] of keys) out.push(`${k} = ${typeof v === 'number' ? num(v) : v}`);
  out.push('');
}

function device(out: string[], d: DeviceSection | null) {
  if (d) section(out, d.section, Object.entries(d.keys));
}

export function memSizeKB(build: Build): number {
  return build.ram.reduce((sum, id) => sum + (findPart('ram', id)?.sizeKB ?? 0), 0);
}

export function useDynarec(build: Build): boolean {
  const cpu = getPart('cpu', build.cpu), board = getPart('board', build.board);
  return cpu.dynarec === 'required' || (cpu.dynarec === 'supported' && board.dynarec);
}

export function buildConfig(build: Build, opts: ConfigOptions = {}): string {
  const board = getPart('board', build.board);
  const cpu = getPart('cpu', build.cpu);
  const gpu = findPart('gpu', build.gpu);
  const sound = findPart('sound', build.sound);
  const hdd = findPart('hdd', build.hdd);
  const cdrom = findPart('cdrom', build.cdrom);
  const out: string[] = [];

  section(out, 'General', [
    ['confirm_exit', 0], ['confirm_reset', 0], ['confirm_save', 0], ['host_cpu', 'Unknown'], ['sound_muted', 0],
  ]);
  section(out, 'Machine', [
    ['cpu_family', cpu.cpu_family],
    ['cpu_multi', cpu.cpu_multi],
    ['cpu_speed', cpu.cpu_speed],
    ['cpu_use_dynarec', useDynarec(build) ? 1 : 0],
    ['fpu_type', cpu.fpu_type],
    ['machine', board.machine],
    ['mem_size', memSizeKB(build)],
  ]);
  device(out, board.device);
  // No card: the board's built-in video when it has one.
  section(out, 'Video', [['gfxcard', gpu ? gpu.gfxcard : board.onboardVideo ? 'internal' : 'none']]);
  device(out, gpu?.device ?? null);
  section(out, 'Input devices', [
    ['keyboard_type', board.input.keyboard_type], ['mouse_type', board.input.mouse_type], ['tablet_type', 'none'],
  ]);
  section(out, 'Sound', [['sndcard', sound ? sound.sndcard : 'none']]);
  section(out, 'Network', [['net_01_link', 0]]);
  // A modem card is a Hayes modem on its serial port (86Box char device `char_modem`).
  const modem = findPart('modem', build.modem);
  if (modem) {
    section(out, 'Ports (COM & LPT)', [[`serial${modem.com}_enabled`, 1], [`serial${modem.com}_device`, 'char_modem']]);
    // The device's section is named after it and its port (device.c: "<name> #<instance>", the COM number).
    if (opts.modemPhonebook) section(out, `Standard Hayes-compliant Modem #${modem.com}`, [['phonebook_file', opts.modemPhonebook]]);
  }
  if (hdd) {
    section(out, 'Hard disks', [
      ['hdd_01_fn', opts.hddFile ?? 'disks/hdd.img'],
      ['hdd_01_ide_channel', '0:0'],
      ['hdd_01_parameters', `${(opts.hddGeometry ?? hdd).sectors}, ${(opts.hddGeometry ?? hdd).heads}, ${(opts.hddGeometry ?? hdd).cylinders}, 0, ide`],
      ['hdd_01_speed', hdd.speed],
    ]);
  }
  const drives: [string, string | number][] = [];
  build.fdd.forEach((id, i) => {
    const n = String(i + 1).padStart(2, '0');
    drives.push([`fdd_${n}_type`, findPart('fdd', id)?.type ?? 'none']);
    const fn = opts.floppyFn?.[i];
    if (fn) drives.push([`fdd_${n}_fn`, fn]);
  });
  drives.push(['fdd_host_buffering', 1]);
  if (cdrom) {
    drives.push(
      ['cdrom_01_parameters', `1, ${cdrom.bus}`],
      ['cdrom_01_ide_channel', '1:0'],
      ['cdrom_01_speed', cdrom.speed],
      ['cdrom_01_type', cdrom.type],
    );
  }
  section(out, 'Floppy and CD-ROM drives', drives);
  return out.join('\n');
}

// Every file 86Box needs for this build besides the config and the disk: emulator path -> path under
// vms/pc-parts/ (all parts share files/; package-pc-parts.sh fills it from catalog.json).
export function buildFiles(build: Build): Record<string, string> {
  const files: Record<string, string> = {};
  const add = (f: PartFile) => { files[f.path] = `files/${f.file}`; };
  const board = getPart('board', build.board);
  board.roms.forEach(add);
  if (board.defaultNvr) add(board.defaultNvr);
  findPart('gpu', build.gpu)?.roms.forEach(add);
  return files;
}
