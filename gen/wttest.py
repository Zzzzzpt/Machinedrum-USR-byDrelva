"""DRV-WT 0.4 (8 banks, gen/wt04_banks.py) in the simulator: the built waves against gen/wt03_proto.py, the sound against the PC model over POS,
pitch, DTUN, envelope, drift, a BANK change (silence, then the new bank), level and cycles.
Run from the repository root: python gen/wttest.py gen"""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T, wt04_banks as WP
from usr_sim import R6, EXT
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
U = lambda v: int(v / 128 * 8388608)
STEM = 'usr/Synths/SYN-WT_Wavetable/drv_wt'
BANKV = [8 + 16 * i for i in range(8)]; BUILD = 90
TAB = WP.tables()
def machine(f=110.0, pos=50, drft=0, dtun=0, bank=0, atk=0, dec=127, cut=127):
    m = T.M(STEM); m.p([T.P(f), U(pos), U(drft), U(dtun), BANKV[bank], U(atk), U(dec), U(cut)]); m.call('INIT'); return m
def play(blocks, trig=(0,), watch=None, **kw):
    m = machine(**kw); out = []; w = []
    for b in range(blocks):
        out += [s24(u) for u in m.block(b in trig)]
        if watch is not None: w.append(s24(m.c.y.get(R6 + watch, 0)))
    return np.array(out), m, w
def model(bank, f, pos, n, dtun=0):
    p = np.full(n, pos / 128)
    return WP.osc(TAB[bank], f, p) + WP.osc(TAB[bank], f * (1 + 0.03 * (dtun / 128) ** 2), p)
def spectrum(a):
    w = np.abs(np.fft.rfft(a * np.hanning(len(a)))); return w, np.fft.rfftfreq(len(a), 1 / 44100)
