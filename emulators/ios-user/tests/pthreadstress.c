// Many short-lived pthreads: joined, detached, and pthread_exit'ed, created while others exit.
// Exercises bsdthread_create / bsdthread_terminate (stack + pthread struct freed while the next
// thread is mapped). A use-after-unmap shows as a guest fault (the swp fault in _spin_lock from
// __pthread_exit seen once in SpringBoard).
typedef void* pthread_t; typedef struct { long sig; char opaque[36]; } pthread_attr_t;
int printf(const char*, ...); unsigned alarm(unsigned); int usleep(unsigned);
int pthread_create(pthread_t*, const pthread_attr_t*, void* (*)(void*), void*); int pthread_join(pthread_t, void**);
int pthread_detach(pthread_t); void pthread_exit(void*); int pthread_attr_init(pthread_attr_t*);
int pthread_attr_setdetachstate(pthread_attr_t*, int); int sched_yield(void);
int OSAtomicAdd32Barrier(int, volatile int*);
static volatile int done;
static void* quick(void* a) { OSAtomicAdd32Barrier(1, &done); return a; }
static void* viaexit(void* a) { OSAtomicAdd32Barrier(1, &done); sched_yield(); pthread_exit(a); return 0; }
int main() {
    alarm(100);
    pthread_attr_t det;
    pthread_attr_init(&det);
    pthread_attr_setdetachstate(&det, 2 /* PTHREAD_CREATE_DETACHED */);
    int made = 0;
    for (int round = 0; round < 300; round++) {
        pthread_t j[4];
        for (int i = 0; i < 4; i++) { pthread_create(&j[i], 0, (i & 1) ? viaexit : quick, (void*)i); made++; }
        for (int i = 0; i < 3; i++) { pthread_t d; pthread_create(&d, &det, (i & 1) ? viaexit : quick, 0); made++; }
        pthread_t d2; pthread_create(&d2, 0, quick, 0); pthread_detach(d2); made++;
        for (int i = 0; i < 4; i++) { void* r; pthread_join(j[i], &r); if ((int)r != i) printf("bad join value\n"); }
    }
    for (int w = 0; w < 200 && done < made; w++) usleep(10000);
    printf("pthreadstress: %d threads created, %d ran: %s\n", made, done, done == made ? "PASS" : "FAIL");
    return done == made ? 0 : 1;
}
