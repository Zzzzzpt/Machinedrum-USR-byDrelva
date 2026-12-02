"""Demo of EFX-EC 0.4 on FM bleeps with a kick, 138 BPM, 4 bars a section (run from the repository root)."""
import sys, math, wave, struct
sys.path.insert(0, 'gen'); sys.path.insert(0, 'tools')
import numpy as np
import ec4test as T
SR = 44100; BPB = 600; STEP = BPB // 4; BAR = 16 * STEP; BARS = 4
SECT = [('1 v0.3: 1/8, FB 80, new knobs at 0', dict(time=48, fb=80, driv=40)),
        ('2 DAMP 90', dict(time=48, fb=80, driv=40, damp=90)),
        ('3 DAMP 90 + LOW 90', dict(time=48, fb=80, driv=40, damp=90, low=90)),
        ('4 FEEL TRI: 1/8T, DAMP 60', dict(time=48, fb=80, driv=40, damp=60, feel=60)),
        ('5 FEEL DOT: 1/4 dotted (3/8), DAMP 60', dict(time=112, fb=85, driv=40, damp=60, feel=100)),
        ('6 HOLD on steps 9-16, 1/16', dict(time=16, fb=70, driv=40, damp=40)),
        ('7 the tail only: FB 112, DAMP 70, LOW 60', dict(time=80, fb=112, driv=50, damp=70, low=60))]
LINE = {0: 0, 3: 7, 6: 3, 10: 12, 13: 5}          # semitones above G3
nb = len(SECT) * BARS * BAR
def bleep(f, n=9000):
    i = np.arange(n) / SR; env = np.exp(-i / 0.09); menv = np.exp(-i / 0.02)
    return 0.5 * env * np.sin(2 * math.pi * f * i + 3 * menv * np.sin(2 * math.pi * 2 * f * i))
def kick(n=12000):
    i = np.arange(n) / SR; f = 48 + 170 * np.exp(-i / 0.018); ph = np.cumsum(2 * math.pi * f / SR)
    return 0.9 * np.sin(ph) * np.exp(-i / 0.11)
src = np.zeros(nb * 32 + 20000); kk = np.zeros_like(src)
for b in range(0, nb, STEP):
    s = b // STEP; k = s // (16 * BARS)
    if k < len(SECT) - 1 and s % 16 in LINE:
        x = bleep(196 * 2 ** (LINE[s % 16] / 12)); src[b * 32:b * 32 + len(x)] += x
    if s % 4 == 0:
        x = kick(); kk[b * 32:b * 32 + len(x)] += x
e = T.Echo(); out = []
for b in range(nb):
    k = b // (BARS * BAR); kw = dict(SECT[k][1])
    if k == 5 and (b % BAR) >= 8 * STEP: kw['hold'] = 127
    e.set(**kw); out += e.block(list(src[b * 32:b * 32 + 32]), trig=b % BPB == 0)
out = np.array(out); n = len(out)
mix = np.clip(0.5 * kk[:n] + 0.6 * src[:n] + 0.7 * out, -1, 1)
solo = np.clip(0.6 * src[:n] + 0.8 * out, -1, 1)
for p, d in (('usr/EFXs/EFX-EC_Dirty_Echo/sim_demo_efx_ec_v04_kick.wav', mix), ('usr/EFXs/EFX-EC_Dirty_Echo/sim_demo_efx_ec_v04_solo.wav', solo)):
    w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(b''.join(struct.pack('<h', int(x * 32767)) for x in d)); w.close()
    print(p, round(n / SR, 1), 's peak', round(float(np.abs(d).max()), 3))
print('cycles', e.worst, 'section length %.1f s' % (BARS * BAR * 32 / SR))
for name, _ in SECT: print(' ', name)
