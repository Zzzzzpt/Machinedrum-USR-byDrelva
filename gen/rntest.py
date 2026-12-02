"""EFX-RN in the simulator: the notes of the strings, ring time, HOLD, DAMP, TRK, MIX, level, cycles.
Run from the repository root: python gen/rntest.py gen"""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T
from usr_sim import R6, R7
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
U = lambda v: int(v / 128 * 8388608)
Z = [0.0] * 32
class RN(T.M):
    def __init__(self):
        super().__init__('usr/EFXs/EFX-RN_Ressonator/efx_rn', track=14)
        c = self.c; c.y[0x7F0] = 0x700; c.y[0x701] = 0x720; c.y[0x702] = 0x740; c.y[0x703] = 0x760
        for i in range(1536): c.y[0x40000 + 1536 * 14 + i] = (i * 7919 * 4099) & 0xFFFFFF       # junk left by another machine
    def run(self, src, which=0):
        c = self.c
        for k, base in enumerate((0x720, 0x740, 0x760)):
            for i in range(32): c.y[base + i] = int(max(-1, min(0.999, src[i] if k == which else 0)) * 0x7FFFFF) & 0xFFFFFF
        for i in range(32): c.y[R7 + i] = int(max(-1, min(0.999, src[i] if which == 3 else 0)) * 0x7FFFFF) & 0xFFFFFF
        return [s24(u) for u in self.block(False)]
def click(b): return [0.3 if (b == 10 and i < 6) else 0.0 for i in range(32)]
def kick(n):
    t = n / 44100; ph = 2 * math.pi * (48 * t + 170 * 0.018 * (1 - math.exp(-t / 0.018)))
    return 0.85 * math.sin(ph) * math.exp(-t / 0.11) * min(1, n / 40)
def play(blocks, f=98.0, chrd=10, dec=90, damp=0, dtun=0, inn=127, mix=127, trk=0, src=click, which=0):
    m = RN(); m.p([T.P(f), chrd, U(dec), U(damp), U(dtun), U(inn), U(mix), trk]); m.call('INIT'); out = []
    for b in range(blocks): out += m.run(src(b), which)
    return np.array(out), m
def peaks(a, n=3, lo=60):
    w = np.abs(np.fft.rfft(a * np.hanning(len(a)))); fr = np.fft.rfftfreq(len(a), 1 / 44100); res = []
    w[fr < lo] = 0
    for _ in range(n):
        i = int(np.argmax(w)); p = i + 0.5 * (w[i - 1] - w[i + 1]) / (w[i - 1] - 2 * w[i] + w[i + 1]); res.append(p * 44100 / len(a))
        w[max(0, i - 6):i + 7] = 0
    return sorted(res)
def t60(a, start):
    e = np.array([np.sqrt((a[i:i + 2205] ** 2).mean()) for i in range(start, len(a) - 2205, 2205)])
    e = e[e > 1e-6]; db = 20 * np.log10(e); k = np.arange(len(db)) * 0.05
    sl = np.polyfit(k[:max(4, len(k))], db[:max(4, len(k))], 1)[0]; return -60 / sl if sl < 0 else float('inf')
