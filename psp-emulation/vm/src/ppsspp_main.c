/* Frontend for the PPSSPP libretro core (external-sources/ppsspp/libretro), linked statically (wasm).
 * Adapted from ps1-emulation/vm/src/swanstation_main.c.
 *
 * Two hosts, picked at compile time:
 *
 *   headless (default; Node with NODERAWFS): benchmark and smoke test
 *     ppsspp [--cpu=MODE] [--ppm=out.ppm] [--warmup=N] [--quiet] [--nand=DIR] [--install-firmware=PBP]
 *            [--shots=S1,S2,..] [--shot-prefix=P] [--press=S:BTN,..] [content|-] [frames]
 *       content  .prx/.elf/.pbp/.iso/.cso (a pspautotests test, a homebrew demo, ...). Without content (or "-")
 *                and with a firmware installed in --nand, it boots the XMB (flash0/vsh/module/vshmain.prx).
 *       frames   frames to run and time (default 600, or up to the last --shots), after --warmup frames (default 0)
 *       MODE     "IR JIT" (the IR interpreter, default) | Interpreter
 *       --nand=DIR             the NAND root (flash0, flash1); default <save dir>/PSP/NAND
 *       --threads=N            SoftGPU drawing threads, pthread builds only (default 4, max 7; 0: on the
 *                              emulation thread); the single-threaded builds ignore it
 *       --install-firmware=PBP unpacks an official updater's firmware (EBOOT.PBP) into the NAND first
 *       --shots=5,10,20        writes P<seconds>s.ppm at these emulated seconds (P = --shot-prefix, default "shot_")
 *       --press=25:right,..    holds a button for 0.2 emulated s at these seconds (up down left right cross
 *                              circle square triangle start select l r)
 *     The emulated program's stdout/stderr (sceIoWrite to fd 1/2, Kprintf) goes to stdout, so a
 *     pspautotests test can be diffed against its .expected file. VERBOSE=1 shows the core's log.
 *     It stops early when the program exits (sceKernelExitGame: the core asks for SHUTDOWN).
 *
 *   web (-DPP_WEB_HOST): main() runs on the page's emulator worker (3d-web/src/vm/worker.ts) and talks
 *     to it through globalThis.workerApi: video, audio, input (PSP buttons and the analog stick from the
 *     keyboard), real-time pacing with workerApi.sleep(), and content from workerApi.disks (read
 *     through a libretro VFS) or the Emscripten FS.
 *     ppsspp [--cpu=MODE] [--threads=N] [--max-frames=N] [--nand=DIR] [--install-firmware=PBP] [--xmb] [content]
 *     --xmb boots the XMB from the NAND's firmware (installed first from --install-firmware) instead of the
 *     content; the NAND is handed to workerApi.storeTree after an install and every few seconds, so the page
 *     can keep it (3d-web/src/psp-picker.ts). Without content or a firmware it shows a "no game" card.
 */
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#include "libretro.h"

#ifdef PP_WEB_HOST
#include <emscripten.h>
#ifdef __EMSCRIPTEN_PTHREADS__
#include <emscripten/threading.h>
#endif
#endif

/* ------------------------------------------------------------------ state */

static enum retro_pixel_format pixfmt = RETRO_PIXEL_FORMAT_0RGB1555;
static const char* opt_cpu = "IR JIT";
static const char* system_dir = "/tmp/ppsspp-system";
static const char* save_dir = "/tmp/ppsspp-save";
static double fps = 59.94;
static bool verbose, quiet;
static bool shutdown_requested;
static const char* nand_dir;
static int render_threads = -1; /* --threads=N: SoftGPU drawing threads (pthread build); -1: the core's default */

/* The core's frontend API (libretro/libretro.cpp, __EMSCRIPTEN__). */
void ppsspp_set_nand_root(const char* dir);
void ppsspp_set_render_threads(int n);
int ppsspp_install_firmware(const char* updater, char* msg, int msg_size);
int ppsspp_installed_firmware(char* version, int size);

/* Last frame as RGBA8888. */
static uint8_t* rgba;
static unsigned rgba_w, rgba_h;
static bool frame_new;

/* Audio of the current frame, S16 stereo interleaved (host order). */
static int16_t audio_buf[48000];
static size_t audio_frames;

/* PSP buttons: bit per RETRO_DEVICE_ID_JOYPAD_*; the left analog stick, -32767..32767. */
static uint16_t pad_bits;
/* Buttons pressed since the last frames ran: a key pressed and released between two frames (one input
   hand-over can carry both) still shows as held for PAD_LATCH_FRAMES frames, so the guest sees the press. */
static uint16_t pad_latch;
static int pad_latch_frames;
#define PAD_LATCH_FRAMES 3
static int16_t analog_x, analog_y;

/* ------------------------------------------------------------------ libretro callbacks */

static void log_cb(enum retro_log_level level, const char* fmt, ...)
{
  char line[2048];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(line, sizeof(line), fmt, ap);
  va_end(ap);
  /* What the emulated program writes to stdout/stderr/tty is logged by sceIo as
     "[PRINTF] stdout: text" (Core/HLE/sceIo.cpp __IoWriteToHostOutput): print the text itself. */
  const char* out = NULL;
  if (!strncmp(line, "[PRINTF] ", 9))
  {
    out = line + 9;
    if (!strncmp(out, "stdout: ", 8) || !strncmp(out, "stderr: ", 8))
      out += 8;
    else if (!strncmp(out, "tty: ", 5))
      out += 5;
  }
  if (out && !verbose)
  {
    fputs(out, stdout);
    if (!*out || out[strlen(out) - 1] != '\n')
      fputc('\n', stdout);
    return;
  }
  if (!verbose && (level < RETRO_LOG_WARN || quiet))
    return;
  fputs(line, stderr);
  if (!*line || line[strlen(line) - 1] != '\n')
    fputc('\n', stderr);
}

