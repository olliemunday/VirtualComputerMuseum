/* Web host for Arculator 2.2 (external-sources/jankfactor.arculator), linked into arculator.{js,wasm} by
 * emulators/acorn/vm/build-arculator-wasm.sh in place of Arculator's wxWidgets GUI and its SDL2 video, sound
 * and input (wx-*.cc, wx-sdl2.c, video_sdl2.c, sound_sdl2.c, input_sdl2.c, wx-sdl2-joystick.c,
 * podules-linux.c). main() below runs on the page's emulator worker (3d-web/src/vm/worker.ts) and calls back
 * into it through globalThis.workerApi:
 *
 *   machine  an Acorn A3010: ARM250, MEMC1a at 12 MHz, 2 MB, 82C711 (new I/O, 1.6 MB 3.5" floppy), RISC OS
 *            3.11, from /configs/a3010.cfg and /arc.cfg (3d-web/vms/a3010-riscos311/files/). The ROM is
 *            read from /roms/riscos311/ (any files there, concatenated in alphabetical order: Arculator's
 *            romload.c); when there is none, workerApi.reportError says so and the worker idles.
 *   video    vidc.c draws into its 32-bit 0x00RRGGBB bitmap and calls video_renderer_update/present once
 *            per frame with the displayed area (no borders); line-doubled modes (the 256-line TV modes)
 *            are doubled here, as Arculator shows them. The rows that changed go to workerApi.blit;
 *            a mode change (new size) -> workerApi.didOpenVideo.
 *   sound    sound.c hands over 2400 stereo S16 frames at 48 kHz every 50 ms (sound_givebuffer) ->
 *            workerApi.enqueueAudio, big-endian as 3d-web/src/vm/audio-worklet.ts reads it.
 *   timing   arc_run() emulates 10 ms; the loop paces it to real time with workerApi.sleep (Atomics.wait;
 *            returns early when the page has input). No ASYNCIFY, no threads.
 *   input    PC scan codes (3d-web/src/vm/pc-keys.ts) -> SDL scan codes in key[], which Arculator's
 *            keyboard.c maps to the Archimedes keyboard by position (keytable.h). Mouse deltas -> the
 *            keyboard's mouse counters; left button = Select, right button = Menu (the middle button of
 *            the Archimedes mouse), middle button (input word mouseButton3StateAddr) = Adjust (its right one). The Windows/Cmd keys and
 *            the context-menu key are Menu too (keyboard.c).
 *   reset    workerApi.consumeReset() -> arc_reset() (a hard reset, as Arculator's File > Reset).
 *   speed    frames of 10 ms emulated per second of host time (Arculator's inssec) -> workerApi.reportSpeed.
 */
#include <emscripten.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#include "arc.h"
#include "config.h"
#include "plat_input.h"
#include "plat_joystick.h"
#include "plat_sound.h"
#include "plat_video.h"
#include "sound.h"
#include "vidc.h"
#include "video.h"

/* ------------------------------------------------------------------ workerApi */

