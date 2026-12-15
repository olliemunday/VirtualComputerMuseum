/* Frontend for the Ymir Sega Saturn core (external-sources/Ymir/libs/ymir-core), built for wasm.
 *
 * Two hosts, picked at compile time:
 *
 *   headless (default; Node with NODERAWFS): benchmark and smoke test
 *     ymir [--bios=IPL.bin] [--bup=bup-int.bin] [--ppm=out.ppm] [--warmup=N] [--preload] [disc|-] [frames]
 *       disc     .cue/.bin, .iso, .chd, .mdf/.mds, .ccd/.img, or "-" / nothing for no disc
 *       frames   frames to run and time (default 600), after --warmup frames (default 60)
 *       --bios   a Saturn IPL ROM (512 KiB). Without one the core's built-in do-nothing IPL runs (the
 *                SH-2 spins in a loop: the screen stays black and fps is only an upper bound)
 *       --ppm    writes the last frame; --bup an internal backup RAM image (created if missing)
 *     VERBOSE=1 prints the disc loader's debug messages.
 *
 *   web (-DYMIR_WEB_HOST): main() runs on an emulator worker and talks to it through
 *     globalThis.workerApi (the 3d-web/src/vm/worker.ts conventions): video (blit), audio
 *     (big-endian S16 stereo 44.1 kHz), input, pacing with workerApi.sleep().
 *     ymir [--bios=PATH] [--bup=PATH] [--max-frames=N] [--preload] [disc]
 *     Without --bios: the first of bios.bin, ipl.bin, sega_101.bin, mpr-17933.bin in the cwd.
 *     Input: workerApi.getPadBits() (Saturn pad 1 buttons, bit set = pressed, ymir::peripheral::Button
 *     layout) when the worker has it, else PC scan-code key events through the 3d-web input lock.
 */
#include <ymir/ymir.hpp>
#include <ymir/sys/saturn.hpp>
#include <ymir/media/loader/loader.hpp>

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <memory>
#include <string>
#include <vector>

#include <semaphore.h>

#ifdef YMIR_WEB_HOST
#include <emscripten.h>
#endif

/* Emscripten's libc without pthreads lacks sem_timedwait; the core only reaches it from its render
   threads (std::counting_semaphore::try_acquire_for), which this single-threaded build never starts. */
extern "C" int sem_timedwait(sem_t* sem, const struct timespec*)
{
  return sem_trywait(sem);
}

using namespace ymir;

/* ------------------------------------------------------------------ state */

static bool verbose;

/* Last frame, RGBA8888 (the core's XBGR8888 little-endian, alpha forced to 0xFF). */
static std::vector<uint32> frame;
static uint32 frame_w, frame_h;
static bool frame_new;
static uint64_t frames_rendered;

/* Audio of the current frame, S16 stereo interleaved (host order). */
static int16_t audio_buf[2 * 4096];
static size_t audio_frames;

/* Saturn pad 1: ymir::peripheral::Button bits, set = pressed. */
static uint16 pad_pressed;

static double now_seconds()
{
  using namespace std::chrono;
  return duration<double>(steady_clock::now().time_since_epoch()).count();
}

/* ------------------------------------------------------------------ core callbacks */

static void on_frame(uint32* fb, uint32 width, uint32 height, void*)
{
  if (!fb || !width || !height)
    return;
  if (width != frame_w || height != frame_h)
  {
    frame.resize((size_t)width * height);
    frame_w = width;
    frame_h = height;
  }
  std::memcpy(frame.data(), fb, (size_t)width * height * 4);
  frame_new = true;
  frames_rendered++;
}

static void on_sample(sint16 left, sint16 right, void*)
{
  if (audio_frames * 2 + 2 > sizeof(audio_buf) / sizeof(audio_buf[0]))
    return;
  audio_buf[audio_frames * 2] = left;
  audio_buf[audio_frames * 2 + 1] = right;
  audio_frames++;
}

