# MMX test for the 86Box wasm JIT

A bare-metal floppy image that runs every MMX instruction in hot loops and
prints one checksum per test on the text screen. Running it under the
interpreter and under the JIT and comparing the screens tests the JIT's MMX
uop handlers (`src/codegen/codegen_backend_wasm_uops_mmx.c`).

    ./run.sh                                  # 20 s, wasm-node vs wasm-jit-mmx
    ./run.sh 14 native-headless wasm-node wasm-jit-mmx

`run.sh [seconds] [build dir ...]` boots `mmxtest.img` in each build (dirs
under `external-sources/86Box/build`; wasm builds run in node), saves the
screen with the frontend's `--bench-text`, prints it and the `wasm jit:`
statistics, and diffs every screen against the first build's. Exit status 1
on a difference or if the test did not finish. 14 s is enough: the BIOS
takes about 10 s, the test well under 1 s. `MMX_OUT=dir` keeps the screens
and logs there; `CPU=` / `MACHINE=` override the config's cpu_family /
machine. `WASM_JIT_*` knobs pass through (e.g. `WASM_JIT_DISABLE_UOPS=0x90`
leaves every MMX block to the interpreter: the "before" picture).

`build.sh` reassembles `mmxtest.img` from `mmxtest.asm` (nasm; a host nasm,
or the one in the `86box-wasm-build` container, installed there if missing).

## What it covers

32-bit flat protected mode, interrupts off, NMI masked. Operands: 24 quads
chosen for saturation boundaries, sign bits and mixed lanes (`vals`).

- Every binary op (PADD*/PSUB* incl. signed/unsigned saturation, PCMPEQ*,
  PCMPGT*, PACKSS*/PACKUSWB, PUNPCKL*/H*, PMULLW/PMULHW/PMADDWD,
  PAND/PANDN/POR/PXOR) over all 576 operand pairs, in four forms: mm,mm;
  mm,m64; mm,itself; and with other register numbers.
- Shifts by immediate (`...i`): counts 0, 1, 3, 7, 8, 15, 16, 17, 31, 32, 33,
  63, 64, 65, 128, 255, plus two shifts in a row. Shifts by register and by
  memory (`...r`): a count table including one with only the high dword set.
  (The dynarec has no uop for these; they run through the interpreter inside
  compiled blocks.)
- MOVD in all forms, MOVQ (both reg,reg encodings), loads/stores at all 8
  alignments (the misaligned ones take the readmemql/writememql slow path),
  and a quad crossing a 4 KB page.
- `chain`: one block with a long dependent sequence through all 8 registers.
- `fpustate`: the x87 status/tag words after MMX code and after EMMS.
- `nm` / `ud`: #NM (CR0.TS) and #UD (CR0.EM) raised by MMX_ENTER in compiled
  blocks; the handlers count them (and clear TS / skip the instruction).

Everything runs twice; a `!` after a checksum means pass 2 differs from pass
1 (pass 1 runs partly interpreted, since blocks compile on their second
execution). `MMX DONE <total>` ends the screen. An unexpected exception
prints `EXCEPTION <vector> <word>` on the last line and halts.

Not covered: 16-bit code, paging (so no page fault on the slow path), segment
limit faults, a pending x87 exception before an MMX instruction, softfloat
FPU, 3DNow!.

## The VM

`vm/86box.cfg`: ASUS P/I-P55T2P4 (430HX, Award 4.51PG) with a Pentium MMX
166 (`pentium_p55c`), no hard disk, the image as A:. The golden P54C machine
(ms5119) cannot take a P55C (voltage). `vm/nvr/p55t2p4.nvr` is a CMOS saved
after "Save & Exit Setup" with the setup defaults: without it the BIOS stops
at "CMOS checksum error - Press F1". It was made with the automation socket
of `build/native-interp` (`--automation unix:/tmp/x.sock`, DEL, F10, Y,
Enter); redo that for another machine (e.g. a K6-2 board for 3DNow!).

Reference result (native interpreter, wasm interpreter and wasm JIT agree,
2026-11-16): `MMX DONE A5B018FC`.
