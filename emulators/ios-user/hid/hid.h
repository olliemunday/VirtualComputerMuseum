// Touch + hardware buttons for iOS 4.2.1 SpringBoard (see CONTRACTS.md).
// Two fake IOHIDEventService user clients share an IODataQueue with the guest; the host injects events
// with Hid::touch / Hid::button. Standalone: depends only on kern/iokit/user_client.h (header only).
#pragma once
#include <cstdint>
#include <functional>
#include <memory>
#include <vector>

#include "kern/iokit/user_client.h"

namespace hid {

// Service class names our factories are registered under (see README for the registry entries).
constexpr const char* kTouchscreenClass = "CMHIDTouchscreen";
constexpr const char* kButtonsClass = "CMHIDButtons";

enum class Phase { Began, Moved, Ended };
enum class Button { Home, Power, VolumeUp, VolumeDown };

// ---- wire formats (event.cpp) -----------------------------------------------------------------
constexpr uint32_t kQueueDataSize = 0x1000;  // IODataQueue data area; mapping = 12 + this = 0x100c
constexpr uint32_t kQueueHeaderSize = 12;

struct Finger {
    float x = 0, y = 0;    // normalized 0..1
    uint32_t identity = 2; // path id; SpringBoard ignores > 5
    uint32_t index = 2;
    bool touching = false; // touch + range bits
    uint32_t eventMask = 0;
};
// Serialized IOHIDEvent (IOHIDEventCreateWithData input): header + parent hand + finger children.
std::vector<uint8_t> encodeDigitizer(uint64_t timestamp, uint32_t parentMask, bool parentTouch,
                                     const std::vector<Finger>& fingers);
std::vector<uint8_t> encodeKeyboard(uint64_t timestamp, uint16_t usagePage, uint16_t usage, bool down);
void buttonUsage(Button b, uint16_t* page, uint16_t* usage);

// ---- IODataQueue writer (queue.cpp) -----------------------------------------------------------
// Mirrors xnu IODataQueue::enqueue on guest memory at `base` (header + data). Returns false when full.
// *wasEmpty tells the caller to send the data-available notification.
bool queueEnqueue(kern::iokit::UserClientHost& host, uint32_t base, const void* data, uint32_t size,
                  bool* wasEmpty);

// ---- services ---------------------------------------------------------------------------------
struct Config {
    std::function<uint64_t()> clock;  // guest mach_absolute_time; default: host mach_absolute_time
    int width = 640, height = 960;    // pixel space of touch() coordinates
    // Optional executor: when set, injections run inside post() (e.g. on the emulator thread) instead
    // of on the caller's thread. Guest memory is written from wherever the injection runs.
    std::function<void(std::function<void()>)> post;
    bool trace = false;
};

struct Stats {
    uint64_t enqueued = 0, dropped = 0, notified = 0, noClient = 0;
};

class Hid : public std::enable_shared_from_this<Hid> {
public:
    static std::shared_ptr<Hid> create(Config cfg);
    virtual ~Hid() = default;
    // Pixel coordinates (0..width-1, 0..height-1), as host::Display delivers them. Thread safe.
    virtual void touch(Phase phase, int x, int y) = 0;
    virtual void touchNormalized(Phase phase, float x, float y) = 0;
    virtual void button(Button which, bool down) = 0;
    virtual Stats stats() const = 0;
};

// One user client per IOServiceOpen on the matching service.
std::unique_ptr<kern::iokit::UserClient> makeTouchscreenClient(const std::shared_ptr<Hid>& h);
std::unique_ptr<kern::iokit::UserClient> makeButtonsClient(const std::shared_ptr<Hid>& h);

// Main build only (register.cpp, needs kern/iokit/registry.cpp): register both factories.
void registerUserClients(std::shared_ptr<Hid> h);

}  // namespace hid
