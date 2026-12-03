"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 4 = v3 + :

* ORICOM renamed C.COMBO (OPTION.Z 0x060671E0, pause menu 0.BIN 0x0604C484).
* Character select: colour chosen by the ATTACK assigned in BUTTON CONFIG,
  not by the physical button (LP 0, LK 1, MP 2, MK 3, HP 4, HK 5 = the
  original X/A/Y/B/Z/C colours). Any button, L/R included, confirms the
  character if it is assigned LP..HK; buttons with other actions (or none)
  no longer confirm.
  - 0.BIN: ACTPRESS(r5 = pad) -> r0 = action 0..5 of the first newly pressed
    button X,Y,Z,A,B,C,L,R (config 0x06045D9A, +16 for the P2 pad), or -1.
    The colour routine 0x06016928 branches to NEWCOL, which uses it and
    falls back to the original code when no assigned attack was pressed.
  - SELECT.Z: both confirm checks (0x060681B4, 0x0606B19E; were
    "new press & 0x0770") call ACTPRESS. For the second one a pool long at
    0x0606B1F0 is freed: START test at 0x0606B142 uses shlr8/tst #8, and
    the 0x00AC constant moves to the freed 0x0770 word at 0x0606B1FA.

Usage: python make_patch_v4.py <original Track 1.bin> <output Track 1.bin>
"""
import struct, sys, shutil, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sh2asm import assemble
import make_patch_v1 as v1
import make_patch_v2 as v2
import make_patch_v3 as v3

VERSION = 4
FILES = dict(v3.FILES)
patcher = v3.patcher

NEW_ORG = 0x06015A40     # free (old versus mode/speed handlers), up to 0x06015C8C
SRC_COL = r'''
; entered by bra from 0x0601692E (r14 and pr already pushed); r4 = player, r5 = pad
NEWCOL:
    mov.l r4,@-r15
    bsr ACTPRESS
    nop
    mov.l @r15+,r4
    cmp/pz r0
    bf nc_orig
    mov #3,r1
    cmp/ge r1,r0
    bf/s nc_p
    mov #0,r6
    add #-3,r0
    mov #1,r6               ; kicks: odd colours
nc_p:
    add r0,r6
    add r0,r6               ; colour = 2 * strength + kick
    mov.l L_C974,r1
    jmp @r1                 ; original tail (per-character colour limit)
    nop
nc_orig:
    mov #8,r0
    mov.w @(r0,r5),r0
    mov #0,r2
    mov.l L_C932,r1
    jmp @r1
    nop
; ACTPRESS(r5 = pad): r0 = action 0..5 of first newly pressed button, else -1
; uses r0-r3, r6 only
ACTPRESS:
    mov #8,r0
    mov.w @(r0,r5),r3
    mov.l L_CFG,r1
    mov.l L_P2,r2
    cmp/eq r2,r5
    bf ap0
    add #16,r1
ap0:
    mova BITS,r0
    mov r0,r2
    mov #8,r6
ap1:
    mov.w @r2+,r0
    tst r0,r3
    bt ap2
    mov.w @r1,r0
    add #-6,r0
    cmp/pz r0
    bf ap_found
ap2:
    add #2,r1
    add #-1,r6
    tst r6,r6
    bf ap1
    rts
    mov #-1,r0
ap_found:
    rts
    add #6,r0
    .align 4
BITS:   .word 0x0040,0x0020,0x0010,0x0400,0x0100,0x0200,0x0008,0x0080
L_CFG:  .long 0x06045D9A
L_P2:   .long 0x0605336C
L_C974: .long 0x06016974
L_C932: .long 0x06016932
'''
_code, LBL = assemble({NEW_ORG: SRC_COL})
ACTPRESS = LBL['ACTPRESS']

def build_option(o):
    o = bytearray(v3.build_option(o)); put, expect = patcher(o, 0x06066000)
    expect(0x060671E0, b'ORICOM   @'.hex())
    put(0x060671E0, b'C.COMBO  @')
    return bytes(o)

def build_main(m):
    m = bytearray(v3.build_main(m)); put, expect = patcher(m, 0x06008000)
    expect(0x0604C484, b'ORICOM   @'.hex())
    put(0x0604C484, b'C.COMBO  @')
    expect(0x0601692E, 'e008005d')                 # mov #8,r0 / mov.w @(r0,r5),r0
    c = _code[NEW_ORG]
    assert NEW_ORG >= 0x06015940 + 224 and NEW_ORG + len(c) <= 0x06015C8C
    assert m[NEW_ORG - 0x06008000:NEW_ORG - 0x06008000 + len(c)] != c
    put(NEW_ORG, c)
    print('0.BIN colour code: %d bytes at %08X' % (len(c), NEW_ORG))
    d = (LBL['NEWCOL'] - (0x0601692E + 4)) // 2; assert -2048 <= d < 2048
    put(0x0601692E, struct.pack('>2H', 0xA000 | (d & 0xFFF), 0x0009))
    return bytes(m)

SRC_SEL_STUB = r'''
STUB:
    mov.l S_ACT,r3
    jmp @r3
    nop
    .align 4
S_ACT: .long 0x%08X
''' % ACTPRESS

def build_select(s):
    s = bytearray(v3.build_select(s)); put, expect = patcher(s, 0x06066000)
    # site 1 (arcade/normal select)
    expect(0x060681B4, '85b4600d936720388b09')
    stub_at = 0x060684B8                       # dead "show MODE window" code since v3
    code, L = assemble({stub_at: SRC_SEL_STUB})
    put(stub_at, code[stub_at])
    d = (L['STUB'] - (0x060681B4 + 4)) // 2
    put(0x060681B4, struct.pack('>5H', 0xB000 | (d & 0xFFF), 0x65B3, 0x4011, 0x0009, 0x8909))
    #   bsr STUB / mov r11,r5 / cmp/pz r0 / nop / bt 0x060681D2
    # site 2
    expect(0x0606B142, '85a29354600d20388b08')
    expect(0x0606B14C, '9051'); expect(0x0606B196, '902c')
    expect(0x0606B1F0, '080000ac'); expect(0x0606B1FA, '0770')
    expect(0x0606B19E, '85a4932b600d20388b0a')
    put(0x0606B142, struct.pack('>4H', 0x85A2, 0x4019, 0xC808, 0x0009))   # mov.w @(4,r10),r0 / shlr8 r0 / tst #8,r0 / nop
    put(0x0606B1FA, b'\x00\xac')
    put(0x0606B14C, struct.pack('>H', 0x9000 | ((0x0606B1FA - (0x0606B14C + 4)) // 2)))
    put(0x0606B196, struct.pack('>H', 0x9000 | ((0x0606B1FA - (0x0606B196 + 4)) // 2)))
    put(0x0606B1F0, struct.pack('>I', ACTPRESS))
    put(0x0606B19E, struct.pack('>5H', 0xD300 | ((0x0606B1F0 - 0x0606B1A0) // 4),
                                0x430B, 0x65A3, 0x4011, 0x8900 | ((0x0606B1BE - (0x0606B1A6 + 4)) // 2)))
    #   mov.l @(ACTPRESS),r3 / jsr @r3 / mov r10,r5 / cmp/pz r0 / bt 0x0606B1BE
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
