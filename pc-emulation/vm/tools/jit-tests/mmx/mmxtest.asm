; Bare-metal MMX test for the 86Box dynarec (wasm JIT MMX handlers).
;
; A 1.44 MB floppy image: the boot sector loads the rest of this file to
; 0x7e00, enters 32-bit flat protected mode and runs every MMX instruction
; in hot loops (blocks are compiled on their second execution) over a table
; of operands chosen for saturation boundaries, sign bits and mixed lanes.
; Binary operations run in three forms: mm,mm / mm,m64 / mm,itself. Shifts
; by immediate run with counts 0, in range, equal to and above the element
; width; shifts by register/memory with a count table (incl. a count with
; only the high dword set). Also MOVD/MOVQ in all forms, misaligned and
; page-crossing MOVQ, a long dependent chain using all eight registers,
; the x87 tag/TOP state after MMX code and EMMS, and #NM (CR0.TS) and #UD
; (CR0.EM) raised from compiled code. Each test folds every result into a
; checksum, printed on the text screen as
;     <TEST> <checksum>
; Everything runs twice; a test whose second-pass checksum differs from
; the first gets a '!' after it. "MMX DONE <total>" ends the screen.
; Comparing the screen between builds (interpreter, JIT, native) tests the
; compiled MMX code.
;
; nasm -f bin -o mmxtest.img mmxtest.asm

        cpu     686                     ; nasm: "686" enables MMX mnemonics
        org     0x7c00

SCRATCH equ     0x100000        ; written data: away from the code pages
TMP     equ     SCRATCH         ; 8 bytes
BUF     equ     SCRATCH + 0x40  ; 32 bytes, for misaligned stores
NMCOUNT equ     SCRATCH + 0x80
UDCOUNT equ     SCRATCH + 0x84
ENV     equ     SCRATCH + 0xc0  ; 28 bytes (fnstenv)
PAGEX   equ     SCRATCH + 0x1ffd ; a quad crossing a 4 KB page boundary
RESULTS equ     0x110000
STACKTOP equ    0x90000
NPASS   equ     2

; ---------------------------------------------------------------- boot ----
        bits    16
boot:
        cli
        xor     ax, ax
        mov     ds, ax
        mov     ss, ax
        mov     sp, 0x7c00
        mov     [bootdrv], dl
        mov     ax, 0x07e0              ; ES:BX = next destination
        mov     es, ax
        mov     word [lba], 1
.load:
        mov     ax, [lba]
        cmp     ax, NSECT + 1
        jae     .loaded
        xor     dx, dx                  ; LBA -> CHS, 18 sectors, 2 heads
        mov     cx, 18
        div     cx
        mov     cl, dl
        inc     cl
        xor     dx, dx
        mov     bx, 2
        div     bx
        mov     ch, al
        mov     dh, dl
        mov     dl, [bootdrv]
        xor     bx, bx
        mov     si, 5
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
        cli                             ; INT 13h may have returned with IF set
        mov     al, 0x8f                ; NMI off
        out     0x70, al
        in      al, 0x92                ; fast A20
        or      al, 2
        and     al, 0xfe
        out     0x92, al
        lgdt    [gdtr]
        lidt    [idtr]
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
gdtr:   dw      gdtr - gdt - 1
        dd      gdt
idtr:   dw      32 * 8 - 1
        dd      idt

        times   510 - ($ - $$) db 0
        dw      0xaa55

; ---------------------------------------------------------------- main ----
        bits    32
        align   8
idt:
%assign v 0
%rep 32
%if v == 2
        dw      nmi_handler, 0x08, 0x8e00, 0
%elif v == 6
        dw      ud_handler, 0x08, 0x8e00, 0
%elif v == 7
        dw      nm_handler, 0x08, 0x8e00, 0
%else
        dw      exc_%[v], 0x08, 0x8e00, 0
%endif
%assign v v+1
%endrep

; any other exception: print its vector and stop
%assign v 0
%rep 32
exc_%[v]:
        push    v
        jmp     exc_common
