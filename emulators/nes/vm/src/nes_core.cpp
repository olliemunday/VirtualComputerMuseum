/* Nestopia core glue: the C interface in nes_core.h on Nestopia's own API (source/core/api). No frontend code from
 * Nestopia is used (no SDL / GTK / Unix UE); the core's video, sound and input hooks are plain static buffers:
 * the lock callbacks are left unset, so Execute() writes straight into the buffers set in the Output objects.
 */
#include <cstdio>
#include <cstring>
#include <istream>
#include <streambuf>

#include "api/NstApiCartridge.hpp"
#include "api/NstApiEmulator.hpp"
#include "api/NstApiInput.hpp"
#include "api/NstApiMachine.hpp"
#include "api/NstApiSound.hpp"
#include "api/NstApiUser.hpp"
#include "api/NstApiVideo.hpp"

#include "nes_core.h"

using namespace Nes;

namespace
{
  /* std::istream over a block of memory (Nestopia loads from streams; seeking is needed to size the image). */
  class MemBuf : public std::streambuf
  {
  public:
    MemBuf(const uint8_t* p, size_t n)
    {
      char* b = const_cast<char*>(reinterpret_cast<const char*>(p));
      setg(b, b, b + n);
    }

  protected:
    pos_type seekoff(off_type off, std::ios_base::seekdir dir, std::ios_base::openmode) override
    {
      char* base = eback();
      char* target = dir == std::ios_base::beg ? base + off : dir == std::ios_base::cur ? gptr() + off : egptr() + off;
      if (target < base || target > egptr())
        return pos_type(off_type(-1));
      setg(base, target, egptr());
      return pos_type(target - base);
    }
    pos_type seekpos(pos_type pos, std::ios_base::openmode which) override
    {
      return seekoff(off_type(pos), std::ios_base::beg, which);
    }
  };

  Api::Emulator emulator;
  Api::Machine machine(emulator);
  Api::Video video(emulator);
  Api::Sound sound(emulator);
  Api::Input input(emulator);
  Api::Cartridge cartridge(emulator);

  Core::Input::Controllers controllers;
  Core::Video::Output videoOut;
  Core::Sound::Output soundOut;

  /* 32 bit RGBA: Nestopia writes r, g, b through the masks below, alpha is set per frame. */
  uint32_t framebuffer[NES_WIDTH * NES_HEIGHT];
  /* One frame of mono samples: 48000 / 50 = 960 at most, plus the fraction. */
  int16_t audio[1024];
  int audioCount;
  double audioFraction;
  double audioPerFrame;

  bool loaded;
  bool pal;
  bool databaseLoaded;
  char errorText[96];

  /* Battery RAM. `pending` is what the host restored; the core's own storage is `batteryPtr`. */
  const uint8_t* pending;
  size_t pendingSize;
  void* batteryPtr;
  size_t batterySize;

  void NST_CALLBACK onFile(void*, Api::User::File& file)
  {
    if (file.GetAction() != Api::User::File::LOAD_BATTERY)
      return; /* saving happens when the host copies nes_battery(); nothing else (tape, disk, EEPROM) is used */
    void* data = 0;
    ulong size = 0;
    file.GetRawStorage(data, size);
    if (data && size)
    {
      batteryPtr = data;
      batterySize = size;
      if (pending && pendingSize)
        std::memcpy(data, pending, pendingSize < size ? pendingSize : size);
    }
    else if (pending && pendingSize)
      file.SetContent(pending, pendingSize); /* a board with several RAM blocks: no single pointer to hand out */
  }

  void NST_CALLBACK onLog(void*, const char* text, ulong length)
  {
    std::fwrite(text, 1, length, stderr);
  }

  void NST_CALLBACK onEvent(void*, Api::User::Event event, const void*)
  {
    if (event == Api::User::EVENT_CPU_JAM)
      std::fputs("nestopia: CPU jam\n", stderr);
  }

  void fail(const char* text)
  {
    std::snprintf(errorText, sizeof errorText, "%s", text);
  }

  void setupVideo()
  {
    Api::Video::RenderState state;
    state.filter = Api::Video::RenderState::FILTER_NONE;
    state.width = NES_WIDTH;
    state.height = NES_HEIGHT;
    state.bits.count = 32;
    state.bits.mask.r = 0x000000FF; /* byte 0 = R: RGBA in memory */
    state.bits.mask.g = 0x0000FF00;
    state.bits.mask.b = 0x00FF0000;
    video.SetRenderState(state);
    video.EnableUnlimSprites(false);
  }

  void setupSound()
  {
    sound.SetSampleRate(NES_AUDIO_RATE);
    sound.SetSpeed(Api::Sound::DEFAULT_SPEED);
    sound.SetVolume(Api::Sound::ALL_CHANNELS, Api::Sound::DEFAULT_VOLUME);
    sound.SetFilter(true); /* the console's analogue output stage: 220 Hz high pass, 14 kHz low pass */
  }

