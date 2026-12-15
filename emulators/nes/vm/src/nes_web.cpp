/* Web host for Nestopia's core (nes_core.cpp), linked into nes.js by emulators/nes/vm/build-nes-wasm.sh. main() runs on
 * the page's emulator worker (3d-web/src/vm/worker.ts) and calls back into it through globalThis.workerApi:
 *
 *   rom     /game.nes in the worker's file system (VmDefinition.optionalFiles, the user's own; --rom NAME for another),
 *           read whole into one buffer and handed to nes_load. /NstDatabase.xml (Nestopia's image database, optional)
 *           is loaded first if present: it fixes headers, regions and battery sizes of known dumps.
 *   video   256 x 240 RGBA (--overscan N crops N lines top and bottom) -> workerApi.blit, every frame, whole frame.
 *   sound   48 kHz mono S16, big-endian as 3d-web/src/vm/audio-worklet.ts reads it -> workerApi.enqueueAudio. Not a
 *           timing source.
 *   timing  one frame at a time at 60.0988 Hz (NTSC) or 50.007 Hz (PAL) on the wall clock; between frames main() sleeps
 *           in workerApi.sleep (Atomics.wait on the worker: returns early when the page has input). No ASYNCIFY, no
 *           threads; the loop never returns to the worker's event loop, as every emulator here.
 *   input   every queued key event (PC scan codes from 3d-web/src/vm/pc-keys.ts PC_KEY_CODES), after each sleep and
 *           before each frame, into the two pads' button bits.
 *   reset   workerApi.consumeReset() -> the console's reset button (soft reset).
 *   save    the cartridge's battery RAM is written to /battery.sav (VmDefinition.savedFiles keeps it in the browser)
 *           about once a second after it changes; /battery.sav is read back on start-up.
 *   speed   frames emulated in the last second as percent of real time -> workerApi.reportSpeed.
 *
 * Keyboard (the pad is positional, like the PlayStation's in swanstation_main.c):
 *   pad 1  arrows = D-pad   Z = B   X = A   Enter = Start   Shift / Backspace = Select
 *   pad 2  I J K L = D-pad  U = B   O = A   ] = Start   [ = Select
 *
 * Arguments: --rom NAME  --db NAME  --ntsc | --pal  --overscan N
 */
#include <emscripten.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "nes_core.h"

/* ------------------------------------------------------------------ workerApi */

EM_JS(void, js_video_open, (int w, int h), { workerApi.didOpenVideo(w, h); });
EM_JS(void, js_blit, (const void* p, int size), { workerApi.blit(p, size); });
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
EM_JS(void, js_error, (const char* text), { workerApi.reportError(UTF8ToString(text)); });

/* ------------------------------------------------------------------ input */

static unsigned pad_state[2];

/* PC scan code (set 1; extended keys 0x100 | code) -> pad (0 or 1) and button bit, or -1. */
static int pad_key(int code, unsigned* bit)
{
  switch (code)
  {
    case 0x148: *bit = NES_PAD_UP; return 0;
    case 0x150: *bit = NES_PAD_DOWN; return 0;
    case 0x14b: *bit = NES_PAD_LEFT; return 0;
    case 0x14d: *bit = NES_PAD_RIGHT; return 0;
    case 0x2c: *bit = NES_PAD_B; return 0;      /* Z */
    case 0x2d: *bit = NES_PAD_A; return 0;      /* X */
    case 0x1c: case 0x11c: *bit = NES_PAD_START; return 0; /* Enter, NumpadEnter */
    case 0x2a: case 0x36: case 0x0e: *bit = NES_PAD_SELECT; return 0; /* Shift, Backspace */
    case 0x17: *bit = NES_PAD_UP; return 1;     /* I */
    case 0x25: *bit = NES_PAD_DOWN; return 1;   /* K */
    case 0x24: *bit = NES_PAD_LEFT; return 1;   /* J */
    case 0x26: *bit = NES_PAD_RIGHT; return 1;  /* L */
    case 0x16: *bit = NES_PAD_B; return 1;      /* U */
    case 0x18: *bit = NES_PAD_A; return 1;      /* O */
    case 0x1b: *bit = NES_PAD_START; return 1;  /* ] */
    case 0x1a: *bit = NES_PAD_SELECT; return 1; /* [ */
    default: return -1;
  }
}

/* Two host keys can hold the same button (Shift and Backspace), so each is counted. */
static uint8_t held[2][8];

