"""DSP56300 assembler for MDS machine sources (the subset those use). Pure Python.

assemble(path) -> {'words': [...], 'labels': {...}}. Self test against the MDS examples:
    asm56k.py <refs/MDS/machines/examples>
Writes no firmware and never talks to the machine.
"""
import os, re, sys, glob

REG = {'x0': 4, 'x1': 5, 'y0': 6, 'y1': 7, 'a0': 8, 'b0': 9, 'a2': 10, 'b2': 11, 'a1': 12, 'b1': 13, 'a': 14, 'b': 15,
       'ep': 42, 'vba': 48, 'sc': 49, 'sz': 56, 'sr': 57, 'omr': 58, 'sp': 59, 'ssh': 60, 'ssl': 61, 'la': 62, 'lc': 63}
for i in range(8):
    REG['r%d' % i] = 16 + i; REG['n%d' % i] = 24 + i; REG['m%d' % i] = 32 + i
LONG = {'a10': 0, 'b10': 1, 'x': 2, 'y': 3, 'a': 4, 'b': 5, 'ab': 6, 'ba': 7}
COND = {'cc': 0, 'hs': 0, 'ge': 1, 'ne': 2, 'pl': 3, 'nn': 4, 'ec': 5, 'lc': 6, 'gt': 7, 'cs': 8, 'lo': 8, 'lt': 9, 'eq': 10, 'mi': 11, 'nr': 12, 'es': 13, 'ls': 14, 'le': 15}
QQQ = {frozenset(['x0']): 0, frozenset(['y0']): 1, frozenset(['x1', 'x0']): 2, frozenset(['y1', 'y0']): 3,
       frozenset(['x0', 'y1']): 4, frozenset(['y0', 'x0']): 5, frozenset(['x1', 'y0']): 6, frozenset(['y1', 'x1']): 7}
J4 = {'x0': 4, 'y0': 5, 'x1': 6, 'y1': 7}


class AsmError(Exception):
    pass


def split_ops(s):
    """Split on commas outside parentheses."""
    out = []; depth = 0; cur = ''
    for c in s:
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
        if c == ',' and depth == 0:
            out.append(cur); cur = ''
        else:
            cur += c
    if cur:
        out.append(cur)
    return out


def tokens(s):
    """Split on whitespace outside parentheses and quotes."""
    out = []; depth = 0; cur = ''
    for c in s:
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
        if c.isspace() and depth == 0:
            if cur:
                out.append(cur); cur = ''
        else:
            cur += c
    if cur:
        out.append(cur)
    return out


