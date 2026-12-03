"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 8 = v7 + :

* VERSUS stage select: both players control the stage cursor and can
  confirm. The stage input routine 0x06015F74 used the chooser's pad
  (0x06053360 / 0x0605336C); now it gets a fake pad FAKEPAD (0.BIN
  0x06015B24, free) whose new-press word (+8) = P1 new | P2 new, written
  each frame by the replaced pad selection at 0x06015F80..0x06015F8D.
  Pool long 0x0601602C (was P2 pad, only user 0x06015F8C) -> FAKEPAD.
"""
import struct, sys, shutil, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_patch_v1 as v1, make_patch_v2 as v2, make_patch_v3 as v3, make_patch_v4 as v4
import make_patch_v7 as v7
from sh2asm import assemble

VERSION = 8
FILES = dict(v7.FILES)
patcher = v3.patcher
_vs, _ = assemble({v7.VS_ORG: v7.SRC_VS})
FAKEPAD = (v7.VS_ORG + len(_vs[v7.VS_ORG]) + 3) & ~3

def build_main(m):
    m = bytearray(v7.build_main(m)); put, expect = patcher(m, 0x06008000)
    rd = lambda a, n: int.from_bytes(m[a - 0x06008000:a - 0x06008000 + n], 'big')
    assert FAKEPAD + 12 <= 0x06015C8C
    put(FAKEPAD, bytes(12))
    expect(0x06015F80, '00ec20088b02dc28a0010009dc27')
    assert rd(0x06016028, 4) == 0x06053360 and rd(0x0601602C, 4) == 0x0605336C
    put(0x0601602C, struct.pack('>I', FAKEPAD))
    put(0x06015F80, struct.pack('>7H',
        0xD129,     # mov.l @(0x06016028),r1   P1 pad
        0x851A,     # mov.w @(20,r1),r0        P2 new press (0x06053374)
        0x6203,     # mov r0,r2
        0x8514,     # mov.w @(8,r1),r0         P1 new press
        0x202B,     # or r2,r0
        0xDC28,     # mov.l @(0x0601602C),r12  FAKEPAD
        0x81C4))    # mov.w r0,@(8,r12)
    print('0.BIN FAKEPAD at %08X' % FAKEPAD)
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
