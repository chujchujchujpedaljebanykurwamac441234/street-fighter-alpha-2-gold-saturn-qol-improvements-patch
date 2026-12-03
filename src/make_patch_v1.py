"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn, Street Fighter Collection Disc 2,
JP T-1223G V1.001) - BUTTON CONFIG remap, version 1.

OPTION MODE -> BUTTON CONFIG gets one row per ACTION (L.PUNCH, M.PUNCH, H.PUNCH,
L.KICK, M.KICK, H.KICK, PUNCHX2, KICK X2, PUNCHX3, KICK X3, ORICOM, CHOHATSU);
each row shows the button letters assigned to it. Pressing X/Y/Z/A/B/C/L/R on a
row assigns that button to the row's action; the buttons that row had before
get the action the pressed button had (swap). Holding RIGHT for 1 s clears the
row (its buttons get "none" = 12). UP/DOWN move, START exits as before.

Storage is unchanged: 0x06045D9A (P1) / 0x06045DAA (P2), 8 halfwords for the
physical buttons X,Y,Z,A,B,C,L,R, each an action 0..11 or 12 = none. So the
game itself and saved data need no changes.

OPTION.Z overlay (disc LBA 3228, 4932 bytes) is loaded at 0x06066000.
Old routines replaced (all only used by BUTTON CONFIG):
  0x060668EA draw labels, 0x06066A2A cursor label, 0x06066AFC draw values,
  0x06066B6E cursor input, 0x06066C0E value input.
New code:
  0x06066B90.. INPUT(base, p) + tables     0x06066AFC.. DRAW(cfg, p)
  0x060668EA.. BUILDVAL, REPL, SOUND, DRAWB
  hold-RIGHT counters: bytes 0x06067228 (P1) / 0x06067229 (P2) (old label records)
Calls patched in 0x060666A4 (enter) and 0x0606676C (per-frame loop).

