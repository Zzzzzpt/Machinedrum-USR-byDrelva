"""EFX-SC in the simulator: unity when idle, depth, hold, release times for both curves, the four inputs, cycles.
Run from the repository root: python gen/sctest.py gen"""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import spread_test as T
from usr_sim import R7
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
U = lambda v: int(v / 128 * 8388608)                       # a unipolar setting as the machine gets it

class SC(T.M):
    def __init__(self):
        super().__init__('usr/EFXs/EFX-SC_Sidechain/efx_sc', track=14)
        c = self.c; c.y[0x7F0] = 0x700; c.y[0x701] = 0x720; c.y[0x702] = 0x740; c.y[0x703] = 0x760
    def run(self, ins, trig=False):                        # ins: four lists of 32 samples, 1...4 back
        c = self.c
        for k, base in enumerate((0x720, 0x740, 0x760)):
            for i in range(32): c.y[base + i] = int(max(-1, min(0.999, ins[k][i])) * 0x7FFFFF) & 0xFFFFFF
        for i in range(32): c.y[R7 + i] = int(max(-1, min(0.999, ins[3][i])) * 0x7FFFFF) & 0xFFFFFF
        return [s24(u) for u in self.block(trig)]

Z = [0.0] * 32; DC = [0.5] * 32
def gains(p, blocks=3000, trig_at=10, which=0):
    m = SC(); m.call('INIT'); m.p(p); g = []
    for b in range(blocks):
        ins = [Z, Z, Z, Z]; ins[which] = DC
        g.append(m.run(ins, b == trig_at)[-1] / 0.5)
    return g, m.worst
ms = lambda blocks: blocks * 32 / 44.1
ok = True
g, _ = gains([0, 0, 0, U(127), U(100), U(10), U(50), 0], trig_at=10 ** 9)
print('idle gain %.4f (L4 127)' % g[-1]); ok &= abs(g[-1] - 127 / 128) < 0.002
for k, name in enumerate(('L4 (1 back)', 'L3 (2 back)', 'L2 (3 back)', 'L1 (4 back)')):
    p = [0, 0, 0, 0, U(100), 0, U(50), 0]; p[3 - k] = U(127)
    g, _ = gains(p, blocks=50, trig_at=10 ** 9, which=k); print('  %s alone: %.3f' % (name, g[-1])); ok &= abs(g[-1] - 127 / 128) < 0.002
for dpth in (64, 100, 127):
    g, w = gains([0, 0, 0, U(127), U(dpth), 0, U(50), 0])
    want = (1 - dpth / 128) * 127 / 128; print('DPTH %3d: lowest gain %.3f (want %.3f)' % (dpth, min(g), want)); ok &= abs(min(g) - want) < 0.01
for hold in (0, 64, 127):
    g, w = gains([0, 0, 0, U(127), U(127), U(hold), U(0), 0])
    low = [b for b, x in enumerate(g) if x < 0.1]; held = ms(len(low))
    print('HOLD %3d: down for %.1f ms (want about %.1f)' % (hold, held, 100 * hold / 128 + 1.5)); ok &= abs(held - 100 * hold / 128 - 1.5) < 3
for rel in (0, 50, 100, 126):
    for curv in (0, 127):
        g, w = gains([0, 0, 0, U(127), U(127), 0, U(rel), U(curv)], blocks=6000)
        top = 127 / 128; lo = min(g); b0 = g.index(lo)
        t63 = next(b for b in range(b0, len(g)) if g[b] >= lo + 0.632 * (top - lo)) - b0
        t95 = next(b for b in range(b0, len(g)) if g[b] >= lo + 0.95 * (top - lo)) - b0
        tau = 20 * 50 ** (rel / 126)
        print('REL %3d CURV %3d: 63%% back in %6.1f ms, 95%% in %6.1f ms (tau %.0f ms)' % (rel, curv, ms(t63), ms(t95), tau))
        if curv == 0: ok &= abs(ms(t63) / tau - 1) < 0.08
        else: ok &= abs(ms(t95) / (0.95 * 3 * tau) - 1) < 0.08
print('worst %d cycles' % w)
print('ALL OK' if ok else 'SOMETHING IS OFF')
