// IOCoreSurfaceRoot user client (IOSurface.framework's IOSurfaceClient* calls). CONTRACTS.md has the table.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#include "gfx.h"

namespace gfx {
namespace {

// ---- minimal IOCFSerialize XML reader: top-level <dict> -> key -> raw value XML -------------------
// Values are kept as their raw element text; ints are parsed on demand. Nested dicts/arrays are
// matched by depth so a raw value is always one balanced element.
size_t skipElement(const std::string& x, size_t p) {
    // x[p] == '<'. Returns index just past the matching close (or the self-closing tag).
    size_t gt = x.find('>', p);
    if (gt == std::string::npos) return x.size();
    if (x[gt - 1] == '/') return gt + 1;
    size_t sp = x.find_first_of(" >", p + 1);
    std::string tag = x.substr(p + 1, sp - p - 1);
    int depth = 1;
    size_t q = gt + 1;
    while (depth > 0) {
        size_t lt = x.find('<', q);
        if (lt == std::string::npos) return x.size();
        size_t e = x.find('>', lt);
        if (e == std::string::npos) return x.size();
        bool close = x[lt + 1] == '/';
        bool self = x[e - 1] == '/';
        size_t ns = x.find_first_of(" >/", lt + (close ? 2 : 1));
        std::string t = x.substr(lt + (close ? 2 : 1), ns - lt - (close ? 2 : 1));
        if (t == tag && !self) depth += close ? -1 : 1;
        q = e + 1;
    }
    return q;
}

std::map<std::string, std::string> parseDict(const std::string& x) {
    std::map<std::string, std::string> m;
    size_t p = x.find("<dict");
    if (p == std::string::npos) return m;
    p = x.find('>', p) + 1;
    for (;;) {
        size_t k = x.find("<key>", p);
        if (k == std::string::npos) break;
        size_t ke = x.find("</key>", k);
        std::string key = x.substr(k + 5, ke - k - 5);
        size_t v = x.find('<', ke + 6);
        if (v == std::string::npos) break;
        size_t ve = skipElement(x, v);
        m[key] = x.substr(v, ve - v);
        p = ve;
    }
    return m;
}

bool xmlInt(const std::map<std::string, std::string>& d, const char* k, uint64_t& out) {
    auto it = d.find(k);
    if (it == d.end()) return false;
    const std::string& v = it->second;
    size_t a = v.find('>');
    if (v.compare(0, 8, "<integer") != 0 || a == std::string::npos) return false;
    out = strtoull(v.c_str() + a + 1, nullptr, 0);
    return true;
}
bool xmlTrue(const std::map<std::string, std::string>& d, const char* k) {
    auto it = d.find(k);
    return it != d.end() && it->second.compare(0, 6, "<true/") == 0;
}

uint16_t bpeForFormat(uint32_t f) {
    switch (f) {
        case 0x4c353635: case 0x53353635: case 0x35363553: case 0x4c353535: case 0x35353531:  // 565/555 family
            return 2;
        case 0x4c303038: case 0x00000008: return 1;
        default: return 4;
    }
}

inline uint32_t get32(const void* p) { uint32_t v; memcpy(&v, p, 4); return v; }

struct CoreSurfaceClient : UserClient {
    std::shared_ptr<Gfx> g;
    explicit CoreSurfaceClient(std::shared_ptr<Gfx> gg) : g(std::move(gg)) {}
    ~CoreSurfaceClient() override {
        if (host) g->dropHost(host);  // the connection's UserClientHost dies with the connection
    }

    int infoOut(Surface& s, void* structOut, size_t* structOutSize) {
        if (!g->ensureMapped(s, host)) return kIOReturnNoMemory;
        if (!structOut || !structOutSize || *structOutSize < kInfoSize) return kIOReturnBadArgument;
        g->fillInfo(s, host, (uint8_t*)structOut);
        *structOutSize = kInfoSize;
        return kIOReturnSuccess;
    }

