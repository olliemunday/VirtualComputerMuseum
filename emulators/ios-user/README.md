# ios-user: usermode emulator for real iOS userland

This program runs real iOS userland with no XNU kernel. The host program:

- loads a real iOS Mach-O and the real `/usr/lib/dyld` from a mounted rootfs;
- maps `dyld_shared_cache_armv7` at its preferred base;
- JIT-runs the 32-bit ARM code (ARM, Thumb-2, VFPv3/NEON) with dynarmic's A32 frontend on its arm64 backend, one Jit per guest thread;
- serves every `svc 0x80` itself: BSD syscalls, Mach traps, Mach IPC, and ARM platform calls;
- serves kernel objects (task, thread, host, clock, semaphore, IOKit) and a launchd bootstrap stand-in as host-side MIG servers behind real Mach ports.

It targets native macOS on Apple Silicon. The first target OS is iOS 4.2.1 (8C148, iPhone 4 n90ap). The layout is meant to grow to later iOS versions. Those need a new syscall table, plus an A64 backend for arm64 iOS.

Status: stage 3. Many guest tasks share one host process: fork/vfork (copy-on-write), execve, posix_spawn, wait4, signals, workqueues, AF_UNIX sockets and cross-task Mach IPC all work. The real `/sbin/launchd` runs as pid 1 and starts the system LaunchDaemons. See **Status**.

## Build

Needs cmake, ninja, clang (Xcode), and Boost headers (`brew install boost`), which dynarmic requires. dynarmic lives in `external-sources/dynarmic`: it is the azahar-emu fork, commit `a46601580d55`, and the submodules mcl, oaknut, fmt and robin-map must be initialised. The GL host (`gles/`) also needs Homebrew `glib` (found with pkg-config).

```sh
git -C external-sources/dynarmic submodule update --init --depth 1 externals/mcl externals/oaknut externals/fmt externals/robin-map
cmake -S emulators/ios-user -B <build> -G Ninja -DCMAKE_BUILD_TYPE=Release [-DIOS_USER_GLES=OFF]
ninja -C <build> ios-user
```

- **dynarmic patch (optional, speed only):** `git -C external-sources/dynarmic apply emulators/ios-user/cpu/dynarmic-prelude-icache.patch`. A new Jit then flushes only its prelude from the icache instead of the whole 128 MB code cache (about 15% less host CPU during boot; see Tuning stage C).

- **License:** `gles/` is GPL-2.0-or-later (derived from qemu-ios/QEMU). With `IOS_USER_GLES=ON` (the default) the `ios-user` binary is a GPL-2 combined work. `-DIOS_USER_GLES=OFF` builds without it: no GL trap, software CoreAnimation only.
- **Frameworks:** `host/display.mm` is built with ARC and links AppKit, QuartzCore, ImageIO, CoreGraphics and UniformTypeIdentifiers.

## Run

Mount the decrypted rootfs read-only, then pass the mount as `--root`:

```sh
hdiutil attach -readonly -nobrowse -mountpoint <scratch>/rootfs devices/n90ap-8C148/decrypted/rootfs.dmg
<build>/ios-user --root <scratch>/rootfs --overlay <scratch>/overlay \
    --devicetree devices/n90ap-8C148/decrypted/DeviceTree.bin [--trace] [--env K=V] /usr/sbin/nvram -p
hdiutil detach <scratch>/rootfs
```

