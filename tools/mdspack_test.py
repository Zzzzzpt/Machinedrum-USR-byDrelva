"""Check the own MDS code against real files: local USR machines and repo examples, as data only."""
import glob, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mdspack as s
import mdlink as l

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FW = sys.argv[1]
ok = 0
for f in sorted(glob.glob(os.path.join(FW, '**', 'USR-Machines', '*', '*.syx'), recursive=True)):
    raw = open(f, 'rb').read()
    pkg, slot, txn = s.syx_to_mds(raw)
    problems = s.validate_mds(pkg)
    assert not problems, (f, problems)
    assert s.mds_to_syx(pkg, slot, txn) == raw, 'syx not byte-identical: ' + f
    assert s.seal(pkg) == pkg, 'seal differs: ' + f
    ok += 1
print('local machines: validated and rebuilt byte-identical:', ok)

ok = 0
for f in sorted(glob.glob(os.path.join(ROOT, 'refs', 'MDS', 'machines', 'examples', '**', '*.mds'), recursive=True)):
    pkg = open(f, 'rb').read()
    problems = s.validate_mds(pkg, require_installable=False)
    assert not problems, (f, problems)
    d = json.load(open(f[:-4] + '.json'))
    off, ln, _, rel, itab = struct.unpack('>IIIII', pkg[32:52])
    words = struct.unpack('>H', pkg[22:24])[0]
    prog = pkg[off:off + ln]
    relocs = [w for w in range(words) if pkg[rel + w // 8] >> (w % 8) & 1]
    imps = [(struct.unpack('>H', pkg[itab + 4 * i:itab + 4 * i + 2])[0], pkg[itab + 4 * i + 3]) for i in range(struct.unpack('>H', pkg[24:26])[0])]
    init, trig, render, clk = struct.unpack('>HHHH', pkg[64:72])
    xw, yw = struct.unpack('>HH', pkg[26:30])
    dsize, _, doff = struct.unpack('>HHI', pkg[52:60])
    spr = pkg[-128:]
    built = s.build_mds(d, prog, (init, trig, render), relocs, imps, clk, spr, xw, yw)
    assert built == pkg, 'rebuild differs: %s first byte %s' % (os.path.basename(f), next((i for i in range(min(len(built), len(pkg))) if built[i] != pkg[i]), 'len'))
    ok += 1
print('repo examples: validated and rebuilt byte-identical from JSON + program words:', ok)

# Damage is caught
pkg = open(glob.glob(os.path.join(ROOT, 'refs', 'MDS', 'machines', 'examples', 'sine', '*.mds'))[0], 'rb').read()
bad = bytearray(pkg); bad[200] ^= 1
assert 'program CRC' in s.validate_mds(bytes(bad), False) or s.validate_mds(bytes(bad), False)
raw = s.mds_to_syx(pkg, 3, 7)
assert s.syx_to_mds(raw)[1:] == (3, 7)
tamper = bytearray(raw); tamper[30] ^= 1
try:
    s.syx_to_mds(bytes(tamper)); raise AssertionError('tamper accepted')
except ValueError:
    pass

# mdlink safety, without touching MIDI
assert l.request_bytes('kit', 63) == bytes.fromhex('f000203c02005 33ff7'.replace(' ', ''))
assert l.request_bytes('pattern', 127) == bytes.fromhex('f000203c0200687ff7')
for kind, n in (('kit', 64), ('pattern', 128), ('song', 32)):
    try:
        l.request_bytes(kind, n); raise AssertionError('range accepted')
    except ValueError:
        pass
for name in ('*OS1.63.syx', '*OS_X.14.syx', '*X.20_B.syx'):
    os_file = glob.glob(os.path.join(FW, '**', name), recursive=True)[0]
    try:
        l.check_sendable(l.split(open(os_file, 'rb').read())); raise AssertionError('OS image accepted')
    except ValueError as e:
        assert 'OS' in str(e), e
        print('refused', name, '->', e)
try:
    l.split(b'\xf0\x00\xf7junk'); raise AssertionError('junk accepted')
except ValueError:
    pass
l.check_sendable(l.split(open(os.path.join(ROOT, 'output', 'testes', 'demo_kit_K64.syx'), 'rb').read()))
print('all tests passed')