    int create(const std::string& xml, void* out, size_t* outSize) {
        auto d = parseDict(xml);
        auto s = std::make_shared<Surface>();
        uint64_t v = 0;
        if (xmlInt(d, "IOSurfaceWidth", v)) s->width = (uint32_t)v;
        if (xmlInt(d, "IOSurfaceHeight", v)) s->height = (uint32_t)v;
        if (xmlInt(d, "IOSurfacePixelFormat", v)) s->pixelFormat = (uint32_t)v;
        s->bytesPerElement = xmlInt(d, "IOSurfaceBytesPerElement", v) ? (uint16_t)v : bpeForFormat(s->pixelFormat);
        if (xmlInt(d, "IOSurfaceElementWidth", v)) s->elemW = (uint8_t)v;
        if (xmlInt(d, "IOSurfaceElementHeight", v)) s->elemH = (uint8_t)v;
        uint32_t minRow = (s->width + s->elemW - 1) / s->elemW * s->bytesPerElement;
        s->bytesPerRow = xmlInt(d, "IOSurfaceBytesPerRow", v) ? (uint32_t)v : (minRow + 31) & ~31u;
        if (xmlInt(d, "IOSurfaceOffset", v)) s->offset = (uint32_t)v;
        uint32_t rows = (s->height + s->elemH - 1) / (s->elemH ? s->elemH : 1);
        s->allocSize = xmlInt(d, "IOSurfaceAllocSize", v) ? (uint32_t)v : s->offset + s->bytesPerRow * rows;
        if (xmlInt(d, "IOSurfaceAddress", v)) { s->address = (uint32_t)v; s->wrapped = true; }
        s->global = xmlTrue(d, "IOSurfaceIsGlobal");
        s->tiled = false;  // IOSurfaceBufferTileMode: we never tile; report linear
        if (!s->allocSize) s->allocSize = 0x1000;
        std::lock_guard<std::mutex> lk(g->mu);
        s->id = g->nextId++;
        g->surfaces[s->id] = s;
        if (g->cfg.trace)
            fprintf(stderr, "[gfx] IOSurface create id=%u %ux%u fmt=%08x bpr=%u size=0x%x\n", s->id, s->width,
                    s->height, s->pixelFormat, s->bytesPerRow, s->allocSize);
        int r = infoOut(*s, out, outSize);
        if (r) g->surfaces.erase(s->id);
        return r;
    }

