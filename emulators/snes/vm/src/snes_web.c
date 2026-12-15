/* Web host for snes9x2010 (libretro core, libretro/libretro.c), linked into snes.js by emulators/snes/vm/build-snes-wasm.sh.
 * A minimal libretro frontend: main() runs on the page's emulator worker (3d-web/src/vm/worker.ts), plays the core one
 * retro_run() at a time and calls back into the worker through globalThis.workerApi (Infinite Mac style):
 *
 *   rom     /game.sfc in the worker's file system (VmDefinition.optionalFiles, the user's own; --rom NAME for another),
 *           read whole and handed to retro_load_game from memory with no path (so the core never looks for MSU-1 /
 *           HD-pack files). Any .sfc / .smc (copier header is detected by the core) / .fig / .swc.
 *   video   the core draws RGB565 at 256 or 512 wide and 224 / 239 lines (448 / 478 when interlaced). The page gets one
 *           fixed RGBA size for the whole run, so the 3D screen never changes shape:
 *             default   256 x 224 (what a TV showed): 239-line frames lose 7 lines on top and 8 at the bottom, 512-wide
 *                       and interlaced frames are averaged down (the 2-tap blur a composite cable gave pseudo-hires).
 *             --full    256 x 239: 224-line frames get black bars (7 on top, 8 below).
 *             --hires   512 x 448 (or 512 x 478 with --full): lores frames are doubled, hires / interlaced kept as is.
 *           The pixel aspect of the SNES is 8:7, so the screen mesh wants 4:3 of the 256-wide picture.
 *   sound   stereo S16 at the core's rate (32040 Hz; ~32550 Hz on the ~70 carts with the APU speedup hack) ->
 *           workerApi.enqueueAudio, big-endian as 3d-web/src/vm/audio-worklet.ts reads it. The worklet resamples
 *           (linear) to the AudioContext, as for every port here. Not a timing source.
 *   timing  one frame at a time on the wall clock at the core's rate (60.0988 Hz NTSC, 50.0070 Hz PAL; region from the
 *           ROM; an interlaced picture is two fields per retro_run, so that call is given two periods); main() sleeps in workerApi.sleep (Atomics.wait on the worker: returns early when the page has input).
 *           No ASYNCIFY, no threads; the loop never returns to the worker's event loop, as every emulator here.
 *   input   every queued key event (PC scan codes from 3d-web/src/vm/pc-keys.ts PC_KEY_CODES), after each sleep and
 *           before each frame, into two pads' button bits, answered through the libretro input_state callback.
 *   reset   workerApi.consumeReset() -> retro_reset() (the console's reset button).
 *   save    battery RAM (Memory.SRAM, then the 20-byte S-RTC / SPC7110 clock if the cart has one) is written to
 *           /battery.sav (VmDefinition.savedFiles keeps it in the browser) about once a second after it changes;
 *           /battery.sav is read back on start-up.
 *   speed   frames emulated in the last second as percent of real time -> workerApi.reportSpeed.
 *
 * Keyboard (the pad is positional, like nes_web.cpp):
 *   pad 1  arrows = D-pad   Z = B   X = A   A = Y   S = X   Q = L   W = R   Enter = Start   Shift / Backspace = Select
 *   pad 2  I J K L = D-pad  U = B   O = A   8 = Y   9 = X   7 = L   0 = R   ] = Start   [ = Select
 *
 * Arguments: --rom NAME  --full  --hires  --verbose  --opt key=value (a libretro core option, e.g.
 *            --opt snes9x_2010_region=pal --opt snes9x_2010_audio_interpolation=cubic; keys: see libretro/libretro_core_options.h)
 */
#include <emscripten.h>
#include <libretro.h>
#include <math.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* The core's entry points (libretro/libretro.c). */
void retro_set_environment(retro_environment_t);
void retro_set_video_refresh(retro_video_refresh_t);
void retro_set_audio_sample(retro_audio_sample_t);
void retro_set_audio_sample_batch(retro_audio_sample_batch_t);
void retro_set_input_poll(retro_input_poll_t);
void retro_set_input_state(retro_input_state_t);
void retro_init(void);
bool retro_load_game(const struct retro_game_info*);
void retro_get_system_av_info(struct retro_system_av_info*);
void retro_run(void);
void retro_reset(void);
void* retro_get_memory_data(unsigned);
size_t retro_get_memory_size(unsigned);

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

