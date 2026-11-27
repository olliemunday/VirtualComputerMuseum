#include "profile/profile.h"
#include "kern/vfs.h"

#include <sys/stat.h>
#include <unistd.h>

#include <vector>

namespace kern {

unsigned long long root_disk_bytes() { return profile::current().root_disk_bytes; }


static std::vector<std::string> split(const std::string& in) {
    std::vector<std::string> parts;
    size_t i = 0;
    while (i <= in.size()) {
        size_t j = in.find('/', i);
        if (j == std::string::npos) j = in.size();
        std::string p = in.substr(i, j - i);
        if (!p.empty() && p != ".") parts.push_back(p);
        i = j + 1;
    }
    return parts;
}

std::string Vfs::normalize(const std::string& g, const std::string& cwd) const {
    std::string in = (!g.empty() && g[0] == '/') ? g : (cwd + "/" + g);
    std::vector<std::string> parts;
    for (auto& p : split(in)) {
        if (p == "..") { if (!parts.empty()) parts.pop_back(); }
        else parts.push_back(p);
    }
    std::string out;
    for (auto& p : parts) out += "/" + p;
    return out.empty() ? "/" : out;
}

// Host device nodes the guest may open; every other /dev path resolves into the rootfs
// (where it does not exist), so e.g. /dev/dtracehelper never reaches the host.
static bool host_dev(const std::string& n) {
    return n == "/dev/null" || n == "/dev/zero" || n == "/dev/urandom" || n == "/dev/random" || n == "/dev/tty" ||
           n == "/dev/console";
}
// /dev/console goes to the host's stderr (the host console device is not ours to open).
static std::string host_dev_path(const std::string& n) { return n == "/dev/console" ? "/dev/stderr" : n; }

std::string Vfs::canonical(const std::string& g, const std::string& cwd, bool follow_last) const {
    std::string in = (!g.empty() && g[0] == '/') ? g : (cwd + "/" + g);
    if (g.size() > 1 && g.back() == '/') follow_last = true;   // "link/" names the target (POSIX), e.g. lstat("/tmp/")
    std::vector<std::string> todo = split(in);
    std::vector<std::string> done;
    int links = 0;
    for (size_t i = 0; i < todo.size(); i++) {
        const std::string& p = todo[i];
        if (p == "..") { if (!done.empty()) done.pop_back(); continue; }
        done.push_back(p);
        bool last = i + 1 == todo.size();
        if (last && !follow_last) break;
        std::string cur;
        for (auto& d : done) cur += "/" + d;
        if (host_dev(cur)) continue;
        // An overlay symlink wins (the guest replaced a rootfs link, e.g. the time zone link);
        // an overlay file stops the walk; a rootfs symlink (/var, /etc, /tmp) wins over an
        // overlay directory of the same name.
        std::string host;
        struct stat st;
        if (!overlay.empty() && lstat((overlay + cur).c_str(), &st) == 0) {
            if (S_ISLNK(st.st_mode)) host = overlay + cur;
            else if (!S_ISDIR(st.st_mode)) continue;
        }
        if (host.empty()) {
            if (lstat((root + cur).c_str(), &st) == 0 && S_ISLNK(st.st_mode)) host = root + cur;
            else continue;
        }
        if (++links > 32) break;
        char buf[1024];
        ssize_t n = readlink(host.c_str(), buf, sizeof buf - 1);
        if (n <= 0) continue;
        buf[n] = 0;
        std::string target = buf;
        done.pop_back();
        std::vector<std::string> rest(todo.begin() + i + 1, todo.end());
        std::vector<std::string> t = split(target);
        if (!target.empty() && target[0] == '/') done.clear();
        t.insert(t.end(), rest.begin(), rest.end());
        // Restart the walk over the link target plus the remaining components.
        std::vector<std::string> nt;
        for (auto& d : done) nt.push_back(d);
        done.clear();
        nt.insert(nt.end(), t.begin(), t.end());
        todo = nt;
        i = (size_t)-1;
    }
    std::string out;
    for (auto& d : done) out += "/" + d;
    return out.empty() ? "/" : out;
}

int Vfs::disk_dev(const std::string& n) {
    if (n.rfind("/dev/", 0) != 0) return 0;
    if (n == "/dev/disk0s1") return 1;
    if (n == "/dev/disk0s2") return 2;
    if (n == "/dev/rdisk0s1") return 0x11;
    if (n == "/dev/rdisk0s2") return 0x12;
    return 0;
}

unsigned Vfs::guest_dev(const std::string& n) const {
    bool data = n == "/private/var" || n.rfind("/private/var/", 0) == 0 || n == "/var" || n.rfind("/var/", 0) == 0;
    struct stat st;
    if (data) {
        if (!data_dev) data_dev = stat(overlay.empty() ? "/" : overlay.c_str(), &st) == 0 ? (unsigned)st.st_dev : 2;
        return data_dev;
    }
    if (!root_dev) root_dev = stat(root.c_str(), &st) == 0 ? (unsigned)st.st_dev : 1;
    return root_dev;
}

std::string Vfs::resolve(const std::string& g, const std::string& cwd, bool follow_last, std::string* canon) const {
    std::string n = canonical(g, cwd, follow_last);
    if (canon) *canon = n;
    if (host_dev(n)) return host_dev_path(n);
    if (disk_dev(n) && !overlay.empty()) return overlay + n;
    if (!overlay.empty()) {
        std::string o = overlay + n;
        struct stat st;
        if (lstat(o.c_str(), &st) == 0) return o;
    }
    return root + n;
}

std::string Vfs::resolve_write(const std::string& g, const std::string& cwd, bool follow_last) const {
    std::string n = canonical(g, cwd, follow_last);
    if (host_dev(n)) return host_dev_path(n);
    if (disk_dev(n) && !overlay.empty()) return overlay + n;
    if (n.rfind("/dev/", 0) == 0) return root + n;
    if (overlay.empty()) return root + n;  // will fail: rootfs is read-only
    std::string o = overlay + n;
    // mkdir -p parent
    for (size_t i = overlay.size() + 1; i < o.size(); i++)
        if (o[i] == '/') mkdir(o.substr(0, i).c_str(), 0755);
    return o;
}

std::string Vfs::to_guest(const std::string& s) const {
    if (!overlay.empty() && s.rfind(overlay, 0) == 0) return s.size() == overlay.size() ? "/" : s.substr(overlay.size());
    if (s.rfind(root, 0) == 0) return s.size() == root.size() ? "/" : s.substr(root.size());
    return s;
}

}  // namespace kern
