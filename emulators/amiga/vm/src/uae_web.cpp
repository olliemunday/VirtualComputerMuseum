/* Web host for the Amiga emulator in external-sources/fs-uae (the WinUAE Unix port, od-unix/), linked by
 * emulators/amiga/vm/build-uae-wasm.sh in place of od-unix/video_null.cpp. UAE's own main() runs on the
 * page's emulator worker (3d-web/src/vm/worker.ts) and calls back into it through globalThis.workerApi:
 *
 *   video   this file implements od-unix/video.h. graphics.cpp's show_screen() hands each finished frame
 *           (32-bit B,G,R,A in memory) to unix_video_present(); it is converted to RGBA and the rows that
 *           changed go to workerApi.blit (didOpenVideo first, and again when the size changes).
 *   sound   od-unix/sound.cpp (patched, __EMSCRIPTEN__) opens uae_web_audio_open() and passes each Paula
 *           buffer to uae_web_audio_write(): S16 stereo -> workerApi.enqueueAudio, big-endian as
 *           3d-web/src/vm/audio-worklet.ts reads it. Not a timing source.
 *   timing  UAE paces itself (custom.cpp's frame wait); od-unix/support.cpp's sleep_millis() and
 *           target_sleep_nanos() (patched) call uae_web_sleep(): workerApi.sleep (Atomics.wait; returns
 *           early when the page has input), then the queued input. No ASYNCIFY, no threads.
 *   input   at every vsync (handle_events -> handle_msgpump -> unix_video_poll) and after each sleep: PC scan
 *           codes (3d-web/src/vm/pc-keys.ts) -> USB HID / SDL scancodes -> od-unix/input.cpp
 *           (unix_input_keyboard_key, UAE's own positional keymap); mouse deltas and the left/right buttons
 *           -> unix_input_mouse_motion / unix_input_mouse_button (Amiga mouse in port 0). A joystick in port 1
 *           can be emulated from the keyboard with UAE's own `-s joyport1=kbd1` (numpad) or kbd2 (cursor keys).
 *   reset   workerApi.consumeReset() -> uae_reset(0, 1) (a soft reset, as Ctrl-Amiga-Amiga).
 *   speed   vsync_counter against wall time, as % of the chipset's frame rate (vblank_hz), about once a second
 *           -> workerApi.reportSpeed.
 */
#include <emscripten.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "sysconfig.h"
#include "sysdeps.h"

#include "options.h"
#include "uae.h"
#include "custom.h"
#include "video.h"
#include "input.h"

extern int multithread_enabled; /* drawing.cpp: Denise on its own thread; there are no threads here */
extern uae_u32 vsync_counter;   /* custom.cpp */

/* a2065.cpp is left out with slirp (WINUAE_UNIX_WITH_SLIRP=OFF), but qemuvga/ne2000.cpp still logs through it. */
int log_a2065 = 0;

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
  var v = function(k) { return a[k] === undefined ? 0 : workerApi.getInputValue(a[k]); };
  var moved = v('mousePositionFlagAddr');
  HEAP32[(out >> 2) + 0] = moved ? v('mouseDeltaXAddr') : 0;
  HEAP32[(out >> 2) + 1] = moved ? v('mouseDeltaYAddr') : 0;
  HEAP32[(out >> 2) + 2] = a.mouseButtonStateAddr === undefined ? -1 : v('mouseButtonStateAddr');
  HEAP32[(out >> 2) + 3] = a.mouseButton2StateAddr === undefined ? -1 : v('mouseButton2StateAddr');
  var key = v('keyEventFlagAddr');
  HEAP32[(out >> 2) + 4] = key ? v('keyCodeAddr') : -1;
  HEAP32[(out >> 2) + 5] = key ? v('keyStateAddr') : 0;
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

/* PC scan code (set 1; extended keys 0x100 | code) -> USB HID usage (= SDL scancode), which od-unix/input.cpp
   maps to the Amiga key in the same place (UAE's default positional keymap). */
