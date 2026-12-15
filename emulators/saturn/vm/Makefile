# Builds the Ymir Sega Saturn core (external-sources/Ymir/libs/ymir-core) and its vendored libraries
# for WebAssembly with Emscripten, without Ymir's own CMake (that one compiles GPU shaders, picks
# Vulkan/D3D12/Metal and needs CMake 3.28). Run by build-ymir-wasm.sh inside the Docker container:
#   emmake make -f /saturn/vm/Makefile Y=/ymir OUT=/saturn/vm/build TARGET=node|web
# (TARGET must be given on the command line: the buildqemu image sets a TARGET env var.)
#
# Software VDP renderer only, no host CD drives, single-threaded (see README.md).

Y      ?= /ymir
OUT    ?= /saturn/vm/build
TARGET ?= node
SRC    := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))src
V      := $(Y)/vendor
CORE   := $(Y)/libs/ymir-core
OBJ    := $(OUT)/obj
OVL    := $(OUT)/overlay

CC  := emcc
CXX := em++

OPT ?= -O3
YMIR_VERSION := 0.4.2

# Overlay first: it holds a patched copy of ymir/core/configuration.hpp (threaded renderers off by default).
INCS := -I$(OVL) -I$(CORE)/include -I$(CORE)/src \
        -I$(V)/fmt/include -I$(V)/mio/include -I$(V)/concurrentqueue/concurrentqueue \
        -I$(V)/xxHash/xxHash -I$(V)/stb/stb -I$(V)/stb/ymir -I$(V)/dr_libs/include \
        -I$(V)/libchdr/libchdr/include

DEFS := -DYMIR_PLATFORM_HAS_DIRECT3D=0 -DYMIR_PLATFORM_HAS_VULKAN=0 -DYMIR_PLATFORM_HAS_METAL=0 \
        -DYmir_FF_HOST_CD_DRIVES=0 -DTOML_EXCEPTIONS=0 -DYmir_core_STATIC_DEFINE -DSTB_VORBIS_HEADER_ONLY \
        -DYmir_ENABLE_DEVLOG=0 -DYmir_DEV_ASSERTIONS=0 -DYmir_EXTRA_INLINING=0 \
        '-DYmir_VERSION="$(YMIR_VERSION)-wasm"' -DYmir_VERSION_MAJOR=0 -DYmir_VERSION_MINOR=4 -DYmir_VERSION_PATCH=2 \
        '-DYmir_VERSION_PRERELEASE=""' '-DYmir_VERSION_BUILD=""' \
        -DYmir_DEV_BUILD=0 -DYmir_NIGHTLY_BUILD=0 -DYmir_STABLE_BUILD=0 -DYmir_LOCAL_BUILD=1 \
        -DFMT_UNICODE=0 -DNDEBUG

# WARN='-Wconstant-conversion -Wshift-count-overflow -Winteger-overflow' (with OUT=... elsewhere) for a
# 64-bit-assumption check of the core; upstream code is noisy otherwise.
WARN ?= -w
CXXFLAGS_Y := $(OPT) -std=c++20 $(WARN) $(DEFS) $(INCS) -include $(SRC)/ymir_pch.hpp
CFLAGS_Y   := $(OPT) -w -DNDEBUG

