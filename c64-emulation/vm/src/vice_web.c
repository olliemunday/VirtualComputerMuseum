/* Web host for VICE's x64sc (Commodore 64) and xpet (Commodore PET 2001) (headless UI, src/arch/headless),
 * linked into both emulators by c64-emulation/vm/build-vice-wasm.sh. The same object serves both: the
 * machine is told apart at run time by machine_class (only the keyboard differs; video size, sound and
 * timing come from VICE). VICE's own main() runs on the page's emulator worker
 * (3d-web/src/vm/worker.ts) and calls back into it through globalThis.workerApi:
 *
 *   video   arch/headless/video.c renders the VIC-II canvas to RGBA8888 and calls
 *           vice_web_frame_ready(); at the next vsync the rows that changed go to workerApi.blit.
 *   sound   the "web" sound device (registered in sound.c): mono S16 -> workerApi.enqueueAudio,
 *           big-endian as 3d-web/src/vm/audio-worklet.ts reads it. Not a timing source.
 *   timing  VICE paces itself (vsync.c, every 2 ms of host time) and sleeps with tick_sleep(), which
 *           arch/shared/archdep_tick.c forwards to vice_web_sleep(): workerApi.sleep (Atomics.wait;
 *           returns early when the page has input). No ASYNCIFY, no threads.
 *   input   every queued key event (PC scan codes from 3d-web/src/vm/pc-keys.ts), at each vsync and
 *           after each sleep, set straight into the C64 or PET keyboard matrix (keyboard_set_keyarr).
 *   reset   workerApi.consumeReset() -> machine_trigger_reset (soft reset, like a reset button).
 *   speed   vsyncarch_get_metrics() -> workerApi.reportSpeed about once a second.
 *
 * C64 keyboard mapping (positional; PC US layout -> C64 key in the same place):
 *   letters, digits, Space, Comma, Period, Slash   the same keys
 *   Enter = RETURN   Backspace / Delete = INST/DEL   Insert = INST (Shift+DEL)
 *   Shift = Shift    Tab / Ctrl = CTRL    Alt / Meta (Cmd) = Commodore    Esc = RUN/STOP
 *   Home = CLR/HOME  arrows = cursor keys (Up/Left send Shift+CRSR)   F1..F8 = F1..F8 (F2/4/6/8 shifted)
 *   Minus = +   Equal = -   [ = @   ] = *   ; = :   ' = ;   \ = =   ` = <- (left arrow)
 *   End = pound   PageDown = up arrow   numpad digits and + - * / . = the same characters
 * RESTORE is not mapped.
 *
 * PET 2001 keyboard mapping (by character; the table and the PET matrix are at pet_key below):
 *   letters, Space  the same keys (Shift+letter = the PET's graphics character)
 *   digits, - = , . / ; ' [ ] \ `  the characters on the PC keycaps, shifted too (Shift+2 = @, Shift+' = ")
 *   numeric keypad = the PET's keypad    Enter = RETURN    Backspace / Delete = INST/DEL   Insert = INST
 *   Shift = Shift   Esc = RUN/STOP   Tab = RVS (Shift+Tab = OFF)   Home = CLR/HOME
 *   Down, Right = CRSR down, right   Up, Left = Shift + CRSR down, right
 */
#include <emscripten.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "vice.h"
#include "keyboard.h"
#include "machine.h"
#include "sound.h"
#include "vsyncapi.h"

/* ------------------------------------------------------------------ workerApi */

