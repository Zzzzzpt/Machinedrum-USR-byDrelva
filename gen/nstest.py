"""DRV-NS / DRV-NL in the simulator: follows the trigs, top on trig LEN + 1, ends by itself, tails, FALL, SWEL cut,
HIT length, STUT, sub drop, quiet when idle, cycles. Run from the repository root: python gen/nstest.py gen
(NS_STEM=usr/Synths/SYN-NL_Noise_Lite/drv_nl for the light one)."""
import sys, os, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T
from usr_sim import R6
STEM = os.environ.get('NS_STEM', 'usr/Synths/SYN-NS_Noise_Riser/drv_ns'); LITE = 'drv_nl' in STEM
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
U = lambda v: int(v / 128 * 8388608)
BI = lambda v: int((v - 64) / 64 * 8388608) & 0xFFFFFF
MODES = {'RISE': 0, 'FALL': 1, 'SWEL': 2, 'HIT': 3}
def params(mode='RISE', n=4, frm=20, to=120, res=40, colr=0, curv=64, stut=0, lvl=127, lenraw=None):
    m = MODES[mode] * (64 if LITE else 32) + 3; ln = 8 * (n - 1) + 3 if lenraw is None else lenraw
    if LITE: return [m, ln, U(frm), U(to), BI(curv), U(lvl)]
    if mode == 'FALL': frm, to = to, frm         # NS 0.2: FALL runs TO -> FROM (here frm/to = where it starts/ends)
    return [m, ln, U(frm), U(to), U(res), U(colr), BI(curv), U(stut)]
class NS(T.M):
    def __init__(self, p, gap=None):
        super().__init__(STEM, track=5); self.p(p); self.call('INIT'); self.out = []; self.pr = []; self.st = []
        if gap: self.c.y[R6 + 14] = gap; self.c.y[R6 + 15] = (1 << 23) // gap      # as if it had measured it
    def run(self, blocks, trigs=()):
        for b in range(blocks):
            self.out += [s24(u) for u in self.block(b in trigs)]
            self.pr.append(self.c.y.get(R6 + 10, 0) / 2 ** 23); self.st.append(self.c.y.get(R6 + 9, 0))
        return self
def rms(x): return math.sqrt(np.mean(np.square(x)) + 1e-20)
def zc(x): return np.count_nonzero(np.diff(np.signbit(x))) / (len(x) / 44100) / 2      # about the frequency
db = lambda x: 20 * math.log10(x + 1e-12)
ok = True; worst = 0; G = 300                      # a gap of 300 blocks (0.22 s) keeps the runs short

# 1. RISE, LEN 4: the first riser guesses the gap (a bar at 138), the second knows it
m = NS(params('RISE', 4, res=20))
m.run(50); quiet = max(map(abs, m.out)); print('idle before any trig: peak %.1e' % quiet); ok &= quiet == 0
m.run(5 * G + 1200, trigs=(0, G, 2 * G, 3 * G, 4 * G))                 # trig 5 = LEN + 1, the drop
first = [m.pr[50 + k * G - 1] for k in (1, 2, 3, 4)]
print('first riser, p before trigs 2-5: %s (aims 0.25 0.5 0.75 1, the first gap unknown)' % ' '.join('%.3f' % x for x in first))
end1 = next(i for i in range(50, len(m.st)) if m.st[i] != 1) - 50
print('  left the rise at block %d (the drop trig is at %d)' % (end1, 4 * G)); ok &= end1 == 4 * G
m.out = []; m.pr = []; m.st = []
m.run(5 * G + 1500, trigs=(0, G, 2 * G, 3 * G, 4 * G)); worst = max(worst, m.worst)
pk = [m.pr[k * G - 1] for k in (1, 2, 3, 4)]
print('second riser, p before trigs 2-5: %s' % ' '.join('%.3f' % x for x in pk))
ok &= all(abs(x - k / 4) < 0.02 for x, k in zip(pk, (1, 2, 3, 4)))
o = np.array(m.out); lv = [db(rms(o[32 * k * G:32 * (k + 1) * G])) for k in range(4)]
br = [zc(o[32 * k * G:32 * (k + 1) * G]) for k in range(4)]
print('  level per gap %s dB, brightness %s Hz' % (' '.join('%.1f' % x for x in lv), ' '.join('%.0f' % x for x in br)))
ok &= all(b > a for a, b in zip(lv, lv[1:])) and all(b > a for a, b in zip(br, br[1:]))
top = rms(o[32 * (4 * G - 20):32 * 4 * G]); after = [db(rms(o[32 * (4 * G + k):32 * (4 * G + k + 10)]) / top) for k in (270, 950)]
print('  tail: %.1f dB at 200 ms, %.1f dB at 700 ms; stage 0 by block %d' % (after[0], after[1], next(i for i in range(4 * G, len(m.st)) if m.st[i] == 0) - 4 * G))
ok &= -26 < after[0] < -14 and (after[1] < -60) and m.st[-1] == 0 and max(map(abs, o[-3200:])) == 0

