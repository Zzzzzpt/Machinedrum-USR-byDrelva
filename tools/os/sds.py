"""MIDI Sample Dump Standard: WAV <-> .syx files, and a closed-loop-aware message builder. Touches no MIDI port.

    sds.py wav2syx in.wav out.syx --slot N [--channel 0] [--name ABCD] [--bits 16]
    sds.py syx2wav in.syx out.wav
    sds.py test
Receiving needs a UW machine or OS X.20 (21 INTERNAL slots, also on non-UW units). The machine accepts mono only and
plays 12 bits (manual p.71); stereo input is mixed down here. Rates from 4 to 48 kHz are kept as they are.
Open-loop senders should pause at least 2 s after the header and 20 ms between packets.
"""
import os as _os, sys as _sys
_TOOLS = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))   # tools/ (this file is in a subfolder)
_sys.path[:0] = [_TOOLS] + [_os.path.join(_TOOLS, _d) for _d in ('sets', 'medir', 'os')]
import argparse, struct, sys, wave


def _n3(v):
    return bytes([v & 127, v >> 7 & 127, v >> 14 & 127])


def _r3(b):
    return b[0] | b[1] << 7 | b[2] << 14


def header(slot, rate, frames, bits=16, channel=0, loop=None):
    period = round(1e9 / rate)
    ls, le, lt = (loop[0], loop[1], 0) if loop else (0, 0, 127)
    return bytes([0xF0, 0x7E, channel, 0x01, slot & 127, slot >> 7 & 127, bits]) + _n3(period) + _n3(frames) + _n3(ls) + _n3(le) + bytes([lt, 0xF7])


def packets(samples, bits=16, channel=0):
    """samples: signed ints at `bits` bits. Left-justified offset binary, 7 bits per byte, 120 data bytes per packet."""
    nbytes = (bits + 6) // 7
    raw = bytearray()
    for s in samples:
        u = (s + (1 << bits - 1)) << (nbytes * 7 - bits)
        for k in range(nbytes - 1, -1, -1):
            raw.append(u >> (7 * k) & 127)
    per = 120 // nbytes * nbytes
    out = []
    for n, i in enumerate(range(0, len(raw), per)):
        chunk = bytes(raw[i:i + per]).ljust(120, b'\0')
        body = bytes([0x7E, channel, 0x02, n & 127]) + chunk
        c = 0
        for x in body:
            c ^= x
        out.append(b'\xF0' + body + bytes([c & 127, 0xF7]))
    return out


def name_msg(slot, name):
    return bytes.fromhex('f000203c020073') + bytes([slot & 63]) + name.ljust(4)[:4].encode('ascii') + b'\xF7'


def read_wav(path, bits):
    with wave.open(path) as w:
        ch, sw, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        d = w.readframes(n)
    if sw == 1:
        v = [(x - 128) << 16 for x in d]
    elif sw == 2:
        v = [x << 8 for x in struct.unpack('<%dh' % (len(d) // 2), d)]
    elif sw == 3:
        v = [int.from_bytes(d[i:i + 3], 'little', signed=True) for i in range(0, len(d), 3)]
    else:
        v = [x >> 8 for x in struct.unpack('<%di' % (len(d) // 4), d)]
    mono = [sum(v[i:i + ch]) // ch for i in range(0, len(v), ch)]
    return [max(-(1 << bits - 1), min((1 << bits - 1) - 1, x >> (24 - bits))) for x in mono], rate


def parse(raw):
    """Returns (info dict, samples). Verifies every packet checksum and sequence number."""
    info = None; out = []; bad = 0; seq = 0; i = 0
    while True:
        s = raw.find(b'\xF0', i)
        if s < 0:
            break
        e = raw.find(b'\xF7', s); m = raw[s:e + 1]; i = e + 1
        if m[1:2] != b'\x7E':
            continue
        if m[3] == 1:
            info = dict(slot=m[4] | m[5] << 7, bits=m[6], rate=round(1e9 / _r3(m[7:10])), frames=_r3(m[10:13]), loop=m[19])
        elif m[3] == 2:
            c = 0
            for x in m[1:-2]:
                c ^= x
            if c & 127 != m[-2] or m[4] != seq & 127:
                bad += 1
            seq += 1
            nb = (info['bits'] + 6) // 7; d = m[5:-2]
            for k in range(0, 120 // nb * nb, nb):
                u = 0
                for x in d[k:k + nb]:
                    u = u << 7 | x
                out.append((u >> (nb * 7 - info['bits'])) - (1 << info['bits'] - 1))
    return dict(info, bad_packets=bad), out[:info['frames']]


def build(samples, rate, slot, bits=16, channel=0, name=None):
    m = header(slot, rate, len(samples), bits, channel) + b''.join(packets(samples, bits, channel))
    return m + name_msg(slot, name) if name else m


def self_test():
    import math
    s = [int(30000 * math.sin(i / 7)) for i in range(1000)] + [-32768, 32767, 0]
    for bits, v in ((16, s), (12, [x >> 4 for x in s]), (8, [x >> 8 for x in s]), (24, [x << 8 for x in s])):
        info, back = parse(build(v, 44100, 3, bits))
        assert back == v and info['bad_packets'] == 0 and info['bits'] == bits and info['frames'] == len(v), bits
        assert all(b < 128 for msg in packets(v, bits) for b in msg[1:-1])
    # known encoding: full negative is all zero, 16-bit zero is 40 00 00
    p = packets([-32768, 0], 16)[0]
    assert p[5:8] == b'\0\0\0' and p[8:11] == b'\x40\0\0', p[5:11].hex()
    bad = bytearray(build(s, 44100, 3)); bad[60] ^= 1
    assert parse(bytes(bad))[0]['bad_packets'] == 1
    print('sds self test OK')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest='cmd', required=True)
    a = sp.add_parser('wav2syx'); a.add_argument('wav'); a.add_argument('syx'); a.add_argument('--slot', type=int, required=True)
    a.add_argument('--channel', type=int, default=0); a.add_argument('--name'); a.add_argument('--bits', type=int, default=16)
    a = sp.add_parser('syx2wav'); a.add_argument('syx'); a.add_argument('wav')
    sp.add_parser('test')
    A = ap.parse_args()
    if A.cmd == 'test':
        self_test()
    elif A.cmd == 'wav2syx':
        v, r = read_wav(A.wav, A.bits)
        if not 4000 <= r <= 48000:
            print('warning: %d Hz is outside 4-48 kHz' % r)
        open(A.syx, 'wb').write(build(v, r, A.slot, A.bits, A.channel, A.name))
        print('%d frames at %d Hz, %d bits, slot %d -> %s' % (len(v), r, A.bits, A.slot, A.syx))
    else:
        info, v = parse(open(A.syx, 'rb').read())
        print(info)
        with wave.open(A.wav, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(3); w.setframerate(info['rate'])
            w.writeframes(b''.join(struct.pack('<i', x << (24 - info['bits']))[:3] for x in v))
