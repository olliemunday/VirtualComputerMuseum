// Sockets, pipes, select and poll. Host sockets back guest sockets (one host process, so an
// AF_UNIX connection between two guest tasks is a host socket pair inside this process).
// AF_UNIX paths are guest paths placed in the overlay; the host process runs with its cwd at
// the overlay root and binds relative paths, so sun_path stays under 104 bytes.
// SCM_RIGHTS fd passing translates guest fds to host fds and back into the receiver's table.
// AF_INET/AF_INET6 are host sockets too (the host is Darwin: same sockaddr layouts, sockopt numbers
// and errno); the guest's own address (en0, net/) is mapped to the host's on bind/connect and back
// on getsockname. PF_ROUTE and PF_SYSTEM are emulated in net/.
#include <poll.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>

#include <cerrno>
#include <cstdio>
#include <vector>

#include "kern/kernel.h"
#include "net/net.h"

namespace kern {
namespace {

// Guest sockaddr -> host sockaddr (AF_UNIX: guest path -> path relative to the overlay root).
bool sa_in(Kernel& k, uint32_t addr, uint32_t len, sockaddr_storage& out, socklen_t& olen, bool create) {
    // XNU takes up to SOCK_MAXADDRLEN (255); lockdown_connect passes 210 for an AF_UNIX path.
    if (!addr || len > 255) return false;
    if (len > sizeof out) len = sizeof out;
    memset(&out, 0, sizeof out);
    k.mem().read(addr, &out, len);
    olen = len;
    if (out.ss_family != AF_UNIX) return true;
    sockaddr_un& u = (sockaddr_un&)out;
    char gp[105] = {};
    memcpy(gp, u.sun_path, std::min<size_t>(len > 2 ? len - 2 : 0, 104));
    std::string h = create ? k.vfs.resolve_write(gp, k.task().cwd) : k.vfs.resolve(gp, k.task().cwd);
    if (!k.vfs.overlay.empty() && h.rfind(k.vfs.overlay + "/", 0) == 0) h = h.substr(k.vfs.overlay.size() + 1);
    if (h.size() >= sizeof u.sun_path) { fprintf(stderr, "[net] AF_UNIX path too long: %s\n", h.c_str()); return false; }
    memset(u.sun_path, 0, sizeof u.sun_path);
    memcpy(u.sun_path, h.c_str(), h.size());
    u.sun_len = (uint8_t)(2 + h.size() + 1);
    olen = u.sun_len;
    if (k.trace) fprintf(stderr, "[net] %d AF_UNIX %s -> %s\n", k.task().pid, gp, h.c_str());
    return true;
}

void sa_out(Kernel& k, uint32_t addr, uint32_t lenp, const sockaddr_storage& sa, socklen_t len) {
    if (!addr || !lenp) return;
    uint32_t cap = k.mem().r32(lenp);
    k.mem().write(addr, &sa, std::min<uint32_t>(cap, len));
    k.mem().w32(lenp, len);
}

Ret sys_socket(Kernel& k, const uint32_t* a) {
    if (Ret r; net::socket_hook(k, (int)a[0], (int)a[1], (int)a[2], r)) return r;
    int s = socket((int)a[0], (int)a[1], (int)a[2]);
    if (k.trace || s < 0) fprintf(stderr, "[net] %d socket(%u, %u, %u) = %d\n", k.task().pid, a[0], a[1], a[2], s);
    if (s < 0) return Ret::fail(errno);
    int one = 1;
    setsockopt(s, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof one);
    return Ret::ok(k.new_fd(s));
}

Ret sys_bind(Kernel& k, const uint32_t* a) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    sockaddr_storage sa;
    socklen_t l;
    if (!sa_in(k, a[1], a[2], sa, l, true)) return Ret::fail(EINVAL);
    net::rewrite_bind(&sa, l);
    int r = bind(s, (sockaddr*)&sa, l);
    if (k.trace || r < 0) fprintf(stderr, "[net] %d bind -> %d %s\n", k.task().pid, r, r < 0 ? strerror(errno) : "");
    return r < 0 ? Ret::fail(errno) : Ret::ok(0);
}

Ret sys_connect(Kernel& k, const uint32_t* a) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    sockaddr_storage sa;
    socklen_t l;
    if (!sa_in(k, a[1], a[2], sa, l, false)) return Ret::fail(EINVAL);
    net::rewrite_connect(&sa, l);
    int r = connect(s, (sockaddr*)&sa, l);
    if (k.trace || r < 0) fprintf(stderr, "[net] %d connect(family %d) -> %d %s\n", k.task().pid, sa.ss_family, r, r < 0 ? strerror(errno) : "");
    return r < 0 ? Ret::fail(errno) : Ret::ok(0);
}

