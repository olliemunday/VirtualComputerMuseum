# Native storage: media and PC disks in the desktop app

Status: steps 1 and 2 built (server `/native/` route, `src/vm/native-disk.ts`, Custom PC HDD as `disks/<buildId>/hdd-<id>.img`,
erased with the PC). Media library on the app folder (step 3) and the storage panel (step 4) are still to do. Not yet run end to end
with a booted Custom PC in the app. On a drive that is not APFS (exFAT) the "sparse" file takes its full size on disk.
 The Custom PC becomes a desktop-app-only feature (`hasNative()` in `src/vm/native.ts`).
Decisions (user, 2026-11-22): data lives in the app data folder; the PC keeps running 86Box wasm, with its files
served by the Rust server (not a native 86Box process yet).

## Why change anything
In the browser, HDD changes are a chunk overlay in OPFS (`src/vm/disk-overlay.ts`, `src/vm/host.ts` storageKey) and
media are File System Access handles in IndexedDB (`src/media/library.ts`, `src/media/io-worker.ts`). Both are
invisible to the user, capped by the browser quota, lost with site data, and unreadable by a native process.
In the app both become plain files the user can see, back up and move.

## Layout (root = `app.getPath('userData')` = `~/Library/Application Support/Computeum`, override `COMPUTEUM_DATA`)
```
disks/<buildId>/<hddId>.img        raw HDD image, sparse, written in place (no overlay)
disks/<buildId>/nvram-<boardId>    86Box NVRAM
media/<itemId>/<file name>         imported media (copy), original name + extension kept
media/<itemId>/link.json           or a link: { path } to the user's own file (never written)
media/<itemId>/meta.json           MediaItem metadata (same shape as src/media/types.ts)
floppy-writes/<itemId>.img         writable copy of a floppy made on its first write (original untouched)
```
Item ids stay random and stable (media-plan decision), so a library can move between browser and app later.

## Pieces
1. **Rust server** (`server/src/main.rs`): `--data DIR --token T`. New route `/native/<area>/<path>` over `disks/`, `media/`,
   `floppy-writes/`: GET/HEAD with Range (exists), plus **PUT with `Content-Range: bytes a-b/*`** (write in place, extend
   the file; `X-Size` on the first PUT creates it sparse). Needs header `X-Computeum-Token`; no CORS on these routes
   (same-origin only, so a LAN browser or a webpage cannot reach them). `resolve()` already blocks `..` and dotfiles.
2. **Electron main** (`desktop/main.js`): picks the root, passes `--data` and a random per-launch token, and exposes
   `computeumNative.store` through the preload: `info.token`, `listMedia()`, `importMedia()` (native open dialog,
   copy or link), `deleteMedia(id)`, `createHdd(buildId, hddId, size)`, `deleteBuild(buildId)`, `reveal(path)`,
   `usage()`. Anything that only needs a path or a dialog lives here; byte traffic goes over HTTP.
3. **Page** (worker side): a `NativeDisk` with the same `read/write/flush` as `ChunkedDisk` (`Disk` in `src/vm/worker.ts`).
   Synchronous XHR from the worker (same trick as `disk.ts`) to the route above. A small chunk cache for reads,
   write-through, `flush()` on pause and close. `host.ts` `loadConfig` picks it when the disk has `native: true`.
4. **Media**: a `NativeMediaSource` for `src/media/library.ts` (list/import/delete via the preload, no permission
   re-grant state). `io-worker.ts`'s mailbox keeps working: it just reads via the Range route instead of a File handle.
5. **Custom PC** (`src/pc-build/vm.ts`): HDD becomes `{ native: 'disks/<buildId>/<hddId>.img', size }`; deleting a
   build erases its folder. Floppy picker shows the media library instead of `computeum-floppies`.

## Build order
1. Server PUT/Range route + token + `--data`; Electron wiring; curl test.
2. `NativeDisk`; Custom PC HDD on a real file; reboot test (data survives, file visible in Finder).
3. Media library on the app folder (import dialog, copy vs link); floppy writes; CD streaming through Range.
4. Storage panel in the app: usage per PC and per item, reveal in Finder, delete, change root.

## Open
- Migration of existing OPFS PCs: probably none (feature is new in the app); say so in the UI.
- Disk size limits: sparse files make large HDD cheap; show apparent vs used size.
- Quit mid-write: 86Box flushes on a timer; `flush()` on `before-quit` via a page message.
- Packaged builds: userData is right; dev (`npm start`) shares it, so tests should set `COMPUTEUM_DATA`.
