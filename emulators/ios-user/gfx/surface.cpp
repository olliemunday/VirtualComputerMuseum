// Gfx: the shared surface table and the screen compositor.
#include <mach/mach_time.h>
#include <sys/mman.h>

#include <algorithm>
#include <cstdio>
#include <cstring>

#include "gfx.h"

namespace gfx {

static inline void put32(uint8_t* p, uint32_t v) { memcpy(p, &v, 4); }
static inline uint32_t get32(const uint8_t* p) { uint32_t v; memcpy(&v, p, 4); return v; }

Gfx::Gfx(Config c) : cfg(std::move(c)), screen(cfg.width * cfg.height, 0xff000000u) {
    // The framebuffer's default layer surface (GetLayerDefaultSurface returns id 1). Backing is
    // allocated lazily in the first task that looks it up.
    auto s = std::make_shared<Surface>();
    s->id = 1;
    s->width = cfg.width;
    s->height = cfg.height;
    s->bytesPerRow = cfg.width * 4;
    s->bytesPerElement = 4;
    s->pixelFormat = kFmtBGRA;
    s->allocSize = cfg.width * cfg.height * 4;  // 0x258000 at 640x960
    s->global = true;
    surfaces[1] = s;
}

Gfx::~Gfx() = default;

std::pair<uint64_t, uint64_t> Gfx::now() {
    if (cfg.clock) return cfg.clock();
    static mach_timebase_info_data_t tb = [] { mach_timebase_info_data_t t; mach_timebase_info(&t); return t; }();
    return {mach_absolute_time(), (uint64_t)(1e9 * tb.denom / tb.numer)};
}

std::shared_ptr<Surface> Gfx::find(uint32_t id) {
    auto it = surfaces.find(id);
    return it == surfaces.end() ? nullptr : it->second;
}

uint32_t Gfx::allocState(UserClientHost* host) {
    // 32-byte state blocks carved out of one guest page per task.
    auto& sp = statePages[host];
    if (!sp.first || sp.second + 32 > 4096) {
        sp.first = host->map_anywhere ? host->map_anywhere(4096) : 0;
        sp.second = 0;
        if (!sp.first) return 0;
    }
    uint32_t a = sp.first + sp.second;
    sp.second += 32;
    return a;
}

bool Gfx::ensureMapped(Surface& s, UserClientHost* host) {
    if (!host) return false;
    if (!s.wrapped && host->map_shared) {
        if (!s.hostMem) {
            const uint32_t hp = 0x4000;
            uint32_t px = ((s.allocSize ? s.allocSize : 0x1000) + hp - 1) & ~(hp - 1);
            uint32_t total = px + hp;
            void* p = mmap(nullptr, total, PROT_READ | PROT_WRITE, MAP_ANON | MAP_PRIVATE, -1, 0);
            if (p == MAP_FAILED) return false;
            s.hostMem = std::shared_ptr<uint8_t>((uint8_t*)p, [total](uint8_t* q) { munmap(q, total); });
            s.hostSize = total;
            s.stateOff = px;
        }
        if (!s.maps.count(host)) {
            uint32_t a = host->map_shared(s.hostMem.get(), s.hostSize);
            if (!a) return false;
            s.maps[host] = a;
            if (cfg.trace) fprintf(stderr, "[gfx] surface %u mapped at 0x%08x (host %p)\n", s.id, a, (void*)host);
        }
        writeState(s);
        return true;
    }
    if (!s.owner) {
        s.owner = host;
        if (!s.address) {
            uint32_t size = (s.allocSize + 0xfff) & ~0xfffu;
            s.address = host->map_anywhere ? host->map_anywhere(size ? size : 0x1000) : 0;
            if (!s.address) { s.owner = nullptr; return false; }
        }
    }
    if (s.owner != host) return false;  // cross-task: README "Open: shared surface memory"
    if (!s.statePtr) s.statePtr = allocState(host);
    writeState(s);
    return true;
}

void Gfx::writeState(Surface& s) {
    uint32_t st[5] = {0, 0, s.seed, s.useCount, 0};
    if (s.hostMem) { memcpy(s.hostMem.get() + s.stateOff, st, sizeof st); return; }
    if (!s.owner || !s.statePtr || !s.owner->write) return;
    s.owner->write(s.statePtr, st, sizeof st);
}

void Gfx::fillInfo(const Surface& s, UserClientHost* host, uint8_t* o) {
    memset(o, 0, kInfoSize);
    uint32_t addr = s.address, state = s.statePtr;
    if (s.hostMem) {
        auto it = s.maps.find(host);
        addr = it == s.maps.end() ? 0 : it->second;
        state = addr ? addr + s.stateOff : 0;
    }
    put32(o + 0x00, addr);
    put32(o + 0x04, s.id);
    put32(o + 0x08, s.allocSize);
    put32(o + 0x0c, s.width);
    put32(o + 0x10, s.height);
    put32(o + 0x14, s.bytesPerRow);
    put32(o + 0x18, s.offset);
    put32(o + 0x1c, s.pixelFormat);
    put32(o + 0x24, 0);  // plane count: non-planar
    uint16_t bpe = s.bytesPerElement;
    memcpy(o + 0x2c, &bpe, 2);
    o[0x2e] = s.elemW;
    o[0x2f] = s.elemH;
    put32(o + 0x30, s.seed);
    put32(o + 0x34, state);
    o[0x4b8] = s.tiled ? 1 : 0;
}

// Convert one row of a surface to 0xAARRGGBB.
static void convertRow(uint32_t fmt, uint16_t bpe, const uint8_t* src, uint32_t* dst, uint32_t n) {
    if (bpe == 2) {  // RGB565 family ('L565', 'S565', ...)
        for (uint32_t i = 0; i < n; i++) {
            uint16_t p = (uint16_t)(src[2 * i] | src[2 * i + 1] << 8);
            uint32_t r = (p >> 11) & 31, g = (p >> 5) & 63, b = p & 31;
            dst[i] = 0xff000000u | (r * 255 / 31) << 16 | (g * 255 / 63) << 8 | (b * 255 / 31);
        }
        return;
    }
    if (fmt == 0x41524742 /* 'ARGB' bytes A,R,G,B */) {
        for (uint32_t i = 0; i < n; i++) {
            const uint8_t* p = src + 4 * i;
            dst[i] = (uint32_t)p[0] << 24 | p[1] << 16 | p[2] << 8 | p[3];
        }
        return;
    }
    memcpy(dst, src, n * 4);  // 'BGRA' and anything else 32-bit
}

void Gfx::dropHost(UserClientHost* host) {
    std::lock_guard<std::mutex> lk(mu);
    statePages.erase(host);
    for (auto it = surfaces.begin(); it != surfaces.end();) {
        Surface& s = *it->second;
        if (s.hostMem) {
            // Shared surfaces outlive the connection that made them while other tasks map them
            // (apps hand surfaces to the render server). The guest view stays mapped: the task may
            // still draw into it, and gles keeps host pointers into it.
            s.maps.erase(host);
            ++it;
            continue;
        }
        if (s.owner == host) {
            if (s.id == 1) { s.owner = nullptr; s.address = 0; s.statePtr = 0; ++it; }  // re-backed on next lookup
            else it = surfaces.erase(it);
        } else {
            ++it;
        }
    }
}

void Gfx::composeAndPresent(const uint8_t* sw) {
    // Bit L of +0x70 = layer L is specified by this swap (surface id 0 takes it off screen); layers not
    // named keep their previous surface and rects. Bit 31 = background color specified.
    const uint32_t mask = get32(sw + 0x70);
    if (cfg.trace)
        fprintf(stderr, "[gfx] swap mask 0x%x ids %u %u %u L0 src %d,%d %dx%d dst %d,%d %dx%d bg 0x%x\n", mask, get32(sw + 4), get32(sw + 8),
                get32(sw + 12), (int)get32(sw + 0x10), (int)get32(sw + 0x14), (int)get32(sw + 0x18), (int)get32(sw + 0x1c), (int)get32(sw + 0x40),
                (int)get32(sw + 0x44), (int)get32(sw + 0x48), (int)get32(sw + 0x4c), get32(sw + 0x78));
    Layer cur[3];
    uint32_t bg;
    {
        std::lock_guard<std::mutex> lk(screenMu);
        for (int L = 0; L < 3; L++) {
            if (!(mask & (1u << L))) continue;
            layers[L].id = get32(sw + 0x04 + 4 * L);
            for (int i = 0; i < 4; i++) {
                layers[L].src[i] = (int32_t)get32(sw + 0x10 + 16 * L + 4 * i);
                layers[L].dst[i] = (int32_t)get32(sw + 0x40 + 16 * L + 4 * i);
            }
        }
        if (mask & 0x80000000u) bgColor = get32(sw + 0x78) | 0xff000000u;
        for (int L = 0; L < 3; L++) cur[L] = layers[L];
        bg = bgColor;
    }
    std::vector<uint32_t> out(cfg.width * cfg.height, bg);
    std::vector<uint8_t> row;
    std::vector<uint32_t> conv;
    for (int L = 0; L < 3; L++) {
        uint32_t id = cur[L].id;
        if (!id) continue;
        int sx = cur[L].src[0], sy = cur[L].src[1], sW = cur[L].src[2], sH = cur[L].src[3];
        int dx = cur[L].dst[0], dy = cur[L].dst[1], dW = cur[L].dst[2], dH = cur[L].dst[3];
        Surface s;
        {
            std::lock_guard<std::mutex> lk(mu);
            auto p = find(id);
            if (!p) continue;
            s = *p;
        }
        if (sW <= 0 || sH <= 0 || dW <= 0 || dH <= 0) continue;
        if (!s.hostMem && (!s.owner || !s.owner->read || !s.address)) continue;
        auto readSrc = [&](uint32_t off, void* dst, size_t n) {
            if (s.hostMem) {
                if ((uint64_t)off + n > s.stateOff) return false;
                memcpy(dst, s.hostMem.get() + off, n);
                return true;
            }
            return s.owner->read(s.address + off, dst, n);
        };
        uint32_t bpe = s.bytesPerElement ? s.bytesPerElement : 4;
        row.resize((size_t)sW * bpe);
        conv.resize(sW);
        int lastSrcY = -1;
        for (int y = 0; y < dH; y++) {
            int oy = dy + y;
            if (oy < 0 || oy >= (int)cfg.height) continue;
            int syy = sy + (int)((int64_t)y * sH / dH);
            if (syy < 0 || syy >= (int)s.height) continue;
            if (syy != lastSrcY) {
                uint32_t a = s.offset + (uint32_t)syy * s.bytesPerRow + (uint32_t)sx * bpe;
                if (!readSrc(a, row.data(), row.size())) break;
                convertRow(s.pixelFormat, (uint16_t)bpe, row.data(), conv.data(), sW);
                lastSrcY = syy;
            }
            uint32_t* o = &out[(size_t)oy * cfg.width];
            for (int x = 0; x < dW; x++) {
                int ox = dx + x;
                if (ox < 0 || ox >= (int)cfg.width) continue;
                uint32_t p = conv[(int64_t)x * sW / dW];
                if (L == 0) { o[ox] = p | 0xff000000u; continue; }  // bottom layer is opaque
                uint32_t a = p >> 24;                               // upper layers: premultiplied over
                if (a == 255) { o[ox] = p; continue; }
                uint32_t d = o[ox], ia = 255 - a;
                uint32_t r = ((p >> 16) & 255) + ((d >> 16) & 255) * ia / 255;
                uint32_t g = ((p >> 8) & 255) + ((d >> 8) & 255) * ia / 255;
                uint32_t b = (p & 255) + (d & 255) * ia / 255;
                o[ox] = 0xff000000u | std::min(r, 255u) << 16 | std::min(g, 255u) << 8 | std::min(b, 255u);
            }
        }
    }
    std::lock_guard<std::mutex> lk(screenMu);
    screen.swap(out);
    frames++;
    if (cfg.present) cfg.present(screen.data(), cfg.width, cfg.height);
}

}  // namespace gfx
