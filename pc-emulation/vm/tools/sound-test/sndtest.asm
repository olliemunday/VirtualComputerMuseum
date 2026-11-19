; Bare-metal sound test for the 86Box embedded frontend's mixer.
;
; A 1.44 MB boot floppy. Real mode, BIOS timer for pacing (18.2 ticks/s).
; Plays, with half a second of silence between them:
;   A  OPL3 channel 0, a pure sine at 439.99 Hz (F-num 580, block 4), 2 s
;   B  SB16 DSP 8-bit stereo PCM at 44100 Hz, auto-init DMA (channel 1)
;      from a 100 ms buffer: left 1000 Hz, right 1500 Hz, amplitude 100/128, 2 s
;   C  PC speaker, PIT channel 2 divisor 1591 = 749.96 Hz square wave, 2 s
;   D  all three at once, 2 s
; Prints a line per phase on the text screen, then "SND DONE" and halts.
; Assumes the SB16 at 220h, IRQ 5 (masked here), DMA 1; OPL at 388h.
;
; nasm -f bin -o sndtest.img sndtest.asm

        cpu     586
        org     0x7c00

NSECT   equ     8               ; sectors loaded after the boot sector
SB      equ     0x220
PCMSEG  equ     0x2000          ; DMA buffer at physical 0x20000 (page 2)
PCMLEN  equ     4410            ; frames: 100 ms, whole periods of 1000 and 1500 Hz
PHASE   equ     36              ; ticks per phase (1.98 s)
GAP     equ     9               ; ticks of silence between phases

        bits    16
boot:
        cli
        xor     ax, ax
        mov     ds, ax
        mov     ss, ax
        mov     sp, 0x7c00
        mov     ax, 0x07e0
        mov     es, ax
        xor     bx, bx
        mov     ax, 0x0200 + NSECT      ; read NSECT sectors
        mov     cx, 0x0002              ; cylinder 0, sector 2
        xor     dh, dh                  ; head 0 (dl = boot drive)
        int     0x13
        jc      $
        jmp     main

        times   510 - ($ - $$) db 0
        dw      0xaa55

; ---------------------------------------------------------------- main ----
main:
        sti
        mov     ax, 0xb800
        mov     es, ax
        mov     ax, 0x0720
        xor     di, di
        mov     cx, 80 * 25
        rep     stosw
        mov     si, s_start
        call    print

        in      al, 0x21                ; mask IRQ 5 (SB16)
        or      al, 0x20
        out     0x21, al

        call    gen_pcm
        call    sb_init
        call    opl_init

        ; A: OPL
        mov     si, s_opl
        call    print
        call    opl_on
        mov     cx, PHASE
        call    wait_ticks
        call    opl_off
        mov     cx, GAP
        call    wait_ticks

        ; B: SB16 PCM
        mov     si, s_pcm
        call    print
        call    pcm_on
        mov     cx, PHASE
        call    wait_ticks
        call    pcm_off
        mov     cx, GAP
        call    wait_ticks

        ; C: PC speaker
        mov     si, s_spk
        call    print
        call    spk_on
        mov     cx, PHASE
        call    wait_ticks
        call    spk_off
        mov     cx, GAP
        call    wait_ticks

        ; D: all
        mov     si, s_all
        call    print
        call    opl_on
        call    pcm_on
        call    spk_on
        mov     cx, PHASE
        call    wait_ticks
        call    opl_off
        call    pcm_off
        call    spk_off

        mov     si, s_done
        call    print
.halt:
        hlt
        jmp     .halt

; wait cx BIOS ticks
wait_ticks:
        push    ds
        xor     ax, ax
        mov     ds, ax
        mov     bx, [0x46c]
.w:
        sti
        hlt
        mov     ax, [0x46c]
        sub     ax, bx
        cmp     ax, cx
        jb      .w
        pop     ds
        ret

; print the zero-terminated string at si on the next screen line
print:
        push    es
        mov     ax, 0xb800
        mov     es, ax
        mov     di, [line]
        mov     ah, 0x07
.c:
        lodsb
        or      al, al
        jz      .e
        stosw
        jmp     .c
.e:
        add     word [line], 160
        pop     es
        ret

; ---------------------------------------------------------------- PCM ----
; PCMLEN stereo frames of unsigned 8-bit at PCMSEG:0
gen_pcm:
        push    es
        mov     ax, PCMSEG
        mov     es, ax
        xor     di, di
        xor     cx, cx
        fninit
.g:
        mov     [ival], cx
        fild    word [ival]
        fmul    qword [w1000]
        fsin
        fmul    qword [amp]
        fistp   word [tmp]
        mov     al, [tmp]
        add     al, 128
        stosb
        fild    word [ival]
        fmul    qword [w1500]
        fsin
        fmul    qword [amp]
        fistp   word [tmp]
        mov     al, [tmp]
        add     al, 128
        stosb
        inc     cx
        cmp     cx, PCMLEN
        jb      .g
        pop     es
        ret

dsp_write:                              ; al
        mov     ah, al
        mov     dx, SB + 0xc
.w:
        in      al, dx
        test    al, 0x80
        jnz     .w
        mov     al, ah
        out     dx, al
        ret

mixer:                                  ; ah = register, al = value
        mov     dx, SB + 4
        xchg    al, ah
        out     dx, al
        inc     dx
        xchg    al, ah
        out     dx, al
        ret

