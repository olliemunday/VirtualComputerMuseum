// fork + pipe + wait4 + posix_spawn + signals, against the real libSystem.
typedef int pid_t;
int printf(const char*, ...); int fork(void); int pipe(int*); int read(int, void*, unsigned long); int write(int, const void*, unsigned long);
int close(int); int getpid(void); int getppid(void); pid_t waitpid(pid_t, int*, int); void _exit(int); int kill(pid_t, int);
typedef void (*sig_t)(int); sig_t signal(int, sig_t); unsigned alarm(unsigned); int pause(void); int fflush(void*);
int posix_spawn(pid_t*, const char*, const void*, const void*, char* const*, char* const*);
static volatile int got;
static void on_sig(int s) { got = s; }
int main(int argc, char** argv) {
    int p[2];
    if (pipe(p) < 0) { printf("pipe failed\n"); return 1; }
    int parent = getpid();
    int c = fork();
    if (c == 0) {
        char msg[64];
        int n = 0; const char* s = "hello from child";
        while (s[n]) { msg[n] = s[n]; n++; }
        write(p[1], msg, n);
        printf("child: pid %d ppid %d (parent was %d)\n", getpid(), getppid(), parent);
        _exit(42);
    }
    close(p[1]);
    char buf[64] = {0};
    int n = read(p[0], buf, sizeof buf - 1);
    int st = 0;
    int w = waitpid(c, &st, 0);
    printf("parent: fork -> %d, read %d bytes \"%s\", waitpid -> %d status 0x%x (exit %d)\n", c, n, buf, w, st, (st >> 8) & 0xff);
    // posix_spawn of a rootfs tool.
    char* av[] = {"/sbin/fstyp", 0};
    char* ev[] = {0};
    pid_t sp = 0;
    int r = posix_spawn(&sp, "/sbin/fstyp", 0, 0, av, ev);
    w = waitpid(sp, &st, 0);
    printf("parent: posix_spawn(/sbin/fstyp) = %d pid %d, waitpid -> %d exit %d\n", r, sp, w, (st >> 8) & 0xff);
    // Signals: SIGALRM handler via alarm(), SIGUSR1 via kill(self).
    signal(14, on_sig);
    signal(30, on_sig);
    kill(getpid(), 30);
    printf("parent: after kill(self, SIGUSR1) handler saw %d\n", got);
    got = 0;
    alarm(1);
    while (!got) pause();
    printf("parent: SIGALRM handler saw %d\n", got);
    // Child killed by a signal.
    c = fork();
    if (c == 0) { for (;;) pause(); }
    kill(c, 15);
    w = waitpid(c, &st, 0);
    printf("parent: child %d killed, status 0x%x (signal %d)\n", w, st, st & 0x7f);
    return 0;
}
