# gles/: OpenGL ES for ios-user

This directory is the host side of qemu-ios's GL device, with no QEMU underneath. The guest runs
qemu-ios's replacement `OpenGLES.framework` (`contrib/gles-public`). That framework turns every GL
and EAGL call into a single coprocessor trap. `gles::Host::handle_call` runs the call on a host CGL
context and writes rendered IOSurface pixels straight into guest memory. CoreAnimation's normal
IOMobileFramebuffer swap then shows those pixels through `gfx/` (`gfx/GLES-PLAN.md`, option 1).

The renderer is tested standalone. It is now in the main build: CMake option `IOS_USER_GLES` (default ON), the cp15 hook `cpu::set_guest_service`, and `main.cpp --gl on|off`, which manages the overlay switch file. No guest GL call has arrived yet; see the main README, "Display status".

## Layout

| path | what |
|---|---|
| `gles_host.h` | Public API: `gles::Host`, `gles::GuestMemory`, the call numbers |
| `src/host.cpp` | The 52-byte `qemu_call_t` trap: 0x140 GL, 0x141 ping, 0x142 hello |
| `src/gles_entry.c` | Port of qemu-ios `hw/arm/guest-gles.c`: argument gather and spill, `GLES_OP_BATCH`, the global lock, dirty-page hooks |
| `compat/` | Stand-ins for the QEMU headers that `gles-host.c` includes. All of them include `gles_compat.h`, which defines `CPUState` as the per-call guest-memory handle, `ram_addr_t` as a host address, tracing as stderr, and no migration or machine |
| `vendor/gles-host.c` | qemu-ios `hw/arm/gles-host.c` at `db230fe8e8`, with `#ifdef IOS_USER` edits only. The diff is in `vendor/ios-user.patch` |
| `vendor/gles-*.h`, `vendor/hw/arm/guest-services/gles{,-names}.h` | Verbatim copies: the wire format and the name table (`GLES_NAMES_VERSION 0xf31a2b68`) |
| `vendor/powervr/` | Verbatim: PVRTC decoder (Imagination reference code plus the qemu-ios wrapper) |
| `tests/gles_test.cpp` | Standalone test. See "Test" below |

Build and run:

```sh
cmake -S emulators/ios-user/gles -B <scratch>/gles-build && cmake --build <scratch>/gles-build
<scratch>/gles-build/gles_test <scratch>/B.png <scratch>/C.png
```

Dependencies: macOS with the OpenGL framework, Homebrew `glib` (found with pkg-config; the
renderer uses GHashTable and GString throughout), and zlib (test only).

## License

- **GPL-2.0-or-later:** everything under `vendor/` except `powervr/PVRTDecompress.*`, plus
  `src/gles_entry.c`, which is derived from qemu-ios `guest-gles.c`. qemu-ios is a QEMU fork, so
  the license is QEMU's (`vendor/COPYING`). `src/host.cpp`, `compat/` and `gles_host.h` are new
  glue that links against that code, so treat the whole library as GPL-2.0-or-later. Linking it
  into ios-user makes the ios-user binary a GPL-2 combined work.
- **MIT:** `vendor/powervr/PVRTDecompress.*` (Imagination Technologies, `vendor/powervr/LICENSE.md`).
- **The guest `OpenGLES` override binary** is built from qemu-ios `contrib/gles-public` (GPL-2) and
  links Apple's frameworks only at run time. It is not in this repo.

## The guest side: the override binary and how dyld loads it

- **Where it came from:** `devices/n90ap-8C148-gl/system.img`, attached read-only. It is a raw
  HFS+ volume with no partition map. It was diffed against the same device's stock
  `decrypted/rootfs.dmg` (outside `/private/var`). The GL device adds or changes exactly four
  files:

  | file | what it is |
  |---|---|
  | `/System/Library/Frameworks/OpenGLES.framework/OpenGLES` | The gles-public build. 1,059,168 bytes, fat armv6 + armv7, sha1 `cc7126e78c24b6d8a27b59e890683863cdeecd4c`. It contains name-table CRC `0xf31a2b68` (same as `vendor/`) |
  | `/System/Library/Caches/com.apple.dyld/enable-dylibs-to-override-cache` | Empty file: dyld's own override switch |
  | `/System/Library/Frameworks/OpenGLES.framework/OpenGLES.baked-absent` | Empty marker. qemu-ios `it_boot` records that the file was absent before baking, so the install can be undone. Not needed |
  | `/System/Library/LaunchDaemons/com.apple.SpringBoard.plist` | Adds `EnvironmentVariables = { MBX2D_PAGE_FLIP = "0" }` and points StandardOut/Err at `/dev/console`. This is a qemu-ios device tweak, not a GL requirement |

  The shared cache is byte-identical to stock. A copy of the binary and the plist sits in the
  coordinator's scratch (`gl-override/`). It is not in the repo.

- **How dyld picks it:** 8C148's `/usr/lib/dyld` contains the string
  `/System/Library/Caches/com.apple.dyld/enable-dylibs-to-override-cache`. When that file exists,
  dyld stats each cached dylib's path, and if the on-disk file's mtime or inode differs from the
  cache's record, it loads the file and rebinds cached clients to it. No env var or dyld flag is
  involved.

