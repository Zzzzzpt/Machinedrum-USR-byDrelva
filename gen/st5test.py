"""DRV-ST 0.5 checks (run from the repository root: python gen/st5test.py gen): tuning of the eight voicings,
the drift per trigger, cycles, peaks and clipping over the knobs, the sub, the click."""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T
from usr_sim import R6
STEM = 'usr/Synths/SYN-ST_DUB_Stab/drv_ch'
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
CH = [('MIN7', 7, 10, 15), ('MIN9', 10, 14, 15), ('MI11', 7, 10, 17), ('SUS9', 5, 7, 14),
      ('5TH', 7, 12, 19), ('MIN', 7, 12, 15), ('MAJ9', 11, 14, 16), ('DIM', 6, 9, 15)]
BASE = (4, -5, 3)

def setp(m, f=146.83, chrd=8, shpe=0.4, driv=0.3, cut=0.32, res=0.4, env=0.7, dec=0.31):
    m.p([T.P(f), chrd, T.q(shpe), T.q(driv), T.q(cut), T.q(res), T.q(env), T.q(dec)])

def play(blocks=1500, every=150, **kw):
    m = T.M(STEM); setp(m, **kw); m.call('INIT'); out = []
    for b in range(blocks): out += [s24(u) for u in m.block(b % every == 0)]
    return np.array(out), m.worst

if __name__ == '__main__':
    ok = True; worst = 0; wc = 0
    for i, (name, *iv) in enumerate(CH):
        for f in (55.0, 146.83, 440.0):
            m = T.M(STEM); setp(m, f=f, chrd=16 * i + 7); m.call('INIT'); m.block(True)
            c = m.c; hz = lambda n: n / 8 * 44100 / 2 ** 21
            root = hz(2 * c.n[1]); got = [hz(c.n[k]) for k in (2, 0, 5)]
            want = [f * 2 ** (v / 12) for v in iv]
            cents = [1200 * math.log2(g / w) - b for g, w, b in zip(got, want, BASE)]
            e = max(abs(1200 * math.log2(root / f)), max(abs(x) for x in cents))
            worst = max(worst, e); wc = max(wc, m.worst)
            if f == 146.83: print('%-5s root %.1f  %s  (cents off base %s)' % (name, root, ' '.join('%.1f' % g for g in got), ' '.join('%+.1f' % x for x in cents)))
    print('worst: %.1f cents from the voicing + base detune (seed +-4, slow drift +-2.5)' % worst); ok &= worst < 7.1
    # drift: the detunes differ between triggers
    m = T.M(STEM); setp(m); m.call('INIT'); d = set()
    for k in range(8): m.block(True); d.add(tuple(m.c.n[j] for j in (2, 0, 5)))
    print('drift: %d different detune sets in 8 triggers' % len(d)); ok &= len(d) == 8
    print('seed after 8:', hex(m.c.y[R6 + 19]))
    # loudness and clipping over the knobs
    for name, kw in (('default', {}), ('PARA dark', dict(shpe=0, cut=0.2)), ('SAW+sub', dict(shpe=1.0)),
                     ('DRIV max', dict(driv=1.0)), ('DRIV max SAW open', dict(driv=1.0, shpe=1.0, cut=0.8, env=1.0)),
                     ('RES max open', dict(res=1.0, cut=0.6, env=1.0)), ('RES max DRIV max', dict(res=1.0, driv=1.0, cut=0.5, env=1.0)),
                     ('low 41 Hz', dict(f=41.2)), ('high 880', dict(f=880.0, chrd=70)), ('DEC hold', dict(dec=1.0)),
                     ('MIN9 DIM etc', dict(chrd=127, f=98.0))):
        a, cy = play(**kw); wc = max(wc, cy)
        rms = 20 * math.log10(np.sqrt((a ** 2).mean()) + 1e-9); dc = a.mean()
        print('%-20s peak %.3f  rms %6.1f dB  dc %+.4f  clipped %d  cycles %d' % (name, abs(a).max(), rms, dc, (abs(a) > 0.999).sum(), cy))
        ok &= (abs(a) > 0.999).sum() == 0
    print('worst cycles (sim) %d' % wc)
    print('ALL OK' if ok else 'SOMETHING IS OFF')
