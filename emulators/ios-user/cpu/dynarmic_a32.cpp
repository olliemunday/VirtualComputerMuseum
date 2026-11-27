#include "cpu/dynarmic_a32.h"

#include <atomic>
#include <cstdio>
#include <cstring>

#include <dynarmic/interface/A32/a32.h>
#include <dynarmic/interface/A32/config.h>
#include <dynarmic/interface/A32/coprocessor.h>
#include <dynarmic/interface/exclusive_monitor.h>

#include "mem/guest_mem.h"
#include "kern/stats.h"

namespace cpu {

class ExclusiveMonitorHandle {
public:
    explicit ExclusiveMonitorHandle(size_t n) : m(n) {}
    Dynarmic::ExclusiveMonitor m;
};
std::shared_ptr<ExclusiveMonitorHandle> make_exclusive_monitor(size_t slots) { return std::make_shared<ExclusiveMonitorHandle>(slots); }

static GuestServiceFn g_guest_service = nullptr;
void set_guest_service(GuestServiceFn fn) { g_guest_service = fn; }

namespace {

using namespace Dynarmic;
using A32::CoprocReg;

// cp15: only what user mode touches. c13/c0/3 = TPIDRURO (thread pointer, read-only for EL0),
// c7 barrier ops: DMB/DSB (old ARMv6 style) are host fences, the rest (ISB, cache ops) no-ops.
class Cp15 final : public A32::Coprocessor {
public:
    uint32_t tpidrro = 0;
    uint32_t tpidrrw = 0;
    mem::GuestMem* mem = nullptr;
    static uint64_t nop(void*, uint32_t, uint32_t) { return 0; }
    // c7,c10,5 (DMB) / c7,c10,4 (DSB): guest threads run in parallel on a weakly ordered host,
    // so these have to be real barriers.
    static uint64_t fence(void*, uint32_t, uint32_t) { __atomic_thread_fence(__ATOMIC_SEQ_CST); return 0; }
    // mcr p15, 3, Rt, c15, c15, 0: guest service call (GL). user_arg = this Cp15.
    static uint64_t guest_service(void* self, uint32_t rt, uint32_t) {
        auto* c = static_cast<Cp15*>(self);
        if (g_guest_service && c->mem) g_guest_service(*c->mem, rt);
        return 0;
    }

    std::optional<Callback> CompileInternalOperation(bool, unsigned, CoprocReg, CoprocReg, CoprocReg, unsigned) override { return std::nullopt; }
    CallbackOrAccessOneWord CompileSendOneWord(bool two, unsigned opc1, CoprocReg CRn, CoprocReg CRm, unsigned opc2) override {
        if (!two && opc1 == 0 && CRn == CoprocReg::C7 && CRm == CoprocReg::C10 && (opc2 == 4 || opc2 == 5))
            return Callback{&fence, std::nullopt};
        if (!two && opc1 == 0 && CRn == CoprocReg::C7) return Callback{&nop, std::nullopt};
        if (!two && opc1 == 3 && CRn == CoprocReg::C15 && CRm == CoprocReg::C15 && opc2 == 0)
            return Callback{&guest_service, static_cast<void*>(this)};
        if (!two && opc1 == 0 && CRn == CoprocReg::C13 && CRm == CoprocReg::C0 && opc2 == 2) return &tpidrrw;
        return std::monostate{};
    }
    CallbackOrAccessTwoWords CompileSendTwoWords(bool, unsigned, CoprocReg) override { return std::monostate{}; }
    CallbackOrAccessOneWord CompileGetOneWord(bool two, unsigned opc1, CoprocReg CRn, CoprocReg CRm, unsigned opc2) override {
        if (!two && opc1 == 0 && CRn == CoprocReg::C13 && CRm == CoprocReg::C0) {
            if (opc2 == 3) return &tpidrro;
            if (opc2 == 2) return &tpidrrw;
        }
        fprintf(stderr, "[cpu] unhandled mrc p15 %u c%u c%u %u\n", opc1, (unsigned)CRn, (unsigned)CRm, opc2);
        return std::monostate{};
    }
    CallbackOrAccessTwoWords CompileGetTwoWords(bool, unsigned, CoprocReg) override { return std::monostate{}; }
    std::optional<Callback> CompileLoadWords(bool, bool, CoprocReg, std::optional<uint8_t>) override { return std::nullopt; }
    std::optional<Callback> CompileStoreWords(bool, bool, CoprocReg, std::optional<uint8_t>) override { return std::nullopt; }
};

class DynarmicA32 final : public Cpu, public A32::UserCallbacks {
public:
    DynarmicA32(mem::GuestMem& m, bool trace, std::shared_ptr<ExclusiveMonitorHandle> mon, size_t slot)
        : mem_(m), trace_(trace), monitor_(std::move(mon)), slot_(slot) {
        cp15_ = std::make_shared<Cp15>();
        cp15_->mem = &m;
        A32::UserConfig cfg;
        cfg.callbacks = this;
        cfg.arch_version = A32::ArchVersion::v7;
        cfg.fastmem_pointer = (uintptr_t)m.base();
        cfg.recompile_on_fastmem_failure = true;
        cfg.global_monitor = &monitor_->m;
        cfg.processor_id = slot;
        cfg.coprocessors[15] = cp15_;
        cfg.enable_cycle_counting = stats::on;   // IOSUSER_STATS: count guest instructions (AddTicks)
        cfg.define_unpredictable_behaviour = true;
        jit_ = std::make_unique<A32::Jit>(cfg);
    }