static void on_pad(peripheral::PeripheralReport& report, void*)
{
  if (report.type != peripheral::PeripheralType::ControlPad)
    return;
  /* The report's buttons are active-low (1 = released). */
  report.report.controlPad.buttons = static_cast<peripheral::Button>(
    static_cast<uint16>(peripheral::Button::All) & ~pad_pressed);
}

/* ------------------------------------------------------------------ setup */

static bool read_file(const char* path, std::vector<uint8>& out)
{
  std::ifstream in(path, std::ios::binary);
  if (!in)
    return false;
  in.seekg(0, std::ios::end);
  const auto size = in.tellg();
  if (size < 0)
    return false;
  in.seekg(0);
  out.resize((size_t)size);
  in.read(reinterpret_cast<char*>(out.data()), size);
  return (bool)in;
}

static std::unique_ptr<Saturn> saturn;

/* "--bios=bench": a tiny IPL of our own (no Sega code) that keeps the master SH-2 busy in a
   load/add/store loop on work RAM, interrupts masked. A CPU-bound speed probe for when no real
   BIOS is at hand: one SH-2 only, no VDP drawing, so it is not a game's load. */
static std::vector<uint8> bench_ipl()
{
  std::vector<uint8> ipl(sys::kIPLSize, 0);
  auto be32 = [&](uint32 at, uint32 v) {
    ipl[at] = v >> 24; ipl[at + 1] = v >> 16; ipl[at + 2] = v >> 8; ipl[at + 3] = v;
  };
  auto be16 = [&](uint32 at, uint16 v) { ipl[at] = v >> 8; ipl[at + 1] = v & 0xff; };
  for (uint32 v = 0x10; v < 0x200; v += 4)
    be32(v, 0x20000220u);  /* every exception: rte */
  be32(0x0, 0x20000200u);  /* power-on reset PC, SP */
  be32(0x4, 0x06008000u);
  be32(0x8, 0x20000200u);  /* manual reset PC, SP */
  be32(0xC, 0x06008000u);
  const uint16 code[] = {
    0xD103, /* 200  mov.l @(0x210),r1   ; r1 = 0x06000000 (work RAM high) */
    0x6212, /* 202  mov.l @r1,r2        ; loop: */
    0x7201, /* 204  add   #1,r2 */
    0x2122, /* 206  mov.l r2,@r1 */
    0xAFFB, /* 208  bra   loop */
    0x0009, /* 20A  nop */
    0x0009, 0x0009,
  };
  for (size_t i = 0; i < sizeof(code) / 2; i++)
    be16(0x200 + i * 2, code[i]);
  be32(0x210, 0x06000000u);
  be16(0x220, 0x000B); /* rte */
  be16(0x222, 0x0009); /* nop */
  return ipl;
}

