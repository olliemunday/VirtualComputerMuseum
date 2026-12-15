# Intellec 8/80 (Rust → wasm32)

New emulator (the `external-sources/Intellec8` repo holds only ROM dumps, KiCad boards and photos).

- `src/cpu.rs` 8080 core, 8080 flag rules, unit tests (DAA, SUB/AC, stack).
- `src/lib.rs` machine + C ABI (`i8_*`, no wasm-bindgen).
- `rom/intellec8-monitor.bin` monitor ROM, socket order (chip N at 3000h + N*100h), copied from `external-sources/Intellec8/EPROMImages`. Monitor V4.0 entry 3800h.
- `web/` terminal page. Launch: `intellec8-web` (:8093, node server.mjs).

Memory: RAM 0000-2FFF, ROM 3000-3FFF (writes ignored), rest reads FFh.
I/O: port 0 TTY data (inverted both ways), port 1 status (active low: bit0 = 0 char waiting, bit2 = 0 TX ready), ports 4/5 alias the same console, OUT FFh = front-panel lights. Output is masked to 7 bits, input uppercased. PROM programmer, front-panel controller, FACIT reader/punch are not modelled.

Note: ROM socket 7 (labelled 3C00) is an older copy of the 3C00 page; the real 3C00 page is socket 12. Nothing references 37xx, so the dump is used as-is.

## Build / test

    cargo test --release            # CPU unit tests + monitor boot/dump test
    sh vm/build-intellec8-wasm.sh   # → web/intellec8.wasm

Try: `D3800,380F` + Enter (dump memory). Rubout = Backspace.

## 1975 CP/M (CCP + BDOS/BIOS, PL/M)

Early CP/M (`external-sources/cpm_plm/cp:m_src/{CCP,BDOS}.PLM`, FDOS LLL V.3 era) runs on a second machine configuration (`Machine::new_cpm`): 64K RAM, 113-byte boot ROM at 0000h (`cpm/mkboot.py`, hand-assembled; BDOS jumps to 0 on reset), and the floppy controller the BIOS expects (`src/floppy.rs`: ports 125-127, 77x26x128 disks, 4 drives, writes supported). Console is the TTY on ports 0/1, same as the monitor.

    sh cpm/build-cpm.sh       # gfortran-builds the PL/M-80 compiler, compiles CCP/BDOS, builds boot ROM + disk
    cargo test --release      # tests/cpm.rs: boot, DIRECT, TYPE, run a .COM, SAVE (disk write)
    sh vm/build-intellec8-wasm.sh   # then open http://localhost:8093/?cpm  (launch: intellec8-web)

- Compiler: `external-sources/cpm_plm/plmc.sh` (Intel PL/M-80 v2.0 FORTRAN source; macro table enlarged 500 -> 4000 because BDOS.PLM has too many LITERALLY declarations). Reproduces the reference `PLMSAMP.HEX` byte for byte.
- Disk: `cpm/mkdisk.py` writes the system tracks (0-1, CCP at 2900h + BDOS at 3200h) and a 1975-format directory (E5 = empty, 64 entries, 1K blocks, sector skew table from BDOS.PLM). `--add NAME.EXT file` puts files on it.
- Commands (CCP in this version): `DIRECT *.*` (wildcards needed), `ERASE`, `TYPE`, `SAVE n NAME`, `RENAME`, `A:`/`B:`, `ASSIGN`; anything else loads `NAME.COM` at 100h.
- Not in the browser yet: disk writes aren't persisted (reload = fresh disk). Only drive A is loaded; B is blank.
