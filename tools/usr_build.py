"""Assemble and package an own USR machine: usr_build.py <folder/name without extension> <clocks> [slot 0-15]
Writes <name>.mds and <name>.syx next to the source and validates both. Sends nothing."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mdspack as s, usr_sim

stem, clocks = sys.argv[1], int(sys.argv[2]); slot = int(sys.argv[3]) if len(sys.argv) > 3 else 11
d, w, L, rel, imp = usr_sim.load(stem + '.asm56k', stem + '.json')
prog = b''.join(x.to_bytes(3, 'big') for x in w); pr = d['program']
pkg = s.build_mds(d, prog, (L['INIT'], L['TRIG'], L['RENDER']), rel, imp, clocks, None,
                  pr.get('x_workset_words', 0), pr.get('y_workset_words', 0))
bad = s.validate_mds(pkg)
if bad: sys.exit('invalid: %s' % bad)
syx = s.mds_to_syx(pkg, slot)
assert s.syx_to_mds(syx)[0] == pkg
open(stem + '.mds', 'wb').write(pkg); open(stem + '.syx', 'wb').write(syx)
print('%s: %d words, %d clocks declared, .mds %d bytes, .syx %d bytes, slot U%02d' % (os.path.basename(stem), len(w), clocks, len(pkg), len(syx), slot + 1))
