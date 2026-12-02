"""DRV-BR 0.1 demo (simulator): five 14 s scenes after the Vhikk listening test. Run from the repository root: python gen/swdemo3.py gen
Writes usr/Synths/SYN-BR_Drelva_Breath/sim_demo_drv_br_v01.wav and prints the scene list."""
import sys, wave, numpy as np
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
from swtest import play, SR
B = int(14 * SR / 32)
SCENES = [('1 VK SUB as it was (SAW CLST 55 Hz, no breath)', dict(f=55.0, sprd=0.79, intv=115, wave=12, brth=0.0, cut=0.24, move=0.87, rel=1.0)),
          ('2 same + BRTH 100', dict(f=55.0, sprd=0.79, intv=115, wave=12, brth=0.79, cut=0.30, move=0.87, rel=1.0)),
          ('3 SINE BEAT 30 Hz, pulse 2.3 Hz (14:41)', dict(f=30.0, sprd=0.38, intv=12, wave=64, brth=0.3, cut=0.5, move=0.2, rel=1.0)),
          ('4 SINE CLST 33 Hz sub + BRTH 90 (3:01 / 22:00)', dict(f=33.0, sprd=0.7, intv=115, wave=64, brth=0.7, cut=0.6, move=0.8, rel=1.0)),
          ('5 FOLD 5TH E2 + BRTH 80 (8:56)', dict(f=41.2, sprd=0.55, intv=64, wave=90, brth=0.63, cut=0.4, move=0.95, rel=1.0))]
out = []
for name, kw in SCENES:
    a, m = play('usr/Synths/SYN-BR_Drelva_Breath/drv_br', B, **kw)
    fade = np.ones(len(a)); n = int(0.3 * SR); fade[-n:] = np.linspace(1, 0, n); out.append(a * fade); out.append(np.zeros(SR // 2))
    print(name, ' RMS %.1f dBFS' % (20 * np.log10(a[SR:].std() + 1e-9)))
x = np.concatenate(out); x = np.int16(np.clip(x, -1, 1) * 32767)
w = wave.open('usr/Synths/SYN-BR_Drelva_Breath/sim_demo_drv_br_v01.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(x.tobytes()); w.close()