EM_JS(void, js_video_open, (int w, int h), { workerApi.didOpenVideo(w, h); });
EM_JS(void, js_blit, (const uint8_t* p, int size, int top, int bottom, int w, int pitch), {
  workerApi.blit(p, size, {top : top, left : 0, bottom : bottom, right : w}, pitch);
});
EM_JS(void, js_audio_open, (int rate, int channels), { workerApi.didOpenAudio(rate, 16, channels); });
EM_JS(int, js_audio_buffered, (void), { return workerApi.audioBufferSize ? workerApi.audioBufferSize() : 0; });
EM_JS(void, js_audio_enqueue, (const void* p, int bytes), { workerApi.enqueueAudio(p, bytes); });
/* out: key code (-1 none), key down, mouse dx, dy, button 1 (-1 unchanged, 0 up, 1 down), button 2, button 3. */
EM_JS(int, js_input, (int* out), {
  if (!workerApi.acquireInputLock())
    return 0;
  var a = workerApi.InputBufferAddresses;
  var g = function(addr) { return workerApi.getInputValue(addr); };
  var key = g(a.keyEventFlagAddr);
  var moved = g(a.mousePositionFlagAddr);
  HEAP32[(out >> 2) + 0] = key ? g(a.keyCodeAddr) : -1;
  HEAP32[(out >> 2) + 1] = key ? g(a.keyStateAddr) : 0;
  HEAP32[(out >> 2) + 2] = moved ? g(a.mouseDeltaXAddr) : 0;
  HEAP32[(out >> 2) + 3] = moved ? g(a.mouseDeltaYAddr) : 0;
  HEAP32[(out >> 2) + 4] = g(a.mouseButtonStateAddr);
  HEAP32[(out >> 2) + 5] = g(a.mouseButton2StateAddr);
  HEAP32[(out >> 2) + 6] = a.mouseButton3StateAddr !== undefined ? g(a.mouseButton3StateAddr) : -1;
  workerApi.releaseInputLock();
  return 1;
});
EM_JS(void, js_sleep, (double seconds), { workerApi.sleep(seconds); });
EM_JS(int, js_consume_reset, (void), { return workerApi.consumeReset ? workerApi.consumeReset() : 0; });
EM_JS(void, js_speed, (int percent), {
  if (workerApi.reportSpeed)
    workerApi.reportSpeed(percent);
});
EM_JS(void, js_error, (const char* text), {
  var s = UTF8ToString(text);
  if (workerApi.reportError)
    workerApi.reportError(s);
  else
    console.error(s);
});

/* ------------------------------------------------------------------ keyboard and mouse */

int key[512];
int mouse[3];
static int mouse_dx, mouse_dy, mouse_buttons;

/* PC scan code (set 1; extended keys 0x100 | code) -> SDL scan code (USB HID usage), by key identity;
   keyboard.c (keytable.h) puts each on the Archimedes key in the same place. */
