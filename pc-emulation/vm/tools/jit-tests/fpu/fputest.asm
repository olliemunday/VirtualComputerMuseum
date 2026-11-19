; Bare-metal x87 test for the 86Box dynarec (wasm JIT FPU handlers).
;
; A 1.44 MB floppy image: the boot sector loads the rest of this file to
; 0x7e00, enters 32-bit flat protected mode and runs each class of x87
; operation in hot loops over a table of operands (normal values, zeros of
; both signs, infinities, NaNs, denormals, large values, x87 corner images),
; for twelve control words (precision 24/53/64 x the four rounding modes).
; Every result (stored as a double/integer) and every status word is folded
; into two checksums per class, printed on the text screen:
;     <CLASS> <value checksum> <status checksum>
; and stored as a table at RESULTS (0x110000). Comparing the screen between
; builds (interpreter, JIT, native) tests the compiled x87 code.
;
; nasm -f bin -o fputest.img fputest.asm

        cpu     586
        org     0x7c00

SCRATCH equ     0x100000        ; written data: away from the code pages
TMP     equ     SCRATCH         ; 8 bytes
CWSAVE  equ     SCRATCH + 0x10
CWTMP   equ     SCRATCH + 0x14
RESULTS equ     0x110000
STACKTOP equ    0x90000
%define NCLASS 12              ; classes below (CLASS 0 .. 11)
TMP16   equ     0xe000          ; class A16's scratch: below 64K, its own page

; ---------------------------------------------------------------- boot ----
        bits    16
        jmp     short boot
        nop
        ; a 1.44 MB FAT12 BPB, so the image reads as a standard floppy
        db      "FPUTEST "
        dw      512                     ; bytes per sector
        db      1                       ; sectors per cluster
        dw      1                       ; reserved sectors
        db      2                       ; FATs
        dw      224                     ; root entries
        dw      2880                    ; total sectors
        db      0xf0                    ; media
        dw      9                       ; sectors per FAT
        dw      18                      ; sectors per track
        dw      2                       ; heads
        dd      0                       ; hidden sectors
        dd      0                       ; total sectors (32-bit)
        db      0, 0, 0x29
        dd      0x12345678
        db      "FPUTEST    "
        db      "FAT12   "
boot:
        cli
        xor     ax, ax
        mov     ds, ax
        mov     ss, ax
        mov     sp, 0x7c00
        mov     [bootdrv], dl
        mov     ax, 0x0e42              ; 'B'
        xor     bx, bx
        int     0x10
        mov     ax, 0x07e0              ; ES:BX = next destination
        mov     es, ax
        mov     word [lba], 1
.load:
        mov     ax, [lba]
        cmp     ax, NSECT + 1
        jae     .loaded
        ; LBA -> CHS for 18 sectors, 2 heads
        xor     dx, dx
        mov     cx, 18
        div     cx                      ; ax = track*2+head, dx = sector-1
        mov     cl, dl
        inc     cl
        xor     dx, dx
        mov     bx, 2
        div     bx                      ; ax = cylinder, dx = head
        mov     ch, al
        mov     dh, dl
        mov     dl, [bootdrv]
        xor     bx, bx
        mov     si, 5                   ; retries
.retry:
        mov     ax, 0x0201
        int     0x13
        jnc     .ok
        xor     ax, ax
        int     0x13
        dec     si
        jnz     .retry
        jmp     $
.ok:
        mov     ax, es
        add     ax, 0x20
        mov     es, ax
        inc     word [lba]
        jmp     .load
.loaded:
        mov     ax, 0x0e4c              ; 'L'
        xor     bx, bx
        int     0x10
%ifdef STOP_AFTER_LOAD
        jmp     $
%endif
        in      al, 0x92                ; fast A20
        or      al, 2
        and     al, 0xfe
        out     0x92, al
        cli                             ; int 13h may return with IF set
        lgdt    [gdtr]
        mov     eax, cr0
        or      al, 1
        and     al, 0xf3                ; EM = TS = 0
        or      al, 0x22                ; MP, NE
        mov     cr0, eax
        jmp     0x08:pm_entry

bootdrv: db     0
lba:    dw      0
        align   8
