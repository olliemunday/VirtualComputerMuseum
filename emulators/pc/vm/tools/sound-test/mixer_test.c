/*
 * Off-line test of the embedded frontend's mixer (external-sources/86Box/src/wasm/wasm_sound.c),
 * compiled together with it against stubs of the core and of the host. See README.md.
 *
 *   quality  A sine at f on the music stream at 44100 / 49716 / 55930 Hz (main stream silent):
 *            fits a sine at f to the 48 kHz output and reports the residual (noise, images,
 *            aliasing, all of it) relative to the tone, the frequency error and the gain.
 *   queue    A 48 kHz 1 kHz sine on the main stream, with a simulated host that plays at
 *            48000 * (1 + skew) frames per real second while the machine runs at `speed` x real
 *            time: reports the host queue at the end, drops, underruns, and the largest
 *            discontinuity in what the host got (second-difference residual, in LSB).
 */
#include <math.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "../../../../../external-sources/86Box/src/wasm/wasm_sound.c"

int sound_is_float    = 1;
int sound_muted       = 0;
int sound_gain        = 0;
int sound_sample_rate = 48000;
int midi_freq         = 44100;
int midi_buf_size     = 4410;

static int rates[I_MAX] = { 48000, 49716, 44100, 44100, 48000, 48000, 55930, 44100 };

void
pclog(const char *fmt, ...)
{
    (void) fmt;
}

int
sound_stream_rate(const uint8_t src)
{
    return (src == I_NORMAL) ? sound_sample_rate : rates[src];
}

/* The host. */
static int16_t *got;
static long     got_n, got_cap;
static double   host_q; /* frames queued */
static int      host_reports;

void
host_audio_open(int rate)
{
    (void) rate;
}

void
host_audio_frames(const int16_t *frames, int count)
{
    if (got_n + count > got_cap) {
        got_cap = (got_n + count) * 2;
        got     = realloc(got, got_cap * 4);
    }
    memcpy(&got[got_n * 2], frames, (size_t) count * 4);
    got_n += count;
    host_q += count;
}

int
host_audio_queued(void)
{
    return host_reports ? (int) host_q : -1;
}

static void
reset_all(void)
{
    memset(streams, 0, sizeof(streams));
    initialized = 0;
    have_tail = xfade_next = dropping = faded_out = 0;
    q_after = -1;
    queue_avg = out_acc = 0;
    stat_dropped = stat_underruns = 0;
    q_target = QUEUE_START;
    q_stable = 0;
    got_n  = 0;
    host_q = 0;
}

/* Sine fit at f (with DC) over got[from..to) of channel c: amplitude and residual RMS. */
static void
fit(double f, long from, long to, int c, double *amp, double *res)
{
    double s[3][3] = { { 0 } }, b[3] = { 0 };
    for (long i = from; i < to; i++) {
        const double v[3] = { sin(2 * M_PI * f * i / OUT_RATE), cos(2 * M_PI * f * i / OUT_RATE), 1 };
        for (int j = 0; j < 3; j++) {
            for (int k = 0; k < 3; k++)
                s[j][k] += v[j] * v[k];
            b[j] += v[j] * got[i * 2 + c];
        }
    }
    /* Solve the 3x3 system (Cramer). */
    double d = s[0][0] * (s[1][1] * s[2][2] - s[1][2] * s[2][1]) - s[0][1] * (s[1][0] * s[2][2] - s[1][2] * s[2][0])
        + s[0][2] * (s[1][0] * s[2][1] - s[1][1] * s[2][0]);
    double x[3];
    for (int j = 0; j < 3; j++) {
        double m[3][3];
        memcpy(m, s, sizeof(m));
        for (int k = 0; k < 3; k++)
            m[k][j] = b[k];
        x[j] = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])) / d;
    }
    double e = 0;
    for (long i = from; i < to; i++) {
        const double p = x[0] * sin(2 * M_PI * f * i / OUT_RATE) + x[1] * cos(2 * M_PI * f * i / OUT_RATE) + x[2];
        e += (got[i * 2 + c] - p) * (got[i * 2 + c] - p);
    }
    *amp = hypot(x[0], x[1]);
    *res = sqrt(e / (to - from));
}

/* Feeds `seconds` of emulated time: the main stream (48 kHz, 960-frame blocks) carries `main_f`
   (0 = silence), the music-type stream `src` carries `f` at its rate in blocks of `blk` frames.
   `step_host` (if not NULL) runs before each main block with the emulated time of that block. */