%assign v v+1
%endrep
exc_common:
        mov     dword [line], 24
        mov     dword [col], 0
        mov     esi, msg_exc
        call    puts
        pop     eax
        call    puthex
        mov     al, ' '
        call    putc
        mov     eax, [esp + 4]          ; eip, or the error code
        call    puthex
.h:     cli
        hlt
        jmp     .h
nmi_handler:
        iretd

; #UD from an MMX instruction with CR0.EM: skip it (all are 3 bytes here)
ud_handler:
        inc     dword [UDCOUNT]
        add     dword [esp], 3
        iretd
; #NM from an MMX instruction with CR0.TS: clear TS, run it again
nm_handler:
        inc     dword [NMCOUNT]
        clts
        iretd

pm_entry:
        mov     ax, 0x10
        mov     ds, ax
        mov     es, ax
        mov     ss, ax
        mov     fs, ax
        mov     gs, ax
        mov     esp, STACKTOP
        fninit
        call    cls
        mov     esi, msg_title
        call    puts

        mov     dword [passno], 0
pass_loop:
        mov     dword [testno], 0
        mov     dword [line], 1
        mov     dword [col], 0
        mov     dword [total], 0
        xor     eax, eax
.next:
        call    [test_table + eax * 4]
        mov     eax, [testno]
        cmp     eax, NTESTS
        jb      .next
        inc     dword [passno]
        cmp     dword [passno], NPASS
        jb      pass_loop

        mov     dword [col], 0
        inc     dword [line]
        mov     esi, msg_done
        call    puts
        mov     eax, [total]
        call    puthex
.halt:
        cli
        hlt
        jmp     .halt

; ------------------------------------------------------------- helpers ----
%macro MIX32 1
        xor     ebx, %1
        imul    ebx, ebx, 0x01000193
        rol     ebx, 5
%endmacro
%macro MIXQ 1
        movq    [TMP], %1
        MIX32   dword [TMP]
        MIX32   dword [TMP + 4]
%endmacro

%assign NTEST 0
; TEST name: opens test number NTEST (ends with ENDTEST)
%macro TEST 1
run_test_%[NTEST]:
        mov     ebx, 0x811c9dc5 + NTEST
        jmp     %%body
%%name: db      %1, 0
%%body:
        push    %%name
%endmacro
%macro ENDTEST 0
        pop     esi
        jmp     report
%assign NTEST NTEST+1
%endmacro

; for esi, edi over all value pairs: body between PAIRS / ENDPAIRS
%macro PAIRS 0
        xor     esi, esi
%%li:
        xor     edi, edi
%%lj:
%push pairs
%$li equ %%li
%$lj equ %%lj
%endmacro
%macro ENDPAIRS 0
        add     edi, 8
        cmp     edi, NVALS * 8
        jb      %$lj
        add     esi, 8
        cmp     esi, NVALS * 8
        jb      %$li
%pop
%endmacro

; Binary operation: mm,mm with different registers, mm,m64, mm,itself
%macro BIN 1
%defstr %%nm %1
        TEST    %%nm
        PAIRS
        movq    mm0, [vals + esi]
        movq    mm1, [vals + edi]
        %1      mm0, mm1
        movq    mm2, [vals + esi]
        %1      mm2, [vals + edi]
        movq    mm7, [vals + edi]
        %1      mm7, mm7
        movq    mm5, [vals + edi]
        movq    mm3, [vals + esi]
        %1      mm5, mm3
        MIXQ    mm0
        MIXQ    mm2
        MIXQ    mm7
        MIXQ    mm5
        ENDPAIRS
        ENDTEST
%endmacro

; Shift by immediate, each count applied to a fresh copy
%macro SHI 1
%defstr %%nm %1
%strcat %%nm2 %%nm "i"
        TEST    %%nm2
        xor     esi, esi
%%l:
%assign k 0
%rep NCOUNTS
        movq    mm0, [vals + esi]
        %1      mm0, counts_%[k]
        MIXQ    mm0
%assign k k+1
%endrep
        movq    mm4, [vals + esi]
        %1      mm4, 5
        %1      mm4, 2
        MIXQ    mm4
        add     esi, 8
        cmp     esi, NVALS * 8
        jb      %%l
        ENDTEST
