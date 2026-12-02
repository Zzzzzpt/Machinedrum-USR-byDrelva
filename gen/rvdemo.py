import sys, math, wave, struct
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T, rvtest
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
BPB = 600; STEP = BPB // 4; N = BPB * 32
kick = []; ph = 0.0
for i in range(N):
    t = i / 44100; f = 48 + 170 * math.exp(-t / 0.018); ph += 2 * math.pi * f / 44100
    kick.append(0.9 * math.sin(ph) * math.exp(-t / 0.11) * min(1, i / 40))
rng = np.random.default_rng(3)
hatw = rng.uniform(-1, 1, 3000); hatw = np.diff(hatw, prepend=0) * 0.5 * np.exp(-np.arange(3000) / 500)
SECT = [('dry, no reverb', None), ('S, DEC 0.6', dict(size=30, dec=0.6)), ('M', dict(size=64, dec=0.65)),
        ('XL, DEC 0.85', dict(size=120, dec=0.85)), ('M with a lot of DIRT', dict(size=64, dec=0.7, dirt=0.9)), ('XL, DEC at max, notes stop halfway', dict(size=120, dec=1.0))]
bl = T.M('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm'); bl.call('INIT'); r = rvtest.Rev(); r.call('INIT')
hat_buf = np.zeros(N); out = []
for k, (name, kw) in enumerate(SECT):
    if kw: r.set(l=(1.0, 0.5, 0, 0), **kw)
    for b in range(16 * BPB):
        s = b // STEP; st = s % 16
        trig = b % STEP == 0 and st in (3, 10) and not (k == 5 and b >= 8 * BPB)
        if trig: bl.p([T.P(587.33 * (1.5 if st == 10 else 1)), T.q(0.9993), 3, T.q(0.45), T.q(0.998), 8192, 0, 0])
        src = [s24(u) for u in bl.block(trig)]
        pos = (32 * b) % (BPB * 32)            # position inside the beat
        hats = [hatw[(pos + i) - BPB * 16] if 0 <= (pos + i) - BPB * 16 < 3000 else 0.0 for i in range(32)]   # offbeat hat
        wet = r.blockin([src, hats, [0] * 32, [0] * 32]) if kw else [0.0] * 32
        kk = kick[(32 * b) % N:(32 * b) % N + 32]
        out += [0.45 * kk[i] + 0.6 * src[i] + 0.5 * hats[i] + 0.7 * wet[i] for i in range(32)]
p = 'usr/EFXs/EFX-RV_Dirty_Reverb/sim_demo_efx_rv.wav'
w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
w.writeframes(b''.join(struct.pack('<h', int(max(-1, min(1, x)) * 32767)) for x in out)); w.close()
print(p, round(len(out) / 44100, 1), 's, peak %.2f, reverb cycles %d' % (max(map(abs, out)), r.worst))
