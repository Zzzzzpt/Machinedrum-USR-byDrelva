"""SMPL names + SPEED table of SMP-PL and SMP-G2 when the samples on your unit change (2026-11-25,
so PTCH 64 is the original pitch). By hand:

  python tools/smp_rebuild.py show                                   current NAMES / SPEED of gen/gen_smp.py (JSON)
  python tools/smp_rebuild.py write --names K1,R1,... --speed 1,2,... --tag BANK
                                     backup gen_smp.py to gen/history/, rewrite its NAMES and SPEED lines
  python tools/smp_rebuild.py build --tag BANK [--full]
                                     gen_smp.py -> SMP-PL with icon; build_g2.py; both to ../usr_sent/. Fast (seconds): the
                                     certified reference's stamp is kept (see below). --full, or no valid reference: certifier
                                     (about 22 min), and the result becomes the new reference.
  python tools/smp_rebuild.py send --tag BANK --in N --out N         usr_send.py of both packages (Ableton must be closed)
  python tools/smp_rebuild.py docs --tag BANK                        SMPL list in the 4 manuals + usr/README.md

The machine versions stay (PL 1.5 since 2026-11-29, G2 0.63): only the labels and the SPEED masks change. The last line printed is JSON.
Fast stamp (2026-11-25: quicker rebuilds): from PL 1.4 / G2 0.63 the SPEED code has no branch, so
every NAMES/SPEED set runs the same instructions and the measured cycles are the same. The new package is accepted only if it
differs from the certified reference (*_ref_cert.mds) in nothing but the two mask words (SPDW1+1, SPDW2+1) and the
value-text letters; then it takes the reference's cycle stamp and is resealed (CRCs + content ID). Anything else -> full."""
import argparse, datetime, json, os, re, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
GEN = os.path.join(ROOT, 'gen', 'gen_smp.py'); HIST = os.path.join(ROOT, 'gen', 'history')
PL = os.path.join(ROOT, 'usr', 'Synths', 'SMP-PL_Sample_Player', 'smp_gr')
G2 = os.path.join(ROOT, 'usr', 'third_party', 'SMP-G2_mod')
PL_REF, G2_REF = PL + '_v16_ref_cert.mds', os.path.join(G2, 'SMP-G2_mod_v063_ref_cert.mds')
NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)   # no black console window for the certifier
SENT = os.path.join(ROOT, 'output')
DOCS = [os.path.join(ROOT, 'docs', f) for f in ('manual_usr_drelva.html', 'manual_usr_drelva_en.html', 'manual_pt.html', 'manual_en.html')] \
    + [os.path.join(ROOT, 'usr', 'README.md')]
LIST = re.compile(r'\b\d\d[A-Z0-9]{1,2}(?:, \d\d[A-Z0-9]{1,2}){20}\b')   # 21 names, "01AB, 02CD, ..."


def out(d):
    print(json.dumps(d, ensure_ascii=False)); sys.exit(0 if d.get('ok') else 1)


def tables():
    src = open(GEN, encoding='utf-8').read()
    n = json.loads(re.search(r"^NAMES = (\[[^\]]*\])", src, re.M).group(1).replace("'", '"'))
    s = json.loads(re.search(r"^SPEED = (\[[^\]]*\])", src, re.M).group(1))
    return src, n, s


def safe(t):
    return re.sub(r'[^A-Za-z0-9_-]', '_', t or 'bank').strip('_') or 'bank'


def files(tag):
    return (os.path.join(SENT, 'SMP-PL_v16_%s.syx' % safe(tag)),
            os.path.join(SENT, 'SMP-G2_v063_%s.syx' % safe(tag)))


def check(names, speed):
    bad = []
    if len(names) != 21 or len(speed) != 21: bad.append('need 21 names and 21 speeds')
    for i, n in enumerate(names):
        if not (1 <= len(n) <= 2 and n.isalnum() and n.upper() == n): bad.append('%02d: "%s" (1-2 capitals/digits)' % (i + 1, n))
    for i, k in enumerate(speed):
        if k not in (0, 1, 2, 3): bad.append('%02d: speed %s' % (i + 1, k))
    return bad


def run(cmd, cwd=ROOT):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=NOWIN)
    return r.returncode, (r.stdout + r.stderr).strip()


def cmd_write(a):
    names = [x.strip().upper() for x in a.names.split(',')]; speed = [int(x) for x in a.speed.split(',')]
    bad = check(names, speed)
    if bad: out({'ok': False, 'error': '; '.join(bad)})
    src, n0, s0 = tables()
    if names == n0 and speed == s0: out({'ok': True, 'changed': False})
    os.makedirs(HIST, exist_ok=True)
    bk = os.path.join(HIST, 'gen_smp_%s_antes_%s.py' % (datetime.datetime.now().strftime('%Y-%m-%d_%H%M%S'), safe(a.tag)))
    shutil.copy2(GEN, bk)
    src = re.sub(r"(?m)^NAMES = \[[^\]]*\]", 'NAMES = %s' % repr(names), src, count=1)
    src = re.sub(r"(?m)^SPEED = \[[^\]]*\]", 'SPEED = %s' % repr(speed), src, count=1)
    open(GEN, 'w', encoding='utf-8', newline='\n').write(src)
    out({'ok': True, 'changed': True, 'backup': os.path.relpath(bk, ROOT)})