EM_JS(void, js_video_open, (int w, int h), { workerApi.didOpenVideo(w, h); });
EM_JS(void, js_blit, (const uint8_t* p, int size, int top, int bottom, int w, int pitch), {
  workerApi.blit(p, size, {top : top, left : 0, bottom : bottom, right : w}, pitch);
});
EM_JS(void, js_audio_open, (int rate, int channels), { workerApi.didOpenAudio(rate, 16, channels); });
EM_JS(int, js_audio_buffered, (void), { return workerApi.audioBufferSize ? workerApi.audioBufferSize() : 0; });
EM_JS(void, js_audio_enqueue, (const void* p, int bytes), { workerApi.enqueueAudio(p, bytes); });
EM_JS(int, js_input, (int* out), {
  if (!workerApi.acquireInputLock())
    return 0;
  var a = workerApi.InputBufferAddresses;
  var key = workerApi.getInputValue(a.keyEventFlagAddr);
  HEAP32[(out >> 2) + 0] = key ? workerApi.getInputValue(a.keyCodeAddr) : -1;
  HEAP32[(out >> 2) + 1] = key ? workerApi.getInputValue(a.keyStateAddr) : 0;
  workerApi.releaseInputLock();
  return 1;
});
EM_JS(void, js_sleep, (double seconds), { workerApi.sleep(seconds); });
EM_JS(int, js_consume_reset, (void), { return workerApi.consumeReset ? workerApi.consumeReset() : 0; });
EM_JS(void, js_speed, (int percent), {
  if (workerApi.reportSpeed)
    workerApi.reportSpeed(percent);
});

/* ------------------------------------------------------------------ keyboard */

#define SH 0x100   /* also press Shift */
#define NOSH 0x200 /* release Shift while this key is down (a PC shifted symbol that is unshifted on the PET) */
#define K(row, col) (((row) << 4) | (col))
#define NONE -1

static int is_pet; /* machine_class == VICE_MACHINE_PET, set at the first key event */

/* PC scan code (set 1; extended keys 0x100 | code) -> C64 matrix cell K(row, col), | SH for shifted. */
static int c64_key(int code)
{
  switch (code)
  {
    /* digits */
    case 0x02: case 0x4f: return K(7, 0); /* 1 */
    case 0x03: case 0x50: return K(7, 3); /* 2 */
    case 0x04: case 0x51: return K(1, 0); /* 3 */
    case 0x05: case 0x4b: return K(1, 3); /* 4 */
    case 0x06: case 0x4c: return K(2, 0); /* 5 */
    case 0x07: case 0x4d: return K(2, 3); /* 6 */
    case 0x08: case 0x47: return K(3, 0); /* 7 */
    case 0x09: case 0x48: return K(3, 3); /* 8 */
    case 0x0a: case 0x49: return K(4, 0); /* 9 */
    case 0x0b: case 0x52: return K(4, 3); /* 0 */
    /* letters */
    case 0x1e: return K(1, 2); /* A */
    case 0x30: return K(3, 4); /* B */
    case 0x2e: return K(2, 4); /* C */
    case 0x20: return K(2, 2); /* D */
    case 0x12: return K(1, 6); /* E */
    case 0x21: return K(2, 5); /* F */
    case 0x22: return K(3, 2); /* G */
    case 0x23: return K(3, 5); /* H */
    case 0x17: return K(4, 1); /* I */
    case 0x24: return K(4, 2); /* J */
    case 0x25: return K(4, 5); /* K */
    case 0x26: return K(5, 2); /* L */
    case 0x32: return K(4, 4); /* M */
    case 0x31: return K(4, 7); /* N */
    case 0x18: return K(4, 6); /* O */
    case 0x19: return K(5, 1); /* P */
    case 0x10: return K(7, 6); /* Q */
    case 0x13: return K(2, 1); /* R */
    case 0x1f: return K(1, 5); /* S */
    case 0x14: return K(2, 6); /* T */
    case 0x16: return K(3, 6); /* U */
    case 0x2f: return K(3, 7); /* V */
    case 0x11: return K(1, 1); /* W */
    case 0x2d: return K(2, 7); /* X */
    case 0x15: return K(3, 1); /* Y */
    case 0x2c: return K(1, 4); /* Z */
    /* punctuation, by position */
    case 0x0c: case 0x4e: return K(5, 0); /* Minus -> +, NumpadAdd */
    case 0x0d: case 0x4a: return K(5, 3); /* Equal -> -, NumpadSubtract */
    case 0x1a: return K(5, 6);            /* [ -> @ */
    case 0x1b: case 0x37: return K(6, 1); /* ] -> *, NumpadMultiply */
    case 0x27: return K(5, 5);            /* ; -> : */
    case 0x28: return K(6, 2);            /* ' -> ; */
    case 0x2b: return K(6, 5);            /* \ -> = */
    case 0x29: return K(7, 1);            /* ` -> left arrow */
    case 0x33: return K(5, 7);            /* , */
    case 0x34: case 0x53: return K(5, 4); /* . , NumpadDecimal */
    case 0x35: case 0x135: return K(6, 7); /* / , NumpadDivide */
    case 0x14f: return K(6, 0);           /* End -> pound */
    case 0x151: return K(6, 6);           /* PageDown -> up arrow */
    /* control keys */
    case 0x1c: case 0x11c: return K(0, 1);  /* Enter -> RETURN */
    case 0x0e: case 0x153: return K(0, 0);  /* Backspace, Delete -> INST/DEL */
    case 0x152: return K(0, 0) | SH;        /* Insert -> INST */
    case 0x39: return K(7, 4);              /* Space */
    case 0x2a: return K(1, 7);              /* Left Shift */
    case 0x36: return K(6, 4);              /* Right Shift */
    case 0x0f: case 0x1d: case 0x11d: return K(7, 2); /* Tab, Ctrl -> CTRL */
    case 0x38: case 0x138: case 0x15b: case 0x15c: return K(7, 5); /* Alt, Meta -> Commodore */
    case 0x01: return K(7, 7);              /* Esc -> RUN/STOP */
    case 0x147: return K(6, 3);             /* Home -> CLR/HOME */
    case 0x150: return K(0, 7);             /* Down */
    case 0x148: return K(0, 7) | SH;        /* Up = Shift+CRSR DN */
    case 0x14d: return K(0, 2);             /* Right */
    case 0x14b: return K(0, 2) | SH;        /* Left = Shift+CRSR RT */
    case 0x3b: return K(0, 4);              /* F1 */
    case 0x3c: return K(0, 4) | SH;         /* F2 */
    case 0x3d: return K(0, 5);              /* F3 */
    case 0x3e: return K(0, 5) | SH;         /* F4 */
    case 0x3f: return K(0, 6);              /* F5 */
    case 0x40: return K(0, 6) | SH;         /* F6 */
    case 0x41: return K(0, 3);              /* F7 */
    case 0x42: return K(0, 3) | SH;         /* F8 */
    default: return NONE;
  }
}

