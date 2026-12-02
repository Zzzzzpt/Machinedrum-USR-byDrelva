"""DRV-WT 0.4 banks (2026-11-16): VOX METL from 0.3, plus ADDT LFSR CHIP (in the
spirit of the IME Piston Honda MkIII), ODSA (XAOC Odessa), VRBS (Verbos Complex Oscillator), LQ-P (NE Loquelic Iteritas PM).
No data copied from any module: every wave is made here (gen/wt03_proto.py, gen/wt04b_proto.py).
Neighbouring waves are sign-aligned (new banks only). Gain per wave = equal loudness over POS (RMS 0.15, peak capped at 0.33) instead of 0.3's equal peak.
Imported by gen/gen_wt.py (the unit) and gen/wttest.py (the check), same interface as wt03_proto."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wt03_proto as P, wt04b_proto as R
SR, N = P.SR, P.N; osc = P.osc; voice = P.voice
NAMES = ['VOX', 'METAL', 'ADDT', 'LFSR', 'CHIP', 'ODSA', 'VRBS', 'LQ-P']
SHORT = ['VOX', 'METL', 'ADDT', 'LFSR', 'CHIP', 'ODSA', 'VRBS', 'LQ-P']   # the unit shows 4 letters
def recipes(H=42, F=11):
    old = dict(zip(P.NAMES, P.recipes(H, F))); new = R.waves()
    return [old[n] if n in old else aligned([R.to_recipe(w) for w in new[n]], H) for n in NAMES]
def aligned(frames, H):
    """flip a wave when it is opposite to the one before (sounds the same alone, stops the POS morph cancelling)"""
    t = np.arange(N) / N; S = np.sin(2 * np.pi * np.arange(1, H + 1)[:, None] * t); out = [frames[0]]
    for a in frames[1:]: out.append(-a if (out[-1] @ S) @ (a @ S) < 0 else a)
    return out
def quantise(amps):
    s, _, a = P.quantise(amps); t = np.arange(N) / N
    w = (a[:, None] * np.sin(2 * np.pi * np.arange(1, len(a) + 1)[:, None] * t)).sum(0)
    return s, min(0.15 / np.sqrt((w ** 2).mean()), 0.33 / np.abs(w).max()), a
def tables(H=42, F=11):
    out = []; t = np.arange(N) / N
    for bank in recipes(H, F):
        fr = []
        for amps in bank:
            s, gain, a = quantise(amps)
            fr.append(gain * (a[:, None] * np.sin(2 * np.pi * np.arange(1, H + 1)[:, None] * t)).sum(0))
        out.append(np.array(fr))
    return out
