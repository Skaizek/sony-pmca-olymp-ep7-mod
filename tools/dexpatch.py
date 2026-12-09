"""In-place data patcher for an already-built RicohHook dex: swaps colour data without
rebuilding, so every instruction except the single LB literal stays byte-identical.
"""
import struct, zlib, hashlib


def uleb(d, p):
    r = s = 0
    while True:
        b = d[p]; p += 1
        r |= (b & 0x7f) << s; s += 7
        if not b & 0x80:
            return r, p


def read_string(d, string_ids_off, idx):
    off = struct.unpack_from('<I', d, string_ids_off + 4 * idx)[0]
    _, p = uleb(d, off)
    e = d.index(b'\0', p)
    return d[p:e].decode('utf-8', 'replace')


class Dex:
    def __init__(self, data):
        self.d = bytearray(data)
        d = self.d
        (self.str_n, self.str_off, self.type_n, self.type_off, _, _, _, _,
         self.meth_n, self.meth_off, self.cls_n, self.cls_off) = struct.unpack_from('<12I', d, 0x38)

    def s(self, i):
        return read_string(self.d, self.str_off, i)

    def type_name(self, ti):
        return self.s(struct.unpack_from('<I', self.d, self.type_off + 4 * ti)[0])

    def method(self, mi):
        cls, proto, name = struct.unpack_from('<HHI', self.d, self.meth_off + 8 * mi)
        return self.type_name(cls), self.s(name)

    def find_code(self, cls_desc, meth_name):
        d = self.d
        for c in range(self.cls_n):
            cidx, _, _, _, _, _, cdata, _ = struct.unpack_from('<8I', d, self.cls_off + 32 * c)
            if self.type_name(cidx) != cls_desc or not cdata:
                continue
            p = cdata
            sf, p = uleb(d, p); inf, p = uleb(d, p); dm, p = uleb(d, p); vm, p = uleb(d, p)
            for _ in range(sf + inf):
                _, p = uleb(d, p); _, p = uleb(d, p)
            for count in (dm, vm):
                mi = 0
                for _ in range(count):
                    diff, p = uleb(d, p); mi += diff
                    _, p = uleb(d, p); code_off, p = uleb(d, p)
                    if self.method(mi)[1] == meth_name:
                        regs, ins, outs, tries, dbg, insns = struct.unpack_from('<HHHHII', d, code_off)
                        return code_off + 16, insns  # byte offset of insns, length in code units
        raise KeyError(meth_name)

    def finalize(self):
        d = self.d
        d[12:32] = hashlib.sha1(bytes(d[32:])).digest()
        d[8:12] = struct.pack('<I', zlib.adler32(bytes(d[12:])) & 0xffffffff)
        return bytes(d)


def payload(vals, width):
    fmt = {1: 'B', 4: 'i'}[width]
    return struct.pack('<HHI', 0x300, width, len(vals)) + struct.pack('<%d%s' % (len(vals), fmt), *vals)


def replace_once(d, old, new):
    assert len(old) == len(new)
    i = d.find(old)
    assert i >= 0 and d.find(old, i + 1) < 0, "payload not found exactly once"
    d[i:i + len(old)] = new
    return i
