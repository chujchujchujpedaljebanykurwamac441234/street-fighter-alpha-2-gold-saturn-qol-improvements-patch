"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 6 = v4 + : (v5 + fix: main pause menu pool read)

* Pause menu BUTTON CONFIG (0.BIN) works like OPTION MODE since v1:
  12 action rows per player (L.PUNCH .. TAUNT) showing the assigned button
  letters; pressing X/Y/Z/A/B/C/L/R assigns that button to the row (swap),
  holding RIGHT 1 s clears the row, UP/DOWN move, START exits (unchanged).
  Each player uses his own pad, as before.
  - new code in 0.BIN 0x06026BBC..0x06026E8C (old per-player value/label
    draw and input routines 0x06026BBA, 0x06026C0E, 0x06026D16, 0x06026DCE,
    only used by this screen).
  - callers: init 0x060268C6 (0x0602690E/0x0602691A label draw -> nop,
    0x06026914/0x0602692C -> P_DRAW), loop 0x06026974 (0x0602698A/0x06026990
    -> P_INPUT, 0x06026996/0x0602699C -> P_DRAWB).
  - cursors stay bytes 0x060636D2/D3; "1P"/"2P" headers moved to y = 6.
  Layout: labels x = 7 + 19p, letters x = 17 + 19p, rows y 8,9,10,12,13,14,
  16,17,19,20,22,23 (mode 3), palette 31 on the cursor row, 30 otherwise.

