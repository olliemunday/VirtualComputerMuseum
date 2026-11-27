// The "kernel": serves every svc from the guest. No XNU; BSD syscalls, Mach traps, Mach IPC
// and host-side MIG servers (task/thread/host/semaphore/clock, IOKit, a bootstrap stand-in)
// are implemented here on top of the host.
#pragma once
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <unordered_map>
#include <vector>

#include "cpu/cpu.h"
#include "kern/ipc/ipc.h"
#include "kern/task.h"
#include "kern/vfs.h"
#include "mem/guest_mem.h"

namespace kern {

struct Ret {
    int64_t val = 0;
    int err = 0;          // BSD errno (carry set) when non-zero
    bool wide = false;    // 64-bit result in r0:r1
    bool keep = false;    // handler already set registers
    static Ret ok(int64_t v = 0) { return Ret{v, 0, false, false}; }
    static Ret ok64(int64_t v) { return Ret{v, 0, true, false}; }
    static Ret fail(int e) { return Ret{-1, e, false, false}; }
    static Ret none() { return Ret{0, 0, false, true}; }
};

class Kernel;
using BsdFn = Ret (*)(Kernel&, const uint32_t* a);

// Per-OS-version syscall table: number -> handler + name.
struct SyscallTable {
    std::unordered_map<int, BsdFn> bsd;
    std::map<int, const char*> bsd_names;
    std::map<int, const char*> trap_names;
    std::map<int, const char*> mig_names;
};
const SyscallTable& ios4_table();
const SyscallTable& ios3_table();   // ios4_table + xnu-1357 deltas

namespace iokit { class Registry; }
class Bootstrap;
class TimerService;

class Kernel {
public:
    Kernel(Vfs& v, const SyscallTable& t, bool trace);
    ~Kernel();

    // Creates a task over `mem` with its kernel ports and initial name space. With a parent, the
    // task inherits its special ports (bootstrap...), cwd, umask; without one it gets host stdio
    // and the bootstrap stand-in. pid 0 = allocate.
    Task* create_task(mem::GuestMem* mem, const std::string& exe, Task* parent = nullptr, int pid = 0);
    // Loads an executable + dyld + shared cache into `m` and builds the initial stack.
    // Returns false + err. On success ctx holds the entry registers.
    bool load_image(mem::GuestMem& m, const std::string& guest_path, const std::vector<std::string>& argv,
                    const std::vector<std::string>& envp, cpu::Context& ctx, std::string& err, std::string* exe_out = nullptr);
    // The shared cache is loaded once into this template and COW-remapped into each task.
    std::unique_ptr<mem::GuestMem> cache_template;
    uint32_t cache_lo = 0, cache_hi = 0;
    // All threads of a task have left their Jits: release its resources, become a zombie,
    // notify the parent (SIGCHLD, EVFILT_PROC). Ipc::mu held.
    void task_died(Task& t);
    void patch_swp(mem::GuestMem& m, uint32_t lo, uint32_t hi);
    Task* find_task(int pid);                  // Ipc::mu held; live or zombie
    int next_pid = 100;
    // Signals (kern/proc.cpp).
    void post_signal(Task& t, int sig);        // Ipc::mu held
    void kick(Thread& th);                     // interrupt: leave the Jit / host syscall to look at signals
    bool deliver_signals(Thread& th);          // at a syscall boundary or after a kick; true if a frame was built
    void sigreturn(uint32_t uctx);
    // Host fd of a guest fd in the current task (-1 if none).
    int hfd(uint32_t gfd) { return task().fds.host((int)gfd); }
    int new_fd(int hostfd, bool cloexec = false, bool kq = false);   // install, returns guest fd
    std::string gpath(uint32_t a) { return vfs.normalize(str(a), task().cwd); }
    std::string hpath(uint32_t a, bool follow = true) { return vfs.resolve(str(a), task().cwd, follow); }
    std::string hpath_w(uint32_t a, bool follow = true) { return vfs.resolve_write(str(a), task().cwd, follow); }
    // Creates a guest thread. If `start` is set, a host thread is spawned that builds the Jit,
    // sets the registers through `init` and runs; otherwise the caller's thread is used (main thread).
    Thread* create_thread(Task& t, bool start, std::function<void(cpu::Cpu&)> init);
    void run_current(Thread& th);              // run loop of the calling host thread
    void exit_task(Task& t, int code, bool set_status = true);   // halt every thread, wake every waiter
    void exit_task_locked(Task& t, int code, bool set_status = true);
    void join_threads(Task& t);

