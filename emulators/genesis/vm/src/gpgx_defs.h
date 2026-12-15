/* Force-included (-include) into every file of the Genesis Plus GX build: upstream's Makefile passes
   -DINLINE="static inline", which does not survive the shell layers of build-genesis-wasm.sh. */
#ifndef GPGX_DEFS_H
#define GPGX_DEFS_H
#define INLINE static inline
#endif
