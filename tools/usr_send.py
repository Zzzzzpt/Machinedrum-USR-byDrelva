"""Install one USR machine .syx closed-loop (waits for the unit's ACK to every message):
    usr_send.py <file.syx> --in N --out N [--slot 1-16]
--slot sends the machine to another USR slot than the one the file was built for (MDS 1.0 and 1.1; the re-slotted
file is byte-identical to mds-tools' mds_to_syx.py for that slot, checked 2026-11-18).
Stops at the first NAK/CANCEL/timeout; a failed transfer never replaces an installed machine."""
import argparse, ctypes, os, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mdlink as l, mdspack as s
NAK = {1: 'malformed', 2: 'version', 3: 'command', 4: 'invalid slot', 5: 'too large', 6: 'corrupt', 7: 'incompatible', 9: 'receiver not ready',
       10: 'slot in use', 11: 'busy', 12: 'storage failure', 13: 'DSP activation failure', 14: 'transaction conflict', 15: 'internal fault',
       16: 'DSP program memory full', 17: 'library full', 18: 'cycle budget'}
a = argparse.ArgumentParser(); a.add_argument('file'); a.add_argument('--in', dest='inp', type=int, required=True); a.add_argument('--out', type=int, required=True)
a.add_argument('--slot', type=int, choices=range(1, 17), metavar='1-16')
a.add_argument('--mds11', action='store_true', help='treat the package as MDS 1.1 (now detected from its header; kept for old commands)')
o = a.parse_args(); raw = open(o.file, 'rb').read()
import subprocess
if sys.platform != 'win32':
    sys.exit('usr_send.py talks to MIDI through Windows (winmm): it runs on Windows only.')
if b'ableton live' in subprocess.run(['tasklist'], capture_output=True).stdout.lower():
    sys.exit('Ableton Live is running: close it before sending (nothing was sent).')
pkg, slot, txn = s.syx_to_mds(raw)
bad = s.validate_mds(pkg)
mds11 = o.mds11 or bytes(pkg[4:6]) == b'\x01\x01'          # MDS 1.1 (certified) packages are recognised by their header
if mds11: bad = [b for b in bad if b != 'version' and not b.startswith('declared clocks')]
if bad: sys.exit('invalid package: %s' % bad)
if o.slot and o.slot - 1 != slot:
    slot = o.slot - 1; raw = s.mds_to_syx(bytes(pkg), slot, txn)
msgs = l.split(raw); l.check_sendable(msgs); m = l._mm()
inp = l.Input(m, o.inp); h = ctypes.c_void_p(); l._ok(m.midiOutOpen(ctypes.byref(h), o.out, 0, 0, 0), 'open output')
try:
    for k, msg in enumerate(msgs):
        inp.out.clear(); l.send_messages(m, h, [msg]); end = time.time() + 6; reply = None
        while time.time() < end and reply is None:
            inp.poll()
            if inp.out.endswith(b'\xf7'):
                for r in l.split(bytes(inp.out)):
                    if r[:8] != s.HEAD: continue
                    if r[8] == 0x7c: end = time.time() + 6; inp.out.clear(); break      # WAIT
                    reply = (r[8], s.unpack7(r[14:-5]))
            time.sleep(0.005)
        if reply is None: sys.exit('message %d of %d: no reply from the unit; stopped' % (k + 1, len(msgs)))
        c, b = reply
        if c == 0x7e: sys.exit('message %d: NAK %s (reason %d, detail %d); stopped' % (k + 1, NAK.get(b[1], '?'), b[1], struct.unpack('>H', b[2:4])[0]))
        if c != 0x7f: sys.exit('message %d: unexpected reply %02x %s; stopped' % (k + 1, c, b.hex()))
        print('message %d/%d ACK status %d' % (k + 1, len(msgs), b[1]), ('generation %d id %s' % (struct.unpack('>I', b[2:6])[0], b[6:14].hex())) if b[1] else '')
    print('INSTALLED' if b[1] == 1 and b[6:14] == pkg[88:96] else 'finished without a committed ACK')
finally:
    m.midiOutReset(h); m.midiOutClose(h); inp.close()
