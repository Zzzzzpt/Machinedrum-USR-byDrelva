"""Simulates usr/EFXs/EFX-EC_Dirty_Echo (run from the repository root)."""
import sys, math
sys.path.insert(0, 'tools')
from usr_sim import load, BASE, R6, R7, SYM
import dsp56k

def q(x): return int(x * 0x7FFFFF)

class Echo:
    def __init__(self, stem='usr/EFXs/EFX-EC_Dirty_Echo/drv_ec', track=14, junk=True):
        d, w, L, rel, imp = load(stem + '.asm56k', stem + '.json')
        for i in rel: w[i] = (w[i] + BASE) & 0xFFFFFF
        for i, s in imp: w[i] = (w[i] + SYM[s]) & 0xFFFFFF
        self.n = len(w); self.L = L; c = self.c = dsp56k.DSP(); self.track = track
        for i, x in enumerate(w): c.p[BASE + i] = x
        if junk:                                    # the memory is not cleared for the machine
            for i in range(1536): c.y[SYM[6] + 1536 * track + i] = (i * 7919 * 4099) & 0xFFFFFF
        c.y[0x7F0] = 0x700; c.y[0x701] = 0x720
        self.worst = 0
        self.set(); self.call('INIT')
    def call(self, name):
        c = self.c; c.r[6] = R6; c.r[7] = R7; c.r[1] = self.track; c.m = [0xFFFFFF] * 8; c.m[7] = 0x1F
        n = c.cycles; c.run(BASE + self.L[name]); return c.cycles - n
    def set(self, time=1, fb=0.5, lofi=0, driv=0.25):
        for i, v in enumerate([time, q(fb), lofi, q(driv)]): self.c.y[R6 + 1 + i] = v
    def block(self, inp, trig=False):
        for i in range(32): self.c.y[0x720 + i] = int(max(-1, min(1, inp[i])) * 0x7FFFFF) & 0xFFFFFF
        cy = self.call('TRIG') if trig else 0
        cy += self.call('RENDER'); self.worst = max(self.worst, cy)
        out = []
        for i in range(32):
            v = self.c.y.get(R7 + i, 0); out.append((v - (1 << 24) if v & 0x800000 else v) / (1 << 23))
        return out
    def g(self, k): return self.c.y.get(R6 + k, 0)

def run(e, src, bpb=600, beats=None):
    out = []; n = len(src) // 32
    for b in range(n): out += e.block(src[32 * b:32 * b + 32], trig=b % bpb == 0)
    return out

if __name__ == '__main__':
    import numpy as np
    BPB = 600
    # one click at the start of beat 5 (after the tempo is known), then silence
    def click_src(beats=12, at=4):
        s = [0.0] * (beats * BPB * 32); o = at * BPB * 32
        for i in range(400): s[o + i] = 0.8 * math.sin(2 * math.pi * 440 * i / 44100) * math.exp(-i / 120)
        return s, o
    print('time   D  ring  first echo  wanted   2nd/1st   cycles')
    for time, name, frac in ((0, '1/16', 0.25), (1, '1/8', 0.5), (2, '3/16', 0.75), (3, '1/4', 1.0)):
        e = Echo(); e.set(time=time, fb=0.6); s, o = click_src(); out = np.array(run(e, s))
        env = np.abs(out[o:]); T = int(BPB * 32 * frac)
        k1 = int(np.argmax(env[T - 800:T + 1600])) + T - 800; k2 = int(np.argmax(env[2 * T - 800:2 * T + 1600])) + 2 * T - 800
        print('%-5s %2d %5d  %7.1f ms %6.1f ms   %.2f     %d   (silent before the click: %s, peak %.2f)' % (
            name, e.g(12), e.g(21) - e.g(9), k1 / 44.1, T / 44.1, env[k2] / env[k1], e.worst, bool(np.abs(out[:o]).max() < 1e-6), env.max()))
    print('words', e.n)
    # stability: full feedback and drive with a loud continuous input, then silence
    e = Echo(); e.set(time=1, fb=1.0, driv=1.0, lofi=0)
    s = [0.9 * math.sin(2 * math.pi * 110 * i / 44100) for i in range(8 * BPB * 32)] + [0.0] * (40 * BPB * 32)
    out = np.array(run(e, s)); tail = out[-BPB * 32:]
    print('full FB and DRIV: peak %.2f, level 17 s after the input stopped %.4f' % (np.abs(out).max(), np.abs(tail).max()))
    for lofi in (0, 4, 16):
        e = Echo(); e.set(time=1, fb=0.5, lofi=lofi); s, o = click_src(); out = np.array(run(e, s))
        print('LOFI %2d: D %2d ring %4d peak %.2f cycles %d' % (lofi, e.g(12), e.g(21) - e.g(9), np.abs(out).max(), e.worst))
    # tempo change 138 -> 125 BPM
    e = Echo(); e.set(time=1); out = []
    for b in range(6000): out += e.block([0.0] * 32, trig=b % (600 if b < 3000 else 662) == 0)
    print('after a tempo change: beat blocks', e.g(16), 'D', e.g(12), 'ring', e.g(21) - e.g(9))
