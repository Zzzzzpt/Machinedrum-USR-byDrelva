"""Own implementation of the MDS v1 package and its SysEx transfer, from the MDS documents.

Builds a .mds from a machine definition plus assembled program words, converts .mds <-> .syx,
and validates every field the standard defines. Does not assemble DSP code.
"""
import hashlib, re, struct, zlib

HEAD = bytes.fromhex('f000203c02007401')
TRANSFORM = {'raw14': 0x00, 'unipolar_q23': 0x21, 'unipolar_square_q23': 0x22, 'bipolar_q23': 0x13,
             'pitch': 0x54, 'boolean': 0x35, 'index': 0x46, 'decay': 0x07}
CONTROL = {'continuous': 0, 'bipolar': 1, 'percent': 2, 'switch': 3, 'rotary': 4, 'pitch': 5}
VALID_STYLE = {0x00, 0x10, 0x20, 0x01, 0x21, 0x02, 0x22, 0x13, 0x54, 0x35, 0x46, 0x07}
IMPORT_KIND = {1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 2, 7: 3, 8: 4, 9: 5, 10: 5, 11: 5, 12: 5}
MAX_CLOCKS = 3951

def _align(b):
    return b + bytes(-len(b) % 4)

def pack7(d):
    out = bytearray()
    for i in range(0, len(d), 7):
        c = d[i:i + 7]; mask = 0
        for k, x in enumerate(c):
            if x & 0x80:
                mask |= 1 << (6 - k)
        out.append(mask); out.extend(x & 0x7f for x in c)
    return bytes(out)

def unpack7(d):
    out = bytearray(); i = 0
    while i < len(d):
        m = d[i]; i += 1
        for k in range(7):
            if i >= len(d):
                break
            out.append(d[i] | (0x80 if m >> (6 - k) & 1 else 0)); i += 1
    return bytes(out)

