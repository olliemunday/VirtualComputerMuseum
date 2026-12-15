/* Web host for Genesis Plus GX (libretro core, libretro/libretro.c), linked into genesis.js by
 * emulators/genesis/vm/build-genesis-wasm.sh. A minimal libretro frontend: main() runs on the page's emulator worker
 * (3d-web/src/vm/worker.ts), plays the core one retro_run() at a time and calls back into the worker through
 * globalThis.workerApi (Infinite Mac style):
 *
 *   rom     /game.md (Mega Drive / Genesis, .md .bin .gen .smd .mdx), /game.sms (Master System), /game.gg (Game Gear) or
 *           /game.sg (SG-1000) in the worker's file system (VmDefinition.optionalFiles, the user's own; --rom NAME for
 *           another). The first one that exists is used. The core reads it through its own file code, by path, and picks
 *           the console from the LAST THREE CHARACTERS of that path (sms / ?gg / ?sg, anything else is a Mega Drive), so
 *           the name's extension is what makes a .sms file a Master System. Copier headers, .smd interleave and
 *           byte-swapped dumps are detected by the core.
 *   video   RGB565 (the core's 16 bpp renderer) -> RGBA at ONE fixed size for the whole run, so the 3D screen never
 *           changes shape. The size depends on the console, chosen once after the ROM is loaded:
 *             Mega Drive  320 x 224 (320 x 240 for a PAL console, or with --full). The core draws 256 or 320 wide
 *                         (H32 / H40: games switch) and 224 or 240 lines: 256-wide frames are stretched to 320 (a TV
 *                         shows both full width), lines are cropped or letterboxed to fit.
 *             Master Sys. 256 x 192 (256 x 224 with --full)
 *             Game Gear   160 x 144
 *           Pixel aspect: the picture is meant for a 4:3 screen (Game Gear: 10:9).
 *   sound   stereo S16 at 44100 Hz (the core's mixed FM + PSG + PCM output) -> workerApi.enqueueAudio, big-endian as
 *           3d-web/src/vm/audio-worklet.ts reads it. The worklet resamples (linear) to the AudioContext. Not a timing source.
 *   timing  one frame at a time on the wall clock at the core's rate (59.92 Hz NTSC, 49.70 Hz PAL Mega Drive; 60 / 50 Hz
 *           8-bit consoles), main() sleeps in workerApi.sleep (Atomics.wait on the worker: returns early when the page has
 *           input). No ASYNCIFY, no threads; the loop never returns to the worker's event loop, as every emulator here.
 *   input   every queued key event (PC scan codes from 3d-web/src/vm/pc-keys.ts PC_KEY_CODES), after each sleep and
 *           before each frame, into two pads' button bits, answered through the libretro input_state callback. Both
 *           ports are the core's default: a pad that is 3 or 6 buttons as the game asks (the core auto-detects).
 *   reset   workerApi.consumeReset() -> retro_reset() (the console's reset button).
 *   save    battery RAM / EEPROM (the core's SAVE_RAM: up to 64 KB, the part up to the last byte that is not 0xFF) is
 *           written to /battery.sav (VmDefinition.savedFiles keeps it in the browser) about once a second after it
 *           changes; /battery.sav is read back on start-up.
 *   speed   frames emulated in the last second as percent of real time -> workerApi.reportSpeed.
 *
 * Keyboard (positional; the Mega Drive buttons are the core's: libretro Y = A, B = B, A = C, L = X, X = Y, R = Z):
 *   pad 1  arrows = D-pad   Z = A   X = B   C = C   A = X   S = Y   D = Z   Enter = Start   Shift / Backspace = Mode
 *   pad 2  I J K L = D-pad  U = A   O = B   P = C   8 = X   9 = Y   0 = Z   ] = Start   [ = Mode
 *   On the 8-bit consoles button 1 is B (X key), button 2 is C (C key) and Start is Pause (Game Gear: Start).
 *
 * Arguments: --rom NAME  --full  --verbose  --opt key=value (a libretro core option, e.g. --opt genesis_plus_gx_ym2612=nuked;
 *            keys: see libretro/libretro_core_options.h, values as listed there)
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

/* The core's own state (core/system.h, core/vdp_ctrl.h): which console the ROM turned out to be, and its region. */
extern uint8_t system_hw;
extern uint8_t vdp_pal;
#define HW_16BIT(hw) (((hw) & 0x81) == 0x80) /* SYSTEM_MD / PICO / MCD, not the 8-bit-cartridge-in-an-MD modes */
#define HW_GG(hw) (((hw) & 0xfc) == 0x40)    /* SYSTEM_GG, SYSTEM_GGMS */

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
    case 0x2c: *id = RETRO_DEVICE_ID_JOYPAD_Y; return 0;      /* Z  = MD A */
    case 0x2d: *id = RETRO_DEVICE_ID_JOYPAD_B; return 0;      /* X  = MD B (8-bit button 1) */
    case 0x2e: *id = RETRO_DEVICE_ID_JOYPAD_A; return 0;      /* C  = MD C (8-bit button 2) */
    case 0x1e: *id = RETRO_DEVICE_ID_JOYPAD_L; return 0;      /* A  = MD X */
    case 0x1f: *id = RETRO_DEVICE_ID_JOYPAD_X; return 0;      /* S  = MD Y */
    case 0x20: *id = RETRO_DEVICE_ID_JOYPAD_R; return 0;      /* D  = MD Z */
    case 0x1c: case 0x11c: *id = RETRO_DEVICE_ID_JOYPAD_START; return 0; /* Enter, NumpadEnter */
    case 0x2a: case 0x36: case 0x0e: *id = RETRO_DEVICE_ID_JOYPAD_SELECT; return 0; /* Shift, Backspace = Mode */
    case 0x17: *id = RETRO_DEVICE_ID_JOYPAD_UP; return 1;     /* I */
    case 0x25: *id = RETRO_DEVICE_ID_JOYPAD_DOWN; return 1;   /* K */
    case 0x24: *id = RETRO_DEVICE_ID_JOYPAD_LEFT; return 1;   /* J */
    case 0x26: *id = RETRO_DEVICE_ID_JOYPAD_RIGHT; return 1;  /* L */
    case 0x16: *id = RETRO_DEVICE_ID_JOYPAD_Y; return 1;      /* U = A */
    case 0x18: *id = RETRO_DEVICE_ID_JOYPAD_B; return 1;      /* O = B */
    case 0x19: *id = RETRO_DEVICE_ID_JOYPAD_A; return 1;      /* P = C */
    case 0x09: *id = RETRO_DEVICE_ID_JOYPAD_L; return 1;      /* 8 = X */
    case 0x0a: *id = RETRO_DEVICE_ID_JOYPAD_X; return 1;      /* 9 = Y */
    case 0x0b: *id = RETRO_DEVICE_ID_JOYPAD_R; return 1;      /* 0 = Z */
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
static double fps = 59.92;   /* the core's frame rate; updated when the core changes it (SET_SYSTEM_AV_INFO) */
static double period = 1000.0 / 59.92;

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
      return true; /* data is NULL: a capability query */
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
    case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO: /* the core changed its frame rate (a PAL / NTSC switch) */
    {
      const struct retro_system_av_info* av = (const struct retro_system_av_info*)data;
      if (av->timing.fps > 20.0 && av->timing.fps < 130.0)
      {
        fps = av->timing.fps;
        period = 1000.0 / fps;
      }
      return true;
    }
    default:
      /* Everything else (core option lists, software framebuffer, VFS, game info ext, system / save directory,
         controller info, memory maps, variable updates, audio/video enable flags, audio buffer status ...):
         "not supported" gives the core its defaults. */
      return false;
  }
}

