// Guest tasks and threads. One host process can hold many tasks; each task has its own guest
// address space, port name space, fd table, cwd and pid. Each guest thread is one host thread
// with its own Jit.
#pragma once
#include <atomic>
#include <cstdint>
#include <deque>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <pthread.h>
#include <vector>

#include "cpu/cpu.h"
#include "kern/ipc/ipc.h"
#include "mem/guest_mem.h"

namespace cpu { class ExclusiveMonitorHandle; }

namespace kern {

struct Thread;

struct SigAction { uint32_t handler = 0, tramp = 0, mask = 0, flags = 0; };

// An open host file description. Guest fds in any task point at these (dup, fork and
// SCM_RIGHTS share one), and the host fd closes when the last reference goes.
struct HostFile {
    int fd = -1;
    bool keep = false;          // host stdio: never closed
    bool kqueue = false;        // not inherited across fork (like XNU)
    std::string gpath;          // guest path it was opened with (directories: union listing)
    struct DirEnt { std::string name; uint8_t type; uint64_t ino; };
    std::vector<DirEnt> ents;   // getdirentries: overlay + rootfs listing, built on first call
    size_t dpos = 0;
    bool listed = false;
    void* dir = nullptr;
    std::shared_ptr<void> psem; // POSIX named semaphore behind this fd (kern/bsd_extra.cpp); fd is -1
    std::shared_ptr<void> net;  // net/: emulated PF_ROUTE / PF_SYSTEM socket state (peer end), dropped with the file
    explicit HostFile(int f, bool k = false) : fd(f), keep(k) {}
    ~HostFile();
};
using FileRef = std::shared_ptr<HostFile>;

struct FdTable {
    struct Ent { FileRef f; bool cloexec = false; };
    std::mutex mu;
    std::vector<Ent> v;
    int install(FileRef f, int min = 0, bool cloexec = false);   // lowest free >= min
    bool install_at(int fd, FileRef f, bool cloexec = false);     // dup2
    FileRef get(int fd);
    int host(int fd) { auto f = get(fd); return f ? f->fd : -1; }
    bool close(int fd);
    int find_host(int hostfd);                                    // guest fd of a host fd, -1
    void copy_from(FdTable& o, bool fork);                        // fork: drop kqueues; exec: drop cloexec
};

struct Task {
    int pid = 100;
    int ppid = 1;
    int pgid = 0;
    uint32_t uid = 0, euid = 0, gid = 0, egid = 0;  // credentials (reported only; nothing is enforced)
    std::string exe;
    mem::GuestMem* mem = nullptr;
    std::unique_ptr<mem::GuestMem> own_mem;  // tasks created by fork/spawn own their address space
    std::shared_ptr<cpu::ExclusiveMonitorHandle> monitor;
    std::vector<bool> slots;                 // exclusive monitor slots in use
    ipc::Space space;
    std::vector<Thread*> threads;            // live threads (under Ipc::mu)
    ipc::PortRef self;                       // task kobject port
    ipc::PortRef special[8];                 // task special ports (TASK_BOOTSTRAP_PORT = 4 ...)
    ipc::PortRef registered[3];              // mach_ports_register / lookup
    uint32_t mmap_hint = 0x00100000;
    std::atomic<bool> exiting{false};
    std::atomic<uint64_t> insns{0};          // IOSUSER_STATS: guest instructions run by this task
    bool zombie = false;                     // all threads gone, waiting for wait4 (under Ipc::mu)
    bool reaped = false;
    int exit_code = 0;
    int wait_status = 0;                     // wait4 status word
    uint32_t umask = 022;
    std::string cwd = "/";
    FdTable fds;
    // bsdthread_register
    uint32_t threadstart = 0, wqthread = 0, pthsize = 0;
    // signals
    SigAction sig[32];
    uint32_t sigpending = 0;                 // bit (sig - 1), under Ipc::mu
    // workqueue
    bool wq_open = false;
    std::deque<std::pair<uint32_t, int>> wq_items;   // (item, prio)
    int wq_idle = 0, wq_threads = 0;
    // Jit of an exited thread per exclusive-monitor slot, reused by the next thread created on
    // that slot (same address space only): a fresh Jit costs a 128 MB code-cache icache flush
    // plus recompiling everything the thread runs. Under Kernel::threads_mu.
    std::vector<std::pair<mem::GuestMem*, std::unique_ptr<cpu::Cpu>>> spare_cpu;
    // itimer (ITIMER_REAL)
    uint64_t itimer_deadline_ns = 0, itimer_interval_ns = 0;
    uint64_t start_ns = 0;
};

struct Thread {
    Task* task = nullptr;
    uint64_t tid = 0;
    size_t slot = 0;                         // exclusive monitor slot
    bool own_slot = false;                   // slot not shared with another thread (Jit reusable)
    std::unique_ptr<cpu::Cpu> cpu;
    ipc::PortRef port;                       // thread kobject port
    std::thread host;
    pthread_t hthread = nullptr;             // host thread (for interrupting blocked syscalls)
    std::atomic<bool> kicked{false};
    uint32_t sigmask = 0;
    bool has_restore = false;                // sigsuspend: the frame saves this mask instead
    uint32_t restore_mask = 0;
    bool main = false;
    bool wq = false;                         // workqueue thread
    uint32_t wq_self = 0, wq_stack = 0, wq_kport = 0;
    bool port_dies = false;                  // thread_terminate (Mach): destroy the thread port at exit (holders get dead names)
    bool terminate = false;                  // leave the run loop for good (bsdthread_terminate, exec, wq retire)
    bool exec_pending = false;               // exec: reload regs from exec_ctx and run again
    cpu::Context exec_ctx;
    std::atomic<bool> done{false};
    // Debug: the syscall this thread is in (0 = none), with its entry registers (dump_threads).
    std::atomic<int32_t> in_sys{0};
    uint32_t sys_r[8] = {}, sys_pc = 0, sys_lr = 0, sys_r7 = 0;
};

}  // namespace kern
