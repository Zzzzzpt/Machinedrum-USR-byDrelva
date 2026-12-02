"""DRV-PZ demo (0.2 by default; PZ_STEM=usr/archive/drv_pz_v01/drv_pz PZ_OUT=... renders the same scenes on 0.1) (simulator), 138 BPM, a kick in every scene, the real EFX-EC sim as a send.
Scene 0 plays the same line on DRV-BL first (the A/B: what the folder adds).
Run from the repository root: python gen/pzdemo.py gen  ->  usr/Synths/SYN-PZ_Drelva_Pizza/sim_demo_drv_pz_v01.wav"""
import sys, math, wave
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T
import os
from pztest import params, s24, SR, STEM
STEM = os.environ.get('PZ_STEM', STEM); OUT = os.environ.get('PZ_OUT', 'usr/Synths/SYN-PZ_Drelva_Pizza/sim_demo_drv_pz_v02.wav')
import ec4test
BPB = 600; STEP = BPB // 4; BAR = 16 * STEP
ROOT = {'A': 110.0, 'C': 130.81, 'D#': 155.56, 'F#': 185.0}       # the tonic axis: never lands
def kick(n=12000):
    i = np.arange(n) / SR; f = 48 + 170 * np.exp(-i / 0.018); ph = np.cumsum(2 * math.pi * f / SR)
    return 0.9 * np.sin(ph) * np.exp(-i / 0.11) * np.minimum(1, np.arange(n) / 40)
def bl_params(f, dec=50, rati=3, fm=64, fdec=40):
    # DRV-BL in its OLD knob order (usr_layout.adapt moves them): PTCH DEC RATI FM FDEC DTUN SCAL KEY
    return [T.P(f), T.q(dec / 127), rati, T.q((fm / 127) ** 2), T.q(fdec / 127), 8192, 0, 0]
LINE = {0: 12, 3: 12, 6: 19, 10: 12, 13: 15}
# (name, bars, machine, line, cycle, params, sweep (Y offset, lo, hi, period in blocks), per-step locks, roots, echo)
SCENES = [
 ('0a A/B: a mesma linha no DRV-BL (RATI 2x, FM 64)', 4, 'BL', LINE, 16, dict(dec=50, fm=64, fdec=40), None, None, ['A'], dict(time=48, fb=40, driv=30, damp=60)),
 ('0b A/B: a mesma linha no DRV-PZ (RATI 2, FM 40, FOLD 40, EMOD 80)', 4, 'PZ', LINE, 16, dict(rati=3, fm=40, fold=40, emod=80, dec=50, lpf=110), None, None, ['A'],
  dict(time=48, fb=40, driv=30, damp=60)),
 ('1 FOLD swept by an LFO (2 bars, 10..110), 5-step cycle', 8, 'PZ', {0: 12, 2: 19}, 5, dict(rati=1, fm=24, emod=50, dec=45, lpf=100),
  (4, 10, 110, 2 * BAR), None, ['A'], dict(time=48, fb=50, driv=30, damp=60)),
 ('2 metallic: RATI 5.14, FM 70, EMOD 110, short DEC, 7-step cycle', 8, 'PZ', {0: 24, 3: 24, 5: 31}, 7, dict(rati=10, fm=70, fold=20, emod=110, dec=30, lpf=105),
  None, None, ['A'], dict(time=48, fb=55, driv=40, damp=70)),
 ('3 knob 6 swept 0..127 (4 bars), LPF 75: FDBK on 0.1, WAVE sine-saw-square on 0.2', 8, 'PZ', {0: 12, 4: 12, 8: 12, 11: 19, 14: 12}, 16, dict(rati=3, fm=48, fold=30, emod=60, dec=55, lpf=75),
  (6, 0, 127, 4 * BAR), None, ['A'], dict(time=48, fb=50, driv=30, damp=65)),
 ('4 everything + EC: root on the A-C-D#-F# axis, FOLD and EMOD with per-step locks', 16, 'PZ', {0: 12, 3: 12, 6: 19, 8: 12, 11: 15, 14: 12}, 16,
  dict(rati=2, fm=36, fold=30, emod=70, dec=52, lpf=95, wave=20), None,
  {3: dict(fold=70, emod=100), 6: dict(fold=15), 11: dict(fold=90, wave=60), 14: dict(emod=30)}, ['A', 'C', 'D#', 'F#'],
  dict(time=48, fb=85, driv=45, damp=70, low=40)),
 ('5 FOLD swept 90..127 (2 bars): on 0.2 the top is ring mod', 8, 'PZ', {0: 12, 3: 12, 6: 19, 10: 12, 13: 15}, 16, dict(rati=3, fm=30, emod=50, dec=60, lpf=100),
  (4, 90, 127, 2 * BAR), None, ['A'], dict(time=48, fb=50, driv=30, damp=60)),
]
pz = T.M(STEM, track=9); pz.p(params()); pz.call('INIT')
bl = T.M('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm', track=10); bl.p(bl_params(220.0)); bl.call('INIT')
e = ec4test.Echo(); out_v, out_k, out_e, names = [], [], [], []
for name, bars, mach, line, cyc, kw, sweep, locks, roots, ec in SCENES:
    m = pz if mach == 'PZ' else bl
    nb = bars * BAR; v = np.zeros(nb * 32); kk = np.zeros(nb * 32 + 12000); e.set(**ec)
    for b in range(nb):
        s = b // STEP; root = roots[(s // 64) % len(roots)]; trig = b % STEP == 0 and (s % cyc) in line
        if trig:
            f = ROOT[root] * 2 ** (line[s % cyc] / 12)
            if mach == 'BL': m.p(bl_params(f, **kw))
            else: m.p(params(f=f, **dict(kw, **(locks or {}).get(s % 16, {}))))
        if sweep:
            k, lo, hi, per = sweep; t = (b % per) / per; val = lo + (hi - lo) * (1 - abs(2 * t - 1))
            m.c.y[T.R6 + k] = T.q(val / 127)
        v[b * 32:b * 32 + 32] = [s24(u) for u in m.block(trig)]
        if b % BPB == 0: kk[b * 32:b * 32 + 12000] += kick()
    ech = np.array([x for b in range(nb) for x in e.block(list(0.8 * v[b * 32:b * 32 + 32]))])
    out_v.append(v); out_k.append(kk[:nb * 32]); out_e.append(ech); names.append((name, nb * 32 / SR))
    print('done', name, flush=True)
v, kk, ech = map(np.concatenate, (out_v, out_k, out_e))
mix = np.clip(0.78 * (0.45 * kk + 1.4 * v + 0.9 * ech), -1, 1)
w = wave.open(OUT, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes(np.int16(mix * 32767).tobytes()); w.close()
t = 0
for name, d in names: print('%5.1f s  %s' % (t, name)); t += d
print('peak %.2f, voice RMS %.1f dBFS, PZ cycles %d' % (np.abs(mix).max(), 20 * math.log10(v[v != 0].std()), pz.worst))
