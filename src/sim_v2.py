import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from sh2sim import CPU
import make_patch_v2 as m
from sh2asm import assemble
_, L = assemble({0x06015940: m.SRC_MAIN})
main = open('MAIN_test2.BIN','rb').read(); opt = open('OPTION_test2.Z','rb').read()
G, P1, P2, S1, S2 = 0x0604EDC0, 0x0604EFC0, 0x0604F3C0, 0x06062FC3, 0x06062FCF
for lvl in range(8):
    c = CPU(); c.load(0x06008000, main)
    c.wb(G+20, lvl); c.wb(P2+0xA1, 1); c.wb(P1+0xD0, 9); c.wb(S1, 2); c.wb(0x06062FC1, 5)
    c.call(L['MODE_A'], r4=G, r5=P1, r6=S1)
    assert c.rb(S1) == 3 and c.rb(P1+0xD0) == 0 and c.rb(S1+6) == 0 and c.rb(0x06062FC1) == 0
    c.call(L['SPEED_A'], r4=G, r5=P1, r6=S1); c.wb(S2, 3)
    c.call(L['SPEED_A'], r4=G, r5=P2, r6=S2)
    assert c.rb(S1) == 4 and c.rb(S2) == 4 and c.rb(0x06062FBF) == 3
    assert c.r16(G+86) == lvl, (lvl, c.r16(G+86))
    # versus
    c = CPU(); c.load(0x06008000, main); V1, V2 = 0x06062FE2, 0x06062FF2
    done = []
    c.stubs[0x06015C8C] = lambda cc: done.append((cc.R[4], cc.R[5]))
    c.wb(G+7, 3); c.wb(P2+0xA1, 1); c.wb(0x06062FE0, 0xFF)
    for s in (V1, V2): c.wb(s, 1); c.wb(s+6, 1); c.wb(s+8, 0)
    c.call(L['MODE_V'], r4=G, r5=P2, r6=V2)          # P2 finishes first
    assert c.rb(0x06062FE0) == 1 and c.rb(V2) == 2 and c.rb(V2+6) == 0 and c.rb(V2+8) == 1
    c.call(L['SPEED_V'], r4=G, r5=P2, r6=V2)
    assert done == [(G, P2)] and c.rb(V1+8) == 1 and c.rb(V2+9) == 1
    c.call(L['MODE_V'], r4=G, r5=P1, r6=V1)
    assert c.rb(0x06062FE0) == 1 and c.rb(V1) == 2
    c.call(L['SPEED_V'], r4=G, r5=P1, r6=V1)          # not chooser: waits
    assert len(done) == 1 and c.rb(V1+9) == 0
    c.wb(G+7, 1); c.wb(V2, 1); c.call(L['MODE_V'], r4=G, r5=P2, r6=V2); assert c.rb(V2) == 1  # inactive side
# OPTION value text
o = CPU(); o.load(0x06066000, opt); got = []
o.stubs[0x0601DD02] = lambda cc: got.append((cc.r16(cc.R[4]), cc.r16(cc.R[4]+2), cc.r16(cc.R[4]+4), cc.r16(cc.R[4]+6), cc.cstr(cc.r32(cc.R[4]+8))))
for v in range(8): o.call(0x06066A2A, r4=v)
print(got)
print('ok')
