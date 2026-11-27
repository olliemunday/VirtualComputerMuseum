// CFMachPort create/invalidate/release cycles (CoreFoundation via dlopen). Each CFMachPort with a
// send right owns a libdispatch MACH_SEND/DEAD source; invalidation cancels it and waits on a
// worker for the cancel handler. Hung in lockdownd/CommCenter before the workqueue/IPC fixes.
typedef unsigned mach_port_t;
extern mach_port_t mach_task_self_;
int printf(const char*, ...); unsigned alarm(unsigned);
void* dlopen(const char*, int); void* dlsym(void*, const char*);
int mach_port_allocate(mach_port_t, int, mach_port_t*); int mach_port_insert_right(mach_port_t, mach_port_t, mach_port_t, int);
int mach_port_mod_refs(mach_port_t, mach_port_t, int, int); int mach_port_destroy(mach_port_t, mach_port_t);
int main() {
    void* cf = dlopen("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation", 1);
    if (!cf) { printf("no CoreFoundation\n"); return 1; }
    void* (*create)(void*, mach_port_t, void*, void*, unsigned char*) = dlsym(cf, "CFMachPortCreateWithPort");
    void (*invalidate)(void*) = dlsym(cf, "CFMachPortInvalidate");
    void (*release)(const void*) = dlsym(cf, "CFRelease");
    struct { long v; void* info; void* r; void* rel; void* d; } ctx = {0, 0, 0, 0, 0};
    alarm(20);
    for (int i = 0; i < 12; i++) {
        mach_port_t p;
        mach_port_allocate(mach_task_self_, 1 /* RECEIVE */, &p);
        mach_port_insert_right(mach_task_self_, p, p, 20 /* MAKE_SEND */);
        unsigned char sh = 0;
        void* mp = create(0, p, 0, &ctx, &sh);
        // CTServerConnection order: destroy the name first, then invalidate/release.
        if (i % 3 == 2) mach_port_destroy(mach_task_self_, p);
        if (i & 1) invalidate(mp);
        release(mp);
        if (i % 3 != 2) mach_port_mod_refs(mach_task_self_, p, 1 /* RECEIVE */, -1);
        printf("cycle %d ok\n", i);
    }
    printf("cfmachport: all cycles done\n");
    return 0;
}