  void startFraming()
  {
    pal = machine.GetMode() == Api::Machine::PAL;
    audioPerFrame = NES_AUDIO_RATE / nes_fps();
    audioFraction = 0;
    audioCount = 0;
  }
}

extern "C" {

int nes_load_database(const uint8_t* xml, size_t size)
{
  MemBuf buf(xml, size);
  std::istream stream(&buf);
  if (NES_FAILED(cartridge.GetDatabase().Load(stream)))
  {
    fail("NstDatabase.xml could not be read");
    return 1;
  }
  cartridge.GetDatabase().Enable(true);
  databaseLoaded = true;
  return 0;
}

void nes_set_battery(const uint8_t* data, size_t size)
{
  pending = data;
  pendingSize = size;
}

int nes_load(const uint8_t* rom, size_t size, int region)
{
  static bool once;
  if (!once)
  {
    once = true;
    Api::User::fileIoCallback.Set(onFile, 0);
    Api::User::logCallback.Set(onLog, 0);
    Api::User::eventCallback.Set(onEvent, 0);
    setupVideo();
    setupSound();
  }
  if (loaded)
  {
    machine.Power(false);
    machine.Unload();
    loaded = false;
  }
  batteryPtr = 0;
  batterySize = 0;

  MemBuf buf(rom, size);
  std::istream stream(&buf);
  const Api::Machine::FavoredSystem favored = region == NES_REGION_PAL ? Api::Machine::FAVORED_NES_PAL : Api::Machine::FAVORED_NES_NTSC;
  const Result result = machine.Load(stream, favored);
  if (NES_FAILED(result))
  {
    switch (result)
    {
      case RESULT_ERR_INVALID_FILE: fail("not a valid NES image (iNES or UNIF)"); break;
      case RESULT_ERR_UNSUPPORTED_MAPPER: fail("unsupported mapper"); break;
      case RESULT_ERR_UNSUPPORTED_FILE_VERSION: fail("unsupported file version"); break;
      case RESULT_ERR_OUT_OF_MEMORY: fail("out of memory"); break;
      case RESULT_ERR_CORRUPT_FILE: fail("corrupt NES image"); break;
      case RESULT_ERR_MISSING_BIOS: fail("this image needs a BIOS (Famicom Disk System)"); break;
      default: fail("the image could not be loaded"); break;
    }
    return 1;
  }
  if (region == NES_REGION_NTSC)
    machine.SetMode(Api::Machine::NTSC);
  else if (region == NES_REGION_PAL)
    machine.SetMode(Api::Machine::PAL);
  else
    machine.SetMode(machine.GetDesiredMode());

  /* Always two standard pads: the database would pick a Zapper for some games, which this port has no way to aim. */
  input.ConnectController(0, Api::Input::PAD1);
  input.ConnectController(1, Api::Input::PAD2);
  input.ConnectAdapter(Api::Input::ADAPTER_NES);

  machine.Power(true);
  loaded = true;
  startFraming();
  return 0;
}

const char* nes_error(void)
{
  return errorText;
}

void nes_set_pad(int port, unsigned buttons)
{
  if (port == 0 || port == 1)
    controllers.pad[port].buttons = buttons;
}

int nes_run_frame(void)
{
  if (!loaded)
    return 1;
  /* The samples this frame is owed: rate / fps with the fraction carried over (798.7 at 48 kHz NTSC). */
  audioFraction += audioPerFrame;
  int n = static_cast<int>(audioFraction);
  audioFraction -= n;
  if (n > static_cast<int>(sizeof audio / sizeof audio[0]))
    n = static_cast<int>(sizeof audio / sizeof audio[0]);

  videoOut.pixels = framebuffer;
  videoOut.pitch = NES_WIDTH * 4;
  soundOut.samples[0] = audio;
  soundOut.samples[1] = 0;
  soundOut.length[0] = static_cast<unsigned>(n);
  soundOut.length[1] = 0;
  audioCount = n;

  const Result r = emulator.Execute(&videoOut, &soundOut, &controllers);
  if (NES_FAILED(r))
    return 1;
  /* Nestopia sets only the colour bits: make the pixels opaque. */
  for (int i = 0; i < NES_WIDTH * NES_HEIGHT; i++)
    framebuffer[i] |= 0xFF000000u;
  return 0;
}

const uint32_t* nes_framebuffer(void)
{
  return framebuffer;
}

const int16_t* nes_audio(void)
{
  return audio;
}

int nes_audio_samples(void)
{
  return audioCount;
}

int nes_is_pal(void)
{
  return pal ? 1 : 0;
}

double nes_fps(void)
{
  /* CPU clock / cycles per frame: 1789772.7 / 29780.5 and 1662607.0 / 33247.5 */
  return pal ? 50.0069789816 : 60.0988139;
}

void nes_reset(int hard)
{
  if (!loaded)
    return;
  if (hard)
  {
    machine.Power(false);
    machine.Power(true);
  }
  else
    machine.Reset(false);
}

uint8_t* nes_battery(void)
{
  return static_cast<uint8_t*>(batteryPtr);
}

size_t nes_battery_size(void)
{
  return batterySize;
}

} /* extern "C" */
