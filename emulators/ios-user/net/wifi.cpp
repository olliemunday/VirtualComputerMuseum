// Fake 802.11 driver (see wifi.h). The interface is powered on and associated with one open network
// (config().ssid, channel 6, -45 dBm) from boot, as after a configd restart on a device: WiFiManager
// adopts the current association instead of scanning.
//
// apple80211req (ILP32): {char ifname[16]; int type; int val; uint32 len; void* data} = 32 bytes.
// GET results go to `data` (up to len, len updated) and/or `val`. Struct layouts are the
// version-prefixed apple80211_*_data records of IO80211Family (all fields 32-bit).
#include "net/wifi.h"

#include <atomic>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

#include "kern/iokit/user_client.h"
#include "kern/kernel.h"
#include "net/net.h"

namespace net::wifi {

namespace {

const uint8_t kBssid[6] = {0x00, 0x26, 0x08, 0x5a, 0x10, 0xfe};

struct WlanClient : kern::iokit::UserClient {
    int externalMethod(uint32_t sel, const uint64_t*, uint32_t nin, const void*, size_t sin, uint64_t*, uint32_t* nout, void*,
                       size_t* sout) override {
        if (config().trace) fprintf(stderr, "[wifi] AppleBCMWLANCore externalMethod(selector %u, %u scalars, %zu struct bytes) -> ok\n", sel, nin, sin);
        if (nout) *nout = 0;
        if (sout) *sout = 0;
        return kern::iokit::kIOReturnSuccess;
    }
};

const char* type_name(int t) {
    static const char* n[] = {"?", "SSID", "AUTH_TYPE", "CIPHER_KEY", "CHANNEL", "POWERSAVE", "PROTMODE", "TXPOWER", "RATE", "BSSID",
                              "SCAN_REQ", "SCAN_RESULT", "CARD_CAPABILITIES", "STATE", "PHY_MODE", "OP_MODE", "RSSI", "NOISE",
                              "INT_MIT", "POWER", "ASSOCIATE", "ASSOCIATE_RESULT", "DISASSOCIATE", "STATUS_DEV_NAME", "IBSS_MODE",
                              "HOST_AP_MODE", "AP_MODE", "SUPPORTED_CHANNELS", "LOCALE", "DEAUTH", "COUNTERMEASURES",
                              "FRAG_THRESHOLD", "RATE_SET", "SHORT_SLOT", "MULTICAST_RATE", "SHORT_RETRY_LIMIT",
                              "LONG_RETRY_LIMIT", "TX_ANTENNA", "RX_ANTENNA", "ANTENNA_DIVERSITY", "ROM", "DTIM_INT",
                              "STATION_LIST", "DRIVER_VERSION", "HARDWARE_VERSION", "RAND", "RSN_IE", "BACKGROUND_SCAN",
                              "AP_IE_LIST", "STATS", "ASSOCIATION_STATUS", "COUNTRY_CODE"};
    return t >= 0 && t < (int)(sizeof n / sizeof *n) ? n[t] : "?";
}

uint32_t be32(const uint8_t* p) { return (uint32_t)p[0] << 24 | p[1] << 16 | p[2] << 8 | p[3]; }

// Entitlements blob (magic 0xfade7171, big endian, header included) of a Mach-O file, or empty.
std::vector<uint8_t> entitlements_of(const std::string& host_path) {
    std::vector<uint8_t> none;
    FILE* f = fopen(host_path.c_str(), "rb");
    if (!f) return none;
    auto rd = [&](long off, void* dst, size_t n) { return fseek(f, off, SEEK_SET) == 0 && fread(dst, 1, n, f) == n; };
    uint8_t h[32];
    long base = 0;
    if (!rd(0, h, 8)) { fclose(f); return none; }
    if (be32(h) == 0xcafebabe) {   // fat: the armv7 slice (else the first ARM one)
        uint32_t n = be32(h + 4);
        long pick = -1;
        for (uint32_t i = 0; i < n && i < 16; i++) {
            uint8_t fa[20];
            if (!rd(8 + 20 * i, fa, 20)) break;
            if (be32(fa) == 12 && (pick < 0 || be32(fa + 4) == 9)) pick = be32(fa + 8);
        }
        if (pick < 0) { fclose(f); return none; }
        base = pick;
    }
    uint32_t mh[7];
    if (!rd(base, mh, 28) || mh[0] != 0xfeedface) { fclose(f); return none; }
    long off = base + 28;
    for (uint32_t i = 0; i < mh[4]; i++) {
        uint32_t lc[4];
        if (!rd(off, lc, 16)) break;
        if (lc[0] == 0x1d /* LC_CODE_SIGNATURE */) {
            std::vector<uint8_t> sig(lc[3]);
            if (lc[3] < 12 || lc[3] > (1u << 24) || !rd(base + lc[2], sig.data(), sig.size()) || be32(sig.data()) != 0xfade0cc0) break;
            uint32_t count = be32(sig.data() + 8);
            for (uint32_t j = 0; j < count && 12 + 8 * j + 8 <= sig.size(); j++) {
                uint32_t type = be32(sig.data() + 12 + 8 * j), bo = be32(sig.data() + 16 + 8 * j);
                if (type != 5 || bo + 8 > sig.size() || be32(sig.data() + bo) != 0xfade7171) continue;
                uint32_t bl = be32(sig.data() + bo + 4);
                if (bo + bl > sig.size()) break;
                fclose(f);
                return std::vector<uint8_t>(sig.begin() + bo, sig.begin() + bo + bl);
            }
            break;
        }
        off += lc[1];
    }
    fclose(f);
    return none;
}

kern::Kernel* g_k = nullptr;
std::atomic<int> g_scan_next{0};

// The entitlements dictionary as IOKit XML (<dict>...</dict>, what IOCFUnserialize reads), or "".
std::string entitlements_xml(const std::string& exe) {
    if (!g_k || exe.empty()) return "";
    std::vector<uint8_t> blob = entitlements_of(g_k->vfs.resolve(exe, "/"));
    if (blob.size() <= 8) return "";
    std::string x((const char*)blob.data() + 8, blob.size() - 8);
    size_t a = x.find("<dict>"), b = x.rfind("</dict>");
    if (a == std::string::npos || b == std::string::npos || b < a) return "";
    return x.substr(a, b + 7 - a);
}

// AppleMobileFileIntegrity: Security's SecTaskLoadEntitlements opens it and calls selector 1 with
// the client's audit token (32 bytes, pid at word 5); the reply is the entitlements as IOKit XML.
// WiFiManager (com.apple.wifi.manager-access) and others check clients this way.
struct AmfiClient : kern::iokit::UserClient {
    int externalMethod(uint32_t sel, const uint64_t*, uint32_t, const void* in, size_t insz, uint64_t*, uint32_t* nout, void* out,
                       size_t* outsz) override {
        if (nout) *nout = 0;
        if (sel != 1 || insz < 32 || !out || !outsz) {
            if (outsz) *outsz = 0;
            return kern::iokit::kIOReturnSuccess;
        }
        uint32_t pid;
        memcpy(&pid, (const uint8_t*)in + 20, 4);
        std::string exe;
        if (g_k)
            if (kern::Task* t = g_k->find_task((int)pid)) exe = t->exe;   // externalMethod runs with Ipc::mu held
        std::string x = entitlements_xml(exe);
        if (config().trace) fprintf(stderr, "[wifi] AMFI entitlements(pid %u %s) -> %zu bytes\n", pid, exe.c_str(), x.size());
        if (x.empty() || x.size() + 1 > *outsz) { *outsz = 0; return kern::iokit::kIOReturnSuccess; }
        memcpy(out, x.c_str(), x.size() + 1);
        *outsz = x.size() + 1;
        return kern::iokit::kIOReturnSuccess;
    }
};

}  // namespace

void attach(kern::Kernel& k) { g_k = &k; }

kern::Ret csops_entitlements(kern::Kernel& k, const uint32_t* a) {
    int pid = (int)a[0];
    std::string exe;
    if (pid == 0 || pid == k.task().pid) exe = k.task().exe;
    else {
        std::lock_guard<std::mutex> g(k.ipc.mu);
        if (kern::Task* t = k.find_task(pid)) exe = t->exe;
        else return kern::Ret::fail(ESRCH);
    }
    std::vector<uint8_t> blob = entitlements_of(k.vfs.resolve(exe, "/"));
    uint8_t fake[8] = {0xfa, 0xde, 0x71, 0x71, 0, 0, 0, 8};
    if (blob.empty()) blob.assign(fake, fake + 8);
    uint32_t usize = a[3];
    if (config().trace) fprintf(stderr, "[wifi] csops(%d %s, ENTITLEMENTS_BLOB, %u) -> %zu bytes\n", pid, exe.c_str(), usize, blob.size());
    if (usize < 8) return kern::Ret::fail(ERANGE);
    if (blob.size() > usize) { k.mem().write(a[2], blob.data(), 8); return kern::Ret::fail(ERANGE); }
    k.mem().write(a[2], blob.data(), blob.size());
    return kern::Ret::ok(0);
}

void register_iokit() {
    kern::iokit::register_user_client("AppleBCMWLANCore", [](const std::string&, uint32_t) { return std::make_unique<WlanClient>(); });
    kern::iokit::register_service("AppleMobileFileIntegrity", {"AppleMobileFileIntegrity"}, "<dict></dict>");
    kern::iokit::register_user_client("AppleMobileFileIntegrity", [](const std::string&, uint32_t) { return std::make_unique<AmfiClient>(); });
}

kern::Ret ioctl80211(kern::Kernel& k, const char* ifname, bool get, uint32_t a) {
    int32_t type = (int32_t)k.mem().r32(a + 16), val = (int32_t)k.mem().r32(a + 20);
    uint32_t len = k.mem().r32(a + 24), data = k.mem().r32(a + 28);
    if (strncmp(ifname, "en0", 16) != 0) return kern::Ret::fail(ENXIO);
    const std::string& ssid = config().ssid;
    if (!get) {   // SET: power, scan, associate, ... all accepted
        if (config().trace) fprintf(stderr, "[wifi] %d SET %s (%d) val %d len %u\n", k.task().pid, type_name(type), type, val, len);
        if (type == 10) {   // SCAN_REQ: results are ready at once; APPLE80211_M_SCAN_DONE (10) on KEV_IEEE80211_CLASS (6) / subclass 1
            g_scan_next = 0;
            uint8_t ev[16] = {'e', 'n', '0'};   // interface name
            post_kev(1, 6, 1, 10, ev, sizeof ev);
        }
        return kern::Ret::ok(0);
    }
    // 201: the associated network as one apple80211_scan_result (Apple80211CopyCurrentNetwork).
    if (type == 201) g_scan_next = 0;
    if (type == 11 || type == 201) {   // SCAN_RESULT: one apple80211_scan_result (140 bytes; ie_len/ie_data at 134/136 left 0) per call,
                        // then EIO ends the list (Apple80211 treats any other errno as a failed scan)
        if (type == 11 && g_scan_next++ > 0) {
            if (config().trace) fprintf(stderr, "[wifi] %d GET SCAN_RESULT len %u -> end\n", k.task().pid, len);
            return kern::Ret::fail(EIO);
        }
        uint8_t r[140] = {};
        auto put32 = [&](int o, uint32_t v) { memcpy(r + o, &v, 4); };
        auto put16 = [&](int o, int16_t v) { memcpy(r + o, &v, 2); };
        put32(0, 1);
        put32(4, 1); put32(8, 6); put32(12, 0x2 | 0x8);    // channel 6, 20 MHz, 2.4 GHz
        // iOS 4 layout (from Apple80211's parser): noise 16, rssi 18, beacon 20, cap 22, bssid 24,
        // rate count 30, rates[15] 32, ssid_len 92, ssid 93.
        put16(16, -92); put16(18, -45);                     // noise, rssi (dBm)
        put16(20, 100); put16(22, 0x1);                     // beacon interval, cap ESS (open)
        memcpy(r + 24, kBssid, 6);
        r[30] = 8;
        const uint32_t rates[8] = {1, 2, 5, 11, 6, 12, 24, 54};
        memcpy(r + 32, rates, sizeof rates);
        r[92] = (uint8_t)std::min<size_t>(ssid.size(), 32);
        memcpy(r + 93, ssid.data(), r[92]);
        if (data && len) {
            std::vector<uint8_t> buf(len, 0);
            memcpy(buf.data(), r, std::min<size_t>(len, sizeof r));
            k.mem().write(data, buf.data(), len);
        }
        if (config().trace) fprintf(stderr, "[wifi] %d GET %s len %u -> \"%s\"\n", k.task().pid, type == 11 ? "SCAN_RESULT" : "CURRENT_NETWORK", len, ssid.c_str());
        return kern::Ret::ok(0);
    }
    std::vector<uint32_t> w;       // a version-prefixed record, as 32-bit words
    bool raw = false;
    std::vector<uint8_t> bytes;    // raw data (SSID, BSSID)
    int32_t oval = 0;
    bool err = false;
    switch (type) {
    case 1: raw = true; bytes.assign(ssid.begin(), ssid.end()); break;                          // SSID
    case 2: w = {1, 1 /* OPEN */, 0 /* NONE */}; break;                                       // AUTH_TYPE
    case 4: w = {1, 1, 6, 0x2 | 0x8 /* 20 MHz, 2.4 GHz */}; break;                              // CHANNEL
    case 5: w = {1, 0}; break;                                                                // POWERSAVE
    case 7: w = {1, 0, 15}; break;                                                            // TXPOWER
    case 8: w = {1, 1, 54, 0, 0, 0}; break;                                                   // RATE
    case 9:                                                                                   // BSSID
        if (len == 6) { raw = true; bytes.assign(kBssid, kBssid + 6); }
        else { w = {1}; bytes.assign(kBssid, kBssid + 6); }
        break;
    case 12: w = {1}; break;                                                                  // CARD_CAPABILITIES
    case 13: oval = 4; w = {1, 4}; break;                                                     // STATE: RUN
    case 14: w = {1, 0x2 | 0x4 | 0x8 | 0x10, 0x8}; break;                                     // PHY_MODE: a/b/g/n, active g
    case 15: oval = 1; w = {1, 1}; break;                                                     // OP_MODE: STA
    case 16: w = {1, 1, (uint32_t)-45, 0, 0, 0, (uint32_t)-45, 0}; break;                     // RSSI (dBm)
    case 17: w = {1, 1, (uint32_t)-92, 0, 0, 0, (uint32_t)-92, 0}; break;                     // NOISE
    case 19: oval = 1; w = {1, 1, 1, 0, 0, 0}; break;                                         // POWER: on
    case 27: {                                                                                // SUPPORTED_CHANNELS
        w = {1, 11};
        for (uint32_t c = 1; c <= 11; c++) { w.push_back(1); w.push_back(c); w.push_back(0x2 | 0x8); }
        break;
    }
    case 28: oval = 1; w = {1, 1}; break;                                                     // LOCALE: FCC
    case 41: w = {1, 1}; break;                                                               // DTIM_INT
    case 43: case 44: {                                                                       // DRIVER / HARDWARE_VERSION
        const char* s = type == 43 ? "ios-user wlan 1.0" : "BCM4329";
        w = {1, (uint32_t)strlen(s)};
        bytes.assign(s, s + strlen(s) + 1);
        break;
    }
    case 50: oval = 0; w = {1, 0}; break;                                                     // ASSOCIATION_STATUS: success
    case 51: w = {1}; bytes = {'U', 'S', 0, 0}; break;                                        // COUNTRY_CODE
    case 10: case 20: err = true; break;                                                      // scan / associate requests: not gettable
    case 21: oval = 0; w = {1, 0}; break;                                                     // ASSOCIATE_RESULT: success
    default: w = {1}; break;
    }
    if (config().trace) fprintf(stderr, "[wifi] %d GET %s (%d) len %u -> %s\n", k.task().pid, type_name(type), type, len, err ? "EOPNOTSUPP" : "ok");
    if (err) return kern::Ret::fail(EOPNOTSUPP);
    std::vector<uint8_t> out;
    if (raw) out = bytes;
    else {
        out.resize(w.size() * 4);
        memcpy(out.data(), w.data(), out.size());
        out.insert(out.end(), bytes.begin(), bytes.end());
    }
    if (data && len) {
        std::vector<uint8_t> buf(len, 0);
        memcpy(buf.data(), out.data(), std::min<size_t>(len, out.size()));
        k.mem().write(data, buf.data(), len);
    }
    if (raw) k.mem().w32(a + 24, (uint32_t)std::min<size_t>(len ? len : out.size(), out.size()));
    k.mem().w32(a + 20, (uint32_t)oval);
    return kern::Ret::ok(0);
}

}  // namespace net::wifi
