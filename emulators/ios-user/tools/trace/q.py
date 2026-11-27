"""QMP helper. Run with cwd = run dir (qmp.sock there).
q.py shot FILE | home | tap X Y | drag X0 Y0 X1 Y1 | hmp CMD"""
import socket, json, time, sys

class Q:
    def __init__(self, path='qmp.sock'):
        self.s = socket.socket(socket.AF_UNIX); self.s.connect(path); self.f = self.s.makefile('rw')
        self.f.readline(); self.cmd('qmp_capabilities')
    def cmd(self, c, **a):
        self.f.write(json.dumps({"execute": c, "arguments": a} if a else {"execute": c}) + "\n"); self.f.flush()
        while True:
            r = json.loads(self.f.readline())
            if 'return' in r or 'error' in r: return r
    def shot(self, fn): return self.cmd('screendump', filename=fn)
    def home(self):
        return self.cmd("send-key", keys=[{"type": "qcode", "data": k} for k in ("meta_l", "shift", "h")], **{"hold-time": 200})
    def ev(self, t, x, y):
        X = int(x / 640 * 32767); Y = int(y / 960 * 32767)
        mk = lambda typ, axis=None, val=0: {"type": "mtt", "data": dict({"type": typ, "slot": 0, "tracking-id": 1}, **({"axis": axis, "value": val} if axis else {"axis": "x", "value": 0}))}
        return self.cmd("input-send-event", events=[mk("data", "x", X), mk("data", "y", Y), mk(t)])
    def tap(self, x, y): self.ev("begin", x, y); time.sleep(0.08); self.ev("end", x, y)
    def drag(self, x0, y0, x1, y1, steps=20, dt=0.02):
        self.ev("begin", x0, y0)
        for i in range(1, steps + 1):
            time.sleep(dt); self.ev("update", x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps)
        time.sleep(0.05); self.ev("end", x1, y1)
    def hmp(self, c): return self.cmd('human-monitor-command', **{'command-line': c})

if __name__ == '__main__':
    q = Q(); a = sys.argv[1:]
    if a[0] == 'shot': print(q.shot(a[1]))
    elif a[0] == 'home': print(q.home())
    elif a[0] == 'tap': q.tap(float(a[1]), float(a[2]))
    elif a[0] == 'drag': q.drag(*map(float, a[1:5]))
    elif a[0] == 'hmp': print(q.hmp(' '.join(a[1:]))['return'])