static int sdl_code(int pc)
{
  static const uint16_t base[0x59] = {
    [0x01] = SDL_SCANCODE_ESCAPE, [0x02] = SDL_SCANCODE_1, [0x03] = SDL_SCANCODE_2, [0x04] = SDL_SCANCODE_3,
    [0x05] = SDL_SCANCODE_4, [0x06] = SDL_SCANCODE_5, [0x07] = SDL_SCANCODE_6, [0x08] = SDL_SCANCODE_7,
    [0x09] = SDL_SCANCODE_8, [0x0a] = SDL_SCANCODE_9, [0x0b] = SDL_SCANCODE_0, [0x0c] = SDL_SCANCODE_MINUS,
    [0x0d] = SDL_SCANCODE_EQUALS, [0x0e] = SDL_SCANCODE_BACKSPACE, [0x0f] = SDL_SCANCODE_TAB,
    [0x10] = SDL_SCANCODE_Q, [0x11] = SDL_SCANCODE_W, [0x12] = SDL_SCANCODE_E, [0x13] = SDL_SCANCODE_R,
    [0x14] = SDL_SCANCODE_T, [0x15] = SDL_SCANCODE_Y, [0x16] = SDL_SCANCODE_U, [0x17] = SDL_SCANCODE_I,
    [0x18] = SDL_SCANCODE_O, [0x19] = SDL_SCANCODE_P, [0x1a] = SDL_SCANCODE_LEFTBRACKET,
    [0x1b] = SDL_SCANCODE_RIGHTBRACKET, [0x1c] = SDL_SCANCODE_RETURN, [0x1d] = SDL_SCANCODE_LCTRL,
    [0x1e] = SDL_SCANCODE_A, [0x1f] = SDL_SCANCODE_S, [0x20] = SDL_SCANCODE_D, [0x21] = SDL_SCANCODE_F,
    [0x22] = SDL_SCANCODE_G, [0x23] = SDL_SCANCODE_H, [0x24] = SDL_SCANCODE_J, [0x25] = SDL_SCANCODE_K,
    [0x26] = SDL_SCANCODE_L, [0x27] = SDL_SCANCODE_SEMICOLON, [0x28] = SDL_SCANCODE_APOSTROPHE,
    [0x29] = SDL_SCANCODE_GRAVE, [0x2a] = SDL_SCANCODE_LSHIFT, [0x2b] = SDL_SCANCODE_BACKSLASH,
    [0x2c] = SDL_SCANCODE_Z, [0x2d] = SDL_SCANCODE_X, [0x2e] = SDL_SCANCODE_C, [0x2f] = SDL_SCANCODE_V,
    [0x30] = SDL_SCANCODE_B, [0x31] = SDL_SCANCODE_N, [0x32] = SDL_SCANCODE_M, [0x33] = SDL_SCANCODE_COMMA,
    [0x34] = SDL_SCANCODE_PERIOD, [0x35] = SDL_SCANCODE_SLASH, [0x36] = SDL_SCANCODE_RSHIFT,
    [0x37] = SDL_SCANCODE_KP_MULTIPLY, [0x38] = SDL_SCANCODE_LALT, [0x39] = SDL_SCANCODE_SPACE,
    [0x3a] = SDL_SCANCODE_CAPSLOCK, [0x3b] = SDL_SCANCODE_F1, [0x3c] = SDL_SCANCODE_F2, [0x3d] = SDL_SCANCODE_F3,
    [0x3e] = SDL_SCANCODE_F4, [0x3f] = SDL_SCANCODE_F5, [0x40] = SDL_SCANCODE_F6, [0x41] = SDL_SCANCODE_F7,
    [0x42] = SDL_SCANCODE_F8, [0x43] = SDL_SCANCODE_F9, [0x44] = SDL_SCANCODE_F10,
    [0x45] = SDL_SCANCODE_NUMLOCKCLEAR, [0x46] = SDL_SCANCODE_SCROLLLOCK, [0x47] = SDL_SCANCODE_KP_7,
    [0x48] = SDL_SCANCODE_KP_8, [0x49] = SDL_SCANCODE_KP_9, [0x4a] = SDL_SCANCODE_KP_MINUS,
    [0x4b] = SDL_SCANCODE_KP_4, [0x4c] = SDL_SCANCODE_KP_5, [0x4d] = SDL_SCANCODE_KP_6,
    [0x4e] = SDL_SCANCODE_KP_PLUS, [0x4f] = SDL_SCANCODE_KP_1, [0x50] = SDL_SCANCODE_KP_2,
    [0x51] = SDL_SCANCODE_KP_3, [0x52] = SDL_SCANCODE_KP_0, [0x53] = SDL_SCANCODE_KP_PERIOD,
    [0x56] = SDL_SCANCODE_NONUSBACKSLASH, [0x57] = SDL_SCANCODE_F11, [0x58] = SDL_SCANCODE_F12,
  };
  if (pc >= 0 && pc < 0x59)
    return base[pc];
  switch (pc)
  {
    /* Not PC keys: codes 3d-web sends for the A3010's own keys (host.ts ARCULATOR_KEY_CODES). */
    case 0x7d:  return SDL_SCANCODE_CURRENCYUNIT; /* pound */
    case 0x7e:  return SDL_SCANCODE_KP_HASH;      /* keypad # */
    case 0x145: return SDL_SCANCODE_PAUSE;        /* Break */
    case 0x11c: return SDL_SCANCODE_KP_ENTER;
    case 0x11d: return SDL_SCANCODE_RCTRL;
    case 0x135: return SDL_SCANCODE_KP_DIVIDE;
    case 0x137: return SDL_SCANCODE_PRINTSCREEN;
    case 0x138: return SDL_SCANCODE_RALT;
    case 0x147: return SDL_SCANCODE_HOME;
    case 0x148: return SDL_SCANCODE_UP;
    case 0x149: return SDL_SCANCODE_PAGEUP;
    case 0x14b: return SDL_SCANCODE_LEFT;
    case 0x14d: return SDL_SCANCODE_RIGHT;
    case 0x14f: return SDL_SCANCODE_END;
    case 0x150: return SDL_SCANCODE_DOWN;
    case 0x151: return SDL_SCANCODE_PAGEDOWN;
    case 0x152: return SDL_SCANCODE_INSERT;
    case 0x153: return SDL_SCANCODE_DELETE;
    case 0x15b: return SDL_SCANCODE_LGUI;        /* -> Menu (keyboard.c) */
    case 0x15c: return SDL_SCANCODE_RGUI;
    case 0x15d: return SDL_SCANCODE_APPLICATION; /* -> Menu (keyboard.c) */
    default: return 0;
  }
}

