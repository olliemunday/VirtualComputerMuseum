/* Frontend for the SwanStation libretro core, linked statically (wasm) or against the dylib (native).
 *
 * Two hosts, picked at compile time:
 *
 *   headless (default; Node with NODERAWFS, or native macOS/Linux): benchmark and smoke test
 *     swanstation [--cpu=MODE] [--bios-dir=DIR] [--ppm=out.ppm] [--warmup=N] [content] [frames]
 *       content  .cue/.bin/.chd/.exe/.psf, or "-" / nothing for no disc (OpenBIOS shell or BIOS menu)
 *       frames   frames to run and time (default 600), after --warmup frames (default 60)
 *       MODE     Interpreter | CachedInterpreter (default) | Recompiler (native only)
 *       DIR      BIOS directory (default: none, so OpenBIOS); --ppm writes the last frame
 *     The same settings as env vars (SS_CPU, SS_BIOS_DIR, SS_PPM, SS_WARMUP; not seen under Node), VERBOSE=1
 *
 *   web (-DSS_WEB_HOST): main() runs on the page's emulator worker (3d-web/src/vm/worker.ts) and talks
 *     to it through globalThis.workerApi: video, audio, input (PS1 pad 1 from the keyboard), real-time
 *     pacing with workerApi.sleep(), disks from workerApi.disks through a libretro VFS.
 *     swanstation [--cpu=MODE] [--max-frames=N] [content]
 */
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <dirent.h>
#include <unistd.h>

#include "libretro.h"

#ifdef SS_WEB_HOST
#include <emscripten.h>
#endif

/* ------------------------------------------------------------------ state */

static enum retro_pixel_format pixfmt = RETRO_PIXEL_FORMAT_0RGB1555;
static const char* opt_cpu = "CachedInterpreter";
static const char* system_dir = "/nonexistent-bios-dir";
static const char* save_dir = ".";
static double fps = 59.94;
static bool verbose;

/* Last frame as RGBA8888. */
static uint8_t* rgba;
static unsigned rgba_w, rgba_h;
static bool frame_new;

/* Audio of the current frame, S16 stereo interleaved (host order). */
static int16_t audio_buf[48000];
static size_t audio_frames;

/* PS1 digital pad 1: bit per RETRO_DEVICE_ID_JOYPAD_*. */
static uint16_t pad_bits;

/* ------------------------------------------------------------------ libretro callbacks */

static char bios_in_use[160]; /* the Sony BIOS the core chose (its description), empty for OpenBIOS */

static void log_cb(enum retro_log_level level, const char* fmt, ...)
{
  char line[512];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(line, sizeof(line), fmt, ap);
  va_end(ap);
  /* host_interface.cpp: "Using BIOS 'f': desc" or "Falling back to possibly-incompatible image 'f': desc". */
  const char* used = strstr(line, "Using BIOS '");
  if (!used)
    used = strstr(line, "Falling back to possibly-incompatible image '");
  if (used && (used = strstr(used, "': ")))
  {
    snprintf(bios_in_use, sizeof(bios_in_use), "%s", used + 3);
    bios_in_use[strcspn(bios_in_use, "\n")] = 0;
  }
  /* Which BIOS the core chose is always shown: the page reports an unrecognised Sony BIOS from it. */
  if (level < RETRO_LOG_WARN && !verbose && !strstr(line, "BIOS"))
    return;
  fputs(line, stderr);
}

#ifdef SS_WEB_HOST
static struct retro_vfs_interface web_vfs;
#endif

/* The core's disk control (libretro_host_interface.cpp DiskControl*): how the page's CD slot swaps discs. */
static struct retro_disk_control_callback disk_ctl;
static bool have_disk_ctl;

