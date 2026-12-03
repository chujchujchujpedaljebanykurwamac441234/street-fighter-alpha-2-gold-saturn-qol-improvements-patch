"""
Tiny SH-2 (big-endian) text assembler for Saturn romhacks.

    from sh2asm import assemble
    blobs = assemble({0x06066B90: SRC_B, 0x06066AFC: SRC_A}, extra_labels={'X': 0x06001234})
    # -> {org: bytes}; labels are shared between all blobs

Syntax: one instruction per line, ';' comments, 'name:' labels.
Directives: .align 4 | .word v,... | .long v_or_label,... | .byte v,... | .ascii "txt"
PC-relative loads: mov.l LABEL,rN / mov.w LABEL,rN / mova LABEL,r0.
Branches: bra/bsr/bt/bf/bt/s/bf/s LABEL.
Numbers: 12, -3, 0x1F, 'A'.
"""
import re, struct

R = lambda s: int(s.strip().lower().lstrip('r'))

def _num(s, labels=None):
    s = s.strip()
    if s.startswith('#'): s = s[1:]
    if len(s) == 3 and s[0] == s[2] == "'": return ord(s[1])
    if labels is not None and s in labels: return labels[s]
    return int(s, 0)

def _isreg(s): return re.fullmatch(r'r(1[0-5]|[0-9])', s.strip().lower()) is not None

class _Blob:
    def __init__(self, org): self.org = org; self.buf = bytearray(); self.fix = []
    @property
    def pc(self): return self.org + len(self.buf)

def assemble(sources, extra_labels=None):
    labels = dict(extra_labels or {})
    blobs = {}
    for org, src in sources.items():
        b = _Blob(org); blobs[org] = b
        for ln, raw in enumerate(src.splitlines(), 1):
            line = raw.split(';')[0].strip()
            while True:
                m = re.match(r'^([A-Za-z_][\w]*):\s*(.*)$', line)
                if not m: break
                assert m.group(1) not in labels, 'duplicate label ' + m.group(1)
                labels[m.group(1)] = b.pc; line = m.group(2).strip()
            if not line: continue
            try:
                _one(b, line)
            except Exception as e:
                raise SyntaxError('%08X line %d: %r: %s' % (b.pc, ln, raw, e))
    out = {}
    for org, b in blobs.items():
        for off, pc, kind, arg in b.fix:
            if kind == 'long':
                struct.pack_into('>I', b.buf, off, _num(arg, labels) & 0xFFFFFFFF); continue
            t = labels[arg]
            if kind in ('bra', 'bsr'):
                d = (t - (pc + 4)) // 2; assert -2048 <= d < 2048, arg
                op = (0xA000 if kind == 'bra' else 0xB000) | (d & 0xFFF)
            elif kind in ('bt', 'bf', 'bt/s', 'bf/s'):
                d = (t - (pc + 4)) // 2; assert -128 <= d < 128, arg
                op = {'bt': 0x8900, 'bf': 0x8B00, 'bt/s': 0x8D00, 'bf/s': 0x8F00}[kind] | (d & 0xFF)
            elif kind[0] == 'movw':
                assert t % 2 == 0; d = (t - (pc + 4)) // 2; assert 0 <= d < 256, (arg, d)
                op = 0x9000 | kind[1] << 8 | d
            else:  # movl / mova
                assert t % 4 == 0, arg; d = (t - ((pc & ~3) + 4)) // 4; assert 0 <= d < 256, (arg, d)
                op = (0xC700 if kind == 'mova' else 0xD000 | kind[1] << 8) | d
            struct.pack_into('>H', b.buf, off, op)
        out[org] = bytes(b.buf)
    return out, labels

