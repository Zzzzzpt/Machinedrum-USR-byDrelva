"""DRV-PU 0.1 demo (simulator), ~138 BPM, kick in every scene, the real EFX-EC sim as a send.
Run from the repository root: python gen/pudemo.py gen
Writes usr/Synths/SYN-PU_Pulso/sim_demo_drv_pu_v01.wav (4 scenes). The A/B material of 2026-11-21 (raw, rounded v1,
the PolyBLEP model) is not part of this repository."""
import sys, os, math, wave
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T
from putest import params, s24, SR, STEM
import ec4test
BPB = 600; STEP = BPB // 4; BAR = 16 * STEP
KEYS = {'A': 9, 'C': 0, 'D#': 3, 'F#': 6}
ROOT = {'A': 110.0, 'C': 130.81, 'D#': 155.56, 'F#': 185.0}
def kick(n=12000):
    i = np.arange(n) / SR; f = 48 + 170 * np.exp(-i / 0.018); ph = np.cumsum(2 * math.pi * f / SR)
    return 0.9 * np.sin(ph) * np.exp(-i / 0.11) * np.minimum(1, np.arange(n) / 40)
# scene: (name, bars, line {step: semitones}, cycle length in steps, params, per-block sweep, roots per 4 bars, echo)
SCENES = [
 ('1 slow PWM on a 2-note bleep (PW 30, PWM 35)', 8, {0: 12, 3: 12, 6: 19, 10: 12, 13: 12}, 16,
  dict(dec=58, pw=30, pwm=35), None, ['A'], dict(time=48, fb=40, driv=30, damp=60)),
 ('2 SYNC swept by an LFO (2 bars, 20..110)', 8, {0: 12, 2: 12, 4: 24, 6: 12, 9: 12, 11: 15, 14: 12}, 16,
  dict(dec=50, pw=20), ('sync', 20, 110, 2 * BAR), ['A'], dict(time=48, fb=40, driv=30, damp=60)),
 ('3 metallic RING on a 5-step cycle (RING 72: bell sqrt 7)', 8, {0: 24, 2: 19}, 5,
  dict(dec=40, pw=10, ring=72), None, ['A'], dict(time=48, fb=60, driv=40, damp=70)),
 ('4 everything + EC: root on the A-C-D#-F# axis, PWM medium, SYNC 30, RING 25 (fifth)', 16, {0: 12, 3: 12, 6: 19, 8: 12, 11: 15, 14: 12}, 16,
  dict(dec=52, pw=25, pwm=70, sync=30, ring=25), ('sync', 20, 70, 4 * BAR), ['A', 'C', 'D#', 'F#'], dict(time=48, fb=85, driv=45, damp=70, low=40)),
]
out_v, out_k, out_e = [], [], []
m = T.M(STEM, track=9); m.p(params()); m.call('INIT'); e = ec4test.Echo()
names = []
for name, bars, line, cyc, kw, sweep, roots, ec in SCENES:
    nb = bars * BAR; v = np.zeros(nb * 32); kk = np.zeros(nb * 32 + 12000)
    e.set(**ec)
    for b in range(nb):
        s = b // STEP; root = roots[(s // 64) % len(roots)]; trig = b % STEP == 0 and (s % cyc) in line
        if trig:
            m.p(params(f=ROOT[root] * 2 ** (line[s % cyc] / 12), scal=2, key=KEYS[root], **kw))
        if sweep:
            p, lo, hi, per = sweep; t = (b % per) / per; val = lo + (hi - lo) * (1 - abs(2 * t - 1))
            m.c.y[T.R6 + 5] = T.q(val / 127)
        v[b * 32:b * 32 + 32] = [s24(u) for u in m.block(trig)]
        if b % BPB == 0: kk[b * 32:b * 32 + 12000] += kick()
    ech = np.array([x for b in range(nb) for x in e.block(list(0.8 * v[b * 32:b * 32 + 32]))])
    out_v.append(v); out_k.append(kk[:nb * 32]); out_e.append(ech); names.append((name, nb * 32 / SR))
v, kk, ech = map(np.concatenate, (out_v, out_k, out_e))
mix = np.clip(0.78 * (0.45 * kk + 1.4 * v + 0.9 * ech), -1, 1)
def write(p, x):
    w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.int16(x * 32767).tobytes()); w.close()
write('usr/Synths/SYN-PU_Pulso/sim_demo_drv_pu_v01.wav', mix)
t = 0
for name, d in names: print('%5.1f s  %s' % (t, name)); t += d
print('peak %.2f, voice RMS %.1f dBFS, cycles %d' % (np.abs(mix).max(), 20 * math.log10(v[v != 0].std()), m.worst))