gdt:    dq      0
        dq      0x00cf9a000000ffff      ; 0x08 code32 flat
        dq      0x00cf92000000ffff      ; 0x10 data32 flat
        dq      0x00009a000000ffff      ; 0x18 code16, base 0 (class A16)
gdtr:   dw      gdtr - gdt - 1
        dd      gdt

        times   510 - ($ - $$) db 0
        dw      0xaa55

; ---------------------------------------------------------------- main ----
        bits    32
pm_entry:
        mov     ax, 0x10
        mov     ds, ax
        mov     es, ax
        mov     ss, ax
        mov     fs, ax
        mov     gs, ax
        mov     esp, STACKTOP
        call    cls
        mov     esi, msg_title
        call    puts
        call    newline
%ifdef STOP_AFTER_TITLE
        jmp     $
%endif

        mov     dword [passno], 0
pass_loop:
        mov     dword [classno], 0
        mov     dword [line], 1
        mov     dword [col], 0
%assign c 0
%rep NCLASS
        call    run_class_%[c]
%assign c c+1
%endrep
        inc     dword [passno]
        cmp     dword [passno], NPASS
        jb      pass_loop

        call    newline
        mov     esi, msg_done
        call    puts
.halt:
        cli
        hlt
        jmp     .halt

; Each class: ebx/ebp = seed, for each control word: fninit, fldcw, body.
; Result line printed and stored. Pass 2 also checks pass 1's numbers.
%macro CLASS 2 ; number, name string
run_class_%1:
        mov     ebx, 0x12345678 + %1
        mov     ebp, 0x9abcdef0 + %1
        xor     ecx, ecx
%%cw:
        push    ecx
        fninit
        fldcw   [cwlist + ecx*2]
        call    body_%1
        pop     ecx
        inc     ecx
        cmp     ecx, NCW
        jb      %%cw
        mov     edx, %1
        mov     esi, %%name
        jmp     report
%%name: db      %2, 0
%endmacro

; edx = class, esi = name, ebx/ebp = checksums
report:
        mov     edi, edx
        shl     edi, 4
        add     edi, RESULTS
        cmp     dword [passno], 0
        je      .first
        mov     al, ' '
        cmp     [edi], ebx
        jne     .bad
        cmp     [edi + 4], ebp
        je      .same
.bad:
        mov     al, '!'                 ; pass 1 and pass 2 disagree
.same:
        mov     [edi + 8], al
        jmp     .print
.first:
        mov     [edi], ebx
        mov     [edi + 4], ebp
        mov     byte [edi + 8], ' '
.print:
        push    edi
        call    puts
        mov     al, ' '
        call    putc
        mov     eax, ebx
        call    puthex
        mov     al, ' '
        call    putc
        mov     eax, ebp
        call    puthex
        pop     edi
        mov     al, [edi + 8]
        call    putc
        call    newline
        ret

; Fold the 8 bytes at TMP into ebx
%macro FOLD64 0
        mov     eax, [TMP]
        mov     edx, [TMP + 4]
        xor     ebx, eax
        rol     ebx, 5
        add     ebx, edx
        rol     ebx, 11
%endmacro
; Fold eax into ebx
%macro FOLDA 0
        xor     ebx, eax
        rol     ebx, 7
        add     ebx, 0x3c6ef372
%endmacro
; Fold the status word into ebp, and clear the exception flags
%macro FOLDSW 0
        fnstsw  ax
        movzx   eax, ax
        xor     ebp, eax
        rol     ebp, 9
        add     ebp, 0x6a09e667
        fnclex
%endmacro
; st(0) -> double at TMP -> ebx (pops)
%macro POPFOLD 0
        fstp    qword [TMP]
        FOLD64
%endmacro

; Operand x = vals[esi], y = vals[edi], sy = svals[edi] (single)
%define X       qword [vals + esi*8]
%define Y       qword [vals + edi*8]
%define SY      dword [svals + edi*4]
%define SX      dword [svals + esi*4]

; for esi, edi over the operands: the body macro
%macro PAIRS 1
        xor     esi, esi
%%li:
        xor     edi, edi
