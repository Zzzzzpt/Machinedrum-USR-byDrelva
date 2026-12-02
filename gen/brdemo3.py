"""DRV-BR 0.1 demo C (simulator, mono): SEED and the BRTH zones. Run from the repository root: python gen/swdemo3c.py gen
Writes usr/Synths/SYN-BR_Drelva_Breath/sim_demo_drv_br_v01_seed_brth.wav."""
import sys, wave, numpy as np
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
from swtest import play, SR
SCENES = [('SEED: SAW CLST 55 Hz, WAVE 0', 10, dict(wave=0)), ('SEED: WAVE 9', 10, dict(wave=9)), ('SEED: WAVE 18', 10, dict(wave=18)), ('SEED: WAVE 25', 10, dict(wave=25)),
          ('BRTH 40 slow (~8 s), SINE CLST 41 Hz', 18, dict(wave=64, brth=40 / 127, f=41.2, cut=0.6)),
          ('BRTH 80 medium (~5 s)', 18, dict(wave=64, brth=80 / 127, f=41.2, cut=0.6)),
          ('BRTH 120 fast (~3 s)', 18, dict(wave=64, brth=120 / 127, f=41.2, cut=0.6))]
base = dict(f=55.0, sprd=0.85, intv=115, rel=1.0, cut=0.3, move=0.6, brth=0.0)
out = []
for name, dur, kw in SCENES:
    a, m = play('usr/Synths/SYN-BR_Drelva_Breath/drv_br', dur * SR // 32, **{**base, **kw})
    f = np.ones(len(a)); n = int(0.3 * SR); f[-n:] = np.linspace(1, 0, n); out += [a * f, np.zeros(SR // 2)]; print(name)
x = np.int16(np.clip(np.concatenate(out), -1, 1) * 32767)
w = wave.open('usr/Synths/SYN-BR_Drelva_Breath/sim_demo_drv_br_v01_seed_brth.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(x.tobytes()); w.close()
