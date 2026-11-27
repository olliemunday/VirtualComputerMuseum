// Guest path -> host path: writable overlay dir first, then the read-only rootfs.
// Symlinks are resolved component by component inside the guest root (overlay over rootfs),
// so an absolute link target never escapes to the host filesystem and /var/x and
// /private/var/x land on the same overlay file.
#pragma once
#include <string>

namespace kern {

// Sizes of the fake disk0s1 (rootfs: the profile's volume size, e.g. 8C148 = 108037 blocks of
// 8 KB) and disk0s2.
unsigned long long root_disk_bytes();
constexpr unsigned long long kDataDiskBytes = 14ull << 30;

class Vfs {
public:
    std::string root;      // mounted rootfs (read-only)
    std::string overlay;   // writable dir (optional)
    mutable unsigned root_dev = 0, data_dev = 0;   // host st_dev of the rootfs mount and the overlay (lazy)

    // Lexical normalisation against `cwd` (no symlinks).
    std::string normalize(const std::string& guest, const std::string& cwd = "/") const;
    // Guest path with every symlink resolved (the last one only if follow_last).
    std::string canonical(const std::string& guest, const std::string& cwd = "/", bool follow_last = true) const;
    // Host path for reading (overlay wins if the file exists there).
    std::string resolve(const std::string& guest, const std::string& cwd = "/", bool follow_last = true,
                        std::string* canon = nullptr) const;
    // Host path for creating/writing (always in the overlay; parent dirs created).
    std::string resolve_write(const std::string& guest, const std::string& cwd = "/", bool follow_last = true) const;
    // Host path -> guest path (F_GETPATH), "" if outside root/overlay.
    std::string to_guest(const std::string& host) const;
    // Fake disk nodes /dev/disk0s1 (root) and /dev/disk0s2 (data), plus their /dev/rdisk* raw
    // twins: small host files in the overlay's /dev holding an HFS+ volume header (written at
    // startup, kern/seed.cpp), shown to the guest as block / char devices so the boot-time
    // `fsck -q` finds clean volumes. Returns the partition (1, 2) | 0x10 for raw, or 0.
    static int disk_dev(const std::string& canonical_path);
    // st_dev the guest sees: one id per fake mount (the data partition = /private/var, the
    // rootfs = everything else), whichever host volume (overlay or rootfs image) holds the file.
    // XNU code compares st_dev of a dir and its entries (launchctl's empty_dir) to find mounts.
    unsigned guest_dev(const std::string& canonical_path) const;
};

}  // namespace kern