static bool start_core(const char* bios, const char* disc, const char* bup, bool preload)
{
  saturn = std::make_unique<Saturn>();
  auto& cfg = saturn->configuration;
  /* Threaded renderers are already off by default in this build (Makefile overlay); keep them off. */
  cfg.swRenderer.threadedVDP1 = false;
  cfg.swRenderer.threadedVDP2 = false;
  cfg.swRenderer.threadedDeinterlacer = false;
  cfg.audio.threadedSCSP = false;

  saturn->VDP.SetSoftwareRenderCallback({nullptr, on_frame});
  saturn->SCSP.SetSampleCallback({nullptr, on_sample});
  auto& port1 = saturn->SMPC.GetPeripheralPort1();
  port1.ConnectControlPad();
  port1.SetPeripheralReportCallback({nullptr, on_pad});

  if (bios && !std::strcmp(bios, "bench"))
  {
    std::vector<uint8> ipl = bench_ipl();
    saturn->LoadIPL(std::span<uint8, sys::kIPLSize>(ipl.data(), sys::kIPLSize));
    std::fprintf(stderr, "BIOS: none, synthetic SH-2 busy-loop IPL (speed probe only)\n");
  }
  else if (bios && *bios)
  {
    std::vector<uint8> ipl;
    if (!read_file(bios, ipl))
    {
      std::fprintf(stderr, "cannot read BIOS %s\n", bios);
      return false;
    }
    if (ipl.size() != sys::kIPLSize)
    {
      std::fprintf(stderr, "BIOS %s is %zu bytes, a Saturn IPL ROM is %zu\n", bios, ipl.size(), (size_t)sys::kIPLSize);
      return false;
    }
    saturn->LoadIPL(std::span<uint8, sys::kIPLSize>(ipl.data(), sys::kIPLSize));
    std::fprintf(stderr, "BIOS: %s\n", bios);
  }
  else
  {
    std::fprintf(stderr, "BIOS: none (built-in do-nothing IPL; nothing will be shown)\n");
  }

  if (bup && *bup)
  {
    std::error_code err;
    saturn->LoadInternalBackupMemoryImage(bup, false, err);
    if (err)
      std::fprintf(stderr, "backup RAM %s: %s (saves disabled)\n", bup, err.message().c_str());
  }

  if (disc && *disc && std::strcmp(disc, "-") != 0)
  {
    media::Disc d{};
    /* A .chd is read as compressed; other images are read into memory (preload) or mmapped. */
    const bool ok = media::LoadDisc(disc, d, preload, [](media::MessageType type, std::string msg) {
      if (type == media::MessageType::Error || verbose)
        std::fprintf(stderr, "disc: %s\n", msg.c_str());
    });
    if (!ok)
    {
      std::fprintf(stderr, "cannot load disc %s\n", disc);
      return false;
    }
    saturn->LoadDisc(std::move(d));
    std::fprintf(stderr, "disc: %s\n", disc);
  }
  saturn->Reset(true);
  return true;
}

#ifndef YMIR_WEB_HOST
/* ================================================================== headless host */

static void write_ppm(const char* path)
{
  if (frame.empty())
  {
    std::fprintf(stderr, "no frame to write\n");
    return;
  }
  FILE* f = std::fopen(path, "wb");
  if (!f)
  {
    std::perror(path);
    return;
  }
  std::fprintf(f, "P6\n%u %u\n255\n", frame_w, frame_h);
  const uint8* p = reinterpret_cast<const uint8*>(frame.data());
  for (size_t i = 0; i < (size_t)frame_w * frame_h; i++)
    std::fwrite(p + i * 4, 1, 3, f);
  std::fclose(f);
  std::fprintf(stderr, "wrote %s (%ux%u)\n", path, frame_w, frame_h);
}

int main(int argc, char** argv)
{
  verbose = std::getenv("VERBOSE") != nullptr;
  const char *bios = nullptr, *ppm = nullptr, *disc = nullptr, *bup = nullptr;
  int warmup = 60, frames = 600, positional = 0;
  bool preload = false;
  for (int i = 1; i < argc; i++)
  {
    if (!std::strncmp(argv[i], "--bios=", 7))
      bios = argv[i] + 7;
    else if (!std::strncmp(argv[i], "--ppm=", 6))
      ppm = argv[i] + 6;
    else if (!std::strncmp(argv[i], "--bup=", 6))
      bup = argv[i] + 6;
    else if (!std::strncmp(argv[i], "--warmup=", 9))
      warmup = std::atoi(argv[i] + 9);
    else if (!std::strcmp(argv[i], "--preload"))
      preload = true;
    else if (positional++ == 0)
      disc = argv[i];
    else
      frames = std::atoi(argv[i]);
  }

  const double tc = now_seconds();
  if (!start_core(bios, disc, bup, preload))
    return 1;
  std::fprintf(stderr, "core ready in %.2fs\n", now_seconds() - tc);

  for (int i = 0; i < warmup; i++)
  {
    audio_frames = 0;
    saturn->RunFrame();
  }
  size_t samples = 0;
  const uint64_t rendered0 = frames_rendered;
  const double t0 = now_seconds();
  for (int i = 0; i < frames; i++)
  {
    audio_frames = 0;
    saturn->RunFrame();
    samples += audio_frames;
  }
  const double dt = now_seconds() - t0;
  const double emu_fps = frames / dt;
  /* Emulated time from the audio clock (44100 Hz), so NTSC/PAL need no special case. */
  const double emulated = samples / 44100.0;
  std::printf("frames=%d time=%.3fs  %.1f fps  %.1f%% of real time  video frames %llu (%ux%u)  audio %zu samples (%.0f/s emulated)\n",
              frames, dt, emu_fps, emulated > 0 ? 100.0 * emulated / dt : 0.0,
              (unsigned long long)(frames_rendered - rendered0), frame_w, frame_h, samples,
              emulated > 0 ? samples / emulated : 0.0);
  if (bios && !std::strcmp(bios, "bench"))
  {
    const uint8* w = saturn->mem.WRAMHigh.data(); /* the busy loop's counter, big-endian */
    std::printf("bench loop iterations: %u\n", (unsigned)((w[0] << 24) | (w[1] << 16) | (w[2] << 8) | w[3]));
  }
  if (ppm)
    write_ppm(ppm);
  saturn.reset();
  return 0;
}