if __name__ == '__main__':
    ok = True; worst = 0
    names = ['UNIS', 'OCT', '5TH', '4TH', 'MIN', 'MAJ']; ratios = [(1, 1), (2, 1), (2 ** (7 / 12), 2), (2 ** (5 / 12), 2), (2 ** (3 / 12), 2 ** (7 / 12)), (2 ** (4 / 12), 2 ** (7 / 12))]
    def fold(f):
        while f < 86.6: f *= 2
        return f
    for f in (49.0, 98.0, 220.0):
        for ci in range(6):
            a, m = play(2800, f=f, chrd=ci * 22 + 5, dec=110); worst = max(worst, m.worst)
            want = sorted(set(round(fold(x), 2) for x in (f, f * ratios[ci][0], f * ratios[ci][1])))
            w = np.abs(np.fft.rfft(a[8000:8000 + 65536] * np.hanning(65536))); fr = np.fft.rfftfreq(65536, 1 / 44100); cents = []
            for x in want:
                sel = (fr > x * 0.97) & (fr < x * 1.03); i = int(np.argmax(np.where(sel, w, 0)))
                p = i + 0.5 * (w[i - 1] - w[i + 1]) / (w[i - 1] - 2 * w[i] + w[i + 1]); cents.append(1200 * math.log2(p * 44100 / 65536 / x))
            good = max(map(abs, cents)) < 4 and np.abs(a).max() < 1
            if ci in (0, 2) or not good: print('%5.1f Hz %-4s: strings at %s Hz, off by %s cents, peak %.2f%s' % (f, names[ci], ' '.join('%.1f' % x for x in want), ' '.join('%+.1f' % c for c in cents), np.abs(a).max(), '' if good else '  <-- OFF'))
            ok &= good
    for dec in (0, 40, 80, 110):
        for f in (98.0, 392.0):
            a, m = play(int((0.5 + 2.2 * 0.164 * 133 ** (dec / 126)) * 44100 / 32) + 60, f=f, chrd=5, dec=dec)
            got = t60(a, 2000); want = 0.164 * 133 ** (dec / 126)
            print('DEC %3d at %3.0f Hz: T60 %.2f s (want %.2f)' % (dec, f, got, want)); ok &= -0.3 < got / want - 1 < 0.1
    a, m = play(14000, dec=127, src=lambda b: click(b) if b < 400 else [0.5] * 32)   # HOLD: later input is ignored
    print('HOLD: nothing gets in, peak %.4f' % np.abs(a).max()); ok &= np.abs(a).max() < 1e-4
    m = RN(); p = [T.P(98.0), 5, U(100), 0, 0, U(127), U(127), 0]; m.p(p); m.call('INIT'); out = []
    for b in range(14000):
        if b == 300: p[2] = U(127); m.p(p)
        out += m.run(click(b))
    a = np.array(out); l1, l2 = np.abs(a[44100:48510]).max(), np.abs(a[9 * 44100:9 * 44100 + 4410]).max()
    print('HOLD after a hit: level at 1 s %.3f, at 9 s %.3f' % (l1, l2)); ok &= l2 > 0.3 * l1 and l1 > 0.01
    cen = []
    for damp in (0, 64, 127):
        a, m = play(1500, damp=damp, chrd=5, dec=100); seg = a[12000:28000]; w = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))); fr = np.fft.rfftfreq(len(seg), 1 / 44100)
        cen.append((w * fr).sum() / w.sum()); pk = peaks(a[8000:40000], 1)[0]
        print('DAMP %3d: centre %.0f Hz, root %.2f Hz (%+.1f cents)' % (damp, cen[-1], pk, 1200 * math.log2(pk / 98)))
        ok &= abs(1200 * math.log2(pk / 98)) < 4
    ok &= cen[0] > cen[1] > cen[2]
    for trk in range(4):
        row = []
        for which in range(4):
            a, m = play(300, trk=32 * trk + 5, which=which, chrd=5); row.append(np.abs(a[1000:]).max())
        print('TRK %dBK hears: %s' % (trk + 1, ' '.join('%.3f' % x for x in row)))
        ok &= row[trk] > 0.01 and all(x < 1e-4 for k, x in enumerate(row) if k != trk)
    sine = lambda b: [0.4 * math.sin(2 * math.pi * 300 * (32 * b + i) / 44100) for i in range(32)]
    a, m = play(300, mix=0, src=sine); ref = np.array(sum((sine(b) for b in range(300)), []))
    err = np.abs(a[2000:] - ref[2000:]).max(); print('MIX 0 = the source: error %.5f' % err); ok &= err < 2e-3
    kk = lambda b: [kick((32 * b + i) % 19200) for i in range(32)]                # a kick every 0.435 s (138 BPM)
    a, m = play(8000, f=98.0, chrd=55, dec=115, damp=30, dtun=40, inn=64, src=kk); worst = max(worst, m.worst)
    full = (np.abs(a) > 0.999).mean(); print('kick at 138 BPM, DEC 115, IN 64: peak %.2f, RMS %.3f, %.2f %% at full scale' % (np.abs(a).max(), a[44100:].std(), 100 * full)); ok &= full < 0.01
    a, m = play(100, src=lambda b: Z); print('junk in the memory, no source: peak %.5f' % np.abs(a).max()); ok &= np.abs(a).max() < 1e-4
    print('worst %d cycles (x 1.45 = %d clocks, limit 3951)' % (worst, round(worst * 1.45))); ok &= worst * 1.45 < 3951
    print('ALL OK' if ok else 'SOMETHING IS OFF')
