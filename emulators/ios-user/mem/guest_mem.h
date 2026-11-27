// Guest address space: one 4 GB host reservation, guest 4K pages tracked in software.
// Host pages are 16K on Apple Silicon, so host protection is only "mapped (RW) or not";
// the real guest protection lives in prot_[] (used for find_free / logging, not enforced).
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <mutex>
#include <string>
#include <vector>

namespace mem {

constexpr uint32_t kPageSize = 0x1000;       // guest page
constexpr uint32_t kPageMask = kPageSize - 1;

enum Prot : uint8_t { R = 1, W = 2, X = 4, Mapped = 0x80 };

class GuestMem {
public:
    GuestMem();
    ~GuestMem();

    uint8_t* base() const { return base_; }
    uint8_t* ptr(uint32_t a) const { return base_ + a; }

    bool map(uint32_t addr, uint32_t len, uint8_t prot);  // zero-filled
    void unmap(uint32_t addr, uint32_t len);
    void protect(uint32_t addr, uint32_t len, uint8_t prot);

    // Copy-on-write copy of [addr, addr+len) from another address space (host mach_vm_remap with
    // copy semantics for whole host pages, memcpy for partial ones). Page table entries are copied.
    void cow_copy_from(const GuestMem& src, uint32_t addr, uint32_t len);
    // fork: COW copy of the whole space; MAP_SHARED regions stay shared with the parent.
    void fork_from(const GuestMem& parent);
    // Unmap everything (exec).
    void clear();

    // MAP_SHARED: host-shared pages at a host-page-aligned guest address. Returns false if
    // addr/len/off are not host-page aligned (the caller falls back to a private copy).
    bool map_shared_file(uint32_t addr, uint32_t len, uint8_t prot, int hostfd, int64_t off);
    bool map_shared_anon(uint32_t addr, uint32_t len, uint8_t prot);
    // Expose existing host memory (e.g. an IOSurface backing store) to this guest, shared, not
    // copied: writes on either side are seen by the other, and fork children share it too.
    // host_ptr and the mapping are host-page (16K) aligned; size is rounded up. Returns the
    // guest address, or 0 on failure. Map the same host_ptr into several tasks to share it
    // across tasks. unmap_shared drops the guest view (the host memory stays with its owner).
    uint32_t map_shared(void* host_ptr, uint32_t size, uint8_t prot, uint32_t from = 0x10000000);
    void unmap_shared(uint32_t addr, uint32_t size);
    uint32_t host_page() const { return (uint32_t)host_page_; }
    // Free range aligned to the host page (for MAP_SHARED placement).
    uint32_t find_free_aligned(uint32_t len, uint32_t from) const;
    bool is_mapped(uint32_t addr) const { return prot_[addr >> 12] & Mapped; }
    bool range_free(uint32_t addr, uint32_t len) const;
    // First fit at or above `from`, page aligned. Returns 0 on failure.
    uint32_t find_free(uint32_t len, uint32_t from = 0x00100000) const;

    // Checked helpers (return false / 0 on unmapped).
    bool read(uint32_t a, void* dst, size_t n) const;
    bool write(uint32_t a, const void* src, size_t n);
    uint32_t r32(uint32_t a) const { uint32_t v = 0; read(a, &v, 4); return v; }
    void w32(uint32_t a, uint32_t v) { write(a, &v, 4); }
    std::string read_cstr(uint32_t a, size_t max = 4096) const;

    // Guards the page table (map/unmap/protect/find_free). Recursive so callers can hold it
    // across find_free + map. Reads/writes of guest data are not locked (guest threads race
    // like real threads would).
    mutable std::recursive_mutex mu;

    // Debug: the last 128 unmaps (address, length, tag), so a guest fault on unmapped memory can
    // name who unmapped it. tag_hook (set by the kernel) returns the caller's tag
    // (guest tid << 32 | syscall/trap in progress). print_unmaps lists the records that cover
    // any of `addrs` (all records when none match and `all` is set).
    static std::function<uint64_t()> tag_hook;
    void print_unmaps(FILE* f, const uint32_t* addrs, int n) const;

    // Stats (IOSUSER_STATS, read without the lock): the per-page Mapped|prot table.
    const std::vector<uint8_t>& prot_table() const { return prot_; }

private:
    struct UnmapRec { uint32_t addr, len; uint64_t tag; };
    UnmapRec unmaps_[128] = {};
    uint32_t unmap_n_ = 0;   // under mu
    void host_sync(uint32_t addr, uint32_t len);
    void unshare(uint32_t addr, uint32_t len);
    struct Shared { uint32_t addr, len; };
    std::vector<Shared> shared_;
    uint8_t* base_ = nullptr;
    std::vector<uint8_t> prot_;  // per guest page
    size_t host_page_ = 0x4000;
};

}  // namespace mem
