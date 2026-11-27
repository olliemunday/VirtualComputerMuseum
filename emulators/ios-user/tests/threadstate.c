// thread_get_state(ARM_THREAD_STATE) on another thread of the task (blocked in read()) must
// return its real registers: sp inside its pthread stack, pc and lr non-zero. Before, every
// field was zero (Preferences' stack scanner saw sp = 0). Also ARM_VFP_STATE count 65.
typedef unsigned mach_port_t; typedef int kern_return_t; typedef void* pthread_t;
int printf(const char*, ...); unsigned alarm(unsigned); int pipe(int*); long read(int, void*, unsigned long);
long write(int, const void*, unsigned long); int pthread_create(pthread_t*, void*, void* (*)(void*), void*);
int pthread_join(pthread_t, void**); mach_port_t pthread_mach_thread_np(pthread_t);
void* pthread_get_stackaddr_np(pthread_t); unsigned long pthread_get_stacksize_np(pthread_t); int usleep(unsigned);
kern_return_t thread_get_state(mach_port_t, int, unsigned*, unsigned*);
static int p[2];
static void* body(void* a) { char c; read(p[0], &c, 1); return a; }
int main() {
    alarm(10);
    pipe(p);
    pthread_t t;
    pthread_create(&t, 0, body, (void*)7);
    usleep(200000);   // let it block in read
    unsigned st[17] = {0}, cnt = 17, vfp[65], vcnt = 65;
    kern_return_t kr = thread_get_state(pthread_mach_thread_np(t), 1, st, &cnt);
    kern_return_t kv = thread_get_state(pthread_mach_thread_np(t), 2, vfp, &vcnt);
    unsigned hi = (unsigned)pthread_get_stackaddr_np(t), lo = hi - (unsigned)pthread_get_stacksize_np(t);
    printf("kr %d count %u sp 0x%x (stack 0x%x-0x%x) lr 0x%x pc 0x%x cpsr 0x%x; vfp kr %d count %u\n", kr, cnt, st[13], lo, hi, st[14], st[15], st[16], kv, vcnt);
    int ok = kr == 0 && cnt == 17 && st[13] > lo && st[13] <= hi && st[14] && st[15] && kv == 0 && vcnt == 65;
    write(p[1], "x", 1);
    void* r;
    pthread_join(t, &r);
    printf("%s\n", ok ? "threadstate: PASS" : "threadstate: FAIL");
    return ok ? 0 : 1;
}
