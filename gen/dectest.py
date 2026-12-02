"""Checks gen_dec.py in the simulator: DEC time constants on AT/ST/RS/BL, 127 holds, the reese pitch curve and
its scale snap, and the worst cycles. Run from the repository root: python gen/dectest.py gen"""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import spread_test as T
D = lambda v: int(v / 128 * 8388608)                    # DEC as the machine gets it
from usr_sim import R6
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
want = lambda v: 0.01 * 200 ** (v / 126)

def tau(m, env_addr, blocks=4000):
    """Seconds for the stored envelope to fall from its peak to 1/e."""
    m.block(True); peak = None
    for b in range(blocks):
        m.block(False); e = s24(m.c.y.get(R6 + env_addr, 0))
        if peak is None or e > peak: peak = e; t0 = b
        elif e < peak / math.e: return (b - t0) * 32 / 44100
    return None

ok = True
for stem, env, dec_pid, base in (('usr/Synths/SYN-AT_Drelva_MiniAtlantis/syn_ma', 10, 7, [T.P(110), 0, 0, 32, T.q(0.5), T.q(0.2), 0, 0]),
                                  ('usr/Synths/SYN-ST_DUB_Stab/drv_ch', 15, 7, [T.P(110), 0, 0, 21, T.q(0.5), T.q(0.2), 0, 0]),
                                  ('usr/Synths/SYN-RS_Reese/drv_rs', 10, 7, [48, 0, 0, T.q(0.5), T.q(0.5), T.q(0.2), 0, 0]),
                                  ('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm', 11, 1, [T.P(440), 0, 3, T.q(0.3), 64, 8192, 0, 0])):
    row = []
    for v in (0, 35, 64, 100, 126, 127):
        m = T.M(stem); m.call('INIT'); p = list(base); p[dec_pid] = D(v)
        if 'syn_fm' in stem: p[4] = D(64)
        m.p(p); t = tau(m, env)
        if v == 127:
            row.append('127 holds' if t is None else '127 FALLS %.2f' % t); ok &= t is None
        else:
            err = (t - want(v)) / want(v); ok &= abs(err) < 0.06
            row.append('%d: %.0f ms (want %.0f)' % (v, 1000 * t, 1000 * want(v)))
    print('%-18s %s | worst %d cycles' % (stem.split('/')[-1], ', '.join(row), m.worst))

def freq(m, w, blocks=1200):
    x = []; m.block(True)
    for b in range(blocks): x += [s24(u) for u in m.block(False)]
    import numpy as np
    x = np.array(x[2000:]); n = 1 << 16; S = np.abs(np.fft.rfft(x * np.hanning(len(x)), n)); f = np.fft.rfftfreq(n, 1 / 44100)
    S[(f < 0.75 * w) | (f > 1.33 * w)] = 0; k = int(np.argmax(S))   # the saw pair's 2nd harmonic can be the strongest
    a, b, c = S[k - 1], S[k], S[k + 1]
    return f[k] + 0.5 * (a - c) / (a - 2 * b + c) * (f[1] - f[0])
print('in between (BL), DEC 64, 64.25, 64.5, 64.75, 65:')
row = []
for v in (64, 64.25, 64.5, 64.75, 65):
    m = T.M('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm'); m.call('INIT'); m.p([T.P(440), D(v), 3, T.q(0.3), D(64), 8192, 0, 0]); row.append(tau(m, 11))
print('  ' + ', '.join('%.1f ms' % (1000 * t) for t in row)); ok &= all(b > a for a, b in zip(row, row[1:]))
print('reese pitch, SCAL OFF:')
for v in (0, 36, 48, 84, 96, 127):
    m = T.M('usr/Synths/SYN-RS_Reese/drv_rs'); m.call('INIT'); m.p([v, 0, 0, 0, T.q(0.9), 0, 0, D(127)])
    w = 24.4997 * 2 ** (v / 48); f = freq(m, w); ok &= abs(f / w - 1) < 0.01
    print('  PTCH %3d: %6.2f Hz (want %6.2f)' % (v, f, w))
print('reese pitch, SCAL MIN KEY E:')
for v, w in ((84, 82.41), (85, 82.41), (88, 82.41), (92, 92.50), (36, 41.20), (40, 41.20), (127, 146.83)):
    m = T.M('usr/Synths/SYN-RS_Reese/drv_rs'); m.call('INIT'); m.p([v, 2 * 12 + 6, T.key_lo(4) + 1, 0, T.q(0.9), 0, 0, D(127)])
    f = freq(m, w); ok &= abs(f / w - 1) < 0.01
    print('  PTCH %3d: %6.2f Hz (want %6.2f)' % (v, f, w))
print('ALL OK' if ok else 'SOMETHING IS OFF')
