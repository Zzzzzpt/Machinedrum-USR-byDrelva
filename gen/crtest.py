"""EFX-CR in the simulator: clean when off, BITS levels, RATE hold, MIX, TRK, ENV on the hit, no DC, cycles.
Run from the repository root: python gen/crtest.py gen"""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import os, numpy as np, spread_test as T
STEM = os.environ.get('CR_STEM', 'usr/EFXs/EFX-CR_Crusher/efx_cr')                # usr/EFXs/EFX-CL_Crusher_Lite/efx_cl: the lite one
from usr_sim import R6, R7
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
U = lambda v: int(v / 128 * 8388608)                      # unipolar setting
BI = lambda v: int((v - 64) / 64 * 8388608) & 0xFFFFFF     # bipolar setting, 64 = 0

class CR(T.M):
    def __init__(self):
        super().__init__(STEM, track=14)
        c = self.c; c.y[0x7F0] = 0x700; c.y[0x701] = 0x720; c.y[0x702] = 0x740; c.y[0x703] = 0x760
    def run(self, ins, trig=False):
        c = self.c
        for k, base in enumerate((0x720, 0x740, 0x760)):
            for i in range(32): c.y[base + i] = int(max(-1, min(0.999, ins[k][i])) * 0x7FFFFF) & 0xFFFFFF
        for i in range(32): c.y[R7 + i] = int(max(-1, min(0.999, ins[3][i])) * 0x7FFFFF) & 0xFFFFFF
        return [s24(u) for u in self.block(trig)]

Z = [0.0] * 32
def sine(f, b, a=0.5): return [a * math.sin(2 * math.pi * f * (32 * b + i) / 44100) for i in range(32)]
#        TRK BITS  RATE  DRIV TONE    MIX     ENV     DEC
CLEAN = [0, 0, 0, 0, U(127), U(127), BI(64), U(50)]
def render(p, f=220, which=0, blocks=300, trigs=(), a=0.5):
    m = CR(); m.call('INIT'); m.p(p); out = []; inn = []
    for b in range(blocks):
        s = sine(f, b, a); ins = [Z, Z, Z, Z]; ins[which] = s
        out += m.run(ins, b in trigs); inn += s
    return np.array(out), np.array(inn), m.worst
db = lambda x: 20 * math.log10(x + 1e-12)
ok = True; worst = 0

o, i, w = render(CLEAN); worst = max(worst, w)
err = np.sqrt(((o - i) ** 2).mean()) / np.sqrt((i ** 2).mean())
print('clean: error %.1f dB under the signal' % db(err)); ok &= db(err) < -80

prev = None
for bits in (0, 32, 64, 96, 127):
    p = list(CLEAN); p[1] = U(bits)
    o, i, w = render(p, f=5, blocks=600, a=0.99); worst = max(worst, w)
    lv = len(np.unique(np.round(o[2000:] * 2 ** 18)))
    nb = 16 - 14 * bits / 128
    g = (o @ i) / (i @ i); e = db(np.sqrt(((o - g * i) ** 2).mean()))
    want_e = -6.02 * nb - 4.8                      # a rounding quantiser, step 2^(1 - nb)
    print('BITS %3d: %.1f bits, %5d levels, error %.1f dB (a plain %.1f-bit quantiser: %.1f)' % (bits, nb, lv, e, nb, want_e))
    if bits == 64: ok &= abs(lv / 513 - 1) < 0.05
    if bits: ok &= abs(e - want_e) < 4
    if prev is not None: ok &= e > prev + 10
    prev = e
for rate in (0, 32, 64, 96, 127):
    p = list(CLEAN); p[2] = U(rate)
    o, i, w = render(p, f=97, blocks=300); worst = max(worst, w)
    ch = np.count_nonzero(np.abs(np.diff(o[1000:])) > 1e-5) / (len(o[1000:]) / 44100)
    want = 44100 * 2 ** (-math.log2(44100 / 500) * rate / 128)
    print('RATE %3d: holds change %6.0f times a second (about %.0f)' % (rate, ch, want))
    ok &= abs(ch / want - 1) < 0.1

p = list(CLEAN); p[1] = U(127); p[2] = U(127); p[5] = 0
o, i, w = render(p); print('MIX 0 = dry: %s' % np.allclose(o, i, atol=2e-6)); ok &= np.allclose(o, i, atol=2e-6)

