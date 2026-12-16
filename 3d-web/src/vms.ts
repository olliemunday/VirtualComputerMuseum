// The virtual machines this page can run. Each one names its emulator, the files the emulator needs
// and its disks; the data lives under vms/<id>/ (served at /vms/ by server/).
// esbuild's file loader turns these imports into the URL of the hashed copy in dist/assets/.
import dingusppcWasm from './vm/emulators/dingusppc.wasm';
import pcWasm from './vm/emulators/86Box.wasm';
import snowWasm from './vm/emulators/snow.wasm';
import previousWasm from './vm/emulators/previous.wasm';
import ps1Wasm from './vm/emulators/swanstation.wasm';
import pspWasm from './vm/emulators/ppsspp.wasm';
import pspStWasm from './vm/emulators/ppsspp-st.wasm';
import dreamcastWasm from './vm/emulators/flycast.wasm';
import viceWasm from './vm/emulators/vice.wasm';
import xpetWasm from './vm/emulators/xpet.wasm';
import arculatorWasm from './vm/emulators/arculator.wasm';
import apple2Wasm from './vm/emulators/apple2.wasm';
import altoWasm from './vm/emulators/alto.wasm';
import bbcWasm from './vm/emulators/bbc.wasm';
import trs80Wasm from './vm/emulators/trs80.wasm';
import sgiWasm from './vm/emulators/sgi.wasm';
import nesWasm from './vm/emulators/nes.wasm';
import snesWasm from './vm/emulators/snes.wasm';
import genesisWasm from './vm/emulators/genesis.wasm';
import type { SlotSpec } from './media/types';

/**
 * A disk the emulator sees as /disks/<name> (86Box) or opens by name. One of:
 * - a chunked image on the server: `manifest` + `chunks` folder under vms/<id>/;
 * - `blank`: an empty disk of that geometry (C*H*S*512 bytes), made up on the page; reads as zeros until written;
 * - `data`: the whole image in memory (a floppy image the user supplied, from IndexedDB); not on the server.
 * Writes are kept in the browser under `storageKey` (default: the VM's storageKey, else its id; src/vm/disk-overlay.ts).
 */
export type VmDisk = { name: string; storageKey?: string } & (
  | { manifest: string; chunks: string }
  /** `native`: in the desktop app, kept as a raw file under the data folder's disks/ (src/vm/native-disk.ts); elsewhere the blank disk's browser overlay. */
  | { blank: { cylinders: number; heads: number; sectors: number }; native?: string }
  | { data: ArrayBuffer }
);

export type VmDefinition = {
  id: string;
  /**
   * Names the browser storage of the disk changes and saved files (default `id`), so a generated machine can
   * load its files from a shared folder (vms/<id>/) and still keep its own disks and NVRAM.
   */
  storageKey?: string;
  /** The storage key of `savedFiles` only (default storageKey ?? id): the custom PC's NVRAM is kept per board. */
  savedFilesKey?: string;
  name: string;
  /** Key into the worker's emulator table (src/vm/worker.ts). */
  emulator: 'dingusppc' | '86box' | 'flycast' | 'ppsspp' | 'previous' | 'snow' | 'swanstation' | 'vice' | 'xpet' | 'arculator' | 'apple2' | 'alto' | 'bbc' | 'trs80' | 'sgi' | 'nes' | 'snes' | 'genesis';
  wasmUrl: string;
  /**
   * A threaded build's single-threaded twin (key into the worker's table, and its wasm), used when the page
   * can't run threads (not cross-origin isolated) or with ?vm_st=1.
   */
  singleThreaded?: { emulator: string; wasmUrl: string };
  /** Files placed in the emulator's working directory: emulator file name -> path under vms/<id>/. */
  files: Record<string, string>;
  /**
   * Like `files`, but a file that is not there (HTTP 404) is left out instead of failing the start: files the
   * user supplies, which the emulator reports clearly when missing (the A3010's RISC OS ROM).
   */
  optionalFiles?: Record<string, string>;
  /** Disk images: the name the emulator opens, and where its contents come from (VmDisk). */
  disks: VmDisk[];
  args: string[];
  /**
   * Files (or folders, ending in '/') the emulator rewrites while it runs, kept in the browser with the
   * disk changes (src/vm/saved-files.ts); the packaged copy in `files` is used only when none is saved.
   */
  savedFiles?: string[];
  /** Media library slots (docs/media-plan.md): what the media panel can put in this VM's drives. */
  slots?: SlotSpec[];
};

/** DingusPPC's iMacs: the tray CD-ROM drive (media go in while running; worker-media.ts). */
const IMAC_CD_SLOTS: SlotSpec[] = [{ id: 'cd0', accepts: ['cd'], drive: 0, label: 'CD-ROM', hot: true }];

// The iMac G4 shown in the scene. DingusPPC has no iMac G4 board, so this is its iMac G3 machine
// (G3 boot ROM, ATI Rage Pro) with a G4 (7400) CPU: 256 MB, Mac OS X 10.1.5, 1024x768 from the
// firmware onwards. Keep in sync with ../emulators/mac/vm/vm.json.
export const IMAC_G4_OSX: VmDefinition = {
  id: 'imac-g4-osx-10.1',
  name: 'iMac G4 (Mac OS X 10.1.5)',
  emulator: 'dingusppc',
  wasmUrl: dingusppcWasm,
  files: {
    'iMac-G3-233-Boot.rom': 'files/iMac-G3-233-Boot.rom',
    '113-32900-004_Apple_MACH64.bin': 'files/ATI-Mach64.rom',
    'apm_all_drivers.bin': 'files/apm_all_drivers.bin',
    'nvram.bin': 'files/nvram.bin',
    'pram.bin': 'files/pram.bin',
  },
  disks: [{ name: 'Mac OS X 10.1.5 HD', manifest: 'disk/manifest.json', chunks: 'disk/chunks' }],
  args: [
    '--bootrom', 'iMac-G3-233-Boot.rom', '--realtime',
    '--hdd_img', 'Mac OS X 10.1.5 HD',
    '--rambank1_size', '256', '--machine', 'imacg3', '--gfxmem_size', '8', '--cpu', '7400',
    // The iMac's built-in display has no sense lines; it is identified over DDC.
    '--mon_id', '7',
  ],
  slots: IMAC_CD_SLOTS,
};

