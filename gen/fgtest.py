"""EFX-FG in the simulator: the three modes, unity when open, TRK picks the track, envelope rise and fall, cycles.
Run from the repository root: python gen/fgtest.py gen"""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T
from usr_sim import R6, R7
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
U = lambda v: int(v / 128 * 8388608)                      # unipolar setting
BI = lambda v: int((v - 64) / 64 * 8388608) & 0xFFFFFF     # bipolar setting, 64 = 0

class FG(T.M):
    def __init__(self):
        super().__init__('usr/EFXs/EFX-FG_Groove_Filter/efx_fg', track=14)
        c = self.c; c.y[0x7F0] = 0x700; c.y[0x701] = 0x720; c.y[0x702] = 0x740; c.y[0x703] = 0x760
    def run(self, ins, trig=False):
        c = self.c
        for k, base in enumerate((0x720, 0x740, 0x760)):
            for i in range(32): c.y[base + i] = int(max(-1, min(0.999, ins[k][i])) * 0x7FFFFF) & 0xFFFFFF
        for i in range(32): c.y[R7 + i] = int(max(-1, min(0.999, ins[3][i])) * 0x7FFFFF) & 0xFFFFFF
        return [s24(u) for u in self.block(trig)]

def sine(f, b, a=0.4): return [a * math.sin(2 * math.pi * f * (32 * b + i) / 44100) for i in range(32)]
Z = [0.0] * 32
def gain(p, f, which=0, blocks=600):
    m = FG(); m.call('INIT'); m.p(p); out = []; inn = []
    for b in range(blocks):
        s = sine(f, b); ins = [Z, Z, Z, Z]; ins[which] = s
        out += m.run(ins); inn += s
    o = np.array(out[-8000:]); i = np.array(inn[-8000:])
    return np.sqrt((o ** 2).mean() / (i ** 2).mean()), m.worst
ok = True
db = lambda g: 20 * math.log10(g + 1e-9)
g, _ = gain([U(127), 0, 0, BI(64), 0, U(50), 0, 0], 100); print('LP open, 100 Hz: %+.1f dB' % db(g)); ok &= abs(db(g)) < 1
for mode, name, mv in ((0, 'LP', 10), (1, 'BP', 64), (2, 'HP', 110)):
    lo, _ = gain([U(45), U(30), mv, BI(64), 0, U(50), 0, 0], 80)
    mid, _ = gain([U(45), U(30), mv, BI(64), 0, U(50), 0, 0], 1500)
    hi, w = gain([U(45), U(30), mv, BI(64), 0, U(50), 0, 0], 9000)
    print('%s CUT 45: 80 Hz %+.1f dB, 1.5 kHz %+.1f dB, 9 kHz %+.1f dB' % (name, db(lo), db(mid), db(hi)))
    if name == 'LP': ok &= db(lo) > -3 and db(hi) < -20
    if name == 'HP': ok &= db(hi) > -3 and db(lo) < -20
    if name == 'BP': ok &= db(mid) > db(lo) + 10 and db(mid) > db(hi) + 10
for trk in range(4):
    row = []
    for which in range(4):
        g, _ = gain([U(127), 0, 0, BI(64), 0, U(50), 0, 32 * trk + 5], 200, which=which, blocks=200); row.append(db(g))
    print('TRK %d BK hears: %s' % (trk + 1, ' '.join('%6.1f' % x for x in row)))
    ok &= row[trk] > -1 and all(x < -60 for k, x in enumerate(row) if k != trk)
# the envelope, read from the machine
for atk, dec in ((0, 50), (64, 50), (126, 50), (0, 100), (0, 127)):
    m = FG(); m.call('INIT'); m.p([U(10), 0, 0, BI(127), U(atk), U(dec), 0, 0]); env = []
    for b in range(4000): m.run([Z, Z, Z, Z], b == 5); env.append(s24(m.c.y.get(R6 + 9, 0)))
    pk = int(np.argmax(env)); rise = (pk - 5) * 32 / 44.1
    fall = next((b for b in range(pk, len(env)) if env[b] < env[pk] / math.e), None)
    fall_ms = None if fall is None else (fall - pk) * 32 / 44.1
    k = 0.45 * 19.5 ** (-atk / 126); want_rise = math.ceil(math.log(0.2) / math.log(1 - k)) * 32 / 44.1; want_fall = 10 * 200 ** (dec / 126)
    print('ATK %3d DEC %3d: peak after %.1f ms (about %.1f), falls to 1/e in %s ms (want %s)' % (
        atk, dec, rise, max(want_rise, 0.7), 'never' if fall_ms is None else '%.0f' % fall_ms, 'never' if dec == 127 else '%.0f' % want_fall))
    ok &= abs(rise - max(want_rise, 0.7)) < 1.5
    if dec == 127: ok &= fall_ms is None
    else: ok &= abs(fall_ms / want_fall - 1) < 0.08
print('worst %d cycles' % w)
print('ALL OK' if ok else 'SOMETHING IS OFF')
