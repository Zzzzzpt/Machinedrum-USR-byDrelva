"""Talk to a Machinedrum over Windows MIDI (winmm via ctypes, no dependencies).

  python mdlink.py ports
  python mdlink.py request kit 63 --in N --out N --save kit64.syx
  python mdlink.py request pattern 127 --in N --out N --save h16.syx
  python mdlink.py capture --in N --seconds 60 --save dump.syx     (use the machine's SYSEX SEND)
  python mdlink.py send file.syx --out N --confirm                 (writes to the machine)

`request` only asks the machine to transmit. `send` needs --confirm and refuses OS images.
"""
import argparse, ctypes, os, sys, time
from ctypes import wintypes as w

HEADER = bytes.fromhex('f000203c0200')
REQUEST = {'global': 0x51, 'kit': 0x53, 'pattern': 0x68, 'song': 0x6a}
LIMIT = {'global': 7, 'kit': 63, 'pattern': 127, 'song': 31}
BLOCKED = {0x7e: 'OS data', 0x7f: 'OS commit'}

class MIDIHDR(ctypes.Structure):
    pass
MIDIHDR._fields_ = [('lpData', ctypes.c_void_p), ('dwBufferLength', w.DWORD), ('dwBytesRecorded', w.DWORD),
                    ('dwUser', ctypes.c_size_t), ('dwFlags', w.DWORD), ('lpNext', ctypes.POINTER(MIDIHDR)),
                    ('reserved', ctypes.c_size_t), ('dwOffset', w.DWORD), ('dwReserved', ctypes.c_size_t * 8)]

class INCAPS(ctypes.Structure):
    _fields_ = [('wMid', w.WORD), ('wPid', w.WORD), ('ver', w.DWORD), ('name', w.WCHAR * 32), ('support', w.DWORD)]

class OUTCAPS(ctypes.Structure):
    _fields_ = [('wMid', w.WORD), ('wPid', w.WORD), ('ver', w.DWORD), ('name', w.WCHAR * 32), ('tech', w.WORD),
                ('voices', w.WORD), ('notes', w.WORD), ('mask', w.WORD), ('support', w.DWORD)]

MHDR_DONE = 1
HDRSIZE = ctypes.sizeof(MIDIHDR)

def _mm():
    m = ctypes.WinDLL('winmm')
    for fn in ('midiInOpen', 'midiOutOpen'):
        getattr(m, fn).argtypes = [ctypes.POINTER(ctypes.c_void_p), w.UINT, ctypes.c_size_t, ctypes.c_size_t, w.DWORD]
    for fn in ('midiInClose', 'midiInStart', 'midiInStop', 'midiInReset', 'midiOutClose', 'midiOutReset'):
        getattr(m, fn).argtypes = [ctypes.c_void_p]
    for fn in ('midiInPrepareHeader', 'midiInUnprepareHeader', 'midiInAddBuffer', 'midiOutPrepareHeader',
               'midiOutUnprepareHeader', 'midiOutLongMsg'):
        getattr(m, fn).argtypes = [ctypes.c_void_p, ctypes.POINTER(MIDIHDR), w.UINT]
    return m

def _ok(code, what):
    if code:
        raise RuntimeError('%s failed, MMRESULT %d' % (what, code))

def ports():
    m = _mm()
    ins, outs = [], []
    for i in range(m.midiInGetNumDevs()):
        c = INCAPS(); _ok(m.midiInGetDevCapsW(ctypes.c_size_t(i), ctypes.byref(c), ctypes.sizeof(c)), 'caps'); ins.append(c.name)
    for i in range(m.midiOutGetNumDevs()):
        c = OUTCAPS(); _ok(m.midiOutGetDevCapsW(ctypes.c_size_t(i), ctypes.byref(c), ctypes.sizeof(c)), 'caps'); outs.append(c.name)
    return ins, outs

def split(data):
    """Split bytes into complete SysEx messages; raises on anything else."""
    out, i = [], 0
    while i < len(data):
        if data[i] != 0xf0:
            raise ValueError('expected F0 at offset %d' % i)
        e = data.find(b'\xf7', i)
        if e < 0:
            raise ValueError('unterminated SysEx at offset %d' % i)
        out.append(data[i:e + 1]); i = e + 1
    return out

def check_sendable(msgs):
    for k, s in enumerate(msgs):
        if s[:6] != HEADER:
            raise ValueError('message %d is not addressed to a Machinedrum' % k)
        if len(s) > 6 and s[6] in BLOCKED:
            raise ValueError('refused: this file contains %s. OS upgrades go through the boot menu, not this tool.' % BLOCKED[s[6]])

def request_bytes(kind, number):
    if not 0 <= number <= LIMIT[kind]:
        raise ValueError('%s number must be 0..%d' % (kind, LIMIT[kind]))
    return HEADER + bytes([REQUEST[kind], number, 0xf7])