/* --- video: RGB565 -> RGBA at one fixed size */

static int out_w = 320, out_h = 224;
static uint32_t lut[65536]; /* RGB565 -> RGBA bytes (R, G, B, 0xff) */
static uint32_t picture[320 * 240];
static uint16_t xmap[320];  /* output column -> core column, for the current core frame width */
static unsigned xmap_w;

static void build_lut(void)
{
  for (uint32_t p = 0; p < 65536; p++)
  {
    const uint32_t r = (p >> 11) & 31, g = (p >> 5) & 63, b = p & 31;
    lut[p] = ((r << 3) | (r >> 2)) | (((g << 2) | (g >> 4)) << 8) | (((b << 3) | (b >> 2)) << 16) | 0xff000000u;
  }
}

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
  if (w < 1 || w > 640 || h < 1)
    return;
  if (w != xmap_w)
  {
    for (int x = 0; x < out_w; x++)
      xmap[x] = (uint16_t)(((unsigned)x * w) / (unsigned)out_w);
    xmap_w = w;
  }
  const int step = h >= 400 ? 2 : 1;       /* a doubled (interlace-rendered) frame: every other line */
  const int L = (int)h / step;             /* TV lines the core drew */
  const int top = (L - out_h) / 2;         /* lines cropped on top (negative: black bars) */
  const size_t stride = pitch >> 1;
  const uint16_t* src = (const uint16_t*)data;

  for (int oy = 0; oy < out_h; oy++)
  {
    uint32_t* dst = picture + (size_t)oy * out_w;
    const int ly = oy + top;
    if (ly < 0 || ly >= L)
    {
      for (int x = 0; x < out_w; x++)
        dst[x] = 0xff000000u;
      continue;
    }
    const uint16_t* row = src + (size_t)(ly * step) * stride;
    if ((int)w == out_w)
      for (int x = 0; x < out_w; x++)
        dst[x] = lut[row[x]];
    else
      for (int x = 0; x < out_w; x++)
        dst[x] = lut[row[xmap[x]]];
  }
  js_blit(picture, out_w * out_h * 4);
}

