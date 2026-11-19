# 86Box WebAssembly JIT backend: design and work contract

Goal: the P166 machine (`pc-emulation/vm/p166-bench`) above 100% of real time under load in the
WebAssembly build. Baseline today: interpreter in wasm 66–73% overall, ~62–69% busy phase
(native interpreter 139%, native arm64 dynarec 566%).

Everyone working on the backend reads this first and keeps it current (short edits, no history).

## Where things are

- Source: `external-sources/86Box` (its own git repo; do not commit, branch, stash or reset).
- Dynarec: `src/codegen/`. Frontend (x86 → IR uops) is `codegen_ops_*.c`, IR in `codegen_ir*.c`,
  register allocator `codegen_reg.c`, block management `codegen_block.c`, dispatcher loop in
  `src/cpu/386_dynarec.c`. Backends: `codegen_backend_{x86-64,arm64,loongarch64}*`.
  The arm64 backend is the reference to port from (RISC, closest to wasm).
- Embedded frontend with bench mode: `src/wasm/` (`wasm_main.c`).
- Build: `pc-emulation/vm/build-86box-wasm.sh <target>` runs in Docker container `86box-wasm-build`
  (Emscripten 3.1.50; source mounted at `/86box`). `node` = interpreter build in `build/wasm-node`,
  `jit` = the same with `-DDYNAREC=ON -sALLOW_TABLE_GROWTH=1` in `build/wasm-node-jit`.
- Benchmark: `pc-emulation/vm/tools/bench-86box.sh <build dir name> [seconds] [-- node flags]`
  restores the golden VM and prints overall / busy speed. Config has `cpu_use_dynarec = 1` already.
- Host: Node 26 on macOS arm64 (Apple M4 Pro). The `web` target runs the same backend in the page's
  emulator worker (`86box-wasm-plan.md`, Phase 2); there the program binary comes from
  `Module.wasmBinary` (set by `3d-web/src/vm/worker.ts`) and the `WASM_JIT_*` knobs are not available.

## Design

1. **Selection.** `codegen_backend.h` picks `codegen_backend_wasm.h` for `__wasm32__`. CMake:
   `src/codegen/CMakeLists.txt` adds the wasm sources under `elseif(EMSCRIPTEN)` (ARCH is
   "unknown" there); the top level presets the `DYNAREC` cache entry to OFF under Emscripten only
   when it is not set yet, so `-DDYNAREC=ON` wins and existing build dirs keep their value.
   New build target `jit` → `build/wasm-node-jit` (node variant; the interpreter build must stay
   working and untouched in `build/wasm-node`).
