"""Generates make_patch_v18.py from make_patch_v17.py (wipe detection + deferred preload)."""
s = open('make_patch_v17.py', encoding='utf-8').read()
doc = '''"""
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
'''
s = doc + s[3:]
lines = s.split('\n')
idx = [i for i, l in enumerate(lines) if l.startswith('src = _sub(src, "    mov #1,r0')]
assert len(idx) == 1
NEW = r'''src = _sub(src, "    .long 0             ; +36 PSLOT: next pinned slot (0..7)\n",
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
""")'''
lines[idx[0]] = NEW
s = '\n'.join(lines).replace('VERSION = 17', 'VERSION = 18')
open('make_patch_v18.py', 'w', encoding='utf-8').write(s)
