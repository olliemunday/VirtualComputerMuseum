// POSIX named semaphores (sem_open/sem_wait/sem_post/sem_trywait/sem_close/sem_unlink), shared
// across fork, and O_CREAT|O_EXCL semantics.
typedef int sem_t; typedef void* pthread_t;
int printf(const char*, ...); unsigned alarm(unsigned); int usleep(unsigned); int fork(void); void _exit(int);
int waitpid(int, int*, int); int* __error(void);
sem_t* sem_open(const char*, int, ...); int sem_close(sem_t*); int sem_unlink(const char*);
int sem_wait(sem_t*); int sem_trywait(sem_t*); int sem_post(sem_t*);
int pthread_create(pthread_t*, void*, void* (*)(void*), void*); int pthread_join(pthread_t, void**);
#define O_CREAT 0x200
#define O_EXCL 0x800
#define SEM_FAILED ((sem_t*)-1)
static sem_t* s;
static void* poster(void* a) { usleep(100000); sem_post(s); return a; }
int main() {
    alarm(10);
    int fails = 0;
    sem_unlink("/psemtest");
    s = sem_open("/psemtest", O_CREAT | O_EXCL, 0644, 0);
    if (s == SEM_FAILED) { printf("sem_open create failed errno %d\n", *__error()); return 1; }
    if (sem_open("/psemtest", O_CREAT | O_EXCL, 0644, 0) != SEM_FAILED || *__error() != 17) { printf("O_EXCL: no EEXIST\n"); fails++; }
    if (sem_trywait(s) != -1 || *__error() != 35) { printf("trywait on 0: no EAGAIN\n"); fails++; }
    pthread_t t;
    pthread_create(&t, 0, poster, 0);
    if (sem_wait(s) != 0) { printf("sem_wait (thread post) failed\n"); fails++; }
    pthread_join(t, 0);
    int pid = fork();
    if (pid == 0) {
        sem_t* c = sem_open("/psemtest", 0);
        if (c == SEM_FAILED) _exit(3);
        usleep(100000);
        sem_post(c);
        sem_post(s);   // inherited descriptor
        _exit(0);
    }
    if (sem_wait(s) != 0 || sem_wait(s) != 0) { printf("sem_wait (child post) failed\n"); fails++; }
    int st = -1;
    waitpid(pid, &st, 0);
    if (st != 0) { printf("child status 0x%x\n", st); fails++; }
    if (sem_close(s) != 0) { printf("sem_close failed\n"); fails++; }
    if (sem_unlink("/psemtest") != 0) { printf("sem_unlink failed\n"); fails++; }
    if (sem_open("/psemtest", 0) != SEM_FAILED || *__error() != 2) { printf("open after unlink: no ENOENT\n"); fails++; }
    printf("psemtest: %s\n", fails ? "FAIL" : "PASS");
    return fails != 0;
}
