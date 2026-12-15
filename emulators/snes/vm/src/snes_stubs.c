/* Stand-ins for two optional upstream features this port leaves out (see emulators/snes/vm/README.md):
 *   hdpack.c      HD texture packs (PNG / WebP / DDS decoders, a tile recorder): the page scales the picture itself.
 *   msu1_pack.c   the zip reader for .msu1 packs; the core's MSU-1 data / audio files are looked up next to the ROM's
 *                 path, and the port loads the ROM from memory with no path, so MSU-1 never switches on.
 * Same signatures as src/hdpack.h and src/msu1_pack.h; every call is a no-op that reports "nothing there". */
#include "hdpack.h"
#include "msu1_pack.h"

int S9xHdPackInit(const char* rom_path) { (void)rom_path; return 0; }
void S9xHdPackDeinit(void) {}
int S9xHdPackActive(void) { return 0; }
int S9xHdPackRecording(void) { return 0; }
uint32_t S9xHdPackScale(void) { return 1; }
void S9xHdPackFrameBegin(void) {}
void S9xHdPackWrapRenderers(int normal1x1) { (void)normal1x1; }
uint16_t* S9xHdPackComposite(int width, int height, int* out_width, int* out_height, int* out_pitch)
{
  (void)width; (void)height; (void)out_width; (void)out_height; (void)out_pitch;
  return 0;
}

int msu1_pack_open(struct msu1_pack_file* pf, const char* pack_path, const char* suffix)
{
  (void)pf; (void)pack_path; (void)suffix;
  return 0;
}
void msu1_pack_close(struct msu1_pack_file* pf) { (void)pf; }
uint32_t msu1_pack_size(const struct msu1_pack_file* pf) { (void)pf; return 0; }
uint32_t msu1_pack_read(struct msu1_pack_file* pf, uint32_t offset, uint8_t* out, uint32_t len)
{
  (void)pf; (void)offset; (void)out; (void)len;
  return 0;
}
