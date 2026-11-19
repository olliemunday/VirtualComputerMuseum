/* Frontend for the Flycast (Dreamcast) libretro core, linked statically into a wasm module.
 *
 * Two hosts, picked at compile time:
 *
 *   headless (default; Node with NODERAWFS): CPU/boot test and benchmark
 *     flycast [--bios-dir=DIR] [--warmup=N] [--hle|--no-hle] [content] [frames]
 *       content  .elf/.cdi/.gdi/.chd/.cue..., or "-" / nothing for no disc (needs a real BIOS)
 *       frames   frames to run and time (default 600), after --warmup frames (default 60)
 *       DIR      system directory holding dc/dc_boot.bin (+ dc/dc_flash.bin); without one, HLE BIOS (reios)
 *     Node has no WebGL: the frontend refuses SET_HW_RENDER and the core runs with its null renderer
 *     (a core change for Emscripten), so the TA lists are parsed but nothing is drawn.
 *
 *   web (-DFC_WEB_HOST): main() runs on the page's emulator worker (3d-web/src/vm/worker.ts) and talks to it
 *     through globalThis.workerApi: video, audio, input (Dreamcast pad 1 from the keyboard), real-time pacing
 *     with workerApi.sleep(), disks from workerApi.disks through a libretro VFS.
 *     Rendering: Flycast's GLES3 renderer on a WebGL2 context of an OffscreenCanvas created here in the
 *     worker (registered with Emscripten's GL library), drawing into an FBO that is read back with
 *     glReadPixels after each frame and sent through workerApi.blit like every other emulator.
 *     flycast [--max-frames=N] [content]
 */
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <time.h>
#include <dirent.h>
#include <unistd.h>

#include "libretro.h"
#include <zlib.h>

#include <emscripten.h>
#ifdef FC_WEB_HOST
#include <emscripten/html5_webgl.h>
#include <GLES3/gl3.h>
#endif

/* ------------------------------------------------------------------ state */

static const char* system_dir = ".";
static const char* save_dir = ".";
static double fps = 59.94;
static bool verbose;
static bool hle_bios = true;

/* Last frame as RGBA8888 (top row first). */
static uint8_t* rgba;
static unsigned rgba_w, rgba_h;
static bool frame_new;
static uint64_t frames_presented; /* frames that were not dupes */

/* Audio of the current frame, S16 stereo interleaved (host order). */
static int16_t audio_buf[48000];
static size_t audio_frames;

/* Dreamcast pad 1: bit per RETRO_DEVICE_ID_JOYPAD_*. */
static uint16_t pad_bits;
static uint16_t pad_latched;  /* pressed keys held down for at least latch_frames frames */
static int latch_frames;

/* HW rendering (web): the core's callback struct, and whether a GL context exists. */
static struct retro_hw_render_callback hw;
static bool have_gl;
static bool hw_requested;

/* ------------------------------------------------------------------ libretro callbacks */

static void log_cb(enum retro_log_level level, const char* fmt, ...)
{
  if (level < RETRO_LOG_INFO && !verbose)
    return;
  char line[1024];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(line, sizeof(line), fmt, ap);
  va_end(ap);
  fputs(line, stderr);
  size_t n = strlen(line);
  if (n && line[n - 1] != '\n')
    fputc('\n', stderr);
}

#ifdef FC_WEB_HOST
static struct retro_vfs_interface* get_web_vfs(void);
static uintptr_t get_current_framebuffer(void);
static retro_proc_address_t get_proc_address(const char* sym);
#endif

/* Core option keys: the libretro core still uses the "reicast_" prefix (CORE_OPTION_NAME in
   shell/libretro/libretro_core_option_defines.h); "flycast_" is accepted too. */