static unsigned pad_state[2]; /* bit (1 << RETRO_DEVICE_ID_JOYPAD_x) */

/* PC scan code (set 1; extended keys 0x100 | code) -> pad (0 or 1) and RETRO_DEVICE_ID_JOYPAD_x, or -1. */
static int pad_key(int code, int* id)
{
  switch (code)
  {
    case 0x148: *id = RETRO_DEVICE_ID_JOYPAD_UP; return 0;
    case 0x150: *id = RETRO_DEVICE_ID_JOYPAD_DOWN; return 0;
    case 0x14b: *id = RETRO_DEVICE_ID_JOYPAD_LEFT; return 0;
    case 0x14d: *id = RETRO_DEVICE_ID_JOYPAD_RIGHT; return 0;
    case 0x2c: *id = RETRO_DEVICE_ID_JOYPAD_B; return 0;      /* Z */
    case 0x2d: *id = RETRO_DEVICE_ID_JOYPAD_A; return 0;      /* X */
    case 0x1e: *id = RETRO_DEVICE_ID_JOYPAD_Y; return 0;      /* A */
    case 0x1f: *id = RETRO_DEVICE_ID_JOYPAD_X; return 0;      /* S */
    case 0x10: *id = RETRO_DEVICE_ID_JOYPAD_L; return 0;      /* Q */
    case 0x11: *id = RETRO_DEVICE_ID_JOYPAD_R; return 0;      /* W */
    case 0x1c: case 0x11c: *id = RETRO_DEVICE_ID_JOYPAD_START; return 0; /* Enter, NumpadEnter */
    case 0x2a: case 0x36: case 0x0e: *id = RETRO_DEVICE_ID_JOYPAD_SELECT; return 0; /* Shift, Backspace */
    case 0x17: *id = RETRO_DEVICE_ID_JOYPAD_UP; return 1;     /* I */
    case 0x25: *id = RETRO_DEVICE_ID_JOYPAD_DOWN; return 1;   /* K */
    case 0x24: *id = RETRO_DEVICE_ID_JOYPAD_LEFT; return 1;   /* J */
    case 0x26: *id = RETRO_DEVICE_ID_JOYPAD_RIGHT; return 1;  /* L */
    case 0x16: *id = RETRO_DEVICE_ID_JOYPAD_B; return 1;      /* U */
    case 0x18: *id = RETRO_DEVICE_ID_JOYPAD_A; return 1;      /* O */
    case 0x09: *id = RETRO_DEVICE_ID_JOYPAD_Y; return 1;      /* 8 */
    case 0x0a: *id = RETRO_DEVICE_ID_JOYPAD_X; return 1;      /* 9 */
    case 0x08: *id = RETRO_DEVICE_ID_JOYPAD_L; return 1;      /* 7 */
    case 0x0b: *id = RETRO_DEVICE_ID_JOYPAD_R; return 1;      /* 0 */
    case 0x1b: *id = RETRO_DEVICE_ID_JOYPAD_START; return 1;  /* ] */
    case 0x1a: *id = RETRO_DEVICE_ID_JOYPAD_SELECT; return 1; /* [ */
    default: return -1;
  }
}

/* Two host keys can hold the same button (Shift and Backspace), so each is counted. */
static uint8_t held[2][16];