2. **One wasm module per code block** (by default now batched: several blocks' functions in
   one module, each in its own table slot; see Performance, round 2). The backend emits wasm bytecode for the block into a
   buffer. When the block is complete, a JS glue function (EM_JS, runs on the CPU thread, which is
   the program's main thread) does `new WebAssembly.Module(bytes)` + `new WebAssembly.Instance`
   synchronously, importing the program's shared `memory` and its indirect function table, and
   stores the exported function in a free slot of that table. The dispatcher calls the block
   through a C function pointer (= table index). Freed/invalidated blocks release their slot for
   reuse and drop the instance. Only the CPU thread compiles and runs blocks (each pthread has its
   own table), so assert or document anything that violates that. Not asserted yet: nothing
   compiles or calls a block off the main thread today.
3. **Registers** (`codegen_backend_wasm_defs.h`). Locals 0–15 are the 16 integer host registers
   (i32, host reg n = local n), 16–23 the 8 FP host registers (**f64**, host reg n = local 16+n):
   an x87 value is the double itself, a 64-bit MMX value is its bit pattern
   (`i64.reinterpret_f64` / `f64.reinterpret_i64` around integer work). `local.get/set` and
   `f64.load/store` are bit exact; only f64 arithmetic may touch NaN payloads. 24–27 hold the
   `LOAD_FUNC_ARG` arguments, 28–35 i32 scratch (`WASM_LOCAL_T0..T3`, `INSERT` (used by
   `wasm_int_set` only), `ADDR`/`LOOKUP`/`VALUE` (memory handlers)), 36–37 f64 and 38–39 i64
   scratch. A `_real` operand is host reg | IREG size: sizes D/Q are FP locals, L/W/B/BH integer
   locals (`wasm_reg_local()`); W/B/BH live in the low bits of the register's local and are
   extracted/inserted by `wasm_int_get(real, mode)` / `wasm_int_set(real)`. No register is
   volatile. The native "stack" (IREG_temp*, TOP difference at offset 32) is a 128-byte static
   area, `wasm_frame` (blocks never nest).
4. **Memory.** cpu_state, lookup tables and RAM are plain linear-memory addresses, known at JIT
   time (memory is fixed size, non-relocatable): emit `i32.const addr` + load/store. The
   `readlookup2`/`writelookup2` fast path is inlined (entry != LOOKUP_INV and aligned;
   MEM_LOAD_REG_EA: `(addr & 0xfff) <= 0xffc`); the slow path calls `readmem*l`/`writemem*l` and
   returns if `cpu_state.abrt` is set.
5. **Calls into C.** `call_indirect` through table 0 with the C function pointer as index. The
   type must match the callee exactly, so at init JS parses the program's own `86Box.wasm`
   (type, import, function and element sections) into table index → signature; C caches it per
   function (`wasm_func_sig()`). `wasm_call_c(fn, nargs, want_result)` takes nargs i32 arguments
   from the stack and fills missing trailing parameters with 0; `wasm_call_c_args(fn, ...)` takes
   them from the ARG locals (i64 parameters zero-extended). An i64 result is wrapped with
   `want_result`, any result is dropped without. f32/f64 parameters, or a function not in the
   table, fail the block (it is interpreted).
6. **Control flow.** Jumps inside a block's IR are forward only (`codegen_backend_ir_check()`
   leaves a block with a backward jump to the interpreter; none seen so far). The check collects
   the distinct destinations of the IR's jump uops; the prologue opens one wasm `block` per
   destination, farthest outermost, and `codegen_set_jump_dest()` emits its `end` the first time
   the generic code calls it for that destination. A `_DEST` handler pushes an i32 condition and
   calls `wasm_br_if_dest(uop)` (or `wasm_br_dest(uop)`), which sets `uop->p` to the destination's
   marker and emits `br_if` with depth = current level − the destination block's level. No depth
   is patched afterwards. Inside a handler use the level-based labels of
   `codegen_backend_wasm_ops.h` (`wasm_label_open/br/br_if/place`, or `wasm_if/else/end`); each
   handler must leave the nesting as it found it. Exits: the routes (`codegen_exit_rout`,
   `codegen_gpf_rout`, `codegen_ss_rout`) are three sentinel addresses; `wasm_exit_if(route)`
   emits `if <route> end`, where exit = `return` and gpf/ss = call `x86gpf/x86ss(NULL, 0)` then
   `return`.
7. **Graceful fallback, always.** A uop without a wasm handler (NULL in `uop_handlers[]`) must
   never abort the emulator: the block is left to the interpreter. Same for any module that
   fails to compile. This lets the backend land uop group by uop group.
   How: a guarded hook in `codegen_ir.c` (`CODEGEN_BACKEND_HAS_IR_CHECK`, only the wasm backend
   defines it) calls `codegen_backend_ir_check()` after the dead-flags pass; it returns 0 for a
   NULL handler, a knob, the block cap or a backward jump. A handler that cannot handle its
   operands calls `wasm_uop_unsupported(uop)` and returns 0 (never `fatal()`); the epilogue then
   skips the module. Either way the block's table slot word stays 0 and the dispatcher
   (`386_dynarec.c`, `#elif defined(CODEGEN_BACKEND_WASM)`) runs `exec386_dynarec_int()` for it
   each time, without recompiling, until the block is invalidated as usual.
   **Slot storage:** the block function's table index is the first uint32 of the block's head mem
   block (`block->data`, `codegen_allocator.c`; MEM_BLOCK_SIZE is 16 and MEM_BLOCK_NR 0x8000 on
   wasm, since no code lives there). The allocator zeroes it when it hands a mem block out and
   calls `codegen_backend_wasm_code_free()` for each one it frees (also kept versions), which
   sets the slot to null in the table and puts it on a free list. The table grows by 1024
   (`-sALLOW_TABLE_GROWTH=1`).