    // --- Cpu ---
    ~DynarmicA32() override { monitor_->m.ClearProcessor(slot_); }
    void run() override {
        while (!stop_) {
            HaltReason hr = jit_->Run();
            if (stop_) break;
            if (Has(hr, HaltReason::UserDefined1)) break;
            // CacheInvalidation etc.: just continue.
        }
    }
    void halt() override { stop_ = true; jit_->HaltExecution(); }
    uint32_t reg(int i) const override { return jit_->Regs()[i]; }
    void set_reg(int i, uint32_t v) override { jit_->Regs()[i] = v; }
    uint32_t cpsr() const override { return jit_->Cpsr(); }
    void set_cpsr(uint32_t v) override { jit_->SetCpsr(v); }
    void set_tls(uint32_t v) override { cp15_->tpidrro = v; }
    uint32_t tls() const override { return cp15_->tpidrro; }
    void invalidate(uint32_t a, uint32_t len) override { jit_->InvalidateCacheRange(a, len); }
    void clear_cache() override { jit_->ClearCache(); jit_->ClearExclusiveState(); }
    void save(Context& c) const override {
        for (int i = 0; i < 16; i++) c.r[i] = jit_->Regs()[i];
        for (int i = 0; i < 64; i++) c.ext[i] = jit_->ExtRegs()[i];
        c.cpsr = jit_->Cpsr();
        c.fpscr = jit_->Fpscr();
        c.tls = cp15_->tpidrro;
    }
    void load(const Context& c) override {
        for (int i = 0; i < 16; i++) jit_->Regs()[i] = c.r[i];
        for (int i = 0; i < 64; i++) jit_->ExtRegs()[i] = c.ext[i];
        jit_->SetCpsr(c.cpsr);
        jit_->SetFpscr(c.fpscr);
        cp15_->tpidrro = c.tls;
    }
    void resume() override { stop_ = false; }

    // --- dynarmic callbacks ---
    template <typename T>
    T rd(uint32_t a) {
        T v{};
        if (mem_.read(a, &v, sizeof(T))) return v;
        uint64_t o = 0;
        if (on_unmapped_read && on_unmapped_read(a, (int)sizeof(T), o)) return (T)o;
        fault(a, "read");
        return 0;
    }
    template <typename T>
    void wr(uint32_t a, T v) {
        if (!mem_.write(a, &v, sizeof(T))) fault(a, "write");
    }
    void fault(uint32_t a, const char* kind) {
        if (stop_) return;  // already stopping: only report the first fault
        fprintf(stderr, "[cpu] unmapped %s at 0x%08x (pc=0x%08x lr=0x%08x)\n", kind, a, jit_->Regs()[15], jit_->Regs()[14]);
        if (on_fault) on_fault(jit_->Regs()[15], kind);
    }

