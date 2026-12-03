"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 18 = v17 + :

* v17 test (Ymir): the cart was wiped right after the first file load at
  boot - the game changes the system clock (the SDDRVS.PAK sound driver is
  loaded again after it) and Ymir clears the cartridge RAM then, so the
  preloaded SELECT.Z / SELECT.PAK were gone (table full of zeros).
* CHK now keeps a signature (L_PAT) in the unused field +12 of table slot
  0 (0x2240000C) and checks it on every call; if it is gone the cart is
  set up again (A-bus registers, RAM test, table cleared).
* PRELOAD no longer runs inside the init itself: init sets VARS+40 = 1 and
  the next CHK (signature intact) runs it. At boot that is the load after
  the clock change, so the preload is done once and survives.

v17:

Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 17 = v15 + :

* The v11 load log is gone from the cache code (LOGIT and its 4 calls
  removed from the v12 source, which is re-assembled here; v16 only
  stubbed it).
* PRELOAD: when the 4MB cart is detected (first file load at boot, end of
  CHK), SELECT.Z (path-1 key fid|0x10000, exact size) and SELECT.PAK
  (path-2 key fid, whole sectors) are read into the pinned cart area, so
  even the first ARCADE character select comes from the cart. Boot takes
  the ~1.4 MB read longer. Without the cart nothing changes.
  PRELOAD uses the game's own open wrapper 0x06016AFC (sets the name
  pointer 0x060623B4 for PINCHK, NameToId through CNAME sets VARS.FID),
  size wrapper 0x06016B0E, the same read setup as path 2 (0x06038982,
  0x060391BC, 0x0603928C), and the cache's CCDREAD (BEGINREC + NwCdRead),
  CCHUNK (record 2KB chunks, r14 = private struct on the stack) and
  CCLOSE (commit when complete). VARS.FID and 0x060623B4 are restored, r8-r14
  preserved (CHK's callers CLOAD / CCDREAD keep their state in r12-r14).
"""
import sys, os, struct
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_patch_v12 as v12
from sh2asm import assemble

def _sub(s, old, new, count=1):
    assert s.count(old) == count, (old, s.count(old))
    return s.replace(old, new)

src = v12.SRC_CACHE
src = _sub(src, "    mov.l L_HBIT,r2\n    bsr LOGIT\n    or r4,r2\n", "", 2)
src = _sub(src, "    bsr LOGIT\n    mov r4,r2\n", "", 2)
a = src.index("; LOGIT:"); b = src.index("    mov.l r2,@r3\n", a) + len("    mov.l r2,@r3\n")
src = src[:a] + src[b:]
for l in ("L_HBIT:   .long 0x80000000\n", "L_LOG:    .long 0x06015B40\n", "L_LOGN:   .long 0x06015BC0\n"):
    src = _sub(src, l, "")
assert 'LOGIT' not in src and 'L_LOG' not in src
src = _sub(src, "    .long 0             ; +36 PSLOT: next pinned slot (0..7)\n",
           "    .long 0             ; +36 PSLOT: next pinned slot (0..7)\n    .long 0             ; +40 PRE: preload pending\n")
src = _sub(src, "    cmp/eq #1,r0\n    bt chk_yes\n    cmp/eq #2,r0\n    bt chk_no\n    mov #2,r0\n",
           "    cmp/eq #1,r0\n    bt chk_on\n    cmp/eq #2,r0\n    bt chk_no\nchk_init:\n    mov #2,r0\n")
src = _sub(src, "    mov #1,r0\n    mov.l r0,@r1\nchk_yes:\n    rts\n    mov #1,r0\n", """    mov #1,r0
    mov.l r0,@(40,r1)       ; preload at the next CHK
    mov.l r0,@r1
    mov.l L_TAB,r2
    mov.l L_PAT,r3
    mov.l r3,@(12,r2)       ; signature in the unused field of slot 0
chk_yes:
    rts
    mov #1,r0
chk_on:                     ; cart in use - still intact?
    mov.l L_TAB,r2
    mov.l @(12,r2),r2
    mov.l L_PAT,r3
    cmp/eq r2,r3
    bf chk_init             ; wiped (clock change): set it up again
    mov.l @(40,r1),r0
    tst r0,r0
    bt chk_yes
    mov #0,r0
    mov.l r0,@(40,r1)
    mov.l L_PRE,r0
    jmp @r0
    nop
""")
src = _sub(src, "L_VARS:   .long VARS\n", "L_VARS:   .long VARS\nL_PRE:    .long PRELOAD\n")

SRC_PRE = r'''
; ---------------------------------------------------------------- PRELOAD
; tail of CHK after a successful cart init (r1 = VARS). Returns r0 = 1.
PRELOAD:
    mov.l r14,@-r15
    mov.l r13,@-r15
    mov.l r12,@-r15
    sts.l pr,@-r15
    mov.l L_NAMEP,r0
    mov.l @r0,r0
    mov.l r0,@-r15          ; game name pointer
    mov.l @(12,r1),r0
    mov.l r0,@-r15          ; VARS.FID
    add #-36,r15
    mov r15,r14             ; +0 handle, +4 bytes, +8 sectors, +32 poll bytes
    mova PRETAB,r0
    mov r0,r12
pl_next:
    mov.l @r12+,r4          ; file name
    tst r4,r4
    bt pl_done
    mov.l L_OPENW,r0
    jsr @r0                 ; name ptr + NameToId (CNAME -> FID) + GFS_Open
    nop
    tst r0,r0
    bt pl_skip
    mov.l r0,@r14
    mov r14,r6
    add #8,r6
    mov r14,r5
    add #4,r5
    mov.l L_FSIZE,r1
    jsr @r1
    mov r0,r4
    mov #0,r5
    mov #0,r6
    mov.l L_RDP1,r0
    jsr @r0
    mov.l @r14,r4
    mov #0,r5
    mov.l L_RDP2,r0
    jsr @r0
    mov.l @r14,r4
    mov.l L_VARS,r1
    mov.l @(12,r1),r0
    mov.l @r12,r2
    or r2,r0
    mov.l r0,@(12,r1)       ; FID = cache key
    mov.l @(8,r14),r5
    mov.l L_CCDREAD,r0
    jsr @r0                 ; BEGINREC (pinned) + NwCdRead
    mov.l @r14,r4
    mov #1,r5
    mov.l L_RDP3,r0
    jsr @r0
    mov.l @r14,r4
    mov.l @(8,r14),r13
pl_chunk:
    mov.l L_CCHUNK,r0
    jsr @r0                 ; read one sector, record it
    nop
    dt r13
    bf pl_chunk
    mov.l L_VARS,r1
    mov.l @(4,r1),r0
    cmp/eq #1,r0
    bf pl_close
    mov.l @(24,r1),r2
    mov.l @(4,r14),r0
    mov.l r0,@(8,r2)        ; entry size = exact file size (path-1 hits copy it)
pl_close:
    mov.l L_CCLOSE,r0
    jsr @r0                 ; commit if complete, MODE = 0, GFS_Close
    mov.l @r14,r4
pl_skip:
    bra pl_next
    add #4,r12
pl_done:
    add #36,r15
    mov.l L_VARS,r1
    mov.l @r15+,r0
    mov.l r0,@(12,r1)
    mov.l @r15+,r0
    mov.l L_NAMEP,r1
    mov.l r0,@r1
    lds.l @r15+,pr
    mov.l @r15+,r12
    mov.l @r15+,r13
    mov.l @r15+,r14
    rts
    mov #1,r0
    .align 4
PRETAB:
    .long 0x060418D4, 0x00010000    ; "SELECT.Z"   (path 1, overlay)
    .long 0x0604134C, 0             ; "SELECT.PAK" (path 2)
    .long 0
L_OPENW:  .long 0x06016AFC
L_FSIZE:  .long 0x06016B0E
L_RDP1:   .long 0x06038982
L_RDP2:   .long 0x060391BC
L_RDP3:   .long 0x0603928C
L_NAMEP:  .long 0x060623B4
L_VARS:   .long VARS
L_CCDREAD: .long CCDREAD
L_CCHUNK: .long CCHUNK
L_CCLOSE: .long CCLOSE

'''
PRE_ORG, PRE_END = 0x06015B30, 0x06015C8C      # dead old code + v11 log area + old LBLCOL place
import make_patch_v15 as v15
# red palette data moves to the cache region (freed by the log), LBLCOL follows PRELOAD
src = _sub(src, "W_800:", "    .align 2\nREDPAL:   .word %s\nW_800:" % ','.join('0x%04X' % c for c in v15.RED))
SRC_LC = v15.SRC_LC
SRC_LC = SRC_LC[:SRC_LC.index("REDPAL:")]
v12.SRC_CACHE = src
_code, _lbl = assemble({v12.C_ORG: src, 0x06016EC6: v12.SRC_CHUNK, 0x06016BD4: v12.SRC_R3},
                       extra_labels=dict(v12.HOOK_LABELS, PRELOAD=PRE_ORG))
PRE_CODE, PRE_LBL = assemble({PRE_ORG: SRC_PRE + "\n    .align 4\n" + SRC_LC},
                             extra_labels={k: _lbl[k] for k in ('VARS', 'CCDREAD', 'CCHUNK', 'CCLOSE', 'REDPAL')})
assert len(PRE_CODE[PRE_ORG]) <= PRE_END - PRE_ORG, len(PRE_CODE[PRE_ORG])
print('PRELOAD+LBLCOL: %d of %d bytes at %08X, LBLCOL %08X; cache code %d of %d'
      % (len(PRE_CODE[PRE_ORG]), PRE_END - PRE_ORG, PRE_ORG, PRE_LBL['LBLCOL'],
         len(_code[v12.C_ORG]), v12.C_END - v12.C_ORG))
v12.CODE, v12.LBL = _code, _lbl

import make_patch_v14 as v14
VERSION = 18
FILES = dict(v15.FILES)
import make_patch_v3 as v3
from pcrefs import pcrefs

def build_main(m):
    m = bytearray(v15.build_main(m)); put, expect = v3.patcher(m, 0x06008000)
    assert not [r for r in pcrefs(bytes(m), 0x06008000, PRE_ORG, PRE_END) if not PRE_ORG <= r[0] < PRE_END]
    c = PRE_CODE[PRE_ORG]
    put(PRE_ORG, c + bytes(PRE_END - PRE_ORG - len(c)))
    return bytes(m)

def build_option(o):
    o = bytearray(v15.BUILDERS['OPTION.Z'](o)); put, expect = v3.patcher(o, 0x06066000)
    expect(0x06066970, '06015bc4')
    put(0x06066970, struct.pack('>I', PRE_LBL['LBLCOL']))
    return bytes(o)

BUILDERS = dict(v15.BUILDERS); BUILDERS['0.BIN'] = build_main; BUILDERS['OPTION.Z'] = build_option

def main():
    v14.FILES = FILES; v14.BUILDERS = BUILDERS; v14.VERSION = VERSION
    v14.main()

if __name__ == '__main__':
    main()