- `--overlay <dir>` is a writable dir. Created and written files go there, and it wins over the rootfs on reads. POSIX shm objects are files under its `/private/var/shm`.
- `--devicetree <file>` is the decrypted flat DeviceTree payload. It fills the IODeviceTree plane. Without it, only a synthesized `options` (IODTNVRAM) node exists.
- `--trace` logs every syscall, trap, IPC send/receive, MIG message, IOKit call and thread event to stderr, tagged with the guest thread id (`t256` is the main thread).
- `/sbin/launchd` as the guest runs as pid 1 and owns the bootstrap namespace for everything it starts. Any other guest runs as pid 100 against the host bootstrap stand-in.
- The host cwd is the overlay root (guest AF_UNIX socket paths become relative host paths there, which keeps them under the 104-byte `sun_path` limit).
- `IOSUSER_DUMP_MSG=1` with `--trace` hexdumps every message body.
- **Display and input** (all optional):
  - Without `--headless`, the host main thread runs an AppKit window (`host::Display`) that shows the composed 640×960 screen. The mouse is the finger; keys `h` Home, `p` Lock, `=`/`-` volume. Closing the window ends the run.
  - `--headless`: no AppKit at all. `--png-dir <dir>` writes `frame-NNNN-<t>s.png` every `--png-every <s>` seconds (default 1, only when a new frame arrived) and `last.png` at exit.
  - `--script <file>`: timed input, one `<seconds> <command>` per line: `tap X Y`, `swipe X0 Y0 X1 Y1 [ms]`, `button home|power|volup|voldown [hold ms]` (`button power 3500` brings up "slide to power off"), `png NAME`, `restart` (test hook: acts as a guest `reboot(RB_AUTOBOOT)`), `kill NAME [sig]` (test hook: posts signal `sig`, default 9, to every live task whose executable path contains NAME), `quit`. Pixels are 640×960 screen pixels. For example `20 swipe 115 863 600 863 400` is slide-to-unlock.
  - `--seconds <n>`: end the run after n seconds of wall time. The exit line reports wall time, host CPU time and %, and the frames composed and shown.
  - `--gl on|off` (default on when built with `IOS_USER_GLES`): creates or removes `<overlay>/System/Library/Caches/com.apple.dyld/enable-dylibs-to-override-cache`. While it exists, dyld loads the overlay's `OpenGLES.framework/OpenGLES` (the qemu-ios gles-public build, see `gles/README.md`) instead of the cached one, and its `mcr p15,3,Rt,c15,c15,0` traps go to `gles::Host`. Off = stock OpenGLES (software CA path).
  - Debug env vars: `IOSUSER_GFX_TRACE=1` (every display selector), `IOSUSER_HID_TRACE=1` (HID events), `IOS_USER_GLES_TRACE=1` (renderer), `IOSUSER_ECHO_STDERR=1` (copy every guest write to fd 2 to host stderr as `[stderr <pid>]`; daemons' stderr is otherwise a launchd pipe).
- **Power:** a guest `reboot(RB_HALT)` from pid 1 (launchd after "slide to power off") ends the run with `ios-user: iOS powered off after N s`, exit 0. `reboot` from any other pid is EPERM. Any other `reboot(howto)` from pid 1 restarts the guest by default: the emulator re-execs itself with the same arguments and overlay (`IOSUSER_RESTARTED=1` set, `--script` not replayed). `--on-reboot exit` instead ends with `ios-user: iOS restart requested (exit 3)`, exit 3.
- **Overlay seeding** (`kern/seed.cpp`, each item written only when absent, so a reused overlay keeps guest changes): fake disk images `<overlay>/dev/{r,}disk0s{1,2}` (8 KB, clean HFSX header) that the guest sees as block/char devices for fsck; `/private/var/db/timezone/localtime` → the host's zone; a disabled `com.apple.itdbprep.server` LaunchDaemon (`IOSUSER_ITDBPREP=1` keeps it).
- Wrap runs of daemons in a timeout (for example `perl -e 'alarm 5; exec @ARGV' ...`): they block forever waiting for clients.
- Unknown calls are always logged:
  - BSD: `UNIMPLEMENTED <num> <name>(args)`, then ENOSYS.
  - Mach: `UNIMPLEMENTED trap`, then KERN_FAILURE.
  - Kernel MIG: `UNIMPLEMENTED kernel MIG id <id> <name>`, with a MIG_BAD_ID reply.
  - Bootstrap: `[bootstrap] UNIMPLEMENTED id <id>` with a hexdump of the request body, then MIG_BAD_ID.
  - IOKit: `[iokit] UNIMPLEMENTED id <id>`.

## Layout

| path | what |
|---|---|
| `cpu/` | `Cpu` backend interface (run/halt, regs, CPSR, TLS, invalidate, svc/fault callbacks). `dynarmic_a32.cpp` is the dynarmic A32 implementation: fastmem on the 4 GB reservation, a cp15 coprocessor for TPIDRURO (thread pointer), and one `ExclusiveMonitor` per task shared by all its Jits (each Jit has its own processor slot), with CAS-backed `MemoryWriteExclusive*`. `halt()` is safe from other threads. `dynarmic-prelude-icache.patch` is the optional dynarmic change (see Build). A64 / Hypervisor.framework backends go here later. |
| `mem/` | Guest address space: one 4 GB host reservation per task. Guest 4K pages are tracked in software; host 16K pages are RW if any guest page in them is mapped, else PROT_NONE (so fastmem faults fall back to the callbacks). Private file data is copied with `pread`. `fork_from` makes a COW copy of a whole space (`mach_vm_remap` copy=TRUE), then re-links shared regions (copy=FALSE). `map_shared_file` / `map_shared_anon` give real MAP_SHARED pages (16K aligned); `map_shared(host_ptr, size, prot)` / `unmap_shared` expose existing host memory (IOSurface backing) to a guest, shared across tasks and fork children. `cow_copy_from` gives each task its COW view of the shared cache template. The page table has a recursive mutex (`GuestMem::mu`). |
| `loader/` | Mach-O loading (fat → armv7 slice, LC_SEGMENT, LC_UNIXTHREAD / LC_MAIN, LC_LOAD_DYLINKER), the shared cache, and the XNU-style initial stack. |
| `kern/kernel.*` | `Kernel`: tasks (`create_task`, `load_image`), threads, the run loop (exec, terminate, signal delivery), svc dispatch (r12 > 0 BSD, r12 = 0 indirect, r12 < 0 Mach trap, r12 = 0x80000000 platform call), the commpage, `do_mmap`. The current guest thread is `thread_local`; `k.cpu()`, `k.mem()`, `k.task()` resolve through it. |
| `kern/task.h` | `Task` (pid/ppid/pgid, address space, port name space, special ports, fd table, cwd, umask, sigactions, pending signals, workqueue state, zombie status) and `Thread` (host thread, Jit, thread port, sigmask, kick/terminate/exec flags, workqueue fields). `HostFile` / `FdTable`: guest fd → refcounted host fd. |
| `kern/fd.cpp` | `FdTable`: install, dup, close-on-exec, fork copy. |
| `kern/proc.cpp` | Processes and signals: fork, vfork, execve, posix_spawn (file actions, port actions, SETEXEC, SETSIGMASK, SETSIGDEF), wait4, exit/`task_died`, pgid/sid calls, kill, `__pthread_kill`, sigsuspend, setitimer, sigreturn, signal frame build, proc_info basics, credential no-ops. |
| `kern/bsd_net.cpp` | Sockets (host sockets; AF_UNIX paths through the vfs), pipe, socketpair, sendmsg/recvmsg with SCM_RIGHTS translation, select and poll. |
| `kern/workq.cpp` | `workq_open` / `workq_kernreturn` (xnu-1504 item queue). |
| `kern/ipc/` | Mach IPC core (`ipc.*`) and MIG request/reply helpers (`mig.h`). |
| `kern/mach.cpp` | Mach traps and the kernel MIG server for task/thread/host/clock ports: mach_port_*, task_*, mach_vm_*, host_*, semaphore_create, thread_*. |
| `kern/sync.*` | Semaphores (traps -33..-39), `__semwait_signal`, and `mk_timer` with a host timer thread that queues real expiry messages. |
| `kern/bootstrap.*` | Host-side launchd stand-in on the bootstrap port. |
| `kern/iokit/registry.*` | I/O Registry (from the DeviceTree) plus the iokit MIG server (subsystem 2800), OSSerialize XML out and IOCFSerialize XML in. The server only unpacks messages. |
| `kern/iokit/user_client.h` | `UserClient` handler interface (`externalMethod`, `mapMemory`, `setNotificationPort`) plus `UserClientHost` (guest memory access, `map_anywhere`, `map_shared`/`unmap_shared` for host memory shared across tasks, `send_async(type, msgh_id, body, n)`), `register_user_client(service class, factory)` and `register_service(name, classes, props XML)` for module-published registry entries. Each `io_service_open_extended` connection owns one handler. |
| `gfx/` | Display user clients: AppleCLCD (IOMobileFramebuffer: swap, vsync messages) and IOCoreSurfaceRoot (IOSurface), the surface table and the compositor. `gfx/README.md`, `gfx/CONTRACTS.md`. |
| `hid/` | Touchscreen and buttons as two IOHIDEventService-style user clients (`CMHIDTouchscreen`, `CMHIDButtons`) with a shared IODataQueue. `hid/README.md`, `hid/CONTRACTS.md`. |
| `gles/` | GL guest service (qemu-ios GL device without QEMU): `gles::Host::handle_call` on host CGL. Separable CMake option `IOS_USER_GLES` (GPL-2). `gles/README.md`. |
| `host/` | `host::Display`: AppKit window (CALayer, aspect fit), mouse/key input, PNG dump, headless mode. |
| `kern/bsd_file.cpp`, `bsd_misc.cpp` | BSD file, memory, process and sysctl calls. |
| `kern/bsd_extra.cpp` | reboot, mount/unmount, getrusage, xattrs, POSIX semaphores. |
| `kern/seed.cpp` | Overlay seeding at startup (fake disks, time zone, itdbprep plist). |
| `kern/bsd_thread.cpp` | bsdthread_*, thread_selfid, __semwait_signal, cancel state, sigaction/sigprocmask. |
| `kern/bsd_kqueue.cpp` | kqueue/kevent: two host kqueues per guest kqueue (see Design) plus soft EVFILT_MACHPORT, EVFILT_PROC and EVFILT_SIGNAL knotes. |
| `kern/vfs.cpp` | Guest paths → overlay, then rootfs. Symlinks are resolved per component inside the guest root; rootfs symlinks (`/var`, `/etc`, `/tmp`) win over overlay dirs; an overlay symlink or file wins over the rootfs entry. `/dev/{r,}disk0s{1,2}` map to the seeded images in `<overlay>/dev`. A few host devices pass through (`/dev/null`, `zero`, `random`, `urandom`, `tty`; `/dev/console` → host stderr). |
| `kern/syscalls_ios4.cpp` | The per-OS table. `ios4_names.inc` and `mig_names.inc` are name tables generated from the usermode trace (`tools/trace/`). |
| `main.cpp` | CLI: creates the display (`host::Display`), `gfx::Gfx` and `hid::Hid` and registers their user clients, the GL host when `--gl on`, loads the shared cache template, the main executable and dyld, creates the root task and starts its main thread on a worker host thread. The host main thread runs the AppKit loop (or, headless, waits for the guest). A helper thread does PNG dumps, `--script` input and `--seconds`. Exits with the guest's status. |
| `tests/` | armv7 guest test programs (`forktest`, `notifytest`, `dispatchtest`, `launch2`, `cfmachporttest`, `mallocstress`, `kqdispatchtest`, `threadstate`, `pthreadstress`, `psemtest`, `xattrtest`) with a custom `start.s` and a stub `libSystem.tbd`. `tests/build.sh <overlay>` builds them into `<overlay>/usr/local/bin`. |
| `tools/cachesym.py` | Symbol lookup and disassembly in the armv7 shared cache: `cachesym.py <cache> find <regex>`, `addr <hex>...`, `dis <sym> [n]` (needs Homebrew llvm-mc). |

## Design

- **Task model:** one host process holds many guest tasks (`Kernel::tasks`, pids from 100, launchd = 1). Each task has its own `GuestMem`, port name space and fd table; each guest thread is one host thread with its own dynarmic Jit over its task's memory. Cross-task IPC is a message moving between two name spaces in the same process. No guest code runs on the host main thread.
- **fork:** the child gets a COW copy of the parent's whole 4 GB space (`mach_vm_remap` copy=TRUE; about 0.1-1 ms), then MAP_SHARED regions are re-remapped shared. Special ports, sigactions, cwd, umask and the fd table (shared `HostFile`s) are inherited; kqueues are not. Only the calling thread is copied, with the libSystem `_fork` stub convention (child r1=1, parent r0=pid r1=0). vfork is fork.
- **exec:** execve and posix_spawn(SETEXEC) replace the image in place: the run loop sees `exec_pending`, clears the address space, reloads exe + dyld + the cache view, drops close-on-exec fds and resets caught signals. posix_spawn without SETEXEC = new task + load image + file/port actions.
- **Shared cache:** loaded once into a template `GuestMem`; each new image gets a COW copy of that range (no re-read).
- **exit:** `task_died` drops the port space, fds, Jits and memory, posts EVFILT_PROC NOTE_EXIT, reparents children to pid 1, sends SIGCHLD and leaves a zombie for wait4.
- **Interrupting threads:** `Kernel::kick` sends a host SIGUSR2 (installed without SA_RESTART) to the thread's pthread, so blocked host syscalls return EINTR, and halts its Jit; `Thread::kicked` / `terminate` tell the run loop and IPC receive why.
- **Signals:** `post_signal` handles default actions (ignore, stop treated as ignore, terminate). Caught signals are delivered at syscall/trap boundaries or after a kick: an ARM frame on the stack (ucontext 32 B, mcontext 340 B = es 12 + ss 68 + fs 260, siginfo 64 B), entry at the task's `_sigtramp` with r0=handler, r1=infostyle 30, r2=sig, r3=siginfo, [sp]=uctx; `sigreturn(uctx, 30)` restores registers and mask. sigsuspend restores its mask after the handler (`has_restore`). setitimer(ITIMER_REAL) is a host timer thread posting SIGALRM.
- **kqueue:** each guest kqueue is two host kqueues. G is the guest-visible fd (so it can be nested in select/kevent/poll) and carries a ready EVFILT_USER when a mach knote has messages. W is private and holds G-readable plus a wake event; kevent polls G with zero timeout, then blocks on W. EVFILT_MACHPORT, EVFILT_PROC and EVFILT_SIGNAL are soft knotes kept in our tables. Host fd knotes record the guest fd they were registered through: that fd is the ident handed back (not whichever dup `find_host` finds first), and `FdTable::close` / dup2 delete them via `kq_fd_closed`, as XNU does on close even when the file stays open elsewhere.
- **Workqueues:** libSystem's item queue protocol. QUEUE_ADD hands the item to an idle wq thread or spawns one (max 16; stack 512K + 4K guard + pthread area) entering `_pthread_wqthread` with r0=self, r1=kport, r2=stack base, r3=item, r4=reuse; THREAD_RETURN reuses the thread for the next item or parks it (30 s idle, then it exits).
- **Sockets / fds:** guest fds index a per-task table of refcounted host fds. SCM_RIGHTS translates guest fds to host fds on send and installs new guest fds on receive. select/poll map to host `poll` in 250 ms slices (so kicks and exits are noticed).
- **Host-side sends:** `Ipc::send_from_host(dest, type, msgh_id, body, n)` queues a simple message from any host thread with no current guest thread (it takes `Ipc::mu` itself). Do not call it from a KObject handler: `externalMethod` and the others already run with `Ipc::mu` held, and it is not recursive. IOKit async notifications (gfx vsync, hid data-available) use `UserClientHost::send_async`. That pushes onto a queue that has its own leaf lock, and one iokit sender thread drains it with `send_from_host`. So it is safe from any thread, including one that holds a module mutex.
- **IPC implementation:** our own, not XNU's `osfmk/ipc`. XNU's code is bound to zalloc, waitqs, turnstiles, continuations and `vm_map_copy`; darlingserver keeps it only by shimming all of that. Here a port is a refcounted host object holding a message queue, a name space is a map from name to entry, and blocking is one condition variable. Names are XNU-shaped (`index << 8 | 3`).
  - Rights: receive, send (user refs, one name per port per space), send-once (one name each), dead names, port sets. `srights`/`sorights`/`mscount` are tracked, and the no-senders and dead-name notifications fire.
  - `mach_msg`: send with copyin of the header rights (all six dispositions) and the descriptors (port, OOL memory with deallocate, OOL port arrays). Receive blocks across threads, with timeouts, `MACH_RCV_LARGE`, port sets, and copyout into the receiver's space; OOL memory is allocated in the receiver's address space. Each received message gets a trailer of the requested size (seqno, security token, audit token with the sender pid, context).
  - Kernel objects: a port can carry a `KObject`. A send to it runs the host MIG server synchronously on the sending thread, and the server delivers its reply to the reply port through the normal queue. So the bootstrap and IOKit stand-ins need no host threads, and a real guest server (launchd later) can replace one just by holding the receive right.
  - Locking: one IPC mutex (`Ipc::mu`) guards all ports, spaces, semaphores and timers. Mach traps take it; BSD calls run without it (they are mostly host pass-through), except where they touch IPC state. Blocking waits (receive, semaphores, `__semwait_signal`) drop it through the condition variable.
- **Threads:** `bsdthread_create` maps a stack plus guard plus pthread area (or uses the caller's with `PTHREAD_START_CUSTOM`) and starts a host thread. That thread builds its own Jit, because Apple Silicon JIT write protection is per thread, and enters the registered `thread_start` with r0 = pthread, r1 = thread port, r2 = func, r3 = arg, r4 = stack size, r5 = flags, sp = stack top. Code invalidation (cache flush platform call, mmap/munmap) goes to every Jit of the task; dynarmic's `InvalidateCacheRange` locks and halts the target Jit. `exit` halts every Jit and wakes every waiter; threads stuck in host I/O are detached and the process `_exit`s.

## ABI notes (verified on this OS)

- **Syscall stubs:** these are in dyld and libSystem (`mov r12,#n; svc 0x80; blo ok; ...cerror`).
  - Carry set means error, with errno in r0. Carry clear means success. No instruction is skipped.
  - Arguments are in r0-r3, then r4, r5, r6, r8.
  - 64-bit arguments take consecutive registers with no even-pair alignment. For example, `mmap` passes the offset in r5:r6, and `pread` in r3:r4.
- **64-bit results** go in r0:r1. This covers `lseek`, `mach_absolute_time`, `thread_selfid`, and `gettimeofday`, which returns sec in r0 and usec in r1.
- **Entry:** `__dyld_start` (ARM) gets sp pointing at:
  - `[main mach_header][argc][argv... 0][envp... 0][apple... 0]`;
  - `apple[0]` is the **bare** executable path. This dyld has no `executable_path=` string.
- **Commpage** is at **0x40000000**, not 0xffff4000. dyld's `__commpage_gettimeofday` reads +0x40..+0x64; a zero timestamp makes it fall back to the syscall. libSystem reads +0x20 (cpu capabilities). The page is served from the unmapped-read callback (`--trace` logs each new offset once as `[comm]`).
- **Thread pointer:** `thread_set_cthread_self` is platform call r3=2. libSystem reads it with `mrc p15,0,rX,c13,c0,3`.
- **mach_vm_\* MIG** from 32-bit libSystem uses 32-bit address and size fields. For example, the `mach_vm_allocate` request is 44 bytes.
- **bootstrap (launchd `job` subsystem):** requests are 400+, replies +100. `name_t` is a fixed inline 128-byte string after the NDR. Seen ids: 402 check_in, 403 register, 404 look_up, 406 parent, 416 swap_integer (NDR, inkey, outkey, u64 inval, 48 bytes), 420 swap_complex (complex: OOL inval, then NDR, inkey, outkey, invalCnt, 60 bytes; reply is OOL packed launch_data).
- **iokit strings:** `io_name_t` / `io_string_t` are MIG `c_string[*:N]`: `{offset, count, chars rounded to 4}`. `io_registry_entry_from_path("IODeviceTree:/options")` is 64 bytes. Properties go back as an OOL NUL-terminated XML plist (OSSerialize format), not binary.
- **proc_info** (336): the u64 `arg` takes r3:r4, so the buffer is r5 and the size r6.
- **mach_port_request_notification** reply: `previous` must be typed MOVE_SEND_ONCE even when null, or MIG returns MIG_TYPE_ERROR (-300); libdispatch then logs `BUG in libdispatch: 8C148 - 1769 - 0xfffffed4`.
- **`__mac_syscall` must fail** (ENOSYS, as with no Sandbox kext). If it returns 0, `sandbox_check()` reads its untouched result as "denied" and launchd answers every bootstrap look_up with BOOTSTRAP_NOT_PRIVILEGED (1100).
- **EVFILT_MACHPORT `data`** is the name of the port holding the message (the member, for a port set), as in xnu-1504 `filt_machport`. libdispatch finds its source by that name; with the message size there instead, its manager thread spins on the same event forever.
- **SWP is not atomic in dynarmic** (a load then a store). libSystem's `_spin_lock` / `_spin_lock_try` use `swp r2, r1, [r0]`; a lost unlock leaves the pthread list lock held and launchd livelocks at start (about 1 run in 5). The kernel rewrites those two words in the shared cache template to `svc #0x5a`, which it serves with a host atomic exchange (`Kernel::patch_swp`). They are the only `swp` words in the cache; a binary outside the cache that uses SWP is not covered.
- **launchd log forwarding:** bootstrap id 417 carries launchd's own syslog lines (length at +44, string at +48); the stand-in prints them as `[launchd log] pid N pri P: msg`.
- **launch_data_pack:** an empty dictionary is one 24-byte record `{u64 type = 1, u64 ptr, u64 count = 0}`, little endian, and `launchctl list` accepts it.

## Implemented

- **BSD:**
  - Processes: fork, vfork, execve, posix_spawn, wait4 (+nocancel), exit, getpid, getppid, getpgrp, setpgid, getpgid, setsid, getsid, kill (any pid, groups, -1), proc_info (LISTPIDS, PIDINFO short bsdinfo; SETCONTROL accepted).
  - Identity: getuid, geteuid, getgid, getegid (all root), issetugid; setuid/setgid/seteuid/setegid/setreuid/setregid/setgroups/initgroups/getgroups/setlogin accepted; ptrace accepted; `__mac_syscall` returns ENOSYS (no MAC policy; see ABI notes).
  - Files and I/O (per-task fd table): read, write, open (copy-up into the overlay), close, access, readlink, chdir, fchdir, dup, dup2, fcntl (GETFD/SETFD/GETFL/SETFL/DUPFD/GETPATH/GETLK/SETLK; NOCACHE/RDAHEAD/FULLFSYNC/ADDFILESIGS/RDADVISE/NODIRECT/SETPROTECTIONCLASS accepted, GETPROTECTIONCLASS = class D), ioctl (FIONBIO, FIOASYNC, FIONREAD, FIOCLEX/FIONCLEX, TIOCGWINSZ), readv, writev, pread, pwrite, lseek, getdirentries/getdirentries64 (overlay ∪ rootfs), ftruncate, truncate, mkdir, rmdir, unlink, rename, symlink, link, mkfifo, chmod/fchmod, chown/fchown/lchown, chflags/fchflags (accepted), fsync, flock, utimes/futimes, pathconf/fpathconf, getattrlist/fgetattrlist (packed from host stat: common, volume, directory and file attributes in the xnu-1504 armv7 layout; Finder info and backup time are zero), setattrlist (accepted, not stored), shm_open/shm_unlink (overlay files, really shared via MAP_SHARED), extended attributes get/set/remove/list (+f variants; overlay files keep them under a host `ios-user.` prefix, rootfs files are read through), POSIX semaphores sem_open/close/unlink/wait/trywait/post (named, shared across tasks, fd-backed as in xnu), disk ioctls on `/dev/disk0s*` (DKIOCGETBLOCKSIZE/COUNT and friends), mount/unmount (accepted for `/` and `/private/var` only), reboot (see Run).
  - Sockets: socket, bind, connect, listen, accept, socketpair, pipe, shutdown, setsockopt, getsockopt, getsockname, getpeername, sendto, recvfrom, sendmsg/recvmsg (SCM_RIGHTS), select, poll.
  - stat, fstat, lstat, stat64, fstat64, lstat64, stat64/lstat64/fstat64_extended (no ACLs: size 0) (host-user owned files reported as root), statfs64/fstatfs64/getfsstat64 (two fake mounts: `/` read-only rootfs, and `/private/var` = the overlay with the host's free space).
  - Memory: mmap (MAP_SHARED files and anon are really shared), munmap, mprotect, madvise, msync.
  - Threads: bsdthread_register, bsdthread_create, bsdthread_terminate, thread_selfid, __semwait_signal (+nocancel), __pthread_canceled, __pthread_markcancel, __disable_threadsignal. workq_open, workq_kernreturn.
  - Signals: sigaction, sigprocmask / __pthread_sigmask, delivery with an ARM frame, sigreturn, sigsuspend, sigpending, __pthread_kill, setitimer (ITIMER_REAL), sigaltstack (no-op).
  - kqueue, kevent (fd/timer/user filters on host kqueues; EVFILT_MACHPORT on ports and port sets; EVFILT_PROC (only NOTE_EXIT is posted); EVFILT_SIGNAL). Host events are fetched only as many as fit the guest's event list, so none is dropped (an `EV_DISPATCH`/`EV_CLEAR` event dropped once is lost for good).
  - System info: sysctl (kern.* incl. maxproc/maxfiles/safeboot/bootargs, hw.* table, plus name2oid for sysctlbyname), gettimeofday, getrlimit/setrlimit.
  - sysctl kern.proc (KERN_PROC_ALL/PID: 492-byte armv7 kinfo_proc), kern.clockrate, kern.netboot, hw.vectorunit/cachelinesize/l1dcachesize/l2cachesize; kern.hostname writes accepted. proc_info PIDTBSDINFO and PIDPATHINFO. getrusage, setpriority/getpriority (accepted). stat st_dev is 1 for `/` and 2 for `/private/var` (launchctl compares them).
  - Other: umask, sync, getdtablesize, csops, gethostuuid (142, fixed UUID), sysctl NET_RT_IFLIST (lo0 + 127.0.0.1 for getifaddrs), shared_region_check_np (294), shared_region_map_np (295).
  - The *_nocancel variants of the above.
- **Mach traps:** mach_absolute_time (-3), mach_reply_port (-26), thread_self (-27), task_self (-28), host_self (-29), mach_msg (-31, full IPC), semaphore signal/signal_all/signal_thread/wait/wait_signal/timedwait/timedwait_signal (-33..-39), task_name_for_pid/task_for_pid (any live task, -44/-45), pid_for_task (-46), swtch_pri/thread_switch (yield), mach_timebase_info (-89), mk_timer create/destroy/arm/cancel (-91..-94).
- **Kernel MIG:**
  - mach_port: names, type, allocate, allocate_name, destroy, deallocate, get_refs, mod_refs, set_mscount, get_set_status, move_member, request_notification (dead-name, no-senders, port-destroyed; XNU port-death semantics: dead-name, port-deleted, port-destroyed (receive right goes back to the registered port), send-once and no-senders notifications, rights in a dead port's queue destroyed with them), insert_right, extract_right, set_seqno, get_attributes (limits, receive status, dnrequests size), set_attributes, get_srights, insert_member, extract_member, get/set_context.
  - task: task_threads, mach_ports_register/lookup, task_info, task_get/set_special_port, task_set_exception_ports (accepted), semaphore_create/destroy.
  - thread: thread_get_state (ARM_THREAD_STATE r0-r15+cpsr, ARM_VFP_STATE d0-d31+fpscr, ARM_EXCEPTION_STATE zeros; a running thread's values are its last saved state), thread_info (zeros), thread_policy/policy_set/policy_get.
  - mach_vm: allocate, deallocate, protect, map (anonymous, alignment mask, fixed without OVERWRITE fails on an occupied range; or a memory entry, shared), copy, read, read_overwrite, region (basic info flavors; a region = a run of mapped pages, protection reported rw), remap (copy, or shared across tasks by host remap of the 16K host pages), _mach_make_memory_entry (task range as a host alias, or MAP_MEM_NAMED_CREATE fresh memory; `kern/host_vm.cpp`), purgable_control.
  - host: host_info (BASIC, SCHED, PRIORITY), host_statistics (LOAD_INFO, VM_INFO with fixed page counts, CPU_LOAD_INFO), host_get_io_main, host_get_clock_service, host_get_special_port (null), host_set_special_port / host_set_exception_ports / host_request_notification (accepted); clock_get_time.
- **Bootstrap stand-in** (root task of non-launchd runs, and launchd's own bootstrap port): 417 log forwarding, look_up, check_in (creates the service port and moves the receive right to the caller), register, parent, swap_integer (IS_MANAGED, MGR_PID, MGR_UID), swap_complex (ALLJOBS → empty dictionary).
- **IOKit:** registry = Root → IOResources + IOCoreSurfaceRoot (synthesized) + IOPMrootDomain (synthesized: SystemPowerCapabilities, SystemPowerProfileOverrideDict, stub RootDomainUserClient; found by `IOPower:/IOPowerConnection/IOPMrootDomain`) + N90AP (IOPlatformExpertDevice) → 97 DeviceTree nodes (IOPlatformDevice), plus a synthesized AppleCLCD, with `options` as IODTNVRAM (fake variables: auto-boot, backlight-level, boot-args, com.apple.System.tz0-size, platform-uuid). Routines: object_get_class, conforms_to, iterator_next/reset/is_valid, get_matching_services (+ool; IOProviderClass, IONameMatch, IOPropertyMatch, IOPathMatch, IOBSDName), get_property, get_property_recursively, from_path (IODeviceTree and IOService planes), get_name, get_name_in_plane, get_location_in_plane, get_properties, child/parent iterators, get_path, get_root_entry, set_properties (stored in the entry), retain count, busy state, wait_quiet, get_registry_entry_id, service_open_extended (creates the per-connection handler from the factory table, else a stub), service_close, connect_get_service, set_notification_port (keeps the send right per connection and type; `send_async` messages go to it through one iokit sender thread, dropped when the port's queue is at its qlimit), connect_method (32-bit iOS 4 framing, checked against the device trace: scalars, inband or OOL struct in, scalars then inband or OOL struct out), connect_map_memory old32 / into_task (to `mapMemory`), add_notification (iterator of current matches), add_interest_notification (empty), registry_create_iterator / entry_create_iterator (children, or the subtree with kIORegistryIterateRecursively). Module services: AppleCLCD, IOCoreSurfaceRoot (gfx/), CMHIDTouchscreen and CMHIDButtons (hid/, `HIDServiceSupport` + IOHIDLib plug-in properties).
- **Platform calls (r12 = 0x80000000):** r3=0/1 cache flush (invalidates every Jit of the task), r3=2 set the thread pointer, r3=3 get it.

## Status (2026-11-27)

All runs go through real dyld and the shared cache, with output on host stdout and the real exit code.

Single-tool regressions:

| binary | result |
|---|---|
| `/sbin/fstyp` | `usage: fstyp device`, exit 64 |
| `/sbin/mount` | `/dev/disk0s1 on / (hfs, local, read-only, mounted by mobile)` and `/dev/disk0s2 on /private/var`, exit 0 |
| `/sbin/fsck -q` | exit 0 (both volumes clean) |
| `/usr/bin/simulatecrash` | usage line, exit 1 |
| `/usr/sbin/nvram -p` | the five fake IODTNVRAM variables, exit 0 |
| `/bin/launchctl list` | `PID	Status	Label`, exit 0 |

Stage 3 milestones (test programs in `tests/`):

| run | result |
|---|---|
| `forktest` | fork → child writes "hello from child" through a pipe, exits 42, parent's waitpid sees status 0x2a00; posix_spawn(`/sbin/fstyp`) → exit 64; kill(self, SIGUSR1) handler runs (frame + sigreturn); SIGALRM via setitimer; SIGTERM kills a child (status 0xf). |
| `launch2 /usr/sbin/notifyd -d -- notifytest` | Two tasks over the bootstrap stand-in: notify_register_mach_port = 0, register_check = 0 (first check 1), notify_post = 0, the client's mach_msg receive gets the notification, notify_check after post = 1 (notifyd's shm page is shared across tasks). |
| `dispatchtest` | libdispatch global queue: 4 work items run on workqueue threads (threads reused), "all 4 work items done". |

**launchd as pid 1** (`/sbin/launchd`; 3/3 runs clean after the fixes below; about 17 s of host CPU during boot, then idle at 0%):

- pid 100 runs `launchctl bootstrap -S System`: fsck/fsck_hfs exit 8 (no disk), `nvram auto-boot=false` exits 0, LaunchDaemons are loaded and every Mach service is registered.
- launchd forks and spawns 26 jobs: syslogd, notifyd (demand-launched by the first `com.apple.system.notification_center` lookup), configd, lockdownd, SpringBoard, mediaserverd, CommCenter, CommCenterRootHelper, mDNSResponder, securityd, locationd, keybagd, misd, fairplayd.N90, accessoryd, BTServer, imagent, mediaremoted, ptpd, wifiFirmwareLoader (twice), MobileStorageMounter, mtmergeprops, DumpPanic, CrashHousekeeping, awd_ice3. The run-once jobs exit 0; nothing crashes or is throttled in a 40 s run.
- Bootstrap lookups from the daemons are served by launchd (notification_center, system.logger, SystemConfiguration.configd, commcenter, securityd, CARenderServer, UIKit.statusbarserver ...). Lookups that still fail: `com.apple.springboard.appstatechanged`, `com.apple.iapd.distributednotification.server`, `com.apple.ExternalAccessory.distributednotification.server` (no such job in this rootfs).
- Per daemon: syslogd, notifyd, configd, lockdownd, SpringBoard, mediaserverd and CommCenter are all running and idle (blocked in kevent / mach_msg) at 40 s. Next blockers are in the work they wait for, not in startup:
  - **syslogd:** checks in over launchd's AF_UNIX socket (SCM_RIGHTS); `/dev/klog` and `/etc/asl.conf` are missing.
  - **lockdownd:** no activation records (`/var/root/Library/Lockdown/data_ark.plist`, device keys).
  - **SpringBoard:** checks in `com.apple.springboard`, `PurpleSystemEventPort`, `com.apple.CARenderServer`, UIKit migserver and statusbar. Display: see **Display status** below.
  - **mediaserverd:** checks in its audio and fig services.
  - **CommCenter:** starts, finds CommCenterRootHelper (launched on demand).
- The overlay is not seeded from the data partition: `devices/n90ap-8C148/data.img` is a raw HFSX volume with iOS content protection; macOS `mount_hfs` rejects it read-only (EINVAL), and in iOS 4 its file data is per-file encrypted anyway. `/private/var` in the overlay only holds what the daemons create.
- Still unimplemented (logged): sem_open/sem_wait (268/271), unmount (159), 55, 221, sysctl `vfs.generic.noremotehang`, {4,17}, {1,40}, {1,14,1}, {1,49}, {3,0,1}, IOKit id 2835 (io_registry_entry_create_iterator), getattrlist.
- Fixed on the way (each blocked boot): fixed-address vm_allocate overwrote memory (launchd malloc abort); setlogin/setuid/setgid ENOSYS made every forked job exit 1; proc_info argument layout; mach_port_request_notification `previous` type (libdispatch BUG -300, configd crash); `__mac_syscall` returning 0 (all lookups NOT_PRIVILEGED); EVFILT_MACHPORT data (dispatch manager spin); SWP spin-lock livelock.
- Fixed: intermittent `launchd(1) malloc: *** error for object ...: pointer being freed/reallocated was not allocated` aborts (rc 134, about 1 run in 10). Host fd knotes outlived the guest `close()` when another task (a forked child before exec) still held the same host file, so the EV_EOF of a reaped job's stdout pipe kept firing into launchd with the udata of the freed job (use after free, then double free). Closing a guest fd now deletes the knotes registered through it (XNU `knote_fdclose`). After the fix: 40/40 clean 25 s runs (30 parallel, 10 sequential), launchd idle at 0% CPU.

### Display status (2026-11-27, gfx/hid/gles glue)

Run: `ios-user ... --headless --png-dir <dir> --seconds 25 /sbin/launchd`.

- **Lock screen, slide to unlock, Home screen** (update 2026-11-27, 5 of 5 sequential 47 s boots, each from a fresh overlay; script `13 png` / `15 swipe 115 863 600 863 400` / `30 tap 320 686` / `46 png`): the normal lock screen (time, date, big green charging battery, "slide to unlock") at about 10-13 s, SpringBoard unlocks on the swipe (plays `unlock.caf`, background-launches MobilePhone and MobileMail through launchd `SubmitJob`), and the Home screen is up by about 28 s, first with iOS's "Edit Home Screen" tip (Dismiss at 320,686), then the icon grid with dock (Phone, Mail, Safari, iPod), status bar "No Service", time, charging battery. All app icons draw (see below). About 150-160% host CPU over a 47 s run.
- **Icons, apps, folders** (stage 6c):
  - Home screen icons: every icon used to be a blank white tile (UIKit's default icon). SpringBoard gets icon art through `+[UIImage _applicationIconImageForBundleIdentifier:...]` → MobileCoreServices `_LSCopyApplicationIconBitmap`, which needs the app in lsd's LaunchServices store (`/var/mobile/Library/Caches/com.apple.LaunchServices-032.csstore`). lsd registers each bundle only after `getattrlist` on it, and getattrlist returned ENOTSUP, so the store was an empty 64 KB file and no bundle had a record. getattrlist/fgetattrlist are now implemented (`kern/bsd_file.cpp`); the store has every app and the grid shows real icon art.
  - Launching apps: tapping Settings (243,652), Notes (91,476) or Stocks (243,300) launches the app through launchd (SubmitJob, spawned as mobile), and its window is drawn by SpringBoard's CA render server: the app's commits (CARenderServer MIG 40002/40003) carry its layer bitmaps as OOL memory, which the IPC layer copies. Home (`button home`) returns to the grid each time. Before, the app came up with the right status bar but a black window (2 of 2 boots). 4804 mach_vm_read, 4813 mach_vm_remap, 4816 mach_vm_region, 4817 _mach_make_memory_entry and mach_vm_map of a memory entry went in together and the app draws since (13 of 13 boots that reached the Home screen). Which one fixed it is not isolated; it is not 4816: with 4816 forced back to MIG_BAD_ID, Settings still draws and CA only logs `CoreAnimation: failed to query region 0x... (14824 bytes)`. The memory-entry path is implemented but not seen exercised (SpringBoard makes one 0x5000 entry per boot).
  - Folders: opening Utilities used to abort SpringBoard (`-[__NSArrayI objectAtIndex:]` in `-[SBLinenView _imageForIndex:]`): the folder linen tiles are cached in `com.apple.SpringBoard.folderSwitcherLinen.N`, and the reader drops a cache file whose `fcntl(F_NODIRECT)` (62) fails. fcntl 44/62/63/64 are now accepted; the folder opens with its linen. Calculator launches from inside the open folder (tap 252,705) and draws; Home returns to the open folder, as on a device.
  - `--gl on` is the default with `IOS_USER_GLES`; all of the above works with `--gl on` and with `--gl off`.
  - Full flow, fresh overlay per boot, 80 s (`13 png` lock, `15` swipe, `30` Dismiss, `40` tap Settings, `52` Home, `60` tap Notes, `72` Home, `78 png`); each step checked against a reference PNG (16x24 thumbnail distance < 15):

    | boots | lock | unlock + Home | Settings | Home | Notes | Home | host CPU (80 s) | frames |
    |---|---|---|---|---|---|---|---|---|
    | 5 sequential, `--gl on` | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 110-112 s (138-140%) | 559-604 |
    | 2 interleaved, `--gl off` | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | 114-115 s (142-144%) | 535-537 |
    | 2 interleaved, `--gl on` | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 | 111.6-112.7 s (139-141%) | 600-601 |

    With `--gl on` SpringBoard logs `[mbxshim] GLESCreateGC` and `[gles] CoreAnimation composites through the host`, and no GL errors; `--gl off` shows neither. GL on composes about 12% more frames for about 2% less CPU (host load 2.7-3.9 during the paired runs, other work on the machine).
- **Earlier state:** every boot showed the thermal-lockout lock screen ("Temperature / iPhone needs to cool down"). Four causes, fixed in order:
  1. **Thermal lockout.** The README's earlier diagnosis (a failing `notify_get_state`) was wrong: in SpringBoard all 60 `notify_get_state` replies have status 0 and state 0. `-[SpringBoard respondToCurrentThermalCondition]` sets `showOverheatUI` when `OSThermalNotificationCurrentLevel() >= _OSThermalNotificationLevelForBehavior(8)` (appterminate). Both are notify states (`com.apple.system.thermalstatus`, `com.apple.system.thermalmitigation.*`), and no userland binary in 8C148 ever sets the thresholds (nothing outside libSystem references them; on hardware the platform's thermal management publishes them), so 0 >= 0. ios-user now writes `<overlay>/private/etc/notify.conf` when it is absent: the rootfs file plus notifyd `set` lines, level 0 and thresholds 1..9 (`main.cpp`).
  2. **"Connect to iTunes" (unactivated).** lockdownd's `dealwith_activation` only accepts Apple-signed activation records, which cannot be generated. It short-circuits to `Activated` on dev boards (`hw.model` ending in `DEV`, not K48). sysctl `hw.model` reads `N90DEV` for `/usr/libexec/lockdownd` only (it reads `hw.model` nowhere else; `kern/bsd_misc.cpp`, `IOSUSER_NO_HACTIVATE=1` turns it off). lockdownd then writes `ActivationState = Activated` and `-BrickState = false` into its data ark.
  3. **"Enter Passcode".** No `AppleKeyStore` service: `MKBGetDeviceLockState` (selector 17) failed, so ManagedConfiguration treated the device as passcode-locked. `kern/iokit/registry.cpp` publishes `AppleKeyStore` with a user client that answers every selector with success and selector 17 with 3 (`kMobileKeyBagDisabled`, no passcode). The same change adds a built-in `IOPMPowerSource` (`AppleD1815PMUPowerSource`: full, `ExternalConnected`, not charging), so the status bar and lock screen show a full battery on AC.
  4. **Unlock went nowhere.** HID worked (SpringBoard drains the touchscreen IODataQueue and turns the swipe into `kGSEventHand` events; the slider completes), but after unlock SpringBoard's `launchedProcessWithBundleIdentifier:` got `EPERM` from launchd's `SubmitJob` about 30 times a second and treated MobilePhone/MobileMail as dead forever, starving its main thread. Embedded launchd only lets a privileged job (`EmbeddedPrivilegeDispensation`) submit jobs whose `UserName` equals its own (`mobile`); SpringBoard fills `UserName` from its uid, and `getuid` always returned 0 ("root"). Credentials are now per task: `setuid`/`seteuid`/`setgid`/`setegid`/`setreuid`/`setregid` record them, `getuid` & co. report them, fork inherits them; nothing is enforced (`kern/proc.cpp`, `kern/bsd_misc.cpp`, `Task::uid` in `kern/task.h`).
- Display sleep: with no input the lock screen stops presenting frames after a few seconds (no swaps after about 10 s), like the real lock screen dimming on the charger; the script's swipe still unlocks it.
- configd survives: 10/10 sequential 25 s boots with one configd spawn and no abort (and about 35 earlier 25-60 s runs since the fix).
- Host CPU: about 700% while booting (25 s run = about 180 s CPU). The load is threads, not a spin: one 60 s boot ends with 47 tasks and 866 threads (locationd, CommCenter, mediaserverd grow workqueue threads). A boot that stalls early sits near 80% of one core.

Fixed in this stage (each one stopped the boot):

1. **configd malloc abort** (`pointer being freed was not allocated`, 0x2-0x7): not the port-set change. `getifaddrs()` failed (sysctl `{4,17,0,af,3,0}` NET_RT_IFLIST unknown), and IPConfiguration's `ifl_init` then freed an uninitialised list (frames `_free` ← `IPConfiguration+0x197bf` `_ifl_init` ← `_get_interface_list` ← `_prime`). sysctl now returns RTM_IFINFO + RTM_NEWADDR for lo0 (`kern/bsd_misc.cpp`).
2. **Port death** (`kern/ipc/ipc.cpp`, `kern/mach.cpp`): port-destroyed hands the receive right back to the registered port (so a dying daemon's MachServices port returns to launchd), dead-name notifications add a uref, port-deleted is sent when a watched name goes away, a send-once right that is destroyed unused sends a send-once notification (MIG_SERVER_DIED for pending requests), and rights in a dead port's queue are destroyed with their messages.
3. **VADDHN/VSUBHN/VRADDHN/VRSUBHN** (`CGSColorMaskCopyARGB8888`): dynarmic raises UndefinedInstruction; `cpu/dynarmic_a32.cpp` `emulate_asimd` emulates the ARM and Thumb forms (SpringBoard SIGSEGV while drawing).
4. **IOPMrootDomain** (`kern/iokit/registry.cpp`): locationd's NSAssertion in `PCPersistentTimer` (IORegisterForSystemPower returned 0), then configd's PowerManagement CF HALT (`CFDictionaryAddValue` into an immutable dict in `addDefaultEnergySettings`, fixed with `SystemPowerProfileOverrideDict`).
5. **gethostuuid** (locationd abort in `+[PCPersistentIdentifiers hostUniqueIdentifier]`).
6. **Workqueue** (`kern/workq.cpp`): a queued item now gets a new thread when every idle thread is already claimed (up to 64), so blocked workers can't starve the queue.
7. **Exclusive monitor slots** (`kern/kernel.cpp`): 64 slots per task, and thread 65+ shared slot 0, so its ldrex/strex could break another thread's atomics (locationd has 70+ threads). Now 512 slots, with a log line if a task runs out.
8. **Lost libdispatch manager wakeups** (`kern/bsd_kqueue.cpp`): `kevent()` fetched up to nevents+1 host events and dropped what did not fit the guest's list. libdispatch's manager waits with nevents = 1, so its EV_CLEAR `EVFILT_USER` wakeup was eaten whenever it came with another event. The manager queue then kept items forever (dispatch sources never installed or cancelled), lockdownd never accepted on `/var/run/lockdown.sock`, CFMachPort teardowns hung in semaphore waits, and SpringBoard blocked in `lockdown_disconnect`. A guest `EVFILT_USER` event that does not fit was re-triggered. That was not enough: stage 7a (below) stops fetching more than fits.

Debug aids: every guest fault also prints which recent unmap (last 128 per address space: range, guest tid, syscall or MIG id) covered r0-r3, sp or pc (`[mem] 0x... was unmapped by ...`). `IOSUSER_DUMP_SOCK=1` with a trace (first bytes of every `recvmsg`, e.g. launch_msg replies), `IOSUSER_TRACE_ENV=1` (environment of every exec), `IOSUSER_DUMP_THREADS=1` (per task and thread at the time limit: current syscall and args, receive port or set, MIG id sent, r7 frame chain), `IOSUSER_DUMP_MEM="addr:len,*addr:len"` (hex dump per task with the dump; `*` dereferences), `IOSUSER_TRACE_EXE=<substr>` (trace only tasks whose path contains it), self-inflicted fatal signals and guest faults print a frame chain. `tests/cfmachporttest` (CFMachPort create/invalidate/release with mach_port_destroy) passes.

#### Threads

- The exit line's `tasks, threads` are live counts; `(… created)` counts everything since boot (dead `Thread`s stay in `all_threads` because thread ports may outlive them). A 30 s boot: about 22 tasks and 135-160 live threads (SpringBoard ~19, mediaserverd ~22, configd ~12, locationd ~14), about 500 created.
- The created count is almost all locationd: its GPS assistance download (`lto2.dat`) retries a host lookup about 12 times a second, and each `getaddrinfo_async` runs on a fresh detached thread (`_si_async_launchpad`) that exits. Workqueues are not the cause (about 5 threads per task, parked and reused).
- An exited thread's Jit goes to `Task::spare_cpu[slot]` and the next thread on that slot reuses it. A fresh Jit costs a 128 MB code-cache icache flush (`EmitPrelude`) plus a full recompile, and dead Jits used to stay allocated (6-8 GB RSS; now 2.7 GB).
- `GuestMem::unmap` zeroes only guest pages in host pages it does not fully cover. Whole host pages get fresh zero pages, one host call per run. liblaunch maps and unmaps a 10 MB buffer per message, and SpringBoard sends launchd one about 60 times a second.
- `bsdthread_terminate` frees the stack before it signals the join semaphore (xnu order).
- `Ipc::cv` is a `WaitHub` (`kern/ipc/wait.h`). Receive, semaphore, workqueue-park and sleep waits are keyed (port or set, semaphore, task, thread), and keyed wakeups are the default: a delivered message or semaphore signal wakes only its own waiters (`IOSUSER_BROADCAST_WAKE=1` falls back to waking every blocked guest thread).
- The syslogd heap corruption that used to show up with keyed wakeups (tiny-malloc free-list checksum aborts) was iOS 4's uniprocessor `_spin_unlock`: a plain store with no barrier, which loses ordering under real host parallelism. It is patched in the cache template to `svc #0x5b` (a seq_cst store), `OSMemoryBarrier` to `svc #0x5c` (host fence, then return), and cp15 DMB/DSB are host fences (`Kernel::patch_swp`, `kern/kernel.cpp`). `tests/mallocstress.c` exercises it.

#### Stability (stage 7a, 2026-11-27)

**Black boots, root cause and fix.** Some boots never reached the lock screen: SpringBoard's main thread waited on DataMigrator, whose migrator plugin sat in `select` in `lockdown_copy_value` → `lockconn_receive_message`, and lockdownd had no thread serving the connection (main thread in its run loop, libdispatch manager idle in `kevent`). The earlier `lockdown_disconnect → send_goodbye` hang is the same bug. `kevent()` still fetched `nevents + 2` host events and threw away whatever did not fit the guest's list; fix 8 above only re-triggered `EVFILT_USER`. libdispatch's read and write sources are `EV_DISPATCH` and its manager waits with nevents = 1, so a dropped `EVFILT_READ` left that source disabled for good: lockdownd never read the client's request and the client waited forever. A logging build caught it in the one stalled boot of a 24-boot batch: `[kq] DROP pid 111 (lockdownd) host event ... filter -1 flags 0xc5 (max 1)`.

- `kern/bsd_kqueue.cpp` now fetches exactly the room left. If our `kReadyIdent` (or a stale knote) used a slot, it fetches once more. In that second fetch it skips level-triggered repeats and merges a re-fired `EV_CLEAR` event into the entry it already has. If `kReadyIdent` was used up with no event to return, it looks again instead of blocking on W, because a message queued after `mach_ready` would otherwise sleep until the next enqueue.
- `tests/kqdispatchtest` builds two readable socketpairs as `EV_DISPATCH` read knotes plus an `EV_CLEAR` user event, then makes three kevent calls with nevents = 1. The old code loses one read event (FAIL); the fixed code delivers all three.
- Before the fix: 1 stall in 40 fresh boots on the old binary, 4-6 running in parallel. After it: 100/100 fresh 45 s boots (4 in parallel) reached the lock screen (first lock frame at 18-24 s), with 0 crashes.

**Hardening in the same stage.**
- `mach_vm_allocate` and `mach_vm_map` fixed without `VM_FLAGS_OVERWRITE` now check and map in one step under the page-table lock (`map_fixed_if_free`, `kern/mach.cpp`). Before, another thread's anywhere allocation could land between the check and the map, and the map then overwrote it.
- `select` fails with EBADF on a closed fd (POLLNVAL) instead of returning 0.
- statfs on `/private/var` reports a writable data mount with free space. Camera used to stop at "Cannot Take Photo: not enough disk space".
- `stat64_extended` / `lstat64_extended` / `fstat64_extended` (341-343).

**Soak, fresh overlay per boot, `flow2.script`** (lock → swipe → Dismiss → Settings → Home → Notes → Home → Stocks → Home → Utilities folder). Each step is checked against `refs/` (16x24 thumbnail distance < 15):

| boots | lock | Home | Settings | Home | Notes | Home | Stocks | Home | folder | crashes |
|---|---|---|---|---|---|---|---|---|---|---|
| 30 fresh boots, 2 at a time, final binary, machine otherwise idle | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 0 |
| 30 fresh boots, 2 at a time, binary before the select/statfs/stat64_extended changes | 28/30 at the 13 s probe (both misses reached the lock screen at 14 s, with 3 app-test boots running alongside) | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 0 |

A crash is any `terminated by`, `killed by signal`, `malloc: ***` or `guest fault` line.

**Long uptime** (same binary as the 30-boot soak). One boot ran 910 s, switching apps every 20 s (Settings, Notes, Stocks, Calculator from the folder, Home; 42 cycles, 84 checked frames). All 84 matched, and the final Settings and Home frames matched (distance 0.0). There were 0 crashes, and 22 tasks and 133 live threads at the end. Sampled each minute: host threads stayed between 136 and 148 with no growth. RSS from ps moved between 210 and 610 MB after a boot peak of about 1.4 GB. Pages are being compressed or swapped, so the absence of a trend does not rule out a slow leak. Host CPU averaged 105% of one core.

**Stock apps** (tapped from Home or the Utilities folder, about 14 s each):
- Work: Messages (compose, keyboard), Calendar (day view), Photos ("No Photos or Videos"), Maps (grid with no tiles), Weather (Cupertino, "Update failed"), YouTube, iTunes and App Store (each shows its no-network screen), Game Center ("Loading…"), Phone (keypad), Mail (account setup), Safari (bookmarks), Clock (World Clock), Calculator, Compass (location prompt, 0° N), Voice Memos.
- Camera: launches and shows the shutter UI. The shutter never opens because there is no camera hardware.
- iPod (MobileMusicPlayer): fixed in the tuning stage below; it opens its library ("No Content").
- None of them crashed in the kernel.

Still open, in order:

1. One SpringBoard SIGSEGV, not reproduced since: `guest fault (swp)` in `_spin_lock` ← `__pthread_exit`, with r0 = `self + 8`, so a live thread's own pthread page was unmapped while it was still exiting. Reviewed in the tuning stage (see there); most likely the fixed-allocation overwrite fixed in 7a.
2. Thread growth (hundreds of threads in locationd/CommCenter/mediaserverd) and the ~700% CPU that comes with it.
3. `receive secure message timeout!` from SpringBoard/mediaserverd = their lockdownd connection timing out (lockdownd has no activation records).
4. Vsync (selector 9) is still not exercised; app layers reach the render server as copied OOL bitmaps, so IOSurface by mach port (IOSurfaceCreateMachPort / LookupFromMachPort) has not been needed yet.

#### Tuning stage (2026-11-27)

- **Boot fsck.** launchctl's `do_potential_fsck` runs `fsck -q`, then `mount -vat nonfs`, and on any failure calls `reboot(RB_AUTOBOOT)`. fsck_hfs died at `stat /dev/disk0s1`. Now `/dev/{r,}disk0s{1,2}` resolve to seeded 8 KB images in the overlay with a clean HFSX header, stat reports them as block/char devices (rdev 14,n), the DKIOC* size ioctls answer, and mount/unmount accept `/` and `/private/var`. `fsck -q` exits 0, the mount succeeds, and launchctl logs no `Bug:` lines (the earlier ones came from `/tmp` st_dev mismatches, lchflags on a dangling symlink, kern.netboot and the hostname write; all fixed).
- **Shutdown.** Holding power (`button power 3500`) brings up "slide to power off". The slide makes launchd stop every job and call `reboot(RB_HALT)` from pid 1, and the run ends with `iOS powered off`, exit 0. RB_AUTOBOOT re-execs (see Run). `host/display.mm` already ignored key auto-repeat.
- **Unimplemented calls removed:** sem_* (268-273, 420), host_statistics (MIG 216), xattrs (234-241), reboot (55), getrusage (117), setpriority (96), unmount (159), 430/431/434/435 (no-ops), iokit io_service_get_state (2856), chmod_extended/fchmod_extended (282/283; mode only), AppleCLCD selector 2 (inferred to be a surface wait; returns success). A boot with flow3 logs 0 UNIMPLEMENTED lines. Host CPU over a 60 s boot dropped from about 144 s to 50 s, mostly from daemons that retried those calls.
- **iPod.** Each launch, MobileMusicPlayer asks `itdbprepserver` to post-process the iTunes database. While that holds the post-process lock, ITSyncHelper treats it as a sync, shows "Syncing / Canceling Sync…" and the app `exit(0)`s. The post-process restarts on every launch, likely because MusicLibrary's FairPlay checks fail (no `com_apple_driver_FairPlayIOKit`; both processes log `cfdcb statusError = -42001/-42180`; not proven). Nothing can sync to this device, so the seeded overlay plist disables the job and the app opens "No Content". This is a workaround.
- **thread_get_state** returns real ARM thread and VFP state (`tests/threadstate`: sp inside the thread's stack, lr/pc nonzero, 65-word VFP state).
- **Time zone** follows the host (seeded link; the lock screen clock matches host time).
- **Also fixed:** `vm_remap` with a fixed address and no OVERWRITE mapped in the calling task with MAP_FIXED (it could overwrite the caller's memory); it now uses `map_fixed_if_free` in the target task. A dying task's task port is destroyed, so holders get dead-name notifications. An overlay symlink now wins over the rootfs one.
- **swp fault review.** `bsdthread_terminate` unmaps the stack, signals the semaphore, then halts the thread with no further guest instructions, as XNU does. Workqueue thread retirement leaks its stack (harmless). The likely cause was the fixed `vm_allocate` overwrite race fixed in 7a; the same class of bug was found and fixed in `vm_remap`. `tests/pthreadstress` (300 rounds of 8 threads that detach, join and `pthread_exit`) passes. Not reproduced.
- **Persistence.** A second boot on a used overlay works: after a clean power off and after a kill, the lock screen, Home and a note made in boot 1 are all there, with 0 crashes. launchctl's `empty_dir` clears stale `/var/run` sockets.
- **Relaunch after exit:** fixed by the task-port death above (verified in Tuning stage C; the earlier "did not fix it" note was wrong).

**Soak, fresh overlay per boot, `flow3.script`** = flow2 (with a Home press at 17 s: in fast boots the lock screen was up by 18 s and the display was off by 20 s, so the swipe at 20 s was lost) + iPod from the dock + Home + power hold + slide to power off, 160 s per run, 2 at a time:

| boots | lock | Home…folder (9 steps) | iPod library | Home | powered off (exit 0) | crashes before power off | UNIMPLEMENTED | launchctl `Bug:` |
|---|---|---|---|---|---|---|---|---|
| 20, final binary (4 + 16) | 20/20 | 180/180 | 20/20 (distance ≤ 0.1) | 20/20 | 20/20 | 0 | 0 | 0 |
| 20, binary before 282/283 | 20/20 | 180/180 | 20/20 (distance 0.0) | 20/20 | 20/20 (141 s) | 0 | only 283 fchmod_extended from iPod (100 lines) | 0 |

After power off begins, launchd's SIGTERM/SIGKILL of daemons and apps shows up as about 18 `killed by signal` lines per run; these are expected. No run had a `guest fault` or `malloc: ***` line anywhere.

#### Tuning stage C (2026-11-27)

- **App relaunch.** This already worked in the tree. The root cause was the task-port dead-name, fixed earlier by `task_died` destroying the task port (`kern/proc.cpp`). SpringBoard learns that an app died from the dead-name notification on the app's task port. A/B check: skipping only that `destroy_port(t.self)` brings the bug back exactly as reported. iPod `exit(0)` and Notes `kill -9` both show the launch image, and launchd gets no request. With the line in place, both relaunch. A binary built before that change shows the bug. The earlier tests that "did not fix it" are unexplained. One trap: pressing Home while already on Home opens Spotlight, so the next tap lands on the keyboard.
  - New `kill NAME [sig]` script command (see Run).
  - `flow4.script` relaunch test: Notes → Home three times (the same process is resumed), `kill` Notes (backgrounded) then tap it, `kill -15` then tap it, then iPod with `IOSUSER_ITDBPREP=1` (it `exit(0)`s on its own) then tap it again. Pass = every frame matches `refs/`, plus exactly 3 Notes spawns and 2 iPod spawns.
  - Also checked once each: Settings killed in the foreground then relaunched, Stocks killed in the background then relaunched, Notes killed 1.5 s into its launch then relaunched. A killed MobilePhone is respawned straight away by SpringBoard, as on a device.
- **pid_suspend / pid_resume** stay no-ops. SpringBoard does call them: `pid_suspend(app)` on Home, `pid_resume` on the next tap. They matter neither for relaunch nor for idle CPU. With Settings, Notes, Stocks and iPod all backgrounded, idle is 1.8% of one core, against 1.2% with no apps. Real suspend (park threads at return to guest) is not worth the deadlock risk for 0.6%.
- **Idle CPU** (host CPU of the whole emulator, 60 s windows after boot, 2 boots in parallel). The target was already met before this stage; earlier hot spots (locationd retries, launch_msg, mach_port_type) no longer show.

  | state | 40-100 s | 100-160 s |
  |---|---|---|
  | Home screen kept on (status-bar tap every 45 s) | 2.0% | 1.2% |
  | Home screen, auto-lock after 60 s, then display off | 1.9-2.1% | 1.0-1.2% |
  | lock screen, display off | 1.9% | 1.0% |
  | 4 apps backgrounded, then Home | (launching) | 1.8% |

- **Boot.** Lock screen at 8-8.5 s; Home about 1.5 s after the unlock swipe. Boot is dominated by Jit compilation, and before this stage by an icache flush: each new Jit's `EmitPrelude` flushed the whole 128 MB code cache (`sys_icache_invalidate`). That was about 37% of the busy host samples in an 8 s boot `sample`, because about 300 guest threads are created by the lock screen. `cpu/dynarmic-prelude-icache.patch` flushes only the prelude; each later block invalidates its own range on emit, so nothing stale can run. Paired 40 s boots, 3 pairs:

  | binary | lock screen | host CPU at 40 s |
  |---|---|---|
  | before | 9.0 / 9.0 / 9.0 s | 41.8 / 41.9 / 41.4 s |
  | patched | 8.0 / 8.5 / 8.5 s | 33.7 / 36.1 / 36.6 s |

- **Proof (final binary, fresh overlay per boot, 2 at a time):**
  - flow4 relaunch: 10/10 all ok, 0 crashes, 0 UNIMPLEMENTED.
  - flow3: 10/10 with all 11 checks ok and powered off, 0 crashes, 0 UNIMPLEMENTED, 0 launchctl `Bug:`. Host CPU was 46-75 s per 141 s run; the spread follows load on the shared host.
  - Regressions: all 16 green.
- **Still open:**
  - In boot samples, most blocked time is threads re-taking `Ipc::mu` after a wakeup, mainly parked workqueue threads. This is latency, not CPU.
  - Jit compile is the remaining boot cost, because each task recompiles the same shared-cache code.

## Networking

On by default; `--net off` gives the old view (lo0 only, nothing emulated). Code is in `net/`, with small hooks in `kern/bsd_file.cpp` (open/write/ioctl), `kern/bsd_net.cpp`, `kern/bsd_misc.cpp` (route sysctl) and `main.cpp`.

- **Data path:** guest AF_INET/AF_INET6 sockets are host sockets, with no packet-level NAT. Darwin's sockaddr, errno and sockopt numbers match, so only the 32-bit `timeval` of SO_SNDTIMEO/SO_RCVTIMEO is translated. The guest's address is 192.168.2.2:
  - binds to it become INADDR_ANY;
  - connects to it go to 127.0.0.1;
  - getsockname reports it.
- **What the guest sees:**
  - `en0`: Wi-Fi, 192.168.2.2/24, router .1, MAC 00:26:08:5a:10:01. It shows up in getifaddrs, NET_RT_IFLIST/DUMP and SIOCGIF*.
  - PF_ROUTE sockets: RTM_GET (and RTM_GET_SILENT) answered from a fixed table.
  - PF_SYSTEM kernel-event sockets.
  - A `/dev/bpf*` that answers ARP for the router, which IPConfiguration's Manual method needs.

  The emulated sockets are host AF_UNIX socketpairs, so select/poll/kqueue work unchanged.
- **Configuration:** `net/prefs.cpp` seeds a Manual IPv4 Wi-Fi service into the overlay's `SystemConfiguration/preferences.plist`.
  - The DNS servers come from the host's `/etc/resolv.conf`, or from `IOSUSER_NET_DNS="a,b"`.
  - configd then publishes State:/Network/Global/IPv4 and DNS itself.
  - mDNSResponder resolves, and SCNetworkReachability reports reachable.
- **Wi-Fi UI** (`net/wifi.cpp`):
  - IOKit `AppleBCMWLANCore` → `en0`.
  - Apple80211 ioctls (SIOCGA80211/SIOCSA80211) report one open network, `ios-user`, at -45 dBm, associated (RUN).
  - SCAN_REQ posts the scan-done kernel event (vendor 1, class 6, code 10). SCAN_RESULT returns one 140-byte record, then EIO. Type 201 returns the current network.
  - WiFiManager only serves clients whose entitlements it can read. Its SecTask path calls `AppleMobileFileIntegrity` selector 1 (audit token in, entitlements plist out), so that service reads them from each task's Mach-O code signature.
- **Works:**
  - status bar Wi-Fi bars, while cellular stays "No Service";
  - Settings > Wi-Fi shows `ios-user` with a checkmark;
  - Safari over http (info.cern.ch, google.com);
  - Safari over https (gmail.com → accounts.google.com, with the lock icon).
- **Limits:**
  - Stocks and Weather stay at "Retrieving…"/"Updating…" because their Apple/Yahoo endpoints are gone.
  - iOS 4 speaks TLS 1.0 at most, so TLS 1.2-only sites fail.
  - There is no IPv6 route (v6 RTM_GET returns ESRCH).
  - Guest binds are host binds: port 5353 is taken by the host's mDNSResponder, and guest listeners are reachable from the LAN.
- **IONetworkStack:** `net::setup` always publishes an `IONetworkStack` service with a do-nothing user client, even with `--net off`. configd's InterfaceNamer waits for it before it posts `Plugin:InterfaceNamer` `*QUIET*`. Without it, `SCNetworkInterfaceCopyAll` blocks forever, which froze Settings > General > About.
- **Security:** the guest gets the host's full network access, including host loopback services and the LAN. Use `--net off` for untrusted guest software.
- **Debug:**
  - `IOSUSER_NET_TRACE=1` logs route, kernel-event and 802.11 traffic.
  - WiFiManager logs to a file when `com.apple.wifi.plist` has `LoggingEnabled`, `LoggingFileEnabled` and `LoggingFile`.
  - `tests/nettest.c` covers interfaces, the route socket, reachability, the SCDynamicStore keys, raw HTTP and getaddrinfo.

## Next

1. Lock contention on the single `Ipc::mu` (boot samples show most blocked time is waiters re-taking it after a wakeup, mainly parked workqueue threads), see 6.
2. Workqueue thread limits closer to XNU (per-priority, constrained) to cut the thread count and CPU.
3. IOKit services the running daemons ask for (audio for mediaserverd, AppleKeyStore, IOPMPowerSource).
4. A `/dev/klog` stand-in, termios for ioctl, the remaining sysctls.
5. Seed `/private/var` with lockdown/activation records (generate them, since the data partition cannot be read) so lockdownd and SpringBoard get past first-boot paths.
6. Message queue limits (`qlimit`, blocking sends with timeouts), and finer locking than one IPC mutex now that ~45 tasks run.
7. A table for later iOS versions: iOS 5/6 numbers, the 0xffff4000 commpage and the `executable_path=` apple string. Then an arm64 backend (dynarmic A64 or Hypervisor.framework).

`kern/iokit/user_client.h` changes in this stage: `map_shared`/`unmap_shared`, `send_async` with a `msgh_id`, and `register_service`.
