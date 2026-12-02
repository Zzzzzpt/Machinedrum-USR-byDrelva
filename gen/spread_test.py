"""Now: DRV-BL scale snap against the DRV-AT model. With HIST=1 also the 2026-11-12 encoder-migration checks:
the encoder spreads: each new machine with the new setting must sound exactly like the old one with the
old setting; DRV-BL with SCAL OFF like v0.1, and its snap like DRV-AT's. Run from the repository root."""
import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
from usr_sim import load, BASE, TABLE, R6, R7, SYM
import dsp56k
A = 'usr/archive/antes_encoder_2026-11-12/'
key_lo = lambda k: math.ceil(32 * k / 3)

class M:
    def __init__(self, stem, track=3):
        d, w, L, rel, imp = load(stem + '.asm56k', stem + '.json'); self.stem = stem
        for i in rel: w[i] = (w[i] + BASE) & 0xFFFFFF
        for i, s in imp: w[i] = (w[i] + SYM[s]) & 0xFFFFFF
        self.L = L; c = self.c = dsp56k.DSP(); self.track = track; self.worst = 0
        for i, x in enumerate(w): c.p[BASE + i] = x
        for i in range(32768): c.x[TABLE + i] = int(round(math.sin(2 * math.pi * i / 32768) * 0x7FFFFF)) & 0xFFFFFF
        c.y[0x7F0] = 0x700; c.y[0x701] = 0x720
    def p(self, vals):
        import usr_layout   # values in the old knob order land where each name lives now (2026-11-23)
        for k, v in usr_layout.adapt(self.stem, vals): self.c.y[R6 + k] = v & 0xFFFFFF
    def call(self, name):
        c = self.c; c.r[6] = R6; c.r[7] = R7; c.r[1] = self.track; c.m = [0xFFFFFF] * 8; c.m[7] = 0x1F
        n = c.cycles; c.run(BASE + self.L[name]); return c.cycles - n
    def block(self, trig=False, inp=None):
        if inp is not None:
            for i in range(32): self.c.y[0x720 + i] = int(inp[i] * 0x7FFFFF) & 0xFFFFFF
        cy = (self.call('TRIG') if trig else 0) + self.call('RENDER'); self.worst = max(self.worst, cy)
        return [self.c.y.get(R7 + i, 0) for i in range(32)]

def q(x): return int(x * 0x7FFFFF)
def P(f): return int(round(f * 2 ** 21 / 44100))
def same(old, new, pold, pnew, blocks, trig_every, inp=None):
    a = M(old); b = M(new); a.p(pold); b.p(pnew); a.call('INIT'); b.call('INIT')
    for k in range(blocks):
        src = inp(k) if inp else None
        if a.block(k % trig_every == 0, src) != b.block(k % trig_every == 0, src): return False, b.worst
    return True, b.worst

def _tests():
  pass
def main():
    ok = True; HIST = __import__('os').environ.get('HIST') == '1'
    if not HIST: print('(the 2026-11-12 migration checks are history: HIST=1 runs them; they differ since gen_dec.py)')
    if HIST:   # the 2026-11-12 encoder migration, against usr/archive/antes_encoder_2026-11-12 (machines changed since)
        # DRV-SI: GRV g (old) == 12 g + 5 (new)
        for g in (0, 1, 3, 6, 7, 9, 10):
            base = [2378, q(0.9998), q(0.5), q(0.35), q(0.38), q(0.7)]
            r, wc = same(A + 'syn_rb5/syn_rb', 'usr/Synths/SYN-SI_Drelva_Sismo_Rumble/syn_rb', base + [g, 37], base + [12 * g + 5, 37], 600 * 20, 600)
            print('SI  GRV %2d same: %s  cycles %d' % (g, r, wc)); ok &= r
        # DRV-AT and DRV-CO: KEY k (old) == key_lo(k) + 1 (new); SCAL already spread in both
        for name, stem, new, extra in (('AT', 'syn_ma/syn_ma', 'usr/Synths/SYN-AT_Drelva_MiniAtlantis/syn_ma', [q(0.3), q(0.33), q(0.55), q(0.6), q(0.9997)]),
                                  ('CO', 'syn_ks/syn_ks', 'usr/retired/Corda/syn_ks', [(7 * 131072) & 0xFFFFFF, q(0.9997), q(0.6), q(0.1), q(0.8)])):
            for k in (0, 4, 7, 11):
                for scal in (3 * 12 + 4, 10 * 12 + 2):
                    for f in (82.0, 196.0, 311.0):
                        r, wc = same(A + stem, new, [P(f), scal, k] + extra, [P(f), scal, key_lo(k) + 1] + extra, 300, 150)
                        ok &= r
                        if not r: print('  %s DIFFERS key %d scal %d f %.0f' % (name, k, scal, f))
            print('%s  KEY spread checked, cycles %d' % (name, wc))
        # DRV-EC: TIME t (old) == 32 t + 10 (new)
        for t in range(4):
            sig = lambda k: [0.6 * math.sin(2 * math.pi * 220 * (32 * k + i) / 44100) if (k % 600) < 6 else 0.0 for i in range(32)]
            base = [q(0.6), 2, q(0.3)]
            r, wc = same(A + 'drv_ec/drv_ec', 'usr/EFXs/EFX-EC_Dirty_Echo/drv_ec', [t] + base, [32 * t + 10] + base, 600 * 8, 600, sig)
            print('EC  TIME %d same: %s  cycles %d' % (t, r, wc)); ok &= r
        # DRV-BL: SCAL OFF sounds like v0.1
        fm = [q(0.9997), 3, q(0.5), q(0.999), 8192]
        for f in (65.0, 196.0, 880.0):
            r, wc = same(A + 'syn_fm/syn_fm', 'usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm', [P(f)] + fm, [P(f)] + fm + [0, 80], 400, 200)
            print('BL  SCAL OFF %.0f Hz same as v0.1: %s  cycles %d' % (f, r, wc)); ok &= r
    # DRV-BL snap against DRV-AT's model
    fm = [q(0.9997), 3, q(0.5), q(0.999), 8192]
    import ma4test
    bad = n = 0; worst = 0; wc = 0
    for scal in range(1, 11):
        for key in range(12):
            for i in range(0, 300, 7):
                p = P(20 * 2 ** (i / 37.3)); e, edge = ma4test.expected(p, scal, key)
                if edge: continue
                m = M('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm'); m.p([p] + fm + [12 * scal + 5, key_lo(key) + 1]); m.call('INIT'); m.block(True)
                got = m.c.y.get(R6 + 15, 0) * 44100 / 2 ** 21; c = abs(1200 * math.log2(got / e)); n += 1
                worst = max(worst, c); wc = max(wc, m.worst); bad += c > 3
    print('BL  snap: %d checks, %d wrong, worst %.2f cents, cycles %d' % (n, bad, worst, wc)); ok &= bad == 0
    print('ALL OK' if ok else 'SOMETHING DIFFERS')

if __name__ == '__main__':
    main()
