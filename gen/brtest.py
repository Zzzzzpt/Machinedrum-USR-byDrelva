"""DRV-BR 0.1 in the simulator: every WAVE x INTV (level, DC), the steps, BEAT spacing and pulse, BRTH depth and period,
the drone, retrigger without restart, cycles; SWARM 0.2 beside it for the shared waves.
Run from the repository root: python gen/brtest.py gen"""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
NEW, OLD = 'usr/Synths/SYN-BR_Drelva_Breath/drv_br', 'usr/Synths/SYN-SW_Drelva_Swarm/drv_sw'
SR = 44100
def setp(m, f=110.0, sprd=0.35, intv=64, wave=12, brth=0.0, rel=0.79, cut=0.55, move=0.5):
    # BREATH PTCH is one octave under v0.2: ask for 2 f to get f
    m.p([T.P(2 * f), T.q(sprd), intv, wave, T.q(brth), T.q(rel), T.q(cut), T.q(move)])
def play(stem, blocks, trig_every=0, **kw):
    m = T.M(stem); setp(m, **kw); m.call('INIT'); out = []
    for b in range(blocks): out += [s24(u) for u in m.block(b == 0 or (trig_every and b % trig_every == 0))]
    return np.array(out), m
def hz(m): return [m.c.n[k] * SR / 2 ** 24 for k in range(6)]
if __name__ == '__main__':
    import usr_sim
    ok = True
    d, w, L, rel, imp = usr_sim.load(NEW + '.asm56k', NEW + '.json'); print('words', len(w))
    worst = 0
    WAVES = ((12, 'SAW'), (38, 'PULS'), (64, 'SINE'), (90, 'FOLD'), (115, 'XOR'))
    for wv, name in WAVES:
        for intv, iname in ((12, 'BEAT'), (38, 'OCT'), (64, '5TH'), (90, '4TH'), (115, 'CLST')):
            for sprd in (0.0, 0.35, 0.99):
                a, m = play(NEW, 6000, wave=wv, intv=intv, sprd=sprd, rel=1.0, cut=0.99)
                seg = a[SR:]; worst = max(worst, m.worst)
                dc, rms, pk = seg.mean(), seg.std(), np.abs(seg).max(); full = (np.abs(seg) > 0.999).mean()
                good = abs(dc) < 0.02 and pk <= 1.0 and full < 0.01 and rms > 0.04
                if (intv == 64 and sprd == 0.35) or not good:
                    print('%-4s %-4s SPRD %.2f: DC %+.3f  RMS %.3f  peak %.2f  %s%s' % (
                        name, iname, sprd, dc, rms, pk, ' '.join('%.1f' % h for h in hz(m)), '' if good else '  <-- OFF'))
                ok &= good
    # same wave as v0.2 at the old values (SAW 16, PULS 48, FOLD 80, XOR 112), v0.2 an octave higher in PTCH
    for wv, name in ((16, 'SAW'), (48, 'PULS'), (80, 'FOLD'), (112, 'XOR')):
        a, _ = play(NEW, 4000, wave=wv, rel=1.0, cut=0.99)
        mo = T.M(OLD); mo.p([T.P(110.0), T.q(0.35), 64, wv, T.q(0.0), T.q(1.0), T.q(0.99), T.q(0.5)]); mo.call('INIT')
        o = np.array([s24(u) for b in range(4000) for u in mo.block(b == 0)])
        r1, r0 = a[SR:].std(), o[SR:].std()
        print('old value %3d (%s): RMS v0.3 %.3f, v0.2 %.3f' % (wv, name, r1, r0)); ok &= abs(20 * math.log10(r1 / r0)) < 1.5
    # SEED: oscillator i at B_i (1 + c_i s), c_i = frac(2 (v + 1) G_i) signed; two seeds of the same wave differ
    sys.path.insert(0, 'gen'); import importlib.util as iu
    G = [0.6180339887, 0.4142135624, 0.7320508076, 0.2360679775, 0.6457513111]
    def cs(v): return [((2 * (v + 1) * int(round(g * 8388608))) % (1 << 24) - ((1 << 24) if (2 * (v + 1) * int(round(g * 8388608))) % (1 << 24) >= (1 << 23) else 0)) / (1 << 23) for g in G]
    worst_c = 0; pats = {}
    for v in (0, 12, 25, 64, 80, 127):
        a, m = play(NEW, 40, intv=64, sprd=0.35, move=0.0, wave=v); s_ = 0.35 * 0.03; r = 2 ** (7 / 12)
        B = [1, 1, r, r, 1, r]; c = [0] + cs(v); want = [110 * B[i] * (1 + c[i] * s_) for i in range(6)]
        worst_c = max(worst_c, max(abs(1200 * math.log2(g_ / w_)) for g_, w_ in zip(hz(m), want))); pats[v] = [round(x, 2) for x in c[1:]]
    print('SEED: worst %.2f cents off the model; c for WAVE 0 %s, 12 %s, 80 %s' % (worst_c, pats[0], pats[12], pats[80])); ok &= worst_c < 1.5
    # BEAT: spacing and the pulse it makes
    for sprd in (0.25, 0.5, 1.0):
        a, m = play(NEW, 8000, intv=12, sprd=sprd, move=0.0, wave=64, rel=1.0, cut=0.99, f=40.0)
        h = hz(m); dd = np.diff(h); want_d = sprd * 6.0
        env = np.abs(a[SR:]); hop = 441; e = np.array([env[i:i + hop].max() for i in range(0, len(env) - hop, hop)])
        E = np.abs(np.fft.rfft((e - e.mean()) * np.hanning(len(e)))); fe = np.fft.rfftfreq(len(e), hop / SR)
        pulse = fe[1:][np.argmax(E[1:])]
        print('BEAT SPRD %.2f: oscillators %s Hz, spacing %.2f (want %.2f), level pulse %.2f Hz' % (sprd, ' '.join('%.2f' % x for x in h), dd.mean(), want_d, pulse))
        ok &= abs(dd.mean() - want_d) < 0.05 and abs(pulse - want_d) < 0.3 and dd.std() < 0.02
    # BRTH: three zones, each its own speed, deeper towards the top of the zone
    for brth, want_t in ((0, 0), (20, 8), (42, 8), (64, 5), (84, 5), (106, 3), (127, 3)):
        a, m = play(NEW, 20000, brth=brth / 127, rel=1.0, cut=0.6, wave=12, intv=38, sprd=0.0, move=0.0)
        hop = 2205; e = np.array([a[i:i + hop].std() for i in range(SR, len(a) - hop, hop)])
        depth = 20 * math.log10(e.max() / max(e.min(), 1e-9))
        x = e - e.mean(); ac = np.correlate(x, x, 'full')[len(x) - 1:]; lag = (np.argmax(ac[30:]) + 30) * 0.05 if brth else 0
        print('BRTH %3d: level swing %.1f dB, period %.1f s (want %s)' % (brth, depth, lag, want_t or 'none'))
        if brth == 0: ok &= depth < 1
        else: ok &= abs(lag - want_t) < 0.6 and depth > 2
        if brth == 127: ok &= depth > 14
    # the drone, and a new trigger does not restart it
    a, m = play(NEW, 14000, rel=1.0)
    l1, l10 = np.abs(a[SR:SR + 4410]).max(), np.abs(a[10 * SR:10 * SR + 4410]).max()
    print('REL 127 drone: level at 1 s %.3f, at 10 s %.3f' % (l1, l10)); ok &= l10 > 0.3
    a, m = play(NEW, 6000, rel=1.0, trig_every=1378 * 2); b, _ = play(NEW, 6000, rel=1.0)
    print('retrigger every 2 s vs one trigger: largest difference %.6f' % np.abs(a - b).max()); ok &= np.abs(a - b).max() < 0.001   # REL 127 sags by an LSB; a trig only tops it up
    a, m = play(NEW, 1400); e = [a[i:i + 441].std() for i in range(0, 441 * 60, 441)]
    t90 = next(i for i, v in enumerate(e) if v > 0.9 * max(e)) * 0.01; print('attack to 90 %%: %.2f s' % t90)
    # two SW on neighbour tracks, same settings: they must not move in step
    outs = []
    for trk in (10, 11):
        m = T.M(NEW, track=trk); setp(m, brth=1.0, rel=1.0, intv=115); m.call('INIT')
        outs.append(np.array([s24(u) for b in range(8000) for u in m.block(b == 0)])[SR:])
    c = np.corrcoef(outs[0], outs[1])[0, 1]
    e0, e1 = [np.array([o[i:i + 4410].std() for i in range(0, len(o) - 4410, 4410)]) for o in outs]
    print('T11 vs T12, same settings: sample corr %.2f, breath envelope corr %.2f' % (c, np.corrcoef(e0, e1)[0, 1])); ok &= abs(c) < 0.5
    print('worst %d cycles (x 1.45 = %d clocks, limit 3951)' % (worst, round(worst * 1.45))); ok &= worst * 1.45 < 3951
    print('ALL OK' if ok else 'SOMETHING IS OFF')