def _one(b, line):
    def w(v): b.buf.extend(struct.pack('>H', v & 0xFFFF))
    def ref(kind, arg): b.fix.append((len(b.buf), b.pc, kind, arg)); w(0)
    m = re.match(r'^(\S+)\s*(.*)$', line); op = m.group(1).lower(); args = m.group(2).strip()
    ops = [a.strip() for a in re.split(r',(?![^()]*\))', args)] if args else []
    if op == '.align':
        n = int(ops[0])
        while b.pc % n: w(0x0009)
        return
    if op == '.word':
        for a in ops: w(_num(a))
        return
    if op == '.byte':
        for a in ops: b.buf.append(_num(a) & 0xFF)
        return
    if op == '.ascii':
        b.buf.extend(re.match(r'^"(.*)"$', args).group(1).encode('ascii')); return
    if op == '.long':
        for a in ops:
            b.fix.append((len(b.buf), b.pc, 'long', a)); b.buf.extend(b'\0\0\0\0')
        return
    simple = {'rts': 0x000B, 'nop': 0x0009, 'clrt': 0x0008, 'sett': 0x0018}
    if op in simple: w(simple[op]); return
    if op in ('bra', 'bsr', 'bt', 'bf', 'bt/s', 'bf/s'): ref(op, ops[0]); return
    if op in ('jsr', 'jmp'):
        w((0x400B if op == 'jsr' else 0x402B) | R(ops[0].lstrip('@')) << 8); return
    one_reg = {'shll': 0x4000, 'shlr': 0x4001, 'shal': 0x4020, 'shar': 0x4021,
               'shll2': 0x4008, 'shlr2': 0x4009, 'shll8': 0x4018, 'shlr8': 0x4019,
               'shll16': 0x4028, 'shlr16': 0x4029, 'dt': 0x4010, 'cmp/pz': 0x4011,
               'cmp/pl': 0x4015, 'rotl': 0x4004, 'rotr': 0x4005, 'movt': 0x0029}
    if op in one_reg: w(one_reg[op] | R(ops[0]) << 8); return
    if op == 'sts.l' and ops == ['pr', '@-r15']: w(0x4F22); return
    if op == 'lds.l' and ops == ['@r15+', 'pr']: w(0x4F26); return
    if op == 'sts': w({'macl': 0x001A, 'mach': 0x000A, 'pr': 0x002A}[ops[0]] | R(ops[1]) << 8); return
    two_reg = {'add': 0x300C, 'sub': 0x3008, 'cmp/eq': 0x3000, 'cmp/hs': 0x3002, 'cmp/ge': 0x3003,
               'cmp/hi': 0x3006, 'cmp/gt': 0x3007, 'tst': 0x2008, 'and': 0x2009, 'xor': 0x200A,
               'or': 0x200B, 'extu.b': 0x600C, 'extu.w': 0x600D, 'exts.b': 0x600E,
               'exts.w': 0x600F, 'neg': 0x600B, 'not': 0x6007, 'mulu.w': 0x200E, 'muls.w': 0x200F,
               'swap.b': 0x6008, 'swap.w': 0x6009}
    imm_r0 = {'cmp/eq': 0x8800, 'tst': 0xC800, 'and': 0xC900, 'or': 0xCB00, 'xor': 0xCA00}
    if op in imm_r0 and ops[0].startswith('#'):
        assert ops[1].lower() == 'r0'; w(imm_r0[op] | (_num(ops[0]) & 0xFF)); return
    if op == 'add' and ops[0].startswith('#'):
        v = _num(ops[0]); assert -128 <= v < 128; w(0x7000 | R(ops[1]) << 8 | (v & 0xFF)); return
    if op in two_reg and _isreg(ops[0]) and _isreg(ops[1]):
        w(two_reg[op] | R(ops[1]) << 8 | R(ops[0]) << 4); return
    if op == 'mova':
        assert ops[1].lower() == 'r0'; ref('mova', ops[0]); return
    if op == 'mov' and ops[0].startswith('#'):
        v = _num(ops[0]); assert -128 <= v < 256; w(0xE000 | R(ops[1]) << 8 | (v & 0xFF)); return
    if op == 'mov' and _isreg(ops[0]) and _isreg(ops[1]):
        w(0x6003 | R(ops[1]) << 8 | R(ops[0]) << 4); return
    m = re.match(r'^mov\.([bwl])$', op)
    if m:
        sz = 'bwl'.index(m.group(1)); s, d = ops
        if _isreg(d) and re.match(r'^[A-Za-z_]\w*$', s) and not _isreg(s):   # PC-relative label
            assert sz > 0; ref(('movw' if sz == 1 else 'movl', R(d)), s); return
        if _isreg(s) and _isreg(d) is False:
            n = R(s)
            mm = re.match(r'^@(r\d+)$', d, re.I)
            if mm: w(0x2000 | R(mm.group(1)) << 8 | n << 4 | sz); return
            mm = re.match(r'^@-(r\d+)$', d, re.I)
            if mm: w(0x2004 | R(mm.group(1)) << 8 | n << 4 | sz); return
            mm = re.match(r'^@\(r0,(r\d+)\)$', d.replace(' ', ''), re.I)
            if mm: w(0x0004 | R(mm.group(1)) << 8 | n << 4 | sz); return
            mm = re.match(r'^@\((.+),(r\d+)\)$', d.replace(' ', ''), re.I)
            if mm:
                disp = _num(mm.group(1)); rn = R(mm.group(2))
                if sz == 2:
                    assert disp % 4 == 0 and 0 <= disp < 64; w(0x1000 | rn << 8 | n << 4 | disp // 4); return
                assert n == 0, 'mov.b/w Rm,@(disp,Rn) needs r0'
                scale = 1 << sz; assert disp % scale == 0 and 0 <= disp < 16 * scale
                w((0x8000 if sz == 0 else 0x8100) | rn << 4 | disp // scale); return
        if _isreg(d):
            n = R(d)
            mm = re.match(r'^@(r\d+)$', s, re.I)
            if mm: w(0x6000 | n << 8 | R(mm.group(1)) << 4 | sz); return
            mm = re.match(r'^@(r\d+)\+$', s, re.I)
            if mm: w(0x6004 | n << 8 | R(mm.group(1)) << 4 | sz); return
            mm = re.match(r'^@\(r0,(r\d+)\)$', s.replace(' ', ''), re.I)
            if mm: w(0x000C | n << 8 | R(mm.group(1)) << 4 | sz); return
            mm = re.match(r'^@\((.+),(r\d+)\)$', s.replace(' ', ''), re.I)
            if mm:
                disp = _num(mm.group(1)); rm = R(mm.group(2))
                if sz == 2:
                    assert disp % 4 == 0 and 0 <= disp < 64; w(0x5000 | n << 8 | rm << 4 | disp // 4); return
                assert n == 0, 'mov.b/w @(disp,Rm),Rn needs r0'
                scale = 1 << sz; assert disp % scale == 0 and 0 <= disp < 16 * scale
                w((0x8400 if sz == 0 else 0x8500) | rm << 4 | disp // scale); return
    raise ValueError('cannot encode')
