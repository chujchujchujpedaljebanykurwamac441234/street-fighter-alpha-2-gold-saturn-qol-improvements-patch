"""
Generic tiny SH-2 interpreter for testing patched routines.

    cpu = CPU()
    cpu.load(0x06066000, overlay_bytes)        # any number of images
    cpu.stubs[0x0601DD02] = lambda c: ...      # external function: called instead, returns to PR
    cpu.call(0x06066B90, r4=..., r5=...)       # runs until it returns
Memory is sparse (dict) on top of loaded images; writes go to a dict overlay.
"""
import struct
M = 0xFFFFFFFF
def sx8(v): v &= 0xFF; return v - 0x100 if v & 0x80 else v
def sx16(v): v &= 0xFFFF; return v - 0x10000 if v & 0x8000 else v
def s32(v): v &= M; return v - (1 << 32) if v >> 31 else v

class CPU:
    RET = 0xDEAD0000
    def __init__(self):
        self.images = []; self.mem = {}; self.stubs = {}; self.R = [0] * 16
        self.T = 0; self.PR = 0; self.MACL = 0; self.steps = 0
    def load(self, base, data): self.images.append((base, bytearray(data)))
    def rb(self, a):
        a &= M
        if a in self.mem: return self.mem[a]
        for b, d in self.images:
            if b <= a < b + len(d): return d[a - b]
        return 0
    def wb(self, a, v): self.mem[a & M] = v & 0xFF
    def r16(self, a): return self.rb(a) << 8 | self.rb(a + 1)
    def r32(self, a): return self.r16(a) << 16 | self.r16(a + 2)
    def w16(self, a, v): self.wb(a, v >> 8); self.wb(a + 1, v)
    def w32(self, a, v): self.w16(a, v >> 16); self.w16(a + 2, v)
    def read(self, a, n): return bytes(self.rb(a + i) for i in range(n))
    def cstr(self, a, term=0x40):
        s = b''
        while self.rb(a) != term and len(s) < 200: s += bytes([self.rb(a)]); a += 1
        return s.decode('latin1')

    def call(self, entry, sp=0x060FF000, maxsteps=500000, **regs):
        R = self.R
        for i in range(16): R[i] = 0x5A5A0000 + i      # garbage in scratch regs
        for k, v in regs.items(): R[int(k[1:])] = v & M
        R[15] = sp
        saved = R[8:15]
        self.PR = self.RET; pc = entry; delay = None
        while True:
            self.steps += 1; maxsteps -= 1; assert maxsteps > 0, 'runaway'
            if delay is None:
                if pc == self.RET:
                    assert R[15] == sp, 'stack imbalance %08X' % R[15]
                    assert R[8:15] == saved, 'callee-saved regs clobbered'
                    return R[0]
                if pc in self.stubs:
                    self.stubs[pc](self)
                    for i in range(1, 8): R[i] = 0xBAD00000 + i   # callee may clobber r1-r7
                    pc = self.PR; continue
            npc, br = self.step(pc, delay is not None)
            if delay is not None:
                assert br is None, 'branch in delay slot'
                pc = delay; delay = None; continue
            if br is not None:
                if br[1]: delay = br[0]; pc = npc
                else: pc = br[0]
            else: pc = npc

    def step(self, pc, in_delay):
        R = self.R; op = self.r16(pc); n = (op >> 8) & 15; m = (op >> 4) & 15
        hi = op >> 12; lo = op & 15; nxt = pc + 2; br = None
        def ea_disp(sz): return (R[m] + (op & 15) * sz) & M
        if op == 0x0009: pass
        elif op == 0x000B: br = (self.PR, True)
        elif op == 0x0008: self.T = 0
        elif op == 0x0018: self.T = 1
        elif hi == 0xD: R[n] = self.r32((pc & ~3) + 4 + (op & 0xFF) * 4)
        elif hi == 0x9: R[n] = sx16(self.r16(pc + 4 + (op & 0xFF) * 2)) & M
        elif op >> 8 == 0xC7: R[0] = ((pc & ~3) + 4 + (op & 0xFF) * 4) & M
        elif op >> 8 == 0xC8: self.T = int(R[0] & (op & 0xFF) == 0)
        elif op >> 8 == 0xC9: R[0] &= op & 0xFF
        elif op >> 8 == 0xCA: R[0] ^= op & 0xFF
        elif op >> 8 == 0xCB: R[0] |= op & 0xFF
        elif op >> 8 == 0x88: self.T = int(R[0] == (sx8(op) & M))
        elif hi == 0xE: R[n] = sx8(op) & M
        elif hi == 0x7: R[n] = (R[n] + sx8(op)) & M
        elif hi == 0x6:
            if lo == 0: R[n] = sx8(self.rb(R[m])) & M
            elif lo == 1: R[n] = sx16(self.r16(R[m])) & M
            elif lo == 2: R[n] = self.r32(R[m])
            elif lo == 3: R[n] = R[m]
            elif lo in (4, 5, 6):
                sz = 1 << (lo - 4); a = R[m]
                v = sx8(self.rb(a)) if sz == 1 else sx16(self.r16(a)) if sz == 2 else self.r32(a)
                if n != m: R[m] = (R[m] + sz) & M
                R[n] = v & M
            elif lo == 7: R[n] = ~R[m] & M
            elif lo == 8: R[n] = (R[m] & 0xFFFF0000) | ((R[m] & 0xFF) << 8) | ((R[m] >> 8) & 0xFF)
            elif lo == 9: R[n] = ((R[m] << 16) | (R[m] >> 16)) & M
            elif lo == 0xB: R[n] = (-R[m]) & M
            elif lo == 0xC: R[n] = R[m] & 0xFF
            elif lo == 0xD: R[n] = R[m] & 0xFFFF
            elif lo == 0xE: R[n] = sx8(R[m]) & M
            elif lo == 0xF: R[n] = sx16(R[m]) & M
            else: raise Exception('op %04X at %08X' % (op, pc))
        elif hi == 0x2:
            if lo in (0, 1, 2):
                a = R[n]
                if lo == 0: self.wb(a, R[m])
                elif lo == 1: self.w16(a, R[m])
                else: self.w32(a, R[m])
            elif lo in (4, 5, 6):
                sz = 1 << (lo - 4); v = R[m]; R[n] = (R[n] - sz) & M; a = R[n]
                if sz == 1: self.wb(a, v)
                elif sz == 2: self.w16(a, v)
                else: self.w32(a, v)
            elif lo == 8: self.T = int(R[n] & R[m] == 0)
            elif lo == 9: R[n] &= R[m]
            elif lo == 0xA: R[n] ^= R[m]
            elif lo == 0xB: R[n] |= R[m]
            elif lo == 0xE: self.MACL = ((R[n] & 0xFFFF) * (R[m] & 0xFFFF)) & M
            elif lo == 0xF: self.MACL = (sx16(R[n]) * sx16(R[m])) & M
            else: raise Exception('op %04X at %08X' % (op, pc))
        elif hi == 0x3:
            a, b = R[n], R[m]
            if lo == 0: self.T = int(a == b)
            elif lo == 2: self.T = int(a >= b)
            elif lo == 3: self.T = int(s32(a) >= s32(b))
            elif lo == 6: self.T = int(a > b)
            elif lo == 7: self.T = int(s32(a) > s32(b))
            elif lo == 8: R[n] = (a - b) & M
            elif lo == 0xC: R[n] = (a + b) & M
            else: raise Exception('op %04X at %08X' % (op, pc))
        elif hi == 0x0 and lo in (4, 5, 6, 0xC, 0xD, 0xE):
            if lo in (4, 5, 6):
                a = (R[0] + R[n]) & M
                if lo == 4: self.wb(a, R[m])
                elif lo == 5: self.w16(a, R[m])
                else: self.w32(a, R[m])
            else:
                a = (R[0] + R[m]) & M
                R[n] = (sx8(self.rb(a)) if lo == 0xC else sx16(self.r16(a)) if lo == 0xD else self.r32(a)) & M
        elif hi == 0x0 and lo == 0x7: self.MACL = (R[n] * R[m]) & M
        elif op & 0xF0FF == 0x4012: R[n] = (R[n] - 4) & M; self.w32(R[n], self.MACL)
        elif op & 0xF0FF == 0x4016: self.MACL = self.r32(R[n]); R[n] = (R[n] + 4) & M
        elif op & 0xF0FF == 0x001A: R[n] = self.MACL
        elif op & 0xF0FF == 0x002A: R[n] = self.PR
        elif op & 0xF0FF == 0x0029: R[n] = self.T
        elif hi == 0x1: self.w32((R[n] + lo * 4) & M, R[m])
        elif hi == 0x5: R[n] = self.r32(ea_disp(4))
        elif op >> 8 == 0x80: self.wb((R[m] + lo) & M, R[0])
        elif op >> 8 == 0x81: self.w16((R[m] + lo * 2) & M, R[0])
        elif op >> 8 == 0x84: R[0] = sx8(self.rb(ea_disp(1))) & M
        elif op >> 8 == 0x85: R[0] = sx16(self.r16(ea_disp(2))) & M
        elif op >> 8 in (0x89, 0x8B, 0x8D, 0x8F):
            assert not in_delay
            want = op >> 8 in (0x89, 0x8D)
            if self.T == want: br = ((pc + 4 + sx8(op) * 2) & M, op >> 8 in (0x8D, 0x8F))
        elif hi in (0xA, 0xB):
            assert not in_delay
            d = op & 0xFFF; d -= 0x1000 if d & 0x800 else 0
            br = ((pc + 4 + d * 2) & M, True)
            if hi == 0xB: self.PR = pc + 4
        elif hi == 0x4:
            k = op & 0xFF
            if k == 0x0B: self.PR = pc + 4; br = (R[n], True)
            elif k == 0x2B: br = (R[n], True)
            elif k == 0x22: R[n] = (R[n] - 4) & M; self.w32(R[n], self.PR)
            elif k == 0x26: self.PR = self.r32(R[n]); R[n] = (R[n] + 4) & M
            elif k == 0x2A: self.PR = R[n]
            elif k == 0x00: self.T = R[n] >> 31; R[n] = (R[n] << 1) & M
            elif k == 0x01: self.T = R[n] & 1; R[n] >>= 1
            elif k == 0x20: self.T = R[n] >> 31; R[n] = (R[n] << 1) & M
            elif k == 0x21: self.T = R[n] & 1; R[n] = (s32(R[n]) >> 1) & M
            elif k == 0x08: R[n] = (R[n] << 2) & M
            elif k == 0x09: R[n] >>= 2
            elif k == 0x18: R[n] = (R[n] << 8) & M
            elif k == 0x19: R[n] >>= 8
            elif k == 0x28: R[n] = (R[n] << 16) & M
            elif k == 0x29: R[n] >>= 16
            elif k == 0x10: R[n] = (R[n] - 1) & M; self.T = int(R[n] == 0)
            elif k == 0x11: self.T = int(s32(R[n]) >= 0)
            elif k == 0x15: self.T = int(s32(R[n]) > 0)
            else: raise Exception('op %04X at %08X' % (op, pc))
        else: raise Exception('op %04X at %08X' % (op, pc))
        return nxt, br
