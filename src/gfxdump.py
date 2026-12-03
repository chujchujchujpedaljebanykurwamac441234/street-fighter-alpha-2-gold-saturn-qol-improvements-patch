import sys
d=open('files/STAGE0E.PAK','rb').read()
def char(ch):
    rows=[]
    for y in range(16):
        r=''
        for x in range(16):
            cell=(y//8)*2+(x//8); b=d[ch*128+cell*32+(y%8)*4+(x%8)//2]
            v=(b>>4) if x%2==0 else (b&15); r+='%x'%v
        rows.append(r)
    return rows
def show(chs):
    cs=[char(c) for c in chs]
    print('   '+'  '.join('%-16d'%c for c in chs))
    for y in range(16): print('%2d '%y+'  '.join(c[y] for c in cs))
if __name__=='__main__':
    show([int(a) for a in sys.argv[1:]])
