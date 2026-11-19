#!/usr/bin/env python3
"""Measure how fast 86Box can run a VM, unpaced, through its automation socket.

Starts 86Box held (--automation-hold), then runs emulated time in fixed steps
(`step <ms>` runs as fast as the host allows while held) and times each step.
speed = emulated ms / wall ms (100% = real time; above 100% is headroom).

Usage: bench.py <86Box binary> <vm dir> <rom dir> [--seconds N] [--step MS]
                [--shots DIR] [--shot-every N] [--set section.key=value ...]
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('binary')
    ap.add_argument('vmdir')
    ap.add_argument('romdir')
    ap.add_argument('--seconds', type=float, default=60, help='emulated seconds to run')
    ap.add_argument('--step', type=int, default=1000, help='emulated ms per step')
    ap.add_argument('--shots', help='directory for screenshots')
    ap.add_argument('--shot-every', type=int, default=5, help='screenshot every N steps')
    ap.add_argument('--label', default='')
    ap.add_argument('--golden', help='restore the VM from this folder first (disk, 86box.cfg, nvr/)')
    ap.add_argument('--set', action='append', default=[], help='section.key=value to put in 86box.cfg')
    args = ap.parse_args()
    if args.golden:
        restore(args.golden, args.vmdir)
    for kv in args.set:
        set_cfg(os.path.join(args.vmdir, '86box.cfg'), kv)

    tmp = tempfile.mkdtemp(prefix='86b', dir='/tmp')
    sock_path = os.path.join(tmp, 's')  # AF_UNIX paths are limited to 104 bytes
    env = dict(os.environ, SDL_VIDEO_DRIVER='dummy', SDL_VIDEODRIVER='dummy', SDL_AUDIO_DRIVER='dummy')
    log = open(os.path.join(args.vmdir, 'bench-86box.log'), 'w')
    proc = subprocess.Popen([args.binary, '-P', args.vmdir, '-R', args.romdir, '-N',
                             '--automation', 'unix:' + sock_path, '--automation-hold'],
                            stdout=log, stderr=subprocess.STDOUT, env=env)
    try:
        s = connect(sock_path, proc)
        f = s.makefile('rwb', buffering=0)

        def cmd(line):
            f.write((line + '\n').encode())
            reply = json.loads(f.readline())
            if not reply.get('ok', True) and 'error' in reply:
                raise RuntimeError(f'{line}: {reply["error"]}')
            return reply

        info = cmd('info')
        print(json.dumps({k: info.get(k) for k in ('machine', 'cpu', 'cpu_hz', 'ram_kb', 'video', 'sound') if k in info}))
        if args.shots:
            os.makedirs(args.shots, exist_ok=True)

        steps = int(args.seconds * 1000 / args.step)
        total_wall = 0.0
        rows = []
        for i in range(steps):
            t0 = time.perf_counter()
            cmd(f'step {args.step}')
            wall = (time.perf_counter() - t0) * 1000
            total_wall += wall
            st = cmd('status')
            rows.append((st.get('ms'), wall))
            print(f'{args.label} t={st.get("ms", 0)/1000:6.1f}s  step {wall:7.1f} ms  speed {args.step / wall * 100:6.0f}%  mode={st.get("bios_mode")} {st.get("w")}x{st.get("h")}', flush=True)
            if args.shots and (i + 1) % args.shot_every == 0:
                cmd(f'screenshot {os.path.abspath(os.path.join(args.shots, f"{args.label or "shot"}-{(i + 1) * args.step // 1000:04d}s.png"))}')
        emu_ms = steps * args.step
        print(f'{args.label} TOTAL: {emu_ms/1000:.0f} emulated s in {total_wall/1000:.1f} wall s = {emu_ms / total_wall * 100:.0f}% of real time')
        try:
            cmd('quit')
        except Exception:
            pass
    finally:
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)


def restore(golden, vmdir):
    for name in os.listdir(golden):
        src = os.path.join(golden, name)
        if name == 'nvr':
            shutil.rmtree(os.path.join(vmdir, 'nvr'), ignore_errors=True)
            shutil.copytree(src, os.path.join(vmdir, 'nvr'))
        elif name.endswith(('.vhd', '.img')):
            shutil.copy(src, os.path.join(vmdir, 'disks', name))
        else:
            shutil.copy(src, os.path.join(vmdir, name))


def set_cfg(path, kv):
    key, value = kv.split('=', 1)
    section, key = key.rsplit('.', 1)
    lines = open(path).read().splitlines()
    out, in_sec, done = [], False, False
    for line in lines:
        if line.startswith('['):
            if in_sec and not done:
                out.insert(len(out) - (1 if out and out[-1] == '' else 0), f'{key} = {value}')
                done = True
            in_sec = line.strip() == f'[{section}]'
        elif in_sec and line.split('=')[0].strip() == key:
            line, done = f'{key} = {value}', True
        out.append(line)
    if not done:
        if not in_sec:
            out += ['', f'[{section}]']
        out.append(f'{key} = {value}')
    open(path, 'w').write('\n'.join(out) + '\n')


def connect(path, proc):
    for _ in range(300):
        if proc.poll() is not None:
            sys.exit(f'86Box exited early ({proc.returncode}); see bench-86box.log')
        if os.path.exists(path):
            s = socket.socket(socket.AF_UNIX)
            try:
                s.connect(path)
                return s
            except OSError:
                s.close()
        time.sleep(0.1)
    sys.exit('automation socket never appeared')


if __name__ == '__main__':
    main()
