/* umtrace: log the user->kernel boundary for a usermode-iOS-emulator size estimate.
 * Process = TTBR0 slot (hook MCR p15,0,Rt,c2,c0,0). At SWI vector (vbar+8): r12 etc.
 * Event log (text) DIR/ev.log:
 *   S slot r12 r0 r1 r2 r3 lr                 every SWI
 *   M slot opt bits size rport lport resv id <hex body...>   mach_msg send (header+body)
 *   O addr size <hex>                         OOL descriptor data (iokit msgs only)
 *   P path                                    execve/posix_spawn path
 *   R d|i slot [bits size rport lport resv id <hex body>]   return of mach_msg: d=direct
 *        (first user TB after SWI is SWI's return address in the same slot), i=other user code ran first
 *   X label swi irq dabt pabt und            marker (cumulative exception counts) on DIR/dump.req
 * Single vCPU assumed. */
#include <glib.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <unistd.h>
#include <qemu-plugin.h>
QEMU_PLUGIN_EXPORT int qemu_plugin_version = QEMU_PLUGIN_VERSION;
#define NS 1024
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
static char dir[1024] = ".";
static uint64_t vbar = 0xffff0000;
static uint32_t ttbrs[NS]; static int nslots; static volatile int cur;
static struct qemu_plugin_register *rh[16]; static int rf[16];
static GByteArray *buf, *mb;
static FILE *ev;
static uint64_t nswi, nirq, ndabt, npabt, nund, nfail;
/* pending SWI */
static int pend, pslot, prcv, pmach; static uint32_t plr, pmsg;

