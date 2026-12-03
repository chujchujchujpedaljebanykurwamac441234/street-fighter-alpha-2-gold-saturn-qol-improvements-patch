"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 3 = v2 + :

* ARCADE character select: the MANUAL/AUTO and SPEED sprite windows live in
  SELECT.Z (loads at 0x06066000), not in 0.BIN.
  - mode state (table 0x0608278C[0] = 0x0606847C): always take the existing
    "skip" path, after setting player(@0x060533B0)+0xD0 = 0 (MANUAL).
  - speed state (table 0x060827CC[0] = 0x0606899C): the "show window" path
    (0x060689DA, reached only from 0x060689BC) is replaced by: EDA0+11 = 0xFF,
    G+46 = 1 (TURBO), G+86 = table 0x0604944E[G+20], then the existing skip
    path (state++, go to the done state). Original skip cases (training,
    speed already decided) are unchanged.
* OPTION SPEED values: NORMAL, NORMAL+, NORMAL++, TURBO, TURBO+ .. TURBO++++
  (index 3 = default = arcade turbo).
* CHOHATSU renamed TAUNT (OPTION.Z and pause menu strings in 0.BIN).

Usage: python make_patch_v3.py <original Track 1.bin> <output Track 1.bin>
"""
import struct, sys, shutil, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sh2asm import assemble
import make_patch_v1 as v1
import make_patch_v2 as v2

VERSION = 3
FILES = dict(v2.FILES)
FILES['SELECT.Z'] = (1932, 152220, 0x06066000)

def patcher(buf, base):
    def put(a, data): buf[a - base:a - base + len(data)] = data
    def expect(a, hexs):
        got = bytes(buf[a - base:a - base + len(hexs) // 2])
        assert got == bytes.fromhex(hexs), 'unexpected bytes at %08X: %s' % (a, got.hex())
    return put, expect

# ------------------------------------------------------------------ OPTION.Z
SPEED_STRS = ['NORMAL', 'NORMAL+', 'NORMAL++', 'TURBO', 'TURBO+', 'TURBO++', 'TURBO+++', 'TURBO++++']
STR_W = 10   # 9 chars + '@'
SRC_OPT = v2.SRC_OPT.replace('''    shll2 r4
    shll r4
''', '''    mov r4,r1
    shll2 r4
    add r1,r4
    shll r4
''')
assert SRC_OPT != v2.SRC_OPT

def build_option(o):
    o, _ = v1.build(o)
    o = bytearray(o); put, expect = patcher(o, 0x06066000)
    expect(0x06066CF1, '545552424f40')                   # "TURBO@"
    expect(0x06066864, v2.STARS_CALL)
    expect(0x06066A90, '0601dd02')
    expect(0x060671EB, b'CHOHATSU @'.hex())
    code, L = assemble({0x06066A2A: SRC_OPT}, extra_labels={'P_TXT': 0x06066A90})
    c = code[0x06066A2A]; assert 0x06066A2A + len(c) <= 0x06066A7E, len(c)
    put(0x06066A2A, c)
    print('OPTION SPEEDVAL: %d of %d bytes' % (len(c), 0x06066A7E - 0x06066A2A))
    put(0x06066CF1, b'SPEED@')
    data = b''.join(s.encode('ascii').ljust(STR_W - 1) + b'@' for s in SPEED_STRS)
    assert len(data) == 8 * STR_W and v2.STR_AT + len(data) <= 0x06067288
    put(v2.STR_AT, data)
    d = (L['SPEEDVAL'] - (0x06066868 + 4)) // 2
    put(0x06066864, struct.pack('>6H', 0xE029, 0x04CC, 0xB000 | (d & 0xFFF), 9, 9, 9))
    put(0x060671EB, b'TAUNT    @')
    return bytes(o)

# --------------------------------------------------------------------- 0.BIN
def build_main(m):
    m = bytearray(v2.build_main(m)); put, expect = patcher(m, 0x06008000)
    expect(0x0604C48F, b'CHOHATSU @'.hex())
    put(0x0604C48F, b'TAUNT    @')
    return bytes(m)

# ------------------------------------------------------------------ SELECT.Z
SRC_SEL_MODE = r'''
    mov.l P_PLR,r1          ; current player data
    mov.l @r1,r1
    mov.w P_D0,r0
    mov #0,r13
    mov.b r13,@(r0,r1)      ; player+0xD0 = 0 (MANUAL)
    nop
    nop
    nop                     ; falls into the original skip path 0x0606849C
'''
SRC_SEL_SPEED = r'''
    mov.w P_FF,r0
    mov.b r0,@(11,r5)       ; EDA0+11 = 0xFF (speed decided, as original)
    mov.l P_G,r5
    mov #46,r0
    mov.b r12,@(r0,r5)      ; G+46 = 1 (TURBO), r12 = 1
    mov #20,r0
    mov.b @(r0,r5),r3
    shll r3
    mov.l P_TBL,r0
    mov.w @(r0,r3),r2
    mov #86,r0
    mov.w r2,@(r0,r5)       ; G+86 = table[G+20]
    bra SKIP
    mov #0,r13
'''
def build_select(s):
    s = bytearray(s); put, expect = patcher(s, 0x06066000)
    def rd(a, n): return int.from_bytes(s[a - 0x06066000:a - 0x06066000 + n], 'big')
    assert rd(0x0608278C, 4) == 0x0606847C and rd(0x060827CC, 4) == 0x0606899C
    expect(0x0606848A, 'd446004c20088f04ed00e02a014c21188b0d')
    expect(0x060689AE, '845b20088f04ed00d34461302118890d')
    assert rd(0x060685AC, 4) == 0x060533B0 and rd(0x060685A0, 2) == 0x00D0
    assert rd(0x06068ABA, 2) == 0x00FF and rd(0x06068AD0, 4) == 0x0604EDC0
    assert rd(0x06068AD4, 4) == 0x0604944E
    labels = {'P_PLR': 0x060685AC, 'P_D0': 0x060685A0, 'P_FF': 0x06068ABA,
              'P_G': 0x06068AD0, 'P_TBL': 0x06068AD4, 'SKIP': 0x060689BE}
    code, _ = assemble({0x0606848C: SRC_SEL_MODE, 0x060689DA: SRC_SEL_SPEED}, extra_labels=labels)
    assert len(code[0x0606848C]) == 0x0606849C - 0x0606848C
    assert 0x060689DA + len(code[0x060689DA]) <= 0x06068A58
    put(0x0606848C, code[0x0606848C]); put(0x060689DA, code[0x060689DA])
    return bytes(s)

BUILDERS = {'OPTION.Z': build_option, '0.BIN': build_main, 'SELECT.Z': build_select}

def main():
    src, dst = sys.argv[1], sys.argv[2]
    here = os.path.dirname(os.path.abspath(__file__))
    with open(src, 'rb') as f:
        f.seek(16 * 2352); sec = bytearray(f.read(2352)); orig = bytes(sec)
        v1.fix_mode1(sec); assert bytes(sec) == orig, 'EDC/ECC self-test failed'
        olds = {n: v2.read_file(f, lba, size) for n, (lba, size, _) in FILES.items()}
    assert olds['OPTION.Z'][0x1172:0x1179] == b'L.PUNCH'
    news = {n: BUILDERS[n](olds[n]) for n in FILES}
    for n in FILES:
        assert len(news[n]) == len(olds[n])
        open(os.path.join(here, '%s_patched_v%d' % (n, VERSION)), 'wb').write(news[n])
    if src != dst: shutil.copyfile(src, dst)
    changed = 0
    with open(dst, 'r+b') as f:
        for n, (lba, size, _) in FILES.items():
            ob, nb = olds[n], news[n]
            for i in range((size + 2047) // 2048):
                a, b = i * 2048, min(i * 2048 + 2048, size)
                if ob[a:b] == nb[a:b]: continue
                f.seek((lba + i) * 2352); sec = bytearray(f.read(2352))
                sec[16:16 + (b - a)] = nb[a:b]
                v1.fix_mode1(sec)
                f.seek((lba + i) * 2352); f.write(sec); changed += 1
    print('sectors rewritten:', changed)

if __name__ == '__main__':
    main()
