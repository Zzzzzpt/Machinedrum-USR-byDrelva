"""WAV demos of DRV-CH (through EFX-EC v0.3 and EFX-RV), DRV-SW and DRV-RS (run from the repository root)."""
import sys, math, wave, struct
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import numpy as np, spread_test as T, ectest, rvtest
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
BPB = 600; STEP = BPB // 4; N = BPB * 32
kick = []; ph = 0.0
for i in range(N):
    t = i / 44100; f = 48 + 170 * math.exp(-t / 0.018); ph += 2 * math.pi * f / 44100
    kick.append(0.9 * math.sin(ph) * math.exp(-t / 0.11) * min(1, i / 40))
def wav(p, x):
    w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
    w.writeframes(b''.join(struct.pack('<h', int(max(-1, min(1, v)) * 32767)) for v in x)); w.close()
    print(p, round(len(x) / 44100, 1), 's peak %.2f' % max(map(abs, x)))
D3 = 146.83
lo5 = lambda i: -(-128 * i // 5) + 5

# DRV-CH: dub stabs on the off-beats, then through the echo and the reverb
SECT = [('MIN7, dry', 1, None, None), ('MIN7 with echo 3/16', 1, 80, None), ('MIN9 with echo and reverb', 2, 80, 64),
        ('MIN with echo 1/4 and high FB, more open', 0, 112, 64), ('SUS', 3, 80, 64), ('5TH, the echo holding itself', 4, 112, 120)]
ch = T.M('usr/Synths/SYN-ST_DUB_Stab/drv_ch'); ch.call('INIT'); e = ectest.Echo(); r = rvtest.Rev(); r.call('INIT'); out = []
for k, (name, chord, time, size) in enumerate(SECT):
    if time: e.set(time=time, fb=(0.75 if k != 5 else 0.97), lofi=2, driv=0.4)
    if size: r.set(l=(0.8, 0.8, 0, 0), size=size, dec=0.7, tone=0.4, dirt=0.3)
    for b in range(16 * BPB):
        s = b // STEP; st = s % 16
        trig = b % STEP == 0 and st in (6, 14) and not (k == 5 and b >= 8 * BPB)
        if trig: ch.p([T.P(D3 * (2 ** (5 / 12) if st == 14 and k == 2 else 1)), 0, 80, lo5(chord), T.q(0.3 if k != 3 else 0.45), T.q(0.55), T.q(0.75), T.q(0.9992)])
        dry = [s24(u) for u in ch.block(trig)]
        wet = e.block(dry, trig=b % BPB == 0) if time else [0.0] * 32
        rv = r.blockin([wet, dry, [0] * 32, [0] * 32]) if size else [0.0] * 32
        kk = kick[(32 * b) % N:(32 * b) % N + 32]
        out += [0.45 * kk[i] + 0.7 * dry[i] + 0.7 * wet[i] + 0.5 * rv[i] for i in range(32)]
wav('usr/Synths/SYN-ST_DUB_Stab/sim_demo_drv_ch_dub.wav', out)

# DRV-SW: four waves, then a drone
SW = [('SAW, 5TH', 16, 64, 0.55, 0.85), ('PULS, OCT', 48, 38, 0.55, 0.85), ('FOLD, UNIS, MOVE high', 80, 12, 0.55, 0.85), ('XOR, CLST', 112, 115, 0.55, 0.85),
      ('SAW, 5TH, drone (REL 127)', 16, 64, 0.3, 1.0), ('FOLD, 4TH, drone', 80, 90, 0.3, 1.0)]
sw = T.M('usr/Synths/SYN-SW_Drelva_Swarm/drv_sw'); sw.call('INIT'); out = []
for k, (name, wv, intv, atk, rel) in enumerate(SW):
    sw.p([T.P(73.42 if k < 4 else 55.0), T.q(0.4), intv, wv, T.q(atk), T.q(rel), T.q(0.5 if k != 3 else 0.7), T.q(0.9 if k == 2 else 0.5)])
    for b in range(16 * BPB):
        trig = b % (8 * BPB) == 0 if k < 4 else b == 0
        x = [s24(u) for u in sw.block(trig)]
        kk = kick[(32 * b) % N:(32 * b) % N + 32]
        out += [0.4 * kk[i] + 0.8 * x[i] for i in range(32)]
wav('usr/Synths/SYN-SW_Drelva_Swarm/sim_demo_drv_sw.wav', out)

# DRV-RS: a bass line in D minor, more detune and an opening filter
LINE = [0, None, None, 0, None, None, 3, None, 0, None, None, -2, None, 0, None, None]
RS = [('DTUN 0.2', 0.2, 0.25, 0.3), ('DTUN 0.5', 0.5, 0.25, 0.3), ('DTUN 0.8, filtro a abrir', 0.8, 0.3, 0.5), ('DTUN 1.0, RES alta', 1.0, 0.35, 0.8)]
rs = T.M('usr/Synths/SYN-RS_Reese/drv_rs'); rs.call('INIT'); out = []
for k, (name, dt, cut, res) in enumerate(RS):
    for b in range(16 * BPB):
        s = b // STEP; n = LINE[s % 16]
        trig = b % STEP == 0 and n is not None
        if trig: rs.p([T.P(36.71 * 2 ** (n / 12) * 2), 30, 23, T.q(dt), T.q(cut + 0.004 * (s % 64) if k == 2 else cut), T.q(res), T.q(0.35), T.q(0.99985)])
        x = [s24(u) for u in rs.block(trig)]
        kk = kick[(32 * b) % N:(32 * b) % N + 32]
        out += [0.5 * kk[i] + 0.9 * x[i] for i in range(32)]
wav('usr/Synths/SYN-RS_Reese/sim_demo_drv_rs.wav', out)