8. **Optional backend features** (`codegen_backend_wasm.h`). Defined, each verified against the
   interpreter's frames: `BLOCK_LINK`, `INT_UOPS` (CMP_SET, TEST_SET, BSWAP, IMUL, IMUL_OV,
   MUL_HI, IMUL_HI, BSF, BSR in `_uops_int.c`), `MOV_IMM`, `LAZY_WRITEBACK` (dirty registers and
   pending immediates are stored only in the fault arm of `wasm_exit_if()` /
   `wasm_exit_if_nonzero()`, via `codegen_reg_lazy_stores()`). Still undefined: cold regions,
   exit cycles, stack limit uops (none showed up as a cost in profiles).
   **Block linking.** Uses the generic slots (`codegen_link.h`, `codegen_link_patch()`;
   `link_gen` is enabled for `__wasm32__` in `codegen.h`). A block's tail, and `JMP` to
   `codegen_exit_rout`, emit `i32.const slot; call codegen_wasm_link; local.tee; if;
   return_call_indirect; end; return`. `codegen_wasm_link()` (`386_dynarec.c`) repeats the C
   loop's between-block work and checks (events, abrt/smi, trap flag, TSC/timers/slice, CR0
   paging bits, get_phys page, cpu_cur_status, hash/mem_exec, block flags, dirty mask) and returns
   the target's table index or 0; on 0 it leaves `codegen_wasm_link_from = slot`, and the
   dispatcher fills that slot after its lookup. Only when the engine validates
   `return_call_indirect` (checked at init); `WASM_JIT_NO_LINK=1` turns it off. Not under
   `USE_GDBSTUB`, and not with 486 debug registers armed.
   Measured: ~90% of block exits link, speed neutral (see Performance below).
9. **Statistics and debugging.** At the end of bench mode (`wasm jit:` lines): blocks compiled vs
   left to the interpreter by reason, block runs compiled vs interpreted, missing uops ranked by
   the blocks containing them (and blocks where each is the only missing one), handlers that
   gave up, modules instantiated and average size, table slots live/peak, compile time (emit vs
   compile+instantiate). Environment variables (read through `process.env`, Emscripten's
   `getenv` does not see them):
   - `WASM_JIT_MAX_BLOCKS=n` compile only the first n blocks (bisect a miscompile by halving n
     while comparing `BENCH_SHOTS` frames with the interpreter build);
   - `WASM_JIT_DISABLE_UOPS=0x41,0x30` treat those uop types (hex numbers from the stats or
     `codegen_ir_defs.h`) as missing;
   - `WASM_JIT_DISABLE=1` interpret everything; `WASM_JIT_LOG=1` (2: one line per block);
   - `WASM_JIT_NO_LINK=1` no block linking; `WASM_JIT_TIMING=1` measure compile times (off by
     default: `emscripten_get_now` cost 1.2% of the run). The stats print a `links on/off: hit
     … miss …` line (miss reasons: key, changed target, event, time, block checks).
   - `WASM_JIT_THRESHOLD=n` (default 8) interpreted visits of a recorded block before the one
     that compiles it; `WASM_JIT_BATCH=n` (default 256, 0 = one module per block) and
     `WASM_JIT_BATCH_AGE=n` (default 8 dispatcher calls) for batch modules (Performance below);
   - `WASM_JIT_SECOND=1` one `jit s:` line per emulated second: process CPU ms, blocks
     compiled, emit/instantiate ms, first visits, compile passes, interpreted runs, dirty-page
     flushes, freed slots, instructions interpreted by first visits / compile passes, links;
   - `WASM_JIT_DUMP=dir` write the first `WASM_JIT_DUMP_MAX` (200) modules, plus rejected ones as
     `*-bad.wasm`, for `wasm-objdump -d` / `wasm2wat`.
   `bench-86box.sh` takes `BENCH_SHOTS=dir` (and `BENCH_SHOT_EVERY`, default 5) for PPM frames.
   The frontend's `--bench-text <file>` writes the 80x25 text screen at the end of bench mode
   (used by the jit-tests).

## Adding a uop handler

