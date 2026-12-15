/* C interface to Nestopia's core (source/core of external-sources/nestopia): nes_core.cpp implements it on
 * Nes::Api::{Emulator,Machine,Video,Sound,Input,Cartridge}; nes_web.cpp (the workerApi frontend) and any other
 * host call only this. Everything is static: nothing is allocated per frame.
 *
 * Video is 256 x 240, 32 bits per pixel, bytes R G B 0xFF (RGBA, as the page's screen buffer wants).
 * Audio is mono, signed 16 bit, host (little) endian, at NES_AUDIO_RATE.
 */
#ifndef NES_CORE_H
#define NES_CORE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define NES_WIDTH 256
#define NES_HEIGHT 240
#define NES_AUDIO_RATE 48000

/* Pad bits (Nestopia's Controllers::Pad). */
#define NES_PAD_A 0x01
#define NES_PAD_B 0x02
#define NES_PAD_SELECT 0x04
#define NES_PAD_START 0x08
#define NES_PAD_UP 0x10
#define NES_PAD_DOWN 0x20
#define NES_PAD_LEFT 0x40
#define NES_PAD_RIGHT 0x80

/* Region to emulate: what the image says (the database / header), or forced. */
#define NES_REGION_AUTO 0
#define NES_REGION_NTSC 1
#define NES_REGION_PAL 2

/* The image corrections database (NstDatabase.xml). Optional; call before nes_load. 0 on success. */
int nes_load_database(const uint8_t* xml, size_t size);

/* Battery RAM to restore when the cartridge asks for it during nes_load (copied at once). Call before nes_load. */
void nes_set_battery(const uint8_t* data, size_t size);

/* Loads an iNES / UNIF image from memory (a copy is not kept), connects two pads and powers on.
 * Returns 0 on success, else a short message in nes_error(). */
int nes_load(const uint8_t* rom, size_t size, int region);
const char* nes_error(void);

/* Pad 0 or 1; bits of NES_PAD_*. Read at the start of the next frame. */
void nes_set_pad(int port, unsigned buttons);

/* Runs one frame: fills nes_framebuffer() and nes_audio(). Returns 0 on success. */
int nes_run_frame(void);

const uint32_t* nes_framebuffer(void);          /* NES_WIDTH * NES_HEIGHT pixels, valid until the next frame */
const int16_t* nes_audio(void);                 /* nes_audio_samples() mono samples of the last frame */
int nes_audio_samples(void);

/* 1 for a PAL machine, else 0; and the frame rate (60.0988 NTSC, 50.0070 PAL). */
int nes_is_pal(void);
double nes_fps(void);

void nes_reset(int hard);                       /* the console's reset button (0), or power off and on (1) */

/* The cartridge's battery-backed RAM while one is loaded: pointer and size, or NULL / 0 without. The pointer is
 * the core's own memory: copy it out to save, nothing needs to be called to "flush" it. */
uint8_t* nes_battery(void);
size_t nes_battery_size(void);

#ifdef __cplusplus
}
#endif

#endif