#else
/* ================================================================== web host (workerApi) */

/* ---- video */
EM_JS(void, js_video_open, (int w, int h), { workerApi.didOpenVideo(w, h); });
EM_JS(void, js_blit, (const uint8_t* p, int size, int top, int bottom, int w, int pitch), {
  workerApi.blit(p, size, {top : top, left : 0, bottom : bottom, right : w}, pitch);
});

static std::vector<uint32> shown;
static uint32 shown_w, shown_h;

/* Sends the rows that changed since the last frame (as emulators/ps1/vm/src/swanstation_main.c). */
static void web_present()
{
  if (!frame_new || frame.empty())
    return;
  frame_new = false;
  const size_t pitch = (size_t)frame_w * 4, size = pitch * frame_h;
  const uint8* cur = reinterpret_cast<const uint8*>(frame.data());
  if (frame_w != shown_w || frame_h != shown_h)
  {
    shown = frame;
    shown_w = frame_w;
    shown_h = frame_h;
    js_video_open((int)shown_w, (int)shown_h);
    js_blit(reinterpret_cast<const uint8*>(shown.data()), (int)size, 0, (int)shown_h, (int)shown_w, (int)pitch);
    return;
  }
  uint8* old = reinterpret_cast<uint8*>(shown.data());
  unsigned top = 0, bottom = frame_h;
  while (top < frame_h && !std::memcmp(old + top * pitch, cur + top * pitch, pitch))
    top++;
  if (top == frame_h)
    return;
  while (bottom > top && !std::memcmp(old + (bottom - 1) * pitch, cur + (bottom - 1) * pitch, pitch))
    bottom--;
  std::memcpy(old + top * pitch, cur + top * pitch, (bottom - top) * pitch);
  js_blit(old, (int)size, (int)top, (int)bottom, (int)shown_w, (int)pitch);
}

/* ---- audio: the page's ring buffer takes big-endian S16 (3d-web/src/vm/audio-worklet.ts, getInt16) */
EM_JS(void, js_audio_open, (int rate), { workerApi.didOpenAudio(rate, 16, 2); });
EM_JS(void, js_audio_enqueue, (const void* p, int bytes), { workerApi.enqueueAudio(p, bytes); });

static void web_audio()
{
  static uint16_t swapped[sizeof(audio_buf) / 2];
  if (!audio_frames)
    return;
  const uint16_t* in = reinterpret_cast<const uint16_t*>(audio_buf);
  for (size_t i = 0; i < audio_frames * 2; i++)
    swapped[i] = (uint16_t)((in[i] << 8) | (in[i] >> 8));
  js_audio_enqueue(swapped, (int)(audio_frames * 4));
}

/* ---- input */
EM_JS(int, js_pad_bits, (void), { return workerApi.getPadBits ? workerApi.getPadBits() : -1; });

