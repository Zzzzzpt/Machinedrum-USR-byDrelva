"""DRV-WT 0.3 recipes + PC prototype (path B, 2026-11-16: the POS sweep was dull, the banks too alike).
Each bank = F frames, each frame = signed amplitudes of harmonics 1..H, all in sine phase (what the DSP builds:
128-sample frames in the track memory, built from these recipes when BANK changes). POS morphs frame to frame.
recipes(H, F) is imported by gen_wt.py (the unit) and wttest.py (the check); run this file to render listening WAVs:
python gen/wt03_proto.py -> output/demos/wt03/*.wav   (11 frames x 42 harmonics, exactly as on the unit)"""
import os, wave
import numpy as np
SR = 44100; N = 128
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'output', 'demos', 'wt03')
NAMES = ['VOX', 'ORGAN', 'DIGI', 'PULSE', 'ACID', 'METAL']

def g(x, c, w): return np.exp(-0.5 * ((x - c) / w) ** 2)
def recipes(H=42, F=11):
    k = np.arange(1, H + 1); B = {}
    V = [(800, 1150, 2900), (400, 1600, 2700), (350, 2300, 3000), (450, 800, 2830), (325, 700, 2530), (800, 1150, 2900)]
    fr = []
    for i in range(F):                                   # VOX: vowels A E I O U A on a saw, formants at 110 Hz
        x = i / (F - 1) * (len(V) - 1); a, b = int(x), min(int(x) + 1, len(V) - 1); m = x - a
        fm = [(1 - m) * p + m * q for p, q in zip(V[a], V[b])]
        fr.append((1 / k) * (0.05 + g(k * 110, fm[0], 90) + 0.7 * g(k * 110, fm[1], 120) + 0.4 * g(k * 110, fm[2], 160)))
    B['VOX'] = fr
    bars = [1, 3, 2, 4, 6, 8, 10, 12, 16]; fr = []
    for i in range(F):                                   # ORGAN: drawbars pulled out one after another
        amp = np.zeros(H); lvl = i / (F - 1) * len(bars)
        for j, h in enumerate(bars): amp[h - 1] += min(max(lvl - j + 1, 0), 1) ** 2 if j else 1
        fr.append(amp)
    B['ORGAN'] = fr
    B['DIGI'] = [0.25 / k ** 0.5 * (k <= 2) + g(k, 2 + i * 3.6, 1.2) + 0.5 * g(k, 2 * (2 + i * 3.6) + 1, 1.5) for i in range(F)]
    B['PULSE'] = [np.sin(np.pi * k * (0.5 - 0.47 * i / (F - 1))) / k for i in range(F)]
    fr = []
    for i in range(F):                                   # ACID: saw through a resonant low-pass opening up
        fc = 2 + 26 * (i / (F - 1)) ** 1.6; q = 6
        fr.append(1 / np.sqrt((1 - (k / fc) ** 2) ** 2 + (k / fc / q) ** 2) / (1 + (k / fc) ** 4) / k)
    B['ACID'] = fr
    rng = np.random.default_rng(7); fr = []
    for i in range(F):                                   # METAL: sparse spectra climbing, random signs
        amp = np.zeros(H); amp[0] = 0.6
        for _ in range(6):
            h = int(rng.integers(3 + 2 * i, 12 + 3 * i)); amp[min(h, H) - 1] += rng.choice([-1, 1]) * rng.uniform(0.4, 1)
        fr.append(amp)
    B['METAL'] = fr
    return [[a / np.abs(a).max() for a in B[n]] for n in NAMES]

def quantise(amps):
    """The unit's form: s = round(sign sqrt|a| 127) per harmonic, decoded x|x| with x = s/128; gain = 0.33 / peak."""
    s = np.round(np.sign(amps) * np.sqrt(np.abs(amps)) * 127).astype(int)
    x = s / 128; a = x * np.abs(x)
    t = np.arange(N) / N; w = (a[:, None] * np.sin(2 * np.pi * np.arange(1, len(a) + 1)[:, None] * t)).sum(0)
    return s, 0.33 / np.abs(w).max(), a
def tables(H=42, F=11):
    out = []
    for bank in recipes(H, F):
        fr = []
        for amps in bank:
            s, gain, a = quantise(amps); t = np.arange(N) / N
            fr.append(gain * (a[:, None] * np.sin(2 * np.pi * np.arange(1, H + 1)[:, None] * t)).sum(0))
        out.append(np.array(fr))
    return out

def osc(T, f, pos):
    n = len(pos); ph = (np.arange(n) * f / SR) % 1 * N
    i0 = ph.astype(int); fr = ph - i0; i1 = (i0 + 1) % N
    F = len(T); x = pos * (F - 1); a = np.minimum(x.astype(int), F - 2); m = x - a
    rd = lambda fi: T[fi, i0] * (1 - fr) + T[fi, i1] * fr
    return rd(a) * (1 - m) + rd(a + 1) * m
def voice(T, f, pos, dtun=20, dec=None):
    n = len(pos); y = osc(T, f, pos) + osc(T, f * (1 + 0.03 * (dtun / 128) ** 2), pos)
    if dec: y *= np.exp(-np.arange(n) / (dec * SR))
    return 0.9 * y * np.minimum(np.arange(n) / 88, 1)
def write(name, y):
    d = (np.clip(y, -1, 1) * 32767).astype('<i2').tobytes()
    w = wave.open(os.path.join(OUT, name), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(d); w.close()

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True); allw = []; BAR = 4 * 60 / 138
    for b, T in enumerate(tables()):
        n = int(6 * SR); pos = np.concatenate([np.linspace(0, 1, n // 2), np.linspace(1, 0, n - n // 2)])
        notes = np.concatenate([voice(T, 244.9, np.full(int(BAR * SR), p / 127), dec=0.6) for p in (0, 42, 84, 127)])
        seq = [voice(T, note, np.full(int(BAR / 8 * SR), p), dec=0.12)
               for note, p in zip([55, 55, 110, 55, 82.4, 55, 98, 73.4] * 2, np.linspace(0.1, 0.95, 16))]
        y = np.concatenate([voice(T, 110.0, pos), np.zeros(SR // 2), notes, np.zeros(SR // 2), np.concatenate(seq), np.zeros(SR)])
        write('%d_%s.wav' % (b + 1, NAMES[b]), y); allw.append(y); print('%d_%s %.1f s' % (b + 1, NAMES[b], len(y) / SR))
    write('0_TODOS.wav', np.concatenate(allw)); print('->', OUT)