def restamp(new, ref, mask_words):
    """new with ref's cycle stamp, or (None, why). Allowed differences: the SPEED mask words and the value-text letters."""
    import struct, zlib, mdspack as s
    n, r = bytearray(new), bytes(ref)
    if len(n) != len(r): return None, 'size differs from the reference'
    def problems(x):   # MDS 1.1 (certified) packages: version 1.1 and the 3-count stamp are expected, as in usr_send.py
        b = s.validate_mds(x)
        return [e for e in b if e != 'version' and not e.startswith('declared clocks')] if bytes(x[4:6]) == b'' else b
    if problems(r): return None, 'reference invalid: %s' % problems(r)
    for lo, hi in ((0, 4), (6, 70), (120, 128)):
        if n[lo:hi] != r[lo:hi]: return None, 'header bytes %d-%d differ' % (lo, hi)
    off, ln = struct.unpack('>II', r[32:40]); dsize = struct.unpack('>H', r[52:54])[0]; doff = struct.unpack('>I', r[56:60])[0]
    for i in range(ln // 3):
        if n[off + 3 * i:off + 3 * i + 3] != r[off + 3 * i:off + 3 * i + 3] and i not in mask_words:
            return None, 'program word %d differs (not a SPEED mask)' % i
    if n[off + ln:doff] != r[off + ln:doff] or n[doff + dsize:] != r[doff + dsize:]:
        return None, 'relocations, imports or icon differ'
    d0, d1 = r[doff:doff + dsize], bytes(n[doff:doff + dsize])
    for j in range(dsize):
        k = j - 128
        if d0[j] != d1[j] and not (k >= 0 and k % 8 >= 4):
            return None, 'description byte %d differs (not a value text)' % j
    n[4:6] = r[4:6]; n[70:76] = r[70:76]
    struct.pack_into('>I', n, 76, zlib.crc32(bytes(n[off:off + ln]))); struct.pack_into('>I', n, 80, zlib.crc32(d1))
    n = s.seal(bytes(n)); bad = problems(n)
    return (n, '') if not bad else (None, 'resealed package invalid: %s' % bad)


def cmd_build(a):
    import struct
    _, names, speed = tables(); bad = check(names, speed)
    if bad: out({'ok': False, 'error': '; '.join(bad)})
    c, log = run([sys.executable, GEN])
    if c: out({'ok': False, 'step': 'gen_smp', 'error': log[-600:]})
    sys.path[:0] = [HERE]
    import mdspack as s, usr_sim, usr_icons as I
    rows = I.icon('SMP', 'PL', ['SAMPLE', 'PLAYER'])
    d, w, L, rel, imp = usr_sim.load(PL + '.asm56k', PL + '.json')
    prog = b''.join(x.to_bytes(3, 'big') for x in w); pr = d['program']
    pkg = s.build_mds(d, prog, (L['INIT'], L['TRIG'], L['RENDER']), rel, imp, 3951, I.sprite(rows),
                      pr.get('x_workset_words', 0), pr.get('y_workset_words', 0))
    bad = s.validate_mds(pkg)
    if bad: out({'ok': False, 'step': 'SMP-PL package', 'error': str(bad)})
    raw, cert = PL + '_icon.mds', PL + '_icon_cert.mds'; open(raw, 'wb').write(pkg)
    pl_syx, g2_syx = files(a.tag); t0 = time.time(); how = {}
    # SMP-PL: fast restamp from the reference, else the certifier (and the result becomes the reference)
    pl_new = None
    if not a.full and os.path.exists(PL_REF):
        pl_new, why = restamp(pkg, open(PL_REF, 'rb').read(), {L['SPDW1'] + 1, L['SPDW2'] + 1})
        how['pl'] = 'fast' if pl_new else 'full (%s)' % why
    if pl_new:
        open(cert, 'wb').write(pl_new)
    else:
        how.setdefault('pl', 'full')
        os.makedirs(I.REP, exist_ok=True); rj = os.path.join(I.REP, 'SMP-PL_v16_%s.json' % safe(a.tag))
        if os.path.exists(cert): os.remove(cert)
        r = subprocess.run([I.CERT, '--stamp', cert, '--json', rj, raw], capture_output=True, text=True, creationflags=NOWIN)
        open(rj[:-5] + '.txt', 'w', encoding='utf-8').write(r.stdout + r.stderr)
        rep = json.load(open(rj, encoding='utf-8')) if os.path.exists(rj) else {}
        if not (rep.get('certified') and os.path.exists(cert)):
            out({'ok': False, 'step': 'SMP-PL certify', 'error': str(rep.get('error') or (r.stdout + r.stderr)[-600:])})
        shutil.copy2(cert, PL_REF)
    c, log = run([sys.executable, os.path.join(I.MDS, 'tools', 'mds_to_syx.py'), cert, '--slot', '5', '-o', pl_syx])
    if c: out({'ok': False, 'step': 'SMP-PL syx', 'error': log[-600:]})
    # SMP-G2: the same
    g2_mds, g2_out = os.path.join(G2, 'SMP-G2_mod.mds'), os.path.join(G2, 'SMP-G2_mod.syx')
    g2_new = None
    if not a.full and os.path.exists(G2_REF):
        c, log = run([sys.executable, os.path.join(G2, 'build_g2.py'), '--slot', '10'], cwd=G2)
        if c: out({'ok': False, 'step': 'SMP-G2', 'error': log[-600:]})
        gl = json.load(open(os.path.join(G2, 'SMP-G2_mod.sym.json')))
        g2_new, why = restamp(open(g2_mds, 'rb').read(), open(G2_REF, 'rb').read(), {gl['SPDW1'] + 1, gl['SPDW2'] + 1})
        how['g2'] = 'fast' if g2_new else 'full (%s)' % why
    if g2_new:
        open(g2_mds, 'wb').write(g2_new)
        c, log = run([sys.executable, os.path.join(I.MDS, 'tools', 'mds_to_syx.py'), g2_mds, '--slot', '10', '-o', g2_out])
        if c: out({'ok': False, 'step': 'SMP-G2 syx', 'error': log[-600:]})
    else:
        how.setdefault('g2', 'full')
        c, log = run([sys.executable, os.path.join(G2, 'build_g2.py'), '--certify', '--slot', '10'], cwd=G2)
        if c: out({'ok': False, 'step': 'SMP-G2', 'error': log[-600:]})
        if not json.load(open(os.path.join(G2, 'SMP-G2_mod_cert.json'), encoding='utf-8')).get('certified', True):
            out({'ok': False, 'step': 'SMP-G2 certify', 'error': 'not certified'})
        shutil.copy2(g2_mds, G2_REF)
    shutil.copy2(g2_out, g2_syx)
    cyc = lambda f: struct.unpack('>H', s.syx_to_mds(open(f, 'rb').read())[0][70:72])[0]
    out({'ok': True, 'pl': os.path.basename(pl_syx), 'g2': os.path.basename(g2_syx), 'pl_mk2': cyc(pl_syx), 'g2_mk2': cyc(g2_syx),
         'g2_certified': True, 'how': how, 'seconds': round(time.time() - t0), 'words': len(w)})


def cmd_send(a):
    done = []
    for f, slot in zip(files(a.tag), (5, 10)):
        if not os.path.exists(f): out({'ok': False, 'error': 'missing %s (build first)' % os.path.basename(f), 'sent': done})
        if done:
            time.sleep(5)       # the unit is still storing the previous machine; message 1 of the next one gets no reply
        cmd = [sys.executable, os.path.join(HERE, 'usr_send.py'), f, '--in', str(a.inp), '--out', str(a.outp), '--slot', str(slot)]
        c, log = run(cmd)
        if c and 'message 1 of' in log and 'no reply' in log:
            time.sleep(10); c, log = run(cmd)     # a send that fails at message 1 left the installed machine untouched
        if c: out({'ok': False, 'step': 'U%02d' % slot, 'error': log[-600:], 'sent': done})
        done.append('U%02d' % slot)
    out({'ok': True, 'sent': done})


def cmd_docs(a):
    _, names, _ = tables(); txt = ', '.join('%02d%s' % (i + 1, n) for i, n in enumerate(names)); changed = []
    for p in [d for d in DOCS if os.path.exists(d)]:
        src = open(p, encoding='utf-8').read()
        new = LIST.sub(txt, src, count=1)
        new = re.sub(r'<i>(nomes|names) [^<]*</i>', lambda m: '<i>%s %s</i>' % (m.group(1), safe(a.tag)), new, count=1)
        if new != src:
            open(p, 'w', encoding='utf-8', newline='').write(new); changed.append(os.path.relpath(p, ROOT))
    out({'ok': True, 'changed': changed, 'list': txt})


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('show')
    w = sub.add_parser('write'); w.add_argument('--names', required=True); w.add_argument('--speed', required=True); w.add_argument('--tag', default='bank')
    b = sub.add_parser('build'); b.add_argument('--tag', default='bank'); b.add_argument('--full', action='store_true')
    s_ = sub.add_parser('send'); s_.add_argument('--tag', default='bank'); s_.add_argument('--in', dest='inp', type=int, required=True); s_.add_argument('--out', dest='outp', type=int, required=True)
    d = sub.add_parser('docs'); d.add_argument('--tag', default='bank')
    a = ap.parse_args()
    if a.cmd == 'show':
        _, n, s = tables(); out({'ok': True, 'names': n, 'speed': s})
    {'write': cmd_write, 'build': cmd_build, 'send': cmd_send, 'docs': cmd_docs}[a.cmd](a)
