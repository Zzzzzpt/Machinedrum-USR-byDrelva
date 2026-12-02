"""Ask the unit (read-only) for its USR capabilities and slot list: usr_query.py --in N --out N"""
import argparse, ctypes, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mdlink as l, mdspack as s
a = argparse.ArgumentParser(); a.add_argument('--in', dest='inp', type=int, required=True); a.add_argument('--out', type=int, required=True)
o = a.parse_args(); m = l._mm()
def ask(cmd, txn):
    inp = l.Input(m, o.inp)
    try:
        h = ctypes.c_void_p(); l._ok(m.midiOutOpen(ctypes.byref(h), o.out, 0, 0, 0), 'open output')
        try: l.send_messages(m, h, [s._msg(cmd, txn, 0x7f, 0x7f, b'')])
        finally: m.midiOutClose(h)
        data = l.receive(inp, 5, idle=0.8)
    finally: inp.close()
    for msg in l.split(data) if data else []:
        if msg[:8] == s.HEAD: return msg[8], s.unpack7(msg[14:-5])
    return None, b''
c, b = ask(6, 1)
if c != 7: sys.exit('no capability reply (got %r, %d bytes)' % (c, len(b)))
f = struct.unpack('>7H', b[:14])
print('max package %d bytes, max program %d words, DSP words total %d free %d, library bytes %d free %d' % (f[0], f[1], f[3], f[4], f[5], f[6]))
print('slots %d, model ids %d..%d, features %08x, raw %s' % (b[14], b[15], b[16], struct.unpack('>I', b[22:26])[0], b.hex()))
c, b = ask(4, 2)
if c != 5: sys.exit('no slot reply (got %r)' % c)
print('generation', struct.unpack('>I', b[:4])[0])
for i in range(16):
    r = b[4 + 22 * i:26 + 22 * i]
    print('U%02d flags %02x model %3d words %5d bytes %5d %s %s' % (i + 1, r[0], r[1], *struct.unpack('>HH', r[2:6]), r[6:14].rstrip(b'\0').decode('ascii', 'replace'), r[14:22].hex()))