static int pc_to_hid(int code)
{
  static const uint8_t base[0x80] = {
    /* 0x00 */ 0, 41, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 45, 46, 42, 43,
    /* 0x10 */ 20, 26, 8, 21, 23, 28, 24, 12, 18, 19, 47, 48, 40, 224, 4, 22,
    /* 0x20 */ 7, 9, 10, 11, 13, 14, 15, 51, 52, 53, 225, 49, 29, 27, 6, 25,
    /* 0x30 */ 5, 17, 16, 54, 55, 56, 229, 85, 226, 44, 57, 58, 59, 60, 61, 62,
    /* 0x40 */ 63, 64, 65, 66, 67, 83, 71, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    /* 0x50 */ 0, 0, 0, 0, 0, 0, 100, 68, 69, 0, 0, 0, 0, 0, 0, 0,
    /* 0x60 */ 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    /* 0x70 */ 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
  };
  /* the keypad (0x47..0x53) and the extended (0xe0-prefixed) keys */
  switch (code)
  {
    case 0x47: return 95; case 0x48: return 96; case 0x49: return 97; case 0x4a: return 86;
    case 0x4b: return 92; case 0x4c: return 93; case 0x4d: return 94; case 0x4e: return 87;
    case 0x4f: return 89; case 0x50: return 90; case 0x51: return 91; case 0x52: return 98;
    case 0x53: return 99;
    case 0x11c: return 88;  /* keypad Enter */
    case 0x11d: return 228; /* right Ctrl */
    case 0x135: return 84;  /* keypad / */
    case 0x137: return 70;  /* Print Screen */
    case 0x138: return 230; /* right Alt */
    case 0x147: return 74;  /* Home */
    case 0x148: return 82;  /* Up */
    case 0x149: return 75;  /* Page Up */
    case 0x14b: return 80;  /* Left */
    case 0x14d: return 79;  /* Right */
    case 0x14f: return 77;  /* End */
    case 0x150: return 81;  /* Down */
    case 0x151: return 78;  /* Page Down */
    case 0x152: return 73;  /* Insert */
    case 0x153: return 76;  /* Delete */
    case 0x15b: return 227; /* left Meta */
    case 0x15c: return 231; /* right Meta */
    case 0x15d: return 101; /* Menu */
    default: return code >= 0 && code < 0x80 ? base[code] : 0;
  }
}

static void poll_input(void)
{
  int in[6];
  while (js_input(in))
  {
    if (in[0] || in[1])
      unix_input_mouse_motion(in[0], in[1]);
    if (in[2] >= 0)
      unix_input_mouse_button(0, in[2] != 0);
    if (in[3] >= 0)
      unix_input_mouse_button(1, in[3] != 0);
    if (in[4] > 0 && in[4] < 0x200)
    {
      int hid = pc_to_hid(in[4]);
      if (hid)
        unix_input_keyboard_key(hid, in[5] != 0, 0);
    }
  }
}

/* ------------------------------------------------------------------ timing, reset, speed */

extern "C" void uae_web_sleep(double seconds)
{
  if (seconds > 0)
    js_sleep(seconds);
  poll_input();
}

static double speed_t0;
static uae_u32 speed_frames0;

static void report_speed(void)
{
  double t = emscripten_get_now() / 1000.0;
  if (speed_t0 == 0 || vsync_counter < speed_frames0)
  {
    speed_t0 = t;
    speed_frames0 = vsync_counter;
    return;
  }
  if (t - speed_t0 < 1.0)
    return;
  double hz = vblank_hz > 1 ? vblank_hz : 50.0;
  double percent = (vsync_counter - speed_frames0) / (t - speed_t0) / hz * 100.0;
  js_speed((int)(percent + 0.5));
  speed_t0 = t;
  speed_frames0 = vsync_counter;
}

/* ------------------------------------------------------------------ sound */

static int audio_rate, audio_channels;
static uint16_t* audio_swap;
static int audio_swap_bytes;

extern "C" void uae_web_audio_open(int rate, int channels)
{
  audio_rate = rate;
  audio_channels = channels;
  js_audio_open(rate, channels);
}

