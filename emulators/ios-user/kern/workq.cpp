// Kernel workqueues for iOS 4's libSystem (xnu-1504 item-queue protocol).
//
// libSystem keeps its own per-priority work item lists and hands items to the kernel with
// workq_kernreturn(WQOPS_QUEUE_ADD, item, affinity, prio). The kernel runs each item on a
// workqueue thread, entering the registered wqthread entry (start_wqthread -> _pthread_wqthread):
//   r0 = pthread self (top of the new stack), r1 = thread port, r2 = stack base (above the guard),
//   r3 = item, r4 = reuse (0 = fresh thread, 1 = recycled), sp = self.
// When the item is done the thread calls WQOPS_THREAD_RETURN: the kernel either re-enters
// wqthread with the next item (reuse = 1, same stack) or parks the thread.
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <memory>

#include "kern/kernel.h"

namespace kern {
namespace {

constexpr int kQueueAdd = 1, kQueueRemove = 2, kThreadReturn = 4, kSetConc = 8;
constexpr uint32_t kStackSize = 512 * 1024, kGuard = 0x1000;
constexpr int kMaxWqThreads = 64;

// Highest priority (lowest number) first, FIFO within a priority. Ipc::mu held.
bool pop_item(Task& t, uint32_t& item) {
    if (t.wq_items.empty()) return false;
    auto best = t.wq_items.begin();
    for (auto it = t.wq_items.begin(); it != t.wq_items.end(); ++it)
        if (it->second < best->second) best = it;
    item = best->first;
    t.wq_items.erase(best);
    return true;
}

void enter_item(cpu::Cpu& c, const Thread& th, uint32_t entry, uint32_t item, uint32_t reuse) {
    c.set_reg(0, th.wq_self);
    c.set_reg(1, th.wq_kport);
    c.set_reg(2, th.wq_stack);
    c.set_reg(3, item);
    c.set_reg(4, reuse);
    c.set_reg(13, th.wq_self);
    c.set_reg(14, 0);
    c.set_reg(15, entry & ~1u);
    c.set_cpsr(0x10 | ((entry & 1) ? 0x20 : 0));
}

// New workqueue thread for `item`. Ipc::mu held.
bool spawn_wq_thread(Kernel& k, Task& t, uint32_t item) {
    uint32_t pth = (t.pthsize + mem::kPageMask) & ~mem::kPageMask;
    int err;
    uint32_t base = k.do_mmap(0, kGuard + kStackSize + pth, 3, 0x1002, -1, 0, err);
    if (err) return false;
    t.mem->protect(base, kGuard, 0);
    uint32_t self = base + kGuard + kStackSize, stack = base + kGuard, entry = t.wqthread;
    auto box = std::make_shared<Thread*>(nullptr);
    Thread* nt = k.create_thread(t, true, [box, entry, item](cpu::Cpu& c) { enter_item(c, **box, entry, item, 0); });
    *box = nt;
    nt->wq = true;
    nt->wq_self = self;
    nt->wq_stack = stack;
    nt->port->srights++;
    nt->wq_kport = k.ipc.insert(t, ipc::Right{nt->port, ipc::PORT_SEND});
    t.wq_threads++;
    if (k.trace) fprintf(stderr, "[wq] %d new workqueue thread tid %llu for item 0x%x (self 0x%x)\n", t.pid, (unsigned long long)nt->tid, item, self);
    return true;
}

Ret sys_workq_open(Kernel& k, const uint32_t*) {
    std::lock_guard<std::mutex> g(k.ipc.mu);
    Task& t = k.task();
    if (!t.wqthread) return Ret::fail(EINVAL);
    t.wq_open = true;
    if (k.trace) fprintf(stderr, "[wq] %d workq_open\n", t.pid);
    return Ret::ok(0);
}

// workq_kernreturn(options, item, affinity, prio)
Ret sys_workq_kernreturn(Kernel& k, const uint32_t* a) {
    Task& t = k.task();
    Thread& me = k.thread();
    std::unique_lock<std::mutex> lk(k.ipc.mu);
    if (!t.wq_open) return Ret::fail(EINVAL);
    switch ((int)a[0]) {
    case kQueueAdd: {
        t.wq_items.push_back({a[1], (int)a[3]});
        if (k.trace) fprintf(stderr, "[wq] %d queue_add item 0x%x affinity %d prio %d (idle %d, threads %d)\n", t.pid, a[1], (int)a[2], (int)a[3], t.wq_idle, t.wq_threads);
        // Hand it to an idle thread only if one is left for it: idle threads that were already
        // woken for earlier items have not popped them yet. Otherwise a second item could wait
        // behind a first one that blocks on it (libdispatch: CFMachPort teardown waits on a
        // worker for the low queue for a cancel handler that needs a worker for the default
        // queue; lockdownd and CommCenter deadlocked there).
        if ((int)t.wq_items.size() <= t.wq_idle) { k.ipc.cv.notify_key(&t.wq_items); return Ret::ok(0); }
        if (t.wq_threads < kMaxWqThreads) {
            uint32_t item;
            pop_item(t, item);
            if (!spawn_wq_thread(k, t, item)) { t.wq_items.push_front({item, (int)a[3]}); return Ret::fail(ENOMEM); }
        }
        return Ret::ok(0);
    }
    case kQueueRemove: {
        for (auto it = t.wq_items.begin(); it != t.wq_items.end(); ++it)
            if (it->first == a[1]) { t.wq_items.erase(it); return Ret::ok(0); }
        return Ret::fail(ESRCH);
    }
    case kThreadReturn: {
        if (!me.wq) return Ret::fail(EINVAL);
        uint32_t item;
        t.wq_idle++;
        auto idle_until = std::chrono::steady_clock::now() + std::chrono::seconds(30);
        bool got = false;
        for (;;) {
            if (pop_item(t, item)) { got = true; break; }
            if (t.exiting) break;
            if (k.ipc.cv.wait_key_until(lk, &t.wq_items, idle_until) == std::cv_status::timeout && t.wq_items.empty()) break;
        }
        t.wq_idle--;
        if (!got) {
            // Idle too long (or exiting): the thread goes away.
            t.wq_threads--;
            if (k.trace) fprintf(stderr, "[wq] %d tid %llu retires\n", t.pid, (unsigned long long)me.tid);
            lk.unlock();
            me.terminate = true;
            k.cpu().halt();
            return Ret::none();
        }
        lk.unlock();
        if (k.trace) fprintf(stderr, "[wq] %d tid %llu reused for item 0x%x\n", t.pid, (unsigned long long)me.tid, item);
        enter_item(k.cpu(), me, t.wqthread, item, 1);
        return Ret::none();
    }
    case kSetConc:
        return Ret::ok(0);
    default:
        fprintf(stderr, "[wq] %d workq_kernreturn: unknown op %u\n", t.pid, a[0]);
        return Ret::fail(EINVAL);
    }
}

}  // namespace

void register_bsd_workq(SyscallTable& t) {
    t.bsd[367] = sys_workq_open;
    t.bsd[368] = sys_workq_kernreturn;
}

}  // namespace kern