Ret sys_listen(Kernel& k, const uint32_t* a) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    return listen(s, (int)a[1]) < 0 ? Ret::fail(errno) : Ret::ok(0);
}

Ret sys_accept(Kernel& k, const uint32_t* a) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    sockaddr_storage sa{};
    socklen_t l = sizeof sa;
    int c = accept(s, (sockaddr*)&sa, &l);
    if (c < 0) return Ret::fail(errno);
    int one = 1;
    setsockopt(c, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof one);
    sa_out(k, a[1], a[2], sa, l);
    return Ret::ok(k.new_fd(c));
}

Ret sys_socketpair(Kernel& k, const uint32_t* a) {
    int sv[2];
    if (socketpair((int)a[0], (int)a[1], (int)a[2], sv) < 0) return Ret::fail(errno);
    uint32_t g[2] = {(uint32_t)k.new_fd(sv[0]), (uint32_t)k.new_fd(sv[1])};
    k.mem().write(a[3], g, 8);
    return Ret::ok(0);
}

Ret sys_pipe(Kernel& k, const uint32_t*) {
    int p[2];
    if (pipe(p) < 0) return Ret::fail(errno);
    int r = k.new_fd(p[0]), w = k.new_fd(p[1]);
    return Ret::ok64((int64_t)(uint32_t)r | ((int64_t)(uint32_t)w << 32));   // fds in r0, r1
}

Ret sys_shutdown(Kernel& k, const uint32_t* a) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    return shutdown(s, (int)a[1]) < 0 ? Ret::fail(errno) : Ret::ok(0);
}

Ret sys_setsockopt(Kernel& k, const uint32_t* a) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    std::vector<uint8_t> v(a[4]);
    if (a[4]) k.mem().read(a[3], v.data(), a[4]);
    if (a[1] == 0xffff && (a[2] == 0x1005 || a[2] == 0x1006) && a[4] == 8) {   // SO_SNDTIMEO / SO_RCVTIMEO: 32-bit timeval
        int32_t tv32[2];
        memcpy(tv32, v.data(), 8);
        struct timeval tv = {tv32[0], tv32[1]};
        int r = setsockopt(s, SOL_SOCKET, (int)a[2], &tv, sizeof tv);
        if (r < 0 && k.trace) fprintf(stderr, "[net] setsockopt(timeo) -> %s (ignored)\n", strerror(errno));
        return Ret::ok(0);
    }
    int r = setsockopt(s, (int)a[1], (int)a[2], v.data(), (socklen_t)a[4]);
    if (r < 0 && k.trace) fprintf(stderr, "[net] setsockopt(%u, %u) -> %s (ignored)\n", a[1], a[2], strerror(errno));
    return Ret::ok(0);
}

Ret sys_getsockopt(Kernel& k, const uint32_t* a) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    socklen_t l = a[4] ? k.mem().r32(a[4]) : 0;
    if (a[1] == 0xffff && (a[2] == 0x1005 || a[2] == 0x1006) && l >= 8) {   // SO_SNDTIMEO / SO_RCVTIMEO: 32-bit timeval
        struct timeval tv = {};
        socklen_t tl = sizeof tv;
        if (getsockopt(s, SOL_SOCKET, (int)a[2], &tv, &tl) < 0) return Ret::fail(errno);
        int32_t tv32[2] = {(int32_t)tv.tv_sec, (int32_t)tv.tv_usec};
        if (a[3]) k.mem().write(a[3], tv32, 8);
        k.mem().w32(a[4], 8);
        return Ret::ok(0);
    }
    std::vector<uint8_t> v(l + 16);
    if (getsockopt(s, (int)a[1], (int)a[2], v.data(), &l) < 0) return Ret::fail(errno);
    if (a[3]) k.mem().write(a[3], v.data(), l);
    if (a[4]) k.mem().w32(a[4], l);
    return Ret::ok(0);
}

