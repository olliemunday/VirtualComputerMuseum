// notify client: registers a mach port for a name, posts it, receives the notification.
typedef unsigned mach_port_t; typedef int kern_return_t;
int printf(const char*, ...); int notify_register_mach_port(const char*, mach_port_t*, int, int*);
int notify_post(const char*); int notify_register_check(const char*, int*); int notify_check(int, int*);
typedef struct { unsigned bits, size; mach_port_t remote, local; unsigned reserved; int id; } mach_msg_header_t;
kern_return_t mach_msg(mach_msg_header_t*, int, unsigned, unsigned, mach_port_t, unsigned, mach_port_t);
int main(int argc, char** argv) {
    const char* name = argc > 1 ? argv[1] : "com.apple.ios-user.test";
    mach_port_t port = 0;
    int tok = -1, ctok = -1, check = -1;
    int r = notify_register_mach_port(name, &port, 0, &tok);
    printf("notify_register_mach_port(%s) = %d port 0x%x token %d\n", name, r, port, tok);
    r = notify_register_check(name, &ctok);
    notify_check(ctok, &check);
    printf("notify_register_check = %d token %d, first check %d\n", r, ctok, check);
    r = notify_post(name);
    printf("notify_post = %d\n", r);
    struct { mach_msg_header_t h; char body[64]; } m;
    kern_return_t kr = mach_msg(&m.h, 2 | 0x100 /* RCV | RCV_TIMEOUT */, 0, sizeof m, port, 3000, 0);
    printf("mach_msg receive = 0x%x, msgh_id %d (token %d)\n", kr, m.h.id, tok);
    notify_check(ctok, &check);
    printf("notify_check after post = %d\n", check);
    return kr == 0 ? 0 : 1;
}