CORE_SRCS := ymir.cpp core/configuration.cpp core/hash.cpp \
  db/cdb_rom_db.cpp db/game_db.cpp db/ipl_db.cpp db/rom_cart_db.cpp \
  hw/cart/cart_impl_bup.cpp hw/cart/cart_slot.cpp \
  hw/cdblock/cdblock.cpp hw/cdblock/cdblock_partition_manager.cpp hw/cdblock/cd_drive.cpp hw/cdblock/ygr.cpp \
  hw/m68k/m68k.cpp hw/m68k/m68k_decode.cpp hw/m68k/m68k_disasm.cpp \
  hw/scsp/scsp.cpp hw/scsp/scsp_dsp.cpp hw/scsp/scsp_slot.cpp \
  hw/scu/scu.cpp hw/scu/scu_dsp.cpp hw/scu/scu_dsp_disasm.cpp \
  hw/smpc/rtc.cpp hw/smpc/smpc.cpp \
  hw/smpc/peripheral/peripheral_impl_analog_pad.cpp hw/smpc/peripheral/peripheral_impl_arcade_racer.cpp \
  hw/smpc/peripheral/peripheral_impl_control_pad.cpp hw/smpc/peripheral/peripheral_impl_mission_stick.cpp \
  hw/smpc/peripheral/peripheral_impl_shuttle_mouse.cpp hw/smpc/peripheral/peripheral_impl_virtua_gun.cpp \
  hw/sh1/sh1.cpp hw/sh1/sh1_decode.cpp \
  hw/sh2/sh2.cpp hw/sh2/sh2_decode.cpp hw/sh2/sh2_disasm.cpp \
  hw/vdp/vdp.cpp hw/vdp/renderer/vdp_renderer_sw.cpp \
  media/cd_defs.cpp media/cd_interface.cpp media/cd_utils.cpp media/filesystem.cpp media/media_defs.cpp \
  media/saturn_header.cpp media/cd_device/cd_device_base.cpp media/cd_device/cd_device_host.cpp \
  media/cd_device/cd_device_image.cpp media/loader/loader.cpp media/loader/loader_bin_cue.cpp \
  media/loader/loader_chd.cpp media/loader/loader_img_ccd_sub.cpp media/loader/loader_iso.cpp \
  media/loader/loader_mdf_mds.cpp media/host_cd_dummy.cpp \
  sys/backup_ram.cpp sys/memory.cpp sys/saturn.cpp \
  util/backup_datetime.cpp util/date_time.cpp util/event.cpp util/process.cpp util/string.cpp \
  util/thread_name.cpp util/virtual_memory.cpp \
  gpu/shaders/gpu_shaders_other.cpp

CORE_OBJS := $(addprefix $(OBJ)/core/,$(CORE_SRCS:.cpp=.o))
VEND_OBJS := $(OBJ)/vendor/fmt_format.o $(OBJ)/vendor/fmt_os.o $(OBJ)/vendor/xxhash.o \
             $(OBJ)/vendor/stb_implementations.o $(OBJ)/vendor/libchdr_unity.o $(OBJ)/vendor/libchdr_avhuff.o
LIB := $(OBJ)/libymir.a

ifeq ($(TARGET),node)
  MAIN_DEFS :=
  LD_TARGET := -sNODERAWFS=1 -sEXIT_RUNTIME=1 -sENVIRONMENT=node
else ifeq ($(TARGET),web)
  # WORKERFS: the standalone page (emulators/saturn/web) mounts the picked disc files without copying them.
  MAIN_DEFS := -DYMIR_WEB_HOST
  LD_TARGET := -sENVIRONMENT=worker -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=emulator \
               -sEXIT_RUNTIME=1 -sEXPORTED_RUNTIME_METHODS=FS,HEAPU8 -lworkerfs.js
else
  $(error unknown TARGET $(TARGET))
endif

# No pthreads (threaded VDP/SCSP off), Emscripten's default exceptions (a throw aborts).
LDFLAGS_Y := $(OPT) -sINITIAL_MEMORY=256MB -sALLOW_MEMORY_GROWTH=1 -sMAXIMUM_MEMORY=4GB -sSTACK_SIZE=4MB \
             -sWASM_BIGINT=1 $(EXTRA_LDFLAGS)

all: $(OUT)/$(TARGET)/ymir.js