// iMac G3 (233 MHz, Bondi) running Mac OS 9.2.2, as in Infinite Mac's DingusPPC iMac G3: G3 (750) CPU,
// 256 MB (two 128 MB banks), ATI Rage Pro, 800x600. Its NVRAM is Infinite Mac's untouched iMac G3 one (emulators/mac/vm/data/iMac-G3-233-nvram-os9.bin).
// The disk has its own partition map and drivers; Open Firmware finds the blessed System Folder.
export const IMAC_G3_OS9: VmDefinition = {
  id: 'imac-g3-os9',
  name: 'iMac G3 (Mac OS 9)',
  emulator: 'dingusppc',
  wasmUrl: dingusppcWasm,
  files: {
    'iMac-G3-233-Boot.rom': 'files/iMac-G3-233-Boot.rom',
    '113-32900-004_Apple_MACH64.bin': 'files/ATI-Mach64.rom',
    'apm_all_drivers.bin': 'files/apm_all_drivers.bin',
    'nvram.bin': 'files/nvram.bin',
    'pram.bin': 'files/pram.bin',
  },
  disks: [{ name: 'Mac OS 9 HD', manifest: 'disk/manifest.json', chunks: 'disk/chunks' }],
  args: [
    '--bootrom', 'iMac-G3-233-Boot.rom', '--realtime',
    '--hdd_img', 'Mac OS 9 HD',
    '--rambank1_size', '128', '--machine', 'imacg3', '--gfxmem_size', '8', '--cpu', '750',
    '--mon_id', '7',
  ],
  slots: IMAC_CD_SLOTS,
};

// A Pentium 166 PC running Windows 95 OSR2, in 86Box with its wasm JIT: MSI MS-5119 (i430FX, Award
// BIOS), 16 MB, S3 Trio64V+, Sound Blaster 16, a 520 MB IDE disk. The files, the CMOS settings and
// the disk come from emulators/pc/vm/web/ (package.sh puts them in vms/pc-p166-win95/). 86Box's VM
// folder is the emulator's root directory, so its config and NVRAM sit there and the disk is
// disks/win95.img, the page's chunked disk (src/wasm/host_js.c). The ROMs are user-supplied and must
// stay on this machine.
export const PC_P166_WIN95: VmDefinition = {
  id: 'pc-p166-win95',
  name: 'Pentium 166 (Windows 95)',
  emulator: '86box',
  wasmUrl: pcWasm,
  files: {
    '86box.cfg': 'files/86box.cfg',
    'nvr/ms5119_451pg.nvr': 'files/ms5119_451pg.nvr',
    'roms/machines/ms5119/MS-5120.BIN': 'files/MS-5120.BIN',
    'roms/video/s3/Diamond Stealth64 Video 2001 (S3 Trio64V+ PCI).bin': 'files/stealth64v_2001.bin',
  },
  disks: [{ name: 'win95.img', manifest: 'disk/manifest.json', chunks: 'disk/chunks' }],
  // -P VM folder, -R ROM folder, -N no confirmation dialogs.
  args: ['-P', '/', '-R', '/roms', '-N'],
  // 86Box writes the CMOS settings (BIOS setup) to nvr/<machine>.nvr every 2 emulated seconds when they
  // changed, and the flash BIOS's data to nvr/ on exit. 86box.cfg is not kept: without a settings UI
  // it only ever gets the values it was started with.
  savedFiles: ['nvr/'],
};

// An ASUS PVI-486SP3 (SiS 496/497, Award 4.51PG 06/25/96) running Windows 95 OSR2 in 86Box, matching the
// 3D tower's parts: Intel DX4-100 (33 MHz x3), 32 MB, Diamond SpeedStar PRO VLB (Cirrus Logic GD5428, 2 MB,
// SpeedStar PRO BIOS), Sound Blaster 16, a 544 MB IDE disk (63/16/1054) in LBA mode (527/32/63, set in the
// saved CMOS). The disk is a copy of the P166 VM's with the MBR partition type changed from 0x0C to 0x0B
// (FAT32 using CHS): this BIOS has no INT 13h extensions, so with 0x0C the boot stops at "Disk I/O error".
// 86box.cfg has the dynarec off (cpu_use_dynarec = 0): with the wasm JIT on this 486 the boot hangs after
// the BIOS summary screen; the interpreter keeps 100% speed and reaches the desktop in about 1.5 minutes.
// emulators/pc/vm/web/package-pvi486.sh puts the files and disk in vms/pc-pvi486-win95/ (notes there).
// The ROMs are user-supplied and must stay on this machine.
export const PC_PVI486_WIN95: VmDefinition = {
  id: 'pc-pvi486-win95',
  name: 'ASUS PVI-486SP3 DX4-100 (Windows 95)',
  emulator: '86box',
  wasmUrl: pcWasm,
  files: {
    '86box.cfg': 'files/86box.cfg',
    'nvr/486sp3c.nvr': 'files/486sp3c.nvr',
    'roms/machines/486sp3c/SI4I0306.AWD': 'files/SI4I0306.AWD',
    'roms/video/cirruslogic/Diamond SpeedStar PRO VLB v3.04.bin': 'files/speedstar_pro_vlb_v304.bin',
  },
  disks: [{ name: 'win95.img', manifest: 'disk/manifest.json', chunks: 'disk/chunks' }],
  args: ['-P', '/', '-R', '/roms', '-N'],
  savedFiles: ['nvr/'],
};

