// Extended attributes on an overlay file: set / get / list / remove, and no host attributes
// (or the host-side "ios-user." prefix) visible in the guest.
int printf(const char*, ...); unsigned alarm(unsigned); int open(const char*, int, ...); int close(int);
int unlink(const char*); int strcmp(const char*, const char*); int* __error(void); unsigned long strlen(const char*);
long getxattr(const char*, const char*, void*, unsigned long, unsigned, int);
int setxattr(const char*, const char*, const void*, unsigned long, unsigned, int);
long listxattr(const char*, char*, unsigned long, int); int removexattr(const char*, const char*, int);
int main() {
    alarm(10);
    const char* f = "/private/var/tmp/xattrtest.file";
    int fails = 0;
    close(open(f, 0x201 /* O_WRONLY|O_CREAT */, 0644));
    if (setxattr(f, "com.apple.test", "hello", 5, 0, 0) != 0) { printf("setxattr errno %d\n", *__error()); fails++; }
    char v[16] = {0};
    long n = getxattr(f, "com.apple.test", v, sizeof v, 0, 0);
    if (n != 5 || strcmp(v, "hello")) { printf("getxattr %ld '%s'\n", n, v); fails++; }
    char names[256] = {0};
    n = listxattr(f, names, sizeof names, 0);
    int seen = 0;
    for (long i = 0; i < n; i += strlen(names + i) + 1) {
        printf("  attr %s\n", names + i);
        if (!strcmp(names + i, "com.apple.test")) seen = 1; else fails++;
    }
    if (!seen) { printf("listxattr missing com.apple.test (n %ld)\n", n); fails++; }
    if (removexattr(f, "com.apple.test", 0) != 0) { printf("removexattr errno %d\n", *__error()); fails++; }
    if (getxattr(f, "com.apple.test", v, sizeof v, 0, 0) != -1 || *__error() != 93) { printf("after remove: no ENOATTR (%d)\n", *__error()); fails++; }
    unlink(f);
    printf("xattrtest: %s\n", fails ? "FAIL" : "PASS");
    return fails != 0;
}