%endmacro

; Shift by a register and by a memory count
%macro SHR_ 1
%defstr %%nm %1
%strcat %%nm2 %%nm "r"
        TEST    %%nm2
        xor     esi, esi
%%li:
        xor     edi, edi
%%lj:
        movq    mm0, [vals + esi]
        movq    mm1, [shcounts + edi]
        %1      mm0, mm1
        movq    mm2, [vals + esi]
        %1      mm2, [shcounts + edi]
        MIXQ    mm0
        MIXQ    mm2
        add     edi, 8
        cmp     edi, NSHC * 8
        jb      %%lj
        add     esi, 8
        cmp     esi, NVALS * 8
        jb      %%li
        ENDTEST
%endmacro

; ---------------------------------------------------------------- tests ----
%assign NCOUNTS 0
%macro COUNT 1
%xdefine counts_%[NCOUNTS] %1
%assign NCOUNTS NCOUNTS+1
%endmacro
        COUNT   0
        COUNT   1
        COUNT   3
        COUNT   7
        COUNT   8
        COUNT   15
        COUNT   16
        COUNT   17
        COUNT   31
        COUNT   32
        COUNT   33
        COUNT   63
        COUNT   64
        COUNT   65
        COUNT   128
        COUNT   255

        BIN     paddb
        BIN     paddw
        BIN     paddd
        BIN     paddsb
        BIN     paddsw
        BIN     paddusb
        BIN     paddusw
        BIN     psubb
        BIN     psubw
        BIN     psubd
        BIN     psubsb
        BIN     psubsw
        BIN     psubusb
        BIN     psubusw
        BIN     pcmpeqb
        BIN     pcmpeqw
        BIN     pcmpeqd
        BIN     pcmpgtb
        BIN     pcmpgtw
        BIN     pcmpgtd
        BIN     packsswb
        BIN     packssdw
        BIN     packuswb
        BIN     punpcklbw
        BIN     punpcklwd
        BIN     punpckldq
        BIN     punpckhbw
        BIN     punpckhwd
        BIN     punpckhdq
        BIN     pmullw
        BIN     pmulhw
        BIN     pmaddwd
        BIN     pand
        BIN     pandn
        BIN     por
        BIN     pxor

        SHI     psllw
        SHI     pslld
        SHI     psllq
        SHI     psraw
        SHI     psrad
        SHI     psrlw
        SHI     psrld
        SHI     psrlq

        SHR_    psllw
        SHR_    pslld
        SHR_    psllq
        SHR_    psraw
        SHR_    psrad
        SHR_    psrlw
        SHR_    psrld
        SHR_    psrlq

; MOVD in all forms (loads zero the high dword, stores take the low one)
        TEST    "movd"
        xor     esi, esi
.movd_l:
        mov     eax, [vals + esi + 4]
        movd    mm0, eax
        MIXQ    mm0
        movq    mm1, [vals + esi]
        movd    mm1, [vals + esi + 4]
        MIXQ    mm1
        movq    mm2, [vals + esi]
        movd    ecx, mm2
        MIX32   ecx
        movd    [BUF], mm2
        MIX32   dword [BUF]
        movq    mm3, [vals + esi]
        paddb   mm3, mm3
        movd    edx, mm3
        movd    mm6, edx
        punpckldq mm6, mm3
        MIXQ    mm6
        add     esi, 8
        cmp     esi, NVALS * 8
        jb      .movd_l
        ENDTEST

; MOVQ register forms (both encodings), loads/stores at every alignment and
; across a page
        TEST    "movq"
        xor     esi, esi
.movq_l:
        movq    mm0, [vals + esi]
        movq    mm4, mm0                ; 0F 6F
        db      0x0f, 0x7f, 0xc5        ; movq mm5, mm0 (0F 7F)
        paddw   mm4, mm5
        MIXQ    mm4
%assign k 0
%rep 8
        movq    mm1, [vals + esi + k]
        MIXQ    mm1
        movq    [BUF + k], mm0
        MIX32   dword [BUF + k]
        MIX32   dword [BUF + k + 4]
        movq    mm2, [BUF + k]
        MIXQ    mm2
