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

/**
 * A disk the emulator sees as /disks/<name> (86Box) or opens by name. One of:
 * - a chunked image on the server: `manifest` + `chunks` folder under vms/<id>/;
 * - `blank`: an empty disk of that geometry (C*H*S*512 bytes), made up on the page; reads as zeros until written;
 * - `data`: the whole image in memory (a floppy image the user supplied, from IndexedDB); not on the server.
 * Writes are kept in the browser under `storageKey` (default: the VM's storageKey, else its id; src/vm/disk-overlay.ts).
 */
export type VmDisk = { name: string; storageKey?: string } & (
  | { manifest: string; chunks: string }
  | { blank: { cylinders: number; heads: number; sectors: number } }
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
  emulator: 'dingusppc' | '86box' | 'flycast' | 'ppsspp' | 'previous' | 'snow' | 'swanstation' | 'vice' | 'xpet' | 'arculator' | 'apple2';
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
};

// The iMac G4 shown in the scene. DingusPPC has no iMac G4 board, so this is its iMac G3 machine
// (G3 boot ROM, ATI Rage Pro) with a G4 (7400) CPU: 256 MB, Mac OS X 10.1.5, 1024x768 from the
// firmware onwards. Keep in sync with ../mac-emulation/vm/vm.json.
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
};

// iMac G3 (233 MHz, Bondi) running Mac OS 9.2.2, as in Infinite Mac's DingusPPC iMac G3: G3 (750) CPU,
// 256 MB (two 128 MB banks), ATI Rage Pro, 800x600. Its NVRAM is Infinite Mac's untouched iMac G3 one (mac-emulation/vm/data/iMac-G3-233-nvram-os9.bin).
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
};

// A Pentium 166 PC running Windows 95 OSR2, in 86Box with its wasm JIT: MSI MS-5119 (i430FX, Award
// BIOS), 16 MB, S3 Trio64V+, Sound Blaster 16, a 520 MB IDE disk. The files, the CMOS settings and
// the disk come from pc-emulation/vm/web/ (package.sh puts them in vms/pc-p166-win95/). 86Box's VM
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
// pc-emulation/vm/web/package-pvi486.sh puts the files and disk in vms/pc-pvi486-win95/ (notes there).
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

// The IBM PC 5150 (1981): 8088 at 4.77 MHz, 64 KB, IBM CGA, PC keyboard, no disks. With nothing to boot the
// BIOS drops into ROM Cassette BASIC. Files from pc-emulation/vm/web/package-5150.sh (ROMs user-supplied,
// keep local). The 5150 has no CMOS, so nothing is saved.
export const PC_IBM5150: VmDefinition = {
  id: 'pc-ibm5150-basic',
  name: 'IBM PC 5150 (Cassette BASIC)',
  emulator: '86box',
  wasmUrl: pcWasm,
  files: {
    '86box.cfg': 'files/86box.cfg',
    'roms/machines/ibmpc/BIOS_IBM5150_19OCT81_5700671_U33.BIN': 'files/bios.bin',
    'roms/machines/ibmpc/ibm-basic-1.00.rom': 'files/basic.rom',
    'roms/video/mda/mda.rom': 'files/mda.rom',
  },
  disks: [],
  args: ['-P', '/', '-R', '/roms', '-N'],
};

// The Compaq Deskpro 386 (1986) in its standard configuration: Intel 386DX at 16 MHz, 4 MB system board
// (86Box models only the 4 MB board: at 1 MB the BIOS's memory test fails), the Compaq
// Enhanced Color Graphics Board (EGA, 256 KB) driving the Compaq Color Monitor, AT keyboard, a 1.2 MB 5.25"
// and a 1.44 MB 3.5" floppy drive, Compaq BIOS 05/10/88 (the 09/04/86 one predates 1.44 MB drives). No disks
// yet. Files from pc-emulation/vm/web/package-deskpro386.sh (ROMs user-supplied, keep local). The CMOS comes set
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
    'roms/video/ega/108281-001.bin': 'files/compaq-ega.bin',
  },
  disks: [],
  args: ['-P', '/', '-R', '/roms', '-N'],
  savedFiles: ['nvr/'],
};

