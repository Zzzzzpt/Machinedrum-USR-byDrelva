"""Tests EFX-EC 0.6 (DAMP, LOW, HOLD, FEEL; output smoothed twice) against 0.4 in usr/archive (run from the repository root)."""
import sys, math, os
sys.path.insert(0, 'tools')
if not os.path.exists('usr/archive/drv_ec_v04'):
    sys.exit('ec4test.py compares EFX-EC with its old 0.4 in usr/archive, which is not in this copy. Current EC test: python gen/ectest.py gen')
import numpy as np
from usr_sim import load, BASE, R6, R7, SYM
import dsp56k

def q(x): return int(min(0x7FFFFF, round(x * 8388608)))
SR = 44100; BPB = 600                      # 600 blocks a beat = 138 BPM

class Echo:
    def __init__(self, stem='usr/EFXs/EFX-EC_Dirty_Echo/drv_ec', track=14):
        d, w, L, rel, imp = load(stem + '.asm56k', stem + '.json')
        for i in rel: w[i] = (w[i] + BASE) & 0xFFFFFF
        for i, s in imp: w[i] = (w[i] + SYM[s]) & 0xFFFFFF
        self.n = len(w); self.L = L; c = self.c = dsp56k.DSP(); self.track = track
        for i, x in enumerate(w): c.p[BASE + i] = x
        for i in range(1536): c.y[SYM[6] + 1536 * track + i] = (i * 7919 * 4099) & 0xFFFFFF
        c.y[0x7F0] = 0x700; c.y[0x701] = 0x720
        self.worst = 0; self.set(); self.call('INIT')
    def call(self, name):
        c = self.c; c.r[6] = R6; c.r[7] = R7; c.r[1] = self.track; c.m = [0xFFFFFF] * 8; c.m[7] = 0x1F
        n = c.cycles; c.run(BASE + self.L[name]); return c.cycles - n
    def set(self, time=80, fb=64, lofi=0, driv=32, damp=0, low=0, hold=0, feel=0):
        """Raw MD values 0...127, as on the unit."""
        for i, v in enumerate([time, q(fb / 127), lofi, q(driv / 127), q(damp / 127), q(low / 127), hold, feel]):
            self.c.y[R6 + 1 + i] = v
    def block(self, inp, trig=False):
        for i in range(32): self.c.y[0x720 + i] = int(max(-1, min(1, inp[i])) * 0x7FFFFF) & 0xFFFFFF
        cy = self.call('TRIG') if trig else 0
        cy += self.call('RENDER'); self.worst = max(self.worst, cy)
        out = []
        for i in range(32):
            v = self.c.y.get(R7 + i, 0); out.append((v - (1 << 24) if v & 0x800000 else v) / (1 << 23))
        return out
    def g(self, k): return self.c.y.get(R6 + k, 0)

def run(e, src, changes=None):
    out = []
    for b in range(len(src) // 32):
        if changes and b in changes: e.set(**changes[b])
        out += e.block(src[32 * b:32 * b + 32], trig=b % BPB == 0)
    return np.array(out)

def click(beats=10, at=4, f=440, dec=120):
    s = [0.0] * (beats * BPB * 32); o = at * BPB * 32
    for i in range(1200): s[o + i] = 0.8 * math.sin(2 * math.pi * f * i / SR) * math.exp(-i / dec)
    return s, o

def noise_burst(beats=14, at=4):
    rng = np.random.default_rng(1); s = [0.0] * (beats * BPB * 32); o = at * BPB * 32
    for i in range(2000): s[o + i] = 0.6 * rng.uniform(-1, 1) * math.exp(-i / 600)
    return s, o

def band(x, lo, hi):
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2; f = np.fft.rfftfreq(len(x), 1 / SR)
    return X[(f >= lo) & (f < hi)].sum()

def centroid(x):
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)))); f = np.fft.rfftfreq(len(x), 1 / SR)
    return (X * f).sum() / max(X.sum(), 1e-12)

fails = []
def check(ok, what):
    print(('  ok  ' if ok else '  FAIL ') + what)
    if not ok: fails.append(what)

