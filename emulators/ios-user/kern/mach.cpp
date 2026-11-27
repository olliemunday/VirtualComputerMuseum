// Mach traps and the kernel MIG server for task / thread / host / clock ports
// (mach_port_*, task_*, mach_vm_*, host_*, semaphore_create, thread_*).
#include "kern/host_time.h"
#include <sys/time.h>

#include <cstdio>
#include <cstring>
#include <ctime>
#include <thread>

#include "kern/ipc/mig.h"
#include "kern/kernel.h"
#include "kern/sync.h"
#include "kern/host_vm.h"

namespace kern {

using namespace ipc;

namespace {

struct TaskObj : KObject {
    Task* t;
    explicit TaskObj(Task* tt) : t(tt) {}
    const char* kind() const override { return "task"; }
    void handle(Kernel& k, Task& s, std::unique_ptr<Message> m) override { k.kernel_mig(s, std::move(m), t, nullptr); }
};
struct ThreadObj : KObject {
    Thread* th;
    explicit ThreadObj(Thread* x) : th(x) {}
    const char* kind() const override { return "thread"; }
    void handle(Kernel& k, Task& s, std::unique_ptr<Message> m) override { k.kernel_mig(s, std::move(m), th->task, th); }
};
struct HostObj : KObject {
    bool priv;
    explicit HostObj(bool p) : priv(p) {}
    const char* kind() const override { return priv ? "host_priv" : "host"; }
    void handle(Kernel& k, Task& s, std::unique_ptr<Message> m) override { k.kernel_mig(s, std::move(m), nullptr, nullptr); }
};

// A memory entry (mach_make_memory_entry): a host alias of the source pages, so mach_vm_map
// of the entry in any task shares them (CA shmem, IOSurface-less shared buffers). Host-page
// (16K) granular: `delta` is the offset of the requested start inside the first host page.
struct MemEntryObj : KObject {
    void* host = nullptr;
    size_t hlen = 0;
    uint32_t delta = 0, size = 0;
    ~MemEntryObj() override { host_unalias(host, hlen); }
    const char* kind() const override { return "mem_entry"; }
    void handle(Kernel& k, Task&, std::unique_ptr<Message> m) override {
        auto rep = Reply::error(*m, MIG_BAD_ID);
        if (rep->dest) k.ipc.deliver(std::move(rep));
        k.ipc.destroy_message(std::move(m));
    }
};

// Find the region at or above addr: [start, end) of consecutive mapped guest pages.
bool find_region(mem::GuestMem& g, uint32_t addr, uint32_t& start, uint32_t& end) {
    uint64_t a = addr & ~mem::kPageMask;
    while (a < 0x100000000ull && !g.is_mapped((uint32_t)a)) a += mem::kPageSize;
    if (a >= 0x100000000ull) return false;
    uint64_t b = a;
    while (b < 0x100000000ull && g.is_mapped((uint32_t)b)) b += mem::kPageSize;
    start = (uint32_t)a; end = (uint32_t)std::min<uint64_t>(b, 0xfffff000ull);
    return true;
}

// A send right made from a kernel-held port (like ipc_port_make_send).
Right send_right(const PortRef& p) {
    if (!p || p->dead) return Right{};
    p->srights++;
    return Right{p, PORT_SEND};
}
uint32_t give_send(Kernel& k, Task& t, const PortRef& p) { return k.ipc.insert(t, send_right(p)); }

// vm_allocate / vm_map fixed without VM_FLAGS_OVERWRITE: fail on an occupied range, else map
// fresh zero pages. The check and the map are one step under the page-table lock; with a
// separate check, another thread's anywhere allocation could land in the range in between
// and be overwritten. The Jits are invalidated after the lock is dropped, as do_mmap does.
uint32_t map_fixed_if_free(Kernel& k, Task& tt, uint32_t addr, uint32_t size, int& err) {
    uint32_t where = addr & ~mem::kPageMask;
    uint32_t len = ((addr + size + mem::kPageMask) & ~mem::kPageMask) - where;
    {
        std::lock_guard<std::recursive_mutex> g(tt.mem->mu);
        if (!size || !tt.mem->range_free(where, len)) { err = 1; return 0; }
        tt.mem->map(where, len, 3);
    }
    err = 0;
    k.invalidate(tt, where, len);
    return where;
}

}  // namespace

std::shared_ptr<KObject> make_host_kobject(Kernel&, bool priv) { return std::make_shared<HostObj>(priv); }
std::shared_ptr<KObject> make_task_kobject(Kernel&, Task* t) { return std::make_shared<TaskObj>(t); }
std::shared_ptr<KObject> make_thread_kobject(Kernel&, Thread* t) { return std::make_shared<ThreadObj>(t); }

void Kernel::mach_trap(int num) {
    cpu::Cpu& c = cpu();
    uint32_t r0 = c.reg(0);
    int32_t ret = KERN_SUCCESS;
    if (trace) {
        static thread_local unsigned fast = 0;
        if ((num == -3 || num == -59 || num == -61) && (++fast == 5000 || fast == 500000))
            fprintf(stderr, "[mach] t%llu %u fast traps (last %d) pc=0x%08x lr=0x%08x\n", (unsigned long long)thread().tid, fast, num, c.reg(15), c.reg(14));
    }
    if (num == -3) {  // mach_absolute_time -> r0:r1
        uint64_t t = mach_absolute_time();
        c.set_reg(0, (uint32_t)t);
        c.set_reg(1, (uint32_t)(t >> 32));
        return;
    }
    if (num == -59 || num == -61) {  // swtch_pri, thread_switch
        static thread_local unsigned spins = 0;
        ++spins;
        if ((trace && spins == 1000) || spins == 1000000)  // a million yields: almost surely a livelock
            fprintf(stderr, "[mach] t%llu %u yields (spin?) pc=0x%08x lr=0x%08x r0=0x%x\n", (unsigned long long)thread().tid, spins, c.reg(15), c.reg(14), r0);
        std::this_thread::yield();
        c.set_reg(0, 0);
        return;
    }
    std::unique_lock<std::mutex> lk(ipc.mu);
    Task& t = task();
    switch (num) {
    case -26: {  // mach_reply_port
        uint32_t name = 0;
        ipc.allocate(t, RIGHT_RECEIVE, name);
        t.space.find(name)->port->label = "reply";
        ret = (int32_t)name;
        break;
    }
    case -27: ret = (int32_t)give_send(*this, t, thread().port); break;
    case -28: ret = (int32_t)give_send(*this, t, t.self); break;
    case -29: ret = (int32_t)give_send(*this, t, host_port); break;
    case -31: {
        // mach_msg_trap(msg, option, send_size, rcv_size, rcv_name, timeout, notify)
        uint32_t option = c.reg(1);
        ret = KERN_SUCCESS;
        if (option & 1) ret = ipc.send(t, r0, option, c.reg(2), c.reg(5));
        if (trace && (option & 2)) fprintf(stderr, "[mach] t%llu mach_msg receive on 0x%x (timeout %s%u)\n", (unsigned long long)thread().tid, c.reg(4), (option & 0x100) ? "" : "none/", c.reg(5));
        if (ret == KERN_SUCCESS && (option & 2)) ret = ipc.receive(t, r0, option, c.reg(3), c.reg(4), c.reg(5), lk);
        if (trace && ret) fprintf(stderr, "[mach] t%llu mach_msg opt 0x%x -> 0x%x\n", (unsigned long long)thread().tid, option, ret);
        break;
    }
    case -33: case -34: case -35: case -36: case -37: case -38: case -39:
        ret = sem_trap(*this, num, lk);
        break;
    case -44:    // task_name_for_pid(target, pid, *name)
    case -45: {  // task_for_pid(target, pid, *task)
        // Any live task (everything runs as root here).
        Task* target = (c.reg(1) == 0) ? &t : find_task((int)c.reg(1));
        if (target && !target->zombie && target->self) { mem().w32(c.reg(2), give_send(*this, t, target->self)); ret = 0; }
        else ret = KERN_FAILURE;
        break;
    }
    case -46: {  // pid_for_task(task, *pid)
        Entry* e = t.space.find(r0);
        TaskObj* to = (e && e->port) ? dynamic_cast<TaskObj*>(e->port->kobj.get()) : nullptr;
        if (to) { mem().w32(c.reg(1), (uint32_t)to->t->pid); ret = 0; }
        else ret = KERN_FAILURE;
        break;
    }
    case -89: {  // mach_timebase_info_trap(info*)
        kern::HostTimebase tb;
        mach_timebase_info(&tb);
        uint32_t v[2] = {tb.numer, tb.denom};
        mem().write(r0, v, 8);
        break;
    }
    case -91: ret = (int32_t)timers->create(t); break;                                                     // mk_timer_create
    case -92: ret = ipc.mod_refs(t, r0, RIGHT_RECEIVE, -1); break;                                          // mk_timer_destroy
    case -93: ret = timers->arm(t, r0, (uint64_t)c.reg(1) | ((uint64_t)c.reg(2) << 32)); break;             // mk_timer_arm(name, u64)
    case -94: ret = timers->cancel(t, r0, c.reg(1)); break;                                                 // mk_timer_cancel(name, *u64)
    default: {
        auto it = table.trap_names.find(num);
        fprintf(stderr, "[mach] UNIMPLEMENTED trap %d %s(0x%x, 0x%x, 0x%x) lr=0x%08x -> KERN_FAILURE\n", num,
                it == table.trap_names.end() ? "?" : it->second, r0, c.reg(1), c.reg(2), c.reg(14));
        ret = KERN_FAILURE;
    }
    }
    if (trace && num != -31) fprintf(stderr, "[mach] t%llu trap %d = 0x%x\n", (unsigned long long)thread().tid, num, ret);
    c.set_reg(0, (uint32_t)ret);
}

// --- mach_port_* helpers ---

static uint32_t type_of(const Entry& e) {
    uint32_t t = e.type;
    if (e.dnrequest) t |= TYPE_DNREQUEST;
    return t;
}

// Installs `r` under a caller-chosen name (mach_port_insert_right).
static int32_t insert_at(Kernel& k, Task& t, uint32_t name, Right r) {
    Space& s = t.space;
    if (!r.port) return KERN_INVALID_CAPABILITY;
    Port* p = r.port.get();
    Entry* e = s.find(name);
    if (e) {
        if (e->port.get() != p) { k.ipc.release(r); return KERN_NAME_EXISTS; }
        if (r.type == PORT_SEND) {
            if (e->type & TYPE_SEND) { e->urefs++; p->srights--; }
            else { e->type |= TYPE_SEND; e->urefs = 1; }
        } else if (r.type == PORT_RECEIVE) {
            e->type |= TYPE_RECEIVE; p->receiver = &t;
        } else {
            k.ipc.release(r);
            return KERN_RIGHT_EXISTS_COMPAT;
        }
        return KERN_SUCCESS;
    }
    if (r.type != PORT_SEND_ONCE && s.rev.count(p)) { k.ipc.release(r); return KERN_RIGHT_EXISTS_COMPAT; }
    Entry ne;
    ne.port = r.port;
    if (r.type == PORT_SEND) { ne.type = TYPE_SEND; ne.urefs = 1; s.rev[p] = name; }
    else if (r.type == PORT_RECEIVE) { ne.type = TYPE_RECEIVE; p->receiver = &t; s.rev[p] = name; }
    else ne.type = TYPE_SEND_ONCE;
    s.names[name] = std::move(ne);
    return KERN_SUCCESS;
}

void Kernel::kernel_mig(Task& sender, std::unique_ptr<Message> mp, Task* target, Thread* target_thread) {
    Message& m = *mp;
    Req q(m);
    Task& tt = target ? *target : sender;
    if (trace) fprintf(stderr, "[mig] t%llu id %d %s to %s\n", (unsigned long long)thread().tid, m.id, mig_name(m.id), m.dest.port->label.c_str());
    std::unique_ptr<Message> rep;
    auto simple = [&](int32_t kr) { rep = Reply::error(m, kr); };

    if (tt.zombie || !tt.mem) {
        simple(KERN_INVALID_TASK);
        if (rep && rep->dest) ipc.deliver(std::move(rep));
        ipc.destroy_message(std::move(mp));
        return;
    }
    switch (m.id) {
    // ---- mach_port (target task's space) ----
    case 3200: {  // mach_port_names -> names[], types[]
        std::vector<uint8_t> names, types;
        for (auto& [n, e] : tt.space.names) {
            uint32_t ty = type_of(e);
            names.insert(names.end(), (uint8_t*)&n, (uint8_t*)&n + 4);
            types.insert(types.end(), (uint8_t*)&ty, (uint8_t*)&ty + 4);
        }
        uint32_t cnt = (uint32_t)tt.space.names.size();
        Reply r(m); r.ool(std::move(names)); r.ool(std::move(types)); r.ndr(); r.u32(cnt); r.u32(cnt);
        rep = r.build();
        break;
    }
    case 3201: {  // mach_port_type(name) -> ptype
        Entry* e = tt.space.find(q.arg(0));
        Reply r(m); r.ndr(); r.u32(e ? 0 : KERN_INVALID_NAME); r.u32(e ? type_of(*e) : 0);
        rep = r.build();
        break;
    }
    case 3203:    // mach_port_allocate_name(right, name)
    case 3204: {  // mach_port_allocate(right) -> name
        uint32_t name = 0;
        int32_t kr = ipc.allocate(tt, q.arg(0), name, m.id == 3203 ? q.arg(1) : 0);
        Reply r(m); r.ndr(); r.u32(kr);
        if (m.id == 3204) r.u32(name);
        rep = r.build();
        break;
    }
    case 3205: {  // mach_port_destroy(name)
        Entry* e = tt.space.find(q.arg(0));
        if (e) ipc.drop_entry(tt, q.arg(0));
        simple(e ? KERN_SUCCESS : KERN_INVALID_NAME);
        break;
    }
    case 3206: {  // mach_port_deallocate(name)
        uint32_t name = q.arg(0);
        Entry* e = tt.space.find(name);
        int32_t kr;
        if (!e) kr = (name == 0 || name == NAME_DEAD) ? KERN_SUCCESS : KERN_INVALID_NAME;
        else if (e->type & TYPE_SEND_ONCE) kr = ipc.mod_refs(tt, name, RIGHT_SEND_ONCE, -1);
        else if (e->type & TYPE_DEAD_NAME) kr = ipc.mod_refs(tt, name, RIGHT_DEAD_NAME, -1);
        else if (e->type & TYPE_SEND) kr = ipc.mod_refs(tt, name, RIGHT_SEND, -1);
        else kr = KERN_INVALID_RIGHT;
        if (kr && trace) fprintf(stderr, "[mig]   mach_port_deallocate(0x%x) = %d\n", name, kr);
        simple(kr);
        break;
    }
    case 3207: {  // mach_port_get_refs(name, right) -> refs
        Entry* e = tt.space.find(q.arg(0));
        uint32_t right = q.arg(1), refs = 0;
        int32_t kr = e ? 0 : KERN_INVALID_NAME;
        if (e) {
            if (right == RIGHT_SEND) refs = (e->type & TYPE_SEND) ? e->urefs : 0;
            else if (right == RIGHT_RECEIVE) refs = (e->type & TYPE_RECEIVE) ? 1 : 0;
            else if (right == RIGHT_SEND_ONCE) refs = (e->type & TYPE_SEND_ONCE) ? 1 : 0;
            else if (right == RIGHT_PORT_SET) refs = (e->type & TYPE_PORT_SET) ? 1 : 0;
            else if (right == RIGHT_DEAD_NAME) refs = (e->type & TYPE_DEAD_NAME) ? e->urefs : 0;
        }
        Reply r(m); r.ndr(); r.u32(kr); r.u32(refs);
        rep = r.build();
        break;
    }
    case 3208:  // mach_port_mod_refs(name, right, delta)
        simple(ipc.mod_refs(tt, q.arg(0), q.arg(1), (int32_t)q.arg(2)));
        break;
    case 3210: {  // mach_port_set_mscount(name, mscount)
        Entry* e = tt.space.find(q.arg(0));
        if (e && (e->type & TYPE_RECEIVE)) e->port->mscount = q.arg(1);
        simple(e ? 0 : KERN_INVALID_NAME);
        break;
    }
    case 3211: {  // mach_port_get_set_status(name) -> members[]
        Entry* e = tt.space.find(q.arg(0));
        if (!e || !(e->type & TYPE_PORT_SET)) { simple(KERN_INVALID_RIGHT); break; }
        std::vector<uint8_t> v;
        for (Port* p : e->pset->members) {
            auto it = tt.space.rev.find(p);
            uint32_t n = it == tt.space.rev.end() ? 0 : it->second;
            v.insert(v.end(), (uint8_t*)&n, (uint8_t*)&n + 4);
        }
        uint32_t cnt = (uint32_t)e->pset->members.size();
        Reply r(m); r.ool(std::move(v)); r.ndr(); r.u32(cnt);
        rep = r.build();
        break;
    }
    case 3212:    // mach_port_move_member(member, after)
    case 3226:    // mach_port_insert_member(name, pset)
    case 3227: {  // mach_port_extract_member(name, pset)
        Entry* e = tt.space.find(q.arg(0));
        uint32_t setn = q.arg(1);
        Entry* se = setn ? tt.space.find(setn) : nullptr;
        if (!e || !(e->type & TYPE_RECEIVE)) { simple(KERN_INVALID_RIGHT); break; }
        if (setn && (!se || !(se->type & TYPE_PORT_SET))) { simple(KERN_INVALID_RIGHT); break; }
        Port* p = e->port.get();
        // xnu: a port may be in several sets. insert/extract add or drop one membership;
        // move_member leaves every set and joins `after` (0 = none).
        bool in = se && std::find(p->sets.begin(), p->sets.end(), se->pset.get()) != p->sets.end();
        if (m.id == 3227) {
            if (!in) { simple(KERN_NOT_IN_SET); break; }
            port_set_leave(p, se->pset.get());
        } else if (m.id == 3226) {
            if (!se) { simple(KERN_INVALID_RIGHT); break; }
            if (in) { simple(KERN_ALREADY_IN_SET_COMPAT); break; }
            port_set_join(p, se->pset.get());
        } else {
            port_set_leave_all(p);
            if (se) port_set_join(p, se->pset.get());
        }
        if (m.id != 3227 && se && !p->queue.empty()) { ipc.cv.notify_all(); if (ipc.on_enqueue) ipc.on_enqueue(); }
        simple(KERN_SUCCESS);
        break;
    }
    case 3213: {  // mach_port_request_notification(name, msgid, sync, notify) -> previous
        uint32_t name = q.arg(0), msgid = q.arg(1), sync = q.arg(2);
        Desc* d = q.desc(0);
        Right notify = d ? std::move(d->right) : Right{};
        Entry* e = tt.space.find(name);
        Right prev;
        int32_t kr = KERN_SUCCESS;
        if (!e) kr = KERN_INVALID_NAME;
        else if (msgid == 72) {  // MACH_NOTIFY_DEAD_NAME
            if (e->type & TYPE_DEAD_NAME) {
                // xnu: fires at once, carrying a user reference on the dead name.
                if (notify) { e->urefs++; ipc.send_dead_name(notify.port, name); notify = Right{}; }
            } else if (!(e->type & (TYPE_SEND | TYPE_RECEIVE | TYPE_SEND_ONCE))) {
                kr = KERN_INVALID_RIGHT;
            } else {
                if (e->dnrequest) prev = Right{std::move(e->dnrequest), PORT_SEND_ONCE};
                e->dnrequest = notify.port;
                notify.port.reset();
            }
        } else if (msgid == 70) {  // MACH_NOTIFY_NO_SENDERS
            if (!(e->type & TYPE_RECEIVE)) kr = KERN_INVALID_RIGHT;
            else {
                Port& p = *e->port;
                if (p.nsrequest) prev = Right{std::move(p.nsrequest), PORT_SEND_ONCE};
                p.nsrequest = notify.port;
                p.nsrequest_sync = sync;
                notify.port.reset();
                if (p.nsrequest && p.srights == 0 && sync <= p.mscount) ipc.notify_no_senders(p);
            }
        } else if (msgid == 69) {  // MACH_NOTIFY_PORT_DESTROYED: receive right only
            if (!(e->type & TYPE_RECEIVE)) kr = KERN_INVALID_RIGHT;
            else {
                Port& p = *e->port;
                if (p.pdrequest) prev = Right{std::move(p.pdrequest), PORT_SEND_ONCE};
                p.pdrequest = notify.port;
                notify.port.reset();
            }
        } else {
            kr = KERN_INVALID_VALUE;
        }
        if (notify) ipc.release(notify);
        if (kr) { ipc.release(prev); simple(kr); break; }
        // `previous` is always a send-once right (MIG checks MOVE_SEND_ONCE even when it is null).
        prev.type = PORT_SEND_ONCE;
        Reply r(m); r.port(std::move(prev));
        rep = r.build();
        break;
    }
    case 3214: {  // mach_port_insert_right(name, poly)
        Desc* d = q.desc(0);
        Right r = d ? std::move(d->right) : Right{};
        simple(insert_at(*this, tt, q.arg(0), std::move(r)));
        break;
    }
    case 3215: {  // mach_port_extract_right(name, msgt_name) -> poly
        Right r;
        int32_t kr = ipc.copyin(tt, q.arg(0), (uint8_t)q.arg(1), r);
        if (kr) { simple(kr); break; }
        Reply rr(m); rr.port(std::move(r));
        rep = rr.build();
        break;
    }
    case 3216: {  // mach_port_set_seqno(name, seqno)
        Entry* e = tt.space.find(q.arg(0));
        if (e && (e->type & TYPE_RECEIVE)) e->port->seqno = q.arg(1);
        simple(e ? 0 : KERN_INVALID_NAME);
        break;
    }
    case 3217: {  // mach_port_get_attributes(name, flavor, count) -> count, info[]
        Entry* e = tt.space.find(q.arg(0));
        uint32_t flavor = q.arg(1), cnt = q.arg(2);
        if (!e) { simple(KERN_INVALID_NAME); break; }
        std::vector<uint32_t> info;
        if (flavor == 1) info = {e->port ? e->port->qlimit : 5};                    // MACH_PORT_LIMITS_INFO
        else if (flavor == 2) {                                                        // MACH_PORT_RECEIVE_STATUS
            if (!(e->type & TYPE_RECEIVE)) { simple(KERN_INVALID_RIGHT); break; }
            Port& p = *e->port;
            uint32_t pset = 0;
            if (p.pset)
                for (auto& [n, se] : tt.space.names)
                    if (se.pset.get() == p.pset) pset = n;
            info = {pset, p.seqno, p.mscount, p.qlimit, (uint32_t)p.queue.size(), p.sorights, p.srights ? 1u : 0u, p.pdrequest ? 1u : 0u,
                    p.nsrequest ? 1u : 0u, 0};
        } else if (flavor == 3) info = {0};                                           // MACH_PORT_DNREQUESTS_SIZE
        else { simple(KERN_INVALID_ARGUMENT); break; }
        if (info.size() > cnt) info.resize(cnt);
        Reply r(m); r.ndr(); r.u32(0); r.u32((uint32_t)info.size());
        for (uint32_t v : info) r.u32(v);
        rep = r.build();
        break;
    }
    case 3218: {  // mach_port_set_attributes(name, flavor, count, info[])
        Entry* e = tt.space.find(q.arg(0));
        if (e && e->port && q.arg(1) == 1) e->port->qlimit = q.arg(3);
        simple(e ? 0 : KERN_INVALID_NAME);
        break;
    }
    case 3222: {  // mach_port_get_srights(name) -> srights
        Entry* e = tt.space.find(q.arg(0));
        Reply r(m); r.ndr(); r.u32(e ? 0 : KERN_INVALID_NAME); r.u32(e && e->port ? e->port->srights : 0);
        rep = r.build();
        break;
    }
    case 3228: {  // mach_port_get_context(name) -> context (u64)
        Entry* e = tt.space.find(q.arg(0));
        Reply r(m); r.ndr(); r.u32(e ? 0 : KERN_INVALID_NAME); r.u64(e && e->port ? e->port->context : 0);
        rep = r.build();
        break;
    }
    case 3229: {  // mach_port_set_context(name, u64)
        Entry* e = tt.space.find(q.arg(0));
        if (e && e->port) e->port->context = q.arg64(1);
        simple(e ? 0 : KERN_INVALID_NAME);
        break;
    }

    // ---- task ----
    case 3402: {  // task_threads -> act_list[] (OOL ports)
        std::vector<Right> v;
        for (Thread* th : tt.threads) v.push_back(send_right(th->port));
        uint32_t cnt = (uint32_t)v.size();
        Reply r(m); r.ool_ports(std::move(v), PORT_SEND); r.ndr(); r.u32(cnt);
        rep = r.build();
        break;
    }
    case 3403: {  // mach_ports_register(init_port_set[])
        Desc* d = q.desc(0);
        for (int i = 0; i < 3; i++) tt.registered[i].reset();
        if (d)
            for (size_t i = 0; i < d->ports.size() && i < 3; i++) {
                tt.registered[i] = d->ports[i].port;
                ipc.release(d->ports[i]);
            }
        simple(0);
        break;
    }
    case 3404: {  // mach_ports_lookup -> init_port_set[]
        std::vector<Right> v;
        for (auto& p : tt.registered) v.push_back(send_right(p));
        Reply r(m); r.ool_ports(std::move(v), PORT_SEND); r.ndr(); r.u32(3);
        rep = r.build();
        break;
    }
    case 3405: {  // task_info(flavor, count) -> count, info[]
        uint32_t flavor = q.arg(0), cnt = q.arg(1);
        std::vector<uint32_t> info(cnt, 0);
        if (flavor == 5 && cnt >= 8) { info[0] = 0; info[1] = 0; info[2] = 4u << 20; info[3] = 64u << 20; }  // TASK_BASIC_INFO
        Reply r(m); r.ndr(); r.u32(0); r.u32(cnt);
        for (uint32_t v : info) r.u32(v);
        rep = r.build();
        break;
    }
    case 3409: {  // task_get_special_port(which) -> port
        uint32_t which = q.arg(0);
        PortRef p;
        if (which == 1) p = tt.self;                       // TASK_KERNEL_PORT
        else if (which == 2) p = host_port;                // TASK_HOST_PORT
        else if (which < 8) p = tt.special[which];
        Reply r(m); r.port(send_right(p));
        rep = r.build();
        if (trace) fprintf(stderr, "[mig]   task_get_special_port(%u) -> %s\n", which, p ? p->label.c_str() : "null");
        break;
    }
    case 3410: {  // task_set_special_port(which, port)
        uint32_t which = q.arg(0);
        Desc* d = q.desc(0);
        if (which < 8 && which != 1 && d) {
            tt.special[which] = d->right.port;
            ipc.release(d->right);
        }
        simple(0);
        break;
    }
    case 3412: {  // thread_create_running(flavor, count, state[]) -> child_act
        // iOS 3 libSystem's pthread_create on ARM (no bsdthread_register): it maps the stack and
        // pthread itself and starts the thread at _pthread_body with an ARM_THREAD_STATE.
        uint32_t flavor = q.arg(0), cnt = q.arg(1);
        if (flavor != 1 || cnt < 17) { simple(KERN_INVALID_ARGUMENT); break; }
        uint32_t st[17];
        for (int i = 0; i < 17; i++) st[i] = q.arg(2 + i);
        Thread* nt = create_thread(tt, true, [st](cpu::Cpu& c) {
            for (int i = 0; i < 15; i++) c.set_reg(i, st[i]);
            uint32_t pc = st[15];
            bool thumb = (st[16] & 0x20) || (pc & 1);
            c.set_reg(15, pc & ~1u);
            c.set_cpsr(0x10 | (thumb ? 0x20 : 0));
        });
        Reply r(m); r.port(send_right(nt->port));
        rep = r.build();
        if (trace) fprintf(stderr, "[thr] thread_create_running pc 0x%x sp 0x%x r0 0x%x -> tid %llu\n", st[15], st[13], st[0], (unsigned long long)nt->tid);
        break;
    }
    case 3413:  // task_set_exception_ports: accepted, nothing raised
        simple(0);
        break;
    case 3418: {  // semaphore_create(policy, value) -> semaphore
        PortRef s = new_semaphore(*this, (int)q.arg(1));
        Reply r(m); r.port(send_right(s));
        rep = r.build();
        break;
    }
    case 3419:  // semaphore_destroy(semaphore)
        simple(0);
        break;

    // ---- thread ----
    case 3600: {  // thread_terminate (iOS 3 pthread_exit on ARM: thread_terminate(mach_thread_self()))
        Thread* th = target_thread;
        if (!th) { simple(KERN_INVALID_ARGUMENT); break; }
        if (trace) fprintf(stderr, "[thr] thread_terminate tid %llu (from tid %llu)\n", (unsigned long long)th->tid, (unsigned long long)thread().tid);
        th->terminate = true;
        th->port_dies = true;   // iOS 3 _pthread_reap_thread polls mach_port_type until the name is dead
        if (th == &thread()) cpu().halt();
        else kick(*th);
        simple(0);
        break;
    }
    case 3605:    // thread_suspend / thread_resume: accepted (threads always run)
    case 3606:
        simple(0);
        break;
    case 3603: {  // thread_get_state(flavor, count) -> count, state[]
        // The target's registers from its Jit (cpu::Cpu::save). A thread blocked in a syscall or
        // trap (most of them: mach_msg, semaphores, kevent) is outside its Jit, so this is its
        // exact user state at the svc. For one running guest code it is the state at its last Jit
        // exit (best effort: nothing is stopped; thread_suspend is not implemented).
        // ARM_THREAD_STATE (1): r0-r12, sp, lr, pc, cpsr (17); ARM_VFP_STATE (2): s0-s63, fpscr
        // (65); ARM_EXCEPTION_STATE (3): exception, fsr, far (3, zero); others zero.
        uint32_t flavor = q.arg(0), cnt = q.arg(1);
        uint32_t st[65] = {};
        uint32_t n = 0;
        cpu::Context c;
        bool have = false;
        Thread* th = target_thread;
        {
            std::lock_guard<std::mutex> tg(threads_mu);   // a dying thread hands its Jit to spare_cpu under it
            if (th && th->cpu && !th->task->zombie) { th->cpu->save(c); have = true; }
        }
        if (flavor == 1) { if (have) { memcpy(st, c.r, 64); st[16] = c.cpsr; } n = 17; }
        else if (flavor == 2) { if (have) { memcpy(st, c.ext, 256); st[64] = c.fpscr; } n = 65; }
        else if (flavor == 3) n = 3;
        else n = std::min<uint32_t>(cnt, 65);
        if (!th) { simple(KERN_INVALID_ARGUMENT); break; }
        if (n > cnt) n = cnt;
        Reply r(m); r.ndr(); r.u32(0); r.u32(n);
        for (uint32_t i = 0; i < n; i++) r.u32(st[i]);
        rep = r.build();
        break;
    }
    case 3612: {  // thread_info(flavor, count)
        uint32_t cnt = q.arg(1);
        Reply r(m); r.ndr(); r.u32(0); r.u32(cnt);
        for (uint32_t i = 0; i < cnt; i++) r.u32(0);
        rep = r.build();
        break;
    }
    case 3616: {  // thread_policy(policy, base[], set_limit): accept
        simple(0);
        break;
    }
    case 3617: simple(0); break;  // thread_policy_set
    case 3618: {                  // thread_policy_get(flavor, count, get_default) -> count, info, get_default
        uint32_t cnt = q.arg(1);
        Reply r(m); r.ndr(); r.u32(0); r.u32(cnt);
        for (uint32_t i = 0; i < cnt; i++) r.u32(0);
        r.u32(1);
        rep = r.build();
        break;
    }

    // ---- mach_vm (32-bit libSystem: 32-bit address/size fields) ----
    case 4800: {  // mach_vm_allocate(inout address, size, flags)
        uint32_t addr = q.arg(0), size = q.arg(1), flags = q.arg(2);
        int err = 0;
        uint32_t where = 0;
        if (!(flags & 1) && addr == 0) err = 1;  // fixed at page zero
        // Fixed without VM_FLAGS_OVERWRITE (0x4000) fails on an occupied range (malloc's realloc
        // grows large blocks in place this way).
        else if (!(flags & 1) && !(flags & 0x4000)) where = map_fixed_if_free(*this, tt, addr, size, err);
        else where = do_mmap(addr, size, 3, (flags & 1) ? 0x1002 : 0x1012, -1, 0, err);
        Reply r(m); r.ndr(); r.u32(err ? KERN_NO_SPACE : 0); r.u32(where);
        rep = r.build();
        if (trace) fprintf(stderr, "[mig]   vm_allocate(0x%x, 0x%x, flags %u) = 0x%x\n", addr, size, flags, where);
        break;
    }
    case 4801: {  // mach_vm_deallocate(address, size)
        uint32_t addr = q.arg(0), size = q.arg(1);
        if (size) { tt.mem->unmap(addr, size); invalidate(tt, addr, size); }
        simple(0);
        break;
    }
    case 4807: {  // mach_vm_copy(source, size, dest) within the target task
        uint32_t src = q.arg(0), size = q.arg(1), dst = q.arg(2);
        std::vector<uint8_t> buf(size);
        bool ok = tt.mem->read(src, buf.data(), size) && tt.mem->write(dst, buf.data(), size);
        if (ok) invalidate(tt, dst, size);
        simple(ok ? 0 : KERN_INVALID_ADDRESS);
        break;
    }
    case 4808: {  // mach_vm_read_overwrite(address, size, data) -> outsize: target task -> sender
        uint32_t src = q.arg(0), size = q.arg(1), dst = q.arg(2);
        std::vector<uint8_t> buf(size);
        bool ok = tt.mem->read(src, buf.data(), size) && sender.mem->write(dst, buf.data(), size);
        if (!ok) { simple(KERN_INVALID_ADDRESS); break; }
        Reply r(m); r.ndr(); r.u32(0); r.u32(size);
        rep = r.build();
        break;
    }
    case 4804: {  // mach_vm_read(address, size) -> OOL data, dataCnt: target task -> sender
        uint32_t src = q.arg(0), size = q.arg(1);
        std::vector<uint8_t> buf(size);
        if (size > (64u << 20) || !tt.mem->read(src, buf.data(), size)) { simple(KERN_INVALID_ADDRESS); break; }
        Reply r(m); r.ool(std::move(buf)); r.ndr(); r.u32(size);
        rep = r.build();
        break;
    }
    case 4816: {  // mach_vm_region(inout address, flavor, infoCnt) -> address, size, info[], object_name
        uint32_t addr = q.arg(0), flavor = q.arg(1), cnt = q.arg(2);
        uint32_t start, end;
        std::lock_guard<std::recursive_mutex> g(tt.mem->mu);
        if (!find_region(*tt.mem, addr, start, end)) { simple(KERN_INVALID_ADDRESS); break; }
        uint32_t info[10] = {};
        uint32_t n = 0;
        if (flavor == 9) {         // VM_REGION_BASIC_INFO_64: prot, max, inherit, shared, reserved, offset(u64), behavior, wired(u16)
            info[0] = 3; info[1] = 7; info[2] = 1; n = 9;
        } else if (flavor == 10) { // VM_REGION_BASIC_INFO
            info[0] = 3; info[1] = 7; info[2] = 1; n = 8;
        } else {                   // extended / top info: zeros
            n = std::min<uint32_t>(cnt, 10);
        }
        if (n > cnt) n = cnt;
        Reply r(m); r.port(Right{}); r.ndr(); r.u32(start); r.u32(end - start); r.u32(n);
        for (uint32_t i = 0; i < n; i++) r.u32(info[i]);
        rep = r.build();
        if (trace) fprintf(stderr, "[mig]   vm_region(0x%x) = [0x%x, 0x%x)\n", addr, start, end);
        break;
    }
    case 4817: {  // _mach_make_memory_entry(inout u64 size, u64 offset, permission, parent) -> u64 size, object_handle
        uint64_t size = q.arg64(0), off = q.arg64(2);
        uint32_t perm = q.arg(4);
        Desc* parent = q.desc(0);
        bool create = perm & 0x20000;   // MAP_MEM_NAMED_CREATE: a new zero-filled object, not task memory
        if ((parent && parent->right.port) || !size || (!create && off + size > 0x100000000ull)) { simple(KERN_INVALID_ARGUMENT); break; }
        const uint64_t hp = tt.mem->host_page();
        auto e = std::make_shared<MemEntryObj>();
        if (create) {
            e->hlen = (size_t)((size + hp - 1) & ~(hp - 1));
            e->host = host_alloc(e->hlen);
            e->delta = 0;
        } else {
            uint64_t hs = off & ~(hp - 1), he = (off + size + hp - 1) & ~(hp - 1);
            e->hlen = (size_t)(he - hs);
            e->host = host_alias(tt.mem->ptr((uint32_t)hs), e->hlen);
            e->delta = (uint32_t)(off - hs);
        }
        e->size = (uint32_t)size;
        if (!e->host) { simple(KERN_FAILURE); break; }
        PortRef p = ipc.new_port("mem_entry", e);
        Reply r(m); r.port(send_right(p)); r.ndr(); r.u64(size);
        rep = r.build();
        if (trace) fprintf(stderr, "[mig]   make_memory_entry(0x%llx, 0x%llx, perm 0x%x) host %p\n", (unsigned long long)off, (unsigned long long)size, perm, e->host);
        break;
    }
    case 4813: {  // mach_vm_remap(inout target_address, size, mask, flags, src_task, src_address, copy, inheritance) -> addr, cur, max
        uint32_t taddr = q.arg(0), size = q.arg(1), mask = q.arg(2), flags = q.arg(3), saddr = q.arg(4), copy = q.arg(5);
        Desc* d = q.desc(0);
        TaskObj* so = (d && d->right.port) ? dynamic_cast<TaskObj*>(d->right.port->kobj.get()) : nullptr;
        Task* st = so ? so->t : nullptr;
        if (!st || !st->mem || !size) { simple(KERN_INVALID_ARGUMENT); break; }
        uint32_t where = 0;
        int err = 0;
        const uint32_t hp = tt.mem->host_page();
        if (copy || (saddr & (mem::kPageSize - 1))) {
            std::vector<uint8_t> buf(size);
            if (!st->mem->read(saddr, buf.data(), size)) { simple(KERN_INVALID_ADDRESS); break; }
            if (flags & 1) {
                std::lock_guard<std::recursive_mutex> g(tt.mem->mu);
                uint32_t align = mask + 1 > mem::kPageSize ? mask + 1 : mem::kPageSize;
                uint32_t len = (size + mem::kPageMask) & ~mem::kPageMask;
                where = tt.mem->find_free(len + align, tt.mmap_hint);
                if (where) { where = (where + align - 1) & ~(align - 1); tt.mem->map(where, len, 3); }
            } else if (!(flags & 0x4000)) {
                // Fixed without VM_FLAGS_OVERWRITE fails on an occupied range (as vm_allocate /
                // vm_map); MAP_FIXED here used to map over whatever was there.
                where = map_fixed_if_free(*this, tt, taddr, size, err);
                if (err) where = 0;
            } else {
                where = do_mmap(taddr, size, 3, 0x1012, -1, 0, err);
                if (err) where = 0;
            }
            if (where) { tt.mem->write(where, buf.data(), size); invalidate(tt, where, size); }
        } else {
            // Shared: remap the enclosing host pages; the result keeps the in-page offset.
            uint32_t hs = saddr & ~(hp - 1), delta = saddr - hs;
            uint32_t hlen = (delta + size + hp - 1) & ~(hp - 1);
            uint32_t from = (flags & 1) ? 0x10000000 : ((taddr - delta) & ~(hp - 1));
            uint32_t a = tt.mem->map_shared(st->mem->ptr(hs), hlen, 3, from);
            if (a && !(flags & 1) && a + delta != taddr) { tt.mem->unmap_shared(a, hlen); a = 0; }
            where = a ? a + delta : 0;
            if (where) invalidate(tt, a, hlen);
        }
        if (!where) { simple(KERN_NO_SPACE); break; }
        Reply r(m); r.ndr(); r.u32(0); r.u32(where); r.u32(3); r.u32(7);
        rep = r.build();
        if (trace) fprintf(stderr, "[mig]   vm_remap(src pid %d 0x%x, 0x%x, copy %u, flags 0x%x) = 0x%x\n", st->pid, saddr, size, copy, flags, where);
        break;
    }
    case 4802:  // mach_vm_protect(address, size, set_maximum, new_protection)
        if (!q.arg(2)) tt.mem->protect(q.arg(0), q.arg(1), (uint8_t)q.arg(3));
        simple(0);
        break;
    case 4811: {  // mach_vm_map(inout address, size, mask, flags, object; offset, copy, cur, max, inherit) -- anonymous only
        uint32_t addr = q.arg(0), size = q.arg(1), mask = q.arg(2), flags = q.arg(3);
        Desc* d = q.desc(0);
        if (d && d->right.port) {
            // Memory entry: share its host pages into the target (offset = 64-bit arg 4).
            MemEntryObj* me = dynamic_cast<MemEntryObj*>(d->right.port->kobj.get());
            uint64_t off = q.arg64(4);
            if (!me || off + size > me->size + 0ull) { simple(KERN_INVALID_ARGUMENT); fprintf(stderr, "[mig]   mach_vm_map with a non-entry memory object: unsupported\n"); break; }
            uint32_t delta = me->delta + (uint32_t)off;
            const uint32_t hp = tt.mem->host_page();
            uint32_t skip = delta & ~(hp - 1);   // whole host pages before the start
            uint32_t from = (flags & 1) ? 0x10000000 : ((addr - (delta - skip)) & ~(hp - 1));
            uint32_t len = ((delta - skip) + size + hp - 1) & ~(hp - 1);
            uint32_t a = tt.mem->map_shared((uint8_t*)me->host + skip, len, 3, from);
            uint32_t where = a ? a + (delta - skip) : 0;
            if (a && !(flags & 1) && where != addr) { tt.mem->unmap_shared(a, len); where = 0; }
            if (where) invalidate(tt, a, len);
            Reply r(m); r.ndr(); r.u32(where ? 0 : KERN_NO_SPACE); r.u32(where);
            rep = r.build();
            if (trace) fprintf(stderr, "[mig]   vm_map(entry +0x%llx, 0x%x, flags 0x%x) = 0x%x\n", (unsigned long long)off, size, flags, where);
            break;
        }
        int err = 0;
        uint32_t where;
        if (flags & 1) {  // VM_FLAGS_ANYWHERE (honour the alignment mask)
            std::lock_guard<std::recursive_mutex> g(tt.mem->mu);
            uint32_t align = mask + 1 > mem::kPageSize ? mask + 1 : mem::kPageSize;
            uint32_t len = (size + mem::kPageMask) & ~mem::kPageMask;
            where = tt.mem->find_free(len + align, tt.mmap_hint);
            if (where) { where = (where + align - 1) & ~(align - 1); tt.mem->map(where, len, 3); }
            else err = 1;
        } else if (addr == 0) {  // fixed at page zero: refused like XNU (map minimum is above 0)
            where = 0;
            err = 1;
        } else if (!(flags & 0x4000)) {
            where = map_fixed_if_free(*this, tt, addr, size, err);
        } else {
            where = do_mmap(addr, size, 3, 0x1012, -1, 0, err);
        }
        Reply r(m); r.ndr(); r.u32(err ? KERN_NO_SPACE : 0); r.u32(where);
        rep = r.build();
        if (trace) fprintf(stderr, "[mig]   vm_map(0x%x, 0x%x, mask 0x%x, flags 0x%x) = 0x%x\n", addr, size, mask, flags, where);
        break;
    }
    case 4818: {  // mach_vm_purgable_control(address, control, inout state)
        Reply r(m); r.ndr(); r.u32(0); r.u32(0);
        rep = r.build();
        break;
    }

    // ---- host / clock ----
    case 216: {  // host_statistics(flavor, count) -> count, info[]: a 512 MB device with room to spare
        uint32_t flavor = q.arg(0), cnt = q.arg(1);
        uint32_t info[16] = {};
        uint32_t n = 0;
        if (flavor == 1) {         // HOST_LOAD_INFO: avenrun[3], mach_factor[3] (LOAD_SCALE 1000)
            info[0] = 300; info[1] = 250; info[2] = 200; info[3] = 700; info[4] = 750; info[5] = 800; n = 6;
        } else if (flavor == 2) {  // HOST_VM_INFO: vm_statistics, 4 KB pages
            info[0] = 56000;       // free_count (~220 MB)
            info[1] = 30000;       // active_count
            info[2] = 18000;       // inactive_count
            info[3] = 22000;       // wire_count
            info[4] = 900000; info[5] = 0; info[6] = 12000; info[7] = 0;  // zero_fill, reactivations, pageins, pageouts
            info[8] = 1500000; info[9] = 60000; info[10] = 0; info[11] = 0; // faults, cow_faults, lookups, hits
            info[12] = 0; info[13] = 0; info[14] = 4000;                    // purgeable_count, purges, speculative_count
            n = 15;
        } else if (flavor == 3) {  // HOST_CPU_LOAD_INFO: user, system, idle, nice ticks
            uint64_t t = (uint64_t)time(nullptr) * 100;
            info[0] = (uint32_t)(t / 10); info[1] = (uint32_t)(t / 20); info[2] = (uint32_t)(t - t / 10 - t / 20); info[3] = 0;
            n = 4;
        } else {
            simple(KERN_INVALID_ARGUMENT);
            break;
        }
        if (n > cnt) n = cnt;
        Reply r(m); r.ndr(); r.u32(0); r.u32(n);
        for (uint32_t i = 0; i < n; i++) r.u32(info[i]);
        rep = r.build();
        break;
    }
    case 200: {  // host_info(flavor, count) -> count, info[]
        uint32_t flavor = q.arg(0), cnt = q.arg(1);
        uint32_t info[16] = {};
        uint32_t n = 0;
        int32_t kr = 0;
        if (flavor == 1) {  // HOST_BASIC_INFO
            info[0] = 1; info[1] = 1; info[2] = 512u << 20; info[3] = 12; info[4] = 9; info[5] = 0;
            info[6] = 1; info[7] = 1; info[8] = 1; info[9] = 1; uint64_t mm = 512ull << 20; memcpy(&info[10], &mm, 8);
            n = 12;
        } else if (flavor == 3) {  // HOST_SCHED_INFO
            info[0] = 10; info[1] = 10; n = 2;
        } else if (flavor == 5) {  // HOST_PRIORITY_INFO
            info[0] = 31; info[1] = 0; info[2] = 31; info[3] = 0; info[4] = 63; info[5] = 63; info[6] = 64; info[7] = 127; n = 8;
        } else {
            kr = KERN_INVALID_ARGUMENT;
        }
        if (kr) { simple(kr); break; }
        if (n > cnt) n = cnt;
        Reply r(m); r.ndr(); r.u32(0); r.u32(n);
        for (uint32_t i = 0; i < n; i++) r.u32(info[i]);
        rep = r.build();
        break;
    }
    case 205: { Reply r(m); r.port(send_right(io_main_port)); rep = r.build(); break; }  // host_get_io_main
    case 206: { Reply r(m); r.port(send_right(clock_port)); rep = r.build(); break; }    // host_get_clock_service
    case 412: {  // host_get_special_port(node, which)
        Reply r(m); r.port(Right{}); rep = r.build();
        break;
    }
    case 413: case 414: case 217:  // host_set_special_port, host_set_exception_ports, host_request_notification
        simple(0);
        break;
    case 1000: {  // clock_get_time -> mach_timespec
        struct timeval tv;
        gettimeofday(&tv, nullptr);
        Reply r(m); r.ndr(); r.u32(0); r.u32((uint32_t)tv.tv_sec); r.u32((uint32_t)tv.tv_usec * 1000);
        rep = r.build();
        break;
    }
    default:
        fprintf(stderr, "[mig] UNIMPLEMENTED kernel MIG id %d %s (%s port) -> MIG_BAD_ID\n", m.id, mig_name(m.id), m.dest.port->label.c_str());
        simple(MIG_BAD_ID);
    }
    if (rep && rep->dest) ipc.deliver(std::move(rep));
    else if (rep) ipc.destroy_message(std::move(rep));
    ipc.destroy_message(std::move(mp));
}

}  // namespace kern
