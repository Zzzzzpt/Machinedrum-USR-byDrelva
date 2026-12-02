"""Assemble an SMP-G2 source with our asm56k and compare with a package's program, word by word.
compare.py <source.asm56k> <package.mds>"""
import os, sys
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, '..', '..', '..', 'tools')); sys.path.insert(0, os.path.join(H, '..', '..', '..', '..', 'mds-tools', 'tools'))
if len(sys.argv) != 3:
    sys.exit(__doc__)
import asm56k
from lib import mds_format as m
r = asm56k.assemble(sys.argv[1], auto_short=True); w = r['words']
p = m.parse_package(open(sys.argv[2], 'rb').read()); o = p['program']
ow = [int.from_bytes(o[i:i + 3], 'big') for i in range(0, len(o), 3)]
bad = [i for i in range(max(len(w), len(ow))) if i >= len(w) or i >= len(ow) or w[i] != ow[i]]
print('ours %d words, package %d words, %d differ' % (len(w), len(ow), len(bad)))
for i in bad[:20]:
    print('  %4d ours %s package %s' % (i, '%06x' % w[i] if i < len(w) else '-', '%06x' % ow[i] if i < len(ow) else '-'))
print('labels INIT %s TRIG %s RENDER %s | package init %d mutate %d execute %d' % (r['labels'].get('INIT'), r['labels'].get('TRIG'), r['labels'].get('RENDER'), p['init_word'], p['mutate_word'], p['execute_word']))
sys.exit(1 if bad else 0)
