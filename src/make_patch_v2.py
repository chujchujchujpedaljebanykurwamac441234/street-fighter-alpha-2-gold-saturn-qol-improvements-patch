"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 2 = v1 + :

* Character select, ARCADE (0.BIN 0x06013D7C) and VERSUS (0.BIN 0x06014C64):
  no MODE SELECT (MANUAL/AUTO) and no SPEED SELECT (NORMAL/TURBO) prompts.
  Mode is always MANUAL, speed always "TURBO", i.e. game speed index
  G+86 = table 0x0604944E[G+20] where G = 0x0604EDC0 and G+20 = OPTION byte
  config+41 (0..7). Speed index 0 = no extra frames = NORMAL speed, so the
  OPTION value alone now decides the speed.
  - arcade: per-player select struct 0x06062FC3/+12, state table 0x060469A8
    (2 = mode -> MODE_A, 3 = speed -> SPEED_A); the char-confirm code no
    longer draws the "MODE SELECT" prompt (jsr at 0x0601434E / 0x06014372).
  - versus: struct 0x06062FE2/+16, state table 0x06047658 (1 = mode -> MODE_V,
    2 = speed -> SPEED_V, which then runs the original completion 0x06015C8C);
    the versus screen (0x060156xx) no longer draws MODE/SPEED SELECT blocks and
    instead initialises both players to MANUAL (+6 = 0) / TURBO (+8 = 1), which
    also covers the START "PRESS START TO PLAY" shortcut. Handicap untouched.
  - new code in 0.BIN 0x06015940.. (old versus mode/speed handlers, now dead).
* OPTION MODE: "TURBO" renamed "SPEED"; its 8 values are shown as text
  NORMAL, TURBO 1 .. TURBO 7 (8x16 font, palette 6) instead of 8 stars.
  Strings at 0x06067230 (old label records), routine SPEEDVAL in 0x06066A2A..

