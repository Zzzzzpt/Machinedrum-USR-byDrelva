"""DRV-WT 0.4 candidates (2026-11-16: keep VOX + METL, change the other 4; idea: a bank like the Tiptop/Buchla 258t).
Same frame format as wt03_proto (11 frames x 42 harmonics, sine phase, 8-bit sqrt code + gain word per frame), so the DSP
code stays as it is. Candidates: 258S (258t osc 1: sine -> saw), 258Q (258t osc 2: sine -> square), 258F (the 258 pair
patched FM, 1:1, index 0 -> 7), CORO (a second voice bank: low male choir, O U A E), GONG (a darker METL: sparse low partials).
New gain rule tried: equal loudness over POS (RMS target, peak capped) instead of equal peak.
python gen/wt04_proto.py -> output/demos/wt04/*.wav"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wt03_proto as P
from math import factorial
OUT = os.path.join(os.path.dirname(P.OUT), 'wt04')
CAND = ['258S', '258Q', '258F', 'CORO', 'GONG']

def jn(n, x, terms=40):
    n0 = abs(n); s = sum((-1) ** m * (x / 2) ** (2 * m + n0) / (factorial(m) * factorial(m + n0)) for m in range(terms))
    return s * (-1) ** n0 if n < 0 else s
def candidates(H=42, F=11):
    k = np.arange(1, H + 1); B = {}
    # 258S: sine -> saw; the harmonics come in from the bottom as the shape knob turns (soft knee, Buchla-like round saw)
    B['258S'] = [(1 / k) * np.exp(-np.maximum(k - 1, 0) / (0.05 + 40 * (i / (F - 1)) ** 2.2)) for i in range(F)]
    # 258Q: sine -> square; odd harmonics only, same knee
    B['258Q'] = [(k % 2) / k * np.exp(-np.maximum(k - 1, 0) / (0.05 + 40 * (i / (F - 1)) ** 2.2)) for i in range(F)]
    # 258F: osc 2 frequency-modulating osc 1 at 1:1 -> sin(t + I sin t) = sum J_n(I) sin((1+n) t)
    fr = []
    for i in range(F):
        I = 7 * (i / (F - 1)) ** 1.3; amp = np.zeros(H)
        for n in range(-H - 1, H):
            h = 1 + n
            if h > 0 and h <= H: amp[h - 1] += jn(n, I)
            elif h < 0 and -h <= H: amp[-h - 1] -= jn(n, I)
        fr.append(amp)
    B['258F'] = fr
    # CORO: male choir vowels on a saw at 82 Hz formants (lower, rounder than VOX), O U A E O
    V = [(450, 800, 2830), (325, 700, 2530), (700, 1220, 2600), (530, 1840, 2480), (450, 800, 2830)]
    g = P.g; fr = []
    for i in range(F):
        x = i / (F - 1) * (len(V) - 1); a, b = int(x), min(int(x) + 1, len(V) - 1); m = x - a
        fm = [(1 - m) * p + m * q for p, q in zip(V[a], V[b])]
        fr.append((1 / k) * (0.03 + g(k * 82, fm[0], 60) + 0.8 * g(k * 82, fm[1], 90) + 0.5 * g(k * 82, fm[2], 140)
                             + 0.3 * g(k * 82, fm[2] + 700, 200)))
    B['CORO'] = fr
    # GONG: like METL but lower and denser at the bottom, partials clustered (beating pairs), growing upward slowly
    rng = np.random.default_rng(11); fr = []
    for i in range(F):
        amp = np.zeros(H); amp[0] = 0.5
        for _ in range(5):
            h = int(rng.integers(2 + i, 7 + 2 * i)); s = rng.choice([-1, 1]); v = rng.uniform(0.5, 1)
            amp[min(h, H) - 1] += s * v; amp[min(h + 1, H) - 1] -= s * v * 0.7
        fr.append(amp)
    B['GONG'] = fr
    return {n: [a / np.abs(a).max() for a in B[n]] for n in CAND}

def table(bank, H=42, rms_rule=True):
    t = np.arange(P.N) / P.N; fr = []
    for amps in bank:
        s, gain, a = P.quantise(amps)
        w = (a[:, None] * np.sin(2 * np.pi * np.arange(1, H + 1)[:, None] * t)).sum(0)
        if rms_rule: gain = min(0.15 / np.sqrt((w ** 2).mean()), 0.33 / np.abs(w).max())
        fr.append(gain * w)
    return np.array(fr)
def rms_db(T): return [20 * np.log10(np.sqrt((f ** 2).mean())) for f in T]

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True); BAR = 4 * 60 / 138; SR = P.SR; allw = []
    old = dict(zip(P.NAMES, P.recipes()))
    banks = [('VOX', old['VOX'])] + [(n, b) for n, b in candidates().items()] + [('METL', old['METAL'])]
    for j, (name, bank) in enumerate(banks):
        T = table(bank); T0 = table(bank, rms_rule=False)
        n = int(6 * SR); pos = np.concatenate([np.linspace(0, 1, n // 2), np.linspace(1, 0, n - n // 2)])
        notes = np.concatenate([P.voice(T, 244.9, np.full(int(BAR * SR), p / 127), dec=0.6) for p in (0, 42, 84, 127)])
        seq = [P.voice(T, note, np.full(int(BAR / 8 * SR), p), dec=0.12)
               for note, p in zip([55, 55, 110, 55, 82.4, 55, 98, 73.4] * 2, np.linspace(0.1, 0.95, 16))]
        y = np.concatenate([P.voice(T, 110.0, pos), np.zeros(SR // 2), notes, np.zeros(SR // 2), np.concatenate(seq), np.zeros(SR)])
        P.OUT = OUT; P.write('%d_%s.wav' % (j + 1, name), y); allw.append(y)
        a, b = rms_db(T0), rms_db(T)
        print('%d_%-4s %.1f s  level over POS: equal-peak %5.1f..%5.1f dB (spread %4.1f)  ->  equal-loud %5.1f..%5.1f (spread %4.1f)'
              % (j + 1, name, len(y) / SR, min(a), max(a), max(a) - min(a), min(b), max(b), max(b) - min(b)))
    P.write('0_TODOS.wav', np.concatenate(allw)); print('->', OUT)
