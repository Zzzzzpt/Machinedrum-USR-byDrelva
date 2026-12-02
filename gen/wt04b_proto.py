"""DRV-WT 0.4 candidates, round b (2026-11-16: more variety, in the spirit of the Industrial Music Electronics Piston
Honda MKIII): raw digital banks in that spirit (no copied data). Each frame is first made as a 128-sample wave, then
turned into our recipe form (42 harmonics, sine phase, 8-bit) = what the DSP can build today. Each is also rendered RAW
(the 128 samples at 8 bits, no recipe) to hear what the recipe form smooths away (a raw path would need new DSP code).
  CHIP  game-console voices: pulse 50 -> 25 -> 12.5 %, 4-bit stepped triangle, 4-bit saw
  LFSR  waves from a 7-bit noise-register: longer, denser bit patterns along POS
  BITS  a sine crushed from 16 levels down to 2 (sine -> stepped -> square)
  ADDT  additive formations: odd only, even only, primes, octaves, a partial sweeping up
  SYNC  hard sync with a resonant edge, ratio 1 -> 9
  VRBS  like the Verbos Complex Oscillator: sine folded up to ~13 times (TIMBRE), then ORDER: square -> saw -> double saw
  ODSA  like the XAOC Odessa: the harmonic series under a TILT that opens and a comb (DENSITY/PEAKING) sweeping across it
  LQ-V  like the Noise Engineering Loquelic Iteritas VOSIM mode: trains of decaying sine^2 pulses, more pulses + less damping
  LQ-S  Loquelic summation mode: a closed-form sum of harmonics a^k (a -> 1 brightens), then a fold
  LQ-P  Loquelic PM mode: osc B (damped) phase-modulates osc A, MOD up, final fold
(also in mind: the Noise Engineering Loquelic Iteritas, the Verbos Complex Oscillator and the XAOC Odessa.)
python gen/wt04b_proto.py -> output/demos/wt04b/*.wav"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wt03_proto as P, wt04_proto as Q
N = 128; H = 42; F = 11; t = np.arange(N) / N
OUT = os.path.join(os.path.dirname(P.OUT), 'wt04b')
def tri(x): return 1 - 4 * np.abs((x % 1) - 0.5)
def q(x, bits): L = 2 ** bits; return np.round((x + 1) / 2 * (L - 1)) / (L - 1) * 2 - 1
def lfsr(n, taps, seed=1):
    s, out = seed, []
    for _ in range(n):
        b = 0
        for tp in taps: b ^= (s >> tp) & 1
        out.append(s & 1); s = (s >> 1) | (b << 6)
    return np.array(out) * 2.0 - 1
def waves():
    W = {}
    ch = []
    for i in range(F):
        if i < 4: d = [0.5, 0.375, 0.25, 0.125][i]; ch.append(np.where(t < d, 1.0, -1.0))
        elif i < 8: ch.append(q(tri(t + 0.25), [6, 5, 4, 3][i - 4]))
        else: ch.append(q(2 * (t % 1) - 1, [5, 4, 3][i - 8]))
    W['CHIP'] = ch
    W['LFSR'] = [np.repeat(lfsr(n, (0, 1 + (i % 5)), seed=1 + i), N // n)[:N] for i, n in enumerate([2, 4, 4, 8, 8, 16, 16, 32, 32, 64, 128])]
    W['BITS'] = [q(np.sin(2 * np.pi * t), b) if b > 1 else np.sign(np.sin(2 * np.pi * t) + 1e-9) for b in np.linspace(4, 1, F).round().astype(int)]
    W['BITS'] = [q(np.sin(2 * np.pi * t), b) for b in [5, 4, 4, 3, 3, 2, 2, 2, 1.6, 1.3, 1]]
    k = np.arange(1, H + 1); primes = np.isin(k, [1, 2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41])
    sets = [(k % 2) / k, (k == 1) + (k % 2 == 0) / k, primes / k ** 0.7, np.isin(k, [1, 2, 4, 8, 16, 32]) * 1.0,
            (k == 1) + 0.8 * (k == 3) + 0.8 * (k == 5) + 0.8 * (k == 7)] + [(k == 1) * 0.7 + Q.P.g(k, c, 0.8) for c in (6, 10, 15, 21, 28, 36)]
    W['ADDT'] = [(a[:, None] * np.sin(2 * np.pi * k[:, None] * t)).sum(0) for a in sets]
    W['SYNC'] = [np.sin(2 * np.pi * (1 + 8 * i / (F - 1)) * t) * (1 - t) ** (0.3 + i * 0.15) for i in range(F)]
    vr = [np.sin(np.pi / 2 * G * np.sin(2 * np.pi * t)) for G in (1, 1.6, 2.5, 3.5, 5, 7, 9.5, 13)]
    sq = np.sign(np.sin(2 * np.pi * t)); saw = 2 * (t % 1) - 1; saw2 = 2 * ((2 * t) % 1) - 1
    W['VRBS'] = vr + [0.5 * sq + 0.5 * saw, saw, 0.4 * saw + 0.6 * saw2]
    fr = []
    for i in range(F):
        x = i / (F - 1); tilt = 2.2 - 1.6 * x; dens = 3 + 5 * x
        comb = (0.5 + 0.5 * np.cos(2 * np.pi * (k / dens + 0.9 * x))) ** (1 + 4 * x)
        fr.append(((k ** -tilt) * (0.15 + comb))[:, None] * np.sin(2 * np.pi * k[:, None] * t))
    W['ODSA'] = [f.sum(0) for f in fr]
    fold = lambda x, g: np.sin(np.pi / 2 * g * x)
    vo = []
    for i in range(F):
        n = 1 + i // 2; T = 1 / n; damp = 0.75 - 0.06 * i; ph = (t % T) / T
        vo.append(np.sin(np.pi * ph) ** 2 * damp ** np.floor(t / T) - 0.3)
    W['LQ-V'] = vo
    W['LQ-S'] = [fold((a[:, None] * np.sin(2 * np.pi * k[:, None] * t)).sum(0) / np.abs((a[:, None] * np.sin(2 * np.pi * k[:, None] * t)).sum(0)).max(), 1 + 1.5 * (i > 6) * (i - 6))
                 for i, a in enumerate([(0.15 + 0.08 * j) ** (k - 1) * (1 if j < 7 else 1 + 0 * k) for j in range(F)])]
    W['LQ-P'] = [fold(np.sin(2 * np.pi * t + (0.4 + 0.5 * i) * np.sin(2 * np.pi * 2 * t) * np.exp(-(3 - 0.25 * i) * t)), 1 + 0.25 * i) for i in range(F)]
    return {n: [w / np.abs(w).max() for w in v] for n, v in W.items()}
def to_recipe(w):
    """magnitude of each harmonic, given sine phase with the sign of its sine part (our format holds no cosines)"""
    X = np.fft.rfft(w)[1:H + 1]; mag = np.abs(X) * 2 / N; sgn = np.where(-X.imag >= 0, 1, -1)
    a = mag * sgn; return a / np.abs(a).max()
def raw_table(ws): return np.array([np.round(w * 127) / 128 * 0.25 for w in ws])
if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True); P.OUT = OUT; SR = P.SR; BAR = 4 * 60 / 138; allw = []
    def render(T):
        n = int(6 * SR); pos = np.concatenate([np.linspace(0, 1, n // 2), np.linspace(1, 0, n - n // 2)])
        notes = np.concatenate([P.voice(T, 244.9, np.full(int(BAR * SR), p / 127), dec=0.6) for p in (0, 42, 84, 127)])
        seq = [P.voice(T, note, np.full(int(BAR / 8 * SR), p), dec=0.12)
               for note, p in zip([55, 55, 110, 55, 82.4, 55, 98, 73.4] * 2, np.linspace(0.1, 0.95, 16))]
        return np.concatenate([P.voice(T, 110.0, pos), np.zeros(SR // 2), notes, np.zeros(SR // 2), np.concatenate(seq), np.zeros(SR)])
    for j, (name, ws) in enumerate(waves().items()):
        rec = Q.table([to_recipe(w) for w in ws]); raw = raw_table(ws)
        y = render(rec); P.write('%d_%s_MD.wav' % (j + 1, name), y); allw.append(y)
        P.write('%d_%s_RAW.wav' % (j + 1, name), render(raw))
        print('%d_%s  %.1f s (MD = as the WT can build it, RAW = the same waves unsmoothed)' % (j + 1, name, len(y) / SR))
    P.write('0_TODOS_MD.wav', np.concatenate(allw)); print('->', OUT)
