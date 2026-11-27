// CPU backend interface. dynarmic A32 now; A64 (dynarmic) or Hypervisor.framework later.
#pragma once
#include <atomic>
#include <cstdint>
#include <functional>

namespace mem { class GuestMem; }

namespace cpu {

// Full user context: fork child start, signal frames, exec.
struct Context {
    uint32_t r[16] = {};
    uint32_t cpsr = 0x10;
    uint32_t fpscr = 0;
    uint32_t ext[64] = {};   // VFP/NEON s0..s63 (= d0..d31)
    uint32_t tls = 0;
};

class Cpu {
public:
    virtual ~Cpu() = default;

    // Runs until halt() is called from a callback. Returns when stopped.
    virtual void run() = 0;
    virtual void halt() = 0;

    virtual uint32_t reg(int i) const = 0;
    virtual void set_reg(int i, uint32_t v) = 0;
    virtual uint32_t cpsr() const = 0;
    virtual void set_cpsr(uint32_t v) = 0;
    void set_carry(bool c) { set_cpsr(c ? (cpsr() | (1u << 29)) : (cpsr() & ~(1u << 29))); }

    // Thread pointer (TPIDRURO, cp15 c13 c0 3) used by libSystem's pthread_self.
    virtual void set_tls(uint32_t v) = 0;
    virtual uint32_t tls() const = 0;

    virtual void invalidate(uint32_t addr, uint32_t len) = 0;
    // Drop every compiled block (exec into a fresh image over the same address space).
    virtual void clear_cache() = 0;

    virtual void save(Context& c) const = 0;
    virtual void load(const Context& c) = 0;
    // Clear a pending halt so run() can be entered again (exec in place).
    virtual void resume() = 0;

    // svc callback: imm = svc immediate. Kernel reads/writes regs through this interface.
    std::function<void(uint32_t imm)> on_svc;
    // Fault / undefined instruction: return to stop.
    std::function<void(uint32_t pc, const char* what)> on_fault;
    // Read of an unmapped guest address (commpage is served this way). Return false = fault.
    std::function<bool(uint32_t addr, int size, uint64_t& out)> on_unmapped_read;

    uint64_t svc_count = 0;
    // IOSUSER_STATS: per-task guest instruction counter (kern/stats.h), null when stats are off.
    std::atomic<uint64_t>* insn_sink = nullptr;
};

}  // namespace cpu
