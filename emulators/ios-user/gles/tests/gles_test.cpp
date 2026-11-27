// Standalone test for gles::Host: a fake guest address space holding qemu_call_t structs laid out
// exactly as contrib/gles-public's qc() builds them, driving the CoreAnimation-style ES 2.0 path:
//
//   ping, hello, NEW_SHAREGROUP, NEW_CONTEXT(group, api 2)
//   IOSurface A (64x64 BGRA checkerboard, guest memory) bound to texture T1   (BIND_SURFACE, 9 args)
//   IOSurface B (320x480 BGRA, guest memory) bound to texture T2, T2 attached to an FBO
//   clear, a textured quad sampling T1 (ES 2.0 shaders, client vertex arrays), a colour triangle,
//   state setters through GLES_OP_BATCH, glFinish  -> host writes B's pixels back into guest memory
//   then the EAGL default-framebuffer path: DRAWABLE_STORAGE, clear, PRESENT_SURFACE into surface C
//
// Checks pixel values in B and C and writes B (and C) as PNGs.
//   gles_test <out-B.png> [out-C.png]
#include <zlib.h>

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

#include "gles_host.h"
#include "hw/arm/guest-services/general.h"  // gles.h: GLES_ID_*, GLES_OP_*, surface FourCCs

namespace {

// ---- fake guest memory: guest VA == offset into one host buffer ----
constexpr uint32_t kMemSize = 32u << 20;
std::vector<uint8_t> g_mem(kMemSize);
uint32_t g_brk = 0x10000;

int mem_rw(void*, uint32_t va, void* buf, size_t len, bool write) {
    if ((uint64_t)va + len > kMemSize || va < 0x1000) return -1;
    if (write) memcpy(&g_mem[va], buf, len); else memcpy(buf, &g_mem[va], len);
    return 0;
}
void* mem_translate(void*, uint32_t va, bool) {
    return va >= 0x1000 && va < kMemSize ? &g_mem[va] : nullptr;
}
uint32_t galloc(uint32_t n, uint32_t align = 16) {
    g_brk = (g_brk + align - 1) & ~(align - 1);
    uint32_t a = g_brk;
    g_brk += n;
    if (g_brk > kMemSize) { fprintf(stderr, "guest heap full\n"); exit(2); }
    return a;
}
uint32_t gstr(const char* s) { uint32_t a = galloc((uint32_t)strlen(s) + 1); memcpy(&g_mem[a], s, strlen(s) + 1); return a; }
uint32_t gwords(std::initializer_list<uint32_t> w) {
    uint32_t a = galloc((uint32_t)w.size() * 4);
    uint32_t i = 0;
    for (uint32_t v : w) memcpy(&g_mem[a + 4 * i++], &v, 4);
    return a;
}
uint32_t rd32(uint32_t a) { uint32_t v; memcpy(&v, &g_mem[a], 4); return v; }
uint32_t fbits(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }

gles::Host* g_host;
gles::GuestMemory g_gm{nullptr, mem_rw, mem_translate};
uint32_t g_call;      // the qemu_call_t
uint32_t g_spill;     // the shim's spill[16]
uint32_t g_ctx;       // host context handle (the GC's ->host)
int g_fail;

// contrib/it-gles/mbxshim.c qc(): one 52-byte struct, inline args or the spill array.
int64_t trap(uint32_t number, const uint8_t* args32) {
    uint8_t q[52] = {};
    memcpy(q, &number, 4);
    memcpy(q + 4, args32, 32);
    memcpy(&g_mem[g_call], q, 52);
    if (!g_host->handle_call(g_gm, g_call)) { fprintf(stderr, "handle_call refused call %#x\n", number); g_fail++; }
    int64_t r;
    memcpy(&r, &g_mem[g_call + 36], 8);
    return r;
}
int64_t qc(uint32_t slot, uint32_t ctx, std::initializer_list<uint32_t> a) {
    uint32_t w[8] = {slot, ctx, (uint32_t)a.size(), 0, 0, 0, 0, 0};
    uint32_t i = 0;
    if (a.size() <= 4) {
        for (uint32_t v : a) w[4 + i++] = v;
    } else {
        for (uint32_t v : a) memcpy(&g_mem[g_spill + 4 * i++], &v, 4);
        w[3] = g_spill;
    }
    return trap(gles::kCallGles, (const uint8_t*)w);
}
int64_t gl(uint32_t id, std::initializer_list<uint32_t> a) { return qc(id, g_ctx, a); }

// opengles.c batch_flush(): records [slot | argc << 16, args...] in guest memory, one GLES_OP_BATCH trap.
struct Batch {
    std::vector<uint32_t> w;
    void add(uint32_t id, std::initializer_list<uint32_t> a) {
        w.push_back(id | (uint32_t)a.size() << 16);
        for (uint32_t v : a) w.push_back(v);
    }
    void flush() {
        uint32_t buf = galloc((uint32_t)w.size() * 4);
        memcpy(&g_mem[buf], w.data(), w.size() * 4);
        gl(GLES_OP_BATCH, {buf, (uint32_t)w.size()});
        w.clear();
    }
};

void expect(bool ok, const char* what) {
    printf("%s %s\n", ok ? "ok  " : "FAIL", what);
    if (!ok) g_fail++;
}

// ---- GL enums (ES 2.0) ----
enum : uint32_t {
    TEXTURE_2D = 0x0DE1, FRAMEBUFFER = 0x8D40, COLOR_ATTACHMENT0 = 0x8CE0, FRAMEBUFFER_COMPLETE = 0x8CD5,
    COLOR_BUFFER_BIT = 0x4000, TRIANGLES = 4, TRIANGLE_STRIP = 5, FLOAT = 0x1406,
    VERTEX_SHADER = 0x8B31, FRAGMENT_SHADER = 0x8B30, COMPILE_STATUS = 0x8B81, LINK_STATUS = 0x8B82,
    TEX_MIN = 0x2801, TEX_MAG = 0x2800, NEAREST = 0x2600, TEXTURE0 = 0x84C0, BLEND = 0x0BE2,
    SCISSOR = 0x0C11, DEPTH_TEST = 0x0B71,
};

uint32_t shader(uint32_t type, const char* src) {
    uint32_t sh = (uint32_t)gl(GLES_ID_glCreateShader, {type});
    uint32_t strs = gwords({gstr(src)});
    gl(GLES_ID_glShaderSource, {sh, 1, strs, 0});
    gl(GLES_ID_glCompileShader, {sh});
    uint32_t st = galloc(4);
    gl(GLES_ID_glGetShaderiv, {sh, COMPILE_STATUS, st});
    if (!rd32(st)) {
        uint32_t log = galloc(1024);
        gl(GLES_ID_glGetShaderInfoLog, {sh, 1024, 0, log});
        fprintf(stderr, "compile failed: %s\n", (char*)&g_mem[log]);
    }
    expect(rd32(st) == 1, type == VERTEX_SHADER ? "vertex shader compiles" : "fragment shader compiles");
    return sh;
}

// ---- PNG (rows top to bottom, RGBA8) ----
void put32be(std::vector<uint8_t>& v, uint32_t x) { for (int i = 3; i >= 0; i--) v.push_back((uint8_t)(x >> (8 * i))); }
void chunk(FILE* f, const char* type, const std::vector<uint8_t>& data) {
    std::vector<uint8_t> c;
    put32be(c, (uint32_t)data.size());
    c.insert(c.end(), type, type + 4);
    c.insert(c.end(), data.begin(), data.end());
    uint32_t crc = (uint32_t)crc32(0, c.data() + 4, (uInt)(c.size() - 4));
    put32be(c, crc);
    fwrite(c.data(), 1, c.size(), f);
}
bool write_png(const char* path, const uint8_t* bgra, uint32_t w, uint32_t h, uint32_t stride, bool flip) {
    std::vector<uint8_t> raw;
    for (uint32_t y = 0; y < h; y++) {
        const uint8_t* row = bgra + (size_t)(flip ? h - 1 - y : y) * stride;
        raw.push_back(0);
        for (uint32_t x = 0; x < w; x++) {
            raw.push_back(row[4 * x + 2]); raw.push_back(row[4 * x + 1]);
            raw.push_back(row[4 * x + 0]); raw.push_back(row[4 * x + 3]);
        }
    }
    uLongf zn = compressBound((uLong)raw.size());
    std::vector<uint8_t> z(zn);
    if (compress2(z.data(), &zn, raw.data(), (uLong)raw.size(), 6) != Z_OK) return false;
    z.resize(zn);
    FILE* f = fopen(path, "wb");
    if (!f) return false;
    static const uint8_t sig[8] = {0x89, 'P', 'N', 'G', 13, 10, 26, 10};
    fwrite(sig, 1, 8, f);
    std::vector<uint8_t> ihdr;
    put32be(ihdr, w); put32be(ihdr, h);
    ihdr.insert(ihdr.end(), {8, 6, 0, 0, 0});
    chunk(f, "IHDR", ihdr);
    chunk(f, "IDAT", z);
    chunk(f, "IEND", {});
    fclose(f);
    return true;
}

// BGRA pixel of a surface in guest memory, row 0 = first row in memory.
uint32_t px(uint32_t base, uint32_t stride, uint32_t x, uint32_t y) {
    const uint8_t* p = &g_mem[base + y * stride + x * 4];
    return (uint32_t)p[3] << 24 | p[2] << 16 | p[1] << 8 | p[0];  // 0xAARRGGBB
}
bool near(uint32_t a, uint32_t b, int tol = 4) {
    for (int s = 0; s < 32; s += 8)
        if (std::abs((int)((a >> s) & 255) - (int)((b >> s) & 255)) > tol) return false;
    return true;
}
void expect_px(uint32_t base, uint32_t stride, uint32_t x, uint32_t y, uint32_t want, const char* what) {
    uint32_t got = px(base, stride, x, y);
    char msg[160];
    snprintf(msg, sizeof msg, "%s: pixel (%u,%u) = %08x, want %08x", what, x, y, got, want);
    expect(near(got, want), msg);
}

}  // namespace

