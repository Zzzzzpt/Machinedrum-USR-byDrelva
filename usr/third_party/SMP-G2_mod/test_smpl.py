"""Runs SMP-G2's TRIG (original and mod) in our dsp56k emulator for every SMPL value and checks which internal
slot it asks SAMPLE_INFO for. Mod: floor(v / 5), at most 20 (= SMP-PL). Original: value as given (index - 1)."""
import os, sys
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, '..', '..', '..', 'tools')); sys.path.insert(0, os.path.join(H, '..', '..', '..', 'gen'))
import asm56k, dsp56k, gen_smp
BASE, R6, INFO = 0x100, 0x2000, 0xE00

def slot_for(src, v):
    r = asm56k.assemble(src, auto_short=True); w = list(r['words']); L = r['labels']
    w[L['TRIG_INFO'] + 1] = INFO                           # import: jsr >SAMPLE_INFO
    for i in (7, 127): w[i] = (w[i] + BASE) & 0xFFFFFF     # relocations
    c = dsp56k.DSP()
    for i, x in enumerate(w): c.p[BASE + i] = x
    got = []
    def info(c):
        got.append((c.y0, c.x0)); c.a = 0; c.b = 0           # empty slot: TRIG stops at TRIG_EMPTY
    c.hooks[INFO] = info
    c.y[R6 + 2] = v; c.r[6] = R6; c.r[7] = 0x3000; c.m = [0xFFFFFF] * 8
    c.run(BASE + L['TRIG'])
    return got[0]

bad = 0
for v in range(128):
    s, bank = slot_for(os.path.join(H, 'SMP-G2_e12.asm56k'), v)
    want = min(v // 5, 20)
    lo = gen_smp.SMPL_LO[want]; hi = gen_smp.SMPL_HI[want]
    if s != want or bank != 0 or not lo <= v <= hi:
        bad += 1; print('BAD v=%d slot %d bank %d (want %d)' % (v, s, bank, want))
for v in range(21):
    s, bank = slot_for(os.path.join(H, 'original', 'SMP-G2_e12.asm56k'), v)
    if s != v or bank != 0:
        bad += 1; print('BAD original v=%d -> %d' % (v, s))
print('mod: 128 values, original: 21 values, %d wrong' % bad)
for v in (0, 4, 5, 12, 99, 100, 104, 105, 127):
    print('  SMPL %3d -> slot %02d %s' % (v, slot_for(os.path.join(H, 'SMP-G2_e12.asm56k'), v)[0] + 1, gen_smp.NAMES[min(v // 5, 20)]))
sys.exit(1 if bad else 0)
