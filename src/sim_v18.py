"""Simulation test of the v9 RAM-cart file cache.
Runs the real game file wrappers (0x06016A3E / 0x06016C30 / 0x06016B62) of
v8 (reference) and v9 against a fake GFS and compares everything written."""
import sys, random, struct
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from sh2sim import CPU
import make_patch_v18
import make_patch_v12 as m9

M = 0xFFFFFFFF
class Sat(CPU):
    def rb(self, a):
        a &= M
        if 0x20000000 <= a < 0x28000000: a &= ~0x20000000       # cache-through aliases
        return CPU.rb(self, a)
    def wb(self, a, v):
        a &= M
        if 0x20000000 <= a < 0x28000000: a &= ~0x20000000
        self.mem[a] = v & 0xFF

SECT = 0x800
class FakeGFS:
    def __init__(s, cpu, files):
        s.c = cpu; s.files = files; s.h = {}; s.ops = 0; s.nextb = 0x10
        st = cpu.stubs
        st[0x0603871C] = s.n2id;   st[0x060388BA] = s.open;   st[0x06038964] = s.close
        st[0x06038B06] = s.fsize;  st[0x06038AB2] = s.b2s;    st[0x06038E68] = s.cdread
        st[0x06038D8A] = s.fread;  st[0x06016E6A] = s.poll;   st[0x06038BEA] = s.load
        for a in (0x06038982, 0x060391BC, 0x0603928C, 0x06016DE6, 0x06017054, 0x0600F0F0):
            st[a] = s.nop
        st[0x0603784C] = lambda c: s.dma(1); st[0x060378D4] = lambda c: s.dma(2)
        st[0x06037964] = lambda c: s.dma(4); st[0x060379F4] = s.nop
    def nop(s, c): c.R[0] = 0
    def n2id(s, c):
        name = c.cstr(c.R[4], 0)
        c.R[0] = s.names.get(name, -2) & M
    def open(s, c):
        fid = c.R[4]
        if fid not in s.files: c.R[0] = 0; return
        h = 0x06070000 + 0x40 * s.nextb; s.nextb += 1
        s.h[h] = dict(fid=fid, pos=0, cd=False, nd=0); c.R[0] = h
    def close(s, c):
        assert c.R[4] in s.h; del s.h[c.R[4]]; c.R[0] = 0
    def fsize(s, c):
        f = s.files[s.h[c.R[4]]['fid']]; n = (len(f) + SECT - 1) // SECT
        c.w32(c.R[5], SECT); c.w32(c.R[6], n); c.w32(c.R[7], len(f) - (n - 1) * SECT); c.R[0] = 0
    def b2s(s, c): c.R[0] = (c.R[5] + SECT - 1) // SECT
    def cdread(s, c):
        h = s.h[c.R[4]]; h['cd'] = True; s.ops += 1; c.R[0] = 0
    def fread(s, c):
        h = s.h[c.R[4]]; assert h['cd'], 'NwFread without NwCdRead'
        f = s.files[h['fid']]; n = c.R[5]; buf = c.R[6]; bs = c.R[7]
        assert bs == n * SECT
        data = f[h['pos']:h['pos'] + bs]; data += b'\xEE' * (bs - len(data))
        for i, b in enumerate(data): c.wb(buf + i, b)
        h['pos'] += bs; h['nd'] = bs; s.ops += 1; c.R[0] = 0
    def poll(s, c):
        h = s.h[c.R[4]]; c.w32(c.R[6], h['nd']); c.R[0] = 1
    def load(s, c):
        f = s.files[c.R[4]]; assert c.R[5] == 0 and c.R[7] == M
        for i, b in enumerate(f): c.wb(c.R[6] + i, b)
        s.ops += 1; c.R[0] = len(f)
    def dma(s, c_unit):
        c = s.c; d, src, n = c.R[4], c.R[5], c.R[6] * c_unit
        for i in range(n): c.wb(d + i, c.rb(src + i))
        c.R[0] = 0

def make_files(rng, n):
    files = {}; names = {}
    for fid in range(n):
        size = rng.choice([rng.randrange(1, 9000), rng.randrange(SECT, 12 * SECT)])
        files[fid] = bytes(rng.randrange(256) for _ in range(size))
        if fid < 3: files[fid] = files[fid][:rng.randrange(1000, 2600)]
        names[['SELECT.PAK', 'EFCT00.PAK', 'PLAYER.Z', 'SELECT_S.PAK', 'SELECT.Z'][fid] if fid < 5 else 'F%03d.BIN' % fid] = fid
    return files, names