/* PET 2001 graphics keyboard (VICE KBD_TYPE_GRAPHICS_US, 10 rows x 8 columns; see
 * http://www.6502.org/users/andre/petindex/keyboards.html):
 *        0       1     2      3     4     5       6      7
 *   0    !       #     %      &     (     <-      HOME   CRSR RT
 *   1    "       $     '      \     )     -       CRSR DN DEL
 *   2    Q       E     T      U     O     ^       7      9
 *   3    W       R     Y      I     P     -       8      /
 *   4    A       D     G      J     L     -       4      6
 *   5    S       F     H      K     :     -       5      *
 *   6    Z       C     B      M     ;     RETURN  1      3
 *   7    X       V     N      ,     ?     -       2      +
 *   8    LSHIFT  @     ]      -     >     RSHIFT  0      -
 *   9    RVS     [     SPACE  <     STOP  -       .      =
 * The digits and + - * / = . are only on the numeric keypad; the top row holds ! " # $ % ' & \ ( ) <-
 * unshifted. So the mapping is by character, as printed on the PC's US keycaps: PC digits type digits,
 * Shift+digit types the symbol above it on the PC (! @ # $ % ^ & * ( )), and so on for the punctuation keys;
 * Shift+letter is the PET's Shift+letter (its graphics characters). A PC shifted symbol that is unshifted on
 * the PET (e.g. Shift+2 = @) releases the PET's Shift while it is held (NOSH).
 * PC key -> (unshifted, shifted). */