static void key_event(int code, int down)
{
  int id;
  const int pad = pad_key(code, &id);
  if (pad < 0)
    return;
  if (down)
    held[pad][id] += held[pad][id] < 255;
  else if (held[pad][id])
    held[pad][id]--;
  if (held[pad][id])
    pad_state[pad] |= 1u << id;
  else
    pad_state[pad] &= ~(1u << id);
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

/* ------------------------------------------------------------------ libretro callbacks */

#define MAX_OPTS 16
static struct { const char* key; const char* value; } opts[MAX_OPTS];
static int n_opts;
static int verbose;
static char core_message[256];

static void log_printf(enum retro_log_level level, const char* fmt, ...)
{
  if (level < RETRO_LOG_WARN && !verbose)
    return;
  va_list ap;
  va_start(ap, fmt);
  vfprintf(stderr, fmt, ap);
  va_end(ap);
}

static bool environment(unsigned cmd, void* data)
{
  switch (cmd)
  {
    case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
      return *(const enum retro_pixel_format*)data == RETRO_PIXEL_FORMAT_RGB565;
    case RETRO_ENVIRONMENT_GET_INPUT_BITMASKS:
      return true;
    case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:
      ((struct retro_log_callback*)data)->log = log_printf;
      return true;
    case RETRO_ENVIRONMENT_GET_VARIABLE:
    {
      struct retro_variable* var = (struct retro_variable*)data;
      for (int i = 0; i < n_opts; i++)
        if (!strcmp(opts[i].key, var->key))
        {
          var->value = opts[i].value;
          return true;
        }
      var->value = NULL; /* the core's own default */
      return false;
    }
    case RETRO_ENVIRONMENT_SET_MESSAGE:
      snprintf(core_message, sizeof core_message, "%s", ((const struct retro_message*)data)->msg);
      return true;
    default:
      /* Everything else (core option lists, software framebuffer, VFS, game info ext, subsystems, controller info,
         memory maps, variable updates, audio/video enable flags ...): "not supported" gives the core its defaults. */
      return false;
  }
}

/* --- video: RGB565 -> RGBA at one fixed size */

static int out_scale = 1;   /* 1: 256 wide, 2: 512 wide */
static int out_lines = 224; /* 224 or 239 (x out_scale) */
static uint32_t lut[65536]; /* RGB565 -> RGBA bytes (R, G, B, 0xff) */
static uint32_t picture[512 * 478];

static void build_lut(void)
{
  for (uint32_t p = 0; p < 65536; p++)
  {
    const uint32_t r = (p >> 11) & 31, g = (p >> 5) & 63, b = p & 31;
    lut[p] = ((r << 3) | (r >> 2)) | (((g << 2) | (g >> 4)) << 8) | (((b << 3) | (b >> 2)) << 16) | 0xff000000u;
  }
}

/* Exact per-channel floor((a + b) / 2) of two RGB565 pixels. */
static inline uint16_t avg565(uint16_t a, uint16_t b)
{
  return (uint16_t)(((a & 0xF7DEu) >> 1) + ((b & 0xF7DEu) >> 1) + (a & b & 0x0821u));
}

static int have_frame;

static void video_refresh(const void* data, unsigned w, unsigned h, size_t pitch)
{
  if (!data) /* a skipped frame: keep the picture */
    return;
  if (verbose)
  {
    static unsigned last_w, last_h;
    if (w != last_w || h != last_h)
      fprintf(stderr, "core frame %ux%u (pitch %zu)\n", w, h, pitch);
    last_w = w;
    last_h = h;
  }
  const int interlaced = h >= 400; /* 448 or 478 lines: two fields in one frame */
  const int wide = w >= 512;
  const int L = interlaced ? (int)(h >> 1) : (int)h; /* TV lines: 224 or 239 */
  const int top = (L - out_lines) / 2;               /* lines cropped on top (negative: black bars) */
  const int OW = 256 * out_scale, OH = out_lines * out_scale;
  const size_t stride = pitch >> 1;
  const uint16_t* src = (const uint16_t*)data;

  for (int oy = 0; oy < OH; oy++)
  {
    uint32_t* dst = picture + (size_t)oy * OW;
    const int ly = oy / out_scale + top;
    if (ly < 0 || ly >= L)
    {
      for (int x = 0; x < OW; x++)
        dst[x] = 0xff000000u;
      continue;
    }
    if (out_scale == 1)
    {
      const uint16_t* r0 = src + (size_t)(interlaced ? 2 * ly : ly) * stride;
      const uint16_t* r1 = interlaced ? r0 + stride : r0;
      if (!wide && !interlaced)
        for (int x = 0; x < 256; x++)
          dst[x] = lut[r0[x]];
      else if (wide && !interlaced)
        for (int x = 0; x < 256; x++)
          dst[x] = lut[avg565(r0[2 * x], r0[2 * x + 1])];
      else if (!wide)
        for (int x = 0; x < 256; x++)
          dst[x] = lut[avg565(r0[x], r1[x])];
      else
        for (int x = 0; x < 256; x++)
          dst[x] = lut[avg565(avg565(r0[2 * x], r0[2 * x + 1]), avg565(r1[2 * x], r1[2 * x + 1]))];
    }
    else
    {
      const uint16_t* row = src + (size_t)(interlaced ? 2 * ly + (oy & 1) : ly) * stride;
      if (wide)
        for (int x = 0; x < 512; x++)
          dst[x] = lut[row[x]];
      else
        for (int x = 0; x < 512; x++)
          dst[x] = lut[row[x >> 1]];
    }
  }
  js_blit(picture, OW * OH * 4);
  have_frame = 1;
}

/* --- sound */

static int audio_rate = 32040;
static uint16_t swapped[2048]; /* 1024 stereo frames */
static size_t run_audio_frames; /* sound frames the current retro_run() produced: how much emulated time it covered */

static size_t audio_batch(const int16_t* data, size_t frames)
{
  run_audio_frames += frames;
  /* The page's ring buffer: drop this batch rather than overrun it when more than 0.25 s is waiting (the sound output
     starts late, or the page's clock runs slower than ours). 0.25 s of stereo S16 is `rate` bytes. */
  if (js_audio_buffered() > audio_rate)
    return frames;
  const uint16_t* in = (const uint16_t*)data;
  size_t left = frames;
  while (left)
  {
    const size_t n = left > 1024 ? 1024 : left;
    for (size_t i = 0; i < n * 2; i++)
      swapped[i] = (uint16_t)((in[i] << 8) | (in[i] >> 8));
    js_audio_enqueue(swapped, (int)(n * 4));
    in += n * 2;
    left -= n;
  }
  return frames;
}

static void audio_sample(int16_t l, int16_t r)
{
  const int16_t pair[2] = { l, r };
  audio_batch(pair, 1);
}

/* --- input */

static void input_poll(void) {}

static int16_t input_state(unsigned port, unsigned device, unsigned index, unsigned id)
{
  if (port > 1 || device != RETRO_DEVICE_JOYPAD || index != 0)
    return 0;
  if (id == RETRO_DEVICE_ID_JOYPAD_MASK)
    return (int16_t)pad_state[port];
  return id < 16 ? (int16_t)((pad_state[port] >> id) & 1) : 0;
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

/* Battery RAM: SRAM then the cart's clock registers, as one /battery.sav; the shadow copy is what is in the file. */
#define SAVE_MAX (0x20000 + 64)
static uint8_t shadow[SAVE_MAX];
static uint8_t image[SAVE_MAX];
static size_t shadow_size;

static size_t save_image(void)
{
  size_t n = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM), r = retro_get_memory_size(RETRO_MEMORY_RTC);
  if (n + r > SAVE_MAX)
    return 0;
  if (n)
    memcpy(image, retro_get_memory_data(RETRO_MEMORY_SAVE_RAM), n);
  if (r)
    memcpy(image + n, retro_get_memory_data(RETRO_MEMORY_RTC), r);
  return n + r;
}

static void load_battery(const uint8_t* sav, size_t size)
{
  const size_t n = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM), r = retro_get_memory_size(RETRO_MEMORY_RTC);
  if (!sav || !size)
    return;
  if (size > n + r)
    size = n + r;
  const size_t sram = size < n ? size : n;
  if (sram)
    memcpy(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM), sav, sram);
  if (size > n)
    memcpy(retro_get_memory_data(RETRO_MEMORY_RTC), sav + n, size - n);
  shadow_size = size;
  memcpy(shadow, sav, size);
}