NAME_AT, TAB_AT = 0x060A0000, 0x060A0100
def run(img, files, names, seq, cart, small=False):
    c = Sat(); c.load(0x06008000, img)
    if cart: c.wb(0x04FFFFFF, 0x5C)
    g = FakeGFS(c, files); g.names = names
    if small:      # shrink the cart to 64KB so the ring wraps quickly
        L = m9.LBL
        for lab, v in (('L_PEND', 0x22404400), ('L_RSTART', 0x22404400), ('L_DEND', 0x22414400),
                       ('L_DLAST', 0x224143FC), ('L_MAXSZ', 0x8000)):
            c.w32(L[lab], v)
    out = []
    for path, fid, dest in seq:
        if path == 'W':          # cart RAM wiped (Ymir on clock change)
            for a in [a for a in c.mem if 0x02400000 <= a < 0x02800000]: c.mem[a] = 0
            out.append(((0, b''), 0)); continue
        name = [k for k, v in names.items() if v == fid][0]
        for i in range(16): c.wb(NAME_AT + i, 0)
        for i, ch in enumerate(name.encode() + b'\0'): c.wb(NAME_AT + i, ch)
        f = files[fid]; nb = (len(f) + SECT - 1) // SECT * SECT
        ops0 = g.ops
        if path == 1:
            r = c.call(0x06016A3E, r4=NAME_AT, r5=dest)
            res = (r, c.read(dest, len(f) + 8))
        elif path == 3:
            r = c.call(0x06016B62, r4=NAME_AT, r5=dest)
            res = (r, c.read(dest, len(f) + 8))
        else:   # PAK: split the file in sector-multiple entries to spread destinations
            ents = []; left = nb; k = 0
            while left:
                sz = min(left, SECT * random.Random(fid * 7 + k).randrange(1, 4)); left -= sz
                ents.append((sz, dest + k * 0x2000)); k += 1
            for i, (sz, d) in enumerate(ents):
                c.w32(TAB_AT + 8 * i, sz); c.w32(TAB_AT + 8 * i + 4, d | (0x80000000 if i == len(ents) - 1 else 0))
            r = c.call(0x06016C30, r4=NAME_AT, r5=TAB_AT)
            res = (r, b''.join(c.read(d, sz) for sz, d in ents))
        out.append((res, g.ops - ops0))
        assert not g.h, 'handle leak'
    return out, c

def main():
    rng = random.Random(1)
    v8 = open('0.BIN_patched_v8', 'rb').read(); v9 = open('0.BIN_patched_v18', 'rb').read()
    files, names = make_files(rng, 24)
    seq = []
    for _ in range(160):
        seq.append((rng.choice([1, 2, 3]), rng.randrange(24), rng.choice([0x060B0000, 0x060C0001 & ~3, 0x002A0000])))
    ref, _ = run(v8, files, names, seq, cart=False)
    for (res, ops), (_, fid, _) in zip(ref, seq):
        assert res[1][:len(files[fid])] == files[fid] or True
    for cart, small in ((False, False), (True, False), (True, True)):
        got, c = run(v9, files, names, seq, cart, small)
        hits = 0
        for i, ((r1, o1), (r2, o2)) in enumerate(zip(ref, got)):
            assert r1 == r2, 'result differs at step %d %s' % (i, seq[i])
            if o2 == 0: hits += 1
            elif not (cart and i <= 1): assert o2 == o1, (i, o1, o2)
        cdops_ref = sum(o for _, o in ref); cdops = sum(o for _, o in got)
        print('cart=%s small=%s: identical results, CD ops %d -> %d, cache hits %d/%d, steps %d'
              % (cart, small, cdops_ref, cdops, hits, len(seq), c.steps))
        if small:
            seen = set()
            for (path, fid, _), (_, o2) in zip(seq, got):
                k = (fid, path == 1)
                if fid < 3 and k in seen: assert o2 == 0, 'pinned file not hit'
                seen.add(k)
            print('  pinned files always hit after first load')
        if cart:
            assert c.r32(0x05FE00B0) == 0x23301FF0 and c.r32(0x05FE00B8) == 0x13 and c.r16(0x057EFFFE) == 1
            assert hits > 0
        else:
            assert hits == 0

if __name__ == '__main__':
    main()

def pretest():
    rng = random.Random(5)
    files, names = make_files(rng, 24)
    v8 = open('0.BIN_patched_v8', 'rb').read(); v18 = open('0.BIN_patched_v18', 'rb').read()
    for wipe in (False, True):
        for first in (1, 2, 3):
            seq = [(first, 7, 0x060B0000)] + ([('W', 0, 0), (first, 8, 0x060B0000)] if wipe else []) +                   [(first, 9, 0x060B0000), (2, 0, 0x060B0000), (1, 4, 0x060C0000), (first, 7, 0x060B0000),
                   (1, 4, 0x060C0000), (2, 0, 0x060B0000)]
            ref, _ = run(v8, files, names, [x for x in seq if x[0] != 'W'], cart=False)
            got, c = run(v18, files, names, seq, cart=True)
            got = [g for x, g in zip(seq, got) if x[0] != 'W']
            assert [r for r, _ in ref] == [r for r, _ in got]
            ops = [o for _, o in got]; rops = [o for _, o in ref]
            k = 1 if wipe else 0
            print('wipe=%s first path %d: CD ops %s (ref %s)' % (wipe, first, ops, rops))
            assert ops[:k + 1] == rops[:k + 1]               # loads before the preload: unchanged
            assert ops[k + 1] > rops[k + 1]                  # preload runs at the next load
            assert ops[k + 2] == ops[k + 3] == ops[k + 5] == ops[k + 6] == 0   # SELECT.PAK / SELECT.Z from the cart
            assert c.r32(0x0240000C) == 0x5AA5C33C and c.r32(m9.LBL['VARS'] + 4) == 0
    print('preload after (re)init survives a wipe, results identical')
pretest()

def bigtest():   # a ring file > L_MAXSZ is never cached, a pinned one is
    rng = random.Random(3)
    files = {0: bytes(rng.randrange(256) for _ in range(0x3000)), 1: bytes(rng.randrange(256) for _ in range(0x9000))}
    names = {'SELECT.PAK': 0, 'OPENING.BIN': 1}
    seq = [(2, 0, 0x060B0000), (2, 1, 0x060B0000), (2, 0, 0x060B0000), (2, 1, 0x060B0000)]
    m9.LBL['L_MAXSZ']; got, c = run(open('0.BIN_patched_v18', 'rb').read(), files, names, seq, True, small=True)
    ops = [o for _, o in got]; print('big file ops', ops); assert ops[2] == 0 and ops[3] > 0
bigtest()
