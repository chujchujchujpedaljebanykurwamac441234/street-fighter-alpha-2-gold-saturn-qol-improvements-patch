import sys, random
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from sh2sim import CPU
import make_patch_v5 as m5
from sh2asm import assemble
_,L5=assemble({m5.P_ORG:m5.SRC_P})
img = open('t5_0.BIN','rb').read()
HOLDA=L5['HOLD']
MASKS = [0x0040,0x0020,0x0010,0x0400,0x0100,0x0200,0x0008,0x0080]
NAMES = ['L.PUNCH','M.PUNCH','H.PUNCH','L.KICK','M.KICK','H.KICK','PUNCHX2','KICK X2','PUNCHX3','KICK X3','C.COMBO','TAUNT']
YROWS = [8,9,10,12,13,14,16,17,19,20,22,23]
BASEC = 0x06045D9A
cpu = CPU(); cpu.load(0x06008000, img)
sounds = []; screen = {}
def txt(c):
    r = c.R[4]; x = c.r16(r); y = c.r16(r+2); pal = c.r16(r+4); mode = c.r16(r+6); s = c.cstr(c.r32(r+8))
    assert mode == 3
    for i,ch in enumerate(s): screen[(x+i,y)] = (ch,pal)
def snd(c): assert c.R[4] == 0xFF and c.R[5] == 64; sounds.append(1)
cpu.stubs[0x0601DD02] = txt; cpu.stubs[0x060191EE] = snd
def frame(held, new):
    for p in (0,1):
        cpu.w16(0x06053364 + 12*p, held[p]); cpu.w16(0x06053368 + 12*p, new[p])
    # same call sequence as 0x0606676C
    cpu.call(L5['P_INPUT'], r4=BASEC, r5=0); cpu.call(L5['P_INPUT'], r4=BASEC, r5=1)
    cpu.call(L5['P_DRAWB'], r4=BASEC, r5=0); cpu.call(L5['P_DRAWB'], r4=BASEC, r5=1)
# reference model
class Ref:
    def __init__(s, cfg): s.cfg = [list(cfg[0]), list(cfg[1])]; s.row = [0,0]; s.hold = [0,0]; s.snd = 0
    def frame(s, held, new):
        for p in (0,1):
            c = s.cfg[p]; r = s.row[p]; o = r
            if new[p] & 0x1000: r = 11 if r == 0 else r-1
            if new[p] & 0x2000: r = 0 if r == 11 else r+1
            if r != o: s.row[p] = r; s.hold[p] = 0; s.snd += 1
            for k in range(8):
                if new[p] & MASKS[k]:
                    old = c[k]
                    if old != r:
                        for j in range(8):
                            if c[j] == r: c[j] = old
                        c[k] = r; s.snd += 1
                    break
            if held[p] & 0x8000:
                if s.hold[p] != 60:
                    s.hold[p] += 1
                    if s.hold[p] == 60:
                        for j in range(8):
                            if c[j] == r: c[j] = 12
                        s.snd += 1
            else: s.hold[p] = 0
def expected_screen(ref):
    sc = {}
    for p in (0,1):
        for r in range(12):
            name = (NAMES[r] + ' '*9)[:9]
            pal = 31 if r == ref.row[p] else 30
            for i,ch in enumerate(name): sc[(7+19*p+i, YROWS[r])] = (ch,pal)
            v = ''.join('XYZABCLR'[k] for k in range(8) if ref.cfg[p][k] == r) or '-'
            v = (v + ' '*8)[:max(8,len(v))]
            for i,ch in enumerate(v): sc[(17+19*p+i, YROWS[r])] = (ch,pal)
    return sc
random.seed(1)
total = 0
for trial in range(150):
    cfg = [[random.choice([random.randrange(13), k]) for k in range(8)] for p in (0,1)]
    if trial % 3 == 0: cfg = [[0,1,2,3,4,5,8,9],[0,1,2,3,4,5,8,9]]
    cpu.mem.clear(); screen.clear(); sounds.clear()
    for p in (0,1):
        for k in range(8): cpu.w16(BASEC+16*p+2*k, cfg[p][k])
        cpu.wb(0x060636D2+p, 0)
    ref = Ref(cfg)
    prevheld = [0,0]
    for f in range(400):
        held = []
        for p in (0,1):
            h = prevheld[p]
            if random.random() < 0.15: h ^= 0x8000
            if random.random() < 0.3:
                h = (h & 0x8000) | random.choice(MASKS + [0x1000, 0x2000, 0x1000|0x0040, 0x0800, 0x4000, 0x0400|0x0040])
            elif random.random() < 0.5: h &= 0x8000
            held.append(h)
        new = [held[p] & ~prevheld[p] & 0xFFFF for p in (0,1)]
        prevheld = held
        frame(held, new); ref.frame(held, new); total += 1
        for p in (0,1):
            got = [cpu.r16(BASEC+16*p+2*k) for k in range(8)]
            assert got == ref.cfg[p], (trial, f, p, got, ref.cfg[p])
            assert cpu.rb(0x060636D2+p) == ref.row[p]
            assert cpu.rb(HOLDA+p) == ref.hold[p], (cpu.rb(HOLDA+p), ref.hold[p])
        assert len(sounds) == ref.snd
        exp = expected_screen(ref)
        for k,v in exp.items(): assert screen.get(k) == v, (trial, f, k, screen.get(k), v)
print('frames ok:', total, 'steps:', cpu.steps)
# print a sample screen
for y in range(6,25):
    print(''.join(screen.get((x,y),(' ',0))[0] for x in range(44)))
# check nothing else in memory was written
bad = [hex(a) for a in cpu.mem if not (BASEC <= a < BASEC+32 or 0x060636D2 <= a < 0x060636D4 or 0x06053364 <= a < 0x06053376 or a in (HOLDA,HOLDA+1) or 0x060FE000 <= a < 0x060FF000)]
print('unexpected writes:', bad[:10])
