// Profile tables and selection (profile/profile.h, profile/README.md).
#include "profile/profile.h"

#include <sys/mount.h>

#include <cstring>
#include <fstream>
#include <iterator>
#include <string>

#include "kern/kernel.h"

namespace profile {

// ---- devices ----------------------------------------------------------------------------------
static const Device kDevices[] = {
    // iPhone 4 (GSM), 16 GB black. 640x960 retina, 512 MB, A4.
    {"n90ap", "N90AP", "iPhone3,1", "N90AP", "N90DEV", "MC603", "B", "s5l8930x", "RELEASE_ARM_S5L8930X",
     640, 960, 512, 524288, "AppleD1815PMUPowerSource", 1420, nullptr},
    // iPhone 3GS, 16 GB black. 320x480, 256 MB, S5L8920 (Cortex-A8), PMU D1755.
    {"n88ap", "N88AP", "iPhone2,1", "N88AP", "N88DEV", "MC131", "B", "s5l8920x", "RELEASE_ARM_S5L8920X",
     320, 480, 256, 262144, "AppleD1755PMUPowerSource", 1219, "AppleM2CLCD"},
};

// ---- OS builds (newest last) ------------------------------------------------------------------
static const Os kOses[] = {
    // iOS 3.1.3 (xnu-1357). Same syscall numbers as the iOS 4 table for everything it calls so far;
    // threads come from Mach thread_create_running, not bsdthread_create; no libdispatch.
    {"ios3.1.3", "7E18", "3.1.3", "10.0.0d3", 199506, "xnu-1357.5.30~6", &kern::ios3_table,
     2, 1, 1, true, false, 0},
    // iOS 4.2.1 (xnu-1504): the first target; every value here is what the code had hard-coded.
    {"ios4.2.1", "8C148", "4.2.1", "10.4.0", 199506, "xnu-1504.58.28~3", &kern::ios4_table,
     2, 1, 1, true, true, 108037ull * 8192},
};

static Profile g_cur;

std::string Profile::name() const {
    return std::string(os ? os->id : "?") + ":" + (dev ? dev->id : "?");
}

const Profile& current() {
    if (!g_cur.os) {   // nothing selected (unit tests): iOS 4.2.1 on the iPhone 4
        g_cur.os = &kOses[sizeof kOses / sizeof kOses[0] - 1];
        g_cur.dev = &kDevices[0];
        g_cur.root_disk_bytes = g_cur.os->root_disk_bytes;
    }
    return g_cur;
}

static std::string read_file(const std::string& p) {
    std::ifstream f(p, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(f), {});
}

// <key>K</key> <string>V</string> in an XML plist.
static std::string plist_string(const std::string& xml, const std::string& key) {
    size_t k = xml.find("<key>" + key + "</key>");
    if (k == std::string::npos) return "";
    size_t s = xml.find("<string>", k);
    size_t e = xml.find("</string>", s);
    if (s == std::string::npos || e == std::string::npos) return "";
    return xml.substr(s + 8, e - s - 8);
}

// Root node property of a flat DeviceTree: {nprops, nchildren, {name[32], len, data}...}.
static std::string dt_root_prop(const std::string& buf, const char* want) {
    size_t pos = 0;
    auto u32 = [&]() -> uint32_t { uint32_t v = 0; if (pos + 4 <= buf.size()) memcpy(&v, buf.data() + pos, 4); pos += 4; return v; };
    uint32_t np = u32();
    u32();
    for (uint32_t i = 0; i < np && pos + 36 <= buf.size(); i++) {
        std::string name(buf.data() + pos, strnlen(buf.data() + pos, 32));
        pos += 32;
        uint32_t len = u32() & 0x7fffffff;
        if (pos + len > buf.size()) break;
        if (name == want) return std::string(buf.data() + pos, strnlen(buf.data() + pos, len));
        pos += (len + 3) & ~3u;
    }
    return "";
}

static const Os* find_os(const std::string& s) {
    for (auto& o : kOses)
        if (s == o.id || s == o.build || s == o.version) return &o;
    return nullptr;
}
static const Device* find_dev(const std::string& s) {
    for (auto& d : kDevices)
        if (strcasecmp(s.c_str(), d.id) == 0 || strcasecmp(s.c_str(), d.compatible) == 0 || s == d.hw_machine) return &d;
    return nullptr;
}

bool select(const std::string& spec, const std::string& root, const std::string& devicetree) {
    std::string os_s = spec, dev_s;
    if (size_t c = spec.find(':'); c != std::string::npos) { os_s = spec.substr(0, c); dev_s = spec.substr(c + 1); }
    const Os* o = nullptr;
    const Device* d = nullptr;
    if (!os_s.empty() && !(o = find_os(os_s))) { fprintf(stderr, "ios-user: unknown OS profile \"%s\"\n", os_s.c_str()); list(stderr); return false; }
    if (!dev_s.empty() && !(d = find_dev(dev_s))) { fprintf(stderr, "ios-user: unknown device profile \"%s\"\n", dev_s.c_str()); list(stderr); return false; }
    std::string build, compat;
    if (!o) {
        std::string xml = read_file(root + "/System/Library/CoreServices/SystemVersion.plist");
        build = plist_string(xml, "ProductBuildVersion");
        o = find_os(build);
        if (!o) {
            o = &kOses[sizeof kOses / sizeof kOses[0] - 1];
            fprintf(stderr, "ios-user: rootfs build \"%s\" (%s) has no OS profile; using %s\n", build.c_str(),
                    plist_string(xml, "ProductVersion").c_str(), o->id);
        }
    }
    if (!d) {
        if (!devicetree.empty()) compat = dt_root_prop(read_file(devicetree), "compatible");
        d = find_dev(compat);
        if (!d) {
            // No DeviceTree (or an unknown board): the device the OS row was first brought up on.
            d = !strcmp(o->build, "7E18") ? &kDevices[1] : &kDevices[0];
            if (!compat.empty()) fprintf(stderr, "ios-user: DeviceTree \"%s\" has no device profile; using %s\n", compat.c_str(), d->id);
        }
    }
    g_cur.os = o;
    g_cur.dev = d;
    g_cur.root_disk_bytes = o->root_disk_bytes;
    if (!g_cur.root_disk_bytes) {
        struct statfs sf;
        if (statfs(root.c_str(), &sf) == 0) g_cur.root_disk_bytes = (uint64_t)sf.f_blocks * sf.f_bsize;
        if (!g_cur.root_disk_bytes) g_cur.root_disk_bytes = 512ull << 20;
    }
    fprintf(stderr, "ios-user: profile %s (iOS %s %s, %s %s, %ux%u)\n", g_cur.name().c_str(), o->version, o->build, d->hw_machine,
            d->compatible, d->screen_w, d->screen_h);
    return true;
}

void list(FILE* f) {
    fprintf(f, "OS profiles:");
    for (auto& o : kOses) fprintf(f, " %s (%s)", o.id, o.build);
    fprintf(f, "\ndevice profiles:");
    for (auto& d : kDevices) fprintf(f, " %s (%s)", d.id, d.hw_machine);
    fprintf(f, "\n");
}

}  // namespace profile