static void key_event(int code, int down)
{
  unsigned bit;
  const int pad = pad_key(code, &bit);
  if (pad < 0)
    return;
  int i = 0;
  while (!((bit >> i) & 1))
    i++;
  if (down)
    held[pad][i] += held[pad][i] < 255;
  else if (held[pad][i])
    held[pad][i]--;
  if (held[pad][i])
    pad_state[pad] |= bit;
  else
    pad_state[pad] &= ~bit;
  nes_set_pad(pad, pad_state[pad]);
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

/* ------------------------------------------------------------------ files */

static uint8_t* read_file(const char* path, size_t* size)
{
  FILE* f = fopen(path, "rb");
  if (!f)
    return NULL;
  fseek(f, 0, SEEK_END);
  long n = ftell(f);
  fseek(f, 0, SEEK_SET);
  uint8_t* data = n > 0 ? (uint8_t*)malloc((size_t)n) : NULL;
  if (data && fread(data, 1, (size_t)n, f) != (size_t)n)
  {
    free(data);
    data = NULL;
  }
  fclose(f);
  *size = data ? (size_t)n : 0;
  return data;
}

/* Battery RAM: shadow copy of what is in /battery.sav, compared about once a second. */
static uint8_t* shadow;
static size_t shadow_size;

static void save_battery(void)
{
  uint8_t* ram = nes_battery();
  const size_t n = nes_battery_size();
  if (!ram || !n)
    return;
  if (shadow && shadow_size == n && !memcmp(shadow, ram, n))
    return;
  FILE* f = fopen("/battery.sav", "wb");
  if (!f)
    return;
  fwrite(ram, 1, n, f);
  fclose(f);
  if (shadow_size != n)
  {
    free(shadow);
    shadow = (uint8_t*)malloc(n);
    shadow_size = shadow ? n : 0;
  }
  if (shadow)
    memcpy(shadow, ram, n);
}

/* ------------------------------------------------------------------ main loop */

/* Sleeps (taking input as it comes) until the wall clock reaches `deadline` (ms). */
static void wait_until(double deadline)
{
  for (;;)
  {
    double left = deadline - emscripten_get_now();
    if (left <= 0.3)
      return;
    js_sleep(left / 1000.0);
    while (poll_input())
      ;
  }
}

static int idle(const char* message)
{
  js_error(message);
  for (;;)
  {
    js_sleep(1.0);
    while (poll_input())
      ;
  }
  return 1;
}

int main(int argc, char** argv)
{
  const char* rom_name = "game.nes";
  const char* db_name = "NstDatabase.xml";
  int region = NES_REGION_AUTO, overscan = 0;
  for (int i = 1; i < argc; i++)
  {
    if (!strcmp(argv[i], "--rom") && i + 1 < argc)
      rom_name = argv[++i];
    else if (!strcmp(argv[i], "--db") && i + 1 < argc)
      db_name = argv[++i];
    else if (!strcmp(argv[i], "--ntsc"))
      region = NES_REGION_NTSC;
    else if (!strcmp(argv[i], "--pal"))
      region = NES_REGION_PAL;
    else if (!strcmp(argv[i], "--overscan") && i + 1 < argc)
      overscan = atoi(argv[++i]);
  }
  if (overscan < 0 || overscan > 32)
    overscan = 0;

  char path[256];
  size_t rom_size = 0, db_size = 0, sav_size = 0;
  snprintf(path, sizeof path, "/%s", rom_name);
  uint8_t* rom = read_file(path, &rom_size);
  if (!rom)
  {
    snprintf(path, sizeof path, "NES ROM not found: put the game (an iNES .nes file) in 3d-web/vms/nes/files/%s", rom_name);
    return idle(path);
  }
  snprintf(path, sizeof path, "/%s", db_name);
  uint8_t* db = read_file(path, &db_size);
  if (db)
  {
    nes_load_database(db, db_size);
    free(db);
  }
  uint8_t* sav = read_file("/battery.sav", &sav_size);
  nes_set_battery(sav, sav_size);
  if (nes_load(rom, rom_size, region))
  {
    snprintf(path, sizeof path, "%s: %s", rom_name, nes_error());
    return idle(path);
  }
  nes_set_battery(NULL, 0);
  free(rom);
  free(sav);

  const int height = NES_HEIGHT - 2 * overscan;
  js_video_open(NES_WIDTH, height);
  js_audio_open(NES_AUDIO_RATE, 1);

  const double period = 1000.0 / nes_fps();
  double next = emscripten_get_now();
  double second = next;
  int frames = 0, total = 0;
  static int16_t swapped[1024];

  for (;;)
  {
    while (poll_input())
      ;
    if (js_consume_reset())
      nes_reset(0);

    nes_run_frame();

    js_blit(nes_framebuffer() + overscan * NES_WIDTH, NES_WIDTH * height * 4);

    /* The page's ring buffer: drop this frame's samples rather than overrun it when more than 0.25 s is waiting
       (the sound output starts late, or the page's clock runs slower than ours). */
    const int n = nes_audio_samples();
    if (n > 0 && js_audio_buffered() <= NES_AUDIO_RATE * 2 / 4)
    {
      const uint16_t* in = (const uint16_t*)nes_audio();
      uint16_t* out = (uint16_t*)swapped;
      for (int i = 0; i < n; i++)
        out[i] = (uint16_t)((in[i] << 8) | (in[i] >> 8));
      js_audio_enqueue(swapped, n * 2);
    }

    frames++;
    if (++total % 60 == 0)
      save_battery();

    double now = emscripten_get_now();
    if (now - second >= 1000.0)
    {
      js_speed((int)lround(frames * period * 100.0 / (now - second)));
      frames = 0;
      second = now;
    }

    next += period;
    if (next < now - 100.0)
      next = now; /* fell behind (a hidden tab, a stall): carry on from here instead of running flat out to catch up */
    wait_until(next);
  }
  return 0;
}
