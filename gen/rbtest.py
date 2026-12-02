import sys, time, math
sys.path.insert(0, 'tools')
import usr_sim
from usr_sim import *
import dsp56k

def q(x): return int(x * 0x7FFFFF)
def params(grv, var):
    return [2378, q(0.9998), q(0.5), q(0.35), q(0.38), q(0.7), grv, var]

def sim(folder, grv, var, beats, bpb=600, audio=True, kick=None, changes=None):
    asm, js = folder + '/syn_rb.asm56k', folder + '/syn_rb.json'
    d, w, L, rel, imp = load(asm, js)
    for i in rel: w[i] = (w[i] + BASE) & 0xFFFFFF
    for i, s in imp: w[i] = (w[i] + SYM[s]) & 0xFFFFFF
    c = dsp56k.DSP()
    for i, x in enumerate(w): c.p[BASE + i] = x
    for i in range(32768): c.x[TABLE + i] = int(round(math.sin(2 * math.pi * i / 32768) * 0x7FFFFF)) & 0xFFFFFF
    for i, v in enumerate(params(grv, var)): c.y[R6 + 1 + i] = v
    def call(name):
        c.r[6] = R6; c.r[7] = R7; c.r[1] = 0; c.m = [0xFFFFFF] * 8; c.m[7] = 0x1F
        n = c.cycles; c.run(BASE + L[name]); return c.cycles - n
    c.y[0x7F0] = 0x700; c.y[0x701] = 0x720
    call('INIT'); out = []; worst = 0; log = []
    for b in range(beats * bpb):
        if changes and b in changes:
            for i, v in enumerate(params(*changes[b])): c.y[R6 + 1 + i] = v
        for i in range(32): c.y[0x720 + i] = (int(kick[(32 * b + i) % len(kick)] * 0x7FFFFF) & 0xFFFFFF) if kick else 0
        cy = 0
        if b % bpb == 0: cy = call('TRIG')
        cy += call('RENDER'); worst = max(worst, cy)
        if b % bpb == 8:   # after the seed was worked out
            log.append((c.y.get(R6 + 44, 0), c.y.get(R6 + 22, 0), c.y.get(R6 + 23, 0),
                        tuple(c.y.get(R6 + k, 0) for k in range(24, 36)), tuple(c.y.get(R6 + k, 0) for k in range(40, 44))))
        if audio:
            for i in range(32):
                v = c.y.get(R7 + i, 0); out.append((v - (1 << 24) if v & 0x800000 else v) / (1 << 23))
    return out, worst, log, len(w)

if __name__ == '__main__':
    import os
    if os.environ.get('HIST') != '1':
        sys.exit('rbtest.py is history (DRV-SI v0.4/v0.5 events; v0.8 changed PTCH, GRV and VAR): HIST=1 runs it. Current SI checks: si8test.py, smoketest.py')
    t = time.time()
    o4, w4, l4, n4 = sim('usr/archive/rb/syn_rb4', 6, 37, 8)
    print('time for 8 beats', time.time() - t)
    o5, w5, l5, n5 = sim('usr/Synths/SYN-SI_Drelva_Sismo_Rumble', 10, 37, 8)
    print('words', n4, n5, 'worst cycles', w4, w5, 'RND identical to v0.4:', o4 == o5, 'peak', max(map(abs, o5)))
    for g, name, per in ((6, 'EV4', 16), (7, 'EV8', 32), (8, 'EV16', 64), (9, 'EV32', 128)):
        _, wc, lg, _ = sim('usr/Synths/SYN-SI_Drelva_Sismo_Rumble', g, 37, per * 2 + 4, bpb=12, audio=False)
        ab = ''.join('AB'[x[0]] for x in lg)
        runs = []; 
        for ch in ab:
            if runs and runs[-1][0] == ch: runs[-1][1] += 1
            else: runs.append([ch, 1])
        A = {x[1:] for x in lg if x[0] == 0}; B = {x[1:] for x in lg if x[0] == 1}
        print(name, runs, 'distinct A', len(A), 'distinct B', len(B), 'same groove+cycle', {x[:2] for x in A} == {x[:2] for x in B}, 'A==RND', A == {l5[-1][1:]}, 'A!=B', A != B, 'cycles', wc)
    # how different B is from A over several seeds
    for var in (0, 1, 5, 37, 64, 100, 127):
        _, _, lg, _ = sim('usr/Synths/SYN-SI_Drelva_Sismo_Rumble', 6, var, 20, bpb=12, audio=False)
        a = lg[2]; b = lg[18]
        print('VAR', var, 'cycle', a[2] + 1, 'A steps', a[3][:4], 'lv', a[3][4:8], '| B steps', b[3][:4], 'lv', b[3][4:8], 'groove same', a[1] == b[1])
