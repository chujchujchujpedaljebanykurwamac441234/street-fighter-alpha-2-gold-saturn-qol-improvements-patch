"""v13: OPTION label colours + S-COMBO removed / BUTTON CONFIG moved. Runs the real draw routine."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from sh2sim import CPU
CFG = 0x06045D9A
def setup():
    c = CPU(); c.load(0x06008000, open('0.BIN_patched_v17', 'rb').read())
    c.load(0x06066000, open('OPTION.Z_patched_v17', 'rb').read())
    c.out = []
    def txt(c):
        r = c.R[4]; c.out.append((c.r16(r), c.r16(r + 2), c.r16(r + 4), c.cstr(c.r32(r + 8))))
    c.stubs[0x0601DD02] = txt
    def div(c): c.R[0] = c.R[1] // c.R[0]
    c.stubs[0x06032C18] = div
    for a in (0x0601D9A0, 0x0601DF6C, 0x0601DB7C): c.stubs[a] = lambda c: None
    return c
def draw(c, cur, **vals):
    c.out = []
    for k, v in vals.items(): c.wb(CFG + int(k[1:]), v)
    c.w16(0x0604EDA2, cur)
    c.call(0x060667D8, r4=CFG)
    return c.out
c = setup()
LBL = {'TIME LIMIT': 35, 'ROUNDS': 37, 'DAMAGE': 38, 'SPEED': 41}
def labels(out): return {s: (x, y, p) for x, y, p, s in out if s in ('DIFFICULTY', 'TIME LIMIT', 'ROUNDS', 'DAMAGE', 'SPEED', 'SHORTCUT', 'BUTTON CONFIG.', 'S-COMBO', 'BGM TEST')}
d = dict(o35=99, o36=0, o37=3, o38=1, o41=3, o33=1)
out = draw(c, 0, **d); L = labels(out)
print(L)
assert all(L[k][2] == 10 for k in LBL), 'defaults must be pal 10'
assert 'S-COMBO' not in L and L['BUTTON CONFIG.'][:2] == (3, 23)
assert not [o for o in out if o[3] in ('ON ', 'OFF') and o[1] == 23], 'S-COMBO value still drawn'
for name, var, val in (('TIME LIMIT', 35, 50), ('TIME LIMIT', 36, 1), ('ROUNDS', 37, 5), ('ROUNDS', 37, 1),
                       ('DAMAGE', 38, 3), ('SPEED', 41, 0), ('SPEED', 41, 7)):
    dd = dict(d); dd['o%d' % var] = val
    L = labels(draw(c, 0, **dd))
    assert L[name][2] == 15 and all(L[k][2] == 10 for k in LBL if k != name), (name, L)
    draw(c, 0, **d)
# cursor on a changed row keeps the cursor palette, and the record keeps pal 8 afterwards
dd = dict(d); dd['o37'] = 5
out = draw(c, 2, **dd)
r = [o for o in out if o[3] == 'ROUNDS']; print('ROUNDS draws with cursor:', r)
assert r[-1][2] == 0 and c.r16(0x0606701C + 4) == 15
# cursor index 6 = BUTTON CONFIG record
out = draw(c, 6, **d); print('cursor 6:', [o for o in out if o[2] == 0])
assert [o for o in out if o[2] == 0][-1][3] == 'BUTTON CONFIG.'
assert c.r32(0x06067304 + 24) == 0x06066694
print('OK')
import make_patch_v17, make_patch_v15 as m15
got = [c.r16(0x06054828 + 2 * i) for i in range(16)]
assert got == m15.RED and [c.r16(0x06053828 + 2 * i) for i in range(16)] == m15.RED and c.rb(0x06053643) == 1
print('red palette installed in CRAM shadow pal 15: OK')
