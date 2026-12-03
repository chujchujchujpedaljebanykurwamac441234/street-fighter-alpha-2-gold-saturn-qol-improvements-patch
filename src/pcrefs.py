import struct,sys
def pcrefs(d,B,lo,hi):
    """all PC-relative loads / branches / 4-byte pointers that land in [lo,hi)"""
    out=[]
    for o in range(0,len(d)-1,2):
        a=B+o; w=struct.unpack('>H',d[o:o+2])[0]; t=None
        if w>>12==0xD or (w>>8)==0xC7: t=(a&~3)+4+(w&0xFF)*4
        elif w>>12==0x9: t=a+4+(w&0xFF)*2
        elif w>>12 in (0xA,0xB):
            x=w&0xFFF; x-=0x1000 if x&0x800 else 0; t=a+4+2*x
        elif (w>>8) in (0x89,0x8B,0x8D,0x8F):
            x=w&0xFF; x-=0x100 if x&0x80 else 0; t=a+4+2*x
        if t is not None and lo<=t<hi: out.append((a,t,w))
    return out
if __name__=='__main__':
    d=open(sys.argv[1],'rb').read(); B=int(sys.argv[2],16)
    for r in sys.argv[3:]:
        lo,hi=[int(x,16) for x in r.split('-')]
        print(r,[ (hex(a),hex(t),'%04x'%w) for a,t,w in pcrefs(d,B,lo,hi) if not lo<=a<hi])
