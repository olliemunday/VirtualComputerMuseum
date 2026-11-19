/* Stand-in for <SDL2/SDL.h> in the web build (acorn-emulation/vm/build-arculator-wasm.sh). Arculator's core
 * includes SDL only through keyboard_sdl.h, for the SDL_SCANCODE_* names its key[] array is indexed by. The
 * web build has no SDL: Emscripten's own SDL_scancode.h has the same (USB HID) values, and arculator_web.c
 * fills key[] by those names. */
#pragma once
#include <SDL/SDL_scancode.h>
/* video_sdl2.h (included by main.c) names the SDL window type. */
typedef struct SDL_Window SDL_Window;
