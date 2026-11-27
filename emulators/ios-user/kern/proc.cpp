// Processes: fork / vfork / posix_spawn / execve / wait4 / kill, task death and zombies,
// process groups, signal delivery (ARM sigframe + sigreturn) and ITIMER_REAL.
//
// Every guest process is a Task in this host process. fork copies the parent's address space
// copy-on-write (one mach_vm_remap of the 4 GB reservation; MAP_SHARED regions stay shared),
// shares the open file descriptions, and carries only the special ports over (XNU rules).
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <cerrno>
#include <cstring>
#include <chrono>
#include <cstdio>
#include <thread>

#include "kern/kernel.h"

namespace kern {

namespace {

constexpr int kSIGKILL = 9, kSIGCHLD = 20, kSIGALRM = 14, kSIGSTOP = 17;
constexpr uint32_t kSA_ONSTACK = 1, kSA_RESETHAND = 4, kSA_NODEFER = 0x10, kSA_SIGINFO = 0x40;

uint64_t now_ns() {
    return (uint64_t)std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

std::vector<std::string> read_strv(Kernel& k, uint32_t a) {
    std::vector<std::string> v;
    if (!a) return v;
    for (int i = 0; i < 4096; i++) {
        uint32_t p = k.mem().r32(a + 4 * i);
        if (!p) break;
        v.push_back(k.mem().read_cstr(p, 65536));
    }
    return v;
}

bool is_default_ignored(int sig) { return sig == kSIGCHLD || sig == 16 /*URG*/ || sig == 28 /*WINCH*/ || sig == 29 /*INFO*/ || sig == 19 /*CONT*/; }
bool is_default_stop(int sig) { return sig == kSIGSTOP || sig == 18 || sig == 21 || sig == 22; }

// exec semantics for signal handlers: caught signals go back to the default.
void reset_caught(Task& t) {
    for (auto& s : t.sig)
        if (s.handler > 1) s = SigAction{};
}

std::string strv_join(const std::vector<std::string>& v) {
    std::string s;
    for (auto& x : v) { if (!s.empty()) s += ' '; s += x; }
    return s;
}

// --- fork ---
Ret do_fork(Kernel& k, bool vfork) {
    Task& p = k.task();
    auto t0 = now_ns();
    auto m = std::make_unique<mem::GuestMem>();
    m->fork_from(*p.mem);
    cpu::Context ctx;
    k.cpu().save(ctx);
    ctx.cpsr &= ~(1u << 29);   // carry clear: success
    ctx.r[1] = 1;              // libSystem's fork stub: r1 != 0 in the child
    std::unique_lock<std::mutex> lk(k.ipc.mu);
    Task* c = k.create_task(m.get(), p.exe, &p);
    c->own_mem = std::move(m);
    c->fds.copy_from(p.fds, true);
    c->threadstart = p.threadstart;
    c->wqthread = p.wqthread;
    c->pthsize = p.pthsize;
    c->mmap_hint = p.mmap_hint;
    ctx.r[0] = (uint32_t)c->pid;
    uint32_t mask = k.thread().sigmask;
    Thread* nt = k.create_thread(*c, true, [ctx](cpu::Cpu& cc) { cc.load(ctx); });
    nt->sigmask = mask;
    auto us = (now_ns() - t0) / 1000;
    fprintf(stderr, "[proc] %d %s: %s -> child pid %d (%llu us)\n", p.pid, p.exe.c_str(), vfork ? "vfork" : "fork", c->pid, (unsigned long long)us);
    return Ret::ok64((int64_t)(uint32_t)c->pid);   // r1 = 0 in the parent
}
Ret sys_fork(Kernel& k, const uint32_t*) { return do_fork(k, false); }
Ret sys_vfork(Kernel& k, const uint32_t*) { return do_fork(k, true); }

// --- exec in place ---
Ret exec_in_place(Kernel& k, const std::string& path, const std::vector<std::string>& argv, const std::vector<std::string>& envp,
                  const char* how) {
    Task& t = k.task();
    Thread& me = k.thread();
    std::string guest = k.vfs.canonical(path, t.cwd);
    struct stat st;
    std::string host = k.vfs.resolve(guest);
    if (stat(host.c_str(), &st) < 0) return Ret::fail(errno);
    if (!S_ISREG(st.st_mode)) return Ret::fail(EACCES);
    {
        int fd = open(host.c_str(), O_RDONLY);
        uint32_t magic = 0;
        if (fd >= 0) { pread(fd, &magic, 4, 0); close(fd); }
        if (magic != 0xfeedface && magic != 0xbebafeca) return Ret::fail(ENOEXEC);
    }
    // Stop every other thread of the task.
    {
        std::unique_lock<std::mutex> lk(k.ipc.mu);
        for (Thread* th : t.threads)
            if (th != &me) {
                th->terminate = true;
                if (th->cpu) th->cpu->halt();
                if (th->hthread) pthread_kill(th->hthread, SIGUSR2);
            }
        k.ipc.cv.notify_all();
        k.ipc.cv.wait_for(lk, std::chrono::seconds(2), [&] { return t.threads.size() == 1; });
    }
    t.mem->clear();
    k.invalidate(t, 0, 0xffffffffu);
    cpu::Context ctx;
    std::string err, exe;
    if (!k.load_image(*t.mem, guest, argv, envp, ctx, err, &exe)) {
        fprintf(stderr, "[proc] %d: %s %s failed after the old image was dropped: %s\n", t.pid, how, guest.c_str(), err.c_str());
        k.exit_task(t, 127);
        return Ret::none();
    }
    fprintf(stderr, "[proc] %d %s: %s %s\n", t.pid, t.exe.c_str(), how, strv_join(argv).c_str());
    if (getenv("IOSUSER_TRACE_ENV")) fprintf(stderr, "[proc] %d env: %s\n", t.pid, strv_join(envp).c_str());
    {
        std::lock_guard<std::mutex> g(k.ipc.mu);
        t.exe = exe;
        reset_caught(t);
        t.threadstart = t.wqthread = t.pthsize = 0;
        t.wq_open = false;
        t.wq_items.clear();
        t.mmap_hint = 0x00100000;
    }
    t.fds.copy_from(t.fds, false);   // drop close-on-exec fds and kqueues
    me.exec_ctx = ctx;
    me.exec_pending = true;
    k.cpu().halt();
    return Ret::none();
}

Ret sys_execve(Kernel& k, const uint32_t* a) {
    std::string path = k.str(a[0]);
    return exec_in_place(k, path, read_strv(k, a[1]), read_strv(k, a[2]), "execve");
}

// --- posix_spawn(pid_t* pid, const char* path, struct _posix_spawn_args_desc* ad, char** argv, char** envp) ---
// _posix_spawn_args_desc (ILP32): {u32 attr_size; attrp; u32 file_actions_size; fap; u32 port_actions_size; pap}
// _posix_spawnattr: {short flags; sigset_t sigdefault @4; sigset_t sigmask @8; pid_t pgroup @12; cpu_type_t binprefs[4] @16; ...}
// _posix_spawn_file_actions: {int alloc; int count; actions[]}, action = {int type; int fd; int oflag; mode_t mode; char path[1024]}
// _posix_spawn_port_actions: {int alloc; int count; {int type; mach_port_t port; u32 mask; int which}[]}
Ret sys_posix_spawn(Kernel& k, const uint32_t* a) {
    Task& p = k.task();
    std::string path = k.str(a[1]);
    std::vector<std::string> argv = read_strv(k, a[3]), envp = read_strv(k, a[4]);
    uint32_t ad[6] = {};
    if (a[2]) k.mem().read(a[2], ad, sizeof ad);
    uint16_t flags = 0;
    uint32_t sigdef = 0, sigmask = k.thread().sigmask;
    int32_t pgroup = 0;
    if (ad[1]) {
        flags = (uint16_t)k.mem().r32(ad[1]);
        sigdef = k.mem().r32(ad[1] + 4);
        if (flags & 8) sigmask = k.mem().r32(ad[1] + 8);
        pgroup = (int32_t)k.mem().r32(ad[1] + 12);
    }
    if (k.trace) fprintf(stderr, "[proc] posix_spawn %s flags 0x%x fa %u@0x%x pa %u@0x%x\n", path.c_str(), flags, ad[2], ad[3], ad[4], ad[5]);
    if (flags & 0x40) return exec_in_place(k, path, argv, envp, "posix_spawn(SETEXEC)");
    auto m = std::make_unique<mem::GuestMem>();
    cpu::Context ctx;
    std::string err, exe;
    {
        struct stat st;
        if (stat(k.vfs.resolve(path, p.cwd).c_str(), &st) < 0) return Ret::fail(errno);
    }
    if (!k.load_image(*m, path, argv, envp, ctx, err, &exe)) {
        fprintf(stderr, "[proc] %d: posix_spawn %s: %s\n", p.pid, path.c_str(), err.c_str());
        return Ret::fail(ENOEXEC);
    }
    std::unique_lock<std::mutex> lk(k.ipc.mu);
    Task* c = k.create_task(m.get(), exe, &p);
    c->own_mem = std::move(m);
    c->fds.copy_from(p.fds, true);
    if (flags & 2) c->pgid = pgroup ? pgroup : c->pid;
    // File actions, in order, in the child's table.
    if (ad[3]) {
        uint32_t alloc = k.mem().r32(ad[3]), count = k.mem().r32(ad[3] + 4);
        uint32_t stride = alloc ? (ad[2] - 8) / alloc : 0;
        for (uint32_t i = 0; i < count && stride; i++) {
            uint32_t act = ad[3] + 8 + i * stride;
            uint32_t type = k.mem().r32(act), fd = k.mem().r32(act + 4);
            switch (type) {
            case 0: {  // PSFA_OPEN
                int oflag = (int)k.mem().r32(act + 8);
                uint16_t mode = (uint16_t)k.mem().r32(act + 12);
                std::string gp = k.mem().read_cstr(act + 14, 1024);
                bool wr = (oflag & (O_WRONLY | O_RDWR | O_CREAT | O_TRUNC | O_APPEND)) != 0;
                std::string hp = wr ? k.vfs.resolve_write(gp, c->cwd) : k.vfs.resolve(gp, c->cwd);
                int hfd = open(hp.c_str(), oflag & ~O_CLOEXEC, mode);
                if (k.trace || hfd < 0) fprintf(stderr, "[proc] spawn file action open(%s, 0x%x) -> fd %u%s\n", gp.c_str(), oflag, fd, hfd < 0 ? " FAILED" : "");
                if (hfd >= 0) c->fds.install_at((int)fd, std::make_shared<HostFile>(hfd));
                break;
            }
            case 1: c->fds.close((int)fd); break;   // PSFA_CLOSE
            case 2: {                                // PSFA_DUP2
                uint32_t nfd = k.mem().r32(act + 8);
                if (auto f = c->fds.get((int)fd)) c->fds.install_at((int)nfd, f);
                break;
            }
            case 3: {                                // PSFA_INHERIT
                std::lock_guard<std::mutex> g(c->fds.mu);
                if (fd < c->fds.v.size()) c->fds.v[fd].cloexec = false;
                break;
            }
            default: fprintf(stderr, "[proc] spawn: unknown file action %u\n", type);
            }
        }
    }
    c->fds.copy_from(c->fds, false);   // exec: drop close-on-exec
    // Port actions: special ports from the parent's name space.
    if (ad[5]) {
        uint32_t count = k.mem().r32(ad[5] + 4);
        for (uint32_t i = 0; i < count; i++) {
            uint32_t pa = ad[5] + 8 + 16 * i;
            uint32_t type = k.mem().r32(pa), name = k.mem().r32(pa + 4), which = k.mem().r32(pa + 12);
            ipc::Entry* e = p.space.find(name);
            if (type == 0 && which < 8) {   // PSPA_SPECIAL
                c->special[which] = (e && e->port) ? e->port : nullptr;
                if (k.trace) fprintf(stderr, "[proc] spawn port action special %u = 0x%x (%s)\n", which, name, e && e->port ? e->port->label.c_str() : "null");
            } else if (k.trace) {
                fprintf(stderr, "[proc] spawn port action type %u (ignored)\n", type);
            }
        }
    }
    for (int s = 1; s < 32; s++)
        if (sigdef & (1u << (s - 1))) c->sig[s] = SigAction{};
    reset_caught(*c);
    Thread* nt = k.create_thread(*c, true, [ctx](cpu::Cpu& cc) { cc.load(ctx); });
    nt->sigmask = sigmask;
    if (flags & 0x80) fprintf(stderr, "[proc] spawn: POSIX_SPAWN_START_SUSPENDED not supported (started running)\n");
    fprintf(stderr, "[proc] %d %s: posix_spawn -> pid %d: %s\n", p.pid, p.exe.c_str(), c->pid, strv_join(argv).c_str());
    int32_t pid = c->pid;
    lk.unlock();
    if (a[0]) k.mem().w32(a[0], (uint32_t)pid);
    return Ret::ok(0);
}

// --- wait4(pid, int* status, options, struct rusage* ru) ---
Ret sys_wait4(Kernel& k, const uint32_t* a) {
    Task& me = k.task();
    int32_t pid = (int32_t)a[0];
    uint32_t options = a[2];
    std::unique_lock<std::mutex> lk(k.ipc.mu);
    for (;;) {
        bool have = false;
        Task* z = nullptr;
        for (auto& tp : k.tasks) {
            Task* t = tp.get();
            if (t->ppid != me.pid || t->reaped || t == &me) continue;
            if (pid > 0 && t->pid != pid) continue;
            if (pid == 0 && t->pgid != me.pgid) continue;
            if (pid < -1 && t->pgid != -pid) continue;
            have = true;
            if (t->zombie) { z = t; break; }
        }
        if (z) {
            int st = z->wait_status;
            if (!(options & 0x20 /* WNOWAIT */)) z->reaped = true;
            int zp = z->pid;
            lk.unlock();
            if (a[1]) k.mem().w32(a[1], (uint32_t)st);
            if (a[3]) { uint8_t ru[72] = {}; k.mem().write(a[3], ru, sizeof ru); }
            if (k.trace) fprintf(stderr, "[proc] %d: wait4 -> pid %d status 0x%x\n", me.pid, zp, st);
            return Ret::ok(zp);
        }
        if (!have) return Ret::fail(ECHILD);
        if (options & 1) return Ret::ok(0);   // WNOHANG
        if (me.exiting || k.thread().kicked) return Ret::fail(EINTR);
        k.ipc.cv.wait(lk);
    }
}

Ret sys_getpid(Kernel& k, const uint32_t*) { return Ret::ok(k.task().pid); }
Ret sys_getppid(Kernel& k, const uint32_t*) { return Ret::ok(k.task().ppid); }
Ret sys_getpgrp(Kernel& k, const uint32_t*) { return Ret::ok(k.task().pgid); }
Ret sys_setsid(Kernel& k, const uint32_t*) { k.task().pgid = k.task().pid; return Ret::ok(k.task().pid); }
Ret sys_getsid(Kernel& k, const uint32_t*) { return Ret::ok(k.task().pgid); }
Ret sys_setpgid(Kernel& k, const uint32_t* a) {
    std::lock_guard<std::mutex> g(k.ipc.mu);
    Task* t = a[0] ? k.find_task((int)a[0]) : &k.task();
    if (!t) return Ret::fail(ESRCH);
    t->pgid = a[1] ? (int)a[1] : t->pid;
    return Ret::ok(0);
}
Ret sys_getpgid(Kernel& k, const uint32_t* a) {
    std::lock_guard<std::mutex> g(k.ipc.mu);
    Task* t = a[0] ? k.find_task((int)a[0]) : &k.task();
    return t ? Ret::ok(t->pgid) : Ret::fail(ESRCH);
}

// kill(pid, sig, posix)
Ret sys_kill(Kernel& k, const uint32_t* a) {
    int32_t pid = (int32_t)a[0];
    int sig = (int)a[1];
    if (sig < 0 || sig >= 32) return Ret::fail(EINVAL);
    std::lock_guard<std::mutex> g(k.ipc.mu);
    Task& me = k.task();
    std::vector<Task*> targets;
    for (auto& tp : k.tasks) {
        Task* t = tp.get();
        if (t->zombie || t->reaped) continue;
        if (pid > 0 ? t->pid == pid : pid == 0 ? t->pgid == me.pgid : pid == -1 ? (t->pid != 1 && t != &me) : t->pgid == -pid)
            targets.push_back(t);
    }
    if (targets.empty()) return Ret::fail(ESRCH);
    if (k.trace || sig) fprintf(stderr, "[sig] %d: kill(%d, %d) -> %zu task(s)\n", me.pid, pid, sig, targets.size());
    if (sig)
        for (Task* t : targets) k.post_signal(*t, sig);
    return Ret::ok(0);
}

// __pthread_kill(thread port, sig): delivered to the task, preferring that thread.
Ret sys_pthread_kill(Kernel& k, const uint32_t* a) {
    std::lock_guard<std::mutex> g(k.ipc.mu);
    if (a[1] == 0) return Ret::ok(0);
    k.post_signal(k.task(), (int)a[1]);
    return Ret::ok(0);
}

// sigsuspend(mask): wait for a signal with a temporary mask. The handler frame (built at the end
// of this syscall) saves the caller's mask, so sigreturn restores it.
Ret sys_sigsuspend(Kernel& k, const uint32_t* a) {
    Thread& th = k.thread();
    uint32_t old = th.sigmask;
    th.sigmask = a[0] & ~((1u << 8) | (1u << 16));
    std::unique_lock<std::mutex> lk(k.ipc.mu);
    while (!(k.task().sigpending & ~th.sigmask) && !k.task().exiting) k.ipc.cv.wait(lk);
    th.has_restore = true;
    th.restore_mask = old;
    return Ret::fail(EINTR);
}

// setitimer(which, const itimerval* new, itimerval* old): ITIMER_REAL only.
Ret sys_setitimer(Kernel& k, const uint32_t* a) {
    if (a[0] != 0) return Ret::ok(0);
    Task& t = k.task();
    uint64_t now = now_ns();
    if (a[2]) {
        int32_t o[4] = {};
        if (t.itimer_deadline_ns > now) {
            uint64_t left = t.itimer_deadline_ns - now;
            o[2] = (int32_t)(left / 1000000000); o[3] = (int32_t)((left % 1000000000) / 1000);
        }
        o[0] = (int32_t)(t.itimer_interval_ns / 1000000000); o[1] = (int32_t)((t.itimer_interval_ns % 1000000000) / 1000);
        k.mem().write(a[2], o, 16);
    }
    if (!a[1]) return Ret::ok(0);
    int32_t v[4];
    k.mem().read(a[1], v, 16);
    uint64_t interval = (uint64_t)v[0] * 1000000000ull + (uint64_t)v[1] * 1000ull;
    uint64_t value = (uint64_t)v[2] * 1000000000ull + (uint64_t)v[3] * 1000ull;
    std::lock_guard<std::mutex> g(k.ipc.mu);
    t.itimer_interval_ns = interval;
    t.itimer_deadline_ns = value ? now + value : 0;
    if (!value) return Ret::ok(0);
    uint64_t gen = t.itimer_deadline_ns;
    Kernel* kp = &k;
    Task* tp = &t;
    std::thread([kp, tp, gen] {
        uint64_t dl = gen;
        for (;;) {
            uint64_t n = now_ns();
            if (dl > n) std::this_thread::sleep_for(std::chrono::nanoseconds(dl - n));
            std::lock_guard<std::mutex> g(kp->ipc.mu);
            if (tp->zombie || tp->exiting || tp->itimer_deadline_ns != dl) return;
            kp->post_signal(*tp, kSIGALRM);
            if (!tp->itimer_interval_ns) { tp->itimer_deadline_ns = 0; return; }
            dl = tp->itimer_deadline_ns = dl + tp->itimer_interval_ns;
        }
    }).detach();
    return Ret::ok(0);
}

Ret sys_sigreturn(Kernel& k, const uint32_t* a) {
    k.sigreturn(a[0]);
    return Ret::none();
}

Ret sys_sigpending(Kernel& k, const uint32_t* a) {
    if (a[0]) k.mem().w32(a[0], k.task().sigpending);
    return Ret::ok(0);
}

}  // namespace

// --- task death ---
void Kernel::task_died(Task& t) {
    t.zombie = true;
    std::vector<uint32_t> names;
    for (auto& [n, e] : t.space.names) names.push_back(n);
    for (uint32_t n : names) ipc.drop_entry(t, n);
    for (auto& p : t.special) p.reset();
    for (auto& p : t.registered) p.reset();
    // xnu ipc_task_terminate: the task port dies with the task, so every holder's send right
    // becomes a dead name and dead-name requests fire. SpringBoard watches its apps' task ports
    // this way; without it an app that exit()s stays "running" and a tap never relaunches it.
    if (t.self) ipc.destroy_port(t.self);
    {
        std::vector<FdTable::Ent> v;
        {
            std::lock_guard<std::mutex> g(t.fds.mu);
            v.swap(t.fds.v);
        }
    }
    {
        std::lock_guard<std::mutex> g(threads_mu);
        for (auto& th : all_threads)
            if (th->task == &t) th->cpu.reset();
        t.spare_cpu.clear();
    }
    if (t.own_mem) { t.own_mem.reset(); t.mem = nullptr; }
    bool sig = (t.wait_status & 0x7f) != 0;
    fprintf(stderr, "[proc] pid %d (%s) %s %d\n", t.pid, t.exe.c_str(), sig ? "killed by signal" : "exited with", sig ? (t.wait_status & 0x7f) : ((t.wait_status >> 8) & 0xff));
    kq_post_proc(t.pid, 0x80000000u /* NOTE_EXIT */, t.wait_status);
    Task* init = find_task(1);
    for (auto& c : tasks)
        if (c->ppid == t.pid && !c->reaped) {
            if (init && init != &t) c->ppid = 1;
            else if (c->zombie) c->reaped = true;
            else c->ppid = 0;
        }
    Task* parent = find_task(t.ppid);
    if (parent && !parent->zombie && parent != &t) post_signal(*parent, kSIGCHLD);
    else t.reaped = t.ppid != 0 ? true : t.reaped;   // nobody to wait for it (the root task stays for main)
    ipc.cv.notify_all();
    kq_wake_all();
}

// --- signals ---
void Kernel::post_signal(Task& t, int sig) {
    if (t.zombie || t.exiting || sig <= 0 || sig >= 32) return;
    kq_post_signal(t, sig);   // EVFILT_SIGNAL sees every signal, even ignored ones
    const SigAction& a = t.sig[sig];
    if (sig == kSIGKILL || (a.handler == 0 && !is_default_ignored(sig) && !is_default_stop(sig))) {
        fprintf(stderr, "[sig] pid %d (%s) terminated by signal %d\n", t.pid, t.exe.c_str(), sig);
        if (Thread* cur = Kernel::current(); cur && cur->task == &t && cur->cpu && t.mem) {
            // Self-inflicted (abort, assert): print the frame chain (r7 = frame pointer on iOS).
            cpu::Cpu& c = *cur->cpu;
            fprintf(stderr, "[sig]   pc=0x%08x lr=0x%08x sp=0x%08x r0=0x%x r1=0x%x\n", c.reg(15), c.reg(14), c.reg(13), c.reg(0), c.reg(1));
            print_frames(t, c.reg(7));
        }
        t.wait_status = sig;
        exit_task_locked(t, 128 + sig, false);
        return;
    }
    if (a.handler <= 1) return;   // ignored (explicitly or by default)
    t.sigpending |= 1u << (sig - 1);
    Thread* target = nullptr;
    for (Thread* th : t.threads)
        if (!(th->sigmask & (1u << (sig - 1))) && !th->wq) { target = th; break; }
    if (!target)
        for (Thread* th : t.threads)
            if (!(th->sigmask & (1u << (sig - 1)))) { target = th; break; }
    if (target) kick(*target);
}

// ARM signal frame, as libSystem's _sigtramp expects it:
//   r0 = handler, r1 = infostyle (1 = UC_TRAD, 30 = UC_FLAVOR), r2 = sig, r3 = siginfo*, [sp] = ucontext*.
// _sigtramp calls the handler and then sigreturn(uctx, 30).
// ucontext (32 bytes) {onstack, sigmask, stack {sp, size, flags}, link, mcsize, mcontext*}
// mcontext (340) {es {exc, fsr, far}, ss {r0-r12, sp, lr, pc, cpsr}, fs {s0-s63, fpscr}}; siginfo (64).
bool Kernel::deliver_signals(Thread& th) {
    Task& t = *th.task;
    int sig = 0;
    SigAction act;
    uint32_t oldmask = th.sigmask;
    {
        std::lock_guard<std::mutex> g(ipc.mu);
        th.kicked = false;
        uint32_t ready = t.sigpending & ~th.sigmask;
        if (th.has_restore) {
            th.has_restore = false;
            oldmask = th.restore_mask;
            if (!ready) th.sigmask = oldmask;
        }
        if (!ready || t.exiting) return false;
        sig = __builtin_ctz(ready) + 1;
        t.sigpending &= ~(1u << (sig - 1));
        act = t.sig[sig];
        if (act.handler <= 1) return false;
        if (act.flags & kSA_RESETHAND) t.sig[sig] = SigAction{};
        if (!(act.flags & kSA_NODEFER)) th.sigmask |= 1u << (sig - 1);
        th.sigmask |= act.mask;
        // More pending: come back after this frame.
        if (t.sigpending & ~th.sigmask) th.kicked = true;
    }
    cpu::Cpu& c = *th.cpu;
    cpu::Context ctx;
    c.save(ctx);
    (void)kSA_ONSTACK;
    uint32_t sp = (ctx.r[13] - 32 - 340 - 64 - 16) & ~15u;
    uint32_t uc = sp + 16, mc = uc + 32, si = mc + 340;
    mem::GuestMem& m = *t.mem;
    uint32_t ucw[8] = {0, oldmask, 0, 0, 0, 0, 340, mc};
    m.write(uc, ucw, 32);
    uint32_t es[3] = {0, 0, 0};
    m.write(mc, es, 12);
    uint32_t ss[17];
    for (int i = 0; i < 16; i++) ss[i] = ctx.r[i];
    ss[16] = ctx.cpsr;
    m.write(mc + 12, ss, 68);
    m.write(mc + 80, ctx.ext, 256);
    m.w32(mc + 336, ctx.fpscr);
    uint32_t info[16] = {(uint32_t)sig};
    m.write(si, info, 64);
    m.w32(sp, uc);
    cpu::Context n = ctx;
    n.r[0] = act.handler;
    n.r[1] = (act.flags & kSA_SIGINFO) ? 30 : 1;
    n.r[2] = (uint32_t)sig;
    n.r[3] = si;
    n.r[13] = sp;
    n.r[14] = 0;
    n.r[15] = act.tramp & ~1u;
    n.cpsr = (ctx.cpsr & ~0x20u) | ((act.tramp & 1) ? 0x20 : 0);
    n.cpsr &= ~(0xfu << 24 | 0x3fu << 10);   // clear IT state
    c.load(n);
    if (trace) fprintf(stderr, "[sig] %d/t%llu deliver %d -> handler 0x%x (pc was 0x%08x)\n", t.pid, (unsigned long long)th.tid, sig, act.handler, ctx.r[15]);
    return true;
}

void Kernel::sigreturn(uint32_t uc) {
    Thread& th = thread();
    mem::GuestMem& m = mem();
    uint32_t mask = m.r32(uc + 4), mc = m.r32(uc + 28);
    cpu::Context ctx;
    cpu().save(ctx);
    uint32_t ss[17];
    if (!m.read(mc + 12, ss, 68)) { exit_task(task(), 139); return; }
    for (int i = 0; i < 16; i++) ctx.r[i] = ss[i];
    ctx.cpsr = (ss[16] & ~0x1fu) | 0x10;
    m.read(mc + 80, ctx.ext, 256);
    ctx.fpscr = m.r32(mc + 336);
    cpu().load(ctx);
    th.sigmask = mask & ~((1u << 8) | (1u << 16));
    if (trace) fprintf(stderr, "[sig] %d/t%llu sigreturn -> pc 0x%08x\n", task().pid, (unsigned long long)th.tid, ctx.r[15]);
}

// proc_info(callnum, pid, flavor, u64 arg (r3:r4), buffer (r5), buffersize (r6)): only the calls launchd and ps-style
// tools use first. 1 = LISTPIDS (all tasks), 2 = PIDINFO flavor 13 (proc_bsdshortinfo, 64 bytes).
// Wall-clock start time of a task, in microseconds since 1970.
static uint64_t task_start_unix_us(const Task& t) {
    using namespace std::chrono;
    int64_t now_steady = duration_cast<nanoseconds>(steady_clock::now().time_since_epoch()).count();
    int64_t now_wall = duration_cast<microseconds>(system_clock::now().time_since_epoch()).count();
    return (uint64_t)(now_wall - (now_steady - (int64_t)t.start_ns) / 1000);
}

// sysctl {CTL_KERN, KERN_PROC, KERN_PROC_PID, pid} / {.., KERN_PROC_ALL}: struct kinfo_proc in
// the armv7 layout (492 bytes: extern_proc 196 + eproc 296). SpringBoard checks a launched app
// with kqueue(EVFILT_PROC) + KERN_PROC_PID and drops the watch when the sysctl fails, so it never
// learns that the app exited (a tap on the icon then shows the launch image forever).
bool kern_proc_sysctl(Kernel& k, const int* mib, uint32_t namelen, std::vector<uint8_t>& out) {
    if (namelen == 2 && mib[0] == 1 && mib[1] == 12) {   // KERN_CLOCKRATE: struct clockinfo {hz, tick, tickadj, stathz, profhz}
        uint32_t ci[5] = {100, 10000, 0, 100, 100};
        out.assign((uint8_t*)ci, (uint8_t*)ci + sizeof ci);
        return true;
    }
    if (namelen < 3 || mib[0] != 1 || mib[1] != 14) return false;
    int op = mib[2];
    if (op != 0 && op != 1) return false;   // KERN_PROC_ALL, KERN_PROC_PID
    std::lock_guard<std::mutex> g(k.ipc.mu);
    for (auto& tp : k.tasks) {
        Task& t = *tp;
        if (t.reaped) continue;
        if (op == 1 && (namelen < 4 || t.pid != mib[3])) continue;
        uint8_t b[492] = {};
        auto put = [&](int off, uint32_t v) { memcpy(b + off, &v, 4); };
        uint64_t st = task_start_unix_us(t);
        put(0, (uint32_t)(st / 1000000)); put(4, (uint32_t)(st % 1000000));   // p_starttime
        put(16, 0x00004004);                                                  // p_flag: P_EXEC | P_LP64-free, P_CONTROLT-free
        b[20] = t.zombie ? 5 : 2;                                             // p_stat: SZOMB / SRUN
        put(24, t.pid); put(28, t.ppid);
        b[160] = 31; b[161] = 31;                                             // p_priority, p_usrpri
        std::string comm = t.exe.substr(t.exe.rfind('/') + 1);
        memcpy(b + 163, comm.c_str(), std::min<size_t>(comm.size(), 16));     // p_comm[17]
        put(188, (uint16_t)((t.wait_status >> 8) & 0xff));                    // p_xstat
        const int e = 196;                                                    // eproc
        put(e + 80, t.uid); put(e + 84, t.uid); put(e + 88, t.gid); put(e + 92, t.gid);   // pcred p_ruid/svuid/rgid/svgid
        put(e + 96, 1);
        put(e + 104, 1); put(e + 108, t.euid); b[e + 112] = 1; put(e + 116, t.egid);       // ucred: ref, uid, ngroups, groups[0]
        put(e + 220, t.ppid); put(e + 224, t.pgid); put(e + 232, 0xffffffffu); put(e + 236, 0); // e_ppid, e_pgid, e_tdev NODEV, e_tpgid
        out.insert(out.end(), b, b + sizeof b);
        if (op == 1) break;
    }
    return true;
}

Ret sys_proc_info(Kernel& k, const uint32_t* a) {
    std::lock_guard<std::mutex> g(k.ipc.mu);
    uint32_t call = a[0], buf = a[5], size = a[6];
    int pid = (int)a[1];
    if (call == 1) {
        std::vector<int32_t> pids;
        for (auto& t : k.tasks) if (t && !t->reaped) pids.push_back(t->pid);
        uint32_t n = (uint32_t)pids.size() * 4;
        if (!buf) return Ret::ok(n + 4 * 8);
        if (n > size) n = size & ~3u;
        k.mem().write(buf, pids.data(), n);
        return Ret::ok(n);
    }
    if (call == 2 && a[2] == 13) {
        Task* t = k.find_task(pid);
        if (!t || t->reaped) return Ret::fail(ESRCH);
        if (size < 64) return Ret::fail(ENOMEM);
        uint8_t b[64] = {};
        auto put = [&](int off, uint32_t v) { memcpy(b + off, &v, 4); };
        put(0, t->pid); put(4, t->ppid); put(8, t->pgid);
        put(12, t->zombie ? 5 /* SZOMB */ : 2 /* SRUN */);
        std::string comm = t->exe.substr(t->exe.rfind('/') + 1);
        memcpy(b + 16, comm.c_str(), std::min<size_t>(comm.size(), 15));
        k.mem().write(buf, b, 64);
        return Ret::ok(64);
    }
    if (call == 2 && (a[2] == 3 || a[2] == 11)) {
        Task* t = k.find_task(pid);
        if (!t || t->reaped) return Ret::fail(ESRCH);
        if (a[2] == 11) {   // PROC_PIDPATHINFO: the executable path
            uint32_t n = (uint32_t)std::min<size_t>(t->exe.size() + 1, size);
            if (!n || !k.mem().write(buf, t->exe.c_str(), n)) return Ret::fail(EFAULT);
            return Ret::ok(n - 1);
        }
        // PROC_PIDTBSDINFO: struct proc_bsdinfo (136 bytes)
        if (size < 136) return Ret::fail(ENOMEM);
        uint8_t b[136] = {};
        auto put = [&](int off, uint32_t v) { memcpy(b + off, &v, 4); };
        put(0, 0x10 /* PROC_FLAG_CONTROLT-free; exec'd */); put(4, t->zombie ? 5 : 2); put(8, (t->wait_status >> 8) & 0xff);
        put(12, t->pid); put(16, t->ppid);
        put(20, t->euid); put(24, t->egid); put(28, t->uid); put(32, t->gid); put(36, t->euid); put(40, t->egid);
        std::string comm = t->exe.substr(t->exe.rfind('/') + 1);
        memcpy(b + 48, comm.c_str(), std::min<size_t>(comm.size(), 15));
        memcpy(b + 64, comm.c_str(), std::min<size_t>(comm.size(), 31));
        put(96, (uint32_t)t->fds.v.size()); put(100, t->pgid);
        uint64_t st = task_start_unix_us(*t);
        uint64_t sec = st / 1000000, usec = st % 1000000;
        memcpy(b + 120, &sec, 8); memcpy(b + 128, &usec, 8);
        k.mem().write(buf, b, 136);
        return Ret::ok(136);
    }
    if (call == 5) return Ret::ok(0);  // SETCONTROL (e.g. vm resource owner): accept
    fprintf(stderr, "[bsd] [%d] proc_info call %u flavor %u unsupported -> ENOTSUP\n", k.task().pid, call, a[2]);
    return Ret::fail(ENOTSUP);
}
Ret sys_ok(Kernel&, const uint32_t*) { return Ret::ok(0); }

void register_bsd_proc(SyscallTable& t) {
    t.bsd[34] = sys_ok;    // chflags
    t.bsd[35] = sys_ok;    // fchflags
    t.bsd[50] = sys_ok;    // setlogin
    // Credentials: the host side is one user. uid/gid changes are recorded per task (getuid & co.
    // report them, fork inherits them) and always allowed; nothing is enforced.
    t.bsd[23] = [](Kernel& k, const uint32_t* a) { k.task().uid = k.task().euid = a[0]; return Ret::ok(0); };   // setuid
    t.bsd[79] = sys_ok;    // getgroups (no supplementary groups)
    t.bsd[80] = sys_ok;    // setgroups
    t.bsd[126] = [](Kernel& k, const uint32_t* a) {   // setreuid
        if (a[0] != 0xffffffffu) k.task().uid = a[0];
        if (a[1] != 0xffffffffu) k.task().euid = a[1];
        return Ret::ok(0);
    };
    t.bsd[127] = [](Kernel& k, const uint32_t* a) {   // setregid
        if (a[0] != 0xffffffffu) k.task().gid = a[0];
        if (a[1] != 0xffffffffu) k.task().egid = a[1];
        return Ret::ok(0);
    };
    t.bsd[181] = [](Kernel& k, const uint32_t* a) { k.task().gid = k.task().egid = a[0]; return Ret::ok(0); };   // setgid
    t.bsd[182] = [](Kernel& k, const uint32_t* a) { k.task().egid = a[0]; return Ret::ok(0); };                   // setegid
    t.bsd[183] = [](Kernel& k, const uint32_t* a) { k.task().euid = a[0]; return Ret::ok(0); };                   // seteuid
    t.bsd[243] = sys_ok;   // initgroups
    t.bsd[336] = sys_proc_info;
    t.bsd[26] = sys_ok;    // ptrace (PT_DENY_ATTACH and friends: nothing to deny)
    // __mac_syscall: no MAC policy is loaded, like a kernel without the Sandbox kext. Returning 0
    // is wrong: sandbox_check() then reads its untouched result field as "denied" and launchd
    // answers every bootstrap look_up with BOOTSTRAP_NOT_PRIVILEGED (1100).
    t.bsd[381] = [](Kernel&, const uint32_t*) { return Ret::fail(ENOSYS); };
    t.bsd[2] = sys_fork;
    t.bsd[7] = sys_wait4;
    t.bsd[400] = sys_wait4;   // wait4_nocancel
    t.bsd[20] = sys_getpid;
    t.bsd[37] = sys_kill;
    t.bsd[39] = sys_getppid;
    t.bsd[52] = sys_sigpending;
    t.bsd[59] = sys_execve;
    t.bsd[66] = sys_vfork;
    t.bsd[81] = sys_getpgrp;
    t.bsd[82] = sys_setpgid;
    t.bsd[83] = sys_setitimer;
    t.bsd[111] = sys_sigsuspend;
    t.bsd[410] = sys_sigsuspend;  // sigsuspend_nocancel
    t.bsd[147] = sys_setsid;
    t.bsd[151] = sys_getpgid;
    t.bsd[184] = sys_sigreturn;
    t.bsd[244] = sys_posix_spawn;
    t.bsd[310] = sys_getsid;
    t.bsd[328] = sys_pthread_kill;
}

}  // namespace kern
