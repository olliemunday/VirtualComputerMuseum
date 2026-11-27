// Serialized IOHIDEvent writer (format: CONTRACTS.md section 5).
#include <cmath>
#include <cstring>

#include "hid.h"

namespace hid {
namespace {

constexpr uint32_t kTypeKeyboard = 3, kTypeDigitizer = 11;
constexpr uint32_t kKeyboardSize = 0x1c, kDigitizerSize = 0x5c, kHeaderSize = 0x18;
constexpr uint32_t kOptAbsolute = 0x1, kOptRange = 0x10000, kOptTouch = 0x20000;
constexpr uint32_t kTransducerFinger = 0x22, kTransducerHand = 0x23;
constexpr uint32_t kOrientationQuality = 2;

void put32(uint8_t* p, uint32_t v) { memcpy(p, &v, 4); }
void put16(uint8_t* p, uint16_t v) { memcpy(p, &v, 2); }
void put64(uint8_t* p, uint64_t v) { memcpy(p, &v, 8); }
int32_t fixed(float v) { return (int32_t)lroundf(v * 65536.0f); }

void header(std::vector<uint8_t>& out, uint64_t ts, uint32_t count) {
    out.assign(kHeaderSize, 0);
    put64(&out[0x00], ts);
    put64(&out[0x08], 0);  // senderID (IOHIDEventCreateWithData ignores it)
    put32(&out[0x10], 0);  // event flags
    put32(&out[0x14], count);
}

uint8_t* base(std::vector<uint8_t>& out, uint32_t size, uint32_t type, uint64_t ts, uint32_t options) {
    size_t off = out.size();
    out.resize(off + size, 0);
    uint8_t* p = &out[off];
    put32(p + 0x00, size);
    put32(p + 0x04, type);
    put64(p + 0x08, ts);
    put32(p + 0x10, options);
    return p;
}

void digitizer(std::vector<uint8_t>& out, uint64_t ts, uint32_t transducer, uint32_t index, uint32_t identity,
               uint32_t mask, uint32_t childMask, bool touching, float x, float y) {
    uint32_t opts = kOptAbsolute | (touching ? kOptRange | kOptTouch : 0);
    uint8_t* p = base(out, kDigitizerSize, kTypeDigitizer, ts, opts);
    put32(p + 0x14, (uint32_t)fixed(x));
    put32(p + 0x18, (uint32_t)fixed(y));
    put32(p + 0x1c, 0);  // z
    put32(p + 0x20, index);
    put32(p + 0x24, transducer);
    put32(p + 0x28, identity);
    put32(p + 0x2c, mask);
    put32(p + 0x30, childMask);
    put32(p + 0x34, 0);                                     // buttonMask
    put32(p + 0x38, (uint32_t)fixed(touching ? 1.0f : 0));  // pressure
    put32(p + 0x3c, 0);                                     // auxPressure
    put32(p + 0x40, 0);                                     // twist
    put32(p + 0x44, kOrientationQuality);
    put32(p + 0x48, (uint32_t)fixed(1.0f));                  // quality
    put32(p + 0x4c, (uint32_t)fixed(1.0f));                  // density
    put32(p + 0x50, 0);                                      // irregularity
    put32(p + 0x54, (uint32_t)fixed(touching ? 5.0f : 0));   // majorRadius
    put32(p + 0x58, (uint32_t)fixed(touching ? 5.0f : 0));   // minorRadius
}

}  // namespace

std::vector<uint8_t> encodeDigitizer(uint64_t ts, uint32_t parentMask, bool parentTouch,
                                     const std::vector<Finger>& fingers) {
    std::vector<uint8_t> out;
    header(out, ts, 1 + (uint32_t)fingers.size());
    uint32_t childMask = 0;
    for (auto& f : fingers) childMask |= f.eventMask;
    float px = fingers.empty() ? 0 : fingers[0].x, py = fingers.empty() ? 0 : fingers[0].y;
    digitizer(out, ts, kTransducerHand, 0, 0, parentMask, childMask, parentTouch, px, py);
    for (auto& f : fingers)
        digitizer(out, ts, kTransducerFinger, f.index, f.identity, f.eventMask, 0, f.touching, f.x, f.y);
    return out;
}

std::vector<uint8_t> encodeKeyboard(uint64_t ts, uint16_t usagePage, uint16_t usage, bool down) {
    std::vector<uint8_t> out;
    header(out, ts, 1);
    uint8_t* p = base(out, kKeyboardSize, kTypeKeyboard, ts, kOptAbsolute);
    put16(p + 0x14, usagePage);
    put16(p + 0x16, usage);
    put32(p + 0x18, down ? 1 : 0);
    return out;
}

void buttonUsage(Button b, uint16_t* page, uint16_t* usage) {
    *page = 0x0C;  // consumer
    switch (b) {
        case Button::Home: *usage = 0x40; break;        // Menu
        case Button::Power: *usage = 0x30; break;       // Power (lock)
        case Button::VolumeUp: *usage = 0xE9; break;
        case Button::VolumeDown: *usage = 0xEA; break;
    }
}

}  // namespace hid