if __name__ == '__main__':
    ok = True; worst = 0
    # 1. the waves built in the track memory (track 3)
    for k in range(8):
        m = machine(bank=k)
        for b in range(BUILD): m.block(False)
        base = EXT + 3 * 1536; worst = max(worst, m.worst)
        got = np.array([[s24(m.c.y.get(base + 128 * f + i, 0)) for i in range(128)] for f in range(11)])
        err = np.abs(got - TAB[k]).max(); print('%-5s built waves: worst error %.5f (peak %.3f)' % (WP.NAMES[k], err, np.abs(got).max()))
        ok &= err < 2e-4
    # 2. the sound over POS against the model (sine-free spectra, first oscillator alone: DTUN 0)
    for k in range(8):
        cens = []
        for pos in (0, 32, 64, 96, 127):
            a, m, _ = play(BUILD + 700, pos=pos, bank=k); worst = max(worst, m.worst)
            seg = a[(BUILD + 200) * 32:(BUILD + 450) * 32]; ref = model(k, 110.0, pos, (BUILD + 450) * 32)[(BUILD + 200) * 32:]
            w, fr = spectrum(seg); wr, _ = spectrum(ref - ref.mean())
            cen = (w * w * fr).sum() / (w * w).sum(); cenr = (wr * wr * fr).sum() / (wr * wr).sum(); cens.append(cen)
            corr = float(np.corrcoef(w, wr)[0, 1])
            good = abs(cen / cenr - 1) < 0.05 and corr > 0.98 and np.abs(seg).max() <= 0.8
            print('%-5s POS %3d: RMS %.3f peak %.2f, centre %5.0f Hz (model %5.0f), spectrum match %.3f%s' % (
                WP.NAMES[k], pos, seg.std(), np.abs(seg).max(), cen, cenr, corr, '' if good else '  <-- OFF')); ok &= good
        print('      centre over POS: %s' % ' '.join('%.0f' % c for c in cens))
    for f in (41.2, 98.0, 220.0, 880.0):
        a, m, _ = play(BUILD + 1400, f=f, pos=0, bank=6); seg = a[(BUILD + 100) * 32:]
        z = np.where((seg[:-1] < 0) & (seg[1:] >= 0))[0]; got = (len(z) - 1) / (z[-1] - z[0]) * 44100
        c = 1200 * math.log2(got / f); print('pitch %.1f Hz (VRBS POS 0): %.2f Hz, %+.1f cents' % (f, got, c)); ok &= abs(c) < 3
    a, m, _ = play(BUILD + 3000, pos=0, dtun=127, bank=6); seg = np.abs(a[(BUILD + 100) * 32:]); env = [seg[i:i + 441].max() for i in range(0, len(seg) - 441, 441)]
    beat = 110 * 0.03 * (127 / 128) ** 2; z = np.array(env); dips = np.where((z[1:-1] < z[:-2]) & (z[1:-1] <= z[2:]) & (z[1:-1] < 0.25 * z.max()))[0]
    got = 100 / np.diff(dips).mean() if len(dips) > 1 else 0
    print('DTUN 127 (VRBS): beats at %.2f Hz (want %.2f)' % (got, beat)); ok &= abs(got / beat - 1) < 0.1
    for atk, dec in ((0, 60), (64, 60), (126, 60), (0, 100), (0, 127)):
        a, m, env = play(BUILD + 6000, atk=atk, dec=dec, trig=(BUILD + 5,), watch=9)
        pk = int(np.argmax(env)); rise = (pk - BUILD - 5) * 32 / 44.1
        fall = next((b for b in range(pk, len(env)) if env[b] < env[pk] / math.e), None)
        kk = 0.3 * 220 ** (-atk / 126); want_rise = max(math.ceil(math.log(0.2) / math.log(1 - kk)) * 32 / 44.1, 0.7); want_fall = 10 * 200 ** (dec / 126)
        fall_ms = None if fall is None else (fall - pk) * 32 / 44.1
        print('ATK %3d DEC %3d: peak after %.0f ms (about %.0f), falls to 1/e in %s ms (want %s)' % (
            atk, dec, rise, want_rise, 'never' if fall_ms is None else '%.0f' % fall_ms, 'never' if dec == 127 else '%.0f' % want_fall))
        ok &= abs(rise / want_rise - 1) < 0.1 or abs(rise - want_rise) < 1.5
        ok &= (fall_ms is None) if dec == 127 else (fall_ms is not None and abs(fall_ms / want_fall - 1) < 0.08)
    a, m, p = play(30000, pos=64, drft=127, watch=17); worst = max(worst, m.worst)
    print('DRFT 127 at POS 64 over 22 s: POS wanders %.2f ... %.2f' % (min(p[100:]), max(p[100:]))); ok &= min(p[100:]) < 0.2 and max(p[100:]) > 0.8
    # a BANK change while playing: silent while building, then the new bank
    m = machine(bank=0, pos=64); out = []
    for b in range(400):
        if b == 200: m.c.y[R6 + 2] = BANKV[4]   # BANK: knob 2 since 2026-11-23
        out += [s24(u) for u in m.block(b == 0)]
    out = np.array(out); z = np.abs(out[190 * 32:270 * 32]) < 1e-9; run = best = 0
    for v in z: run = run + 1 if v else 0; best = max(best, run)
    gap = best / 44.1; worst = max(worst, m.worst)
    seg = out[300 * 32:]; ref = model(4, 110.0, 64, 400 * 32)[300 * 32:]; corr = float(np.corrcoef(spectrum(seg)[0], spectrum(ref - ref.mean())[0])[0, 1])
    print('BANK VOX -> CHIP while playing: %.0f ms of silence, then CHIP (spectrum match %.3f)' % (gap, corr)); ok &= gap < 70 and corr > 0.98
    for k in range(8):
        a, m, _ = play(BUILD + 600, f=55.0, pos=127, dtun=127, bank=k); worst = max(worst, m.worst)
        print('%-5s all on: peak %.2f, %d cycles' % (WP.NAMES[k], np.abs(a).max(), m.worst)); ok &= np.abs(a).max() < 1
    a, m, _ = play(BUILD + 200, trig=()); print('before a trig: peak %.4f' % np.abs(a).max()); ok &= np.abs(a).max() < 1e-4
    # 0.7: every PTCH value (ATLAS: f = 244 x 2^((PTCH - 40) / 16)) lands on the nearest semitone, within 1 cent
    off = 0; wrong = 0
    for k in range(128):
        f = 244 * 2 ** ((k - 40) / 16); m = machine(f=f)
        for b in range(BUILD + 2): m.block(b == BUILD)
        got = m.c.n[0] / 8 * 44100 / 2 ** 21; want = 440 * 2 ** (min(round(12 * math.log2(f / 440)), 50) / 12)   # as DRV-ST: above B8 (PTCH 121+) it stays on B8
        c = 1200 * math.log2(got / want); off = max(off, abs(c))
        if abs(c) > 50: wrong += 1
    print('PTCH 0-127: worst %.2f cents from the nearest semitone (B8 at most), %d on the wrong note' % (off, wrong)); ok &= off < 1.5 and wrong == 0
    print('worst %d cycles (x 1.45 = %d clocks, limit 3951)' % (worst, round(worst * 1.45))); ok &= worst * 1.45 < 3951
    print('ALL OK' if ok else 'SOMETHING IS OFF')
