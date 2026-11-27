// Parallel guest-memory stress: threads hammer malloc/free/strdup (tiny + small magazines) and
// count under an OSSpinLock without atomics. On real (single-core) iOS 4 hardware this always
// passes; it catches lost mutual exclusion or missing ordering when guest threads run in
// parallel on the host (OSSpinLockUnlock is a plain store with no barrier in iOS 4 libSystem).
//   mallocstress [threads=8] [iterations=200000]
typedef unsigned long size_t;
typedef struct _opaque_pthread_t* pthread_t;
int printf(const char*, ...); int atoi(const char*);
void* malloc(size_t); void free(void*); void* realloc(void*, size_t); char* strdup(const char*);
int pthread_create(pthread_t*, const void*, void* (*)(void*), void*); int pthread_join(pthread_t, void**);
typedef int OSSpinLock; void OSSpinLockLock(volatile OSSpinLock*); void OSSpinLockUnlock(volatile OSSpinLock*);
int OSAtomicAdd32Barrier(int, volatile int*); void OSMemoryBarrier(void);
typedef struct { long sig; char opaque[40]; } pthread_mutex_t;
int pthread_mutex_init(pthread_mutex_t*, const void*); int pthread_mutex_lock(pthread_mutex_t*); int pthread_mutex_unlock(pthread_mutex_t*);

static int iters = 200000;
static volatile OSSpinLock lock;
static volatile unsigned counter, counter2;     // only touched under `lock`
static volatile int atomic_counter;
static volatile int bad;
static pthread_mutex_t mutex;
static volatile unsigned mcounter;              // only touched under `mutex`
// Message passing through OSMemoryBarrier: the writer stores a then b, the reader loads b then a.
static volatile int mp_a, mp_b, mp_done, mp_bad;
__attribute__((target("thumb"))) static void* mp_writer(void* x) {
    for (int i = 1; i <= iters * 4; i++) { mp_a = i; OSMemoryBarrier(); mp_b = i; }
    mp_done = 1;
    return x;
}
__attribute__((target("thumb"))) static void* mp_reader(void* x) {
    while (!mp_done) { int b = mp_b; OSMemoryBarrier(); int a = mp_a; if (a < b) mp_bad++; }
    return x;
}

static void* worker(void* arg) {
    unsigned seed = (unsigned)(size_t)arg * 2654435761u + 1;
    char* slot[64] = {0};
    for (int i = 0; i < iters; i++) {
        seed = seed * 1103515245u + 12345u;
        unsigned k = (seed >> 8) & 63, sz = 1 + ((seed >> 16) % 200);
        if (slot[k]) {
            // check the fill pattern of the block we own
            unsigned char tag = (unsigned char)(size_t)slot[k];
            if ((unsigned char)slot[k][0] != tag) bad++;
            free(slot[k]);
            slot[k] = 0;
        } else if (seed & 0x10000) {
            slot[k] = strdup("Message from mallocstress");
            slot[k][0] = (char)(unsigned char)(size_t)slot[k];
        } else {
            slot[k] = malloc(sz);
            for (unsigned j = 0; j < sz; j++) slot[k][j] = (char)(unsigned char)(size_t)slot[k];
        }
        OSSpinLockLock(&lock);
        unsigned c = counter;
        counter2 = counter2 + 1;
        counter = c + 1;
        OSSpinLockUnlock(&lock);
        OSAtomicAdd32Barrier(1, &atomic_counter);
        pthread_mutex_lock(&mutex);
        unsigned m = mcounter;
        mcounter = m + 1;
        pthread_mutex_unlock(&mutex);
    }
    for (int k = 0; k < 64; k++) free(slot[k]);
    return 0;
}

int main(int argc, char** argv) {
    int n = argc > 1 ? atoi(argv[1]) : 8;
    if (argc > 2) iters = atoi(argv[2]);
    if (n > 64) n = 64;
    pthread_t t[64], mw, mr;
    pthread_mutex_init(&mutex, 0);
    pthread_create(&mr, 0, mp_reader, 0);
    pthread_create(&mw, 0, mp_writer, 0);
    for (int i = 0; i < n; i++) pthread_create(&t[i], 0, worker, (void*)(size_t)(i + 1));
    for (int i = 0; i < n; i++) pthread_join(t[i], 0);
    pthread_join(mw, 0);
    pthread_join(mr, 0);
    unsigned want = (unsigned)n * (unsigned)iters;
    printf("mallocstress: %d threads x %d: spinlock counter %u/%u, counter2 %u, mutex %u, atomic %d, bad blocks %d, barrier mp violations %d -> %s\n",
           n, iters, counter, want, counter2, mcounter, atomic_counter, bad, mp_bad,
           (counter == want && counter2 == want && mcounter == want && (unsigned)atomic_counter == want && !bad && !mp_bad) ? "OK" : "FAIL");
    return 0;
}
