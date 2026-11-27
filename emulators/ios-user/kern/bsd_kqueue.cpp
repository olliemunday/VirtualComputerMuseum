// kqueue / kevent. A guest kqueue is a host kqueue (fd filters, signals, timers pass through,
// with 32-bit <-> 64-bit struct kevent translation) plus a list of EVFILT_MACHPORT knotes that
// are checked against the IPC state. A host EVFILT_USER event wakes a blocked kevent() whenever
// a message is queued anywhere (Ipc::on_enqueue) or the task exits. Host events are fetched no
// more than the guest's list can take (see sys_kevent): a fetched-and-dropped EV_DISPATCH or
// EV_CLEAR event is lost for good.
#include <sys/event.h>
#include <sys/time.h>
#include <unistd.h>

#include <cerrno>
#include <algorithm>
#include <cstdio>
#include <map>
#include <mutex>
#include <vector>

#include "kern/kernel.h"

namespace kern {
namespace {

constexpr uintptr_t kWakeIdent = 0x10c0de;
constexpr int16_t kFiltMachPort = -8;

#pragma pack(push, 4)
struct GKevent {  // armv7 struct kevent
    uint32_t ident;
    int16_t filter;
    uint16_t flags;
    uint32_t fflags;
    int32_t data;
    uint32_t udata;
};
#pragma pack(pop)
static_assert(sizeof(GKevent) == 20);

struct MachKnote { uint32_t name; uint16_t flags; uint32_t fflags; uint32_t udata; bool enabled = true; };
// EVFILT_SIGNAL / EVFILT_PROC: guest signals and pids are not host ones, so these are kept here
// and fired by the kernel's signal and exit paths.
struct SoftKnote {
    int16_t filter; uint32_t ident; uint16_t flags; uint32_t fflags; uint32_t udata; bool enabled = true;
    uint32_t pend_fflags = 0; int32_t data = 0; bool pending = false;
};
// A guest kqueue is two host kqueues: G (the guest-visible fd: guest fd filters, timers, plus a
// "ready" EVFILT_USER fired only when a Mach or soft knote has an event, so select()/poll() on
// the kqueue fd reports readable exactly when kevent() would return something) and W, private,
// on which a blocked kevent() waits: G readable or a wakeup (exit, signal kick).
// Host fd knotes (EVFILT_READ/WRITE/VNODE) are keyed by host fd, but XNU keys them by the guest fd
// and drops them when that fd is closed in the owning process. FdReg records which guest fd each
// host knote was registered through: it is the ident returned to the guest (a dup of the same host
// file must not answer for it), and closing that guest fd deletes the host knote (kq_fd_closed).
// Without this a pipe read end that a forked child still held kept firing EV_EOF into launchd with
// the udata of a job it had already freed (use after free: "pointer being freed/reallocated was
// not allocated" aborts in launchd).
struct FdReg { int gfd; int16_t filter; int hfd; };
struct Kq {
    Task* owner = nullptr; FdTable* fdt = nullptr; int w = -1;
    std::vector<MachKnote> mach; std::vector<SoftKnote> soft; std::vector<FdReg> regs;
};
constexpr uintptr_t kReadyIdent = 0x10c0df;

std::mutex g_mu;
std::map<int, Kq> g_kqs;  // host kqueue fd -> state

void trigger(int fd, uintptr_t ident) {
    struct kevent ev;
    EV_SET(&ev, ident, EVFILT_USER, 0, NOTE_TRIGGER, 0, nullptr);
    kevent(fd, &ev, 1, nullptr, 0, nullptr);
}
void wake_one(int fd) { trigger(fd, kReadyIdent); }   // soft knote fired: G becomes readable

// Is any enabled Mach knote of this kq ready? (Ipc::mu and g_mu held)
bool mach_any(Kq& kq) {
    if (!kq.owner || kq.owner->zombie) return false;
    for (auto& kn : kq.mach) {
        if (!kn.enabled) continue;
        ipc::Entry* e = kq.owner->space.find(kn.name);
        if (!e) continue;
        if ((e->type & ipc::TYPE_RECEIVE) && e->port && !e->port->queue.empty()) return true;
        if (e->type & ipc::TYPE_PORT_SET)
            for (ipc::Port* p : e->pset->members)
                if (!p->queue.empty()) return true;
    }
    return false;
}

// Ipc::on_enqueue (Ipc::mu held): a message was queued somewhere, or a task is exiting.
void on_enqueue() {
    std::lock_guard<std::mutex> g(g_mu);
    for (auto& [fd, kq] : g_kqs) {
        if (mach_any(kq)) trigger(fd, kReadyIdent);
        if (kq.owner && kq.owner->exiting) trigger(kq.w, kWakeIdent);
    }
}

void wake_all() {
    std::lock_guard<std::mutex> g(g_mu);
    for (auto& [fd, kq] : g_kqs) trigger(kq.w, kWakeIdent);
}

Ret sys_kqueue(Kernel& k, const uint32_t*) {
    int fd = kqueue();
    if (fd < 0) return Ret::fail(errno);
    int w = kqueue();
    struct kevent ev[2];
    EV_SET(&ev[0], kReadyIdent, EVFILT_USER, EV_ADD | EV_CLEAR, 0, 0, nullptr);
    kevent(fd, ev, 1, nullptr, 0, nullptr);
    EV_SET(&ev[0], (uintptr_t)fd, EVFILT_READ, EV_ADD, 0, 0, nullptr);
    EV_SET(&ev[1], kWakeIdent, EVFILT_USER, EV_ADD | EV_CLEAR, 0, 0, nullptr);
    kevent(w, ev, 2, nullptr, 0, nullptr);
    {
        std::lock_guard<std::mutex> g(g_mu);
        Kq q;
        q.owner = &k.task();
        q.fdt = &k.task().fds;
        q.w = w;
        g_kqs[fd] = q;
    }
    static std::once_flag once;
    std::call_once(once, [&] { k.ipc.on_enqueue = on_enqueue; });
    return Ret::ok(k.new_fd(fd, false, true));
}

// Pending soft events (g_mu held).
void soft_ready(Kq& kq, std::vector<GKevent>& out, size_t max) {
    for (auto& kn : kq.soft) {
        if (!kn.enabled || !kn.pending || out.size() >= max) continue;
        uint16_t fl = kn.flags;
        if (kn.filter == EVFILT_PROC && (kn.pend_fflags & NOTE_EXIT)) fl |= EV_EOF;
        out.push_back(GKevent{kn.ident, kn.filter, fl, kn.pend_fflags, kn.data, kn.udata});
        kn.pending = false;
        kn.pend_fflags = 0;
        kn.data = 0;
        if (kn.flags & (EV_ONESHOT | EV_DISPATCH)) kn.enabled = false;
    }
    kq.soft.erase(std::remove_if(kq.soft.begin(), kq.soft.end(), [](const SoftKnote& n) { return (n.flags & EV_ONESHOT) && !n.enabled; }), kq.soft.end());
}

// Pending EVFILT_MACHPORT events (Ipc::mu held).
void mach_ready(Kernel&, Kq& kq, std::vector<GKevent>& out, size_t max) {
    Task& t = *kq.owner;
    for (auto& kn : kq.mach) {
        if (!kn.enabled || out.size() >= max) continue;
        ipc::Entry* e = t.space.find(kn.name);
        if (!e) continue;
        ipc::Port* ready = nullptr;
        if (e->type & ipc::TYPE_RECEIVE) { if (!e->port->queue.empty()) ready = e->port.get(); }
        else if (e->type & ipc::TYPE_PORT_SET)
            for (ipc::Port* p : e->pset->members)
                if (!p->queue.empty()) { ready = p; break; }
        if (!ready) continue;
        // Like xnu-1504 filt_machport: data = the name of the port holding the message (a member
        // for a port set). libdispatch looks its source up by this name; with anything else it
        // never disables the knote and its manager thread spins on the same event.
        auto rn = t.space.rev.find(ready);
        GKevent ev{kn.name, kFiltMachPort, kn.flags, kn.fflags, (int32_t)(rn != t.space.rev.end() ? rn->second : kn.name), kn.udata};
        out.push_back(ev);
        if (kn.flags & EV_ONESHOT) kn.enabled = false;
        if (kn.flags & EV_DISPATCH) kn.enabled = false;
    }
}

// kevent(kq, changelist, nchanges, eventlist, nevents, const struct timespec* timeout)
Ret sys_kevent(Kernel& k, const uint32_t* a) {
    FileRef kqf = k.task().fds.get((int)a[0]);
    if (!kqf || !kqf->kqueue) return Ret::fail(EBADF);
    int kqfd = kqf->fd;
    {
        std::lock_guard<std::mutex> g(g_mu);
        if (!g_kqs.count(kqfd)) return Ret::fail(EBADF);
    }
    std::vector<GKevent> out;
    // Changes.
    for (uint32_t i = 0; i < a[2]; i++) {
        GKevent c;
        if (!k.mem().read(a[1] + 20 * i, &c, sizeof c)) return Ret::fail(EFAULT);
        if (k.trace) fprintf(stderr, "[kq] t%llu change ident %u filter %d flags 0x%x fflags 0x%x udata 0x%x\n", (unsigned long long)k.thread().tid, c.ident, c.filter, c.flags, c.fflags, c.udata);
        if (c.filter == kFiltMachPort) {
            std::lock_guard<std::mutex> g(g_mu);
            auto& v = g_kqs[kqfd].mach;
            auto it = std::find_if(v.begin(), v.end(), [&](const MachKnote& n) { return n.name == c.ident; });
            if (c.flags & EV_DELETE) { if (it != v.end()) v.erase(it); continue; }
            if (it == v.end()) {
                if (!(c.flags & EV_ADD)) continue;
                v.push_back(MachKnote{c.ident, c.flags, c.fflags, c.udata, true});
                it = v.end() - 1;
            }
            it->udata = c.udata;
            it->flags = c.flags & (EV_ONESHOT | EV_CLEAR | EV_DISPATCH);
            if (c.flags & EV_DISABLE) it->enabled = false;
            if (c.flags & (EV_ENABLE | EV_ADD)) it->enabled = !(c.flags & EV_DISABLE);
            if (c.flags & EV_RECEIPT) out.push_back(GKevent{c.ident, c.filter, (uint16_t)EV_ERROR, 0, 0, c.udata});
            continue;
        }
        if (c.filter == EVFILT_PROC || c.filter == EVFILT_SIGNAL) {
            int32_t err = 0;
            if (c.filter == EVFILT_PROC && (c.flags & EV_ADD)) {
                std::lock_guard<std::mutex> g(k.ipc.mu);
                Task* t = k.find_task((int)c.ident);
                if (!t || t->zombie) err = ESRCH;
            }
            if (!err) {
                std::lock_guard<std::mutex> g(g_mu);
                auto& v = g_kqs[kqfd].soft;
                auto it = std::find_if(v.begin(), v.end(), [&](const SoftKnote& n) { return n.filter == c.filter && n.ident == c.ident; });
                if (c.flags & EV_DELETE) { if (it != v.end()) v.erase(it); else err = ENOENT; }
                else {
                    if (it == v.end() && (c.flags & EV_ADD)) { v.push_back(SoftKnote{c.filter, c.ident}); it = v.end() - 1; }
                    if (it != v.end()) {
                        it->flags = c.flags & (EV_ONESHOT | EV_CLEAR | EV_DISPATCH);
                        it->fflags = c.fflags;
                        it->udata = c.udata;
                        if (c.flags & EV_DISABLE) it->enabled = false;
                        if (c.flags & (EV_ENABLE | EV_ADD)) it->enabled = !(c.flags & EV_DISABLE);
                    } else err = ENOENT;
                }
            }
            if (k.trace) fprintf(stderr, "[kq] %d soft knote %s %u flags 0x%x fflags 0x%x -> %d\n", k.task().pid, c.filter == EVFILT_PROC ? "proc" : "signal", c.ident, c.flags, c.fflags, err);
            if (err || (c.flags & EV_RECEIPT)) out.push_back(GKevent{c.ident, c.filter, (uint16_t)EV_ERROR, 0, err, c.udata});
            continue;
        }
        uintptr_t ident = c.ident;
        if (c.filter == EVFILT_READ || c.filter == EVFILT_WRITE || c.filter == EVFILT_VNODE) {
            int h = k.hfd(c.ident);
            if (h < 0) { out.push_back(GKevent{c.ident, c.filter, (uint16_t)EV_ERROR, 0, EBADF, c.udata}); continue; }
            ident = (uintptr_t)h;
        }
        struct kevent hc;
        EV_SET(&hc, ident, c.filter, c.flags | EV_RECEIPT, c.fflags, c.data, (void*)(uintptr_t)c.udata);
        struct kevent res;
        struct timespec zero = {0, 0};
        int n = kevent(kqfd, &hc, 1, &res, 1, &zero);
        int32_t err = (n == 1 && (res.flags & EV_ERROR)) ? (int32_t)res.data : (n < 0 ? errno : 0);
        if (err && k.trace) fprintf(stderr, "[kq] change ident %u filter %d -> error %d\n", c.ident, c.filter, err);
        if (c.filter == EVFILT_READ || c.filter == EVFILT_WRITE || c.filter == EVFILT_VNODE) {
            std::lock_guard<std::mutex> g(g_mu);
            auto& regs = g_kqs[kqfd].regs;
            auto it = std::find_if(regs.begin(), regs.end(), [&](const FdReg& r) { return r.gfd == (int)c.ident && r.filter == c.filter; });
            if (c.flags & EV_DELETE) { if (it != regs.end()) regs.erase(it); }
            else if (!err && (c.flags & EV_ADD)) {
                if (it == regs.end()) regs.push_back(FdReg{(int)c.ident, c.filter, (int)ident});
                else it->hfd = (int)ident;
            }
        }
        if (err || (c.flags & EV_RECEIPT)) out.push_back(GKevent{c.ident, c.filter, (uint16_t)EV_ERROR, 0, err, c.udata});
    }
    if (a[2]) {
        std::lock_guard<std::mutex> lk(k.ipc.mu);
        std::lock_guard<std::mutex> g(g_mu);
        if (mach_any(g_kqs[kqfd])) trigger(kqfd, kReadyIdent);
    }
    uint32_t max = a[4];
    if (k.trace) fprintf(stderr, "[kq] t%llu kevent(%d, nchanges %u, nevents %u) -> %zu receipts/errors\n", (unsigned long long)k.thread().tid, kqfd, a[2], max, out.size());
    if (max == 0 || !out.empty()) {
        for (size_t i = 0; i < out.size() && i < max; i++) k.mem().write(a[3] + 20 * i, &out[i], 20);
        return Ret::ok((int64_t)std::min<size_t>(out.size(), max));
    }
    bool has_timeout = a[5] != 0;
    struct timespec deadline_ts{};
    struct timeval start;
    gettimeofday(&start, nullptr);
    int64_t limit_ns = 0;
    if (has_timeout) {
        int32_t ts[2];
        k.mem().read(a[5], ts, 8);
        limit_ns = (int64_t)ts[0] * 1000000000 + ts[1];
    }
    Task& t = k.task();
    if (k.trace) fprintf(stderr, "[kq] t%llu kevent(%d) waiting (%s)\n", (unsigned long long)k.thread().tid, kqfd, has_timeout ? "timeout" : "forever");
    for (;;) {
        {
            std::lock_guard<std::mutex> lk(k.ipc.mu);
            std::lock_guard<std::mutex> g(g_mu);
            mach_ready(k, g_kqs[kqfd], out, max);
            soft_ready(g_kqs[kqfd], out, max);
        }
        // Guest-visible host events (never blocks), then wait on W if there is nothing yet.
        // Fetch exactly the room left: a host event fetched but not handed to the guest is lost for
        // good when its knote is EV_CLEAR or EV_DISPATCH (libdispatch read/write sources are
        // EV_DISPATCH and its manager waits with nevents = 1; a dropped read event left lockdownd
        // never reading a client request, and SpringBoard/DataMigrator blocked in select forever).
        // Only our kReadyIdent (or a stale knote) can take a slot without giving the guest an
        // event; then fetch once more for that slot. A level-triggered event the first fetch
        // already returned comes back: skip it. An EV_CLEAR one that fired again: merge it.
        struct timespec zero = {0, 0};
        struct Seen { uintptr_t ident; int16_t filter; size_t idx; };
        std::vector<Seen> seen;
        bool ate_ready = false;
        for (int pass = 0; pass < 2 && out.size() < max; pass++) {
        std::vector<struct kevent> hev(max - out.size());
        int n = kevent(kqfd, nullptr, 0, hev.data(), (int)hev.size(), &zero);
        if (n < 0 && errno != EINTR) return Ret::fail(errno);
        bool internal = false;
        for (int i = 0; i < n; i++) {
            if (hev[i].filter == EVFILT_USER && (hev[i].ident == kWakeIdent || hev[i].ident == kReadyIdent)) { internal = ate_ready = true; continue; }
            if (pass > 0) {
                auto sit = std::find_if(seen.begin(), seen.end(), [&](const Seen& s) { return s.ident == hev[i].ident && s.filter == hev[i].filter; });
                if (sit != seen.end()) {
                    if (hev[i].flags & EV_CLEAR) {
                        GKevent& o = out[sit->idx];
                        o.fflags |= hev[i].fflags;
                        o.data = hev[i].filter == EVFILT_TIMER ? o.data + (int32_t)hev[i].data : (int32_t)hev[i].data;
                        o.flags |= (uint16_t)(hev[i].flags & (EV_EOF | EV_ERROR));
                    }
                    continue;
                }
            }
            uint32_t ident = (uint32_t)hev[i].ident;
            if (hev[i].filter == EVFILT_READ || hev[i].filter == EVFILT_WRITE || hev[i].filter == EVFILT_VNODE) {
                int g = -1;
                {
                    std::lock_guard<std::mutex> gl(g_mu);
                    auto& regs = g_kqs[kqfd].regs;
                    auto it = std::find_if(regs.begin(), regs.end(), [&](const FdReg& r) { return r.hfd == (int)hev[i].ident && r.filter == hev[i].filter; });
                    if (it != regs.end()) {
                        g = it->gfd;
                        if (hev[i].flags & EV_ONESHOT) regs.erase(it);   // the host dropped it
                    }
                }
                if (g < 0) {
                    // No guest fd owns this host knote any more (missed close path): never hand the
                    // guest a stale udata. Delete it so a level-triggered EOF stops waking us.
                    fprintf(stderr, "[kq] pid %d: dropping stale host knote fd %d filter %d udata 0x%x\n", t.pid, (int)hev[i].ident, hev[i].filter, (uint32_t)(uintptr_t)hev[i].udata);
                    struct kevent d;
                    EV_SET(&d, hev[i].ident, hev[i].filter, EV_DELETE, 0, 0, nullptr);
                    kevent(kqfd, &d, 1, nullptr, 0, nullptr);
                    internal = true;
                    continue;
                }
                ident = (uint32_t)g;
            }
            GKevent e{ident, hev[i].filter, (uint16_t)(hev[i].flags & ~EV_RECEIPT), hev[i].fflags, (int32_t)hev[i].data, (uint32_t)(uintptr_t)hev[i].udata};
            seen.push_back({hev[i].ident, hev[i].filter, out.size()});
            out.push_back(e);
        }
        if (!internal || n < (int)hev.size()) break;   // drained, or every slot went to the guest
        }
        // kReadyIdent was consumed with nothing to show: a message may have been queued after
        // mach_ready ran (its trigger is now gone). Look again instead of blocking on W.
        if (out.empty() && ate_ready && !t.exiting && !k.thread().kicked) continue;
        struct timespec* tp = &zero;
        if (out.empty() && !t.exiting && !k.thread().kicked) {
            if (has_timeout) {
                struct timeval now;
                gettimeofday(&now, nullptr);
                int64_t el = ((int64_t)now.tv_sec - start.tv_sec) * 1000000000 + ((int64_t)now.tv_usec - start.tv_usec) * 1000;
                int64_t left = limit_ns - el;
                if (left < 0) left = 0;
                deadline_ts = {(time_t)(left / 1000000000), (long)(left % 1000000000)};
                tp = &deadline_ts;
            } else {
                tp = nullptr;
            }
            int w;
            {
                std::lock_guard<std::mutex> g(g_mu);
                w = g_kqs[kqfd].w;
            }
            struct kevent wev[4];
            kevent(w, nullptr, 0, wev, 4, tp);
        }
        if (!out.empty() || t.exiting) break;
        if (k.thread().kicked) return Ret::fail(EINTR);
        if (has_timeout && tp && tp->tv_sec == 0 && tp->tv_nsec == 0) break;
    }
    {
        // Events left over (max reached): keep G readable.
        std::lock_guard<std::mutex> lk(k.ipc.mu);
        std::lock_guard<std::mutex> g(g_mu);
        Kq& q = g_kqs[kqfd];
        bool more = mach_any(q);
        for (auto& kn : q.soft) more |= kn.enabled && kn.pending;
        if (more) trigger(kqfd, kReadyIdent);
    }
    for (size_t i = 0; i < out.size(); i++) k.mem().write(a[3] + 20 * i, &out[i], 20);
    if (k.trace) {
        fprintf(stderr, "[kq] kevent(%d) -> %zu events", kqfd, out.size());
        for (auto& e : out) fprintf(stderr, " {ident 0x%x filter %d flags 0x%x fflags 0x%x data %d}", e.ident, e.filter, e.flags, e.fflags, (int)e.data);
        fprintf(stderr, "\n");
    }
    return Ret::ok((int64_t)out.size());
}

}  // namespace

void kqueue_closed(int fd) {
    std::lock_guard<std::mutex> g(g_mu);
    auto it = g_kqs.find(fd);
    if (it == g_kqs.end()) return;
    if (it->second.w >= 0) close(it->second.w);
    g_kqs.erase(it);
}

void kq_fd_closed(FdTable* fdt, int gfd, int hostfd) {
    std::lock_guard<std::mutex> g(g_mu);
    for (auto& [fd, kq] : g_kqs) {
        if (kq.fdt != fdt) continue;
        for (size_t i = 0; i < kq.regs.size();) {
            FdReg r = kq.regs[i];
            if (r.gfd != gfd) { i++; continue; }
            kq.regs.erase(kq.regs.begin() + i);
            if (r.hfd != hostfd) continue;
            bool shared = std::any_of(kq.regs.begin(), kq.regs.end(), [&](const FdReg& o) { return o.hfd == r.hfd && o.filter == r.filter; });
            if (shared) continue;   // a dup of the same host file is still registered for this filter
            struct kevent d;
            EV_SET(&d, (uintptr_t)r.hfd, r.filter, EV_DELETE, 0, 0, nullptr);
            kevent(fd, &d, 1, nullptr, 0, nullptr);
        }
    }
}

void kq_post_signal(Task& t, int sig) {
    std::lock_guard<std::mutex> g(g_mu);
    for (auto& [fd, kq] : g_kqs) {
        if (kq.owner != &t) continue;
        bool hit = false;
        for (auto& kn : kq.soft)
            if (kn.filter == EVFILT_SIGNAL && kn.ident == (uint32_t)sig) { kn.pending = true; kn.data++; hit = true; }
        if (hit) wake_one(fd);
    }
}

void kq_post_proc(int pid, uint32_t note, int32_t data) {
    std::lock_guard<std::mutex> g(g_mu);
    for (auto& [fd, kq] : g_kqs) {
        bool hit = false;
        for (auto& kn : kq.soft)
            if (kn.filter == EVFILT_PROC && kn.ident == (uint32_t)pid && (kn.fflags & note)) {
                kn.pending = true; kn.pend_fflags |= note; kn.data = data; hit = true;
            }
        if (hit) wake_one(fd);
    }
}

void kq_wake_all() { wake_all(); }

void register_bsd_kqueue(SyscallTable& t) {
    t.bsd[362] = sys_kqueue;
    t.bsd[363] = sys_kevent;
}

}  // namespace kern
