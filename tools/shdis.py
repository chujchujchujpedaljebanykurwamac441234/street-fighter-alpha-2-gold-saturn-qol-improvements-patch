import sys, struct, re, capstone, os
# Override with env vars: SHBASE=06066000 SHFILE=path (defaults = Vampire Savior V.BIN)
BASE=int(os.environ.get('SHBASE','0600D000'),16)
FILE=sys.argv[3] if len(sys.argv) > 3 else os.environ.get('SHFILE', 'V.BIN')
d=open(FILE,'rb').read()
def w32(a): o=a-BASE; return struct.unpack('>I',d[o:o+4])[0] if 0<=o<len(d)-3 else 0
def w16(a): o=a-BASE; return struct.unpack('>H',d[o:o+2])[0]
def s(a):
    o=a-BASE
    if 0<=o<len(d):
        m=re.match(rb'[\x20-\x7e]{3,}',d[o:o+40])
        if m: return m.group().decode()
md=capstone.Cs(capstone.CS_ARCH_SH, capstone.CS_MODE_SH2|capstone.CS_MODE_BIG_ENDIAN)
def line(a):
    ins=list(md.disasm(d[a-BASE:a-BASE+2], a))
    if not ins: return '%08X  .word    %04X'%(a,w16(a))
    i=ins[0]; op=i.op_str; extra=''
    m=re.match(r'0x([0-9a-f]+),r\d+',op)
    if m and i.mnemonic in ('mov.l','mov.w'):
        la=int(m.group(1),16)
        if i.mnemonic=='mov.l':
            v=w32(la); extra=' ; =%08X'%v + (' "%s"'%s(v) if s(v) else '')
        else:
            v=w16(la); extra=' ; =%04X'%v
    return '%08X  %-8s %s%s'%(a,i.mnemonic,op,extra)
def dis(start,end):
    a=start
    while a<end: print(line(a)); a+=2
if __name__=='__main__':
    dis(int(sys.argv[1],16), int(sys.argv[2],16))
