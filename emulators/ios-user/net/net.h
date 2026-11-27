// Guest networking: a fake Wi-Fi interface (en0) over host socket pass-through.
//
// Guest AF_INET/AF_INET6 sockets are host sockets (kern/bsd_net.cpp), so the host does the real
// routing and there is no packet-level NAT. What the guest sees of the network is synthesized here:
// - the interface list (sysctl NET_RT_IFLIST: lo0 + en0 192.168.2.2/24) and routing table
//   (NET_RT_DUMP: default via 192.168.2.1 on en0);
// - PF_ROUTE sockets (RTM_GET answered from that table, RTM_ADD/DELETE echoed as done) and
//   PF_SYSTEM kernel-event sockets (no events), both backed by host AF_UNIX socketpairs so the
//   existing select/poll/kqueue paths see them as ordinary host fds;
// - SIOCGIF* / SIOCSIF* / kernel-event / Apple80211 ioctls;
// - IOKit entries for the Wi-Fi controller and interface (AppleBCMWLANCore -> en0);
// - a Manual IPv4 + DNS Wi-Fi service in the overlay's SystemConfiguration preferences.
// `--net off` keeps the old view (lo0 only, nothing emulated).
#pragma once
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace kern {
class Kernel;
struct Ret;
struct HostFile;
}

namespace net {

struct Config {
    bool enabled = true;
    uint32_t addr = 0xc0a80202;     // 192.168.2.2 (host order)
    uint32_t mask = 0xffffff00;
    uint32_t router = 0xc0a80201;   // 192.168.2.1
    std::vector<std::string> dns;   // filled from the host's resolv.conf when empty
    std::string ssid = "ios-user";
    bool trace = false;
};
Config& config();
inline bool enabled() { return config().enabled; }

// net/prefs.cpp: Wi-Fi service in <overlay>/private/var/preferences/SystemConfiguration/preferences.plist
// unless it already has NetworkServices.
void seed_preferences(const std::string& overlay);

// main.cpp: before Registry::load_device_tree. Seeds the overlay and publishes the IOKit entries.
void setup(const std::string& overlay, const std::string& root, bool trace);

// sysctl CTL_NET.PF_ROUTE.0.af.{NET_RT_DUMP=1, NET_RT_FLAGS=2, NET_RT_IFLIST=3}.arg
std::vector<uint8_t> route_sysctl(int af, int op, int arg);

// socket(): PF_ROUTE and PF_SYSTEM are emulated. Returns true (and sets r) when handled.
bool socket_hook(kern::Kernel& k, int domain, int type, int proto, kern::Ret& r);
// write()/sendto() on an emulated socket: answered synchronously. Returns true when handled.
bool write_hook(kern::Kernel& k, uint32_t gfd, uint32_t buf, uint32_t len, kern::Ret& r);
// open("/dev/bpfN"): emulated bpf on en0 (ARP only). Returns true when handled.
bool open_hook(kern::Kernel& k, const std::string& path, int flags, kern::Ret& r);
// Queue a kernel event on every PF_SYSTEM socket whose SIOCSKEVFILT filter matches.
void post_kev(uint32_t vendor, uint32_t cls, uint32_t subcls, uint32_t code, const void* data, size_t n);
// ioctl on any fd: interface / kernel-event / 802.11 requests. Returns true when handled.
bool ioctl_hook(kern::Kernel& k, kern::HostFile& f, uint32_t req, uint32_t arg, kern::Ret& r);

// Address rewrites between the guest's view (192.168.2.2) and the host's.
void rewrite_bind(void* sockaddr, unsigned len);       // guest en0 address -> INADDR_ANY
void rewrite_connect(void* sockaddr, unsigned len);    // guest en0 address -> 127.0.0.1
void rewrite_local(void* sockaddr, unsigned len);      // host local address -> guest en0 address

}  // namespace net
