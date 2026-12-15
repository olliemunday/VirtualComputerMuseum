# Native app: QEMU ↔ Electron protocol (NFB1)

The desktop app (Electron, `3d-web/desktop/`) runs the same 3d-web frontend as the website. A machine whose
backend can be native (first: iPhone 4) runs a native emulator process instead of a wasm worker when the page
is inside the app (`window.computeumNative` exists, from the preload).

## Transport
- Electron main spawns `qemu-system-arm` with an extra pipe on fd 3 (`stdio: ['ignore','pipe','pipe','pipe']`;
  on macOS libuv makes it a socketpair, full duplex). QEMU reads the fd number from env `QEMU_NFB_FD=3`.
  Fallback if fd 3 is not a socket: env `QEMU_NFB_SOCKET=<path>` (unix socket, QEMU connects).
- No network endpoint is ever opened.

## QEMU → host: messages
Each message: 12-byte header, little-endian u32 words: `magic = 0x3142464E ("NFB1")`, `type`, `len` (payload bytes),
then `len` bytes.
- `type 1 FRAME`: payload = u32 `width`, u32 `height`, u32 `seq` (frame counter), then `width*height*4` bytes of
  tightly packed RGBA (R,G,B,A byte order, A = 255). Sent at most once per display refresh, only when the screen
  changed. QEMU never blocks on the fd: if the previous message is still being written, the new frame is dropped
  (the latest frame wins when the fd drains).
- `type 2 STATUS`: payload = u32 `guest_ticks`, u32 `vclock_lo`, u32 `vclock_hi` (liveness), about once a second.

## Host → QEMU: input records
Fixed 16-byte records, little-endian u32 `kind, a, b, c` (same as wasm-fb's ring):
- `kind 1 TOUCH`: `a` = phase (0 begin, 1 move, 2 end), `b` = x, `c` = y, both 0..32767 across the panel (640×960).
- `kind 2 BUTTON`: `a` = IPodTouchButton (as wasm-fb / hw/arm/ipod_touch_buttons.h), `b` = 1 down / 0 up.

## Lifetime
- QEMU exits when the fd closes (EOF). Electron kills it on window close / power off.
- Each launch runs on a fresh APFS clone (`cp -c`) of the device dir, so the pristine device (and the web
  build's snapshots, which pair with its NAND) is never written.

## PlayStation 2 (`ps2`)
Same framing and record layout as above; the iPhone messages are unchanged. The transport is any full-duplex byte
stream: fd 3 (a socketpair) on macOS/Linux today, a named pipe on Windows later. Nothing here depends on which.

### Launch contract
- main.js spawns the PS2 binary with fd 3 as above and env `COMPUTEUM_NFB_FD=3`.
- Args: `--bios <dir or file> --disc <iso path | none> --nfb-fd 3`. The BIOS comes from env `COMPUTEUM_PS2_BIOS`
  (default `<userData>/ps2/bios`); the disc is a file under the app's data folder `media/` (a library item with a
  `native` or downloaded `remote` source), checked by main.js before it is passed. Paths never travel over the pipe.
- The page puts the disc in from the media library: the PS2's tray is a media slot (`disc0`, takes `dvd` and `cd`;
  src/ps2.ts `ps2SlotVm`, listed in the panel's "Insert into…" while the console is on show, off or on). Power on boots
  the disc in the tray; a disc put in or taken out while it runs restarts the emulator with it (v1; `COMMAND 3` is
  reserved for a live swap). `?ps2_disc=<path under media/>` boots that path instead.
- The emulator exits on EOF of fd 3 (window closed, power off). main.js kills it 3 s later if it has not.
- No device clone: the PS2 keeps no per-run state outside the BIOS dir (memory cards: later, under `<userData>/ps2/`).

### Emulator → host
- `type 1 FRAME`: as above. The size may change at any frame (the PS2 switches resolution: 640×448, 512×448,
  640×224, 640×512 PAL, ...); the host resizes its picture to match. The emulator sends its native internal
  resolution (no upscaling), RGBA, A = 255.
- `type 2 STATUS`: as above.
- `type 3 AUDIO`: payload = u32 `sample_rate` (48000 for the SPU2), u32 `channels` (2), then interleaved signed
  16-bit little-endian PCM (`channels` samples per frame). Send in chunks of about 10-20 ms (480-960 frames at
  48 kHz). The host queues it in a small ring (about 0.25 s) and drops chunks that do not fit, so the emulator
  should pace itself to real time rather than to the pipe.

### Host → emulator (16-byte records `kind, a, b, c`)
- `kind 3 PAD`: `a` = port (0 or 1); `b` = button bitmask, **1 = pressed** (the DualShock 2 wire is active low:
  invert when feeding the SIO2 pad), bits in DualShock 2 order:
  `0 Select, 1 L3, 2 R3, 3 Start, 4 Up, 5 Right, 6 Down, 7 Left, 8 L2, 9 R2, 10 L1, 11 R1, 12 Triangle, 13 Circle, 14 Cross, 15 Square`;
  `c` = analog sticks, `LX | LY << 8 | RX << 16 | RY << 24`, each 0..255, 0x80 centre (0 = left / up).
  The host sends a record whenever the state of a port changes (it is the whole state, not a delta).
- `kind 4 COMMAND`: `a` = 1 reset (hard reset of the console), 2 open the tray / eject the disc, 3 insert disc.
  v1: the disc is only given at launch (`--disc`); changing it restarts the process with the new path, so
  `COMMAND 3` is reserved and the host does not send it yet. `b`, `c` = 0.