static int pet_key(int code, int shifted)
{
#define P(u, s) return shifted ? (s) : (u)
  switch (code)
  {
    /* digit row: keypad digits; Shift = the PC symbol */
    case 0x02: P(K(6, 6), K(0, 0) | NOSH); /* 1 ! */
    case 0x03: P(K(7, 6), K(8, 1) | NOSH); /* 2 @ */
    case 0x04: P(K(6, 7), K(0, 1) | NOSH); /* 3 # */
    case 0x05: P(K(4, 6), K(1, 1) | NOSH); /* 4 $ */
    case 0x06: P(K(5, 6), K(0, 2) | NOSH); /* 5 % */
    case 0x07: P(K(4, 7), K(2, 5) | NOSH); /* 6 ^ (up arrow) */
    case 0x08: P(K(2, 6), K(0, 3) | NOSH); /* 7 & */
    case 0x09: P(K(3, 6), K(5, 7) | NOSH); /* 8 * */
    case 0x0a: P(K(2, 7), K(0, 4) | NOSH); /* 9 ( */
    case 0x0b: P(K(8, 6), K(1, 4) | NOSH); /* 0 ) */
    case 0x0c: P(K(8, 7), K(0, 5) | NOSH); /* - _ (left arrow) */
    case 0x0d: P(K(9, 7), K(7, 7) | NOSH); /* = + */
    case 0x1a: return K(9, 1);              /* [ (Shift: PET Shift+[) */
    case 0x1b: return K(8, 2);              /* ] */
    case 0x2b: return K(1, 3);              /* \ */
    case 0x27: P(K(6, 4), K(5, 4) | NOSH); /* ; : */
    case 0x28: P(K(1, 2), K(1, 0) | NOSH); /* ' " */
    case 0x29: return K(8, 1);              /* ` -> @ */
    case 0x33: P(K(7, 3), K(9, 3) | NOSH); /* , < */
    case 0x34: P(K(9, 6), K(8, 4) | NOSH); /* . > */
    case 0x35: P(K(3, 7), K(7, 4) | NOSH); /* / ? */
    /* numeric keypad: the PET's own keypad */
    case 0x4f: return K(6, 6); /* 1 */
    case 0x50: return K(7, 6); /* 2 */
    case 0x51: return K(6, 7); /* 3 */
    case 0x4b: return K(4, 6); /* 4 */
    case 0x4c: return K(5, 6); /* 5 */
    case 0x4d: return K(4, 7); /* 6 */
    case 0x47: return K(2, 6); /* 7 */
    case 0x48: return K(3, 6); /* 8 */
    case 0x49: return K(2, 7); /* 9 */
    case 0x52: return K(8, 6); /* 0 */
    case 0x53: return K(9, 6); /* . */
    case 0x4e: return K(7, 7); /* + */
    case 0x4a: return K(8, 7); /* - */
    case 0x37: return K(5, 7); /* * */
    case 0x135: return K(3, 7); /* / */
    /* letters */
    case 0x1e: return K(4, 0); /* A */
    case 0x30: return K(6, 2); /* B */
    case 0x2e: return K(6, 1); /* C */
    case 0x20: return K(4, 1); /* D */
    case 0x12: return K(2, 1); /* E */
    case 0x21: return K(5, 1); /* F */
    case 0x22: return K(4, 2); /* G */
    case 0x23: return K(5, 2); /* H */
    case 0x17: return K(3, 3); /* I */
    case 0x24: return K(4, 3); /* J */
    case 0x25: return K(5, 3); /* K */
    case 0x26: return K(4, 4); /* L */
    case 0x32: return K(6, 3); /* M */
    case 0x31: return K(7, 2); /* N */
    case 0x18: return K(2, 4); /* O */
    case 0x19: return K(3, 4); /* P */
    case 0x10: return K(2, 0); /* Q */
    case 0x13: return K(3, 1); /* R */
    case 0x1f: return K(5, 0); /* S */
    case 0x14: return K(2, 2); /* T */
    case 0x16: return K(2, 3); /* U */
    case 0x2f: return K(7, 1); /* V */
    case 0x11: return K(3, 0); /* W */
    case 0x2d: return K(7, 0); /* X */
    case 0x15: return K(3, 2); /* Y */
    case 0x2c: return K(6, 0); /* Z */
    /* control keys */
    case 0x1c: case 0x11c: return K(6, 5);  /* Enter -> RETURN */
    case 0x0e: case 0x153: return K(1, 7);  /* Backspace, Delete -> INST/DEL */
    case 0x152: return K(1, 7) | SH;        /* Insert -> INST (Shift+DEL) */
    case 0x39: return K(9, 2);              /* Space */
    case 0x2a: return K(8, 0);              /* Left Shift */
    case 0x36: return K(8, 5);              /* Right Shift */
    case 0x0f: return K(9, 0);              /* Tab -> RVS (Shift+RVS = OFF) */
    case 0x01: return K(9, 4);              /* Esc -> RUN/STOP */
    case 0x147: return K(0, 6);             /* Home -> CLR/HOME (Shift: CLR) */
    case 0x150: return K(1, 6);             /* Down */
    case 0x148: return K(1, 6) | SH;        /* Up = Shift+CRSR DN */
    case 0x14d: return K(0, 7);             /* Right */
    case 0x14b: return K(0, 7) | SH;        /* Left = Shift+CRSR RT */
    default: return NONE;
  }
#undef P
}