static uint32_t rdreg(int r)
{
    g_byte_array_set_size(buf, 0);
    if (!rf[r] || !qemu_plugin_read_register(rh[r], buf) || buf->len < 4) return 0;
    uint32_t v; memcpy(&v, buf->data, 4); return v;
}
static int rdmem(uint32_t a, uint32_t len)
{
    g_byte_array_set_size(mb, 0);
    if (qemu_plugin_read_memory_vaddr(a, mb, len) && mb->len >= len) return 1;
    /* retry up to page end */
    uint32_t l2 = 0x1000 - (a & 0xfff); if (l2 >= len) { nfail++; return 0; }
    g_byte_array_set_size(mb, 0);
    if (qemu_plugin_read_memory_vaddr(a, mb, l2) && mb->len >= l2) return 2;
    nfail++; return 0;
}
static void hexout(const uint8_t *p, uint32_t n)
{
    static const char hx[] = "0123456789abcdef";
    for (uint32_t i = 0; i < n; i++) { fputc(hx[p[i] >> 4], ev); fputc(hx[p[i] & 15], ev); }
}
static int slot_of(uint32_t t)
{
    for (int i = 0; i < nslots; i++) if (ttbrs[i] == t) return i;
    if (nslots < NS - 1) { ttbrs[nslots] = t; return nslots++; }
    return NS - 1;
}
static void mcr_cb(unsigned int vcpu, void *u)
{
    uint32_t v = rdreg((int)(uintptr_t)u); cur = slot_of(v & ~0x7fu);
}
static void logstr(char tag, uint32_t a)
{
    if (!a) return;
    if (!rdmem(a, 256) && !rdmem(a, 1)) return;
    char s[300]; uint32_t n = mb->len < 256 ? mb->len : 256; memcpy(s, mb->data, n); s[n] = 0;
    for (char *c = s; *c; c++) if (*c == '\n' || *c == ' ') *c = '_';
    fprintf(ev, "%c %d %s\n", tag, cur, s);
}
static void swi_cb(unsigned int vcpu, void *u)
{
    uint32_t r[13]; for (int i = 0; i < 13; i++) r[i] = rdreg(i);
    uint32_t lr = rdreg(14);
    int32_t n = (int32_t)r[12];
    nswi++;
    pthread_mutex_lock(&mu);
    fprintf(ev, "S %d %d %x %x %x %x %x\n", cur, n, r[0], r[1], r[2], r[3], lr);
    int bsd = n == 0 ? (int)r[0] : n;
    if (n >= 0 && (bsd == 59 || bsd == 244)) logstr('P', n == 0 ? (bsd == 59 ? r[1] : r[2]) : (bsd == 59 ? r[0] : r[1]));
    pend = 1; pslot = cur; plr = lr; pmach = 0; prcv = 0;
    if (n == -31 || n == -32) {
        pmach = 1; pmsg = r[0]; prcv = (r[1] & 2) != 0;
        if ((r[1] & 1) && rdmem(r[0], 24) == 1) {
            uint32_t h[6]; memcpy(h, mb->data, 24);
            fprintf(ev, "M %d %x %x %u %x %x %x %d ", cur, r[1], h[0], h[1], h[2], h[3], h[4], (int32_t)h[5]);
            int iok = (int32_t)h[5] >= 2800 && (int32_t)h[5] < 2900;
            uint32_t sz = r[2]; if (sz > 8192) sz = 8192;
            uint32_t want = iok ? sz : (sz < 120 ? sz : 120);
            if (want > 24 && rdmem(r[0], want)) { uint8_t *m = g_memdup2(mb->data, mb->len); uint32_t ml = mb->len;
                hexout(m + 24, ml - 24); fputc('\n', ev);
                if (iok && (h[0] & 0x80000000u) && ml >= 28) {
                    uint32_t nd; memcpy(&nd, m + 24, 4);
                    for (uint32_t d = 0; d < nd && d < 8 && 28 + 12 * (d + 1) <= ml; d++) {
                        uint32_t w[3]; memcpy(w, m + 28 + 12 * d, 12);
                        if ((w[2] >> 24) == 1 && w[0] && w[1]) {
                            uint32_t l = w[1] > 8192 ? 8192 : w[1];
                            if (rdmem(w[0], l)) { fprintf(ev, "O %x %u ", w[0], w[1]); hexout(mb->data, mb->len); fputc('\n', ev); }
                        }
                    }
                }
                g_free(m);
            } else fputc('\n', ev);
        }
    }
    pthread_mutex_unlock(&mu);
}
static void exec_cb(unsigned int vcpu, void *u)
{
    uint64_t va = (uint64_t)(uintptr_t)u;
    if (va < 0x80000000ull) {
        if (pend) {
            pend = 0;
            if (pmach) {
                int d = (cur == pslot && (uint32_t)va == plr);
                pthread_mutex_lock(&mu);
                fprintf(ev, "R %c %d", d ? 'd' : 'i', pslot);
                if (d && prcv && rdmem(pmsg, 24) == 1) {
                    uint32_t h[6]; memcpy(h, mb->data, 24);
                    fprintf(ev, " %x %u %x %x %x %d ", h[0], h[1], h[2], h[3], h[4], (int32_t)h[5]);
                    uint32_t sz = h[1] > 64 ? 64 : h[1];
                    if (sz > 24 && rdmem(pmsg, sz) == 1) hexout(mb->data + 24, sz - 24);
                }
                fputc('\n', ev);
                pthread_mutex_unlock(&mu);
            }
        }
        return;
    }
    if ((va & ~0x1full) == vbar) {
        int o = va & 0x1f;
        if (o == 4) nund++; else if (o == 0xc) npabt++; else if (o == 0x10) ndabt++; else if (o == 0x18 || o == 0x1c) nirq++;
    }
}
static void tb_trans(qemu_plugin_id_t id, struct qemu_plugin_tb *tb)
{
    uint64_t va = qemu_plugin_tb_vaddr(tb); uint32_t n = qemu_plugin_tb_n_insns(tb);
    if (va < 0x80000000ull || (va & ~0x1full) == vbar)
        qemu_plugin_register_vcpu_tb_exec_cb(tb, exec_cb, QEMU_PLUGIN_CB_NO_REGS, (void *)(uintptr_t)va);
    if (va == vbar + 8)
        qemu_plugin_register_vcpu_insn_exec_cb(qemu_plugin_tb_get_insn(tb, 0), swi_cb, QEMU_PLUGIN_CB_R_REGS, 0);
    if (va >= 0x80000000ull) for (uint32_t i = 0; i < n; i++) {
        struct qemu_plugin_insn *in = qemu_plugin_tb_get_insn(tb, i);
        if (qemu_plugin_insn_size(in) != 4) continue;
        uint32_t w; qemu_plugin_insn_data(in, &w, 4);
        if ((w & 0x0fff0fff) == 0x0e020f10 && (w >> 28) != 0xf)
            qemu_plugin_register_vcpu_insn_exec_cb(in, mcr_cb, QEMU_PLUGIN_CB_R_REGS, (void *)(uintptr_t)((w >> 12) & 0xf));
    }
}
static void *ticker(void *u)
{
    char req[1200]; snprintf(req, sizeof req, "%s/dump.req", dir);
    for (;;) {
        usleep(100000);
        FILE *f = fopen(req, "r"); if (!f) continue;
        char label[256] = "x"; if (fscanf(f, "%255s", label) != 1) strcpy(label, "x"); fclose(f);
        unlink(req);
        pthread_mutex_lock(&mu);
        fprintf(ev, "X %s %llu %llu %llu %llu %llu slots=%d rdfail=%llu\n", label, (unsigned long long)nswi, (unsigned long long)nirq,
                (unsigned long long)ndabt, (unsigned long long)npabt, (unsigned long long)nund, nslots, (unsigned long long)nfail);
        fflush(ev);
        pthread_mutex_unlock(&mu);
        char done[1300]; snprintf(done, sizeof done, "%s/done-%s", dir, label); FILE *d = fopen(done, "w"); if (d) fclose(d);
    }
    return 0;
}
static void vcpu_init(qemu_plugin_id_t id, unsigned int vcpu)
{
    GArray *r = qemu_plugin_get_registers();
    for (guint i = 0; i < r->len; i++) {
        qemu_plugin_reg_descriptor *d = &g_array_index(r, qemu_plugin_reg_descriptor, i);
        for (int k = 0; k < 13; k++) { char nm[8]; snprintf(nm, sizeof nm, "r%d", k);
            if (!strcmp(d->name, nm) && !rf[k]) { rh[k] = d->handle; rf[k] = 1; } }
        if (!strcmp(d->name, "lr") && !rf[14]) { rh[14] = d->handle; rf[14] = 1; }
    }
    g_array_free(r, TRUE);
}
static void atexit_cb(qemu_plugin_id_t id, void *p) { pthread_mutex_lock(&mu); fflush(ev); pthread_mutex_unlock(&mu); }
QEMU_PLUGIN_EXPORT int qemu_plugin_install(qemu_plugin_id_t id, const qemu_info_t *info, int argc, char **argv)
{
    for (int i = 0; i < argc; i++) {
        if (!strncmp(argv[i], "dir=", 4)) snprintf(dir, sizeof dir, "%s", argv[i] + 4);
        if (!strncmp(argv[i], "vbar=", 5)) vbar = strtoull(argv[i] + 5, 0, 16);
    }
    buf = g_byte_array_new(); mb = g_byte_array_new();
    char p[1200]; snprintf(p, sizeof p, "%s/ev.log", dir); ev = fopen(p, "w"); setvbuf(ev, 0, _IOFBF, 1 << 20);
    nslots = 1; ttbrs[0] = 0xffffffff;
    qemu_plugin_register_vcpu_init_cb(id, vcpu_init);
    qemu_plugin_register_vcpu_tb_trans_cb(id, tb_trans);
    qemu_plugin_register_atexit_cb(id, atexit_cb, 0);
    pthread_t th; pthread_create(&th, 0, ticker, 0); pthread_detach(th);
    return 0;
}