/* One key event per lock hand-over (3d-web host.ts); key codes are PC scan codes (pc-keys.ts). */
EM_JS(int, js_input, (int* out), {
  if (!workerApi.acquireInputLock || !workerApi.acquireInputLock())
    return 0;
  var a = workerApi.InputBufferAddresses;
  var key = workerApi.getInputValue(a.keyEventFlagAddr);
  HEAP32[(out >> 2) + 0] = key ? workerApi.getInputValue(a.keyCodeAddr) : -1;
  HEAP32[(out >> 2) + 1] = key ? workerApi.getInputValue(a.keyStateAddr) : 0;
  workerApi.releaseInputLock();
  return 1;
});

static uint16 button_for_scancode(int code)
{
  using peripheral::Button;
  Button b;
  switch (code)
  {
    case 0x148: b = Button::Up; break;
    case 0x150: b = Button::Down; break;
    case 0x14b: b = Button::Left; break;
    case 0x14d: b = Button::Right; break;
    case 0x2c: b = Button::A; break;  /* Z */
    case 0x2d: b = Button::B; break;  /* X */
    case 0x2e: b = Button::C; break;  /* C */
    case 0x1e: b = Button::X; break;  /* A */
    case 0x1f: b = Button::Y; break;  /* S */
    case 0x20: b = Button::Z; break;  /* D */
    case 0x10: b = Button::L; break;  /* Q */
    case 0x11: b = Button::R; break;  /* W */
    case 0x1c:                        /* Enter */
    case 0x11c: b = Button::Start; break;
    default: return 0;
  }
  return static_cast<uint16>(b);
}

/* Returns true when an input hand-over happened (more events may follow at once). */
static bool web_poll_input()
{
  const int bits = js_pad_bits();
  if (bits >= 0)
  {
    pad_pressed = (uint16)bits;
    return false;
  }
  int in[2];
  if (!js_input(in))
    return false;
  const uint16 b = button_for_scancode(in[0]);
  if (b)
    pad_pressed = in[1] ? (pad_pressed | b) : (pad_pressed & ~b);
  return true;
}

EM_JS(void, js_sleep, (double seconds), { workerApi.sleep(seconds); });
EM_JS(int, js_consume_reset, (void), { return workerApi.consumeReset ? workerApi.consumeReset() : 0; });
EM_JS(void, js_speed, (int percent), {
  if (workerApi.reportSpeed)
    workerApi.reportSpeed(percent);
});

static const char* find_bios()
{
  static const char* names[] = {"bios.bin", "ipl.bin", "sega_101.bin", "mpr-17933.bin", "mpr-17941.bin", "mpr-18100.bin"};
  for (const char* n : names)
    if (FILE* f = std::fopen(n, "rb"))
    {
      std::fclose(f);
      return n;
    }
  return nullptr;
}

int main(int argc, char** argv)
{
  verbose = std::getenv("VERBOSE") != nullptr;
  const char *bios = nullptr, *disc = nullptr, *bup = "/bup-int.bin";
  int64_t max_frames = -1;
  bool preload = false;
  for (int i = 1; i < argc; i++)
  {
    if (!std::strncmp(argv[i], "--bios=", 7))
      bios = argv[i] + 7;
    else if (!std::strncmp(argv[i], "--bup=", 6))
      bup = argv[i] + 6;
    else if (!std::strncmp(argv[i], "--max-frames=", 13))
      max_frames = std::atoll(argv[i] + 13); /* for smoke tests */
    else if (!std::strcmp(argv[i], "--preload"))
      preload = true;
    else
      disc = argv[i];
  }
  if (!bios)
    bios = find_bios();
  if (!start_core(bios, disc, bup, preload))
    return 1;

  js_audio_open(44100);
  double next = now_seconds();
  double speed_t0 = next, speed_emulated = 0;

  for (int64_t n = 0; max_frames < 0 || n < max_frames; n++)
  {
    while (web_poll_input())
      ; /* take every queued key event */
    if (js_consume_reset())
      saturn->Reset(true);
    audio_frames = 0;
    saturn->RunFrame();
    web_present();
    web_audio();

    /* Emulated time of this frame from the audio clock; NTSC ~59.83 Hz without samples. */
    const double period = audio_frames ? audio_frames / 44100.0 : 1.0 / 59.83;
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
  saturn.reset();
  return 0;
}
#endif
