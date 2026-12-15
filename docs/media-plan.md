# Media plan: CDs, floppy disks, cassettes

Status: phase 1 built (see Build order); the rest is plan. Browser first; Electron later swaps the storage backend.
(The Electron app already exists, in `3d-web/desktop/`: it loads the same page from the Rust server on
localhost. "Electron later" here means its media backend comes later, not the app.)

## Goal

Users import their own image files (`.img`, `.iso`, ...). Each import becomes a physical
object (CD, floppy, cassette) that can be placed in the scene and inserted into any machine
with a matching drive. The emulator then reads the image.

## Rules

- No bundled media. The library holds only what the user imports.
  (The Windows 3.1 box's floppies and the Windows 95 box's CD, `src/accessories/win31-box.ts` and
  `win95-box.ts`, are physical props with no image behind them. See "Decisions to make now".)
- Match by **media type only**, never by machine. A CD fits any CD drive, a 3.5" floppy any
  3.5" drive, and so on. Whether the software boots is the user's problem.
  An emulator that cannot read a format must say so (a note, the disk pops back out), never crash or hang.
- Originals are never modified. Floppy writes go to an overlay. CDs are read-only.

## 1. Media model

```ts
type MediaKind = 'floppy-3.5' | 'floppy-5.25' | 'cd' | 'cassette';   // since: 'hdd', 'dvd' (kinds.ts is the registry)

interface MediaItem {
  id: string;            // content hash  (see "Decisions": better a random id plus a separate contentHash)
  name: string;          // user-editable, defaults to filename
  kind: MediaKind;
  format: string;        // img | ima | dsk | iso | cue | wav | tap | cas ...
  size: number;
  look: { shell?: string; label?: string; labelText?: string; disc?: 'silver' | 'gold' };
  added: number;
}
```

Kind and format are separate. A `.dsk` can be an Apple II or a PC floppy; the kind is what
decides which slot accepts it.

Corrections from the code review (the full type is in "Implementation design" below):
- One item can be **several files**: a `.cue` and its `.bin` tracks (as `DREAMCAST_SA2` in `src/vms.ts`),
  a `.gdi` and its tracks. `size`/`format` per file, not per item.
- Keep the **original file name and extension** of each file. 86Box, Arculator and VICE pick the image loader by
  extension, and the libretro cores open a cue's tracks by the names written in the cue.

## 2. Library and storage

- Bytes live in OPFS, keyed by hash (IndexedDB fallback). Metadata in IndexedDB.
- OPFS allows ranged reads, so a 700 MB ISO is streamed, never held in memory.
- `MediaSource` interface: `list()`, `get(id)`, `read(id, offset, len)`, `delete(id)`.
  Browser = OPFS implementation. Electron = real folder implementation later.
- Same file imported twice is stored once (hash dedupe).

Corrections:
- **A floppy library already exists**: `src/pc-build/floppy-images.ts` (IndexedDB `computeum-floppies`, random
  ids, PC sizes only, whole image in each record), with `src/pc-build/state.ts` `diskInDrive` (which image is in
  which drive) and the picker's floppy rows (`src/pc-build/picker.ts`). The new library replaces it and migrates
  its records once (keep the old ids, so the existing overlays under `floppy-<id>` stay valid).
- `read(id, offset, len)` cannot be called from the emulator worker as a normal async function: see
  "Implementation design: the one constraint".
- IndexedDB as a fallback for bytes is only good for floppies. A CD in IndexedDB means whole-blob reads.
  Without OPFS, allow floppies and cassettes only, and say so.
- Electron: also `path(id)`, a real file path, for the native backends (QEMU and the like cannot read OPFS).

## 3. Import

- Drag and drop files or folders, or a file picker (`webkitdirectory` / File System Access API).
- One file = one item. A `.cue` pulls in its `.bin` tracks as one CD.
- Kind detection:
  - 1.44 MB / 720 KB = 3.5" floppy. 360 KB / 1.2 MB = 5.25" floppy.
  - ISO 9660 signature or a large image = CD.
  - Tape formats (`.wav`, `.tap`, `.cas`, `.tzx`) = cassette.
- Import dialog shows the guess and lets the user override kind and look.

