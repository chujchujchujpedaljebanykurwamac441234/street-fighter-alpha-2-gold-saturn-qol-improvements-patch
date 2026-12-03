"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 13 = v12 + OPTION MODE:

* TIME LIMIT / ROUNDS / DAMAGE / SPEED labels are drawn in palette 8 (the
  OPTION MODE title colour) instead of 10 when the value differs from the
  factory default (config 0x06045D9A: +35 = 99 and +36 = 0 time, +37 = 3
  rounds, +38 = 1 damage, +41 = 3 speed). The cursor row still uses
  palette 0 (0x060669FC swaps it temporarily).
  - LBLCOL in 0.BIN 0x06015BC4 (free, after the v11 load log) sets the
    pal field (+4) of the label records 0x06067010/1C/28/34 and returns
    r4 = r14 = r11 = label list 0x060670AC. OPTION.Z draw routine
    0x060667E8: mov.l @(0x06066970),r0 / jsr @r0 / nop (pool -> LBLCOL).
* S-COMBO removed; BUTTON CONFIG takes its place (left column, y = 23):
  cursor max 12 -> 11 (0x06066192), handler table 0x06067304[6] =
  [12] (0x06066694), S-COMBO label record 0x0606704C -> "BUTTON CONFIG.",
  old BUTTON CONFIG record 0x06067094 -> empty string, S-COMBO value
  (ON/OFF, jsr at 0x06066884) no longer drawn.
"""
import struct, sys, shutil, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_patch_v1 as v1, make_patch_v2 as v2, make_patch_v3 as v3, make_patch_v4 as v4
import make_patch_v12 as v12
from sh2asm import assemble
from pcrefs import pcrefs

VERSION = 13
FILES = dict(v12.FILES)
patcher = v3.patcher

LC_ORG, LC_END = 0x06015BC4, 0x06015C8C
SRC_LC = r'''
LBLCOL:                     ; r12 = config base; uses r0, r3
    sts.l pr,@-r15
    mov.l L_RTIME,r3
    mov #35,r0
    mov.b @(r0,r12),r0
    cmp/eq #99,r0
    bf lc_t
    mov #36,r0
    mov.b @(r0,r12),r0
    cmp/eq #0,r0
lc_t:
    bsr SETP
    nop
    mov.l L_RROUND,r3
    mov #37,r0
    mov.b @(r0,r12),r0
    bsr SETP
    cmp/eq #3,r0
    mov.l L_RDMG,r3
    mov #38,r0
    mov.b @(r0,r12),r0
    bsr SETP
    cmp/eq #1,r0
    mov.l L_LIST,r4
    mov r4,r14
    mov r4,r11
    lds.l @r15+,pr
    mov.l L_RSPD,r3
    mov #41,r0
    mov.b @(r0,r12),r0
    cmp/eq #3,r0
SETP:                       ; T = default -> pal 10, else pal 8
    mov #10,r0
    bt sp1
    mov #8,r0
sp1:
    rts
    mov.w r0,@(4,r3)
    .align 4
L_RTIME:  .long 0x06067010
L_RROUND: .long 0x0606701C
L_RDMG:   .long 0x06067028
L_RSPD:   .long 0x06067034
L_LIST:   .long 0x060670AC
'''
LC_CODE, LC_LBL = assemble({LC_ORG: SRC_LC})

def build_main(m):
    m = bytearray(v12.build_main(m)); put, expect = patcher(m, 0x06008000)
    c = LC_CODE[LC_ORG]
    assert len(c) <= LC_END - LC_ORG
    assert not [r for r in pcrefs(bytes(m), 0x06008000, LC_ORG, LC_END) if not 0x06015B30 <= r[0] < LC_END]   # 0x06015B30.. is dead old code
    put(LC_ORG, c)
    print('0.BIN LBLCOL: %d bytes at %08X' % (len(c), LC_ORG))
    return bytes(m)

def build_option(o):
    o = bytearray(v4.build_option(o)); put, expect = patcher(o, 0x06066000)
    rd = lambda a: int.from_bytes(o[a - 0x06066000:a - 0x06066000 + 4], 'big')
    # label colours
    expect(0x060667E8, 'd4616e436b437b3c')
    assert rd(0x06066970) == 0x060670AC
    put(0x06066970, struct.pack('>I', LC_LBL['LBLCOL']))
    put(0x060667E8, bytes.fromhex('d061400b00097b3c'))
    for r, s in ((0x06067010, 0x06066CD5), (0x0606701C, 0x06066CE1), (0x06067028, 0x06066CE9),
                 (0x06067034, 0x06066CF1)):
        assert rd(r + 8) == s and o[r + 4 - 0x06066000:r + 6 - 0x06066000] == b'\x00\x0a'
    # S-COMBO -> BUTTON CONFIG
    expect(0x06066192, 'e60c'); put(0x06066192, b'\xe6\x0b')
    assert rd(0x06067304 + 24) == 0x06066470 and rd(0x06067304 + 48) == 0x06066694
    put(0x06067304 + 24, struct.pack('>I', 0x06066694))
    assert rd(0x06067054) == 0x06066D02 and rd(0x0606709C) == 0x06066D36
    expect(0x06066D44, '40')
    put(0x06067054, struct.pack('>I', 0x06066D36))
    put(0x0606709C, struct.pack('>I', 0x06066D44))
    expect(0x06066884, '4d0b'); put(0x06066884, b'\x00\x09')
    return bytes(o)

BUILDERS = {'OPTION.Z': build_option, '0.BIN': build_main, 'SELECT.Z': v4.build_select}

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
