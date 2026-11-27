"""ana.py ev.log -> stats.json + text summary. Windows split on X markers (post-boot, pre-/post-STEP)."""
import sys, json, re, struct, collections as C
N = json.load(open(__file__.rsplit('/', 1)[0] + '/names.json'))
MIG = {int(k): v for k, v in N['mig'].items()}; SUB = {int(k): v for k, v in N['sub'].items()}
SYS = {int(k): v for k, v in N['sys'].items()}
TRAP = {-26: 'mach_reply_port', -27: 'thread_self_trap', -28: 'task_self_trap', -29: 'host_self_trap', -31: 'mach_msg_trap',
        -32: 'mach_msg_overwrite_trap', -33: 'semaphore_signal_trap', -34: 'semaphore_signal_all_trap', -35: 'semaphore_signal_thread_trap',
        -36: 'semaphore_wait_trap', -37: 'semaphore_wait_signal_trap', -38: 'semaphore_timedwait_trap', -39: 'semaphore_timedwait_signal_trap',
        -41: 'init_process', -43: 'map_fd', -44: 'task_name_for_pid', -45: 'task_for_pid', -46: 'pid_for_task', -48: 'macx_swapon',
        -49: 'macx_swapoff', -51: 'macx_triggers', -52: 'macx_backing_store_suspend', -53: 'macx_backing_store_recovery',
        -58: 'pfz_exit', -59: 'swtch_pri', -60: 'swtch', -61: 'thread_switch', -62: 'clock_sleep_trap', -89: 'mach_timebase_info_trap',
        -90: 'mach_wait_until_trap', -91: 'mk_timer_create_trap', -92: 'mk_timer_destroy_trap', -93: 'mk_timer_arm_trap',
        -94: 'mk_timer_cancel_trap', -100: 'iokit_user_client_trap', -3: 'mach_absolute_time(arm fast trap?)', -4: 'mach_continuous?'}
PLAT = {0: 'sys_icache_invalidate/cache sync', 1: 'sys_dcache_flush', 2: 'thread_set_cthread_self', 3: 'thread_get_cthread_self'}
MIG.update({617000 + i: n for i, n in enumerate(['lock_acquire', 'lock_release', 'lock_try', 'lock_make_stable', 'lock_handoff', 'lock_handoff_accept'])})
SUB.update({617000 + i: 'lock_set' for i in range(6)})
for i, n in {65: 'mach_notify_port_deleted', 69: 'mach_notify_port_destroyed', 70: 'mach_notify_no_senders', 71: 'mach_notify_send_once', 72: 'mach_notify_dead_name'}.items():
    MIG[i] = n; SUB[i] = 'notify'
OLD = {2815: 'io_service_open(old)', 2818: 'io_connect_set_notification_port(old32)', 2819: 'io_connect_map_memory(old32)',
       2822: 'io_connect_method_scalarI_scalarO', 2823: 'io_connect_method_scalarI_structureO', 2824: 'io_connect_method_scalarI_structureI',
       2825: 'io_connect_method_structureI_structureO', 2835: 'io_make_matching', 2845: 'io_async_method_scalarI_scalarO',
       2846: 'io_async_method_scalarI_structureO', 2847: 'io_async_method_scalarI_structureI', 2848: 'io_async_method_structureI_structureO',
       2849: 'io_service_add_notification', 2850: 'io_service_add_interest_notification', 2851: 'io_service_acknowledge_notification',
       2853: 'io_connect_unmap_memory(old32)', 2859: 'io_service_add_notification_ool'}
for i, n in OLD.items(): MIG[i] = n; SUB[i] = 'iokit'

def win_of(label, cur):
    if label.startswith('pre-'): return label[4:]
    if label.startswith('post-'): return 'gap-after-' + label[5:]
    return cur

def strs(b, mn=3):
    return [s.decode() for s in re.findall(rb'[\x20-\x7e]{%d,}' % mn, b)]

