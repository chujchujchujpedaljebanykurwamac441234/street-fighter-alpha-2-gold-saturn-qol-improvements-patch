import sys
f=open(sys.argv[1],'rb'); lba=int(sys.argv[2]); size=int(sys.argv[3])
d=b''
for i in range((size+2047)//2048):
    f.seek((lba+i)*2352+16); d+=f.read(2048)
open(sys.argv[4],'wb').write(d[:size])
