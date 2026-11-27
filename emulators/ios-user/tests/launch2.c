// launch2 <daemon...> -- <client...>: spawn a daemon, give it a second, run the client to
// completion, then stop the daemon. Lets two rootfs programs talk inside one ios-user.
typedef int pid_t;
int printf(const char*, ...); int posix_spawn(pid_t*, const char*, const void*, const void*, char* const*, char* const*);
pid_t waitpid(pid_t, int*, int); int kill(pid_t, int); int usleep(unsigned); int strcmp(const char*, const char*);

int main(int argc, char** argv, char** environ) {
    int sep = 1;
    while (sep < argc && strcmp(argv[sep], "--")) sep++;
    if (sep >= argc - 1 || sep == 1) { printf("usage: launch2 daemon... -- client...\n"); return 2; }
    argv[sep] = 0;
    pid_t d = 0, c = 0;
    int st = 0;
    int r = posix_spawn(&d, argv[1], 0, 0, argv + 1, environ);
    printf("launch2: daemon %s pid %d (%d)\n", argv[1], d, r);
    usleep(1000000);
    r = posix_spawn(&c, argv[sep + 1], 0, 0, argv + sep + 1, environ);
    printf("launch2: client %s pid %d (%d)\n", argv[sep + 1], c, r);
    waitpid(c, &st, 0);
    printf("launch2: client exited 0x%x\n", st);
    kill(d, 15);
    waitpid(d, 0, 0);
    return (st >> 8) & 0xff;
}
