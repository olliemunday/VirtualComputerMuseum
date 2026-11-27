# Display user-client contracts (iOS 4.2.1, 8C148, iPhone 4)

These are the kernel-side contracts that SpringBoard's display path uses. Sources:

- **Disassembly** of the armv7 shared cache: IOMobileFramebuffer at 0x32bab000, IOSurface at 0x333df000, CoreSurface at 0x30005000, and QuartzCore's `CA::WindowServer::IOMFBServer`.
- **The full-system trace** `scratchpad/usermode-trace/run1/prof/ev.log`. This is the `n90ap-8C148-gl` run summarised in `tools/trace/ios4-run1-*`. Reply bodies in it are capped at 40 bytes.

The method has these limits:

- Only slot 59 (SpringBoard, which hosts the CA render server on iOS 4) talks to these clients.
- `io_connect_map_memory` (old id 2819, 18 calls) is **never** used on these connections. It goes to other user clients, with roughly 4 KB maps.
- No IORegistry property is read from the AppleCLCD or IOCoreSurfaceRoot entries. IOMobileFramebuffer only reads `PerformanceStatistics`, and `ColorElements`/`TimingElements` (TV out), and SpringBoard never asked for them in the trace.

## MIG framing (32-bit iOS 4)

`io_connect_method` is id 2865. In this OS the order of the fields is **not** the one in the 10.6 headers. Every `mach_vm_address_t` and `mach_vm_size_t` is 32-bit.

```
request: NDR(8) selector(4) scalar_inputCnt(4) scalar_input[n](u64 each)
         inband_inputCnt(4) inband_input[(n+3)&~3]
         ool_input(4) ool_input_size(4) scalar_outputCnt(4) inband_outputCnt(4) ool_output(4) ool_output_size(4)
reply:   NDR(8) RetCode(4) scalar_outputCnt(4) scalar_output[n](u64) inband_outputCnt(4) inband_output[] ool_output_size(4)
```

`io_connect_set_notification_port` uses old id 2818 and is complex. It carries one port descriptor, then NDR, then `notification_type`, then `reference`. IOMobileFramebuffer sends type 0 (vsync), type 1 (hot plug) or type 2 (CRC), with reference 0.

## IOCoreSurfaceRoot (IOSurface.framework, `IOSurfaceClient*`)

The client opens it with `IOServiceNameMatching("IOCoreSurfaceRoot")` and `IOServiceOpen(type 0)`. The **entry name** must be `IOCoreSurfaceRoot`.

### The surface info block (0x4bc = 1212 bytes)

The 0x4bc reply is an `IOSurfaceClient` object. The library mallocs 0x4c4 bytes: `+0` is the refcount, `+4` is the use count, and `+8` onward is the kernel reply. Selectors 0, 2, 6, 8 and 9 return this block. All offsets below are into the reply.

| off | type | field (getter) |
|---|---|---|
| 0x00 | u32 | base address in the **caller's** address space |
| 0x04 | u32 | surface ID (`IOSurfaceGetID`) |
| 0x08 | u32 | alloc size |
| 0x0c | u32 | width |
| 0x10 | u32 | height |
| 0x14 | u32 | bytes per row |
| 0x18 | u32 | offset; `GetBaseAddress` returns `[0x00] + [0x18]` |
| 0x1c | u32 | pixel format (fourcc; `'BGRA'` = 0x42475241 is the screen format) |
| 0x24 | u32 | plane count (0 for a non-planar surface) |
| 0x2c | u16 | bytes per element |
| 0x2e | u8 | element width |
| 0x2f | u8 | element height |
| 0x30 | u32 | seed, as last returned by lock or unlock |
| 0x34 | u32 | **guest pointer to a shared state block**: `+8` seed (`IOSurfaceGetSeed`), `+0xc` in-use count (`IOSurfaceIsInUse`), `+0x10` values-size hint (`CopyValue` buffer; 0 means 4 KB). It must be valid, or the guest null-derefs. |
| 0x3c + 36*i | | plane i: `+0` width, `+4` height, `+0xc` offset, `+0x10` bytes per row, `+0x18` bpe (u16), `+0x1a` element width, `+0x1b` element height, `+0x1c` seed |
| 0x4b8 | u8 | tiled (`IOSurfaceIsTiled`) |