static bool env_cb(unsigned cmd, void* data)
{
  switch (cmd)
  {
    case RETRO_ENVIRONMENT_GET_DISK_CONTROL_INTERFACE_VERSION:
      *(unsigned*)data = 1;
      return true;
    case RETRO_ENVIRONMENT_SET_DISK_CONTROL_EXT_INTERFACE:
    case RETRO_ENVIRONMENT_SET_DISK_CONTROL_INTERFACE:
      /* The ext struct starts with the same seven callbacks. */
      memcpy(&disk_ctl, data, sizeof(disk_ctl));
      have_disk_ctl = true;
      return true;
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
      if (!strcmp(v->key, "swanstation_GPU_Renderer"))
        v->value = "Software";
      else if (!strcmp(v->key, "swanstation_CPU_ExecutionMode"))
        v->value = opt_cpu;
      else if (!strcmp(v->key, "swanstation_GPU_UseThread"))
        v->value = getenv("SS_GPU_THREAD") ? getenv("SS_GPU_THREAD") : "false";
      else if (!strcmp(v->key, "swanstation_CDROM_ReadThread"))
        v->value = "false";
      else if (!strcmp(v->key, "swanstation_CPU_FastmemMode"))
        v->value = "Disabled";
      else if (!strcmp(v->key, "swanstation_Controller1_Type") || !strcmp(v->key, "swanstation_Controller_Type1"))
        v->value = "DigitalController";
      return v->value != NULL;
    }
#ifdef SS_WEB_HOST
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

static void video_cb(const void* data, unsigned width, unsigned height, size_t pitch)
{
  if (!data || data == RETRO_HW_FRAME_BUFFER_VALID || !width || !height)
    return; /* dupe */
  if (width > 1600)
    width = 1600;
  if (height > 1200)
    height = 1200;
  if (width != rgba_w || height != rgba_h)
  {
    uint8_t* p = (uint8_t*)realloc(rgba, (size_t)width * height * 4);
    if (!p)
      return;
    rgba = p;
    rgba_w = width;
    rgba_h = height;
  }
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
    else if (pixfmt == RETRO_PIXEL_FORMAT_RGB565)
    {
      const uint16_t* in = (const uint16_t*)row;
      for (unsigned x = 0; x < width; x++)
      {
        const uint16_t c = in[x];
        const unsigned r = (c >> 11) & 0x1f, g = (c >> 5) & 0x3f, b = c & 0x1f;
        out[0] = (uint8_t)((r << 3) | (r >> 2));
        out[1] = (uint8_t)((g << 2) | (g >> 4));
        out[2] = (uint8_t)((b << 3) | (b >> 2));
        out[3] = 0xff;
        out += 4;
      }
    }
    else /* 0RGB1555 */
    {
      const uint16_t* in = (const uint16_t*)row;
      for (unsigned x = 0; x < width; x++)
      {
        const uint16_t c = in[x];
        const unsigned r = (c >> 10) & 0x1f, g = (c >> 5) & 0x1f, b = c & 0x1f;
        out[0] = (uint8_t)((r << 3) | (r >> 2));
        out[1] = (uint8_t)((g << 3) | (g >> 2));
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
  (void)index;
  if (port != 0 || (device & RETRO_DEVICE_MASK) != RETRO_DEVICE_JOYPAD)
    return 0;
  if (id == RETRO_DEVICE_ID_JOYPAD_MASK)
    return (int16_t)pad_bits;
  return id < 16 ? (pad_bits >> id) & 1 : 0;
}

static double now_seconds(void)
{
  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return ts.tv_sec + ts.tv_nsec / 1e9;
}

static bool is_bios_name(const char* n)
{
  return !strcasecmp(n, "bios.bin") || (!strncasecmp(n, "scph", 4) && strlen(n) > 4 &&
                                         !strcasecmp(n + strlen(n) - 4, ".bin"));
}

/* Load the core with content (NULL or "-": no disc). */
static bool start_core(const char* content)
{
  retro_set_environment(env_cb);
  retro_set_video_refresh(video_cb);
  retro_set_audio_sample(audio_cb);
  retro_set_audio_sample_batch(audio_batch_cb);
  retro_set_input_poll(input_poll_cb);
  retro_set_input_state(input_state_cb);
  retro_init();
  retro_set_controller_port_device(0, RETRO_DEVICE_JOYPAD);

  bool ok;
  if (content && *content && strcmp(content, "-") != 0)
  {
    struct retro_game_info gi;
    memset(&gi, 0, sizeof(gi));
    gi.path = content;
    ok = retro_load_game(&gi);
  }
  else
  {
    ok = retro_load_game(NULL);
  }
  if (!ok)
  {
    fprintf(stderr, "retro_load_game failed for %s\n", content ? content : "(no content)");
    return false;
  }
  struct retro_system_av_info av;
  retro_get_system_av_info(&av);
  if (av.timing.fps > 1.0)
    fps = av.timing.fps;
  fprintf(stderr, "loaded %s: %ux%u @ %.3f Hz, audio %.0f Hz, CPU %s\n", content ? content : "(no disc)",
          av.geometry.base_width, av.geometry.base_height, fps, av.timing.sample_rate, opt_cpu);
  return true;
}

#ifndef SS_WEB_HOST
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

int main(int argc, char** argv)
{
  verbose = getenv("VERBOSE") != NULL;
  const char* ppm = getenv("SS_PPM");
  int warmup = getenv("SS_WARMUP") ? atoi(getenv("SS_WARMUP")) : 60;
  if (getenv("SS_CPU"))
    opt_cpu = getenv("SS_CPU");
  if (getenv("SS_BIOS_DIR"))
    system_dir = getenv("SS_BIOS_DIR");
  const char* content = NULL;
  int frames = 600, positional = 0;
  for (int i = 1; i < argc; i++)
  {
    if (!strncmp(argv[i], "--cpu=", 6))
      opt_cpu = argv[i] + 6;
    else if (!strncmp(argv[i], "--bios-dir=", 11))
      system_dir = argv[i] + 11;
    else if (!strncmp(argv[i], "--ppm=", 6))
      ppm = argv[i] + 6;
    else if (!strncmp(argv[i], "--warmup=", 9))
      warmup = atoi(argv[i] + 9);
    else if (positional++ == 0)
      content = argv[i];
    else
      frames = atoi(argv[i]);
  }

  if (!start_core(content))
    return 1;

  for (int i = 0; i < warmup; i++)
    retro_run();
  size_t samples = 0;
  const double t0 = now_seconds();
  for (int i = 0; i < frames; i++)
  {
    audio_frames = 0;
    retro_run();
    samples += audio_frames;
  }
  const double dt = now_seconds() - t0;
  const double emu_fps = frames / dt;
  printf("CPU=%s frames=%d time=%.3fs  %.1f fps  %.1f%% of real time (%.2f Hz)  audio %zu frames (%.0f/s emulated)\n",
         opt_cpu, frames, dt, emu_fps, 100.0 * emu_fps / fps, fps, samples, samples * fps / frames);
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
    case 0x10: return RETRO_DEVICE_ID_JOYPAD_L;      /* Q: L1 */
    case 0x11: return RETRO_DEVICE_ID_JOYPAD_R;      /* W: R1 */
    case 0x12: return RETRO_DEVICE_ID_JOYPAD_L2;     /* E: L2 */
    case 0x13: return RETRO_DEVICE_ID_JOYPAD_R2;     /* R: R2 */
    case 0x1c:                                       /* Enter */
    case 0x11c: return RETRO_DEVICE_ID_JOYPAD_START; /* NumpadEnter */
    case 0x2a:                                       /* ShiftLeft */
    case 0x36:                                       /* ShiftRight */
    case 0x0e: return RETRO_DEVICE_ID_JOYPAD_SELECT; /* Backspace */
    default: return -1;
  }
}

/* Returns true when an input hand-over happened (more events may follow at once). */
static bool web_poll_input(void)
{
  int in[2];
  if (!js_input(in))
    return false;
  const int bit = pad_bit_for_scancode(in[0]);
  if (bit >= 0)
  {
    if (in[1])
      pad_bits |= (uint16_t)(1u << bit);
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

/* ---- the CD slot (3d-web/src/media/psx-cd-swap.ts through workerApi.media): the next command, taken
   once (1 insert the disc named into buf, 2 take the disc out; 0 none), and its result (1 done, 0 the
   core could not open the image). */
EM_JS(int, js_take_disc, (char* buf, int len), {
  var m = workerApi.media;
  var c = m && m.takeDisc ? m.takeDisc() : null;
  if (!c)
    return 0;
  var b = new TextEncoder().encode(c.name || "");
  var n = Math.min(b.length, len - 1);
  HEAPU8.set(b.subarray(0, n), buf);
  HEAPU8[buf + n] = 0;
  return c.action;
});
EM_JS(void, js_disc_done, (int action, int ok), {
  if (workerApi.media && workerApi.media.discDone)
    workerApi.media.discDone(action, ok);
});

/* No disc has been in since power on: a disc put in now resets the console, so it boots (the
   shell would only show the disc in its CD player). A swap (a disc was in before) does not. */
static bool had_disc;

static bool disc_insert(const char* path)
{
  if (!have_disk_ctl)
    return false;
  disk_ctl.set_eject_state(true);
  unsigned n = disk_ctl.get_num_images();
  if (n == 0)
  {
    if (!disk_ctl.add_image_index())
      return false;
    n = disk_ctl.get_num_images();
  }
  struct retro_game_info gi;
  memset(&gi, 0, sizeof(gi));
  gi.path = path;
  if (!disk_ctl.replace_image_index(n - 1, &gi) || !disk_ctl.set_image_index(n - 1))
    return false;
  if (!disk_ctl.set_eject_state(false))
  {
    disk_ctl.set_eject_state(true); /* left empty, as a refused image leaves the drive */
    return false;
  }
  return true;
}

/* Runs a waiting CD command. `started`: frames have run (a disc before the first frame just boots). */
static void web_poll_disc(bool started)
{
  char name[1024];
  const int action = js_take_disc(name, sizeof(name));
  if (action == 1)
  {
    const bool ok = disc_insert(name);
    fprintf(stderr, "disc: %s %s\n", ok ? "inserted" : "could not open", name);
    if (ok && started && !had_disc)
      retro_reset();
    if (ok)
      had_disc = true;
    js_disc_done(1, ok ? 1 : 0);
  }
  else if (action == 2)
  {
    if (have_disk_ctl)
      disk_ctl.set_eject_state(true);
    js_disc_done(2, 1);
  }
}

/* ---- disks: libretro VFS over workerApi.disks, for files that are not in the Emscripten FS.
   The core's hybrid VFS (dep/libretro-common/vfs/vfs_hybrid.c, built with VFS_HYBRID_SANDBOXED=1)
   tries the local file first and falls back here, so a .cue in MEMFS can name a .bin that is read
   in pieces from the page's chunked disk. A path matches a disk by its whole name, else by its last
   component: a library disc's files are disks named m-<id>-<file>/<name> (shared.ts mediaDiskName), so
   a .cue at m-<id>-0/game.cue names its track as m-<id>-0/game.bin while the disk is m-<id>-1/game.bin.
   Disks of the same item win, then any, then the same name in another case (cue sheets often differ). */
EM_JS(int, js_disk_open, (const char* path), {
  var d = workerApi.disks;
  if (!d || !d.names)
    return -1;
  var names = d.names();
  var p = UTF8ToString(path);
  if (p.indexOf("://") >= 0)
    p = p.slice(p.indexOf("://") + 3);
  if (p.slice(0, 2) == "./")
    p = p.slice(2);
  while (p.charAt(0) == "/")
    p = p.slice(1);
  if (names.indexOf(p) >= 0)
    return d.open(p);
  var last = function(s) { return s.slice(s.lastIndexOf("/") + 1); };
  var base = last(p);
  var slash = p.indexOf("/");
  var dir = slash > 0 ? p.slice(0, slash) : "";
  var item = dir ? dir.slice(0, dir.lastIndexOf("-") + 1) : null;
  var pick = names.filter(function(n) { return last(n) === base; });
  if (!pick.length)
    pick = names.filter(function(n) { return last(n).toLowerCase() === base.toLowerCase(); });
  if (!pick.length)
    return -1;
  var same = item ? pick.filter(function(n) { return n.indexOf(item) === 0; }) : [];
  return d.open((same.length ? same : pick)[0]);
});
EM_JS(double, js_disk_size, (int id), { return workerApi.disks.size(id); });
EM_JS(int, js_disk_read, (int id, void* p, double offset, int len), { return workerApi.disks.read(id, p, offset, len); });
EM_JS(void, js_disk_close, (int id), {
  if (workerApi.disks.close)
    workerApi.disks.close(id);
});

struct retro_vfs_file_handle
{
  int id;
  int64_t size, pos;
  char* path;
};

static const char* vfs_get_path(struct retro_vfs_file_handle* h) { return h->path; }

static struct retro_vfs_file_handle* vfs_open(const char* path, unsigned mode, unsigned hints)
{
  (void)hints;
  if (!path || (mode & RETRO_VFS_FILE_ACCESS_WRITE))
    return NULL;
  const int id = js_disk_open(path);
  if (id < 0)
    return NULL;
  struct retro_vfs_file_handle* h = (struct retro_vfs_file_handle*)calloc(1, sizeof(*h));
  h->id = id;
  h->size = (int64_t)js_disk_size(id);
  h->path = strdup(path);
  return h;
}

static int vfs_close(struct retro_vfs_file_handle* h)
{
  js_disk_close(h->id);
  free(h->path);
  free(h);
  return 0;
}

static int64_t vfs_size(struct retro_vfs_file_handle* h) { return h->size; }
static int64_t vfs_tell(struct retro_vfs_file_handle* h) { return h->pos; }

static int64_t vfs_seek(struct retro_vfs_file_handle* h, int64_t offset, int whence)
{
  int64_t p = offset;
  if (whence == RETRO_VFS_SEEK_POSITION_CURRENT)
    p += h->pos;
  else if (whence == RETRO_VFS_SEEK_POSITION_END)
    p += h->size;
  if (p < 0)
    return -1;
  h->pos = p;
  return 0; /* as libretro-common's own implementation (fseek): 0 on success, which rfseek() callers test */
}

static int64_t vfs_read(struct retro_vfs_file_handle* h, void* s, uint64_t len)
{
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
  (void)h; (void)s; (void)len;
  return -1;
}

static int vfs_flush(struct retro_vfs_file_handle* h) { (void)h; return 0; }
static int vfs_remove(const char* path) { (void)path; return -1; }
static int vfs_rename(const char* a, const char* b) { (void)a; (void)b; return -1; }
static int64_t vfs_truncate(struct retro_vfs_file_handle* h, int64_t len) { (void)h; (void)len; return -1; }

static int vfs_stat(const char* path, int32_t* size)
{
  if (!path)
    return 0;
  const int id = js_disk_open(path);
  if (id < 0)
    return 0;
  if (size)
    *size = (int32_t)js_disk_size(id);
  js_disk_close(id);
  return RETRO_VFS_STAT_IS_VALID;
}

static int vfs_mkdir(const char* dir) { (void)dir; return -1; }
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

/* ---- BIOS: a bios.bin / scph*.bin in the working directory, else OpenBIOS */
static void pick_bios_dir(void)
{
  static char cwd[1024];
  DIR* d = opendir(".");
  if (!d)
    return;
  struct dirent* e;
  while ((e = readdir(d)) != NULL)
  {
    if (is_bios_name(e->d_name) && getcwd(cwd, sizeof(cwd)))
    {
      system_dir = cwd;
      fprintf(stderr, "BIOS: using %s in %s\n", e->d_name, cwd);
      break;
    }
  }
  closedir(d);
  if (system_dir != cwd)
    fprintf(stderr, "BIOS: none found, using OpenBIOS\n");
}

int main(int argc, char** argv)
{
  verbose = getenv("VERBOSE") != NULL;
  const char* content = NULL;
  int64_t max_frames = -1;
  for (int i = 1; i < argc; i++)
  {
    if (!strncmp(argv[i], "--cpu=", 6))
      opt_cpu = argv[i] + 6;
    else if (!strncmp(argv[i], "--max-frames=", 13))
      max_frames = atoll(argv[i] + 13); /* for smoke tests */
    else
      content = argv[i];
  }
  pick_bios_dir();
  if (!start_core(content))
    return 1;
  /* One line the page reads (3d-web/src/main.ts): which BIOS is running. */
  fprintf(stderr, "BIOS in use: %s\n", bios_in_use[0] ? bios_in_use : "OpenBIOS");

  js_audio_open(44100);
  double next = now_seconds();
  double speed_t0 = next, speed_emulated = 0;

  for (int64_t frame = 0; max_frames < 0 || frame < max_frames; frame++)
  {
    while (web_poll_input())
      ; /* take every queued key event */
    web_poll_disc(frame > 0);
    if (js_consume_reset())
      retro_reset(); /* the reset button: a hard reset, as the console's own */
    audio_frames = 0;
    retro_run();
    web_present();
    web_audio();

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
  retro_unload_game();
  retro_deinit();
  return 0;
}
#endif
