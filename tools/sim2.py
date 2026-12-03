import sys
import struct, itertools, random, re
BASE = 0x0600D000
img = bytearray(open(sys.argv[1], 'rb').read())
mem = {}
def rb(a):
    o = a - BASE
    return img[o] if 0 <= o < len(img) else mem.get(a, 0)
def wb(a, v):
    o = a - BASE
    assert not (0 <= o < len(img)), 'write into image %08X' % a
    mem[a] = v & 0xFF
def r16(a): return rb(a) << 8 | rb(a + 1)
def r32(a): return r16(a) << 16 | r16(a + 2)
def w16(a, v): wb(a, v >> 8); wb(a + 1, v)
def w32(a, v): w16(a, v >> 16); w16(a + 2, v)
def sx8(v): v &= 0xFF; return v - 0x100 if v & 0x80 else v
def sx16(v): v &= 0xFFFF; return v - 0x10000 if v & 0x8000 else v
def s32(v): return v - (1 << 32) if v >> 31 else v
def cstr(a):
    s = b''
    while rb(a): s += bytes([rb(a)]); a += 1
    return s.decode()
M = 0xFFFFFFFF

def run(entry, R, stop, stubs={}):
    T = 0; pc = entry; PR = 0xDEAD0000; MACL = 0; delay = None; steps = 0
    while True:
        steps += 1; assert steps < 200000
        if delay is None and pc in stop: return R, pc
        if delay is None and pc in stubs:
            stubs[pc](R); pc = PR; continue
        op = r16(pc); n = (op >> 8) & 15; m = (op >> 4) & 15; nxt = pc + 2; br = None
        if op == 0x0009: pass
        elif op == 0x000B: br = PR
        elif op >> 12 == 0xD: R[n] = r32((pc & ~3) + 4 + (op & 0xFF) * 4)
        elif op >> 8 == 0xC7: R[0] = (pc & ~3) + 4 + (op & 0xFF) * 4
        elif op >> 8 == 0xC9: R[0] &= op & 0xFF
        elif op >> 12 == 0xE: R[n] = sx8(op) & M
        elif op >> 12 == 0x7: R[n] = (R[n] + sx8(op)) & M
        elif op & 0xF00F == 0x6003: R[n] = R[m]
        elif op & 0xF00F == 0x6002: R[n] = r32(R[m])
        elif op & 0xF00F == 0x600E: R[n] = sx8(R[m]) & M
        elif op & 0xF00F == 0x000D: R[n] = sx16(r16((R[0] + R[m]) & M)) & M
        elif op & 0xF00F == 0x000E: R[n] = r32((R[0] + R[m]) & M)
        elif op & 0xF00F == 0x000C: R[n] = sx8(rb((R[0] + R[m]) & M)) & M
        elif op & 0xF00F == 0x0005: w16((R[0] + R[n]) & M, R[m])
        elif op & 0xF00F == 0x0004: wb((R[0] + R[n]) & M, R[m])
        elif op & 0xFF00 == 0x8500: R[0] = sx16(r16((R[m] + (op & 15) * 2) & M)) & M
        elif op & 0xF00F == 0x300C: R[n] = (R[n] + R[m]) & M
        elif op & 0xF00F == 0x3000: T = int(R[n] == R[m])
        elif op & 0xF00F == 0x2008: T = int(R[n] & R[m] == 0)
        elif op & 0xF00F == 0x200F: MACL = (sx16(R[n]) * sx16(R[m])) & M
        elif op & 0xF0FF == 0x001A: R[n] = MACL
        elif op >> 8 == 0x88: T = int(R[0] == (sx8(op) & M))
        elif op & 0xF00F == 0x3003: T = int(s32(R[n]) >= s32(R[m]))
        elif op & 0xF0FF == 0x4000: R[n] = (R[n] << 1) & M
        elif op & 0xF0FF == 0x4008: R[n] = (R[n] << 2) & M
        elif op >> 8 in (0x89, 0x8B):
            if T == (op >> 8 == 0x89): nxt = pc + 4 + sx8(op) * 2
        elif op >> 12 in (0xA, 0xB):
            disp = op & 0xFFF; disp -= 0x1000 if disp & 0x800 else 0; br = pc + 4 + disp * 2
            if op >> 12 == 0xB: PR = pc + 4
        elif op & 0xF0FF == 0x402B: br = R[n]
        else: raise Exception('op %04X at %08X' % (op, pc))
        if delay is not None:
            pc = delay; delay = None; continue
        if br is not None: delay = br
        pc = nxt