static const char* option_value(const char* full_key)
{
  char key[128];
  if (!strncmp(full_key, "reicast_", 8))
    snprintf(key, sizeof(key), "flycast_%s", full_key + 8);
  else
    snprintf(key, sizeof(key), "%s", full_key);
  if (!strcmp(key, "flycast_threaded_rendering"))
    return "disabled"; /* everything on this one thread (no pthreads) */
  if (!strcmp(key, "flycast_hle_bios"))
    return hle_bios ? "enabled" : "disabled";
  if (!strcmp(key, "flycast_internal_resolution"))
    return "640x480";
  if (!strcmp(key, "flycast_digital_triggers"))
    return "enabled";
  if (!strcmp(key, "flycast_auto_skip_frame") || !strcmp(key, "flycast_frame_skipping"))
    return "disabled";
  if (!strcmp(key, "flycast_emulate_bba") || !strcmp(key, "flycast_upnp") || !strcmp(key, "flycast_dcnet") ||
      !strcmp(key, "flycast_network_output"))
    return "disabled";
  if (!strcmp(key, "flycast_enable_dsp"))
    return getenv("FC_DSP") ? getenv("FC_DSP") : "disabled";
  if (!strcmp(key, "flycast_alpha_sorting"))
    return "per-strip (fast, least accurate)";
  if (!strcmp(key, "flycast_gdrom_fast_loading"))
    return "enabled";
  if (!strcmp(key, "flycast_vmu1_screen_display"))
    return "disabled";
  return NULL;
}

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
      return *(const enum retro_pixel_format*)data == RETRO_PIXEL_FORMAT_XRGB8888 ||
             *(const enum retro_pixel_format*)data == RETRO_PIXEL_FORMAT_RGB565;
    case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO:
    {
      const struct retro_system_av_info* av = (const struct retro_system_av_info*)data;
      if (av->timing.fps > 1.0)
        fps = av->timing.fps;
      return true;
    }
    case RETRO_ENVIRONMENT_GET_PREFERRED_HW_RENDER:
#ifdef FC_WEB_HOST
      if (have_gl)
      {
        *(unsigned*)data = RETRO_HW_CONTEXT_OPENGLES3;
        return true;
      }
#endif
      return false;
    case RETRO_ENVIRONMENT_SET_HW_RENDER:
    {
      struct retro_hw_render_callback* cb = (struct retro_hw_render_callback*)data;
#ifdef FC_WEB_HOST
      if (have_gl && (cb->context_type == RETRO_HW_CONTEXT_OPENGLES3 || cb->context_type == RETRO_HW_CONTEXT_OPENGLES2 ||
                      cb->context_type == RETRO_HW_CONTEXT_OPENGLES_VERSION))
      {
        cb->get_current_framebuffer = get_current_framebuffer;
        cb->get_proc_address = get_proc_address;
        hw = *cb;
        hw_requested = true;
        return true;
      }
#endif
      (void)cb;
      return false; /* no GL: the core falls back to its null renderer */
    }
    case RETRO_ENVIRONMENT_SET_MESSAGE:
    {
      const struct retro_message* m = (const struct retro_message*)data;
      if (m && m->msg)
        fprintf(stderr, "[flycast] %s\n", m->msg);
      return true;
    }
    case RETRO_ENVIRONMENT_SET_GEOMETRY:
    case RETRO_ENVIRONMENT_SET_VARIABLES:
    case RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME:
    case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS:
    case RETRO_ENVIRONMENT_SET_CONTROLLER_INFO:
    case RETRO_ENVIRONMENT_SET_PERFORMANCE_LEVEL:
    case RETRO_ENVIRONMENT_SET_CORE_OPTIONS_DISPLAY:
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
      v->value = option_value(v->key);
      return v->value != NULL;
    }
#ifdef FC_WEB_HOST
    case RETRO_ENVIRONMENT_GET_VFS_INTERFACE:
    {
      struct retro_vfs_interface_info* info = (struct retro_vfs_interface_info*)data;
      if (info->required_interface_version > 3)
        return false;
      info->iface = get_web_vfs();
      info->required_interface_version = 3;
      return true;
    }
