import sys, struct, os
f = open(sys.argv[1], 'rb'); out=sys.argv[2]
def sec(n):
    f.seek(n*2352+16); return f.read(2048)
pvd = sec(16); root = pvd[156:156+34]
lba = struct.unpack('<I', root[2:6])[0]; size = struct.unpack('<I', root[10:14])[0]
data = b''.join(sec(lba+i) for i in range((size+2047)//2048))
i=0
while i < len(data):
    l = data[i]
    if l == 0: i=(i//2048+1)*2048; continue
    rec=data[i:i+l]; elba=struct.unpack('<I',rec[2:6])[0]; esz=struct.unpack('<I',rec[10:14])[0]
    name=rec[33:33+rec[32]].decode('ascii','replace').split(';')[0]
    if name.endswith(('.Z','.BIN','.SET')) and not name.startswith(('S0','S1')):
        d=b''.join(sec(elba+k) for k in range((esz+2047)//2048))[:esz]
        open(os.path.join(out,name),'wb').write(d)
    i+=l
