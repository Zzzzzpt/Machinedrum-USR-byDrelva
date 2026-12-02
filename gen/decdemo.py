"""WAV demo of the new DEC (BL, ST, AT) and the reese bass pitch, at 136 BPM with a kick. Run from the repository root:
python gen/decdemo.py gen  -> usr/Synths/SYN-RS_Reese/sim_demo_dec_e_reese.wav"""
import sys, math, wave, struct
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import spread_test as T
D = lambda v: int(v / 128 * 8388608)                    # DEC as the machine gets it
s24 = lambda v: (v - (1 << 24) if v & 0x800000 else v) / (1 << 23)
STEP = 152; BAR = 16 * STEP                                  # 136 BPM in 32-sample blocks
md = lambda v: 43.066 * 2 ** (v / 16)                        # the MD pitch of a PTCH setting
u = lambda v: T.q(v / 127)
kick = []; ph = 0.0
for i in range(BAR * 32):
    t = (i % (4 * STEP * 32)) / 44100; f = 48 + 170 * math.exp(-t / 0.018); ph += 2 * math.pi * f / 44100
    kick.append(0.8 * math.sin(ph) * math.exp(-t / 0.11) * min(1, (i % (4 * STEP * 32)) / 40))
out = []
def section(machine, params_at, steps, bars=2, gain=0.8):
    m = T.M(machine); m.call('INIT')
    for b in range(bars * BAR):
        s = (b // STEP) % 16; trig = b % STEP == 0 and s in steps
        if trig: m.p(params_at(s))
        x = [s24(v) for v in m.block(trig)]
        k = kick[(32 * b) % len(kick):(32 * b) % len(kick) + 32]
        out.extend(0.5 * k[i] + gain * x[i] for i in range(32))
    return m.worst

# 1. Bleeps (E5 B4 D5), DEC 20 -> 35 -> 58 -> 90: from a tick to a ringing note
for dec in (20, 35, 58, 90):
    section('usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm', lambda s, d=dec: [T.P(md({3: 63, 7: 51, 11: 60}.get(s, 56))), D(d), 3, T.q((60 / 127) ** 2), D(45), 8192, 0, 0],
            [3, 7, 11, 14], bars=1)
# 2. Dub stab MIN7 on the off-beats, DEC 25 -> 45 -> 70
for dec in (25, 45, 70):
    section('usr/Synths/SYN-ST_DUB_Stab/drv_ch', lambda s, d=dec: [T.P(146.83), 0, 0, 21, u(50), u(50), u(90), D(d)], [6, 14], bars=1, gain=0.7)
# 3. The reese with the new pitch: a line in E minor from E1 (PTCH 36) and E2 (84), DEC 70 then 100
LINE = {2: 84, 3: 84, 6: 84, 9: 96, 13: 84, 14: 76, 0: 36, 8: 36}
for dec in (70, 100):
    section('usr/Synths/SYN-RS_Reese/drv_rs', lambda s, d=dec: [LINE[s], 30, 44, u(60), u(25), u(45), u(30), D(d)], sorted(LINE), bars=2, gain=0.9)
# 4. Mini Atlantis acid line, DEC 45 -> 80
for dec in (45, 80):
    section('usr/Synths/SYN-AT_Drelva_MiniAtlantis/syn_ma', lambda s, d=dec: [T.P(123.47 * 2 ** ({0: 0, 3: 12, 6: 1, 10: 7}.get(s, 0) / 12)), 0, 0, u(30), u(40), u(70), u(60), D(d)],
            [0, 2, 3, 6, 8, 10, 12, 14], bars=1)
p = 'usr/Synths/SYN-RS_Reese/sim_demo_dec_e_reese.wav'
w = wave.open(p, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
w.writeframes(b''.join(struct.pack('<h', int(max(-1, min(1, v)) * 32767)) for v in out)); w.close()
print(p, round(len(out) / 44100, 1), 's, peak %.2f' % max(map(abs, out)))