#endif
    default:
      return false;
  }
}

#ifdef FC_WEB_HOST
/* ---- GL: a WebGL2 context on an OffscreenCanvas made in this worker, and an FBO for the core */
EM_JS(int, js_gl_create, (int w, int h), {
  if (typeof OffscreenCanvas === 'undefined')
    return 0;
  var canvas = new OffscreenCanvas(w, h);
  var attrs = {
    alpha : false, depth : true, stencil : true, antialias : false, premultipliedAlpha : false,
    preserveDrawingBuffer : false, powerPreference : 'high-performance'
  };
  var ctx = canvas.getContext('webgl2', attrs);
  if (!ctx)
    return 0;
  attrs.majorVersion = 2;
  attrs.minorVersion = 0;
  attrs.enableExtensionsByDefault = 1;
  Module.fcCanvas = canvas;
  var handle = GL.registerContext(ctx, attrs);
  GL.makeContextCurrent(handle);
  return handle;
});

/* --profile: time spent in WebGL calls (every method of the context wrapped), for the per-frame time split. */
static bool profiling;
EM_JS(void, js_gl_profile, (void), {
  var ctx = GLctx;
  Module.fcGlMs = 0;
  for (var k in ctx) {
    if (typeof ctx[k] !== 'function') continue;
    (function(name, fn) {
      ctx[name] = function() {
        var t = performance.now();
        try { return fn.apply(ctx, arguments); } finally { Module.fcGlMs += performance.now() - t; }
      };
    })(k, ctx[k]);
  }
});
EM_JS(double, js_gl_ms, (void), { var v = Module.fcGlMs || 0; Module.fcGlMs = 0; return v; });
static double now_seconds(void);
static double prof_finish, prof_read, prof_readpix;  /* seconds, accumulated */

/* The GPU path: the frame is copied (glBlitFramebuffer) from the core's FBO to the canvas's own framebuffer and
   the canvas is handed to the page as a transferred ImageBitmap (workerApi.presentBitmap): no glReadPixels, no
   CPU copy, and the worker doesn't wait for the GPU. --readback (or a host without presentBitmap) reads it back. */
static bool use_bitmap = true;
static bool no_gl;
EM_JS(int, js_present_bitmap, (int w, int h), {
  var c = Module.fcCanvas;
  if (!c || typeof workerApi === 'undefined' || !workerApi.presentBitmap || typeof c.transferToImageBitmap !== 'function')
    return 0;
  workerApi.presentBitmap(c.transferToImageBitmap());
  return 1;
});
EM_JS(void, js_canvas_size, (int w, int h), {
  var c = Module.fcCanvas;
  if (c && (c.width !== w || c.height !== h)) { c.width = w; c.height = h; }
});

static GLuint fbo, fbo_tex, fbo_depth;
static unsigned fbo_w, fbo_h;

static void make_fbo(unsigned w, unsigned h)
{
  glGenFramebuffers(1, &fbo);
  glGenTextures(1, &fbo_tex);
  glBindTexture(GL_TEXTURE_2D, fbo_tex);
  glTexStorage2D(GL_TEXTURE_2D, 1, GL_RGBA8, w, h);
  glGenRenderbuffers(1, &fbo_depth);
  glBindRenderbuffer(GL_RENDERBUFFER, fbo_depth);
  glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH24_STENCIL8, w, h);
  glBindFramebuffer(GL_FRAMEBUFFER, fbo);
  glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, fbo_tex, 0);
  glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_STENCIL_ATTACHMENT, GL_RENDERBUFFER, fbo_depth);
  const GLenum st = glCheckFramebufferStatus(GL_FRAMEBUFFER);
  if (st != GL_FRAMEBUFFER_COMPLETE)
    fprintf(stderr, "FBO incomplete: 0x%x\n", st);
  glBindFramebuffer(GL_FRAMEBUFFER, 0);
  glBindTexture(GL_TEXTURE_2D, 0);
  glBindRenderbuffer(GL_RENDERBUFFER, 0);
  fbo_w = w;
  fbo_h = h;
}

