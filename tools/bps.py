"""Minimal BPS patch creator / applier (no dependencies).

  python bps.py create <original> <modified> <patch.bps>
  python bps.py apply  <original> <patch.bps> <output>

The creator only emits SourceRead / TargetRead actions, so it is meant for
files of the same size with scattered changes (patched CD tracks). Patches it
makes are standard BPS and can also be applied with Floating IPS (Flips),
beat or Rom Patcher JS.
"""
import sys, zlib

BLOCK = 1 << 16
GAP = 8  # merge differing runs separated by fewer equal bytes than this


def _enc(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(0x80 | x)
            return bytes(out)
        out.append(x)
        n -= 1


def _dec(buf, pos):
    data, shift = 0, 1
    while True:
        x = buf[pos]
        pos += 1
        data += (x & 0x7F) * shift
        if x & 0x80:
            return data, pos
        shift <<= 7
        data += shift


def _diff_runs(a, b):
    """Yield (start, end) of differing byte runs, gaps < GAP merged."""
    n = len(a)
    cur = None
    for base in range(0, n, BLOCK):
        ea, eb = a[base:base + BLOCK], b[base:base + BLOCK]
        if ea == eb:
            continue
        for i in range(len(ea)):
            if ea[i] != eb[i]:
                p = base + i
                if cur and p - cur[1] < GAP:
                    cur[1] = p + 1
                else:
                    if cur:
                        yield tuple(cur)
                    cur = [p, p + 1]
    if cur:
        yield tuple(cur)


def create(src_path, dst_path, patch_path):
    a = open(src_path, 'rb').read()
    b = open(dst_path, 'rb').read()
    if len(a) != len(b):
        sys.exit('this simple creator needs files of equal size')
    out = bytearray(b'BPS1')
    out += _enc(len(a)) + _enc(len(b)) + _enc(0)
    pos = 0
    runs = 0
    for s, e in _diff_runs(a, b):
        if s > pos:
            out += _enc(((s - pos - 1) << 2) | 0)          # SourceRead
        out += _enc(((e - s - 1) << 2) | 1) + b[s:e]      # TargetRead
        pos = e
        runs += 1
    if pos < len(b):
        out += _enc(((len(b) - pos - 1) << 2) | 0)
    out += zlib.crc32(a).to_bytes(4, 'little')
    out += zlib.crc32(b).to_bytes(4, 'little')
    out += zlib.crc32(out).to_bytes(4, 'little')
    open(patch_path, 'wb').write(out)
    print('%s: %d bytes, %d changed runs' % (patch_path, len(out), runs))


def apply(src_path, patch_path, out_path):
    p = open(patch_path, 'rb').read()
    if p[:4] != b'BPS1':
        sys.exit('not a BPS patch')
    if zlib.crc32(p[:-4]) != int.from_bytes(p[-4:], 'little'):
        sys.exit('patch file is corrupt (CRC mismatch)')
    src = open(src_path, 'rb').read()
    pos = 4
    ssize, pos = _dec(p, pos)
    tsize, pos = _dec(p, pos)
    msize, pos = _dec(p, pos)
    pos += msize
    if len(src) != ssize or zlib.crc32(src) != int.from_bytes(p[-12:-8], 'little'):
        sys.exit('wrong original file (size or CRC32 does not match the patch)')
    out = bytearray()
    srel = trel = 0
    end = len(p) - 12
    while pos < end:
        d, pos = _dec(p, pos)
        cmd, ln = d & 3, (d >> 2) + 1
        if cmd == 0:
            out += src[len(out):len(out) + ln]
        elif cmd == 1:
            out += p[pos:pos + ln]
            pos += ln
        else:
            off, pos = _dec(p, pos)
            off = (-1 if off & 1 else 1) * (off >> 1)
            if cmd == 2:
                srel += off
                out += src[srel:srel + ln]
                srel += ln
            else:
                trel += off
                for _ in range(ln):
                    out.append(out[trel])
                    trel += 1
    if len(out) != tsize or zlib.crc32(out) != int.from_bytes(p[-8:-4], 'little'):
        sys.exit('output CRC mismatch')
    open(out_path, 'wb').write(out)
    print('patched OK -> %s' % out_path)


if __name__ == '__main__':
    if len(sys.argv) == 5 and sys.argv[1] == 'create':
        create(*sys.argv[2:])
    elif len(sys.argv) == 5 and sys.argv[1] == 'apply':
        apply(*sys.argv[2:])
    else:
        sys.exit(__doc__)
