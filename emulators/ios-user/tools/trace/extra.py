import sys, json, bisect, collections as C
sys.argv = ['ana', 'run1/prof/ev.log']
import ana
W, allslots, kports = ana.run('run1/prof/ev.log')
KR = lambda i: 200 <= i < 300 or 1000 <= i < 1100 or 2800 <= i < 2900 or 3200 <= i < 3300 or 3400 <= i < 3500 or 3600 <= i < 3700 or 3800 <= i < 3900 or 4800 <= i < 4900 or 413 <= i <= 414
K = C.Counter(); U = C.Counter(); A = C.Counter(); USLOT = C.Counter()
for d in W.values(): K.update(d['kmig']); U.update(d['umig']); A.update(d['amb']); USLOT.update(d['umig_send_slot'])
kern = {i for i in K if K[i] > U[i] + A[i] or KR(i)}
kern_conf = sorted(i for i in kern if K[i] and KR(i) or (K[i] > U[i] + A[i] and KR(i)))
odd = sorted(i for i in K if not KR(i))
print('kernel MIG ids (confirmed direct+id+100, in kernel subsystem ranges):', len([i for i in K if KR(i)]))
print('confirmed-but-not-kernel-range (likely misclass):', [(i, K[i], U[i], A[i]) for i in odd])
mis = sum(U[i] for i in U if KR(i)); tot = sum(K[i] for i in K if KR(i)) + mis
print('kernel-range msgs seen as indirect (preempted/blocked): %d of %d (%.1f%%)' % (mis, tot, 100 * mis / tot))
kr_not_conf = sorted(i for i in set(U) | set(A) if KR(i) and not K[i])
print('kernel-range ids never confirmed:', [(i, ana.name_mig(i), U[i], A[i]) for i in kr_not_conf])
user = {i for i in set(U) | set(A) if not KR(i) and not (K[i] > U[i] + A[i])}
print('user-to-user distinct ids:', len(user), 'msgs', sum(U[i] + A[i] for i in user))
# subsystems of user ids by base (id//100*100)
bases = C.Counter()
for i in user: bases[i // 100 * 100 if i < 10**6 else i // 1000 * 1000] += U[i] + A[i]
print('user id bases top:', bases.most_common(25))
print('top user msg sender slots:', USLOT.most_common(10))
# exceptions per window
prev = [0] * 5
for wn, d in W.items():
    if d['exc'] is None: continue
    cur = [int(x) for x in d['exc'][:5]]; dl = [a - b for a, b in zip(cur, prev)]; prev = cur
    print('EXC %-22s swi %7d irq %7d dabt %7d pabt %6d und %6d  total entries %d' % (wn, *dl, sum(dl)))
# per-slot distinct bsd
