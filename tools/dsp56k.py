"""DSP56300 core: decoder, disassembler and simulator in pure Python. No hardware, writes no firmware.

Instructions compile lazily on first execution, so an unsupported word only fails if it really runs.
Not modelled: limit flag, scale-down and arithmetic-saturation modes, peripherals, interrupts, pipeline.
`cycles` is a rough count (one per word plus taken-flow penalties), not a budget proof.
"""
M24 = 0xFFFFFF
M48 = (1 << 48) - 1
M56 = (1 << 56) - 1
S55 = 1 << 55
COND = ['cc', 'ge', 'ne', 'pl', 'nn', 'ec', 'lc', 'gt', 'cs', 'lt', 'eq', 'mi', 'nr', 'es', 'ls', 'le']
REG6 = {4: 'x0', 5: 'x1', 6: 'y0', 7: 'y1', 8: 'a0', 9: 'b0', 10: 'a2', 11: 'b2', 12: 'a1', 13: 'b1', 14: 'a', 15: 'b',
        42: 'ep', 48: 'vba', 49: 'sc', 56: 'sz', 57: 'sr', 58: 'omr', 59: 'sp', 60: 'ssh', 61: 'ssl', 62: 'la', 63: 'lc'}
for _i in range(8):
    REG6[16 + _i] = 'r%d' % _i; REG6[24 + _i] = 'n%d' % _i; REG6[32 + _i] = 'm%d' % _i
LNAME = ['a10', 'b10', 'x', 'y', 'a', 'b', 'ab', 'ba']
QQQ = [('x0', 'x0'), ('y0', 'y0'), ('x1', 'x0'), ('y1', 'y0'), ('x0', 'y1'), ('y0', 'x0'), ('x1', 'y0'), ('y1', 'x1')]
QQQQ = [('x0', 'x0'), ('y0', 'y0'), ('x1', 'x0'), ('y1', 'y0'), ('x0', 'y1'), ('y0', 'x0'), ('x1', 'y0'), ('y1', 'x1'),
        ('x1', 'x1'), ('y1', 'y1'), ('x0', 'x1'), ('y0', 'y1'), ('y1', 'x0'), ('x0', 'y0'), ('y0', 'x1'), ('x1', 'y1')]
QQ = ['x0', 'y0', 'x1', 'y1']
JJ = ['x0', 'y0', 'x1', 'y1']


class Unsupported(Exception):
    pass


def s24(v):
    return v - (1 << 24) if v & 0x800000 else v


def s56(v):
    return v - (1 << 56) if v & S55 else v


def alu_text(o):
    """Text of the ALU byte, or '' for a plain move."""
    d = 'ab'[o >> 3 & 1]; s = 'ba'[o >> 3 & 1]
    if o & 0x80:
        q = QQQ[o >> 4 & 7]
        return '%s %s%s,%s,%s' % (['mpy', 'mpyr', 'mac', 'macr'][o & 3], '-' if o & 4 else '', q[0], q[1], d)
    t = {0x00: '', 0x01: 'tfr b,a', 0x03: 'tst a', 0x05: 'cmp b,a', 0x07: 'cmpm b,a', 0x09: 'tfr a,b', 0x0b: 'tst b', 0x0d: 'cmp a,b', 0x0f: 'cmpm a,b',
         0x15: 'maxm a,b', 0x1d: 'max a,b'}.get(o)
    if t is not None:
        return t
    j, k = o >> 4 & 7, o & 7
    if j == 0:
        return {2: 'addr %s,%s' % (s, d), 6: 'subr %s,%s' % (s, d)}.get(k, '?')
    if j == 1:
        return ['add %s,%s' % (s, d), 'rnd ' + d, 'addl %s,%s' % (s, d), 'clr ' + d, 'sub %s,%s' % (s, d), '?', 'subl %s,%s' % (s, d), 'not ' + d][k]
    if j in (2, 3):
        r = 'xy'[j - 2]
        return ['add %s,%s' % (r, d), 'adc %s,%s' % (r, d), ('asr ' if j == 2 else 'asl ') + d, ('lsr ' if j == 2 else 'lsl ') + d, 'sub %s,%s' % (r, d), 'sbc %s,%s' % (r, d), ('abs ' if j == 2 else 'neg ') + d, ('ror ' if j == 2 else 'rol ') + d][k]
    r = ['x0', 'y0', 'x1', 'y1'][j - 4]
    return ['add', 'tfr', 'or', 'eor', 'sub', 'cmp', 'and', 'cmpm'][k] + ' %s,%s' % (r, d)