#ifdef PP_WEB_HOST
static struct retro_vfs_interface web_vfs;
#endif

static bool env_cb(unsigned cmd, void* data)
{
  switch (cmd)
  {
    case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:
      ((struct retro_log_callback*)data)->log = log_cb;
      return true;
    case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:
      *(const char**)data = system_dir;
      return true;
    case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:
      *(const char**)data = save_dir;
      return true;
    case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
    {
      enum retro_pixel_format f = *(const enum retro_pixel_format*)data;
      if (f != RETRO_PIXEL_FORMAT_XRGB8888 && f != RETRO_PIXEL_FORMAT_RGB565 && f != RETRO_PIXEL_FORMAT_0RGB1555)
        return false;
      pixfmt = f;
      return true;
    }
    case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO:
    {
      const struct retro_system_av_info* av = (const struct retro_system_av_info*)data;
      if (av->timing.fps > 1.0)
        fps = av->timing.fps;
      return true;
    }
    case RETRO_ENVIRONMENT_SHUTDOWN:
      shutdown_requested = true;
      return true;
    /* No GL/Vulkan context: the core falls back to LibretroSoftwareContext (SoftGPU, XRGB8888 frames). */
    case RETRO_ENVIRONMENT_SET_HW_RENDER:
    case RETRO_ENVIRONMENT_GET_PREFERRED_HW_RENDER:
      return false;
    case RETRO_ENVIRONMENT_SET_GEOMETRY:
    case RETRO_ENVIRONMENT_SET_VARIABLES:
    case RETRO_ENVIRONMENT_SET_CORE_OPTIONS:
    case RETRO_ENVIRONMENT_SET_CORE_OPTIONS_INTL:
    case RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME:
    case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS:
    case RETRO_ENVIRONMENT_SET_CONTROLLER_INFO:
    case RETRO_ENVIRONMENT_SET_PERFORMANCE_LEVEL:
      return true;
    case RETRO_ENVIRONMENT_GET_CAN_DUPE:
      *(bool*)data = true;
      return true;
    case RETRO_ENVIRONMENT_GET_INPUT_BITMASKS:
      return true;
    case RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION:
      *(unsigned*)data = 0; /* plain SET_VARIABLES */
      return true;
    case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:
      *(bool*)data = false;
      return true;
    case RETRO_ENVIRONMENT_GET_VARIABLE:
    {
      struct retro_variable* v = (struct retro_variable*)data;
      v->value = NULL;
      if (!strcmp(v->key, "ppsspp_cpu_core"))
        v->value = opt_cpu;
      else if (!strcmp(v->key, "ppsspp_software_rendering"))
        v->value = "enabled";
      else if (!strcmp(v->key, "ppsspp_backend"))
        v->value = "none";
      else if (!strcmp(v->key, "ppsspp_depth_raster"))
        v->value = "off"; /* the HW renderers' depth rasterizer runs on a thread of its own */
      else if (!strcmp(v->key, "ppsspp_internal_resolution"))
        v->value = "480x272";
      else if (!strcmp(v->key, "ppsspp_frameskip"))
        v->value = getenv("PP_FRAMESKIP") ? getenv("PP_FRAMESKIP") : "disabled";
      else if (!strcmp(v->key, "ppsspp_enable_wlan") || !strcmp(v->key, "ppsspp_enable_upnp") ||
               !strcmp(v->key, "ppsspp_cheats") || !strcmp(v->key, "ppsspp_cache_iso"))
        v->value = "disabled";
      return v->value != NULL;
    }
#ifdef PP_WEB_HOST
    case RETRO_ENVIRONMENT_GET_VFS_INTERFACE:
    {
      struct retro_vfs_interface_info* info = (struct retro_vfs_interface_info*)data;
      if (info->required_interface_version > 3)
        return false;
      info->iface = &web_vfs;
      return true;
    }
#endif
    default:
      return false;
  }
}

static void ensure_frame(unsigned width, unsigned height)
{
  if (width != rgba_w || height != rgba_h)
  {
    uint8_t* p = (uint8_t*)realloc(rgba, (size_t)width * height * 4);
    if (!p)
      return;
    rgba = p;
    rgba_w = width;
    rgba_h = height;
  }
}

static void video_cb(const void* data, unsigned width, unsigned height, size_t pitch)
{
  if (!data || data == RETRO_HW_FRAME_BUFFER_VALID || !width || !height)
    return; /* dupe */
  if (width > 1920)
    width = 1920;
  if (height > 1088)
    height = 1088;
  ensure_frame(width, height);
  if (rgba_w != width)
    return;
  for (unsigned y = 0; y < height; y++)
  {
    const uint8_t* row = (const uint8_t*)data + y * pitch;
    uint8_t* out = rgba + (size_t)y * width * 4;
    if (pixfmt == RETRO_PIXEL_FORMAT_XRGB8888)
    {
      const uint32_t* in = (const uint32_t*)row;
      for (unsigned x = 0; x < width; x++)
      {
        const uint32_t c = in[x];
        out[0] = (uint8_t)(c >> 16);
        out[1] = (uint8_t)(c >> 8);
        out[2] = (uint8_t)c;
        out[3] = 0xff;
        out += 4;
      }
    }
    else
    {
      const uint16_t* in = (const uint16_t*)row;
      for (unsigned x = 0; x < width; x++)
      {
        const uint16_t c = in[x];
        unsigned r, g, b;
        if (pixfmt == RETRO_PIXEL_FORMAT_RGB565)
        {
          r = (c >> 11) & 0x1f; g = (c >> 5) & 0x3f; b = c & 0x1f;
          out[1] = (uint8_t)((g << 2) | (g >> 4));
        }
        else
        {
          r = (c >> 10) & 0x1f; g = (c >> 5) & 0x1f; b = c & 0x1f;
          out[1] = (uint8_t)((g << 3) | (g >> 2));
        }
        out[0] = (uint8_t)((r << 3) | (r >> 2));
        out[2] = (uint8_t)((b << 3) | (b >> 2));
        out[3] = 0xff;
        out += 4;
      }
    }
  }
  frame_new = true;
}