static uintptr_t get_current_framebuffer(void) { return fbo; }

static retro_proc_address_t get_proc_address(const char* sym)
{
  return (retro_proc_address_t)emscripten_webgl_get_proc_address(sym);
}

/* Copies the frame to the canvas and sends it as an ImageBitmap; false: not available, read it back instead. */
static bool present_gpu(unsigned width, unsigned height)
{
  if (width > fbo_w)
    width = fbo_w;
  if (height > fbo_h)
    height = fbo_h;
  const double t0 = profiling ? now_seconds() : 0;
  js_canvas_size((int)width, (int)height);
  GLint read_fb = 0, draw_fb = 0;
  glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING, &read_fb);
  glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &draw_fb);
  const GLboolean scissor = glIsEnabled(GL_SCISSOR_TEST);
  if (scissor)
    glDisable(GL_SCISSOR_TEST); /* the scissor test applies to blits */
  glBindFramebuffer(GL_READ_FRAMEBUFFER, fbo);
  glBindFramebuffer(GL_DRAW_FRAMEBUFFER, 0);
  glBlitFramebuffer(0, 0, width, height, 0, 0, width, height, GL_COLOR_BUFFER_BIT, GL_NEAREST);
  if (scissor)
    glEnable(GL_SCISSOR_TEST);
  glBindFramebuffer(GL_READ_FRAMEBUFFER, read_fb);
  glBindFramebuffer(GL_DRAW_FRAMEBUFFER, draw_fb);
  const bool ok = js_present_bitmap((int)width, (int)height) != 0;
  if (profiling)
    prof_read += now_seconds() - t0;
  return ok;
}

/* Reads the frame the core drew into the FBO (bottom row first) into rgba (top row first). */
static void read_frame(unsigned width, unsigned height)
{
  if (width > fbo_w)
    width = fbo_w;
  if (height > fbo_h)
    height = fbo_h;
  if (width != rgba_w || height != rgba_h)
  {
    uint8_t* p = (uint8_t*)realloc(rgba, (size_t)width * height * 4);
    if (!p)
      return;
    rgba = p;
    rgba_w = width;
    rgba_h = height;
  }
  static uint8_t* tmp;
  static size_t tmp_size;
  const size_t pitch = (size_t)width * 4;
  if (tmp_size < pitch * height)
  {
    tmp = (uint8_t*)realloc(tmp, pitch * height);
    tmp_size = pitch * height;
  }
  double t0 = 0;
  if (profiling)
  {
    t0 = now_seconds();
    glFinish(); /* the GPU's share of the core's rendering, so the readback doesn't hide it */
    const double t1 = now_seconds();
    prof_finish += t1 - t0;
    t0 = t1;
  }
  glBindFramebuffer(GL_FRAMEBUFFER, fbo);
  glPixelStorei(GL_PACK_ALIGNMENT, 4);
  glReadPixels(0, 0, width, height, GL_RGBA, GL_UNSIGNED_BYTE, tmp);
  if (profiling)
    prof_readpix += now_seconds() - t0;
  glBindFramebuffer(GL_FRAMEBUFFER, 0);
  for (unsigned y = 0; y < height; y++)
  {
    uint8_t* out = rgba + (size_t)y * pitch;
    memcpy(out, tmp + (size_t)(height - 1 - y) * pitch, pitch);
    for (unsigned x = 0; x < width; x++)
      out[x * 4 + 3] = 0xff;
  }
  if (profiling)
    prof_read += now_seconds() - t0;
  frame_new = true;
}
#endif