/* The Shift cells of the machine's matrix. */
static int lshift_row, lshift_col, rshift_row, rshift_col;

/* How many host keys hold each matrix cell down (Shift may be held by Shift and by Up at once). */
static uint8_t held[10][8];
/* Keys down that want Shift released (NOSH); while any is, the Shift cells read as up. */
static int deshift;
/* The cell each host key pressed (so the release matches what was pressed). */
static int16_t pressed_cell[0x200];

static int is_shift(int row, int col)
{
  return (row == lshift_row && col == lshift_col) || (row == rshift_row && col == rshift_col);
}

static void apply(int row, int col)
{
  int down = held[row][col] && !(deshift && is_shift(row, col));
  keyboard_set_keyarr(row, col, down);
}

static void cell(int row, int col, int down)
{
  uint8_t* h = &held[row][col];
  if (down)
  {
    if ((*h)++ == 0)
      apply(row, col);
  }
  else if (*h && --*h == 0)
    apply(row, col);
}

static void set_deshift(int down)
{
  deshift += down ? 1 : -1;
  if (deshift < 0)
    deshift = 0;
  apply(lshift_row, lshift_col);
  apply(rshift_row, rshift_col);
}

static void key_event(int code, int down)
{
  if (code < 0 || code >= 0x200)
    return;
  static int inited;
  if (!inited)
  {
    inited = 1;
    is_pet = machine_class == VICE_MACHINE_PET;
    lshift_row = is_pet ? 8 : 1, lshift_col = is_pet ? 0 : 7;
    rshift_row = is_pet ? 8 : 6, rshift_col = is_pet ? 5 : 4;
  }
  int k;
  if (down)
  {
    if (pressed_cell[code])
      return; /* auto-repeat */
    k = is_pet ? pet_key(code, pressed_cell[0x2a] || pressed_cell[0x36]) : c64_key(code);
    if (k == NONE)
      return;
    pressed_cell[code] = (int16_t)(k + 1);
  }
  else
  {
    if (!pressed_cell[code])
      return;
    k = pressed_cell[code] - 1;
    pressed_cell[code] = 0;
  }
  /* Shift changes first on a press, last on a release, so the machine never sees the key with the wrong Shift. */
  if (down)
  {
    if (k & SH)
      cell(lshift_row, lshift_col, 1);
    if (k & NOSH)
      set_deshift(1);
  }
  cell((k >> 4) & 15, k & 7, down);
  if (!down)
  {
    if (k & SH)
      cell(lshift_row, lshift_col, 0);
    if (k & NOSH)
      set_deshift(0);
  }
}

/* Returns true when an input hand-over happened (more events may follow at once). */
static int poll_input(void)
{
  int in[2];
  if (!js_input(in))
    return 0;
  if (in[0] >= 0)
    key_event(in[0], in[1]);
  return 1;
}

/* ------------------------------------------------------------------ video */

static const uint8_t* frame;
static unsigned frame_w, frame_h;
static int frame_new;
static uint8_t* shown;
static unsigned shown_w, shown_h;

void vice_web_frame_ready(const uint8_t* rgba, unsigned int width, unsigned int height)
{
  frame = rgba;
  frame_w = width;
  frame_h = height;
  frame_new = 1;
}

