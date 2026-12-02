"""Checks DRV-AT (usr/Synths/SYN-AT_Drelva_MiniAtlantis, v0.4 ... now): PTCH snapped to every scale and key against a Python model.
SCAL and KEY are spread over 0-127: the raw value is read from the json value text (updated 2026-11-13).
Run from the repository root."""
import sys, math
sys.path.insert(0, 'tools')
from usr_sim import load, BASE, R6, R7
import dsp56k, json

def raw_of(stem, name, i):
    """The middle of the i-th value-text range of parameter name."""
    d = json.load(open(stem + '.json', encoding='utf-8'))
    t = next(p for p in d['params'] if p['name'] == name)['value_text'][i]
    return t['value'] if 'value' in t else (t['min'] + t['max']) // 2

SCALES = [(0, 2, 3, 5, 7, 8, 10), (0, 1, 3, 5, 7, 8, 10), (0, 2, 3, 5, 7, 8, 11), (0, 1, 4, 5, 7, 8, 10), (0, 2, 3, 5, 7, 9, 10),
          (0, 1, 3, 5, 6, 8, 10), (0, 3, 5, 7, 10), (0, 7), (0, 1, 7)]
C8 = 4186.009
def q(x): return int(x * 0x7FFFFF)
def P(f): return int(round(f * 2 ** 21 / 44100))

def expected(p, scal, key):
    f = p * 44100 / 2 ** 21
    if scal == 0: return f, False
    x = 12 * math.log2(f / C8); m = round(x); near_edge = abs(abs(x - m) - 0.5) < 0.02
    if scal > 1:
        allowed = SCALES[scal - 2]; d = (m - key) % 12
        while d not in allowed: d -= 1; m -= 1
    return C8 * 2 ** (m / 12), near_edge

class Voice:
    def __init__(self, stem='usr/Synths/SYN-AT_Drelva_MiniAtlantis/syn_ma'):
        self.SC = [raw_of(stem, 'SCAL', i) for i in range(11)]; self.KY = [raw_of(stem, 'KEY', i) for i in range(12)]
        d, w, L, rel, imp = load(stem + '.asm56k', stem + '.json')
        for i in rel: w[i] = (w[i] + BASE) & 0xFFFFFF
        self.n = len(w); self.L = L; c = self.c = dsp56k.DSP()
        for i, x in enumerate(w): c.p[BASE + i] = x
        self.worst = 0
        self.call('INIT')
    def call(self, name):
        c = self.c; c.r[6] = R6; c.r[7] = R7; c.r[1] = 0; c.m = [0xFFFFFF] * 8; c.m[7] = 0x1F
        n = c.cycles; c.run(BASE + self.L[name]); return c.cycles - n
    def set(self, f=98.0, scal=0, key=7, wave=0.3, cut=0.33, res=0.55, env=0.6, dec=0.9997, p=None):
        for i, v in enumerate([P(f) if p is None else p, self.SC[scal], self.KY[key], q(wave), q(cut), q(res), q(env), q(dec)]): self.c.y[R6 + 1 + i] = v
    def block(self, trig=False):
        cy = self.call('TRIG') if trig else 0
        cy += self.call('RENDER'); self.worst = max(self.worst, cy)
        out = []
        for i in range(32):
            v = self.c.y.get(R7 + i, 0); out.append((v - (1 << 24) if v & 0x800000 else v) / (1 << 23))
        return out
    def hz(self): return self.c.y.get(R6 + 13, 0) * 44100 / 2 ** 21

if __name__ == '__main__':
    v = Voice(); bad = 0; worst_cents = 0; n = 0; skipped = 0
    ps = sorted(set(P(20 * 2 ** (i / 37.3)) for i in range(300)))      # 20 Hz ... 5.3 kHz
    for scal in range(11):
        for key in range(12):
            for p in ps:
                v.set(p=p, scal=scal, key=key); v.block()
                e, edge = expected(p, scal, key)
                if edge: skipped += 1; continue
                cents = 1200 * math.log2(v.hz() / e); n += 1; worst_cents = max(worst_cents, abs(cents))
                if abs(cents) > 3:
                    bad += 1
                    if bad < 8: print('BAD scal', scal, 'key', key, 'P', p, 'got %.2f want %.2f' % (v.hz(), e))
    print('words', v.n, '| %d checks (%d on a semitone border left out), %d wrong, worst error %.2f cents, worst cycles %d' % (n, skipped, bad, worst_cents, v.worst))
    print('ALL OK' if bad == 0 else 'SOMETHING IS OFF')
    for name, kw in (('off', {}), ('scale', dict(scal=3, f=131.0)), ('extreme', dict(scal=10, res=1.0, cut=0.6, env=1.0, wave=1.0))):
        v = Voice(); v.set(**kw); out = []
        for b in range(1200): out += v.block(trig=b % 150 == 0)
        print('%-8s %.2f Hz peak %.3f clipped %d cycles %d' % (name, v.hz(), max(map(abs, out)), sum(1 for x in out if abs(x) > 0.999), v.worst))
