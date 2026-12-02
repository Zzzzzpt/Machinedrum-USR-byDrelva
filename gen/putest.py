"""DRV-PU 0.1 in the simulator: pitch, scale snap (against DRV-AT's model, like DRV-BL), PW -> duty, PWM zones,
SYNC keeps the note, RING makes it inharmonic, DC and peak, DEC, aliasing, cycles.
Run from the repository root: python gen/putest.py gen"""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T
import os
SR = 44100; STEM = 'usr/Synths/SYN-PU_Pulso/' + os.environ.get('PU_STEM', 'drv_pu')   # PU_STEM: another stem in that folder
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
def params(f=220.0, dec=127, pw=0, pwm=0, sync=0, ring=0, scal=0, key=7):
    """MD values 0...127 as on the unit (f in Hz for PTCH, scal 0 = OFF, 1 CHRO, 2 MIN ...)."""
    return [T.P(f), T.q(dec / 127), T.q(pw / 127), T.q(pwm / 127), T.q(sync / 127), T.q(ring / 127),
            12 * scal + 5 if scal else 0, T.key_lo(key) + 1]
def play(blocks, trig_every=0, track=3, **kw):
    m = T.M(STEM, track=track); m.p(params(**kw)); m.call('INIT'); out = []
    for b in range(blocks): out += [s24(u) for u in m.block(b == 0 or bool(trig_every and b % trig_every == 0))]
    return np.array(out), m
def spectrum(x):
    X = np.abs(np.fft.rfft(x * np.blackman(len(x)))) ** 2; return X, np.fft.rfftfreq(len(x), 1 / SR)
def harmonic_share(x, f):
    """Share of the energy within 3 bins of a harmonic of f (1.0 = perfectly periodic at f)."""
    X, fr = spectrum(x); df = fr[1]; mask = np.zeros(len(X), bool)
    for h in np.arange(f, SR / 2, f): k = int(round(h / df)); mask[max(0, k - 3):k + 4] = True
    return X[mask].sum() / X.sum()
def fundamental(x, f0):
    X, fr = spectrum(x); lo, hi = int(f0 * 0.8 / fr[1]), int(f0 * 1.2 / fr[1]); k = lo + np.argmax(X[lo:hi])
    a, b, c = np.log(X[k - 1:k + 2] + 1e-30); return (k + 0.5 * (a - c) / (a - 2 * b + c)) * fr[1]
if __name__ == '__main__':
    import usr_sim, ma4test
    ok = True; worst = 0
    d, w, L, rel, imp = usr_sim.load(STEM + '.asm56k', STEM + '.json'); print('words', len(w))
    # pitch, SCAL OFF
    for f in (55.0, 110.0, 220.0, 440.0, 880.0):
        a, m = play(1400, f=f); g = fundamental(a[4410:], f); c = 1200 * math.log2(g / f); worst = max(worst, m.worst)
        print('PTCH %5.0f Hz: sounds %.2f Hz (%+.2f cents)' % (f, g, c)); ok &= abs(c) < 3
    # scale snap: the increment that sounds against DRV-AT's model
    bad = n = 0
    for scal in range(1, 11):
        for key in range(12):
            for i in range(0, 300, 11):
                p = T.P(20 * 2 ** (i / 37.3)); e, edge = ma4test.expected(p, scal, key)
                if edge: continue
                m = T.M(STEM); pr = params(); pr[0] = p; pr[6] = 12 * scal + 5; pr[7] = T.key_lo(key) + 1
                m.p(pr); m.call('INIT'); m.block(True); got = m.c.y.get(T.R6 + 15, 0) * SR / 2 ** 21
                n += 1; bad += abs(1200 * math.log2(got / e)) > 3; worst = max(worst, m.worst)
    print('snap: %d checks, %d wrong' % (n, bad)); ok &= bad == 0
    # PW -> duty, DC, peak
    for pw in (0, 32, 64, 96, 127):
        a, m = play(1400, f=110.0, pw=pw); seg = a[4410:]; mid = (seg.max() + seg.min()) / 2
        duty = (seg > mid).mean(); want = (1 - 0.94 * pw / 127) / 2
        print('PW %3d: duty %.3f (want %.3f), DC %+.4f, peak %.3f, RMS %.1f dBFS' % (pw, duty, want, seg.mean(), np.abs(seg).max(), 20 * math.log10(seg.std())))
        ok &= abs(duty - want) < 0.02 and abs(seg.mean()) < 0.02 and np.abs(seg).max() <= 1.0
    # PWM: period by zone (the duty seen in 50 ms windows)
    for pwm, want in ((0, 0), (20, 8.0), (64, 2.0), (110, 0.5)):
        a, m = play(int(20 * SR / 32), f=220.0, pw=50, pwm=pwm); hop = 2205 if want != 0.5 else 441
        seg = a[SR:]; dts = []
        for i in range(0, len(seg) - hop, hop):
            s = seg[i:i + hop]; dts.append((s > (s.max() + s.min()) / 2).mean())
        dts = np.array(dts); sw = dts.max() - dts.min()
        x = dts - dts.mean(); ac = np.correlate(x, x, 'full')[len(x) - 1:]; mn = int(0.3 * want * SR / hop) if want else 1
        per = (np.argmax(ac[mn:]) + mn) * hop / SR if want else 0
        print('PWM %3d: duty swings %.2f, period %.2f s (want %s)' % (pwm, sw, per, want or 'none'))
        ok &= (sw < 0.02) if not want else (abs(per - want) < 0.15 * want and sw > 0.05)
    # SYNC keeps the note; RING makes it inharmonic
    for sync, ring in ((0, 0), (40, 0), (90, 0), (127, 0), (0, 64), (0, 127), (90, 127)):
        a, m = play(1400, f=220.0, pw=30, sync=sync, ring=ring); seg = a[4410:]; worst = max(worst, m.worst)
        hs = harmonic_share(seg, 220.0); X, fr = spectrum(seg); cen = (X * fr).sum() / X.sum()
        print('SYNC %3d RING %3d: harmonic share %.3f, centroid %5.0f Hz, DC %+.4f, peak %.2f' % (sync, ring, hs, cen, seg.mean(), np.abs(seg).max()))
        ok &= abs(seg.mean()) < 0.02 and np.abs(seg).max() <= 1.0
        if ring == 0: ok &= hs > 0.95          # periodic at the note; the rest is aliasing (measured below)
        if ring == 127: ok &= hs < 0.6
    # DEC
    for dec in (20, 64, 100, 127):
        a, m = play(int(6 * SR / 32), f=220.0, dec=dec); e = [a[i:i + 441].std() for i in range(0, len(a) - 441, 441)]
        e0 = max(e); t = next((i * 0.01 for i, v in enumerate(e) if v < e0 / 10), None)
        print('DEC %3d: -20 dB after %s' % (dec, '%.2f s' % t if t else 'more than 6 s'))
        if dec == 127: ok &= t is None
    # aliasing: what lies off the harmonics
    for f, sync in ((220.0, 0), (880.0, 0), (1760.0, 0), (220.0, 100), (880.0, 100)):
        a, m = play(1400, f=f, pw=40, sync=sync); hs = harmonic_share(a[4410:], f)
        print('alias %4.0f Hz SYNC %3d: off-harmonic energy %.1f dB' % (f, sync, 10 * math.log10(max(1 - hs, 1e-12))))
    print('worst %d cycles (x 1.45 = %d clocks, limit 3951)' % (worst, round(worst * 1.45))); ok &= worst * 1.45 < 3951
    print('ALL OK' if ok else 'SOMETHING IS OFF')
