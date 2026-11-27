// gles::Host: the qemu_call_t trap for ios-user. What qemu-ios's machine code does in
// ipad1_qemu_call for the three GL call numbers. GPL-2.0-or-later (vendor/COPYING).
#include "../gles_host.h"

#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "gles_compat.h"
#include "gles_entry.h"

namespace gles {

static std::atomic<bool> g_live{false};

Host::Host(Config cfg) {
    if (g_live.exchange(true)) {
        fprintf(stderr, "[gles] only one gles::Host per process\n");
        abort();
    }
    gles_ios_set_trace(cfg.trace || getenv("IOS_USER_GLES_TRACE"));
    gles_ios_set_assume_dirty(cfg.assume_all_dirty);
}

Host::~Host() {
    gles_ios_reset();
    g_live = false;
}

bool Host::handle_call(const GuestMemory& mem, uint32_t guest_call) {
    uint8_t q[kCallSize];
    if (!mem.rw || mem.rw(mem.opaque, guest_call, q, sizeof q, false) != 0) return false;
    uint32_t number;
    memcpy(&number, q, 4);
    int64_t retval = 0, error = 0;
    switch (number) {
    case kCallGles: {
        CPUState cpu{mem.opaque, mem.rw, mem.translate};
        retval = gles_ios_call(&cpu, q + 4);
        break;
    }
    case kCallPing:
        retval = kPingMagic;
        break;
    case kCallHello: {
        // args.ag: buffer(4) offset(4) length(4) token(8) -> offset = protocol, token = table CRC.
        uint32_t proto;
        uint64_t table;
        memcpy(&proto, q + 4 + 4, 4);
        memcpy(&table, q + 4 + 12, 8);
        retval = gles_ios_hello(proto, table);
        break;
    }
    default:
        return false;
    }
    memcpy(q + 36, &retval, 8);
    memcpy(q + 44, &error, 8);
    return mem.rw(mem.opaque, guest_call + 36, q + 36, 16, true) == 0;
}

void Host::mark_written(const void* host, size_t len) { gles_ios_mark_written(host, len); }
void Host::set_assume_all_dirty(bool on) { gles_ios_set_assume_dirty(on); }
void Host::reset() { gles_ios_reset(); }
void Host::dump_stats() { gles_ios_dump_stats(); }

}  // namespace gles