class Assembler:
    def __init__(self, defines=None, auto_short=False):
        self.labels = {}; self.words = []; self.defs = dict(defines or {}); self.pass_no = 1
        # auto_short: like Motorola's asm56300, an unforced branch to a label already defined above uses the
        # 1-word short form when it fits (needed to rebuild third-party sources byte for byte). Off for our own.
        self.auto_short = auto_short; self.seen = set()

    def value(self, e):
        e = e.strip()
        e = re.sub(r'\$([0-9a-fA-F]+)', lambda m: str(int(m.group(1), 16)), e)
        e = re.sub(r'%([01]+)', lambda m: str(int(m.group(1), 2)), e)

        def name(m):
            n = m.group(0)
            if n in self.labels:
                return str(self.labels[n])
            if n in self.defs:
                return '(%d)' % self.value(self.defs[n])
            if self.pass_no == 1:
                return '0'
            raise AsmError('unknown symbol ' + n)
        e = re.sub(r'[A-Za-z_][A-Za-z_0-9]*', name, e)
        if not re.fullmatch(r'[-+*/()<>&|^~ 0-9%]*', e):
            raise AsmError('bad expression ' + e)
        return eval(e.replace('/', '//'), {'__builtins__': {}}, {})

    def known(self, e):
        return not re.search(r'[A-Za-z_]', re.sub(r'\$[0-9a-fA-F]+', '', e)) or all(
            n in self.defs or n in self.labels for n in re.findall(r'[A-Za-z_][A-Za-z_0-9]*', re.sub(r'\$[0-9a-fA-F]+', '', e)))

    # ---- effective addresses
    def ea(self, t):
        """(mmmrrr, ext or None). t is the part after 'x:'."""
        m = re.fullmatch(r'\(r([0-7])\)(\+n\1|-n\1|\+|-)?', t)
        if m:
            r = int(m.group(1)); u = m.group(2)
            mode = 4 if not u else {'-': 2, '+': 3}.get(u, 1 if u[0] == '+' else 0)
            return mode << 3 | r, None
        m = re.fullmatch(r'\(r([0-7])\+n\1\)', t)
        if m:
            return 5 << 3 | int(m.group(1)), None
        m = re.fullmatch(r'-\(r([0-7])\)', t)
        if m:
            return 7 << 3 | int(m.group(1)), None
        raise AsmError('bad ea ' + t)

    def memref(self, t):
        """Parse 'x:...': returns (space, kind, a, b). kind: ea, abs, disp."""
        sp, rest = t[0], t[2:]
        m = re.fullmatch(r'\(r([0-7])\+(?!n\1)(.+)\)', rest)
        if m:
            return sp, 'disp', int(m.group(1)), m.group(2)
        if rest.startswith('(') or rest.startswith('-('):
            mm, _ = self.ea(rest)
            return sp, 'ea', mm, None
        force = None
        if rest[0] in '<>':
            force = rest[0]; rest = rest[1:]
        v = self.value(rest)
        if force == '>' or (force is None and not (self.known(rest) and 0 <= v < 64)):
            return sp, 'abs', v & 0xFFFFFF, None
        return sp, 'short', v, None

    # ---- moves; each returns (high 16 bits, ext word or None)
    def move_one(self, s):
        ops = split_ops(s)
        if len(ops) == 1:  # address update
            m, _ = self.ea(ops[0])
            return 0x2040 | (m >> 3 & 3) << 3 | m & 7, None
        src, dst = ops
        if src.startswith('#'):
            return self.move_imm(src[1:], dst)
        if re.match(r'[xyl]:', src):
            return self.move_mem(src, dst, True)
        if re.match(r'[xyl]:', dst):
            return self.move_mem(dst, src, False)
        if src in REG and dst in REG:
            return 0x2000 | (REG[src] & 31) << 5 | REG[dst] & 31, None
        raise AsmError('bad move ' + s)

    def move_imm(self, e, dst):
        force = None
        if e[0] in '<>':
            force = e[0]; e = e[1:]
        v = self.value(e)
        d = REG[dst]
        if force == '>' or (force is None and not self.fits_short(v, dst)):
            return 0x4000 | (d >> 3 & 3) << 12 | (d & 7) << 8 | 0xF4, v & 0xFFFFFF
        if dst in ('x0', 'x1', 'y0', 'y1', 'a', 'b') and v & 0xFFFF:
            v = v >> 16
        return 0x2000 | (d & 31) << 8 | v & 255, None

    @staticmethod
    def fits_short(v, dst):
        if dst in ('x0', 'x1', 'y0', 'y1', 'a', 'b'):
            return v & 0xFFFF == 0 and 0 <= v <= 0xFF0000 or 0 <= v <= 0
        return 0 <= v < 256

    def move_mem(self, memr, reg, read):
        sp, kind, a, b = self.memref(memr)
        w = 0x80 if read else 0
        if sp == 'l':
            ll = LONG[reg]
            base = 0x4000 | (ll & 4) << 9 | (ll & 3) << 8
            if kind == 'ea':
                return base | 0x40 | w | a, None
            if kind == 'abs':
                return base | 0x40 | w | 0x30, a
            return base | w | a & 0x3F, None
        d = REG[reg]
        base = 0x4000 | (d >> 3 & 3) << 12 | (8 if sp == 'y' else 0) << 8 | (d & 7) << 8
        if kind == 'ea':
            return base | 0x40 | w | a, None
        if kind == 'abs':
            return base | 0x40 | w | 0x30, a
        if kind == 'short':
            return base | w | a & 0x3F, None
        raise AsmError('displacement move cannot be parallel')

    def move_two(self, a, b):
        """Two-part parallel move: X:R, R:Y, or X:Y."""
        sa = split_ops(a); sb = split_ops(b)
        ax = next((t for t in sa if t.startswith('x:')), None)
        by = next((t for t in sb if t.startswith('y:')), None)
        if ax and by:
            xread = sa[0] == ax; yread = sb[0] == by
            xr = sa[1] if xread else sa[0]; yr = sb[1] if yread else sb[0]
            xm, _ = self.ea(ax[2:]); ym, _ = self.ea(by[2:])
            mm = {4: 0, 1: 1, 2: 2, 3: 3}
            ee = {'x0': 0, 'x1': 1, 'a': 2, 'b': 3}[xr]; ff = {'y0': 0, 'y1': 1, 'a': 2, 'b': 3}[yr]
            rx = xm & 7; ry = ym & 7
            return 0x8000 | (yread << 14) | mm[ym >> 3] << 12 | ee << 10 | ff << 8 | xread << 7 | (ry & 3) << 5 | mm[xm >> 3] << 3 | rx, None
        if ax:  # X:R class I
            xread = sa[0] == ax; rr = sa[1] if xread else sa[0]
            m, ext = self.xea(ax[2:])
            ff = {'x0': 0, 'x1': 1, 'a': 2, 'b': 3}[rr]
            return 0x1000 | ff << 10 | 'ab'.index(sb[0]) << 9 | ('y0', 'y1').index(sb[1]) << 8 | xread << 7 | m, ext
        if by or any(t.startswith('y:') for t in sb):
            yread = sb[0] == by; rr = sb[1] if yread else sb[0]
            m, ext = self.xea(by[2:])
            ff = {'y0': 0, 'y1': 1, 'a': 2, 'b': 3}[rr]
            return 0x1000 | 'ab'.index(sa[0]) << 11 | ('x0', 'x1').index(sa[1]) << 10 | ff << 8 | yread << 7 | 0x40 | m, ext
        raise AsmError('bad double move %s %s' % (a, b))

    def xea(self, t):
        if t.startswith('(') or t.startswith('-('):
            return self.ea(t)
        return 0x30, self.value(t.lstrip('<>')) & 0xFFFFFF

    # ---- ALU byte
    def alu(self, mn, ops):
        if mn == 'nop':
            return 0
        d = ops[-1] if ops else None
        D = {'a': 0, 'b': 8}.get(d)
        if mn in ('mpy', 'mpyr', 'mac', 'macr'):
            s1 = ops[0]; neg = s1.startswith('-'); s1 = s1.lstrip('+-')
            q = QQQ[frozenset([s1, ops[1]])]
            return 0x80 | q << 4 | D | (4 if neg else 0) | ['mpy', 'mpyr', 'mac', 'macr'].index(mn)
        if len(ops) == 1:
            t = {'tst': 0x03, 'rnd': 0x11, 'clr': 0x13, 'not': 0x17, 'asr': 0x22, 'lsr': 0x23, 'abs': 0x26, 'ror': 0x27, 'asl': 0x32, 'lsl': 0x33, 'neg': 0x36, 'rol': 0x37}.get(mn)
            if t is None:
                raise AsmError('alu ' + mn)
            return t | D
        s = ops[0]
        if mn == 'max':
            return 0x1D
        if mn == 'maxm':
            return 0x15
        if s in ('a', 'b'):
            t = {'tfr': 0x01, 'addr': 0x02, 'cmp': 0x05, 'subr': 0x06, 'cmpm': 0x07, 'add': 0x10, 'addl': 0x12, 'sub': 0x14, 'subl': 0x16}[mn]
            return t | D
        if s in ('x', 'y'):
            j = 2 if s == 'x' else 3
            return j << 4 | {'add': 0, 'adc': 1, 'sub': 4, 'sbc': 5}[mn] | D
        return J4[s] << 4 | {'add': 0, 'tfr': 1, 'or': 2, 'eor': 3, 'sub': 4, 'cmp': 5, 'and': 6, 'cmpm': 7}[mn] | D

    # ---- statements
    def here(self):
        return len(self.words)

    def emit(self, *w):
        for x in w:
            self.words.append(x & 0xFFFFFF)

    def target(self, e):
        force = None
        if e[0] in '<>':
            force = e[0]; e = e[1:]
        return force, self.value(e)

    def stmt(self, s):
        tk = tokens(s)
        mn = tk[0].lower(); rest = tk[1:]
        pc = self.here()
        ops = split_ops(rest[0]) if rest else []
        low = rest[0].lower() if rest else ''
        if mn == 'dc':
            for o in ops:
                self.emit(self.value(o))
            return
        if mn == 'ds':
            self.words.extend([0] * self.value(rest[0]))
            return
        if mn == 'nop' and not rest:
            return self.emit(0)
        if mn == 'rts':
            return self.emit(0x00000C)
        if mn == 'enddo':
            return self.emit(0x00008C)
        if mn == 'movec':
            return self.movec(ops)
        if mn == 'movem':           # only 'movem p:(rN)...,reg' (read a table kept in program memory)
            if not ops[0].startswith('p:'):
                raise AsmError('movem: only p:ea,reg')
            mm, _ = self.ea(ops[0][2:])
            return self.emit(0x070000 | (0xC0 | mm) << 8 | 0x80 | REG[ops[1]])
        if mn in ('do', 'dor', 'rep'):
            kind = {'do': 0, 'dor': 1, 'rep': 2}[mn]
            if ops[0].startswith('#'):
                c = self.value(ops[0][1:])
                w = 0x060000 | (c & 255) << 8 | 0x80 | kind << 4 | c >> 8 & 15
            elif ops[0] in REG:
                w = 0x06C000 | REG[ops[0]] << 8 | kind << 4
            else:
                raise AsmError('loop source ' + ops[0])
            self.emit(w)
            if kind == 2:
                return
            la = self.value(ops[1]) - 1
            self.emit((la - pc) & 0xFFFFFF if kind == 1 else la)
            return
        m = re.fullmatch(r'(b|bs|j|js)(cc|hs|ge|ne|pl|nn|ec|lc|gt|cs|lo|lt|eq|mi|nr|es|ls|le)', mn)
        if mn in ('bra', 'bsr') or (m and m.group(1) in ('b', 'bs')):
            f, t = self.target(rest[0]); d = t - pc
            if f is None and self.auto_short and rest[0].strip() in self.seen and -256 <= d < 256:
                f = '<'
            sub = mn == 'bsr' or (m and m.group(1) == 'bs')
            if f == '<':
                if self.pass_no == 2 and not -256 <= d < 256:   # pass 1 does not know forward labels yet
                    raise AsmError('short branch out of range at %#x' % pc)
                enc = (d >> 5 & 15) << 6 | d & 31
                if mn == 'bra':
                    return self.emit(0x050C00 | enc)
                if mn == 'bsr':
                    return self.emit(0x050800 | enc)
                return self.emit(0x050000 | COND[m.group(2)] << 12 | (0 if sub else 0x400) | enc)
            if mn == 'bra':
                return self.emit(0x0D10C0, d)
            if mn == 'bsr':
                return self.emit(0x0D1080, d)
            return self.emit(0x0D1000 | (0 if sub else 0x40) | COND[m.group(2)], d)
        if mn in ('jmp', 'jsr') or (m and m.group(1) in ('j', 'js')):
            f, t = self.target(rest[0])
            sub = mn == 'jsr' or (m and m.group(1) == 'js')
            if f == '>' or t >= 0x1000:
                base = 0x0BC000 if sub else 0x0AC000
                lo = 0x80 if mn in ('jmp', 'jsr') else 0xA0 | COND[m.group(2)]
                return self.emit(base | 0x3000 | lo, t)
            if mn == 'jmp':
                return self.emit(0x0C0000 | t)
            if mn == 'jsr':
                return self.emit(0x0D0000 | t)
            return self.emit((0x0F0000 if sub else 0x0E0000) | COND[m.group(2)] << 12 | t)
        m = re.fullmatch(r't(cc|hs|ge|ne|pl|nn|ec|lc|gt|cs|lo|lt|eq|mi|nr|es|ls|le)', mn)
        if m and mn != 'tst':
            c = COND[m.group(1)]; d = {'a': 0, 'b': 8}[ops[1]]
            j = 0 if ops[0] in ('a', 'b') else J4[ops[0]]
            if len(ops) == 4:          # Tcc S1,D1 S2,D2: 00000011 CCCC0ttt 0JJJDTTT (DSP56300 manual)
                rs = re.fullmatch(r'r([0-7])', ops[2]); rd = re.fullmatch(r'r([0-7])', ops[3])
                if not (rs and rd):
                    raise AsmError('tcc register pair must be r0-r7')
                return self.emit(0x030000 | c << 12 | int(rs.group(1)) << 8 | j << 4 | d | int(rd.group(1)))
            return self.emit(0x020000 | c << 12 | j << 4 | d)
        if mn == 'div':
            return self.emit(0x018040 | {'x0': 0, 'y0': 1, 'x1': 2, 'y1': 3}[ops[0]] << 4 | 'ab'.index(ops[1]) << 3)
        if mn in ('asl', 'asr') and len(ops) == 3:
            if ops[0].startswith('#'):
                return self.emit((0x0C1D00 if mn == 'asl' else 0x0C1C00) | 'ab'.index(ops[1]) << 7 | self.value(ops[0][1:]) << 1 | 'ab'.index(ops[2]))
            # ASL/ASR S1,S2,D (shift count in a register): 00001100 00011110 01TS sssD, T = 1 for ASR (checked byte for byte
            # against asm56300 output: SMP-G2)
            sss = {'a1': 2, 'b1': 3, 'x0': 4, 'y0': 5, 'x1': 6, 'y1': 7}[ops[0]]
            return self.emit(0x0C1E40 | (0x20 if mn == 'asr' else 0) | 'ab'.index(ops[1]) << 4 | sss << 1 | 'ab'.index(ops[2]))
        if mn == 'lua':             # LUA ea,D: 00000100 010MMRRR 000ddddd (ea = (Rn)-Nn, (Rn)+Nn, (Rn)-, (Rn)+)
            mm, _ = self.ea(ops[0])
            if mm >> 3 > 3:
                raise AsmError('lua: ea must be (Rn)+Nn, (Rn)-Nn, (Rn)+ or (Rn)-')
            return self.emit(0x044000 | mm << 8 | (REG[ops[1]] & 0x1F))
        if mn in ('brclr', 'brset'):   # BRCLR/BRSET #n,X|Y:(ea),xxxx or #n,reg,xxxx; second word = displacement from this pc
            b = self.value(ops[0][1:]); s = 0x20 if mn == 'brset' else 0
            f, t = self.target(ops[2])
            if ops[1][:2] in ('x:', 'y:'):
                mm, _ = self.ea(ops[1][2:])
                self.emit(0x0C8000 | mm << 8 | (0x40 if ops[1][0] == 'y' else 0) | s | b)
            else:
                self.emit(0x0CC080 | REG[ops[1]] << 8 | s | b)
            return self.emit((t - pc) & 0xFFFFFF)
        if mn in ('lsl', 'lsr') and len(ops) == 2 and ops[0].startswith('#'):
            return self.emit((0x0C1E80 if mn == 'lsl' else 0x0C1EC0) | self.value(ops[0][1:]) << 1 | 'ab'.index(ops[1]))
        if mn in ('add', 'sub', 'and', 'or', 'eor', 'cmp') and ops and ops[0].startswith('#'):
            e = ops[0][1:]; force = None
            if e[0] in '<>':
                force = e[0]; e = e[1:]
            v = self.value(e); k = {'add': 0, 'or': 2, 'eor': 3, 'sub': 4, 'cmp': 5, 'and': 6}[mn]; D = 'ab'.index(ops[1]) << 3
            if force != '>' and 0 <= v < 64:
                return self.emit(0x014080 | v << 8 | D | k)
            return self.emit(0x0140C0 | D | k, v)
        if mn == 'move' and len(rest) == 1:
            parts = ops
            if len(parts) == 2:
                dest_mem = next((t for t in parts if re.match(r'[xy]:\(r[0-7]\+(?!n)', t)), None)
                if dest_mem:
                    return self.move_disp(parts, dest_mem)
        # parallel form
        if rest and rest[-1].lower().startswith('if'):
            c = rest[-1].lower()[2:]; upd = c.endswith('.u'); c = c[:-2] if upd else c
            b = self.alu(mn, ops)
            return self.emit((0x203000 if upd else 0x202000) | COND[c] << 8 | b)
        if mn == 'move':
            b = 0; mv = rest
        else:
            has_ops = mn not in () and rest and (ops and all(self.is_alu_op(o) for o in ops))
            if has_ops:
                b = self.alu(mn, ops); mv = rest[1:]
            else:
                b = self.alu(mn, []); mv = rest
        if not mv:
            return self.emit(0x200000 | b)
        if len(mv) == 1:
            hi, ext = self.move_one(mv[0])
        else:
            hi, ext = self.move_two(mv[0], mv[1])
        self.emit(hi << 8 | b)
        if ext is not None:
            self.emit(ext)

    @staticmethod
    def is_alu_op(o):
        return o.lstrip('+-') in ('a', 'b', 'x', 'y', 'x0', 'x1', 'y0', 'y1')

    def move_disp(self, parts, memr):
        sp, kind, r, e = self.memref(memr)
        read = parts[0] == memr
        reg = parts[1] if read else parts[0]
        force = None
        if e[0] in '<>':
            force = e[0]; e = e[1:]
        v = self.value(e); d = REG[reg]
        if force != '>' and -64 <= v < 64 and d < 16:
            a = v & 0x7F
            return self.emit(0x020000 | (a >> 1) << 11 | r << 8 | 0x80 | (a & 1) << 6 | (0x20 if sp == 'y' else 0) | (0x10 if read else 0) | d)
        return self.emit(0x0A7000 | (0x10000 if sp == 'y' else 0) | r << 8 | 0x80 | (0x40 if read else 0) | d, v)

    def movec(self, ops):
        src, dst = ops
        if src.startswith('#'):
            e = src[1:]; force = None
            if e[0] in '<>':
                force = e[0]; e = e[1:]
            v = self.value(e); c = REG[dst] - 32
            if force == '>' or not 0 <= v < 256:
                return self.emit(0x05F420 | c, v)
            return self.emit(0x050000 | v << 8 | 0xA0 | c)
        if src in REG and dst in REG:
            if REG[dst] >= 32:
                return self.emit(0x04C0A0 | REG[src] << 8 | REG[dst] - 32)
            return self.emit(0x0440A0 | REG[dst] << 8 | REG[src] - 32)
        raise AsmError('movec %s,%s' % (src, dst))

    # ---- source handling
    def load(self, path, out):
        base = os.path.dirname(path)
        for raw in open(path, encoding='utf-8'):
            line = raw.split(';')[0].rstrip()
            m = re.match(r"""\s*include\s+['"]([^'"]+)['"]""", line)
            if m:
                self.load(os.path.join(base, m.group(1)), out)
            elif line.strip():
                out.append(line)

    def assemble(self, path):
        lines = []
        self.load(path, lines)
        for self.pass_no in (1, 2):
            self.words = []; self.seen = set()
            self.defs_txt = {}
            stack = [True]
            for line in lines:
                m = re.match(r"\s*define\s+(\S+)\s+'(.*)'", line)
                if m:
                    if all(stack):
                        self.defs_txt[m.group(1)] = m.group(2)
                        self.defs[m.group(1)] = m.group(2)
                    continue
                m = re.match(r'\s*(\S+)\s+equ\s+(.+)', line, re.I)
                if m:
                    if all(stack):
                        self.defs[m.group(1)] = m.group(2)
                    continue
                t = line.strip().split(None, 1)
                k = t[0].lower()
                if k == 'if':
                    stack.append(bool(self.value(t[1])) if all(stack) else False)
                    continue
                if k == 'else':
                    stack[-1] = not stack[-1]
                    continue
                if k == 'endif':
                    stack.pop()
                    continue
                if not all(stack) or k in ('section', 'endsec', 'org', 'opt', 'page', 'end'):
                    continue
                for n, v in sorted(self.defs_txt.items(), key=lambda kv: -len(kv[0])):
                    line = re.sub(r'\b%s\b' % re.escape(n), v, line)
                m = re.match(r'^([A-Za-z_][A-Za-z_0-9]*):?(\s+.*)?$', line) if not line[0].isspace() else None
                if m:
                    self.labels[m.group(1)] = len(self.words); self.seen.add(m.group(1))
                    line = m.group(2) or ''
                    if not line.strip():
                        continue
                try:
                    self.stmt(line.strip())
                except (KeyError, ValueError, IndexError, TypeError) as e:
                    raise AsmError('%r: %r' % (line.strip(), e))
        return {'words': self.words, 'labels': self.labels}