// The IBM PC 5150 (1981): 8088 at 4.77 MHz, 64 KB, IBM CGA, PC keyboard, one single-sided
// 160 KB 5.25" drive with IBM PC DOS 1.00 (the disk it could be bought with at launch). ROM BASIC stays on:
// DOS's BASIC.COM and BASICA.COM need it. Files from emulators/pc/vm/web/package-5150.sh (ROMs user-supplied,
// keep local). The 5150 has no CMOS, so nothing is saved.
export const PC_IBM5150: VmDefinition = {
  id: 'pc-ibm5150-basic',
  name: 'IBM PC 5150 (PC DOS 1.00)',
  emulator: '86box',
  wasmUrl: pcWasm,
  files: {
    '86box.cfg': 'files/86box.cfg',
    'roms/machines/ibmpc/BIOS_IBM5150_19OCT81_5700671_U33.BIN': 'files/bios.bin',
    'roms/machines/ibmpc/ibm-basic-1.00.rom': 'files/basic.rom',
    'roms/video/mda/mda.rom': 'files/mda.rom',
  },
  disks: [{ name: 'pcdos100.img', manifest: 'disk/manifest.json', chunks: 'disk/chunks' }],
  args: ['-P', '/', '-R', '/roms', '-N'],
};

// The Compaq Deskpro 386 (1986) in its standard configuration: Intel 386DX at 16 MHz, 4 MB system board
// (86Box models only the 4 MB board: at 1 MB the BIOS's memory test fails), a VGA card (IBM VGA: the
// original Compaq EGA draws Windows 3.0 at 640x350, tall pixels on a 4:3 tube) driving the Compaq Color Monitor, AT keyboard, a 1.2 MB 5.25"
// and a 1.44 MB 3.5" floppy drive, Compaq BIOS 05/10/88 (the 09/04/86 one predates 1.44 MB drives). A 32 MB fixed
// disk (Compaq type 3, 615/6/17) on a WD1003 controller holds MS-DOS 4.01 and Windows 3.0 (type WIN at C:\>), with
// a Microsoft serial mouse on COM1. Files from emulators/pc/vm/web/package-deskpro386.sh (ROMs user-supplied, keep local). The CMOS comes set
// up for this configuration, as Compaq's SETUP diskette leaves it (deskpro386/make-cmos.py); without it POST
// stops at error 162. 86Box writes changes to nvr/deskpro386.nvr, kept in the browser.
export const PC_DESKPRO386: VmDefinition = {
  id: 'pc-deskpro386',
  name: 'Compaq Deskpro 386',
  emulator: '86box',
  wasmUrl: pcWasm,
  files: {
    '86box.cfg': 'files/86box.cfg',
    'nvr/deskpro386.nvr': 'files/deskpro386.nvr',
    'roms/machines/deskpro386/1988-05-10.json.bin': 'files/bios.bin',
    'roms/video/vga/ibm_vga.bin': 'files/vga.bin',
  },
  disks: [{ name: 'dos.img', manifest: 'disk/manifest.json', chunks: 'disk/chunks' }],
  args: ['-P', '/', '-R', '/roms', '-N'],
  savedFiles: ['nvr/'],
  // A CMOS saved before the fixed disk went in has no drive type: start a new folder.
  savedFilesKey: 'pc-deskpro386-hd',
  // Drive A: the 1.2 MB 5.25" (fdd_01), drive B: the 1.44 MB 3.5" (fdd_02).
  slots: [
    { id: 'fd0', accepts: ['floppy-5.25'], drive: 0, label: 'Drive A:', hot: true },
    { id: 'fd1', accepts: ['floppy-3.5'], drive: 1, label: 'Drive B:', hot: true },
  ],
};

// A Macintosh 128K (68000, 128 KB, 512x342 monochrome) in Snow (the prebuilt module from Infinite Mac). It starts
// with its drive empty (the blinking question-mark disk): floppies go in from the media library, while it runs or
// before power on (worker-media.ts, media/snow-floppy-swap.ts). Snow reads the whole image when it goes in and never
// writes it back, so changes on a floppy last until the Mac ejects it. The mouse is relative (--use-mouse-deltas),
// as the page sends deltas.
export const MAC_128K_SYSTEM1: VmDefinition = {
  id: 'mac-128k-system1',
  name: 'Macintosh 128K (System 1.0)',
  emulator: 'snow',
  wasmUrl: snowWasm,
  files: { 'Mac-128K.rom': 'files/Mac-128K.rom' },
  disks: [],
  args: ['--rom', 'Mac-128K.rom', '--gestalt-id', '1', '--ram-size', '131072', '--use-mouse-deltas'],
  slots: [{ id: 'fd0', accepts: ['floppy-3.5'], drive: 0, label: 'Floppy drive', hot: true }],
};

// A Sony PlayStation (SCPH-1001 class) in SwanStation (emulators/ps1/vm/): interpreter CPU, software GPU,
// pad 1 on the keyboard (arrows = D-pad, Z/X/A/S = Cross/Circle/Square/Triangle, Enter = Start, Shift = Select,
// Q/W/E/R = L1/R1/L2/R2). No BIOS: the core boots OpenBIOS, which shows a rotating cube with no disc.
// Discs come from the media library (a .cue with its .bin tracks, .chd, .bin, .iso ...): dropped into the console under
// its lid (machines.ts `slots`), or put in from the media panel, while it runs or before power on (media/psx-cd-swap.ts,
// the core's libretro disk control in emulators/ps1/vm/src/swanstation_main.c). A disc in at power on boots; one put in
// later into a console that has had no disc since power on resets it, so it boots too; a later one is a disc swap. The
// core reads the image through workerApi.disks. A Sony BIOS would go in `files` as bios.bin (kept local).
export const PS1_OPENBIOS: VmDefinition = {
  id: 'ps1-openbios',
  name: 'Sony PlayStation (OpenBIOS)',
  emulator: 'swanstation',
  wasmUrl: ps1Wasm,
  files: {},
  disks: [],
  args: [],
  slots: [{ id: 'cd0', accepts: ['cd'], drive: 0, label: 'CD drive', hot: true }],
};