CFG = 0x060A427A
BIT = [6, 5, 4, 10, 8, 9, 3, 7]
ACT = [0x100, 0x200, 0x400, 0x1000, 0x2000, 0x4000, 0x4400, 0x2200, 0x40, 0x80]
LBL = {0x0605FE94 + 4 * i: 'XYZABC'[i] for i in range(6)}
LBL.update({0x0605FC20: 'L', 0x0605FC24: 'R'})

def set_cfg(cfg):
    mem.clear()
    for i, x in enumerate(cfg): mem[CFG + i] = x

# 1) mapping builder
bad = 0
for t in range(3000):
    cfg = [random.randrange(10) for _ in range(16)]
    if t == 0: cfg = [0, 1, 2, 3, 4, 5, 6, 8] * 2
    set_cfg(cfg)
    R, pc = run(0x06032CA2, [0] * 16, {0x0600E10C})
    got = [r16(0x060B92F4 + 2 * k) for k in range(32)]
    exp = []
    for p in range(2):
        tb = [0x10, 0x20] + [0] * 9 + [0x8000, 8, 4, 2, 1]
        for b in range(8): tb[BIT[b]] = ACT[cfg[p * 8 + b]]
        exp += tb
    if got != exp or R[4] != 0x060B92F4: bad += 1
    if t == 0:
        orig_default = [0x10, 0x20, 0, 0x4400, 0x400, 0x200, 0x100, 0x40, 0x2000, 0x4000, 0x1000, 0x8000, 8, 4, 2, 1]
        assert got[:16] == orig_default, [hex(x) for x in got[:16]]
print('builder: 3000 cases, mismatches', bad, '(default == original game table: OK)')

# 2) menu assign path
def press(cfg, player, row, bits):
    set_cfg(cfg)
    pad = 0x060A43DE
    w16(pad + 22 * player + 14, bits)
    R = [0] * 16
    R[8] = CFG; R[11] = player; R[12] = pad; R[14] = row; R[15] = 0x060FFF00
    w32(0x060FFF00, player * 8)
    run(0x0603285C, R, {0x0603298A})
    return [rb(CFG + i) for i in range(16)]
MASK = [0x100, 0x200, 0x400, 0x1000, 0x2000, 0x4000, 0x80, 0x40]
bad = 0
for t in range(3000):
    perm = list(range(9)); random.shuffle(perm)
    cfg = perm[:8] + [0, 1, 2, 3, 4, 5, 6, 8]
    player = random.randrange(2); row = random.randrange(9); b = random.randrange(8)
    if player: cfg = cfg[8:] + cfg[:8]
    got = press(cfg, player, row, MASK[b])
    c = cfg[player * 8:player * 8 + 8]
    old = c[b]
    if old != row:
        for k in range(8):
            if c[k] == row: c[k] = old
        c[b] = row
    exp = list(cfg); exp[player * 8:player * 8 + 8] = c
    if got != exp: bad += 1
    assert sorted(got[player*8:player*8+8]) == sorted(set(got[player*8:player*8+8]))  # no duplicates
assert press([0,1,2,3,4,5,6,8]*2, 0, 3, 0) == [0,1,2,3,4,5,6,8]*2   # nothing pressed
print('menu assign: 3000 cases, mismatches', bad)

# 3) draw loops: stub the per-row helper, collect what would be printed
def draw(entry, helper, after, cfg):
    set_cfg(cfg)
    rows = []
    def hstub(R): rows.append((R[4], LBL.get(R[5], cstr(R[5])), cstr(R[6]), LBL.get(R[7], cstr(R[7]))))
    R = [0] * 16; R[15] = 0x060FFF00
    R, pc = run(entry, R, {after}, {helper: hstub})
    assert R[15] == 0x060FFF08
    return rows, R
cfg = [0, 1, 2, 3, 4, 5, 6, 8] + [6, 7, 8, 0, 1, 2, 3, 4]
for name, e, h, a in (('OPTION', 0x06032A18, 0x06032C04, 0x06032BB0), ('pause', 0x06033112, 0x06033274, 0x06033244)):
    rows, R = draw(e, h, a, cfg)
    print(name, 'screen rows:')
    for r in rows: print('   ', r)
    if name == 'OPTION': assert R[8] == 0x060B9347
print('OPTION cursor table:', [img[r32(0x06032CD8) - BASE + i] for i in range(9)])
