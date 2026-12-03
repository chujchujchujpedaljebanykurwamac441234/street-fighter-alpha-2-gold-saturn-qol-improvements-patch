"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 12 = v11 + :
  ring (non-pinned) files limited to 1 MB (L_MAXSZ 0x100000; the size check
  moved to br_ring so pinned SELECT.PAK 1.2 MB still fits). v11 log showed
  OPENING.BIN (1.17 MB, attract intro) evicting character files.

version 11 = v10 + load log:
  0x06015B40: last 32 cached-path loads (ring, 4 bytes each: key, bit31 =
  served from the cart; path 1 keys have 0x10000 set), 0x06015BC0: total
  number of logged loads (next slot = count & 31).

version 10 = v8 + cache v2
(v9 cache + pinned area):

* Test of v9 showed one ARCADE fight loads > 2.5 MB, so the FIFO ring
  evicted SELECT.PAK right before it was needed again. Now files whose
  name (game pointer 0x060623B4) starts with SELECT. / EFCT / STDEMO /
  PLAYER.Z are kept in a pinned area 0x22400400..0x22610000 (bump
  allocator, table slots 0..7, never evicted); everything else uses the
  ring 0x22610000..0x22800000 (slots 8..63).

v9 notes:

* 4MB RAM cartridge used as a file cache (fewer / shorter loading screens).
  With no 4MB cart (ID byte 0x24FFFFFF != 0x5C, or the RAM test fails) the
  game behaves exactly as before.
  Cart setup as Vampire Savior does it: 0x257EFFFE = 1, ASR0 0x25FE00B0 =
  0x23301FF0, AREF 0x25FE00B8 = 0x13 (done at the first file load).
  Cart layout: 0x22400000 table of 64 entries x 16 bytes {fid, addr, size},
  fid -1 = free; data 0x22400400..0x22800000 used as a ring buffer (a new
  file overwrites the oldest ones), table slots are reused round-robin.

  Game file layer (0.BIN, GFS library underneath) - three load paths:
   1. 0x06016A3E(name, dest): GFS_Load whole file. Pool 0x06016AB8
      (GFS_Load) -> CLOAD: hit = copy from cart, miss = GFS_Load + store.
   2. 0x06016C30(name, table): PAK stream, 2KB chunks via buffer 0x06061AB4
      (character / select / stage packs). Chunk reader 0x06016EC6 rewritten
      to call CCHUNK (play from cart / read CD + record).
   3. 0x06016B62(name, dest): whole file by GFS_NwFread. Read + poll block
      0x06016BD4..0x06016C0B rewritten to call CREAD3.
  Shared pools: 0x06016CFC NameToId -> CNAME (remembers the file id),
  0x06016D14 GFS_NwCdRead -> CCDREAD (hit: skip CD, play; miss: CD + start
  recording), 0x06016D20 GFS_Close -> CCLOSE (commits a complete recording).
  Code + variables in the dead old ARCADE MODE/SPEED routines
  0x060144E8..0x0601496E (dead since v2, no references left).
  Path 1 entries are keyed fid | 0x10000 (exact file size); paths 2/3
  entries are keyed fid and hold whole sectors, exactly what GFS wrote.
  Data copied out of RAM that was just filled by DMA is read through the
  cache-through alias (| 0x20000000).
