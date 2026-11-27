# How ios-user should provide OpenGL ES

## Why GL is on the display path

On iOS 4, SpringBoard hosts the CoreAnimation render server, `CA::WindowServer::IOMFBServer`. CA composites with OpenGL ES through EAGL, into an IOSurface: surface 2, 640×960 BGRA, created through IOCoreSurfaceRoot selector 0. It then swaps that surface to AppleCLCD layer 0 (selector 5). The only thing that changes between a real SGX device and an emulator is who executes the GL calls. Everything after "pixels are in the IOSurface" is `gfx/` (CONTRACTS.md).

## What the qemu-ios GL device does (`devices/n90ap-8C148-gl`, `~/Developer/qemu-ios`)

- **The guest side** is `contrib/gles-public/opengles.c`, 1833 lines. It builds a complete replacement for `/System/Library/Frameworks/OpenGLES.framework/OpenGLES`: one fat armv6+armv7 binary, the same file for iOS 2.x to 5.x. It exports the union of every OpenGLES symbol (`opengles.exports`, 582 names), and provides EAGL (`EAGLContext`, `EAGLSharegroup`, `renderbufferStorage:fromDrawable:`, `presentRenderbuffer:`, `attachImage:toCoreSurface:`, `texImageIOSurface:`), plus 2.x's EGL.
  - Nothing under the stock OpenGLES is loaded: no GLEngine, no IMGSGX535GLDriver, no SGX user client.
  - dyld's `enable-dylibs-to-override-cache` switch makes the file win over the cached copy. dyld then rebinds QuartzCore's and others' imports to it.
  - The dispatch core is `contrib/it-gles/mbxshim.c` plus `gles_dispatch.c`. It reads the firmware's own `__GLIFunctionDispatchRec` layout at load (841 slots on 8C148) and fills every slot with a forwarder.
- **The transport** is a single coprocessor trap: `mcr p15, 3, rX, c15, c15, 0`, with rX pointing at a 52-byte `qemu_call_t` (`contrib/armv6-toolchain/qemu-call.h`).

  ```
  u32 call_number                 // 0x140 QC_GLES (0x141 ping -> 0x6a17c0de, 0x142 hello)
  union { u8 raw[32];
          struct { u32 slot; u32 ctx; u32 argc; u32 spill; u32 args[4]; } gles; }
  i64 retval; i64 error           // written back by the host
  ```

  It runs from PL0. Slot numbers are wire ids from `include/hw/arm/guest-services/gles-names.h`; more than 4 args go through `spill`, a guest pointer. Control ops sit at 0x1000 and up:
  - `GLES_OP_PRESENT` and `PRESENT_SURFACE` (base, stride, w, h, format);
  - `DRAWABLE_STORAGE`, `BIND_SURFACE` (an IOSurface id as the ninth word);
  - `CAPABILITIES`, `LOG`, and so on.
- **The host side** is `hw/arm/gles-host.c`, 10.4 k lines. It executes the calls on a real host context:
  - **ES 1.1:** a legacy CGL context, GL 2.1 fixed function, on macOS.
  - **ES 2.0:** an ANGLE path, plus a WebGL build of the same file.
  - It decodes PVRTC and paletted textures, and handles FBOs and IOSurface-backed textures and renderbuffers.
  - On `PRESENT_SURFACE` it **reads the finished frame back into the guest IOSurface's memory**, at the guest VA `base` with `stride`. CA's normal IOMobileFramebuffer swap then shows it.
  - EAGL's swap notification is `IOMobileFramebufferSwapSignal`. That explains the 427 calls to AppleCLCD selector 20 in the trace.
  - QEMU coupling is small: guest memory through `guest_copy`/`cpu_physical_memory_*` (three sites plus `gles_guest_rw`), trace points, one vmstate/migration blocker, and the snapshot `.inc` files.

## Options

