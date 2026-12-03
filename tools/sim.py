import sys
import struct, itertools
BASE=0x0600D000
img=bytearray(open(sys.argv[1],'rb').read())
mem={}
def rb(a):
    o=a-BASE
    if 0<=o<len(img): return img[o]
    return mem.get(a,0)
def wb(a,v):
    o=a-BASE
    assert not (0<=o<len(img)), 'write into code/data %08X'%a
    mem[a]=v&0xFF
def r16(a): return rb(a)<<8|rb(a+1)
def r32(a): return r16(a)<<16|r16(a+2)
def w16(a,v): wb(a,v>>8); wb(a+1,v)
def sx8(v): v&=0xFF; return v-0x100 if v&0x80 else v
def sx16(v): v&=0xFFFF; return v-0x10000 if v&0x8000 else v
M=0xFFFFFFFF
def run(entry):
    R=[0]*16; T=0; pc=entry; R[15]=0x060FFF00
    steps=0; delay=None
    while True:
        steps+=1; assert steps<100000
        op=r16(pc); n=(op>>8)&15; m=(op>>4)&15; nxt=pc+2; br=None
        if op==0x0009: pass
        elif op>>12==0xD: R[n]=r32((pc&~3)+4+(op&0xFF)*4)
        elif op>>8==0xC7: R[0]=(pc&~3)+4+(op&0xFF)*4
        elif op>>12==0xE: R[n]=sx8(op)&M
        elif op>>12==0x7: R[n]=(R[n]+sx8(op))&M
        elif op&0xF00F==0x6003: R[n]=R[m]
        elif op&0xF00F==0x600E: R[n]=sx8(R[m])&M
        elif op&0xF00F==0x000D: R[n]=sx16(r16((R[0]+R[m])&M))&M
        elif op&0xF00F==0x000C: R[n]=sx8(rb((R[0]+R[m])&M))&M
        elif op&0xF00F==0x0005: w16((R[0]+R[n])&M,R[m])
        elif op>>8==0x88: T=int(R[0]==(sx8(op)&M))
        elif op&0xF00F==0x3003: T=int((R[n]-(1<<32) if R[n]>>31 else R[n])>=(R[m]-(1<<32) if R[m]>>31 else R[m]))
        elif op&0xF0FF==0x4000: R[n]=(R[n]<<1)&M
        elif op>>8 in (0x89,0x8B):
            if T==(op>>8==0x89): nxt=pc+4+sx8(op)*2
        elif op>>12==0xA:
            disp=op&0xFFF; disp-= 0x1000 if disp&0x800 else 0; br=pc+4+disp*2
        elif op&0xF0FF==0x402B: br=('exit',R[n])
        else: raise Exception('op %04X at %08X'%(op,pc))
        if delay is not None:
            if isinstance(delay,tuple): return R,delay[1]
            pc=delay; delay=None; continue
        if br is not None: delay=br
        pc=nxt
def reference(cfg):
    BIT=[6,5,4,10,8,9,3,7]
    out=[]
    for p in range(2):
        t=[0x10,0x20]+[0]*9+[0x8000,8,4,2,1]
        c=cfg[p*8:p*8+8]
        for i,a in enumerate([0x100,0x200,0x400,0x1000,0x2000,0x4000]): t[BIT[c[i]]]=a
        for j in range(2):
            v=c[6+j]
            t[BIT[6+j]]={6:0x4400,7:0x2200,8:0x40,9:0x80}.get(v, [0x100,0x200,0x400,0x1000,0x2000,0x4000][v-10] if v>=10 else None)
        out+=t
    return out
bad=0; cnt=0
faces=[[0,1,2,3,4,5],[3,4,5,0,1,2],[5,0,4,1,3,2]]
for f1,f2 in itertools.product(faces,faces):
  for l1,r1,l2,r2 in itertools.product(range(6,16),range(6,16),[6,10,15],[9,12]):
    cfg=f1+[l1,r1]+f2+[l2,r2]
    mem.clear()
    for i,v in enumerate(cfg): mem[0x060A427A+i]=v
    R,target=run(0x06032CA2)
    got=[r16(0x060B92F4+2*k) for k in range(32)]
    exp=reference(cfg); cnt+=1
    if got!=exp or target!=0x0600E10C or R[4]!=0x060B92F4:
        bad+=1
        if bad<4: print('MISMATCH',cfg,[hex(x) for x in got],[hex(x) for x in exp])
print('cases',cnt,'mismatches',bad)
