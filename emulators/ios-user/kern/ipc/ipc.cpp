#include "kern/ipc/ipc.h"

#include <chrono>
#include <cstdio>
#include <cstdlib>

#include "kern/kernel.h"
#include "kern/task.h"

namespace kern::ipc {

namespace {
constexpr uint32_t kComplex = 0x80000000u;
constexpr uint32_t kSendTimeout = 0x10, kRcvLarge = 0x4, kRcvTimeout = 0x100;
constexpr size_t kMaxMsg = 64u << 20;

uint32_t trailer_size(uint32_t option) {
    switch ((option >> 24) & 0xf) {
    case 0: return 8;
    case 1: return 12;
    case 2: return 20;
    case 3: return 52;   // audit
    case 4: return 60;   // context
    case 5: case 6: case 7: return 64;  // av
    default: return 68;  // labels
    }
}
void put32(std::vector<uint8_t>& d, size_t off, uint32_t v) { if (off + 4 <= d.size()) memcpy(d.data() + off, &v, 4); }
}  // namespace

uint32_t Space::alloc_name() {
    for (;;) {
        uint32_t n = (next_index++ << 8) | 3;
        if (!names.count(n)) return n;
    }
}

PortRef Ipc::new_port(const char* label, std::shared_ptr<KObject> kobj) {
    auto p = std::make_shared<Port>();
    p->serial = ++serial;
    p->kobj = std::move(kobj);
    p->label = label ? label : "";
    return p;
}

static void erase_entry(Space& s, uint32_t name) {
    auto it = s.names.find(name);
    if (it == s.names.end()) return;
    if (it->second.port) {
        auto r = s.rev.find(it->second.port.get());
        if (r != s.rev.end() && r->second == name) s.rev.erase(r);
    }
    s.names.erase(it);
}

uint32_t Ipc::insert(Task& t, Right r) {
    if (!r.port) return r.dead ? NAME_DEAD : NAME_NULL;
    Port* p = r.port.get();
    Space& s = t.space;
    if (p->dead && r.type != PORT_RECEIVE) { release(r); return NAME_DEAD; }
    switch (r.type) {
    case PORT_SEND: {
        auto it = s.rev.find(p);
        if (it != s.rev.end()) {
            Entry& e = s.names[it->second];
            if (e.type & TYPE_SEND) { e.urefs++; p->srights--; }  // merge: the name already counts as one send right
            else { e.type |= TYPE_SEND; e.urefs = 1; }
            return it->second;
        }
        uint32_t n = s.alloc_name();
        Entry& e = s.names[n];
        e.port = r.port; e.type = TYPE_SEND; e.urefs = 1;
        s.rev[p] = n;
        return n;
    }
    case PORT_SEND_ONCE: {
        uint32_t n = s.alloc_name();
        Entry& e = s.names[n];
        e.port = r.port; e.type = TYPE_SEND_ONCE;
        return n;
    }
    case PORT_RECEIVE: {
        p->receiver = &t;
        auto it = s.rev.find(p);
        if (it != s.rev.end()) { s.names[it->second].type |= TYPE_RECEIVE; return it->second; }
        uint32_t n = s.alloc_name();
        Entry& e = s.names[n];
        e.port = r.port; e.type = TYPE_RECEIVE;
        s.rev[p] = n;
        return n;
    }
    }
    return NAME_NULL;
}

int32_t Ipc::copyin(Task& t, uint32_t name, uint8_t disp, Right& out) {
    out = Right{};
    if (name == NAME_NULL) return KERN_SUCCESS;
    if (name == NAME_DEAD) { out.dead = true; return KERN_SUCCESS; }
    Space& s = t.space;
    Entry* e = s.find(name);
    if (!e) return KERN_INVALID_NAME;
    if (e->type & TYPE_DEAD_NAME) {
        if (disp == MOVE_SEND || disp == COPY_SEND || disp == MOVE_SEND_ONCE) {
            out.dead = true;
            if (disp != COPY_SEND && --e->urefs == 0) erase_entry(s, name);
            return KERN_SUCCESS;
        }
        return KERN_INVALID_RIGHT;
    }
    PortRef p = e->port;
    switch (disp) {
    case MAKE_SEND:
        if (!(e->type & TYPE_RECEIVE)) return KERN_INVALID_RIGHT;
        p->mscount++; p->srights++;
        out = Right{p, PORT_SEND};
        return KERN_SUCCESS;
    case MAKE_SEND_ONCE:
        if (!(e->type & TYPE_RECEIVE)) return KERN_INVALID_RIGHT;
        p->sorights++;
        out = Right{p, PORT_SEND_ONCE};
        return KERN_SUCCESS;
    case COPY_SEND:
        if (!(e->type & TYPE_SEND)) return KERN_INVALID_RIGHT;
        p->srights++;
        out = Right{p, PORT_SEND};
        return KERN_SUCCESS;
    case MOVE_SEND:
        if (!(e->type & TYPE_SEND)) return KERN_INVALID_RIGHT;
        if (--e->urefs == 0) {
            e->type &= ~TYPE_SEND;
            if (!(e->type & ~TYPE_DNREQUEST)) {
                if (e->dnrequest) send_port_deleted(std::move(e->dnrequest), name);
                erase_entry(s, name);
            }
        } else {
            p->srights++;  // the name keeps its send right; the message carries a new one
        }
        out = Right{p, PORT_SEND};
        return KERN_SUCCESS;
    case MOVE_SEND_ONCE:
        if (!(e->type & TYPE_SEND_ONCE)) return KERN_INVALID_RIGHT;
        if (e->dnrequest) send_port_deleted(std::move(e->dnrequest), name);
        erase_entry(s, name);
        out = Right{p, PORT_SEND_ONCE};
        return KERN_SUCCESS;
    case MOVE_RECEIVE:
        if (!(e->type & TYPE_RECEIVE)) return KERN_INVALID_RIGHT;
        port_set_leave_all(p.get());
        e->type &= ~TYPE_RECEIVE;
        p->receiver = nullptr;
        if (!(e->type & ~TYPE_DNREQUEST)) {
            if (e->dnrequest) send_port_deleted(std::move(e->dnrequest), name);
            erase_entry(s, name);
        }
        out = Right{p, PORT_RECEIVE};
        return KERN_SUCCESS;
    }
    return KERN_INVALID_VALUE;
}

void Ipc::release(Right& r, bool used) {
    if (!r.port) { r = Right{}; return; }
    PortRef p = std::move(r.port);
    uint8_t type = r.type;
    r = Right{};
    switch (type) {
    case PORT_SEND:
        if (p->srights) p->srights--;
        if (p->srights == 0 && p->nsrequest) notify_no_senders(*p);
        break;
    case PORT_SEND_ONCE:
        if (p->sorights) p->sorights--;
        if (!used && !p->dead && !p->kobj) send_send_once(p);
        break;
    case PORT_RECEIVE:
        destroy_port(p);
        break;
    }
}

void Ipc::destroy_message(std::unique_ptr<Message> m) {
    if (!m) return;
    release(m->dest);
    release(m->reply);
    for (auto& d : m->descs) {
        release(d.right);
        for (auto& r : d.ports) release(r);
    }
}

void Ipc::destroy_port(const PortRef& pr) {
    PortRef p = pr;  // keep alive
    if (p->dead) return;
    if (p->pdrequest) {
        // xnu ipc_port_destroy: a port-destroyed request saves the port. Its receive right goes
        // (in transit, queue and send rights intact) to the requester. launchd uses this to get
        // a MachService's receive right back when the daemon holding it exits.
        PortRef notify = std::move(p->pdrequest);
        p->receiver = nullptr;
        port_set_leave_all(p.get());
        if (trace) fprintf(stderr, "[ipc] port %s#%llu destroyed: receive right returned (port-destroyed)\n", p->label.c_str(), (unsigned long long)p->serial);
        send_port_destroyed(std::move(notify), p);
        return;
    }
    p->dead = true;
    p->receiver = nullptr;
    port_set_leave_all(p.get());
    auto q = std::move(p->queue);
    p->queue.clear();
    for (auto& m : q) destroy_message(std::move(m));
    if (p->nsrequest) { Right r{std::move(p->nsrequest), PORT_SEND_ONCE}; release(r); }
    // Every name for this port in every task becomes a dead name.
    for (auto& tp : k_.tasks) {
        Space& s = tp->space;
        std::vector<std::pair<PortRef, uint32_t>> notes, dels;
        for (auto it = s.names.begin(); it != s.names.end();) {
            Entry& e = it->second;
            if (e.port.get() != p.get()) { ++it; continue; }
            uint32_t n = it->first;
            uint32_t keep = e.type & (TYPE_SEND | TYPE_SEND_ONCE);
            if (!keep) {
                if (e.dnrequest) dels.push_back({std::move(e.dnrequest), n});
                s.rev.erase(p.get()); it = s.names.erase(it); continue;
            }
            e.type = TYPE_DEAD_NAME;
            e.urefs = (keep & TYPE_SEND) ? e.urefs : 1;
            e.port.reset();
            // xnu ipc_right_check: the dead-name notification carries one user reference.
            if (e.dnrequest) { e.urefs++; notes.push_back({std::move(e.dnrequest), n}); }
            ++it;
        }
        s.rev.erase(p.get());
        for (auto& [np, n] : notes) send_dead_name(np, n);
        for (auto& [np, n] : dels) send_port_deleted(np, n);
    }
    if (p->on_destroy) { auto f = std::move(p->on_destroy); f(); }
    cv.notify_all();
}

void Ipc::drop_entry(Task& t, uint32_t name) {
    Space& s = t.space;
    Entry* e = s.find(name);
    if (!e) return;
    Entry copy = *e;
    erase_entry(s, name);
    if (copy.dnrequest) send_port_deleted(copy.dnrequest, name);
    if (copy.type & TYPE_PORT_SET) {
        while (!copy.pset->members.empty()) port_set_leave(copy.pset->members.back(), copy.pset.get());
    }
    if (copy.type & TYPE_SEND) { Right r{copy.port, PORT_SEND}; release(r); }
    if (copy.type & TYPE_SEND_ONCE) { Right r{copy.port, PORT_SEND_ONCE}; release(r); }
    if (copy.type & TYPE_RECEIVE) destroy_port(copy.port);
}

int32_t Ipc::mod_refs(Task& t, uint32_t name, uint32_t right, int32_t delta) {
    Space& s = t.space;
    Entry* e = s.find(name);
    if (!e) return (name == NAME_NULL || name == NAME_DEAD) ? KERN_SUCCESS : KERN_INVALID_NAME;
    switch (right) {
    case RIGHT_SEND:
        if (e->type & TYPE_DEAD_NAME) right = RIGHT_DEAD_NAME;  // XNU: dead name refs
        else {
            if (!(e->type & TYPE_SEND)) return KERN_INVALID_RIGHT;
            if ((int64_t)e->urefs + delta < 0) return KERN_INVALID_VALUE;
            e->urefs += delta;
            if (e->urefs == 0) {
                PortRef p = e->port;
                e->type &= ~TYPE_SEND;
                if (!(e->type & ~TYPE_DNREQUEST)) {
                    if (e->dnrequest) send_port_deleted(std::move(e->dnrequest), name);
                    erase_entry(s, name);
                }
                Right r{p, PORT_SEND};
                release(r);
            }
            return KERN_SUCCESS;
        }
        [[fallthrough]];
    case RIGHT_DEAD_NAME:
        if (!(e->type & TYPE_DEAD_NAME)) return KERN_INVALID_RIGHT;
        if ((int64_t)e->urefs + delta < 0) return KERN_INVALID_VALUE;
        e->urefs += delta;
        if (e->urefs == 0) erase_entry(s, name);
        return KERN_SUCCESS;
    case RIGHT_RECEIVE: {
        if (!(e->type & TYPE_RECEIVE)) return KERN_INVALID_RIGHT;
        if (delta == 0) return KERN_SUCCESS;
        if (delta != -1) return KERN_INVALID_VALUE;
        PortRef p = e->port;
        e->type &= ~TYPE_RECEIVE;
        if (!(e->type & ~TYPE_DNREQUEST)) {
            if (e->dnrequest) send_port_deleted(std::move(e->dnrequest), name);
            erase_entry(s, name);
        }
        destroy_port(p);  // remaining send rights in this space turn into a dead name
        return KERN_SUCCESS;
    }
    case RIGHT_SEND_ONCE:
        if (!(e->type & TYPE_SEND_ONCE)) return KERN_INVALID_RIGHT;
        if (delta == -1) drop_entry(t, name);
        return KERN_SUCCESS;
    case RIGHT_PORT_SET:
        if (!(e->type & TYPE_PORT_SET)) return KERN_INVALID_RIGHT;
        if (delta == -1) drop_entry(t, name);
        return KERN_SUCCESS;
    }
    return KERN_INVALID_VALUE;
}

int32_t Ipc::allocate(Task& t, uint32_t right, uint32_t& name, uint32_t want) {
    Space& s = t.space;
    if (want) {
        if (s.names.count(want)) return KERN_NAME_EXISTS;
        name = want;
    } else {
        name = s.alloc_name();
    }
    Entry e;
    switch (right) {
    case RIGHT_RECEIVE: {
        e.port = new_port("user");
        e.port->receiver = &t;
        e.type = TYPE_RECEIVE;
        s.rev[e.port.get()] = name;
        break;
    }
    case RIGHT_PORT_SET:
        e.pset = std::make_shared<PortSet>();
        e.type = TYPE_PORT_SET;
        break;
    case RIGHT_DEAD_NAME:
        e.type = TYPE_DEAD_NAME;
        e.urefs = 1;
        break;
    default:
        return KERN_INVALID_VALUE;
    }
    s.names[name] = std::move(e);
    return KERN_SUCCESS;
}

// --- messages ---

int32_t Ipc::send(Task& t, uint32_t addr, uint32_t option, uint32_t send_size, uint32_t timeout) {
    if (send_size < 24) return SEND_MSG_TOO_SMALL;
    if (send_size > kMaxMsg || (send_size & 3)) return SEND_INVALID_DATA;
    auto m = std::make_unique<Message>();
    m->data.resize(send_size);
    if (!t.mem->read(addr, m->data.data(), send_size)) return SEND_INVALID_DATA;
    uint32_t bits = m->u32(0), remote = m->u32(8), local = m->u32(12);
    m->id = (int32_t)m->u32(20);
    put32(m->data, 4, send_size);
    m->bits = bits & kComplex;
    m->sender_pid = t.pid;

    int32_t rc = copyin(t, remote, bits & 0x1f, m->dest);
    if (rc != KERN_SUCCESS || !m->dest.port) {
        if (trace || rc != KERN_SUCCESS)
            fprintf(stderr, "[ipc] send id %d: invalid dest 0x%x disp %u (kr %d)\n", m->id, remote, bits & 0x1f, rc);
        release(m->dest);
        return SEND_INVALID_DEST;
    }
    if (local) {
        rc = copyin(t, local, (bits >> 8) & 0x1f, m->reply);
        if (rc != KERN_SUCCESS) {
            fprintf(stderr, "[ipc] send id %d: invalid reply 0x%x disp %u (kr %d)\n", m->id, local, (bits >> 8) & 0x1f, rc);
            { release(m->reply, true); destroy_message(std::move(m)); }
            return SEND_INVALID_REPLY;
        }
    }
    if (m->complex()) {
        uint32_t cnt = m->u32(24);
        uint32_t off = 28;
        for (uint32_t i = 0; i < cnt; i++, off += 12) {
            if (off + 12 > send_size) { { release(m->reply, true); destroy_message(std::move(m)); } return SEND_MSG_TOO_SMALL; }
            Desc d;
            d.off = off;
            d.type = m->data[off + 11];
            uint8_t disp = m->data[off + 10];
            if (d.type == 0) {
                // Carried type, kept for MACH_PORT_NULL too: MIG reply checks the disposition.
                d.ports_type = (disp == MAKE_SEND_ONCE || disp == MOVE_SEND_ONCE) ? PORT_SEND_ONCE : disp == MOVE_RECEIVE ? PORT_RECEIVE : PORT_SEND;
                rc = copyin(t, m->u32(off), disp, d.right);
                if (rc != KERN_SUCCESS) {
                    fprintf(stderr, "[ipc] send id %d: bad port descriptor 0x%x disp %u\n", m->id, m->u32(off), disp);
                    { release(m->reply, true); destroy_message(std::move(m)); }
                    return SEND_INVALID_RIGHT;
                }
            } else if (d.type == 1 || d.type == 3) {
                uint32_t a = m->u32(off), size = m->u32(off + 4);
                bool dealloc = m->data[off + 8];
                d.ool.resize(size);
                if (size && !t.mem->read(a, d.ool.data(), size)) { { release(m->reply, true); destroy_message(std::move(m)); } return SEND_INVALID_MEMORY; }
                if (dealloc && size) {
                    uint32_t s0 = a & ~mem::kPageMask, e0 = (a + size + mem::kPageMask) & ~mem::kPageMask;
                    t.mem->unmap(s0, e0 - s0);
                    k_.invalidate(t, s0, e0 - s0);
                }
            } else if (d.type == 2) {
                uint32_t a = m->u32(off), count = m->u32(off + 4);
                bool dealloc = m->data[off + 8];
                for (uint32_t j = 0; j < count; j++) {
                    Right r;
                    rc = copyin(t, t.mem->r32(a + 4 * j), disp, r);
                    if (rc != KERN_SUCCESS) { { release(m->reply, true); destroy_message(std::move(m)); } return SEND_INVALID_RIGHT; }
                    if (r.port) d.ports_type = r.type;
                    d.ports.push_back(std::move(r));
                }
                if (!d.ports_type) d.ports_type = (disp == MAKE_SEND_ONCE || disp == MOVE_SEND_ONCE) ? PORT_SEND_ONCE : disp == MOVE_RECEIVE ? PORT_RECEIVE : PORT_SEND;
                if (dealloc && count) {
                    uint32_t s0 = a & ~mem::kPageMask, e0 = (a + 4 * count + mem::kPageMask) & ~mem::kPageMask;
                    t.mem->unmap(s0, e0 - s0);
                }
            } else {
                { release(m->reply, true); destroy_message(std::move(m)); }
                return SEND_INVALID_TYPE;
            }
            m->descs.push_back(std::move(d));
        }
    }
    if (trace) {
        std::string ds;
        for (auto& d : m->descs) {
            char b[64];
            if (d.type == 0) snprintf(b, sizeof b, " port:%s", d.right.port ? (d.right.port->kobj ? d.right.port->kobj->kind() : d.right.port->label.c_str()) : "null");
            else if (d.type == 2) snprintf(b, sizeof b, " ports[%zu]", d.ports.size());
            else snprintf(b, sizeof b, " ool:%zu", d.ool.size());
            ds += b;
        }
        fprintf(stderr, "[ipc] send id %d size %u to %s#%llu reply %s%s%s\n", m->id, send_size, m->dest.port->label.c_str(),
                (unsigned long long)m->dest.port->serial, m->reply ? m->reply.port->label.c_str() : "-", ds.empty() ? "" : " descs", ds.c_str());
    }
    (void)option; (void)timeout;  // queues are unbounded: sends never block
    deliver(std::move(m));
    return KERN_SUCCESS;
}

void Ipc::deliver(std::unique_ptr<Message> m) {
    PortRef p = m->dest.port;
    if (!p) { destroy_message(std::move(m)); return; }
    if (p->kobj) {
        // No current guest thread (host-originated send): attribute it to the first task.
        Thread* th = Kernel::current();
        Task* sender = th ? th->task : (k_.tasks.empty() ? nullptr : k_.tasks[0].get());
        if (!sender) { destroy_message(std::move(m)); return; }
        auto ko = p->kobj;
        ko->handle(k_, *sender, std::move(m));
        return;
    }
    if (p->dead) { destroy_message(std::move(m)); return; }
    p->queue.push_back(std::move(m));
    // Wake only receivers blocked on this port or on a set holding it (see wait.h).
    cv.notify_key(p.get());
    for (PortSet* s : p->sets) cv.notify_key(s);
    if (on_enqueue) on_enqueue();
}

Port* Ipc::pick(Task& t, uint32_t name, int32_t& err) {
    err = 0;
    Entry* e = t.space.find(name);
    if (!e) { err = RCV_INVALID_NAME; return nullptr; }
    if (e->type & TYPE_RECEIVE) return e->port->queue.empty() ? nullptr : e->port.get();
    if (e->type & TYPE_PORT_SET) {
        for (Port* p : e->pset->members)
            if (!p->queue.empty()) return p;
        return nullptr;
    }
    err = RCV_INVALID_NAME;
    return nullptr;
}

int32_t Ipc::receive(Task& t, uint32_t addr, uint32_t option, uint32_t rcv_size, uint32_t name, uint32_t timeout,
                     std::unique_lock<std::mutex>& lk) {
    auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(timeout);
    int32_t err;
    Port* p;
    for (;;) {
        p = pick(t, name, err);
        if (err) return err;
        if (p) break;
        if (t.exiting || (Kernel::current() && Kernel::current()->kicked)) return RCV_INTERRUPTED;
        // Wait key: the port or port set (deliver() wakes it); notify_all still reaches us.
        const void* key = nullptr;
        if (Entry* e = t.space.find(name)) key = (e->type & TYPE_PORT_SET) ? (const void*)e->pset.get() : (const void*)e->port.get();
        if (option & kRcvTimeout) {
            if (timeout == 0) return RCV_TIMED_OUT;
            if (cv.wait_key_until(lk, key, deadline) == std::cv_status::timeout) {
                p = pick(t, name, err);
                if (err) return err;
                if (!p) return RCV_TIMED_OUT;
                break;
            }
        } else {
            cv.wait_key(lk, key);
        }
    }
    Message& m = *p->queue.front();
    uint32_t need = (uint32_t)m.data.size() + trailer_size(option);
    if (need > rcv_size) {
        if (option & kRcvLarge) {
            t.mem->w32(addr + 4, need);
            return RCV_TOO_LARGE;
        }
        auto dropped = std::move(p->queue.front());
        p->queue.pop_front();
        destroy_message(std::move(dropped));
        return RCV_TOO_LARGE;
    }
    auto msg = std::move(p->queue.front());
    p->queue.pop_front();
    p->seqno++;
    return copyout(t, *msg, addr, rcv_size, option, p);
}

int32_t Ipc::copyout(Task& t, Message& m, uint32_t addr, uint32_t rcv_size, uint32_t option, Port* from) {
    auto rit = t.space.rev.find(from);
    uint32_t local_name = rit == t.space.rev.end() ? 0 : rit->second;
    uint8_t local_type = m.dest.type ? m.dest.type : PORT_SEND;
    uint8_t reply_type = m.reply.port ? m.reply.type : 0;
    release(m.dest, true);
    uint32_t reply_name = insert(t, std::move(m.reply));
    m.reply = Right{};

    for (auto& d : m.descs) {
        if (d.type == 0) {
            uint8_t ty = d.right.port ? d.right.type : d.ports_type;
            uint32_t n = insert(t, std::move(d.right));
            d.right = Right{};
            put32(m.data, d.off, n);
            m.data[d.off + 10] = ty;
        } else if (d.type == 1 || d.type == 3) {
            uint32_t size = (uint32_t)d.ool.size(), a = 0;
            if (size) {
                std::lock_guard<std::recursive_mutex> g(t.mem->mu);
                uint32_t len = (size + mem::kPageMask) & ~mem::kPageMask;
                a = t.mem->find_free(len, t.mmap_hint);
                if (a) { t.mem->map(a, len, 3); t.mem->write(a, d.ool.data(), size); }
            }
            put32(m.data, d.off, a);
            put32(m.data, d.off + 4, size);
            m.data[d.off + 8] = 0;  // deallocate
        } else if (d.type == 2) {
            uint32_t count = (uint32_t)d.ports.size(), a = 0;
            if (count) {
                std::lock_guard<std::recursive_mutex> g(t.mem->mu);
                uint32_t len = (4 * count + mem::kPageMask) & ~mem::kPageMask;
                a = t.mem->find_free(len, t.mmap_hint);
                if (a) t.mem->map(a, len, 3);
                for (uint32_t j = 0; j < count; j++) t.mem->w32(a + 4 * j, insert(t, std::move(d.ports[j])));
            }
            d.ports.clear();
            put32(m.data, d.off, a);
            put32(m.data, d.off + 4, count);
            m.data[d.off + 10] = d.ports_type;
        }
    }
    m.descs.clear();
    uint32_t bits = (m.bits & kComplex) | reply_type | ((uint32_t)local_type << 8);
    put32(m.data, 0, bits);
    put32(m.data, 4, (uint32_t)m.data.size());
    put32(m.data, 8, reply_name);
    put32(m.data, 12, local_name);
    put32(m.data, 16, 0);
    put32(m.data, 20, (uint32_t)m.id);
    if (!t.mem->write(addr, m.data.data(), m.data.size())) return RCV_INVALID_NAME + 6;  // MACH_RCV_INVALID_DATA
    uint32_t tsize = trailer_size(option);
    uint32_t tr[17] = {};
    tr[0] = 0;               // MACH_MSG_TRAILER_FORMAT_0
    tr[1] = tsize;
    tr[2] = from->seqno - 1; // seqno
    tr[3] = 0; tr[4] = 0;    // security token: uid, gid
    // audit token: auid euid egid ruid rgid pid asid pidversion
    tr[5] = 0; tr[6] = 0; tr[7] = 0; tr[8] = 0; tr[9] = 0; tr[10] = (uint32_t)m.sender_pid; tr[11] = 0; tr[12] = 0;
    memcpy(&tr[13], &from->context, 8);
    t.mem->write(addr + (uint32_t)m.data.size(), tr, tsize);
    (void)rcv_size;
    if (trace) fprintf(stderr, "[ipc] recv id %d size %zu on %s#%llu\n", m.id, m.data.size(), from->label.c_str(), (unsigned long long)from->serial);
    if (trace && getenv("IOSUSER_DUMP_MSG")) {
        fprintf(stderr, "[ipc]   body:");
        for (size_t i = 0; i < m.data.size() && i < 128; i += 4) fprintf(stderr, " %08x", m.u32(i));
        fprintf(stderr, "\n");
    }
    return KERN_SUCCESS;
}

bool Ipc::send_from_host(const PortRef& dest, uint32_t dest_type, int32_t msgh_id, const void* body, size_t n) {
    std::lock_guard<std::mutex> g(mu);
    if (!dest || dest->dead) return false;
    auto m = std::make_unique<Message>();
    if (dest_type == PORT_SEND_ONCE) dest->sorights++;
    else { dest_type = PORT_SEND; dest->srights++; }
    m->dest = Right{dest, (uint8_t)dest_type};
    m->id = msgh_id;
    m->data.assign(24 + n, 0);
    if (n) memcpy(m->data.data() + 24, body, n);
    put32(m->data, 4, (uint32_t)m->data.size());
    put32(m->data, 20, (uint32_t)msgh_id);
    deliver(std::move(m));
    return true;
}

// --- notifications ---

void Ipc::notify_no_senders(Port& p) {
    auto m = std::make_unique<Message>();
    m->dest = Right{std::move(p.nsrequest), PORT_SEND_ONCE};
    p.nsrequest = nullptr;
    m->id = 70;  // MACH_NOTIFY_NO_SENDERS
    m->data.assign(36, 0);
    put32(m->data, 28, 1);  // NDR int rep (little endian)
    put32(m->data, 32, p.mscount);
    deliver(std::move(m));
}

void Ipc::send_port_deleted(PortRef notify, uint32_t name) {
    if (!notify) return;
    auto m = std::make_unique<Message>();
    m->dest = Right{std::move(notify), PORT_SEND_ONCE};
    m->id = 65;  // MACH_NOTIFY_PORT_DELETED
    m->data.assign(36, 0);
    put32(m->data, 28, 1);
    put32(m->data, 32, name);
    deliver(std::move(m));
}

void Ipc::send_send_once(PortRef port) {
    // mach_send_once_notification_t: header + NDR, sent on the send-once right itself.
    port->sorights++;
    auto m = std::make_unique<Message>();
    m->dest = Right{std::move(port), PORT_SEND_ONCE};
    m->id = 71;  // MACH_NOTIFY_SEND_ONCE
    m->data.assign(32, 0);
    put32(m->data, 28, 1);
    if (trace) fprintf(stderr, "[ipc] send-once notification to %s#%llu\n", m->dest.port->label.c_str(), (unsigned long long)m->dest.port->serial);
    deliver(std::move(m));
}

void Ipc::send_port_destroyed(PortRef notify, PortRef port) {
    // mach_port_destroyed_notification_t: complex, one port descriptor carrying the receive right.
    auto m = std::make_unique<Message>();
    m->dest = Right{std::move(notify), PORT_SEND_ONCE};
    m->id = 69;  // MACH_NOTIFY_PORT_DESTROYED
    m->bits = kComplex;
    m->data.assign(40, 0);
    put32(m->data, 24, 1);
    Desc d;
    d.type = 0;
    d.off = 28;
    d.ports_type = PORT_RECEIVE;
    d.right = Right{std::move(port), PORT_RECEIVE};
    m->descs.push_back(std::move(d));
    deliver(std::move(m));
}

void Ipc::send_dead_name(PortRef notify, uint32_t name) {
    auto m = std::make_unique<Message>();
    m->dest = Right{std::move(notify), PORT_SEND_ONCE};
    m->id = 72;  // MACH_NOTIFY_DEAD_NAME
    m->data.assign(36, 0);
    put32(m->data, 28, 1);
    put32(m->data, 32, name);
    deliver(std::move(m));
}

}  // namespace kern::ipc