// A Sony PSP (PSP-2000, 480x272 @ 59.94 Hz) in PPSSPP's libretro core (emulators/psp/vm/): the IR interpreter
// and the software renderer, drawing on 4 pthreads (?vm_args=--threads=N for another count, 0 to draw on the
// emulator's thread; the single-threaded build ppsspp-st as the fallback), with a frontend of its own
// (emulators/psp/vm/src/ppsspp_main.c).
// The PSP has no boot screen, so it runs a program: the PSPSDK's gu/cube sample (BSD licence; the prebuilt copy
// in external-sources/ppsspp/pspautotests/demos/cube.pbp, put in vms/psp-homebrew/files/ by
// build-ppsspp-wasm.sh web). Keys: arrows = D-pad, Z/X/A/S = Cross/Circle/Square/Triangle, Q/W = L/R,
// Enter = Start, Shift = Select, I/J/K/L = analog stick. Another homebrew .pbp/.elf/.prx, or an .iso/.cso, goes
// in `files` (a big ISO as a chunked disk, read through workerApi.disks by its file name) and its name in `args`.
// With no content (`args: []`) the screen says that no game is loaded.
export const PSP_HOMEBREW: VmDefinition = {
  id: 'psp-homebrew',
  name: 'Sony PSP (PSPSDK cube sample)',
  emulator: 'ppsspp',
  wasmUrl: pspWasm,
  singleThreaded: { emulator: 'ppsspp-st', wasmUrl: pspStWasm },
  files: { 'cube.pbp': 'files/cube.pbp' },
  disks: [],
  args: ['/cube.pbp'],
};

// A Sega Dreamcast in Flycast's libretro core (emulators/dreamcast/vm/): the SH4 and ARM7 interpreters (no dynarec)
// and the GLES3 renderer on WebGL2 in the emulator worker, with a frontend of its own
// (emulators/dreamcast/vm/src/flycast_main.cpp). No Sega BIOS: Flycast's HLE BIOS (reios) boots the content directly,
// and without content there is nothing to boot. So it runs a test program generated locally
// (emulators/dreamcast/vm/make-test-elf.py, a hand-assembled SH4 ELF that draws a moving colour gradient straight
// into the framebuffer), put in vms/dreamcast-test/files/. Keys: arrows = D-pad, Z/X/A/S = A/B/X/Y, Q/W = L/R
// triggers, Enter = Start. A disc later: a .cdi/.gdi/.chd in `files` (or a big one as a chunked disk, read through
// workerApi.disks by its file name) and its name in `args`. dc_boot.bin + dc_flash.bin in `files` (kept local) would
// replace the HLE BIOS.
export const DREAMCAST_TEST: VmDefinition = {
  id: 'dreamcast-test',
  name: 'Sega Dreamcast (Flycast, test pattern)',
  emulator: 'flycast',
  wasmUrl: dreamcastWasm,
  files: { 'test-pattern.elf': 'files/test-pattern.elf' },
  disks: [],
  args: ['/test-pattern.elf'],
};

// The Dreamcast with the user's own BIOS (dc_boot.bin + dc_flash.bin) and an empty tray: it boots to the system
// menu. The media stay in emulators/dreamcast/Dreamcast/ (local, never published); emulators/dreamcast/vm/link-media.py
// symlinks them into vms/dreamcast-bios/ and vms/dreamcast-sa2/. The frontend moves the two files into dc/ for the
// core, in MEMFS, so the flash and the settings the BIOS writes are not kept. Picked with ?vm=dreamcast-bios.
export const DREAMCAST_BIOS: VmDefinition = {
  id: 'dreamcast-bios',
  name: 'Sega Dreamcast (BIOS, empty tray)',
  emulator: 'flycast',
  wasmUrl: dreamcastWasm,
  files: { 'dc_boot.bin': 'files/dc_boot.bin', 'dc_flash.bin': 'files/dc_flash.bin' },
  disks: [],
  args: [],
};

// Sonic Adventure 2 (Europe, the user's own redump: a .cue and three .bin tracks, Track 3 is 1.18 GB) booting through
// the real BIOS. The .cue is a file in MEMFS; each track is a plain-file disk (vms/dreamcast-sa2/disc/trackN.json with
// "file", a symlink to the user's .bin), read with Range requests by 3d-web/src/vm/disk.ts and reached by the core
// through the frontend's libretro VFS (workerApi.disks, by file name), so the image is never held in memory.
const SA2_CUE = 'Sonic Adventure 2 (Europe) (En,Ja,Fr,De,Es).cue';
const sa2Track = (n: number) => ({
  name: `Sonic Adventure 2 (Europe) (En,Ja,Fr,De,Es) (Track ${n}).bin`, manifest: `disc/track${n}.json`, chunks: 'disc',
});
export const DREAMCAST_SA2: VmDefinition = {
  id: 'dreamcast-sa2',
  name: 'Sega Dreamcast (Sonic Adventure 2)',
  emulator: 'flycast',
  wasmUrl: dreamcastWasm,
  files: { 'dc_boot.bin': 'files/dc_boot.bin', 'dc_flash.bin': 'files/dc_flash.bin', [SA2_CUE]: `files/${SA2_CUE}` },
  disks: [sa2Track(1), sa2Track(2), sa2Track(3)],
  args: [`/${SA2_CUE}`],
};