Ret do_name(Kernel& k, const uint32_t* a, bool peer) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    sockaddr_storage sa{};
    socklen_t l = sizeof sa;
    if ((peer ? getpeername(s, (sockaddr*)&sa, &l) : getsockname(s, (sockaddr*)&sa, &l)) < 0) return Ret::fail(errno);
    if (!peer) net::rewrite_local(&sa, l);
    sa_out(k, a[1], a[2], sa, l);
    return Ret::ok(0);
}
Ret sys_getsockname(Kernel& k, const uint32_t* a) { return do_name(k, a, false); }
Ret sys_getpeername(Kernel& k, const uint32_t* a) { return do_name(k, a, true); }

// sendto(s, buf, len, flags, to, tolen)
Ret sys_sendto(Kernel& k, const uint32_t* a) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    if (Ret r; net::write_hook(k, a[0], a[1], a[2], r)) return r;
    sockaddr_storage sa;
    socklen_t l = 0;
    bool has = a[4] && sa_in(k, a[4], a[5], sa, l, false);
    if (has) net::rewrite_connect(&sa, l);
    ssize_t n = sendto(s, k.mem().ptr(a[1]), a[2], (int)a[3], has ? (sockaddr*)&sa : nullptr, has ? l : 0);
    return n < 0 ? Ret::fail(errno) : Ret::ok(n);
}

// recvfrom(s, buf, len, flags, from, fromlenp)
Ret sys_recvfrom(Kernel& k, const uint32_t* a) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    sockaddr_storage sa{};
    socklen_t l = sizeof sa;
    ssize_t n = recvfrom(s, k.mem().ptr(a[1]), a[2], (int)a[3], (sockaddr*)&sa, &l);
    if (n < 0) return Ret::fail(errno);
    if (a[4]) sa_out(k, a[4], a[5], sa, l);
    return Ret::ok(n);
}

// msghdr (ILP32): {name, namelen, iov, iovlen, control, controllen, flags}. cmsghdr {len, level,
// type} is 12 bytes with 4-byte alignment on both sides, so control data copies as is, except
// SCM_RIGHTS fds.
struct GMsg { uint32_t name, namelen, iov, iovlen, control, controllen; int32_t flags; };

std::vector<iovec> iovs(Kernel& k, uint32_t iov, uint32_t n) {
    std::vector<iovec> v(n);
    for (uint32_t i = 0; i < n; i++) v[i] = {k.mem().ptr(k.mem().r32(iov + 8 * i)), k.mem().r32(iov + 8 * i + 4)};
    return v;
}

Ret sys_sendmsg(Kernel& k, const uint32_t* a) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    GMsg g;
    if (!k.mem().read(a[1], &g, sizeof g)) return Ret::fail(EFAULT);
    msghdr m{};
    sockaddr_storage sa;
    socklen_t l;
    if (g.name && sa_in(k, g.name, g.namelen, sa, l, false)) { net::rewrite_connect(&sa, l); m.msg_name = &sa; m.msg_namelen = l; }
    auto v = iovs(k, g.iov, g.iovlen);
    m.msg_iov = v.data();
    m.msg_iovlen = (int)g.iovlen;
    std::vector<uint8_t> ctl(g.controllen);
    if (g.controllen) {
        k.mem().read(g.control, ctl.data(), g.controllen);
        for (cmsghdr* c = (cmsghdr*)ctl.data(); (uint8_t*)c + sizeof(cmsghdr) <= ctl.data() + ctl.size() && c->cmsg_len >= sizeof(cmsghdr);
             c = (cmsghdr*)((uint8_t*)c + ((c->cmsg_len + 3) & ~3u))) {
            if (c->cmsg_level == SOL_SOCKET && c->cmsg_type == SCM_RIGHTS) {
                int* fds = (int*)CMSG_DATA(c);
                size_t n = (c->cmsg_len - sizeof(cmsghdr)) / 4;
                for (size_t i = 0; i < n; i++) {
                    int h = k.hfd((uint32_t)fds[i]);
                    if (k.trace) fprintf(stderr, "[net] %d SCM_RIGHTS send guest fd %d (host %d)\n", k.task().pid, fds[i], h);
                    if (h < 0) return Ret::fail(EBADF);
                    fds[i] = h;
                }
            }
        }
        m.msg_control = ctl.data();
        m.msg_controllen = g.controllen;
    }
    ssize_t n = sendmsg(s, &m, (int)a[2]);
    return n < 0 ? Ret::fail(errno) : Ret::ok(n);
}

