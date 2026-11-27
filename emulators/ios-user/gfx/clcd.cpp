// AppleCLCD user client (IOMobileFramebuffer.framework). CONTRACTS.md has the table and the swap block.
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <cstring>
#include <functional>
#include <thread>

#include "gfx.h"

namespace gfx {
namespace {

struct ClcdClient : UserClient {
    std::shared_ptr<Gfx> g;
    uint32_t swapId = 2;  // first SwapBegin returns 3, as on the device
    uint32_t debugFlags = 0;
    uint8_t gamma[3072] = {};

    // vsync: the thread owns `vs` (shared), so the client can be destroyed while a send is in flight
    // (the destructor never joins: it may run under the IPC lock that send_async itself needs).
    struct VState {
        std::mutex mu;
        std::condition_variable cv;
        bool notifyPortSet = false, stop = false, running = false;
        uint32_t cb = 0, refcon = 0;  // guest callback + refcon from selector 9 (0 = disarmed)
        uint64_t count = 0;
        std::function<void(uint32_t, int32_t, const void*, size_t)> send;  // copy of host->send_async
    };
    std::shared_ptr<VState> vs = std::make_shared<VState>();

    explicit ClcdClient(std::shared_ptr<Gfx> gg) : g(std::move(gg)) {
        for (int i = 0; i < 3072; i++) gamma[i] = (uint8_t)(i & 0xff);
    }
    ~ClcdClient() override {
        std::lock_guard<std::mutex> lk(vs->mu);
        vs->stop = true;
        vs->cv.notify_all();
    }

    void setNotificationPort(uint32_t type) override {
        if (type != 0) return;  // 1 = hot plug, 2 = CRC: never fire
        std::lock_guard<std::mutex> lk(vs->mu);
        vs->notifyPortSet = true;
        vs->cv.notify_all();
    }

    // One vsync message body (after mach_msg_header_t; msgh_id 53). See CONTRACTS.md "Vsync notification".
    static void buildVsync(uint8_t* b, uint32_t cb, uint32_t refcon, uint64_t count, uint64_t ts, uint64_t period) {
        uint32_t w[17] = {};
        w[0] = 0x1c;   // content size: result + 6 args
        w[1] = 150;    // kIOAsyncCompletionNotificationType
        w[2] = 0;      // ref[0]: kernel cookie, unused by the guest
        w[3] = cb;     // ref[1]: kIOAsyncCalloutFuncIndex
        w[4] = refcon; // ref[2]: kIOAsyncCalloutRefconIndex
        w[10] = 0;     // result
        w[11] = (uint32_t)count; w[12] = (uint32_t)(count >> 32);   // A: frame counter
        w[13] = (uint32_t)ts;    w[14] = (uint32_t)(ts >> 32);      // B: vblank host time
        w[15] = (uint32_t)period; w[16] = (uint32_t)(period >> 32); // C: frame period (ticks)
        memcpy(b, w, 68);
    }

    static void vsyncLoop(std::shared_ptr<VState> v, std::shared_ptr<Gfx> g) {
        auto period = std::chrono::nanoseconds((int64_t)(1e9 / g->cfg.vsyncHz));
        auto next = std::chrono::steady_clock::now() + period;
        std::unique_lock<std::mutex> lk(v->mu);
        while (!v->stop) {
            if (!(v->cb && v->notifyPortSet)) {
                v->cv.wait(lk);
                next = std::chrono::steady_clock::now() + period;
                continue;
            }
            if (v->cv.wait_until(lk, next) != std::cv_status::timeout) continue;  // state changed: re-check
            next += period;
            if (!(v->cb && v->notifyPortSet) || v->stop) continue;
            uint32_t cb = v->cb, rc = v->refcon;
            uint64_t n = ++v->count;
            auto send = v->send;
            lk.unlock();
            auto [ts, tps] = g->now();
            uint8_t body[68];
            buildVsync(body, cb, rc, n, ts, (uint64_t)(tps / g->cfg.vsyncHz));
            if (send) send(0, 53 /* kOSNotificationMessageID */, body, sizeof body);
            lk.lock();
        }
    }

