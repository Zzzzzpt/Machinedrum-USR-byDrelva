"""Validate USR machine .syx files against the MDS spec, using only this script's own code.

    usr_check.py [folder]      (default: ../usr_sent, every .syx that was sent)
"""
import sys, os, glob, struct, zlib, hashlib, collections

def unpack7(b):
    out = bytearray(); i = 0
    while i < len(b):
        m = b[i]; i += 1
        for k in range(7):
            if i >= len(b): break
            out.append(b[i] | (0x80 if m >> (6 - k) & 1 else 0)); i += 1
    return bytes(out)

def msgs(d):
    i = 0
    while True:
        s = d.find(b'\xf0', i)
        if s < 0: return
        e = d.find(b'\xf7', s)
        yield d[s:e + 1]
        i = e + 1

def parse_syx(path):
    data = open(path, 'rb').read()
    hdr = None; pkg = bytearray(); seq = 0; errs = []; end = False
    for m in msgs(data):
        if m[:8] != bytes.fromhex('f000203c02007401'):
            errs.append('bad head'); continue
        cmd = m[8]; body = m[14:-5]
        ck = (m[-5] << 7) | m[-4]; ln = (m[-3] << 7) | m[-2]
        if sum(m[9:-5]) & 0x3fff != ck: errs.append('checksum cmd %02x' % cmd)
        if ln != len(body) + 9: errs.append('length cmd %02x' % cmd)
        u = unpack7(body)
        if cmd == 1:
            hdr = struct.unpack('>IBBI32s', u[:42])
        elif cmd == 2:
            if m[12] != seq: errs.append('seq')
            seq += 1; pkg += u
        elif cmd == 0x7b:
            end = True
    return hdr, bytes(pkg), seq, end, errs

CTRL = {0x00: 'cont-raw', 0x10: 'bip-raw', 0x20: 'pct-raw', 0x01: 'cont-q23', 0x21: 'pct-q23',
        0x02: 'cont-sq', 0x22: 'pct-sq', 0x13: 'bip-q23', 0x54: 'pitch', 0x35: 'switch', 0x46: 'rotary', 0x07: 'decay'}

def parse_mds(p):
    errs = []
    if p[:4] != b'MDS1': return None, ['magic']
    size = struct.unpack('>I', p[8:12])[0]
    if size != len(p): errs.append('size')
    target = struct.unpack('>H', p[16:18])[0]
    prog_words, imports, xw, yw = struct.unpack('>HHHH', p[22:30])
    prog_off, prog_len = struct.unpack('>II', p[32:40])
    desc_off = struct.unpack('>I', p[56:60])[0]
    init, trig, render, clocks = struct.unpack('>HHHH', p[64:72])
    pcrc, dcrc, kcrc = struct.unpack('>III', p[76:88])
    if zlib.crc32(p[prog_off:prog_off + prog_len]) != pcrc: errs.append('program crc')
    z = p[:84] + b'\0\0\0\0' + p[88:]
    if zlib.crc32(z) != kcrc: errs.append('package crc')
    desc = p[desc_off:desc_off + 128]
    if desc[:4] != b'MDM1': errs.append('MDM1')
    n = desc[5]; flags = desc[6]
    cat = desc[8:12].rstrip(b'\0').decode(); code = desc[12:14].decode()
    name = desc[16:32].rstrip(b'\0').decode(); mid = desc[32:64].rstrip(b'\0').decode()
    params = []
    for i in range(n):
        r = desc[64 + 8 * i:72 + 8 * i]
        params.append((r[:4].rstrip(b'\0').decode(), r[4], r[5], r[6], CTRL.get(r[7], hex(r[7]))))
    syms = collections.Counter()
    tab = struct.unpack('>I', p[48:52])[0]
    for i in range(imports):
        syms[p[tab + 4 * i + 3]] += 1
    return dict(size=size, target=target, words=prog_words, imports=imports, xw=xw, yw=yw, init=init, trig=trig,
                render=render, clocks=clocks, cat=cat, code=code, name=name, id=mid, flags=flags, params=params,
                syms=sorted(syms), ver='%d.%d' % (p[30], p[31])), errs

root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'usr_sent')
files = sorted(glob.glob(os.path.join(root, '**', '*.syx'), recursive=True))
print('files', len(files))
totals = collections.Counter(); clocks = []
for f in files:
    hdr, pkg, seq, end, errs = parse_syx(f)
    info, e2 = parse_mds(pkg)
    errs += e2
    if info is None:            # not a USR machine dump (for example a sample or kit .syx)
        totals['skipped'] += 1; print('%-11s skipped: not a USR machine' % os.path.basename(f)[:-4]); continue
    if hdr and hdr[0] != len(pkg): errs.append('hdr size')
    if hdr and hdr[1] != seq: errs.append('hdr packets')
    if not end: errs.append('no end')
    totals['ok' if not errs else 'bad'] += 1
    i = info
    clocks.append(i['clocks'])
    print('%-11s %-4s-%-2s %-16s v%-4s %5d words  %4d clk  X%-2d Y%-2d fl=%02x sym=%s %s' % (
        os.path.basename(f)[:-4], i['cat'], i['code'], i['name'], i['ver'], i['words'], i['clocks'],
        i['xw'], i['yw'], i['flags'], i['syms'], 'ERR ' + ','.join(errs) if errs else ''))
    print('     id=%s' % i['id'], ' '.join('%s[%d:%d..%d %s]' % q for q in i['params']))
print(dict(totals), ('clocks min/max %d %d, limit 3951' % (min(clocks), max(clocks))) if clocks else 'no USR machines found')
