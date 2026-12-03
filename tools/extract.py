import sys, struct
f = open(sys.argv[1], 'rb')
def sec(n):
    f.seek(n*2352+16); return f.read(2048)
ip = b''.join(sec(i) for i in range(16))
print("1st read addr: %08X  stack M %08X S %08X" % (struct.unpack(">I", ip[0xF0:0xF4]) + struct.unpack(">II", ip[0xF8:0x100])))
print("area/periph:", ip[0x40:0x50], ip[0x50:0x60])
open(sys.argv[2]+'/IP.BIN','wb').write(ip[:0x8000])
lba, size = int(sys.argv[3]), int(sys.argv[4])
d = b''.join(sec(lba+i) for i in range((size+2047)//2048))[:size]
open(sys.argv[2]+'/0.BIN','wb').write(d)