// An Apple //e (Enhanced: 65C02, 128 KB with the extended 80-column card, 80 columns, NTSC colour) in AppleWin-rs
// (emulators/apple2/vm/): its emulation crates built to plain wasm, with a small frontend (src/lib.rs) and the
// worker module apple2.js. The ROMs are compiled into the wasm (AppleWin-rs ships them), so there are no files.
// A Disk II controller in slot 6 with two drives (the media slots below): with no disk in drive 1 it spins at power on
// until a disk goes in, or RESET drops to Applesoft BASIC at the ] prompt, as a real //e does. The PC keyboard types
// directly (Esc, Return, arrows, Backspace = DELETE; Alt/Cmd left = Open Apple, right = Closed Apple).
export const APPLE_II: VmDefinition = {
  id: 'apple-ii',
  name: 'Apple //e (Applesoft BASIC)',
  emulator: 'apple2',
  wasmUrl: apple2Wasm,
  files: {},
  disks: [],
  args: [],
  // The Disk II controller in slot 6 and its two drives (apple2.js reads a whole image in on insert).
  slots: [
    { id: 'fd0', accepts: ['floppy-5.25'], drive: 0, label: 'Drive 1', hot: true },
    { id: 'fd1', accepts: ['floppy-5.25'], drive: 1, label: 'Drive 2', hot: true },
  ],
};

// A Xerox Alto II (1K control store ROM, 128 KB, the 608 x 808 portrait display) in ContrAlto (external-sources/Contralto2,
// C# on the .NET WebAssembly runtime, emulators/alto/vm/). `wasmUrl` is an empty placeholder: the runtime loads its own
// files from /alto/_framework/ (public/alto/), see the worker module alto.js. The ROMs go into the runtime's in-memory
// file system and the disk is the Bravo X 5.4 disk (disk0.dsk): the Alto Executive, then `Bravo` for the word processor.
// Writes to the disk are not kept. Keys are PC scan codes (Backquote/ArrowLeft = the Alto's left-arrow key, ArrowDown = LF,
// F1-F3 = the three blank keys, F5-F9 = the keyset); the mouse buttons are Alto left / middle / right.
export const ALTO_BRAVOX: VmDefinition = {
  id: 'alto-bravox',
  name: 'Xerox Alto (Bravo X)',
  emulator: 'alto',
  wasmUrl: altoWasm,
  files: {
    ...Object.fromEntries('C0 C1 C2 C3 U52 U53 U54 U55 U60 U61 U62 U63 U64 U65 U70 U71 U72 U73 U74 U75'.split(' ').map((n) => [`ROM/AltoII/${n}`, `files/ROM/AltoII/${n}`])),
    'ROM/ACSOURCE.NEW': 'files/ROM/ACSOURCE.NEW',
    'ROM/ACSOURCE.OLD': 'files/ROM/ACSOURCE.OLD',
    'disk0.dsk': 'files/disk0.dsk',
  },
  disks: [],
  args: [],
};
// A Commodore 64 (PAL, 6510, 64 KB, VIC-II, SID) in VICE 3.10's x64sc (emulators/c64/vm/): the headless UI with
// a web frontend (emulators/c64/vm/src/vice_web.c). No disks and no drive (the 1541 is off), so it powers up to
// BASIC V2's READY prompt. The keyboard is mapped by position to the C64's (Esc = RUN/STOP, Tab/Ctrl = CTRL,
// Alt/Cmd = Commodore, Home = CLR/HOME, Backspace = DEL; the full table is in vice_web.c and the README).
// The three ROMs ship with VICE (GPL) and are in vms/c64-basic/files/. -default ignores any vicerc, and
// -config /nonexistent keeps VICE from reading or saving one; nothing is saved.
export const C64_BASIC: VmDefinition = {
  id: 'c64-basic',
  name: 'Commodore 64 (BASIC V2)',
  emulator: 'vice',
  wasmUrl: viceWasm,
  files: {
    'C64/kernal-901227-03.bin': 'files/kernal-901227-03.bin',
    'C64/basic-901226-01.bin': 'files/basic-901226-01.bin',
    'C64/chargen-901225-01.bin': 'files/chargen-901225-01.bin',
  },
  disks: [],
  args: [
    '-default', '-config', '/nonexistent/vicerc', '-directory', '/',
    '-kernal', 'kernal-901227-03.bin', '-basic', 'basic-901226-01.bin', '-chargen', 'chargen-901225-01.bin',
    '-sounddev', 'web', '-soundrate', '48000', '-drive8type', '0', '-VICIIfilter', '0', '+VICIIdsize',
  ],
};

// A Commodore PET 2001 (the 2001-8N: 6502 at 1 MHz, 8 KB, 40 x 25 monochrome text, graphics keyboard) in VICE
// 3.10's xpet (emulators/c64/vm/), with the same web frontend as the C64 (vice_web.c picks the PET keyboard by
// machine_class). `-model 2001` loads the original ROMs: BASIC 1, kernal 1 and the 2001's editor and character
// set; it powers up to "*** COMMODORE BASIC *** 7167 BYTES FREE" and READY. The PET's digits are only on its
// keypad, so the keyboard is mapped by character, as printed on the PC's keys (Shift+2 = @, Shift+' = ", digits
// type digits; Esc = RUN/STOP, Tab = RVS, Home = CLR/HOME, Backspace = DEL; the table is in vice_web.c and the
// README). VICE draws white on black (white.vpl, after -model's 2001-blueish.vpl); the CRT's tint
// (crt.ts PET_2001_CRT) gives the 2001's bluish-white phosphor. The 384 x 216 picture includes CRTC border.
// No drive (no ROMs; the IEEE drives would log "ROM image not found", harmless). The ROMs ship with VICE (GPL)
// and are in vms/pet-2001-basic/files/; nothing is saved.
export const PET_2001_BASIC: VmDefinition = {
  id: 'pet-2001-basic',
  name: 'Commodore PET 2001 (BASIC 1)',
  emulator: 'xpet',
  wasmUrl: xpetWasm,
  files: {
    'PET/kernal-1.901439-04-07.bin': 'files/kernal-1.901439-04-07.bin',
    'PET/basic-1.901439-09-05-02-06.bin': 'files/basic-1.901439-09-05-02-06.bin',
    'PET/edit-1-n.901439-03.bin': 'files/edit-1-n.901439-03.bin',
    'PET/characters-1.901447-08.bin': 'files/characters-1.901447-08.bin',
    'PET/white.vpl': 'files/white.vpl',
  },
  disks: [],
  args: [
    '-default', '-config', '/nonexistent/vicerc', '-directory', '/', '-model', '2001', '-CRTCpalette', 'white',
    '-sounddev', 'web', '-soundrate', '48000', '-drive8type', '0', '-CRTCfilter', '0', '+CRTCdsize',
  ],
};

