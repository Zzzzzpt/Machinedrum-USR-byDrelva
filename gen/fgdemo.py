"""WAV demo of EFX-FG: a held reese chord-ish drone (DRV-RS, one back) under a 136 BPM kick, through the groove
filter in four settings. Run from the repository root: python gen/fgdemo.py gen -> usr/EFXs/EFX-FG_Groove_Filter/sim_demo_efx_fg.wav"""
import sys, math, wave, struct
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import spread_test as T
from fgtest import FG, U, BI, s24
STEP = 152; BAR = 16 * STEP
def kick_at(n):
    t = n / 44100; ph = 2 * math.pi * (48 * t + 170 * 0.018 * (1 - math.exp(-t / 0.018)))
    return 0.85 * math.sin(ph) * math.exp(-t / 0.11) * min(1, n / 40)
# name, base params (CUT RES MODE ENV ATK DEC DRIV TRK), trig steps, ENV lock per step
SECT = [('dry: the reese without the filter', None, [], {}),
        ('LP on 16ths, accents on the beats', [U(22), U(70), 10, BI(100), 0, U(35), U(30), 0], range(16), {0: BI(127), 4: BI(127), 8: BI(127), 12: BI(127)}),
        ('BP on the off-beats, longer', [U(30), U(90), 64, BI(110), U(20), U(60), U(40), 0], [2, 6, 10, 14], {}),
        ('HP closing on every trig (negative ENV)', [U(60), U(60), 110, BI(20), 0, U(55), U(20), 0], [0, 4, 8, 12], {}),
        ('LP acid: high RES, high DRIV, 3-3-2 pattern', [U(18), U(110), 10, BI(118), 0, U(30), U(100), 0], [0, 3, 6, 8, 11, 14], {6: BI(127), 14: BI(127)})]
rs = T.M('usr/Synths/SYN-RS_Reese/drv_rs'); rs.call('INIT')
rs.p([84, 0, 0, T.q(70 / 127), T.q(110 / 127), T.q(20 / 127), 0, U(127)])     # E2, wide, open, held
fg = FG(); fg.call('INIT'); out = []
first = True
for name, p, steps, locks in SECT:
    for b in range(2 * BAR):
        s = (b // STEP) % 16; on = b % STEP == 0
        src = [s24(v) for v in rs.block(first)]; first = False
        if p:
            trig = on and s in steps
            if trig: q = list(p); q[3] = locks.get(s, p[3]); fg.p(q)
            y = fg.run([src, [0] * 32, [0] * 32, [0] * 32], trig)
        else:
            y = src
        n0 = (32 * b) % (4 * STEP * 32)
        out += [0.5 * kick_at(n0 + i) + 0.5 * y[i] for i in range(32)]
    print(name)
print('EFX-FG worst', fg.worst, 'cycles')
pth = 'usr/EFXs/EFX-FG_Groove_Filter/sim_demo_efx_fg.wav'
w = wave.open(pth, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
w.writeframes(b''.join(struct.pack('<h', int(max(-1, min(1, v)) * 32767)) for v in out)); w.close()
print(pth, round(len(out) / 44100, 1), 's, peak %.2f' % max(map(abs, out)))