Usage: python make_patch_v2.py <original Track 1.bin> <output Track 1.bin>
"""
import struct, sys, shutil, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sh2asm import assemble
import make_patch_v1 as v1

VERSION = 2
FILES = {  # name: (lba, size, load address)
    'OPTION.Z': (3228, 4932, 0x06066000),
    '0.BIN':    (30, 289892, 0x06008000),
}

# ------------------------------------------------------------------ OPTION.Z
STARS_CALL = 'd44be706e607e029b11205cc'
SPEED_STRS = ['NORMAL '] + ['TURBO %d' % i for i in range(1, 8)]
STR_AT = 0x06067230
SRC_OPT = r'''
; SPEEDVAL(r4 = config+41 value 0..7): draws NORMAL / TURBO n at (15,17), mode 2
SPEEDVAL:
    sts.l pr,@-r15
    add #-12,r15
    mov #15,r0
    mov.w r0,@(0,r15)
    mov #17,r0
    mov.w r0,@(2,r15)
    mov #6,r0
    mov.w r0,@(4,r15)
    mov #2,r0
    mov.w r0,@(6,r15)
    shll2 r4
    shll r4
    mov.l S_STR,r1
    add r4,r1
    mov.l r1,@(8,r15)
    mov.l P_TXT,r1
    jsr @r1
    mov r15,r4
    add #12,r15
    lds.l @r15+,pr
    rts
    nop
    .align 4
S_STR: .long 0x%08X
''' % STR_AT

def build_option(o):
    o, _ = v1.build(o)
    o = bytearray(o); B = 0x06066000
    def put(a, data): o[a - B:a - B + len(data)] = data
    def expect(a, hexs):
        got = bytes(o[a - B:a - B + len(hexs) // 2])
        assert got == bytes.fromhex(hexs), 'unexpected bytes at %08X: %s' % (a, got.hex())
    expect(0x06066CF1, '545552424f40')                   # "TURBO@"
    expect(0x06066864, STARS_CALL)                      # stars call for +41
    expect(0x06066A90, '0601dd02')
    code, L = assemble({0x06066A2A: SRC_OPT}, extra_labels={'P_TXT': 0x06066A90})
    c = code[0x06066A2A]; assert 0x06066A2A + len(c) <= 0x06066A7E, len(c)
    put(0x06066A2A, c)
    print('OPTION SPEEDVAL: %d of %d bytes' % (len(c), 0x06066A7E - 0x06066A2A))
    put(0x06066CF1, b'SPEED@')
    data = b''.join(s.encode('ascii').ljust(7)[:7] + b'@' for s in SPEED_STRS)
    assert len(data) == 64 and STR_AT + 64 <= 0x06067288
    put(STR_AT, data)
    # call site 0x06066864: mov #41,r0 / mov.b @(r0,r12),r4 / bsr SPEEDVAL / nop x3
    d = (L['SPEEDVAL'] - (0x06066868 + 4)) // 2
    put(0x06066864, struct.pack('>6H', 0xE029, 0x04CC, 0xB000 | (d & 0xFFF), 9, 9, 9))
    return bytes(o)

# --------------------------------------------------------------------- 0.BIN
SRC_MAIN = r'''
; ---- ARCADE: r4 = G, r5 = player data, r6 = select struct
MODE_A:                     ; state 2: MANUAL without asking
    mov #0,r0
    mov.b r0,@(6,r6)
    mov.w W_D0,r1
    add r5,r1
    mov.b r0,@r1            ; player+0xD0 = mode 0 (MANUAL)
    mov.l L_FC1,r1
    mov.b r0,@r1
    mov.l L_FC2,r1
    mov.b r0,@r1
    mov.b @r6,r1
    add #1,r1
    rts
    mov.b r1,@r6            ; state 3
SPEED_A:                    ; state 3: TURBO without asking
    mov.b @r6,r1
    add #1,r1
    mov.b r1,@r6            ; state 4 (wait for the other player)
    mov #0,r0
    mov.b r0,@(1,r6)
    mov #1,r0
    mov.b r0,@(8,r6)
    mov.b r0,@(9,r6)
    mov.w W_A1,r0
    mov.b @(r0,r5),r0
    tst r0,r0
    bt/s sa_1
    mov #1,r2
    mov #2,r2
sa_1:
    mov.l L_FBF,r1
    mov.b @r1,r0
    or r2,r0
    mov.b r0,@r1            ; this player's speed is decided
    bra SETSPEED
    nop
; G+86 = speed index for TURBO = table[G+20]  (r4 = G)
SETSPEED:
    mov #20,r0
    mov.b @(r0,r4),r1
    shll r1
    mov.l L_SPTBL,r0
    mov.w @(r0,r1),r2
    mov #86,r0
    rts
    mov.w r2,@(r0,r4)
; ---- VERSUS: r4 = G, r5 = player data, r6 = select struct
MODE_V:                     ; state 1 (after handicap)
    mov.b @(7,r4),r0
    mov.w W_A1,r1
    add r5,r1
    mov.b @r1,r1
    extu.b r1,r1
    add #1,r1
    tst r1,r0
    bt mv_ret               ; not a human side: same as original
    mov #0,r0
    mov.b r0,@(6,r6)        ; MANUAL
    mov #1,r0
    mov.b r0,@(7,r6)
    mov.l L_FE0,r2
    mov.b @r2,r3
    cmp/pz r3
    bt mv_1
    mov.w W_A1,r0
    mov.b @(r0,r5),r3
    mov.b r3,@r2            ; first one through decides speed/stage
mv_1:
    mov #1,r0
    mov.b r0,@(8,r6)        ; TURBO
    mov.b r0,@(1,r6)
    mov #0,r0
    mov.b r0,@(2,r6)
    mov.b @r6,r1
    add #1,r1
    mov.b r1,@r6            ; state 2
mv_ret:
    rts
    nop
SPEED_V:                    ; state 2
    mov.w W_A1,r0
    mov.b @(r0,r5),r3
    extu.b r3,r3
    mov.l L_FE0,r1
    mov.b @r1,r2
    extu.b r2,r2
    cmp/eq r2,r3
    bf sv_ret               ; not the chooser: wait (original behaviour)
    mov #1,r0
    mov.b r0,@(8,r6)
    mov.b r0,@(9,r6)
    mov.b r0,@(1,r6)
    mov r3,r0
    xor #1,r0
    shll2 r0
    shll2 r0
    mov.l L_FEA,r1
    add r0,r1
    mov #1,r0
    mov.b r0,@r1            ; other player's +8 = TURBO too
    mov.l L_DONE,r1
    jmp @r1                 ; original completion (r4 = G, r5 = player)
    nop
sv_ret:
    rts
    nop
W_D0: .word 0x00D0
W_A1: .word 0x00A1
    .align 4
L_FC1:   .long 0x06062FC1
L_FC2:   .long 0x06062FC2
L_FBF:   .long 0x06062FBF
L_SPTBL: .long 0x0604944E
L_FE0:   .long 0x06062FE0
L_FEA:   .long 0x06062FEA
L_DONE:  .long 0x06015C8C
'''

def build_main(m):
    m = bytearray(m); B = 0x06008000
    def rd32(a): return struct.unpack_from('>I', m, a - B)[0]
    def put(a, data): m[a - B:a - B + len(data)] = data
    def expect(a, hexs):
        got = bytes(m[a - B:a - B + len(hexs) // 2])
        assert got == bytes.fromhex(hexs), 'unexpected bytes at %08X: %s' % (a, got.hex())
    assert rd32(0x060469B0) == 0x060144E8 and rd32(0x060469B4) == 0x060146AE
    assert rd32(0x0604765C) == 0x06015940 and rd32(0x06047660) == 0x06015AF0
    assert rd32(0x060157EC) == 0x06046F18
    expect(0x0601434E, '4d0b0009'); expect(0x06014372, '4d0b0009')
    expect(0x0601571C, 'd4334e0b0009')
    for a in (0x06015762, 0x06015784, 0x060157A6): expect(a, '4e0b')
    expect(0x06015940, '2fe66e63')

    code, L = assemble({0x06015940: SRC_MAIN})
    c = code[0x06015940]; assert 0x06015940 + len(c) <= 0x06015C8C
    put(0x06015940, c)
    print('0.BIN new code: %d of %d bytes' % (len(c), 0x06015C8C - 0x06015940))
    put(0x060469B0, struct.pack('>II', L['MODE_A'], L['SPEED_A']))
    put(0x0604765C, struct.pack('>II', L['MODE_V'], L['SPEED_V']))
    # arcade char confirm: don't draw the MODE SELECT prompt
    put(0x0601434E, b'\x00\x09'); put(0x06014372, b'\x00\x09')
    # versus screen: no MODE/SPEED blocks; init both players MANUAL / TURBO
    put(0x060157EC, struct.pack('>I', 0x06062FE2))
    init = struct.pack('>10H',
        0xD133,            # mov.l @(0x060157EC),r1   (same displacement as before)
        0xE000, 0x8016,    # mov #0,r0 ; mov.b r0,@(6,r1)
        0xE001, 0x8018,    # mov #1,r0 ; mov.b r0,@(8,r1)
        0x7110,            # add #16,r1
        0xE000, 0x8016,
        0xE001, 0x8018)
    put(0x0601571C, init + b'\x00\x09' * ((0x06015740 - 0x0601571C - len(init)) // 2))
    for a in (0x06015762, 0x06015784, 0x060157A6): put(a, b'\x00\x09')   # value highlights
    return bytes(m)

BUILDERS = {'OPTION.Z': build_option, '0.BIN': build_main}

def read_file(f, lba, size):
    b = b''
    for i in range((size + 2047) // 2048):
        f.seek((lba + i) * 2352 + 16); b += f.read(2048)
    return b[:size]

def main():
    src, dst = sys.argv[1], sys.argv[2]
    here = os.path.dirname(os.path.abspath(__file__))
    with open(src, 'rb') as f:
        f.seek(16 * 2352); s = bytearray(f.read(2352)); orig = bytes(s)
        v1.fix_mode1(s); assert bytes(s) == orig, 'EDC/ECC self-test failed'
        olds = {n: read_file(f, lba, size) for n, (lba, size, _) in FILES.items()}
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
                f.seek((lba + i) * 2352); s = bytearray(f.read(2352))
                s[16:16 + (b - a)] = nb[a:b]
                v1.fix_mode1(s)
                f.seek((lba + i) * 2352); f.write(s); changed += 1
    print('sectors rewritten:', changed)

if __name__ == '__main__':
    main()