Corrections and additions to detection (it is a guess, always shown, always overridable):
- Extension first, then size, then signatures. Sizes alone are ambiguous; see "Risks: floppy geometry".
- Known extensions: 3.5": `.adf` (Amiga 880K, and Acorn ADFS 800K/1.6M: same extension, both 3.5"), `.st`, `.msa`,
  Mac `.dsk`/`.image`/`.img` 400K/800K (Disk Copy 4.2 has an 84-byte header), `.hfe`. 5.25": `.d64`/`.g64` (C64),
  `.do`/`.po`/`.nib`/`.woz` (Apple II; `.woz` 3.5" too: read its INFO chunk), `.ssd`/`.dsd` (BBC), `.jv1`/`.jv3`/`.dmk`
  (TRS-80). CD: `.iso`, `.cue`+`.bin`, `.toast`, `.cdi`, `.gdi`, `.chd`, `.mds`/`.mdf`, `.ccd`/`.img`/`.sub`.
  Cassette: `.wav`, `.tap`, `.t64` (really a container), `.cas`, `.uef`, `.tzx`, `.cdt`.
- A `.cue` or `.gdi` without its tracks (dropped alone) is rejected with the list of missing file names.
- `.ccd`/`.img` (CloneCD) and `.mdf` collide with "1.44 MB `.img`": decide by size and by the sibling files.

## 4. Library panel (2D)

- Grid of items with kind icon, name, size.
- Actions: rename, edit look (shell colour, label colour, label text), delete, **Put in scene**.
- Works without the 3D view, so it also suits mobile.
- Add: **Insert into...** (a list of the running machines' slots that accept the kind). This is the keyboard and
  screen reader path, and the testing path, for everything the 3D drag does. Also **Eject** per slot.
- Add: **Export changes** for a floppy with an overlay (base + overlay flattened into a new file download).

## 5. Physical items in the scene

- One shared GLB per kind: 3.5" floppy, 5.25" floppy, CD, cassette.
- The label is a canvas texture drawn from `look` + `name`. Shell/disc colour is a material tweak.
- Items in the scene are lightweight references to a library id.
- The user can pick up, move, and put items back on a desk or shelf.

Addition: the scene already has the hand and put-down mechanics. `src/accessories/types.ts` gives `hold(item)`,
a `HandItem` with `place`/`cancel`, and `HandItem.into` ("pointing at obj while holding shows a hint, a click puts
it in"), used by the Windows 3.1 box for putting a disk back into its packet. Media items are accessories built on
that. A drive's mouth is an `into` target. See "Scene interaction" below.

## 6. Slots on machines

Each VM gets typed slots:

```ts
interface MediaSlot { id: string; accepts: MediaKind[]; }
// e.g. { id: 'fd0', accepts: ['floppy-3.5'] }, { id: 'cd0', accepts: ['cd'] }
```

- Each machine model gets named nodes per slot: mouth (insert point), seated pose, eject pose.
  A small per-machine config maps nodes to slot ids.
- A slot highlights only for items whose kind it accepts.
- Animation reuses existing parts: `optical-drive.ts` (iMac G4 door + tray), `slide-drive.ts` (iMac G3 tray),
  `hinged-lid.ts` (top-loading lid, the PlayStation), `pc-build/floppy-drive.ts` (the custom PC's floppy eject
  button and LED), and a new simple slide for floppies and a new cassette door.
  (Fixed: the plan said `io-door.ts` is a cassette door. It is the iMac G3's hinged door over its ports.)
- Eject returns the item to the user's hand or the desk.
- Drive LED and sound follow emulator activity events.

Correction: slots are split in two. The logical slot (which drive, which kinds, the emulator's drive number)
belongs to the VM. The 3D part (mouth node, poses, animation) belongs to the `Machine` in `src/machines.ts`, next
to the existing `slideDrive` and `lid`. The custom PC's slots come from its `Build` (`build.fdd[0..1]` type,
whether `build.cdrom` is fitted), not from a static list.

## 7. Emulator wiring

- `host.ts` sends `insert(slotId, mediaId)` and `eject(slotId)` to the worker.
- The worker reads from the media source (ranged reads) and hands blocks to the emulator
  through the existing disk path.
- Each emulator implements both hooks with its own API:
  - 86Box: floppy and CD change.
  - DingusPPC: CD (floppy if the machine has a drive).
  - Apple II, Acorn, BBC, TRS-80, C64: floppy / tape, per emulator.
- Floppy overlay keyed by `hash + vmId`, stored via the existing `disk-overlay.ts` /
  `saved-files.ts`. Later option: "save changes as new disk".
- Cassettes are a stream, not a block device. They need a small transport (play, stop,
  rewind, counter) instead of insert-and-mount.

Corrections:
- `host.ts` cannot "send" to the worker with `postMessage` once the emulator runs: the worker never returns to its
  event loop. Commands go through the shared input buffer. See below.
- 86Box: floppy change exists and works today (custom PC). **CD change does not exist** in the wasm frontend; it is
  a C patch. DingusPPC: CD change is already polled (`consumeCdromName`); only the worker side is missing.
- Overlay key: today a user floppy's changes are kept under `floppy-<id>`, **shared by every machine**
  (`pc-build/vm.ts`; `host.ts` leaves `data` disks out of a VM's reset). `hash + vmId` would contradict that and
  the physical idea (a floppy written on one PC carries the files to the next). Recommend: per media item only.
  The user decides (see "Decisions").
- The iMacs in the scene (DingusPPC `imacg3`) have no floppy drive. Floppy on DingusPPC is out of scope.

---

## Implementation design

### The one constraint: nothing reaches the emulator worker while it runs

- `src/vm/worker.ts` handles exactly one message, `'start'`. After that the emulator's main loop runs on the
  worker's thread and never returns to the event loop: it sleeps in `workerApi.sleep` with `Atomics.wait`, and
  pausing is `Atomics.wait` too (`src/vm/saved-files.ts` says this outright). A `postMessage` from the page is
  never delivered.
- OPFS `createSyncAccessHandle()` and `getFile()` are async. So the emulator worker can open storage **only before
  `start`** (that is why `openOverlays` and `openSavedFiles` run first). It cannot open a file the user inserts later.
- The disk list is fixed at start in three places: `host.ts` `diskNames`, worker `DisksApi.#disks`, and 86Box's
  `host_js_mount_disks()` (it makes `/disks/<name>` nodes once, in `host_init`). `pc-build/vm.ts` works around it
  by copying **every** kept floppy into `extraDisks` at boot, and `BuildVm.images` freezes the set: a floppy
  imported after boot cannot go in. Whole-buffer copies do not work for CDs.

So the design has three channels:
1. **Page -> emulator commands** (insert, eject, tray): one-shot words in the input SharedArrayBuffer, taken with
   `Atomics.exchange` when the emulator polls. Same pattern as `floppyActionAddr` and `cdromTrayActionAddr` today.
2. **Emulator -> storage** (ranged reads, overlay writes): a separate **media I/O worker** owns every OPFS handle and
   serves requests through a SAB mailbox. The emulator worker blocks on `Atomics.wait` for the answer.
   Precedent: `emulators/sgi/vm/src/sgi.js` already serves disks to its device workers through a mailbox
   (`rpc(op, args)`: lock word, request, `Atomics.wait` on a done word).
3. **Emulator -> page events** (tray opened, LED, media rejected): `postMessage`, as today. The page is never blocked.

### Module layout (all new files under `3d-web/src/media/` unless noted)

| File | Runs in | Does |
|---|---|---|
| `media/types.ts` | everywhere | `MediaItem`, `MediaFile`, `MediaKind`, `SlotSpec`, protocol constants. No DOM, no three. |
| `media/detect.ts` | import worker / tests | Kind and format guess from name, size, first 64 KB (ISO 9660 at 0x8001, Disk Copy 4.2 header, WOZ, D64 sizes, CHD/MDS magic). Pure. |
| `media/cue.ts` | worker / tests | Parse `.cue` / `.gdi` for the track file names (to group an import and to check nothing is missing). Pure. |
| `media/library.ts` | page | Metadata in IndexedDB (`computeum-media`), change events, `list/get/rename/setLook/delete`, migration from `computeum-floppies`. Talks to the I/O worker for bytes. |
| `media/import.ts` | page | Drop zone and file picker, grouping (cue + bins), the guess dialog. Sends `File`s to the I/O worker. |
| `media/io-worker.ts` | its own dedicated worker, one per page | Imports (copy + hash in one pass), opens base images and overlays, serves the mailbox for every running VM, writes overlays, export flattening. |
| `media/mailbox.ts` | emulator worker and io-worker | The SAB request/response helper (both sides). |
| `media/media-disk.ts` | emulator worker | A disk with the same `read/write/size/flush` as `ChunkedDisk`, whose chunks come from the mailbox. Plugs into `DisksApi`. |
| `media/slots.ts` | page | Slot state per running machine (what is in which slot), persisted per machine (replaces `pc-build/state.ts` `diskInDrive`), and `insert/eject` that drive `Vm` and the 3D part. |
| `media/panel.ts` | page | The 2D library panel (section 4). |
| `media/label.ts` | page | Label canvas textures. |
| `media/item.ts` | page | The accessory for one media item in the scene (GLB clone, label, `HandItem`). |
| `media/drive-parts.ts` | page | Adapter from a slot to the existing animated parts (optical-drive, slide-drive, hinged-lid, floppy-drive), plus the new floppy slide and cassette door. |
| `main.ts` (edit) | page | Stage wiring: slots to drive parts and VM events. Replaces today's `extraDisks` (~line 1296), `onCdromTray` (~1312) and `floppyInsert` gated on `buildVm.images` (~1974) path. |
| `vm/shared.ts` (edit) | | New input words, new `WorkerMessage`s, `WorkerConfig.media`. |
| `vm/worker.ts` (edit) | | `DisksApi.add/remove`, `consumeMediaAction`, real `consumeCdromName`/`consumeFloppyName`/`consumeDiskName`. |
| `vm/host.ts` (edit) | | `Vm.mediaInsert(slot, item)`, `Vm.mediaEject(slot)`, events. Keep `floppyInsert` as a thin wrapper until the custom PC moves over. |

### Types

```ts
type MediaKind = 'floppy-3.5' | 'floppy-5.25' | 'floppy-8' | 'cd' | 'umd' | 'cassette';   // open to more (cartridge)

interface MediaFile {
  name: string;          // original file name, extension kept ("Game (Track 2).bin")
  size: number;
  blob: string;          // OPFS file name under media/ (the file's content hash, or the item id + index)
}

interface MediaItem {
  id: string;            // random, stable forever (scene items, slot state and overlays point at it)
  contentHash?: string;  // filled in by the import pass, used for dedupe only
  name: string;
  kind: MediaKind;
  format: string;        // the main file's format: 'img', 'cue', 'gdi', 'chd', 'woz', 'wav' ...
  files: MediaFile[];    // files[0] is the one the emulator is told to open (the .cue, the .img)
  writable: boolean;     // floppies true; CDs, UMDs false
  look: { shell?: string; label?: string; labelText?: string; disc?: 'silver' | 'gold' | 'black' };
  added: number;
  version: 1;            // schema version, for later migrations
}

/** Logical slot, on the VM side (vms.ts VmDefinition.slots, or generated for the custom PC). */
interface SlotSpec {
  id: string;            // 'fd0', 'fd1', 'cd0', 'tape0'
  accepts: MediaKind[];
  drive: number;         // the emulator's own drive / unit number
  label: string;         // "Drive A:", "CD-ROM"
  /** Insert while running works for this emulator (else: only at power on; the UI says so). */
  hot: boolean;
}

/** 3D side, on Machine in machines.ts. */
interface SlotPart {
  slot: string;          // SlotSpec.id
  mouth: string;         // node: the opening (the `into` target, and where the item lines up)
  seated: string;        // node (empty): where the item sits fully in; for trays, a child of the tray node
  ejected?: string;      // node: where it sticks out after eject (floppy, cassette)
  part?: 'optical' | 'slide' | 'lid' | 'floppy-slide' | 'cassette-door';   // which existing animation drives it
}
```

`VmDefinition.slots?: SlotSpec[]` and `Machine.slots?: SlotPart[]`. A machine with slots but no running VM still
takes items (they sit in the drive, power on boots from them).

### Starting a VM with media already in it

Booting from a floppy or CD needs it present at power on, not inserted afterwards. So `startVm` gets
`options.media: { slot: string; item: MediaItem }[]` from `slots.ts`, and the per-emulator start-up is used:
86Box `floppyFn`/`cdrom_01_image_path` in the generated cfg (`pc-build/config.ts` already has `floppyFn`),
BBC `--disc0`, Flycast/SwanStation the content path in `args`, SGI `--cdrom ID=name`. The worker opens these
through the I/O worker before `start`, like overlays today. Hot insert is the same disk object, added later.

### Message protocol

Page -> I/O worker (normal `postMessage`; the I/O worker is never blocked for long):
- `import { files: File[], meta }` -> progress events -> `imported { item }` or `failed { reason }`.
- `open { vmId, mediaId, files, writable, overlayKey } -> { handle, sizes[] }`: opens the base files (and the overlay)
  and registers a numeric handle. Done **before** the command reaches the emulator, so the emulator never waits on
  an open.
- `close { handle }`, `delete { mediaId }`, `export { mediaId } -> Blob`.
- `attach { vmId, mailbox: SharedArrayBuffer }` once per VM at start.

Page -> emulator worker (input SAB words; reserve them now in `shared.ts`):
- `mediaActionAddr` (26): one packed word, taken once: action (insert / eject / tray-open / tray-close), slot drive
  number, kind, and an index into the **media table**.
- `mediaStatusAddr` (27..28): per-drive bits written by the emulator (present, motor/busy, tray open, locked).
- The media table is a small append-only SAB (say 64 entries x 512 bytes): handle, file count, and for each file
  its name and size, UTF-8. The page writes an entry, then the action word. Indices never move, so a word is enough
  (this replaces `packFloppyAction`'s index into the fixed `diskNames`).
- The existing `floppyActionAddr`/`floppyStatusAddr`/`cdromTrayActionAddr` keep working for now; 86Box's
  `host_js_floppy_action` is switched to the new word when it is patched for CD anyway.

Emulator worker -> I/O worker (the mailbox, a SAB per VM):
- Header words: lock, op, handle, file index, offset (as two u32), length, status, done.
- Ops: `READ`, `WRITE` (floppy overlay), `FLUSH`, `SIZE`.
- Data area: 1 MB. A read is answered in 256 KB pieces (the chunk size `ChunkedDisk` and `DEFAULT_CHUNK_SIZE` use),
  so `media-disk.ts` keeps an LRU of chunks exactly like `ChunkedDisk`'s `RAW_CACHE_CHUNKS` path and issues one
  mailbox call per missing chunk. Copy into `HEAPU8` on the emulator side (most builds' memory is not shared, so
  the I/O worker cannot write the heap directly).
- Emulator side: `Atomics.compareExchange` the lock, write the request, `Atomics.notify`, `Atomics.wait` on done
  (with a timeout: after 5 s report "media not answering" and return zeros, as `ChunkedDisk.#load` does on HTTP errors).
- I/O worker side: `Atomics.waitAsync` on each attached mailbox (Chrome, Safari 16.4+). Where it is missing, a
  `setTimeout(0)` loop with a short `Atomics.wait` (1 ms) on a shared "any request" word. Keep both paths tested.

Emulator worker -> page (`postMessage`, new `WorkerMessage`s):
- `media { slot, present, trayOpen, locked, busy }` (status changed; drives the LED, tray animation, eject refusal).
- `media_rejected { slot, reason }` (wrong format, no drive, MEDIA_PRESENT). The page pops the item back out.
- `media_ejected { slot }` (the guest ejected: Mac OS "Put Away", a PC `eject`). The page animates and hands back.

Why not other routes:
- `postMessage` with transferred chunks: needs the emulator's event loop. No.
- The whole image into a SAB: fine for a floppy, not for a 700 MB CD (and not for 1.2 GB GD-ROM tracks). Floppies
  may still take this shortcut in phase 2 (see Build order), with the same protocol.
- A service worker serving OPFS files at `/media/<id>` and `ChunkedDisk`'s existing `manifest.file` sync-XHR Range
  path: zero emulator-side work, but a sync XHR from a worker through a service worker is shaky across browsers.
  Keep as an experiment, not the plan. On Electron the same route is solid, because the Rust server can serve the
  real media folder with Range (it already does for `vms/`): `MediaSource` there = folder + `/media/` route, and
  `disk.ts` reads it unchanged.

### How the I/O worker reads OPFS

- Base images (never written): `fileHandle.getFile()` once at open, then `FileReaderSync.readAsArrayBuffer(file.slice(a, b))`
  per chunk. No exclusive lock, so a second tab or a second VM reading the same CD works. (A sync access handle
  locks the file; `mode: 'read-only'` lifts that only in Chrome 121+.)
- Overlays (floppies): `createSyncAccessHandle()`, the format `disk-overlay.ts` already uses (`overlay.dat` +
  `overlay.idx`, fingerprint header). Move `DiskOverlay` so both the emulator worker (server disks, today) and the
  I/O worker (media) can use it; it only needs a `SyncHandle`.
- Import writes with a sync access handle in the I/O worker (works in Safari, which lacks `createWritable` on older
  versions): read the dropped `File` in 4 MB slices, write them, hash them in the same pass.
- OPFS layout: `media/<blob>` for bytes, `media-overlays/<mediaId>/overlay.{dat,idx}`. Keep it beside, not inside,
  `vm-disks/` so "reset this VM's disks" (`host.ts` near line 625) never touches media.

### How each emulator hooks in

All of them read through `workerApi.disks` (`DisksApi`), which gains `add(name, disk)` and `remove(name)`. A media
file appears there under a unique name: `m-<mediaId>-<i>/<original name>` (folder-like prefix so a cue's relative
track names still resolve; the extension stays last). Per emulator:

- **86Box** (`external-sources/86Box/src/wasm/`): floppy swap exists (`wasm_main.c frontend_floppy` -> `fdd_close` /
  `fdd_load`). Patch `host_js.c` so the action resolves the name through the media table and creates the
  `/disks/...` FS node on demand (factor the node code out of `host_js_mount_disks`). Add `frontend_cdrom`, the same
  as Qt's `MediaMenu::cdromMount` (`src/qt/qt_mediamenu.cpp` ~790: `cdrom_exit`, `cdrom_load(&cdrom[i], fn, 1)`,
  then `cdrom[i].insert(priv)` twice if the drive was empty, which raises UNIT ATTENTION). Tray state from
  `cdrom_is_empty`. Runs between passes on the emulation thread, as the floppy code does.
- **DingusPPC** (`core/hostevents_js.cpp`): already polls `workerApi.disks.consumeCdromName()` each event poll and
  opens the name via `ImgFile` (`utils/imgfile_js.cpp` -> `workerApi.disks.open`). Worker only: implement
  `consumeCdromName` from the media word, after `DisksApi.add`. Note it answers `MEDIA_PRESENT` if a disc is in:
  eject (tray action) first, then insert. Only plain 2048-byte images (`.iso`, `.toast`, `.dmg` uncompressed); check
  what its CD-ROM image class accepts before promising `.cue/.bin`.
- **Snow** and **Previous** (prebuilt Infinite Mac modules): call `consumeFloppyName()` / `consumeDiskName()`.
  Worker only, as DingusPPC. Snow wants Mac 400K/800K images; Previous takes floppy and optical images.
- **SwanStation: done** (`media/psx-cd-swap.ts`, `takeDisc()`/`discDone()`; the PlayStation's lid is a `'lid'` drive
  part). The frontend matches a disk by its last name component, so a `.cue` finds its `.bin` in another disk of the item.
- **SwanStation, Flycast, PPSSPP** (libretro frontends `emulators/{ps1,dreamcast,psp}/vm/src/*_main.c*`): files are
  already read through a libretro VFS over `workerApi.disks`, so new names just work. The frontends ignore
  `RETRO_ENVIRONMENT_SET_DISK_CONTROL(_EXT)_INTERFACE`; store the callbacks, and on insert:
  `set_eject_state(true)`, `add_image_index`, `replace_image_index(i, {path})`, `set_image_index`,
  `set_eject_state(false)`. SwanStation and Flycast implement disk control in their cores
  (`src/libretro/libretro_host_interface.cpp`, `shell/libretro/libretro.cpp`). PPSSPP's libretro core does not:
  patch it to call its own UMD swap. The `.cue` itself must be in the VFS too: add it as a tiny media file.
- **BBC (jsbeeb)** (`emulators/bbc/vm/src/bbc-worker-entry.js`): `discApi.insert(index, name)` / `eject(index)` exist,
  only the boot loop calls them. Poll the media word in the main loop. Reads the whole disc into its heap (fine).
- **TRS-80** (`emulators/trs80/vm/src/trs80-worker-entry.js`): disks and tape come only from `optionalFiles` at boot,
  writes are not kept. Add a poll that decodes a new floppy (`decodeTrs80File`) and loads it into the controller,
  and swaps the `Tape`. Write-back needs a whole-image write like the BBC's `flush`.
- **Apple //e** (`emulators/apple2/vm/src/lib.rs`): AppleWin-rs has `crates/apple2-core/src/cards/disk2.rs`
  (`.dsk/.do/.po/.nib/.woz`) but the frontend fits no Disk II card. Add the card in slot 6, export
  `a2_insert(drive, ptr, len, name)` / `a2_eject`, and poll from `apple2.js`. Needs the Disk II boot ROM (check
  whether AppleWin-rs ships it, as it does the main ROMs).
- **Arculator** (`emulators/acorn/vm/src/arculator_web.c`): `disc_load(drive, fn)` / `disc_close(drive)` exist
  (`src/disc.c`). Add a poll; `fn` must be a path in the Emscripten FS, so reuse the factored 86Box FS-node helper
  (a JS helper in the worker that makes a node backed by `workerApi.disks`).
- **VICE x64sc / xpet** (`emulators/c64/vm/src/vice_web.c`): `file_system_attach_disk(8, 0, path)` and
  `tape_image_attach(1, path)` exist. The C64 VM runs `-drive8type 0` with no drive ROM in `files`: disks need
  `-drive8type 1541` and the 1541 DOS ROM (ships with VICE, GPL). True drive emulation costs CPU; measure, and
  consider virtual-device traps (`-virtualdev8`) as the fast option. Same FS-node helper for the path.
- **SGI (IRIS)**: `--cdrom ID=name` at start; the core has a disc changer (`external-sources/iris/src/scsi.rs`,
  `take_changed`). Hot swap needs a new op in `sgi.js`'s mailbox. Not on a machine yet: later.
- **Amiga (UAE)**: not in 3d-web. `disk_insert(num, name)` exists (`external-sources/fs-uae/disk.cpp`); FS-node helper.
- Out of scope: Alto (disk packs), GameCube (prebuilt Dolphin), PDP-7, iPhones.

### Per-machine slot config format

```ts
// vms.ts
export const IMAC_G3_OS9: VmDefinition = { ..., slots: [{ id: 'cd0', accepts: ['cd'], drive: 0, label: 'CD-ROM', hot: true }] };
// machines.ts
{ id: 'imac-g3', ..., slideDrive: {...}, slots: [{ slot: 'cd0', mouth: 'CD_Mouth', seated: 'CD_Seat', part: 'slide' }] }
```

- Node names are added in each model's Blender script (empties, so no geometry change), exported as named nodes.
  Until a model has them, `drive-parts.ts` can derive a mouth from the existing tray node and a slot is still usable
  from the panel.
- The custom PC: `pc-build/vm.ts` builds `slots` from `build.fdd` (3.5" or 5.25" from the part) and `build.cdrom`;
  `pc-build/assemble.ts` adds the mouth nodes from each drive part's GLB (`floppy-drive-1.glb` already has
  `EjectButton` and `LED_Green`).

### Scene interaction (pick and drop)

- A media item is an accessory instance (`AccessoryInstance` with `body`), so the table placement, `blocked()`,
  shadows and "Remove from table" come for free.
- Pick up: click the item -> `ctx.hold(handItem)`. While held, every slot that accepts its kind becomes an
  `into` target. `HandItem.into` takes one target today: extend it to a list (`into?: {...}[]`) and have the
  registry pick the one under the pointer. Slots of the wrong kind show "Does not fit" in the hint and no glow.
- Put in: click on a mouth -> the item leaves the hand, tweens to the mouth, then to `seated` (tray: open tray
  first, item drops onto it, tray closes). The page then calls `vm.mediaInsert`. If the VM answers
  `media_rejected`, run the eject animation and say why.
- Eject: the drive's own eject button (existing ones in `slide-drive.ts`, `floppy-drive.ts`) or the panel. For a
  guest-locked drive (the guest sent PREVENT MEDIUM REMOVAL) the button does nothing, like the real machine; the
  panel offers "Force eject" with a warning.
- Mobile/touch: the hold system already handles a lifted finger. Keep insert reachable from the panel too.

### Label texture generation

- One `CanvasTexture` per item, 512x256 (floppy label) or 512x512 (CD face; draw on a ring mask so the centre hole
  stays clear), cached by `id + look + name` and disposed with the item.
- Text with `fillText` only (no HTML parsing of user names), fitted by shrinking the font, two lines max. Fonts:
  wait for `document.fonts.ready` before drawing, or the first draw uses a fallback font.
- The GLB's label mesh has its own UV island and a material named `Label`; `shell` tints `Shell`, `disc` swaps the
  disc material. Colour space SRGB, anisotropy from `ctx.maxAnisotropy` (labels are read at a glancing angle).
- The library panel's thumbnails reuse the same canvas (no WebGL needed), so the panel works without the scene.

---

## Per-emulator feasibility

Verified in code: the "runtime swap today" column and the work column. Not verified (from upstream docs or
memory, check before promising): the format lists for 86Box, SwanStation, Flycast, PPSSPP, Arculator and UAE.
Snow and Previous: "polled" comes from the stub comments in `src/vm/worker.ts`; the prebuilt modules were not
inspected.

| Emulator (VM) | Media it supports | Runtime swap today | Work needed |
|---|---|---|---|
| 86Box (PCs, custom PC) | 3.5"/5.25" floppy (img, ima, 86f, fdi...), CD (iso, cue/bin, mds) | Floppy: yes, `frontend_floppy`, names fixed at boot. CD: none | `host_js.c` on-demand nodes + media word; new `frontend_cdrom` modelled on `cdromMount`; CD path in generated cfg for boot |
| DingusPPC (iMac G3, G4) | CD (plain images) | Polled (`consumeCdromName`), worker stub returns `undefined` | Worker only: `DisksApi.add`, implement the consume; eject-before-insert |
| Snow (Mac 128K) | 400K/800K floppy | Polled (`consumeFloppyName`), stubbed | Worker only |
| Previous (NeXTcube) | Floppy, optical, disk | Polled (`consumeDiskName`), stubbed | Worker only |
| SwanStation (PS1) | CD (cue/bin, chd, pbp, m3u) | Done: frontend disk control, `media/psx-cd-swap.ts` | - |
| Flycast (Dreamcast) | GD-ROM/CD (gdi, cdi, chd, cue) | Same | Same; GD-ROM needs `.gdi` + tracks as one item |
| PPSSPP (PSP) | UMD (iso, cso, chd) | No disk control in libretro core | Patch core + frontend; new kind `umd` |
| jsbeeb (BBC) | 5.25" floppy (ssd, dsd, hfe), tape (uef) | `discApi.insert/eject` exist, no page signal | Poll the media word; tape later |
| trs80 (TRS-80) | 5.25" floppy (dsk, jv1, jv3, dmk), cassette (cas, wav) | Boot-time files only | Poll + decode + load; tape swap; write-back |
| AppleWin-rs (Apple //e) | 5.25" floppy (dsk, do, po, nib, woz) | No Disk II card wired | Fit card, export insert/eject, poll; check Disk II ROM |
| Arculator (A3010) | 3.5" floppy (adf, hfe...) | `disc_load` exists, no hook | Poll + FS-node helper |
| VICE x64sc/xpet (C64, PET) | 5.25" floppy (d64, g64), tape (tap, t64) | Attach API exists, no hook; no drive configured | Poll + FS-node helper; drive ROM + `-drive8type`; speed check |
| IRIS (SGI Indigo2) | CD (SCSI) | Changer in core, not exposed | Mailbox op in `sgi.js`; later (no machine yet) |
| UAE (Amiga) | 3.5" floppy (adf) | `disk_insert` exists | Not in 3d-web yet |

Rough order of cost: worker-only (DingusPPC, Snow, Previous) < JS emulators (BBC, TRS-80) < small C/Rust frontend
patches (86Box CD, Arculator, VICE, Apple II) < libretro disk control (PS1, Dreamcast) < core patch (PPSSPP).

---

## Risks and mitigations

| Risk | What goes wrong | How to avoid it |
|---|---|---|
| Emulator worker cannot receive messages or open files mid-run | Insert never arrives; new image cannot be opened | The three-channel design above: SAB command words, media I/O worker with a mailbox, page opens before signalling |
| OPFS support | Missing or partial: private windows (Firefox, Safari) throw or cap; old Safari has no `createWritable`; `read-only` sync handles are Chrome 121+ only | Feature-test at start; sync handles only inside workers; `FileReaderSync` on `getFile()` for reads; without OPFS allow floppies/tapes only (IndexedDB) and say why |
| Quota and eviction | Big ISOs fill the quota; best-effort storage gets evicted; Safari deletes script-written storage after 7 days without a visit for sites not added to the Home Screen | `navigator.storage.persist()` on first import; show `estimate()` in the panel; refuse an import that will not fit before copying; tell Safari users; "Export library" later |
| Copying 700 MB on import | Slow, doubles disk use for a moment, tab closed mid-copy leaves a half file | Copy in the I/O worker in 4 MB slices with progress; write to `tmp-<id>` and rename/record only when done; clean up `tmp-*` at start. Option (Chromium): keep a File System Access handle instead of copying ("link"), re-asking permission each session |
| Hashing 700 MB | `crypto.subtle.digest` is one-shot: needs the whole file in memory | Random ids. Hash in the import pass with a streaming hasher in the I/O worker (small vendored SHA-256 or xxHash128 in JS/wasm, no npm) only for dedupe; dedupe can also start on size + first/last 1 MB |
| Latency of streamed reads | A CD seek stalls the emulator while a chunk is fetched | 256 KB chunks with LRU; OPFS reads are local (sub-ms to a few ms); read-ahead of the next chunk on sequential access; the mailbox timeout returns zeros rather than hang |
| Memory | 64 MB LRU per CD (`RAW_CACHE_CHUNKS`) x several VMs x mobile = OOM | Smaller cache for media (16 MB), one budget per page; floppies held whole (tiny) |
| Virtual FS vs callback reads | 86Box, Arculator, VICE, UAE `fopen` a path; others call `workerApi.disks` | One shared JS helper that makes an Emscripten FS node backed by `workerApi.disks` (from 86Box's `host_js_mount_disks`), created on demand; jsbeeb/trs80 read whole buffers |
| Hot-swap signalling | Guest does not notice the change (stale directory, no UNIT ATTENTION, wrong disk-change line) | Use each emulator's own media-change path (86Box `insert` callback, libretro eject state, Qt-equivalent sequences), never swap bytes under a mounted disk |
| Guest locks the drive | Mac OS / Windows prevent removal; physical eject button refused | Mirror the lock in `mediaStatusAddr`; eject button does nothing when locked, like the real thing; panel "Force eject" with a warning; DingusPPC needs eject before insert (`MEDIA_PRESENT`) |
| CD format variety | bin/cue, mdf/mds, ccd, chd, cdi, gdi, toast, mixed-mode, audio tracks | Store multi-file items; per-emulator accepted-format list in `SlotSpec`/emulator table, checked before insert with a clear message; convert nothing in v1; CHD only where the core reads it |
| Floppy geometry ambiguity | 720 KB = PC DD or Atari ST or 5.25" QD; 800 KB = Mac GCR, Acorn ADFS; 819200 vs 901120 (Amiga); `.adf` is Amiga and Acorn; `.dsk` is Apple, PC, TRS-80, Mac | Extension + size + signature, always shown and overridable; keep the original extension so each emulator applies its own detection; the slot accepts by kind, the emulator rejects by format |
| GCR / Apple / copy protection | Sector dumps lose timing; protected disks need `.woz`/`.nib`/`.g64`/`.86f`; Mac 400K/800K is GCR on a 3.5" shell | Treat flux/nibble formats as first-class `format`s; pass bytes through untouched; never "normalise" an image |
| Overlay consistency | Same floppy in two running machines writes two ways; overlay from a different base after a re-import; a second tab holds the exclusive handle | One I/O worker per page owns overlays (no double open in a tab); a floppy item can be in one slot at a time (it is one physical object); fingerprint header (as `disk-overlay.ts`) ties an overlay to its base; second tab runs that floppy read-only and says so (Web Locks) |
| Save states (if added later) | Restored state expects a disk that is gone or changed | Record `mediaId + overlay generation` per slot in any save state; refuse or warn on mismatch |
| Booting from media | Hot insert after power on is too late to boot | `startVm(options.media)` resolves slots into the emulator's boot config (cfg, args) |
| COOP/COEP | SharedArrayBuffer and threads need cross-origin isolation (`host.ts` refuses without it); dropped files are fine, but any remote fetch of media (URLs) would need CORP | Keep media local; no "import from URL" in v1; the I/O worker is same-origin |
| Security of user files | Malformed images hit C parsers; huge names; script in names | Wasm sandbox contains memory bugs; worker errors already reported, add a watchdog note for a stuck VM; names drawn with `fillText`/`textContent` only; OPFS names from ids, never from user names (`overlayDirName` already sanitises); nothing is uploaded; Electron folder backend must refuse paths outside its folder |
| Third-party prop media | Win3.1/Win95 box disks look insertable but have no image | Decide (below); until then they are not `into`-able, or they insert as "blank/unreadable" |
| 3D picking and physics | Small thin items are hard to pick; items fall through or sink into the desk; tray geometry blocks the drop | Use the accessory hold system (no free physics): items lie on the table plane; a slightly larger invisible pick proxy per item; insertion is a scripted tween, not a collision |
| Accessibility | Drag-only insertion excludes keyboard and screen reader users | Panel "Insert into..." and "Eject" for every action; status text for LED/tray; `prefers-reduced-motion` shortens the tweens |
| Mobile | Little memory, heavy emulators, small targets | Library panel first; smaller caches; floppies before CDs; hold system already touch-aware |
| Testability | Browser-only paths are hard to test | Pure modules (`detect.ts`, `cue.ts`, protocol packing) tested in Node like `scripts/test-pc-config.mjs`; the mailbox tested with two Node `worker_threads`; per-emulator `emulators/*/vm/test-web.mjs` get an insert/eject case; debug URL `?media_insert=<slot>:<id>` |
| Existing floppy library and users' data | Two libraries, or lost floppies and overlays | Migrate `computeum-floppies` once, keep ids, keep `floppy-<id>` overlays (or move them to `media-overlays/` in the same pass) |

---

## Decisions to make now (cheap now, costly later)

1. **Media id scheme.** Random stable id, with `contentHash` as a separate optional field (recommended), or the
   content hash as the id (as section 1 says). Scene items, slot state, overlays and any save states all point at
   the id, and hashing a 700 MB file needs a streaming hasher. Changing it later breaks every stored reference.
2. **Overlay key.** Per media item, shared by every machine (matches today's `floppy-<id>` and the physical
   object), or per item + VM (section 7 today). Recommended: per item. Pick before anything writes.
3. **Multi-file items.** `files[]` in the schema from day one (cue/bin, gdi), even if v1 imports single files only.
4. **Keep original file names and extensions** in what the emulator sees (loaders pick by extension).
5. **Reserve the protocol words** in `src/vm/shared.ts` now (`mediaActionAddr`, `mediaStatusAddr`, the media table),
   and the `WorkerMessage` names, so emulator patches can start in parallel.
6. **The media I/O worker as the only owner of OPFS media handles.** Agreeing this up front avoids per-emulator
   ad-hoc loading (whole buffers in `WorkerConfig`, as the custom PC does today).
7. **Slot split.** Logical `SlotSpec` on `VmDefinition` (or generated), 3D `SlotPart` on `Machine`; node naming
   convention for mouths and seats in the Blender scripts (`<Slot>_Mouth`, `<Slot>_Seat`) before more models ship.
8. **Kinds list.** Add `umd` (PSP) and `floppy-8` now; decide whether DVD is a separate kind (the iMac G4 drive is
   a DVD drive; nothing here needs DVD images yet) and whether cartridges will join this system later.
9. **One floppy, one place.** An item can be in at most one slot at a time (makes overlay locking trivial).
10. **Bundled prop media** (Windows 3.1 disks, Windows 95 CD): stay decorative, become "blank" media, or let the user
    bind a library image to a prop. This affects the "no bundled media" rule and the accessory code.
11. **Copy vs link** for big images on Chromium (File System Access handle kept, no copy, permission per session).
12. **Electron backend shape.** `MediaSource` with `path(id)` (native backends need real files), served to wasm VMs by
    the Rust server's Range route; same ids and metadata as the browser so a library can move between them.

## Build order

1. **Storage + import + library panel** (no 3D). Kind detection, OPFS, hash dedupe.
   Plus: the media I/O worker, migration of `computeum-floppies`, `files[]` schema.
   **Phase 1 status (2026-11-21): done, uncommitted.** `3d-web/src/media/` has types, kinds (registry with
   protocol codes), detect, cue (also groups .ccd/.mds siblings), library (IndexedDB `computeum-media`; items link
   the user's file by handle, no OPFS copy; migrated floppies keep their bytes as an IndexedDB Blob and their old
   `vm-disks/floppy-<id>/` overlay), import, io-client + io-worker (reads via `getFile()` + `FileReaderSync`;
   overlays in `media-overlays/<id>/` through `DiskOverlay.openAt`), mailbox, media-disk, panel, label.
   `vm/shared.ts` reserves words 26 (action) and 27..28 (status), the media table (64 x 2048 bytes), the
   `media*` messages and optional `WorkerConfig.media`. Panel: Accessories menu "Media library…", or `?media=1`
   (also `window.__media`). Tests: `node 3d-web/scripts/test-media.mjs`. Not done yet: hashing/dedupe
   (`contentHash` empty), "Export changes", Insert/Eject (phase 2), `slots.ts`; the custom PC still reads the old
   `computeum-floppies` library (migration copies, it does not move).
   The code is the authoritative protocol (`vm/shared.ts`, `media/types.ts`). How it differs from the text above:
   status bytes are per slot index (order of `WorkerConfig.media.slots`), not per drive; the action word also has
   a slot field (bits: entry+1 0-7, action 8-11, drive 12-15, slot 16-19, kind code 20-27, read-only 28); table
   entries are 2048 bytes, not 512; the mailbox header has REQ/RESP sequence words (a late reply is ignored) and
   RES_LO/HI for SIZE; error codes are `MediaError`.
2. **Insert/eject on one emulator.** PC floppy then CD on 86Box, triggered from a panel
   button. Proves the full path.
   Revised: first point 86Box's **existing** floppy swap at the new library through the mailbox (proves storage,
   mailbox, hot add, overlay). Then **DingusPPC CD** (worker-only, already polled), which proves streaming a big
   image. Then 86Box CD (C patch).
   **Phase 2 status (2026-11-21): DingusPPC CD done, uncommitted.** Library CDs go into the running iMac G3 / G4
   from the panel ("Insert into…" / "Eject" per tile) and at power on. `vms.ts`: `slots` (`cd0`, hot) on both
   iMacs. `vm/host.ts`: per VM a mailbox + media table, `Vm.slots/mediaInsert/mediaEject/mediaIn/mediaStatus`,
   word 26 queued like the floppy word, events through `onVmMedia` (status/rejected/ejected, with the item),
   `vmsWithSlots`/`onVmsChange`, `setBootMediaProvider`, `VmOptions.media` (boot media; DingusPPC gets
   `--cdr_img <name>`). `vm/worker-media.ts` (MediaPort): drains word 26 inside `consumeCdromName`, mounts table
   entries as `MediaDisk`s (`DisksApi.add/remove`), posts status. `media/cd-swap.ts`: the DingusPPC sequencer (no C
   change, no rebuild): insert while a disc is in = our own eject-button press via `consumeCdromTrayAction`, then
   the name on the next poll; the button does nothing while Mac OS has the disc mounted, so that insert is refused
   ("locked") and Eject only sets `locked`; a guest Put Away (tray opens) posts `media_ejected`. DingusPPC's
   "Cannot insert CD-ROM image" `reportError` becomes `media_rejected`, not a VM error. `media/slots.ts` +
   `slot-state.ts`: slot state per VmDefinition.id in localStorage (`computeum-media-slots`); a stopped VM keeps
   its disc and boots with it. Protocol additions: table entries carry the item id (after the files); disk names
   `m-<itemId>-<i>/<name>` (`mediaDiskName`); `media_rejected/ejected` carry `entry`.
   A refused swap puts the old disc back in the slot state (host `replaced`, slots.ts). Proven in the browser on
   the iMac G3 (OS 9.2.2): boot with the CD in (TESTCD on the desktop); hot insert into the empty closed drive, and
   into the open tray after a Put Away (mounted); Eject while mounted -> locked; swap A -> B while A mounted ->
   refused "locked", A stays recorded; Finder Put Away -> `media_ejected`, state cleared; then B -> OTHERCD
   mounted. Not run in the browser: the iMac G4 VM, the open-failed reject (unit-tested in
   `scripts/test-media.mjs` with a fake DingusPPC poll), ejecting an unmounted but present disc.
   Gaps: no force eject of a guest-locked disc (needs a DingusPPC tray code that calls `open_tray()` ignoring the
   lock + wasm rebuild); only files[0] reaches DingusPPC (plain 2048 or raw Mode 1 single-track images, no
   .cue audio); slots are keyed by VM, not by Machine (no 3D/drive-part wiring, `main.ts` untouched); a boot disc
   whose file needs permission again is skipped (stays recorded; insert it from the panel); Snow/Previous
   `consumeFloppyName/consumeDiskName` still stubs (prebuilt modules not inspected); 86Box not wired.
3. **Media GLBs + label textures + spawning** items into the scene.
4. **Slot nodes + insert animation** on one machine, then roll out to the rest.
   **Phase 3 status (2026-11-22): items in the scene + iMac G3 CD by hand done, uncommitted.** `media/item.ts`: a
   library item as an accessory (`media:<itemId>`, one copy per item: one physical disk), the kind's GLB
   (`3.5-floppy.glb`, `5.25-floppy.glb`, `cd-1.glb`) loaded once and cloned (shared geometry; own material copies;
   own label `CanvasTexture`, freed with it), materials found by name. Label canvas per shape (`label.ts labelSize`:
   3.5" 512x394, CD 512x512 ring, 5.25" 512x132). 3.5": `Label` material, flipY false. CD: `Label` (MASK), disc turned
   half round so the label reads from the front; `Disc` forced opaque with alphaTest 0.25 (the clear hub is cut away,
   so the table shows through it) so it sorts, shadows and glows like a solid; `look.disc` tints it. 5.25": a decal
   quad over the jacket's painted strip (+0.12 mm, polygonOffset); shell tint skipped on the near-black jacket (3.5":
   shell texture scaled by chosen / default colour in linear light). `accessories.ts`: `spawnDef(def, {hand, at})` for
   defs not in the menu, `notice()`, `HandItem.into` is a target or a list (`IntoTarget`: `fits`, `hover` point; the
   nearest hit wins; a non-fitting one tints red, shows why, and a click does nothing), `body.into()`.
   `media/drive-parts.ts`: `SlotPart` (`slot`, `part: 'tray'`, `label`, optional `mouth`/`seated`/`tray` nodes,
   `seatMaterials`, `aim`); without named nodes the seat is the spindle hub (by material) on the slideDrive's tray[0]
   plus a ray down onto the drawer alone, the mouth is over the open tray. `machines.ts`: `Machine.slots`, set on the
   iMac G3 (`cd0`, aimed at the tray, eject button or the front of the case). `media/scene.ts` (bound in `main.ts`
   `activate`, unbound before `accessories.unbind`): items follow the slot state (slots.ts stays the one truth):
   recorded in this machine -> seated on the tray (rides it in and out); unrecorded -> out on the open tray, to be
   taken; recorded elsewhere -> off this table. Insert by hand: tray out (unless the VM has it out), onto the hub,
   tray in, `slots.insert` (file permission asked on the click). Refused -> back out on the tray with the reason.
   Taking it off a tray the page opened closes the tray; a tray pushed in with a disc on it puts it in
   (`slots.record` when the VM is off). Off: "Turn on the iMac G3 to open the CD drive". Panel: "Put in scene" /
   "Off table" per tile (`media/scene-hook.ts`, so the panel stays scene-free); deleting an item takes it off the
   table; rename/look restyles the label. Persistence: drive contents from slots.ts; table items per machine in
   localStorage `computeum-media-scene` (ids + x/z/yaw; accessories themselves keep nothing). Debug:
   `window.__mediaScene` (list, pickUp, into, parts), `__accessories.putBack()` puts the held item in.
   Proven in the browser (iMac G3, OS 9.2.2, blob-backed library items): CD, 3.5" and 5.25" items on the table with
   labels; held floppy over the drive -> red "Does not fit", click refused; off -> "Turn on..." refused; CD by hand
   into the empty closed drive -> TESTCD mounted; Finder Put Away -> disc out on the VM's open tray, taken into the
   hand, put back into the open tray -> inserted (DingusPPC closed the tray); panel Eject while mounted -> "The Mac is
   using the disc" notice; reload -> disc seated, floppies at their spots, then boot mounts it; panel Take out while
   off -> disc out on the tray, tray closed by hand -> recorded again; machine switch away and back restores;
   a 1000-byte "CD" inserted by hand -> DingusPPC refused ("could not open the image"), disc back out on the tray
   with the reason, taking it off closed the tray; deleting it from the library removed it; panel "Insert into"
   with the disc on the table -> it animates onto the tray and in.
   The iMac's own eject button (real pointer): disc present but not mounted -> tray out, disc on it; mounted ->
   nothing moves and the "Mac is using the disc" notice (`main.ts` routes the button through `vm.mediaEject` while a
   library disc is in); clicking the tray front with the disc on it -> back in and inserted. Real pointer clicks:
   Put in scene, the off / wrong-kind refusals, the first CD insert, taking the disc off the tray, the eject button,
   the tray push. Driven by hooks: Put Away (Cmd-Y keys into the VM), `putBack()`, `drop()`, panel paths through
   `slots.insert/eject`, the broken-CD insert (it went onto a tray that still held the other disc, through a hold
   replacing a hold; `putIn` now re-checks the drive). Not proven: touch, the CD underside, gold/black disc tint (the
   label covers the top face), types (no tsc; esbuild does not type-check).
   Not done / gaps: only the iMac G3 has `slots` (the G4's optical-drive door + tray needs its tray node, direction
   and travel in a spec); the 3.5" kind default `look.shell` (#2e2e32, dark) does not match the light grey model,
   so the default shows the model's colour and the panel thumbnail stays dark; no named mouth/seat empties in the
   models yet (derived); cassettes have no model;
   items on a tray the page opened stay out until taken (pushing that tray does nothing while the VM's tray is shut).
   Next for floppies (86Box): a `part: 'slot'` mechanism in drive-parts.ts (item slides along the mouth's -z out of
   sight; eject slides it half out; the custom PC's `floppy-drive.ts` eject button calls `slots.eject`), mouth nodes
   from `pc-build/assemble.ts` per fitted drive (floppy-drive-1.glb has `EjectButton`/`LED_Green`), `Machine.slots`
   built from `build.fdd`/`build.cdrom` like the VM side, and 86Box's floppy swap answering the media protocol.
   **Phase 3b status (2026-11-22): CD look fixed, iMac G4 DVD drive wired, uncommitted.** What was wrong with the
   CD: the source atlas draws the clear parts with a low alpha (0.07-0.22), and the app's `alphaTest 0.25` threw all
   of it away. The clear hub went (the hole read as about 39 mm, not 15 mm), and so did the outer and hole walls and
   the rim (a paper-thin disc). The data side was the atlas's CD-R dye khaki under metal (dark olive), and the label
   was paper white to the edge. Now `models/components/cd-1/scripts/export_web_glb.py` assigns materials by face (rings at
   7.5 / 19.5 / 59.6 / 60 mm): `Label` (top face outside 19.5 mm, uv 256 px = 60 mm), `Disc` (data side + outer wall,
   OPAQUE silver, normal map, no colour image), `Hub` (everything inside 19.5 mm, BLEND 0.3). `item.ts discLook`:
   `Disc` becomes a `MeshPhysicalMaterial` (metal, roughness 0.16, iridescence 1, anisotropy 0.8 with a generated
   circumferential direction map fitted from the face's uv, `glossEnv` reflections); `Hub` is see-through with no
   shadow. `label.ts`: printed 21.5-58 mm, so a mirror band and a bright rim show through. Size (120 x 1.2 mm), label
   orientation (upright from the front, not mirrored) and face winding were right. The floppies were not changed.
   iMac G4: `Machine.slots` on `g4` (`cd0`, "DVD drive"). The tray node is `Optical drive | tray | slide local Y`
   (origin at the tray's front edge, door first, then the tray 140 mm out along +z, 1.75 s). The disc sits in the
   120 mm recess, 68 mm behind the front (`seatAt: [0, -0.0665]` in the tray's frame; the height comes from a ray
   onto the recess floor). Aim at the tray, the door or the dome. New `SlotPart` fields: `seatAt`, `direction`,
   `travel`, `seconds`. No `main.ts` change: the stage already passes the G4's `initOpticalDrive` as `drive`.
   Suggested model empties, not added: `Optical drive | disc seat` (child of the tray, at the recess centre on its
   floor) and a mouth empty above it. `scene.ts`: in a swap (the old disc out on the tray, the new one already in),
   the seated disc is hidden until the one on the tray is taken. Proven in the browser: CD close-ups on the table
   (top, underside, grazing, edge-on) and on the G4's open tray; held over the G4 -> "Click to put Test CD in the DVD
   drive"; off -> "Turn on the iMac G4 to open the DVD drive"; floppy -> "Does not fit"; real pointer insert into the
   running G4 -> door and tray out, disc onto the recess, tray in, slot recorded; reload -> disc seated, power on ->
   `--cdr_img` and status present; `slots.insert` of a second CD into the running G4 -> DingusPPC swap (old disc out
   on the tray, new one in, present). Not proven: that Mac OS X mounted the disc (the image boots to the Setup
   Assistant, so there is no desktop), a guest eject or Put Away on the G4, and the keyboard's eject key. Gap: on the G4
   the CD actions were slow or stalled. The hand insert in the first boot and a panel eject at the Welcome screen got
   no answer from the worker for 40+ s, the guest pointer did not move, and the first boot's screen went black. The
   swap later went through in the second boot. This looks like DingusPPC's event poll (`hostevents_js.cpp`, every
   11 ms) being starved under OS X; it was not investigated.
   **Phase 4 status (2026-11-22): 86Box floppies through the library on the custom PC, uncommitted.** 86Box
   (`external-sources/86Box/src/wasm/`, rebuilt with `emulators/pc/vm/build-86box-wasm.sh web`): `host_js.c` makes
   `/disks/<path>` nodes through one helper (`self.host86DiskNode(name, path)`: folders made, an old node replaced),
   used at start-up and on demand; `host_js_floppy_action` reads the old `floppyActionAddr` word first (kept for
   anything else), then `workerApi.media.takeFloppy()`; `wasm_main.c frontend_floppy` answers every swap with the new
   `host_floppy_done(drive, action, ok)` (1 done / disk in, 0 image refused, -1 no drive; -2 from JS when no node
   could be made), passed on only for media-word swaps. Worker: `media/floppy-swap.ts` (`FloppySlots`, pure, tested
   with a fake 86Box): one command in flight; an insert into a full drive reports the old item `media_ejected` before
   the new one is in or `media_rejected`; eject always works; the 86Box status word becomes BUSY (motor) / PRESENT;
   boot media are handed over on 86Box's first pass (before the BIOS looks), so no cfg `fdd_0N_fn`; a name 86Box
   would not know by extension gets `.img` added for its FS node (`floppyFsName`). `MediaPort.takeFloppy/floppyDone/
   floppyStatus`. Writes go `MediaDisk` -> mailbox -> I/O worker overlay (`media-overlays/<id>/`, or the migrated
   item's old `vm-disks/floppy-<id>/`). Custom PC: `pc-build/media-slots.ts` (`buildSlots`: `fd0`/`fd1` per fitted
   drive, 3.5"/5.25" by the part, hot; `cd0` declared, not hot, not wired); `pc-build/vm.ts` no longer copies floppy
   images in as `extraDisks` (that also avoids two OPFS handles on a migrated floppy's overlay); slot state for every
   custom PC is under `pc-parts`. `pc-build/media-bridge.ts`: the old picker's floppy choosers and the slots stay in
   step both ways (an old `diskInDrive` is recorded once); `main.ts` lost its `onDiskChanged`/`floppyInsert` path and
   the "disk gone -> clear picker" rule (LEDs still follow the motor). 3D: `SlotPart.part: 'slot'` (`drive-parts.ts`):
   drive node `part:fdd<i>:<bay>` (`assemble.ts towerSlots`), mouth derived from the drive's `Shutter` (door flap)
   centre at the `Bezel` front, item turned to the drive's world yaw; mouth = 30 mm out in front, seat = all in (3 mm
   behind the mouth), out = 30 mm sticking out; `open` always true. `scene.ts`: slide in (line up 0.45 s, in 0.55 s),
   hidden while seated, eject slides it half out to be taken; insertion allowed while the PC is off (recorded, in the
   drive at power on); hints without "the" (`properName`); the drive's eject button calls `slots.eject` (works off
   too). Rebound when the picker swaps a drive model. Suggested model empties, not added: `Floppy mouth` (centre of
   the slot at the bezel face) and `Floppy seat` in `floppy-drive-1.glb`.
   Proven in the browser (a saved custom PC with the stock PVI-486 parts and the MPF920; two 1.44 MB FAT12 images
   made in the session: a boot sector test program "BOOTDISK" and "DATADISK" with HELLO.TXT; blob library items):
   real-pointer pick up -> "Click to put Boot Test in Drive A:" -> slide in while off -> recorded; power on -> the
   BIOS booted the floppy ("COMPUTEUM FLOPPY TEST: booted from A:", its INT 13h read of the root shows BOOTDISK);
   the drive's eject button (real pointer) -> `media_ejected`, floppy half out, "Click to take Boot Test out", taken
   to the table; Data Disk picked up and put in by hand while running -> the guest's INT 13h read shows DATADISK /
   HELLO TXT; a second boot program (v2) printing INT 13h AH=16h showed the change line: 00 on the boot disk, 06 on
   the first read after a hot swap, 00 on the next (what DOS needs to drop its cached FAT); guest write (INT 13h AH=03, last sector) -> eject (panel path) -> reinsert
   -> the guest reads the written sector back; the base blob's SHA-1 unchanged, its overlay in
   `media-overlays/fddatatest01/`, and the written sector was still there after a page reload and a new power on;
   swap into a full drive -> old one out half, new one in; a 100-byte "floppy" -> refused before 86Box
   (`media_rejected`, size < 512: an empty file would hit 86Box's `fatal()` in `fdd_load`), the disk already in stays
   in and recorded; a CD held over the drive -> "Does not fit: Drive A: takes 3.5" floppy only"; boot media recorded
   from the panel path (`slots.record`) while off; the floppies on the table came back after a reload; the picker's
   `pc-build:disks:v1` followed the slot. Not proven: DOS / Windows `dir a:` (no OS image was available: proven with
   boot-sector programs instead), an image 86Box itself refuses (its raw loader took even a 1000-byte file), the old
   picker UI's own choosers by hand, the LED, touch, drive B:, 5.25" drives (no model), the other PC VMs, and
   file-handle (imported) floppies: all tests used blob items. Gap: an imported floppy put in while the PC is off
   may need file permission again after a reload; its power-on open then fails, it stays recorded and hidden in the
   drive and the guest sees an empty drive (ask for access in the power-button click, or slide it out with the
   reason on a boot rejection).
5. **More emulators**, then cassettes and the tape transport.
   Order by cost: Snow, Previous (worker only), BBC, TRS-80, Arculator, VICE, Apple II, PS1, Dreamcast, PSP.

## Open items

- Exact floppy variants beyond 3.5" and 5.25" (8", Apple 400K/800K GCR, Amiga) and how each
  maps to a slot kind.
- Multi-track CD formats and audio CDs (`.cue/.bin`) per emulator.
- Whether to let users export a modified floppy overlay back out as a file.
  (Proposed above: yes, "Export changes" in the panel.)
- Which CD image types DingusPPC's CD-ROM image class accepts (plain ISO only?).
- Whether AppleWin-rs ships the Disk II boot ROM.
- C64 disk speed with true drive emulation in wasm.
- `Atomics.waitAsync` availability in the Firefox versions we support.

## Decisions made (user, 2026-11-21)

These override anything above that disagrees.

- **Overlay key:** per item. One item = one physical floppy; its writes follow it into any machine. Item id is random and stable, with a separate content hash.
- **Storage:** link to the user's file (File System Access API), no copy. Chromium only; Safari and Firefox are not supported for media import. The user may need to re-grant access on a new session, so the library must handle a "needs permission" state per item. Electron uses real paths (`path(id)` on the backend).
- **Multi-file items:** `files[]` from day one (cue/bin, gdi).
- **Prop media:** the Win 3.1 / Win 95 box disks can be bound to a user image, so props go through the same library and slot system.
- **Media kinds:** floppy-3.5, floppy-5.25, cd, cassette only for now. The kind list must be data-driven (registry of kind -> detection, look, slot rules) so umd, floppy-8, dvd etc. are additions, not rewrites.
- **Build order:** 86Box floppy swap onto the library first, then the DingusPPC CD (proves big-file streaming), then the 86Box CD patch.
