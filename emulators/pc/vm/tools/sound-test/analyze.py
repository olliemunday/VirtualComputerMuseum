#!/usr/bin/env python3
"""Checks a WAV captured from sndtest.img (HOST_AUDIO_WAV) numerically. Standard library only.

    analyze.py capture.wav [--seconds N]

Finds the sounding segments (ignoring any shorter than 0.5 s, such as the POST beep), and for each one and each channel prints the level, the strongest
spectral peaks (FFT, Hann window, interpolated) and a click detector: for a pure tone at f, the
residual of the second difference, x[n+1] - 2x[n] + x[n-1] + (2 - 2cos w) x[n], is only
quantisation noise; a discontinuity shows as a spike. Then checks the expected test plan:
  A OPL 439.99 Hz both channels; B PCM 1000 Hz left / 1500 Hz right; C speaker 749.96 Hz square;
  D all of them; phase lengths 36 BIOS ticks (1.977 s), gaps 9 ticks (0.494 s).
--seconds N compares the duration with N emulated seconds. Exit status 1 if a check fails.
"""
import cmath
import math
import sys
import wave

TICK = 65536 / 1193182.0  # one BIOS tick in seconds


def fft(x):
    n = len(x)
    if n == 1:
        return x
    even = fft(x[0::2])
    odd = fft(x[1::2])
    t = [cmath.exp(-2j * math.pi * k / n) * odd[k] for k in range(n // 2)]
    return [even[k] + t[k] for k in range(n // 2)] + [even[k] - t[k] for k in range(n // 2)]


def peaks(x, rate, count=4):
    n = 1 << int(math.log2(min(len(x), 32768)))
    m = len(x) // 2 - n // 2
    seg = x[m:m + n]
    mean = sum(seg) / n
    win = [(seg[i] - mean) * (0.5 - 0.5 * math.cos(2 * math.pi * i / n)) for i in range(n)]
    mag = [abs(v) for v in fft(win)[:n // 2]]
    found = []
    order = sorted(range(2, n // 2 - 1), key=lambda k: -mag[k])
    for k in order:
        if mag[k] < mag[order[0]] * 1e-3 or len(found) >= count:
            break
        if mag[k] < mag[k - 1] or mag[k] < mag[k + 1]:
            continue
        if any(abs(k - j) < 6 for j, _, _ in found):
            continue
        a, b, c = (math.log(max(mag[k + d], 1e-12)) for d in (-1, 0, 1))
        delta = 0.5 * (a - c) / (a - 2 * b + c)
        db = 20 * math.log10(mag[k] / mag[order[0]])
        found.append((k, (k + delta) * rate / n, db))
    return [(f, db) for _, f, db in found]


def clicks(x, rate, freq):
    """Max |residual| of the second-difference test for a pure tone, and where (s)."""
    c = 2 - 2 * math.cos(2 * math.pi * freq / rate)
    worst, at = 0.0, 0
    for i in range(1, len(x) - 1):
        e = abs(x[i + 1] - 2 * x[i] + x[i - 1] + c * x[i])
        if e > worst:
            worst, at = e, i
    return worst, at / rate


def periodic(x, period):
    """Max |x[n] - x[n - period]|, and where (index): a signal that repeats every `period` samples
    leaves only noise; a discontinuity shows as a spike."""
    worst, at = 0, 0
    for i in range(period, len(x)):
        e = abs(x[i] - x[i - period])
        if e > worst:
            worst, at = e, i
    return worst, at


def zoh_images(f, src=44100, out=48000, kmax=4):
    """Where a tone at f, played by the DSP at `src` and sampled-and-held at `out` by the core, has
    its images after folding into 0..out/2."""
    res = []
    for k in range(1, kmax + 1):
        for g in (k * src - f, k * src + f):
            g = g % out
            res.append(min(g, out - g))
    return res


def main():
    path = sys.argv[1]
    secs = float(sys.argv[sys.argv.index('--seconds') + 1]) if '--seconds' in sys.argv else None
    w = wave.open(path)
    rate, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
    raw = w.readframes(n)
    assert ch == 2 and width == 2, 'expects 16-bit stereo'
    import array
    a = array.array('h', raw)
    if sys.byteorder == 'big':
        a.byteswap()
    L, R = a[0::2], a[1::2]
    print(f'{path}: {n} frames at {rate} Hz = {n / rate:.4f} s, peak L {max(map(abs, L))} R {max(map(abs, R))}')
    fails = []
    if secs is not None:
        d = n / rate - secs
        print(f'duration vs {secs:g} emulated s: {d * 1000:+.1f} ms')
        if abs(d) > 0.1:
            fails.append('duration')

    # Segments: 10 ms blocks above -50 dBFS, gaps under 100 ms merged.
    blk = rate // 100
    active = []
    for b in range(n // blk):
        s = sum(L[i] * L[i] + R[i] * R[i] for i in range(b * blk, (b + 1) * blk)) / (2 * blk)
        active.append(math.sqrt(s) > 32768 * 10 ** (-50 / 20))
    segs, start, gap = [], None, 0
    for b, on in enumerate(active + [False] * 11):
        if on:
            if start is None:
                start = b
            gap = 0
        elif start is not None:
            gap += 1
            if gap > 10:
                segs.append((start, b - gap + 1))
                start, gap = None, 0
    short = [(b0 * blk / rate, (b1 - b0) * blk / rate) for b0, b1 in segs if (b1 - b0) * blk < rate // 2]
    for t, d in short:
        print(f'short sound at {t:.2f} s ({d * 1000:.0f} ms), ignored (the BIOS POST beep)')
    segs = [(b0, b1) for b0, b1 in segs if (b1 - b0) * blk >= rate // 2]
    print(f'{len(segs)} test segments')

    expect = [
        ('A OPL', {'L': [439.99], 'R': [439.99]}),
        ('B PCM', {'L': [1000.0], 'R': [1500.0]}),
        ('C speaker', {'L': [749.96], 'R': [749.96]}),
        ('D all', {'L': [439.99, 1000.0, 749.96], 'R': [439.99, 1500.0, 749.96]}),
    ]
    if len(segs) != 4:
        fails.append(f'{len(segs)} segments instead of 4')
    prev_end = None
    for i, (b0, b1) in enumerate(segs):
        t0, t1 = b0 * blk / rate, b1 * blk / rate
        gap_s = f', gap before {t0 - prev_end:.3f} s' if prev_end is not None else ''
        print(f'\nsegment {i + 1}: {t0:.3f}-{t1:.3f} s, length {t1 - t0:.3f} s (36 ticks = {36 * TICK:.3f}){gap_s}')
        if abs((t1 - t0) - 36 * TICK) > 0.06:
            fails.append(f'segment {i + 1} length')
        prev_end = t1
        m0, m1 = b0 * blk + rate // 20, b1 * blk - rate // 20  # skip 50 ms at each edge
        name, want = expect[i] if i < len(expect) else ('?', {})
        for cname, x in (('L', L[m0:m1]), ('R', R[m0:m1])):
            rms = math.sqrt(sum(v * v for v in x) / len(x))
            pk = peaks(list(x), rate)
            ps = ', '.join(f'{f:.2f} Hz {db:+.0f} dB' for f, db in pk)
            line = f'  {name} {cname}: rms {20 * math.log10(max(rms, 1e-9) / 32768):6.1f} dBFS, peak {max(map(abs, x))}; peaks {ps}'
            if i == 0:
                worst, at = clicks(x, rate, pk[0][0])
                line += f'\n      click test at {pk[0][0]:.2f} Hz: max residual {worst:.1f} LSB (at {t0 + 0.05 + at:.3f} s)'
                if worst > 0.02 * max(map(abs, x)) + 8:
                    fails.append(f'{name} {cname} discontinuity')
            if i == 1:
                # 1000 and 1500 Hz held at 48 kHz from 44.1 kHz samples repeat every 10 ms
                worst, at = periodic(x, rate // 100)
                line += f'\n      repeat test (10 ms period): max |x[n] - x[n-480]| {worst} LSB (at {t0 + 0.05 + at / rate:.3f} s)'
                if worst > 0.02 * max(map(abs, x)) + 8:
                    fails.append(f'{name} {cname} discontinuity')
            print(line)
            for f in want.get(cname, []):
                if not any(abs(pf - f) < 0.5 and db > -30 for pf, db in pk):
                    fails.append(f'{name} {cname}: no peak at {f} Hz')
            others = [(pf, db) for pf, db in pk if not any(abs(pf - f) < 0.5 for f in want.get(cname, []))]
            if name == 'B PCM':  # the core's sample-and-hold images of the 44.1 kHz DSP output
                imgs = [g for f in want[cname] for g in zoh_images(f)]
                others = [(pf, db) for pf, db in others if not any(abs(pf - g) < 1 for g in imgs)]
            if name == 'C speaker':  # square wave: odd harmonics expected
                others = [(pf, db) for pf, db in others if abs(pf / 749.96 - round(pf / 749.96)) > 0.002]
            if any(db > -40 for _, db in others) and name != 'D all':
                fails.append(f'{name} {cname}: unexpected peak {others}')
    print('\n' + ('PASS' if not fails else 'FAIL: ' + '; '.join(fails)))
    sys.exit(1 if fails else 0)


main()
