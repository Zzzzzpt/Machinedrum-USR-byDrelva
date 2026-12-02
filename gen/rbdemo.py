import sys, os, math, wave, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rbtest
BPB = 600; N = BPB * 32
kick = []
ph = 0.0
for i in range(N):
    t = i / 44100
    f = 48 + 170 * math.exp(-t / 0.018)
    ph += 2 * math.pi * f / 44100
    kick.append(0.9 * math.sin(ph) * math.exp(-t / 0.11) * min(1, i / 40))
# 16 bars of EV4 with VAR 37 (A B A B), then 8 bars of EV4 with VAR 5 (A B)
out, worst, log, n = rbtest.sim('usr/Synths/SYN-SI_Drelva_Sismo_Rumble', 6, 37, 96, bpb=BPB, kick=kick, changes={64 * BPB: (6, 5)})
print('worst cycles', worst, ''.join('AB'[x[0]] for x in log))
mix = [max(-1, min(1, 0.55 * kick[i % N] + 0.9 * out[i])) for i in range(len(out))]
p = 'usr/Synths/SYN-SI_Drelva_Sismo_Rumble/sim_demo_syn_rb_ev_ab.wav'
w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
w.writeframes(b''.join(struct.pack('<h', int(v * 32767)) for v in mix)); w.close()
print(p, len(mix) / 44100, 's', 'rumble peak', max(map(abs, out)))