1. **Reuse the gles-public override and give its trap to our host.** This is what this document recommends.
   - **Guest:** the unchanged `OpenGLES` binary placed in the overlay at `/System/Library/Frameworks/OpenGLES.framework/OpenGLES`, plus dyld's override switch in the overlay.
   - **CPU:** dynarmic already has our own cp15 coprocessor (`cpu/dynarmic_a32.cpp`, used for TPIDRURO). Add `MCR p15, opc1=3, CRn=c15, CRm=c15, opc2=0` as a callback that hands the guest pointer to a `gles` host module. The trap is synchronous on the guest thread, which is exactly dynarmic's coprocessor callback model.
   - **Host:** port `gles-host.c` into `emulators/ios-user/gles/`.
     - Replace `guest_copy` and the physmem calls with ios-user's flat guest memory. A guest VA is the host reservation plus the VA, so most copies become pointer arithmetic with bounds checks.
     - Turn trace points into no-ops, drop vmstate and snapshots, and keep CGL for ES 1.1 and ANGLE (or CGL 2.1 / Metal later) for ES 2.0.
     - Contexts are keyed by the `ctx` word, and each guest thread may make its own context current. The host must bind the matching host GL context per host thread, which is natural here because guest threads are host threads.
   - **Present** needs no new plumbing. The host writes pixels into the IOSurface's guest memory, and `gfx/` composes and shows them on SwapEnd.
   - **Cost:** a mechanical port of one file, plus a roughly 20-line cp15 hook. It also inherits months of compatibility work: dispatch-table discovery per firmware, PVRTC, SGX-reported strings and limits, and IOSurface textures.
2. **HLE at the OpenGLES.framework boundary, like touchHLE.**
   - Here the host intercepts the cached OpenGLES exports and EAGL's Objective-C classes itself.
   - On iOS 4 that means synthesising the EAGL classes in the guest's runtime, or patching QuartzCore's ObjC message sends. Callers inside the shared cache also bind directly. That is a large surface, and it is exactly what gles-public already solves in guest code.
   - Only worth it if the guest binary can't be used, for example for licensing or build reasons.
3. **Emulate the SGX user client** (`IMGSGX535`, the PowerVR command streams that GLEngine and IMGSGX535GLDriver emit).
   - Undocumented, and a GPU emulator in its own right. Not viable.

## Recommendation

Take option 1. The concrete steps:

1. **cp15 hook.** In `cpu/` (the other agent's area): `MCR p15,3,Rt,c15,c15,0` calls `Kernel::guest_service(thread, Rt)`. Use the same 52-byte struct and call numbers 0x140, 0x141 and 0x142, so the guest binary works byte for byte.
2. **`emulators/ios-user/gles/`:** `gles-host.c` ported, behind `gles::call(ThreadCtx&, uint32_t qcall_ptr)`. Build it standalone first, with the 0x141 ping and a triangle via `contrib/it-gltest`.
3. **Overlay:** add the `OpenGLES` override binary and dyld's override-cache switch. The README of `contrib/gles-public` describes the switch. Check the exact file and path, `/System/Library/Caches/com.apple.dyld/enable-dylibs-to-override-cache`, against 8C148's dyld.
4. **Order:** bring up the display with gfx first, using a non-GL test (or SpringBoard's first frames, which may come up black). Then add GLES.

## Open questions

- **Where the prebuilt armv7 `OpenGLES` override lives.** It isn't in the qemu-ios tree (`.gitignore`d), and the armv6 toolchain needs `~/Downloads/OldSDK/iPhoneOS3.1.3.sdk`, which isn't on this machine. The installed copy should be inside `devices/n90ap-8C148-gl/system.img`. It can be extracted read-only, or rebuilt once the SDK is available.
- **Whether QuartzCore 4.2.1 has any software compositing path.** If EAGL context creation fails, SpringBoard may draw nothing at all. The gles-public README mentions a matrix that tells "software CoreAnimation" apart from GL, so a fallback may exist, but this is unverified for 8C148.
- **Which GL API QuartzCore 4.2.1 uses on the SGX device.** If it creates an ES 2.0 context, option 1 needs the ANGLE path of `gles-host.c` on the host, plus an ANGLE build. If it uses ES 1.1, legacy CGL is enough.
- **How `gles-host.c` scales with many guest threads.** It currently assumes QEMU's single-threaded TCG with vCPUs serialised, so its global state (`gh`, context tables) needs a mutex in ios-user.
