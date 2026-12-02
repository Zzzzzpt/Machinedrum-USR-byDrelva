"""WAV demo of EFX-CR at 138 BPM: kick, hats (one back) and a held DRV-RS reese (two back), crushed in seven ways (v0.2).
The crushed source sits at level 0 (only the crusher is heard). Run from the repository root:
python gen/crdemo.py gen -> usr/EFXs/EFX-CR_Crusher/sim_demo_efx_cr.wav"""
import sys, math, random, wave, struct
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import os, spread_test as T
STEM = os.environ.get('CR_STEM', 'usr/EFXs/EFX-CR_Crusher/efx_cr')                # usr/EFXs/EFX-CL_Crusher_Lite/efx_cl: the lite one
from usr_sim import R7
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
U = lambda v: int(v / 128 * 8388608)
BI = lambda v: int((v - 64) / 64 * 8388608) & 0xFFFFFF
class CR(T.M):                                  # as in crtest.py (importing it would run the tests)
    def __init__(self):
        super().__init__(STEM, track=14)
        c = self.c; c.y[0x7F0] = 0x700; c.y[0x701] = 0x720; c.y[0x702] = 0x740; c.y[0x703] = 0x760
    def run(self, ins, trig=False):
        c = self.c
        for k, base in enumerate((0x720, 0x740, 0x760)):
            for i in range(32): c.y[base + i] = int(max(-1, min(0.999, ins[k][i])) * 0x7FFFFF) & 0xFFFFFF
        for i in range(32): c.y[R7 + i] = int(max(-1, min(0.999, ins[3][i])) * 0x7FFFFF) & 0xFFFFFF
        return [s24(u) for u in self.block(trig)]
STEP = 150; BAR = 16 * STEP                     # blocks: 150 x 32 / 44100 s = a 16th at 138 BPM
random.seed(7)
def kick_at(n):
    t = n / 44100; ph = 2 * math.pi * (48 * t + 170 * 0.018 * (1 - math.exp(-t / 0.018)))
    return 0.85 * math.sin(ph) * math.exp(-t / 0.11) * min(1, n / 40)
class Hat:                                      # noise, high-passed, short (closed) or long (open)
    def __init__(self): self.n = 10 ** 9; self.tau = 0.03; self.x1 = self.y1 = 0.0
    def hit(self, open_): self.n = 0; self.tau = 0.16 if open_ else 0.025
    def block(self):
        out = []
        for _ in range(32):
            x = random.uniform(-1, 1) * math.exp(-self.n / 44100 / self.tau) * (self.n < 30000); self.n += 1
            y = 0.86 * (self.y1 + x - self.x1); self.x1, self.y1 = x, y; out.append(0.55 * y)
        return out
HATS = {0: 0, 2: 0, 4: 0, 6: 1, 8: 0, 10: 0, 12: 0, 14: 1}       # 8ths, open on the offbeat of 2 and 4
#        name, crusher (TRK BITS RATE DRIV TONE MIX ENV DEC) or None, crusher trigs, BITS LFO
SECT = [('dry: kick, hats and reese', None, [], False),
        ('hats lo-fi: BITS 96, RATE 70 (now with jitter), TONE 100', [0, U(96), U(70), U(10), U(100), U(127), BI(64), U(50)], [], False),
        ('clean hats, every beat bites: ENV +127, DEC 25', [0, 0, 0, U(30), U(127), U(127), BI(127), U(25)], [0, 4, 8, 12], False),
        ('reese with FOLD: TRK 2 BK, DRIV 110, BITS 60, RATE 40', [16, U(60), U(40), U(110), U(90), U(127), BI(64), U(50)], [], False),
        ('reese with soft clip only: DRIV 30, BITS 80, RATE 90', [16, U(80), U(90), U(30), U(80), U(127), BI(64), U(50)], [], False),
        ('hats at 3 bits WITHOUT dither (1 BK): the tails cut off', [0, U(118), U(20), U(10), U(110), U(127), BI(64), U(50)], [], False),
        ('hats at 3 bits WITH dither (1BKD): the tails fade into grain', [64, U(118), U(20), U(10), U(110), U(127), BI(64), U(50)], [], False),
        ('hats with an LFO on BITS (0 ... 127 ... 0 over 2 bars)', [0, 0, U(30), U(10), U(110), U(127), BI(64), U(50)], [], True)]
rs = T.M('usr/Synths/SYN-RS_Reese/drv_rs'); rs.call('INIT')
rs.p([84, 0, 0, T.q(70 / 127), T.q(110 / 127), T.q(20 / 127), 0, U(127)])     # E2, wide, open, held (as in fgdemo)
cr = CR(); cr.call('INIT'); hat = Hat(); out = []; first = True; Z = [0.0] * 32
for name, p, trigs, lfo in SECT:
    if p: cr.p(p)
    for b in range(2 * BAR):
        s = (b // STEP) % 16; on = b % STEP == 0
        if on and s in HATS: hat.hit(HATS[s])
        h = hat.block(); r = [0.45 * s24(v) for v in rs.block(first)]; first = False
        if p:
            if lfo:
                ph = b / (2 * BAR); q = list(p); q[1] = U(127 * (1 - abs(2 * ph - 1))); cr.p(q)
            y = cr.run([h, r, Z, Z], on and s in trigs)
            src = [y[i] + (r[i] if p[0] % 64 < 16 else h[i]) for i in range(32)]        # the other source stays dry
        else:
            src = [h[i] + r[i] for i in range(32)]
        n0 = (32 * b) % (4 * STEP * 32)
        out += [0.5 * kick_at(n0 + i) + 0.6 * src[i] for i in range(32)]
    print(name)
print('EFX-CR worst', cr.worst, 'cycles')
pth = os.path.dirname(STEM) + '/sim_demo_' + os.path.basename(STEM) + '.wav'
w = wave.open(pth, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
w.writeframes(b''.join(struct.pack('<h', int(max(-1, min(1, v)) * 32767)) for v in out)); w.close()
print(pth, round(len(out) / 44100, 1), 's, peak %.2f' % max(map(abs, out)))
