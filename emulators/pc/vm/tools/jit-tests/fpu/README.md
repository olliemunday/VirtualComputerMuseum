# x87 test for the wasm JIT

The Windows 95 boot runs no x87 code, so it cannot test the JIT's FPU
handlers (`src/codegen/codegen_backend_wasm_uops_fpu.c`). This is a bare-metal
test that does.

- `fputest.asm`: a 1.44 MB boot floppy (nasm). The boot sector loads the rest,
  enters 32-bit flat protected mode and runs 12 classes of x87 code in hot
  loops (blocks compile on their second run) over 44 doubles / singles
  (zeros of both signs, normals, 1e±300, denormals, infinities, QNaNs with
  and without payload, an SNaN, max/min normal, integer-boundary values,
  x87_compare()'s CHKCOP images) and 18 integers, for 12 control words
  (precision 24/53/64 × RC nearest/down/up/chop, all exceptions masked).
  Classes: LDST64, LDST32, ADD, SUB, MUL, DIV (fast path + software divide),
  COM (FCOM/FCOMP/FCOMPP/FUCOM*/FTST), UNARY (FABS/FCHS/FSQRT/FRNDINT/stack
  moves), FIST (m16/m32/m64), FILD (incl. FILD m64 → FISTP m64), FTOL
  (`_ftol`'s FNSTCW/FLDCW/FISTP/FLDCW and FLDCW to each RC inside the block),
  A16 (16-bit code segment, 16-bit addressing). Each result and each status
  word is folded into two checksums per class, printed as
  `CLASS value-sum status-sum` (a `!` after a line: pass 1 and pass 2 of the
  program disagreed). Writes go to 0x100000+ (0xe000 for A16), away from the
  code pages.
- `build.sh`: assembles it (host nasm, else the `86box-wasm-build`
  container's, through stdin). `NASMFLAGS=-DNEAREST_ONLY` keeps RC nearest.
- `run.sh <build> [seconds]`: boots the image (VM: `vm/86box.cfg`, the P166
  config without the hard disk, plus the floppy; nvr from `p166-bench`) and
  prints the text screen, saved by the frontend's `--bench-text` at the end
  (`out/screen-<build>[-TAG].txt`, log alongside). The BIOS takes ~46
  emulated seconds (IDE detection with no drives), the test ~1 s: use 60.
- `compare.sh [jit build] [seconds]`: the whole check in one command:
  native interpreter, wasm interpreter, wasm JIT, and wasm JIT with the FPU
  uops disabled (its "missing uops" list counts the compiled blocks that
  hold each FPU uop), for all 12 control words and for RC nearest only.

Expected (2026-11-16): the JIT's screen equals the wasm interpreter's in
both variants. The wasm builds differ from the native interpreter in ADD,
FTOL and A16 with all control words, and in FTOL only with RC nearest: the
interpreter's memory-operand FADD (and the FTOL class's arithmetic under RC
down/up) uses `fesetround()`, which does nothing in wasm, so the wasm
interpreter rounds those to nearest. The JIT leaves arithmetic under RC
other than nearest to the interpreter (`codegen_fpu_rc_nearest`), so it
inherits that. With RC nearest everything else, NaN payloads and status
words included, equals native.