The trace confirms the block's first 20 bytes. One create returned `{0x06639000, 2, 0x258000, 640, 960}`. The surface memory reaches the guest **only** through the address in this block, which the kernel maps into the caller. No `map_memory` is involved.

### Selectors

| sel | function | in | out | trace calls |
|---|---|---|---|---|
| 0 | `IOSurfaceClientCreate` | struct: IOCFSerialize XML dict (keys below) | struct 0x4bc info | 7 |
| 1 | `IOSurfaceClientRelease` | scalar[1] = id | – | 92 |
| 2 | `IOSurfaceClientLock` | struct 12: `{id, options, junk}` (option 1 = read-only) | struct 0x4bc info, which refreshes the client copy | 407 |
| 3 | `IOSurfaceClientUnlock` | struct 12: `{id, options, 0}` | struct 4: new seed, stored at info+0x30 | 407 |
| 4 | `IOSurfaceClientLockPlane` | struct 12: `{id, options, plane}` | struct 12 | 0 |
| 5 | `IOSurfaceClientUnlockPlane` | struct 12 | struct 4: plane seed | 0 |
| 6 | `IOSurfaceClientLookup` | scalar[1] = id | struct 0x4bc info, mapped into the caller | 2 (id 1: the framebuffer surface) |
| 7 | `IOSurfaceClientSetYCbCrMatrix` | | | 0 |
| 8 | `IOSurfaceClientWrapClientImage` | struct 28: `{width, height, pixfmt, bpe, bytesPerRow, allocSize, guestAddress}` | struct 0x4bc info (address = the client's own) | 150 |
| 9 | `IOSurfaceClientWrapClientMemory` | (struct; not decoded) | info | 0 |
| 10 | `IOSurfaceClientGetYCbCrMatrix` | | | 0 |
| 11 | `IOSurfaceClientSetValue` | struct: `{u32 id}` + XML `<array>value key</array>`, or `<array>dict</array>` for set-all, NUL-terminated | – | 21 (`SharedArt` = true) |
| 12 | `IOSurfaceClientCopyValue` / `CopyAllValues` | struct: `{u32 id}` + key bytes + NUL (just NUL for all) | struct XML, up to the size the caller offers; it grows its buffer and retries on error | 1 (`<dict ID="0"></dict>`) |
| 13 | `IOSurfaceClientRemoveValue` | as 11 | – | 0 |
| 14 / 15 | `BindAccel` / `BindAccelOnPlane` | | | 0 |
| 16 | limits (`__iosConnectInitalize`) | – | struct 20: `{31, 31, 0x7fffffff, 0x7fffffff, 0x7fffffff}` (alignment masks, then maxima) | 1 |
| 17 | `IOSurfaceClientIncrementUseCount` | scalar[1] = id (only on the 0→1 transition) | – | 3 |
| 18 | `IOSurfaceClientDecrementUseCount` | scalar[1] = id | – | 3 |
| 20 | `IOSurfaceClientSetSurfaceNotify` | async method | | 0 |
| 21 | `IOSurfaceClientRemoveSurfaceNotify` | | | 0 |

These are the creation dictionaries seen in the trace. Integers are `<integer size="32|64">0x…</integer>`.

- **The screen surface:** `{IOSurfaceWidth 0x280, IOSurfaceHeight 0x3c0, IOSurfaceBytesPerRow 0xa00, IOSurfaceBytesPerElement 4, IOSurfacePixelFormat 0x42475241, IOSurfaceAllocSize 0x258000, IOSurfaceIsGlobal true, IOSurfaceMemoryRegion "PurpleGfxMem", IOSurfaceBufferTileMode true}`.
- **Other surfaces:** 640×920 BGRA; 640×920 `'yuvf'` 2×1 4-byte elements with `IOSurfaceCacheMode 0x400`; and a JPEG buffer that has no width (`'JPEG'`, 0x120000 bytes).

Other keys the library knows are `IOSurfaceOffset`, `IOSurfacePlaneInfo` (an array of dicts), `IOSurfaceAddress` (wrap) and `IOSurfaceElementWidth`/`Height`.

## AppleCLCD (IOMobileFramebuffer.framework)

The client matches on `IOProviderClass=AppleCLCD` and opens it as type 0.

- **Selectors 0 to 2** belong to an older surface API in the same framework: `SwapSurface` is 1 and `WaitSurface` is 2. They are unused.
- **`fb` is the `IOMobileFramebuffer` CF object.** `fb+0xc` is the connection, and `fb+0x10…+0x9c` is the swap block that SwapEnd sends.

| sel | function | in | out | trace calls |
|---|---|---|---|---|
| 3 | `GetLayerDefaultSurface(fb, layer 0, &surf)` | – | scalar[1] = IOSurface id (1), then `CoreSurfaceBufferLookup(id)` | 1 |
| 4 | `SwapBegin(fb, &swapID)` | – | scalar[1] = swap id (increments: 3, 4, 5, …) | 932 |
| 5 | `SwapEnd(fb)` | struct 140 = swap block, below | – | 932 |
| 6 | `SwapWait(fb, swapID, flags)` / `SwapWaitWithTimeout` | scalar[3] = `{swapID, flags, timeout}` | – | 2 (`0, 2, 0`) |
| 7 | `GetID` | – | scalar[1] (0xc846e000 on the device) | 1 |
| 8 | `GetDisplaySize` | – | scalar[2] = `{640, 960}` | 1 |
| 9 | `Enable/DisableVSyncNotifications(fb, cb, refcon)` | scalar[2] = `{IOMobileFramebufferVsyncNotifyFunc (0x32bacbb1), fb}`; `{0, 0}` disables | – | 488 |
| 10 | `SetTVOutMode` | scalars | | 0 |
| 11 | `SetWSSInfo` | | | 0 |
| 12 | `RequestPowerChange` | scalar[1] = 1 (on) or 0 (off) | – | 5 |
| 13 | `EnableStatistics` | | | 0 |
| 14 | `SetFlags` | | | 0 |
| 15 | `SetDebugFlags(mask, flags)` | scalar[2] | scalar[1] = resulting flags (0x10) | 1 |
| 16 | `SetTVOutSignalType` | | | 0 |
| 17 | `SetGammaTable` | struct 3072 | – | 1 |
| 18 | `IsMainDisplay` | – | scalar[1] | 0 |
| 19 | `SetWhiteOnBlackMode` | scalar[1] | – | 1 |
| 20 | `SwapSignal(fb, swapID, ?)` | scalar[2] (EAGL calls it for every GL swap) | – | 427 |
| 21 | `Enable/DisableHotPlugDetectNotifications` | | | 0 |
| 22 | `SetDisplayDevice` | scalar[1] | – | 1 |
| 23 | `SetDigitalOutMode` | | | 0 |
| 24 | `GetHDCPDownstreamState` | | struct | 0 |
| 25 | `GetDigitalOutState` | | | 0 |
| 26 | `printDisplayRegs` | | | 0 |
| 27 | `GetGammaTable` | – | struct 3072 | 1 |
| 28 | `GetDotPitch` | – | scalar[1] | 0 |
| 29 | `GetDisplayArea` | – | struct (not decoded) | 0 |
| 30 | `EnableDisableDithering` | | | 0 |
| 31 | `SetUnderrunColor` | | | 0 |
| 32 | `Enable/DisableCRCNotifications` | | | 0 |
| 33 | `EnableDisableVideoPowerSavings` | scalar[1] | – | 1 |
| 34 | `SetVideoDACGain` | | | 0 |
| 35 | `SetLine21Data` | | | 0 |

### Swap block (SwapEnd, selector 5, 140 bytes)

`IOMobileFramebufferSwapSetLayer(fb, layer 0..2, surf, srcRect, dstRect, flags)` fills this block, and SwapBegin clears its masks. Rects are int `{x, y, w, h}` in pixels, and dst is clipped to the display.

| off | field |
|---|---|
| 0x00 | swap id (from selector 4) |
| 0x04 + 4*L | IOSurface id of layer L (3 layers) |
| 0x10 + 16*L | source rect of layer L |
| 0x40 + 16*L | destination rect of layer L |
| 0x70 | layers **specified** by this swap. SetLayer sets bit L for a surface and for NULL alike, and surface id 0 takes the layer off. Bit 31 = background color specified. Layers not named keep their previous state. |
| 0x74 | set for a NULL surface, or when SetLayer's flags bit 0 is clear. Meaning unknown: with surface 2, 494 swaps have 1 and 424 have 0. gfx ignores it. |
| 0x78 | background color, 0xAARRGGBB (0xff000000 = opaque black) |
| 0x7c | 0 |
| 0x80 + 4*L | per-layer transform (from flags bits 1..3; 0 = none) |

These are the SwapEnd blocks in the trace, 932 in all:

- 921 have layer 0 = surface 2, the created screen surface, with src and dst both `0,0,640,960`.
- 7 have layer 0 = surface 1, the default framebuffer surface.
- 4 are background-only, mask `0x80000007` with color `0xff000000`.

### Vsync notification (async message on the type-0 notification port)

`IOMobileFramebufferGetVSyncRunLoopSource` makes an `IONotificationPort` and calls `IOConnectSetNotificationPort(conn, 0, port, 0)`. While selector 9 has armed it with `(cb, refcon)`, the kernel sends one message per vblank. The trace saw 364.

```
mach_msg_header_t: bits 0x1100 as received (no reply port), size 92, msgh_id 53 (kOSNotificationMessageID)
body (68 bytes):
  u32 size      = 0x1c           (sizeof content: result + 6 args)
  u32 type      = 0x96 (150)     kIOAsyncCompletionNotificationType
  u32 ref[8]    = {kernel cookie, cb (from sel 9), refcon (from sel 9), 0, 0, 0, 0, 0}
  u32 result    = 0
  u32 args[6]
```

IOKit's dispatcher calls `cb(refcon, result, args, 6)`. In `IOMobileFramebufferVsyncNotifyFunc`, `fb->vsyncCallback(fb, A, B, C, fb->vsyncRefcon)` runs with three u64: `A = args[0..1]`, `B = args[2..3]`, `C = args[4..5]`. Apple's ABI packs these with no even-register alignment.

QuartzCore's `IOMFBServer::vsync_callback` uses `B` and `C` as host times. It calls `CATimeWithHostTime(B + C)` and renders for that time, and turns `CATimeWithHostTime(C)` into the CVTimeStamp refresh period. So **B = this vblank's mach_absolute_time and C = the frame period in mach ticks**. A looks unused; it is sent as a frame counter. The trace cut off the tail of the message, so the values of A, B and C are inferred from the code, not observed.

**Queueing.** `GetVSyncRunLoopSource` sets the notification port's queue limit to 16 (`mach_port_set_attributes(MACH_PORT_LIMITS_INFO)`). `IOMobileFramebufferVsyncNotifyFunc` returns at once while more vsync messages are still queued, so only the newest one is acted on. The kernel side must therefore send without blocking, with a zero timeout, and drop the message when the queue is full.

The callback also counts down `IOMFBServer+0xd4`, and calls `DisableVSyncNotifications` when the count reaches 0. That is why selector 9 toggles so often.

## Things not seen and not needed for SpringBoard

- **No swap-complete async message.** On the GL device, swap completion went through `SwapSignal` (selector 20), issued by the OpenGLES front end.
- **AppleRGBOUT (TV out)** uses the same selector table, opened once. It can stay unregistered; the client tolerates its absence.
- **IOSurfaceAccelerator (`AppleM2ScalerCSCDriver`)** was opened twice, with selector 0 called once. That one is out of scope here.
