// Display user clients for ios-user: AppleCLCD (IOMobileFramebuffer) and IOCoreSurfaceRoot (IOSurface).
// Contracts: gfx/CONTRACTS.md. Hook-up: gfx/README.md.
#pragma once
#include <atomic>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

#include "../kern/iokit/user_client.h"

namespace gfx {

using kern::iokit::UserClient;
using kern::iokit::UserClientHost;

constexpr int kIOReturnSuccess = 0;
constexpr int kIOReturnError = (int)0xe00002bc;
constexpr int kIOReturnNoMemory = (int)0xe00002bd;
constexpr int kIOReturnBadArgument = (int)0xe00002c2;
constexpr int kIOReturnUnsupported = (int)0xe00002c7;
constexpr int kIOReturnNoSpace = (int)0xe00002cd;
constexpr int kIOReturnNotFound = (int)0xe00002f0;

constexpr uint32_t kScreenW = 640, kScreenH = 960;   // defaults (iPhone 4); the run uses Config width/height
constexpr uint32_t kFmtBGRA = 0x42475241;  // 'BGRA': bytes B,G,R,A in memory
constexpr uint32_t kInfoSize = 0x4bc;       // IOSurface client info block

// One IOSurface. Its pixels live in guest memory of the task that created/wrapped it (`owner`).
struct Surface {
    uint32_t id = 0;
    uint32_t width = 0, height = 0, bytesPerRow = 0, offset = 0, pixelFormat = 0, allocSize = 0;
    uint16_t bytesPerElement = 0;
    uint8_t elemW = 1, elemH = 1;
    bool global = false, wrapped = false, tiled = false;
    // Shared backing (main build: UserClientHost::map_shared exists, surface not wrapped): pixels
    // plus one 16K page for the state block live in host memory, mapped into every task that
    // creates or looks the surface up. `maps` = guest address of that mapping per connection.
    std::shared_ptr<uint8_t> hostMem;  // munmap on last reference
    uint32_t hostSize = 0, stateOff = 0;
    std::map<UserClientHost*, uint32_t> maps;
    // Private backing (wrapped surfaces, standalone test): pixels in one task's guest memory.
    UserClientHost* owner = nullptr;  // whose address space holds the pixels
    uint32_t address = 0;             // guest address in owner (0 = not yet backed)
    uint32_t statePtr = 0;            // guest address of the shared state block in owner
    uint32_t seed = 1, useCount = 0, refs = 1;
    std::map<std::string, std::string> values;  // IOSurfaceSetValue: key -> serialized XML value
};

// Latest composed frame: width x height, 32-bit 0xAARRGGBB words (memory order B,G,R,A).
using PresentFn = std::function<void(const uint32_t* pixels, uint32_t width, uint32_t height)>;
// Guest clock for vsync timestamps: returns {now in guest mach ticks, ticks per second}.
using ClockFn = std::function<std::pair<uint64_t, uint64_t>()>;

struct Config {
    PresentFn present;      // called on the thread that issued SwapEnd
    ClockFn clock;          // default: host mach_absolute_time with the host timebase
    double vsyncHz = 60.0;
    uint32_t width = kScreenW, height = kScreenH;   // framebuffer size (device profile)
    bool trace = false;     // log every selector to stderr
};

// State shared by every display client in the process (all tasks): the surface table, the screen.
class Gfx {
public:
    explicit Gfx(Config cfg);
    ~Gfx();
    Config cfg;

    // Surfaces.
    std::mutex mu;
    std::map<uint32_t, std::shared_ptr<Surface>> surfaces;
    uint32_t nextId = 2;  // 1 is the framebuffer's default layer surface
    std::shared_ptr<Surface> find(uint32_t id);
    // Make sure `s` has backing memory and a state block reachable from `host`. Returns false if
    // the surface lives in another task (cross-task sharing needs a host-mapping helper, see README).
    bool ensureMapped(Surface& s, UserClientHost* host);
    // Fill the 0x4bc client info block for `s` as seen from `host` (addresses in its task).
    void fillInfo(const Surface& s, UserClientHost* host, uint8_t* out);
    void writeState(Surface& s);  // push seed/use count into the guest state block

    // Apply the swap block (CONTRACTS.md "Swap block") to the persistent layer state, compose, present.
    void composeAndPresent(const uint8_t* swap140);
    // A connection's UserClientHost is going away: forget surfaces/state blocks that live in it.
    void dropHost(UserClientHost* host);
    std::mutex screenMu;           // guards screen and serialises present()
    std::vector<uint32_t> screen;  // last composed frame
    std::atomic<uint64_t> frames{0};

    std::pair<uint64_t, uint64_t> now();

private:
    struct Layer { uint32_t id = 0; int32_t src[4] = {}, dst[4] = {}; };
    Layer layers[3];                 // scanout state, persists across swaps (guarded by screenMu)
    uint32_t bgColor = 0xff000000u;
    std::map<UserClientHost*, std::pair<uint32_t, uint32_t>> statePages;  // host -> {page, next slot}
    uint32_t allocState(UserClientHost* host);
};

std::unique_ptr<UserClient> makeClcdClient(std::shared_ptr<Gfx> g);
std::unique_ptr<UserClient> makeCoreSurfaceClient(std::shared_ptr<Gfx> g);

// Register both factories with the iokit server (gfx/register.cpp; not built into the standalone test).
void registerUserClients(std::shared_ptr<Gfx> g);

}  // namespace gfx
