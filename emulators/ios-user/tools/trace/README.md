# Kernel-boundary trace kit (full-system QEMU)

Measures what real iOS userland asks of the kernel, to drive what `ios-user` must implement.
Runs on the full-system qemu-ios iPhone-4 build (`~/Developer/qemu-ios/build-w1-native/qemu-system-arm`).

- `umtrace.c` — TCG plugin (API v6). At each SWI logs r12/r0–r3/lr, process (TTBR0), mach_msg header + body
  (iokit bodies + OOL data), exec paths, window markers. Kernel-served MIG = reply id+100 seen by the same
  process right after the SWI.
  Build: `cc -O2 -shared -fPIC -o libumtrace.dylib umtrace.c -I ~/Developer/qemu-ios/include/plugins $(pkg-config --cflags glib-2.0) -undefined dynamic_lookup`
- `boot.sh RUNDIR` — boots `devices/n90ap-8C148-gl` with a fresh nand overlay + copied nor.bin and the plugin (fix paths first).
- `drive.py` / `q.py` — QMP windows: unlock, Settings launch, Home.
- `mknames.py` → `names.json` (MIG id names from SDK headers). `ana.py`, `extra.py` — per-window tables, IOKit decode.
- `ios4-run1-tables.md`, `ios4-run1-ana.txt` — results for iOS 4.2.1 8C148 (2026-11-26): 129 BSD syscalls,
  21 Mach traps, 71 kernel MIG routines, 21 IOKit user clients, ~50 processes to Home + Settings.