1. Write `static int codegen_X(codeblock_t *block, uop_t *uop)` (or non-static with a prototype
   in `codegen_backend_wasm_uops.h`) in the owning file below, following the patterns there:
   integer operands through `wasm_int_get/wasm_int_set`, conditions to `wasm_br_if_dest` or
   `wasm_exit_if`, C calls through `wasm_call_c`. Any operand combination you do not implement:
   `wasm_uop_unsupported(uop); return 0;`.
2. Put it in `uop_handlers[]` in `codegen_backend_wasm_uops.c` and delete its `TODO` comment.
3. Build `jit`, bench 60 s with `BENCH_SHOTS`, compare the frames with the interpreter build, and
   check that the uop left the missing list. `WASM_JIT_DISABLE_UOPS=<it>` gives the before.

## x87 (FPU) handlers (`codegen_backend_wasm_uops_fpu.c`)

- All x87 uops have handlers: MEM_LOAD/STORE_SINGLE/DOUBLE, FP_ENTER(_ORDERED), FADD/FSUB/
  FMUL/FDIV, FCOM, FCOM_SIGNED_ZERO, FCOM_CHKCOP, FTST, FABS, FCHS, FSQRT, FROUND_S,
  MOV_DOUBLE_INT, MOV_INT_DOUBLE(_64), FP_CONTROL_SET, FCMP_JWITHIN_DEST, FDIV_JSLOW_DEST,
  FDIV_FLAGS_JSLOW_DEST. `codegen_backend_wasm.h` defines `CODEGEN_BACKEND_HAS_FCOM_SIGNED_ZERO`
  and `_FCOM_CHKCOP` (FCOMPP compiles on a 287XL+; with CHKCOP defined the frontend emits
  FCOM_CHKCOP, so FCOM_SIGNED_ZERO is implemented but not generated). The frontend's arm64/x86-64
  only paths now include `__wasm32__`: FLDCW (`codegen_ops_fpu_misc.c`), the FIST range guard
  with FCMP_JWITHIN_DEST (`codegen.c`), the in-block FDIV fast path (`codegen_ops_fpu_arith.c`).
- Arithmetic is plain f64 wasm arithmetic, the same instructions the interpreter compiled to
  wasm uses, so results (NaN payloads too) are the interpreter's. Operand order matters for NaN
  propagation: `a op b` with a = src_reg_a, as the interpreter's `x87_add_sd(a, b)`.
- **Rounding.** wasm arithmetic rounds to nearest only. The frontend compiles ADD/SUB/MUL/DIV,
  FSQRT and FST m32 only under RC nearest (`codegen_fpu_rc_nearest`); other RC → interpreter.
  FIST/FISTP compile under any RC: `codegen_set_rounding_mode` and FP_CONTROL_SET keep the raw RC
  (0 nearest, 1 down, 2 up, 3 chop) in `cpu_state.new_fp_control`, and MOV_INT_DOUBLE(_64)
  select f64.nearest (ties to even, = `x87_fround_rc`) / floor / ceil / trunc from it at run time.
  Note the wasm *interpreter* cannot honour RC either where it uses `fesetround()` (FADD with a
  memory operand, ...): a no-op in wasm, so under RC down/up/chop it rounds to nearest where
  native rounds as asked. The JIT inherits that (those instructions are interpreted).
- **Conversions.** double → int uses the saturating truncations (`0xfc` prefix,
  `i32/i64.trunc_sat_f64_s`, never trap) plus explicit checks that give the integer indefinite
  (0x8000 / 0x80000000 / 0x8000000000000000) for NaN or out of range, as `x87_fround16/32` and
  `x87_fround`; the frontend also hands values at/past the bounds to the interpreter first
  (FCMP_JWITHIN_DEST). MOV_INT_DOUBLE_64 returns the FILD m64 integer (ST_i64) as is when the tag
  has TAG_UINT64. MOV_DOUBLE_INT of a Q source is `f64.convert_i64_s` (nearest).
- **FDIV fast path** follows `x87_divide_fast` without FMA: the exact remainder by Dekker's
  product, written in the C version's order (only the two f64 scratch locals: qh/bh in
  FT0/FT1, ql/bl/p recomputed). Precision 64 still goes to `x87_dyn_fdiv`.