%%lj:
        %1
        inc     edi
        cmp     edi, NVAL
        jb      %%lj
        inc     esi
        cmp     esi, NVAL
        jb      %%li
        ret
%endmacro
%macro SINGLES 1
        xor     esi, esi
%%li:
        %1
        inc     esi
        cmp     esi, NVAL
        jb      %%li
        ret
%endmacro

; ------------------------------------------------------------- classes ----
; 0 LDST64: double load/store round trip, register moves
%macro B_LDST64 0
        fld     X
        fld     st0
        fstp    qword [TMP]
        FOLD64
        fst     qword [TMP]
        FOLD64
        POPFOLD
        FOLDSW
%endmacro
body_0: SINGLES B_LDST64

; 1 LDST32: double -> single store (RC), single load
%macro B_LDST32 0
        fld     X
        fstp    dword [TMP]
        mov     eax, [TMP]
        FOLDA
        FOLDSW
        fld     dword [TMP]
        POPFOLD
        fld     SX
        fst     dword [TMP + 4]
        mov     eax, [TMP + 4]
        FOLDA
        POPFOLD
        FOLDSW
%endmacro
body_1: SINGLES B_LDST32

; 2 ADD
%macro B_ADD 0
        fld     X
        fadd    Y
        POPFOLD
        FOLDSW
        fld     X
        fadd    SY
        POPFOLD
        FOLDSW
        fld     Y
        fld     X
        fadd    st0, st1
        POPFOLD
        fadd    st0, st0
        POPFOLD
        FOLDSW
        fld     Y
        fld     X
        faddp   st1, st0
        POPFOLD
        fld     Y
        fld     X
        fadd    st1, st0
        fstp    st0
        POPFOLD
        FOLDSW
%endmacro
body_2: PAIRS B_ADD

; 3 SUB
%macro B_SUB 0
        fld     X
        fsub    Y
        POPFOLD
        fld     X
        fsubr   Y
        POPFOLD
        FOLDSW
        fld     X
        fsub    SY
        POPFOLD
        fld     X
        fsubr   SY
        POPFOLD
        FOLDSW
        fld     Y
        fld     X
        fsub    st0, st1
        POPFOLD
        fld     X
        fsubr   st0, st1
        POPFOLD
        fld     X
        fsub    st1, st0
        fstp    st0
        POPFOLD
        FOLDSW
        fld     Y
        fld     X
        fsubr   st1, st0
        fstp    st0
        POPFOLD
        fld     Y
        fld     X
        fsubp   st1, st0
        POPFOLD
        fld     Y
        fld     X
        fsubrp  st1, st0
        POPFOLD
        FOLDSW
%endmacro
body_3: PAIRS B_SUB

; 4 MUL
%macro B_MUL 0
        fld     X
        fmul    Y
        POPFOLD
        FOLDSW
        fld     X
        fmul    SY
        POPFOLD
        FOLDSW
        fld     Y
        fld     X
        fmul    st0, st1
        POPFOLD
        fld     X
        fmul    st1, st0
        fstp    st0
        POPFOLD
        FOLDSW
        fld     Y
        fld     X
        fmulp   st1, st0
        POPFOLD
        FOLDSW
%endmacro
body_4: PAIRS B_MUL

; 5 DIV (the fast path and its flags, and the software divide)
%macro B_DIV 0
        fld     X
        fdiv    Y
        POPFOLD
        FOLDSW
        fld     X
        fdivr   Y
        POPFOLD
        FOLDSW
        fld     X
        fdiv    SY
        POPFOLD
        FOLDSW
        fld     X
        fdivr   SY
        POPFOLD
        FOLDSW
        fld     Y
        fld     X
        fdiv    st0, st1
        POPFOLD
        FOLDSW
        fld     X
        fdivr   st0, st1
        POPFOLD
        FOLDSW
        fld     X
        fdiv    st1, st0
        fstp    st0
        POPFOLD
        FOLDSW
        fld     Y
        fld     X
        fdivr   st1, st0
        fstp    st0
        POPFOLD
        FOLDSW
        fld     Y
        fld     X
        fdivp   st1, st0
        POPFOLD
        FOLDSW
        fld     Y
        fld     X
        fdivrp  st1, st0
        POPFOLD
        FOLDSW
