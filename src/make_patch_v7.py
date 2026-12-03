"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 7 = v6 + :

* No CAPCOM logo movie at boot: boot sub-state table 0x0604903C[0]
  (0x0601C550 = load MOVIE.Z + play NEW_LOGO.CPK) -> 0x0601C570 (the init
  that normally follows it; it also resets the sub-state to 0).
* VERSUS: no VS / HANDICAP screen. When both characters are picked
  (0x06015628), instead of drawing the VS screen (bsr 0x060156B4 at
  0x06015674) NEWVS finishes it at once like its completion 0x06015C8C:
  both players handicap = 3 (game default), MANUAL, TURBO (speed from
  OPTION), stage chooser = 1P if not set, stage-select header drawn and the
  sub-state goes straight to stage select (3).
  NEWVS lives in 0.BIN 0x06015AC0.. (free since v2).
"""
import struct, sys, shutil, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sh2asm import assemble
import make_patch_v1 as v1, make_patch_v2 as v2, make_patch_v3 as v3, make_patch_v4 as v4
import make_patch_v6 as v6

VERSION = 7
FILES = dict(v6.FILES)
patcher = v3.patcher
VS_ORG = 0x06015AC0

SRC_VS = r'''
NEWVS:
    sts.l pr,@-r15
    mov.l L_FE2,r1
    mov #2,r3
vs_l:
    mov #2,r0
    mov.b r0,@r1            ; per-player state 2 (done)
    mov #3,r0
    mov.b r0,@(10,r1)       ; handicap 3 (default)
    mov #0,r0
    mov.b r0,@(6,r1)        ; MANUAL
    mov.b r0,@(2,r1)
    mov #1,r0
    mov.b r0,@(7,r1)
    mov.b r0,@(8,r1)        ; TURBO
    mov.b r0,@(9,r1)
    mov.b r0,@(11,r1)
    mov.b @(12,r1),r0
    mov.b r0,@(1,r1)        ; as completion 0x06015C8C: @1 = @12
    add #-1,r3
    tst r3,r3
    bf/s vs_l
    add #16,r1
    mov.l L_FE0,r1
    mov.b @r1,r0
    cmp/pz r0
    bt vs_ch
    mov #0,r0
    mov.b r0,@r1            ; stage chooser = 1P
vs_ch:
    mov.l L_FDC,r1
    mov #60,r0
    mov.w r0,@r1            ; timer as the VS screen left it
    mov.l L_HDR,r0
    jsr @r0                 ; stage select header
    nop
    mov.l L_EDA0,r1
    mov.w @(4,r1),r0
    add #1,r0
    mov.w r0,@(4,r1)        ; caller adds 1 more -> 3 = stage select
    lds.l @r15+,pr
    rts
    nop
    .align 4
L_FE2:  .long 0x06062FE2
L_FE0:  .long 0x06062FE0
L_FDC:  .long 0x06062FDC
L_HDR:  .long 0x06015CFE
L_EDA0: .long 0x0604EDA0
'''

def build_main(m):
    m = bytearray(v6.build_main(m)); put, expect = patcher(m, 0x06008000)
    rd = lambda a, n: int.from_bytes(m[a - 0x06008000:a - 0x06008000 + n], 'big')
    # boot logo
    assert rd(0x0604903C, 4) == 0x0601C550 and rd(0x06049040, 4) == 0x0601C570
    put(0x0604903C, struct.pack('>I', 0x0601C570))
    # versus
    code, L = assemble({VS_ORG: SRC_VS})
    c = code[VS_ORG]
    assert VS_ORG >= v4.NEW_ORG + len(v4._code[v4.NEW_ORG]) and VS_ORG + len(c) <= 0x06015C8C
    put(VS_ORG, c)
    print('0.BIN NEWVS: %d bytes' % len(c))
    assert rd(0x06015674, 2) == 0xB000 | (((0x060156B4 - 0x06015678) // 2) & 0xFFF)
    d = (L['NEWVS'] - 0x06015678) // 2; assert -2048 <= d < 2048
    put(0x06015674, struct.pack('>H', 0xB000 | (d & 0xFFF)))
    return bytes(m)

BUILDERS = {'OPTION.Z': v4.build_option, '0.BIN': build_main, 'SELECT.Z': v4.build_select}

def main():
    src, dst = sys.argv[1], sys.argv[2]
    here = os.path.dirname(os.path.abspath(__file__))
    with open(src, 'rb') as f:
        f.seek(16 * 2352); sec = bytearray(f.read(2352)); orig = bytes(sec)
        v1.fix_mode1(sec); assert bytes(sec) == orig, 'EDC/ECC self-test failed'
        olds = {n: v2.read_file(f, lba, size) for n, (lba, size, _) in FILES.items()}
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