Usage: python make_patch_v5.py <original Track 1.bin> <output Track 1.bin>
"""
import struct, sys, shutil, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sh2asm import assemble
import make_patch_v1 as v1
import make_patch_v2 as v2
import make_patch_v3 as v3
import make_patch_v4 as v4

VERSION = 6
FILES = dict(v4.FILES)
patcher = v3.patcher

P_ORG, P_END = 0x06026BBC, 0x06026E8C
YROWS = [8, 9, 10, 12, 13, 14, 16, 17, 19, 20, 22, 23]
MASKS = [0x0040, 0x0020, 0x0010, 0x0400, 0x0100, 0x0200, 0x0008, 0x0080]

SRC_P = r'''
; P_INPUT(r4 = config base, r5 = player 0/1) - every frame per player
P_INPUT:
    mov.l r14,@-r15
    mov.l r13,@-r15
    mov.l r12,@-r15
    mov.l r11,@-r15
    mov.l r10,@-r15
    mov.l r9,@-r15
    sts.l pr,@-r15
    mov r5,r13            ; p
    mov r5,r0
    shll2 r0
    shll2 r0
    add r4,r0
    mov r0,r12            ; cfg = base + 16p
    mov.l L_CUR,r11
    add r13,r11           ; &cursor (byte)
    mov.l L_PAD,r1
    tst r13,r13
    bt i_p1
    add #12,r1
i_p1:
    mov.w @r1,r10
    extu.w r10,r10        ; held
    mov.w @(4,r1),r0
    extu.w r0,r14         ; new presses
    mov.b @r11,r9
    extu.b r9,r9          ; row
    mov r9,r3
    mov.w W_UP,r1
    tst r1,r14
    bt i_noup
    add #-1,r9
    cmp/pz r9
    bt i_noup
    mov #11,r9
i_noup:
    mov.w W_DN,r1
    tst r1,r14
    bt i_nodn
    add #1,r9
    mov #11,r1
    cmp/gt r1,r9
    bf i_nodn
    mov #0,r9
i_nodn:
    cmp/eq r3,r9
    bt i_btn
    mov.b r9,@r11
    mov.l L_HOLD,r1
    add r13,r1
    mov #0,r0
    bsr SOUND
    mov.b r0,@r1          ; moving resets the hold timer
i_btn:
    mova MASKS,r0
    mov r0,r6
    mov #0,r7
i_bl:
    mov r7,r0
    mov.w @(r0,r6),r1
    tst r1,r14
    bf i_found
    add #2,r7
    mov r7,r0
    cmp/eq #16,r0
    bf i_bl
    bra i_hold
    nop
i_found:
    mov r7,r0
    mov.w @(r0,r12),r2    ; action the pressed button had
    cmp/eq r9,r2
    bt i_hold             ; already on this row
    bsr REPL              ; buttons on this row get that action (swap)
    nop
    mov r7,r0
    mov.w r9,@(r0,r12)
    bsr SOUND
    nop
i_hold:
    mov.l L_HOLD,r1
    add r13,r1
    mov.w W_RIGHT,r2
    tst r2,r10
    bt i_rel
    mov.b @r1,r0
    extu.b r0,r0
    cmp/eq #60,r0
    bt i_done             ; already cleared, wait for release
    add #1,r0
    mov.b r0,@r1
    cmp/eq #60,r0
    bf i_done
    bsr REPL              ; held 1 s: row's buttons -> none
    mov #12,r2
    bsr SOUND
    nop
    bra i_done
    nop
i_rel:
    mov #0,r0
    mov.b r0,@r1
i_done:
    lds.l @r15+,pr
    mov.l @r15+,r9
    mov.l @r15+,r10
    mov.l @r15+,r11
    mov.l @r15+,r12
    mov.l @r15+,r13
    rts
    mov.l @r15+,r14
; REPL: every button of cfg r12 whose action == r9 gets action r2
REPL:
    mov #0,r0
r_l:
    mov.w @(r0,r12),r1
    cmp/eq r9,r1
    bf r_n
    mov.w r2,@(r0,r12)
r_n:
    add #2,r0
    cmp/eq #16,r0
    bf r_l
    rts
    nop
SOUND:
    mov.w W_FF,r4
    mov.l L_SND,r3
    jmp @r3
    mov #64,r5
; P_DRAWB(r4 = config base, r5 = player)
P_DRAWB:
    mov r5,r0
    shll2 r0
    shll2 r0
    add r0,r4
; P_DRAW(r4 = player config, r5 = player) - all 12 rows of one player
P_DRAW:
    mov.l r14,@-r15
    mov.l r13,@-r15
    mov.l r12,@-r15
    mov.l r11,@-r15
    mov.l r10,@-r15
    mov.l r9,@-r15
    mov.l r8,@-r15
    sts.l pr,@-r15
    add #-24,r15          ; @r15 text record, @(12,r15) value string
    mov r4,r13
    mov.l L_CUR,r1
    mov r5,r0
    mov.b @(r0,r1),r10
    extu.b r10,r10        ; cursor row
    tst r5,r5
    bt/s d_p1
    mov #0,r11
    mov #19,r11           ; x offset 19p
d_p1:
    mov.l L_TXT,r8
    mov #3,r0
    mov.w r0,@(6,r15)     ; mode 3 (8x8 font)
    mov #0,r9
d_row:
    mov.l L_YTAB,r1
    mov r9,r0
    mov.b @(r0,r1),r0
    mov.w r0,@(2,r15)     ; y
    mov r11,r0
    add #7,r0
    mov.w r0,@(0,r15)     ; x = 7 + 19p
    cmp/eq r10,r9
    bt/s d_hl
    mov #31,r12           ; cursor row
    mov #30,r12
d_hl:
    mov r12,r0
    mov.w r0,@(4,r15)
    mov.l L_NAMES,r1
    mov r9,r0
    shll2 r0
    mov.l @(r0,r1),r1
    mov.l r1,@(8,r15)
    jsr @r8
    mov r15,r4
    bsr BUILDVAL
    nop
    mov r11,r0
    add #17,r0
    mov.w r0,@(0,r15)     ; x = 17 + 19p
    mov r12,r0
    mov.w r0,@(4,r15)
    mov r15,r1
    add #12,r1
    mov.l r1,@(8,r15)
    jsr @r8
    mov r15,r4
    add #1,r9
    mov r9,r0
    cmp/eq #12,r0
    bf d_row
    add #24,r15
    lds.l @r15+,pr
    mov.l @r15+,r8
    mov.l @r15+,r9
    mov.l @r15+,r10
    mov.l @r15+,r11
    mov.l @r15+,r12
    mov.l @r15+,r13
    rts
    mov.l @r15+,r14
; BUILDVAL: string at r15+12 = letters of buttons whose action == r9 (cfg r13),
; "-" if none, padded with spaces to 8, '@'-terminated
BUILDVAL:
    mov r15,r6
    add #12,r6
    mov r6,r3
    mova LET,r0
    mov r0,r5
    mov #0,r7
b_l:
    mov r7,r0
    shll r0
    mov.w @(r0,r13),r1
    cmp/eq r9,r1
    bf b_n
    mov r7,r0
    mov.b @(r0,r5),r1
    mov.b r1,@r6
    add #1,r6
b_n:
    add #1,r7
    mov r7,r0
    cmp/eq #8,r0
    bf b_l
    cmp/eq r3,r6
    bf b_pad
    mov #'-',r1
    mov.b r1,@r6
    add #1,r6
b_pad:
    add #8,r3
    mov #' ',r1
b_pl:
    cmp/hs r3,r6
    bt b_pe
    mov.b r1,@r6
    bra b_pl
    add #1,r6
b_pe:
    mov #'@',r1
    rts
    mov.b r1,@r6
W_UP:    .word 0x1000
W_DN:    .word 0x2000
W_RIGHT: .word 0x8000
W_FF:    .word 0x00FF
    .align 4
L_CUR:   .long 0x060636D2
L_PAD:   .long 0x06053364
L_HOLD:  .long HOLD
L_TXT:   .long 0x0601DD02
L_NAMES: .long 0x0604C5EC
L_SND:   .long 0x060191EE
L_YTAB:  .long YTAB
MASKS:   .word %s
LET:     .ascii "XYZABCLR"
YTAB:    .byte %s
HOLD:    .byte 0,0
''' % (','.join('0x%04X' % x for x in MASKS), ','.join(str(y) for y in YROWS))

def build_main(m):
    m = bytearray(v4.build_main(m)); put, expect = patcher(m, 0x06008000)
    rd = lambda a, n: int.from_bytes(m[a - 0x06008000:a - 0x06008000 + n], 'big')
    code, L = assemble({P_ORG: SRC_P})
    c = code[P_ORG]; assert P_ORG + len(c) <= P_END, len(c)
    put(P_ORG, c)
    print('0.BIN pause BUTTON CONFIG code: %d of %d bytes' % (len(c), P_END - P_ORG))
    # the main pause menu draw 0x06026B8C loads 0x0601DD02 from the old pool at
    # 0x06026D34 (now overwritten): point both loads at our own L_TXT
    assert rd(L['L_TXT'], 4) == 0x0601DD02
    for at, reg in ((0x06026B9A, 2), (0x06026BA8, 3)):
        assert rd(at, 2) == 0xD000 | (reg << 8) | ((0x06026D34 - ((at & ~3) + 4)) // 4), hex(at)
        disp = (L['L_TXT'] - ((at & ~3) + 4)) // 4; assert 0 <= disp < 256
        put(at, struct.pack('>H', 0xD000 | (reg << 8) | disp))
    # no other code outside the region may read a pool inside it
    for o in range(0, len(m) - 1, 2):
        a = 0x06008000 + o
        if P_ORG <= a < P_END: continue
        w = rd(a, 2); t = None
        if w >> 12 == 0xD: t = (a & ~3) + 4 + (w & 0xFF) * 4
        elif w >> 12 == 0x9: t = a + 4 + (w & 0xFF) * 2
        if t and P_ORG <= t < P_END:
            assert a in (0x0602695A, 0x06026A3E, 0x06026B9A, 0x06026BA8), 'pool read into new code from %08X' % a  # those two are pool data
    def br(at, kind, target, old_target):
        w = rd(at, 2); assert w >> 12 == (0xA if kind == 'bra' else 0xB)
        disp = w & 0xFFF; disp -= 0x1000 if disp & 0x800 else 0
        assert at + 4 + 2 * disp == old_target, hex(at)
        d = (target - (at + 4)) // 2; assert -2048 <= d < 2048
        put(at, struct.pack('>H', (0xA000 if kind == 'bra' else 0xB000) | (d & 0xFFF)))
    for at in (0x0602690E, 0x0602691A):            # label draw (bsr 0x06026ACE) -> nop
        br(at, 'bsr', 0x06026ACE, 0x06026ACE); put(at, b'\x00\x09')
    br(0x06026914, 'bsr', L['P_DRAW'], 0x06026C0E)
    br(0x0602692C, 'bra', L['P_DRAW'], 0x06026C0E)
    br(0x0602698A, 'bsr', L['P_INPUT'], 0x06026D16)
    br(0x06026990, 'bsr', L['P_INPUT'], 0x06026D16)
    br(0x06026996, 'bsr', L['P_DRAWB'], 0x06026DCE)
    br(0x0602699C, 'bsr', L['P_DRAWB'], 0x06026DCE)
    # "1P" / "2P" headers: y 8 -> 6
    for rec, x in ((0x0604C4C8, 5), (0x0604C4D4, 39)):
        expect(rec, '%04x0008' % x); put(rec + 2, b'\x00\x06')
    return bytes(m)

BUILDERS = {'OPTION.Z': v4.build_option, '0.BIN': build_main, 'SELECT.Z': v4.build_select}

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
