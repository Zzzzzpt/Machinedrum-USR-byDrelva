import sys, math, wave, struct
sys.path.insert(0, sys.argv[1])
import rbtest, spread_test as T
BPB = 600; STEP = BPB // 4; N = BPB * 32; BARS_EACH = 4
kick = []; ph = 0.0
for i in range(N):
    t = i / 44100; f = 48 + 170 * math.exp(-t / 0.018); ph += 2 * math.pi * f / 44100
    kick.append(0.9 * math.sin(ph) * math.exp(-t / 0.11) * min(1, i / 40))
LINE = [0, None, 0, 1, None, 0, None, 3, 0, None, 0, 2, None, 7, None, 5]   # semitones above G3
SCALS = [(0, 'OFF'), (3, 'PHRY'), (2, 'MIN'), (5, 'PHRD'), (8, 'PENT'), (10, 'DARK')]
BEATS = len(SCALS) * BARS_EACH * 4
rb, _, _, _ = rbtest.sim('usr/Synths/SYN-SI_Drelva_Sismo_Rumble', 7, 37, BEATS, bpb=BPB, kick=kick)
m = T.M('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm'); m.call('INIT'); out = []
for b in range(BEATS * BPB):
    s = b // STEP; k = s // (16 * BARS_EACH); st = LINE[s % 16]; trig = b % STEP == 0 and st is not None
    if trig: m.p([T.P(196.0 * 2 ** (st / 12)), T.q(0.9996), 3, T.q(0.45), T.q(0.9985), 8192, 12 * SCALS[k][0] + 5, T.key_lo(7) + 1])
    out += [(v - (1 << 24) if v & 0x800000 else v) / (1 << 23) for v in m.block(trig)]
mix = [max(-1, min(1, 0.5 * kick[i % N] + 0.8 * rb[i] + 0.7 * out[i])) for i in range(len(out))]
p = 'usr/Synths/SYN-BL_Drelva_Bleep_FM/sim_demo_drv_bl_escalas_kick_rb.wav'
w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
w.writeframes(b''.join(struct.pack('<h', int(x * 32767)) for x in mix)); w.close()
print(p, round(len(mix) / 44100, 1), 's, cycles', m.worst, 'peak', round(max(map(abs, out)), 3))
