// libdispatch: work items on the global queues run on kernel workqueue threads.
typedef void* dispatch_queue_t; typedef void* dispatch_semaphore_t; typedef unsigned long long dispatch_time_t;
int printf(const char*, ...); dispatch_queue_t dispatch_get_global_queue(long, unsigned long);
void dispatch_async_f(dispatch_queue_t, void*, void (*)(void*)); dispatch_semaphore_t dispatch_semaphore_create(long);
long dispatch_semaphore_wait(dispatch_semaphore_t, dispatch_time_t); long dispatch_semaphore_signal(dispatch_semaphore_t);
void* pthread_self(void); unsigned pthread_mach_thread_np(void*);
static dispatch_semaphore_t done;
static void work(void* ctx) {
    printf("work item %d running on thread port 0x%x (pthread %p)\n", (int)(long)ctx, pthread_mach_thread_np(pthread_self()), pthread_self());
    dispatch_semaphore_signal(done);
}
int main() {
    done = dispatch_semaphore_create(0);
    printf("main thread port 0x%x\n", pthread_mach_thread_np(pthread_self()));
    for (long i = 0; i < 4; i++) dispatch_async_f(dispatch_get_global_queue(i == 3 ? 2 : 0, 0), (void*)i, work);
    for (int i = 0; i < 4; i++) dispatch_semaphore_wait(done, ~0ull);
    printf("all 4 work items done\n");
    return 0;
}