// A Macintosh 128K (68000, 128 KB, 512x342 monochrome) running System 1.0 from a floppy, in Snow (the
// prebuilt module from Infinite Mac). The floppy is the Disk Copy 4.2 image as it comes (header kept; Snow
// reads it), served as a chunked disk so changes can be saved like the others. The mouse is relative
// (--use-mouse-deltas), as the page sends deltas.
export const MAC_128K_SYSTEM1: VmDefinition = {
  id: 'mac-128k-system1',
  name: 'Macintosh 128K (System 1.0)',
  emulator: 'snow',
  wasmUrl: snowWasm,
  files: { 'Mac-128K.rom': 'files/Mac-128K.rom' },
  disks: [{ name: 'System 1.0.dsk', manifest: 'disk/manifest.json', chunks: 'disk/chunks' }],
  args: ['--rom', 'Mac-128K.rom', '--gestalt-id', '1', '--ram-size', '131072', '--use-mouse-deltas', '--floppy', 'System 1.0.dsk'],
};

// A Sony PlayStation (SCPH-1001 class) in SwanStation (ps1-emulation/vm/): interpreter CPU, software GPU,
// pad 1 on the keyboard (arrows = D-pad, Z/X/A/S = Cross/Circle/Square/Triangle, Enter = Start, Shift = Select,
// Q/W/E/R = L1/R1/L2/R2). No BIOS and no disc: the core boots OpenBIOS, which shows a rotating cube.
// A disc later: its .cue in `files` (e.g. 'game.cue': 'files/game.cue'), the .bin it names as a chunked disk
// ({ name: 'game.bin', manifest: 'disk/manifest.json', chunks: 'disk/chunks' }, made with
// mac-emulation/vm/rechunk.py as the PCs' are) and args ['game.cue']. The core reads the .bin through
// workerApi.disks by its file name. A Sony BIOS would go in `files` as bios.bin (kept local).
export const PS1_OPENBIOS: VmDefinition = {
  id: 'ps1-openbios',
  name: 'Sony PlayStation (OpenBIOS)',
  emulator: 'swanstation',
  wasmUrl: ps1Wasm,
  files: {},
  disks: [],
  args: [],
};

// A Sony PSP (PSP-2000, 480x272 @ 59.94 Hz) in PPSSPP's libretro core (psp-emulation/vm/): the IR interpreter
// and the software renderer, drawing on 4 pthreads (?vm_args=--threads=N for another count, 0 to draw on the
// emulator's thread; the single-threaded build ppsspp-st as the fallback), with a frontend of its own
// (psp-emulation/vm/src/ppsspp_main.c).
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

// A Sega Dreamcast in Flycast's libretro core (dreamcast-emulation/vm/): the SH4 and ARM7 interpreters (no dynarec)
// and the GLES3 renderer on WebGL2 in the emulator worker, with a frontend of its own
// (dreamcast-emulation/vm/src/flycast_main.cpp). No Sega BIOS: Flycast's HLE BIOS (reios) boots the content directly,
// and without content there is nothing to boot. So it runs a test program generated locally
// (dreamcast-emulation/vm/make-test-elf.py, a hand-assembled SH4 ELF that draws a moving colour gradient straight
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
// menu. The media stay in dreamcast-emulation/Dreamcast/ (local, never published); dreamcast-emulation/vm/link-media.py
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
// (apple2-emulation/vm/): its emulation crates built to plain wasm, with a small frontend (src/lib.rs) and the
// worker module apple2.js. The ROMs are compiled into the wasm (AppleWin-rs ships them), so there are no files.
// No Disk II yet: with nothing to boot the monitor starts Applesoft BASIC at the ] prompt. The PC keyboard types
// directly (Esc, Return, arrows, Backspace = DELETE; Alt/Cmd left = Open Apple, right = Closed Apple).
export const APPLE_II: VmDefinition = {
  id: 'apple-ii',
  name: 'Apple //e (Applesoft BASIC)',
  emulator: 'apple2',
  wasmUrl: apple2Wasm,
  files: {},
  disks: [],
  args: [],
};

// A Commodore 64 (PAL, 6510, 64 KB, VIC-II, SID) in VICE 3.10's x64sc (c64-emulation/vm/): the headless UI with
// a web frontend (c64-emulation/vm/src/vice_web.c). No disks and no drive (the 1541 is off), so it powers up to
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
// 3.10's xpet (c64-emulation/vm/), with the same web frontend as the C64 (vice_web.c picks the PET keyboard by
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
// chunked with ../mac-emulation/vm/rechunk.py. Previous expects a file for every disk named in its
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
// running RISC OS 3.11 in Arculator 2.2 (acorn-emulation/vm/): its core with a web frontend
// (acorn-emulation/vm/src/arculator_web.c) in place of the wx/SDL GUI. It boots to the RISC OS desktop from ROM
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
