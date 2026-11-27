// Networking smoke test (net/): interface list, routing socket, reachability, TCP to a literal
// address, DNS. Usage: nettest [host] (DNS needs a booted system: mDNSResponder + configd).
typedef unsigned size_t; typedef unsigned uint32_t; typedef unsigned short uint16_t; typedef unsigned char uint8_t;
int printf(const char*, ...); int fflush(void*); unsigned alarm(unsigned); int strcmp(const char*, const char*); size_t strlen(const char*);
void* memset(void*, int, size_t); void* memcpy(void*, const void*, size_t);
int socket(int, int, int); int connect(int, const void*, unsigned); long send(int, const void*, size_t, int);
long recv(int, void*, size_t, int); long write(int, const void*, size_t); long read(int, void*, size_t); int close(int);
int getpid(void); unsigned if_nametoindex(const char*); int getsockname(int, void*, unsigned*); int ioctl(int, unsigned long, ...);
void* dlopen(const char*, int); void* dlsym(void*, const char*);
struct sockaddr { uint8_t len, family; char data[14]; };
struct sockaddr_in { uint8_t len, family; uint16_t port; uint32_t addr; char zero[8]; };
struct ifaddrs { struct ifaddrs* next; char* name; unsigned flags; struct sockaddr* addr; struct sockaddr* mask; struct sockaddr* dst; void* data; };
int getifaddrs(struct ifaddrs**); void freeifaddrs(struct ifaddrs*);
struct addrinfo { int flags, family, socktype, protocol; unsigned addrlen; char* canonname; struct sockaddr* addr; struct addrinfo* next; };
int getaddrinfo(const char*, const char*, const struct addrinfo*, struct addrinfo**); void freeaddrinfo(struct addrinfo*);
static uint32_t ip4(int a, int b, int c, int d) { return (uint32_t)a | b << 8 | c << 16 | (uint32_t)d << 24; }
static void pr4(const char* t, uint32_t a) { printf("%s%u.%u.%u.%u", t, a & 255, (a >> 8) & 255, (a >> 16) & 255, a >> 24); }
static int http(uint32_t addr, const char* host) {
    int s = socket(2, 1, 0);
    struct sockaddr_in sa = {16, 2, 0x5000 /* 80 */, addr};
    if (connect(s, &sa, 16) < 0) { printf("  connect failed\n"); close(s); return 1; }
    struct sockaddr_in me; unsigned ml = 16;
    getsockname(s, &me, &ml); pr4("  connected, local ", me.addr); printf("\n");
    char req[256] = "GET / HTTP/1.0\r\nHost: ";
    size_t n = strlen(req); memcpy(req + n, host, strlen(host)); n += strlen(host); memcpy(req + n, "\r\n\r\n", 5); n += 4;
    send(s, req, n, 0);
    char buf[128]; long r = recv(s, buf, 127, 0);
    if (r <= 0) { printf("  no reply\n"); close(s); return 1; }
    buf[r] = 0; for (long i = 0; i < r; i++) if (buf[i] == '\r' || buf[i] == '\n') { buf[i] = 0; break; }
    printf("  reply: %s\n", buf);
    close(s);
    return 0;
}
int main(int argc, char** argv) {
    alarm(30);
    struct ifaddrs* ifa;
    if (getifaddrs(&ifa) == 0) {
        for (struct ifaddrs* i = ifa; i; i = i->next) {
            printf("if %s flags 0x%x family %d", i->name, i->flags, i->addr ? i->addr->family : -1);
            if (i->addr && i->addr->family == 2) pr4(" addr ", ((struct sockaddr_in*)i->addr)->addr);
            printf("\n");
        }
        freeifaddrs(ifa);
    } else printf("getifaddrs failed\n");
    printf("if_nametoindex(en0) = %u\n", if_nametoindex("en0"));
    // SIOCGIFFLAGS en0
    { int s = socket(2, 2, 0); char ifr[32] = "en0"; int r = ioctl(s, 0xc0206911, ifr); printf("SIOCGIFFLAGS en0 -> %d flags 0x%x\n", r, *(unsigned short*)(ifr + 16)); close(s); }
    // RTM_GET 1.1.1.1
    {
        int s = socket(17, 3, 0);
        uint8_t m[92 + 16 + 20]; memset(m, 0, sizeof m);
        *(uint16_t*)m = sizeof m; m[2] = 5; m[3] = 4; *(int*)(m + 12) = 1 | 0x10; *(int*)(m + 16) = getpid(); *(int*)(m + 20) = 7;
        struct sockaddr_in d = {16, 2, 0, ip4(1, 1, 1, 1)}; memcpy(m + 92, &d, 16); m[108] = 20; m[109] = 18;
        write(s, m, sizeof m);
        uint8_t r[512]; long n = read(s, r, sizeof r);
        printf("RTM_GET 1.1.1.1 -> %ld bytes, type %u index %u errno %d seq %d addrs 0x%x", n, r[3], *(uint16_t*)(r + 4), *(int*)(r + 24), *(int*)(r + 20), *(int*)(r + 12));
        if (n > 92 + 32) pr4(" gw ", ((struct sockaddr_in*)(r + 108))->addr);
        printf("\n");
        close(s);
    }
    // SCNetworkReachability by address (in-process route lookup)
    void* sc = dlopen("/System/Library/Frameworks/SystemConfiguration.framework/SystemConfiguration", 1);
    if (sc) {
        void* (*create)(void*, const void*) = dlsym(sc, "SCNetworkReachabilityCreateWithAddress");
        int (*flags)(void*, unsigned*) = dlsym(sc, "SCNetworkReachabilityGetFlags");
        struct sockaddr_in d = {16, 2, 0, ip4(1, 1, 1, 1)};
        void* r = create(0, &d); unsigned f = 0;
        int ok = flags(r, &f);
        printf("reachability(1.1.1.1) ok %d flags 0x%x (%s%s)\n", ok, f, (f & 2) ? "reachable" : "not reachable", (f & 0x40000) ? ", WWAN" : "");
    }
    // configd's view (SCDynamicStore), printed with CFShow (stderr)
    void* cf = dlopen("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation", 1);
    if (sc && cf) {
        void* (*mk)(void*, const char*, unsigned) = dlsym(cf, "CFStringCreateWithCString");
        void (*show)(void*) = dlsym(cf, "CFShow");
        void* (*copy)(void*, void*) = dlsym(sc, "SCDynamicStoreCopyValue");
        const char* keys[] = {"State:/Network/Global/IPv4", "State:/Network/Global/DNS", "State:/Network/Interface/en0/Link",
                              "State:/Network/Interface/en0/IPv4", "State:/Network/Interface/en0/AirPort", "State:/Network/Interface"};
        void* (*klist)(void*, void*) = dlsym(sc, "SCDynamicStoreCopyKeyList");
        int (*scerr)(void) = dlsym(sc, "SCError");
        void* (*screate)(void*, void*, void*, void*) = dlsym(sc, "SCDynamicStoreCreate");
        void* st = screate(0, mk(0, "nettest", 0x08000100), 0, 0);
        printf("SCDynamicStoreCreate -> %p (SCError %d)\n", st, scerr()); fflush(0);
        void* kl = klist(st, mk(0, ".*", 0x08000100));
        printf("keys (SCError %d):\n", scerr()); fflush(0);
        if (kl) show(kl);
        fflush(0);
        for (int i = 0; i < 6; i++) {
            void* v = copy(st, mk(0, keys[i], 0x08000100));
            printf("%s:\n", keys[i]); fflush(0);
            if (v) show(v); else printf("  (none)\n");
            fflush(0);
        }
    }
    printf("http 1.1.1.1:\n");
    http(ip4(1, 1, 1, 1), "one.one.one.one");
    if (argc > 1) {
        struct addrinfo hints; memset(&hints, 0, sizeof hints); hints.family = 2; hints.socktype = 1;
        struct addrinfo* res = 0;
        int e = getaddrinfo(argv[1], "80", &hints, &res);
        printf("getaddrinfo(%s) = %d", argv[1], e);
        if (!e && res) { pr4(" -> ", ((struct sockaddr_in*)res->addr)->addr); printf("\n"); http(((struct sockaddr_in*)res->addr)->addr, argv[1]); freeaddrinfo(res); }
        else printf("\n");
    }
    printf("nettest done\n");
    return 0;
}
