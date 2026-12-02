"""Icons (32x24, 1 bit, style F, 2026-11-17) for our 12 USR machines, and the certified MDS 1.1 packages
that carry them. Style F: a full band on top with the code (5x7) and the family (3x5) cut out, the full name below
in two lines of 3x5 capitals (32 px = 8 letters a line).
python tools/usr_icons.py            -> usr/icons/*.pbm + a preview in the terminal
python tools/usr_icons.py --build    -> also each package: assemble, sprite, certify + stamp -> ../usr_sent/ (slot 1;
                                        usr_send.py --slot puts it in any slot). Sends nothing."""
import os, sys, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE]
import mdspack as s, usr_sim
MDS = os.path.join(os.path.dirname(ROOT), 'mds-tools'); SENT = os.path.join(os.path.dirname(ROOT), 'usr_sent')
CERT = os.path.join(MDS, 'build', 'Release', 'mds-certifier.exe')
import datetime
REP = os.path.join(ROOT, 'analysis', 'certifier_' + datetime.date.today().isoformat())   # one report folder per build day

# slot of the .syx, stem, family, code, name lines
M = [(1, 'usr/Synths/SYN-AT_Drelva_MiniAtlantis/syn_ma', 'DRV', 'AT', ['MINI', 'ATLANTIS']),
     (1, 'usr/Synths/SMP-PL_Sample_Player/smp_gr', 'SMP', 'PL', ['SAMPLE', 'PLAYER']),
     (1, 'usr/Synths/SYN-NS_Noise_Riser/drv_ns', 'DRV', 'NS', ['NOISE', 'RISER']),
     (1, 'usr/EFXs/EFX-FG_Groove_Filter/efx_fg', 'EFX', 'FG', ['GROOVE', 'FILTER']),
     (1, 'usr/Synths/SYN-ST_DUB_Stab/drv_ch', 'DRV', 'ST', ['DUB', 'STAB']),
     (1, 'usr/EFXs/EFX-RV_Dirty_Reverb/efx_rv', 'EFX', 'RV', ['DIRTY', 'REVERB']),
     (1, 'usr/Synths/SYN-SI_Drelva_Sismo_Rumble/syn_rb', 'DRV', 'SI', ['SISMO', 'RUMBLE']),
     (1, 'usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm', 'DRV', 'BL', ['BLEEP', 'FM']),
     (1, 'usr/Synths/SYN-WT_Wavetable/drv_wt', 'DRV', 'WT', ['WAVE', 'TABLE']),
     (1, 'usr/Synths/SYN-SW_Drelva_Swarm/drv_sw', 'DRV', 'SW', ['SWARM']),
     (1, 'usr/EFXs/EFX-EC_Dirty_Echo/drv_ec', 'EFX', 'EC', ['DIRTY', 'ECHO']),
     (1, 'usr/Synths/SYN-RS_Reese/drv_rs', 'DRV', 'RS', ['REESE'])]

F3 = dict(A='010101111101101', B='110101110101110', C='011100100100011', D='110101101101110', E='111100110100111',
          F='111100110100100', G='011100101101011', H='101101111101101', I='111010010010111', L='100100100100111',
          M='101111111101101', N='110101101101101', O='010101101101010', P='110101110100100', R='110101110101101',
          S='011100010001110', T='111010010010010', U='101101101101111', V='101101101101010', W='101101111111101',
          X='101101010101101', Y='101101010010010')
F5 = dict(A='01110100011000111111100011000110001', B='11110100011000111110100011000111110', C='01110100011000010000100001000101110',
          E='11111100001000011110100001000011111', F='11111100001000011110100001000010000', G='01110100011000010111100011000101111',
          I='01110001000010000100001000010001110', L='10000100001000010000100001000011111', N='10001110011010110011100011000110001',
          P='11110100011000111110100001000010000', R='11110100011000111110101001001010001', S='01111100001000001110000010000111110',
          T='11111001000010000100001000010000100', V='10001100011000110001100010101000100', W='10001100011000110101101011010101010')

