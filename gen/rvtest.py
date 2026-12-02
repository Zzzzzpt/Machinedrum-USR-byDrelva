"""EFX-RV v0.2 in the simulator. L1 ... L4 = four, three, two, one track back (the order on the unit since
2026-11-12); set(l=...) takes the levels as (1 back, 2 back, 3 back, 4 back). Run from the repository root."""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T
from usr_sim import R7, SYM
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
def q(x): return int(min(x, 0.9999999) * 0x7FFFFF)
class Rev(T.M):
    def __init__(self):
        super().__init__('usr/EFXs/EFX-RV_Dirty_Reverb/efx_rv', track=15)
        c = self.c; c.y[0x7F0] = 0x700; c.y[0x701] = 0x720; c.y[0x702] = 0x740; c.y[0x703] = 0x760
        for i in range(1536): c.y[SYM[6] + 1536 * 15 + i] = (i * 7919 * 4099) & 0xFFFFFF   # junk, as on the unit
    def set(self, l=(1, 0, 0, 0), size=64, dec=0.63, tone=0.5, dirt=0.25):
        self.p([q(l[3]), q(l[2]), q(l[1]), q(l[0]), size, q(dec), q(tone), q(dirt)])     # L1 = 4 back ... L4 = 1 back
    def blockin(self, ins):                       # ins: four lists of 32 samples, 1...4 back
        c = self.c
        for k, base in enumerate((0x720, 0x740, 0x760)):
            for i in range(32): c.y[base + i] = int(max(-1, min(0.999, ins[k][i])) * 0x7FFFFF) & 0xFFFFFF
        for i in range(32): c.y[R7 + i] = int(max(-1, min(0.999, ins[3][i])) * 0x7FFFFF) & 0xFFFFFF
        return [s24(u) for u in self.block(False)]

def hit(n, f=600.0):
    return [0.8 * math.sin(2 * math.pi * f * i / 44100) * math.exp(-i / 300) for i in range(n)]

if __name__ == '__main__':
    import usr_sim
    ok = True; t60s = {}
    d, w, L, rel, imp = usr_sim.load('usr/EFXs/EFX-RV_Dirty_Reverb/efx_rv.asm56k', 'usr/EFXs/EFX-RV_Dirty_Reverb/efx_rv.json'); print('words', len(w))
    for name, kw in (('S, DEC 0.63', dict(size=30)), ('M', {}), ('XL', dict(size=120)), ('M DEC max', dict(dec=1.0)), ('M DEC 0', dict(dec=0.0)),
                     ('M dark', dict(tone=0.0)), ('M DIRT max', dict(dirt=1.0)), ('XS', dict(size=0))):
        r = Rev(); r.set(**kw); r.call('INIT')
        src = [0.0] * (32 * 2500); h = hit(2000)
        src[32 * 10:32 * 10 + 2000] = h
        out = []
        for b in range(2500):
            s = src[32 * b:32 * b + 32]; out += r.blockin([s, [0] * 32, [0] * 32, [0] * 32])
        a = np.array(out); e = np.abs(a); pk = e.max()
        win = 441; env = [e[i:i + win].max() for i in range(0, len(a) - win, win)]
        i0 = int(np.argmax(env)); t60 = next((k for k in range(i0, len(env)) if env[k] < pk / 1000), None)
        sp = np.abs(np.fft.rfft(a[32 * 10:32 * 10 + 16384] * np.hanning(16384))); fr = np.fft.rfftfreq(16384, 1 / 44100)
        cen = (sp * fr).sum() / sp.sum()
        t60s[name] = (t60 - i0) / 100 if t60 else 99; ok &= bool(np.abs(a[:32 * 10]).max() < 1e-6) and pk > 0.05
        print('%-12s peak %.3f  -60 dB after %s  centroid %5.0f Hz  cycles %d  silent before: %s' % (
            name, pk, ('%.2f s' % ((t60 - i0) / 100)) if t60 else '> %.1f s' % ((len(env) - i0) / 100), cen, r.worst, bool(np.abs(a[:32 * 10]).max() < 1e-6)))
    # all four tracks at full level, loud noise: does it stay bounded?
    r = Rev(); r.set(l=(1, 1, 1, 1), dec=1.0, dirt=1.0); r.call('INIT')
    rng = np.random.default_rng(1); out = []
    for b in range(15000):                        # 0.7 s of noise, then 10 s of silence
        n = rng.uniform(-0.9, 0.9, (4, 32)) if b < 1000 else np.zeros((4, 32))
        out += r.blockin([list(x) for x in n])
    a = np.array(out); print('4 tracks of loud noise, DEC and DIRT max, then 10 s of silence: peak %.3f, last 0.2 s peak %.4f, cycles %d' % (np.abs(a).max(), np.abs(a[-8820:]).max(), r.worst))
    ok &= np.abs(a[-8820:]).max() < 0.01                       # it always dies away (2-3 s stuck at full scale first)
    # each of the four inputs is heard
    for k in range(4):
        r = Rev(); r.set(l=tuple(1.0 if j == k else 0.0 for j in range(4))); r.call('INIT'); out = []
        for b in range(600):
            ins = [[0.0] * 32 for _ in range(4)]
            if 10 <= b < 70: ins[k] = hit(32 * 60)[32 * (b - 10):32 * (b - 9)]
            out += r.blockin(ins)
        print('only %d back (L%d): reverb peak %.3f' % (k + 1, 4 - k, max(map(abs, out)))); ok &= max(map(abs, out)) > 0.05
    ok &= t60s['M DEC 0'] < t60s['M'] < t60s['M DEC max']
    print('ALL OK' if ok else 'SOMETHING IS OFF')