Ret sys_recvmsg(Kernel& k, const uint32_t* a) {
    int s = k.hfd(a[0]);
    if (s < 0) return Ret::fail(EBADF);
    GMsg g;
    if (!k.mem().read(a[1], &g, sizeof g)) return Ret::fail(EFAULT);
    msghdr m{};
    sockaddr_storage sa{};
    if (g.name) { m.msg_name = &sa; m.msg_namelen = sizeof sa; }
    auto v = iovs(k, g.iov, g.iovlen);
    m.msg_iov = v.data();
    m.msg_iovlen = (int)g.iovlen;
    std::vector<uint8_t> ctl(g.controllen + 64);
    if (g.controllen) { m.msg_control = ctl.data(); m.msg_controllen = g.controllen; }
    ssize_t n = recvmsg(s, &m, (int)a[2]);
    if (n < 0) return Ret::fail(errno);
    if (k.trace && getenv("IOSUSER_DUMP_SOCK") && g.iovlen) {   // first bytes received (launch_msg replies)
        fprintf(stderr, "[net] %d recvmsg %zd:", k.task().pid, n);
        for (ssize_t i = 0; i < n && i < 96 && i < (ssize_t)v[0].iov_len; i += 4) fprintf(stderr, " %08x", *(uint32_t*)((uint8_t*)v[0].iov_base + i));
        fprintf(stderr, "\n");
    }
    if (g.controllen && m.msg_controllen) {
        for (cmsghdr* c = CMSG_FIRSTHDR(&m); c; c = CMSG_NXTHDR(&m, c)) {
            if (c->cmsg_level == SOL_SOCKET && c->cmsg_type == SCM_RIGHTS) {
                int* fds = (int*)CMSG_DATA(c);
                size_t cnt = (c->cmsg_len - sizeof(cmsghdr)) / 4;
                for (size_t i = 0; i < cnt; i++) {
                    int gfd = k.new_fd(fds[i]);
                    if (k.trace) fprintf(stderr, "[net] %d SCM_RIGHTS recv host fd %d -> guest fd %d\n", k.task().pid, fds[i], gfd);
                    fds[i] = gfd;
                }
            }
        }
        k.mem().write(g.control, ctl.data(), m.msg_controllen);
    }
    g.controllen = m.msg_controllen;
    g.flags = m.msg_flags;
    if (g.name) {
        g.namelen = std::min<uint32_t>(g.namelen, m.msg_namelen);
        k.mem().write(g.name, &sa, g.namelen);
    }
    k.mem().write(a[1], &g, sizeof g);
    return Ret::ok(n);
}

// poll over host fds; returns guest-visible revents. timeout_ms < 0 = forever.
// Waits in slices so exit and signal kicks are noticed even if the host call is not interrupted.
int poll_guest(Kernel& k, std::vector<pollfd>& p, int timeout_ms) {
    auto start = std::chrono::steady_clock::now();
    for (;;) {
        int slice = 250;
        if (timeout_ms >= 0) {
            int el = (int)std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count();
            slice = std::min(slice, std::max(0, timeout_ms - el));
        }
        int r = poll(p.data(), (nfds_t)p.size(), slice);
        if (r != 0) return r < 0 ? -errno : r;
        if (k.task().exiting || k.thread().kicked) return -EINTR;
        if (timeout_ms >= 0 && slice < 250) return 0;
    }
}