    std::optional<uint32_t> MemoryReadCode(uint32_t a) override {
        if (stats::on) stats::code_reads.fetch_add(1, std::memory_order_relaxed);
        if (!mem_.is_mapped(a)) return std::nullopt;
        uint32_t v;
        memcpy(&v, mem_.ptr(a), 4);
        return v;
    }
    uint8_t MemoryRead8(uint32_t a) override { return rd<uint8_t>(a); }
    uint16_t MemoryRead16(uint32_t a) override { return rd<uint16_t>(a); }
    uint32_t MemoryRead32(uint32_t a) override { return rd<uint32_t>(a); }
    uint64_t MemoryRead64(uint32_t a) override { return rd<uint64_t>(a); }
    void MemoryWrite8(uint32_t a, uint8_t v) override { wr(a, v); }
    void MemoryWrite16(uint32_t a, uint16_t v) override { wr(a, v); }
    void MemoryWrite32(uint32_t a, uint32_t v) override { wr(a, v); }
    void MemoryWrite64(uint32_t a, uint64_t v) override { wr(a, v); }

    template <typename T>
    bool cas(uint32_t a, T v, T expected) {
        if (!mem_.is_mapped(a)) { fault(a, "exclusive write"); return false; }
        T* p = (T*)mem_.ptr(a);
        return __atomic_compare_exchange_n(p, &expected, v, false, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST);
    }
    bool MemoryWriteExclusive8(uint32_t a, uint8_t v, uint8_t e) override { return cas(a, v, e); }
    bool MemoryWriteExclusive16(uint32_t a, uint16_t v, uint16_t e) override { return cas(a, v, e); }
    bool MemoryWriteExclusive32(uint32_t a, uint32_t v, uint32_t e) override { return cas(a, v, e); }
    bool MemoryWriteExclusive64(uint32_t a, uint64_t v, uint64_t e) override { return cas(a, v, e); }

