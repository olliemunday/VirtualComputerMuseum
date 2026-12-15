#!/usr/bin/env python3
"""Spawn computeum-ps2 with a socketpair on fd 3 and print the NFB1 messages it sends.

Run with:  python3 -I emulators/ps2/host/test-nfb.py [--seconds N] [--env-fd] [--pad] -- <args after --nfb-fd 3>
Examples:
  python3 -I test-nfb.py -- --test-pattern
  python3 -I test-nfb.py -- --bios /nonexistent --disc none
The child always gets `--nfb-fd 3` (or env COMPUTEUM_NFB_FD=3 with --env-fd). On exit the socket is closed
(EOF) and the child must exit by itself within 5 s; otherwise it is killed and that is reported.
"""
import argparse
import os
import select
import socket
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DEFAULT_BIN = os.path.join(ROOT, "external-sources", "armsx2", "build-arm64", "external-frontend", "computeum-ps2")
MAGIC = 0x3142464E
NAMES = {1: "FRAME", 2: "STATUS", 3: "AUDIO"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=DEFAULT_BIN)
    ap.add_argument("--seconds", type=float, default=3.0)
    ap.add_argument("--env-fd", action="store_true", help="pass the fd via COMPUTEUM_NFB_FD instead of --nfb-fd")
    ap.add_argument("--pad", action="store_true", help="send a PAD record and a reset COMMAND")
    ap.add_argument("--slow", action="store_true", help="read slowly to exercise frame dropping")
    ap.add_argument("--save-frame", help="write the last FRAME received as a binary PPM")
    ap.add_argument("rest", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    rest = [x for x in a.rest if x != "--"]

    parent, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    env = dict(os.environ)
    args = [a.bin] + rest
    if a.env_fd:
        env["COMPUTEUM_NFB_FD"] = "3"
    else:
        args += ["--nfb-fd", "3"]

    cfd = child.fileno()

    def pre():
        os.dup2(cfd, 3)

    print("spawn:", " ".join(args), "(env fd)" if a.env_fd else "", flush=True)
    p = subprocess.Popen(args, env=env, preexec_fn=pre, pass_fds=(3, cfd), stderr=subprocess.PIPE)
    child.close()

    buf = bytearray()
    counts = {}
    first = {}
    sizes = set()
    seqs = []
    audio_frames = 0
    statuses = []
    last_frame = None
    t0 = time.time()
    sent_input = False
    errlines = []

    def drain_stderr(timeout=0.0):
        while True:
            r, _, _ = select.select([p.stderr], [], [], timeout)
            if not r:
                return
            line = p.stderr.readline()
            if not line:
                return
            errlines.append(line.decode(errors="replace").rstrip())
            timeout = 0.0

    while time.time() - t0 < a.seconds:
        r, _, _ = select.select([parent, p.stderr], [], [], 0.1)
        if p.stderr in r:
            drain_stderr()
        if parent in r:
            data = parent.recv(1 << 20)
            if not data:
                print("child closed its end")
                break
            buf += data
            while len(buf) >= 12:
                magic, typ, ln = struct.unpack_from("<III", buf, 0)
                if magic != MAGIC:
                    print("BAD MAGIC %08x -- stream desync" % magic)
                    buf.clear()
                    break
                if len(buf) < 12 + ln:
                    break
                payload = bytes(buf[12:12 + ln])
                del buf[:12 + ln]
                counts[typ] = counts.get(typ, 0) + 1
                if typ == 1:
                    w, h, seq = struct.unpack_from("<III", payload, 0)
                    ok = ln == 12 + w * h * 4
                    sizes.add((w, h))
                    last_frame = (w, h, payload[12:])
                    seqs.append(seq)
                    if 1 not in first:
                        px = payload[12:16]
                        alpha_ok = all(payload[12 + 3 + i * 4] == 255 for i in range(0, w * h, max(1, w * h // 64)))
                        first[1] = "FRAME %dx%d seq=%d len_ok=%s first_px_rgba=%s alpha255=%s" % (
                            w, h, seq, ok, tuple(px), alpha_ok)
                elif typ == 2:
                    ticks, lo, hi = struct.unpack_from("<III", payload, 0)
                    statuses.append((ticks, (hi << 32) | lo))
                elif typ == 3:
                    rate, ch = struct.unpack_from("<II", payload, 0)
                    n = (ln - 8) // (2 * ch)
                    audio_frames += n
                    if 3 not in first:
                        s = struct.unpack_from("<%dh" % min(8, n * ch), payload, 8)
                        first[3] = "AUDIO rate=%d ch=%d frames=%d first=%s" % (rate, ch, n, s)
                else:
                    print("unknown type", typ, ln)
            if a.slow:
                time.sleep(0.05)
        if a.pad and not sent_input and time.time() - t0 > 0.5:
            # PAD port 0: Start + Cross, sticks centred; then COMMAND reset.
            parent.sendall(struct.pack("<IIII", 3, 0, (1 << 3) | (1 << 14), 0x80808080))
            parent.sendall(struct.pack("<IIII", 4, 1, 0, 0))
            sent_input = True
        if p.poll() is not None and not (parent in r):
            break

    print("--- messages:", {NAMES.get(k, k): v for k, v in counts.items()})
    for k in sorted(first):
        print("   ", first[k])
    if sizes:
        gaps = sum(1 for x, y in zip(seqs, seqs[1:]) if y != x + 1)
        print("    frame sizes seen:", sorted(sizes), "seq range %d..%d, gaps(dropped)=%d" % (seqs[0], seqs[-1], gaps))
    if audio_frames:
        print("    audio frames: %d (%.2f s)" % (audio_frames, audio_frames / 48000.0))
    for s in statuses[:3]:
        print("    STATUS ticks=%d vclock_us=%d" % s)

    if a.save_frame and last_frame:
        w, h, px = last_frame
        rgb = bytearray(w * h * 3)
        rgb[0::3] = px[0::4]
        rgb[1::3] = px[1::4]
        rgb[2::3] = px[2::4]
        with open(a.save_frame, "wb") as f:
            f.write(b"P6 %d %d 255\n" % (w, h) + bytes(rgb))
        print("    saved last frame to", a.save_frame)

    # EOF -> child must exit on its own.
    parent.close()
    t1 = time.time()
    try:
        rc = p.wait(timeout=5)
        print("--- child exited rc=%d %.2fs after EOF" % (rc, time.time() - t1))
    except subprocess.TimeoutExpired:
        p.kill()
        rc = p.wait()
        print("--- child did NOT exit within 5 s of EOF; killed")
    drain_stderr(0.2)
    rest_err = p.stderr.read().decode(errors="replace")
    errlines += [l for l in rest_err.splitlines()]
    print("--- child stderr (%d lines, last 25):" % len(errlines))
    for l in errlines[-25:]:
        print("   ", l)
    return 0


if __name__ == "__main__":
    sys.exit(main())
