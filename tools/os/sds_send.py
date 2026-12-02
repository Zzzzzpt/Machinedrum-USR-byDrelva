"""Send one SDS sample .syx (from sds.py wav2syx, or a backup from sds_recv.py) to the Machinedrum. WRITES a sample slot.

    sds_send.py <file.syx> [--in 0] [--out 1] --confirm

On the machine first: Sample Manager > INTERNAL, select the slot, arm RECV.
Closed loop: after the header and after each packet it waits for the machine's ACK (resends on NAK, pauses on WAIT);
if the machine never answers it falls back to open loop (2 s after the header, 25 ms between packets).
Refuses to run while Ableton Live is open.
"""
import os as _os, sys as _sys
_TOOLS = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_sys.path[:0] = [_TOOLS] + [_os.path.join(_TOOLS, _d) for _d in ('sets', 'medir', 'os')]
import argparse, ctypes, subprocess, time
import mdlink, sds

ACK, NAK, CANCEL, WAIT = 0x7F, 0x7E, 0x7D, 0x7C


def ableton_running():
    try:
        out = subprocess.run(['tasklist'], capture_output=True).stdout.decode('latin-1').lower()
    except Exception:
        return False
    return 'ableton live' in out


class SendError(Exception):
    pass


def reply(inp, timeout, log=print):
    """Next SDS handshake (kind, packet) or None."""
    end = time.time() + timeout
    while time.time() < end:
        inp.poll()
        d = inp.out; i = d.find(b'\xF0\x7E')
        if i >= 0:
            e = d.find(b'\xF7', i)
            if e >= 0:
                msg = bytes(d[i:e + 1]); del d[:e + 1]
                if len(msg) != 6 or msg[3] != ACK:
                    log('    machine: ' + msg.hex())
                if len(msg) == 6 and msg[3] in (ACK, NAK, CANCEL, WAIT):
                    return msg[3], msg[4]
                continue
        time.sleep(0.001)
    return None


def send(raw, inp_index=0, out_index=1, log=print, progress=None, stop=None):
    """Send one SDS dump (bytes). progress(done, total) per packet; stop() returning True aborts.
    Returns dict(closed, acks, naks, seconds). Raises SendError. Used by main()."""
    msgs = mdlink.split(raw)
    info, v = sds.parse(raw)
    if info['bad_packets'] or msgs[0][3] != 1:
        raise SendError('not a clean SDS dump: %s' % info)
    if ableton_running():
        raise SendError('Ableton Live is running: close it first')
    extra = [x for x in msgs[1:] if x[3] != 2]
    m = mdlink._mm()
    out = ctypes.c_void_p(); mdlink._ok(m.midiOutOpen(ctypes.byref(out), out_index, 0, 0, 0), 'open output')
    try:
        inp = mdlink.Input(m, inp_index)
    except Exception:
        m.midiOutClose(out); raise
    closed = True; acks = naks = 0; t0 = time.time()
    try:
        mdlink.send_messages(m, out, [msgs[0]], gap=0)
        r = reply(inp, 2.0, log)
        while r and r[0] == WAIT:                      # the machine asks for time before it accepts or refuses
            r = reply(inp, 10.0, log)
        if r is None:
            closed = False; log('no answer to the header: open loop')
        elif r[0] == CANCEL:
            raise SendError('machine cancelled at the header (slot not armed, or no space?)')
        data = [x for x in msgs[1:] if x[3] == 2]
        k = 0; tries = 0
        while k < len(data):
            if stop and stop():
                raise SendError('stopped by the user at packet %d of %d' % (k, len(data)))
            mdlink.send_messages(m, out, [data[k]], gap=0)
            if not closed:
                time.sleep(0.025); k += 1
            else:
                r = reply(inp, 0.5, log)
                while r and r[0] == WAIT:
                    r = reply(inp, 10.0, log)
                if r is None:
                    closed = False; log('no answer at packet %d: open loop from here' % k); k += 1
                elif r[0] == ACK:
                    acks += 1; k += 1; tries = 0
                elif r[0] == NAK:
                    naks += 1; tries += 1
                    if tries > 5:
                        raise SendError('5 NAKs on packet %d: stopped' % k)
                elif r[0] == CANCEL:
                    raise SendError('machine cancelled at packet %d of %d (memory full?)' % (k, len(data)))
            if progress:
                progress(k, len(data))
        if extra:
            mdlink.send_messages(m, out, extra, gap=0.05)
    finally:
        inp.close(); m.midiOutClose(out)
    return dict(closed=closed, acks=acks, naks=naks, seconds=time.time() - t0)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('syx'); a.add_argument('--in', dest='inp', type=int, default=0); a.add_argument('--out', type=int, default=1)
    a.add_argument('--confirm', action='store_true')
    A = a.parse_args()
    raw = open(A.syx, 'rb').read()
    info, v = sds.parse(raw)
    print('%s: slot %d, %d frames, %d bits, %d Hz, %d packets' % (A.syx, info['slot'], info['frames'], info['bits'], info['rate'], len(mdlink.split(raw)) - 1))
    if not A.confirm:
        raise SystemExit('dry run; add --confirm to send')
    try:
        r = send(raw, A.inp, A.out, log=lambda s: print(s, flush=True),
                 progress=lambda k, n: k % 100 == 0 and print('  %d/%d' % (k, n), flush=True))
    except SendError as e:
        raise SystemExit(str(e))
    print('sent in %.1f s: %s, %d ACK, %d NAK' % (r['seconds'], 'closed loop' if r['closed'] else 'open loop', r['acks'], r['naks']))


if __name__ == '__main__':
    main()
