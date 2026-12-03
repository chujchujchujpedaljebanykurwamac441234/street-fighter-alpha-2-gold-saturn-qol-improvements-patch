from shdis import *
# find function boundaries by rts; find callers via literal pointers and bsr
def func_start(a):
    # walk back to previous rts+delay slot
    o=a-BASE
    while o>0:
        o-=2
        if d[o:o+2]==b'\x00\x0b': return BASE+o+4
def refs_to(t):
    r=[]
    v=struct.pack('>I',t); i=0
    while True:
        i=d.find(v,i)
        if i<0: break
        r.append('ptr@%08X'%(BASE+i)); i+=1
    for o in range(0,len(d)-1,2):
        w=struct.unpack('>H',d[o:o+2])[0]
        if w>>12==0xB or w>>12==0xA:
            disp=w&0xFFF
            if disp&0x800: disp-=0x1000
            if BASE+o+4+disp*2==t: r.append(('bsr' if w>>12==0xB else 'bra')+'@%08X'%(BASE+o))
    return r
