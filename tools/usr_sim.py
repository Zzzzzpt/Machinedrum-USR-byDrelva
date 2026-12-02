"""Run an MDS machine source in the simulator: audio out and the simulator's cycle count per block.
    usr_sim.run(asm, json, params (DSP words for Y+1..), blocks, trig_at=(0,)) -> (samples, max cycles per block)
Never talks to the unit."""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asm56k, dsp56k

BASE, TABLE, R6, R7, EXT, TMPX, TMPY = 0x2000, 0x10000, 0x300, 0x500, 0x40000, 0x600, 0x640
SYM = {1: TABLE, 6: EXT, 7: TMPX, 8: TMPY}

def load(asm, js):
    r = asm56k.assemble(asm); d = json.load(open(js)); L = r['labels']; w = list(r['words'])
    def word(e):
        return (L[e], 1) if isinstance(e, str) else (L[e['symbol']], e.get('word_delta', 1))
    rel = [sum(word(e)) for e in d['program'].get('relocations', [])]
    imp = [(sum(word(e)), e['abi_symbol']) for e in d['program'].get('imports', [])]
    return d, w, L, rel, imp

def run(asm, js, params, blocks, trig_at=(0,), track=0, changes=None, neighbour=None, state=False):
    """changes: {block: params} applied before that block's TRIG/RENDER."""
    d, w, L, rel, imp = load(asm, js)
    for i in rel: w[i] = (w[i] + BASE) & 0xFFFFFF
    for i, s in imp: w[i] = (w[i] + SYM[s]) & 0xFFFFFF
    c = dsp56k.DSP()
    for i, x in enumerate(w): c.p[BASE + i] = x
    for i in range(32768): c.x[TABLE + i] = int(round(math.sin(2 * math.pi * i / 32768) * 0x7FFFFF)) & 0xFFFFFF
    import usr_layout   # values in the old knob order land where each name lives now (2026-11-23)
    for k, v in usr_layout.adapt(asm, params): c.y[R6 + k] = v & 0xFFFFFF
    def call(name):
        c.r[6] = R6; c.r[7] = R7; c.r[1] = track; c.m = [0xFFFFFF] * 8; c.m[7] = 0x1F
        n = c.cycles; c.run(BASE + L[name]); return c.cycles - n
    c.y[0x7F0] = 0x700; c.y[0x701] = 0x720                    # descriptor -> the buffer of the track before
    call('INIT'); out = []; worst = 0
    for b in range(blocks):
        for k, v in usr_layout.adapt(asm, (changes or {}).get(b, ())): c.y[R6 + k] = v & 0xFFFFFF
        for i in range(32): c.y[0x720 + i] = int(neighbour[32 * b + i] * 0x7FFFFF) & 0xFFFFFF if neighbour is not None else 0
        cy = call('TRIG') if b in trig_at else 0
        cy += call('RENDER'); worst = max(worst, cy)
        for i in range(32):
            v = c.y.get(R7 + i, 0); out.append((v - (1 << 24) if v & 0x800000 else v) / (1 << 23))
    return (out, worst, c) if state else (out, worst)