- Memory: aligned fast path through readlookup2/writelookup2 as the integer handlers (own copy of
  the address/condition code, the mem file's helpers are static); slow path readmemll/readmemql/
  writememll/writememql. `wasm_fpu_call()` makes a call_indirect that keeps i64 parameters/results
  (`wasm_call_c` wraps an i64 result).
- Test: `pc-emulation/vm/tools/jit-tests/fpu/` (README): a bare-metal x87 floppy test,
  `compare.sh` runs it on native/wasm interpreters and the JIT and compares. Not covered there:
  unmasked exceptions (#MF/FERR paths, FDIV_FLAGS' unmasked-PE exit), stack faults, page-crossing
  or faulting FPU memory accesses.

## MMX handlers (`codegen_backend_wasm_uops_mmx.c`)

- **Values.** An MMX register (and `IREG_temp*_Q`) is an f64 local holding the 64-bit pattern;
  nothing converts it (`MOV`, `MOV_IMM`, `MOVZX`, `MOV_REG_PTR` of Q size are in `_int.c`).
- **SIMD.** Packed ops use wasm SIMD (`-msimd128`; `wasm_simd(op)` emits prefix `0xfd` + LEB op):
  `f64x2.splat` of the local, the i8x16/i16x8/i32x4 op, `f64x2.extract_lane 0` back. These are
  all bit exact (no NaN canonicalisation). The high lane is a don't-care, so there is no v128
  local; an op that wants a second, irrelevant v128 gets another splat. Packs narrow `[a, b]`
  (`f64x2.replace_lane 1`); unpacks are `i8x16.shuffle`s; PMULHW is extmul + `shr_s 16` +
  narrow; PMADDWD is `i32x4.dot_i16x8_s` (wraps like x86 for two 0x8000 pairs); PACKUSWB is
  `i8x16.narrow_i16x8_u` (signed in, unsigned saturation, as x86).
- **Shifts.** SIMD shift counts are taken mod the lane width, x86 saturates them: immediate
  counts past the width are resolved at compile time (0, or width-1 for PSRA*); PSLLQ/PSRLQ are
  scalar i64. Shifts by register/memory have no uop (the frontend interprets them in the block).
- **Hooks in other files** (one line each): Q-sized AND/OR/XOR go from `wasm_binop()` (`_int.c`)
  to `wasm_mmx_logic()`; Q-sized `MEM_LOAD_ABS/REG` and `MEM_STORE_REG` from `_mem.c` to
  `wasm_mmx_mem_load_q/_store_q()`, which use `_mem.c`'s `wasm_mem_addr()`/`wasm_mem_fast_cond()`:
  inline `f64.load/store` for an 8-byte aligned access, else `readmemql`/`writememql` through a
  `call_indirect` emitted in the MMX file (`wasm_call_c()` does not pass i64 values).
- **MMX_ENTER** follows the x86-64 backend, since the wasm frontend uses the non-ARM
  `uop_MMX_ENTER` (pending-x87 check as separate uops before it): CR0.EM/TS →
  `codegen_mmx_unavailable()` and exit, charging `imm_data2` cycles on that path only; else all
  tags 0x01, TOP 0, ismmx 1. The interpreter's `MMX_SETEXP` (exponent word, softfloat only) is
  not done, as in the native backends.
- **3DNow!** uops have no handler (the target P54C/P55C has none): their blocks are interpreted.
  The interpreter does them as C float ops, so PFADD/PFSUB/PFMUL/PFCMP* would map to f32x4 ops;
  PF2ID/PF2IW (wasm C casts give 0x80000000 out of range), PFMIN/MAX, PFRCP/PFRSQRT need care.
  Testing needs a K6-2 board config with its own saved CMOS (see the MMX test README).
- **Test:** `pc-emulation/vm/tools/jit-tests/mmx/run.sh` (bare-metal floppy on a P55C VM; native
  interpreter, wasm interpreter and JIT screens must be identical; README there).

## Verification

- `bench-86box.sh wasm-node-jit 60` must complete and reach the same screens as the interpreter
  build (compare `--bench-shots` PPM frames; the interpreter build reaches a Windows "display
  adapter" dialog at about 20 emulated seconds and sits on the desktop after).
- Report speed as overall / busy / last10 from the bench script, against the interpreter build
  measured in the same session.

## File ownership (to keep parallel work from colliding)

| File | Contents |
|---|---|
| `codegen_backend_wasm.h`, `_defs.h` | constants, register model, feature defines |
| `codegen_backend_wasm_uops.h` | handler contract, shared helpers, cross-file prototypes |
| `codegen_backend_wasm.c` | init, prologue/epilogue, block finish, JS glue, slots, stats |
| `codegen_backend_wasm_ops.c/.h` | bytecode emitter primitives |
| `codegen_backend_wasm_uops.c` | `uop_handlers[]` table, control-flow/call/exit uops |
| `codegen_backend_wasm_uops_int.c` | integer arithmetic, logic, shifts, moves, flags helpers |
| `codegen_backend_wasm_uops_mem.c` | memory load/store, segment/limit checks, stack uops |
| `codegen_backend_wasm_uops_fpu.c` | x87 uops |
| `codegen_backend_wasm_uops_mmx.c` | MMX / 3DNow uops |

## Status

- Built: skeleton, emitter, block lifecycle, slots, JS glue, fallback, stats/knobs; handlers for
  calls/control/exits/barriers, integer moves/arith/logic/shifts (L/W/B/BH), memory loads/stores
  (byte/word/long) and the route checks. Generic edits, all guarded: `codegen_backend.h`,
  `codegen_ir.c` (IR check hook), `codegen_allocator.c/.h` (wasm sizes, slot clear/free),
  `386_dynarec.c` (dispatcher branch), `wasm_main.c` (stats), top-level and codegen CMake.
- x87 uops: all implemented (section above), verified with the x87 floppy test (JIT ==
  wasm interpreter). MMX uops: all implemented (section above), verified with the MMX floppy
  test (native interpreter == wasm interpreter == JIT, all MMX blocks compiled; a deliberately
  broken handler shows up in it). Not started (unless noted elsewhere): 3DNow! uops, the remaining `CODEGEN_BACKEND_HAS_*`
  features, Q-sized integer/memory operations (go to `wasm_uop_unsupported`).
- Measured (2026-11-16, 60 s, same session): interpreter `wasm-node` 78% / 77% / 77%
  (overall / busy / last10), `wasm-node-jit` 129% / 152% / 153%. Every block in that run compiled
  (42729 blocks, 0 left to the interpreter: no FPU/MMX uop appeared in this workload), compile
  time 1.5 s (~3% of wall), ~29 us per module compile+instantiate, avg module 1.2 KB, ~14k table
  slots live. Frames identical to the interpreter's at every 5 s step except 15 s (boot logo
  animation), where the JIT frame equals the native interpreter's and the wasm interpreter's
  differs from both.

## Performance (2026-11-16, throughput work)

- Profile (V8 `--cpu-prof` on a `--profiling-funcs` build, Win95 boot, 60 s, before): JIT blocks
  29%, dispatcher `exec386_dynarec` self 28%, `emscripten_futex_wait` 18% (nearly all from
  `ide_async_read_finish`), `opREP_MOVSL` 3.5%, module compile 2-3.5%, flag helpers 2.5%, memory
  slow paths 2%.
- **IDE reads synchronous under Emscripten** (`src/disk/hdc_ide.c`, `ide_async_read_init`
  returns early). The async read worker's file syscalls are proxied (NODERAWFS) to the main
  thread, which is the CPU thread, so nothing overlapped and every read paid thread round trips.
  Biggest win: the disk-bound boot segment 11-15 s went from 33% to 115% speed.
- Block linking, INT_UOPS, MOV_IMM, LAZY_WRITEBACK: each frame-exact and speed-neutral (within
  noise). The link function's self time replaced roughly the dispatcher time it removed.
- **Why dispatch cost does not shrink: one module per block.** A microbenchmark of chained
  calls between functions each in its own module: 3.3 ns/hop with 1 module, 36 ns with 256,
  209 ns with 2048, 512 ns with 8192. The same 2048 functions in one module: 18 ns/hop; in
  modules of 2/8/32/128/512 functions: 165/86/48/21/17 ns. Crossing between separately
  instantiated modules (scattered code and instance data) dominates, not instruction count.
  Next lever: put many blocks in one module (batch compiles, or periodically recompile the hot
  block set into one module).
- Not worth it / not possible: dedupe identical modules (1% duplicates); a misaligned-access fast
  path (misaligned accesses charge cycles). node-only V8 flags: `--no-liftoff` +10-20% in the
  busy phase but much slower boot; `--wasm-tiering-budget` lower about +3%; neither is
  controllable in a browser.

## Performance, round 2 (2026-11-16: worst case and batch modules)

Measuring: the host was loaded by other processes (load average 20-36), so wall-clock numbers
move by ±30% between runs. Comparisons below are **paired runs** (two benches at the same time,
`speed2/pair.sh` in the session scratchpad) and, where noted, **CPU-time speed** (emulated
seconds per second of process CPU time, from `WASM_JIT_SECOND`), which moves less under load.

- **What the slow seconds are: compile bursts, not disk.** At 14 s and 18-22 s of the boot
  Windows loads drivers: about 9,800 new blocks compiled in second 20, against 0-30 a second when
  booted. Profile of that second (`--cpu-prof`, sliced by emulated second): about 40% compile
  (`new WebAssembly.Module` 9%, V8's lazy Liftoff compile on a block's first call 13%, which the
  profile charges to the dispatcher (`--no-wasm-lazy-compilation` moves it into `Module`),
  `Instance` 1.5%, GC 3%, emit 3%), blocks + links 45%, IDE/disk about 1%. Not the cause:
  invalidation (500 dirty-page flushes in that second), REP in the interpreter, video.
  The 16k block pool also evicts during 17-22 s, but a 64k pool did not change the slow
  second (the new code is new) and costs +300-700 MB RSS (V8 memory of ~15 KB per live module),
  so BLOCK_SIZE stays 0x4000.
- **Compile threshold** (`386_dynarec.c`, `codeblock_t::wasm_visits`): a recorded block is
  interpreted until it has been visited 8 more times, then compiled; a block recompiled after a
  code change compiles at once (its count is past). Halves the blocks compiled (42.7k -> 22k).
- **Batch modules** (`codegen_backend_wasm.c`, `wasm_batch_*`): a finished block's function body
  goes on a pending list (the block is interpreted meanwhile, slot 0); the list becomes one module
  of up to 256 functions when full or 8 dispatcher calls (CPU quanta, about 8 ms) after its first
  entry. Function c is exported as c in base 36 and put in its block's own table slot, so link
  slots and the dispatcher are unchanged. The type section is now one global numbering carried
  by every module, so a body moves between modules unchanged. Freeing a pending block's mem
  block drops its entry (second word of the mem block = list index + 1); freeing a batched
  block releases its slot as before, and a batch module lives while any of its slots does
  (memory bound: at most BLOCK_SIZE live slots, each pinning at most one batch module; measured
  RSS went down, 869 -> 575 MB). Batches average 25-35 blocks on the boot (age-bound).
- **REP MOVSD fast path** (`x86_ops_rep_dyn.h`, wasm only): aligned 32-bit-address forward runs
  inside both pages and segments copy as plain loads/stores, element by element with the loop's
  cycle/SMI checks. Windows 95 idle copies ~7M dwords/s, half aligned; about 3% (within noise).
  Misaligned elements keep the element loop (it walks the page tables per access, with A/D side
  effects).
- **Result, Node (paired, same load):** before / after (threshold 8 + batch 256/8):
  CPU-time speed overall 128% / 160%, boot 1-22 s 138% / 200%, busy 122% / 144%, worst second
  40% / 77% (wall: 43% / 74%). Unpaired best runs after: 184-190% overall, 163% busy, worst
  second 85% (wall).
  **Browser (headless Chromium, unpaced `--bench 60`, same session):** before 144% overall /
  146% busy / worst second 38% (20 s), after 201% / 183% / 82%. Paced (page speed polled each
  second): 100% throughout except one second at 71% (20 s); before, 58-79% for a few seconds.
- **Busy-phase profile after:** JIT blocks 38-46%, `codegen_wasm_link` 22-28%, REP MOVSD 6%,
  dispatcher 4%. About 13M linked hops a second at ~15 ns of link function plus ~18 ns of block
  each: blocks are short (~12 cycles), so the per-hop checks are the next cost.
- Correctness: frames equal the wasm interpreter's at every 5 s step (15 s: the logo's bottom
  strip, as before); `jit-tests/fpu/compare.sh` and `jit-tests/mmx/run.sh 14` pass.
- **Next lever:** the per-hop cost. Options: a copy of the link checks inside each batch module
  (direct call, no cross-instance call), regrouping hot linked blocks into the same batch, or
  fewer checks per hop (an epoch for the target-validity loads). Also Liftoff: hot blocks run in
  Liftoff until tier-up (`--no-liftoff` was +10-20% busy in Node; no browser control).


## Performance, round 3 (2026-11-16: the per-hop cost; nothing kept)

Same method as round 2 (concurrent runs of the variants, CPU-time speed from `WASM_JIT_SECOND`;
scripts `speed3/{multi,pair,run}.sh` in the session scratchpad). Spread between identical runs
is about ±5%, so anything under ~5% cannot be seen. Every experiment below was within that
and was taken out again; the source is back to the start (rebuilt binary byte-identical).

- **Where a hop's time goes** (busy phase, 13.5M hops per emulated second, ~630 ms CPU per
  emulated second, so ~46 ns per hop in all): blocks 37% (~17 ns), link checks 23-30%
  (~11 ns), REP MOVSD 5.5%, dispatcher 4%, `codegen_link_patch` 1.5%, flag helpers ~3%.
