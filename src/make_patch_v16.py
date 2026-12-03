"""
Street Fighter Zero 2' / Alpha 2 Gold (Saturn) - version 16 = v15 + :

* The v11 diagnostic load log is switched off: LOGIT (cache code, v12
  label) becomes `rts / nop`, so nothing is written to 0x06015B40..BC3
  any more. Its callers already treat r1-r3 as clobbered, so the cache
  behaves exactly as in v15.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_patch_v3 as v3, make_patch_v12 as v12, make_patch_v14 as v14, make_patch_v15 as v15

VERSION = 16
FILES = dict(v15.FILES)

def build_main(m):
    m = bytearray(v15.build_main(m)); put, expect = v3.patcher(m, 0x06008000)
    a = v12.LBL['LOGIT']
    expect(a, v12.CODE[v12.C_ORG][a - v12.C_ORG:a - v12.C_ORG + 8].hex())
    put(a, bytes.fromhex('000b0009'))
    print('0.BIN load log off: LOGIT %08X = rts/nop' % a)
    return bytes(m)

BUILDERS = dict(v15.BUILDERS); BUILDERS['0.BIN'] = build_main

def main():
    v14.FILES = FILES; v14.BUILDERS = BUILDERS; v14.VERSION = VERSION
    v14.main()

if __name__ == '__main__':
    main()