static void
run(double seconds, double main_f, int src, double f, int blk, double amp, void (*step_host)(void))
{
    static float mb[960 * 2], sb[8192 * 2];
    long         main_pos = 0, s_pos = 0;
    const int    srate    = rates[src];

    inital();
    while (main_pos < (long) (seconds * 48000)) {
        /* Deliver every music block that ends before this main block ends, as the timers do. */
        while (f > 0 && (double) (s_pos + blk) / srate <= (double) (main_pos + 960) / 48000) {
            for (int i = 0; i < blk; i++) {
                const float v = (float) (amp * sin(2 * M_PI * f * (s_pos + i) / srate));
                sb[i * 2]     = v;
                sb[i * 2 + 1] = -v;
            }
            givealbuffer_common(sb, (uint8_t) src, blk * 2);
            s_pos += blk;
        }
        for (int i = 0; i < 960; i++) {
            const float v = main_f > 0 ? (float) (amp * sin(2 * M_PI * main_f * (main_pos + i) / 48000)) : 0.0f;
            mb[i * 2]     = v;
            mb[i * 2 + 1] = v;
        }
        if (step_host)
            step_host();
        givealbuffer_common(mb, I_NORMAL, 960 * 2);
        main_pos += 960;
    }
}

static double speed, skew;

static void
host_plays(void)
{
    /* 20 ms of emulated time took 20 / speed ms of real time; the host played that long. */
    host_q -= 960.0 * (1.0 + skew) / speed;
    if (host_q < 0)
        host_q = 0;
}

static double
max_d2_residual(double f, long from, long to, int c, long *at)
{
    const double k = 2 - 2 * cos(2 * M_PI * f / OUT_RATE);
    double       worst = 0;
    for (long i = from + 1; i < to - 1; i++) {
        const double e = fabs(got[(i + 1) * 2 + c] - 2.0 * got[i * 2 + c] + got[(i - 1) * 2 + c] + k * got[i * 2 + c]);
        if (e > worst) {
            worst = e;
            *at   = i;
        }
    }
    return worst;
}

