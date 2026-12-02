"""Long (10 bits, 10 multiplies) against short (cubic) DEC: the same time constant, setting by setting, on DRV-BL.
python gen/deccompare.py gen <folder with the long syn_fm>"""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import spread_test as T
from usr_sim import R6
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
D = lambda v: int(v / 128 * 8388608)
def tau(m, env_addr, blocks=4000):
    m.block(True); peak = None
    for b in range(blocks):
        m.block(False); e = s24(m.c.y.get(R6 + env_addr, 0))
        if peak is None or e > peak: peak = e; t0 = b
        elif e < peak / math.e: return (b - t0) * 32 / 44100
vals = [v + f for v in range(0, 126, 5) for f in (0, 0.5)] + [120.25, 125.75, 126]
worst = 0; rows = []
for v in vals:
    t = []
    for stem in (sys.argv[2] + '/syn_fm/syn_fm', 'usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm'):
        m = T.M(stem); m.call('INIT'); m.p([T.P(440), D(v), 3, T.q(0.3), D(64), 8192, 0, 0]); t.append(tau(m, 11))
    d = (t[1] - t[0]) / t[0]; worst = max(worst, abs(d)); rows.append('%6.2f: %7.1f / %7.1f ms (%+.2f%%)' % (v, 1000 * t[0], 1000 * t[1], 100 * d))
print('\n'.join(rows)); print('largest difference %.2f%%' % (100 * worst))