%assign k k+1
%endrep
        movq    [PAGEX], mm0
        movq    mm3, [PAGEX]
        paddb   mm3, [PAGEX - 3]
        MIXQ    mm3
        add     esi, 8
        cmp     esi, NVALS * 8
        jb      .movq_l
        ENDTEST

; A dependent chain through all eight registers in one block
        TEST    "chain"
        PAIRS
        movq    mm0, [vals + esi]
        movq    mm1, [vals + edi]
        movq    mm4, mm0
        paddsw  mm4, mm1
        psubusb mm4, mm0
        pmulhw  mm4, mm1
        movq    mm5, mm4
        packsswb mm5, mm0
        punpckhbw mm5, mm1
        psraw   mm5, 3
        pcmpgtw mm5, mm4
        pand    mm5, mm1
        movq    mm2, mm5
        pmaddwd mm4, mm5
        psllq   mm4, 7
        pxor    mm4, mm2
        movq    mm6, mm4
        psrld   mm6, 5
        pandn   mm6, mm0
        por     mm6, mm4
        movq    mm7, mm6
        punpckldq mm7, mm6
        paddd   mm7, mm1
        movq    mm3, mm7
        packuswb mm3, mm5
        pmullw  mm3, mm0
        psubsb  mm3, mm1
        punpcklwd mm3, mm2
        pcmpeqb mm2, mm3
        paddusw mm2, mm6
        MIXQ    mm2
        MIXQ    mm3
        MIXQ    mm4
        MIXQ    mm5
        MIXQ    mm6
        MIXQ    mm7
        ENDPAIRS
        ENDTEST

; x87 state after MMX code (tags all valid, TOP 0) and after EMMS
        TEST    "fpustate"
        mov     ecx, 16
.fpus_l:
        fninit
        fld1
        fldpi
        movq    mm0, [vals + ecx * 8]
        paddb   mm0, [vals + ecx * 8 + 8]
        fnstenv [ENV]
        MIX32   dword [ENV + 4]         ; status word (TOP)
        MIX32   dword [ENV + 8]         ; tag word
        MIXQ    mm0
        emms
        fnstenv [ENV]
        MIX32   dword [ENV + 4]
        MIX32   dword [ENV + 8]
        dec     ecx
        jnz     .fpus_l
        fninit
        ENDTEST

; #NM: CR0.TS set before an MMX instruction, the handler clears it
        TEST    "nm"
        mov     dword [NMCOUNT], 0
        mov     ecx, 16
.nm_l:
        mov     eax, cr0
        or      al, 8
        mov     cr0, eax
        movq    mm0, [vals + ecx * 8]
        paddw   mm0, [vals + ecx * 8 + 8]
        MIXQ    mm0
        dec     ecx
        jnz     .nm_l
        MIX32   dword [NMCOUNT]
        ENDTEST

; #UD: CR0.EM set, the handler skips the (3-byte) instruction
        TEST    "ud"
        mov     dword [UDCOUNT], 0
        mov     ecx, 16
.ud_l:
        movq    mm0, [vals + ecx * 8]
        movq    mm1, [vals + ecx * 8 + 8]
        mov     eax, cr0
        or      al, 4
        mov     cr0, eax
        paddb   mm0, mm1                ; skipped
        psubw   mm0, mm1                ; skipped
        mov     eax, cr0
        and     al, 0xfb
        mov     cr0, eax
        pxor    mm0, mm1
        MIXQ    mm0
        dec     ecx
        jnz     .ud_l
        MIX32   dword [UDCOUNT]
        ENDTEST

; ------------------------------------------------------------ reporting ----
; esi = name, ebx = checksum: print "<name> <checksum>", 3 columns, and a
; '!' if pass 2 differs from pass 1
report:
        mov     eax, [testno]
        cmp     dword [passno], 0
        jne     .check
        mov     [RESULTS + eax * 4], ebx
        jmp     .print
.check:
        mov     byte [mark], ' '
        cmp     [RESULTS + eax * 4], ebx
        je      .print
        mov     byte [mark], '!'