    // Called from the Jit of the current thread.
    void on_svc(uint32_t imm);
    void dump_threads();   // debug: every live thread's syscall + frame chain (stderr)
    void print_frames(Task& t, uint32_t fp);   // debug: r7 frame chain, images outside the shared cache located
    bool on_unmapped_read(uint32_t addr, int size, uint64_t& out);

    // Current guest thread (thread_local).
    static Thread* current();
    Thread& thread() { return *current(); }
    Task& task() { return *current()->task; }
    cpu::Cpu& cpu() { return *current()->cpu; }
    mem::GuestMem& mem() { return *current()->task->mem; }
    void invalidate(Task& t, uint32_t addr, uint32_t len);   // every Jit of the task

    Vfs& vfs;
    const SyscallTable& table;
    TraceFlag trace;
    ipc::Ipc ipc;

    uint32_t shared_cache_base = 0;
    std::vector<std::unique_ptr<Task>> tasks;
    std::vector<std::unique_ptr<Thread>> all_threads;
    ipc::PortRef host_port, host_priv_port, clock_port, io_main_port, bootstrap_port;
    std::unique_ptr<iokit::Registry> registry;
    std::unique_ptr<Bootstrap> bootstrap;
    std::unique_ptr<TimerService> timers;
    std::atomic<uint64_t> next_tid{0x100};
    std::mutex threads_mu;   // guards all_threads (taken after ipc.mu, never the other way)
    // reboot(2) from launchd (pid 1) at the end of a system shutdown: main.cpp ends the run
    // (RB_HALT: "iOS powered off") or restarts it. Called on a guest thread; does not return.
    std::function<void(int howto)> on_reboot;

    // helpers
    std::string str(uint32_t a) { return mem().read_cstr(a); }
    void stop(int code) { exit_task(task(), code); }
    uint32_t do_mmap(uint32_t addr, uint32_t len, uint32_t prot, uint32_t flags, int fd, int64_t off, int& err);
    const char* mig_name(int id) const;

    // Kernel MIG server for task/thread/host/clock ports (kern/mach.cpp).
    void kernel_mig(Task& sender, std::unique_ptr<ipc::Message> m, Task* target, Thread* target_thread);

private:
    void bsd(int num, const uint32_t* a);
    void mach_trap(int num);
    void platform(uint32_t r3);
    std::mutex comm_mu_;
    std::map<uint32_t, bool> commpage_logged_;
};

// bsd_*.cpp register into the table.
void register_bsd_file(SyscallTable& t);
void register_bsd_misc(SyscallTable& t);
void register_bsd_thread(SyscallTable& t);
void register_bsd_kqueue(SyscallTable& t);
void register_bsd_proc(SyscallTable& t);
void register_bsd_net(SyscallTable& t);
void register_bsd_workq(SyscallTable& t);
void register_bsd_extra(SyscallTable& t);
// sysctl kern.proc (KERN_PROC_ALL / KERN_PROC_PID): kinfo_proc records (kern/proc.cpp); false if not that mib.
bool kern_proc_sysctl(Kernel& k, const int* mib, uint32_t namelen, std::vector<uint8_t>& out);   // kern/bsd_extra.cpp: reboot, POSIX semaphores, xattrs, misc
void kqueue_closed(int fd);
void kq_fd_closed(FdTable* fdt, int gfd, int hostfd);   // guest fd closed: drop its host knotes
// Synthetic knotes (kern/bsd_kqueue.cpp), Ipc::mu held.
void kq_post_signal(Task& t, int sig);
void kq_post_proc(int pid, uint32_t note, int32_t data);
void kq_wake_all();

}  // namespace kern