def run(path):
    W = C.OrderedDict(); cur = 'boot'
    def w():
        if cur not in W:
            W[cur] = dict(swi=0, bsd=C.Counter(), trap=C.Counter(), plat=C.Counter(), slots=C.Counter(), bsd_slot=C.defaultdict(C.Counter),
                          msg=0, msg_send=0, kmig=C.Counter(), umig=C.Counter(), umig_send_slot=C.Counter(), amb=C.Counter(), rd=0, ri=0,
                          ioroutine=C.Counter(), iosel=C.Counter(), iomatch=C.Counter(), ioopen=C.Counter(), iotrap=C.Counter(), spawn=[], exc=None)
        return W[cur]
    kports = set()   # (slot, port) learned kernel
    pending = None   # last M (dict)
    lastS = None
    # IOKit port maps
    pmap = {}        # (slot, port) -> description
    io_pending = None
    allslots = set(); spawns = []
    unresolved_send_only = []
    for line in open(path, errors='ignore'):
        t = line.split()
        if not t: continue
        k = t[0]
        if k == 'X':
            d = w(); d['exc'] = t[2:]
            cur = win_of(t[1], cur); continue
        if k == 'S':
            d = w(); d['swi'] += 1; s = int(t[1]); n = int(t[2]); allslots.add(s); d['slots'][s] += 1
            r0, r1, r2, r3 = (int(x, 16) for x in t[3:7])
            lastS = (s, n, r0, r1, r3); pending = None
            if n == -2147483648: d['plat'][r3] += 1
            elif n > 0: d['bsd'][n] += 1; d['bsd_slot'][s][n] += 1
            elif n == 0: d['bsd'][r0] += 1; d['bsd_slot'][s][r0] += 1
            else:
                d['trap'][n] += 1
                if n == -100: d['iotrap'][(s, r0, r1)] += 1
                if n in (-31, -32): d['msg'] += 1
            continue
        if k == 'P': w()['spawn'].append(' '.join(t[2:])); continue
        if k == 'M':
            d = w(); d['msg_send'] += 1
            s = int(t[1]); opt = int(t[2], 16); bits = int(t[3], 16); rport = int(t[5], 16); mid = int(t[8])
            body = bytes.fromhex(t[9]) if len(t) > 9 else b''
            pending = dict(s=s, opt=opt, bits=bits, rport=rport, id=mid, body=body, ool=[]); continue
        if k == 'O' and pending is not None:
            pending['ool'].append(bytes.fromhex(t[3]) if len(t) > 3 else b''); continue
        if k == 'R':
            d = w(); direct = t[1] == 'd'
            if direct: d['rd'] += 1
            else: d['ri'] += 1
            m = pending; pending = None
            if m is None: continue
            rid = int(t[8]) if len(t) > 8 else None
            rbody = bytes.fromhex(t[9]) if len(t) > 9 else b''
            mid = m['id']; s = m['s']
            if direct and rid is not None and rid == mid + 100: kern = True
            elif (m['opt'] & 2) and not direct: kern = False
            elif (s, m['rport']) in kports: kern = True
            elif m['opt'] & 2:  # direct return but reply id mismatch (e.g. MIG error reply id+100 always; so rcv got something else)
                kern = None
            else: kern = None   # send-only: ambiguous
            if kern: kports.add((s, m['rport'])); d['kmig'][mid] += 1
            elif kern is False: d['umig'][mid] += 1; d['umig_send_slot'][s] += 1
            else: d['amb'][mid] += 1
            if 2800 <= mid < 2900 and kern is not False:
                name = MIG.get(mid, str(mid)); d['ioroutine'][name] += 1
                b = m['body']; port_in_reply = struct.unpack_from('<I', rbody, 4)[0] if len(rbody) >= 8 and rid == mid + 100 and (int(t[3], 16) & 0x80000000) else None
                desc = None
                if m['ool'] or name in ('io_service_get_matching_services', 'io_service_get_matching_service', 'io_service_match_property_table',
                                        'io_service_add_notification', 'io_registry_entry_from_path', 'io_service_add_notification_64'):
                    txt = ' '.join(strs(b''.join(m['ool']) + b, 3))
                    cls = re.findall(r'<key>(IOProviderClass|IONameMatch|IOPropertyMatch|IOResourceMatch|IOParentMatch|IOPathMatch)</key>\s*<(?:string|array)[^>]*>\s*(?:<string[^>]*>)?([^<]+)', txt.replace(' ', ' '))
                    if not cls: cls = re.findall(r'(IOProviderClass|IONameMatch|IOResourceMatch|IOPropertyMatch)\W+(?:string\W+)?([A-Za-z0-9_,\-]+)', txt)
                    desc = ';'.join('%s=%s' % c for c in cls) if cls else txt[:120]
                    d['iomatch'][name + ' | ' + desc] += 1
                if name in ('io_iterator_next',) and (s, m['rport']) in pmap: desc = pmap[(s, m['rport'])]
                if name == 'io_service_open_extended':
                    ctype = struct.unpack_from('<I', b, 36)[0] if len(b) >= 40 else None
                    svc = pmap.get((s, m['rport']), '?port')
                    desc = '%s type=%s' % (svc, ctype); d['ioopen'][desc] += 1
                if name in ('io_connect_method', 'io_connect_method_scalarI_scalarO', 'io_connect_method_scalarI_structureO',
                            'io_connect_method_scalarI_structureI', 'io_connect_method_structureI_structureO'):
                    sel = struct.unpack_from('<I', b, 8)[0] if len(b) >= 12 else None
                    d['iosel'][(pmap.get((s, m['rport']), '?conn'), sel)] += 1
                if name == 'io_connect_async_method' and len(b) >= 4 + 12 + 8 + 4:
                    off = 4 + 12 * struct.unpack_from('<I', b, 0)[0] + 8
                    rc = struct.unpack_from('<I', b, off)[0] if len(b) >= off + 4 else 0
                    off2 = off + 4 + rc * 8
                    sel = struct.unpack_from('<I', b, off2)[0] if len(b) >= off2 + 4 else None
                    d['iosel'][(pmap.get((s, m['rport']), '?conn') + ' [async]', sel)] += 1
                if port_in_reply and desc: pmap[(s, port_in_reply)] = desc
            continue
    return W, allslots, kports

