"""DRV-PZ 0.2 in the simulator: pitch, RATI (harmonic vs metallic), FM, FOLD and FDBK brightness, LPF, EMOD
(the start brighter than the tail), DEC (127 holds), DC, peak, retrigger declick, aliasing, cycles.
Run from the repository root: python gen/pztest.py gen"""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T
SR = 44100; STEM = 'usr/Synths/SYN-PZ_Drelva_Pizza/drv_pz'
EDGES = [0, 11, 22, 32, 43, 54, 64, 75, 86, 96, 107, 118]
RATIOS = (0.5, 1, 1.5, 2, 3, 4, 5, 7, 2 ** 0.5, 2.757, 5.14, 7.23)
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
def params(f=220.0, rati=3, fm=48, fold=0, lpf=127, wave=0, emod=0, dec=127):
    """MD values 0...127 as on the unit; rati = the setting number 0...11."""
    return [T.P(f), EDGES[rati], T.q((fm / 127) ** 2), T.q(fold / 127), T.q((lpf / 127) ** 2), T.q(wave / 127),
            T.q(emod / 127), T.q(dec / 127)]
def play(blocks, trig_at=(0,), **kw):
    m = T.M(STEM, track=9); m.p(params(**kw)); m.call('INIT'); out = []
    for b in range(blocks): out += [s24(u) for u in m.block(b in trig_at)]
    return np.array(out), m
def spectrum(x):
    X = np.abs(np.fft.rfft(x * np.blackman(len(x)))) ** 2; return X, np.fft.rfftfreq(len(x), 1 / SR)
def centroid(x): X, fr = spectrum(x); return (X * fr).sum() / X.sum()
def harmonic_share(x, f):
    X, fr = spectrum(x); df = fr[1]; mask = np.zeros(len(X), bool)
    for h in np.arange(f, SR / 2, f): k = int(round(h / df)); mask[max(0, k - 3):k + 4] = True
    return X[mask].sum() / X.sum()
def fundamental(x, f0):
    X, fr = spectrum(x); lo, hi = int(f0 * 0.8 / fr[1]), int(f0 * 1.2 / fr[1]); k = lo + np.argmax(X[lo:hi])
    a, b, c = np.log(X[k - 1:k + 2] + 1e-30); return (k + 0.5 * (a - c) / (a - 2 * b + c)) * fr[1]
db = lambda x: 20 * math.log10(max(x, 1e-9))
if __name__ == '__main__':
    import usr_sim
    ok = True; worst = 0
    d, w, L, rel, imp = usr_sim.load(STEM + '.asm56k', STEM + '.json'); print('words', len(w))
    for f in (55.0, 110.0, 220.0, 440.0, 880.0):          # pitch, FM 0 = a plain (slightly round) sine
        a, m = play(1400, f=f, fm=0); g = fundamental(a[4410:], f); c = 1200 * math.log2(g / f); worst = max(worst, m.worst)
        print('PTCH %5.0f Hz: sounds %.2f Hz (%+.2f cents), RMS %.1f dBFS' % (f, g, c, db(a[4410:].std()))); ok &= abs(c) < 3
    print('RATI (FM 64, f 220):')
    for r in range(12):
        a, m = play(1400, f=220.0, rati=r, fm=64); seg = a[4410:]; worst = max(worst, m.worst)
        base = 110.0 if r in (0, 2) else 220.0           # 0.5 and 1.5 put partials at f/2
        hs = harmonic_share(seg, base)
        print('  %-5s harmonic share %.3f  centroid %5.0f Hz  peak %.2f  DC %+.4f' % (RATIOS[r], hs, centroid(seg), np.abs(seg).max(), seg.mean()))
        if r < 8: ok &= hs > 0.95
        else: ok &= hs < 0.9
        ok &= abs(seg.mean()) < 0.02
    for name, kws in (('FM', [dict(fm=v) for v in (0, 32, 64, 96, 127)]), ('FOLD', [dict(fm=20, fold=v) for v in (0, 32, 64, 96, 127)]),
                      ('WAVE', [dict(fm=48, wave=v) for v in (0, 32, 64, 96, 127)]), ('LPF', [dict(fm=96, fold=96, lpf=v) for v in (127, 96, 64, 32, 0)])):
        row = []
        for kw in kws:
            a, m = play(1400, f=110.0, **kw); seg = a[4410:]; worst = max(worst, m.worst)
            row.append('%s %3d: %5.0f Hz %5.1f dB' % (name, list(kw.values())[-1], centroid(seg), db(seg.std())))
            ok &= abs(seg.mean()) < 0.02 and np.abs(seg).max() <= 1.0
        print('  ' + ' | '.join(row))
    # WAVE square and the ring at the top of FOLD (0.2): both must make it brighter, no DC
    for kw in (dict(fm=48, wave=0), dict(fm=48, wave=64), dict(fm=48, wave=127), dict(fm=20, fold=100), dict(fm=20, fold=127)):
        a, m = play(1400, f=110.0, **kw); seg = a[4410:]; worst = max(worst, m.worst)
        print('  %-24s centroid %5.0f Hz  harmonic share %.3f  DC %+.4f  RMS %.1f dB' % (kw, centroid(seg), harmonic_share(seg, 110.0), seg.mean(), db(seg.std())))
        ok &= abs(seg.mean()) < 0.02
    # EMOD: the first 30 ms against 300-330 ms, DEC 70
    for emod in (0, 64, 127):
        a, m = play(int(0.5 * SR / 32), f=110.0, fm=20, fold=10, emod=emod, dec=70)
        c0, c1 = centroid(a[64:1386]), centroid(a[13230:14553])
        print('EMOD %3d: centroid %5.0f Hz at the start, %5.0f Hz after 0.3 s' % (emod, c0, c1))
        if emod == 127: ok &= c0 > 1.5 * c1
    for dec in (20, 64, 100, 127):
        a, m = play(int(6 * SR / 32), f=220.0, dec=dec); e = [a[i:i + 441].std() for i in range(0, len(a) - 441, 441)]
        e0 = max(e); t = next((i * 0.01 for i, v in enumerate(e) if v < e0 / 10), None)
        print('DEC %3d: -20 dB after %s' % (dec, '%.2f s' % t if t else 'more than 6 s'))
        if dec == 127: ok &= t is None
    # retrigger while sounding: the biggest sample-to-sample jump against the steady wave's
    a, m = play(1200, trig_at=(0, 300, 600, 900), f=110.0, fm=60, fold=40, dec=110)
    steady = np.abs(np.diff(a[5000:9000])).max(); jump = max(np.abs(np.diff(a[b * 32 - 64:b * 32 + 128])).max() for b in (300, 600, 900))
    print('retrigger: largest step %.4f (steady %.4f)' % (jump, steady)); ok &= jump < 1.5 * steady
    for f, kw in ((220.0, dict(fm=64)), (880.0, dict(fm=64)), (220.0, dict(fm=64, fold=127)), (880.0, dict(fm=64, fold=127)),
                  (1760.0, dict(fm=64, fold=127)), (220.0, dict(fm=64, wave=127))):
        a, m = play(1400, f=f, **kw); hs = harmonic_share(a[4410:], f / 2 if False else f)
        print('alias %4.0f Hz %-22s off-harmonic energy %.1f dB' % (f, kw, 10 * math.log10(max(1 - hs, 1e-12))))
    print('worst %d cycles in the sim (x 1.45 = %d, limit 3951; the certifier decides)' % (worst, round(worst * 1.45)))
    print('ALL OK' if ok else 'SOMETHING IS OFF')
