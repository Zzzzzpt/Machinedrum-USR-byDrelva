"""Send .syx files one at a time, each followed by a read-back and a byte compare.

Stops at the first missing reply or mismatch. Lesson from 2026-11-07: after 16 back-to-back
sends the unit stopped taking SysEx input, so this paces and verifies every message.
usage: python mdsend_verified.py --out 1 --in 0 --gap 1.5 file1.syx file2.syx ...
Each file must hold one kit (0x52), pattern (0x67) or song (0x69) dump; the slot comes from its position byte.
"""
import argparse, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))

def run(args):
    return subprocess.run([sys.executable, os.path.join(HERE, 'mdlink.py')] + args, capture_output=True, text=True)

def main():
    a = argparse.ArgumentParser()
    a.add_argument('files', nargs='+'); a.add_argument('--out', type=int, required=True)
    a.add_argument('--in', dest='inp', type=int, required=True); a.add_argument('--gap', type=float, default=1.5)
    a.add_argument('--tmp', default=os.path.join(os.path.dirname(HERE), 'output', 'readback_tmp.syx'))
    o = a.parse_args()
    for i, f in enumerate(o.files):
        msg = open(f, 'rb').read()
        kind = {0x52: 'kit', 0x67: 'pattern', 0x69: 'song'}.get(msg[6])
        if kind is None or msg.count(b'\xf7') != 1:
            sys.exit('%s: not a single kit or pattern dump' % f)
        r = run(['send', f, '--out', str(o.out), '--confirm'])
        if r.returncode or 'sent 1' not in r.stdout:
            sys.exit('STOP at %s: send failed: %s' % (f, (r.stdout + r.stderr).strip()))
        time.sleep(o.gap)
        if os.path.exists(o.tmp):
            os.remove(o.tmp)
        r = run(['request', kind, str(msg[9]), '--in', str(o.inp), '--out', str(o.out), '--save', o.tmp])
        if r.returncode or not os.path.exists(o.tmp):
            sys.exit('STOP at %s: no read-back (%d of %d verified)' % (f, i, len(o.files)))
        if open(o.tmp, 'rb').read() != msg:
            sys.exit('STOP at %s: read-back differs (%d of %d verified)' % (f, i, len(o.files)))
        print('ok %3d/%d %s' % (i + 1, len(o.files), os.path.basename(f)), flush=True)
        time.sleep(o.gap)
    print('all %d verified' % len(o.files))

if __name__ == '__main__':
    main()
