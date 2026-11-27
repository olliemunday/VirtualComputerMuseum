// WaitHub: the kernel's wait/wake point under Ipc::mu, with targeted wakeups.
//
// It has the std::condition_variable interface the kernel already uses (wait, wait_until,
// wait_for, notify_all: broadcast to every waiter), plus keyed waits: a thread blocked in
// mach_msg receive, a semaphore wait or a workqueue park waits on a key (Port*, PortSet*,
// Semaphore*, Task*) and is woken by notify_key(key) or by any notify_all (exit, kick, port
// death...). Without keys, every queued message woke every blocked guest thread of every
// task: ~130 threads at ~5000 messages/s burned 6-8 host cores in futex wakeups alone.
//
// Each waiter has its own condition variable on its stack, linked into the hub while it waits.
// Waiters always hold Ipc::mu when they register; notifiers may or may not hold it, so the
// list has its own small lock (order: Ipc::mu, then list_mu_). Keyed waits also wake every
// kKeyedRecheck to re-check their condition, as a backstop for a state change somewhere that
// only used to be noticed through an unrelated broadcast.
#pragma once
#include <chrono>
#include <condition_variable>
#include <cstdlib>
#include <mutex>

namespace kern::ipc {

class WaitHub {
public:
    using Clock = std::chrono::steady_clock;
    static constexpr auto kKeyedRecheck = std::chrono::milliseconds(500);

    // --- condition_variable-compatible broadcast interface ---
    void notify_all() {
        std::lock_guard<std::mutex> g(list_mu_);
        for (Node* n = head_.next; n != &head_; n = n->next) n->cv.notify_one();
    }
    void wait(std::unique_lock<std::mutex>& lk) { wait_key(lk, nullptr); }
    template <class Pred> void wait(std::unique_lock<std::mutex>& lk, Pred pred) {
        while (!pred()) wait(lk);
    }
    template <class C, class D> std::cv_status wait_until(std::unique_lock<std::mutex>& lk, const std::chrono::time_point<C, D>& tp) {
        return wait_key_until(lk, nullptr, tp);
    }
    template <class C, class D, class Pred> bool wait_until(std::unique_lock<std::mutex>& lk, const std::chrono::time_point<C, D>& tp, Pred pred) {
        while (!pred())
            if (wait_until(lk, tp) == std::cv_status::timeout) return pred();
        return true;
    }
    template <class R, class P> std::cv_status wait_for(std::unique_lock<std::mutex>& lk, const std::chrono::duration<R, P>& d) {
        return wait_until(lk, Clock::now() + d);
    }
    template <class R, class P, class Pred> bool wait_for(std::unique_lock<std::mutex>& lk, const std::chrono::duration<R, P>& d, Pred pred) {
        return wait_until(lk, Clock::now() + d, std::move(pred));
    }

    // --- keyed waits ---
    // Wakes waiters on `key` only (and no unkeyed waiter). key == nullptr does nothing.
    void notify_key(const void* key) {
        if (!key) return;
        // Default on. IOSUSER_BROADCAST_WAKE=1 goes back to waking every waiter (debug aid). The
        // syslogd malloc aborts once seen only in keyed mode were the uniprocessor spin-unlock in
        // libSystem (no barrier), fixed in Kernel::patch_swp; broadcast just serialised enough to hide it.
        static const bool keyed = getenv("IOSUSER_BROADCAST_WAKE") == nullptr;
        if (!keyed) { notify_all(); return; }
        std::lock_guard<std::mutex> g(list_mu_);
        for (Node* n = head_.next; n != &head_; n = n->next)
            if (n->key == key) n->cv.notify_one();
    }
    // Callers loop on their own condition: wakeups may be spurious.
    void wait_key(std::unique_lock<std::mutex>& lk, const void* key) {
        Node n(key);
        link(n);
        if (key) n.cv.wait_for(lk, kKeyedRecheck);
        else n.cv.wait(lk);
        unlink(n);
    }
    template <class C, class D> std::cv_status wait_key_until(std::unique_lock<std::mutex>& lk, const void* key, const std::chrono::time_point<C, D>& tp) {
        Node n(key);
        link(n);
        std::cv_status st;
        if (key && tp - C::now() > kKeyedRecheck) {
            n.cv.wait_for(lk, kKeyedRecheck);
            st = std::cv_status::no_timeout;   // backstop wakeup: the caller re-checks
        } else {
            st = n.cv.wait_until(lk, tp);
        }
        unlink(n);
        return st;
    }

private:
    struct Node {
        explicit Node(const void* k = nullptr) : key(k) {}
        std::condition_variable cv;
        const void* key;
        Node *prev = this, *next = this;
    };
    void link(Node& n) {
        std::lock_guard<std::mutex> g(list_mu_);
        n.next = &head_;
        n.prev = head_.prev;
        head_.prev->next = &n;
        head_.prev = &n;
    }
    void unlink(Node& n) {
        std::lock_guard<std::mutex> g(list_mu_);
        n.prev->next = n.next;
        n.next->prev = n.prev;
    }
    std::mutex list_mu_;
    Node head_;
};

}  // namespace kern::ipc