static void video_cb(const void* data, unsigned width, unsigned height, size_t pitch)
{
  (void)pitch;
  if (!data || !width || !height)
    return; /* dupe */
  frames_presented++;
#ifdef FC_WEB_HOST
  if (data == RETRO_HW_FRAME_BUFFER_VALID && have_gl && fbo)
  {
    if (use_bitmap && present_gpu(width, height))
      return;
    use_bitmap = false;
    read_frame(width, height);
  }
#endif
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
  const unsigned bits = pad_bits | pad_latched;
  if (id == RETRO_DEVICE_ID_JOYPAD_MASK)
    return (int16_t)bits;
  return id < 16 ? (bits >> id) & 1 : 0;
}

static double now_seconds(void)
{
  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  return ts.tv_sec + ts.tv_nsec / 1e9;
}

/* Load the core with content (NULL or "-": no disc, which needs a real BIOS). */
static bool start_core(const char* content)
{
  retro_set_environment(env_cb);
  retro_set_video_refresh(video_cb);
  retro_set_audio_sample(audio_cb);
  retro_set_audio_sample_batch(audio_batch_cb);
  retro_set_input_poll(input_poll_cb);
  retro_set_input_state(input_state_cb);
  retro_init();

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
  retro_set_controller_port_device(0, RETRO_DEVICE_JOYPAD);
  struct retro_system_av_info av;
  retro_get_system_av_info(&av);
  if (av.timing.fps > 1.0)
    fps = av.timing.fps;
#ifdef FC_WEB_HOST
  if (hw_requested)
  {
    unsigned w = av.geometry.max_width > 640 ? av.geometry.max_width : 640;
    unsigned h = av.geometry.max_height > 480 ? av.geometry.max_height : 480;
    make_fbo(w, h);
    if (hw.context_reset)
      hw.context_reset(); /* the core sets up its GL renderer now */
  }
#endif
  fprintf(stderr, "loaded %s: %ux%u (max %ux%u) @ %.3f Hz, audio %.0f Hz, BIOS %s, renderer %s\n",
          content ? content : "(no disc)", av.geometry.base_width, av.geometry.base_height, av.geometry.max_width,
          av.geometry.max_height, fps, av.timing.sample_rate, hle_bios ? "HLE (reios)" : "dc_boot.bin",
          hw_requested ? "GLES3/WebGL2" : "none");
  return true;
}

static bool file_exists(const char* p)
{
  struct stat st;
  return stat(p, &st) == 0;
}

#ifndef FC_WEB_HOST
/* ================================================================== headless host */