/* Sends the rows that changed since the last frame (as 86Box's src/wasm/host_js.c). */
static void present(void)
{
  if (!frame_new || !frame)
    return;
  frame_new = 0;
  const size_t pitch = (size_t)frame_w * 4, size = pitch * frame_h;
  if (frame_w != shown_w || frame_h != shown_h)
  {
    uint8_t* p = realloc(shown, size);
    if (!p)
      return;
    shown = p;
    shown_w = frame_w;
    shown_h = frame_h;
    memcpy(shown, frame, size);
    js_video_open((int)shown_w, (int)shown_h);
    js_blit(shown, (int)size, 0, (int)shown_h, (int)shown_w, (int)pitch);
    return;
  }
  unsigned top = 0, bottom = frame_h;
  while (top < frame_h && !memcmp(shown + top * pitch, frame + top * pitch, pitch))
    top++;
  if (top == frame_h)
    return;
  while (bottom > top && !memcmp(shown + (bottom - 1) * pitch, frame + (bottom - 1) * pitch, pitch))
    bottom--;
  memcpy(shown + top * pitch, frame + top * pitch, (bottom - top) * pitch);
  js_blit(shown, (int)size, (int)top, (int)bottom, (int)shown_w, (int)pitch);
}

/* ------------------------------------------------------------------ timing, reset, speed */

static double speed_t0;

void vice_web_sleep(double seconds)
{
  js_sleep(seconds);
  while (poll_input())
    ;
}

/* vsyncarch_presync(): once per emulated frame. */
void vice_web_vsync(void)
{
  present();
  while (poll_input())
    ;
  if (js_consume_reset())
    machine_trigger_reset(MACHINE_RESET_MODE_RESET_CPU);
  double t = emscripten_get_now() / 1000.0;
  if (speed_t0 == 0)
    speed_t0 = t;
  else if (t - speed_t0 >= 1.0)
  {
    double cpu = 0, fps = 0;
    int warp = 0;
    vsyncarch_get_metrics(&cpu, &fps, &warp);
    js_speed((int)lround(cpu));
    speed_t0 = t;
  }
}

/* ------------------------------------------------------------------ sound device "web" */

static int audio_rate, audio_channels;
static int16_t* audio_swap;
static size_t audio_swap_len;

static int web_sound_init(const char* param, int* speed, int* fragsize, int* fragnr, int* channels)
{
  (void)param;
  (void)fragsize;
  (void)fragnr;
  *channels = 1; /* the SID is mono; the worklet plays channel 0 on both sides */
  audio_rate = *speed;
  audio_channels = *channels;
  js_audio_open(audio_rate, audio_channels);
  return 0;
}

static int web_sound_write(int16_t* pbuf, size_t nr)
{
  const size_t bytes = nr * 2;
  /* The page's ring buffer: drop this block rather than overrun it when more than 0.25 s is waiting
     (the sound output starts late, or the page's clock runs slower than ours). */
  if ((size_t)js_audio_buffered() > (size_t)audio_rate * audio_channels * 2 / 4)
    return 0;
  if (nr > audio_swap_len)
  {
    int16_t* p = realloc(audio_swap, bytes);
    if (!p)
      return 0;
    audio_swap = p;
    audio_swap_len = nr;
  }
  const uint16_t* in = (const uint16_t*)pbuf;
  uint16_t* out = (uint16_t*)audio_swap;
  for (size_t i = 0; i < nr; i++)
    out[i] = (uint16_t)((in[i] << 8) | (in[i] >> 8));
  js_audio_enqueue(audio_swap, (int)bytes);
  return 0;
}

static void web_sound_close(void) {}

static sound_device_t web_device = {
  "web",            /* name */
  web_sound_init,   /* init */
  web_sound_write,  /* write */
  NULL,             /* dump */
  NULL,             /* flush */
  NULL,             /* bufferspace: none, so VICE writes everything and paces by sleeping */
  web_sound_close,  /* close */
  NULL,             /* suspend */
  NULL,             /* resume */
  0,                /* attenuation */
  1,                /* max channels */
  false,            /* not a timing source */
};

int sound_init_web_device(void)
{
  return sound_register_device(&web_device);
}