- **Link checks inside each batch module** (built, measured, dropped). A helper function 0 in
  every module (blocks at 1..n, a `name` section so profiles show it) made the whole hit path of
  `codegen_wasm_link()` (get_phys cache case) with constant addresses, and called the C function
  only for the rest. Two shapes: the exit tail-calls the helper and the helper tail-calls the
  target (`return_call 0`), or the exit calls it and tail-calls the index itself (one indirect
  site per exit, as now). Both neutral to slightly worse (CPU busy 148-149% against 154% for the
  base in the same run). The profile still put 23% in the helper: crossing into the main
  module was not the cost. Likely reasons: each module's helper starts in Liftoff and tiers up
  on its own (hundreds of copies), and in the tail-call shape one indirect site per module
  serves every exit.
- **Upper bound for fewer checks** (measurement only, unsafe): with the helper, dropping the
  paging/get_phys/status/hash/mem_exec/flags/dirty checks gave about +9% CPU busy in one run
  (151% -> 165%). Dropping the event checks as well changed the guest's path (key misses fell
  from 29M to 0.8M), so that run tells nothing. So an epoch scheme that removes all
  block-validity loads is worth at most about 9%, and it needs a hook on every writer of
  cr0, readlookup2, cpu_cur_status, npxc, `_mem_exec`, `codeblock_hash` and the dirty masks.
