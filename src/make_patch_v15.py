"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 15 = v14 + :

* OPTION labels of changed settings are RED: LBLCOL (0.BIN 0x06015BC4) now
  first installs a red copy of the white label palette (text pal 10, CRAM
  shadow 0x06054788) as text palette 15 (bank 0 palette 15, unused on the
  OPTION screen - shadow 0x06054828 was all zero) through the game's
  SETPAL 0x0601B54E(r4 colours, r5 bank 0, r6 15), and uses pal 15 instead
  of 8 for changed labels.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_patch_v1 as v1, make_patch_v2 as v2, make_patch_v3 as v3
import make_patch_v13 as v13, make_patch_v14 as v14
from sh2asm import assemble

VERSION = 15
FILES = dict(v14.FILES)
patcher = v3.patcher

WHITE = [0x8080, 0x8842, 0xFBDE, 0xFBDE, 0xF39C, 0xEB5A, 0xE318, 0xDAD6,
         0xD294, 0x8842, 0x98C6, 0xA94A, 0xC210, 0xD294, 0xE318, 0xFBDE]
def redden(c):
    r, g, b = c & 31, (c >> 5) & 31, (c >> 10) & 31; i = max(r, g, b)
    if i <= 4: return c
    return 0x8000 | (i // 4) << 10 | (i // 4) << 5 | min(31, i + 1)
RED = [redden(c) for c in WHITE]

SRC_LC = r'''
LBLCOL:                     ; r12 = config base
    sts.l pr,@-r15
    mov.l L_RED,r4
    mov #0,r5
    mov.l L_SETPAL,r0
    jsr @r0                 ; red palette -> text pal 15
    mov #15,r6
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
SETP:                       ; T = default -> pal 10, else pal 15 (red)
    mov #10,r0
    bt sp1
    mov #15,r0
sp1:
    rts
    mov.w r0,@(4,r3)
    .align 4
L_RTIME:  .long 0x06067010
L_RROUND: .long 0x0606701C
L_RDMG:   .long 0x06067028
L_RSPD:   .long 0x06067034
L_LIST:   .long 0x060670AC
L_SETPAL: .long 0x0601B54E
L_RED:    .long REDPAL
REDPAL:   .word %s
''' % ','.join('0x%04X' % c for c in RED)
LC_CODE, LC_LBL = assemble({v13.LC_ORG: SRC_LC})
assert LC_LBL['LBLCOL'] == v13.LC_LBL['LBLCOL']

def build_main(m):
    m = bytearray(v13.build_main(m)); put, expect = patcher(m, 0x06008000)
    c = LC_CODE[v13.LC_ORG]
    assert len(c) <= v13.LC_END - v13.LC_ORG, len(c)
    put(v13.LC_ORG, c)
    print('0.BIN LBLCOL v15: %d bytes, red pal %s' % (len(c), ' '.join('%04X' % x for x in RED)))
    return bytes(m)

BUILDERS = dict(v14.BUILDERS); BUILDERS['0.BIN'] = build_main

def main():
    v14.FILES = FILES; v14.BUILDERS = BUILDERS; v14.VERSION = VERSION
    v14.main()

if __name__ == '__main__':
    main()
