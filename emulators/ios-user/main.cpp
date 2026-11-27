// ios-user: usermode emulator for real iOS userland (no XNU). Loads the guest Mach-O and the
// real /usr/lib/dyld from a mounted rootfs, maps the dyld shared cache, and JIT-runs 32-bit
// ARM code through dynarmic; every svc is served by kern/.
//
//   ios-user --root <dir> [--overlay <dir>] [--devicetree <DeviceTree.bin>] [--trace]
//            [--headless] [--png-dir <dir>] [--png-every <s>] [--script <file>] [--seconds <s>]
//            [--gl on|off] [--net on|off] [--on-reboot restart|exit] <guest path> [args...]
//
// The guest runs on worker host threads; the host main thread runs the AppKit display loop
// (host::Display), or, with --headless, only waits for the guest.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <atomic>
#include <chrono>
#include <fstream>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
#include <unistd.h>
#include <climits>
#include <csignal>
#include <algorithm>
#include <fcntl.h>
#include <sys/resource.h>
#include <sys/stat.h>

#include "cpu/dynarmic_a32.h"
#include "gfx/gfx.h"
#include "hid/hid.h"
#include "host/display.h"
#include "net/net.h"
#include "net/wifi.h"
#include "kern/iokit/registry.h"
#include "kern/kernel.h"
#include "kern/seed.h"
#include "kern/vfs.h"
#include "loader/macho.h"
#include "profile/profile.h"
#include "mem/guest_mem.h"
#include "kern/stats.h"
#include <mach/mach.h>
#include <mach/mach_vm.h>
#include <time.h>
#include <unordered_map>
#ifdef IOS_USER_GLES
#include "gles/gles_host.h"
#endif

static void usage() {
    fprintf(stderr,
            "usage: ios-user --root <dir> [--overlay <dir>] [--devicetree <file>] [--trace] [--env K=V]...\n"
            "                [--headless] [--png-dir <dir>] [--png-every <seconds>] [--script <file>]\n"
            "                [--seconds <n>] [--gl on|off] [--net on|off] [--on-reboot restart|exit]\n"
            "                [--profile <os>[:<device>]] [--list-profiles] <guest path> [args...]\n");
    exit(2);
}

extern "C" int _NSGetExecutablePath(char* buf, uint32_t* bufsize);   // <mach-o/dyld.h> clashes with kern/ipc names

using Clock = std::chrono::steady_clock;
static Clock::time_point g_t0;
static double since_start() { return std::chrono::duration<double>(Clock::now() - g_t0).count(); }

static double cpu_seconds() {
    struct rusage ru;
    getrusage(RUSAGE_SELF, &ru);
    return ru.ru_utime.tv_sec + ru.ru_utime.tv_usec / 1e6 + ru.ru_stime.tv_sec + ru.ru_stime.tv_usec / 1e6;
}

#ifdef IOS_USER_GLES
// GL guest service: one renderer per process, called on the trapping guest thread.
static gles::Host* g_gles = nullptr;
static int gles_rw(void* o, uint32_t va, void* buf, size_t len, bool write) {
    auto* m = static_cast<mem::GuestMem*>(o);
    return (write ? m->write(va, buf, len) : m->read(va, buf, len)) ? 0 : -1;
}
static void* gles_translate(void* o, uint32_t va, bool) {
    auto* m = static_cast<mem::GuestMem*>(o);
    return m->is_mapped(va) ? m->ptr(va) : nullptr;
}
static void gles_service(mem::GuestMem& m, uint32_t rt) {
    gles::GuestMemory gm;
    gm.opaque = &m;
    gm.rw = gles_rw;
    gm.translate = gles_translate;
    g_gles->handle_call(gm, rt);
}
#endif