- **Link sets for wasm** (built, measured, dropped). `CODEGEN_BACKEND_HAS_LINK_SETS` with the
  lookup in `codegen_wasm_link()` (on a key miss, swap in the slot's matching previous record,
  as the native routines do). It worked: key misses went from 29.7M to 0.4M per 60 s run (29.3M
  found in a set), hits from 90.7% to 94.2% of compiled runs. Speed unchanged (CPU busy 165%
  vs 164%). About 500k dispatcher round trips a second cost under 5%.
- **Conclusion:** the per-hop cost is the transfer itself (an indirect tail call into another
  instance's code) and block entry/exit (each block loads the guest registers it uses from
  cpu_state and stores them back). Load trimming in the checks will not shrink it by much.
- **Next lever:** fewer hops, not cheaper ones. Blocks average ~12 guest cycles. Options:
  (a) a hot-trace tier that recompiles a hot loop of linked blocks (from slot hit counts) into
  one function with a `loop` + `br_table` (or straight-line code when the successor is
  fixed), keeping guest registers in locals across the in-function hops and making the
  between-block checks only at the loop back-edge (cycles/events) with the validity checks
  hoisted to entry. The checks taken out of the in-function hops are the risk, and it needs
  the invalidation rules above; (b) let the frontend go on past unconditional direct `JMP`s
  and `CALL`s within a page (longer blocks, fewer hops) if the generic code allows it. The
  `--no-liftoff` result from round 1 (+10-20% busy, Node only) says Liftoff time on new
  modules is also a real share, so (a) would win twice by giving hot code one big function.