if __name__ == '__main__':
    print('1. v0.6 against v0.4 (knobs at 0): same repeats under 1 kHz, the bright images of the word rate gone')
    for kw in (dict(time=48, fb=90), dict(time=112, fb=110, lofi=6)):
        rng = np.random.default_rng(2); beat_ = BPB * 32
        s = [0.0] * (8 * beat_); o = 2 * beat_
        for i in range(3000): s[o + i] = 0.5 * math.sin(2 * math.pi * 300 * i / SR) * math.exp(-i / 900) + 0.15 * rng.uniform(-1, 1) * math.exp(-i / 200)
        new = run(Echo(), s, {0: kw}); old = Echo('usr/archive/drv_ec_v04/drv_ec'); old.set(**kw); ref = run(old, s)
        lo = 10 * math.log10(band(new[o:], 100, 1000) / band(ref[o:], 100, 1000))
        hi = 10 * math.log10(band(new[o:], 5000, 20000) / band(ref[o:], 5000, 20000))
        check(abs(lo) < 2.5 and hi < -8, '%s: 100 Hz-1 kHz %+.1f dB, 5-20 kHz %+.1f dB against v0.4' % (kw, lo, hi))

    print('2. FEEL: first repeat (138 BPM, beat 434.8 ms)')
    beat = BPB * 32
    for time, name in ((16, '1/16'), (48, '1/8'), (80, '3/16'), (112, '1/4')):
        row = []
        for feel, mul in ((0, 1), (60, 2 / 3), (100, 1.5)):
            e = Echo(); s, o = click(); out = run(e, s, {0: dict(time=time, fb=40, feel=feel)})
            T = int(beat * (time // 32 + 1) / 4 * mul); env = np.abs(out[o:])
            k = int(np.argmax(env[T - 1500:T + 3000])) + T - 1500
            row.append('%5.1f/%5.1f' % (k / 44.1, T / 44.1)); check(abs(k - T) < 0.03 * T + 150, '%s feel %d: %.1f ms, wanted %.1f (D %d)' % (name, feel, k / 44.1, T / 44.1, e.g(12)))

    print('3. DAMP: repeats darken each round (1/8, FB 100)')
    T = beat // 2
    for damp in (0, 64, 127):
        e = Echo(); s, o = noise_burst(); out = run(e, s, {0: dict(time=48, fb=100, damp=damp)})
        cs = [centroid(out[o + r * T:o + r * T + 3000]) for r in (1, 2, 4)]
        print('    DAMP %3d: centroid round 1/2/4 %5.0f %5.0f %5.0f Hz' % (damp, *cs))
        if damp: check(cs[2] < cs[0], 'DAMP %d darkens' % damp)

    print('4. LOW: the lows thin out each round (110 Hz + noise, 1/8, FB 100)')
    for low in (0, 64, 127):
        e = Echo(); s, o = noise_burst()
        for i in range(4000): s[o + i] += 0.5 * math.sin(2 * math.pi * 110 * i / SR) * math.exp(-i / 2000)
        out = run(e, s, {0: dict(time=48, fb=100, low=low)})
        r = [10 * math.log10(band(out[o + k * T:o + k * T + 4000], 60, 200) / max(band(out[o + k * T:o + k * T + 4000], 1000, 4000), 1e-15)) for k in (1, 2, 4)]
        print('    LOW %3d: lows vs mids round 1/2/4 %+5.1f %+5.1f %+5.1f dB' % (low, *r))
        if low: check(r[2] < r[0] - 3, 'LOW %d thins the lows' % low)
    e = Echo(); s, o = noise_burst(16); out = run(e, s, {0: dict(time=48, fb=100, low=127), 6 * BPB: dict(time=48, fb=100, low=0)})
    tail = out[-BPB * 32:]
    check(abs(tail.mean()) < 1e-3, 'LOW back to 0: no DC left (mean %.1e)' % tail.mean())

    print('5. HOLD: the loop keeps going and new sound does not go in')
    e = Echo(); s, o = click(beats=30, at=4)
    for i in range(1200): s[o + 6 * beat + i] = 0.8 * math.sin(2 * math.pi * 1500 * i / SR) * math.exp(-i / 120)  # a second click while holding
    out = run(e, s, {0: dict(time=48, fb=90), 4 * BPB + BPB // 4: dict(time=48, fb=90, hold=100)})
    a = np.abs(out[o + 2 * beat:o + 3 * beat]).max(); b = np.abs(out[o + 20 * beat:o + 21 * beat]).max()
    check(abs(20 * math.log10(b / a)) < 0.5, 'loop level after 18 beats: %+.2f dB' % (20 * math.log10(b / a)))
    seg = out[o + 8 * beat:o + 9 * beat]
    check(band(seg, 1300, 1700) < 0.05 * band(seg, 300, 600), 'the click played while holding stays out')
    e2 = Echo(); out2 = run(e2, s, {0: dict(time=48, fb=90), 4 * BPB + BPB // 4: dict(time=48, fb=90, hold=100), 22 * BPB: dict(time=48, fb=90, hold=0)})
    check(np.abs(out2[-beat:]).max() < 0.3 * np.abs(out2[o + 20 * beat:o + 21 * beat]).max(), 'HOLD off: the loop fades again')

    print('6. worst case: everything up, loud input')
    e = Echo(); s = [0.9 * math.sin(2 * math.pi * 110 * i / SR) for i in range(6 * beat)] + [0.0] * (20 * beat)
    out = run(e, s, {0: dict(time=127, fb=127, lofi=16, driv=127, damp=127, low=127, feel=100)})
    check(np.isfinite(out).all() and np.abs(out).max() <= 1.0, 'peak %.2f, last beat %.3f' % (np.abs(out).max(), np.abs(out[-beat:]).max()))
    worst = 0
    for kw in (dict(time=0, lofi=0, damp=127, low=127), dict(time=127, feel=100, damp=127, low=127), dict(time=0, feel=60, damp=64, low=64)):
        e = Echo(); s, o = noise_burst(8); run(e, s, {0: kw}); worst = max(worst, e.worst)
    v3 = Echo('usr/archive/drv_ec_v03/drv_ec'); s, o = noise_burst(8); run(v3, s);
    print('    cycles: v0.6 worst %d, v0.3 %d (limit 3951); words %d' % (worst, v3.worst, Echo().n))
    print('ALL OK' if not fails else '%d FAIL' % len(fails))