static size_t audio_batch_cb(const int16_t* data, size_t frames)
{
  const size_t room = sizeof(audio_buf) / 4 - audio_frames;
  const size_t n = frames < room ? frames : room;
  memcpy(audio_buf + audio_frames * 2, data, n * 4);
  audio_frames += n;
  return frames;
}

static void audio_cb(int16_t l, int16_t r)
{
  const int16_t s[2] = {l, r};
  audio_batch_cb(s, 1);
}

static void input_poll_cb(void) {}

static int16_t input_state_cb(unsigned port, unsigned device, unsigned index, unsigned id)
{
  if (port != 0)
    return 0;
  if ((device & RETRO_DEVICE_MASK) == RETRO_DEVICE_ANALOG)
  {
    if (index != RETRO_DEVICE_INDEX_ANALOG_LEFT)
      return 0;
    return id == RETRO_DEVICE_ID_ANALOG_X ? analog_x : analog_y;
  }
  if ((device & RETRO_DEVICE_MASK) != RETRO_DEVICE_JOYPAD)
    return 0;
  if (id == RETRO_DEVICE_ID_JOYPAD_MASK)
    return (int16_t)(pad_bits | pad_latch);
  return id < 16 ? ((pad_bits | pad_latch) >> id) & 1 : 0;
}

static double now_seconds(void)
{
  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return ts.tv_sec + ts.tv_nsec / 1e9;
}

static bool has_content(const char* content) { return content && *content && strcmp(content, "-") != 0; }

static void mkdirs(const char* path)
{
  char tmp[1024];
  snprintf(tmp, sizeof(tmp), "%s", path);
  for (char* p = tmp + 1; *p; p++)
    if (*p == '/')
    {
      *p = 0;
      mkdir(tmp, 0777);
      *p = '/';
    }
  mkdir(tmp, 0777);
}

static bool core_inited;

/* retro_init, with the NAND root set first. */
static void init_core(void)
{
  if (core_inited)
    return;
  core_inited = true;
  mkdir(system_dir, 0777);
  mkdir(save_dir, 0777);
  if (nand_dir)
  {
    mkdirs(nand_dir);
    ppsspp_set_nand_root(nand_dir);
  }
  if (render_threads >= 0)
    ppsspp_set_render_threads(render_threads);
  retro_set_environment(env_cb);
  retro_set_video_refresh(video_cb);
  retro_set_audio_sample(audio_cb);
  retro_set_audio_sample_batch(audio_batch_cb);
  retro_set_input_poll(input_poll_cb);
  retro_set_input_state(input_state_cb);
  retro_init();
  retro_set_controller_port_device(0, RETRO_DEVICE_JOYPAD);
}

/* Unpacks an official updater's firmware into the NAND (as PPSSPP's Install update screen). */
static bool install_firmware(const char* updater)
{
  init_core();
  char msg[512];
  const double t0 = now_seconds();
  const int n = ppsspp_install_firmware(updater, msg, sizeof(msg));
  if (n < 0)
  {
    fprintf(stderr, "PSP firmware install failed: %s\n", msg);
    return false;
  }
  fprintf(stderr, "PSP firmware %s installed: %d files in %.1f s\n", msg, n, now_seconds() - t0);
  return true;
}

/* Load the core with content, or with none (NULL: the XMB of the NAND's firmware). */
static bool start_core(const char* content)
{
  init_core();
  struct retro_game_info gi;
  memset(&gi, 0, sizeof(gi));
  gi.path = content;
  if (!retro_load_game(content ? &gi : NULL))
  {
    fprintf(stderr, "retro_load_game failed for %s\n", content ? content : "(the XMB)");
    return false;
  }
  if (!content)
  {
    char version[64];
    ppsspp_installed_firmware(version, sizeof(version));
    content = "the XMB";
    fprintf(stderr, "PSP firmware %s: booting the XMB\n", version);
  }
  struct retro_system_av_info av;
  retro_get_system_av_info(&av);
  if (av.timing.fps > 1.0)
    fps = av.timing.fps;
  fprintf(stderr, "loaded %s: %ux%u @ %.3f Hz, audio %.0f Hz, CPU %s\n", content, av.geometry.base_width,
          av.geometry.base_height, fps, av.timing.sample_rate, opt_cpu);
  return true;
}

#ifndef PP_WEB_HOST
/* ================================================================== headless host */

static void write_ppm(const char* path)
{
  if (!rgba)
  {
    fprintf(stderr, "no frame to write\n");
    return;
  }
  FILE* f = fopen(path, "wb");
  if (!f)
  {
    perror(path);
    return;
  }
  fprintf(f, "P6\n%u %u\n255\n", rgba_w, rgba_h);
  for (size_t i = 0; i < (size_t)rgba_w * rgba_h; i++)
    fwrite(rgba + i * 4, 1, 3, f);
  fclose(f);
  fprintf(stderr, "wrote %s (%ux%u)\n", path, rgba_w, rgba_h);
}