/* --- sound */

static int audio_rate = 44100;
static uint16_t swapped[2048]; /* 1024 stereo frames */

static size_t audio_batch(const int16_t* data, size_t frames)
{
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

static int file_exists(const char* path)
{
  FILE* f = fopen(path, "rb");
  if (!f)
    return 0;
  fclose(f);
  return 1;
}

/* Battery RAM / EEPROM: the core's SAVE_RAM as /battery.sav; the shadow copy is what is in the file. */
#define SAVE_MAX 0x10000
static uint8_t shadow[SAVE_MAX];
static uint8_t image[SAVE_MAX];
static size_t shadow_size;

static size_t save_image(void)
{
  const size_t n = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM); /* up to the last byte that is not 0xFF while running */
  const void* p = n ? retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) : NULL;
  if (!p || n > SAVE_MAX)
    return 0;
  memcpy(image, p, n);
  return n;
}

static void load_battery(const uint8_t* sav, size_t size)
{
  if (!sav || !size)
    return;
  const size_t n = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM); /* before the first frame: the full 64 KB, or 0 (no RAM) */
  void* p = n ? retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) : NULL;
  if (!p)
    return;
  if (size > n)
    size = n;
  memcpy(p, sav, size);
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
  const char* rom_name = NULL;
  int full = 0;
  for (int i = 1; i < argc; i++)
  {
    if (!strcmp(argv[i], "--rom") && i + 1 < argc)
      rom_name = argv[++i];
    else if (!strcmp(argv[i], "--full"))
      full = 1;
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

  /* The ROM: the console is chosen from the end of its name (see the header comment). */
  static const char* const names[] = { "game.md", "game.sms", "game.gg", "game.sg" };
  char path[256];
  if (rom_name)
    snprintf(path, sizeof path, "/%s", rom_name);
  else
  {
    path[0] = 0;
    for (unsigned i = 0; i < sizeof names / sizeof *names && !path[0]; i++)
    {
      char p[64];
      snprintf(p, sizeof p, "/%s", names[i]);
      if (file_exists(p))
        snprintf(path, sizeof path, "%s", p);
    }
  }
  if (!path[0] || !file_exists(path))
  {
    snprintf(path, sizeof path, "Mega Drive ROM not found: put the game (.md / .bin / .gen / .smd; or .sms, .gg, .sg) in 3d-web/vms/genesis/files/game.md (game.sms, game.gg, game.sg)");
    return idle(path);
  }
  size_t sav_size = 0;
  uint8_t* sav = read_file("/battery.sav", &sav_size);

  build_lut();
  retro_set_environment(environment);
  retro_set_video_refresh(video_refresh);
  retro_set_audio_sample(audio_sample);
  retro_set_audio_sample_batch(audio_batch);
  retro_set_input_poll(input_poll);
  retro_set_input_state(input_state);
  retro_init();

  struct retro_game_info game = { path, NULL, 0, NULL };
  if (!retro_load_game(&game))
  {
    char msg[320];
    snprintf(msg, sizeof msg, "%s: %s", path + 1, core_message[0] ? core_message : "the core could not load this ROM");
    return idle(msg);
  }
  load_battery(sav, sav_size);
  free(sav);

  /* The picture size for this console, fixed for the run. */
  if (HW_16BIT(system_hw))
  {
    out_w = 320;
    out_h = (vdp_pal || full) ? 240 : 224;
  }
  else if (HW_GG(system_hw))
  {
    out_w = 160;
    out_h = 144;
  }
  else
  {
    out_w = 256;
    out_h = full ? 224 : 192;
  }

  struct retro_system_av_info av;
  retro_get_system_av_info(&av);
  audio_rate = (int)lround(av.timing.sample_rate);
  fps = av.timing.fps;
  period = 1000.0 / fps;
  if (verbose)
    fprintf(stderr, "console 0x%02x %s, %.3f Hz, picture %dx%d, sound %d Hz\n", system_hw, vdp_pal ? "PAL" : "NTSC", fps, out_w, out_h, audio_rate);

  js_video_open(out_w, out_h);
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

    retro_run();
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