    void InterpreterFallback(uint32_t pc, size_t n) override {
        fprintf(stderr, "[cpu] interpreter fallback pc=0x%08x n=%zu insn=%08x thumb=%d\n", pc, n, mem_.r32(pc), (jit_->Cpsr() >> 5) & 1);
        if (on_fault) on_fault(pc, "interpreter fallback");
    }
    void CallSVC(uint32_t imm) override {
        svc_count++;
        if (stats::on) stats::svc.fetch_add(1, std::memory_order_relaxed);
        if (on_svc) on_svc(imm);
    }
    void ExceptionRaised(uint32_t pc, A32::Exception e) override {
        // Hints that are harmless in usermode.
        switch (e) {
        case A32::Exception::Yield:
        case A32::Exception::PreloadData:
        case A32::Exception::PreloadDataWithIntentToWrite:
        case A32::Exception::PreloadInstruction:
        case A32::Exception::SendEvent:
        case A32::Exception::SendEventLocal:
        case A32::Exception::WaitForEvent:
        case A32::Exception::WaitForInterrupt:
            return;
        default:
            break;
        }
        bool thumb = (jit_->Cpsr() >> 5) & 1;
        if ((e == A32::Exception::UndefinedInstruction || e == A32::Exception::DecodeError) && emulate_asimd(pc, thumb)) return;
        uint32_t insn = thumb ? (uint32_t)(mem_.r32(pc & ~1u)) : mem_.r32(pc);
        fprintf(stderr, "[cpu] exception %d at pc=0x%08x thumb=%d bytes=%08x lr=0x%08x\n", (int)e, pc, thumb, insn, jit_->Regs()[14]);
        if (on_fault) on_fault(pc, "exception");
    }
    // Advanced SIMD instructions dynarmic's A32 decoder leaves out, done here when they trap.
    // dynarmic has already set PC to the next instruction. Returns false if not handled.
    //   VADDHN / VRADDHN / VSUBHN / VRSUBHN  Dd = high half of each (Qn +/- Qm [+ round])
    //   (CoreGraphics' CGSColorMaskCopyARGB8888 uses VADDHN.I16.)
    bool emulate_asimd(uint32_t pc, bool thumb) {
        uint32_t a;
        if (thumb) {
            uint16_t h1 = 0, h2 = 0;
            if (!mem_.read(pc, &h1, 2) || !mem_.read(pc + 2, &h2, 2)) return false;
            if ((h1 & 0xef00) != 0xef00) return false;          // 111U 1111 ...
            a = 0xf2000000u | ((uint32_t)((h1 >> 12) & 1) << 24) | ((uint32_t)(h1 & 0xff) << 16) | h2;
        } else {
            if (!mem_.read(pc, &a, 4)) return false;
            if ((a & 0xfe000000u) != 0xf2000000u) return false;
        }
        uint32_t size = (a >> 20) & 3, opc = (a >> 8) & 0xf;
        if (!(a & (1u << 23)) || size == 3 || (a & 0x50) || (opc != 4 && opc != 6)) return false;
        bool u = (a >> 24) & 1, sub = opc == 6;
        uint32_t d = (((a >> 22) & 1) << 4) | ((a >> 12) & 0xf);
        uint32_t n = (((a >> 7) & 1) << 4) | ((a >> 16) & 0xf);
        uint32_t m = (((a >> 5) & 1) << 4) | (a & 0xf);
        if ((n & 1) || (m & 1)) return false;                    // Qn, Qm
        auto& x = jit_->ExtRegs();
        auto dreg = [&](uint32_t i) { return (uint64_t)x[2 * i] | ((uint64_t)x[2 * i + 1] << 32); };
        uint64_t qn[2] = {dreg(n), dreg(n + 1)}, qm[2] = {dreg(m), dreg(m + 1)};
        unsigned es = 8u << size, wide = 2 * es, count = 64 / es;
        uint64_t wmask = wide == 64 ? ~0ull : ((1ull << wide) - 1), out = 0;
        for (unsigned i = 0; i < count; i++) {
            unsigned bit = i * wide;
            uint64_t vn = (qn[bit / 64] >> (bit % 64)) & wmask, vm = (qm[bit / 64] >> (bit % 64)) & wmask;
            uint64_t r = sub ? vn - vm : vn + vm;
            if (u) r += 1ull << (es - 1);                         // rounding forms
            r = ((r & wmask) >> es) & ((1ull << es) - 1);
            out |= r << (i * es);
        }
        x[2 * d] = (uint32_t)out;
        x[2 * d + 1] = (uint32_t)(out >> 32);
        return true;
    }
    // Called only with cycle counting on (IOSUSER_STATS): ticks = guest instructions since the
    // last call. dynarmic compares the remaining count as signed (<= 0 exits Run()), so the
    // budget must stay positive. With counting on, linked blocks test only the budget, not the
    // halt flag, so a small budget (about 1 ms of guest code) keeps halt()/kicks prompt; run()
    // simply re-enters Run() when the budget runs out.
    void AddTicks(uint64_t t) override {
        stats::insns.fetch_add(t, std::memory_order_relaxed);
        if (insn_sink) insn_sink->fetch_add(t, std::memory_order_relaxed);
    }
    uint64_t GetTicksRemaining() override { return stats::on ? 1000000ull : ~0ull; }

private:
    mem::GuestMem& mem_;
    bool trace_;
    std::atomic<bool> stop_{false};
    std::shared_ptr<ExclusiveMonitorHandle> monitor_;
    size_t slot_;
    std::shared_ptr<Cp15> cp15_;
    std::unique_ptr<A32::Jit> jit_;
};

}  // namespace

std::unique_ptr<Cpu> make_dynarmic_a32(mem::GuestMem& mem, bool trace, std::shared_ptr<ExclusiveMonitorHandle> monitor, size_t slot) {
    return std::make_unique<DynarmicA32>(mem, trace, std::move(monitor), slot);
}

}  // namespace cpu