static int button_bit(const char* name)
{
  static const struct { const char* name; int bit; } map[] = {
    {"up", RETRO_DEVICE_ID_JOYPAD_UP},       {"down", RETRO_DEVICE_ID_JOYPAD_DOWN},
    {"left", RETRO_DEVICE_ID_JOYPAD_LEFT},   {"right", RETRO_DEVICE_ID_JOYPAD_RIGHT},
    {"cross", RETRO_DEVICE_ID_JOYPAD_B},     {"circle", RETRO_DEVICE_ID_JOYPAD_A},
    {"square", RETRO_DEVICE_ID_JOYPAD_Y},    {"triangle", RETRO_DEVICE_ID_JOYPAD_X},
    {"start", RETRO_DEVICE_ID_JOYPAD_START}, {"select", RETRO_DEVICE_ID_JOYPAD_SELECT},
    {"l", RETRO_DEVICE_ID_JOYPAD_L},         {"r", RETRO_DEVICE_ID_JOYPAD_R},
  };
  for (size_t i = 0; i < sizeof(map) / sizeof(map[0]); i++)
    if (!strcmp(name, map[i].name))
      return map[i].bit;
  return -1;
}

#define MAX_EVENTS 64

int main(int argc, char** argv)
{
  verbose = getenv("VERBOSE") != NULL;
  const char* ppm = NULL;
  const char* install = NULL;
  const char* shot_prefix = "shot_";
  int warmup = 0;
  const char* content = NULL;
  int frames = -1, positional = 0;
  double shots[MAX_EVENTS];
  int nshots = 0;
  double press_t[MAX_EVENTS];
  int press_bit[MAX_EVENTS], npress = 0;
  for (int i = 1; i < argc; i++)
  {
    if (!strncmp(argv[i], "--nand=", 7))
      nand_dir = argv[i] + 7;
    else if (!strncmp(argv[i], "--install-firmware=", 19))
      install = argv[i] + 19;
    else if (!strncmp(argv[i], "--shot-prefix=", 14))
      shot_prefix = argv[i] + 14;
    else if (!strncmp(argv[i], "--shots=", 8))
    {
      for (char* p = argv[i] + 8; *p && nshots < MAX_EVENTS;)
      {
        shots[nshots++] = strtod(p, &p);
        if (*p == ',')
          p++;
        else
          break;
      }
    }
    else if (!strncmp(argv[i], "--press=", 8))
    {
      char buf[1024];
      snprintf(buf, sizeof(buf), "%s", argv[i] + 8);
      for (char* tok = strtok(buf, ","); tok && npress < MAX_EVENTS; tok = strtok(NULL, ","))
      {
        char* colon = strchr(tok, ':');
        if (!colon || button_bit(colon + 1) < 0)
        {
          fprintf(stderr, "bad --press item: %s\n", tok);
          return 2;
        }
        press_t[npress] = atof(tok);
        press_bit[npress++] = button_bit(colon + 1);
      }
    }
    else if (!strncmp(argv[i], "--cpu=", 6))
      opt_cpu = argv[i] + 6;
    else if (!strncmp(argv[i], "--threads=", 10))
      render_threads = atoi(argv[i] + 10);
    else if (!strncmp(argv[i], "--ppm=", 6))
      ppm = argv[i] + 6;
    else if (!strncmp(argv[i], "--warmup=", 9))
      warmup = atoi(argv[i] + 9);
    else if (!strcmp(argv[i], "--quiet"))
      quiet = true;
    else if (positional++ == 0)
      content = argv[i];
    else
      frames = atoi(argv[i]);
  }
  if (!has_content(content) && !nand_dir)
  {
    fprintf(stderr, "usage: ppsspp [--cpu=\"IR JIT\"|Interpreter] [--ppm=out.ppm] [--warmup=N] [--quiet] [--nand=DIR]\n"
                    "              [--install-firmware=PBP] [--shots=S,..] [--shot-prefix=P] [--press=S:BTN,..] [content|-] [frames]\n");
    return 2;
  }
  if (install && !install_firmware(install))
    return 1;

  /* The core makes host0: the content's directory, so it needs the full path. */
  static char full[4096];
  if (has_content(content) && content[0] != '/' && realpath(content, full))
    content = full;
  if (!start_core(has_content(content) ? content : NULL))
    return 1;
  if (frames < 0)
    frames = nshots ? (int)(shots[nshots - 1] * fps + 1.5) : 600;

  for (int i = 0; i < warmup && !shutdown_requested; i++)
    retro_run();
  size_t samples = 0;
  int ran = 0, next_shot = 0;
  const double t0 = now_seconds();
  double seg_t = t0;
  int seg_frame = 0;
  for (; ran < frames && !shutdown_requested; ran++)
  {
    const double emu_t = ran / fps;
    pad_bits = 0;
    for (int p = 0; p < npress; p++)
      if (emu_t >= press_t[p] && emu_t < press_t[p] + 0.2)
        pad_bits |= (uint16_t)(1u << press_bit[p]);
    audio_frames = 0;
    retro_run();
    samples += audio_frames;
    if (next_shot < nshots && (ran + 1) / fps >= shots[next_shot])
    {
      char path[1024];
      snprintf(path, sizeof(path), "%s%gs.ppm", shot_prefix, shots[next_shot]);
      write_ppm(path);
      const double t = now_seconds();
      fprintf(stderr, "  at %g s emulated: %.1f s real, this stretch %.1f%% of real time\n", shots[next_shot], t - t0,
              100.0 * (ran + 1 - seg_frame) / fps / (t - seg_t));
      seg_t = t;
      seg_frame = ran + 1;
      next_shot++;
    }
  }
  const double dt = now_seconds() - t0;
  const double emu_fps = ran / dt;
  fflush(stdout);
  fprintf(stderr, "CPU=%s frames=%d%s time=%.3fs  %.1f fps  %.1f%% of real time (%.2f Hz)  audio %zu frames (%.0f/s emulated)\n",
          opt_cpu, ran, shutdown_requested ? " (program exited)" : "", dt, emu_fps, 100.0 * emu_fps / fps, fps,
          samples, ran ? samples * fps / ran : 0.0);
  if (ppm)
    write_ppm(ppm);
  retro_unload_game();
  retro_deinit();
  return 0;
}