static void save_battery(void)
{
  const size_t n = save_image();
  if (!n)
    return;
  if (shadow_size == n && !memcmp(shadow, image, n))
    return;
  FILE* f = fopen("/battery.sav", "wb");
  if (!f)
    return;
  fwrite(image, 1, n, f);
  fclose(f);
  shadow_size = n;
  memcpy(shadow, image, n);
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
  const char* rom_name = "game.sfc";
  int full = 0, hires = 0;
  for (int i = 1; i < argc; i++)
  {
    if (!strcmp(argv[i], "--rom") && i + 1 < argc)
      rom_name = argv[++i];
    else if (!strcmp(argv[i], "--full"))
      full = 1;
    else if (!strcmp(argv[i], "--hires"))
      hires = 1;
    else if (!strcmp(argv[i], "--verbose"))
      verbose = 1;
    else if (!strcmp(argv[i], "--opt") && i + 1 < argc && n_opts < MAX_OPTS)
    {
      char* kv = argv[++i];
      char* eq = strchr(kv, '=');
      if (eq)
      {
        *eq = 0;
        opts[n_opts].key = kv;
        opts[n_opts++].value = eq + 1;
      }
    }
  }
  out_scale = hires ? 2 : 1;
  out_lines = full ? 239 : 224;

  char path[256];
  size_t rom_size = 0, sav_size = 0;
  snprintf(path, sizeof path, "/%s", rom_name);
  uint8_t* rom = read_file(path, &rom_size);
  if (!rom)
  {
    snprintf(path, sizeof path, "SNES ROM not found: put the game (.sfc / .smc) in 3d-web/vms/snes/files/%s", rom_name);
    return idle(path);
  }
  uint8_t* sav = read_file("/battery.sav", &sav_size);

  build_lut();
  retro_set_environment(environment);
  retro_set_video_refresh(video_refresh);
  retro_set_audio_sample(audio_sample);
  retro_set_audio_sample_batch(audio_batch);
  retro_set_input_poll(input_poll);
  retro_set_input_state(input_state);
  retro_init();

  struct retro_game_info game = { NULL, rom, rom_size, NULL };
  if (!retro_load_game(&game))
  {
    snprintf(path, sizeof path, "%s: %s", rom_name, core_message[0] ? core_message : "the core could not load this ROM");
    return idle(path);
  }
  /* The core keeps its own copy of the image in Memory.ROM; `rom` stays (a few MB) in case it reads the stream again. */
  load_battery(sav, sav_size);
  free(sav);

  struct retro_system_av_info av;
  retro_get_system_av_info(&av);
  audio_rate = (int)lround(av.timing.sample_rate);
  const double period = 1000.0 / av.timing.fps;

  js_video_open(256 * out_scale, out_lines * out_scale);
  js_audio_open(audio_rate, 2);

  double next = emscripten_get_now();
  double second = next;
  int frames = 0, total = 0;

  for (;;)
  {
    while (poll_input())
      ;
    if (js_consume_reset())
      retro_reset();

    run_audio_frames = 0;
    retro_run();

    /* One retro_run() is one frame, except when the game is interlaced (448 / 478 lines): the core then runs both fields
       inside one call and shows one picture for the two, so it has covered two periods of emulated time. The sound it
       produced tells how many (about rate / fps frames a field); the clock below advances by that many periods. */
    int fields = (int)(run_audio_frames * av.timing.fps / av.timing.sample_rate + 0.5);
    if (fields < 1)
      fields = 1;
    else if (fields > 4)
      fields = 4;
    frames += fields;
    if (++total % 60 == 0)
      save_battery();

    double now = emscripten_get_now();
    if (now - second >= 1000.0)
    {
      js_speed((int)lround(frames * period * 100.0 / (now - second)));
      frames = 0;
      second = now;
    }

    next += period * fields;
    if (next < now - 100.0)
      next = now; /* fell behind (a hidden tab, a stall): carry on from here instead of running flat out to catch up */
    wait_until(next);
  }
  return 0;
}
