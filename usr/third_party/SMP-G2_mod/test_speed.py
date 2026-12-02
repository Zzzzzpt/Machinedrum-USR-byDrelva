"""SMP-G2 mod 0.62: runs TRIG in our dsp56k emulator for every slot with a stub SAMPLE_INFO (length 20000, step 1.0
in Q16.16) and checks the step kept in Y:(r6+13) = 1.0 >> SPEED (gen/gen_smp.py), i.e. PTCH 64 = original pitch."""
import os, sys
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, '..', '..', '..', 'tools')); sys.path.insert(0, os.path.join(H, '..', '..', '..', 'gen'))
import asm56k, dsp56k, gen_smp
BASE, R6, INFO = 0x100, 0x2000, 0xE00
r = asm56k.assemble(os.path.join(H, 'SMP-G2_e12.asm56k'), auto_short=True); W = list(r['words']); L = r['labels']
def step_for(slot):
    w = list(W); w[L['TRIG_INFO'] + 1] = INFO
    for i in (7, 127): w[i] = (w[i] + BASE) & 0xFFFFFF
    c = dsp56k.DSP()
    for i, x in enumerate(w): c.p[BASE + i] = x
    def info(c): c.a = 20000 << 24; c.b = 65536 << 24
    c.hooks[INFO] = info
    c.y[R6 + 2] = 5 * slot + 2; c.r[6] = R6; c.r[7] = 0x3000; c.m = [0xFFFFFF] * 8
    n = c.cycles; c.run(BASE + L['TRIG'])
    return c.y.get(R6 + 13, 0), c.y.get(R6 + 12, 0), c.y.get(R6 + 11, 0), c.cycles - n
bad = 0; worst = 0
for k in range(21):
    st, ln, act, cy = step_for(k); want = 65536 >> gen_smp.SPEED[k]; worst = max(worst, cy)
    ok = st == want and ln == 20000 and act == 1
    bad += not ok
    print('slot %02d %s SPEED 1/%d: step %6d (want %6d) length %d active %d  %s' % (k + 1, gen_smp.NAMES[k], 1 << gen_smp.SPEED[k], st, want, ln, act, 'ok' if ok else 'BAD'))
print('%d wrong; TRIG worst %d cycles' % (bad, worst)); sys.exit(1 if bad else 0)