class DSP:
    def __init__(self):
        self.p = {}; self.x = {}; self.y = {}
        self.a = self.b = 0
        self.x0 = self.x1 = self.y0 = self.y1 = 0
        self.r = [0] * 8; self.n = [0] * 8; self.m = [M24] * 8
        self.c = self.v = self.z = self.neg = self.e = self.u = 0
        self.pc = 0; self.stack = []; self.loops = []; self.la = M24; self.lc = 0; self.ls = 0
        self.sup = 0; self.cache = {}; self.cycles = 0; self.steps = 0; self.hooks = {}; self.ep = self.vba = self.sc = self.sz = self.omr = 0

    # ---- registers
    def limit(self, acc):
        if self.sup:                       # scale-up mode, SR bit 11: accumulators read one bit higher
            t = acc >> 46
            if t == 0 or t == 0x3FF:
                return acc >> 23 & M24
            return 0x800000 if acc & S55 else 0x7FFFFF
        t = acc >> 47
        if t == 0 or t == 0x1FF:
            return acc >> 24 & M24
        return 0x800000 if acc & S55 else 0x7FFFFF

    def limit48(self, acc):
        if self.sup:
            t = acc >> 46
            if t == 0 or t == 0x3FF:
                return acc << 1 & M48
            return 0x800000000000 if acc & S55 else 0x7FFFFFFFFFFF
        t = acc >> 47
        if t == 0 or t == 0x1FF:
            return acc & M48
        return 0x800000000000 if acc & S55 else 0x7FFFFFFFFFFF

    def get(self, n):
        if n in ('x0', 'x1', 'y0', 'y1'):
            return getattr(self, n)
        if n == 'a':
            return self.limit(self.a)
        if n == 'b':
            return self.limit(self.b)
        k = n[0]
        if k in 'ab':
            v = getattr(self, k); i = n[1]
            if i == '0':
                return v & M24
            if i == '1':
                return v >> 24 & M24
            t = v >> 48 & 255
            return t | 0xFFFF00 if t & 0x80 else t
        if k in 'rnm' and n[1:].isdigit():
            return getattr(self, k)[int(n[1])]
        if n == 'sr':
            return self.c | self.v << 1 | self.z << 2 | self.neg << 3 | self.u << 4 | self.e << 5 | self.sup << 11
        if n == 'la':
            return self.la
        if n == 'lc':
            return self.lc
        if n == 'sp':
            return len(self.stack) + len(self.loops)
        if n in ('ep', 'vba', 'sc', 'sz', 'omr'):
            return getattr(self, n)
        raise Unsupported('read ' + n)

    def set(self, n, v):
        v &= M24
        if n in ('x0', 'x1', 'y0', 'y1'):
            setattr(self, n, v)
        elif n == 'a' or n == 'b':
            setattr(self, n, ((v | 0xFFFF000000 if v & 0x800000 else v) << 24) & M56)
        elif n[0] in 'ab' and len(n) == 2 and n[1] in '012':
            k = n[0]; o = getattr(self, k)
            if n[1] == '0':
                o = o & ~M24 | v
            elif n[1] == '1':
                o = o & ~(M24 << 24) | v << 24
            else:
                o = o & M48 | (v & 255) << 48
            setattr(self, k, o & M56)
        elif n[0] in 'rnm' and n[1:].isdigit():
            getattr(self, n[0])[int(n[1])] = v
        elif n == 'sr':
            self.c, self.v, self.z, self.neg, self.u, self.e = v & 1, v >> 1 & 1, v >> 2 & 1, v >> 3 & 1, v >> 4 & 1, v >> 5 & 1
            self.sup = v >> 11 & 1
        elif n == 'la':
            self.la = v
        elif n == 'lc':
            self.lc = v
        elif n in ('ep', 'vba', 'sc', 'sz', 'omr'):
            setattr(self, n, v)
        else:
            raise Unsupported('write ' + n)

    def lget(self, k):
        """Long read as (high word, low word)."""
        if k in ('a10', 'b10'):
            v = getattr(self, k[0]); return v >> 24 & M24, v & M24
        if k == 'x':
            return self.x1, self.x0
        if k == 'y':
            return self.y1, self.y0
        if k in ('a', 'b'):
            v = self.limit48(getattr(self, k)); return v >> 24 & M24, v & M24
        return self.limit(getattr(self, k[0])), self.limit(getattr(self, k[1]))

    def lset(self, k, hi, lo):
        if k in ('a10', 'b10'):
            o = getattr(self, k[0]); setattr(self, k[0], o & ~M48 | hi << 24 | lo)
        elif k == 'x':
            self.x1, self.x0 = hi, lo
        elif k == 'y':
            self.y1, self.y0 = hi, lo
        elif k in ('a', 'b'):
            setattr(self, k, ((hi | 0xFFFF000000 if hi & 0x800000 else hi) << 24 | lo) & M56)
        else:
            self.set(k[0], hi); self.set(k[1], lo)

    # ---- address generation
    def step_r(self, i, d):
        r = self.r[i]; m = self.m[i]
        if m == M24:
            self.r[i] = (r + d) & M24
        elif m == 0:  # bit reverse
            raise Unsupported('bit reverse addressing')
        elif m <= 0x7FFF:
            size = m + 1; mask = (1 << m.bit_length()) - 1; base = r & ~mask
            v = r + d
            if abs(d) > size and d & mask == 0:
                v = r + d
            elif v >= base + size:
                v -= size
            elif v < base:
                v += size
            self.r[i] = v & M24
        else:
            self.r[i] = (r + d) & M24

    def ea_fn(self, mode, i):
        """Effective address: returns fn() -> address, applying the update, plus text."""
        if mode == 0:
            def f():
                a = self.r[i]; self.step_r(i, -s24(self.n[i])); return a
            return f, '(r%d)-n%d' % (i, i)
        if mode == 1:
            def f():
                a = self.r[i]; self.step_r(i, s24(self.n[i])); return a
            return f, '(r%d)+n%d' % (i, i)
        if mode == 2:
            def f():
                a = self.r[i]; self.step_r(i, -1); return a
            return f, '(r%d)-' % i
        if mode == 3:
            def f():
                a = self.r[i]; self.step_r(i, 1); return a
            return f, '(r%d)+' % i
        if mode == 4:
            return (lambda: self.r[i]), '(r%d)' % i
        if mode == 5:
            def f():
                keep = self.r[i]; self.step_r(i, s24(self.n[i])); a = self.r[i]; self.r[i] = keep; return a
            return f, '(r%d+n%d)' % (i, i)
        if mode == 7:
            def f():
                self.step_r(i, -1); return self.r[i]
            return f, '-(r%d)' % i
        raise Unsupported('ea mode %d' % mode)

    # ---- flags and condition
    def flags(self, v):
        self.neg = v >> 55 & 1
        self.z = 1 if v == 0 else 0
        t = v >> 47
        self.e = 0 if t == 0 or t == 0x1FF else 1
        self.u = 1 if (v >> 47 & 1) == (v >> 46 & 1) else 0

    def cond(self, c):
        C, V, Z, N, E, U = self.c, self.v, self.z, self.neg, self.e, self.u
        return [not C, N == V, not Z, not N, not (Z or (not U and not E)), not E, True, not Z and N == V,
                C, N != V, Z, N, Z or (not U and not E), E, False, Z or N != V][c]

    def addsub(self, d, val, sub=False, carry=0):
        o = getattr(self, d); val &= M56
        if sub:
            r = o - val - carry
            self.c = 1 if r < 0 else 0
            sv = s56(o) - s56(val) - carry
        else:
            r = o + val + carry
            self.c = 1 if r > M56 else 0
            sv = s56(o) + s56(val) + carry
        self.v = 0 if -(1 << 55) <= sv < (1 << 55) else 1
        r &= M56
        setattr(self, d, r); self.flags(r)

    def rnd(self, v):
        """Convergent rounding at bit 24."""
        low = v & M24
        r = v + 0x800000
        r &= M56
        r &= ~M24
        if low == 0x800000:
            r &= ~(1 << 24)
        return r

    def src(self, n):
        """24-bit source as 56-bit aligned value."""
        v = getattr(self, n)
        return ((v | 0xFFFF000000 if v & 0x800000 else v) << 24) & M56

    def mul(self, s1, s2, neg, d, acc, rnd):
        p = (s24(getattr(self, s1)) * s24(getattr(self, s2))) << 1
        if neg:
            p = -p
        o = s56(getattr(self, d)) if acc else 0
        sv = o + p
        self.v = 0 if -(1 << 55) <= sv < (1 << 55) else 1
        r = sv & M56
        if rnd:
            r = self.rnd(r)
        setattr(self, d, r); self.flags(r)

    def alu(self, o):
        """Return a closure for the ALU byte."""
        d = 'ab'[o >> 3 & 1]; s = 'ba'[o >> 3 & 1]
        if o & 0x80:
            q = QQQ[o >> 4 & 7]; neg = bool(o & 4); acc = bool(o & 2); rn = bool(o & 1)
            return lambda: self.mul(q[0], q[1], neg, d, acc, rn)
        if o == 0:
            return None
        j, k = o >> 4 & 7, o & 7
        if o in (0x15, 0x1d):
            return self.maxop(o == 0x15)
        if j == 0:
            if k == 1:
                return lambda: setattr(self, d, getattr(self, s))
            if k == 3:
                return lambda: self.tst(d)
            if k == 5:
                return lambda: self.cmp(d, getattr(self, s))
            if k == 7:
                return lambda: self.cmpm(d, getattr(self, s))
            if k == 2:
                def f():
                    v = s56(getattr(self, d)) >> 1 & M56; setattr(self, d, v); self.addsub(d, getattr(self, s))
                return f
            if k == 6:
                def f():
                    v = s56(getattr(self, d)) >> 1 & M56; setattr(self, d, v); self.addsub(d, getattr(self, s), True)
                return f
            raise Unsupported('alu %02x' % o)
        if j == 1:
            if k == 0:
                return lambda: self.addsub(d, getattr(self, s))
            if k == 1:
                def f():
                    r = self.rnd(getattr(self, d)); setattr(self, d, r); self.flags(r); self.v = 0
                return f
            if k == 2:
                def f():
                    v = getattr(self, d) << 1 & M56; setattr(self, d, v); self.addsub(d, getattr(self, s))
                return f
            if k == 3:
                def f():
                    setattr(self, d, 0); self.c = self.v = self.neg = self.e = 0; self.z = self.u = 1
                return f
            if k == 4:
                return lambda: self.addsub(d, getattr(self, s), True)
            if k == 6:
                def f():
                    v = getattr(self, d) << 1 & M56; setattr(self, d, v); self.addsub(d, getattr(self, s), True)
                return f
            if k == 7:
                def f():
                    v = getattr(self, d); h = ~v >> 24 & M24
                    setattr(self, d, v & ~(M24 << 24) | h << 24); self.logic_flags(h)
                return f
            raise Unsupported('alu %02x' % o)
        if j in (2, 3):
            hi, lo = ('x1', 'x0') if j == 2 else ('y1', 'y0')

            def val():
                h = getattr(self, hi)
                return ((h | 0xFFFF000000 if h & 0x800000 else h) << 24 | getattr(self, lo)) & M56
            if k == 0:
                return lambda: self.addsub(d, val())
            if k == 1:
                return lambda: self.addsub(d, val(), False, self.c)
            if k == 4:
                return lambda: self.addsub(d, val(), True)
            if k == 5:
                return lambda: self.addsub(d, val(), True, self.c)
            return self.unary(j, k, d)
        r = ['x0', 'y0', 'x1', 'y1'][j - 4]
        if k == 0:
            return lambda: self.addsub(d, self.src(r))
        if k == 1:
            return lambda: setattr(self, d, self.src(r))
        if k == 4:
            return lambda: self.addsub(d, self.src(r), True)
        if k == 5:
            return lambda: self.cmp(d, self.src(r))
        if k == 7:
            return lambda: self.cmpm(d, self.src(r))
        fn = {2: lambda a, b: a | b, 3: lambda a, b: a ^ b, 6: lambda a, b: a & b}[k]
        return lambda: self.logic(d, fn, getattr(self, r))

    def logic(self, d, fn, v):
        o = getattr(self, d); h = fn(o >> 24 & M24, v) & M24
        setattr(self, d, o & ~(M24 << 24) | h << 24); self.logic_flags(h)

    def logic_flags(self, h):
        self.neg = h >> 23 & 1; self.z = 0 if h else 1; self.v = 0

    def tst(self, d):
        v = getattr(self, d); self.flags(v); self.v = 0; self.c = 0

    def cmp(self, d, val):
        o = getattr(self, d)
        r = o - val
        self.c = 1 if r < 0 else 0
        sv = s56(o) - s56(val)
        self.v = 0 if -(1 << 55) <= sv < (1 << 55) else 1
        self.flags(r & M56)

    def cmpm(self, d, val):
        o = abs(s56(getattr(self, d))); w = abs(s56(val))
        r = (o - w) & M56
        self.c = 1 if o < w else 0
        self.v = 0
        self.flags(r)

    def maxop(self, magnitude):
        def f():
            a, b = s56(self.a), s56(self.b)
            if magnitude:
                t = abs(b) - abs(a)
            else:
                t = b - a
            if t < 0 or (not magnitude and t == 0) or (magnitude and t == 0):
                self.b = self.a; self.c = 0
            else:
                self.c = 1
        return f

    def unary(self, j, k, d):
        if k == 2:
            if j == 2:  # asr
                def f():
                    v = getattr(self, d); self.c = v & 1; r = s56(v) >> 1 & M56; setattr(self, d, r); self.flags(r); self.v = 0
            else:  # asl
                def f():
                    v = getattr(self, d); self.c = v >> 55 & 1; r = v << 1 & M56; setattr(self, d, r); self.flags(r)
                    self.v = 1 if (v >> 55 & 1) != (v >> 54 & 1) else 0
            return f
        if k == 3:
            if j == 2:  # lsr
                def f():
                    v = getattr(self, d); h = v >> 24 & M24; self.c = h & 1; h >>= 1
                    setattr(self, d, v & ~(M24 << 24) | h << 24); self.logic_flags(h)
            else:  # lsl
                def f():
                    v = getattr(self, d); h = v >> 24 & M24; self.c = h >> 23 & 1; h = h << 1 & M24
                    setattr(self, d, v & ~(M24 << 24) | h << 24); self.logic_flags(h)
            return f
        if k == 6:
            if j == 2:  # abs
                def f():
                    v = abs(s56(getattr(self, d))) & M56; setattr(self, d, v); self.flags(v)
            else:  # neg
                def f():
                    v = -s56(getattr(self, d)) & M56; setattr(self, d, v); self.flags(v)
            return f
        if k == 7:
            if j == 2:  # ror
                def f():
                    v = getattr(self, d); h = v >> 24 & M24; c = self.c; self.c = h & 1; h = h >> 1 | c << 23
                    setattr(self, d, v & ~(M24 << 24) | h << 24); self.logic_flags(h)
            else:  # rol
                def f():
                    v = getattr(self, d); h = v >> 24 & M24; c = self.c; self.c = h >> 23 & 1; h = (h << 1 | c) & M24
                    setattr(self, d, v & ~(M24 << 24) | h << 24); self.logic_flags(h)
            return f
        raise Unsupported('unary')

    # ---- parallel moves: return (fn() -> list of pending writes as (writer, value...), text, extra words)
    def wr_mem(self, mem):
        def w(a, v):
            mem[a] = v & M24
        return w

    def pmove(self, w, nxt):
        """Decode the 16-bit move field in the high part of a word >= 0x10xxxx or 0x08/0x09. Returns (fn, text, extra)."""
        hi = w >> 16; mid = w >> 8 & 255; f16 = w >> 8
        X, Y = self.x, self.y

        def mem_ea(mode, r):
            """(address fn, text, extra words, immediate value or None)"""
            if mode == 6:
                if r == 0:
                    return (lambda: nxt), '>$%06x' % nxt, 1, None
                if r == 4:
                    return None, '#>$%06x' % nxt, 1, nxt
                raise Unsupported('ea 6/%d' % r)
            fn, t = self.ea_fn(mode, r)
            return fn, t, 0, None

        if hi == 0x20 and mid == 0:
            return None, '', 0
        if hi <= 0x09:  # class II
            d = 'ab'[hi & 1]
            mode, r = mid >> 3 & 7, mid & 7
            eaf, t, ex, _ = mem_ea(mode, r)
            if mid & 0x80:
                def fn():
                    a = eaf(); v = self.limit(getattr(self, d)); s = self.y0
                    return [(Y.__setitem__, a, v), (self.set, d, s)]
                return fn, 'y0,%s %s,y:%s' % (d, d, t), ex
            def fn():
                a = eaf(); v = self.limit(getattr(self, d)); s = self.x0
                return [(X.__setitem__, a, v), (self.set, d, s)]
            return fn, '%s,x:%s x0,%s' % (d, t, d), ex
        if hi & 0xFC == 0x20:
            if hi == 0x20 and mid & 0xE0 == 0x40:  # U: address update
                mode, r = mid >> 3 & 3, mid & 7
                if mid & 0x10:  # 010MMRRR with bit
                    pass
                m = {0: 0, 1: 1, 2: 2, 3: 3}[mode]
                eaf, t = self.ea_fn(m, r)
                def fn():
                    eaf(); return ()
                return fn, t, 0
            if hi == 0x20 and mid & 0xE0 == 0x20:
                raise Unsupported('ifcc handled elsewhere')
            v = w >> 8 & 0x3FF
            s, t = REG6.get(v >> 5), REG6.get(v & 31)
            if not s or not t:
                raise Unsupported('reg move %06x' % w)
            def fn():
                return [(self.set, t, self.get(s))]
            return fn, '%s,%s' % (s, t), 0
        if 0x24 <= hi <= 0x3F:  # short immediate
            dn = REG6.get(hi & 31); imm = mid
            if not dn:
                raise Unsupported('imm %06x' % w)
            if dn in ('x0', 'x1', 'y0', 'y1', 'a', 'b'):
                val = imm << 16
            else:
                val = imm
            def fn():
                return [(self.set, dn, val)]
            return fn, '#$%02x,%s' % (imm, dn), 0
        if 0x40 <= hi <= 0x7F:
            if hi & 0xF4 == 0x40 and hi <= 0x4B:  # long
                ln = LNAME[(hi >> 1 & 4) | hi & 3]
                read = bool(mid & 0x80)
                if mid & 0x40:
                    eaf, t, ex, _ = mem_ea(mid >> 3 & 7, mid & 7)
                else:
                    aa = mid & 0x3F; eaf, t, ex = (lambda: aa), '$%02x' % aa, 0
                if read:
                    def fn():
                        a = eaf(); return [(self.lset, ln, X.get(a, 0), Y.get(a, 0))]
                    return fn, 'l:%s,%s' % (t, ln), ex
                def fn():
                    a = eaf(); h, l = self.lget(ln)
                    return [(X.__setitem__, a, h), (Y.__setitem__, a, l)]
                return fn, '%s,l:%s' % (ln, t), ex
            yspace = bool(hi & 8); mem = Y if yspace else X; sp = 'y' if yspace else 'x'
            rn = REG6.get((hi >> 4 & 3) << 3 | hi & 7)
            if not rn:
                raise Unsupported('move %06x' % w)
            read = bool(mid & 0x80)
            if mid & 0x40:
                eaf, t, ex, imm = mem_ea(mid >> 3 & 7, mid & 7)
            else:
                aa = mid & 0x3F; eaf, t, ex, imm = (lambda: aa), '$%02x' % aa, 0, None
            if imm is not None:
                def fn():
                    return [(self.set, rn, imm)]
                return fn, '%s,%s' % (t, rn), ex
            if read:
                def fn():
                    return [(self.set, rn, mem.get(eaf(), 0))]
                return fn, '%s:%s,%s' % (sp, t, rn), ex
            def fn():
                a = eaf(); return [(mem.__setitem__, a, self.get(rn))]
            return fn, '%s,%s:%s' % (rn, sp, t), ex
        if 0x10 <= hi <= 0x1F:
            mode, r = mid >> 3 & 7, mid & 7
            read = bool(mid & 0x80)
            eaf, t, ex, imm = mem_ea(mode, r)
            if mid & 0x40:  # R:Y class I  0001 deff W1MMMRRR
                s1 = 'ab'[hi >> 3 & 1]; d1 = 'x0x1'[(hi >> 2 & 1) * 2:][:2]; rr = ['y0', 'y1', 'a', 'b'][hi & 3]
                if read:
                    if imm is not None:
                        def fn():
                            return [(self.set, d1, self.limit(getattr(self, s1))), (self.set, rr, imm)]
                    else:
                        def fn():
                            a = eaf(); return [(self.set, d1, self.limit(getattr(self, s1))), (self.set, rr, Y.get(a, 0))]
                    return fn, '%s,%s y:%s,%s' % (s1, d1, t, rr), ex
                def fn():
                    a = eaf(); return [(self.set, d1, self.limit(getattr(self, s1))), (Y.__setitem__, a, self.get(rr))]
                return fn, '%s,%s %s,y:%s' % (s1, d1, rr, t), ex
            # X:R class I  0001 ffdF W0MMMRRR
            rr = ['x0', 'x1', 'a', 'b'][hi >> 2 & 3]; s2 = 'ab'[hi >> 1 & 1]; d2 = 'y0y1'[(hi & 1) * 2:][:2]
            if read:
                if imm is not None:
                    def fn():
                        return [(self.set, rr, imm), (self.set, d2, self.limit(getattr(self, s2)))]
                else:
                    def fn():
                        a = eaf(); return [(self.set, rr, X.get(a, 0)), (self.set, d2, self.limit(getattr(self, s2)))]
                return fn, 'x:%s,%s %s,%s' % (t, rr, s2, d2), ex
            def fn():
                a = eaf(); return [(X.__setitem__, a, self.get(rr)), (self.set, d2, self.limit(getattr(self, s2)))]
            return fn, '%s,x:%s %s,%s' % (rr, t, s2, d2), ex
        if hi >= 0x80:  # X:Y  1wmm eeff WrrMMRRR
            rx = w >> 8 & 7; xm = {0: 4, 1: 1, 2: 2, 3: 3}[w >> 11 & 3]
            ym = {0: 4, 1: 1, 2: 2, 3: 3}[w >> 20 & 3]
            ry = (w >> 13 & 3) + (0 if rx >= 4 else 4)
            ex_, tx = self.ea_fn(xm, rx); ey_, ty = self.ea_fn(ym, ry)
            xr = ['x0', 'x1', 'a', 'b'][w >> 18 & 3]; yr = ['y0', 'y1', 'a', 'b'][w >> 16 & 3]
            xw = bool(w >> 15 & 1)  # read X when set
            yw = bool(w >> 22 & 1)
            def fn():
                ax = ex_(); ay = ey_(); out = []
                out.append((self.set, xr, X.get(ax, 0)) if xw else (X.__setitem__, ax, self.get(xr)))
                out.append((self.set, yr, Y.get(ay, 0)) if yw else (Y.__setitem__, ay, self.get(yr)))
                return out
            a = 'x:%s,%s' % (tx, xr) if xw else '%s,x:%s' % (xr, tx)
            b = 'y:%s,%s' % (ty, yr) if yw else '%s,y:%s' % (yr, ty)
            return fn, a + ' ' + b, 0
        raise Unsupported('move field %06x' % w)

    # ---- compile
    def compile(self, pc):
        p = self.p
        w = p.get(pc, 0); n = p.get(pc + 1, 0)
        top = w >> 16
        if top in (8, 9) and w >> 8 & 0x40:
            return self.c_movep(pc, w, n)
        if top >= 0x10 or top in (8, 9):
            return self.c_par(pc, w, n)
        return self.c_np(pc, w, n)

    def c_movep(self, pc, w, n):
        """MOVEP X/Y:ea <-> X/Y:pp, 0000100s W1MMMRRR Ospppppp. Text only: peripherals are not simulated."""
        mid = w >> 8 & 255; lo = w & 255; size = 1
        pp = 0xFFFFC0 | lo & 0x3F; sp = 'y' if w >> 16 & 1 else 'x'; msp = 'y' if lo & 0x40 else 'x'
        mode, r = mid >> 3 & 7, mid & 7
        if mode == 6:
            size = 2; t = '#>$%06x' % n if r == 4 else '%s:>$%06x' % (msp, n)
        else:
            t = '%s:%s' % (msp, self.ea_fn(mode, r)[1])
        txt = 'movep %s,%s:<<$%06x' % (t, sp, pp) if lo & 0x80 or mid & 0x80 else 'movep %s:<<$%06x,%s' % (sp, pp, t)
        def fn():
            raise Unsupported('peripheral access at P:%06x' % pc)
        return fn, size, txt

    def c_par(self, pc, w, n):
        lo = w & 255
        if w >> 12 in (0x202, 0x203):  # IFcc
            cc = w >> 8 & 15; af = self.alu(lo); upd = w >> 12 == 0x203
            def fn():
                if self.cond(cc):
                    if upd:
                        af()
                    else:
                        keep = self.get('sr'); af(); self.set('sr', keep)
                return None
            return fn, 1, '%s if%s%s' % (alu_text(lo), COND[cc], '.u' if upd else '')
        mv, mt, ex = self.pmove(w, n)
        af = self.alu(lo)
        size = 1 + ex
        at = alu_text(lo)
        text = (at + ' ' + mt).strip() if at else ('move ' + mt if mt else 'nop')
        if mv is None and af is None:
            return (lambda: None), size, text
        if mv is None:
            def fn():
                af()
            return fn, size, text
        if af is None:
            def fn():
                for it in mv():
                    it[0](*it[1:])
            return fn, size, text
        def fn():
            pend = mv(); af()
            for it in pend:
                it[0](*it[1:])
        return fn, size, text

    def jump(self, a):
        self.pc = a & M24; self.cycles += 2; return True

    def call(self, ret, a):
        self.stack.append(ret); self.pc = a & M24; self.cycles += 2; return True

    def c_np(self, pc, w, n):
        top = w >> 16; mid = w >> 8 & 255; lo = w & 255
        if w == 0:
            return (lambda: None), 1, 'nop'
        if w == 0x00000C:
            def fn():
                self.pc = self.stack.pop(); self.cycles += 2; return True
            return fn, 1, 'rts'
        if w == 0x00008C:
            def fn():
                self.ls, self.la, self.lc = self.loops.pop()
            return fn, 1, 'enddo'
        if top == 0 and lo & 0xFC in (0xB8, 0xF8):
            ee = lo & 3; isor = lo & 0x40
            def fn():
                if ee == 1:
                    sr = self.get('sr'); self.set('sr', sr | mid if isor else sr & (mid | 0xFF00))
            return fn, 1, ('ori' if isor else 'andi') + ' #$%02x,%s' % (mid, ['mr', 'ccr', 'com', 'eom'][ee])
        if w & 0xFFFFFE == 0x000008 or w & 0xFFFFFE == 0x00000A:
            d = 'ab'[w & 1]; v = 1 << 24 if False else 1
            sub = w & 2
            def fn():
                self.addsub(d, 1, bool(sub))
            return fn, 1, ('dec ' if sub else 'inc ') + d
        if top == 1 and mid & 0xC0 == 0x40:  # immediate ALU, MPYI family
            ii = mid & 0x3F; d = 'ab'[lo >> 3 & 1]; k = lo & 7
            if mid == 0x41 and lo & 0xC0 == 0xC0:
                q = QQ[lo >> 4 & 3]; neg = bool(lo & 4); kind = lo & 3; imm = n
                def fn():
                    p = (s24(getattr(self, q)) * s24(imm)) << 1
                    if neg:
                        p = -p
                    o = s56(getattr(self, d)) if kind & 2 else 0
                    r = (o + p) & M56
                    if kind & 1:
                        r = self.rnd(r)
                    setattr(self, d, r); self.flags(r)
                return fn, 2, '%s %s#$%06x,%s,%s' % (['mpyi', 'mpyri', 'maci', 'macri'][kind], '-' if neg else '', imm, q, d)
            if lo & 0xC0 == 0xC0 and ii == 0:
                imm = n; size = 2; it = '#>$%06x' % n
            elif lo & 0xC0 == 0x80:
                imm = ii; size = 1; it = '#$%02x' % ii
            else:
                raise Unsupported('imm alu %06x' % w)
            nm = {0: 'add', 2: 'or', 3: 'eor', 4: 'sub', 5: 'cmp', 6: 'and'}.get(k)
            if nm is None:
                raise Unsupported('imm alu %06x' % w)
            aligned = ((imm | 0xFFFF000000 if imm & 0x800000 else imm) << 24) & M56 if size == 2 else imm << 24
            if k == 0:
                def fn(): self.addsub(d, aligned)
            elif k == 4:
                def fn(): self.addsub(d, aligned, True)
            elif k == 5:
                def fn(): self.cmp(d, aligned)
            else:
                op = {2: lambda a, b: a | b, 3: lambda a, b: a ^ b, 6: lambda a, b: a & b}[k]
                def fn(): self.logic(d, op, imm)
            return fn, size, '%s %s,%s' % (nm, it, d)
        if w & 0xFFFFC7 == 0x018040:  # DIV
            s = JJ[lo >> 4 & 3]; d = 'ab'[lo >> 3 & 1]
            def fn():
                self.div(d, getattr(self, s))
            return fn, 1, 'div %s,%s' % (s, d)
        if top == 1 and w & 0xFFFF80 in (0x012680, 0x012780):  # MACsu/uu, MPYsu/uu
            q = QQQQ[lo & 15]; neg = bool(lo & 0x10); d = 'ab'[lo >> 5 & 1]; uu = bool(lo & 0x40); acc = w & 0xFFFF80 == 0x012680
            def fn():
                a = getattr(self, q[0]); a = a if uu else s24(a); p = (a * getattr(self, q[1])) << 1
                if neg:
                    p = -p
                o = s56(getattr(self, d)) if acc else 0
                r = (o + p) & M56; setattr(self, d, r); self.flags(r)
            return fn, 1, '%s%s %s,%s,%s' % ('mac' if acc else 'mpy', 'uu' if uu else 'su', q[0], q[1], d)
        if top == 1 and w & 0xFFFC80 == 0x012480:  # DMAC ss/su/uu: 0x012480, 0x012580, 0x0125C0
            q = QQQQ[lo & 15]; neg = bool(lo & 0x10); d = 'ab'[lo >> 5 & 1]; kind = (w >> 8 & 3, w >> 6 & 1)
            nm = {(0, 0): 'ss', (1, 0): 'su', (1, 1): 'uu'}.get(kind)
            if nm is None:
                raise Unsupported('dmac %06x' % w)
            def fn():
                a = getattr(self, q[0]); c = getattr(self, q[1])
                if nm != 'uu':
                    a = s24(a)
                if nm == 'ss':
                    c = s24(c)
                p = (a * c) << 1
                if neg:
                    p = -p
                r = ((s56(getattr(self, d)) >> 24) + p) & M56; setattr(self, d, r); self.flags(r)
            return fn, 1, 'dmac%s %s,%s,%s' % (nm, q[0], q[1], d)
        if top == 1 and mid & 0xE0 == 0 and lo & 0xC3 in (0xC0, 0xC1, 0xC2, 0xC3):  # MPY/MAC S,#n,D
            sh = mid & 31; q = QQ[lo >> 4 & 3]; d = 'ab'[lo >> 3 & 1]; neg = bool(lo & 4); kind = lo & 3
            raise Unsupported('mpy #n %06x' % w)
        if top in (2, 3) and lo & 0x80:  # MOVE X/Y:(Rn+aa)  0000001a aaaaaRRR 1a?WDDDD
            r = mid & 7; aa = (w >> 11 & 63) << 1 | lo >> 6 & 1
            if aa & 0x40:
                aa -= 128
            rg = REG6.get(lo & 15); mem = self.y if lo & 0x20 else self.x; sp = 'y' if lo & 0x20 else 'x'
            if not rg:
                raise Unsupported('move disp %06x' % w)
            if lo & 0x10:
                def fn():
                    self.set(rg, mem.get((self.r[r] + aa) & M24, 0))
                return fn, 1, 'move %s:(r%d%+d),%s' % (sp, r, aa, rg)
            def fn():
                mem[(self.r[r] + aa) & M24] = self.get(rg)
            return fn, 1, 'move %s,%s:(r%d%+d)' % (rg, sp, r, aa)
        if top in (2, 3):  # Tcc
            cc = mid >> 4
            if top == 2 and mid & 8:
                rs = mid & 7; rd = lo & 7
                def fn():
                    if self.cond(cc):
                        self.r[rd] = self.r[rs]
                return fn, 1, 't%s r%d,r%d' % (COND[cc], rs, rd)
            j = lo >> 4 & 7; d = 'ab'[lo >> 3 & 1]; s = 'ba'[lo >> 3 & 1]
            if j == 0:
                get = lambda: getattr(self, s); st = s
            elif j >= 4:
                rn = ['x0', 'y0', 'x1', 'y1'][j - 4]; get = lambda: self.src(rn); st = rn
            else:
                raise Unsupported('tcc %06x' % w)
            if top == 3:
                rs = mid & 7; rd = lo & 7
                def fn():
                    if self.cond(cc):
                        setattr(self, d, get()); self.r[rd] = self.r[rs]
                return fn, 1, 't%s %s,%s r%d,r%d' % (COND[cc], st, d, rs, rd)
            def fn():
                if self.cond(cc):
                    setattr(self, d, get())
            return fn, 1, 't%s %s,%s' % (COND[cc], st, d)
        if top == 4:
            if mid & 0xC0 == 0:  # LUA (Rn+aa)
                r = mid & 7; aa = (mid >> 3 & 7) << 4 | lo >> 4 & 15
                if aa & 0x40:
                    aa -= 128
                d = lo & 15; nm = ('r%d' if d < 8 else 'n%d') % (d & 7)
                def fn():
                    # Uses the modifier: P-I resonators rely on it, R4=$65, M4=2: lua (r4+6) gives $68, the next coefficient group.
                    keep = self.r[r]; self.step_r(r, aa); v = self.r[r]; self.r[r] = keep
                    self.set(nm, v)
                return fn, 1, 'lua (r%d%+d),%s' % (r, aa, nm)
            if mid & 0xE0 == 0x40 and lo & 0xE0 == 0:  # LUA ea
                mode = mid >> 3 & 3; r = mid & 7; nm = REG6[16 + (lo & 31) if (lo & 31) < 8 else 24 + (lo & 7)]
                nm = REG6.get(lo & 31) or nm
                dd = {0: -1, 1: 1, 2: -1, 3: 1}[mode]
                usen = mode < 2; mname = ['(r%d)-n%d', '(r%d)+n%d', '(r%d)-', '(r%d)+'][mode]
                def fn():
                    keep = self.r[r]; self.step_r(r, dd * (s24(self.n[r]) if usen else 1)); v = self.r[r]; self.r[r] = keep
                    self.set(nm, v)
                return fn, 1, 'lua %s,%s' % (mname % ((r, r) if usen else (r,)), nm)
            if lo & 0xE0 == 0xA0:
                rg = REG6.get(mid & 0x3F); c = REG6.get(32 + (lo & 31))
                if not rg or not c:
                    raise Unsupported('movec %06x' % w)
                if mid & 0x80:  # 04 11xxxxxx: reg6 -> control
                    def fn():
                        self.set(c, self.get(rg))
                    return fn, 1, 'movec %s,%s' % (rg, c)
                def fn():
                    self.set(rg, self.get(c))
                return fn, 1, 'movec %s,%s' % (c, rg)
        if top == 5:
            if lo & 0x20:
                c = REG6.get(32 + (lo & 31))
                if not c:
                    raise Unsupported('movec %06x' % w)
                if lo & 0xE0 == 0xA0 and mid < 0x80 and False:
                    pass
                if lo & 0xE0 == 0xA0:  # immediate
                    def fn():
                        self.set(c, mid)
                    return fn, 1, 'movec #$%02x,%s' % (mid, c)
                mem = self.y if lo & 0x40 else self.x; sp = 'y' if lo & 0x40 else 'x'
                read = bool(mid & 0x80)
                if mid & 0x40:
                    mode, r = mid >> 3 & 7, mid & 7
                    if mode == 6 and r == 4:
                        def fn():
                            self.set(c, n)
                        return fn, 2, 'movec #>$%06x,%s' % (n, c)
                    if mode == 6:
                        def fn():
                            if read: self.set(c, mem.get(n, 0))
                            else: mem[n] = self.get(c)
                        return fn, 2, 'movec %s:>$%06x' % (sp, n)
                    eaf, t = self.ea_fn(mode, r)
                    def fn():
                        a = eaf()
                        if read: self.set(c, mem.get(a, 0))
                        else: mem[a] = self.get(c)
                    return fn, 1, 'movec %s:%s,%s' % (sp, t, c)
                aa = mid & 0x3F
                def fn():
                    if read: self.set(c, mem.get(aa, 0))
                    else: mem[aa] = self.get(c)
                return fn, 1, 'movec %s:$%02x,%s' % (sp, aa, c)
            d = (mid & 3) << 5 | lo >> 1 & 0x10 | lo & 15
            d = ((mid & 3) << 7) | ((lo >> 6 & 3) << 5) | (lo & 31)
            # 9-bit displacement: aaaa at bits 9..6, a at bits 4..0 of the word
            d = (w >> 6 & 15) << 5 | lo & 31
            if d & 0x100:
                d -= 512
            kind = mid & 0x0C; cc = mid >> 4; tgt = (pc + d) & M24
            if kind == 0x04:
                def fn():
                    if self.cond(cc):
                        return self.jump(tgt)
                return fn, 1, 'b%s <$%06x' % (COND[cc], tgt)
            if kind == 0x0C:
                if mid >> 4 == 0:
                    def fn():
                        return self.jump(tgt)
                    return fn, 1, 'bra <$%06x' % tgt
            if kind == 0x08 and mid >> 4 == 0:
                def fn():
                    return self.call(pc + 1, tgt)
                return fn, 1, 'bsr <$%06x' % tgt
            if kind == 0x00:
                def fn():
                    if self.cond(cc):
                        return self.call(pc + 1, tgt)
                return fn, 1, 'bs%s <$%06x' % (COND[cc], tgt)
            raise Unsupported('branch %06x' % w)
        if top == 7:  # MOVEM: 0000 0111 W1MMMRRR 10dddddd / W0aaaaaa 00dddddd
            rg = REG6.get(lo & 0x3F); read = bool(mid & 0x80)
            if not rg or lo & 0x40:
                raise Unsupported('movem %06x' % w)
            if mid & 0x40:
                mode, r = mid >> 3 & 7, mid & 7
                if mode == 6:
                    eaf = lambda: n; t = '>$%06x' % n; size = 2
                else:
                    eaf, t = self.ea_fn(mode, r); size = 1
            else:
                aa = mid & 0x3F; eaf = lambda: aa; t = '$%02x' % aa; size = 1
            def fn():
                a = eaf()
                if read:
                    self.set(rg, self.p.get(a, 0))
                else:
                    self.p[a] = self.get(rg); self.cache.clear()
            return fn, size, ('movem p:%s,%s' % (t, rg) if read else 'movem %s,p:%s' % (rg, t))
        if top == 6:
            return self.c_loop(pc, w, n)
        if top in (0x0A, 0x0B):
            return self.c_ab(pc, w, n)
        if top == 0x0C:
            if w >> 12 == 0x0C0:
                t = w & 0xFFF
                def fn():
                    return self.jump(t)
                return fn, 1, 'jmp <$%03x' % t
            if w & 0xFFFF00 in (0x0C1C00, 0x0C1D00):
                sh = lo >> 1 & 63; s = 'ab'[lo >> 7 & 1]; d = 'ab'[lo & 1]; left = bool(w & 0x100)
                def fn():
                    self.shift(s, d, sh, left)
                return fn, 1, '%s #%d,%s,%s' % ('asl' if left else 'asr', sh, s, d)
            if w & 0xFFFFC0 in (0x0C1E80, 0x0C1EC0):
                sh = lo >> 1 & 31; d = 'ab'[lo & 1]; left = lo & 0x40 == 0
                def fn():
                    self.lshift(d, sh, left)
                return fn, 1, '%s #%d,%s' % ('lsl' if left else 'lsr', sh, d)
            if w & 0xFFFFE0 in (0x0C1E40, 0x0C1E60):
                sr = ['?', '?', 'a1', 'b1', 'x0', 'y0', 'x1', 'y1'][lo >> 1 & 7]; s = 'ab'[lo >> 4 & 1]; d = 'ab'[lo & 1]; left = lo & 0x20 == 0
                if sr == '?':
                    raise Unsupported('shift reg')
                def fn():
                    self.shift(s, d, self.get(sr) & 63, left)
                return fn, 1, '%s %s,%s,%s' % ('asl' if left else 'asr', sr, s, d)
            if w & 0xFFFFF0 in (0x0C1E10, 0x0C1E30):
                sr = ['?', '?', 'a1', 'b1', 'x0', 'y0', 'x1', 'y1'][lo >> 1 & 7]; d = 'ab'[lo & 1]; left = lo & 0x20 == 0
                if sr == '?':
                    raise Unsupported('shift reg')
                def fn():
                    self.lshift(d, self.get(sr) & 31, left)
                return fn, 1, '%s %s,%s' % ('lsl' if left else 'lsr', sr, d)
            if w & 0xFFFFFC == 0x0C1E00:     # CLB S,D: D1 = 9 - leading identical bits of S (0 when S is 0)
                s = 'ab'[lo >> 1 & 1]; d = 'ab'[lo & 1]
                def fn():
                    v = getattr(self, s); k = 0
                    if v:
                        top_bit = v >> 55 & 1
                        while k < 56 and (v >> (55 - k) & 1) == top_bit:
                            k += 1
                    r = (9 - k if v else 0) << 24 & M56
                    setattr(self, d, r); self.flags(r)
                return fn, 1, 'clb %s,%s' % (s, d)
            if w & 0xFFFFF0 == 0x0C1E20:     # NORMF S,D: S>0 shifts D right, S<0 left
                sr = ['?', '?', 'a1', 'b1', 'x0', 'y0', 'x1', 'y1'][lo >> 1 & 7]; d = 'ab'[lo & 1]
                if sr == '?':
                    raise Unsupported('normf')
                def fn():
                    k = s24(self.get(sr)); self.shift(d, d, abs(k), k < 0)
                return fn, 1, 'normf %s,%s' % (sr, d)
            if w & 0xFF8000 == 0x0C8000:
                return self.c_brbit(pc, w, n)
            raise Unsupported('%06x' % w)
        if top == 0x0D:
            if w >> 12 == 0x0D0:
                t = w & 0xFFF
                def fn():
                    return self.call(pc + 1, t)
                return fn, 1, 'jsr <$%03x' % t
            if w == 0x0D10C0:
                t = (pc + n) & M24
                def fn():
                    return self.jump(t)
                return fn, 2, 'bra >$%06x' % t
            if w == 0x0D1080:
                t = (pc + n) & M24
                def fn():
                    return self.call(pc + 2, t)
                return fn, 2, 'bsr >$%06x' % t
            if w & 0xFFFFF0 == 0x0D1040:
                cc = lo & 15; t = (pc + n) & M24
                def fn():
                    if self.cond(cc):
                        return self.jump(t)
                return fn, 2, 'b%s >$%06x' % (COND[cc], t)
            if w & 0xFFFFF0 == 0x0D1000:
                cc = lo & 15; t = (pc + n) & M24
                def fn():
                    if self.cond(cc):
                        return self.call(pc + 2, t)
                return fn, 2, 'bs%s >$%06x' % (COND[cc], t)
            if w & 0xFFF800 == 0x0D1800:
                r = mid & 7
                raise Unsupported('branch Rn')
            if w & 0xFF8000 == 0x0D8000:
                return self.c_brbit(pc, w, n)
            raise Unsupported('%06x' % w)
        if top == 0x0E:
            cc = mid >> 4; t = w & 0xFFF
            def fn():
                if self.cond(cc):
                    return self.jump(t)
            return fn, 1, 'j%s <$%03x' % (COND[cc], t)
        if top == 0x0F:
            cc = mid >> 4; t = w & 0xFFF
            def fn():
                if self.cond(cc):
                    return self.call(pc + 1, t)
            return fn, 1, 'js%s <$%03x' % (COND[cc], t)
        raise Unsupported('%06x' % w)

    def c_brbit(self, pc, w, n):
        """BRCLR/BRSET (0x0C) and BSCLR/BSSET (0x0D) on ea, short address or register."""
        mid = w >> 8 & 255; lo = w & 255; b = lo & 31; sub = w >> 16 == 0x0D
        sets = bool(lo & 0x20); t = (pc + n) & M24
        if mid & 0xC0 == 0xC0 and lo & 0x80:
            rg = REG6.get(mid & 0x3F); get = lambda: self.get(rg); text = rg
        elif mid & 0xC0 == 0xC0:
            raise Unsupported('brbit pp')
        else:
            mem = self.y if lo & 0x40 else self.x
            if lo & 0x80:
                aa = mid & 0x3F; get = lambda: mem.get(aa, 0); text = '$%02x' % aa
            else:
                eaf, tx = self.ea_fn(mid >> 3 & 7, mid & 7); get = lambda: mem.get(eaf(), 0); text = tx
        def fn():
            v = get() >> b & 1
            self.c = v
            if v == (1 if sets else 0):
                return self.call(pc + 2, t) if sub else self.jump(t)
        return fn, 2, '%s%s #%d,%s,$%06x' % ('bs' if sub else 'br', 'set' if sets else 'clr', b, text, t)

    def c_loop(self, pc, w, n):
        mid = w >> 8 & 255; lo = w & 255
        if lo & 0x80:  # immediate
            cnt = mid | (lo & 15) << 8; kind = lo >> 4 & 7  # 0 do, 1 dor, 2 rep
            src = lambda: cnt; st = '#%d' % cnt
        else:
            kind = lo >> 4 & 3
            hi2 = mid >> 6
            mem = self.y if lo & 0x40 else self.x; sp = 'y' if lo & 0x40 else 'x'
            if hi2 == 3:
                rg = REG6.get(mid & 0x3F); src = lambda: self.get(rg); st = rg
            elif hi2 == 1:
                eaf, tx = self.ea_fn(mid >> 3 & 7, mid & 7); src = lambda: mem.get(eaf(), 0); st = sp + ':' + tx
            elif hi2 == 0:
                aa = mid & 0x3F; src = lambda: mem.get(aa, 0); st = '%s:$%02x' % (sp, aa)
            else:
                raise Unsupported('loop %06x' % w)
        if kind == 2:
            inner, isize, itext = self.fetch(pc + 1)
            def fn():
                c = src() & 0xFFFF or 65536
                for _i in range(c):
                    inner()
                self.cycles += c
            return fn, 1 + isize, 'rep %s ; %s' % (st, itext)
        la = n if kind == 0 else (pc + n) & M24
        def fn():
            c = src() & 0xFFFF or 65536
            self.loops.append((self.ls, self.la, self.lc))
            self.ls = pc + 2; self.la = la; self.lc = c
            self.pc = pc + 2; self.cycles += 4
            return True
        return fn, 2, '%s %s,$%06x' % ('do' if kind == 0 else 'dor', st, la)

    def c_ab(self, pc, w, n):
        top = w >> 16; mid = w >> 8 & 255; lo = w & 255
        # MOVE X/Y:(Rn+xxxx)
        if w & 0xFEF880 == 0x0A7080:
            r = mid & 7; rg = REG6.get(lo & 0x3F); mem = self.y if top == 0x0B else self.x; sp = 'y' if top == 0x0B else 'x'; read = bool(lo & 0x40)
            if not rg:
                raise Unsupported('move disp %06x' % w)
            if read:
                def fn():
                    self.set(rg, mem.get((self.r[r] + n) & M24, 0))
                return fn, 2, 'move %s:(r%d+>$%06x),%s' % (sp, r, n, rg)
            def fn():
                mem[(self.r[r] + n) & M24] = self.get(rg)
            return fn, 2, 'move %s,%s:(r%d+>$%06x)' % (rg, sp, r, n)
        # JMP/Jcc/JSR/JScc on ea or absolute long
        if mid & 0xC0 == 0xC0 and lo & 0xD0 == 0x80 and lo & 0xE0 in (0x80, 0xA0):
            mode, r = mid >> 3 & 7, mid & 7; sub = top == 0x0B; cc = lo & 15 if lo & 0x20 else None
            if mode == 6 and r == 0:
                t = n; size = 2; target = lambda: t; text = '>$%06x' % n
            else:
                target, text = self.ea_fn(mode, r); size = 1
            nm = ('js' if sub else 'j') + (COND[cc] if cc is not None else ('r' if sub else 'mp'))
            def fn():
                if cc is None or self.cond(cc):
                    a = target()
                    return self.call(pc + size, a) if sub else self.jump(a)
            return fn, size, '%s %s' % (nm, text)
        # bit operations
        k = lo >> 5 & 7; b = lo & 31
        if mid & 0xC0 == 0xC0:
            rg = REG6.get(mid & 0x3F)
            if not rg:
                raise Unsupported('bit reg %06x' % w)
            get = lambda: self.get(rg); put = lambda v: self.set(rg, v); text = rg
            opk = lo >> 5 & 7
            jump = opk in (0, 1)
            code = {(0x0A, 2): 'bclr', (0x0A, 3): 'bset', (0x0B, 2): 'bchg', (0x0B, 3): 'btst', (0x0A, 0): 'jclr', (0x0A, 1): 'jset', (0x0B, 0): 'jsclr', (0x0B, 1): 'jsset'}.get((top, opk))
        elif mid & 0xC0 == 0x80:
            raise Unsupported('bit pp %06x' % w)
        else:
            mem = self.y if lo & 0x40 else self.x; sp = 'y' if lo & 0x40 else 'x'
            if mid & 0x40:
                eaf, tx = self.ea_fn(mid >> 3 & 7, mid & 7)
            else:
                aa = mid & 0x3F; eaf = lambda: aa; tx = '$%02x' % aa
            addr = [0]
            def get():
                addr[0] = eaf(); return mem.get(addr[0], 0)
            def put(v):
                mem[addr[0]] = v & M24
            text = sp + ':' + tx
            bit5 = lo >> 5 & 1; jump = bool(lo & 0x80)
            code = {(0x0A, 0): 'bclr', (0x0A, 1): 'bset', (0x0B, 0): 'bchg', (0x0B, 1): 'btst'}[(top, bit5)] if not jump else {(0x0A, 0): 'jclr', (0x0A, 1): 'jset', (0x0B, 0): 'jsclr', (0x0B, 1): 'jsset'}[(top, bit5)]
        if code is None:
            raise Unsupported('bit %06x' % w)
        if code[0] == 'j':
            sub = code.startswith('js'); want = 1 if code.endswith('set') else 0
            def fn():
                v = get() >> b & 1; self.c = v
                if v == want:
                    return self.call(pc + 2, n) if sub else self.jump(n)
            return fn, 2, '%s #%d,%s,$%06x' % (code, b, text, n)
        def fn():
            v = get(); self.c = v >> b & 1
            if code == 'bclr':
                put(v & ~(1 << b))
            elif code == 'bset':
                put(v | 1 << b)
            elif code == 'bchg':
                put(v ^ 1 << b)
        return fn, 1, '%s #%d,%s' % (code, b, text)

    def shift(self, s, d, sh, left):
        v = getattr(self, s)
        if sh == 0:
            r = v; self.c = 0; self.v = 0
        elif left:
            self.c = v >> (56 - sh) & 1 if sh <= 56 else 0
            r = v << sh & M56
            self.v = 0 if s56(r) >> sh == s56(v) else 1
        else:
            self.c = v >> (sh - 1) & 1
            r = s56(v) >> sh & M56; self.v = 0
        setattr(self, d, r); self.flags(r)

    def lshift(self, d, sh, left):
        v = getattr(self, d); h = v >> 24 & M24
        if sh:
            if left:
                self.c = h >> (24 - sh) & 1; h = h << sh & M24
            else:
                self.c = h >> (sh - 1) & 1; h >>= sh
        else:
            self.c = 0
        setattr(self, d, v & ~(M24 << 24) | h << 24); self.logic_flags(h)

    def div(self, d, s):
        v = getattr(self, d); differ = (v >> 55 & 1) != (s >> 23 & 1)
        shifted = (v << 1 | self.c) & M56
        al = ((s | 0xFFFF000000 if s & 0x800000 else s) << 24) & M56
        res = (shifted + al if differ else shifted - al) & M56
        self.c = 1 - (res >> 55 & 1)
        setattr(self, d, res)

    # ---- running
    def fetch(self, pc):
        e = self.cache.get(pc)
        if e is None:
            try:
                e = self.compile(pc)
            except Unsupported as ex:
                raise Unsupported('at P:%06x word %06x: %s' % (pc, self.p.get(pc, 0), ex))
            self.cache[pc] = e
        return e

    def disasm(self, pc):
        """(text, size) for one instruction, without touching state beyond the closure build."""
        try:
            e = self.compile(pc)
            return e[2], (1 if e[2].startswith('rep ') else e[1])
        except (Unsupported, KeyError, IndexError) as ex:
            return '.word %06x' % self.p.get(pc, 0), 1

    def run(self, entry, max_steps=2000000):
        """Call `entry` as a subroutine; returns when its RTS is reached."""
        sentinel = 0xFFFFFE
        self.stack.append(sentinel); self.pc = entry; steps = 0
        fetch = self.fetch; cache = self.cache
        while self.pc != sentinel:
            pc = self.pc
            hook = self.hooks.get(pc)
            if hook:
                hook(self); self.pc = self.stack.pop(); continue
            e = cache.get(pc) or fetch(pc)
            jumped = e[0]()
            self.cycles += e[1]
            steps += 1
            if not jumped:
                nxt = pc + e[1]
                if self.loops or self.la != M24:
                    if nxt - 1 == self.la:
                        if self.lc > 1:
                            self.lc -= 1; nxt = self.ls
                        else:
                            self.ls, self.la, self.lc = self.loops.pop()
                self.pc = nxt
            elif pc + e[1] - 1 == self.la and self.pc == pc + e[1]:
                pass
            if steps > max_steps:
                raise RuntimeError('too many steps from P:%06x, pc %06x' % (entry, self.pc))
        self.steps += steps
        return steps
