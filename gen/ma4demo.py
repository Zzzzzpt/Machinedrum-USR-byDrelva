"""Demo: one hand-drawn line of semitone locks, first with SCAL OFF, then snapped to five scales (run from the repository root)."""
import sys, math, wave, struct
sys.path.insert(0, sys.argv[1])
import rbtest, ma4test
BPB = 600; STEP = BPB // 4; N = BPB * 32; BARS_EACH = 4
kick = []; ph = 0.0
for i in range(N):
    t = i / 44100; f = 48 + 170 * math.exp(-t / 0.018); ph += 2 * math.pi * f / 44100
    kick.append(0.9 * math.sin(ph) * math.exp(-t / 0.11) * min(1, i / 40))
# 16 steps: semitones above G2 (None = no trig)
LINE = [0, None, 0, 1, None, 0, None, 3, 0, None, 0, 2, None, 7, None, 5]
ACC = {0, 7, 13}
SCALS = [(0, 'OFF'), (3, 'PHRY'), (2, 'MIN'), (5, 'PHRD'), (8, 'PENT'), (10, 'DARK')]
BEATS = len(SCALS) * BARS_EACH * 4
rb, w1, _, _ = rbtest.sim('usr/Synths/SYN-SI_Drelva_Sismo_Rumble', 7, 37, BEATS, bpb=BPB, kick=kick)
v = ma4test.Voice(); ma = []; heard = {}
for b in range(BEATS * BPB):
    s = b // STEP; k = s // (16 * BARS_EACH); st = LINE[s % 16]; trig = b % STEP == 0 and st is not None
    if trig: v.set(f=98.0 * 2 ** (st / 12), scal=SCALS[k][0], key=7, env=0.85 if s % 16 in ACC else 0.5)
    ma += v.block(trig=trig)
    if trig and s % (16 * BARS_EACH) < 16: heard.setdefault(SCALS[k][1], []).append(round(12 * math.log2(v.hz() / 98.0)))
print('cycles', v.worst)
for name, notes in heard.items(): print('%-5s semitones above G: %s' % (name, ' '.join(map(str, notes))))
mix = [max(-1, min(1, 0.5 * kick[i % N] + 0.8 * rb[i] + 0.45 * ma[i])) for i in range(len(ma))]
for p, data in (('usr/Synths/SYN-AT_Drelva_MiniAtlantis/sim_demo_syn_ma_v04_kick_rb.wav', mix), ('usr/Synths/SYN-AT_Drelva_MiniAtlantis/sim_demo_syn_ma_v04_solo.wav', ma)):
    w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
    w.writeframes(b''.join(struct.pack('<h', int(x * 32767)) for x in data)); w.close()
    print(p, round(len(data) / 44100, 1), 's peak', round(max(map(abs, data)), 3))