// NeXTcube (68040 at 25 MHz, 64 MB, 2-bit greyscale MegaPixel display at 1120 x 832) running NeXTStep 2.2 in
// Previous, the prebuilt module from Infinite Mac (src/vm/emulators/previous.*). The emulator takes no
// arguments: it reads its settings from previous.cfg, made from Infinite Mac's PreviousConfig.txt with the
// values its configToPreviousConfig() uses for a NeXTcube (ROM Rev 2.5 v66, NBIC, booting from SCSI).
// The disk is Infinite Mac's NeXTStep 2.2 HD image (its GitHub release next-disk-images-2025-08-14),
// chunked with ../emulators/mac/vm/rechunk.py. Previous expects a file for every disk named in its
// settings, so an empty one stands in for it; the data itself comes through workerApi.disks.
export const NEXT_CUBE_NEXTSTEP: VmDefinition = {
  id: 'next-cube-nextstep-2.2',
  name: 'NeXTcube (NeXTStep 2.2)',
  emulator: 'previous',
  wasmUrl: previousWasm,
  files: {
    'previous.cfg': 'files/previous.cfg',
    'NeXT-Rev_2.5_v66.rom': 'files/NeXT-Rev_2.5_v66.rom',
    'NeXTStep 2.2 HD.dsk': 'files/placeholder.empty',
  },
  disks: [{ name: 'NeXTStep 2.2 HD.dsk', manifest: 'disk/manifest.json', chunks: 'disk/chunks' }],
  args: [],
};

// An Acorn Archimedes A3010 (ARM250 at 12 MHz, MEMC1a, 2 MB, 82C711 with a 1.6 MB floppy drive, no hard disc)
// running RISC OS 3.11 in Arculator 2.2 (emulators/acorn/vm/): its core with a web frontend
// (emulators/acorn/vm/src/arculator_web.c) in place of the wx/SDL GUI. It boots to the RISC OS desktop from ROM
// (no disc in the drive). The machine is set by files/a3010.cfg (Arculator's machine config) and files/arc.cfg
// (global: drive noise off). The ROM is the user's own and is not shipped: files/ROM311, the 2 MB RISC OS 3.11
// image (one file; a set split in several parts goes in concatenated in alphabetical order, as Arculator loads
// them). Without it the frontend reports "RISC OS 3.11 ROM not found" and stays idle. arcrom_ext is Arculator's
// support module ROM (HostFS etc.; part of Arculator, GPL), cmos.bin its RISC OS 3 default CMOS for the 82C711
// machines (cmos/riscos3_new), kept in the browser once RISC OS changes it (savedFiles). The PC keyboard is mapped
// by position to the Archimedes keyboard (Arculator's own table); the left mouse button is Select, the right
// is Menu (Win/Cmd keys are Menu too); Adjust is not mapped.
export const A3010_RISCOS311: VmDefinition = {
  id: 'a3010-riscos311',
  name: 'Acorn A3010 (RISC OS 3.11)',
  emulator: 'arculator',
  wasmUrl: arculatorWasm,
  files: {
    'arc.cfg': 'files/arc.cfg',
    'configs/a3010.cfg': 'files/a3010.cfg',
    'roms/arcrom_ext': 'files/arcrom_ext',
    'cmos/a3010.riscos3_new.cmos.bin': 'files/cmos.bin',
    ...Object.fromEntries(['motor', 'motoroff', 'motoron', 'seek1i', 'seek1o', 'seek2i', 'seek2o', 'seek3i', 'seek3o', 'stepi', 'stepo']
      .map((n) => [`ddnoise/35/${n}.wav`, `files/ddnoise/${n}.wav`])),
  },
  optionalFiles: { 'roms/riscos311/ROM311': 'files/ROM311' },
  disks: [],
  args: [],
  savedFiles: ['cmos/a3010.riscos3_new.cmos.bin'],
};

// A BBC Micro Model B (6502A at 2 MHz, 32 KB, MOS 1.20, BASIC II, Acorn DFS 1.2 on the 8271 disc controller, two drives, PAL
// MODE 7 start-up) in jsbeeb (external-sources/jsbeeb, emulators/bbc/vm/): plain JavaScript run in the emulator worker, so
// `wasmUrl` is an empty placeholder (as for the Alto) and bbc.js (emulators/bbc/vm/build-bbc-web.sh web) is the whole
// emulator. The Acorn ROMs are the user's own and are not shipped: files/os.rom (MOS 1.20), files/BASIC.ROM (BASIC II) and
// files/DFS-1.2.rom (DFS 1.2), 16 KB each, in vms/bbc-micro-model-b/files/ (gitignored). Without them the module reports
// "BBC Micro ROMs not found: ..." and stays idle. Video is 896 x 600 RGBA (jsbeeb's RGB-monitor window of its 1024 x 625
// picture), sound 48 kHz mono float32. Disc images (.ssd/.dsd/.hfe) go in `disks` (chunked, emulators/mac/vm/rechunk.py, or
// a user's floppy from IndexedDB): the first two are drives 0 and 1 (or --disc0/--disc1 NAME); SHIFT held at BREAK boots
// drive 0. Keys: F12 = BREAK, F10 = f0, F1..F9 = f1..f9, End = COPY, Home = SHIFT LOCK, Esc = ESCAPE, Backspace/Delete =
// DELETE, Tab, Caps Lock; typed characters follow the BBC's own layout (Shift+2 gives "), by character as on a US PC keyboard.
// `--keys pc`: host.ts sends 'bbc' the PC key codes (PC_KEY_CODES). Shown on machines.ts 'bbc-micro-model-b'.
export const BBC_MICRO_MODEL_B: VmDefinition = {
  id: 'bbc-micro-model-b',
  name: 'BBC Micro Model B (BASIC II, DFS 1.2)',
  emulator: 'bbc',
  wasmUrl: bbcWasm,
  files: {},
  optionalFiles: {
    'roms/os.rom': 'files/os.rom',
    'roms/BASIC.ROM': 'files/BASIC.ROM',
    'roms/b/DFS-1.2.rom': 'files/DFS-1.2.rom',
  },
  disks: [],
  args: ['--model', 'B-DFS1.2', '--keys', 'pc'],
};

