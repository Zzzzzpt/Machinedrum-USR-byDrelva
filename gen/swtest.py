"""DRV-SW in the simulator: the six oscillators, level and DC of each wave, the drone, cycles; v0.1 beside it.
Run from the repository root: python gen/swtest.py gen"""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
NEW, OLD = 'usr/Synths/SYN-SW_Drelva_Swarm/drv_sw', 'usr/archive/drv_sw_v01/drv_sw'
import os
if not os.path.exists(OLD + '.asm56k'):
    sys.exit('swtest.py compares DRV-SW with its old v0.1 in usr/archive, which is not in this copy. Current SW check: python gen/smoketest.py gen')
def setp(m, f=110.0, sprd=0.35, intv=64, wave=16, atk=0.55, rel=0.79, cut=0.55, move=0.5):
    m.p([T.P(f), T.q(sprd), intv, wave, T.q(atk), T.q(rel), T.q(cut), T.q(move)])
def play(stem, blocks, **kw):
    m = T.M(stem); setp(m, **kw); m.call('INIT'); out = []
    for b in range(blocks): out += [s24(u) for u in m.block(b == 0)]
    return np.array(out), m
if __name__ == '__main__':
    import usr_sim
    ok = True
    d, w, L, rel, imp = usr_sim.load(NEW + '.asm56k', NEW + '.json'); print('words', len(w))
    worst = 0
    for wv, name in ((16, 'SAW'), (48, 'PULS'), (80, 'FOLD'), (112, 'XOR')):
        for intv, iname in ((12, 'UNIS'), (38, 'OCT'), (64, '5TH'), (90, '4TH'), (115, 'CLST')):
            for sprd in (0.0, 0.35, 0.99):
                a, m = play(NEW, 6000, wave=wv, intv=intv, sprd=sprd, rel=1.0, atk=0.0, cut=0.99)
                o, _ = play(OLD, 6000, wave=wv, intv=intv, sprd=sprd, rel=1.0, atk=0.0, cut=0.99)
                seg = a[44100:]; so = o[44100:]; worst = max(worst, m.worst)
                dc, rms, pk = seg.mean(), seg.std(), np.abs(seg).max(); full = (np.abs(seg) > 0.999).mean()
                good = abs(dc) < 0.02 and pk <= 1.0 and full < 0.01 and rms > 0.05
                if intv == 64 or not good:
                    hz = [m.c.n[k] / 8 * 44100 / 2 ** 21 for k in range(6)]
                    print('%-4s %-4s SPRD %.2f: DC %+.3f (v0.1 %+.3f)  RMS %.3f (v0.1 %.3f)  peak %.2f  %s%s' % (
                        name, iname, sprd, dc, so.mean(), rms, so.std(), pk, ' '.join('%.1f' % h for h in hz) if sprd == 0.35 else '', '' if good else '  <-- OFF'))
                ok &= good
    # the six steps against the formulas
    a, m = play(NEW, 40, intv=64, sprd=0.35, move=0.0)
    s = 0.35 * 0.03; r = 2 ** (7 / 12); want = [110, 110 * (1 + s), 110 * r * (1 - s), 110 * r * (1 + s / 2), 110 * (1 - 0.62 * s), 110 * r * (1 + 0.75 * s)]
    got = [m.c.n[k] / 8 * 44100 / 2 ** 21 for k in range(6)]
    cents = [1200 * math.log2(g / w_) for g, w_ in zip(got, want)]
    print('steps, cents off the formulas: ' + ' '.join('%+.2f' % c for c in cents)); ok &= max(map(abs, cents)) < 1
    # the envelope: rise, fall, the drone
    a, m = play(NEW, 3000); e = [np.abs(a[i:i + 4410]).max() for i in range(0, len(a) - 4410, 4410)]
    print('default envelope per 0.1 s: ' + ' '.join('%.2f' % x for x in e[:12])); ok &= e[0] > 0.2 and e[-1] < e[0]
    a, m = play(NEW, 14000, rel=1.0, atk=0.0)
    l1, l10 = np.abs(a[44100:48510]).max(), np.abs(a[441000:445410]).max()
    print('REL 127 drone: level at 1 s %.3f, at 10 s %.3f' % (l1, l10)); ok &= l10 > 0.3
    print('worst %d cycles (x 1.45 = %d clocks, limit 3951)' % (worst, round(worst * 1.45))); ok &= worst * 1.45 < 3951
    print('ALL OK' if ok else 'SOMETHING IS OFF')