#else
/* ================================================================== web host (workerApi) */

/* ---- video */
EM_JS(void, js_video_open, (int w, int h), { workerApi.didOpenVideo(w, h); });
EM_JS(void, js_blit, (const uint8_t* p, int size, int top, int bottom, int w, int pitch), {
  workerApi.blit(p, size, {top : top, left : 0, bottom : bottom, right : w}, pitch);
});

static uint8_t* shown;
static unsigned shown_w, shown_h;

/* Sends the rows that changed since the last frame (as 86Box's src/wasm/host_js.c). */
static void web_present(void)
{
  if (!frame_new || !rgba)
    return;
  frame_new = false;
  const size_t pitch = (size_t)rgba_w * 4, size = pitch * rgba_h;
  if (rgba_w != shown_w || rgba_h != shown_h)
  {
    uint8_t* p = (uint8_t*)realloc(shown, size);
    if (!p)
      return;
    shown = p;
    shown_w = rgba_w;
    shown_h = rgba_h;
    memcpy(shown, rgba, size);
    js_video_open((int)shown_w, (int)shown_h);
    js_blit(shown, (int)size, 0, (int)shown_h, (int)shown_w, (int)pitch);
    return;
  }
  unsigned top = 0, bottom = rgba_h;
  while (top < rgba_h && !memcmp(shown + top * pitch, rgba + top * pitch, pitch))
    top++;
  if (top == rgba_h)
    return;
  while (bottom > top && !memcmp(shown + (bottom - 1) * pitch, rgba + (bottom - 1) * pitch, pitch))
    bottom--;
  memcpy(shown + top * pitch, rgba + top * pitch, (bottom - top) * pitch);
  js_blit(shown, (int)size, (int)top, (int)bottom, (int)shown_w, (int)pitch);
}