/* Key changes wait in a queue: keyboard.c's keyboard_poll() (every 10 ms of emulated time) sends one change
   of key[] at a time to the keyboard controller, so a press and release that both land between two polls (a
   quick tap) would cancel out. A change goes into key[] only once keyboard.c has taken the one before (its
   keydat[] matches), or after 0.5 s if it never does (the keyboard is disabled).
   RISC OS also drops a key let go of almost as soon as it went down (a click on a key of the 3D model, or a
   quick tap): a release waits until its key has been down for KEY_MIN_HOLD steps (10 ms of emulated time each). */
#ifndef KEY_MIN_HOLD
#define KEY_MIN_HOLD 4
#endif
extern int keydat[512];
static int16_t kq[256];
static unsigned kq_head, kq_tail;
static int kq_last = -1, kq_wait;
static unsigned kq_step, kq_down_at[512];

static void key_queue_step(void)
{
  kq_step++;
  if (kq_last >= 0 && key[kq_last] != keydat[kq_last] && ++kq_wait < 50)
    return;
  kq_last = -1;
  kq_wait = 0;
  if (kq_head == kq_tail)
    return;
  int e = kq[kq_head & 255];
  int c = e & 511;
  if (!(e >> 9) && key[c] && kq_step - kq_down_at[c] < KEY_MIN_HOLD)
    return;
  kq_head++;
  key[c] = e >> 9;
  if (key[c])
    kq_down_at[c] = kq_step;
  kq_last = c;
}

/* Returns true when an input hand-over happened (more events may follow at once). */
static int poll_input(void)
{
  int in[7];
  if (!js_input(in))
    return 0;
  if (in[0] >= 0)
  {
    int c = sdl_code(in[0]);
    if (c > 0 && c < 512 && kq_tail - kq_head < 256)
      kq[kq_tail++ & 255] = (int16_t)(c | (in[1] ? 512 : 0));
  }
  mouse_dx += in[2];
  mouse_dy += in[3];
  if (in[4] >= 0)
    mouse_buttons = (mouse_buttons & ~1) | (in[4] ? 1 : 0); /* Select */
  if (in[5] >= 0)
    mouse_buttons = (mouse_buttons & ~4) | (in[5] ? 4 : 0); /* Menu */
  if (in[6] >= 0)
    mouse_buttons = (mouse_buttons & ~2) | (in[6] ? 2 : 0); /* Adjust */
  return 1;
}

void input_init(void) {}
void input_close(void) {}
void keyboard_poll_host(void) {}
void mouse_poll_host(void) {}
void mouse_capture_enable(void) {}
void mouse_capture_disable(void) {}
void mouse_get_mickeys(int* x, int* y)
{
  *x = mouse_dx;
  *y = mouse_dy;
  mouse_dx = mouse_dy = 0;
}
int mouse_get_buttons(void) { return mouse_buttons; }

/* No host joysticks. */
plat_joystick_t plat_joystick_state[MAX_PLAT_JOYSTICKS];
joystick_t joystick_state[MAX_JOYSTICKS];
int joysticks_present;
void joystick_init(void) {}
void joystick_close(void) {}
void joystick_poll_host(void) {}

/* ------------------------------------------------------------------ video */