int main(int argc, char** argv) {
    const char* outB = argc > 1 ? argv[1] : "gles-test-B.png";
    const char* outC = argc > 2 ? argv[2] : nullptr;
    gles::Host host({});
    g_host = &host;
    g_call = galloc(52, 4);
    g_spill = galloc(64, 4);

    // ---- handshake: ping, hello (args.ag layout), sharegroup, ES 2.0 context ----
    {
        uint8_t z[32] = {};
        expect(trap(gles::kCallPing, z) == gles::kPingMagic, "ping answers 0x6a17c0de");
        uint32_t ag[8] = {0, 1, 0, GLES_NAMES_VERSION, 0, 0, 0, 0};  // buffer, offset=proto, length, token(lo,hi)
        expect((trap(gles::kCallHello, (const uint8_t*)ag) & 0xff) == 1, "hello answers protocol 1");
    }
    int64_t group = qc(GLES_OP_NEW_SHAREGROUP, 0, {});
    expect(group > 0, "NEW_SHAREGROUP returns a handle");
    int64_t ctx = qc(GLES_OP_NEW_CONTEXT, 0, {(uint32_t)group, 2});
    expect(ctx > 0, "NEW_CONTEXT(group, ES 2.0) returns a handle");
    g_ctx = (uint32_t)ctx;
    expect((gl(GLES_OP_CAPABILITIES, {}) >= 0), "CAPABILITIES answers");

    // ---- IOSurface A: 64x64 BGRA, 8x8 checkerboard red/white, in guest memory ----
    const uint32_t AW = 64, AH = 64, AS = AW * 4;
    uint32_t A = galloc(AS * AH, 4096);
    for (uint32_t y = 0; y < AH; y++)
        for (uint32_t x = 0; x < AW; x++) {
            uint8_t* p = &g_mem[A + y * AS + x * 4];
            bool red = ((x / 8) ^ (y / 8)) & 1;
            p[0] = red ? 0 : 255; p[1] = red ? 0 : 255; p[2] = 255; p[3] = 255;
        }
    // ---- IOSurface B: 320x480 BGRA render target ----
    const uint32_t BW = 320, BH = 480, BS = BW * 4;
    uint32_t B = galloc(BS * BH, 4096);
    memset(&g_mem[B], 0x55, BS * BH);

    uint32_t names = galloc(8);
    gl(GLES_ID_glGenTextures, {2, names});
    uint32_t T1 = rd32(names), T2 = rd32(names + 4);
    expect(T1 && T2 && T1 != T2, "glGenTextures writes two names to guest memory");

    // attachImage:toCoreSurface: -> BIND_SURFACE(target, base, stride, w, h, fourcc, uv, uvstride, id)
    gl(GLES_ID_glBindTexture, {TEXTURE_2D, T1});
    expect(gl(GLES_OP_BIND_SURFACE, {TEXTURE_2D, A, AS, AW, AH, GLES_SURFACE_BGRA32, 0, 0, 7}) == 0,
           "BIND_SURFACE A (sampled, spilled 9 args)");
    gl(GLES_ID_glTexParameteri, {TEXTURE_2D, TEX_MIN, NEAREST});
    gl(GLES_ID_glTexParameteri, {TEXTURE_2D, TEX_MAG, NEAREST});
    gl(GLES_ID_glBindTexture, {TEXTURE_2D, T2});
    expect(gl(GLES_OP_BIND_SURFACE, {TEXTURE_2D, B, BS, BW, BH, GLES_SURFACE_BGRA32, 0, 0, 8}) == 0,
           "BIND_SURFACE B (render target)");
    gl(GLES_ID_glTexParameteri, {TEXTURE_2D, TEX_MIN, NEAREST});  // B is sampled in the second frame
    gl(GLES_ID_glTexParameteri, {TEXTURE_2D, TEX_MAG, NEAREST});

    gl(GLES_ID_glGenFramebuffers, {1, names});
    uint32_t fbo = rd32(names);
    gl(GLES_ID_glBindFramebuffer, {FRAMEBUFFER, fbo});
    gl(GLES_ID_glFramebufferTexture2D, {FRAMEBUFFER, COLOR_ATTACHMENT0, TEXTURE_2D, T2, 0});
    expect(gl(GLES_ID_glCheckFramebufferStatus, {FRAMEBUFFER}) == FRAMEBUFFER_COMPLETE, "FBO on surface B is complete");

    // ---- program: textured quad + flat colour, ES GLSL 1.00 as CA writes it ----
    uint32_t vs = shader(VERTEX_SHADER,
        "attribute vec4 a_pos;\nattribute vec2 a_uv;\nvarying mediump vec2 v_uv;\n"
        "void main() { gl_Position = a_pos; v_uv = a_uv; }\n");
    uint32_t fs = shader(FRAGMENT_SHADER,
        "precision mediump float;\nvarying mediump vec2 v_uv;\nuniform sampler2D u_tex;\nuniform lowp vec4 u_color;\n"
        "uniform float u_mix;\n"
        "void main() { gl_FragColor = mix(texture2D(u_tex, v_uv), u_color, u_mix); }\n");
    uint32_t prog = (uint32_t)gl(GLES_ID_glCreateProgram, {});
    gl(GLES_ID_glAttachShader, {prog, vs});
    gl(GLES_ID_glAttachShader, {prog, fs});
    gl(GLES_ID_glBindAttribLocation, {prog, 0, gstr("a_pos")});
    gl(GLES_ID_glBindAttribLocation, {prog, 1, gstr("a_uv")});
    gl(GLES_ID_glLinkProgram, {prog});
    uint32_t st = galloc(4);
    gl(GLES_ID_glGetProgramiv, {prog, LINK_STATUS, st});
    expect(rd32(st) == 1, "program links");
    int32_t u_tex = (int32_t)gl(GLES_ID_glGetUniformLocation, {prog, gstr("u_tex")});
    int32_t u_color = (int32_t)gl(GLES_ID_glGetUniformLocation, {prog, gstr("u_color")});
    int32_t u_mix = (int32_t)gl(GLES_ID_glGetUniformLocation, {prog, gstr("u_mix")});
    expect(u_tex >= 0 && u_color >= 0 && u_mix >= 0, "uniform locations found");

    // State the way the front end queues it: one GLES_OP_BATCH.
    Batch b;
    b.add(GLES_ID_glViewport, {0, 0, BW, BH});
    b.add(GLES_ID_glDisable, {BLEND});
    b.add(GLES_ID_glDisable, {DEPTH_TEST});
    b.add(GLES_ID_glDisable, {SCISSOR});
    b.add(GLES_ID_glClearColor, {fbits(0.0f), fbits(0.0f), fbits(1.0f), fbits(1.0f)});  // blue
    b.add(GLES_ID_glUseProgram, {prog});
    b.add(GLES_ID_glActiveTexture, {TEXTURE0});
    b.flush();
    gl(GLES_ID_glClear, {COLOR_BUFFER_BIT});
    gl(GLES_ID_glUniform1i, {(uint32_t)u_tex, 0});
    gl(GLES_ID_glBindTexture, {TEXTURE_2D, T1});

    // Quad: x,y in [-0.5, 0.5] (centre of B), uv 0..1. Client arrays in guest memory.
    float quad[] = {-0.5f, -0.5f, 0, 0,  0.5f, -0.5f, 1, 0,  -0.5f, 0.5f, 0, 1,  0.5f, 0.5f, 1, 1};
    uint32_t qv = galloc(sizeof quad);
    memcpy(&g_mem[qv], quad, sizeof quad);
    gl(GLES_ID_glEnableVertexAttribArray, {0});
    gl(GLES_ID_glEnableVertexAttribArray, {1});
    gl(GLES_ID_glVertexAttribPointer, {0, 2, FLOAT, 0, 16, qv});
    gl(GLES_ID_glVertexAttribPointer, {1, 2, FLOAT, 0, 16, qv + 8});
    gl(GLES_ID_glUniform1f, {(uint32_t)u_mix, fbits(0.0f)});
    gl(GLES_ID_glDrawArrays, {TRIANGLE_STRIP, 0, 4});

    // Triangle in the top band, solid green via u_mix = 1. Index-drawn from guest memory.
    float tri[] = {-0.9f, 0.6f, 0, 0,  0.9f, 0.6f, 0, 0,  0.0f, 0.95f, 0, 0};
    uint32_t tv = galloc(sizeof tri);
    memcpy(&g_mem[tv], tri, sizeof tri);
    uint16_t idx[] = {0, 1, 2};
    uint32_t iv = galloc(sizeof idx);
    memcpy(&g_mem[iv], idx, sizeof idx);
    gl(GLES_ID_glVertexAttribPointer, {0, 2, FLOAT, 0, 16, tv});
    gl(GLES_ID_glVertexAttribPointer, {1, 2, FLOAT, 0, 16, tv + 8});
    gl(GLES_ID_glUniform4fv, {(uint32_t)u_color, 1, gwords({fbits(0), fbits(1), fbits(0), fbits(1)})});
    gl(GLES_ID_glUniform1f, {(uint32_t)u_mix, fbits(1.0f)});
    gl(GLES_ID_glDrawElements, {TRIANGLES, 3, 0x1403 /* UNSIGNED_SHORT */, iv});
    expect(gl(GLES_ID_glGetError, {}) == 0, "no GL error after the draws");
    gl(GLES_ID_glFinish, {});  // frame end: the host writes B back into guest memory

    // Surface B rows: memory row y is GL row y (no WINDOW_ORDER), so GL's bottom is row 0.
    expect_px(B, BS, 5, 5, 0xff0000ff, "B background cleared blue");
    // Quad covers x 80..240, y 120..360; its texel (0,0) is at the bottom-left = memory row 120.
    expect_px(B, BS, 80 + 2, 120 + 2, 0xffffffff, "B quad bottom-left texel white");
    expect_px(B, BS, 80 + 2 + 20, 120 + 2, 0xffff0000, "B quad next checker cell red");
    expect_px(B, BS, 160, 400, 0xff00ff00, "B triangle green");
    if (write_png(outB, &g_mem[B], BW, BH, BS, true)) printf("wrote %s (flipped to top-down)\n", outB);

    // ---- EAGL default framebuffer path: DRAWABLE_STORAGE + PRESENT_SURFACE ----
    // Issued from another host thread, as a second guest thread would: the host must make the
    // context current there.
    std::thread([&] {
    const uint32_t CW = 320, CH = 480, CS = CW * 4;
    uint32_t C = galloc(CS * CH, 4096);
    expect(gl(GLES_OP_DRAWABLE_STORAGE, {CW, CH, 0x8058 /* GL_RGBA8 */}) >= 0, "DRAWABLE_STORAGE 320x480");
    gl(GLES_ID_glBindFramebuffer, {FRAMEBUFFER, 0});
    gl(GLES_ID_glViewport, {0, 0, CW, CH});
    gl(GLES_ID_glClearColor, {fbits(1.0f), fbits(0.5f), fbits(0.0f), fbits(1.0f)});  // orange
    gl(GLES_ID_glClear, {COLOR_BUFFER_BIT});
    gl(GLES_ID_glUseProgram, {prog});
    gl(GLES_ID_glBindTexture, {TEXTURE_2D, T2});  // sample what we rendered into B
    gl(GLES_ID_glUniform1f, {(uint32_t)u_mix, fbits(0.0f)});
    gl(GLES_ID_glVertexAttribPointer, {0, 2, FLOAT, 0, 16, qv});
    gl(GLES_ID_glVertexAttribPointer, {1, 2, FLOAT, 0, 16, qv + 8});
    gl(GLES_ID_glDrawArrays, {TRIANGLE_STRIP, 0, 4});
    int64_t pr = gl(GLES_OP_PRESENT_SURFACE, {C, CS, CW, CH, GLES_SURFACE_BGRA32});
    expect(pr == 0, "PRESENT_SURFACE into surface C");
    // PRESENT_SURFACE writes CA order: memory row 0 = top of the drawable.
    expect_px(C, CS, 5, 5, 0xffff8000, "C cleared orange (top-left)");
    {
        // C (170,250) -> B texel (180,218) -> A texel (40,26): a white checker cell.
        uint32_t c = px(C, CS, 170, 250);
        char msg[120];
        snprintf(msg, sizeof msg, "C quad samples surface B's texture: pixel (170,250) = %08x, want white or red", c);
        expect(near(c, 0xffffffff) || near(c, 0xffff0000), msg);
    }
    if (outC && write_png(outC, &g_mem[C], CW, CH, CS, false)) printf("wrote %s\n", outC);
    }).join();

    gl(GLES_OP_DELETE_CONTEXT, {});
    qc(GLES_OP_DELETE_SHAREGROUP, 0, {(uint32_t)group});
    host.dump_stats();
    printf("%s (%d failures)\n", g_fail ? "FAILED" : "PASSED", g_fail);
    return g_fail ? 1 : 0;
}
