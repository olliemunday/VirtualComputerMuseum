# iMac VM (Mac OS X 10.1.5 in the browser)

One fixed virtual machine, for use by `3d-web/`:

- DingusPPC built to WebAssembly (with the region JIT), run directly by the 3d-web page (`3d-web/src/vm/`). It does not need Infinite Mac.
- Machine `imacg3` with a G4 (7400) CPU, 256 MB RAM, ATI Rage Pro, Mac OS X 10.1.5.
- A second machine uses the same emulator: the iMac G3 (`imac-g3-os9`: G3 CPU, 256 MB, Mac OS 9.2.2, 800x600). The page picks one with `?machine=g4` (default) or `?machine=g3`; the list is in `3d-web/src/machines.ts`, the VMs in `3d-web/src/vms.ts`. Its disk is chunked with `emulators/mac/vm/rechunk.py "emulators/mac/images/Mac OS 9.dsk" imac-g3-os9 "Mac OS 9 HD"`.
- Display 1024x768 @ 75 Hz from the firmware onwards. The emulator's vertical blank runs at 120 Hz and the page is painted at up to 60 Hz.

`vm.json` has the exact configuration, URLs and file locations.

## Run it

```sh
npm --prefix 3d-web run dev                # http://localhost:5173: the 3D scene and the VM
```

The Mac stays off until its power button is pressed (low on the back-left of the base). The desktop appears about 60 s later.

## Other devices on the network (phones)

```sh
node emulators/mac/vm/lan-proxy.mjs        # prints the URLs
```

Open `https://<this machine's IP>:8443/` on the device and accept the certificate warning. The emulator needs HTTPS away from localhost, so the plain `http://<ip>:5173` address shows the 3D scene but cannot start the VM. The proxy serves the page (its own 3d-web dev server) over HTTPS with a self-signed certificate in `vm/certs/`. On touch devices, tap the screen to use the page as a trackpad (drag to move, tap to click, double-tap-and-drag to drag, Done to leave); there is no keyboard input on touch yet.

## Use it from 3d-web

`3d-web/src/vms.ts` defines the VM (emulator, files, disk, arguments); `3d-web/src/vm/` runs it:

```ts
import { startVm } from './vm/host';
import { IMAC_G4_OSX } from './vms';
const vm = startVm(IMAC_G4_OSX);   // call from a click: boots the VM and feeds frames to the "Display Output" mesh
vm.mouseMove(dx, dy);              // relative movement, in guest pixels
vm.mouseButton(true); vm.mouseButton(false);
vm.key(true, 'KeyA'); vm.key(false, 'KeyA');   // KeyboardEvent.code values
vm.cdromEject(); vm.cdromCloseTray();   // the CD/DVD drive's eject button; push the open tray in
vm.pause(true); vm.stop();
```

- `host.ts` (page side) starts `worker.ts`, which runs the emulator and implements the `workerApi` it calls. They share input, screen and sound buffers (SharedArrayBuffer), so the page must be cross-origin isolated (`3d-web/vite.config.ts` sets the headers).
- The VM's data lives in `3d-web/vms/imac-g4-osx-10.1/` (ROMs, NVRAM/PRAM, the disk manifest and its chunks) and the dev server serves it at `/vms/`. It is kept out of `public/`, so `vite build` does not copy it; host it next to the built page.
- Disk writes are saved in the browser (Origin Private File System, `3d-web/src/vm/disk-overlay.ts`): chunks the guest writes are stored locally and read instead of the server's, so changes survive a reload or restart. Shut down from the guest to avoid an unclean disk. The machine list's "Erase Saved Disk Changes…" goes back to the stored disk; so does rebuilding it with `rechunk.py` (the saved changes no longer match and are discarded). A second tab running the same VM can't open the saved changes and keeps its writes in memory. `?vm_no_save` turns saving off for that page.
- The sound output is created during the power-button click, so the browser lets it play and the startup chime is heard. `?vm_debug_audio` logs the sound buffer level and the loudest sample played every 100 ms.
- `?vm_args=...` appends emulator arguments. `window.imac.vm` is the running instance; `vm.diagnostics()` describes its state.
- Click the screen to capture the mouse and keyboard (`src/capture.ts`); Esc releases them.
- Only the rows that changed are copied out of the shared screen buffer and uploaded to the texture, once per animation frame.
- `src/vm/worker.ts` and `src/vm/adb-keys.ts` follow Infinite Mac's worker API and key table (https://github.com/mihaip/infinite-mac, Apache License 2.0).

## Run natively from the command line (installs, new disk images)

```sh
ninja -C external-sources/dingusppc/build-native dingusppc      # once, or after emulator changes
emulators/mac/vm/run-native.sh --help
```

`emulators/mac/vm/run-native.sh` opens the same machine (iMac, G4, 256 MB) in a window, with the disks you name:

