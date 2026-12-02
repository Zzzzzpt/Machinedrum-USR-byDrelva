"""DRV-BR 0.1 demo B (simulator, stereo, as on the unit): two SW (T11 left, T12 right) + the real EFX-EC (hears T12)
+ the real EFX-RV (hears T11, T12, EC), mixed with the MD pans. Five 18 s scenes at 134 BPM; scene 5 adds a plain
synthetic kick (not the TX9-BD) only to judge the low end. Run from the repository root: python gen/swdemo3b.py gen
Writes usr/Synths/SYN-BR_Drelva_Breath/sim_demo_drv_br_v01_estereo.wav."""
import sys, math, wave, numpy as np
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import spread_test as T
from ec4test import Echo
from rvtest import Rev
SR = 44100; DUR = 18; NB = DUR * SR // 32; BPB = round(60 / 134 * SR / 32)      # blocks a beat at 134 BPM
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
STEM = 'usr/Synths/SYN-BR_Drelva_Breath/drv_br'
W = dict(SAW=12, PULS=38, SINE=64, FOLD=90, XOR=115); I = dict(BEAT=12, OCT=38, FIFTH=64, FOURTH=90, CLST=115)
def sw(f, sprd, intv, wave, brth, cut, move, track=3):
    m = T.M(STEM, track=track); m.p([T.P(2 * f), T.q(sprd / 127), I[intv], W[wave], T.q(brth / 127), T.q(1.0), T.q(cut / 127), T.q(move / 127)]); m.call('INIT'); return m
def kick(n):
    t = np.arange(n) / SR; ph = 2 * np.pi * np.cumsum(45 + 120 * np.exp(-t / 0.03)) / SR
    return 0.4 * np.sin(ph) * np.exp(-t / 0.35)
SCENES = [
 ('1 VK SUB 0.3: SAW CLST 55 Hz, BRTH 40 slow / 80 medium, EC 1/4 dark, RV XL',
  dict(L=(55, 100, 'CLST', 'SAW', 40, 30, 110), R=(55, 112, 'CLST', 'SAW', 80, 30, 90), lv=(62, 62), ec=(112, 100, 92, 40, 58), rv=72)),
 ('2 SUB PULSO (14:41): SINE BEAT 30 Hz, pulse 2.3 Hz left, 2.6 Hz right',
  dict(L=(30, 49, 'BEAT', 'SINE', 30, 64, 20), R=(30, 55, 'BEAT', 'SINE', 30, 64, 20), lv=(70, 70), ec=None, rv=50)),
 ('3 SUB FUNDO (3:01 / 22:00): SINE CLST 33 Hz + SAW 5TH 33 Hz dark, BRTH 40 slow',
  dict(L=(33, 90, 'CLST', 'SINE', 40, 76, 100), R=(33, 80, 'FIFTH', 'SAW', 38, 26, 110), lv=(70, 62), ec=(112, 96, 100, 0, 50), rv=70)),
 ('4 METAL (8:56): FOLD 5TH E2 + XOR OCT E2, BRTH 80, EC 3/16, RV',
  dict(L=(82.4, 70, 'FIFTH', 'FOLD', 80, 46, 120), R=(82.4, 60, 'OCT', 'XOR', 60, 36, 100), lv=(56, 50), ec=(80, 96, 70, 50, 56), rv=72)),
 ('5 scene 1 with a simple synthetic kick on every beat (to judge the low end)',
  dict(L=(55, 100, 'CLST', 'SAW', 40, 30, 110), R=(55, 112, 'CLST', 'SAW', 80, 30, 90), lv=(62, 62), ec=(112, 100, 92, 40, 58), rv=72, kick=True)),
]
pan = lambda p: (math.cos(p / 127 * math.pi / 2) * 1.41, math.sin(p / 127 * math.pi / 2) * 1.41)
out = []
for name, sc in SCENES:
    a, b = sw(*sc['L'], track=10), sw(*sc['R'], track=11)        # T11, T12 (0-based 10, 11)
    e = None
    if sc['ec']:
        e = Echo(); t, fb, damp, low, _ = sc['ec']; e.set(time=t, fb=fb, damp=damp, low=low, driv=30, lofi=2)
    r = Rev(); r.set(l=(0, sc['ec'][4] / 127 if sc['ec'] else 0, 0.47, 0.47), size=115, dec=118 / 127, tone=30 / 127, dirt=12 / 127); r.call('INIT')
    gl, gr = sc['lv'][0] / 127, sc['lv'][1] / 127
    L = np.zeros(NB * 32); R = np.zeros(NB * 32)
    pl, pr = pan(24), pan(104)
    for k in range(NB):
        x = np.array([s24(u) for u in a.block(k == 0)]) * gl
        y = np.array([s24(u) for u in b.block(k == 0)]) * gr
        ecv = np.array(e.block(list(y), trig=k % BPB == 0)) * (sc['ec'][4] / 127) if e else np.zeros(32)
        rvv = np.array(r.blockin([[0.0] * 32, list(ecv), list(y), list(x)])) * (sc['rv'] / 127)
        sl = slice(32 * k, 32 * k + 32)
        L[sl] = x * pl[0] + y * pr[0] + 0.71 * (ecv + rvv); R[sl] = x * pl[1] + y * pr[1] + 0.71 * (ecv + rvv)
    if sc.get('kick'):
        kk = kick(int(0.45 * SR))
        for s in range(0, len(L) - len(kk), BPB * 32): L[s:s + len(kk)] += kk; R[s:s + len(kk)] += kk
    n = int(0.4 * SR); f = np.ones(len(L)); f[-n:] = np.linspace(1, 0, n)
    out.append(np.stack([L * f, R * f], 1)); out.append(np.zeros((SR // 2, 2)))
    st = np.stack([L, R], 1)[SR:]; M_ = st.mean(1); S_ = (st[:, 0] - st[:, 1]) / 2
    print('%s\n   RMS %.1f dBFS, peak %.2f, L/R corr %.2f' % (name, 20 * np.log10(M_.std()), np.abs(st).max(), np.corrcoef(st[:, 0], st[:, 1])[0, 1]))
x = np.concatenate(out); pk = np.abs(x).max()
if pk > 0.98: x *= 0.98 / pk; print('normalised by %.1f dB' % (20 * np.log10(0.98 / pk)))
w = wave.open('usr/Synths/SYN-BR_Drelva_Breath/sim_demo_drv_br_v01_estereo.wav', 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes(np.int16(np.clip(x, -1, 1) * 32767).tobytes()); w.close(); print('written')
