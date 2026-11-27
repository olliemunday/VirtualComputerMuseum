# gfx/ and host/: putting SpringBoard's pixels on a Mac window

This module serves the kernel side of the iOS 4.2.1 display path, as IOKit user clients:

- **AppleCLCD** for IOMobileFramebuffer;
- **IOCoreSurfaceRoot** for IOSurface and CoreSurface.

It also provides a host window that shows the composed screen and turns mouse and keys into touches and buttons. `CONTRACTS.md` has the reversed selector contracts. `GLES-PLAN.md` explains how GL fits in.

| file | what |
|---|---|
| `gfx.h` | `gfx::Gfx`: shared state for all tasks. It holds the surface table, the compositor and the clock, plus the two client factories. |
| `surface.cpp` | Surface table, the 0x4bc info block, the shared state block, and the compositor (3 layers + background, nearest scaling, BGRA/ARGB/565). |
| `coresurface.cpp` | IOCoreSurfaceRoot selectors 0-18. It includes a minimal IOCFSerialize XML reader. |
| `clcd.cpp` | AppleCLCD selectors 3-35. SwapEnd composes and presents. The vsync thread sends the async notification messages. |
| `register.cpp` | `gfx::registerUserClients(g)`: the `register_user_client` calls. Only for the main build. |
| `../host/display.{h,mm}` | `host::Display`: AppKit window (CALayer contents, aspect fit), touch and button callbacks, PNG dump, headless mode. |
| `tests/gfx_test.cpp` | Fake guest. It drives both clients with the trace's byte layouts, checks the contract, and shows the frame or writes a PNG. |
| `CMakeLists.txt` | Standalone build of the above. It does not need `kern/`, `cpu/` or dynarmic. |

## Build and test

```sh
cmake -S emulators/ios-user/gfx -B <build> -G Ninja && ninja -C <build>
<build>/gfx_test --headless --png <scratch>/frame.png   # contract checks + one frame, no window
<build>/gfx_test --seconds 5                            # window; click to draw, H/P/+/- print buttons
```

## Hook-up in the main build

1. **Sources.** Add `gfx/surface.cpp`, `gfx/clcd.cpp`, `gfx/coresurface.cpp`, `gfx/register.cpp` and `host/display.mm` to `ios-user`. Compile `display.mm` with `-fobjc-arc`, and link AppKit, QuartzCore, ImageIO, CoreGraphics and UniformTypeIdentifiers.
2. **Registry entries.** The iokit registry needs two synthetic services:
   - **`AppleCLCD`** (class `AppleCLCD`, conforming to `IOMobileFramebuffer`). The guest matches `IOProviderClass=AppleCLCD`, and also probes `AppleM2CLCD` and `AppleH1CLCD`, which should match nothing.
   - **`IOCoreSurfaceRoot`.** The guest uses `IOServiceNameMatching("IOCoreSurfaceRoot")`, so the entry **name** must be `IOCoreSurfaceRoot`. Use the same string for the class.
   - Leave `AppleRGBOUT`, `AppleM2TVOut` and `AppleM2ScalerCSCDriver` unregistered (or stubbed) for now.
   - No registry properties are read from these entries on the SpringBoard path.
3. **Startup.** Create one `gfx::Gfx` at startup and call `gfx::registerUserClients(g)`:
   - `cfg.present` gets `display->present(pixels, width)`.
   - `cfg.clock` gets the **guest's** mach_absolute_time and ticks per second, the same values the `mach_absolute_time` and `mach_timebase_info` traps return. The vsync timestamps must be in that clock.
4. **Per connection.** The iokit server sets `client->host` before the first `externalMethod`, since the factory does not pass it.
   - `host->read`, `host->write` and `host->map_anywhere` must act on the **task that opened the connection**.
   - `map_anywhere` is used for surface backing (up to 2.4 MB, page-aligned, zeroed) and for one 4 KB page of 32-byte state blocks per task.
5. **`io_connect_set_notification_port(type, port)`.** Call `client->setNotificationPort(type)`, and keep the port per (connection, type). AppleCLCD uses type 0 for vsync.
6. **`send_async(type, body, 68)`** comes from the vsync thread, **not a guest thread**, at about 60 Hz while armed. The iokit side must send it as a simple Mach message to the type's notification port:
   - `msgh_id = 53` (kOSNotificationMessageID);
   - `msgh_size = 24 + 68`;
   - no reply port;
   - remote = the notification port (a copy of the send right).
   It has to take whatever IPC lock it needs, because the call arrives off-thread. It must **never block**: the guest sets a queue limit of 16 on that port, so a full queue means drop the message (MACH_SEND_TIMEOUT 0 semantics). The `std::function` is copied into the vsync thread when selector 9 arms it, and may run once more after the connection is destroyed. The client's destructor does not join, because it may run under the IPC lock. So the function must stay safe to call after close, for example by capturing a weak reference to the port. The current `UserClientHost::send_async` has no msgh_id parameter, so either hard-code 53 for display clients or add an id argument; every message here uses 53. CONTRACTS.md has the body layout.
