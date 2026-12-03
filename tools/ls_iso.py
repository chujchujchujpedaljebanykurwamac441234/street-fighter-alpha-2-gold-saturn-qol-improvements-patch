import sys, struct
f = open(sys.argv[1], 'rb')
def sec(n):
    f.seek(n*2352+16); return f.read(2048)
s0 = sec(0)
print("IP header:", s0[:16], s0[0x20:0x30], s0[0x60:0x70])
pvd = sec(16)
root = pvd[156:156+34]
lba = struct.unpack('<I', root[2:6])[0]; size = struct.unpack('<I', root[10:14])[0]
def walk(lba, size, path):
    data = b''.join(sec(lba+i) for i in range((size+2047)//2048))
    i = 0
    while i < len(data):
        l = data[i]
        if l == 0:
            i = (i//2048+1)*2048; continue
        rec = data[i:i+l]
        elba = struct.unpack('<I', rec[2:6])[0]; esz = struct.unpack('<I', rec[10:14])[0]
        flags = rec[25]; nl = rec[32]; name = rec[33:33+nl]
        if name not in (b'\x00', b'\x01'):
            n = name.decode('ascii','replace')
            if flags & 2: walk(elba, esz, path+n+'/')
            else: print(f"{path+n:30s} lba={elba:6d} size={esz}")
        i += l
walk(lba, size, '/')
