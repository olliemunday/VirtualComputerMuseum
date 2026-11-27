#include "kern/host_vm.h"

#include <mach/mach.h>
#include <mach/mach_vm.h>
#include <cstdio>

namespace kern {

void* host_alias(void* src, size_t len) {
    mach_vm_address_t d = 0;
    vm_prot_t cur, max;
    kern_return_t kr = mach_vm_remap(mach_task_self(), &d, len, 0, VM_FLAGS_ANYWHERE, mach_task_self(),
                                     (mach_vm_address_t)src, FALSE, &cur, &max, VM_INHERIT_NONE);
    if (kr != KERN_SUCCESS) {
        fprintf(stderr, "[mem] host_alias(%p, 0x%zx) failed: %d\n", src, len, kr);
        return nullptr;
    }
    return (void*)d;
}

void* host_alloc(size_t len) {
    mach_vm_address_t d = 0;
    return mach_vm_allocate(mach_task_self(), &d, len, VM_FLAGS_ANYWHERE) == KERN_SUCCESS ? (void*)d : nullptr;
}

void host_unalias(void* p, size_t len) {
    if (p) mach_vm_deallocate(mach_task_self(), (mach_vm_address_t)p, len);
}

}  // namespace kern