def send_messages(m, handle, msgs, gap=0.02):
    for s in msgs:
        buf = ctypes.create_string_buffer(bytes(s), len(s))
        h = MIDIHDR(); h.lpData = ctypes.cast(buf, ctypes.c_void_p); h.dwBufferLength = len(s)
        _ok(m.midiOutPrepareHeader(handle, ctypes.byref(h), HDRSIZE), 'prepare')
        _ok(m.midiOutLongMsg(handle, ctypes.byref(h), HDRSIZE), 'send')
        t = time.time()
        while not h.dwFlags & MHDR_DONE:
            if time.time() - t > 20:
                raise RuntimeError('send timed out')
            time.sleep(0.002)
        _ok(m.midiOutUnprepareHeader(handle, ctypes.byref(h), HDRSIZE), 'unprepare')
        time.sleep(gap)

class Input:
    def __init__(self, m, index, count=16, size=65536):
        self.m = m; self.handle = ctypes.c_void_p(); self.out = bytearray()
        _ok(m.midiInOpen(ctypes.byref(self.handle), index, 0, 0, 0), 'open input')
        self.bufs = [ctypes.create_string_buffer(size) for _ in range(count)]
        self.hdrs = [MIDIHDR() for _ in range(count)]
        for h, b in zip(self.hdrs, self.bufs):
            h.lpData = ctypes.cast(b, ctypes.c_void_p); h.dwBufferLength = size
            _ok(m.midiInPrepareHeader(self.handle, ctypes.byref(h), HDRSIZE), 'prepare')
            _ok(m.midiInAddBuffer(self.handle, ctypes.byref(h), HDRSIZE), 'add')
        _ok(m.midiInStart(self.handle), 'start')

    def poll(self):
        for h, b in zip(self.hdrs, self.bufs):
            if h.dwFlags & MHDR_DONE:
                self.out += b.raw[:h.dwBytesRecorded]
                h.dwBytesRecorded = 0; h.dwFlags &= ~MHDR_DONE
                _ok(self.m.midiInAddBuffer(self.handle, ctypes.byref(h), HDRSIZE), 'add')

    def close(self):
        self.m.midiInStop(self.handle); self.m.midiInReset(self.handle)
        for h in self.hdrs:
            self.m.midiInUnprepareHeader(self.handle, ctypes.byref(h), HDRSIZE)
        self.m.midiInClose(self.handle)

def receive(inp, seconds, idle=None):
    end = time.time() + seconds; last = None; size = 0
    while time.time() < end:
        inp.poll()
        if len(inp.out) != size:
            size = len(inp.out); last = time.time()
        if idle and last and time.time() - last > idle and inp.out.endswith(b'\xf7'):
            break
        time.sleep(0.005)
    return bytes(inp.out)

def main():
    a = argparse.ArgumentParser()
    a.add_argument('cmd', choices=['ports', 'request', 'capture', 'send'])
    a.add_argument('args', nargs='*')
    a.add_argument('--in', dest='inp', type=int); a.add_argument('--out', type=int)
    a.add_argument('--save'); a.add_argument('--seconds', type=float, default=60)
    a.add_argument('--confirm', action='store_true')
    o = a.parse_args()
    if o.cmd == 'ports':
        ins, outs = ports()
        print('MIDI IN :', *['\n  %d %s' % x for x in enumerate(ins)])
        print('MIDI OUT:', *['\n  %d %s' % x for x in enumerate(outs)])
        return
    m = _mm()
    if o.cmd == 'send':
        msgs = split(open(o.args[0], 'rb').read())
        check_sendable(msgs)
        if not o.confirm:
            sys.exit('%d messages are valid. Nothing sent: add --confirm to write to the machine.' % len(msgs))
        h = ctypes.c_void_p(); _ok(m.midiOutOpen(ctypes.byref(h), o.out, 0, 0, 0), 'open output')
        try:
            send_messages(m, h, msgs)
        finally:
            m.midiOutReset(h); m.midiOutClose(h)
        print('sent', len(msgs), 'messages')
        return
    inp = Input(m, o.inp)
    try:
        if o.cmd == 'request':
            h = ctypes.c_void_p(); _ok(m.midiOutOpen(ctypes.byref(h), o.out, 0, 0, 0), 'open output')
            try:
                send_messages(m, h, [request_bytes(o.args[0], int(o.args[1]))])
            finally:
                m.midiOutClose(h)
            data = receive(inp, min(o.seconds, 10), idle=0.8)
        else:
            data = receive(inp, o.seconds)
    finally:
        inp.close()
    if not data:
        sys.exit('nothing received: check cables, ports and the MIDI settings on the machine')
    print('received', len(data), 'bytes; first', data[:12].hex(' '))
    if o.save:
        open(o.save, 'wb').write(data); print('saved', o.save)

if __name__ == '__main__':
    main()