int
main(void)
{
    int fail = 0;

    printf("quality: sine at f, amplitude 0.5 FS, music-type stream -> 48 kHz output, 4 s, fit over 1-4 s\n");
    printf("  source   f (Hz)   gain (dB)   residual (dB rel. tone)   L/R\n");
    const int    srcs[3]  = { I_WT, I_MUSIC, I_YM2151 }; /* 44100, 49716, 55930 */
    const int    blks[3]  = { WTBUFLEN, MUSICBUFLEN, YM2151BUFLEN };
    const double freqs[6] = { 100, 1000, 5000, 10000, 15000, 18000 };
    for (int s = 0; s < 3; s++)
        for (int k = 0; k < 6; k++) {
            reset_all();
            run(4.0, 0, srcs[s], freqs[k], blks[s], 0.5, NULL);
            double al, rl, ar, rr;
            fit(freqs[k], 48000, got_n, 0, &al, &rl);
            fit(freqs[k], 48000, got_n, 1, &ar, &rr);
            const double gain = 20 * log10(al / (0.5 * 32768));
            const double res  = 20 * log10(fmax(rl, rr) / (al / sqrt(2)));
            printf("  %5d  %7.0f   %+9.3f   %10.1f                  %s\n", rates[srcs[s]], freqs[k], gain, res,
                   fabs(al - ar) < 2 ? "ok" : "MISMATCH");
            /* Audibility bar: everything that is not the tone below -60 dB up to 15 kHz,
               passband within 0.5 dB up to 15 kHz. */
            if (freqs[k] <= 15000 && (res > -60 || fabs(gain) > 0.5))
                fail = 1;
        }

    printf("\nqueue: main stream 1 kHz sine at 48 kHz, 120 s, simulated host (target %d frames at the end, start %d, max %d)\n",
           QUEUE_TARGET, QUEUE_START, QUEUE_TOP);
    printf("  speed  skew     queue at end (target)  dropped  underruns  max click residual (LSB)\n");
    /* underruns: not counting the start (an empty queue filled to the target) */
    const double cases[][2] = { { 1.0, 0.0 }, { 1.0, 0.003 }, { 1.0, -0.003 }, { 1.6, 0.0 }, { 0.7, 0.0 } };
    for (unsigned c = 0; c < sizeof(cases) / sizeof(cases[0]); c++) {
        reset_all();
        host_reports = 1;
        speed        = cases[c][0];
        skew         = cases[c][1];
        run(120.0, 1000, I_MUSIC, 0, MUSICBUFLEN, 0.5, host_plays);
        long         at    = 0;
        const double worst = max_d2_residual(1000, 12000, got_n, 0, &at);
        host_plays(); /* the queue just before the next chunk, as the mixer sees it */
        printf("  %4.1f  %+6.3f   %8.0f (%5d)        %5llu    %5llu      %7.1f (at frame %ld)\n", speed, skew, host_q,
               q_target, (unsigned long long) stat_dropped, (unsigned long long) stat_underruns, worst, at);
        if (speed == 1.0 && (stat_dropped || stat_underruns || (q_target != QUEUE_TARGET) || fabs(host_q - QUEUE_TARGET) > QUEUE_TARGET / 2))
            fail = 1;
        /* A hard cut of this tone would leave up to ~32000 LSB; the crossfade / fade-in keep
           it to the size of one sample step of the tone (2 pi 1000/48000 * 16384 = 2100). */
        if (worst > 2500)
            fail = 1;
    }

    /* Boot: silence while the machine runs at 0.6x (underruns: the target grows, and the
       silence pads the queue up to it), then a tone while it is still slow (0.85x for 1.5 s,
       a 225 ms deficit): the tone must play without an underrun. Then silence at full
       speed brings the queue back down to the target at once. */
    {
        reset_all();
        host_reports = 1;
        skew         = 0.0;
        speed        = 0.6;
        run(4.0, 0, I_MUSIC, 0, MUSICBUFLEN, 0.5, host_plays);
        const unsigned long long u0 = stat_underruns;
        const double q0 = host_q;
        const int    t0 = q_target;
        speed = 0.85;
        run(1.5, 1000, I_MUSIC, 0, MUSICBUFLEN, 0.5, host_plays);
        const unsigned long long u1 = stat_underruns - u0;
        speed = 1.0;
        run(30.0, 1000, I_MUSIC, 0, MUSICBUFLEN, 0.5, host_plays);
        const unsigned long long u2 = stat_underruns - u0 - u1;
        const double q2 = host_q;
        run(5.0, 0, I_MUSIC, 0, MUSICBUFLEN, 0.5, host_plays);
        printf("\nboot: silence at 0.6x: %llu underruns, target %d, queue %.0f; tone at 0.85x 1.5 s: %llu underruns;"
               " tone 30 s at 1x: %llu underruns, queue %.0f; then 5 s silence: target %d, queue %.0f\n",
               u0, t0, q0, u1, u2, q2, q_target, host_q);
        if (u1 || u2 || (t0 < QUEUE_TOP) || (q0 < QUEUE_TOP - 2000) || (fabs(host_q - q_target) > 2000))
            fail = 1;
    }
    host_reports = 0;

    /* Cost, worst case: main stream and OPL both sounding, and a host queue held off the target
       so the rate correction is on and the main stream goes through the sinc filter too. */
    reset_all();
    host_reports = 1;
    speed        = 1.0;
    skew         = 0.004;
    const clock_t t0 = clock();
    run(60.0, 1000, I_MUSIC, 440, MUSICBUFLEN, 0.3, host_plays);
    const double cpu = (double) (clock() - t0) / CLOCKS_PER_SEC;
    printf("\ncost: 60 s of main + OPL streams, both resampled: %.1f ms CPU = %.3f%% of real time\n", cpu * 1000,
           cpu / 60 * 100);
    reset_all();
    host_reports = 0;
    const clock_t t1 = clock();
    run(60.0, 1000, I_MUSIC, 440, MUSICBUFLEN, 0.3, NULL);
    const double cpu1 = (double) (clock() - t1) / CLOCKS_PER_SEC;
    printf("cost: the same with no host queue (main stream copied, OPL resampled): %.1f ms CPU = %.3f%%\n",
           cpu1 * 1000, cpu1 / 60 * 100);
    reset_all();
    sound_muted       = 1;
    const clock_t t2  = clock();
    run(60.0, 1000, I_MUSIC, 440, MUSICBUFLEN, 0.3, NULL);
    const double cpu2 = (double) (clock() - t2) / CLOCKS_PER_SEC;
    sound_muted       = 0;
    printf("cost: the same muted (test signal generation and ring writes only): %.1f ms CPU = %.3f%%\n",
           cpu2 * 1000, cpu2 / 60 * 100);
    printf("      => mixing alone: %.3f%% (both resampled), %.3f%% (main copied)\n", (cpu - cpu2) / 60 * 100,
           (cpu1 - cpu2) / 60 * 100);

    printf("\n%s\n", fail ? "FAIL" : "PASS");
    return fail;
}