int main(int argc, char** argv)
{
  verbose = getenv("VERBOSE") != NULL;
  int warmup = 60;
  const char* content = NULL;
  int frames = 600, positional = 0;
  int force_hle = -1;
  for (int i = 1; i < argc; i++)
  {
    if (!strncmp(argv[i], "--bios-dir=", 11))
      system_dir = argv[i] + 11;
    else if (!strncmp(argv[i], "--warmup=", 9))
      warmup = atoi(argv[i] + 9);
    else if (!strcmp(argv[i], "--hle"))
      force_hle = 1;
    else if (!strcmp(argv[i], "--no-hle"))
      force_hle = 0;
    else if (!strcmp(argv[i], "-v"))
      verbose = true;
    else if (positional++ == 0)
      content = argv[i];
    else
      frames = atoi(argv[i]);
  }
  char boot[1100];
  snprintf(boot, sizeof(boot), "%s/dc/dc_boot.bin", system_dir);
  hle_bios = force_hle >= 0 ? force_hle == 1 : !file_exists(boot);

  if (!start_core(content))
    return 1;

  for (int i = 0; i < warmup; i++)
    retro_run();
  size_t samples = 0;
  const uint64_t presented0 = frames_presented;
  const double t0 = now_seconds();
  uint32_t audio_crc = crc32(0L, Z_NULL, 0);
  for (int i = 0; i < frames; i++)
  {
    audio_frames = 0;
    retro_run();
    samples += audio_frames;
    audio_crc = crc32(audio_crc, (const Bytef*)audio_buf, (uInt)(audio_frames * 4));
  }
  const double dt = now_seconds() - t0;
  const double emu_fps = frames / dt;
  /* A retro_run is not one vblank: the core returns when the game presents a frame (or after 50 ms of
     emulated time without one), so emulated time is measured by the sound output (44100 Hz). */
  const double emulated = samples / 44100.0;
  printf("runs=%d time=%.3fs  %.1f runs/s  emulated %.3fs = %.1f%% of real time (by audio)  new frames %llu\n",
         frames, dt, emu_fps, emulated, 100.0 * emulated / dt, (unsigned long long)(frames_presented - presented0));
  /* Identical-output check for build comparisons: the sound of the timed runs and the system RAM at the end. */
  const void* ram = retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
  const size_t ram_size = retro_get_memory_size(RETRO_MEMORY_SYSTEM_RAM);
  printf("crc audio %08x ram %08x\n", (unsigned)audio_crc,
         ram ? (unsigned)crc32(0L, (const Bytef*)ram, (uInt)ram_size) : 0u);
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

/* libretro joypad ids as the Flycast core maps them to the Dreamcast pad (libretro.cpp):
   B -> A, A -> B, Y -> X, X -> Y, L2/R2 -> the L/R triggers (digital_triggers on), L/R -> C/Z. */
static int pad_bit_for_scancode(int code)
{
  switch (code)
  {
    case 0x148: return RETRO_DEVICE_ID_JOYPAD_UP;    /* ArrowUp */
    case 0x150: return RETRO_DEVICE_ID_JOYPAD_DOWN;  /* ArrowDown */
    case 0x14b: return RETRO_DEVICE_ID_JOYPAD_LEFT;  /* ArrowLeft */
    case 0x14d: return RETRO_DEVICE_ID_JOYPAD_RIGHT; /* ArrowRight */
    case 0x2c: return RETRO_DEVICE_ID_JOYPAD_B;      /* Z: A */
    case 0x2d: return RETRO_DEVICE_ID_JOYPAD_A;      /* X: B */
    case 0x1e: return RETRO_DEVICE_ID_JOYPAD_Y;      /* A: X */
    case 0x1f: return RETRO_DEVICE_ID_JOYPAD_X;      /* S: Y */
    case 0x10: return RETRO_DEVICE_ID_JOYPAD_L2;     /* Q: L trigger */
    case 0x11: return RETRO_DEVICE_ID_JOYPAD_R2;     /* W: R trigger */
    case 0x1c:                                       /* Enter */
    case 0x11c: return RETRO_DEVICE_ID_JOYPAD_START; /* NumpadEnter */
    default: return -1;
  }
}

static bool web_poll_input(void)
{
  int in[2];
  if (!js_input(in))
    return false;
  const int bit = pad_bit_for_scancode(in[0]);
  if (bit >= 0)
  {
    if (in[1])
    {
      pad_bits |= (uint16_t)(1u << bit);
      pad_latched |= (uint16_t)(1u << bit); /* a tap shorter than a frame still reaches the game */
      latch_frames = 4;
    }
    else
      pad_bits &= (uint16_t) ~(1u << bit);
  }
  return true;
}

EM_JS(void, js_sleep, (double seconds), { workerApi.sleep(seconds); });
EM_JS(int, js_consume_reset, (void), { return workerApi.consumeReset ? workerApi.consumeReset() : 0; });
EM_JS(void, js_speed, (int percent), {
  if (workerApi.reportSpeed)
    workerApi.reportSpeed(percent);
});

/* ---- disks: libretro VFS over workerApi.disks, for files that are not in the Emscripten FS.
   Flycast opens files through libretro filestream for its CHD/CDI/GDI readers only partly; files the core
   opens with plain stdio must be in MEMFS (the page's `files`). A path matches a disk by its last component. */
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

/* Local files first (MEMFS), then the page's disks. */
struct retro_vfs_file_handle
{
  FILE* fp; /* local */
  int id;   /* disk */
  int64_t size, pos;
  char* path;
};

static const char* base_name(const char* path)
{
  const char* s = strrchr(path, '/');
  return s ? s + 1 : path;
}

static const char* vfs_get_path(struct retro_vfs_file_handle* h) { return h->path; }

static struct retro_vfs_file_handle* vfs_open(const char* path, unsigned mode, unsigned hints)
{
  (void)hints;
  if (!path)
    return NULL;
  const char* m = (mode & RETRO_VFS_FILE_ACCESS_WRITE)
                      ? ((mode & RETRO_VFS_FILE_ACCESS_UPDATE_EXISTING) ? "r+b" : ((mode & RETRO_VFS_FILE_ACCESS_READ) ? "w+b" : "wb"))
                      : "rb";
  FILE* fp = fopen(path, m);
  if (fp)
  {
    struct retro_vfs_file_handle* h = (struct retro_vfs_file_handle*)calloc(1, sizeof(*h));
    h->fp = fp;
    h->id = -1;
    h->path = strdup(path);
    return h;
  }
  if (mode & RETRO_VFS_FILE_ACCESS_WRITE)
    return NULL;
  const int id = js_disk_open(base_name(path));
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
    long p = ftell(h->fp);
    fseek(h->fp, 0, SEEK_END);
    long s = ftell(h->fp);
    fseek(h->fp, p, SEEK_SET);
    return s;
  }
  return h->size;
}
static int64_t vfs_tell(struct retro_vfs_file_handle* h) { return h->fp ? ftell(h->fp) : h->pos; }