.print:
        mov     eax, [testno]
        xor     edx, edx
        mov     ecx, 3
        div     ecx
        inc     eax
        mov     [line], eax
        imul    edx, edx, 26
        mov     [col], edx
        push    esi
        mov     ecx, 10                 ; pad the name to 10
        mov     edi, namebuf
.pad:
        lodsb
        test    al, al
        jz      .padfill
        stosb
        loop    .pad
        jmp     .padend
.padfill:
        mov     al, ' '
        rep     stosb
.padend:
        mov     byte [edi], 0
        pop     esi
        mov     esi, namebuf
        call    puts
        mov     eax, ebx
        call    puthex
        mov     al, [mark]
        cmp     dword [passno], 0
        jne     .m
        mov     al, ' '
.m:
        call    putc
        mov     eax, [total]
        rol     eax, 3
        xor     eax, ebx
        mov     [total], eax
        inc     dword [testno]
        ret

cls:
        mov     edi, 0xb8000
        mov     ecx, 80 * 25
        mov     ax, 0x0720
        rep     stosw
        mov     dword [line], 0
        mov     dword [col], 0
        ret
; al -> screen at line/col
putc:
        push    edi
        push    eax
        mov     edi, [line]
        imul    edi, edi, 80
        add     edi, [col]
        lea     edi, [0xb8000 + edi * 2]
        mov     ah, 0x07
        stosw
        inc     dword [col]
        pop     eax
        pop     edi
        ret
puts:
        lodsb
        test    al, al
        jz      .e
        call    putc
        jmp     puts
.e:     ret
puthex:
        push    ecx
        push    edx
        mov     edx, eax
        mov     ecx, 8
.l:     rol     edx, 4
        mov     al, dl
        and     al, 15
        add     al, '0'
        cmp     al, '9'
        jbe     .d
        add     al, 'A' - '9' - 1
.d:     call    putc
        loop    .l
        pop     edx
        pop     ecx
        ret

; ----------------------------------------------------------------- data ----
msg_title: db   "86Box MMX JIT test (pass 2 of 2, '!' = differs from pass 1)", 0
msg_done:  db   "MMX DONE ", 0
msg_exc:   db   "EXCEPTION ", 0
mark:      db   ' '
        align   4
passno: dd      0
testno: dd      0
line:   dd      0
col:    dd      0
total:  dd      0
namebuf: times 12 db 0

        align   8
vals:
        dq      0x0000000000000000
        dq      0xffffffffffffffff
        dq      0x7f7f7f7f7f7f7f7f
        dq      0x8080808080808080
        dq      0x0101010101010101
        dq      0x7fff7fff7fff7fff
        dq      0x8000800080008000
        dq      0x7fffffff80000000
        dq      0x0000ffff0000ffff
        dq      0x00ff00ff00ff00ff
        dq      0x80007fff0001ffff
        dq      0x8001fffe7ffe0002
        dq      0x7f80ff0181fe017f
        dq      0x123456789abcdef0
        dq      0xfedcba9876543210
        dq      0x0f0f0f0ff0f0f0f0
        dq      0x00000001ffffffff
        dq      0x8000000000000001
        dq      0x40404040c0c0c0c0
        dq      0x00ff7f80ff00807f
        dq      0x0100ff7f00800081
        dq      0xdeadbeefcafebabe
        dq      0x7fff80000000ffff
        dq      0x5555aaaa3333cccc
NVALS   equ     ($ - vals) / 8
        dq      0x0123456789abcdef      ; read by the misaligned loads past the end

shcounts:
        dq      0, 1, 7, 8, 15, 16, 17, 31, 32, 33, 63, 64, 65, 255
        dq      0x100000000, 0xffffffffffffffff
NSHC    equ     ($ - shcounts) / 8

        align   4
test_table:
%assign t 0
%rep NTEST
        dd      run_test_%[t]
%assign t t+1
%endrep
NTESTS  equ     NTEST

end_of_code:
NSECT   equ     (end_of_code - $$ + 511) / 512 - 1
        times   1474560 - ($ - $$) db 0
