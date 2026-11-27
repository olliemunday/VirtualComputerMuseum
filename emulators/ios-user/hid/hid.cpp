// Fake IOHIDEventService user clients + injector (contracts: CONTRACTS.md sections 3-5).
#include <mach/mach_time.h>

#include <algorithm>
#include <cstdio>
#include <mutex>

#include "hid.h"

namespace hid {
namespace {

using kern::iokit::kIOReturnSuccess;
using kern::iokit::kIOReturnUnsupported;
constexpr int kIOReturnError = (int)0xe00002bc;  // what real services answer to copyEvent
constexpr int kIOReturnNoMemory = (int)0xe00002bd;

enum class Kind { Touch, Buttons };

class Client;
struct State {
    std::mutex m;
    std::vector<Client*> clients;
    Stats stats;
    bool trace = false;
};

class Client final : public kern::iokit::UserClient {
public:
    Client(std::shared_ptr<State> st, Kind k) : st_(std::move(st)), kind_(k) {
        std::lock_guard<std::mutex> g(st_->m);
        st_->clients.push_back(this);
    }
    ~Client() override {
        std::lock_guard<std::mutex> g(st_->m);
        auto& v = st_->clients;
        v.erase(std::remove(v.begin(), v.end(), this), v.end());
    }

    int externalMethod(uint32_t sel, const uint64_t* sin, uint32_t nsin, const void*, size_t, uint64_t*,
                       uint32_t* nsout, void*, size_t* outSize) override {
        if (nsout) *nsout = 0;
        if (outSize) *outSize = 0;
        std::lock_guard<std::mutex> g(st_->m);
        if (st_->trace) fprintf(stderr, "[hid] %s sel %u (%u scalars)\n", name(), sel, nsin);
        switch (sel) {
            case 0: open_ = true; return kIOReturnSuccess;    // open(options)
            case 1: open_ = false; return kIOReturnSuccess;   // close(options)
            case 2: return kIOReturnError;                    // copyEvent: no polled state
            case 3: return kIOReturnSuccess;                  // setElementValue(page, usage, value)
            default: return kIOReturnUnsupported;
        }
    }

    int mapMemory(uint32_t type, uint32_t* addr, uint32_t* size) override {
        if (type != 0 || !host || !host->map_anywhere) return kIOReturnUnsupported;
        std::lock_guard<std::mutex> g(st_->m);
        if (!queue_) {
            uint32_t a = host->map_anywhere(kQueueHeaderSize + kQueueDataSize);
            if (!a) return kIOReturnNoMemory;
            uint32_t hdr[3] = {kQueueDataSize, 0, 0};
            if (!host->write(a, hdr, sizeof hdr)) return kIOReturnNoMemory;
            queue_ = a;
        }
        *addr = queue_;
        *size = kQueueHeaderSize + kQueueDataSize;
        if (st_->trace) fprintf(stderr, "[hid] %s queue at 0x%08x\n", name(), queue_);
        return kIOReturnSuccess;
    }

    void setNotificationPort(uint32_t type) override {
        std::lock_guard<std::mutex> g(st_->m);
        if (type == 0) notify_ = true;
    }

    // Called with st_->m held.
    bool deliver(const std::vector<uint8_t>& ev) {
        // Without a way to wake the guest, an event would leave the queue non-empty and no later
        // enqueue would notify (notifications fire only on the empty -> non-empty edge). Hold off.
        if (!open_ || !queue_ || !host || !notify_ || !host->send_async) return false;
        bool wasEmpty = false;
        if (!queueEnqueue(*host, queue_, ev.data(), (uint32_t)ev.size(), &wasEmpty)) {
            st_->stats.dropped++;
            return true;
        }
        st_->stats.enqueued++;
        if (wasEmpty) {
            host->send_async(0, 0, nullptr, 0);  // bare mach header, msgh_id 0, to the type-0 port
            st_->stats.notified++;
        }
        return true;
    }