static int64_t vfs_seek(struct retro_vfs_file_handle* h, int64_t offset, int whence)
{
  if (h->fp)
    return fseek(h->fp, (long)offset, whence == RETRO_VFS_SEEK_POSITION_CURRENT ? SEEK_CUR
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
    return (int64_t)fread(s, 1, len, h->fp);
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
  return h->fp ? (int64_t)fwrite(s, 1, len, h->fp) : -1;
}

static int vfs_flush(struct retro_vfs_file_handle* h) { return h->fp ? fflush(h->fp) : 0; }
static int vfs_remove(const char* path) { return remove(path); }
static int vfs_rename(const char* a, const char* b) { return rename(a, b); }
static int64_t vfs_truncate(struct retro_vfs_file_handle* h, int64_t len) { (void)h; (void)len; return -1; }

static int vfs_stat(const char* path, int32_t* size)
{
  if (!path)
    return 0;
  struct stat st;
  if (stat(path, &st) == 0)
  {
    if (size)
      *size = (int32_t)st.st_size;
    return RETRO_VFS_STAT_IS_VALID | (S_ISDIR(st.st_mode) ? RETRO_VFS_STAT_IS_DIRECTORY : 0);
  }
  const int id = js_disk_open(base_name(path));
  if (id < 0)
    return 0;
  if (size)
    *size = (int32_t)js_disk_size(id);
  js_disk_close(id);
  return RETRO_VFS_STAT_IS_VALID;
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
static struct retro_vfs_interface* get_web_vfs(void) { return &web_vfs; }

/* ---- BIOS: dc_boot.bin (+ dc_flash.bin) in the working directory are moved to ./dc/, where the core looks
   (<system>/dc/); otherwise the HLE BIOS (reios), which needs content. */
static void pick_bios(void)
{
  static char cwd[1024];
  if (!getcwd(cwd, sizeof(cwd)))
    strcpy(cwd, ".");
  system_dir = cwd;
  save_dir = cwd;
  mkdir("dc", 0777);
  if (file_exists("dc_boot.bin"))
    rename("dc_boot.bin", "dc/dc_boot.bin");
  if (file_exists("dc_flash.bin"))
    rename("dc_flash.bin", "dc/dc_flash.bin");
  hle_bios = !file_exists("dc/dc_boot.bin");
  fprintf(stderr, "BIOS in use: %s\n", hle_bios ? "HLE (reios)" : "dc_boot.bin");
}

int main(int argc, char** argv)
{
  verbose = getenv("VERBOSE") != NULL;
  const char* content = NULL;
  int64_t max_frames = -1;
  for (int i = 1; i < argc; i++)
  {
    if (!strncmp(argv[i], "--max-frames=", 13))
      max_frames = atoll(argv[i] + 13); /* for smoke tests */
    else if (!strcmp(argv[i], "-v"))
      verbose = true;
    else if (!strcmp(argv[i], "--profile"))
      profiling = true;
    else if (!strcmp(argv[i], "--readback"))
      use_bitmap = false;
    else if (!strcmp(argv[i], "--no-gl"))
      no_gl = true;
    else
      content = argv[i];
  }
  pick_bios();
  have_gl = !no_gl && js_gl_create(640, 480) != 0; /* --no-gl: the null renderer (for timing; no picture) */
  if (have_gl && profiling)
    js_gl_profile();
  fprintf(stderr, "WebGL2 in the worker: %s\n", have_gl ? "yes" : "no (no picture)");
  if (!start_core(content))
    return 1;

  js_audio_open(44100);
  double next = now_seconds();
  double speed_t0 = next, speed_emulated = 0;

  for (int64_t frame = 0; max_frames < 0 || frame < max_frames; frame++)
  {
    while (web_poll_input())
      ;
    if (js_consume_reset())
      retro_reset();
    audio_frames = 0;
    const double p0 = now_seconds();
    retro_run();
    const double p1 = now_seconds();
    if (latch_frames > 0 && --latch_frames == 0)
      pad_latched = 0;
    web_present();
    const size_t run_audio = audio_frames;
    web_audio();
    const double p2 = now_seconds();
    if (profiling)
    {
      static double run, present, wall0, emul;
      static int n;
      emul += run_audio ? run_audio / 44100.0 : 1.0 / fps;
      run += p1 - p0;
      present += p2 - p1;
      if (!n)
        wall0 = p0;
      if (++n == 300)
      {
        /* GL ms include the glFinish and glReadPixels calls themselves: take them out of the core's share. */
        const double gl = js_gl_ms() / 1000.0, wall = now_seconds() - wall0;
        const double gl_core = gl - prof_finish - prof_readpix > 0 ? gl - prof_finish - prof_readpix : 0;
        const double core = run - prof_finish - prof_read; /* retro_run less the hand-over done inside it */
        const double vb = emul * fps; /* per emulated vblank (16.7 ms of game time), not per run */
        fprintf(stderr,
                "profile ms/vblank: core %.2f (of it GL calls %.2f), GPU wait (glFinish) %.2f, hand-over (readback or bitmap) %.2f, "
                "present (diff+blit) %.2f, rest/sleep %.2f (%d runs = %.0f vblanks, %.0f%% speed)\n",
                1000 * core / vb, 1000 * gl_core / vb, 1000 * prof_finish / vb, 1000 * prof_read / vb, 1000 * present / vb,
                1000 * (wall - run - present) / vb, n, vb, 100.0 * emul / wall);
        run = present = prof_finish = prof_read = prof_readpix = emul = 0;
        n = 0;
      }
    }

    /* The emulated time this run covered, by its sound (a run ends when the game presents a frame, which isn't
       once per vblank); 1/fps if it made none. */
    const double period = run_audio ? run_audio / 44100.0 : 1.0 / fps;
    speed_emulated += period;
    next += period;
    double t = now_seconds();
    if (t < next)
    {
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
      next = t;
    }
    if (t - speed_t0 >= 1.0)
    {
      js_speed((int)(100.0 * speed_emulated / (t - speed_t0) + 0.5));
      speed_t0 = t;
      speed_emulated = 0;
    }
  }
  fprintf(stderr, "frames presented: %llu\n", (unsigned long long)frames_presented);
  retro_unload_game();
  retro_deinit();
  return 0;
}
#endif