%endmacro
body_5: PAIRS B_DIV

; 6 COM: compares, status words only
%macro B_COM 0
        fld     Y
        fld     X
        fcom    st1
        FOLDSW
        fcom    Y
        FOLDSW
        fcom    SY
        FOLDSW
        fcomp   st1
        FOLDSW
        fld     X
        fcompp
        FOLDSW
        fld     Y
        fld     X
        fcomp   Y
        FOLDSW
        fld     X
        fucom   st1
        FOLDSW
        fucompp
        FOLDSW
        fld     X
        ftst
        FOLDSW
        fcomp   SY
        FOLDSW
%endmacro
body_6: PAIRS B_COM

; 7 UNARY: fabs, fchs, fsqrt, frndint, fxch/fld st(i)
%macro B_UNARY 0
        fld     X
        fabs
        POPFOLD
        fld     X
        fchs
        POPFOLD
        FOLDSW
        fld     X
        fsqrt
        POPFOLD
        FOLDSW
        fld     X
        frndint
        POPFOLD
        FOLDSW
        fld1
        fld     X
        fldz
        fxch    st1
        fst     st2
        fld     st1
        fxch    st1
        fstp    st3
        POPFOLD
        POPFOLD
        POPFOLD
        FOLDSW
%endmacro
body_7: SINGLES B_UNARY

; 8 FIST: word, dword, qword under the control word's RC
%macro B_FIST 0
        fld     X
        fist    word [TMP]
        movzx   eax, word [TMP]
        FOLDA
        FOLDSW
        fist    dword [TMP]
        mov     eax, [TMP]
        FOLDA
        FOLDSW
        fld     st0
        fistp   qword [TMP]
        FOLD64
        FOLDSW
        fld     st0
        fistp   word [TMP]
        movzx   eax, word [TMP]
        FOLDA
        fistp   dword [TMP]
        mov     eax, [TMP]
        FOLDA
        FOLDSW
%endmacro
body_8: SINGLES B_FIST

; 9 FILD: word, dword, qword, and FILD m64 / FISTP m64 (the int64 kept)
%macro B_FILD 0
        fild    word [ints + esi*8]
        POPFOLD
        fild    dword [ints + esi*8]
        POPFOLD
        fild    qword [ints + esi*8]
        POPFOLD
        FOLDSW
        fild    qword [ints + esi*8]
        fistp   qword [TMP]
        FOLD64
        fild    qword [ints + esi*8]
        fld     st0
        fistp   qword [TMP]
        FOLD64
        fadd    st0, st0
        POPFOLD
        FOLDSW
        fild    dword [ints + esi*8 + 4]
        fimul   word [ints + esi*8]
        POPFOLD
        fild    word [ints + esi*8 + 2]
        fiadd   dword [ints + esi*8]
        POPFOLD
        FOLDSW
%endmacro
body_9:
        xor     esi, esi
.l:
        B_FILD
        inc     esi
        cmp     esi, NINT
        jb      .l
        ret

; 10 FTOL: _ftol's FNSTCW/FLDCW(chop)/FISTP/FLDCW in the loop, and each RC
%macro B_FTOL 0
        fld     X
        fnstcw  [CWSAVE]
        mov     ax, [CWSAVE]
        or      ax, 0x0c00
        mov     [CWTMP], ax
        fldcw   [CWTMP]
        fistp   dword [TMP]
        fldcw   [CWSAVE]
        mov     eax, [TMP]
        FOLDA
        FOLDSW
        mov     ax, [CWSAVE]
        and     ax, 0xf3ff
        or      ax, 0x0400
        mov     [CWTMP], ax
        fldcw   [CWTMP]
        fld     X
        fistp   qword [TMP]
        FOLD64
        fld     X
        fadd    Y
        POPFOLD
        add     word [CWTMP], 0x0400
        fldcw   [CWTMP]
        fld     X
        fist    dword [TMP]
        mov     eax, [TMP]
        FOLDA
        fmul    Y
        POPFOLD
        add     word [CWTMP], 0x0400
        fldcw   [CWTMP]
        fld     X
        fistp   word [TMP]
        movzx   eax, word [TMP]
        FOLDA
        fldcw   [CWSAVE]
        FOLDSW