// --script: one command per line, "<seconds since start> <command> [args]":
//   T tap X Y | T swipe X0 Y0 X1 Y1 [ms] | T button home|power|volup|voldown [ms] | T png NAME | T quit
//   | T restart (test: act as if launchd called reboot(RB_AUTOBOOT))
//   (button: held for ms, default 100; e.g. "button power 3000" brings up "slide to power off")
struct ScriptCmd { double t; std::vector<std::string> w; };
static std::vector<ScriptCmd> load_script(const std::string& path) {
    std::vector<ScriptCmd> v;
    std::ifstream f(path);
    std::string line;
    while (std::getline(f, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream ss(line);
        ScriptCmd c;
        if (!(ss >> c.t)) continue;
        std::string w;
        while (ss >> w) c.w.push_back(w);
        if (!c.w.empty()) v.push_back(c);
    }
    std::sort(v.begin(), v.end(), [](auto& a, auto& b) { return a.t < b.t; });
    return v;
}


// --- IOSUSER_STATS helpers (kern/stats.h) ---
// Host process memory: phys_footprint and resident size (TASK_VM_INFO), in bytes.
static void host_mem(uint64_t& footprint, uint64_t& resident) {
    task_vm_info_data_t vi{};
    mach_msg_type_number_t n = TASK_VM_INFO_COUNT;
    footprint = resident = 0;
    if (task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&vi, &n) == KERN_SUCCESS) { footprint = vi.phys_footprint; resident = vi.resident_size; }
}
static uint64_t mapped_guest_pages(const mem::GuestMem& m) {
    const auto& p = m.prot_table();
    uint64_t n = 0;
    for (uint8_t b : p) n += (b & mem::Mapped) != 0;
    return n;
}
// Physical page census over every live task plus the shared-cache template. Each host (16K) page
// with a mapped guest page is asked for its VM object + offset (mach_vm_page_info), so COW-shared
// pages (cache template -> tasks, fork parent -> child) and MAP_SHARED / IOSurface pages count once.
// Caller holds k.ipc.mu (tasks cannot go away); GuestMem tables are read without their lock.
static void stats_memscan(kern::Kernel& k, const char* name) {
    struct Key { uint64_t obj, off; bool operator==(const Key& o) const { return obj == o.obj && off == o.off; } };
    struct KH { size_t operator()(const Key& x) const { return std::hash<uint64_t>()(x.obj * 0x9E3779B97F4A7C15ull ^ x.off); } };
    struct Val { uint8_t mapped4k = 0, nonzero4k = 0; bool tmpl = false; };
    std::unordered_map<Key, Val, KH> pages;
    pages.reserve(1 << 20);
    const uint64_t hp = (uint64_t)getpagesize();
    const uint32_t per = (uint32_t)(hp / mem::kPageSize);
    struct Sum { uint64_t mapped4k = 0, hostpages = 0, present = 0, compressed = 0, absent = 0, cache_div4k = 0, cache_shared16k = 0; };
    auto scan = [&](const mem::GuestMem& m, bool tmpl, Sum& s) {
        const auto& prot = m.prot_table();
        for (uint64_t h = 0; h < (1ull << 32); h += hp) {
            uint8_t mapped = 0;
            for (uint32_t i = 0; i < per; i++) mapped += (prot[(h >> 12) + i] & mem::Mapped) != 0;
            if (!mapped) continue;
            s.mapped4k += mapped;
            s.hostpages++;
            vm_page_info_basic_data_t info{};
            mach_msg_type_number_t cnt = VM_PAGE_INFO_BASIC_COUNT;
            if (mach_vm_page_info(mach_task_self(), (mach_vm_address_t)(m.base() + h), VM_PAGE_INFO_BASIC, (vm_page_info_t)&info, &cnt) != KERN_SUCCESS) { s.absent++; continue; }
            bool present = info.disposition & VM_PAGE_QUERY_PAGE_PRESENT, out = info.disposition & VM_PAGE_QUERY_PAGE_PAGED_OUT;
            if (!(present || out) || !info.object_id) { s.absent++; continue; }
            if (present) s.present++; else s.compressed++;
            Key key{info.object_id, (uint64_t)info.offset};
            auto it = pages.find(key);
            bool in_cache = h >= (k.cache_lo & ~(hp - 1)) && h < k.cache_hi;
            if (it == pages.end()) {
                Val v;
                v.tmpl = tmpl;
                v.mapped4k = mapped;
                if (present)
                    for (uint32_t i = 0; i < per; i++) {
                        const uint64_t* q = (const uint64_t*)(m.base() + h + i * mem::kPageSize);
                        bool nz = false;
                        for (uint32_t j = 0; j < mem::kPageSize / 8 && !nz; j++) nz = q[j] != 0;
                        v.nonzero4k += nz;
                    }
                else v.nonzero4k = mapped;
                pages.emplace(key, v);
                if (!tmpl && in_cache) s.cache_div4k += mapped;   // private copy of a cache page
            } else {
                if (mapped > it->second.mapped4k) it->second.mapped4k = mapped;
                if (!tmpl && in_cache && it->second.tmpl) s.cache_shared16k++;
            }
        }
    };
    Sum ts, all;
    if (k.cache_template) scan(*k.cache_template, true, ts);
    std::vector<const mem::GuestMem*> seen;
    size_t ntasks = 0;
    for (auto& tp : k.tasks) {
        if (tp->zombie || !tp->mem) continue;
        if (std::find(seen.begin(), seen.end(), tp->mem) != seen.end()) continue;
        seen.push_back(tp->mem);
        ntasks++;
        scan(*tp->mem, false, all);
    }
    uint64_t d16 = 0, d4 = 0, dnz = 0, d16_tmpl = 0, d4_tmpl = 0, dnz_tmpl = 0;
    for (auto& [key, v] : pages) {
        d16++; d4 += v.mapped4k; dnz += v.nonzero4k;
        if (v.tmpl) { d16_tmpl++; d4_tmpl += v.mapped4k; dnz_tmpl += v.nonzero4k; }
    }
    uint64_t fp, rs;
    host_mem(fp, rs);
    fprintf(stderr, "[stats] mem %s tasks=%zu guest_mapped_4k=%llu (%.1f MB) host_pages_mapped=%llu present_sum=%llu compressed_sum=%llu "
            "| template: mapped_4k=%llu present16k=%llu compressed16k=%llu | distinct_16k=%llu (%.1f MB) distinct_4k_mapped=%llu (%.1f MB) "
            "distinct_4k_nonzero=%llu (%.1f MB) | of which template: 16k=%llu 4k_mapped=%llu 4k_nonzero=%llu | cache pages private to a task 4k=%llu, task views of template 16k=%llu "
            "| host phys_footprint=%.1f MB resident=%.1f MB\n",
            name, ntasks, (unsigned long long)all.mapped4k, all.mapped4k * 4096 / 1048576.0, (unsigned long long)all.hostpages,
            (unsigned long long)all.present, (unsigned long long)all.compressed, (unsigned long long)ts.mapped4k, (unsigned long long)ts.present,
            (unsigned long long)ts.compressed, (unsigned long long)d16, d16 * hp / 1048576.0, (unsigned long long)d4, d4 * 4096 / 1048576.0,
            (unsigned long long)dnz, dnz * 4096 / 1048576.0, (unsigned long long)d16_tmpl, (unsigned long long)d4_tmpl, (unsigned long long)dnz_tmpl,
            (unsigned long long)all.cache_div4k, (unsigned long long)all.cache_shared16k, fp / 1048576.0, rs / 1048576.0);
}

