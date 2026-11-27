#include "profile/profile.h"
#include "kern/kernel.h"
#include <thread>
#include <chrono>

#include <sys/mman.h>
#include <unistd.h>

#include <cerrno>
#include <chrono>
#include <cstdio>

#include "cpu/dynarmic_a32.h"
#include "kern/bootstrap.h"
#include "kern/iokit/registry.h"
#include "kern/sync.h"
#include "loader/macho.h"
#include "kern/stats.h"
#include <signal.h>
#include <algorithm>

namespace kern {

// ARM commpage (iOS 4 / 32-bit): fixed at 0x40000000 (dyld's __commpage_gettimeofday reads 0x40000040). Not mapped as guest memory: reads are
// served from here through the unmapped-read callback and each new offset is logged once.
static constexpr uint32_t kCommBase = 0x40000000;
static uint8_t g_commpage[0x1000];
static constexpr size_t kMaxThreads = 512;

static thread_local Thread* g_cur = nullptr;
static void kick_handler(int) {}
Thread* Kernel::current() { return g_cur; }

TraceFlag::operator bool() const {
    if (all) return true;
    static const char* only = getenv("IOSUSER_TRACE_EXE");
    if (!only || !*only) return false;
    Thread* th = Kernel::current();
    return th && th->task && th->task->exe.find(only) != std::string::npos;
}

Kernel::Kernel(Vfs& v, const SyscallTable& t, bool tr) : vfs(v), table(t), trace(tr), ipc(*this) {
    ipc.trace = tr;
    // Unmap records name the guest thread and its syscall (for mach_msg: the MIG id sent).
    mem::GuestMem::tag_hook = [] {
        Thread* th = g_cur;
        if (!th) return (uint64_t)0;
        int32_t what = th->in_sys;
        if (what == -31 && (th->sys_r[1] & 1) && th->task && th->task->mem) what = (int32_t)th->task->mem->r32(th->sys_r[0] + 20);
        return ((uint64_t)th->tid << 32) | (uint32_t)what;
    };
    // Known xnu (arm) commpage fields; values for one Cortex-A8 core.
    auto w16 = [](uint32_t off, uint16_t val) { memcpy(g_commpage + off, &val, 2); };
    auto w32 = [](uint32_t off, uint32_t val) { memcpy(g_commpage + off, &val, 4); };
    memcpy(g_commpage, "commpage 32-bit", 16);  // _COMM_PAGE_SIGNATURE
    w16(0x1e, 2);           // _COMM_PAGE_VERSION
    w32(0x20, 0x0000 | (1 << 9) | (1 << 8));  // _COMM_PAGE_CPU_CAPABILITIES: kHasNeon|kHasVfp-ish, 1 cpu
    *(g_commpage + 0x22) = 1;  // _COMM_PAGE_NCPUS
    w16(0x26, 64);          // _COMM_PAGE_CACHE_LINESIZE

    struct sigaction sa{};
    sa.sa_handler = kick_handler;   // no SA_RESTART: blocked host syscalls return EINTR
    sigaction(SIGUSR2, &sa, nullptr);
    std::lock_guard<std::mutex> g(ipc.mu);
    host_port = ipc.new_port("host", make_host_kobject(*this, false));
    host_priv_port = ipc.new_port("host_priv", make_host_kobject(*this, true));
    clock_port = ipc.new_port("clock", make_host_kobject(*this, false));
    registry = iokit::Registry::create(*this);
    io_main_port = registry->main_port();
    bootstrap = std::make_unique<Bootstrap>(*this);
    bootstrap_port = bootstrap->port();
    timers = std::make_unique<TimerService>(*this);
}

Kernel::~Kernel() { timers.reset(); }

const char* Kernel::mig_name(int id) const {
    auto it = table.mig_names.find(id);
    return it == table.mig_names.end() ? "?" : it->second;
}

Task* Kernel::create_task(mem::GuestMem* m, const std::string& exe, Task* parent, int pid) {
    // Ipc::mu held by the caller when parent != nullptr.
    std::unique_lock<std::mutex> g(ipc.mu, std::defer_lock);
    if (!parent) g.lock();
    auto t = std::make_unique<Task>();
    if (!pid) pid = next_pid++;
    else if (pid >= next_pid) next_pid = pid + 1;
    t->pid = pid;
    t->exe = exe;
    t->mem = m;
    t->monitor = cpu::make_exclusive_monitor(kMaxThreads);
    t->slots.assign(kMaxThreads, false);
    t->self = ipc.new_port("task", make_task_kobject(*this, t.get()));
    t->start_ns = (uint64_t)std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
    if (parent) {
        t->ppid = parent->pid;
        t->pgid = parent->pgid;
        t->cwd = parent->cwd;
        t->umask = parent->umask;
        t->uid = parent->uid; t->euid = parent->euid; t->gid = parent->gid; t->egid = parent->egid;
        // XNU fork/spawn: only the special ports carry over (bootstrap, ...).
        for (int i = 0; i < 8; i++) t->special[i] = parent->special[i];
        for (int i = 0; i < 32; i++) t->sig[i] = parent->sig[i];
    } else {
        t->ppid = pid == 1 ? 0 : 1;
        t->pgid = pid;
        // TASK_BOOTSTRAP_PORT: the stand-in. launchd as pid 1 creates its own root bootstrap
        // (its children inherit that); it still sees the stand-in as its parent, which only
        // receives its forwarded log lines (417). With a null port libSystem's mach_init skips
        // the clock port and launchd's sleep() spins on clock_get_time errors.
        t->special[4] = bootstrap_port;
        for (int fd = 0; fd < 3; fd++) t->fds.install_at(fd, std::make_shared<HostFile>(fd, true));
    }
    Task* raw = t.get();
    tasks.push_back(std::move(t));
    return raw;
}

int Kernel::new_fd(int hostfd, bool cloexec, bool kq) {
    auto f = std::make_shared<HostFile>(hostfd);
    f->kqueue = kq;
    return task().fds.install(f, 0, cloexec);
}

Task* Kernel::find_task(int pid) {
    for (auto& t : tasks)
        if (t->pid == pid && !t->reaped) return t.get();
    return nullptr;
}

bool Kernel::load_image(mem::GuestMem& m, const std::string& path, const std::vector<std::string>& argv,
                        const std::vector<std::string>& envp, cpu::Context& ctx, std::string& err, std::string* exe_out) {
    loader::Image main_img, dyld_img;
    std::string guest = vfs.canonical(path, current() ? task().cwd : "/");
    if (!loader::load_macho(m, vfs.resolve(guest), main_img, err)) return false;
    if (main_img.dylinker.empty()) { err = "static executables not supported"; return false; }
    if (!loader::load_macho(m, vfs.resolve(main_img.dylinker), dyld_img, err)) { err = "dyld: " + err; return false; }
    {
        static std::mutex cmu;
        std::lock_guard<std::mutex> g(cmu);
        if (!cache_template) {
            cache_template = std::make_unique<mem::GuestMem>();
            std::string e2;
            uint32_t b = loader::map_shared_cache(*cache_template, vfs.resolve("/System/Library/Caches/com.apple.dyld/dyld_shared_cache_armv7"), e2, &cache_hi);
            if (!b) fprintf(stderr, "ios-user: shared cache not mapped (%s); dyld will load dylibs itself\n", e2.c_str());
            cache_lo = b;
            shared_cache_base = b;
            if (b) patch_swp(*cache_template, cache_lo, cache_hi);
        }
    }
    if (cache_lo) m.cow_copy_from(*cache_template, cache_lo, cache_hi - cache_lo);
    const uint32_t stack_top = 0x2fe00000, stack_size = 1 << 20;
    // apple[0] is the bare executable path as given to exec.
    uint32_t sp = loader::build_stack(m, stack_top, stack_size, main_img.mach_header, argv, envp, {path});
    ctx = cpu::Context{};
    ctx.r[13] = sp;
    ctx.r[15] = dyld_img.entry & ~1u;
    ctx.cpsr = 0x10 | ((dyld_img.entry & 1) ? 0x20 : 0);
    if (exe_out) *exe_out = guest;
    if (trace)
        fprintf(stderr, "[load] %s mh=0x%08x entry=0x%08x dyld entry=0x%08x cache=0x%08x sp=0x%08x\n", guest.c_str(), main_img.mach_header,
                main_img.entry, dyld_img.entry, cache_lo, sp);
    return true;
}

Thread* Kernel::create_thread(Task& t, bool start, std::function<void(cpu::Cpu&)> init) {
    // start == true: new host thread, caller holds ipc.mu (main.cpp, bsdthread_create, fork, spawn).
    // start == false: set up on the calling host thread, which then calls run_current().
    auto th = std::make_unique<Thread>();
    Thread* raw = th.get();
    raw->task = &t;
    raw->tid = next_tid++;
    bool got_slot = false;
    for (size_t i = 0; i < t.slots.size() && !got_slot; i++)
        if (!t.slots[i]) { t.slots[i] = true; raw->slot = i; got_slot = true; raw->own_slot = true; }
    if (!got_slot)  // shared slot: exclusive monitor loses exclusivity between those threads
        fprintf(stderr, "ios-user: [%d %s] out of exclusive monitor slots (%zu threads)\n", t.pid, t.exe.c_str(), t.threads.size());
    raw->port = ipc.new_port("thread", make_thread_kobject(*this, raw));
    raw->main = !start;
    t.threads.push_back(raw);
    {
        std::lock_guard<std::mutex> g(threads_mu);
        all_threads.push_back(std::move(th));
    }

    auto setup = [this, raw, init, start] {
        g_cur = raw;
        raw->hthread = pthread_self();
        std::unique_ptr<cpu::Cpu> fresh;
        cpu::Cpu* c = nullptr;
        if (start && raw->own_slot) {
            // Reuse the Jit an exited thread left on this slot. It stays in the pool (where
            // invalidate() still reaches it) until it is published below. Only this thread
            // owns the slot, and task_died cannot clear the pool while this thread is listed.
            std::lock_guard<std::mutex> g(threads_mu);
            auto& sp = raw->task->spare_cpu;
            if (raw->slot < sp.size() && sp[raw->slot].second && sp[raw->slot].first == raw->task->mem) {
                c = sp[raw->slot].second.get();
                c->load(cpu::Context{});
                c->resume();
            }
        }
        if (!c) { fresh = cpu::make_dynarmic_a32(*raw->task->mem, trace, raw->task->monitor, raw->slot); c = fresh.get(); }
        c->on_svc = [this](uint32_t imm) { on_svc(imm); };
        c->insn_sink = stats::on ? &raw->task->insns : nullptr;
        c->on_unmapped_read = [this](uint32_t a, int s, uint64_t& o) { return on_unmapped_read(a, s, o); };
        cpu::Cpu* cp = c;
        c->on_fault = [this, cp](uint32_t pc, const char* what) {
            fprintf(stderr, "ios-user: [%d %s] guest fault (%s) at pc=0x%08x r0=%08x r1=%08x r2=%08x r3=%08x sp=%08x lr=%08x tid=%llu\n", task().pid,
                    task().exe.c_str(), what, pc, cp->reg(0), cp->reg(1), cp->reg(2), cp->reg(3), cp->reg(13), cp->reg(14),
                    (unsigned long long)current()->tid);
            print_frames(task(), cp->reg(7));
            uint32_t regs[6] = {cp->reg(0), cp->reg(1), cp->reg(2), cp->reg(3), cp->reg(13), pc};
            task().mem->print_unmaps(stderr, regs, 6);
            task().wait_status = 11;   // SIGSEGV
            exit_task(task(), 139, false);
        };
        for (int r = 0; r < 16; r++) c->set_reg(r, 0);
        init(*c);
        std::lock_guard<std::mutex> g(ipc.mu);
        {
            std::lock_guard<std::mutex> g2(threads_mu);
            raw->cpu = fresh ? std::move(fresh) : std::move(raw->task->spare_cpu[raw->slot].second);
        }
        if (raw->task->exiting) raw->cpu->halt();
    };
    if (start) {
        raw->host = std::thread([this, raw, setup] {
            { std::lock_guard<std::mutex> g(ipc.mu); }  // the creator holds the lock until it has finished (thread port name...)
            setup();
            run_current(*raw);
        });
        raw->host.detach();
    } else {
        setup();
    }
    return raw;
}

void Kernel::run_current(Thread& th) {
    for (;;) {
        th.cpu->run();
        if (th.task->exiting) break;
        if (th.exec_pending) {
            th.exec_pending = false;
            th.cpu->clear_cache();
            th.cpu->load(th.exec_ctx);
            th.cpu->resume();
            continue;
        }
        if (th.terminate) break;  // bsdthread_terminate / workqueue exit / killed by exec
        // Halted for a signal (kick) or by a stray halt: deliver what is pending and go on.
        th.cpu->resume();
        deliver_signals(th);
    }
    std::lock_guard<std::mutex> g(ipc.mu);
    th.done = true;
    Task& t = *th.task;
    auto& v = t.threads;
    v.erase(std::remove(v.begin(), v.end(), &th), v.end());
    {
        // Park the Jit for the next thread on this slot, or free it (code cache and all): a
        // finished thread's Jit used to live on in all_threads forever.
        std::lock_guard<std::mutex> g2(threads_mu);
        std::unique_ptr<cpu::Cpu> c = std::move(th.cpu);
        if (c && th.own_slot && !t.exiting && t.mem) {
            if (t.spare_cpu.size() < t.slots.size()) t.spare_cpu.resize(t.slots.size());
            auto& sp = t.spare_cpu[th.slot];
            if (!sp.second) sp = {t.mem, std::move(c)};
        }
        c.reset();
    }
    t.slots[th.slot] = false;
    if (th.port_dies && th.port) ipc.destroy_port(th.port);   // XNU ipc_thread_terminate
    if (v.empty() && !t.zombie) {
        if (!t.exiting.exchange(true)) t.wait_status = 0;
        task_died(t);
    }
    ipc.cv.notify_all();
}

void Kernel::exit_task(Task& t, int code, bool set_status) {
    std::lock_guard<std::mutex> g(ipc.mu);
    exit_task_locked(t, code, set_status);
}

void Kernel::exit_task_locked(Task& t, int code, bool set_status) {
    if (!t.exiting.exchange(true)) {
        t.exit_code = code;
        if (set_status) t.wait_status = (code & 0xff) << 8;
    }
    for (Thread* th : t.threads) {
        if (th->cpu) th->cpu->halt();
        if (th != current() && th->hthread) pthread_kill(th->hthread, SIGUSR2);
    }
    ipc.cv.notify_all();
    if (ipc.on_enqueue) ipc.on_enqueue();
}

void Kernel::kick(Thread& th) {
    th.kicked = true;
    if (&th == current()) return;   // delivered at the end of this syscall
    if (th.cpu) th.cpu->halt();
    if (&th != current() && th.hthread) pthread_kill(th.hthread, SIGUSR2);
    ipc.cv.notify_all();
}

void Kernel::join_threads(Task& t) {
    std::unique_lock<std::mutex> lk(ipc.mu);
    ipc.cv.wait_for(lk, std::chrono::seconds(2), [&] { return t.threads.empty(); });
}

void Kernel::invalidate(Task& t, uint32_t addr, uint32_t len) {
    // dynarmic's InvalidateCacheRange is safe from other threads (it locks and halts that Jit).
    std::lock_guard<std::mutex> g(threads_mu);
    for (auto& th : all_threads)
        if (th->task == &t && th->cpu && !th->done) th->cpu->invalidate(addr, len);
    for (auto& sp : t.spare_cpu)
        if (sp.second) sp.second->invalidate(addr, len);
}

bool Kernel::on_unmapped_read(uint32_t addr, int size, uint64_t& out) {
    if (addr >= kCommBase && addr + size <= kCommBase + 0x1000) {
        uint32_t off = addr - kCommBase;
        out = 0;
        memcpy(&out, g_commpage + off, size);
        std::lock_guard<std::mutex> g(comm_mu_);
        if (!commpage_logged_[off]) {
            commpage_logged_[off] = true;
            if (trace) fprintf(stderr, "[comm] read +0x%03x size %d -> 0x%llx (pc=0x%08x)\n", off, size, (unsigned long long)out, cpu().reg(15));
        }
        return true;
    }
    return false;
}

// dynarmic runs ARM SWP as a separate load and store, so it is not atomic. libSystem's
// _spin_lock / _spin_lock_try (the pthread list lock among others) are `swp r2, r1, [r0]`
// loops; with two threads a lost unlock leaves the lock held forever (both threads then
// spin in swtch_pri). Those two SWPs are rewritten to `svc #kSvcSwap`, served atomically.
//
// iOS 4 libSystem is uniprocessor code (the A4 has one core): OSMemoryBarrier is `bx lr` and
// _spin_unlock (OSSpinLockUnlock) is a plain `str r1, [r0]` with no barrier. Guest threads
// run truly in parallel on the weakly ordered arm64 host, so the unlock store could become
// visible before the critical section's own stores (and loads after it could be satisfied
// late): two threads then saw the same malloc magazine state (syslogd's tiny free-list
// checksum aborts). That store is rewritten to `svc #kSvcUnlock`, a host release store.
constexpr uint32_t kSvcSwap = 0x5a;
constexpr uint32_t kSvcUnlock = 0x5b;
constexpr uint32_t kSvcFence = 0x5c;   // OSMemoryBarrier: host fence, then return to lr
void Kernel::patch_swp(mem::GuestMem& m, uint32_t lo, uint32_t hi) {
    int n = 0, u = 0, f = 0;
    for (uint64_t a = lo; a + 12 <= hi; a += 4) {
        if (!m.is_mapped((uint32_t)a)) { a = (a | mem::kPageMask); continue; }
        uint32_t* w = (uint32_t*)m.ptr((uint32_t)a);
        // _OSMemoryBarrier: `bx lr`, directly followed by _OSAtomicEnqueue (ldrex r3,[r0] / str r3,[r1,r2]).
        // iOS 3 (7E18): followed by _OSAtomicAdd64 instead (push {r4,r5,r8,r9,lr} / ldrexd r4,[r2]).
        if (w[0] == 0xE12FFF1Eu && ((w[1] == 0xE1903F9Fu && w[2] == 0xE7813002u) || (w[1] == 0xE92D4330u && w[2] == 0xE1B24F9Fu))) {
            w[0] = 0xEF000000u | kSvcFence;
            f++;
        }
        if (w[0] == 0xE1002091u && (w[1] == 0xE3520000u /* cmp r2,#0 */ || w[1] == 0xE1C10002u /* bic r0,r1,r2 */)) {
            w[0] = 0xEF000000u | kSvcSwap;
            n++;
            // _spin_unlock follows _spin_lock_try: mov r1,#0 / str r1,[r0] / bx lr.
            if (w[1] == 0xE1C10002u)
                for (uint32_t o = 1; o < 8 && a + 4 * (o + 3) <= hi; o++)
                    if (w[o] == 0xE3A01000u && w[o + 1] == 0xE5801000u && w[o + 2] == 0xE12FFF1Eu) {
                        w[o + 1] = 0xEF000000u | kSvcUnlock;
                        u++;
                        break;
                    }
        }
    }
    const auto& po = profile::os();   // expected counts per OS build (profile/)
    if (trace || n != po.swp_sites || u != po.spin_unlock_sites || f != po.membarrier_sites)
        fprintf(stderr, "[kern] patched %d SWP spin-lock sites, %d spin-unlock, %d OSMemoryBarrier in the shared cache\n", n, u, f);
}

void Kernel::on_svc(uint32_t imm) {
    cpu::Cpu& c = cpu();
    if (imm == kSvcSwap) {  // swp r2, r1, [r0]
        uint32_t a = c.reg(0);
        if ((a & 3) || !mem().is_mapped(a)) { c.on_fault(c.reg(15), "swp"); return; }
        c.set_reg(2, __atomic_exchange_n((uint32_t*)mem().ptr(a), c.reg(1), __ATOMIC_SEQ_CST));
        return;
    }
    if (imm == kSvcFence) {
        __atomic_thread_fence(__ATOMIC_SEQ_CST);
        uint32_t lr = c.reg(14);
        c.set_cpsr((c.cpsr() & ~0x20u) | ((lr & 1) ? 0x20u : 0));
        c.set_reg(15, lr & ~1u);
        return;
    }
    if (imm == kSvcUnlock) {  // str r1, [r0] with release semantics (_spin_unlock)
        uint32_t a = c.reg(0);
        if ((a & 3) || !mem().is_mapped(a)) { c.on_fault(c.reg(15), "spin unlock"); return; }
        __atomic_store_n((uint32_t*)mem().ptr(a), c.reg(1), __ATOMIC_SEQ_CST);
        return;
    }
    if (imm != 0x80) {
        fprintf(stderr, "[kern] svc #0x%x (not 0x80) at pc=0x%08x\n", imm, c.reg(15));
        stop(128 + 5);
        return;
    }
    int32_t r12 = (int32_t)c.reg(12);
    if (r12 == (int32_t)0x80000000) { platform(c.reg(3)); return; }
    // IOSUSER_STATS: time every syscall/trap (kern/stats.h). The key is taken before dispatch
    // (registers change); the destructor records it on every return path.
    struct StatTimer {
        int key = 0; uint64_t t0 = 0;
        ~StatTimer() { if (t0) stats::sys_done(key, clock_gettime_nsec_np(CLOCK_UPTIME_RAW) - t0); }
    } stat_timer;
    if (stats::on) {
        stats::svc80.fetch_add(1, std::memory_order_relaxed);
        int key = r12 ? r12 : (int32_t)c.reg(0);
        if (key == -31 && (c.reg(1) & 2)) key = -310;   // mach_msg_trap with MACH_RCV_MSG
        stat_timer.key = key;
        stat_timer.t0 = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
    }
    Thread& cur = thread();
    for (int i = 0; i < 7; i++) cur.sys_r[i] = c.reg(i);
    cur.sys_r[7] = c.reg(8);
    cur.sys_pc = c.reg(15); cur.sys_lr = c.reg(14); cur.sys_r7 = c.reg(7);
    cur.in_sys = r12 ? r12 : 0x10000 + (int32_t)c.reg(0);
    struct Clear { Thread& t; ~Clear() { t.in_sys = 0; } } clear{cur};
    if (r12 < 0) {
        mach_trap(r12);
        if (!task().exiting && (current()->kicked || task().sigpending)) deliver_signals(thread());
        return;
    }
    uint32_t a[8];
    if (r12 == 0) {  // indirect: number in r0, args shifted by one register
        uint32_t num = c.reg(0);
        a[0] = c.reg(1); a[1] = c.reg(2); a[2] = c.reg(3); a[3] = c.reg(4);
        a[4] = c.reg(5); a[5] = c.reg(6); a[6] = c.reg(8); a[7] = 0;
        bsd((int)num, a);
        return;
    }
    a[0] = c.reg(0); a[1] = c.reg(1); a[2] = c.reg(2); a[3] = c.reg(3);
    a[4] = c.reg(4); a[5] = c.reg(5); a[6] = c.reg(6); a[7] = c.reg(8);
    bsd(r12, a);
}

static const char* name_of(const std::map<int, const char*>& m, int n);

void Kernel::print_frames(Task& t, uint32_t fp) {
    fprintf(stderr, "[frames]");
    for (int i = 0; i < 24 && fp && !(fp & 3) && t.mem && t.mem->is_mapped(fp); i++) {
        uint32_t next = t.mem->r32(fp), lr = t.mem->r32(fp + 4);
        uint32_t base = 0;
        if (lr < 0x30000000u)   // outside the shared cache: find the image's mach header
            for (uint32_t a = lr & ~0xfffu, n = 0; a && n < 1024; a -= 0x1000, n++)
                if (t.mem->is_mapped(a) && t.mem->r32(a) == 0xfeedfaceu) { base = a; break; }
        if (base) fprintf(stderr, " 0x%08x(img 0x%x+0x%x)", lr, base, lr - base);
        else fprintf(stderr, " 0x%08x", lr);
        if (next <= fp) break;
        fp = next;
    }
    fprintf(stderr, "\n");
}

void Kernel::dump_threads() {
    std::unique_lock<std::mutex> lk(ipc.mu, std::defer_lock);
    for (int i = 0; i < 50 && !lk.try_lock(); i++) std::this_thread::sleep_for(std::chrono::milliseconds(10));
    for (auto& tp : tasks) {
        Task& t = *tp;
        if (t.zombie || !t.mem) continue;
        fprintf(stderr, "[dump] pid %d %s (%zu threads)\n", t.pid, t.exe.c_str(), t.threads.size());
        if (const char* dm = getenv("IOSUSER_DUMP_MEM")) {   // "hexaddr:len,..." words of guest memory
            std::string spec(dm);
            size_t pos = 0;
            while (pos < spec.size()) {
                size_t e = spec.find(',', pos);
                std::string one = spec.substr(pos, e == std::string::npos ? std::string::npos : e - pos);
                pos = e == std::string::npos ? spec.size() : e + 1;
                bool deref = !one.empty() && one[0] == '*';   // "*addr:len": dump at the pointer stored at addr
                uint32_t addr = (uint32_t)strtoul(one.c_str() + (deref ? 1 : 0), nullptr, 16);
                if (deref) addr = t.mem->r32(addr);
                size_t c = one.find(':');
                uint32_t len = c == std::string::npos ? 16 : (uint32_t)strtoul(one.c_str() + c + 1, nullptr, 0);
                fprintf(stderr, "[dump]   mem %08x:", addr);
                for (uint32_t o = 0; o < len; o += 4) fprintf(stderr, " %08x", t.mem->r32(addr + o));
                fprintf(stderr, "\n");
            }
        }
        for (Thread* th : t.threads) {
            int32_t n = th->in_sys.load();
            if (!n) { fprintf(stderr, "[dump]   t%llu running\n", (unsigned long long)th->tid); continue; }
            const char* nm = n < 0 ? "mach" : name_of(table.bsd_names, n >= 0x10000 ? n - 0x10000 : n);
            fprintf(stderr, "[dump]   t%llu %s %d(0x%x, 0x%x, 0x%x, 0x%x, 0x%x, 0x%x) pc=0x%08x lr=0x%08x", (unsigned long long)th->tid, nm, n,
                    th->sys_r[0], th->sys_r[1], th->sys_r[2], th->sys_r[3], th->sys_r[4], th->sys_r[5], th->sys_pc, th->sys_lr);
            if (n == -31 && (th->sys_r[1] & 2) && lk.owns_lock()) {
                uint32_t rn = th->sys_r[4];
                ipc::Entry* e = t.space.find(rn);
                if (e && e->port) fprintf(stderr, " rcv %s#%llu", e->port->label.c_str(), (unsigned long long)e->port->serial);
                else if (e && e->pset) fprintf(stderr, " rcv pset(%zu)", e->pset->members.size());
                if (th->sys_r[1] & 1) fprintf(stderr, " send id %d", (int32_t)t.mem->r32(th->sys_r[0] + 20));
            }
            fprintf(stderr, "\n");
            print_frames(t, th->sys_r7);
        }
    }
}

static const char* name_of(const std::map<int, const char*>& m, int n) {
    auto it = m.find(n);
    return it == m.end() ? "?" : it->second;
}

void Kernel::bsd(int num, const uint32_t* a) {
    auto it = table.bsd.find(num);
    Ret r;
    cpu::Cpu& c = cpu();
    if (it == table.bsd.end()) {
        fprintf(stderr, "[bsd] [%d] UNIMPLEMENTED %d %s(0x%x, 0x%x, 0x%x, 0x%x, 0x%x) lr=0x%08x -> ENOSYS\n", task().pid, num,
                name_of(table.bsd_names, num), a[0], a[1], a[2], a[3], a[4], c.reg(14));
        r = Ret::fail(ENOSYS);
    } else {
        r = it->second(*this, a);
        if (trace)
            fprintf(stderr, "[bsd] %d/t%llu %s(0x%x, 0x%x, 0x%x, 0x%x) = %lld%s%s\n", task().pid, (unsigned long long)thread().tid,
                    name_of(table.bsd_names, num), a[0], a[1], a[2], a[3], (long long)r.val, r.err ? " errno=" : "",
                    r.err ? strerror(r.err) : "");
    }
    if (task().exiting) return;
    if (!r.keep) {
        if (r.err) {
            c.set_reg(0, (uint32_t)r.err);
            c.set_carry(true);
        } else {
            c.set_reg(0, (uint32_t)r.val);
            if (r.wide) c.set_reg(1, (uint32_t)((uint64_t)r.val >> 32));
            c.set_carry(false);
        }
    }
    if (current()->kicked || task().sigpending) deliver_signals(thread());
}

void Kernel::platform(uint32_t r3) {
    cpu::Cpu& c = cpu();
    switch (r3) {
    case 0:  // icache invalidate (addr r0, len r1)
    case 1:  // dcache flush
        invalidate(task(), c.reg(0), c.reg(1));
        break;
    case 2:  // thread_set_cthread_self
        c.set_tls(c.reg(0));
        if (trace) fprintf(stderr, "[plat] t%llu set_cthread_self 0x%08x\n", (unsigned long long)thread().tid, c.reg(0));
        break;
    case 3:  // get cthread self
        c.set_reg(0, c.tls());
        break;
    default:
        fprintf(stderr, "[plat] UNIMPLEMENTED platform call r3=%u\n", r3);
    }
}

uint32_t Kernel::do_mmap(uint32_t addr, uint32_t len, uint32_t prot, uint32_t flags, int gfd, int64_t off, int& err) {
    // gfd is a guest fd (-1 for anonymous).
    const uint32_t MAP_SHARED_ = 1, MAP_FIXED_ = 0x10, MAP_ANON_ = 0x1000;
    err = 0;
    if (len == 0) { err = EINVAL; return 0; }
    Task& t = task();
    mem::GuestMem& m = *t.mem;
    bool anon = (flags & MAP_ANON_) || gfd < 0;
    int fd = anon ? -1 : t.fds.host(gfd);
    if (!anon && fd < 0) { err = EBADF; return 0; }
    uint32_t alen = (len + mem::kPageMask) & ~mem::kPageMask;
    uint32_t where;
    bool shared = (flags & MAP_SHARED_) != 0;
    {
        std::lock_guard<std::recursive_mutex> g(m.mu);
        if (flags & MAP_FIXED_) {
            where = addr & ~mem::kPageMask;
        } else if (shared) {
            where = m.find_free_aligned(alen, t.mmap_hint);
            if (!where) { err = ENOMEM; return 0; }
        } else {
            where = (addr && m.range_free(addr & ~mem::kPageMask, alen)) ? (addr & ~mem::kPageMask) : m.find_free(alen, t.mmap_hint);
            if (!where) { err = ENOMEM; return 0; }
        }
        // MAP_SHARED: really shared host pages (across fork, and between tasks mapping the same file).
        bool done = false;
        if (shared) done = anon ? m.map_shared_anon(where, alen, (uint8_t)(prot & 7)) : m.map_shared_file(where, alen, (uint8_t)(prot & 7), fd, off);
        if (shared && !done && trace) fprintf(stderr, "[mm] MAP_SHARED at 0x%x: no host-shared mapping (alignment or mmap failure), private copy\n", where);
        if (done && stats::on && !anon) stats::fd_read(fd, off, alen, true);   // length only (upper bound)
        if (done) { invalidate(t, where, alen); return where; }
        m.map(where, alen, (uint8_t)(prot & 7));
    }
    invalidate(t, where, alen);
    if (!anon) {
        ssize_t n = pread(fd, m.ptr(where), len, off);
        if (n < 0) { err = errno; m.unmap(where, alen); return 0; }
        if (stats::on) stats::fd_read(fd, off, n);
    }
    return where;
}

}  // namespace kern