%endmacro
body_10:
        xor     esi, esi
.li:
        xor     edi, edi
.lj:
        B_FTOL
        add     edi, 7
        cmp     edi, NVAL
        jb      .lj
        inc     esi
        cmp     esi, NVAL
        jb      .li
        ret

CLASS   0, "LDST64"
CLASS   1, "LDST32"
CLASS   2, "ADD   "
CLASS   3, "SUB   "
CLASS   4, "MUL   "
CLASS   5, "DIV   "
CLASS   6, "COM   "
CLASS   7, "UNARY "
CLASS   8, "FIST  "
CLASS   9, "FILD  "
CLASS   10, "FTOL  "
CLASS   11, "A16   "

NPASS   equ     2

; 11 A16: 16-bit code segment, 16-bit addressing ([si/di + disp16]): the
; is_a16 address paths of the loads and stores
body_11:
        call    0x18:a16_pairs
        ret

        bits    16
%define X16     qword [vals + si]
%define Y16     qword [vals + di]
%macro FOLD16 0
        mov     eax, [TMP16]
        mov     edx, [TMP16 + 4]
        xor     ebx, eax
        rol     ebx, 5
        add     ebx, edx
        rol     ebx, 11
%endmacro
a16_pairs:
        xor     si, si
.li:
        xor     di, di
.lj:
        fld     X16
        fadd    Y16
        fst     qword [TMP16]
        FOLD16
        fdiv    Y16
        fst     qword [TMP16]
        FOLD16
        fmul    dword [svals + di]      ; (a single; di/2 is not needed: any operand)
        fst     dword [TMP16]
        fstp    qword [TMP16]
        FOLD16
        fld     X16
        fist    word [TMP16]
        fist    dword [TMP16 + 2]
        fistp   qword [TMP16]
        FOLD16
        fild    word [vals + di]
        fild    dword [vals + si]
        fcompp
        fnstsw  ax
        movzx   eax, ax
        xor     ebp, eax
        rol     ebp, 9
        fnclex
        add     di, 8
        cmp     di, NVAL * 8
        jb      .lj
        add     si, 8
        cmp     si, NVAL * 8
        jb      .li
        o32 retf
        bits    32

; ---------------------------------------------------------------- text ----
cls:
        mov     edi, 0xb8000
        mov     ecx, 80 * 25
        mov     ax, 0x0720
        rep     stosw
        mov     dword [line], 0
        mov     dword [col], 0
        ret
; al
putc:
        push    edi
        push    eax
        mov     edi, [line]
        imul    edi, 80
        add     edi, [col]
        shl     edi, 1
        add     edi, 0xb8000
        mov     ah, 0x07
        mov     [edi], ax
        inc     dword [col]
        pop     eax
        pop     edi
        ret
newline:
        mov     dword [col], 0
        inc     dword [line]
        cmp     dword [line], 25
        jb      .ok
        mov     dword [line], 24
.ok:
        ret
; esi = zero-terminated string
puts:
        lodsb
        test    al, al
        jz      .end
        call    putc
        jmp     puts
.end:
        ret
; eax as 8 hex digits
puthex:
        push    ecx
        push    edx
        mov     edx, eax
        mov     ecx, 8
.l:
        rol     edx, 4
        mov     eax, edx
        and     eax, 15
        mov     al, [hexdigits + eax]
        call    putc
        loop    .l
        pop     edx
        pop     ecx
        ret

; ---------------------------------------------------------------- data ----
; Read-only data lives with the code (nothing here is written: a write to a
; code page would invalidate its compiled blocks).
hexdigits: db   "0123456789ABCDEF"
msg_title: db   "x87 JIT test: class value-sum status-sum", 0
msg_done:  db   "DONE", 0

; The variables the text routines write are in the scratch area
line    equ     SCRATCH + 0x20
col     equ     SCRATCH + 0x24
passno  equ     SCRATCH + 0x28
classno equ     SCRATCH + 0x2c

