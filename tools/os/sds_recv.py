"""Receive MIDI Sample Dumps (SDS) from the Machinedrum and save each one as .syx + .wav. Read-only for the machine:
it only sends SDS handshakes (ACK) and, with --request, SDS dump requests; it never writes samples.

    sds_recv.py <outdir> [--in 0] [--out 1] [--request 0-20] [--seconds 600] [--idle 8] [--channel 0]

Without --request, press SEND on the machine (Sample Manager > INTERNAL) while this runs.
Each header and data packet is answered with ACK so a closed-loop sender runs at full speed.
"""
import os as _os, sys as _sys
_TOOLS = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_sys.path[:0] = [_TOOLS] + [_os.path.join(_TOOLS, _d) for _d in ('sets', 'medir', 'os')]
import argparse, ctypes, os, time, wave, struct
import mdlink, sds


def send(m, h, msg):
    mdlink.send_messages(m, h, [msg], gap=0)


def parse_range(s):
    if s is None:
        return []
    a, _, b = s.partition('-')
    return list(range(int(a), int(b or a) + 1))


def save(outdir, raw, n):
    if raw[3:4] != b'\x01':
        p = os.path.join(outdir, 'noheader_%d.syx' % int(time.time()))
        open(p, 'wb').write(raw)
        print('  no header: %d msgs, %d bytes kept in %s; first %s' % (n, len(raw), p, raw[:12].hex()), flush=True)
        return
    info, v = sds.parse(raw)
    base = os.path.join(outdir, 'slot%02d' % info['slot'])
    open(base + '.syx', 'wb').write(raw)
    with wave.open(base + '.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(info['rate'])
        w.writeframes(b''.join(struct.pack('<h', max(-32768, min(32767, x << (16 - info['bits'])))) for x in v))
    print('  saved slot %d: %d frames, %d bits, %d Hz, %d bad packets, %d msgs' %
          (info['slot'], len(v), info['bits'], info['rate'], info['bad_packets'], n), flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('outdir'); a.add_argument('--in', dest='inp', type=int, default=0); a.add_argument('--out', type=int, default=1)
    a.add_argument('--request'); a.add_argument('--seconds', type=float, default=600); a.add_argument('--idle', type=float, default=8)
    a.add_argument('--channel', type=int, default=0)
    A = a.parse_args(); os.makedirs(A.outdir, exist_ok=True)
    m = mdlink._mm()
    out = ctypes.c_void_p(); mdlink._ok(m.midiOutOpen(ctypes.byref(out), A.out, 0, 0, 0), 'open output')
    inp = mdlink.Input(m, A.inp)
    queue = parse_range(A.request)
    buf = bytearray(); cur = bytearray(); ncur = 0; got = 0
    end = time.time() + A.seconds; last = time.time(); asked = None
    rawlog = open(os.path.join(A.outdir, 'raw_%d.bin' % int(time.time())), 'wb')   # every byte received, untouched
    try:
        if queue:
            asked = queue.pop(0); send(m, out, bytes([0xF0, 0x7E, A.channel, 0x03, asked & 127, asked >> 7, 0xF7])); last = time.time()
            print('requested slot', asked, flush=True)
        while time.time() < end:
            inp.poll()
            if len(inp.out):
                rawlog.write(inp.out); rawlog.flush()
                buf += inp.out; inp.out.clear(); last = time.time()
            while True:
                s = buf.find(b'\xF0')
                if s < 0:
                    buf.clear(); break
                e = buf.find(b'\xF7', s)
                if e < 0:
                    del buf[:s]; break
                msg = bytes(buf[s:e + 1]); del buf[:e + 1]
                if msg[1:2] == b'\x7E' and len(msg) > 4 and msg[3] in (1, 2):
                    ch = msg[2]
                    if msg[3] == 1:
                        if cur:
                            save(A.outdir, bytes(cur), ncur); got += 1
                        cur = bytearray(msg); ncur = 1
                        print('header slot %d' % (msg[4] | msg[5] << 7), flush=True)
                        send(m, out, bytes([0xF0, 0x7E, ch, 0x7F, 0, 0xF7]))
                    else:
                        if not cur:
                            print('data packet %d before any header' % msg[4], flush=True)
                        cur += msg; ncur += 1
                        send(m, out, bytes([0xF0, 0x7E, ch, 0x7F, msg[4], 0xF7]))
                elif msg[1:2] == b'\x7E':
                    print('SDS msg', msg[:8].hex(), flush=True)
                else:
                    print('other msg', msg[:10].hex(), len(msg), flush=True)
            if time.time() - last > A.idle:
                if cur:
                    save(A.outdir, bytes(cur), ncur); got += 1; cur = bytearray(); ncur = 0
                if queue:
                    asked = queue.pop(0); send(m, out, bytes([0xF0, 0x7E, A.channel, 0x03, asked & 127, asked >> 7, 0xF7]))
                    print('requested slot', asked, flush=True); last = time.time()
                elif got or A.request:
                    break
            time.sleep(0.002)
        if cur:
            save(A.outdir, bytes(cur), ncur); got += 1
    finally:
        rawlog.close(); inp.close(); m.midiOutClose(out)
    print('done: %d samples saved in %s' % (got, A.outdir))


if __name__ == '__main__':
    main()