// select(nfds, readfds, writefds, exceptfds, timeval*): implemented with host poll(), so host fd
// numbers above FD_SETSIZE are fine.
Ret sys_select(Kernel& k, const uint32_t* a) {
    int nfds = (int)a[0];
    uint32_t sets[3] = {a[1], a[2], a[3]};
    int words = (nfds + 31) / 32;
    std::vector<uint32_t> in[3];
    for (int s = 0; s < 3; s++) {
        in[s].assign(words, 0);
        if (sets[s] && words) k.mem().read(sets[s], in[s].data(), 4 * words);
    }
    std::vector<pollfd> p;
    std::vector<int> gfd;
    for (int fd = 0; fd < nfds; fd++) {
        short ev = 0;
        if (in[0][fd / 32] & (1u << (fd % 32))) ev |= POLLIN;
        if (in[1][fd / 32] & (1u << (fd % 32))) ev |= POLLOUT;
        if (in[2][fd / 32] & (1u << (fd % 32))) ev |= POLLPRI;
        if (!ev) continue;
        int h = k.hfd(fd);
        if (h < 0) return Ret::fail(EBADF);
        p.push_back({h, ev, 0});
        gfd.push_back(fd);
    }
    int timeout = -1;
    if (a[4]) {
        int32_t tv[2];
        k.mem().read(a[4], tv, 8);
        timeout = tv[0] * 1000 + tv[1] / 1000;
    }
    int r = poll_guest(k, p, timeout);
    if (r < 0) return Ret::fail(-r);
    std::vector<uint32_t> out[3];
    for (int s = 0; s < 3; s++) out[s].assign(words, 0);
    int count = 0;
    for (size_t i = 0; i < p.size(); i++) {
        int fd = gfd[i];
        short re = p[i].revents;
        if (re & POLLNVAL) return Ret::fail(EBADF);   // closed under us: XNU select fails with EBADF
        if ((p[i].events & POLLIN) && (re & (POLLIN | POLLHUP | POLLERR))) { out[0][fd / 32] |= 1u << (fd % 32); count++; }
        if ((p[i].events & POLLOUT) && (re & (POLLOUT | POLLHUP | POLLERR))) { out[1][fd / 32] |= 1u << (fd % 32); count++; }
        if ((p[i].events & POLLPRI) && (re & POLLPRI)) { out[2][fd / 32] |= 1u << (fd % 32); count++; }
    }
    for (int s = 0; s < 3; s++)
        if (sets[s] && words) k.mem().write(sets[s], out[s].data(), 4 * words);
    return Ret::ok(count);
}

// poll(fds, nfds, timeout_ms): struct pollfd {int fd; short events, revents} as on the host.
Ret sys_poll(Kernel& k, const uint32_t* a) {
    std::vector<pollfd> p(a[1]);
    if (a[1]) k.mem().read(a[0], p.data(), 8 * a[1]);
    std::vector<int> g(a[1]);
    for (uint32_t i = 0; i < a[1]; i++) {
        g[i] = p[i].fd;
        p[i].fd = p[i].fd < 0 ? -1 : k.hfd((uint32_t)p[i].fd);
    }
    int r = poll_guest(k, p, (int)a[2]);
    if (r < 0) return Ret::fail(-r);
    for (uint32_t i = 0; i < a[1]; i++) {
        if (g[i] >= 0 && p[i].fd < 0) p[i].revents = POLLNVAL;
        p[i].fd = g[i];
    }
    if (a[1]) k.mem().write(a[0], p.data(), 8 * a[1]);
    return Ret::ok(r);
}

}  // namespace

void register_bsd_net(SyscallTable& t) {
    t.bsd[27] = sys_recvmsg;
    t.bsd[28] = sys_sendmsg;
    t.bsd[29] = sys_recvfrom;
    t.bsd[30] = sys_accept;
    t.bsd[31] = sys_getpeername;
    t.bsd[32] = sys_getsockname;
    t.bsd[42] = sys_pipe;
    t.bsd[93] = sys_select;
    t.bsd[97] = sys_socket;
    t.bsd[98] = sys_connect;
    t.bsd[104] = sys_bind;
    t.bsd[105] = sys_setsockopt;
    t.bsd[106] = sys_listen;
    t.bsd[118] = sys_getsockopt;
    t.bsd[133] = sys_sendto;
    t.bsd[134] = sys_shutdown;
    t.bsd[135] = sys_socketpair;
    t.bsd[230] = sys_poll;
    // *_nocancel
    t.bsd[401] = sys_recvmsg;
    t.bsd[402] = sys_sendmsg;
    t.bsd[403] = sys_recvfrom;
    t.bsd[404] = sys_accept;
    t.bsd[409] = sys_connect;   // connect_nocancel
    t.bsd[407] = sys_select;
    t.bsd[413] = sys_sendto;
    t.bsd[417] = sys_poll;      // poll_nocancel
}

}  // namespace kern
