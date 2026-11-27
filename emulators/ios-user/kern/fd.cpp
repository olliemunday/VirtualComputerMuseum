// Per-task fd tables over shared host file descriptions.
#include <dirent.h>
#include <unistd.h>

#include "kern/kernel.h"

namespace kern {

HostFile::~HostFile() {
    if (dir) closedir((DIR*)dir);
    if (kqueue) kqueue_closed(fd);
    if (fd >= 0 && !keep) ::close(fd);
}

int FdTable::install(FileRef f, int min, bool cloexec) {
    std::lock_guard<std::mutex> g(mu);
    for (int i = min;; i++) {
        if (i >= (int)v.size()) v.resize(i + 1);
        if (!v[i].f) { v[i] = Ent{std::move(f), cloexec}; return i; }
    }
}

bool FdTable::install_at(int fd, FileRef f, bool cloexec) {
    if (fd < 0 || fd > 10240) return false;
    FileRef old;
    {
        std::lock_guard<std::mutex> g(mu);
        if (fd >= (int)v.size()) v.resize(fd + 1);
        old = std::move(v[fd].f);
        v[fd] = Ent{std::move(f), cloexec};
    }
    // dup2 over an open fd closes it: drop its knotes (while `old` still holds the host fd open).
    if (old && !old->kqueue) kq_fd_closed(this, fd, old->fd);
    return true;
}

FileRef FdTable::get(int fd) {
    std::lock_guard<std::mutex> g(mu);
    if (fd < 0 || fd >= (int)v.size()) return nullptr;
    return v[fd].f;
}

bool FdTable::close(int fd) {
    FileRef old;
    {
        std::lock_guard<std::mutex> g(mu);
        if (fd < 0 || fd >= (int)v.size() || !v[fd].f) return false;
        old = std::move(v[fd].f);
        v[fd].cloexec = false;
    }
    // Like XNU knote_fdclose: closing a guest fd removes the knotes registered on it, even when the
    // host file stays open through another reference (a forked child, SCM_RIGHTS). Done before
    // `old` can close the host fd, so the number cannot be reused under us.
    if (!old->kqueue) kq_fd_closed(this, fd, old->fd);
    return true;
}

int FdTable::find_host(int hostfd) {
    std::lock_guard<std::mutex> g(mu);
    for (size_t i = 0; i < v.size(); i++)
        if (v[i].f && v[i].f->fd == hostfd) return (int)i;
    return -1;
}

void FdTable::copy_from(FdTable& o, bool fork) {
    std::vector<Ent> old;
    if (&o != this) {
        std::lock_guard<std::mutex> g(o.mu);
        std::lock_guard<std::mutex> g2(mu);
        old = std::move(v);
        v = o.v;
    }
    std::lock_guard<std::mutex> g3(mu);
    for (auto& e : v) {
        if (!e.f) continue;
        if ((fork && e.f->kqueue) || (!fork && (e.cloexec || e.f->kqueue))) e = Ent{};
    }
}

}  // namespace kern