# 2. no drop trig: it ends by itself at the pace it measured
m = NS(params('RISE', 4)); m.run(4 * G + 10, trigs=(0, G, 2 * G, 3 * G)); m.run(4 * G + 10, trigs=(0, G, 2 * G, 3 * G))
m.st = m.st[4 * G + 10:]; e = next(i for i, s in enumerate(m.st) if s != 1)
print('no drop trig: ends by itself at block %d (4 gaps = %d)' % (e, 4 * G)); ok &= abs(e / (4 * G) - 1) < 0.02

# 3. FALL: down in level and brightness
m = NS(params('FALL', 2, frm=120, to=15), gap=G); m.run(2 * G + 1200, trigs=(0, G, 2 * G)); worst = max(worst, m.worst)
o = np.array(m.out); lv = [db(rms(o[32 * k * G // 2:32 * (k + 1) * G // 2])) for k in range(4)]
br = [zc(o[32 * k * G // 2:32 * (k + 1) * G // 2]) for k in range(4)]
print('FALL: level per half gap %s dB, brightness %s Hz' % (' '.join('%.1f' % x for x in lv), ' '.join('%.0f' % x for x in br)))
ok &= all(b < a for a, b in zip(lv, lv[1:])) and br[-1] < br[0] / 3 and max(map(abs, m.out[-3200:])) == 0

if not LITE:
    # 4. SWEL: no tail, a dry cut
    m = NS(params('SWEL', 2, to=110), gap=G); m.run(2 * G + 50, trigs=(0, G, 2 * G))
    o = np.array(m.out); before = rms(o[32 * (2 * G - 5):32 * 2 * G]); cut = max(abs(o[32 * (2 * G + 2):]))
    print('SWEL: %.1f dB just before the drop trig, then peak %.1e from 2 blocks after it' % (db(before), cut))
    ok &= before > 0.02 and cut == 0
    # 5. HIT: 50 ms ... 4 s
    for raw, want in ((0, 69), (64, 69 * 2 ** (6.32 * 0.5)), (127, 69 * 2 ** (6.32 * 127 / 128))):
        m = NS(params('HIT', lenraw=raw)); m.run(int(want * 1.3) + 20, trigs=(0,)); worst = max(worst, m.worst)
        e = next((i for i, s in enumerate(m.st) if s == 0), None)
        print('HIT LEN %3d: %s blocks (want about %.0f)' % (raw, e, want)); ok &= e is not None and abs(e / want - 1) < 0.08
    # 6. STUT 127: openings per gap grow to 16
    m = NS(params('RISE', 4, stut=127), gap=G)
    m.run(4 * G, trigs=(0, G, 2 * G, 3 * G)); worst = max(worst, m.worst)
    o = np.abs(np.array(m.out)); on = [np.mean(o[32 * b:32 * b + 32]) > 1e-6 for b in range(4 * G)]
    opens = [sum(1 for b in range(k * G + 1, (k + 1) * G) if on[b] and not on[b - 1]) + (1 if on[k * G] else 0) for k in range(4)]
    print('STUT 127: openings per gap %s' % opens); ok &= opens[0] <= 2 and opens[-1] >= 12 and all(b >= a for a, b in zip(opens, opens[1:]))
    # 7. sub drop: FALL, COLR 127, FROM 64 -> TO 0
    m = NS(params('FALL', 2, frm=64, to=0, res=10, colr=127), gap=G); m.run(2 * G, trigs=(0, G))
    o = np.array(m.out); a, b = o[:32 * 200], o[-32 * 200:]
    fa = np.argmax(np.abs(np.fft.rfft(a * np.hanning(len(a))))) * 44100 / len(a); fb = np.argmax(np.abs(np.fft.rfft(b * np.hanning(len(b))))) * 44100 / len(b)
    print('sub drop: the strongest partial %.0f Hz at the start, %.0f Hz at the end' % (fa, fb)); ok &= fa > 150 and fb < 60

# 8. high RES does not blow up
if not LITE:
    m = NS(params('RISE', 2, frm=0, to=127, res=127), gap=G); m.run(2 * G + 1200, trigs=(0, G, 2 * G))
    pk = max(map(abs, m.out)); print('RES 127 sweep 40 Hz ... 7 kHz: peak %.2f, quiet at the end %s' % (pk, max(map(abs, m.out[-3200:])) == 0))
    ok &= pk < 1 and max(map(abs, m.out[-3200:])) == 0
# 9. RISE then FALL on the same track: the drop trig ends the rise and, with MODE locked to FALL, starts the fall
m = NS(params('RISE', 2), gap=G); m.run(2 * G, trigs=(0, G)); m.p(params('FALL', 2, frm=120, to=15)); m.run(2 * G + 1200, trigs=(0,))
o = np.array(m.out); a, b = rms(o[32 * (2 * G - 10):32 * 2 * G]), rms(o[32 * (2 * G + 5):32 * (2 * G + 15)])
fall = m.st[2 * G + 5] == 1 and m.pr[2 * G + G // 2] > 0.2
print('RISE -> FALL on the drop trig: %.1f dB before, %.1f dB after, falling: %s' % (db(a), db(b), fall))
ok &= fall and abs(db(b) - db(a)) < 4

print('worst %d cycles' % worst)
print('ALL OK' if ok else 'SOMETHING IS OFF')