int selected_video_renderer;
int video_renderer_available(int id) { return id == RENDERER_AUTO; }
char* video_renderer_get_name(int id) { (void)id; return "auto"; }
int video_renderer_get_id(char* name) { (void)name; return RENDERER_AUTO; }
int video_renderer_init(void* w) { (void)w; return 1; }
int video_renderer_reinit(void* w) { (void)w; return 1; }
void video_renderer_close(void) {}
void updatewindowsize(int x, int y) { (void)x; (void)y; }

static uint8_t* frame;    /* RGBA, frame_w x frame_h (after line doubling) */
static uint8_t* shown;    /* what the page has */
static int frame_w, frame_h, shown_w, shown_h;

void video_renderer_update(BITMAP* src, int src_x, int src_y, int dest_x, int dest_y, int w, int h)
{
  (void)dest_x;
  (void)dest_y;
  if (src_x < 0) { w += src_x; src_x = 0; }
  if (src_y < 0) { h += src_y; src_y = 0; }
  if (src_x + w > src->w) w = src->w - src_x;
  if (src_y + h > src->h) h = src->h - src_y;
  if (w <= 0 || h <= 0 || w > 2048 || h > 1024)
    return;
  static size_t cap;
  const size_t need = (size_t)w * h * 2 * 4; /* room for line doubling */
  if (need > cap)
  {
    uint8_t* p = realloc(frame, need);
    if (!p)
      return;
    frame = p;
    cap = need;
  }
  frame_w = w;
  frame_h = h; /* doubled in present() if asked */
  for (int y = 0; y < h; y++)
  {
    const uint32_t* s = (const uint32_t*)src->line[src_y + y] + src_x;
    uint8_t* d = frame + (size_t)y * w * 4;
    for (int x = 0; x < w; x++)
    {
      uint32_t c = s[x];
      d[x * 4 + 0] = (uint8_t)(c >> 16);
      d[x * 4 + 1] = (uint8_t)(c >> 8);
      d[x * 4 + 2] = (uint8_t)c;
      d[x * 4 + 3] = 255;
    }
  }
}

static int frames_presented;

void video_renderer_present(int src_x, int src_y, int src_w, int src_h, int dblscan)
{
  (void)src_x;
  (void)src_y;
  (void)src_w;
  (void)src_h;
  if (!frame || frame_w <= 0 || frame_h <= 0)
    return;
  const int w = frame_w, h = dblscan ? frame_h * 2 : frame_h;
  const size_t pitch = (size_t)w * 4, size = pitch * h;
  if (dblscan) /* spread the rows out, bottom up, in place */
    for (int y = frame_h - 1; y >= 0; y--)
    {
      memmove(frame + (size_t)(2 * y) * pitch, frame + (size_t)y * pitch, pitch);
      memcpy(frame + (size_t)(2 * y + 1) * pitch, frame + (size_t)(2 * y) * pitch, pitch);
    }
  frames_presented++;
  if (w != shown_w || h != shown_h)
  {
    uint8_t* p = realloc(shown, size);
    if (!p)
      return;
    shown = p;
    shown_w = w;
    shown_h = h;
    memcpy(shown, frame, size);
    printf("arculator_web: video %dx%d\n", w, h);
    js_video_open(w, h);
    js_blit(shown, (int)size, 0, h, w, (int)pitch);
    return;
  }
  int top = 0, bottom = h;
  while (top < h && !memcmp(shown + top * pitch, frame + top * pitch, pitch))
    top++;
  if (top == h)
    return;
  while (bottom > top && !memcmp(shown + (bottom - 1) * pitch, frame + (bottom - 1) * pitch, pitch))
    bottom--;
  memcpy(shown + top * pitch, frame + top * pitch, (bottom - top) * pitch);
  js_blit(shown, (int)size, top, bottom, w, (int)pitch);
}

/* ------------------------------------------------------------------ sound */

#define OUTPUT_FREQ 48000
#define BLOCK_FRAMES 2400 /* sound.c: every 50 ms */