int main(int argc, char** argv) {
    std::string root, overlay, devicetree, png_dir, script_path, profile_spec;
    bool trace = false, headless = false;
    double png_every = 1.0, seconds = 0;
    bool reboot_restarts = true;
    char start_cwd[PATH_MAX] = {};
    getcwd(start_cwd, sizeof start_cwd);
#ifdef IOS_USER_GLES
    bool gl = true;
#else
    bool gl = false;
#endif
    std::vector<std::string> env = {"PATH=/usr/bin:/bin:/usr/sbin:/sbin", "HOME=/var/root", "USER=root", "SHELL=/bin/sh", "TERM=vt100"};
    int i = 1;
    for (; i < argc; i++) {
        std::string a = argv[i];
        if (a == "--root" && i + 1 < argc) root = argv[++i];
        else if (a == "--overlay" && i + 1 < argc) overlay = argv[++i];
        else if (a == "--trace") trace = true;
        else if (a == "--devicetree" && i + 1 < argc) devicetree = argv[++i];
        else if (a == "--profile" && i + 1 < argc) profile_spec = argv[++i];
        else if (a == "--list-profiles") { profile::list(stdout); return 0; }
        else if (a == "--env" && i + 1 < argc) env.push_back(argv[++i]);
        else if (a == "--headless") headless = true;
        else if (a == "--png-dir" && i + 1 < argc) png_dir = argv[++i];
        else if (a == "--png-every" && i + 1 < argc) png_every = atof(argv[++i]);
        else if (a == "--script" && i + 1 < argc) script_path = argv[++i];
        else if (a == "--seconds" && i + 1 < argc) seconds = atof(argv[++i]);
        else if (a == "--gl" && i + 1 < argc) gl = std::string(argv[++i]) != "off";
        else if (a == "--net" && i + 1 < argc) net::config().enabled = std::string(argv[++i]) != "off";
        else if (a == "--on-reboot" && i + 1 < argc) reboot_restarts = std::string(argv[++i]) != "exit";
        else if (a.rfind("--", 0) == 0) usage();
        else break;
    }
    if (root.empty() || i >= argc) usage();
    if (getenv("IOSUSER_RESTARTED") && !script_path.empty()) {
        fprintf(stderr, "ios-user: restarted boot: --script %s not replayed\n", script_path.c_str());
        script_path.clear();
    }
    std::vector<std::string> gargv(argv + i, argv + argc);
    const std::string exe = gargv[0];
#ifndef IOS_USER_GLES
    if (gl) { fprintf(stderr, "ios-user: built without IOS_USER_GLES; --gl on ignored\n"); gl = false; }
#endif

    // Absolute paths: the host cwd moves to the overlay (AF_UNIX sun_path stays short).
    auto absolute = [](std::string& p) {
        if (p.empty()) return;
        char buf[PATH_MAX];
        if (realpath(p.c_str(), buf)) p = buf;
    };
    absolute(root);
    if (!overlay.empty()) { mkdir(overlay.c_str(), 0755); absolute(overlay); }
    if (!devicetree.empty()) absolute(devicetree);
    if (!png_dir.empty()) { mkdir(png_dir.c_str(), 0755); absolute(png_dir); }
    if (!script_path.empty()) absolute(script_path);
    // Version/device profile (profile/): auto from the rootfs and DeviceTree, or --profile.
    if (!profile::select(profile_spec, root, devicetree)) return 2;
    const profile::Device& pdev = profile::dev();
    if (!overlay.empty() && chdir(overlay.c_str()) < 0) perror("chdir overlay");
    signal(SIGPIPE, SIG_IGN);
    struct rlimit rl;
    if (getrlimit(RLIMIT_NOFILE, &rl) == 0) { rl.rlim_cur = std::min<rlim_t>(rl.rlim_max, 10240); setrlimit(RLIMIT_NOFILE, &rl); }

    // GL on/off: dyld loads the overlay's OpenGLES (the qemu-ios gles-public build) instead of the
    // cached one only while this empty switch file exists (gles/README.md).
    if (!overlay.empty()) {
        std::string sw = overlay + "/System/Library/Caches/com.apple.dyld/enable-dylibs-to-override-cache";
        std::string bin = overlay + "/System/Library/Frameworks/OpenGLES.framework/OpenGLES";
        struct stat st;
        if (gl && stat(bin.c_str(), &st) != 0) {
            fprintf(stderr, "ios-user: --gl on but %s is missing; GL off\n", bin.c_str());
            gl = false;
        }
        if (gl) { int fd = open(sw.c_str(), O_CREAT | O_WRONLY, 0644); if (fd >= 0) close(fd); }
        else unlink(sw.c_str());
    }
    // Thermal policy. libSystem's OSThermalNotification levels are notifyd states: the current level
    // (com.apple.system.thermalstatus) and one threshold per mitigation. No userland binary in 8C148
    // sets the thresholds (on hardware the platform's thermal management publishes them), so every
    // state reads 0 and SpringBoard's "level >= appterminate threshold" test shows the thermal
    // lockout ("iPhone needs to cool down"). notifyd's own config sets them at start ("set" lines):
    // level 0 (normal) and thresholds 1..9 in kOSThermalMitigationNames order. Written when absent.
    kern::seed_overlay(root, overlay);   // fake disk nodes, time zone (kern/seed.cpp)
    if (!overlay.empty() && profile::os().seed_thermal) {
        std::string conf = overlay + "/private/etc/notify.conf";
        struct stat st;
        if (stat(conf.c_str(), &st) != 0) {
            mkdir((overlay + "/private").c_str(), 0755);
            mkdir((overlay + "/private/etc").c_str(), 0755);
            std::string text;
            if (FILE* f = fopen((root + "/private/etc/notify.conf").c_str(), "r")) {
                char buf[4096];
                size_t n;
                while ((n = fread(buf, 1, sizeof buf, f)) > 0) text.append(buf, n);
                fclose(f);
            }
            if (!text.empty() && text.back() != '\n') text += '\n';
            text += "# ios-user: thermal levels (normal) and mitigation thresholds, as the thermal controller publishes them\n"
                    "set com.apple.system.thermalstatus 0\n";
            static const char* kMit[] = {"70percenttorch", "70percentbacklight", "50percenttorch", "50percentbacklight", "disabletorch",
                                         "25percentbacklight", "disablemapshalo", "appterminate", "devicerestart"};
            for (int i = 0; i < 9; i++) text += "set com.apple.system.thermalmitigation." + std::string(kMit[i]) + " " + std::to_string(i + 1) + "\n";
            if (FILE* f = fopen(conf.c_str(), "w")) { fwrite(text.data(), 1, text.size(), f); fclose(f); }
        }
    }
#ifdef IOS_USER_GLES
    if (gl) {
        gles::Host::Config gc;
        gc.trace = getenv("IOS_USER_GLES_TRACE") != nullptr;
        g_gles = new gles::Host(gc);  // never destroyed: guest threads may trap until _exit
        cpu::set_guest_service(&gles_service);
    }
#endif
    fprintf(stderr, "ios-user: display %s, GL %s\n", headless ? "headless" : "window", gl ? "on (gles host)" : "off (software CA)");

    // Display, input and the IOKit user clients behind them.
    std::shared_ptr<hid::Hid> hidDev;
    {
        hid::Config hc;
        hc.trace = trace || getenv("IOSUSER_HID_TRACE");
        hc.width = (int)pdev.screen_w;
        hc.height = (int)pdev.screen_h;
        hidDev = hid::Hid::create(hc);
        hid::registerUserClients(hidDev);  // also publishes CMHIDTouchscreen / CMHIDButtons
    }
    // Networking (net/): en0 Wi-Fi over host sockets; seeds the overlay's network preferences and
    // publishes the Wi-Fi IOKit entries (before load_device_tree). --net off: lo0 only.
    net::setup(overlay, root, trace);
    host::DisplayCallbacks dcb;
    dcb.touch = [hidDev](host::TouchPhase p, int x, int y) {
        hidDev->touch(p == host::TouchPhase::Began ? hid::Phase::Began
                      : p == host::TouchPhase::Moved ? hid::Phase::Moved : hid::Phase::Ended, x, y);
    };
    dcb.button = [hidDev](host::Button b, bool down) {
        static const hid::Button map[] = {hid::Button::Home, hid::Button::Power, hid::Button::VolumeUp, hid::Button::VolumeDown};
        hidDev->button(map[(int)b], down);
    };
    std::unique_ptr<host::Display> display = host::Display::create((int)pdev.screen_w, (int)pdev.screen_h, "ios-user: " + exe, dcb, headless);
    if (!display) { fprintf(stderr, "ios-user: cannot create the display window\n"); return 1; }
    host::Display* disp = display.get();
    std::atomic<bool> first_frame{false};
    std::shared_ptr<gfx::Gfx> gfxDev;
    {
        gfx::Config gc;
        gc.trace = trace || getenv("IOSUSER_GFX_TRACE");
        gc.width = pdev.screen_w;
        gc.height = pdev.screen_h;
        gc.present = [disp, &first_frame](const uint32_t* px, uint32_t w, uint32_t) {
            disp->present(px, (int)w);
            if (!first_frame.exchange(true))
                fprintf(stderr, "[glue] first frame presented at %.2f s (cpu %.1f s)\n", since_start(), cpu_seconds());
        };
        gfxDev = std::make_shared<gfx::Gfx>(gc);
        gfx::registerUserClients(gfxDev);
    }

    mem::GuestMem m;
    kern::Vfs vfs;
    vfs.root = root;
    if (stats::on) {
        char rr[PATH_MAX];
        stats::root_real = realpath(root.c_str(), rr) ? rr : root;
        fprintf(stderr, "ios-user: IOSUSER_STATS on (cycle counting, syscall timing, rootfs read log)\n");
    }
    vfs.overlay = overlay;

    kern::Kernel k(vfs, profile::os().table(), trace);
    k.registry->load_device_tree(devicetree);
    net::wifi::attach(k);   // net/: entitlement lookups by pid (AppleMobileFileIntegrity)
    cpu::Context ctx;
    std::string err, guest;
    if (!k.load_image(m, exe, gargv, env, ctx, err, &guest)) { fprintf(stderr, "ios-user: %s: %s\n", exe.c_str(), err.c_str()); return 1; }
    // /sbin/launchd runs as pid 1 and owns the bootstrap namespace; anything else is a
    // standalone tool (pid 100) talking to the host-side bootstrap stand-in.
    int pid = guest == "/sbin/launchd" ? 1 : 100;
    kern::Task* task = k.create_task(&m, guest, nullptr, pid);
    g_t0 = Clock::now();
    double cpu0 = cpu_seconds();

    // IOSUSER_STATS: "[stats] NAME ..." lines (cumulative; diff them), periodic ticks, exit dump.
    std::atomic<size_t> threads_peak{0};
    auto live_counts = [&](size_t& lt, size_t& lth, uint64_t& mapped) {
        lt = lth = 0; mapped = 0;
        std::lock_guard<std::mutex> lk(k.ipc.mu);
        std::vector<const mem::GuestMem*> seen;
        for (auto& tp : k.tasks)
            if (!tp->zombie) {
                lt++; lth += tp->threads.size();
                if (tp->mem && std::find(seen.begin(), seen.end(), tp->mem) == seen.end()) { seen.push_back(tp->mem); mapped += mapped_guest_pages(*tp->mem); }
            }
        size_t pk = threads_peak.load();
        while (lth > pk && !threads_peak.compare_exchange_weak(pk, lth)) {}
    };
    auto stats_line = [&](const char* kind, const std::string& name, bool full) {
        // Counters first, then the slower walks.
        double wall = since_start(), cpu = cpu_seconds() - cpu0;
        uint64_t ins = stats::insns.load(), sv = stats::svc80.load(), svall = stats::svc.load(), cr = stats::code_reads.load();
        double self = clock_gettime_nsec_np(CLOCK_THREAD_CPUTIME_ID) / 1e9;
        size_t lt = 0, lth = 0; uint64_t mapped = 0;
        if (full) live_counts(lt, lth, mapped);
        uint64_t fp, rs; host_mem(fp, rs);
        uint64_t rb, rn, rm, rd, rdn; size_t nf;
        {
            std::lock_guard<std::mutex> l(stats::fmu);
            rb = stats::rootfs_bytes; rn = stats::rootfs_reads; rm = stats::rootfs_mmap_bytes; nf = stats::files.size();
            stats::distinct_bytes(rd, rdn);
        }
        fprintf(stderr, "[stats] %s %s wall=%.2f hostcpu=%.2f insns=%llu threads_live=%zu threads_peak=%zu tasks=%zu svc=%llu svc_all=%llu "
                "frames=%llu codewords=%llu threads_created=%zu tasks_created=%zu guest_mapped_4k=%llu footprint_mb=%.1f resident_mb=%.1f "
                "rootfs_bytes=%llu rootfs_mmap_bytes=%llu rootfs_distinct=%llu rootfs_distinct_nommap=%llu rootfs_reads=%llu rootfs_files=%zu statthread_cpu=%.2f\n",
                kind, name.c_str(), wall, cpu, (unsigned long long)ins, lth, threads_peak.load(), lt, (unsigned long long)sv, (unsigned long long)svall,
                (unsigned long long)gfxDev->frames.load(), (unsigned long long)cr, k.all_threads.size(), k.tasks.size(), (unsigned long long)mapped,
                fp / 1048576.0, rs / 1048576.0, (unsigned long long)rb, (unsigned long long)rm, (unsigned long long)rd, (unsigned long long)rdn,
                (unsigned long long)rn, nf, self);
    };
    std::string stats_dir = png_dir.empty() ? std::string(start_cwd) : png_dir;
    auto stats_exit = [&]() {
        static std::atomic<bool> once{false};
        if (!stats::on || once.exchange(true)) return;
        stats_line("mark", "exit", true);
        // Syscalls over 1 ms (duration heuristic), by count.
        std::vector<std::pair<int, int>> v;   // slot, key
        for (int i = 0; i < 1024; i++) if (stats::blocks[i].calls.load()) v.push_back({i, i == 1000 ? -310 : i < 600 ? i : i == 1023 ? 99999 : -(i - 600)});
        std::sort(v.begin(), v.end(), [](auto& a, auto& b) { return stats::blocks[a.first].slow.load() > stats::blocks[b.first].slow.load(); });
        auto nm = [&](int key) -> std::string {
            if (key == -310) return "mach_msg_trap(rcv)";
            if (key == -31) return "mach_msg_trap(send only)";
            auto& m = key < 0 ? k.table.trap_names : k.table.bsd_names;
            auto it = m.find(key);
            return it != m.end() ? it->second : (key < 0 ? "trap" : "bsd") + std::to_string(key);
        };
        fprintf(stderr, "[stats] syscalls >1ms wall (count, total s) / all calls, top 30:\n");
        for (size_t i = 0; i < v.size() && i < 30; i++) {
            auto& b = stats::blocks[v[i].first];
            fprintf(stderr, "[stats]   %6d %-28s slow=%llu (%.1f s) calls=%llu\n", v[i].second, nm(v[i].second).c_str(), (unsigned long long)b.slow.load(),
                    b.slow_ns.load() / 1e9, (unsigned long long)b.calls.load());
        }
        // Where live threads sit right now (parked threads never return, so timing misses them).
        std::map<int, int> parked;
        std::vector<std::pair<uint64_t, std::string>> per_task;
        {
            std::unique_lock<std::mutex> lk(k.ipc.mu, std::try_to_lock);
            for (auto& tp : k.tasks) {
                if (!tp->zombie) for (auto* th : tp->threads) {
                    int s = th->in_sys.load();
                    if (s >= 0x10000) s -= 0x10000;
                    parked[s]++;
                }
                per_task.push_back({tp->insns.load(), std::to_string(tp->pid) + " " + tp->exe});
            }
        }
        fprintf(stderr, "[stats] live threads by syscall in progress (0 = running guest code):\n");
        for (auto& [s, n] : parked) fprintf(stderr, "[stats]   %6d %-28s %d\n", s, s == -31 ? "mach_msg_trap" : s ? nm(s).c_str() : "-", n);
        std::sort(per_task.rbegin(), per_task.rend());
        if (FILE* f = fopen((stats_dir + "/task-insns.tsv").c_str(), "w")) {
            for (auto& [n, t] : per_task) fprintf(f, "%llu\t%s\n", (unsigned long long)n, t.c_str());
            fclose(f);
        }
        // Rootfs read list (future prefetch list): guest path, bytes read (sum), distinct bytes (4K pages), file size, reads, first byte offset not read past.
        std::lock_guard<std::mutex> l(stats::fmu);
        std::vector<std::pair<uint64_t, std::string>> fl;
        for (auto& [path, r] : stats::files) fl.push_back({r.bytes, path});
        std::sort(fl.rbegin(), fl.rend());
        if (FILE* f = fopen((stats_dir + "/rootfs-reads.tsv").c_str(), "w")) {
            fprintf(f, "# path\tbytes_read\tdistinct_bytes(4K)\tfile_size\treads\tmax_end\tmmap_shared\n");
            uint64_t distinct = 0;
            for (auto& [b, path] : fl) {
                auto& r = stats::files[path];
                uint64_t d = 0;
                for (bool x : r.pages) d += x;
                d = std::min<uint64_t>(d * 4096, std::max<uint64_t>(r.size, 1));
                distinct += d;
                fprintf(f, "%s\t%llu\t%llu\t%llu\t%llu\t%llu\t%d\n", path.c_str(), (unsigned long long)r.bytes, (unsigned long long)d, (unsigned long long)r.size,
                        (unsigned long long)r.reads, (unsigned long long)r.maxend, r.mmap_shared);
            }
            fclose(f);
            fprintf(stderr, "[stats] rootfs: %zu files, %llu bytes read, %llu distinct bytes; list in %s/rootfs-reads.tsv\n", fl.size(),
                    (unsigned long long)stats::rootfs_bytes, (unsigned long long)distinct, stats_dir.c_str());
        }
    };

    auto finish = [&](int code, const char* why) {
        double wall = since_start(), cpu = cpu_seconds() - cpu0;
        fflush(stdout);
        stats_exit();
        if (getenv("IOSUSER_DUMP_THREADS")) k.dump_threads();
        size_t live_tasks = 0, live_threads = 0;
        {
            std::unique_lock<std::mutex> lk(k.ipc.mu, std::try_to_lock);
            for (auto& tp : k.tasks)
                if (!tp->zombie) { live_tasks++; live_threads += tp->threads.size(); }
        }
        // tasks/threads: live now; "created" counts every task and thread since boot.
        fprintf(stderr, "ios-user: %s after %.1f s wall, %.1f s cpu (%.0f%% of one core), %llu frames (%llu shown in the window), %zu tasks, %zu threads (%zu tasks, %zu threads created)\n",
                why, wall, cpu, wall > 0 ? 100.0 * cpu / wall : 0.0, (unsigned long long)gfxDev->frames.load(),
                (unsigned long long)disp->framesShown(), live_tasks, live_threads, k.tasks.size(), k.all_threads.size());
        if (!png_dir.empty() && first_frame) disp->savePNG(png_dir + "/last.png");
        fflush(stderr);
        // Threads of other tasks may still run or sit in host I/O: leave without destructors.
        _exit(code);
    };

    // Guest shutdown: launchd (pid 1) calls reboot() when "system shutdown" is done.
    // RB_HALT (slide to power off) ends the run, exit 0. RB_AUTOBOOT restarts: the host process
    // re-executes itself with the same arguments (same overlay, so state carries over as on a
    // device); --on-reboot exit ends the run with exit code 3 instead.
    k.on_reboot = [&, argv](int howto) {
        if (howto & 8) finish(0, "iOS powered off");
        if (!reboot_restarts) finish(3, "iOS restart requested (exit 3)");
        fprintf(stderr, "ios-user: iOS restarting after %.1f s\n", since_start());
        fflush(stdout);
        fflush(stderr);
        for (int fd = 3; fd < 4096; fd++) fcntl(fd, F_SETFD, FD_CLOEXEC);
        char self[PATH_MAX];
        uint32_t sz = sizeof self;
        if (_NSGetExecutablePath(self, &sz) != 0) strlcpy(self, argv[0], sizeof self);
        if (start_cwd[0]) chdir(start_cwd);
        setenv("IOSUSER_RESTARTED", "1", 1);   // the restarted boot ignores --script (no replayed input)
        execv(self, argv);
        fprintf(stderr, "ios-user: restart failed: %s\n", strerror(errno));
        finish(3, "iOS restart requested (exit 3)");
    };

    // PNG dumps (only when the frame count moved) and the input script, off the guest threads.
    std::vector<ScriptCmd> script = script_path.empty() ? std::vector<ScriptCmd>{} : load_script(script_path);
    if (!script_path.empty()) fprintf(stderr, "ios-user: script %s, %zu commands\n", script_path.c_str(), script.size());
    std::thread([&, disp]() {
        size_t next_cmd = 0;
        uint64_t last_frames = 0;
        double next_png = png_every;
        double next_tick = 0.5;
        int png_n = 0;
        auto touch = [&](hid::Phase p, int x, int y) { hidDev->touch(p, x, y); };
        for (;;) {
            std::this_thread::sleep_for(std::chrono::milliseconds(20));
            double t = since_start();
            while (next_cmd < script.size() && script[next_cmd].t <= t) {
                auto& w = script[next_cmd++].w;
                fprintf(stderr, "[glue] %.2f s script: %s%s%s\n", t, w[0].c_str(), w.size() > 1 ? " " : "", w.size() > 1 ? w[1].c_str() : "");
                auto num = [&](size_t j, int d) { return j < w.size() ? atoi(w[j].c_str()) : d; };
                if (w[0] == "tap") {
                    touch(hid::Phase::Began, num(1, 320), num(2, 480));
                    std::this_thread::sleep_for(std::chrono::milliseconds(80));
                    touch(hid::Phase::Ended, num(1, 320), num(2, 480));
                } else if (w[0] == "swipe") {
                    int x0 = num(1, 115), y0 = num(2, 863), x1 = num(3, 600), y1 = num(4, 863), ms = num(5, 400);
                    int steps = std::max(2, ms / 16);
                    touch(hid::Phase::Began, x0, y0);
                    for (int s = 1; s <= steps; s++) {
                        std::this_thread::sleep_for(std::chrono::milliseconds(ms / steps));
                        touch(hid::Phase::Moved, x0 + (x1 - x0) * s / steps, y0 + (y1 - y0) * s / steps);
                    }
                    std::this_thread::sleep_for(std::chrono::milliseconds(30));
                    touch(hid::Phase::Ended, x1, y1);
                } else if (w[0] == "button" && w.size() > 1) {
                    hid::Button b = w[1] == "power" ? hid::Button::Power : w[1] == "volup" ? hid::Button::VolumeUp
                                  : w[1] == "voldown" ? hid::Button::VolumeDown : hid::Button::Home;
                    hidDev->button(b, true);
                    std::this_thread::sleep_for(std::chrono::milliseconds(std::max(20, num(2, 100))));
                    hidDev->button(b, false);
                } else if (w[0] == "png" && w.size() > 1 && !png_dir.empty()) {
                    disp->savePNG(png_dir + "/" + w[1] + ".png");
                } else if (w[0] == "restart") {   // test hook: what launchd's reboot(RB_AUTOBOOT) does at the end of a shutdown
                    k.on_reboot(0);
                } else if (w[0] == "kill" && w.size() > 1) {   // test hook: kill <exe substring> [sig, default 9]
                    int sig = num(2, 9);
                    std::lock_guard<std::mutex> g(k.ipc.mu);
                    for (auto& tp : k.tasks)
                        if (!tp->zombie && !tp->exiting && tp->exe.find(w[1]) != std::string::npos) {
                            fprintf(stderr, "[glue] kill pid %d (%s) sig %d\n", tp->pid, tp->exe.c_str(), sig);
                            k.post_signal(*tp, sig);
                        }
                } else if (w[0] == "mark") {   // IOSUSER_STATS: one cumulative [stats] line
                    if (stats::on) stats_line("mark", w.size() > 1 ? w[1] : "-", true);
                } else if (w[0] == "memscan") {   // IOSUSER_STATS: physical page census (slow, holds ipc.mu)
                    if (stats::on) {
                        stats_line("mark", (w.size() > 1 ? w[1] : std::string("-")) + "-memscan", true);
                        std::lock_guard<std::mutex> g(k.ipc.mu);
                        stats_memscan(k, w.size() > 1 ? w[1].c_str() : "-");
                    }
                } else if (w[0] == "quit") {
                    finish(0, "script quit");
                }
                auto st = hidDev->stats();
                fprintf(stderr, "[glue] hid: %llu enqueued, %llu dropped, %llu notified, %llu without client\n",
                        (unsigned long long)st.enqueued, (unsigned long long)st.dropped, (unsigned long long)st.notified,
                        (unsigned long long)st.noClient);
            }
            if (stats::on && t >= next_tick) {   // IOSUSER_STATS: every 0.5 s
                next_tick += 0.5;
                stats_line("tick", "-", true);
            }
            if (!png_dir.empty() && png_every > 0 && t >= next_png) {
                next_png += png_every;
                uint64_t f = gfxDev->frames.load();
                if (f != last_frames) {
                    last_frames = f;
                    char name[64];
                    snprintf(name, sizeof name, "/frame-%04d-%06.1fs.png", png_n++, t);
                    disp->savePNG(png_dir + name);
                }
            }
            if (seconds > 0 && t >= seconds) finish(0, "time limit");
        }
    }).detach();

    // The root guest thread runs on its own host thread like every other guest thread; the host
    // main thread belongs to AppKit. Guest code never assumes it runs on the host main thread.
    {
        std::lock_guard<std::mutex> lk(k.ipc.mu);
        k.create_thread(*task, true, [ctx](cpu::Cpu& c) { c.load(ctx); });
    }
    auto wait_guest = [&] {
        {
            std::unique_lock<std::mutex> lk(k.ipc.mu);
            // The guest main thread may leave early (bsdthread_terminate); the task lives until exit().
            k.ipc.cv.wait(lk, [&] { return task->zombie; });
        }
        int st = task->wait_status;
        int code = (st & 0x7f) ? 128 + (st & 0x7f) : (st >> 8) & 0xff;
        char why[64];
        snprintf(why, sizeof why, "guest exited with %d", code);
        finish(code, why);
    };
    if (headless) {
        wait_guest();
    } else {
        std::thread(wait_guest).detach();
        display->run();  // until the window closes (or quit())
        finish(0, "window closed");
    }
    return 0;
}