    int externalMethod(uint32_t sel, const uint64_t* sIn, uint32_t nIn, const void* stIn, size_t stInSize,
                       uint64_t* sOut, uint32_t* nOut, void* stOut, size_t* stOutSize) override {
        if (g->cfg.trace) fprintf(stderr, "[gfx] IOCoreSurfaceRoot sel %u nIn=%u st=%zu\n", sel, nIn, stInSize);
        if (nOut) *nOut = 0;
        size_t outCap = stOutSize ? *stOutSize : 0;
        if (stOutSize) *stOutSize = 0;
        const uint8_t* in = (const uint8_t*)stIn;
        switch (sel) {
            case 0: {  // create(XML)
                if (!stIn || !stInSize) return kIOReturnBadArgument;
                if (stOutSize) *stOutSize = outCap;
                return create(std::string((const char*)stIn, strnlen((const char*)stIn, stInSize)), stOut, stOutSize);
            }
            case 1: {  // release(id)
                if (nIn < 1) return kIOReturnBadArgument;
                std::lock_guard<std::mutex> lk(g->mu);
                auto s = g->find((uint32_t)sIn[0]);
                if (!s) return kIOReturnNotFound;
                if (s->id != 1 && --s->refs == 0) g->surfaces.erase(s->id);
                return kIOReturnSuccess;
            }
            case 2: case 4: {  // lock / lockPlane {id, options, x}
                if (stInSize < 12) return kIOReturnBadArgument;
                std::lock_guard<std::mutex> lk(g->mu);
                auto s = g->find(get32(in));
                if (!s) return kIOReturnNotFound;
                if (sel == 4) {  // plane variant returns 12 bytes; non-planar surfaces only
                    if (stOut && outCap >= 12) { memset(stOut, 0, 12); memcpy(stOut, &s->seed, 4); *stOutSize = 12; }
                    return kIOReturnSuccess;
                }
                if (stOutSize) *stOutSize = outCap;
                return infoOut(*s, stOut, stOutSize);
            }
            case 3: case 5: {  // unlock / unlockPlane {id, options, x} -> seed
                if (stInSize < 12) return kIOReturnBadArgument;
                std::lock_guard<std::mutex> lk(g->mu);
                auto s = g->find(get32(in));
                if (!s) return kIOReturnNotFound;
                if (!(get32(in + 4) & 1)) s->seed++;  // kIOSurfaceLockReadOnly keeps the seed
                g->writeState(*s);
                if (stOut && outCap >= 4) { memcpy(stOut, &s->seed, 4); *stOutSize = 4; }
                return kIOReturnSuccess;
            }
            case 6: {  // lookup(id)
                if (nIn < 1) return kIOReturnBadArgument;
                std::lock_guard<std::mutex> lk(g->mu);
                auto s = g->find((uint32_t)sIn[0]);
                if (!s) return kIOReturnNotFound;
                s->refs++;
                if (stOutSize) *stOutSize = outCap;
                return infoOut(*s, stOut, stOutSize);
            }
            case 8: {  // wrapClientImage {w, h, fmt, bpe, bpr, allocSize, address}
                if (stInSize < 28) return kIOReturnBadArgument;
                auto s = std::make_shared<Surface>();
                s->width = get32(in);
                s->height = get32(in + 4);
                s->pixelFormat = get32(in + 8);
                s->bytesPerElement = (uint16_t)get32(in + 12);
                s->bytesPerRow = get32(in + 16);
                s->allocSize = get32(in + 20);
                s->address = get32(in + 24);
                s->wrapped = true;
                std::lock_guard<std::mutex> lk(g->mu);
                s->id = g->nextId++;
                g->surfaces[s->id] = s;
                if (stOutSize) *stOutSize = outCap;
                int r = infoOut(*s, stOut, stOutSize);
                if (r) g->surfaces.erase(s->id);
                return r;
            }
            case 7: case 10: case 14: case 15: case 21:  // YCbCr set/get, bind accel, remove notify: accepted
                return kIOReturnSuccess;
            case 11: case 13: {  // setValue / removeValue {id} + XML array
                if (stInSize < 5) return kIOReturnBadArgument;
                std::string x((const char*)in + 4, strnlen((const char*)in + 4, stInSize - 4));
                std::lock_guard<std::mutex> lk(g->mu);
                auto s = g->find(get32(in));
                if (!s) return kIOReturnNotFound;
                // <array>VALUE<string>KEY</string></array>, or <array>DICT</array> to set all.
                size_t a = x.find("<array");
                if (a == std::string::npos) return kIOReturnBadArgument;
                size_t p = x.find('>', a) + 1;
                std::vector<std::string> items;
                while (p < x.size()) {
                    size_t lt = x.find('<', p);
                    if (lt == std::string::npos || x.compare(lt, 8, "</array>") == 0) break;
                    size_t e = skipElement(x, lt);
                    items.push_back(x.substr(lt, e - lt));
                    p = e;
                }
                auto keyOf = [](const std::string& el) {
                    size_t b = el.find('>');
                    size_t e = el.rfind("</string>");
                    return (b == std::string::npos || e == std::string::npos) ? std::string() : el.substr(b + 1, e - b - 1);
                };
                if (sel == 11) {
                    if (items.size() >= 2) s->values[keyOf(items[1])] = items[0];
                    else if (items.size() == 1) for (auto& kv : parseDict(items[0])) s->values[kv.first] = kv.second;
                } else {
                    if (items.size() >= 1 && items[0].compare(0, 7, "<string") == 0) s->values.erase(keyOf(items[0]));
                    else if (items.size() >= 2) s->values.erase(keyOf(items[1]));
                    else s->values.clear();
                }
                return kIOReturnSuccess;
            }
            case 12: {  // copyValue {id} + key + NUL (just NUL = all values)
                if (stInSize < 5) return kIOReturnBadArgument;
                std::string key((const char*)in + 4, strnlen((const char*)in + 4, stInSize - 4));
                std::string out;
                {
                    std::lock_guard<std::mutex> lk(g->mu);
                    auto s = g->find(get32(in));
                    if (!s) return kIOReturnNotFound;
                    if (key.empty()) {
                        out = "<dict>";
                        for (auto& kv : s->values) out += "<key>" + kv.first + "</key>" + kv.second;
                        out += "</dict>";
                        if (s->values.empty()) out = "<dict ID=\"0\"></dict>";
                    } else {
                        auto it = s->values.find(key);
                        if (it == s->values.end()) return kIOReturnNotFound;
                        out = it->second;
                    }
                }
                if (!stOut || outCap < out.size() + 1) return kIOReturnNoSpace;
                memcpy(stOut, out.c_str(), out.size() + 1);
                *stOutSize = out.size() + 1;
                return kIOReturnSuccess;
            }
            case 16: {  // limits
                const uint32_t lim[5] = {31, 31, 0x7fffffff, 0x7fffffff, 0x7fffffff};
                if (!stOut || outCap < sizeof lim) return kIOReturnBadArgument;
                memcpy(stOut, lim, sizeof lim);
                *stOutSize = sizeof lim;
                return kIOReturnSuccess;
            }
            case 17: case 18: {  // increment / decrement use count
                if (nIn < 1) return kIOReturnBadArgument;
                std::lock_guard<std::mutex> lk(g->mu);
                auto s = g->find((uint32_t)sIn[0]);
                if (!s) return kIOReturnNotFound;
                if (sel == 17) s->useCount++;
                else if (s->useCount) s->useCount--;
                g->writeState(*s);
                return kIOReturnSuccess;
            }
            default:
                fprintf(stderr, "[gfx] IOCoreSurfaceRoot UNIMPLEMENTED selector %u\n", sel);
                return kIOReturnUnsupported;
        }
    }
};

}  // namespace

std::unique_ptr<UserClient> makeCoreSurfaceClient(std::shared_ptr<Gfx> g) {
    return std::make_unique<CoreSurfaceClient>(std::move(g));
}

}  // namespace gfx