/* ---- "no game" card: the PSP has no boot screen, so without content the screen says what to do. */
/* 5x7 glyphs, one byte per row (low 5 bits), for the few characters the card needs. */
static const char card_chars[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789./,:-()";
static const uint8_t card_font[][7] = {
  {14, 17, 17, 31, 17, 17, 17}, {30, 17, 17, 30, 17, 17, 30}, {14, 17, 16, 16, 16, 17, 14}, {30, 17, 17, 17, 17, 17, 30},
  {31, 16, 16, 30, 16, 16, 31}, {31, 16, 16, 30, 16, 16, 16}, {14, 17, 16, 23, 17, 17, 15}, {17, 17, 17, 31, 17, 17, 17},
  {14, 4, 4, 4, 4, 4, 14},      {7, 2, 2, 2, 2, 18, 12},      {17, 18, 20, 24, 20, 18, 17}, {16, 16, 16, 16, 16, 16, 31},
  {17, 27, 21, 21, 17, 17, 17}, {17, 17, 25, 21, 19, 17, 17}, {14, 17, 17, 17, 17, 17, 14}, {30, 17, 17, 30, 16, 16, 16},
  {14, 17, 17, 17, 21, 18, 13}, {30, 17, 17, 30, 20, 18, 17}, {15, 16, 16, 14, 1, 1, 30},   {31, 4, 4, 4, 4, 4, 4},
  {17, 17, 17, 17, 17, 17, 14}, {17, 17, 17, 17, 17, 10, 4},  {17, 17, 17, 21, 21, 21, 10}, {17, 17, 10, 4, 10, 17, 17},
  {17, 17, 10, 4, 4, 4, 4},     {31, 1, 2, 4, 8, 16, 31},     {14, 17, 19, 21, 25, 17, 14}, {4, 12, 4, 4, 4, 4, 14},
  {14, 17, 1, 2, 4, 8, 31},     {31, 2, 4, 2, 1, 17, 14},     {2, 6, 10, 18, 31, 2, 2},     {31, 16, 30, 1, 1, 17, 14},
  {6, 8, 16, 30, 17, 17, 14},   {31, 1, 2, 4, 8, 8, 8},       {14, 17, 17, 14, 17, 17, 14}, {14, 17, 17, 15, 1, 2, 12},
  {0, 0, 0, 0, 0, 12, 12},      {1, 1, 2, 4, 8, 16, 16},      {0, 0, 0, 0, 12, 4, 8},       {0, 12, 12, 0, 12, 12, 0},
  {0, 0, 0, 31, 0, 0, 0},       {2, 4, 8, 8, 8, 4, 2},        {8, 4, 2, 2, 2, 4, 8},
};

static void card_text(const char* s, int y, int scale, uint8_t r, uint8_t g, uint8_t b)
{
  const int w = (int)strlen(s) * 6 * scale;
  int x = ((int)rgba_w - w) / 2;
  for (; *s; s++, x += 6 * scale)
  {
    const char* p = strchr(card_chars, *s);
    if (*s == ' ' || !p)
      continue;
    const uint8_t* glyph = card_font[p - card_chars];
    for (int gy = 0; gy < 7 * scale; gy++)
      for (int gx = 0; gx < 5 * scale; gx++)
        if (glyph[gy / scale] & (16 >> (gx / scale)))
        {
          const int px = x + gx, py = y + gy;
          if (px < 0 || py < 0 || px >= (int)rgba_w || py >= (int)rgba_h)
            continue;
          uint8_t* o = rgba + ((size_t)py * rgba_w + px) * 4;
          o[0] = r; o[1] = g; o[2] = b; o[3] = 0xff;
        }
  }
}

EM_JS(void, js_store_tree, (const char* dir), {
  if (workerApi.storeTree)
    workerApi.storeTree(UTF8ToString(dir));
});

static void draw_card(const char* title, const char* line1, const char* line2);

static void draw_no_game_card(void)
{
  draw_card("NO GAME LOADED", "ADD A HOMEBREW .PBP .ELF .PRX OR AN .ISO .CSO", "TO THE VM (SEE PSP-EMULATION/VM/README)");
}

static void draw_card(const char* title, const char* line1, const char* line2)
{
  ensure_frame(480, 272);
  for (size_t i = 0; i < 480 * 272; i++)
  {
    rgba[i * 4 + 0] = 8;
    rgba[i * 4 + 1] = 10;
    rgba[i * 4 + 2] = 24;
    rgba[i * 4 + 3] = 0xff;
  }
  card_text("PSP", 70, 6, 230, 230, 240);
  card_text(title, 140, 2, 200, 200, 210);
  card_text(line1, 180, 1, 150, 150, 170);
  card_text(line2, 196, 1, 150, 150, 170);
  frame_new = true;
}

/* ---- audio: the page's ring buffer takes big-endian S16 (3d-web/src/vm/audio-worklet.ts, getInt16) */
EM_JS(void, js_audio_open, (int rate), { workerApi.didOpenAudio(rate, 16, 2); });
EM_JS(void, js_audio_enqueue, (const void* p, int bytes), { workerApi.enqueueAudio(p, bytes); });

static void web_audio(void)
{
  static uint16_t swapped[sizeof(audio_buf) / 2];
  if (!audio_frames)
    return;
  const uint16_t* in = (const uint16_t*)audio_buf;
  for (size_t i = 0; i < audio_frames * 2; i++)
    swapped[i] = (uint16_t)((in[i] << 8) | (in[i] >> 8));
  js_audio_enqueue(swapped, (int)(audio_frames * 4));
  audio_frames = 0;
}

/* ---- input: one key event per lock hand-over (host.ts); key codes are PC scan codes (pc-keys.ts) */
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

static int pad_bit_for_scancode(int code)
{
  switch (code)
  {
    case 0x148: return RETRO_DEVICE_ID_JOYPAD_UP;    /* ArrowUp */
    case 0x150: return RETRO_DEVICE_ID_JOYPAD_DOWN;  /* ArrowDown */
    case 0x14b: return RETRO_DEVICE_ID_JOYPAD_LEFT;  /* ArrowLeft */
    case 0x14d: return RETRO_DEVICE_ID_JOYPAD_RIGHT; /* ArrowRight */
    case 0x2c: return RETRO_DEVICE_ID_JOYPAD_B;      /* Z: Cross */
    case 0x2d: return RETRO_DEVICE_ID_JOYPAD_A;      /* X: Circle */
    case 0x1e: return RETRO_DEVICE_ID_JOYPAD_Y;      /* A: Square */
    case 0x1f: return RETRO_DEVICE_ID_JOYPAD_X;      /* S: Triangle */
    case 0x10: return RETRO_DEVICE_ID_JOYPAD_L;      /* Q: L */
    case 0x11: return RETRO_DEVICE_ID_JOYPAD_R;      /* W: R */
    case 0x1c:                                       /* Enter */
    case 0x11c: return RETRO_DEVICE_ID_JOYPAD_START; /* NumpadEnter */
    case 0x2a:                                       /* ShiftLeft */
    case 0x36:                                       /* ShiftRight */
    case 0x0e: return RETRO_DEVICE_ID_JOYPAD_SELECT; /* Backspace */
    default: return -1;
  }
}

/* The analog stick on I/J/K/L (scan codes 0x17, 0x24, 0x25, 0x26). */
static bool stick_up, stick_down, stick_left, stick_right;

static bool stick_key(int code, bool down)
{
  switch (code)
  {
    case 0x17: stick_up = down; break;
    case 0x25: stick_down = down; break;
    case 0x24: stick_left = down; break;
    case 0x26: stick_right = down; break;
    default: return false;
  }
  analog_x = (int16_t)((stick_right ? 32767 : 0) - (stick_left ? 32767 : 0));
  analog_y = (int16_t)((stick_down ? 32767 : 0) - (stick_up ? 32767 : 0));
  return true;
}

/* Returns true when an input hand-over happened (more events may follow at once). */
static bool web_poll_input(void)
{
  int in[2];
  if (!js_input(in))
    return false;
  if (stick_key(in[0], in[1] != 0))
    return true;
  const int bit = pad_bit_for_scancode(in[0]);
  if (bit >= 0)
  {
    if (in[1])
    {
      pad_bits |= (uint16_t)(1u << bit);
      pad_latch |= (uint16_t)(1u << bit);
      pad_latch_frames = PAD_LATCH_FRAMES;
    }
    else
      pad_bits &= (uint16_t) ~(1u << bit);
  }
  return true;
}

EM_JS(void, js_sleep, (double seconds), { workerApi.sleep(seconds); });
/* The console's reset button was pressed on the page (taken once). */
EM_JS(int, js_consume_reset, (void), { return workerApi.consumeReset ? workerApi.consumeReset() : 0; });
EM_JS(void, js_speed, (int percent), {
  if (workerApi.reportSpeed)
    workerApi.reportSpeed(percent);
});

/* ---- disks: libretro VFS over workerApi.disks, for files that are not in the Emscripten FS.
   PPSSPP's file loaders go through libretro-common's VFS (HAVE_LIBRETRO_VFS), which asks here first;
   a path whose last component names one of the page's disks is read from it in pieces, everything
   else returns NULL / -1 so the core falls back to the Emscripten FS. */
EM_JS(int, js_disk_open, (const char* name), {
  var d = workerApi.disks;
  var n = UTF8ToString(name);
  if (!d || !d.names || d.names().indexOf(n) < 0)
    return -1;
  return d.open(n);
});
EM_JS(double, js_disk_size, (int id), { return workerApi.disks.size(id); });
EM_JS(int, js_disk_read, (int id, void* p, double offset, int len), { return workerApi.disks.read(id, p, offset, len); });
EM_JS(void, js_disk_close, (int id), {
  if (workerApi.disks.close)
    workerApi.disks.close(id);
});

struct retro_vfs_file_handle
{
  int id;      /* the page's disk, or -1 for a local file */
  FILE* fp;    /* a local file (Emscripten FS) */
  int64_t size, pos;
  char* path;
};

static const char* base_name(const char* path)
{
  const char* s = strrchr(path, '/');
  if (strstr(path, "://"))
    path = strstr(path, "://") + 3;
  return s ? s + 1 : path;
}

static const char* vfs_get_path(struct retro_vfs_file_handle* h) { return h->path; }

static struct retro_vfs_file_handle* vfs_open(const char* path, unsigned mode, unsigned hints)
{
  (void)hints;
  if (!path)
    return NULL;
  const bool write = (mode & RETRO_VFS_FILE_ACCESS_WRITE) != 0;
  const int id = write ? -1 : js_disk_open(base_name(path));
  FILE* fp = NULL;
  if (id < 0)
  {
    const char* m = "rb";
    if (write)
      m = (mode & RETRO_VFS_FILE_ACCESS_UPDATE_EXISTING) ? ((mode & RETRO_VFS_FILE_ACCESS_READ) ? "r+b" : "r+b")
                                                          : ((mode & RETRO_VFS_FILE_ACCESS_READ) ? "w+b" : "wb");
    fp = fopen(path, m);
    if (!fp)
      return NULL;
  }
  struct retro_vfs_file_handle* h = (struct retro_vfs_file_handle*)calloc(1, sizeof(*h));
  h->id = id;
  h->fp = fp;
  if (id >= 0)
    h->size = (int64_t)js_disk_size(id);
  h->path = strdup(path);
  return h;
}

static int vfs_close(struct retro_vfs_file_handle* h)
{
  if (h->fp)
    fclose(h->fp);
  else
    js_disk_close(h->id);
  free(h->path);
  free(h);
  return 0;
}

static int64_t vfs_size(struct retro_vfs_file_handle* h)
{
  if (h->fp)
  {
    const long cur = ftell(h->fp);
    fseek(h->fp, 0, SEEK_END);
    const long end = ftell(h->fp);
    fseek(h->fp, cur, SEEK_SET);
    return end;
  }
  return h->size;
}

static int64_t vfs_tell(struct retro_vfs_file_handle* h) { return h->fp ? ftell(h->fp) : h->pos; }

static int64_t vfs_seek(struct retro_vfs_file_handle* h, int64_t offset, int whence)
{
  if (h->fp)
    return fseeko(h->fp, (off_t)offset, whence == RETRO_VFS_SEEK_POSITION_CURRENT ? SEEK_CUR
                                         : whence == RETRO_VFS_SEEK_POSITION_END   ? SEEK_END
                                                                                   : SEEK_SET);
  int64_t p = offset;
  if (whence == RETRO_VFS_SEEK_POSITION_CURRENT)
    p += h->pos;
  else if (whence == RETRO_VFS_SEEK_POSITION_END)
    p += h->size;
  if (p < 0)
    return -1;
  h->pos = p;
  return 0; /* as libretro-common's own implementation (fseek): 0 on success */
}

static int64_t vfs_read(struct retro_vfs_file_handle* h, void* s, uint64_t len)
{
  if (h->fp)
    return (int64_t)fread(s, 1, (size_t)len, h->fp);
  if (h->pos >= h->size)
    return 0;
  if ((int64_t)len > h->size - h->pos)
    len = (uint64_t)(h->size - h->pos);
  const int n = js_disk_read(h->id, s, (double)h->pos, (int)len);
  if (n > 0)
    h->pos += n;
  return n;
}

static int64_t vfs_write(struct retro_vfs_file_handle* h, const void* s, uint64_t len)
{
  return h->fp ? (int64_t)fwrite(s, 1, (size_t)len, h->fp) : -1;
}

static int vfs_flush(struct retro_vfs_file_handle* h) { return h->fp ? fflush(h->fp) : 0; }
static int vfs_remove(const char* path) { return remove(path); }
static int vfs_rename(const char* a, const char* b) { return rename(a, b); }
static int64_t vfs_truncate(struct retro_vfs_file_handle* h, int64_t len) { (void)h; (void)len; return -1; }

static int vfs_stat(const char* path, int32_t* size)
{
  if (!path)
    return 0;
  const int id = js_disk_open(base_name(path));
  if (id >= 0)
  {
    if (size)
      *size = (int32_t)js_disk_size(id);
    js_disk_close(id);
    return RETRO_VFS_STAT_IS_VALID;
  }
  struct stat st;
  if (stat(path, &st) != 0)
    return 0;
  if (size)
    *size = (int32_t)st.st_size;
  return RETRO_VFS_STAT_IS_VALID | (S_ISDIR(st.st_mode) ? RETRO_VFS_STAT_IS_DIRECTORY : 0);
}

static int vfs_mkdir(const char* dir) { return mkdir(dir, 0777) == 0 ? 0 : -1; }
static struct retro_vfs_dir_handle* vfs_opendir(const char* dir, bool hidden) { (void)dir; (void)hidden; return NULL; }
static bool vfs_readdir(struct retro_vfs_dir_handle* d) { (void)d; return false; }
static const char* vfs_dirent_get_name(struct retro_vfs_dir_handle* d) { (void)d; return NULL; }
static bool vfs_dirent_is_dir(struct retro_vfs_dir_handle* d) { (void)d; return false; }
static int vfs_closedir(struct retro_vfs_dir_handle* d) { (void)d; return 0; }

static struct retro_vfs_interface web_vfs = {
  vfs_get_path, vfs_open,  vfs_close, vfs_size,  vfs_tell,    vfs_seek,           vfs_read,
  vfs_write,    vfs_flush, vfs_remove, vfs_rename, vfs_truncate, vfs_stat,         vfs_mkdir,
  vfs_opendir,  vfs_readdir, vfs_dirent_get_name, vfs_dirent_is_dir, vfs_closedir,
};

int main(int argc, char** argv)
{
  verbose = getenv("VERBOSE") != NULL;
  const char* content = NULL;
  const char* install = NULL;
  bool xmb = false;
  int64_t max_frames = -1;
  for (int i = 1; i < argc; i++)
  {
    if (!strncmp(argv[i], "--nand=", 7))
      nand_dir = argv[i] + 7;
    else if (!strncmp(argv[i], "--install-firmware=", 19))
      install = argv[i] + 19;
    else if (!strcmp(argv[i], "--xmb"))
      xmb = true;
    else if (!strncmp(argv[i], "--cpu=", 6))
      opt_cpu = argv[i] + 6;
    else if (!strncmp(argv[i], "--threads=", 10))
      render_threads = atoi(argv[i] + 10);
    else if (!strncmp(argv[i], "--max-frames=", 13))
      max_frames = atoll(argv[i] + 13); /* for smoke tests */
    else
      content = argv[i];
  }
#ifdef __EMSCRIPTEN_PTHREADS__
  /* Drawing threads: 4, but leave the page (its 3D scene, sound) and this thread a core each on smaller hosts. */
  if (render_threads < 0)
  {
    int cores = emscripten_num_logical_cores();
    render_threads = cores - 2 < 4 ? (cores - 2 < 1 ? 1 : cores - 2) : 4;
  }
  fprintf(stderr, "PSP renderer: %d drawing threads (%d logical cores)\n", render_threads, emscripten_num_logical_cores());
#endif
  /* One line the page can read: what is running. */
  if (xmb && !nand_dir)
    nand_dir = "/nand";
  bool running = false;
  if (xmb)
  {
    fprintf(stderr, "PSP content: the XMB (NAND %s)\n", nand_dir);
    bool ok = true;
    if (install)
    {
      ok = install_firmware(install);
      unlink(install); /* the updater is not needed any more (and is 30 MB of memory) */
      if (ok)
        js_store_tree(nand_dir);
    }
    /* The page keeps only files, so recreate the empty folders the firmware needs (InstallFirmware makes
       flash1/vsh/theme: the XMB refuses to install a theme without it). */
    char dir[512];
    snprintf(dir, sizeof(dir), "%s/flash1/vsh/theme", nand_dir);
    mkdirs(dir);
    snprintf(dir, sizeof(dir), "%s/flash1/registry", nand_dir);
    mkdirs(dir);
    running = ok && start_core(NULL);
    if (!running)
      draw_card(ok ? "NO PSP FIRMWARE" : "FIRMWARE INSTALL FAILED", "DROP AN OFFICIAL PSP UPDATE EBOOT.PBP",
                "WHEN SWITCHING ON (SEE PSP-EMULATION/VM/README)");
  }
  else
  {
    fprintf(stderr, "PSP content: %s\n", has_content(content) ? content : "(none)");
    running = has_content(content) && start_core(content);
    if (!running)
      draw_no_game_card();
  }

  js_audio_open(44100);
  double next = now_seconds();
  double speed_t0 = next, speed_emulated = 0;

  for (int64_t frame = 0; max_frames < 0 || frame < max_frames; frame++)
  {
    while (web_poll_input())
      ; /* take every queued key event */
    if (js_consume_reset() && running)
      retro_reset(); /* the reset button: a hard reset (reboots the program) */
    audio_frames = 0;
    if (running && !shutdown_requested)
    {
      retro_run();
      if (pad_latch_frames > 0 && --pad_latch_frames == 0)
        pad_latch = 0;
    }
    else if (running && shutdown_requested)
    {
      fprintf(stderr, "PSP program exited\n");
      shutdown_requested = false;
      draw_no_game_card();
    }
    web_present();
    web_audio();
    /* The XMB's settings and the registry are written to flash1: let the page keep them (it only takes
       files that changed since the last time). */
    if (xmb && running && frame % 600 == 599)
      js_store_tree(nand_dir);

    const double period = 1.0 / fps;
    speed_emulated += period;
    next += period;
    double t = now_seconds();
    if (t < next)
    {
      /* Ahead of real time: wait, but wake for input (sleep returns early on a hand-over). */
      while (t < next)
      {
        js_sleep(next - t);
        while (web_poll_input())
          ;
        t = now_seconds();
      }
    }
    else if (t - next > 0.25)
    {
      next = t; /* too far behind: don't try to catch up */
    }
    if (t - speed_t0 >= 1.0)
    {
      js_speed((int)(100.0 * speed_emulated / (t - speed_t0) + 0.5));
      speed_t0 = t;
      speed_emulated = 0;
    }
  }
  if (running)
  {
    retro_unload_game();
    retro_deinit();
  }
  return 0;
}
#endif
