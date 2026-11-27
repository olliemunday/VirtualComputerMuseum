"""run in run dir. drive.py STEP : boot | unlock | settings | home  -> marks pre/post in prof, saves end-STEP.png"""
import sys, time, os, hashlib, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from q import Q
q = Q()
def frame():
    q.shot(os.path.abspath('f.ppm')); return hashlib.md5(open('f.ppm', 'rb').read()).hexdigest()
def mark(label):
    open('prof/dump.req.tmp', 'w').write(label); os.rename('prof/dump.req.tmp', 'prof/dump.req')
    t = time.time()
    while not os.path.exists('prof/done-' + label):
        time.sleep(0.05)
        if time.time() - t > 60: print('mark timeout', label); break
def settle(stable, cap):
    h = frame(); t = time.time(); tl = t
    while time.time() - tl < stable and time.time() - t < cap:
        time.sleep(0.2); h2 = frame()
        if h2 != h: h = h2; tl = time.time()
    return time.time() - t
step = sys.argv[1]
def unl():
    q.home(); time.sleep(1.5); q.drag(105, 865, 610, 865, steps=25)
acts = {'unlock2': unl, 'unlock': lambda: q.drag(105, 865, 610, 865, steps=25),
        'settings': lambda: q.tap(float(os.environ.get('SX', 240)), float(os.environ.get('SY', 660))),
        'home': lambda: q.home()}
if step == 'boot':
    t = settle(float(os.environ.get('STABLE', 20)), 1500); mark('post-boot')
else:
    mark('pre-' + step); acts[step](); t = settle(4, 120); mark('post-' + step)
subprocess.run(['sips', '-s', 'format', 'png', '-Z', '320', 'f.ppm', '--out', f'end-{step}.png'], capture_output=True)
print(step, 'took', round(t, 1))
