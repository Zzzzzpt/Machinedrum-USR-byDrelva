"""WAV demo of EFX-SC: a reese line (one back) and a Swarm pad (two back) under a 136 BPM kick; dry first, then
three sidechain settings. Run from the repository root: python gen/scdemo.py gen -> usr/EFXs/EFX-SC_Sidechain/sim_demo_efx_sc.wav"""
import sys, math, wave, struct
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import spread_test as T, sctest
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
U = lambda v: int(v / 128 * 8388608)
STEP = 152; BAR = 16 * STEP
def kick_at(n):
    t = n / 44100; ph = 2 * math.pi * (48 * t + 170 * 0.018 * (1 - math.exp(-t / 0.018)))
    return 0.85 * math.sin(ph) * math.exp(-t / 0.11) * min(1, n / 40)
LINE = {0: 36, 2: 84, 3: 84, 6: 84, 8: 36, 9: 96, 11: 84, 13: 84, 14: 76}
SECT = [('dry: no sidechain', None, 0),
        ('gentle: DPTH 90, REL 50, CURV 0', [0, U(127), U(127), U(90), U(8), U(50), 0], 0),
        ('hard pump: DPTH 120, HOLD 30, REL 70, CURV 127', [0, U(127), U(127), U(120), U(30), U(70), U(127)], 0),
        ('off-beats only (trigs on 3, 7, 11, 15)', [0, U(127), U(127), U(115), U(20), U(60), U(100)], 1)]
rs = T.M('usr/Synths/SYN-RS_Reese/drv_rs'); rs.call('INIT')
sw = T.M('usr/Synths/SYN-SW_Drelva_Swarm/drv_sw'); sw.call('INIT')
sw.p([T.P(73.42), T.q(0.4), 64, 16, T.q(0.55), T.q(0.85), T.q(0.55), T.q(0.5)])
sc = sctest.SC(); sc.call('INIT')
out = []; worst = 0
for name, p, offb in SECT:
    if p: sc.p([0] + p)
    for b in range(2 * BAR):
        s = (b // STEP) % 16; on = b % STEP == 0
        if on and s in LINE: rs.p([LINE[s], 30, 44, T.q(60 / 127), T.q(25 / 127), T.q(45 / 127), T.q(30 / 127), U(100)])
        bass = [s24(v) for v in rs.block(on and s in LINE)]
        pad = [s24(v) for v in sw.block(b % (2 * BAR) == 0)]
        if p:
            kick_step = (s % 4 == 0) if not offb else (s % 4 == 3)
            wet = sc.run([bass, pad, [0] * 32, [0] * 32], on and kick_step)
        else:
            wet = [bass[i] + pad[i] for i in range(32)]
        n0 = (32 * b) % (4 * STEP * 32)
        out += [0.5 * kick_at(n0 + i) + 0.5 * wet[i] for i in range(32)]
    print(name)
print('EFX-SC worst', sc.worst, 'cycles')
pth = 'usr/EFXs/EFX-SC_Sidechain/sim_demo_efx_sc.wav'
w = wave.open(pth, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
w.writeframes(b''.join(struct.pack('<h', int(max(-1, min(1, v)) * 32767)) for v in out)); w.close()
print(pth, round(len(out) / 44100, 1), 's, peak %.2f' % max(map(abs, out)))