for trk in range(4):
    row = []
    for which in range(4):
        p = list(CLEAN); p[0] = 16 * trk + 5
        o, i, w = render(p, which=which, blocks=100); row.append(db(np.sqrt((o[-2000:] ** 2).mean()) / np.sqrt((i[-2000:] ** 2).mean())))
    print('TRK %d BK hears: %s' % (trk + 1, ' '.join('%6.1f' % x for x in row)))
    ok &= row[trk] > -0.5 and all(x < -100 for k, x in enumerate(row) if k != trk)

# ENV +: crushed on the hit, clean again after DEC; ENV -: clean on the hit
for env, base in ((127, 0), (0, 127)):
    p = list(CLEAN); p[1] = U(base); p[2] = U(base); p[6] = BI(env); p[7] = U(40)
    o, i, w = render(p, f=150, blocks=1400, trigs=(10,)); worst = max(worst, w)
    e = lambda a, b: db(np.sqrt(((o[a:b] - i[a:b]) ** 2).mean()) / np.sqrt((i[a:b] ** 2).mean()))
    hit, late = e(32 * 11, 32 * 30), e(32 * 1300, 32 * 1400)
    print('ENV %3d over BITS/RATE %3d: error on the hit %.1f dB, 1 s later %.1f dB' % (env, base, hit, late))
    ok &= (hit > -15 and late < -80) if env == 127 else (hit < late - 20)

# DRIV: soft clip, then folds (more harmonics), level kept within a few dB
def harm(o, f):                                   # share of the energy above the fundamental
    x = o[-8192:] * np.hanning(8192); X = np.abs(np.fft.rfft(x)) ** 2; k = int(round(f * 8192 / 44100))
    return 10 * math.log10(X[k + 3:].sum() / X[k - 2:k + 3].sum() + 1e-12)
prev_h = -999; FB = 41 * 44100 / 8192            # on an FFT bin
for drv in (0, 32, 64, 96, 127):
    p = list(CLEAN); p[3] = U(drv)
    o, i, w = render(p, f=FB, blocks=400, a=0.35); worst = max(worst, w)
    lvl = db(np.sqrt((o[-8000:] ** 2).mean()) / np.sqrt((i[-8000:] ** 2).mean())); h = harm(o, FB)
    print('DRIV %3d: level %+.1f dB, harmonics %+.1f dB under the fundamental' % (drv, lvl, h))
    if 'efx_cl' in STEM:                          # lite: a hard clip, which a -9 dBFS tone only reaches near the top
        ok &= abs(lvl) < 3 and (drv < 127 or h > -30)
    else:
        ok &= abs(lvl) < 3 and (drv == 0 or h > prev_h - 1)
    prev_h = h
    if drv == 0: ok &= h < -80

# RATE jitter: hold lengths spread at RATE 96, none at RATE 0
for rate in (0, 96):
    p = list(CLEAN); p[2] = U(rate)
    o, i, w = render(p, f=97, blocks=400)
    ch = np.flatnonzero(np.abs(np.diff(o[1000:])) > 1e-5); L = np.diff(ch)
    print('RATE %3d: hold %.1f samples, spread %.0f %%' % (rate, L.mean(), 100 * L.std() / L.mean()))
    ok &= (L.std() / L.mean() > 0.12) if rate else (L.std() < 0.2)

# dither: a quiet tone under half a 4-bit step vanishes without it, survives with it (1BKD)
for trkv, name in ((5, '1 BK'), (16 * 4 + 5, '1BKD')):
    p = list(CLEAN); p[0] = trkv; p[1] = U(110)              # about 4 bits
    o, i, w = render(p, f=220, blocks=400, a=0.02); worst = max(worst, w)
    g = (o[-8000:] @ i[-8000:]) / (i[-8000:] @ i[-8000:])
    print('%s, a -34 dBFS tone at 4 bits: comes through at %+.1f dB' % (name, db(abs(g))))
    ok &= (abs(g) < 0.05) if name == '1 BK' else (abs(g) > 0.5)

dc = 0
for p in ([0, U(127), U(127), U(127), U(60), U(127), BI(127), U(127)], [0, U(100), U(90), 0, U(127), U(127), BI(0), U(10)]):
    m = CR(); m.call('INIT'); m.p(p)
    for b in range(200): dc = max(dc, max(abs(x) for x in m.run([Z, Z, Z, Z], b % 50 == 0)))
print('silence in, worst out %.2e' % dc); ok &= dc < 1e-4
print('worst %d cycles' % worst)
print('ALL OK' if ok else 'SOMETHING IS OFF')