def build_mds(defn, program, routines, relocations=(), imports=(), clocks=0, sprite=None, x_words=0, y_words=0):
    """defn: JSON-style dict. program: bytes (3 per word). routines: (init, trig, render) word offsets.
    relocations: word indexes. imports: (word, abi_symbol) pairs."""
    if len(program) % 3:
        raise ValueError('program must be whole 24-bit words')
    words = len(program) // 3
    flags = bytearray((words + 7) // 8)
    for r in relocations:
        flags[r // 8] |= 1 << (r % 8)
    imp = sorted(imports)
    if set(relocations) & {i[0] for i in imp}:
        raise ValueError('a word cannot have both a relocation and an import')
    table = b''.join(struct.pack('>HBB', w, IMPORT_KIND[s], s) for w, s in imp)

    params = defn.get('params', [])
    if len(params) > 8:
        raise ValueError('at most 8 parameters')
    pbytes = bytearray(); link = 0; texts = []
    for i, p in enumerate(params):
        lo, hi = p.get('min', 0), p.get('max', 1 if p['transform'] == 'boolean' else 127)
        dv = p.get('default', 0)
        if not (0 <= lo < hi <= 127 and lo <= dv <= hi):
            raise ValueError('bad range for %s' % p['name'])
        if p['transform'] == 'pitch' and (lo, hi) != (0, 127):
            raise ValueError('pitch needs range 0..127')
        byte = TRANSFORM[p['transform']]
        if 'control' in p:
            byte = CONTROL[p['control']] << 4 | byte & 0x0f
        if byte not in VALID_STYLE:
            raise ValueError('control %s does not fit transform %s' % (p.get('control'), p['transform']))
        pbytes += p['name'].encode().ljust(4, b'\0')[:4] + bytes([dv, lo, hi, byte])
        if p.get('linked'):
            link |= 1 << i
        for t in p.get('value_text', []):
            if ' ' in t['text']:
                raise ValueError('value text %r has a space: the unit rejects the package at commit (2026-11-13)' % t['text'])
            if len(t['text']) > 4:
                raise ValueError('value text %r is longer than 4 letters' % t['text'])
            texts.append((i, t.get('value', t.get('min')), t.get('value', t.get('max')), t['text']))
    if link & 0x88:
        raise ValueError('invalid parameter link')
    pbytes += bytes(64 - len(pbytes))
    if len(texts) > 32:
        raise ValueError('too many value-text entries')
    texts.sort()
    cat, code = defn['category'], defn['short_label']
    if not (re.fullmatch(r'[A-Z0-9]{1,3}|P-I', cat) and re.fullmatch(r'[A-Z0-9]{2}', code)) or cat in ('MID', 'CTR', 'CTL'):
        raise ValueError('invalid category or code')
    f = (1 if defn.get('tonal') else 0) | (4 if defn.get('retrigger') == 'continuous' else 0) | \
        (8 if defn.get('neighbour') else 0) | (16 if defn.get('stereo_pair') else 0)
    if f & 1 and not any(p['transform'] == 'pitch' for p in params):
        raise ValueError('TONAL needs a pitch parameter')
    if f & 16 and not f & 8:
        raise ValueError('STEREO PAIR needs NEIGHBOUR')
    desc = b'MDM1' + bytes([1, len(params), f, link]) + cat.encode().ljust(4, b'\0') + code.encode() + \
        bytes([0, defn.get('category_order', 0)]) + defn['display_name'].encode().ljust(16, b'\0')[:16] + \
        defn['id'].encode().ljust(32, b'\0')[:32] + bytes(pbytes)
    for i, a, b, t in texts:
        desc += bytes([i, a, b, 0]) + t.encode().ljust(4, b'\0')
    sprite = sprite if sprite is not None else bytes(128)
    if len(sprite) != 128:
        raise ValueError('sprite must be 128 bytes')

    prog_off = 128
    rel_off = prog_off + len(_align(program))
    imp_off = rel_off + len(_align(bytes(flags)))
    desc_off = imp_off + len(_align(table))
    spr_off = desc_off + len(_align(desc))
    total = spr_off + 128
    major, minor = (int(x) for x in defn.get('machine_version', '0.0').split('.'))
    h = bytearray(128)
    h[0:4] = b'MDS1'
    struct.pack_into('>HHII', h, 4, 1, 128, total, 0)
    struct.pack_into('>HHBB', h, 16, 0x5603, 1, 0, 0)
    struct.pack_into('>HHHHBB', h, 22, words, len(imp), x_words, y_words, major, minor)
    struct.pack_into('>IIIII', h, 32, prog_off, len(program), len(program), rel_off, imp_off)
    struct.pack_into('>HHII', h, 52, len(desc), 0, desc_off, 0)
    struct.pack_into('>HHHH', h, 64, *routines, clocks)
    struct.pack_into('>I', h, 76, zlib.crc32(program))
    struct.pack_into('>I', h, 80, zlib.crc32(desc))
    body = bytes(h) + _align(program) + _align(bytes(flags)) + _align(table) + _align(desc) + sprite
    return seal(body)

def seal(pkg):
    """Fill package CRC and content ID."""
    p = bytearray(pkg)
    p[84:120] = bytes(36)
    off, ln = struct.unpack('>II', p[32:40])
    cid = hashlib.sha256(bytes(p) + bytes(p[off:off + ln])).digest()
    p[88:120] = cid
    crc = zlib.crc32(bytes(p[:84]) + bytes(4) + bytes(p[88:]))
    p[84:88] = struct.pack('>I', crc)
    return bytes(p)

def validate_mds(p, require_installable=True):
    """Return a list of problems; empty means every checked rule holds."""
    e = []
    def need(c, msg):
        if not c:
            e.append(msg)
    need(p[:4] == b'MDS1', 'magic')
    need(struct.unpack('>H', p[4:6])[0] == 1, 'version')
    need(struct.unpack('>H', p[6:8])[0] == 128, 'header size')
    need(struct.unpack('>I', p[8:12])[0] == len(p), 'package size')
    need(struct.unpack('>H', p[16:18])[0] == 0x5603, 'target')
    need(p[20] == 0, 'codec')
    words, imports, xw, yw = struct.unpack('>HHHH', p[22:30])
    need(imports <= 64, 'import count'); need(xw <= 64 and yw <= 64, 'workset')
    off, ln, dec, rel, itab = struct.unpack('>IIIII', p[32:52])
    need(off == 128 and ln == dec == words * 3, 'program layout')
    dsize, _, doff = struct.unpack('>HHI', p[52:60])
    prog = p[off:off + ln]
    desc = p[doff:doff + dsize]
    init, trig, render, clocks = struct.unpack('>HHHH', p[64:72])
    need(max(init, trig, render) < max(words, 1), 'routine offset')
    if require_installable:
        need(0 < clocks <= MAX_CLOCKS, 'declared clocks %d' % clocks)
    need(zlib.crc32(prog) == struct.unpack('>I', p[76:80])[0], 'program CRC')
    need(zlib.crc32(desc) == struct.unpack('>I', p[80:84])[0], 'description CRC')
    need(zlib.crc32(p[:84] + bytes(4) + p[88:]) == struct.unpack('>I', p[84:88])[0], 'package CRC')
    need(hashlib.sha256(p[:84] + bytes(36) + p[120:] + prog).digest() == p[88:120], 'content ID')
    need(desc[:4] == b'MDM1' and desc[4] == 1, 'description magic')
    need(dsize == 128 + 8 * ((dsize - 128) // 8) and dsize <= 128 + 8 * 32, 'description size')
    need(not desc[7] & 0x88, 'link mask')
    last = -1
    for i in range(imports):
        w, kind, sym = struct.unpack('>HBB', p[itab + 4 * i:itab + 4 * i + 4])
        need(w > last and w < words, 'import order or range')
        need(IMPORT_KIND.get(sym) == kind, 'import kind')
        last = w
    for i in range(desc[5]):
        r = desc[64 + 8 * i:72 + 8 * i]
        need(r[5] < r[6] <= 127 and r[5] <= r[4] <= r[6], 'parameter %d range' % i)
        need(r[7] in VALID_STYLE, 'parameter %d style' % i)
    spr = p[doff + dsize + (-dsize % 4):]
    need(len(spr) == 128, 'sprite size')
    return e

def _msg(cmd, txn, slot, seq, body):
    packed = pack7(body)
    mid = bytes([txn >> 7, txn & 0x7f, slot, seq, 0]) + packed
    ck = sum(mid) & 0x3fff; n = len(packed) + 9
    return HEAD + bytes([cmd]) + mid + bytes([ck >> 7, ck & 0x7f, n >> 7, n & 0x7f]) + b'\xf7'

def mds_to_syx(pkg, slot=0, txn=1):
    if not 0 <= slot <= 15:
        raise ValueError('slot must be 0..15')
    count = (len(pkg) + 419) // 420
    head = struct.pack('>IBB', len(pkg), count, 0) + pkg[84:88] + pkg[88:120]
    out = _msg(1, txn, slot, 0x7f, head)
    for i in range(count):
        out += _msg(2, txn, slot, i, pkg[420 * i:420 * (i + 1)])
    return out + _msg(0x7b, txn, slot, count, b'')

def syx_to_mds(data):
    pkg = bytearray(); txn = slot = None; seq = 0; hdr = None; ended = False
    i = 0
    while i < len(data):
        e = data.index(0xf7, i); m = data[i:e + 1]; i = e + 1
        if m[:8] != HEAD:
            raise ValueError('not an MDS message')
        mid = m[9:-5]
        if sum(mid) & 0x3fff != m[-5] << 7 | m[-4] or m[-3] << 7 | m[-2] != len(mid) - 5 + 9:
            raise ValueError('message checksum or length')
        t = m[9] << 7 | m[10]
        if txn is None:
            txn, slot = t, m[11]
        if (t, m[11]) != (txn, slot):
            raise ValueError('transaction changed')
        body = unpack7(m[14:-5])
        if m[8] == 1:
            hdr = struct.unpack('>IBBI32s', body)
        elif m[8] == 2:
            if m[12] != seq:
                raise ValueError('packet order')
            seq += 1; pkg += body
        elif m[8] == 0x7b:
            ended = True
    if not hdr or not ended or hdr[0] != len(pkg) or hdr[1] != seq:
        raise ValueError('incomplete transfer')
    return bytes(pkg), slot, txn