7. **`io_connect_map_memory`** is never used on these two clients, so `mapMemory` stays unsupported. Surface memory reaches the guest through the address in the 0x4bc info reply.
8. **The display and the main thread.** `host::Display::create()` and `run()` must be called on the **main thread**, because AppKit requires it. `main.cpp` will have to run the guest on a worker thread and call `display->run()` on main, with `quit()` when the guest exits. `present()` is safe from any thread: it copies under a lock and coalesces updates to the main queue. `--headless` (`Display::create(..., true)`) never touches AppKit, which suits CI and PNG dumps (`savePNG`).
9. **Input.** `DisplayCallbacks::touch(phase, x, y)` gives screen pixels (0-639, 0-959) for a single finger: mouse down, drag, up. `button(Home | Power | VolumeUp | VolumeDown, down)` maps to the H, P, `=`/`+` and `-` keys. Feeding these to the guest (IOHIDEventSystem, the multitouch user client) is not part of this module.

## Required fixes in `kern/iokit/registry.cpp` (as of 2026-11-26; checked against the trace)

**Done on 2026-11-27** in the main build:
- 2865 framing;
- notification ports kept per connection, with `send_async(type, msgh_id, ...)` through the iokit sender thread;
- shared surfaces through `UserClientHost::map_shared`. Non-wrapped surfaces live in host memory (pixels plus one 16K page for the state block), are mapped into every task that creates or looks them up, and are composed from host memory. Wrapped surfaces keep the per-task path.

The notes below are kept for reference.

- **`io_connect_method` (2865) framing is wrong for 32-bit iOS 4.** Every `mach_vm_address_t`/`size_t` is **32-bit**, and the scalar-output count comes **before** the struct-output count, in both the request and the reply. Correct layout:
  - request tail after `inband_input`: `u32 ool_input, u32 ool_input_size, u32 scalar_outputCnt, u32 inband_outputCnt, u32 ool_output, u32 ool_output_size` (24 bytes);
  - reply: `NDR, RetCode, scalar_outputCnt, u64 scalar_output[n], inband_outputCnt, inband_output[round4], u32 ool_output_size`.
- **Trace proof.** SwapBegin's request body is 44 bytes, with tail words `0,0,1,0,0,0`. Its reply is 32 bytes: `NDR 0 | ret 0 | 1 | 3,0 | 0 | 0`. GetDisplaySize's reply is `… 2 | 0x280,0 | 0x3c0,0 | 0 | 0`. IOSurface create's request tail is `0,0,0,0x4bc,0,0`, and its reply starts `ret 0 | 0 scalars | 0x4bc bytes …`.
- **Lifetime of `UserClientHost`.** No fix is needed, but note how gfx uses it. The host is per connection (`Conn::host`), and gfx keys surfaces and state pages by that pointer. `~CoreSurfaceClient` calls `Gfx::dropHost(host)`, which only compares the pointer and never dereferences it, so the member order in `Conn` is safe. Surfaces die with the IOSurface connection that made them, and surface 1 is re-backed on the next lookup.
- **Locking.** `externalMethod` may run under `Ipc::mu`. gfx takes only its own mutexes and calls `host->map_anywhere`, `read` and `write` (the GuestMem lock), and never calls back into IPC on the guest thread.

## What the swap path does

1. **Draw.** CA renders into an IOSurface, with GL readback writing straight into its guest memory (GLES-PLAN.md).
2. **Swap.** CA calls SwapBegin (selector 4) then SwapEnd (selector 5).
3. **Compose.** `Gfx::composeAndPresent` reads each enabled layer's surface from its owner's guest memory (`host->read`), scales its src rect to its dst rect, draws over the background color, and calls `cfg.present`.
4. **SwapWait (6) and SwapSignal (20)** return at once, since the present was synchronous.

## Open questions and gaps

- **Shared surface memory across tasks.** A surface is backed by guest pages of the task that created or wrapped it. Lookup from another task returns `kIOReturnNoMemory`. Apps on iOS 4 hand their layers to SpringBoard by mach port (`IOSurfaceCreateMachPort` / `LookupFromMachPort`), so this needs a `UserClientHost` helper that maps the **same host pages** into a second task, for example `map_shared(host_ptr, size) -> guest addr`. GuestMem copies file data with pread and never uses MAP_FIXED, so this needs a shared anonymous mapping (`mach_vm_remap` or a memfd-style object) placed into the 4 GB reservation. One task (SpringBoard only) works today.
- **The vsync message.** The trace caps message bodies, so the tail is unverified. A = frame counter, B = vblank time and C = period are inferred from `IOMFBServer::vsync_callback`. `ref[0]` (a kernel cookie) is sent as 0.
- **Unknown output layouts.** These are not decoded and return Unsupported: `GetDisplayArea` (29), `GetHDCPDownstreamState` (24), `WrapClientMemory` (9), the old surface API (0-2), and planar surfaces. Only non-planar surfaces are composed. `'yuvf'` and `'JPEG'` surfaces can be created but don't display correctly.
- **The `IOSurfaceBufferTileMode` request** is ignored. Surfaces are always reported linear (`tiled = 0`).
- **Header gaps in `kern/iokit/user_client.h`:**
  - `send_async` lacks msgh_id, and its thread rules need documenting.
  - There is no shared-mapping helper.
  - There is no `unmap`, so released surfaces never give their guest pages back. That leaks address space, about 2.4 MB per full-screen surface.
  - `nScalarOut` and `structOutSize` are treated as in/out capacities. The handlers read the capacity first, which must be how the server passes them.
