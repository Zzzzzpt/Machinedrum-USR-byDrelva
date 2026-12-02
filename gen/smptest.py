"""SMP-PL (was SMP-GR) in the simulator. The two firmware services are stood in for here (SAMPLE_INFO, SAMPLE_READ, as the MDS
standard describes them), fed with real 12-bit samples: the unit's backup in Samples/backup when it is
there (local only), otherwise a synthetic decaying tone.
Run from the repository root: python gen/smptest.py gen [demo.wav]"""
import sys, os, math, wave, struct
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools'); sys.path.insert(0, 'tools/os')
import numpy as np, usr_sim, dsp56k
from usr_sim import BASE, R6, R7, TMPX, TMPY
STEM = 'usr/Synths/SMP-PL_Sample_Player/smp_gr'
H_INFO, H_READ = 0x3F000, 0x3F100
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
U = lambda v: int(v / 128 * 8388608)
PITCH = lambda v: int(round(2048 * 2 ** (v / 16)))
SK = 160        # 0.7: the declick shapes the first 160 samples after a jump; sample-exact checks start after it
G = 0.5         # 1.3: the machine's own level, fixed at the old LEV default 64
TOL = 0.01      # the envelope is truncated at each sample (24 bits), so over 50,000 samples it sits up to 0.006 under the ideal one

def bank():
    """21 slots of 12-bit integers: the set on the unit now (Samples/bank; SPEED in gen_smp.py
    must match it), otherwise the factory set."""
    out = []
    try:
        import sds
        new = os.environ.get('SMP_BANK', 'Samples/bank')   # SMP_BANK = a bank folder to test before sending          # one NN_name.syx per display slot NN (1-based); a missing slot = empty
        if os.path.isdir(new):
            fs = {int(f[:2]): f for f in os.listdir(new) if f.endswith('.syx')}
            for i in range(21):
                out.append(sds.parse(open(os.path.join(new, fs[i + 1]), 'rb').read())[1] if i + 1 in fs else [])
            return out, True
        fab = 'Samples/factory'
        fs = sorted(f for f in os.listdir(fab) if f.endswith('.syx'))
        for f in fs:
            out.append(sds.parse(open(os.path.join(fab, f), 'rb').read())[1])
        return out, True
    except Exception:
        n = 20000
        tone = [int(1800 * math.sin(2 * math.pi * 220 * i / 44100) * math.exp(-i / 6000)) for i in range(n)]
        return [tone] * 21, False

class M:
    def __init__(self, samples):
        d, w, L, rel, imp = usr_sim.load(STEM + '.asm56k', STEM + '.json')
        sym = dict(usr_sim.SYM); sym[9] = H_INFO; sym[10] = H_READ
        for i in rel: w[i] = (w[i] + BASE) & 0xFFFFFF
        for i, s in imp: w[i] = (w[i] + sym[s]) & 0xFFFFFF
        self.L = L; c = self.c = dsp56k.DSP(); self.S = samples; self.worst = 0; self.calls = 0
        for i, x in enumerate(w): c.p[BASE + i] = x
        c.hooks[H_INFO] = self.info; c.hooks[H_READ] = self.read
    def info(self, c):
        self.calls += 1; c.cycles += 149; self.slot = c.y0
        ok = c.x0 == 0 and 0 <= c.y0 < len(self.S) and len(self.S[c.y0])
        c.a = (len(self.S[c.y0]) << 24) if ok else 0; c.b = (0x010000 << 24) if ok else 0; c.x1 = 0xFFFFFF
    def read(self, c):
        self.calls += 1; n = c.n[0]; c.cycles += 202 + 33 * n
        ok = c.x0 == 0 and 0 <= c.y0 < len(self.S) and 1 <= n <= 32
        s = self.S[c.y0] if ok else []
        for i in range(32):
            p = c.y.get(TMPY + i, 0); p = p - (1 << 24) if p & 0x800000 else p
            c.x[TMPX + i] = (s[p] << 12) & 0xFFFFFF if ok and i < n and 0 <= p < len(s) else 0
        c.a = (1 << 24) if ok else 0
        c.b = 0x123456 << 24; c.x0 = c.x1 = c.y0 = c.y1 = 0x555555; c.r[0] = 0x1234   # services clobber the working registers
    def p(self, slot=None, ptch=64, strt=0, dec=127, rev=0, scan=0, loop=0, atk=0):
        import gen_smp; slot = K0 if slot is None else slot; raw = (gen_smp.SMPL_LO[slot] + gen_smp.SMPL_HI[slot]) // 2 if slot < 20 else gen_smp.SMPL_LO[20]   # 0.7: SMPL is raw 0..127
        import usr_layout   # old knob order in, each value where its name lives now (2026-11-23)
        for k, v in usr_layout.adapt(STEM, [PITCH(ptch), raw, U(strt), U(dec), U(127 if rev == 1 else rev), U(scan), U(loop), U(atk)]):   # 1.5: REV 0..127 (a chance), rev=1 = always
            self.c.y[R6 + k] = v & 0xFFFFFF
    def call(self, name):
        c = self.c; c.r[6] = R6; c.r[7] = R7; c.m = [0xFFFFFF] * 8; c.m[7] = 0x1F
        n = c.cycles; c.run(BASE + self.L[name]); return c.cycles - n
    def play(self, blocks, trig=(0,)):
        out = []
        for b in range(blocks):
            cy = (self.call('TRIG') if b in trig else 0) + self.call('RENDER'); self.worst = max(self.worst, cy)
            out += [s24(self.c.y.get(R7 + i, 0)) for i in range(32)]
        return np.array(out)

