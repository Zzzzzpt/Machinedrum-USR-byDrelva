"""Knob layout shared by the Drelva voices (2026-11-23).

The rule: 1 PTCH · 2-3 SCAL KEY (when the machine has a scale) · 4 the machine's character |
5 brightness · 6 the partner of 5 · 7 envelope / movement · 8 length (DEC or REL).
AT, RS, ST and ER already followed it; these six move:

    python tools/usr_layout.py --apply     rewrite asm + json + generators (once; refuses a file already moved)
    python tools/usr_layout.py --check     show old -> new for every machine

The machine reads parameter n at y:(r6+n), n = 1...8, so moving a knob = renumbering those reads and
reordering the json list. Nothing above r6+8 moves.

adapt(path, values) lets the old tests and demos keep passing values in the OLD order: the sim
harnesses (usr_sim.run, spread_test.M, smptest.M) put each value where its name now lives.
Kits and pattern locks store the values by position too: see tools/usr_ordem_kits.py.
"""
import json, os, re, sys

ORDERS = {   # stem: (old order, new order)
    'usr/Synths/SYN-BL_Drelva_Bleep_FM/syn_fm': ('PTCH DEC RATI FM FDEC DTUN SCAL KEY', 'PTCH SCAL KEY RATI FM DTUN FDEC DEC'),
    'usr/Synths/SYN-PU_Pulso/drv_pu':           ('PTCH DEC PW PWM SYNC RING SCAL KEY',  'PTCH SCAL KEY PW SYNC RING PWM DEC'),
    'usr/Synths/SYN-WT_Wavetable/drv_wt':       ('PTCH POS DRFT DTUN BANK ATK DEC CUT', 'PTCH BANK POS DRFT CUT DTUN ATK DEC'),
    'usr/Synths/SYN-SW_Drelva_Swarm/drv_sw':    ('PTCH SPRD INTV WAVE ATK REL CUT MOVE', 'PTCH SPRD INTV WAVE CUT MOVE ATK REL'),
    'usr/Synths/SYN-BR_Drelva_Breath/drv_br':   ('PTCH SPRD INTV WAVE BRTH REL CUT MOVE', 'PTCH SPRD INTV WAVE CUT MOVE BRTH REL'),
    'usr/Synths/SMP-PL_Sample_Player/smp_gr':   ('PTCH SMPL STRT DEC REV SCAN LOOP ATK', 'PTCH SMPL STRT SCAN REV LOOP ATK DEC'),
}
GENERATORS = {   # generators that write these sources (their asm text and json lists move too)
    'usr/Synths/SYN-PU_Pulso/drv_pu': 'gen/gen_pu.py', 'usr/Synths/SYN-WT_Wavetable/drv_wt': 'gen/gen_wt.py',
    'usr/Synths/SYN-SW_Drelva_Swarm/drv_sw': 'gen/gen_sw.py', 'usr/Synths/SYN-BR_Drelva_Breath/drv_br': 'gen/gen_br.py',
    'usr/Synths/SMP-PL_Sample_Player/smp_gr': 'gen/gen_smp.py',
}

def perm(stem):
    """old index (0-7) -> new index (0-7)."""
    a, n = (s.split() for s in ORDERS[stem]); return [n.index(x) for x in a]

def _stem(path):
    p = os.path.relpath(os.path.abspath(path)).replace('\\', '/')
    for ext in ('.asm56k', '.json'):
        if p.endswith(ext): p = p[:-len(ext)]
    return p

def adapt(path, values):
    """values in the OLD order -> list of (Y offset 1...8, value) for where each one lives now."""
    s = _stem(path)
    if s not in ORDERS or not _moved(s): return [(i + 1, v) for i, v in enumerate(values)]
    P = perm(s); return [(P[i] + 1 if i < 8 else i + 1, v) for i, v in enumerate(values)]

def _moved(stem):
    names = [p['name'] for p in json.load(open(stem + '.json', encoding='utf-8'))['params']]
    return names == ORDERS[stem][1].split()

READ = re.compile(r'([yY]:\(r6\+)([1-8])\)')

def renumber(text, P):
    """y:(r6+n) -> y:(r6+P[n-1]+1) for n = 1...8, in code and comments alike."""
    return READ.sub(lambda m: m.group(1) + str(P[int(m.group(2)) - 1] + 1) + ')', text)

def reorder_json(d, P):
    old = d['params']; new = [None] * len(old)
    for i, p in enumerate(old): new[P[i]] = p
    d['params'] = new; return d

def apply():
    for stem in ORDERS:
        if _moved(stem): print('already moved:', stem); continue
        P = perm(stem)
        a = stem + '.asm56k'; t = open(a, encoding='utf-8').read()
        open(a, 'w', encoding='utf-8', newline='').write(renumber(t, P))
        j = stem + '.json'; d = json.load(open(j, encoding='utf-8'))
        assert [p['name'] for p in d['params']] == ORDERS[stem][0].split(), stem
        open(j, 'w', encoding='utf-8', newline='\n').write(json.dumps(reorder_json(d, P), indent=2) + '\n')
        print('moved', stem, '->', ORDERS[stem][1])

def check():
    for stem in ORDERS:
        a, n = ORDERS[stem]; print('%-44s %s\n%-44s %s  %s' % (stem, a, '', n, 'moved' if _moved(stem) else 'old'))

if __name__ == '__main__':
    apply() if '--apply' in sys.argv else check()