Usage: python make_patch_v1.py <original Track 1.bin> <output Track 1.bin>
"""
import struct, sys, shutil, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from sh2asm import assemble

BASE = 0x06066000
F_LBA, F_SIZE = 3228, 4932          # OPTION.Z on the data track
VERSION = 1

CUR = 0x0604EDA6          # cursor row P1 (+2 = P2)
PAD = 0x06053364          # P1 held (+4 new press); P2 = +12
SND = 0x060191EE          # play sound (r4=0xFF, r5=2)
TXT = 0x0601DD02          # draw text record {x,y,pal,mode,str}
NAMES = 0x060672B8        # action name strings 0..12
HOLD = 0x06067228
YROWS = [8, 9, 10, 12, 13, 14, 16, 17, 19, 20, 22, 23]
# physical button index 0..7 = X,Y,Z,A,B,C,L,R ; raw pad bits
MASKS = [0x0040, 0x0020, 0x0010, 0x0400, 0x0100, 0x0200, 0x0008, 0x0080]

SRC_B = r'''
; INPUT(r4 = config base, r5 = player 0/1) - called every frame per player
INPUT:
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
    mov r13,r0
    shll r0
    add r0,r11            ; &cursor
    mov.l L_PAD,r1
    tst r13,r13
    bt i_p1
    add #12,r1
i_p1:
    mov.w @r1,r10
    extu.w r10,r10        ; held
    mov.w @(4,r1),r0
    extu.w r0,r14         ; new presses
    mov.w @r11,r9
    extu.w r9,r9          ; row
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
    mov.w r9,@r11
    mov.l L_HOLD,r1
    add r13,r1
    mov #0,r0
    bsr SOUND
    mov.b r0,@r1          ; moving resets the hold timer
i_btn:
    mov.l L_MASKS,r6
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
W_UP:    .word 0x1000
W_DN:    .word 0x2000
W_RIGHT: .word 0x8000
    .align 4
L_CUR:   .long 0x%08X
L_PAD:   .long 0x%08X
L_HOLD:  .long 0x%08X
L_TXT:   .long 0x%08X
L_NAMES: .long 0x%08X
L_MASKS: .long MASKS
L_YTAB:  .long YTAB
MASKS:   .word %s
YTAB:    .byte %s
''' % (CUR, PAD, HOLD, TXT, NAMES,
       ','.join('0x%04X' % x for x in MASKS), ','.join(str(y) for y in YROWS))

SRC_A = r'''
; DRAW(r4 = player config, r5 = player) - draws all 12 rows of one player
DRAW:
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
    shll r0
    mov.w @(r0,r1),r10
    extu.w r10,r10        ; cursor row
    mov r5,r11
    shll2 r11
    mov r11,r0
    shll2 r0
    add r0,r11            ; x offset = 20p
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
    add #1,r0
    mov.w r0,@(0,r15)     ; x = 1 + 20p
    cmp/eq r10,r9
    bt/s d_hl
    mov #0,r0             ; palette 0 = cursor row
    mov #10,r0            ; palette 10 = normal label
d_hl:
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
    add #11,r0
    mov.w r0,@(0,r15)     ; x = 11 + 20p
    mov #6,r0
    mov.w r0,@(4,r15)     ; palette 6 = values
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
'''

SRC_C = r'''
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
    mov.w C_FF,r4
    mov.l C_SND,r3
    jmp @r3
    mov #2,r5
; DRAWB(r4 = config base, r5 = player)
DRAWB:
    mov r5,r0
    shll2 r0
    shll2 r0
    bra DRAW
    add r0,r4
    .align 4
LET: .ascii "XYZABCLR"
C_SND: .long 0x%08X
C_FF:  .word 0x00FF
''' % SND

REGIONS = {0x06066B90: (SRC_B, 0x06066CBC), 0x06066AFC: (SRC_A, 0x06066B8C),
           0x060668EA: (SRC_C, 0x06066970)}

def build(o):
    o = bytearray(o)
    def off(a): return a - BASE
    def put(a, data): o[off(a):off(a) + len(data)] = data
    def expect(a, hexs):
        got = bytes(o[off(a):off(a) + len(hexs) // 2])
        assert got == bytes.fromhex(hexs), 'unexpected bytes at %08X: %s' % (a, got.hex())
    # sanity checks against the original overlay
    expect(0x060666FE, 'b0f4'); expect(0x06066704, 'b1fa'); expect(0x0606670A, 'b0ee')
    expect(0x0606671C, 'a1ee'); expect(0x06066772, 'b1fc'); expect(0x06066778, 'b1f9')
    expect(0x0606677E, 'b246'); expect(0x06066784, 'b243')
    expect(0x06066B8C, '0601dd02')
    expect(0x06067210, '0007000600'); expect(0x0606721C, '001c000600')
    expect(0x06067228, '00000008000a0003'); expect(0x060672B8, '06067172')

    code, L = assemble({org: src for org, (src, _) in REGIONS.items()})
    for org, (src, end) in REGIONS.items():
        assert org + len(code[org]) <= end, 'region %08X overflow by %d' % (org, org + len(code[org]) - end)
        put(org, code[org])
        print('region %08X: %d of %d bytes' % (org, len(code[org]), end - org))

    def br(at, kind, target):
        d = (target - (at + 4)) // 2; assert -2048 <= d < 2048
        put(at, struct.pack('>H', (0xA000 if kind == 'bra' else 0xB000) | (d & 0xFFF)))
    put(0x060666FE, b'\x00\x09'); put(0x0606670A, b'\x00\x09')   # old label drawing
    br(0x06066704, 'bsr', L['DRAW']); br(0x0606671C, 'bra', L['DRAW'])
    br(0x06066772, 'bsr', L['INPUT']); br(0x06066778, 'bsr', L['INPUT'])
    br(0x0606677E, 'bsr', L['DRAWB']); br(0x06066784, 'bsr', L['DRAWB'])
    put(0x06067210, b'\x00\x06')       # "1PLAYER" x 7 -> 6
    put(0x0606721C, b'\x00\x1a')       # "2PLAYER" x 28 -> 26
    return bytes(o), L

# ------------------------------------------------------------ CD sector EDC/ECC
def _tables():
    edc = []
    for i in range(256):
        e = i
        for _ in range(8): e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
        edc.append(e)
    f = [0] * 256; b = [0] * 256
    for i in range(256):
        j = (i << 1) ^ (0x11D if i & 0x80 else 0)
        f[i] = j & 0xFF; b[i ^ j & 0xFF] = i
    return edc, f, b
EDC_T, ECC_F, ECC_B = _tables()

def edc(data):
    e = 0
    for x in data: e = (e >> 8) ^ EDC_T[(e ^ x) & 0xFF]
    return e

def ecc_pq(sector, major, minor, mmult, minc, out_off):
    size = major * minor
    for m in range(major):
        index = (m >> 1) * mmult + (m & 1)
        a = b = 0
        for _ in range(minor):
            t = sector[0xC + index]
            index += minc
            if index >= size: index -= size
            a ^= t; b ^= t; a = ECC_F[a]
        a = ECC_B[ECC_F[a] ^ b]
        sector[out_off + m] = a
        sector[out_off + m + major] = a ^ b

def fix_mode1(sector):
    struct.pack_into('<I', sector, 0x810, edc(sector[0:0x810]))
    sector[0x814:0x81C] = bytes(8)
    ecc_pq(sector, 86, 24, 2, 86, 0x81C)   # P
    ecc_pq(sector, 52, 43, 86, 88, 0x8C8)  # Q

def main():
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, 'rb') as f:
        f.seek(16 * 2352); s = bytearray(f.read(2352)); orig = bytes(s)
        fix_mode1(s); assert bytes(s) == orig, 'EDC/ECC self-test failed'
        ob = b''
        for i in range((F_SIZE + 2047) // 2048):
            f.seek((F_LBA + i) * 2352 + 16); ob += f.read(2048)
    ob = ob[:F_SIZE]
    assert ob[0x1172:0x1179] == b'L.PUNCH', 'not the expected OPTION.Z'
    nb, _ = build(ob)
    here = os.path.dirname(os.path.abspath(__file__))
    open(os.path.join(here, 'OPTION_patched_v%d.Z' % VERSION), 'wb').write(nb)
    if src != dst: shutil.copyfile(src, dst)
    changed = 0
    with open(dst, 'r+b') as f:
        for i in range((F_SIZE + 2047) // 2048):
            a, b = i * 2048, min(i * 2048 + 2048, F_SIZE)
            if ob[a:b] == nb[a:b]: continue
            f.seek((F_LBA + i) * 2352); s = bytearray(f.read(2352))
            s[16:16 + (b - a)] = nb[a:b]
            fix_mode1(s)
            f.seek((F_LBA + i) * 2352); f.write(s); changed += 1
    print('sectors rewritten:', changed)

if __name__ == '__main__':
    main()
