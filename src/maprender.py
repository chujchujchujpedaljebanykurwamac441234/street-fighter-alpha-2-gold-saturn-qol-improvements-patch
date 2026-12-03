import struct
from PIL import Image
from gfxdump import char
p=open('files/STAGE0E.PAK','rb').read()
BASE=0x13C4; W=128
def ent(o): return struct.unpack('>HH',p[o:o+4])
def render(o0, r0, r1, c0, c1, scale=4, mark=None):
    im=Image.new('L',((c1-c0)*16,(r1-r0)*16)); px=im.load()
    for r in range(r0,r1):
        for c in range(c0,c1):
            a,n=ent(o0+r*W+c*4); k=(n-BASE)//4
            if not 0<=k<len(p)//128: continue
            g=char(k)
            for y in range(16):
                for x in range(16):
                    sx=15-x if a&0x4000 else x; sy=15-y if a&0x8000 else y
                    px[(c-c0)*16+x,(r-r0)*16+y]=int(g[sy][sx],16)*17
    return im.resize((im.width*scale,im.height*scale),Image.NEAREST)