- **For ios-user:** put both files in the `--overlay` directory, at the same paths:

  ```
  <overlay>/System/Library/Frameworks/OpenGLES.framework/OpenGLES                 (the gles-public binary)
  <overlay>/System/Library/Caches/com.apple.dyld/enable-dylibs-to-override-cache  (empty)
  ```

  `kern/vfs.cpp` already checks the overlay before the rootfs. `stat` must return the overlay
  file's own mtime and inode. Any real host stat will differ from the cache's record, which is
  what dyld needs.

- **What the binary needs from the emulated kernel:**
  - `shared_region_check_np` (294) to find the stock OpenGLES in the mapped cache and read its
    `__GLIFunctionDispatchRec` @encode. ios-user already has this.
  - The IOSurface user-client calls (Get*, Lock/Unlock, GetID), from gfx/.
  - `IOMobileFramebufferSwapSignal` (AppleCLCD selector 20, in `gfx/clcd.cpp`) for EAGL's swap
    notification.
  - The trap itself.

  The binary does not use the SGX, GLEngine or IMGSGX535 code.

## ES 1.1 or ES 2.0, and the host backend

- **CoreAnimation on iPhone 4 / 4.2.1 renders with ES 2.0.** The binary reports
  "ES 1.1 + 2.0 (GLEngine.bundle)" because the firmware ships `OpenGLES.framework/GLEngine.bundle`.
  qemu-ios's own home-screen runs show the render server opening an `api=2` context
  (`emulators/iphone4/web/boot-report-jitgl*-gl.log`, `[gles-angle] context api=2`). The hot
  calls are shader and program calls: `glCreateShader`, `glShaderSource`, `glCompileShader`,
  `glLinkProgram`, `glUseProgram`, `glVertexAttribPointer`, `glUniform4fv`, `glUniformMatrix4fv`.
  Evidence: the WebGL build's logs. QuartzCore was not disassembled.
- **Use CGL (legacy GL 2.1).** ANGLE is not needed. `gles-host.c` runs both APIs on CGL:
  - ES 1.1 fixed function is forwarded one to one.
  - ES 2.0 GLSL 1.00 is rewritten to GLSL 1.20 (precision qualifiers dropped; `gles-host.c`
    around line 6400).
  - Client vertex arrays are fetched from guest memory at draw time.

  Native qemu-ios uses `gl-renderer=cgl` by default; ANGLE there is experimental and drops
  snapshots. The ANGLE and WebGL paths are not compiled here. This means GLES-PLAN's "ES 2.0 needs
  ANGLE" is out of date. CGL reports "2.1 Metal - 91.7" on this M4 Pro.
- **Entry points hit on the SpringBoard home screen.** These are the top-30 slots from the
  `[glstat]` lines across the 10 jitgl boot logs, so a few rare ones may be missing:
  - **Draw state:** `glDrawElements`, `glBindTexture`, `glVertexAttribPointer`, `glTexParameteri`,
    `glUseProgram`, `glEnable`/`glDisable`, `glEnable`/`glDisableVertexAttribArray`,
    `glUniform4fv`, `glUniformMatrix4fv`, `glGetError`, `glViewport`, `glScissor`,
    `glBlendFunc`, `glActiveTexture`.
  - **Frames and objects:** `glBindFramebuffer`, `glGenFramebuffers`,
    `glFramebufferTexture2D`, `glDeleteFramebuffers`, `glFinish`, `glFlush`, `glClearColor`,
    `glClear`, `glGenTextures`, `glDeleteTextures`, `glTexImage2D`, `glGetIntegerv`.
  - **Shaders:** the shader calls listed in the first bullet, plus `glAttachShader` and
    `glDeleteShader`.
  - **Control ops:** `OP_BIND_SURFACE` (very frequent), `OP_LOG`, `OP_CAPABILITIES`.

  `OP_PRESENT_SURFACE` does not appear. CA renders into its IOSurfaces through
  `BIND_SURFACE` + FBO, and `glFlush`/`glFinish` or binding framebuffer 0 writes the frame back to
  guest memory. A Settings launch was not covered: no trace of one exists.

## Test (`tests/gles_test.cpp`)

The test uses a fake 32 MB guest address space (guest VA = offset). Call structs are built
byte for byte the way the shim's `qc()` builds them, including the spill array for more than four
arguments and `GLES_OP_BATCH` records. It runs these steps:

1. Ping, hello, `NEW_SHAREGROUP`, `NEW_CONTEXT(group, 2)`, `CAPABILITIES`.
2. **The CA path:**
   - Surface A is a 64×64 BGRA checkerboard bound to a sampled texture (`BIND_SURFACE`, 9
     args).
   - Surface B is 320×480 BGRA, bound to a texture attached to an FBO.
   - The test clears B, then draws a textured quad with an ES 2.0 shader and client arrays from
     guest memory, and an indexed green triangle.
   - `glFinish` makes the host write B back into guest memory. The test checks pixels.