if __name__ == '__main__':
    S, real = bank(); ok = True
    import gen_smp
    ONE = [k for k, v in enumerate(gen_smp.SPEED) if v == 0 and len(S[k])]   # 1/1 slots of the bank tested
    K0 = max(ONE, key=lambda k: len(S[k]))   # the longest one: reference for pitch, STRT, REV, LOOP, ATK (was slot 3)
    print('1/1 slots:', ' '.join('%02d' % (k + 1) for k in ONE), '| reference slot %02d' % (K0 + 1))
    print('samples:', 'read back from the unit' if real else 'synthetic (no backup folder here)')
    ref = lambda k: np.array(S[k]) / 2048.0
    def run(blocks, **kw):
        m = M(S); m.call('INIT'); m.p(**kw); return m.play(blocks), m
    # 1. original pitch: sample for sample
    for k in ONE:                             # slots stored at 1/1 (SPEED 0): sample for sample
        a, m = run(len(S[k]) // 32 + 4, slot=k); r = ref(k); e = np.abs(a[SK:len(r)] - r[SK:] * G).max()
        tail = np.abs(a[len(r):]).max()
        print('slot %2d, PTCH 64: worst difference to the sample %.5f, after the end %.5f' % (k, e, tail)); ok &= e < TOL and tail == 0
    # 2. pitch: an octave up and down, and a non-integer step
    r = ref(K0)
    for v, ratio in ((80, 2.0), (48, 0.5), (71, 2 ** (7 / 16))):
        a, m = run(int(len(r) / ratio) // 32 + 4, ptch=v); n = int(len(r) / ratio) - 40
        st = PITCH(v) / 32768; idx = np.floor(np.arange(n) * st).astype(int); e = np.abs(a[SK:n] - r[idx][SK:] * G).max()
        print('PTCH %3d (x %.3f): worst difference %.5f' % (v, st, e)); ok &= e < TOL and abs(st - ratio) < 0.01
    # 3. start point
    a, m = run(200, strt=64); st = len(r) // 2
    e = np.abs(a[SK:6000] - r[st + SK:st + 6000] * G).max(); print('STRT 64: starts at frame %d, worst difference %.5f' % (st, e)); ok &= e < TOL
    # 4. reverse
    a, m = run(len(r) // 32 + 4, rev=1); e = np.abs(a[SK:len(r)] - r[::-1][SK:] * G).max()
    print('REV: worst difference to the reversed sample %.5f, after the end %.5f' % (e, np.abs(a[len(r):]).max())); ok &= e < TOL
    a, m = run(300, rev=1, strt=64); e = np.abs(a[SK:6000] - r[::-1][len(r) // 2 + SK:len(r) // 2 + 6000] * G).max()
    print('REV + STRT 64: worst difference %.5f' % e); ok &= e < TOL
    # 5. decay, level, retrigger, empty slot
    a, m = run(400, dec=64); b, _ = run(400); tau = 0.01 * 200 ** (64 / 126); n = int(tau * 44100); w = slice(n - 300, n + 300)
    g = np.abs(a[w]).sum() / np.abs(b[w]).sum(); print('DEC 64: level after %.0f ms is %.3f of DEC 127 (1/e = 0.368)' % (tau * 1000, g)); ok &= abs(g - 0.368) < 0.03
    a, m = run(len(r) // 32, dec=127); g = np.abs(a[-4000:]).sum() / np.abs(r[len(a) - 4000:len(a)]).sum() / G; print('DEC 127: the last 4000 frames are at %.4f of the sample' % g); ok &= g > 0.99
    # 1.3 SCAN: each trig starts at a random frame between STRT and STRT + rest x (SCAN/128)^2 / 3 (1.5), and plays the sample from there
    r = ref(K0)
    for sv, st, rv in ((40, 0, 0), (100, 32, 0), (127, 0, 0), (80, 20, 1)):
        m = M(S); m.call('INIT'); m.p(slot=K0, scan=sv, strt=st, rev=rv); seen = []; bad = 0; rr = r[::-1] if rv else r
        s0 = len(r) * st // 128; hi = s0 + (len(r) - s0) * (sv / 128) ** 2 / 3   # 1.5: a third
        for t in range(12):
            a = m.play(60); n = 1500; best = None
            for o in range(int(s0), int(hi) + 2):
                if o + SK + n <= len(r) and np.abs(a[SK:SK + n] - rr[o + SK:o + SK + n] * G).max() < TOL: best = o; break
            bad += best is None; seen.append(best)
        ok_ = bad == 0 and len(set(seen)) >= 10
        print('SCAN %3d STRT %d%s: 12 trigs start at %s (range %d..%d), %d not matched' % (sv, st, ' REV' if rv else '', ' '.join(str(x) for x in seen[:6]) + ' ...', s0, hi, bad)); ok &= ok_
    # 1.5 REV as a chance: 200 trigs each, counted by the direction of the first frames
    fw, bw = r[SK:SK + 800] * G, r[::-1][SK:SK + 800] * G
    for rv, want in ((0, 0), (32, 0.25), (64, 0.5), (96, 0.75), (126, 126 / 128), (127, 1)):
        m = M(S); m.call('INIT'); m.p(slot=K0, rev=rv); n_bw = n_bad = 0
        for t_ in range(200):
            a = m.play(30)
            if np.abs(a[SK:SK + 800] - bw).max() < TOL: n_bw += 1
            elif np.abs(a[SK:SK + 800] - fw).max() >= TOL: n_bad += 1
        got = n_bw / 200; good = n_bad == 0 and (got == want if want in (0, 1) else abs(got - want) < 0.1)
        print('REV %3d: %3d of 200 trigs backwards (%.2f, want %.2f), %d neither' % (rv, n_bw, got, want, n_bad)); ok &= good
    a, m = run(200, scan=0); b, _ = run(200); print('SCAN 0: same as before, difference %.6f' % np.abs(a - b).max()); ok &= np.abs(a - b).max() == 0
    m = M(S); m.call('INIT'); m.p(); a = m.play(400, trig=(0, 200)); e = np.abs(a[6400 + SK:6400 + 3000] - a[SK:3000]).max(); print('retrigger: restarts identical after the declick, difference %.5f' % e); ok &= e < 1e-3
    S2 = list(S); S2[5] = []; m = M(S2); m.call('INIT'); m.p(slot=5); a = m.play(50); print('empty slot: peak %.5f' % np.abs(a).max()); ok &= np.abs(a).max() == 0
    # 7. 0.6: the stored speed, LOOP, ATK
    import gen_smp
    for k in range(21):
        if not len(S[k]) or gen_smp.SPEED[k] == 0:
            continue
        sh = gen_smp.SPEED[k]; r = ref(k); n = min(len(r) << sh, 20000) - 64
        a, m = run(n // 32 + 4, slot=k); idx = np.arange(n) >> sh; e = np.abs(a[SK:n] - r[idx][SK:] * G).max()
        print('slot %2d stored at 1/%d, PTCH 64: plays at 1/%d, worst difference %.5f' % (k + 1, 1 << sh, 1 << sh, e)); ok &= e < TOL
    k = 0; r = ref(k); sh = gen_smp.SPEED[k]; full = len(r) << sh
    a, m = run(int(full * 3) // 32, slot=k, loop=127); late = np.abs(a[int(full * 2):int(full * 2.5)]).max()
    print('LOOP 127 on slot 1: still sounding at 2x its length, peak %.3f' % late); ok &= late > 0.05
    for lv in (20, 64):
        a, m = run(3000, slot=K0, loop=lv); L = max(256, int(len(ref(K0)) * (lv / 128) ** 2)); e = np.abs(a[L + SK:L + 2000] - a[SK:2000]).max()
        print('LOOP %d on slot 3: loop of %d frames repeats, difference %.5f (the envelope drifts by truncation)' % (lv, L, e)); ok &= e < TOL
    a, m = run(400, slot=K0, loop=64, rev=1); b, _ = run(400, slot=K0, rev=1); print('LOOP with REV is ignored: difference %.5f' % np.abs(a - b).max()); ok &= np.abs(a - b).max() == 0
    for av in (40, 80):
        a, m = run(1500, slot=K0, atk=av); b, _ = run(1500, slot=K0); tau = 0.01 * 200 ** (av / 126); n = int(tau * 44100)
        g0 = np.abs(a[:64]).sum() / max(np.abs(b[:64]).sum(), 1e-9); w = slice(n - 200, n + 200); g = np.abs(a[w]).sum() / np.abs(b[w]).sum()
        print('ATK %d: first 64 frames at %.3f, after %.0f ms at %.3f (1 - 1/e = 0.632)' % (av, g0, tau * 1000, g)); ok &= g0 < 0.05 and abs(g - 0.632) < 0.05
    a, m = run(200, slot=K0, atk=0); b, _ = run(200, slot=K0); print('ATK 0: same as before, difference %.6f' % np.abs(a - b).max()); ok &= np.abs(a - b).max() == 0
    # 9. 0.7 declick: the largest step between samples at a retrigger and across loop points, against the sample's own
    step = lambda x: np.abs(np.diff(x)).max()
    for k, st in ((2, 40), (7, 64), (12, 90)):
        r = ref(k); m = M(S); m.call('INIT'); m.p(slot=k, strt=st); a = m.play(80, trig=(0, 40))
        nat = step(r) * G; j0 = abs(a[0]); jr = abs(a[1280] - a[1279]); rest = step(a[1280 + SK:2560])
        print('declick slot %2d STRT %d: first sample %.4f, step at the retrigger %.4f, largest step of the sample %.4f' % (k + 1, st, j0, jr, nat))
        ok &= j0 < 0.02 and jr <= max(nat, rest) * 1.05 + 1e-3
    for lv in (20, 40):
        r = ref(K0); a, m = run(3000, slot=K0, loop=lv); nat = step(r) * G; got = step(a)
        print('declick LOOP %d on slot 3: largest step over 3000 blocks %.4f, largest step of the sample %.4f' % (lv, got, nat))
        # A real sample's own largest step is the bar; the smooth synthetic tone has almost none, so there a loop
        # seam only has to stay under 0.05 (a click well below what the ear would catch at the loop point).
        ok &= got <= (nat * 1.05 + 1e-3 if real else max(nat * 1.05 + 1e-3, 0.05))
    # 8. 0.8: SMPL 5 settings per slot, matching the names the unit shows
    import json
    vt = next(p for p in json.load(open(STEM + '.json'))['params'] if p['name'] == 'SMPL')['value_text']
    bad = 0
    for v in range(128):
        m = M(S); m.call('INIT'); m.p(); m.c.y[R6 + 2] = v; m.call('TRIG')
        shown = next(i for i, t in enumerate(vt) if t['min'] <= v <= t['max'])
        bad += m.slot != shown or m.slot != min(v // 5, 20)
    print('SMPL 0..127: slot played = name shown on every setting, %d wrong; slot 21 from %d' % (bad, vt[20]['min'])); ok &= bad == 0
    # 6. cycles, every setting, with the service costs
    worst = 0
    for k in range(21):
        for v in (0, 64, 127):
            for rv in (0, 1):
                m = M(S); m.call('INIT'); m.p(slot=k, ptch=v, rev=rv, scan=127, strt=30, dec=126 if rv else 127, loop=0 if rv else 30, atk=100); m.play(40, trig=(0, 20)); worst = max(worst, m.worst)
    print('worst %d cycles with SAMPLE_INFO 149 + SAMPLE_READ 1258 included (limit 3951)' % worst); ok &= worst < 3951
    print('ALL OK' if ok else 'SOMETHING IS OFF')
    if len(sys.argv) > 2:
        seq = []
        def hit(n, **kw):
            m = M(S); m.call('INIT'); m.p(**kw); return m.play(n)
        G = 0.25 * 44100 // 32
        for kw in (dict(), dict(), dict(ptch=80), dict(ptch=48), dict(ptch=56), dict(ptch=72), dict(rev=1), dict(strt=40), dict(dec=90), dict(dec=90, ptch=72),
                   dict(slot=7), dict(slot=7, ptch=48), dict(slot=15), dict(slot=15, rev=1), dict(slot=3, ptch=40)):
            n = int(min(len(S[kw.get('slot', 2)]) / (PITCH(kw.get('ptch', 64)) / 32768), 3 * 44100) // 32 + G)
            seq.append(hit(n, **kw))
        x = np.concatenate(seq) * 0.9
        w = wave.open(sys.argv[2], 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()); w.close(); print('wrote', sys.argv[2], '%.1f s' % (len(x) / 44100))
