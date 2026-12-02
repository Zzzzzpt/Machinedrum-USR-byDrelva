import sys, math
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, 'tools')
import spread_test as T
import usr_sim
d, w, L, rel, imp = usr_sim.load('usr/Synths/SYN-SI_Drelva_Sismo_Rumble/syn_rb.asm56k', 'usr/Synths/SYN-SI_Drelva_Sismo_Rumble/syn_rb.json'); print('words', len(w))
worst = 0; P20 = 440 * 2 ** (-50 / 12) * 2 ** 21 / 44100
for v in range(128):
    m = T.M('usr/Synths/SYN-SI_Drelva_Sismo_Rumble/syn_rb'); m.p([v, T.q(0.9998), T.q(0.5), T.q(0.35), T.q(0.38), T.q(0.7), 18, 37]); m.call('INIT'); m.block(True)
    P = m.c.n[1] / 8; want = P20 * 2 ** (v / 48)
    worst = max(worst, abs(1200 * math.log2(P / want)))
    if v in (0, 36, 48, 64, 76, 96, 127): print('PTCH %3d -> %6.1f Hz (wanted %6.1f)' % (v, P * 44100 / 2 ** 21, want * 44100 / 2 ** 21))
print('worst error over 0-127: %.1f cents, cycles %d' % (worst, m.worst))