extern "C" void uae_web_audio_write(const void* samples, int bytes)
{
  /* The page's ring buffer: drop this block rather than overrun it when more than 0.25 s is waiting. */
  if (js_audio_buffered() > audio_rate * audio_channels * 2 / 4)
    return;
  if (bytes > audio_swap_bytes)
  {
    uint16_t* p = (uint16_t*)realloc(audio_swap, bytes);
    if (!p)
      return;
    audio_swap = p;
    audio_swap_bytes = bytes;
  }
  const uint16_t* in = (const uint16_t*)samples;
  for (int i = 0; i < bytes / 2; i++)
    audio_swap[i] = (uint16_t)((in[i] << 8) | (in[i] >> 8));
  js_audio_enqueue(audio_swap, bytes);
}

/* ------------------------------------------------------------------ video (od-unix/video.h) */

static uint8_t* shown; /* RGBA, what the page has */
static int shown_w, shown_h;
static uint8_t* row_buf;
static int row_buf_len;

void unix_video_present(const struct unix_video_frame* f)
{
  if (!f || !f->pixels || f->pixbytes != 4 || f->width <= 0 || f->height <= 0)
    return;
  const int w = f->width, h = f->height, pitch = w * 4;
  const size_t size = (size_t)pitch * h;
  bool reopen = w != shown_w || h != shown_h;
  if (reopen)
  {
    uint8_t* p = (uint8_t*)realloc(shown, size);
    if (!p)
      return;
    shown = p;
    shown_w = w;
    shown_h = h;
  }
  if (row_buf_len < pitch)
  {
    row_buf = (uint8_t*)realloc(row_buf, pitch);
    row_buf_len = pitch;
  }
  int top = -1, bottom = 0;
  for (int y = 0; y < h; y++)
  {
    const uint8_t* src = f->pixels + (size_t)y * f->rowbytes;
    uint8_t* dst = shown + (size_t)y * pitch;
    for (int x = 0; x < w; x++)
    {
      row_buf[x * 4 + 0] = src[x * 4 + 2];
      row_buf[x * 4 + 1] = src[x * 4 + 1];
      row_buf[x * 4 + 2] = src[x * 4 + 0];
      row_buf[x * 4 + 3] = 255;
    }
    if (reopen || memcmp(dst, row_buf, pitch))
    {
      memcpy(dst, row_buf, pitch);
      if (top < 0)
        top = y;
      bottom = y + 1;
    }
  }
  if (reopen)
    js_video_open(w, h);
  if (top >= 0)
    js_blit(shown, (int)size, top, bottom, w, pitch);
}

int unix_video_poll(bool* quit_requested)
{
  if (quit_requested)
    *quit_requested = false;
  poll_input();
  if (js_consume_reset())
    uae_reset(0, 1);
  report_speed();
  return 0;
}

bool unix_video_setup(void)
{
  return true;
}

bool unix_video_init(int, int, int)
{
  multithread_enabled = 0;
  unix_input_set_mouse_active(true);
  return true;
}

void unix_video_shutdown(void) {}

int unix_video_poll_window_events(bool* quit_requested)
{
  if (quit_requested)
    *quit_requested = false;
  return 0;
}

bool unix_video_get_frame_area(int*, int*)
{
  return false;
}

void unix_video_set_title(const TCHAR*) {}

bool unix_video_set_window_mode(enum unix_video_window_mode, int, int, int, int)
{
  return false;
}

enum unix_video_window_mode unix_video_get_window_mode(void)
{
  return UNIX_VIDEO_WINDOWED;
}

float unix_video_get_display_refresh_rate(int)
{
  return 0.0f;
}

int unix_video_get_display_modes(int, struct unix_video_display_mode*, int)
{
  return 0;
}

/* The page captures the mouse; for the emulator it is always grabbed. */
void unix_video_set_mouse_grab(bool) {}

bool unix_video_get_mouse_grab(void)
{
  return true;
}

void unix_video_toggle_mouse_grab(void) {}

void unix_video_get_desktop(int* dw, int* dh, int* x, int* y, int* w, int* h)
{
  if (dw) *dw = 640;
  if (dh) *dh = 480;
  if (x) *x = 0;
  if (y) *y = 0;
  if (w) *w = 640;
  if (h) *h = 480;
}

int target_get_display(const TCHAR*)
{
  return -1;
}

const TCHAR* target_get_display_name(int, bool)
{
  return NULL;
}

/* Denise's drawing thread: off before drawing_init() runs (there are no threads in this build). */
__attribute__((constructor)) static void uae_web_init(void)
{
  multithread_enabled = 0;
}
