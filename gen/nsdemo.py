"""WAV demo of DRV-NS (or DRV-NL with NS_STEM=usr/Synths/SYN-NL_Noise_Lite/drv_nl) at 138 BPM, one track with p-locks like on the MD:
NS: 4 bars RISE (trig per bar) -> drop: FALL 2 bars -> break bar: SWEL (trig per beat) -> drop: HIT -> 2 bars sub drop.
NL: 4 bars RISE -> drop: FALL 2 bars.  Run from the repository root: python gen/nsdemo.py gen"""
import sys, os, math, random, wave, struct
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import spread_test as T
STEM = os.environ.get('NS_STEM', 'usr/Synths/SYN-NS_Noise_Riser/drv_ns'); LITE = 'drv_nl' in STEM
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
U = lambda v: int(v / 128 * 8388608)
BI = lambda v: int((v - 64) / 64 * 8388608) & 0xFFFFFF
STEP = 150; BEAT = 4 * STEP; BAR = 16 * STEP                     # blocks at 138 BPM
random.seed(3)
def kick_at(n):
    t = n / 44100; ph = 2 * math.pi * (48 * t + 170 * 0.018 * (1 - math.exp(-t / 0.018)))
    return 0.85 * math.sin(ph) * math.exp(-t / 0.11) * min(1, n / 40)
def P(mode, n=4, frm=20, to=120, res=40, colr=0, curv=64, stut=0, lvl=110, lenraw=None):
    m = {'RISE': 0, 'FALL': 1, 'SWEL': 2, 'HIT': 3}[mode] * (64 if LITE else 32) + 3
    ln = 8 * (n - 1) + 3 if lenraw is None else lenraw
    if LITE: return [m, ln, U(frm), U(to), BI(curv), U(lvl)]
    return [m, ln, U(frm), U(to), U(res), U(colr), BI(curv), U(stut)]
# block -> the params locked on that trig
TR = {}
rise = P('RISE', 4, frm=15, to=122, res=60, colr=25, curv=100, stut=90)
for k in range(4): TR[k * BAR] = rise
fall = P('FALL', 2, frm=120, to=20, res=40, curv=40)
TR[4 * BAR] = fall; TR[5 * BAR] = fall
if LITE:
    BARS = 7; KICK = set(range(0, 6)); HATS = {4, 5}
    for k in range(4): TR[k * BAR] = P('RISE', 4, frm=15, to=122, curv=100)
    TR[4 * BAR] = TR[5 * BAR] = P('FALL', 2, frm=120, to=20, curv=40)
else:
    swel = P('SWEL', 4, to=105, res=30, curv=110)
    for k in range(4): TR[6 * BAR + k * BEAT] = swel
    TR[7 * BAR] = P('HIT', frm=110, to=30, res=50, lenraw=60)
    sub = P('FALL', 2, frm=64, to=0, res=10, colr=127, curv=20)
    TR[8 * BAR] = TR[9 * BAR] = sub
    BARS = 11; KICK = set(range(0, 6)) | {7}; HATS = {4, 5, 7, 8, 9}
m = T.M(STEM, track=5); m.p(TR[0]); m.call('INIT')
out = []; hat_n = 10 ** 9; hx = hy = 0.0
for b in range(BARS * BAR):
    if b in TR: m.p(TR[b])
    y = [s24(v) for v in m.block(b in TR)]
    bar = b // BAR; step = (b // STEP) % 16
    if b % STEP == 0 and bar in HATS and step % 2 == 0: hat_n = 0
    for i in range(32):
        n = 32 * (b % BEAT) + i
        k = kick_at(n) if bar in KICK else 0.0
        x = random.uniform(-1, 1) * math.exp(-hat_n / 44100 / 0.025) * (hat_n < 20000); hat_n += 1
        hy = 0.86 * (hy + x - hx); hx = x
        out.append(0.5 * k + 0.22 * hy + 1.6 * y[i])
print(os.path.basename(STEM), 'worst', m.worst, 'cycles')
pth = os.path.dirname(STEM) + '/sim_demo_' + os.path.basename(STEM) + '.wav'
w = wave.open(pth, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
w.writeframes(b''.join(struct.pack('<h', int(max(-1, min(1, v)) * 32767)) for v in out)); w.close()
print(pth, round(len(out) / 44100, 1), 's, peak %.2f' % max(map(abs, out)))