3. **The EAGL default-framebuffer path, run on a second host thread:** `DRAWABLE_STORAGE`, an
   orange clear, a quad that samples B's texture, then `PRESENT_SURFACE` into surface C. The test
   checks pixels.

Result: 22/22 checks pass. PNGs (B is flipped to top-down for viewing; C is already in CA order)
look right. B shows a blue background, a red and white checker quad and a green triangle. C shows
B's frame, scaled, on orange.

## Hook-up (for the coordinator)

1. **Build.** In `emulators/ios-user/CMakeLists.txt`:

   ```cmake
   set(IOS_USER_GLES_TESTS OFF CACHE BOOL "" FORCE)
   add_subdirectory(gles)
   target_link_libraries(ios-user PRIVATE ios_user_gles)   # brings glib + OpenGL.framework
   ```

2. **cp15 trap** in `cpu/dynarmic_a32.cpp`. `Cp15::CompileSendOneWord` already returns
   `Callback{&nop, std::nullopt}` for c7. The GL device is `MCR p15, 3, Rt, c15, c15, 0`, issued
   from PL0. Its write value is the guest address of the call struct:

   ```cpp
   if (!two && opc1 == 3 && CRn == CoprocReg::C15 && CRm == CoprocReg::C15 && opc2 == 0)
       return Callback{&guest_service, reinterpret_cast<void*>(owner)};   // owner: something that knows the task
   // static uint64_t guest_service(void* owner, uint32_t rt, uint32_t) -> calls gles host, returns 0
   ```

   Check the exact `Callback` and user-arg shape against the dynarmic version in use. The existing
   `nop` uses the `(void*, uint32_t, uint32_t)` form. The callback runs synchronously on the guest
   thread, which is what the guest expects: it reads `retval` right after the `mcr`. Inside it,
   build a `gles::GuestMemory` for the calling task's `mem::GuestMemory` and call
   `host.handle_call(gm, rt)`:
   - `rw` maps to `GuestMem::read`/`write`, returning 0 or -1.
   - `translate` maps to `is_mapped(va) ? ptr(va) : nullptr`.

   Keep one `gles::Host` per process (for example in `Kernel`). It must outlive every guest
   thread. A GL call can take milliseconds (a write-back), and other guest threads that trap wait
   on the lock. If `handle_call` returns false (an unknown call number), treat the `mcr` as a nop,
   as qemu-ios does.

3. **Surfaces and gfx/.**
   - No surface table is shared. The guest shim reads each IOSurface's base, stride, size and
     format from IOSurface itself (that is, from `gfx/coresurface.cpp`'s info block), then sends
     them to the host as guest addresses (`BIND_SURFACE`, `PRESENT_SURFACE`). The host resolves
     each page through `GuestMemory::translate` and keeps the host pointers for the life of the
     binding, keyed by the IOSurface ID (the ninth bind argument, the same ID as `gfx::Surface::id`).
   - The frame lands in the surface's guest memory, and `gfx::Gfx::composeAndPresent` reads it
     there on SwapEnd. No PresentHook is needed.
   - **Cross-task:** a surface belongs to one task (`gfx::Surface::owner`). If SpringBoard's
     render server binds a surface that another task created, `translate` must resolve in the
     *calling* task. That works only once gfx/'s "shared surface memory" open item maps the pages
     into both tasks. The host pointer then differs per task, so the host simply treats them as
     two surfaces.

4. **Dirty pages** (performance, not correctness):
   - QEMU used the VGA dirty log to re-read a sampled IOSurface only when guest code had written
     it. ios-user has no dirty log, so by default (`assume_all_dirty`) every bound surface texture
     is re-read from guest memory at every draw that samples it. That is correct but costly for
     big layers.
   - **To fix:** call `Host::mark_written(host_ptr, len)` when the guest writes a surface (for
     example from gfx/'s IOSurface Unlock, which bumps the seed, or a write-protect fault), then
     `set_assume_all_dirty(false)`.
   - The host's own write-backs never count as dirty.

5. **Reset:** `Host::reset()` drops every context, for example when SpringBoard restarts. A
   process that dies without `DELETE_CONTEXT` leaks its host context until then. A per-task
   cleanup hook would be a small addition.

6. **Debug knobs** (env vars, read by the vendored code):
   - `IT_GLES_VERBOSE=1`: logs the first call of each slot and the surface binds.
   - `IOS_USER_GLES_TRACE=1`: the `[gles-*]` trace lines.
   - `IT_GLES_DUMP_DIR`: the traced-frame PPMs.
   - `gles-debug` (magenta refusals) is not wired; `gles_host_set_debug` is there if needed.

## Unknowns

- No real guest has run against this yet: the dyld override path, the first EAGL context in
  SpringBoard, and `[gles] CoreAnimation composites through the host` in the log.
- The Settings launch entry-point list.
- Speed with `assume_all_dirty` on.
- Whether 4.2.1's QuartzCore falls back to software when EAGL fails. This doesn't matter once GL
  works.
- The `MBX2D_PAGE_FLIP=0` env var from the GL device's SpringBoard plist. It probably doesn't
  matter on the SGX board, but it is cheap to copy into ios-user's launchd environment if frames
  tear or stall.