static int16_t audio_out[BLOCK_FRAMES * 2];

void sound_dev_init(void) { js_audio_open(OUTPUT_FREQ, 2); }
void sound_dev_close(void) {}

void sound_givebuffer(int16_t* buf)
{
  /* Drop this block rather than overrun the page's ring buffer when more than 0.25 s is waiting. */
  if (js_audio_buffered() > OUTPUT_FREQ * 4 / 4)
    return;
  for (int i = 0; i < BLOCK_FRAMES * 2; i++)
  {
    uint16_t s = (uint16_t)buf[i];
    audio_out[i] = (int16_t)((s << 8) | (s >> 8));
  }
  js_audio_enqueue(audio_out, (int)sizeof(audio_out));
}

/* Disc drive noise is off (arc.cfg disc_noise_gain = 9999). */
void sound_givebufferdd(int16_t* buf) { (void)buf; }

/* ------------------------------------------------------------------ GUI and platform stubs */

void arc_print_error(const char* format, ...)
{
  char buf[1024];
  va_list ap;
  va_start(ap, format);
  vsnprintf(buf, sizeof(buf), format, ap);
  va_end(ap);
  fprintf(stderr, "arculator: error: %s\n", buf);
}
void arc_stop_emulation(void) {}
void arc_popup_menu(void) {}
void arc_update_menu(void) {}
void* wx_getnativemenu(void* menu) { return menu; }
void get_executable_name(char* s, int size) { snprintf(s, size, "/"); }
/* The debugger's console (wx-console.cc): never opened. */
void console_output(char* s) { fputs(s, stderr); }
int console_input_get(char* s) { (void)s; return 0; }
void console_input_enable(void) {}
void console_input_disable(void) {}
/* No podules: the A3010 has none fitted, and podules-*.c load them as shared libraries. */
void opendlls(void) {}

/* ------------------------------------------------------------------ main loop */

extern char machine_config_name[256];
extern char machine_config_file[256];

int main(int argc, char** argv)
{
  /* -warp: no pacing (to measure speed; test-web.mjs WARP=1). */
  const int warp = argc > 1 && !strcmp(argv[1], "-warp");
  /* Everything (arc.cfg, configs/, roms/, cmos/, ddnoise/) is relative to the root of the module's FS. */
  setvbuf(stderr, NULL, _IONBF, 0);
  strcpy(exname, "/");
  strcpy(machine_config_name, "a3010");
  strcpy(machine_config_file, "/configs/a3010.cfg");
  mkdir("/hostfs", 0777); /* HostFS (Arculator's support ROM) shows this folder; it must exist */

  if (arc_init())
  {
    static const char msg[] =
      "RISC OS 3.11 ROM not found: put the 2 MB ROM image in 3d-web/vms/a3010-riscos311/files/ as ROM311 "
      "(see emulators/acorn/vm/README.md)";
    fprintf(stderr, "arculator_web: %s\n", msg);
    js_error(msg);
    for (;;) /* keep the worker alive (the page stops it on power off) */
    {
      js_sleep(1.0);
      while (poll_input())
        ;
    }
  }
  printf("arculator_web: A3010 started (%d KB, romset %s)\n", memsize, config_get_romset_name(romset));

  double next = emscripten_get_now();
  double second = next;
  for (;;)
  {
    while (poll_input())
      ;
    if (js_consume_reset())
      arc_reset();
    key_queue_step();
    arc_run(); /* 10 ms of emulated time */
    next += 10.0;
    double now = emscripten_get_now();
    if (now - second >= 1000.0)
    {
      updateins();
      js_speed(inssec);
      second = now;
    }
    if (warp)
      next = now;
    while (next - now > 0.5) /* sleep returns early when the page has input: take it and sleep on */
    {
      js_sleep((next - now) / 1000.0);
      while (poll_input())
        ;
      now = emscripten_get_now();
    }
    if (now - next > 100.0) /* far behind (slow host, or the tab was in the background): catch up no more */
      next = now;
  }
}