def assemble(path, defines=None, auto_short=False):
    return Assembler(defines, auto_short).assemble(path)


if __name__ == '__main__':
    root = sys.argv[1]; bad = 0; n = 0
    for src in sorted(glob.glob(os.path.join(root, '**', '*.asm56k'), recursive=True)):
        d = open(src[:-7] + '.mds', 'rb').read()
        ln = int.from_bytes(d[36:40], 'big'); want = [int.from_bytes(d[128 + i:131 + i], 'big') for i in range(0, ln, 3)]
        name = os.path.basename(src); n += 1
        try:
            r = assemble(src)
        except Exception as e:
            print('%-22s ERROR %s' % (name, e)); bad += 1
            continue
        same = r['words'] == want
        rt = tuple(int.from_bytes(d[64 + 2 * i:66 + 2 * i], 'big') for i in range(3))
        ok_entry = (r['labels'].get('INIT'), r['labels'].get('TRIG'), r['labels'].get('RENDER')) == rt
        print('%-22s %4d words %s entries %s' % (name, len(want), 'IDENTICAL' if same else 'DIFFERENT', 'ok' if ok_entry else 'bad'))
        if not same:
            bad += 1
            k = min((i for i in range(min(len(want), len(r['words']))) if want[i] != r['words'][i]), default=min(len(want), len(r['words'])))
            print('   first at word %d: want %s got %s (lengths %d/%d)' % (k, ' '.join('%06x' % x for x in want[k:k + 3]), ' '.join('%06x' % x for x in r['words'][k:k + 3]), len(want), len(r['words'])))
    print('%d of %d identical' % (n - bad, n))
