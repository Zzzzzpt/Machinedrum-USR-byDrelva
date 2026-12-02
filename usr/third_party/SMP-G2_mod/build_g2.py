"""SMP-G2 with the SMP-PL SMPL knob (Rafael Cruz mod of murdenihcam's SMP-G2 0.6, GPL-3.0).

python build_g2.py [--certify] [--slot N]   (N = 1..16, default 10)
Writes SMP-G2_e12.json (from original/ + the SMPL names of gen/gen_smp.py), assembles with our asm56k
(auto_short, checked byte for byte against asm56300 on the original), packs with mds-tools and, with
--certify, stamps measured cycles. Output SMP-G2_mod.mds / .syx here. Sends nothing.
When the samples change: update NAMES in gen/gen_smp.py, rebuild SMP-PL and this.
"""
import argparse, json, os, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__))
RE = os.path.normpath(os.path.join(H, '..', '..', '..')); MDS = os.path.normpath(os.path.join(RE, '..', 'mds-tools'))
sys.path.insert(0, os.path.join(RE, 'tools')); sys.path.insert(0, os.path.join(RE, 'gen'))
import asm56k, gen_smp

ap = argparse.ArgumentParser(); ap.add_argument('--certify', action='store_true'); ap.add_argument('--slot', type=int, default=10)
a = ap.parse_args()

doc = json.load(open(os.path.join(H, 'original', 'SMP-G2_e12.json'), encoding='utf-8'))
doc['machine_version'] = '0.63'
doc['description'] = ('Rafael Cruz mod of murdenihcam SMP-G2 0.6 (GPL-3.0): SMPL is a 0..127 knob with the SMP-PL names, PTCH 64 = original pitch (SMP-PL SPEED table), '
                      '5 settings per slot, 105 and up = 21. ' + doc['description'].replace(' (SMPL 1..21)', ''))
smpl = next(p for p in doc['params'] if p['name'] == 'SMPL')
smpl.update(default=12, min=0, max=127,
            value_text=[{'min': gen_smp.SMPL_LO[i], 'max': gen_smp.SMPL_HI[i], 'text': n} for i, n in enumerate(gen_smp.NAMES)])
assert gen_smp.SMPW == 5 and len(gen_smp.NAMES) == 21
json.dump(doc, open(os.path.join(H, 'SMP-G2_e12.json'), 'w', encoding='utf-8'), indent=2)

import re as _re
W = os.path.join(H, 'SMP-G2_e12.asm56k'); w = open(W, encoding='utf-8').read()   # 0.62: SPEED masks from gen_smp
w = _re.sub(r'(?m)^SPD1    equ .*$', 'SPD1    equ $%06x' % gen_smp.SPD1, w); w = _re.sub(r'(?m)^SPD2    equ .*$', 'SPD2    equ $%06x' % gen_smp.SPD2, w)
open(W, 'w', encoding='utf-8', newline=chr(10)).write(w)
r = asm56k.assemble(os.path.join(H, 'SMP-G2_e12.asm56k'), auto_short=True)
open(os.path.join(H, 'SMP-G2_mod.bin'), 'wb').write(b''.join(w.to_bytes(3, 'big') for w in r['words']))
json.dump(r['labels'], open(os.path.join(H, 'SMP-G2_mod.sym.json'), 'w'), indent=1)
print('assembled %d words (original 1804), TRIG at %d' % (len(r['words']), r['labels']['TRIG']))

cmd = [sys.executable, os.path.join(MDS, 'tools', 'mds_pack.py'), os.path.join(H, 'SMP-G2_e12.json'),
       os.path.join(H, 'SMP-G2_mod.bin'), '--format', 'bin', '--symbols', os.path.join(H, 'SMP-G2_mod.sym.json'),
       '--bitmap', os.path.join(H, 'SMP-G2_e12.pbm'), '-o', os.path.join(H, 'SMP-G2_mod.mds')]
if a.certify:
    cmd += ['--certify', '--certifier', os.path.join(MDS, 'build', 'Release', 'mds-certifier.exe'),
            '--report', os.path.join(H, 'SMP-G2_mod_cert.json')]
subprocess.run(cmd, check=True)
subprocess.run([sys.executable, os.path.join(MDS, 'tools', 'mds_to_syx.py'), os.path.join(H, 'SMP-G2_mod.mds'),
                '--slot', str(a.slot), '-o', os.path.join(H, 'SMP-G2_mod.syx')], check=True)
print('wrote SMP-G2_mod.mds + SMP-G2_mod.syx%s' % (' (certified)' if a.certify else ' (NOT certified)'))