# Overlay of patched core headers, found before the originals (-I$(OVL) first). Quoted includes in the
# copies become <ymir/...> includes so that every header still comes from one place only.
#   configuration.hpp  threaded VDP1/VDP2/deinterlacer off by default (Saturn() would start std::threads)
#   sh2.hpp            breakpoint/watchpoint map sizes as uint64 (1 << 32 overflows wasm32's size_t)
#   binary_reader/*    std::min<uintmax_t>: uintmax_t and size_t differ on wasm32
OVL_FILES := ymir/core/configuration.hpp ymir/hw/sh2/sh2.hpp \
  $(patsubst $(CORE)/include/%,%,$(wildcard $(CORE)/include/ymir/media/binary_reader/*.hpp))
OVL_STAMP := $(OVL)/.stamp

$(OVL_STAMP): $(addprefix $(CORE)/include/,$(OVL_FILES))
	@mkdir -p $(OVL)/ymir
	@for f in $(OVL_FILES); do \
	  d=$$(dirname $$f); mkdir -p $(OVL)/$$d; \
	  sed -e "s|#include \"\(.*\)\"|#include <$$d/\1>|" $(CORE)/include/$$f > $(OVL)/$$f; \
	done
	sed -i -e 's/\(threadedVDP1\) = true/\1 = false/' -e 's/\(threadedVDP2\) = true/\1 = false/' \
	    -e 's/\(threadedDeinterlacer\) = true/\1 = false/' $(OVL)/ymir/core/configuration.hpp
	grep -q 'threadedVDP1 = false' $(OVL)/ymir/core/configuration.hpp
	grep -q 'threadedVDP2 = false' $(OVL)/ymir/core/configuration.hpp
	grep -q 'threadedDeinterlacer = false' $(OVL)/ymir/core/configuration.hpp
	sed -i -E -e 's/static_cast<size_t>\(1\) <</static_cast<uint64>(1) <</' \
	    -e 's/static constexpr size_t (k(BitsPerByte|AddressSpaceSize|InstructionSize|BreakpointMapSize|WatchpointMapSize|Size|ChunkSize|ChunkMask|NumChunks)) =/static constexpr uint64 \1 =/' \
	    $(OVL)/ymir/hw/sh2/sh2.hpp
	grep -q 'static constexpr uint64 kNumChunks' $(OVL)/ymir/hw/sh2/sh2.hpp
	sed -i 's/std::min(/std::min<uintmax_t>(/g' $(OVL)/ymir/media/binary_reader/*.hpp
	@# CMake's generate_export_header output; a static library needs no export macros.
	printf '#pragma once\n#define YMIR_CORE_EXPORT\n#define YMIR_CORE_NO_EXPORT\n#define YMIR_CORE_DEPRECATED\n' > $(OVL)/ymir/export.h
	@touch $@

$(OBJ)/core/%.o: $(CORE)/src/ymir/%.cpp $(OVL_STAMP) $(SRC)/ymir_pch.hpp
	@mkdir -p $(dir $@)
	@echo "  CXX $*.cpp"
	@$(CXX) $(CXXFLAGS_Y) -MMD -MP -c $< -o $@

$(OBJ)/vendor/fmt_%.o: $(V)/fmt/src/%.cc
	@mkdir -p $(dir $@)
	$(CXX) $(OPT) -std=c++20 -w -DFMT_UNICODE=0 -I$(V)/fmt/include -c $< -o $@

$(OBJ)/vendor/xxhash.o: $(V)/xxHash/xxHash/xxhash.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS_Y) -c $< -o $@

$(OBJ)/vendor/stb_implementations.o: $(V)/stb/ymir/stb_implementations.cpp
	@mkdir -p $(dir $@)
	$(CXX) $(OPT) -std=c++20 -w -DSTB_VORBIS_HEADER_ONLY -I$(V)/stb/stb -c $< -o $@

CHDR_FLAGS := -DWANT_RAW_DATA_SECTOR=1 -DWANT_SUBCODE=1 -DVERIFY_BLOCK_CRC=1 -DLOWRAM_TARGET=0 \
  -I$(V)/libchdr/libchdr/include -I$(V)/libchdr/libchdr/deps/lzma-26.02/include \
  -I$(V)/libchdr/libchdr/deps/zstd-1.5.7 -I$(V)/libchdr/libchdr/deps/miniz-3.1.2

# libchdr's unity.c leaves out the A/V Huffman codec that libchdr_chd.c still references.
$(OBJ)/vendor/libchdr_unity.o: $(V)/libchdr/libchdr/unity.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS_Y) $(CHDR_FLAGS) -c $< -o $@

$(OBJ)/vendor/libchdr_avhuff.o: $(V)/libchdr/libchdr/src/libchdr_codec_avhuff.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS_Y) $(CHDR_FLAGS) -c $< -o $@

$(LIB): $(CORE_OBJS) $(VEND_OBJS)
	@rm -f $@
	emar rcs $@ $^

$(OUT)/$(TARGET)/ymir_main.o: $(SRC)/ymir_main.cpp $(OVL_STAMP)
	@mkdir -p $(dir $@)
	$(CXX) $(CXXFLAGS_Y) $(MAIN_DEFS) -MMD -MP -c $< -o $@

$(OUT)/$(TARGET)/ymir.js: $(OUT)/$(TARGET)/ymir_main.o $(LIB)
	$(CXX) $^ $(LDFLAGS_Y) $(LD_TARGET) -o $@

-include $(CORE_OBJS:.o=.d) $(OUT)/$(TARGET)/ymir_main.d

.PHONY: all