// A TRS-80 Model I (Z80 at 1.774 MHz, 48 KB, Level II BASIC, 64 x 16 text with 2 x 3 semigraphics, 500 baud cassette, Expansion
// Interface floppy controller) in lkesteloot/trs80 (external-sources/trs80, emulators/trs80/vm/): TypeScript run in the
// emulator worker, so `wasmUrl` is an empty placeholder (as for the BBC Micro) and trs80.js (emulators/trs80/vm/build-trs80-web.sh
// web) is the whole emulator. Tandy's Level II ROM is the user's own and is not shipped (the bundle has none):
// files/level2.rom, the 12288 byte Model I Level II image, in vms/trs-80/files/ (gitignored). Without it the module reports
// "TRS-80 Level II ROM not found" and stays idle. Video is 384 x 192 RGBA (the 64 x 16 characters of 6 x 12 dots, drawn from the
// CG chip's glyphs; the tube stretches it to 4:3), sound 48 kHz mono float32 (the cassette port's output).
// Optional user files in vms/trs-80/ (404 is fine): files/tapes/tape.cas (raw 500 baud byte stream) or tape.wav, played when the
// ROM turns the cassette relay on (type CLOAD, or SYSTEM and the program name); files/disks/drive0.{dsk,jv1,jv3,dmk} and drive1.*
// (floppy images; a disk in drive 0 boots; writes last until power off). Keys are TRS80_KEY_CODES (src/vm/pc-keys.ts): PC keys type
// by the character on them; Pause or F12 is BREAK, Home/Delete/\ CLEAR, Backspace the left arrow, Shift+6 (^) the up arrow.
// `--cg original` (the stock character generator; the default is the lower case kit's), `--ram 4|16|32|48` (KB, default 48).
export const TRS80_MODEL_I: VmDefinition = {
  id: 'trs-80',
  name: 'TRS-80 Model I (Level II BASIC)',
  emulator: 'trs80',
  wasmUrl: trs80Wasm,
  files: {},
  optionalFiles: {
    'roms/level2.rom': 'files/level2.rom',
    'tapes/tape.cas': 'files/tapes/tape.cas',
    'tapes/tape.wav': 'files/tapes/tape.wav',
    ...Object.fromEntries([0, 1].flatMap((drive) => ['dsk', 'jv1', 'jv3', 'dmk'].map((ext) => [`disks/drive${drive}.${ext}`, `files/disks/drive${drive}.${ext}`]))),
  },
  disks: [],
  args: [],
};

// An SGI Indigo2 (IP22: R4400 (the PROM says 250 MHz), 256 MB, Newport XL graphics) running IRIX, in IRIS (external-sources/iris,
// emulators/sgi/vm/): a Rust emulator built to wasm32-wasip1-threads, interpreter only (no JIT in wasm), one Worker per
// emulated device on a shared memory (src/sgi.js in emulators/sgi/vm/ is the worker module and a small WASI runtime).
// RISKY: how fast it runs in a browser is measured, not promised (see emulators/sgi/vm/README.md; about half the
// native interpreter's speed, the PROM idles at about a quarter of real time). Nothing of SGI's is shipped. The user supplies, in vms/sgi-indigo2/ (gitignored):
//   files/prom.bin   the Indigo2 (IP22) boot PROM, 512 KB (no PROM: the module reports "SGI PROM not found");
//   disk/            an IRIX disk image, chunked (emulators/mac/vm/rechunk.py), attached as SCSI ID 1;
//   files/nvram.bin, files/nveeprom.bin (optional) the NVRAM and the motherboard EEPROM of a machine that already boots
//   (without them the PROM starts with an empty environment and stops at "Cannot load /sash": boot from its menu or setenv).
// The framebuffer is 1280 x 1024 (5:4; the PROM sometimes reports 1282 x 1024), the 3D monitor screen is 4:3: the
// image is stretched there (stage 5 of /new-computer decides whether to crop or letterbox). Keys are PC_KEY_CODES.
// `--scsi ID=disk name`, `--cdrom ID=disk name` attach disks (the name is VmDisk.name); `--ram MB` (default 256).
export const SGI_INDIGO2: VmDefinition = {
  id: 'sgi-indigo2',
  name: 'SGI Indigo2 (IRIX)',
  emulator: 'sgi',
  wasmUrl: sgiWasm,
  files: {},
  optionalFiles: {
    'prom.bin': 'files/prom.bin',
    'nvram.bin': 'files/nvram.bin',
    'nveeprom.bin': 'files/nveeprom.bin',
  },
  disks: [{ name: 'IRIX HD', manifest: 'disk/manifest.json', chunks: 'disk/chunks' }],
  args: ['--ram', '256', '--scsi', '1=IRIX HD'],
  savedFiles: ['nvram.bin', 'nveeprom.bin'],
};

