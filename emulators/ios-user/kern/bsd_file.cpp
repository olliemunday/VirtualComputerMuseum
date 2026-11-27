// BSD file syscalls. Guest fds are host fds (pass-through); paths go through the Vfs.
// Struct layouts are translated by hand: ILP32 armv7 with 4-byte aligned 64-bit fields.
#include <dirent.h>
#include <fcntl.h>
#include <sys/param.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/uio.h>
#include <unistd.h>

#include <cerrno>
#include <cstdio>
#include <vector>
#include <set>
#include <algorithm>
#include <sys/ioctl.h>
#include <sys/time.h>

#include "kern/kernel.h"
#include "net/net.h"
#include "kern/stats.h"

namespace kern {
namespace {

#pragma pack(push, 4)
struct gtimespec { int32_t sec, nsec; };
struct gstat {  // struct stat (32-bit ino), 96 bytes
    int32_t dev; uint32_t ino; uint16_t mode, nlink; uint32_t uid, gid; int32_t rdev;
    gtimespec at, mt, ct;
    int64_t size, blocks; int32_t blksize; uint32_t flags, gen; int32_t lspare; int64_t qspare[2];
};
struct gstat64 {  // struct stat64, 108 bytes
    int32_t dev; uint16_t mode, nlink; uint64_t ino; uint32_t uid, gid; int32_t rdev;
    gtimespec at, mt, ct, bt;
    int64_t size, blocks; int32_t blksize; uint32_t flags, gen; int32_t lspare; int64_t qspare[2];
};
#pragma pack(pop)
static_assert(sizeof(gstat) == 96);
static_assert(sizeof(gstat64) == 108);

template <typename T>
void fill_common(T& g, const struct stat& s) {
    g.dev = (int32_t)s.st_dev; g.mode = s.st_mode; g.nlink = (uint16_t)s.st_nlink;
    // The rootfs is mounted with ownership ignored (files show as the host user): report root.
    g.uid = s.st_uid == getuid() ? 0 : s.st_uid; g.gid = s.st_uid == getuid() ? 0 : s.st_gid; g.rdev = (int32_t)s.st_rdev;
    g.at = {(int32_t)s.st_atimespec.tv_sec, (int32_t)s.st_atimespec.tv_nsec};
    g.mt = {(int32_t)s.st_mtimespec.tv_sec, (int32_t)s.st_mtimespec.tv_nsec};
    g.ct = {(int32_t)s.st_ctimespec.tv_sec, (int32_t)s.st_ctimespec.tv_nsec};
    g.size = s.st_size; g.blocks = s.st_blocks; g.blksize = s.st_blksize; g.flags = s.st_flags; g.gen = 0;
}

Ret put_stat(Kernel& k, uint32_t buf, const struct stat& s, bool is64) {
    if (is64) {
        gstat64 g{}; fill_common(g, s); g.ino = s.st_ino;
        g.bt = {(int32_t)s.st_birthtimespec.tv_sec, (int32_t)s.st_birthtimespec.tv_nsec};
        if (!k.mem().write(buf, &g, sizeof g)) return Ret::fail(EFAULT);
    } else {
        gstat g{}; fill_common(g, s); g.ino = (uint32_t)s.st_ino;
        if (!k.mem().write(buf, &g, sizeof g)) return Ret::fail(EFAULT);
    }
    return Ret::ok(0);
}

Ret sys_read(Kernel& k, const uint32_t* a) {
    if (!k.mem().is_mapped(a[1]) && a[2]) return Ret::fail(EFAULT);
    ssize_t n = read(k.hfd(a[0]), k.mem().ptr(a[1]), a[2]);
    if (stats::on && n > 0) stats::fd_read(k.hfd(a[0]), -1, n);
    return n < 0 ? Ret::fail(errno) : Ret::ok(n);
}
Ret sys_write(Kernel& k, const uint32_t* a) {
    if (!k.mem().is_mapped(a[1]) && a[2]) return Ret::fail(EFAULT);
    if (Ret r; net::write_hook(k, a[0], a[1], a[2], r)) return r;   // PF_ROUTE / PF_SYSTEM (net/)
    ssize_t n = write(k.hfd(a[0]), k.mem().ptr(a[1]), a[2]);
    // Debug knob: IOSUSER_ECHO_STDERR=1 copies every guest write to fd 2 to host stderr (daemons'
    // stderr is usually a launchd pipe or /dev/null, which hides assertion messages).
    static const bool echo = getenv("IOSUSER_ECHO_STDERR") != nullptr;
    if (echo && a[0] == 2 && n > 0)
        fprintf(stderr, "[stderr %d] %.*s\n", k.task().pid, (int)std::min<ssize_t>(n, 1024), (const char*)k.mem().ptr(a[1]));
    return n < 0 ? Ret::fail(errno) : Ret::ok(n);
}
Ret sys_pread(Kernel& k, const uint32_t* a) {
    int64_t off = (int64_t)((uint64_t)a[3] | ((uint64_t)a[4] << 32));
    ssize_t n = pread(k.hfd(a[0]), k.mem().ptr(a[1]), a[2], off);
    if (stats::on && n > 0) stats::fd_read(k.hfd(a[0]), off, n);
    return n < 0 ? Ret::fail(errno) : Ret::ok(n);
}
Ret sys_pwrite(Kernel& k, const uint32_t* a) {
    int64_t off = (int64_t)((uint64_t)a[3] | ((uint64_t)a[4] << 32));
    ssize_t n = pwrite(k.hfd(a[0]), k.mem().ptr(a[1]), a[2], off);
    return n < 0 ? Ret::fail(errno) : Ret::ok(n);
}
Ret sys_writev(Kernel& k, const uint32_t* a) {
    std::vector<iovec> iov(a[2]);
    for (uint32_t i = 0; i < a[2]; i++) {
        uint32_t b = k.mem().r32(a[1] + i * 8), l = k.mem().r32(a[1] + i * 8 + 4);
        iov[i] = {k.mem().ptr(b), l};
    }
    ssize_t n = writev(k.hfd(a[0]), iov.data(), (int)a[2]);
    return n < 0 ? Ret::fail(errno) : Ret::ok(n);
}
Ret sys_readv(Kernel& k, const uint32_t* a) {
    std::vector<iovec> iov(a[2]);
    for (uint32_t i = 0; i < a[2]; i++) {
        uint32_t b = k.mem().r32(a[1] + i * 8), l = k.mem().r32(a[1] + i * 8 + 4);
        iov[i] = {k.mem().ptr(b), l};
    }
    ssize_t n = readv(k.hfd(a[0]), iov.data(), (int)a[2]);
    if (stats::on && n > 0) stats::fd_read(k.hfd(a[0]), -1, n);
    return n < 0 ? Ret::fail(errno) : Ret::ok(n);
}
Ret sys_open(Kernel& k, const uint32_t* a) {
    std::string g = k.gpath(a[0]);
    int flags = (int)a[1];
    if (Ret r; net::open_hook(k, g, flags, r)) return r;   // /dev/bpf* (net/)
    bool wr = (flags & (O_WRONLY | O_RDWR | O_CREAT | O_TRUNC | O_APPEND)) != 0;
    bool nofollow = flags & O_NOFOLLOW;
    std::string h = wr ? k.vfs.resolve_write(g, k.task().cwd, !nofollow) : k.vfs.resolve(g, k.task().cwd, !nofollow);
    // Copy-up: writing to a file that exists only on the read-only rootfs.
    if (wr && !(flags & O_TRUNC) && h.rfind(k.vfs.overlay, 0) == 0 && !k.vfs.overlay.empty()) {
        struct stat so, sr;
        std::string r = k.vfs.root + k.vfs.canonical(g, k.task().cwd);
        if (stat(h.c_str(), &so) < 0 && stat(r.c_str(), &sr) == 0 && S_ISREG(sr.st_mode)) {
            int in = open(r.c_str(), O_RDONLY), out = open(h.c_str(), O_WRONLY | O_CREAT, sr.st_mode & 0777);
            char buf[65536];
            ssize_t n;
            while (in >= 0 && out >= 0 && (n = read(in, buf, sizeof buf)) > 0) write(out, buf, n);
            if (in >= 0) close(in);
            if (out >= 0) close(out);
        }
    }
    int fd = open(h.c_str(), flags & ~O_CLOEXEC, (mode_t)(a[2] & ~k.task().umask));
    if (k.trace || fd < 0) fprintf(stderr, "[vfs] %d open %s -> %s = %d%s\n", k.task().pid, g.c_str(), h.c_str(), fd, fd < 0 ? strerror(errno) : "");
    if (fd < 0) return Ret::fail(errno);
    auto f = std::make_shared<HostFile>(fd);
    f->gpath = k.vfs.canonical(g, k.task().cwd);
    return Ret::ok(k.task().fds.install(f, 0, (flags & O_CLOEXEC) != 0));
}
// POSIX shm objects live as files under the overlay's /private/var/shm; MAP_SHARED maps the
// host file shared, so every task mapping it sees the same pages.
static std::string shm_path(Kernel& k, uint32_t name) {
    std::string n = k.str(name);
    for (char& c : n) if (c == '/') c = '_';
    return k.vfs.resolve_write("/private/var/shm/" + n);
}
Ret sys_shm_open(Kernel& k, const uint32_t* a) {
    std::string h = shm_path(k, a[0]);
    int fd = open(h.c_str(), (int)a[1], (mode_t)a[2]);
    if (k.trace || fd < 0) fprintf(stderr, "[vfs] shm_open %s -> %d\n", h.c_str(), fd);
    return fd < 0 ? Ret::fail(errno) : Ret::ok(k.new_fd(fd));
}
Ret sys_shm_unlink(Kernel& k, const uint32_t* a) {
    return unlink(shm_path(k, a[0]).c_str()) < 0 ? Ret::fail(errno) : Ret::ok(0);
}
Ret sys_ftruncate(Kernel& k, const uint32_t* a) {
    int64_t len = (int64_t)((uint64_t)a[1] | ((uint64_t)a[2] << 32));
    return ftruncate(k.hfd(a[0]), len) < 0 ? Ret::fail(errno) : Ret::ok(0);
}
Ret sys_close(Kernel& k, const uint32_t* a) {
    return k.task().fds.close((int)a[0]) ? Ret::ok(0) : Ret::fail(EBADF);
}
Ret sys_access(Kernel& k, const uint32_t* a) {
    std::string h = k.hpath(a[0]);
    int amode = (int)a[1] & ~W_OK;  // rootfs is read-only on the host; pretend writable
    return access(h.c_str(), amode) < 0 ? Ret::fail(errno) : Ret::ok(0);
}
// What the guest sees for a path it reached: one st_dev per fake mount, and the fake disk
// nodes as block (disk0sN) / char (rdisk0sN) devices, major 14 as on the device.
static void guest_stat(Kernel& k, const std::string& g, struct stat& s) {
    if (g.empty()) return;
    if (int d = Vfs::disk_dev(g)) {
        s.st_mode = ((d & 0x10) ? S_IFCHR : S_IFBLK) | 0640;
        s.st_rdev = makedev(14, d & 0xf);
        s.st_size = 0; s.st_blocks = 0; s.st_nlink = 1;
        s.st_dev = k.vfs.guest_dev("/dev");
        return;
    }
    s.st_dev = k.vfs.guest_dev(g);
}
Ret do_stat(Kernel& k, const uint32_t* a, bool is64, bool l) {
    std::string g;
    std::string h = k.vfs.resolve(k.str(a[0]), k.task().cwd, !l, &g);
    struct stat s;
    if ((l ? lstat(h.c_str(), &s) : stat(h.c_str(), &s)) < 0) {
        if (k.trace) fprintf(stderr, "[vfs] %d %sstat %s -> %s\n", k.task().pid, l ? "l" : "", g.c_str(), strerror(errno));
        return Ret::fail(errno);
    }
    if (k.trace) fprintf(stderr, "[vfs] %d %sstat %s\n", k.task().pid, l ? "l" : "", g.c_str());
    if (h[0] == '/' && (h.rfind(k.vfs.root, 0) == 0 || (!k.vfs.overlay.empty() && h.rfind(k.vfs.overlay, 0) == 0))) guest_stat(k, g, s);
    return put_stat(k, a[1], s, is64);
}
Ret sys_stat(Kernel& k, const uint32_t* a) { return do_stat(k, a, false, false); }
Ret sys_lstat(Kernel& k, const uint32_t* a) { return do_stat(k, a, false, true); }
Ret sys_stat64(Kernel& k, const uint32_t* a) { return do_stat(k, a, true, false); }
Ret sys_lstat64(Kernel& k, const uint32_t* a) { return do_stat(k, a, true, true); }
Ret do_fstat(Kernel& k, const uint32_t* a, bool is64) {
    struct stat s;
    auto f = k.task().fds.get((int)a[0]);
    if (!f) return Ret::fail(EBADF);
    if (fstat(f->fd, &s) < 0) return Ret::fail(errno);
    if (S_ISREG(s.st_mode) || S_ISDIR(s.st_mode)) guest_stat(k, f->gpath, s);
    return put_stat(k, a[1], s, is64);
}
Ret sys_fstat(Kernel& k, const uint32_t* a) { return do_fstat(k, a, false); }
Ret sys_fstat64(Kernel& k, const uint32_t* a) { return do_fstat(k, a, true); }
// stat64_extended / lstat64_extended / fstat64_extended(path|fd, ub, xsecurity, xsecurity_size):
// stat64 plus an ACL buffer; no ACLs here, so the size is 0 (the media library stats its files
// this way).
Ret no_acl(Kernel& k, uint32_t sizep, Ret r) { if (!r.err && sizep) k.mem().w32(sizep, 0); return r; }
Ret sys_stat64_ext(Kernel& k, const uint32_t* a) { return no_acl(k, a[3], do_stat(k, a, true, false)); }
Ret sys_lstat64_ext(Kernel& k, const uint32_t* a) { return no_acl(k, a[3], do_stat(k, a, true, true)); }
Ret sys_fstat64_ext(Kernel& k, const uint32_t* a) { return no_acl(k, a[3], do_fstat(k, a, true)); }
Ret sys_lseek(Kernel& k, const uint32_t* a) {
    int64_t off = (int64_t)((uint64_t)a[1] | ((uint64_t)a[2] << 32));
    auto f = k.task().fds.get((int)a[0]);
    if (!f) return Ret::fail(EBADF);
    if (f->listed && a[3] == SEEK_SET) { f->dpos = (size_t)off; return Ret::ok64(off); }
    off_t r = lseek(f->fd, off, (int)a[3]);
    return r < 0 ? Ret::fail(errno) : Ret::ok64(r);
}
Ret sys_readlink(Kernel& k, const uint32_t* a) {
    std::string h = k.hpath(a[0], false);
    ssize_t n = readlink(h.c_str(), (char*)k.mem().ptr(a[1]), a[2]);
    return n < 0 ? Ret::fail(errno) : Ret::ok(n);
}
Ret sys_fcntl(Kernel& k, const uint32_t* a) {
    int cmd = (int)a[1];
    FdTable& ft = k.task().fds;
    auto f = ft.get((int)a[0]);
    if (!f) return Ret::fail(EBADF);
    switch (cmd) {
    case F_DUPFD: case F_DUPFD_CLOEXEC:
        return Ret::ok(ft.install(f, (int)a[2], cmd == F_DUPFD_CLOEXEC));
    case F_GETFD: {
        std::lock_guard<std::mutex> g(ft.mu);
        return Ret::ok(ft.v[a[0]].cloexec ? FD_CLOEXEC : 0);
    }
    case F_SETFD: {
        std::lock_guard<std::mutex> g(ft.mu);
        ft.v[a[0]].cloexec = (a[2] & FD_CLOEXEC) != 0;
        return Ret::ok(0);
    }
    case F_GETFL: case F_SETFL: case F_GETOWN: case F_SETOWN: {
        int r = fcntl(f->fd, cmd, (int)a[2]);
        return r < 0 ? Ret::fail(errno) : Ret::ok(r);
    }
    case F_GETLK: case F_SETLK: case F_SETLKW:
        return Ret::ok(0);   // one host process: advisory locks always granted
    case F_NOCACHE: case F_RDAHEAD: case F_FULLFSYNC: case 61 /* F_ADDFILESIGS */: case 59 /* F_ADDSIGS */: case 42 /* F_PREALLOCATE */:
        return Ret::ok(0);
    // F_RDADVISE (44), F_NODIRECT (62; SpringBoard's CPBitmap cache reader gives up on EINVAL and its
    // folder linen image list stays empty), F_SETPROTECTIONCLASS (64): hints, accepted.
    case 44: case 62: case 64:
        return Ret::ok(0);
    case 63:  // F_GETPROTECTIONCLASS: class D (no protection)
        return Ret::ok(4);
    case F_GETPATH: {
        std::string s = f->gpath;
        if (s.empty()) {
            char p[MAXPATHLEN];
            if (fcntl(f->fd, F_GETPATH, p) < 0) return Ret::fail(errno);
            s = k.vfs.to_guest(p);
        }
        k.mem().write(a[2], s.c_str(), s.size() + 1);
        return Ret::ok(0);
    }
    default:
        fprintf(stderr, "[bsd] fcntl cmd %d unhandled -> EINVAL\n", cmd);
        return Ret::fail(EINVAL);
    }
}
Ret sys_ioctl(Kernel& k, const uint32_t* a) {
    auto f = k.task().fds.get((int)a[0]);
    if (!f) return Ret::fail(EBADF);
    switch (a[1]) {
    case 0x8004667e: {  // FIONBIO
        int on = (int)k.mem().r32(a[2]);
        int fl = fcntl(f->fd, F_GETFL);
        fcntl(f->fd, F_SETFL, on ? (fl | O_NONBLOCK) : (fl & ~O_NONBLOCK));
        return Ret::ok(0);
    }
    case 0x8004667d: return Ret::ok(0);  // FIOASYNC
    case 0x4004667f: {  // FIONREAD
        int n = 0;
        if (ioctl(f->fd, FIONREAD, &n) < 0) return Ret::fail(errno);
        k.mem().w32(a[2], (uint32_t)n);
        return Ret::ok(0);
    }
    case 0x20006601: case 0x20006602: {  // FIOCLEX / FIONCLEX
        std::lock_guard<std::mutex> g(k.task().fds.mu);
        k.task().fds.v[a[0]].cloexec = a[1] == 0x20006601;
        return Ret::ok(0);
    }
    case 0x40087468: {  // TIOCGWINSZ
        struct winsize w;
        if (!isatty(f->fd) || ioctl(f->fd, TIOCGWINSZ, &w) < 0) return Ret::fail(ENOTTY);
        k.mem().write(a[2], &w, 8);
        return Ret::ok(0);
    }
    }
    // Fake disk nodes (kern/vfs.h disk_dev): the disk(4) ioctls fsck_hfs / mount_hfs ask.
    if (int d = Vfs::disk_dev(f->gpath)) {
        uint64_t blocks = (d & 0xf) == 1 ? root_disk_bytes() / 512 : kDataDiskBytes / 512;
        switch (a[1]) {
        case 0x40046418: k.mem().w32(a[2], 512); return Ret::ok(0);              // DKIOCGETBLOCKSIZE
        case 0x40086419: k.mem().w32(a[2], (uint32_t)blocks); k.mem().w32(a[2] + 4, (uint32_t)(blocks >> 32)); return Ret::ok(0);  // DKIOCGETBLOCKCOUNT
        case 0x4004644d: k.mem().w32(a[2], 512); return Ret::ok(0);              // DKIOCGETPHYSICALBLOCKSIZE
        case 0x4004641d: k.mem().w32(a[2], (d & 0xf) == 2); return Ret::ok(0);   // DKIOCISWRITABLE
        case 0x40046448: case 0x4004641c: k.mem().w32(a[2], 0); return Ret::ok(0); // DKIOCISVIRTUAL, DKIOCISFORMATTED-ish
        case 0x20006416: return Ret::ok(0);                                      // DKIOCSYNCHRONIZECACHE
        case 0x40086440: case 0x40086441: case 0x40086446: case 0x40086447:      // max block counts / byte counts
            k.mem().w32(a[2], 2048); k.mem().w32(a[2] + 4, 0); return Ret::ok(0);
        case 0x40046442: case 0x40046443: k.mem().w32(a[2], 256); return Ret::ok(0); // max segment counts
        }
        fprintf(stderr, "[bsd] disk ioctl %s req=0x%08x -> ENOTTY\n", f->gpath.c_str(), a[1]);
        return Ret::fail(ENOTTY);
    }
    if (Ret r; net::ioctl_hook(k, *f, a[1], a[2], r)) return r;   // interfaces, kernel events, 802.11 (net/)
    // termios structs differ in size (tcflag_t is 4 bytes on armv7). For now: not a tty.
    if (k.trace) fprintf(stderr, "[bsd] ioctl fd=%u req=0x%08x -> ENOTTY\n", a[0], a[1]);
    return Ret::fail(ENOTTY);
}
Ret sys_dup(Kernel& k, const uint32_t* a) {
    auto f = k.task().fds.get((int)a[0]);
    return f ? Ret::ok(k.task().fds.install(f)) : Ret::fail(EBADF);
}
Ret sys_dup2(Kernel& k, const uint32_t* a) {
    auto f = k.task().fds.get((int)a[0]);
    if (!f) return Ret::fail(EBADF);
    if (a[0] == a[1]) return Ret::ok(a[1]);
    return k.task().fds.install_at((int)a[1], f) ? Ret::ok(a[1]) : Ret::fail(EBADF);
}
Ret sys_chdir(Kernel& k, const uint32_t* a) {
    std::string n = k.vfs.canonical(k.str(a[0]), k.task().cwd);
    struct stat s;
    if (stat(k.vfs.resolve(n).c_str(), &s) < 0) return Ret::fail(errno);
    if (!S_ISDIR(s.st_mode)) return Ret::fail(ENOTDIR);
    k.task().cwd = n;
    return Ret::ok(0);
}
Ret sys_fchdir(Kernel& k, const uint32_t* a) {
    auto f = k.task().fds.get((int)a[0]);
    if (!f) return Ret::fail(EBADF);
    if (f->gpath.empty()) return Ret::fail(ENOTDIR);
    k.task().cwd = f->gpath;
    return Ret::ok(0);
}
// Directory listing for getdirentries: the union of the overlay and rootfs directories.
static bool list_dir(Kernel& k, HostFile& f) {
    if (f.listed) return true;
    std::vector<std::string> hosts;
    if (!f.gpath.empty()) {
        if (!k.vfs.overlay.empty()) hosts.push_back(k.vfs.overlay + f.gpath);
        hosts.push_back(k.vfs.root + f.gpath);
    } else {
        char p[MAXPATHLEN];
        if (fcntl(f.fd, F_GETPATH, p) < 0) return false;
        hosts.push_back(p);
    }
    std::set<std::string> seen;
    for (auto& h : hosts) {
        DIR* d = opendir(h.c_str());
        if (!d) continue;
        while (dirent* e = readdir(d))
            if (seen.insert(e->d_name).second) f.ents.push_back({e->d_name, e->d_type, e->d_ino});
        closedir(d);
    }
    f.listed = true;
    f.dpos = 0;
    return true;
}
// getdirentries(fd, buf, nbytes, long* basep): struct dirent (32-bit ino)
// { u32 ino; u16 reclen; u8 type; u8 namlen; char name[namlen + 1] } padded to 4.
Ret sys_getdirentries(Kernel& k, const uint32_t* a) {
    auto f = k.task().fds.get((int)a[0]);
    if (!f) return Ret::fail(EBADF);
    if (!list_dir(k, *f)) return Ret::fail(ENOTDIR);
    uint32_t buf = a[1], cap = a[2], used = 0;
    if (a[3]) k.mem().w32(a[3], (uint32_t)f->dpos);
    while (f->dpos < f->ents.size()) {
        auto& e = f->ents[f->dpos];
        uint16_t namlen = (uint16_t)std::min<size_t>(e.name.size(), 255);
        uint16_t reclen = (uint16_t)((8 + namlen + 1 + 3) & ~3);
        if (used + reclen > cap) break;
        uint8_t rec[512] = {};
        uint32_t ino = (uint32_t)e.ino;
        memcpy(rec, &ino, 4); memcpy(rec + 4, &reclen, 2); rec[6] = e.type; rec[7] = (uint8_t)namlen;
        memcpy(rec + 8, e.name.data(), namlen);
        k.mem().write(buf + used, rec, reclen);
        used += reclen;
        f->dpos++;
    }
    return Ret::ok(used);
}
// getdirentries64(fd, buf, bufsize, off_t* position): struct direntry
// { u64 ino; u64 seekoff; u16 reclen; u16 namlen; u8 type; char name[namlen + 1] } padded to 8.
Ret sys_getdirentries64(Kernel& k, const uint32_t* a) {
    auto f = k.task().fds.get((int)a[0]);
    if (!f) return Ret::fail(EBADF);
    if (!list_dir(k, *f)) return Ret::fail(ENOTDIR);
    uint32_t buf = a[1], cap = a[2], used = 0;
    if (a[3]) { uint64_t pos = f->dpos; k.mem().write(a[3], &pos, 8); }
    while (f->dpos < f->ents.size()) {
        auto& e = f->ents[f->dpos];
        uint16_t namlen = (uint16_t)std::min<size_t>(e.name.size(), 1023);
        uint16_t reclen = (uint16_t)((21 + namlen + 1 + 7) & ~7);
        if (used + reclen > cap) break;
        uint8_t rec[1100] = {};
        uint64_t ino = e.ino, seek = f->dpos + 1;
        memcpy(rec, &ino, 8); memcpy(rec + 8, &seek, 8); memcpy(rec + 16, &reclen, 2); memcpy(rec + 18, &namlen, 2); rec[20] = e.type;
        memcpy(rec + 21, e.name.data(), namlen);
        k.mem().write(buf + used, rec, reclen);
        used += reclen;
        f->dpos++;
    }
    return Ret::ok(used);
}

// --- path operations on the overlay ---
Ret sys_mkdir(Kernel& k, const uint32_t* a) {
    struct stat st;
    if (stat(k.hpath(a[0]).c_str(), &st) == 0) return Ret::fail(EEXIST);
    std::string h = k.hpath_w(a[0]);
    int r = mkdir(h.c_str(), (mode_t)(a[1] & ~k.task().umask & 07777));
    if (k.trace || r < 0) fprintf(stderr, "[vfs] %d mkdir %s -> %d%s\n", k.task().pid, k.gpath(a[0]).c_str(), r, r < 0 ? strerror(errno) : "");
    return r < 0 ? Ret::fail(errno) : Ret::ok(0);
}
static bool in_overlay(Kernel& k, const std::string& h) { return !k.vfs.overlay.empty() && h.rfind(k.vfs.overlay, 0) == 0; }
Ret sys_rmdir(Kernel& k, const uint32_t* a) {
    std::string h = k.hpath(a[0], false);
    if (!in_overlay(k, h)) return Ret::fail(access(h.c_str(), F_OK) == 0 ? EROFS : ENOENT);
    return rmdir(h.c_str()) < 0 ? Ret::fail(errno) : Ret::ok(0);
}
Ret sys_unlink(Kernel& k, const uint32_t* a) {
    std::string h = k.hpath(a[0], false);
    if (!in_overlay(k, h)) return Ret::fail(access(h.c_str(), F_OK) == 0 ? EROFS : ENOENT);
    int r = unlink(h.c_str());
    if (k.trace) fprintf(stderr, "[vfs] %d unlink %s -> %d\n", k.task().pid, h.c_str(), r);
    return r < 0 ? Ret::fail(errno) : Ret::ok(0);
}
Ret sys_rename(Kernel& k, const uint32_t* a) {
    std::string from = k.hpath(a[0], false);
    if (!in_overlay(k, from)) return Ret::fail(access(from.c_str(), F_OK) == 0 ? EROFS : ENOENT);
    std::string to = k.hpath_w(a[1], false);
    return rename(from.c_str(), to.c_str()) < 0 ? Ret::fail(errno) : Ret::ok(0);
}
Ret sys_symlink(Kernel& k, const uint32_t* a) {
    std::string target = k.str(a[0]);
    std::string h = k.hpath_w(a[1], false);
    return symlink(target.c_str(), h.c_str()) < 0 ? Ret::fail(errno) : Ret::ok(0);
}
Ret sys_link(Kernel& k, const uint32_t* a) {
    std::string from = k.hpath(a[0]), to = k.hpath_w(a[1], false);
    return link(from.c_str(), to.c_str()) < 0 ? Ret::fail(errno) : Ret::ok(0);
}
Ret sys_mkfifo(Kernel& k, const uint32_t* a) {
    return mkfifo(k.hpath_w(a[0]).c_str(), (mode_t)a[1]) < 0 ? Ret::fail(errno) : Ret::ok(0);
}
// Ownership is not tracked (host files belong to the host user); mode changes apply to overlay
// files and are accepted for rootfs files.
Ret sys_chmod(Kernel& k, const uint32_t* a) {
    std::string h = k.hpath(a[0]);
    if (access(h.c_str(), F_OK) < 0) return Ret::fail(ENOENT);
    if (in_overlay(k, h)) chmod(h.c_str(), (mode_t)a[1]);
    return Ret::ok(0);
}
Ret sys_fchmod(Kernel& k, const uint32_t* a) {
    int fd = k.hfd(a[0]);
    if (fd < 0) return Ret::fail(EBADF);
    fchmod(fd, (mode_t)a[1]);
    return Ret::ok(0);
}
Ret sys_chown(Kernel& k, const uint32_t* a) {
    std::string h = k.hpath(a[0], false);
    return access(h.c_str(), F_OK) < 0 && errno == ENOENT ? Ret::fail(ENOENT) : Ret::ok(0);
}
Ret sys_fchown(Kernel& k, const uint32_t* a) { return k.hfd(a[0]) < 0 ? Ret::fail(EBADF) : Ret::ok(0); }
Ret sys_fd_ok(Kernel& k, const uint32_t* a) { return k.hfd(a[0]) < 0 ? Ret::fail(EBADF) : Ret::ok(0); }   // fsync, flock, futimes
Ret sys_utimes(Kernel& k, const uint32_t* a) {
    std::string h = k.hpath(a[0]);
    if (access(h.c_str(), F_OK) < 0) return Ret::fail(ENOENT);
    if (in_overlay(k, h)) utimes(h.c_str(), nullptr);
    return Ret::ok(0);
}
Ret sys_truncate(Kernel& k, const uint32_t* a) {
    int64_t len = (int64_t)((uint64_t)a[1] | ((uint64_t)a[2] << 32));
    return truncate(k.hpath_w(a[0]).c_str(), len) < 0 ? Ret::fail(errno) : Ret::ok(0);
}
Ret sys_pathconf(Kernel&, const uint32_t* a) {
    switch (a[1]) {
    case 1: return Ret::ok(32767);  // _PC_LINK_MAX
    case 4: return Ret::ok(255);    // _PC_NAME_MAX
    case 5: return Ret::ok(1024);   // _PC_PATH_MAX
    case 6: return Ret::ok(512);    // _PC_PIPE_BUF
    default: return Ret::ok(0);
    }
}
// getattrlist(path, attrlist*, buf, size, options) / fgetattrlist(fd, ...): packed from host
// stat in the xnu-1504 layout for armv7 (timespec 8 bytes, attrreference {i32 off, u32 len}
// relative to itself, variable data after the fixed part, 4-byte padding). LaunchServices
// (lsd) registers bundles only through this; with ENOTSUP its store had no apps and every
// Home screen icon fell back to the blank default.
// attrlist: {u16 bitmapcount, u16 reserved, u32 common, vol, dir, file, fork}.
void fake_root_statfs(Kernel& k, struct statfs& f);
struct AttrPacker {
    std::vector<uint8_t> fixed, var;
    void put(const void* p, size_t n) { const uint8_t* b = (const uint8_t*)p; fixed.insert(fixed.end(), b, b + n); }
    void u32(uint32_t v) { put(&v, 4); }
    void u64(uint64_t v) { put(&v, 8); }
    void ts(const struct timespec& t) { int32_t v[2] = {(int32_t)t.tv_sec, (int32_t)t.tv_nsec}; put(v, 8); }
    void zero(size_t n) { fixed.insert(fixed.end(), n, 0); }
    // attrreference: offset is from the reference itself; fixed up in finish() once the fixed size is known.
    std::vector<std::pair<size_t, size_t>> refs;   // (fixed offset of ref, var offset)
    void ref(const std::string& s) {
        refs.push_back({fixed.size(), var.size()});
        int32_t r[2] = {0, (int32_t)(s.size() + 1)};
        put(r, 8);
        var.insert(var.end(), s.begin(), s.end());
        var.push_back(0);
        while (var.size() & 3) var.push_back(0);
    }
};
Ret do_getattrlist(Kernel& k, const struct stat& s, const std::string& gpath, uint32_t alp, uint32_t buf, uint32_t size, uint32_t opts) {
    uint32_t al[6] = {};
    if (!k.mem().read(alp, al, sizeof al)) return Ret::fail(EFAULT);
    if ((al[0] & 0xffff) != 5) return Ret::fail(EINVAL);   // ATTR_BIT_MAP_COUNT
    uint32_t cmn = al[1], vol = al[2], dir = al[3], file = al[4];
    bool isdir = S_ISDIR(s.st_mode);
    if (isdir) file = 0; else dir = 0;   // xnu: file attrs only for files, dir attrs only for dirs
    if (vol && !(vol & 0x80000000)) return Ret::fail(EINVAL);   // ATTR_VOL_INFO required
    AttrPacker p;
    auto host_uid = [&](uint32_t u) { return u == getuid() ? 0u : u; };
    std::string name = gpath == "/" || gpath.empty() ? "/" : gpath.substr(gpath.find_last_of('/') + 1);
    if (cmn & 0x80000000) { uint32_t r[5] = {cmn & 0x7fffffff, vol, dir, file, 0}; p.put(r, 20); }   // ATTR_CMN_RETURNED_ATTRS
    if (cmn & 0x1) p.ref(name);                                      // NAME
    if (cmn & 0x2) p.u32((uint32_t)s.st_dev);                        // DEVID
    if (cmn & 0x4) { p.u32((uint32_t)s.st_dev); p.u32(0x11); }       // FSID
    if (cmn & 0x8) {                                                  // OBJTYPE
        uint32_t t = S_ISREG(s.st_mode) ? 1 : S_ISDIR(s.st_mode) ? 2 : S_ISBLK(s.st_mode) ? 3 : S_ISCHR(s.st_mode) ? 4
                   : S_ISLNK(s.st_mode) ? 5 : S_ISSOCK(s.st_mode) ? 6 : S_ISFIFO(s.st_mode) ? 7 : 0;
        p.u32(t);
    }
    if (cmn & 0x10) p.u32(16);                                       // OBJTAG (VT_HFS)
    if (cmn & 0x20) { p.u32((uint32_t)s.st_ino); p.u32(0); }         // OBJID
    if (cmn & 0x40) { p.u32((uint32_t)s.st_ino); p.u32(0); }         // OBJPERMANENTID
    if (cmn & 0x80) {                                                 // PAROBJID
        struct stat ps{};
        std::string par = gpath.size() > 1 ? gpath.substr(0, std::max<size_t>(1, gpath.find_last_of('/'))) : "/";
        stat(k.vfs.resolve(par).c_str(), &ps);
        p.u32((uint32_t)ps.st_ino); p.u32(0);
    }
    if (cmn & 0x100) p.u32(0);                                       // SCRIPT
    if (cmn & 0x200) p.ts(s.st_birthtimespec);                       // CRTIME
    if (cmn & 0x400) p.ts(s.st_mtimespec);                           // MODTIME
    if (cmn & 0x800) p.ts(s.st_ctimespec);                           // CHGTIME
    if (cmn & 0x1000) p.ts(s.st_atimespec);                          // ACCTIME
    if (cmn & 0x2000) p.zero(8);                                     // BKUPTIME
    if (cmn & 0x4000) p.zero(32);                                    // FNDRINFO
    if (cmn & 0x8000) p.u32(host_uid(s.st_uid));                     // OWNERID
    if (cmn & 0x10000) p.u32(s.st_uid == getuid() ? 0 : s.st_gid);   // GRPID
    if (cmn & 0x20000) p.u32(s.st_mode);                             // ACCESSMASK
    if (cmn & 0x40000) p.u32(0);                                     // FLAGS
    if (cmn & 0x200000) p.u32(7);                                    // USERACCESS (rwx)
    if (cmn & 0x400000) p.ref("");                                   // EXTENDED_SECURITY
    if (cmn & 0x800000) p.zero(16);                                  // UUID
    if (cmn & 0x1000000) p.zero(16);                                 // GRPUUID
    if (cmn & 0x2000000) p.u64(s.st_ino);                            // FILEID
    if (cmn & 0x4000000) {                                            // PARENTID
        struct stat ps{};
        std::string par = gpath.size() > 1 ? gpath.substr(0, std::max<size_t>(1, gpath.find_last_of('/'))) : "/";
        stat(k.vfs.resolve(par).c_str(), &ps);
        p.u64(ps.st_ino);
    }
    if (vol) {
        struct statfs f{};
        fake_root_statfs(k, f);
        if (vol & 0x1) p.u32(0x11);                                  // FSTYPE
        if (vol & 0x2) p.u32(0x482b);                                // SIGNATURE ('H+')
        if (vol & 0x4) p.u64((uint64_t)f.f_blocks * f.f_bsize);      // SIZE
        if (vol & 0x8) p.u64((uint64_t)f.f_bfree * f.f_bsize);       // SPACEFREE
        if (vol & 0x10) p.u64((uint64_t)f.f_bavail * f.f_bsize);     // SPACEAVAIL
        if (vol & 0x20) p.u64(f.f_bsize);                            // MINALLOCATION
        if (vol & 0x40) p.u64(f.f_bsize);                            // ALLOCATIONCLUMP
        if (vol & 0x80) p.u32(f.f_iosize);                           // IOBLOCKSIZE
        if (vol & 0x100) p.u32((uint32_t)f.f_files);                 // OBJCOUNT
        if (vol & 0x200) p.u32((uint32_t)f.f_files);                 // FILECOUNT
        if (vol & 0x400) p.u32(0);                                   // DIRCOUNT
        if (vol & 0x800) p.u32(0xffffffff);                          // MAXOBJCOUNT
        if (vol & 0x1000) p.ref("/");                                // MOUNTPOINT
        if (vol & 0x2000) p.ref("System");                           // NAME
        if (vol & 0x4000) p.u32(f.f_flags);                          // MOUNTFLAGS
        if (vol & 0x8000) p.ref("/dev/disk0s1");                     // MOUNTEDDEVICE
        if (vol & 0x10000) p.u64(0);                                 // ENCODINGSUSED
        if (vol & 0x20000) p.zero(32);                               // CAPABILITIES
        if (vol & 0x40000000) p.zero(40);                            // ATTRIBUTES
    }
    if (dir) {
        if (dir & 0x1) p.u32((uint32_t)s.st_nlink);                  // LINKCOUNT
        if (dir & 0x2) p.u32(s.st_nlink > 2 ? (uint32_t)s.st_nlink - 2 : 0);   // ENTRYCOUNT (approx.)
        if (dir & 0x4) p.u32(gpath == "/" ? 1 : 0);                  // MOUNTSTATUS
    }
    if (file) {
        if (file & 0x1) p.u32((uint32_t)s.st_nlink);                 // LINKCOUNT
        if (file & 0x2) p.u64(s.st_size);                            // TOTALSIZE
        if (file & 0x4) p.u64((uint64_t)s.st_blocks * 512);          // ALLOCSIZE
        if (file & 0x8) p.u32(s.st_blksize);                         // IOBLOCKSIZE
        if (file & 0x10) p.u32(s.st_blksize);                        // CLUMPSIZE
        if (file & 0x20) p.u32((uint32_t)s.st_rdev);                 // DEVTYPE
        if (file & 0x40) p.u32(0);                                   // FILETYPE
        if (file & 0x80) p.u32(1);                                   // FORKCOUNT
        if (file & 0x100) p.ref("");                                 // FORKLIST
        if (file & 0x200) p.u64(s.st_size);                          // DATALENGTH
        if (file & 0x400) p.u64((uint64_t)s.st_blocks * 512);        // DATAALLOCSIZE
        if (file & 0x800) p.zero(64);                                // DATAEXTENTS
        if (file & 0x1000) p.u64(0);                                 // RSRCLENGTH
        if (file & 0x2000) p.u64(0);                                 // RSRCALLOCSIZE
        if (file & 0x4000) p.zero(64);                               // RSRCEXTENTS
    }
    // Assemble: u32 length, fixed part, variable part.
    size_t fixed_end = 4 + p.fixed.size();
    for (auto& [fo, vo] : p.refs) {
        int32_t off = (int32_t)(fixed_end + vo - (4 + fo));
        memcpy(p.fixed.data() + fo, &off, 4);
    }
    std::vector<uint8_t> out(4);
    out.insert(out.end(), p.fixed.begin(), p.fixed.end());
    out.insert(out.end(), p.var.begin(), p.var.end());
    uint32_t full = (uint32_t)out.size();
    uint32_t n = std::min<uint32_t>(full, size);
    uint32_t len = (opts & 0x4) ? full : n;   // FSOPT_REPORT_FULLSIZE
    memcpy(out.data(), &len, 4);
    if (n && !k.mem().write(buf, out.data(), n)) return Ret::fail(EFAULT);
    if (k.trace) fprintf(stderr, "[bsd] %d getattrlist(%s, cmn 0x%x vol 0x%x dir 0x%x file 0x%x) = %u bytes\n", k.task().pid, gpath.c_str(), cmn, vol, dir, file, full);
    return Ret::ok(0);
}
Ret sys_getattrlist(Kernel& k, const uint32_t* a) {
    std::string g = k.gpath(a[0]);
    std::string h = k.hpath(a[0], !(a[4] & 1));   // FSOPT_NOFOLLOW
    struct stat s;
    if (((a[4] & 1) ? lstat(h.c_str(), &s) : stat(h.c_str(), &s)) < 0) return Ret::fail(errno);
    return do_getattrlist(k, s, g, a[1], a[2], a[3], a[4]);
}
Ret sys_setattrlist(Kernel& k, const uint32_t* a) {
    struct stat s;
    bool nofollow = a[4] & 1;   // FSOPT_NOFOLLOW (lchflags): a dangling symlink still exists
    std::string h = k.hpath(a[0], !nofollow);
    return (nofollow ? lstat(h.c_str(), &s) : stat(h.c_str(), &s)) < 0 ? Ret::fail(errno) : Ret::ok(0);
}
Ret sys_fgetattrlist(Kernel& k, const uint32_t* a) {
    auto f = k.task().fds.get((int)a[0]);
    if (!f) return Ret::fail(EBADF);
    struct stat s;
    if (fstat(f->fd, &s) < 0) return Ret::fail(errno);
    std::string g = f->gpath;
    if (g.empty()) {
        char p[MAXPATHLEN];
        if (fcntl(f->fd, F_GETPATH, p) == 0) g = k.vfs.to_guest(p);
    }
    return do_getattrlist(k, s, g, a[1], a[2], a[3], a[4]);
}

// struct statfs64 has no pointer-size or 64-bit-alignment differences between armv7 and
// the arm64 host (u32,u32 then u64s), so the host struct is copied as is (2168 bytes).
static_assert(sizeof(struct statfs) == 2168);
void fake_root_statfs(Kernel& k, struct statfs& f) {
    statfs(k.vfs.root.c_str(), &f);
    strlcpy(f.f_mntonname, "/", sizeof f.f_mntonname);
    strlcpy(f.f_mntfromname, "/dev/disk0s1", sizeof f.f_mntfromname);
    strlcpy(f.f_fstypename, "hfs", sizeof f.f_fstypename);
    f.f_flags = MNT_RDONLY | MNT_ROOTFS | MNT_LOCAL;
}
// The data partition (/private/var) is the overlay: a writable mount with the host's free space.
// With only the full read-only rootfs (0 bytes free), Camera refused to start ("Cannot Take
// Photo: not enough disk space").
// Sizes are a 16 GB iPhone 4's (14 GiB formatted = root + data; About shows the data partition,
// ~13.2 GB, and "Available" ~12.7 GB), with free space
// capped by the host's real free space so the guest never promises more than the disk has.
void fake_data_statfs(Kernel& k, struct statfs& f) {
    statfs(k.vfs.overlay.empty() ? "/" : k.vfs.overlay.c_str(), &f);
    {
        struct statfs r{};
        statfs(k.vfs.root.c_str(), &r);
        const uint64_t bs = 4096, total = 14ull << 30;
        uint64_t root = (uint64_t)r.f_blocks * r.f_bsize;
        uint64_t data = (total > root + (1ull << 30) ? total - root : 13ull << 30) / bs;
        uint64_t used = (300ull << 20) / bs;   // a fresh phone's /private/var
        uint64_t host_free = (uint64_t)f.f_bavail * f.f_bsize / bs;
        uint64_t free = std::min<uint64_t>(data - used, host_free);
        f.f_bsize = (uint32_t)bs;
        f.f_iosize = 1 << 20;
        f.f_blocks = data;
        f.f_bfree = f.f_bavail = free;
    }
    strlcpy(f.f_mntonname, "/private/var", sizeof f.f_mntonname);
    strlcpy(f.f_mntfromname, "/dev/disk0s2", sizeof f.f_mntfromname);
    strlcpy(f.f_fstypename, "hfs", sizeof f.f_fstypename);
    f.f_flags = MNT_LOCAL | MNT_NOSUID | MNT_NODEV;
}
bool is_data_path(const std::string& g) {
    return g == "/var" || g.rfind("/var/", 0) == 0 || g == "/private/var" || g.rfind("/private/var/", 0) == 0;
}
Ret sys_getfsstat64(Kernel& k, const uint32_t* a) {
    // Root (the rootfs) and the data partition (the overlay). (buf, bufsize, flags)
    if (!a[0]) return Ret::ok(2);
    uint32_t n = std::min<uint32_t>(2, a[1] / sizeof(struct statfs));
    for (uint32_t i = 0; i < n; i++) {
        struct statfs f;
        if (i == 0) fake_root_statfs(k, f); else fake_data_statfs(k, f);
        k.mem().write(a[0] + i * sizeof f, &f, sizeof f);
    }
    return Ret::ok(n);
}
Ret sys_fstatfs64(Kernel& k, const uint32_t* a) {
    int h = k.hfd(a[0]);
    if (h < 0) return Ret::fail(EBADF);
    char path[MAXPATHLEN] = {};
    auto file = k.task().fds.get((int)a[0]);
    bool data = file && !file->gpath.empty() ? is_data_path(file->gpath)
              : !k.vfs.overlay.empty() && fcntl(h, F_GETPATH, path) == 0 && std::string(path).rfind(k.vfs.overlay + "/", 0) == 0;
    struct statfs f;
    if (data) fake_data_statfs(k, f); else fake_root_statfs(k, f);
    k.mem().write(a[1], &f, sizeof f);
    return Ret::ok(0);
}
Ret sys_statfs64(Kernel& k, const uint32_t* a) {
    struct statfs f;
    if (is_data_path(k.vfs.canonical(k.gpath(a[0]), "/"))) fake_data_statfs(k, f); else fake_root_statfs(k, f);
    k.mem().write(a[1], &f, sizeof f);
    return Ret::ok(0);
}

}  // namespace

void register_bsd_file(SyscallTable& t) {
    t.bsd[3] = sys_read;
    t.bsd[201] = sys_ftruncate;
    t.bsd[266] = sys_shm_open;
    t.bsd[267] = sys_shm_unlink;
    t.bsd[4] = sys_write;
    t.bsd[5] = sys_open;
    t.bsd[6] = sys_close;
    t.bsd[12] = sys_chdir;
    t.bsd[33] = sys_access;
    t.bsd[41] = sys_dup;
    t.bsd[54] = sys_ioctl;
    t.bsd[58] = sys_readlink;
    t.bsd[90] = sys_dup2;
    t.bsd[92] = sys_fcntl;
    t.bsd[120] = sys_readv;
    t.bsd[121] = sys_writev;
    t.bsd[153] = sys_pread;
    t.bsd[154] = sys_pwrite;
    t.bsd[188] = sys_stat;
    t.bsd[189] = sys_fstat;
    t.bsd[190] = sys_lstat;
    t.bsd[196] = sys_getdirentries;
    t.bsd[199] = sys_lseek;
    t.bsd[338] = sys_stat64;
    t.bsd[339] = sys_fstat64;
    t.bsd[340] = sys_lstat64;
    t.bsd[341] = sys_stat64_ext;
    t.bsd[342] = sys_lstat64_ext;
    t.bsd[343] = sys_fstat64_ext;
    t.bsd[345] = sys_statfs64;
    t.bsd[346] = sys_fstatfs64;
    t.bsd[9] = sys_link;
    t.bsd[10] = sys_unlink;
    t.bsd[13] = sys_fchdir;
    t.bsd[15] = sys_chmod;
    t.bsd[16] = sys_chown;
    t.bsd[57] = sys_symlink;
    t.bsd[95] = sys_fd_ok;      // fsync
    t.bsd[123] = sys_fchown;
    t.bsd[124] = sys_fchmod;
    t.bsd[128] = sys_rename;
    t.bsd[131] = sys_fd_ok;     // flock
    t.bsd[132] = sys_mkfifo;
    t.bsd[136] = sys_mkdir;
    t.bsd[137] = sys_rmdir;
    t.bsd[138] = sys_utimes;
    t.bsd[139] = sys_fd_ok;     // futimes
    t.bsd[191] = sys_pathconf;
    t.bsd[192] = sys_pathconf;  // fpathconf
    t.bsd[200] = sys_truncate;
    t.bsd[220] = sys_getattrlist;
    t.bsd[228] = sys_fgetattrlist;
    t.bsd[221] = sys_setattrlist;   // accepted (times, finder info): not stored
    t.bsd[344] = sys_getdirentries64;
    t.bsd[364] = sys_chown;     // lchown
    t.bsd[408] = sys_fd_ok;     // fsync_nocancel
    t.bsd[347] = sys_getfsstat64;
    // *_nocancel variants (xnu-1504 numbering)
    t.bsd[396] = sys_read;
    t.bsd[397] = sys_write;
    t.bsd[398] = sys_open;
    t.bsd[399] = sys_close;
    t.bsd[406] = sys_fcntl;
    t.bsd[414] = sys_pread;   // pread_nocancel
    t.bsd[415] = sys_pwrite;  // pwrite_nocancel
    t.bsd[411] = sys_readv;  // readv_nocancel
    t.bsd[412] = sys_writev; // writev_nocancel
}

}  // namespace kern
