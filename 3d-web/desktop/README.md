# Virtual Computer Museum desktop app (Electron)

The same 3d-web page as the website, in an Electron window. Only the backend changes: the app starts the
same Rust server (`../server`, on 127.0.0.1 and a free port) and loads it. The wasm emulators run as they do on
the web, since the server sends COOP/COEP and `crossOriginIsolated` is true. Machines with a **native backend**
run a native process instead. The first is the iPhone 4, as QEMU. The page finds the native backends through
`window.computeumNative` (set by `preload.js`; see `src/vm/native.ts`). On the website that bridge is missing,
so the iPhone 4 stays display-only.

## Run
```sh
cd 3d-web/desktop
npm install            # once: Electron (the only npm in the project; 3d-web itself builds with esbuild alone)
# if node_modules/electron/dist is missing afterwards: node node_modules/electron/install.js
npm start              # builds dist/ first only if it is missing; `npm start -- --rebuild` forces build.sh
npm start -- --machine iphone-4                # open straight on a machine
COMPUTEUM_NATIVE_MOCK=1 npm start              # the protocol mock (mock-qemu.mjs) in place of QEMU
npm start -- --selftest --selftest-out /path/out.png   # see below
```

## Files
- `main.js`: the server, the window, and the native VM manager. Each start clones the device with `cp -c -R`
  (APFS, instant) into `run-<ts>`. It spawns the emulator with fd 3 as the NFB1 channel
  (`docs/native-app-protocol.md`) and forwards frames to the page. Only the newest frame is kept while the page
  is still drawing the last one. It deletes the clone when the VM exits, and kills everything on quit. The
  launch settings for each machine (binary, device, clone dir, QEMU args) are all in `NATIVE` at the top.
- `preload.js`: exposes `window.computeumNative = { info, startVm(id) }`. `startVm` returns a handle with
  `onFrame`, `onExit`, `onLog`, `onStatus`, `touch(phase, x, y)`, `button(id, down)` and `stop()`.
- `mock-qemu.mjs`: speaks NFB1 on fd 3. It draws a test picture with coloured corners and an up arrow, a lock
  slider that a horizontal swipe unlocks, a dot at each touch, and one orange square per Home press.

## Environment
| variable | default |
|---|---|
| `COMPUTEUM_QEMU_IPHONE4` | `~/Developer/qemu-ios-native/build-native/qemu-system-arm` |
| `COMPUTEUM_IPHONE4_DEVICE` | `<repo>/devices/n90ap-8C148-agent-v4` (never written: QEMU only ever gets a clone) |
| `COMPUTEUM_NATIVE_TEMP` | `<repo>/temp/iphone4-native` (clones) |
| `COMPUTEUM_PS2_BIN` | `<repo>/external-sources/armsx2/build-arm64/external-frontend/computeum-ps2` (build: `emulators/ps2/vm/build-native.sh`) |
| `COMPUTEUM_PS2_BIOS` | `<userData>/ps2/bios` (your own PS2 BIOS dump; none is included) |
| `COMPUTEUM_NATIVE_MOCK=1` | use `mock-qemu.mjs` |
| `COMPUTEUM_NATIVE_LOG=1` | print the emulator's serial and stderr |

The iPhone 4 counts as available only when its binary exists, or with the mock. Otherwise it stays display-only
in the app too.

## Modem and phone network
A custom PC with the modem part (PC Builder, "Modem") gets 86Box's Hayes modem on COM2. Its TCP goes through the
server: the worker calls `/native/net/` (`server/src/net.rs`, `src/vm/native-net.ts`, the 86Box side is
`external-sources/86Box/src/wasm/wasm_netsocket.c`). `ATDT host:port` dials any TCP host. The server also runs the
museum ISP on 127.0.0.1:20190 (PPP dial-up, `server/src/ppp.rs` + `isp.rs`); the modem's phonebook maps
1-800-555-0190 to it (`src/pc-build/phone.ts`). The ISP sends port 80 to Protoweb by default; Settings > Network
switches to TheOldNet (by year) or the live Internet, and sets the line speed. TheOldNet's proxy needs a login: the
shared one it publishes is the default, and Settings > Network can set another if it changes. A slip on the desk beside each modem
PC (`src/pc-build/modem-slip.ts`) has the number. The server prints one `net:`/`isp:` line per call or socket opened.

## Self test
`--selftest` opens `?machine=iphone-4` in a window that is shown but not focused, and starts the phone
(`imac.stage.phone.start()`). It waits for frames, then `--selftest-settle` ms more (default 1.5 s with the
mock, 90 s real). It then does a real mouse click on the middle of the 3D screen, a scripted slide-to-unlock
swipe (`imac.stage.phone.debugTouch`) and a Home press. It writes `<out>-lock.png`, `<out>-unlocked.png` and
`<out>.png` (window captures), each with a `-frame.png` (the emulator's own frame, full size), then quits.
`--selftest-boot` ms is how long to wait for the first frame (default 240 s).