"""
import struct, sys, shutil, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_patch_v1 as v1, make_patch_v2 as v2, make_patch_v3 as v3, make_patch_v4 as v4
import make_patch_v8 as v8
from sh2asm import assemble
from pcrefs import pcrefs

VERSION = 12
FILES = dict(v8.FILES)
patcher = v3.patcher

C_ORG, C_END = 0x060144E8, 0x0601496E

GAME = {
    'G_N2ID': 0x0603871C, 'G_LOAD': 0x06038BEA, 'G_CDREAD': 0x06038E68,
    'G_FREAD': 0x06038D8A, 'G_CLOSE': 0x06038964, 'G_POLL': 0x06016E6A,
}

SRC_CACHE = r'''
; ---------------------------------------------------------------- variables
VARS:
    .long 0             ; +0  ST: 0 unknown, 1 cart ok, 2 no cart
    .long 0             ; +4  MODE: 0 off, 1 recording, 2 playing
    .long 0             ; +8  SLOT: next table slot
    .long 0             ; +12 FID: last NameToId result
    .long 0             ; +16 P: cart read/write pointer
    .long 0             ; +20 END: end of the recording
    .long 0             ; +24 ENT: entry being recorded
    .long 0             ; +28 W: ring write pointer
    .long 0             ; +32 PW: pinned area write pointer
    .long 0             ; +36 PSLOT: next pinned slot (0..7)

; ---------------------------------------------------------------- CHK
; r0 = 1 if the cache can be used. Uses r0-r3.
CHK:
    mov.l L_VARS,r1
    mov.l @r1,r0
    cmp/eq #1,r0
    bt chk_yes
    cmp/eq #2,r0
    bt chk_no
    mov #2,r0
    mov.l r0,@r1
    mov.l L_CARTID,r2
    mov.b @r2,r0
    extu.b r0,r0
    cmp/eq #0x5C,r0
    bf chk_no
    mov.l L_CWE,r2
    mov #1,r3
    mov.w r3,@r2
    mov.l L_ASR0,r2
    mov.l L_ASR0V,r3
    mov.l r3,@r2
    mov.l L_AREF,r2
    mov #0x13,r3
    mov.l r3,@r2
    mov.l L_DSTART,r2
    mov.l L_PAT,r3
    mov.l r3,@r2
    mov.l L_DLAST,r2
    not r3,r0
    mov.l r0,@r2
    mov.l @r2,r2
    cmp/eq r0,r2
    bf chk_no
    mov.l L_DSTART,r2
    mov.l @r2,r2
    cmp/eq r3,r2
    bf chk_no
    mov.l L_TAB,r2
    mov #64,r3
    mov #-1,r0
chk_clr:
    mov.l r0,@r2
    dt r3
    bf/s chk_clr
    add #16,r2
    mov.l L_DSTART,r2
    mov.l r2,@(32,r1)
    mov.l L_RSTART,r2
    mov.l r2,@(28,r1)
    mov #8,r0
    mov.l r0,@(8,r1)
    mov #0,r0
    mov.l r0,@(36,r1)
    mov.l r0,@(4,r1)
    mov #1,r0
    mov.l r0,@r1
chk_yes:
    rts
    mov #1,r0
chk_no:
    rts
    mov #0,r0

; ---------------------------------------------------------------- LOOKUP
; r4 = fid -> r0 = table entry or 0. Uses r0-r3.
LOOKUP:
    cmp/pz r4
    bf lk_miss
    mov.l L_TAB,r1
    mov #64,r3
lk1:
    mov.l @r1,r2
    cmp/eq r4,r2
    bt lk_hit
    dt r3
    bf/s lk1
    add #16,r1
lk_miss:
    rts
    mov #0,r0
lk_hit:
    rts
    mov r1,r0

; ---------------------------------------------------------------- BEGINREC
; r5 = size in bytes. Reserves cart space, MODE = 1 (or 0 if it cannot).
; r0 = 1 if recording. Uses r0-r3, r5-r7.
BEGINREC:
    mov.l L_VARS,r1
    tst r5,r5
    bt br_no
    mov r5,r7               ; exact size
    add #3,r5
    mov #-4,r0
    and r0,r5
    sts.l pr,@-r15
    bsr PINCHK
    nop
    lds.l @r15+,pr
    mov.l L_VARS,r1
    tst r0,r0
    bt br_ring
    mov.l @(36,r1),r0       ; pinned slot
    cmp/eq #8,r0
    bt br_ring
    mov.l @(32,r1),r6       ; PW
    mov r6,r2
    add r5,r2
    mov.l L_PEND,r3
    cmp/hi r3,r2
    bt br_ring
    mov.l r2,@(32,r1)
    mov.l r2,@(20,r1)       ; END
    mov.l r6,@(16,r1)       ; P
    mov r0,r2
    add #1,r0
    bra br_entry
    mov.l r0,@(36,r1)
br_ring:
    mov.l L_MAXSZ,r2
    cmp/hi r2,r5
    bt br_no
    mov.l @(28,r1),r6
    mov r6,r0
    add r5,r0
    mov.l L_DEND,r2
    cmp/hi r2,r0
    bf br_fit
    mov.l L_RSTART,r6
    mov r6,r0
    add r5,r0
br_fit:
    mov.l r0,@(28,r1)       ; W
    mov.l r0,@(20,r1)       ; END
    mov.l r6,@(16,r1)       ; P
    mov.l L_TAB,r2
    mov #64,r3
br_inv:                     ; drop entries overlapping [r6, r0)
    mov.l @(4,r2),r5
    cmp/hs r0,r5
    bt br_next
    mov.l r7,@-r15
    mov.l @(8,r2),r7
    add r5,r7
    cmp/hi r6,r7
    mov.l @r15+,r7
    bf br_next
    mov #-1,r5
    mov.l r5,@r2
br_next:
    dt r3
    bf/s br_inv
    add #16,r2
    mov.l @(8,r1),r0        ; ring slot 8..63
    mov r0,r2
    add #1,r0
    cmp/eq #64,r0
    bf br_s
    mov #8,r0
br_s:
    mov.l r0,@(8,r1)
br_entry:                   ; r2 = slot, r6 = start, r7 = size
    shll2 r2
    shll2 r2
    mov.l L_TAB,r3
    add r3,r2
    mov #-1,r0
    mov.l r0,@r2            ; pending
    mov.l r6,@(4,r2)
    mov.l r7,@(8,r2)
    mov.l r2,@(24,r1)
    mov #1,r0
    rts
    mov.l r0,@(4,r1)
br_no:
    mov #0,r0
    rts
    mov.l r0,@(4,r1)

; PINCHK: r0 = 1 if the file name (@0x060623B4) starts with a pinned prefix
; uses r0-r3, r6
PINCHK:
    mov.l L_NAMEP,r0
    mov.l @r0,r3
    mova PINS,r0
    mov r0,r1
pk_next:
    mov.b @r1,r0
    tst r0,r0
    bt pk_no
    mov r3,r2
pk_cmp:
    mov.b @r1+,r0
    tst r0,r0
    bt pk_yes
    mov.b @r2+,r6
    cmp/eq r0,r6
    bt pk_cmp
pk_skip:
    mov.b @r1+,r0
    tst r0,r0
    bf pk_skip
    bra pk_next
    nop
pk_yes:
    rts
    mov #1,r0
pk_no:
    rts
    mov #0,r0
    .align 4
PINS:
    .ascii "SELECT."
    .byte 0
    .ascii "EFCT"
    .byte 0
    .ascii "STDEMO"
    .byte 0
    .ascii "PLAYER.Z"
    .byte 0, 0
    .align 2

; ---------------------------------------------------------------- COMMIT
COMMIT:
    mov.l L_VARS,r1
    mov.l @(24,r1),r2
    mov.l @(12,r1),r0
    mov.l r0,@r2
    mov #0,r0
    rts
    mov.l r0,@(4,r1)

; ---------------------------------------------------------------- COPY
; r4 = dst, r5 = src, r6 = bytes. Uses r0, r3-r6.
COPY:
    mov r4,r0
    or r5,r0
    tst #3,r0
    bf cp_b
    mov r6,r3
    shlr2 r3
    tst r3,r3
    bt cp_b
cp_l:
    mov.l @r5+,r0
    mov.l r0,@r4
    dt r3
    bf/s cp_l
    add #4,r4
    mov #3,r0
    and r0,r6
cp_b:
    tst r6,r6
    bt cp_done
cp_b1:
    mov.b @r5+,r0
    mov.b r0,@r4
    dt r6
    bf/s cp_b1
    add #1,r4
cp_done:
    rts
    nop

; ---------------------------------------------------------------- CNAME
; replaces NameToId for paths 2/3: remembers the file id
CNAME:
    sts.l pr,@-r15
    mov.l L_N2ID,r0
    jsr @r0
    nop
    mov.l L_VARS,r1
    mov.l r0,@(12,r1)
    lds.l @r15+,pr
    rts
    nop

; ---------------------------------------------------------------- CLOAD
; replaces GFS_Load(r4 fid, r5 ofs = 0, r6 dest, r7 size = -1) of path 1
CLOAD:
    mov.l r14,@-r15
    mov.l r13,@-r15
    mov.l r12,@-r15
    sts.l pr,@-r15
    mov.l r7,@-r15
    mov r4,r14
    mov r6,r13
    bsr CHK
    mov r5,r12
    tst r0,r0
    bt cl_orig
    mov.l L_K1,r4
    bsr LOOKUP
    or r14,r4               ; key = fid | 0x10000 (exact-size entries)
    tst r0,r0
    bt cl_miss
    mov.l L_HBIT,r2
    bsr LOGIT
    or r4,r2
    mov.l @(8,r0),r6        ; hit
    mov.l @(4,r0),r5
    mov r6,r14
    bsr COPY
    mov r13,r4
    bra cl_ret
    mov r14,r0
cl_miss:
    bsr LOGIT
    mov r4,r2
    mov.l @r15,r7
    mov r12,r5
    mov r13,r6
    mov.l L_LOAD,r0
    jsr @r0
    mov r14,r4
    cmp/pl r0
    bf cl_ret
    mov.l L_VARS,r1
    mov.l L_K1,r2
    or r14,r2
    mov.l r2,@(12,r1)       ; FID = key
    mov r0,r14              ; bytes loaded
    bsr BEGINREC
    mov r0,r5
    tst r0,r0
    bt cl_ret0
    mov.l L_VARS,r1
    mov.l @(16,r1),r4
    mov.l L_UNC,r0
    or r13,r0
    mov r0,r5
    bsr COPY
    mov r14,r6
    bsr COMMIT
    nop
cl_ret0:
    mov r14,r0
cl_ret:
    add #4,r15
    lds.l @r15+,pr
    mov.l @r15+,r12
    mov.l @r15+,r13
    rts
    mov.l @r15+,r14
cl_orig:
    mov.l @r15+,r7
    mov r12,r5
    mov r13,r6
    mov r14,r4
    lds.l @r15+,pr
    mov.l @r15+,r12
    mov.l @r15+,r13
    mov.l L_LOAD,r0
    jmp @r0
    mov.l @r15+,r14

; ---------------------------------------------------------------- CCDREAD
; replaces GFS_NwCdRead(r4 handle, r5 sectors) of paths 2/3
CCDREAD:
    mov.l r14,@-r15
    mov.l r13,@-r15
    sts.l pr,@-r15
    mov r4,r14
    mov r5,r13
    mov.l L_VARS,r1
    mov #0,r0
    bsr CHK
    mov.l r0,@(4,r1)
    tst r0,r0
    bt ccd_cd
    mov.l L_VARS,r1
    bsr LOOKUP
    mov.l @(12,r1),r4
    tst r0,r0
    bt ccd_rec
    mov.l L_HBIT,r2
    bsr LOGIT
    or r4,r2
    mov.l L_VARS,r1         ; hit: no CD read at all
    mov.l @(4,r0),r2
    mov.l r2,@(16,r1)
    mov #2,r0
    bra ccd_ret
    mov.l r0,@(4,r1)
ccd_rec:
    bsr LOGIT
    mov r4,r2
    mov r13,r5
    shll8 r5
    shll2 r5
    bsr BEGINREC
    shll r5
ccd_cd:
    mov r13,r5
    mov.l L_CDREAD,r0
    jsr @r0
    mov r14,r4
ccd_ret:
    lds.l @r15+,pr
    mov.l @r15+,r13
    rts
    mov.l @r15+,r14

; ---------------------------------------------------------------- CCHUNK
; path 2: fill the 2KB buffer, r14 = 0x06062380 (game struct, +32 = bytes)
CCHUNK:
    sts.l pr,@-r15
    add #-8,r15
    mov.l L_VARS,r1
    mov.l @(4,r1),r0
    cmp/eq #2,r0
    bf ch_cd
    mov.l @(16,r1),r5
    mov.l L_BUF,r4
    mov.w W_800,r6
    mov r5,r0
    add r6,r0
    mov.l r0,@(16,r1)
    bsr COPY
    mov.l r6,@(32,r14)
    bra ch_ret
    nop
ch_cd:
    mov.l L_BUF,r6
    mov.w W_800,r7
    mov #1,r5
    mov.l L_FREAD,r0
    jsr @r0
    mov.l @r14,r4
ch_poll:
    mov r14,r6
    add #32,r6
    mov r15,r5
    mov.l L_POLL,r0
    jsr @r0
    mov.l @r14,r4
    extu.b r0,r0
    cmp/eq #1,r0
    bt ch_got
    mov.w W_800,r2
    mov.l @(32,r14),r3
    cmp/hs r2,r3
    bf ch_poll
ch_got:
    mov.l L_VARS,r1
    mov.l @(4,r1),r0
    cmp/eq #1,r0
    bf ch_ret
    mov.l @(16,r1),r4
    mov.l @(20,r1),r2
    mov.w W_800,r6
    mov r4,r0
    add r6,r0
    cmp/hi r2,r0
    bt ch_abort
    mov.l r0,@(16,r1)
    mov.l L_BUFU,r5
    bsr COPY
    nop
    bra ch_ret
    nop
ch_abort:
    mov #0,r0
    mov.l r0,@(4,r1)
ch_ret:
    add #8,r15
    lds.l @r15+,pr
    rts
    nop

; ---------------------------------------------------------------- CREAD3
; path 3: r4 handle, r5 sectors, r6 dest, r7 file bytes
CREAD3:
    mov.l r14,@-r15
    mov.l r13,@-r15
    mov.l r12,@-r15
    mov.l r11,@-r15
    sts.l pr,@-r15
    add #-8,r15
    mov r4,r14
    mov r6,r13
    mov r7,r12
    mov r5,r11
    shll8 r11
    shll2 r11
    shll r11
    mov.l L_VARS,r1
    mov.l @(4,r1),r0
    cmp/eq #2,r0
    bf r3_cd
    mov.l @(16,r1),r5
    mov r13,r4
    bsr COPY
    mov r11,r6              ; whole sectors, as GFS_NwFread writes them
    bra r3_ret
    nop
r3_cd:
    mov r11,r7
    mov r13,r6
    mov.l L_FREAD,r0
    jsr @r0
    mov r14,r4
r3_poll:
    mov r15,r6
    add #4,r6
    mov r15,r5
    mov.l L_POLL,r0
    jsr @r0
    mov r14,r4
    extu.b r0,r0
    cmp/eq #1,r0
    bt r3_got
    mov.l @(4,r15),r3
    cmp/hs r11,r3
    bf r3_poll
r3_got:
    mov.l L_VARS,r1
    mov.l @(4,r1),r0
    cmp/eq #1,r0
    bf r3_ret
    mov.l @(16,r1),r4
    mov.l L_UNC,r0
    or r13,r0
    mov r0,r5
    bsr COPY
    mov r11,r6
    mov.l L_VARS,r1
    mov.l @(20,r1),r0
    mov.l r0,@(16,r1)       ; complete
r3_ret:
    add #8,r15
    lds.l @r15+,pr
    mov.l @r15+,r11
    mov.l @r15+,r12
    mov.l @r15+,r13
    rts
    mov.l @r15+,r14

; ---------------------------------------------------------------- CCLOSE
; replaces GFS_Close(r4 handle) of paths 2/3
CCLOSE:
    mov.l L_VARS,r1
    mov.l @(4,r1),r0
    cmp/eq #1,r0
    bf cc_done
    mov.l @(16,r1),r2
    mov.l @(20,r1),r3
    cmp/eq r2,r3
    bf cc_done
    mov.l @(24,r1),r2
    mov.l @(12,r1),r0
    mov.l r0,@r2
cc_done:
    mov #0,r0
    mov.l r0,@(4,r1)
    mov.l L_CLOSE,r0
    jmp @r0
    nop

; LOGIT: r2 = value -> log ring 0x06015B40. Uses r1-r3 only.
LOGIT:
    mov.l L_LOGN,r1
    mov.l @r1,r3
    add #1,r3
    mov.l r3,@r1
    add #-1,r3
    shll2 r3
    mov #0x7C,r1
    and r1,r3
    mov.l L_LOG,r1
    add r1,r3
    rts
    mov.l r2,@r3

W_800:  .word 0x0800
    .align 4
L_VARS:   .long VARS
L_CARTID: .long 0x24FFFFFF
L_CWE:    .long 0x257EFFFE
L_ASR0:   .long 0x25FE00B0
L_ASR0V:  .long 0x23301FF0
L_AREF:   .long 0x25FE00B8
L_PAT:    .long 0x5AA5C33C
L_TAB:    .long 0x22400000
L_DSTART: .long 0x22400400
L_DEND:   .long 0x22800000
L_PEND:   .long 0x22610000
L_RSTART: .long 0x22610000
L_NAMEP:  .long 0x060623B4
L_HBIT:   .long 0x80000000
L_LOG:    .long 0x06015B40
L_LOGN:   .long 0x06015BC0
L_DLAST:  .long 0x227FFFFC
L_MAXSZ:  .long 0x00100000
L_UNC:    .long 0x20000000
L_K1:     .long 0x00010000
L_BUF:    .long 0x06061AB4
L_BUFU:   .long 0x26061AB4
L_N2ID:   .long G_N2ID
L_LOAD:   .long G_LOAD
L_CDREAD: .long G_CDREAD
L_FREAD:  .long G_FREAD
L_POLL:   .long G_POLL
L_CLOSE:  .long G_CLOSE
'''

SRC_CHUNK = r'''
; 0x06016EC6: chunk reader of path 2, read part -> CCHUNK
    mov.l r14,@-r15
    mov.l r13,@-r15
    sts.l pr,@-r15
    add #-8,r15
    mov.l r4,@(4,r15)
    mov.l P_2380,r14
    mov.l P_23AC,r13
    mov.l P_CCH,r3
    jsr @r3
    nop
    bra K_CONT
    nop
'''
SRC_R3 = r'''
; 0x06016BD4: path 3 read + poll -> CREAD3
    mov r14,r4
    mov.l @r15,r5
    mov.l @(16,r15),r6
    mov.l @(12,r15),r7
    mov.l L_CR3,r3
    jsr @r3
    nop
    bra K_CLOSE3
    nop
    .align 4
L_CR3: .long CREAD3
'''
HOOK_LABELS = dict(GAME, P_2380=0x06016F2C, P_23AC=0x06016F30, P_CCH=0x06016F34,
                   K_CONT=0x06016F38, K_CLOSE3=0x06016C0C)
CODE, LBL = assemble({C_ORG: SRC_CACHE, 0x06016EC6: SRC_CHUNK, 0x06016BD4: SRC_R3},
                     extra_labels=HOOK_LABELS)

POOLS = {0x06016AB8: (GAME['G_LOAD'], 'CLOAD'), 0x06016CFC: (GAME['G_N2ID'], 'CNAME'),
         0x06016D14: (GAME['G_CDREAD'], 'CCDREAD'), 0x06016D20: (GAME['G_CLOSE'], 'CCLOSE'),
         0x06016F34: (GAME['G_FREAD'], 'CCHUNK')}

def fill(code, n):
    assert len(code) <= n and len(code) % 2 == 0
    return code + b'\x00\x09' * ((n - len(code)) // 2)

def build_main(m):
    m = bytearray(v8.build_main(m)); put, expect = patcher(m, 0x06008000)
    rd = lambda a, n: int.from_bytes(m[a - 0x06008000:a - 0x06008000 + n], 'big')
    B = 0x06008000
    # free region must be unreferenced
    refs = [r for r in pcrefs(bytes(m), B, C_ORG, C_END) if not C_ORG <= r[0] < C_END]
    refs = [r for r in refs if not 0x0600 <= rd(r[0] - 2, 2) <= 0x060F]   # low halves of pointers (data)
    assert not refs, refs
    for o in range(0, len(m) - 3, 2):
        assert not C_ORG <= rd(B + o, 4) < C_END or C_ORG <= B + o < C_END
    c = CODE[C_ORG]
    assert len(c) <= C_END - C_ORG, len(c)
    put(C_ORG, fill(c, C_END - C_ORG))
    assert v8.FAKEPAD + 12 <= 0x06015B40
    assert not [r for r in pcrefs(bytes(m), B, 0x06015B30, 0x06015C8C) if not 0x06015B30 <= r[0] < 0x06015C8C]
    put(0x06015B40, bytes(0x84))
    print('0.BIN cache code: %d of %d bytes at %08X' % (len(c), C_END - C_ORG, C_ORG))
    # hooks
    expect(0x06016EC6, 'e501d31a2fe62fd64f22d6157ff8de151f41dd159711430b64e266e3762065f3'
                       'bfc064e26403604c88018922920553e833228bf2a01d0009')
    put(0x06016EC6, fill(CODE[0x06016EC6], 0x06016EFE - 0x06016EC6))
    expect(0x06016BD4, '67f2471856f44708')
    expect(0x06016C0C, 'd344430b64e3')
    put(0x06016BD4, fill(CODE[0x06016BD4], 0x06016C0C - 0x06016BD4))
    for a, (old, new) in POOLS.items():
        assert rd(a, 4) == old, hex(a)
        put(a, struct.pack('>I', LBL[new]))
    for k in ('CHK', 'LOOKUP', 'BEGINREC', 'COPY', 'CNAME', 'CLOAD', 'CCDREAD', 'CCHUNK',
              'CREAD3', 'CCLOSE', 'VARS'):
        print('  %-8s %08X' % (k, LBL[k]))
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
