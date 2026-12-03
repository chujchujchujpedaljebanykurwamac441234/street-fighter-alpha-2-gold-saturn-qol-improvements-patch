from shdis import *
import sys
def users(pool):
    r=[]
    for o in range(0,len(d)-1,2):
        w=struct.unpack('>H',d[o:o+2])[0]
        if w>>12==0xD:
            a=BASE+o
            if (a&~3)+4+(w&0xFF)*4==pool: r.append(a)
    return r
if __name__=='__main__':
    for p in sys.argv[1:]:
        print(p, [hex(x) for x in users(int(p,16))])