sb_init:
        mov     dx, SB + 6              ; DSP reset
        mov     al, 1
        out     dx, al
        mov     cx, 100
.d:
        in      al, 0x80
        loop    .d
        xor     al, al
        out     dx, al
        mov     cx, 0xffff
.r:
        mov     dx, SB + 0xe
        in      al, dx
        test    al, 0x80
        jnz     .rd
        loop    .r
        mov     si, s_nodsp
        call    print
        ret
.rd:
        mov     dx, SB + 0xa
        in      al, dx
        cmp     al, 0xaa
        je      .ok
        mov     si, s_nodsp
        call    print
.ok:
        mov     ax, 0x30f8              ; master, voice, FM at 0 dB
        call    mixer
        mov     ax, 0x31f8
        call    mixer
        mov     ax, 0x32f8
        call    mixer
        mov     ax, 0x33f8
        call    mixer
        mov     ax, 0x34f8
        call    mixer
        mov     ax, 0x35f8
        call    mixer
        mov     ax, 0x3bc0              ; PC speaker at its maximum
        call    mixer
        mov     al, 0xd1                ; speaker on
        call    dsp_write
        mov     al, 0x41                ; output rate 44100
        call    dsp_write
        mov     al, 0xac
        call    dsp_write
        mov     al, 0x44
        call    dsp_write
        ret

pcm_on:
        mov     al, 0x05                ; mask DMA 1
        out     0x0a, al
        xor     al, al
        out     0x0c, al                ; clear flip-flop
        mov     al, 0x59                ; single, auto-init, read (memory -> device), channel 1
        out     0x0b, al
        xor     al, al                  ; address 0x0000 ...
        out     0x02, al
        out     0x02, al
        mov     al, PCMSEG >> 12        ; ... page 2
        out     0x83, al
        mov     ax, PCMLEN * 2 - 1
        out     0x03, al
        mov     al, ah
        out     0x03, al
        mov     al, 0x01                ; unmask DMA 1
        out     0x0a, al
        mov     al, 0xc6                ; 8-bit output, auto-init, FIFO
        call    dsp_write
        mov     al, 0x20                ; stereo, unsigned
        call    dsp_write
        mov     al, (PCMLEN * 2 - 1) & 0xff
        call    dsp_write
        mov     al, (PCMLEN * 2 - 1) >> 8
        call    dsp_write
        ret

pcm_off:
        mov     al, 0xd0                ; pause 8-bit DMA
        call    dsp_write
        mov     al, 0xda                ; exit auto-init
        call    dsp_write
        mov     al, 0x05
        out     0x0a, al
        mov     al, 0x10                ; direct output of 80h: the DAC holds
        call    dsp_write               ; its last sample otherwise
        mov     al, 0x80
        call    dsp_write
        ret

; ---------------------------------------------------------------- OPL ----
opl:                                    ; ah = register, al = value
        mov     dx, 0x388
        xchg    al, ah
        out     dx, al
        in      al, dx
        in      al, dx
        inc     dx
        xchg    al, ah
        out     dx, al
        dec     dx
        times 6 in al, dx
        ret

opl_init:
        mov     ax, 0x0120              ; waveform select enable
        call    opl
        mov     ax, 0x2001              ; modulator: MULT 1
        call    opl
        mov     ax, 0x2321              ; carrier: sustained, MULT 1
        call    opl
        mov     ax, 0x403f              ; modulator silent
        call    opl
        mov     ax, 0x4308              ; carrier at -6 dB
        call    opl
        mov     ax, 0x60f0              ; attack 15, decay 0
        call    opl
        mov     ax, 0x63f0
        call    opl
        mov     ax, 0x800f              ; sustain level 0, release 15
        call    opl
        mov     ax, 0x830f
        call    opl
        mov     ax, 0xe000              ; sine
        call    opl
        mov     ax, 0xe300
        call    opl
        mov     ax, 0xc031              ; left + right, additive
        call    opl
        mov     ax, 0xa044              ; F-num 580 = 0x244, low byte
        call    opl
        ret

opl_on:
        mov     ax, 0xb032              ; key on, block 4, F-num high bits 2
        jmp     opl
opl_off:
        mov     ax, 0xb012
        jmp     opl

; ---------------------------------------------------------- PC speaker ----
spk_on:
        mov     al, 0xb6                ; PIT channel 2, lo/hi, square wave
        out     0x43, al
        mov     ax, 1591
        out     0x42, al
        mov     al, ah
        out     0x42, al
        in      al, 0x61
        or      al, 3
        out     0x61, al
        ret

spk_off:
        in      al, 0x61
        and     al, 0xfc
        out     0x61, al
        ret

; ---------------------------------------------------------------- data ----
w1000   dq      0.14247585730565955     ; 2 pi 1000 / 44100
w1500   dq      0.21371378595848932     ; 2 pi 1500 / 44100
amp     dq      100.0
ival    dw      0
tmp     dw      0
line    dw      0
s_start db      "SND START", 0
s_nodsp db      "NO DSP", 0
s_opl   db      "A OPL 440", 0
s_pcm   db      "B PCM L1000 R1500", 0
s_spk   db      "C SPEAKER 750", 0
s_all   db      "D ALL", 0
s_done  db      "SND DONE", 0

        times   512 * (NSECT + 1) - ($ - $$) db 0
        times   1474560 - ($ - $$) db 0