// A Nintendo Entertainment System (NTSC 2A03 at 1.79 MHz or PAL 2A07, 2C02 PPU, 256 x 240) in Nestopia UE's core
// (external-sources/nestopia/source/core, commit 7b5c87d), built by emulators/nes/vm/build-nes-wasm.sh with its own
// frontend (nes_web.cpp) in place of the SDL/GTK ones. The game is the user's own and is not shipped: any iNES (.nes)
// or UNIF image as vms/nes/files/game.nes (gitignored). Without it the module reports an error naming that path and
// stays idle. Nestopia's image database (files/NstDatabase.xml, copied there by the build script) is used when present:
// it corrects the headers of known dumps and picks the region (NTSC / PAL) by itself. Video is 256 x 240 RGBA, sound
// 48 kHz mono. Keys are PC_KEY_CODES, as the PlayStation's: pad 1 arrows, Z = B, X = A, Enter = Start, Shift or Backspace
// = Select; pad 2 I J K L, U = B, O = A, ] = Start, [ = Select; the page's reset button is the console's reset.
// Battery RAM (saves) is kept in the browser as battery.sav (savedFiles). `--ntsc` / `--pal` force the region,
// `--overscan N` crops N lines top and bottom (8 for the picture a TV showed).
export const NES_GAME: VmDefinition = {
  id: 'nes',
  name: 'Nintendo Entertainment System (Nestopia)',
  emulator: 'nes',
  wasmUrl: nesWasm,
  files: {},
  optionalFiles: {
    'game.nes': 'files/game.nes',
    'NstDatabase.xml': 'files/NstDatabase.xml',
  },
  disks: [],
  args: ['--overscan', '8'],   // on the NES-001 machine's TV: the 224 lines a TV showed
  savedFiles: ['battery.sav'],
};

// A Super Nintendo / Super Famicom (65816 at 3.58 MHz max, S-PPU 256 x 224, S-DSP 32 kHz stereo; DSP-1..4, SuperFX, SA-1, S-DD1,
// SPC7110, Cx4 ... carts) in snes9x2010 (libretro core, external-sources/snes9x2010 commit 82904a9), built by
// emulators/snes/vm/build-snes-wasm.sh with its own minimal libretro frontend (snes_web.c). The game is the user's own and
// is not shipped: a .sfc / .smc (copier header is detected) as vms/snes/files/game.sfc (gitignored). Without it the module
// reports an error naming that path and stays idle. Video is 256 x 224 RGBA by default (a TV's picture: 239-line games lose
// 7 + 8 lines, hires and interlaced frames are averaged down); `--full` = 256 x 239, `--hires` = 512 x 448 (512 x 478 with
// `--full`). Sound is 32 kHz stereo (the page resamples). Keys are PC_KEY_CODES: pad 1 arrows, Z = B, X = A, A = Y, S = X,
// Q = L, W = R, Enter = Start, Shift or Backspace = Select; pad 2 I J K L, U = B, O = A, 8 = Y, 9 = X, 7 = L, 0 = R, ] =
// Start, [ = Select; the page's reset button is the console's reset. Battery RAM (saves, and the cart's clock) is kept in
// the browser as battery.sav (savedFiles). `--opt key=value` sets a core option (libretro/libretro_core_options.h), e.g.
// `--opt snes9x_2010_region=pal`. Not on a machine yet: see emulators/snes/vm/README.md.
export const SNES_GAME: VmDefinition = {
  id: 'snes',
  name: 'Super Nintendo (snes9x2010)',
  emulator: 'snes',
  wasmUrl: snesWasm,
  files: {},
  optionalFiles: {
    'game.sfc': 'files/game.sfc',
  },
  disks: [],
  args: [],
  savedFiles: ['battery.sav'],
};

// A Sega Mega Drive / Genesis (68000 + Z80, YM2612 + PSG; also plays Master System, Game Gear and SG-1000 cartridges) in
// Genesis Plus GX (libretro core, external-sources/genesis-plus-gx commit 51348f6), built by
// emulators/genesis/vm/build-genesis-wasm.sh with its own minimal libretro frontend (genesis_web.c). Cartridges only: no
// Sega CD. The game is the user's own and is not shipped: vms/genesis/files/game.md (.md / .bin / .gen / .smd, gitignored),
// or game.sms / game.gg / game.sg: the core picks the console from the end of the file name. Without any of them the module
// reports an error naming game.md and stays idle. Video is a fixed RGBA picture per console: 320 x 224 Mega Drive (320 x 240
// on a PAL console or with `--full`; 256-wide games are stretched to 320), 256 x 192 Master System (256 x 224 with
// `--full`), 160 x 144 Game Gear; for a 4:3 screen. Sound is 44.1 kHz stereo (the page resamples). Keys are PC_KEY_CODES:
// pad 1 arrows, Z = A, X = B, C = C, A = X, S = Y, D = Z, Enter = Start, Shift or Backspace = Mode; pad 2 I J K L, U = A,
// O = B, P = C, 8 = X, 9 = Y, 0 = Z, ] = Start, [ = Mode; on the 8-bit consoles X = button 1, C = button 2, Enter = Pause /
// Start. The page's reset button is the console's reset. Cartridge SRAM / EEPROM is kept in the browser as battery.sav
// (savedFiles). `--opt key=value` sets a core option (libretro/libretro_core_options.h), e.g.
// `--opt genesis_plus_gx_ym2612=nuked`. Not on a machine yet: see emulators/genesis/vm/README.md.
export const GENESIS_GAME: VmDefinition = {
  id: 'genesis',
  name: 'Sega Mega Drive (Genesis Plus GX)',
  emulator: 'genesis',
  wasmUrl: genesisWasm,
  files: {},
  optionalFiles: {
    'game.md': 'files/game.md',
    'game.sms': 'files/game.sms',
    'game.gg': 'files/game.gg',
    'game.sg': 'files/game.sg',
  },
  disks: [],
  args: [],
  savedFiles: ['battery.sav'],
};
