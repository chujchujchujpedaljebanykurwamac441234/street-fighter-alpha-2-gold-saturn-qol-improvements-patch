"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 14 = v13 + :

* Rolento stage (STAGE0E.PAK, 4bpp 16x16 characters, 128 bytes each): the
  standing barrels' "B-2157" become "B-2137". The '5' glyph (4x5 px) in
  characters 898 and 951 (x 11..14, rows 2..6) is turned into a '3': at row
  3 the left pixel takes the background value and the right pixel the
  digit value of that column.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_patch_v1 as v1, make_patch_v2 as v2, make_patch_v4 as v4
import make_patch_v13 as v13

VERSION = 14
FILES = dict(v13.FILES)
FILES['STAGE0E.PAK'] = (13206, 438272, 0)

def px_off(ch, x, y):
    return ch * 128 + ((y // 8) * 2 + x // 8) * 32 + (y % 8) * 4 + (x % 8) // 2
def getpx(b, ch, x, y):
    v = b[px_off(ch, x, y)]; return v >> 4 if x % 2 == 0 else v & 15
def setpx(b, ch, x, y, val):
    o = px_off(ch, x, y)
    b[o] = (b[o] & 0x0F) | (val << 4) if x % 2 == 0 else (b[o] & 0xF0) | val

def is_five(b, ch, x0, y0):
    pat = ["####", "#...", "####", "...#", "####"]
    dk = [getpx(b, ch, x0 + dx, y0 + dy) for dy in range(5) for dx in range(4) if pat[dy][dx] == '#']
    lt = [getpx(b, ch, x0 + dx, y0 + dy) for dy in range(5) for dx in range(4) if pat[dy][dx] != '#']
    return max(dk) < min(lt)

def build_stage(s):
    s = bytearray(s)
    for ch in (898, 951):
        x0, y0 = 11, 2
        assert is_five(s, ch, x0, y0), ch
        bg = getpx(s, ch, x0, y0 - 1)              # background above the glyph, same column
        dark = getpx(s, ch, x0 + 3, y0 + 3)         # digit colour of the right column
        setpx(s, ch, x0, y0 + 1, bg)
        setpx(s, ch, x0 + 3, y0 + 1, dark)
    return bytes(s)

BUILDERS = dict(v13.BUILDERS); BUILDERS['STAGE0E.PAK'] = build_stage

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
    if src != dst:
        import shutil; shutil.copyfile(src, dst)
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
