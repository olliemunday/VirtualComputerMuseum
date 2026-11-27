// kevent with nevents = 1 must not lose EV_DISPATCH / EV_CLEAR fd events. libdispatch's manager
// thread waits this way; when the kernel fetched more host events than fit and dropped the rest,
// a dropped EV_DISPATCH read knote stayed disabled forever (lockdownd never read a request, the
// "black boot" stall). Two readable socketpairs, both EV_DISPATCH: both idents must come back.
typedef unsigned uintptr_t;
struct kevent { uintptr_t ident; short filter; unsigned short flags; unsigned fflags; long data; void* udata; };
struct timespec { long tv_sec; long tv_nsec; };
int printf(const char*, ...); unsigned alarm(unsigned);
int kqueue(void); int kevent(int, const struct kevent*, int, struct kevent*, int, const struct timespec*);
int socketpair(int, int, int, int*); long write(int, const void*, unsigned long);
#define EVFILT_READ (-1)
#define EVFILT_USER (-10)
#define EV_ADD 0x1
#define EV_ENABLE 0x4
#define EV_CLEAR 0x20
#define EV_DISPATCH 0x80
#define NOTE_TRIGGER 0x01000000
int main() {
    alarm(10);
    int kq = kqueue();
    int a[2], b[2];
    socketpair(1, 1, 0, a);
    socketpair(1, 1, 0, b);
    struct kevent ch[3] = {
        {a[0], EVFILT_READ, EV_ADD | EV_DISPATCH, 0, 0, (void*)0xa},
        {b[0], EVFILT_READ, EV_ADD | EV_DISPATCH, 0, 0, (void*)0xb},
        {7, EVFILT_USER, EV_ADD | EV_CLEAR, 0, 0, (void*)0xc},
    };
    kevent(kq, ch, 3, 0, 0, 0);
    write(a[1], "x", 1);
    write(b[1], "y", 1);
    struct kevent trig = {7, EVFILT_USER, 0, NOTE_TRIGGER, 0, (void*)0xc};   // a change sets udata too
    kevent(kq, &trig, 1, 0, 0, 0);
    struct timespec ts = {1, 0};
    int got = 0, fails = 0;
    for (int i = 0; i < 3; i++) {
        struct kevent ev;
        int n = kevent(kq, 0, 0, &ev, 1, &ts);
        if (n != 1) { printf("kevent %d: n = %d (event lost)\n", i, n); fails++; continue; }
        printf("kevent %d: udata 0x%x filter %d\n", i, (unsigned)ev.udata, ev.filter);
        got |= 1 << ((unsigned)ev.udata - 0xa);
    }
    if (got == 7 && !fails) { printf("kqdispatch: all 3 events delivered\n"); return 0; }
    printf("kqdispatch: FAIL (mask 0x%x)\n", got);
    return 1;
}