```sh
# fresh install: blank 6 GB disk + install CD, boots from the CD (C key held)
emulators/mac/vm/run-native.sh --new-hd "emulators/mac/images/Mac OS X 10.1 fresh.dsk" 6g --cd ~/path/to/"Mac OS X 10.1 Install.iso"

# afterwards: boot the installed disk (add --cd to have a disc in the drive without booting from it)
emulators/mac/vm/run-native.sh --hd "emulators/mac/images/Mac OS X 10.1 fresh.dsk"
emulators/mac/vm/run-native.sh --hd "emulators/mac/images/Mac OS X 10.1 fresh.dsk" --cd update.iso --boot hd

# two disks: the first is the internal one, the second sits next to the CD drive
emulators/mac/vm/run-native.sh --hd a.dsk --hd b.dsk
```

- A blank disk has no partition map: in the installer choose Installer > Open Disk Utility, and under Partition (or Erase) make one Mac OS Extended volume before picking the destination.
- CD images must be plain sector images (`.iso`, `.toast`, `.cdr`); convert a compressed `.dmg` first with `hdiutil convert in.dmg -format UDTO -o out` (gives `out.cdr`).
- Swap discs by ejecting in the guest, then dropping the next image file on the window.
- NVRAM and PRAM live per session in `emulators/mac/vm/native/<session>/` (`--session`, default `install`), so the browser VM's NVRAM is not touched. Delete the folder to reset the firmware settings.
- Images are written in place; run one emulator at a time. `--paced` boots faster than real time, `--log` shows the emulator log, anything after `--` goes to `dingusppc` unchanged.
- To use the result in the browser VM: `emulators/mac/vm/prepare-disk.sh <image.dsk>` (expects one Apple_HFS partition and a guest user named `infinite`).

## Build

```sh
emulators/mac/vm/build.sh
```

Builds `external-sources/dingusppc/` in the `dppc-wasm-build` Docker container (created from the `buildqemu` image if missing), then installs `dingusppc.js` and `dingusppc.wasm` into `3d-web/src/vm/emulators/` and this VM's NVRAM into `3d-web/vms/imac-g4-osx-10.1/files/`. The dev server picks the new files up on reload. A prebuilt copy of the emulator is in `patches/`.

## Disk image

```sh
emulators/mac/vm/prepare-disk.sh "emulators/mac/images/Mac OS X 10.1.5 HD.dsk"
```

Run this for any fresh Mac OS X 10.1.5 image (macOS host only). It works on a clone (`<name>.vm.dsk`) and leaves the original alone:

1. `set-display-pref.py` adds a display set to the window server preferences so Mac OS X starts at 1024x768 (driver mode 50). The guest user must be `infinite`; change the path in the script otherwise.
2. `rechunk.py` refreshes `3d-web/vms/imac-g4-osx-10.1/disk/` (`manifest.json` and `chunks/`; chunks no longer used are deleted).

A different Mac OS X version may use another mode number or preference layout. To find it: boot, pick 1024x768 from the display menu, restart the guest, and read what it wrote (section 29 of `docs/archive/context-2026-11.md` describes how this one was captured).

## Why it boots at 1024x768

Three pieces, all needed:

| Stage | What sets it | Where |
| --- | --- | --- |
| Firmware | Reads the monitor's EDID over DDC and uses the iMac timing | `external-sources/dingusppc/devices/video/atirage.cpp` (GPIO/DDC fix), `mon_id 7` in `machinebondi.cpp` and `3d-web/src/vms.ts` |
| Kernel boot | NVRAM variable `ASVP=` | `data/iMac-G3-233-nvram.bin` |
| Desktop | Window server preference, mode 50 | the disk image (see above) |

Mac OS X only offers the real iMac's modes: 800x600 @ 95 Hz and 1024x768 @ 75 Hz.

## Reproducing from clean checkouts

The dingusppc repository does not have these changes committed. `emulators/mac/vm/snapshot.sh` records them in `patches/` (re-run it after changing `external-sources/dingusppc/`):

- `BASE.txt`: the commits the patches apply to.
- `dingusppc.diff` + `dingusppc-new-files.tar.gz`: apply with `git apply`, then untar in the repository root.
- `dingusppc.js`, `dingusppc.wasm`: the built emulator.
- `infinite-mac.diff`: historical; the Infinite Mac changes from before 3d-web ran the VM itself.
- `data/`: NVRAM and an unused EDID with a 1024x768 @ 95 Hz timing. The disk manifest lives only in `3d-web/vms/imac-g4-osx-10.1/disk/`.

Not included (local files): the iMac ROM, the ATI ROM and the disk image (all in `3d-web/vms/` and `emulators/mac/images/`).

## Files here

| File | Purpose |
| --- | --- |
| `vm.json` | configuration and file locations |
| `build.sh` | build and install the emulator |
| `prepare-disk.sh` | make a disk image boot at 1024x768 and chunk it |
| `set-display-pref.py`, `rechunk.py` | the two steps of `prepare-disk.sh` |
| `snapshot.sh` | refresh `patches/` and `data/` |
