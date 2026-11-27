// BSD process / memory / misc syscalls.
#include <sys/time.h>
#include <unistd.h>

#include <cerrno>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "kern/kernel.h"
#include "profile/profile.h"
#include "net/net.h"
#include "net/wifi.h"
#include "kern/stats.h"

namespace kern {
namespace {


Ret sys_exit(Kernel& k, const uint32_t* a) {
    fflush(stdout);
    if (k.trace) fprintf(stderr, "[bsd] %d exit(%d)\n", k.task().pid, (int)a[0]);
    k.stop((int)a[0]);
    return Ret::ok(0);
}
Ret sys_zero(Kernel&, const uint32_t*) { return Ret::ok(0); }  // getuid/geteuid/... = root, misc no-op successes
Ret sys_getrlimit(Kernel& k, const uint32_t* a) {
    uint64_t cur = ~0ull, max = ~0ull;
    switch (a[0] & 0xff) {
    case 3: cur = 1 << 20; max = 1 << 20; break;   // RLIMIT_STACK
    case 8: cur = 256; max = 10240; break;          // RLIMIT_NOFILE
    case 4: cur = 0; break;                         // RLIMIT_CORE
    }
    uint64_t v[2] = {cur, max};
    return k.mem().write(a[1], v, 16) ? Ret::ok(0) : Ret::fail(EFAULT);
}
Ret sys_gettimeofday(Kernel& k, const uint32_t* a) {
    // xnu (32-bit process): seconds in r0, microseconds in r1; libSystem's stub stores them.
    struct timeval tv;
    gettimeofday(&tv, nullptr);
    if (a[1]) { int32_t tz[2] = {0, 0}; k.mem().write(a[1], tz, 8); }
    return Ret::ok64((int64_t)(uint32_t)tv.tv_sec | ((int64_t)tv.tv_usec << 32));
}
Ret sys_mmap(Kernel& k, const uint32_t* a) {
    int64_t off = (int64_t)((uint64_t)a[5] | ((uint64_t)a[6] << 32));
    int err;
    uint32_t r = k.do_mmap(a[0], a[1], a[2], a[3], (int)a[4], off, err);
    if (k.trace) fprintf(stderr, "[mm] mmap(0x%x, 0x%x, prot %u, flags 0x%x, fd %d, off 0x%llx) = 0x%x\n", a[0], a[1], a[2], a[3], (int)a[4], (long long)off, r);
    return err ? Ret::fail(err) : Ret::ok(r);
}
Ret sys_munmap(Kernel& k, const uint32_t* a) {
    k.mem().unmap(a[0], a[1]);
    k.invalidate(k.task(), a[0], a[1]);
    return Ret::ok(0);
}
Ret sys_mprotect(Kernel& k, const uint32_t* a) {
    k.mem().protect(a[0], a[1], (uint8_t)(a[2] & 7));
    if (a[2] & 4) k.invalidate(k.task(), a[0], a[1]);
    return Ret::ok(0);
}
Ret sys_getdtablesize(Kernel&, const uint32_t*) { return Ret::ok(256); }
Ret sys_gethostuuid(Kernel& k, const uint32_t* a) {
    // gethostuuid(uuid_t, const struct timespec* wait): a fixed host UUID (PersistentConnection
    // asserts without one).
    static const uint8_t uuid[16] = {0x6d, 0x1c, 0x4e, 0x2a, 0x93, 0x5b, 0x4f, 0x10, 0x8a, 0x21, 0x0c, 0x3e, 0x5f, 0x7a, 0x90, 0x01};
    return k.mem().write(a[0], uuid, 16) ? Ret::ok(0) : Ret::fail(EFAULT);
}
Ret sys_umask(Kernel& k, const uint32_t* a) { uint32_t o = k.task().umask; k.task().umask = a[0] & 0777; return Ret::ok(o); }
Ret sys_csops(Kernel& k, const uint32_t* a) {
    if (a[1] == 7) return net::wifi::csops_entitlements(k, a);   // CS_OPS_ENTITLEMENTS_BLOB (net/wifi.cpp)
    if (a[1] == 0 && a[3] >= 4) k.mem().w32(a[2], 0x1 /* CS_VALID */);
    return Ret::ok(0);
}
Ret sys_shared_region_check_np(Kernel& k, const uint32_t* a) {
    if (!k.shared_cache_base) return Ret::fail(EINVAL);
    uint64_t b = k.shared_cache_base;
    return k.mem().write(a[0], &b, 8) ? Ret::ok(0) : Ret::fail(EFAULT);
}
Ret sys_shared_region_map_np(Kernel& k, const uint32_t* a) {
    // (fd, count, shared_file_mapping_np[]) {u64 address, u64 size, u64 file_offset, u32 max_prot, u32 init_prot}
    for (uint32_t i = 0; i < a[1]; i++) {
        uint64_t m[3];
        k.mem().read(a[2] + i * 32, m, 24);
        uint32_t ip = k.mem().r32(a[2] + i * 32 + 28);
        k.mem().map((uint32_t)m[0], (uint32_t)m[1], (uint8_t)(ip & 7));
        if (pread(k.hfd(a[0]), k.mem().ptr((uint32_t)m[0]), (size_t)m[1], (off_t)m[2]) < 0) return Ret::fail(errno);
        if (stats::on) stats::fd_read(k.hfd(a[0]), (int64_t)m[2], (int64_t)m[1]);
        k.invalidate(k.task(), (uint32_t)m[0], (uint32_t)m[1]);
        if (i == 0) k.shared_cache_base = (uint32_t)m[0];
    }
    return Ret::ok(0);
}

// --- sysctl ---
struct Oid { int mib[4]; int n; const char* name; enum { Int, Str, Quad } kind; int64_t ival; const char* sval; };
const Oid kOids[] = {
    {{1, 1}, 2, "kern.ostype", Oid::Str, 0, "Darwin"},
    {{1, 2}, 2, "kern.osrelease", Oid::Str, 0, "@osrelease"},
    {{1, 3}, 2, "kern.osrevision", Oid::Int, -1, nullptr},   // profile
    {{1, 4}, 2, "kern.version", Oid::Str, 0, "@version"},
    {{1, 6}, 2, "kern.maxproc", Oid::Int, 532, nullptr},
    {{1, 7}, 2, "kern.maxfiles", Oid::Int, 12288, nullptr},
    {{1, 29}, 2, "kern.maxfilesperproc", Oid::Int, 10240, nullptr},
    {{1, 8}, 2, "kern.argmax", Oid::Int, 262144, nullptr},
    {{1, 10}, 2, "kern.hostname", Oid::Str, 0, "iPhone"},
    {{1, 40}, 2, "kern.netboot", Oid::Int, 0, ""},            // launchctl: not a netboot
    {{6, 13}, 2, "hw.vectorunit", Oid::Int, 1, ""},           // NEON
    {{6, 16}, 2, "hw.cachelinesize", Oid::Int, 64, ""},       // Cortex-A8
    {{6, 18}, 2, "hw.l1dcachesize", Oid::Int, 32768, ""},
    {{6, 20}, 2, "hw.l2cachesize", Oid::Int, -2, ""},   // profile
    {{1, 24}, 2, "kern.nisdomainname", Oid::Str, 0, ""},
    {{1, 35}, 2, "kern.usrstack", Oid::Int, 0x2fe00000, nullptr},
    {{1, 66}, 2, "kern.safeboot", Oid::Int, 0, nullptr},
    {{1, 200}, 2, "kern.bootargs", Oid::Str, 0, ""},
    // xnu-1357 shared_region_version. iOS 3 dyld asks for it; without it, it maps the cache file
    // privately (MAP_FIXED over the patched template copy) instead of using shared_region_check_np.
    // iOS 4 dyld never asks. The mib is ours (OID_AUTO in xnu).
    {{2, 300}, 2, "vm.shared_region_version", Oid::Int, 3, nullptr},
    {{1, 65}, 2, "kern.osversion", Oid::Str, 0, "@osversion"},
    {{6, 1}, 2, "hw.machine", Oid::Str, 0, "@machine"},
    {{6, 2}, 2, "hw.model", Oid::Str, 0, "@model"},
    {{6, 3}, 2, "hw.ncpu", Oid::Int, 1, nullptr},
    {{6, 4}, 2, "hw.byteorder", Oid::Int, 1234, nullptr},
    {{6, 5}, 2, "hw.physmem", Oid::Int, -3, nullptr},   // profile
    {{6, 6}, 2, "hw.usermem", Oid::Int, -4, nullptr},   // profile
    {{6, 7}, 2, "hw.pagesize", Oid::Int, 4096, nullptr},
    {{6, 24}, 2, "hw.memsize", Oid::Quad, -3, nullptr},   // profile
    {{6, 25}, 2, "hw.availcpu", Oid::Int, 1, nullptr},
    {{6, 108}, 2, "hw.activecpu", Oid::Int, 1, nullptr},
    {{6, 100}, 2, "hw.cputype", Oid::Int, 12, nullptr},
    {{6, 101}, 2, "hw.cpusubtype", Oid::Int, 9, nullptr},
    {{6, 102}, 2, "hw.cpufamily", Oid::Int, 0x0f8fbc06, nullptr},  // CPUFAMILY_ARM_13 (Cortex-A8)
    {{6, 103}, 2, "hw.cachelinesize", Oid::Int, 64, nullptr},
    {{6, 104}, 2, "hw.logicalcpu", Oid::Int, 1, nullptr},
    {{6, 105}, 2, "hw.physicalcpu", Oid::Int, 1, nullptr},
    {{6, 106}, 2, "hw.logicalcpu_max", Oid::Int, 1, nullptr},
    {{6, 107}, 2, "hw.physicalcpu_max", Oid::Int, 1, nullptr},
};

// "@name" strings and negative ints in kOids come from the version/device profile (profile/).
static std::string oid_str(const Oid& o) {
    if (o.sval[0] != '@') return o.sval;
    const auto& os = profile::os();
    const auto& d = profile::dev();
    std::string n = o.sval + 1;
    if (n == "osrelease") return os.osrelease;
    if (n == "osversion") return os.build;
    if (n == "machine") return d.hw_machine;
    if (n == "model") return d.hw_model;
    if (n == "version")
        return std::string("Darwin Kernel Version ") + os.osrelease + ": ios-user (usermode); root:" + os.xnu + "/" + d.kernel_config;
    return "";
}
static int64_t oid_int(const Oid& o) {
    const auto& d = profile::dev();
    switch (o.ival) {
    case -1: return profile::os().osrevision;
    case -2: return d.l2_cache;
    case -3: return (int64_t)d.physmem_mb << 20;
    case -4: return (int64_t)(d.physmem_mb * 25 / 32) << 20;   // 400 of 512 MB, as before
    default: return o.ival;
    }
}

Ret put_out(Kernel& k, uint32_t oldp, uint32_t oldlenp, const void* data, uint32_t len) {
    if (!oldlenp) return Ret::ok(0);
    uint32_t cap = k.mem().r32(oldlenp);
    if (oldp) {
        if (cap < len) { k.mem().w32(oldlenp, len); return Ret::fail(ENOMEM); }
        k.mem().write(oldp, data, len);
    }
    k.mem().w32(oldlenp, len);
    return Ret::ok(0);
}

// CTL_NET.PF_ROUTE sysctls (getifaddrs' NET_RT_IFLIST, the NET_RT_DUMP routing table) are built in
// net/net.cpp. Without NET_RT_IFLIST getifaddrs() fails, and IPConfiguration's ifl_init() then frees
// an uninitialised pointer (configd: "pointer being freed was not allocated").
Ret sys_sysctl(Kernel& k, const uint32_t* a) {
    uint32_t namelen = a[1];
    int mib[12] = {};
    for (uint32_t i = 0; i < namelen && i < 12; i++) mib[i] = (int)k.mem().r32(a[0] + 4 * i);
    if (namelen == 6 && mib[0] == 4 && mib[1] == 17 && mib[2] == 0 && mib[4] >= 1 && mib[4] <= 3) {  // CTL_NET.PF_ROUTE: DUMP/FLAGS/IFLIST
        auto v = net::route_sysctl(mib[3], mib[4], mib[5]);   // net/: lo0 (+ en0 unless --net off)
        return put_out(k, a[2], a[3], v.data(), (uint32_t)v.size());
    }
    if (std::vector<uint8_t> kp; kern_proc_sysctl(k, mib, namelen, kp)) {   // kern.proc.pid / .all (kern/proc.cpp)
        return put_out(k, a[2], a[3], kp.data(), (uint32_t)kp.size());
    }
    if (namelen >= 2 && mib[0] == 0 && mib[1] == 3) {  // name2oid (sysctlbyname)
        std::string name((const char*)k.mem().ptr(a[4]), a[5]);
        while (!name.empty() && name.back() == 0) name.pop_back();
        for (auto& o : kOids)
            if (name == o.name) return put_out(k, a[2], a[3], o.mib, 4 * o.n);
        fprintf(stderr, "[sysctl] UNKNOWN name \"%s\" -> ENOENT\n", name.c_str());
        return Ret::fail(ENOENT);
    }
    for (auto& o : kOids) {
        if ((int)namelen != o.n || memcmp(mib, o.mib, 4 * o.n) != 0) continue;
        if (a[4] && o.mib[0] == 1 && o.mib[1] == 10 && !a[2]) return Ret::ok(0);   // set kern.hostname (launchctl: "localhost"): accepted, not stored
        if (a[4]) return Ret::fail(EPERM);
        if (o.kind == Oid::Str) {
            // Activation shim: lockdownd's dealwith_activation short-circuits to "Activated" on dev
            // boards (hw.model ending in "DEV", not K48). Activation records need Apple's signature,
            // so lockdownd alone sees the profile's dev_model (N90DEV); it reads hw.model nowhere else. IOSUSER_NO_HACTIVATE=1: off.
            static const bool hact = !getenv("IOSUSER_NO_HACTIVATE");
            if (hact && o.mib[0] == 6 && o.mib[1] == 2 && k.task().exe == "/usr/libexec/lockdownd")
                return put_out(k, a[2], a[3], profile::dev().dev_model, (uint32_t)strlen(profile::dev().dev_model) + 1);
            std::string v = oid_str(o);
            return put_out(k, a[2], a[3], v.c_str(), (uint32_t)v.size() + 1);
        }
        if (o.kind == Oid::Quad) { int64_t v = oid_int(o); return put_out(k, a[2], a[3], &v, 8); }
        int32_t v = (int32_t)oid_int(o);
        return put_out(k, a[2], a[3], &v, 4);
    }
    fprintf(stderr, "[sysctl] UNKNOWN mib {%d,%d,%d,%d} len %u -> ENOENT\n", mib[0], mib[1], mib[2], mib[3], namelen);
    return Ret::fail(ENOENT);
}

}  // namespace

void register_bsd_misc(SyscallTable& t) {
    t.bsd[1] = sys_exit;
    // Credentials as set by setuid & co. (launchd drops jobs with UserName to that user); the host
    // side runs as one user and nothing is enforced.
    t.bsd[24] = [](Kernel& k, const uint32_t*) { return Ret::ok(k.task().uid); };    // getuid
    t.bsd[25] = [](Kernel& k, const uint32_t*) { return Ret::ok(k.task().euid); };   // geteuid
    t.bsd[36] = sys_zero;   // sync
    t.bsd[43] = [](Kernel& k, const uint32_t*) { return Ret::ok(k.task().egid); };   // getegid
    t.bsd[47] = [](Kernel& k, const uint32_t*) { return Ret::ok(k.task().gid); };    // getgid
    t.bsd[53] = sys_zero;   // sigaltstack
    t.bsd[60] = sys_umask;
    t.bsd[65] = sys_zero;   // msync
    t.bsd[73] = sys_munmap;
    t.bsd[74] = sys_mprotect;
    t.bsd[75] = sys_zero;   // madvise
    t.bsd[89] = sys_getdtablesize;
    t.bsd[142] = sys_gethostuuid;
    t.bsd[116] = sys_gettimeofday;
    t.bsd[169] = sys_csops;
    t.bsd[194] = sys_getrlimit;
    t.bsd[195] = sys_zero;  // setrlimit
    t.bsd[197] = sys_mmap;
    t.bsd[202] = sys_sysctl;
    t.bsd[294] = sys_shared_region_check_np;
    t.bsd[295] = sys_shared_region_map_np;
    t.bsd[327] = sys_zero;  // issetugid
}

}  // namespace kern