def icon(fam, code, lines):
    g = [[0] * 32 for _ in range(24)]
    def put(x, y, v):
        if 0 <= x < 32 and 0 <= y < 24: g[y][x] = v
    def text3(t, x, y, v):
        for ch in t:
            for i, b in enumerate(F3[ch]):
                if b == '1': put(x + i % 3, y + i // 3, v)
            x += 4
    def text5(t, x, y, v):
        for ch in t:
            for i, b in enumerate(F5[ch]):
                if b == '1': put(x + i % 5, y + i // 5, v)
            x += 6
    for y in range(9):
        for x in range(32): g[y][x] = 1
    text5(code, 2, 1, 0); text3(fam, 19, 2, 0)
    c = lambda t: (32 - (4 * len(t) - 1)) // 2
    if len(lines) == 1: text3(lines[0], c(lines[0]), 15, 1)
    else: text3(lines[0], c(lines[0]), 12, 1); text3(lines[1], c(lines[1]), 18, 1)
    return [''.join(map(str, r)) for r in g]

def sprite(rows):  # as mds-tools lib/mds_format.encode_machine_bitmap: one word per column, bit 8 + row
    out = bytearray(128)
    for y, r in enumerate(rows):
        for x, p in enumerate(r):
            if p == '1':
                w = int.from_bytes(out[4 * x:4 * x + 4], 'big') | 1 << (8 + y); out[4 * x:4 * x + 4] = w.to_bytes(4, 'big')
    return bytes(out)

def words_of(pkg):  # program words of a package, via mds-tools' own parser
    sys.path.insert(0, os.path.join(MDS, 'tools')); from lib.mds_format import parse_package
    pr = parse_package(pkg)['program']; return [int.from_bytes(pr[i:i + 3], 'big') for i in range(0, len(pr), 3)]

def compare(new, old):
    if new == old: return 'program = unit'
    n = sum(1 for a, b in zip(new, old) if a != b)
    return 'program %+d words vs unit (%d of the common words differ)' % (len(new) - len(old), n)

if __name__ == '__main__':
    os.makedirs(os.path.join(ROOT, 'usr', 'icons'), exist_ok=True)
    icons = {}
    for slot, stem, fam, code, lines in M:
        rows = icon(fam, code, lines); icons[code] = rows
        open(os.path.join(ROOT, 'usr', 'icons', '%s-%s.pbm' % (fam, code)), 'w', newline='\n').write(
            'P1\n# %s-%s %s, style F (2026-11-17)\n32 24\n' % (fam, code, ' '.join(lines)) + '\n'.join(' '.join(r) for r in rows) + '\n')
    for k in range(0, 12, 4):
        grp = M[k:k + 4]
        print('   '.join('%-32s' % ('%s-%s' % (m[2], m[3])) for m in grp))
        for y in range(24): print('   '.join(''.join('#' if p == '1' else '.' for p in icons[m[3]][y]) for m in grp))
        print()
    if '--build' not in sys.argv: sys.exit()
    os.makedirs(REP, exist_ok=True); summary = []
    only = [x.split('=', 1)[1] for x in sys.argv if x.startswith('--only=')]   # e.g. --only=PL,WT
    only = only[0].split(',') if only else None
    for slot, stem, fam, code, lines in M:
        if only and code not in only: continue
        src = os.path.join(ROOT, stem)
        d, w, L, rel, imp = usr_sim.load(src + '.asm56k', src + '.json')
        prog = b''.join(x.to_bytes(3, 'big') for x in w); pr = d['program']
        pkg = s.build_mds(d, prog, (L['INIT'], L['TRIG'], L['RENDER']), rel, imp, 3951, sprite(icons[code]),
                          pr.get('x_workset_words', 0), pr.get('y_workset_words', 0))
        bad = s.validate_mds(pkg)
        if bad: sys.exit('%s invalid: %s' % (code, bad))
        raw = src + '_icon.mds'; out = src + '_icon_cert.mds'; open(raw, 'wb').write(pkg)
        ver = 'v' + d['machine_version'].replace('.', '').zfill(2)
        rj = os.path.join(REP, '%s-%s_%s.json' % (fam, code, ver))
        r = subprocess.run([CERT, '--stamp', out, '--json', rj, raw], capture_output=True, text=True)
        open(rj[:-5] + '.txt', 'w', encoding='utf-8').write(r.stdout + r.stderr)
        rep = json.load(open(rj, encoding='utf-8'))
        ok = rep.get('certified') and os.path.exists(out)
        line = '%s-%s %s: %d words; %s' % (fam, code, ver, len(w),
               ('certified MKII %s MKI %s' % (rep.get('mk2_cycles', rep.get('declared_mk2_cycles')), rep.get('mk1_cycles', rep.get('declared_mk1_cycles')))) if ok else 'NOT CERTIFIED: ' + str(rep.get('error')))
        if ok:
            syx = os.path.join(SENT, '%s-%s_%s_icon_cert.syx' % (fam, code, ver))
            subprocess.run([sys.executable, os.path.join(MDS, 'tools', 'mds_to_syx.py'), out, '--slot', str(slot), '-o', syx], check=True, capture_output=True)
            line += ' -> ' + os.path.basename(syx)
        print(line); summary.append(line)
    open(os.path.join(REP, 'RESUMO.txt'), 'w', encoding='utf-8').write('\n'.join(summary) + '\n')