; control words: PC 24/53/64 x RC nearest/down/up/chop, all masked
cwlist:
%ifdef NEAREST_ONLY
        dw      0x007f, 0x027f, 0x037f
NCW     equ     3
%else
        dw      0x007f, 0x047f, 0x087f, 0x0c7f
        dw      0x027f, 0x067f, 0x0a7f, 0x0e7f
        dw      0x037f, 0x077f, 0x0b7f, 0x0f7f
NCW     equ     12
%endif

        align   8
vals:
        dq      0.0
        dq      0x8000000000000000      ; -0
        dq      1.0
        dq      -1.0
        dq      0.5
        dq      -1.5
        dq      2.5
        dq      3.5
        dq      -2.5
        dq      3.141592653589793
        dq      -2.718281828459045
        dq      1.0e300
        dq      -1.0e300
        dq      1.0e-300
        dq      0x800001234abcdef0      ; -denormal
        dq      0x0000000000000001      ; smallest denormal
        dq      0x7ff0000000000000      ; +inf
        dq      0xfff0000000000000      ; -inf
        dq      0x7ff8000000000000      ; QNaN
        dq      0xfff8000000000000      ; -QNaN (indefinite)
        dq      0x7ff8000000012345      ; QNaN with payload
        dq      0x7ff0000000000001      ; SNaN
        dq      0x7fefffffffffffff      ; max
        dq      0x0010000000000000      ; min normal
        dq      123456789.75
        dq      -32768.5
        dq      32767.49
        dq      2147483647.6
        dq      -2147483648.4
        dq      9.2e18
        dq      -9.3e18
        dq      1.0e10
        dq      0.1
        dq      0x3fd5555555555555      ; 1/3
        dq      16777217.0
        dq      1.0e-40
        dq      3.4e38
        dq      1.0e39
        dq      0x3fec1a6ff866a936      ; CHKCOP images
        dq      0x3fec1a6ff866a938
        dq      -0.5
        dq      7.0
        dq      0x4330000000000001      ; 2^52 + 1
        dq      -1.0e-5
NVAL    equ     ($ - vals) / 8

svals:
        dd      0.0
        dd      0x80000000
        dd      1.0
        dd      -1.0
        dd      0.5
        dd      -1.5
        dd      2.5
        dd      3.5
        dd      -2.5
        dd      3.1415927
        dd      -2.7182817
        dd      0x7f7fffff              ; max single
        dd      0xff7fffff
        dd      0x00800000              ; min normal single
        dd      0x80012345              ; -denormal single
        dd      0x00000001
        dd      0x7f800000              ; +inf
        dd      0xff800000
        dd      0x7fc00000              ; QNaN
        dd      0xffc00000
        dd      0x7fc12345
        dd      0x7f800001              ; SNaN
        dd      1.0e30
        dd      1.0e-30
        dd      123456.75
        dd      -32768.5
        dd      32767.5
        dd      2147483648.0
        dd      -2147483648.0
        dd      9.2e18
        dd      -9.3e18
        dd      1.0e10
        dd      0.1
        dd      0.33333334
        dd      16777216.0
        dd      1.0e-40
        dd      3.4e38
        dd      7.0
        dd      0.75
        dd      -0.75
        dd      -0.5
        dd      7.0
        dd      4194304.5
        dd      -1.0e-5
        times   NVAL * 4 - ($ - svals) db 0 ; (negative: too many singles)

        align   8
; integers: each qword is read as word, dword and qword
ints:
        dq      0
        dq      1
        dq      -1
        dq      0x7fff
        dq      0xffffffffffff8000
        dq      0x7fffffff
        dq      0xffffffff80000000
        dq      0x12345678
        dq      0x7fffffffffffffff
        dq      0x8000000000000000
        dq      0x0020000000000001      ; 2^53 + 1
        dq      0x0020000000000003
        dq      0xffdfffffffffffff
        dq      0x0123456789abcdef
        dq      0xfedcba9876543210
        dq      1000000
        dq      0x40000000c0000000
        dq      0x00000000ffff0001
NINT    equ     ($ - ints) / 8

end:
NSECT   equ     (end - pm_entry + 511) / 512

        times   1474560 - ($ - $$) db 0