    int externalMethod(uint32_t sel, const uint64_t* sIn, uint32_t nIn, const void* stIn, size_t stInSize,
                       uint64_t* sOut, uint32_t* nOut, void* stOut, size_t* stOutSize) override {
        if (g->cfg.trace) fprintf(stderr, "[gfx] AppleCLCD sel %u nIn=%u st=%zu\n", sel, nIn, stInSize);
        uint32_t outCap = nOut ? *nOut : 0;
        if (nOut) *nOut = 0;
        size_t stCap = stOutSize ? *stOutSize : 0;
        if (stOutSize) *stOutSize = 0;
        auto ret = [&](std::initializer_list<uint64_t> v) {
            uint32_t i = 0;
            for (uint64_t x : v) { if (i < outCap && sOut) sOut[i] = x; i++; }
            if (nOut) *nOut = i < outCap ? i : outCap;
            return kIOReturnSuccess;
        };
        switch (sel) {
            case 3: {  // GetLayerDefaultSurface -> IOSurface id 1
                return ret({1});
            }
            case 4:  // SwapBegin
                return ret({++swapId});
            case 5:  // SwapEnd(swap block)
                if (!stIn || stInSize < 140) return kIOReturnBadArgument;
                g->composeAndPresent((const uint8_t*)stIn);
                return kIOReturnSuccess;
            case 6:   // SwapWait: SwapEnd presents synchronously, so every swap is already done
            case 20:  // SwapSignal (EAGL's per-swap signal)
                return kIOReturnSuccess;
            case 7:  // GetID
                return ret({0xc846e000u});
            case 8:  // GetDisplaySize
                return ret({g->cfg.width, g->cfg.height});
            case 9: {  // Enable/DisableVSyncNotifications(cb, refcon)
                if (nIn < 2) return kIOReturnBadArgument;
                std::lock_guard<std::mutex> lk(vs->mu);
                vs->cb = (uint32_t)sIn[0];
                vs->refcon = (uint32_t)sIn[1];
                if (host && host->send_async) vs->send = host->send_async;
                if (vs->cb && !vs->running) {
                    vs->running = true;
                    std::thread(vsyncLoop, vs, g).detach();
                }
                vs->cv.notify_all();
                return kIOReturnSuccess;
            }
            case 15:  // SetDebugFlags(mask, flags) -> flags
                if (nIn >= 2) debugFlags = (debugFlags & ~(uint32_t)sIn[0]) | ((uint32_t)sIn[1] & (uint32_t)sIn[0]);
                return ret({debugFlags});
            case 17:  // SetGammaTable
                if (stIn && stInSize >= sizeof gamma) memcpy(gamma, stIn, sizeof gamma);
                return kIOReturnSuccess;
            case 27:  // GetGammaTable
                if (!stOut || stCap < sizeof gamma) return kIOReturnBadArgument;
                memcpy(stOut, gamma, sizeof gamma);
                *stOutSize = sizeof gamma;
                return kIOReturnSuccess;
            case 2:   // WaitSurface(surface id, timeout) after a new IOSurface (inferred from the call shape:
                      // 2 scalars in, nothing out). SwapEnd presents synchronously, so no surface is
                      // ever still on screen: done.
                return kIOReturnSuccess;
            case 18:  // IsMainDisplay
                return ret({1});
            case 25:  // GetDigitalOutState
                return ret({0});
            case 28:  // GetDotPitch (326 ppi)
                return ret({326});
            case 10: case 11: case 12: case 13: case 14: case 16: case 19: case 21: case 22: case 23:
            case 26: case 30: case 31: case 32: case 33: case 34: case 35:
                // power, TV out, flags, white-on-black, hot plug, display device, dithering, CRC ...: accepted
                for (uint32_t i = 0; i < outCap && sOut; i++) sOut[i] = 0;
                if (nOut) *nOut = outCap;
                return kIOReturnSuccess;
            default:  // 0-2 (old surface API), 24 HDCP, 29 display area: unknown output layouts
                fprintf(stderr, "[gfx] AppleCLCD UNIMPLEMENTED selector %u\n", sel);
                return kIOReturnUnsupported;
        }
    }
};

}  // namespace

std::unique_ptr<UserClient> makeClcdClient(std::shared_ptr<Gfx> g) {
    return std::make_unique<ClcdClient>(std::move(g));
}

}  // namespace gfx