    Kind kind() const { return kind_; }

private:
    const char* name() const { return kind_ == Kind::Touch ? kTouchscreenClass : kButtonsClass; }
    std::shared_ptr<State> st_;
    Kind kind_;
    uint32_t queue_ = 0;
    bool open_ = false, notify_ = false;
};

class HidImpl final : public Hid {
public:
    explicit HidImpl(Config c) : cfg_(std::move(c)), st_(std::make_shared<State>()) {
        st_->trace = cfg_.trace;
        if (!cfg_.clock) cfg_.clock = [] { return mach_absolute_time(); };
    }

    void touch(Phase ph, int x, int y) override {
        x = std::clamp(x, 0, cfg_.width - 1);
        y = std::clamp(y, 0, cfg_.height - 1);
        // SpringBoard (0x50024) maps back with min(roundf(v * W), W - 1), so v = px / W round-trips.
        touchNormalized(ph, (float)x / cfg_.width, (float)y / cfg_.height);
    }

    void touchNormalized(Phase ph, float x, float y) override {
        run([this, ph, x, y] {
            std::lock_guard<std::mutex> g(st_->m);
            // Masks per SpringBoard 0x515e8: began/ended = range|touch with touch 1/0, moved = position only.
            uint32_t mask;
            bool touching;
            switch (ph) {
                case Phase::Began:
                    if (touching_) { mask = 4; touching = true; break; }  // already down: treat as move
                    mask = 3; touching = true; break;
                case Phase::Moved:
                    if (!touching_) return;
                    mask = 4; touching = true; break;
                case Phase::Ended:
                default:
                    if (!touching_) return;
                    mask = 3; touching = false; break;
            }
            touching_ = touching;
            Finger f;
            f.x = x;
            f.y = y;
            f.touching = touching;
            f.eventMask = mask;
            broadcast(Kind::Touch, encodeDigitizer(cfg_.clock(), mask, touching, {f}));
        });
    }

    void button(Button b, bool down) override {
        run([this, b, down] {
            uint16_t page, usage;
            buttonUsage(b, &page, &usage);
            std::lock_guard<std::mutex> g(st_->m);
            broadcast(Kind::Buttons, encodeKeyboard(cfg_.clock(), page, usage, down));
        });
    }

    Stats stats() const override {
        std::lock_guard<std::mutex> g(st_->m);
        return st_->stats;
    }

    std::shared_ptr<State> state() const { return st_; }

private:
    void run(std::function<void()> fn) {
        if (cfg_.post) cfg_.post(std::move(fn));
        else fn();
    }
    void broadcast(Kind k, const std::vector<uint8_t>& ev) {
        bool any = false;
        for (Client* c : st_->clients)
            if (c->kind() == k) any |= c->deliver(ev);
        if (!any) st_->stats.noClient++;
        if (st_->trace) fprintf(stderr, "[hid] %s event %zu bytes%s\n", k == Kind::Touch ? "touch" : "button",
                                ev.size(), any ? "" : " (no open client)");
    }

    Config cfg_;
    std::shared_ptr<State> st_;
    bool touching_ = false;
};

std::shared_ptr<State> stateOf(const std::shared_ptr<Hid>& h) {
    return static_cast<HidImpl*>(h.get())->state();
}

}  // namespace

std::shared_ptr<Hid> Hid::create(Config cfg) { return std::make_shared<HidImpl>(std::move(cfg)); }

std::unique_ptr<kern::iokit::UserClient> makeTouchscreenClient(const std::shared_ptr<Hid>& h) {
    return std::make_unique<Client>(stateOf(h), Kind::Touch);
}
std::unique_ptr<kern::iokit::UserClient> makeButtonsClient(const std::shared_ptr<Hid>& h) {
    return std::make_unique<Client>(stateOf(h), Kind::Buttons);
}

}  // namespace hid