def name_mig(i): return '%s:%s' % (SUB.get(i, '?'), MIG.get(i, str(i)))

if __name__ == '__main__':
    W, allslots, kports = run(sys.argv[1])
    out = {}
    tot = dict(bsd=C.Counter(), trap=C.Counter(), plat=C.Counter(), kmig=C.Counter(), umig=C.Counter(), amb=C.Counter(),
               ioroutine=C.Counter(), iosel=C.Counter(), iomatch=C.Counter(), ioopen=C.Counter(), iotrap=C.Counter())
    for wn, d in W.items():
        for k in tot: tot[k].update(d[k])
        print('== window %s: swi=%d bsd=%d traps=%d (mach_msg %d, sends %d; direct %d / other %d) plat=%d slots=%d exc(cum swi,irq,dabt,pabt,und)=%s' % (
            wn, d['swi'], sum(d['bsd'].values()), sum(d['trap'].values()), d['msg'], d['msg_send'], d['rd'], d['ri'], sum(d['plat'].values()), len(d['slots']), d['exc']))
        print('   distinct bsd %d, traps %d, kernel MIG %d (%d msgs), user MIG ids %d (%d msgs), ambiguous ids %d (%d msgs)' % (
            len(d['bsd']), len(d['trap']), len(d['kmig']), sum(d['kmig'].values()), len(d['umig']), sum(d['umig'].values()), len(d['amb']), sum(d['amb'].values())))
        print('   spawns:', d['spawn'][:40])
    print('\n== TOTAL distinct: bsd %d traps %d plat %d kernelMIG %d userMIG %d amb %d; slots %d' % (len(tot['bsd']), len(tot['trap']), len(tot['plat']),
          len(tot['kmig']), len(tot['umig']), len(tot['amb']), len(allslots)))
    print('\nBSD:'); [print('  %4d %-28s %d' % (n, SYS.get(n, '?'), c)) for n, c in sorted(tot['bsd'].items())]
    print('\nTRAPS:'); [print('  %5d %-28s %d' % (n, TRAP.get(n, '?'), c)) for n, c in sorted(tot['trap'].items())]
    print('\nPLATFORM (r12=0x80000000, r3):'); [print('  %d %s %d' % (n, PLAT.get(n, '?'), c)) for n, c in sorted(tot['plat'].items())]
    print('\nKERNEL MIG:'); [print('  %6d %-50s %d' % (n, name_mig(n), c)) for n, c in sorted(tot['kmig'].items())]
    print('\nAMBIGUOUS (send-only or unmatched):'); [print('  %6d %-50s %d' % (n, name_mig(n), c)) for n, c in sorted(tot['amb'].items(), key=lambda x: -x[1])[:60]]
    print('\nUSER MIG top ids:'); [print('  %6d %-40s %d' % (n, name_mig(n) if n in MIG else '', c)) for n, c in tot['umig'].most_common(40)]
    print('\nIOKIT routines:'); [print('  %-45s %d' % x) for x in tot['ioroutine'].most_common()]
    print('\nIOKIT matching:'); [print('  %5d %s' % (c, m)) for m, c in tot['iomatch'].most_common()]
    print('\nIOKIT open:'); [print('  %5d %s' % (c, m)) for m, c in tot['ioopen'].most_common()]
    print('\nIOKIT selectors (conn, sel):'); [print('  %6d %s' % (c, m)) for m, c in sorted(tot['iosel'].items(), key=lambda x: str(x[0]))]
    print('\nIOKIT user client trap (slot, r0, idx):'); [print('  %6d %s' % (c, m)) for m, c in tot['iotrap'].most_common(30)]
    json.dump({wn: {k: (dict((str(a), b) for a, b in v.items()) if isinstance(v, dict) else v) for k, v in d.items() if k != 'bsd_slot'} for wn, d in W.items()},
              open(sys.argv[1] + '.stats.json', 'w'), indent=0, default=str)
