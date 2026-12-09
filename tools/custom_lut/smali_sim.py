#!/usr/bin/env python3
"""Static checker + small interpreter for the hand-written CustomLut.smali.

check():   register-format rules the smali assembler enforces (4-bit operands, <=5 regs per
           non-range invoke, registers within .locals+params, wide pairs, labels, arg widths).
run():     executes the smali with Python stand-ins for the handful of Java/Android APIs it
           uses, so its output can be compared with tools/color_bench/decompose_cube.py.
"""
import os, re, struct, sys

# ---------------------------------------------------------------- parsing
def sig_params(desc):
    """'(Ljava/io/File;[I[I)V' -> ['L..','[I','[I'], 'V'"""
    m = re.match(r'\((.*)\)(.*)', desc)
    s, ret, out, i = m.group(1), m.group(2), [], 0
    while i < len(s):
        j = i
        while s[j] == '[':
            j += 1
        if s[j] == 'L':
            j = s.index(';', j)
        out.append(s[i:j + 1]); i = j + 1
    return out, ret

def width(t):
    return 2 if t in ('J', 'D') else 1


class Method:
    def __init__(self, header):
        m = re.match(r'\.method\s+(.*?)\s*(\S+?)(\(.*)$', header)
        self.flags, self.name, self.desc = m.group(1).split(), m.group(2), m.group(3)
        self.static = 'static' in self.flags
        self.params, self.ret = sig_params(self.desc)
        self.locals = 0
        self.insns, self.labels, self.tries = [], {}, []

    @property
    def param_regs(self):
        return sum(width(p) for p in self.params) + (0 if self.static else 1)

    @property
    def total(self):
        return self.locals + self.param_regs


def parse(path):
    methods, cur, fields = {}, None, {}
    for raw in open(path, encoding='utf-8'):
        line = raw.split('#', 1)[0].strip() if not raw.strip().startswith('const-string') else raw.strip()
        if not line:
            continue
        if line.startswith('.field'):
            fields[line.split()[-1].split(':')[0]] = None
        elif line.startswith('.method'):
            cur = Method(line)
        elif line.startswith('.end method'):
            methods[cur.name] = cur; cur = None
        elif cur is None:
            continue
        elif line.startswith('.locals'):
            cur.locals = int(line.split()[1])
        elif line.startswith(':'):
            cur.labels[line] = len(cur.insns)
        elif line.startswith('.catch'):
            m = re.match(r'\.(catch|catchall)\s*(\S*;)?\s*\{(:\S+)\s*\.\.\s*(:\S+)\}\s*(:\S+)', line)
            cur.tries.append((m.group(2) or 'Ljava/lang/Throwable;', m.group(3), m.group(4), m.group(5)))
        elif line.startswith('.'):
            continue
        else:
            op, _, rest = line.partition(' ')
            cur.insns.append((op, rest.strip(), raw.rstrip()))
    return methods, fields


def reg_num(m, r):
    if r.startswith('v'):
        return int(r[1:])
    return m.locals + int(r[1:])


def split_ops(rest):
    """returns (register list, other operands)"""
    if rest.startswith('{'):
        inner, _, after = rest[1:].partition('}')
        regs = [x.strip() for x in inner.split(',') if x.strip()]
        if regs and '..' in regs[0]:
            a, b = [x.strip() for x in regs[0].split('..')]
            regs = ['range', a, b]
        return regs, [x.strip() for x in after.split(',') if x.strip()]
    parts = [x.strip() for x in re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)', rest)]
    regs = [p for p in parts if re.fullmatch(r'[vp]\d+', p)]
    return regs, [p for p in parts if not re.fullmatch(r'[vp]\d+', p)]

# ---------------------------------------------------------------- static check
FOUR_BIT = re.compile(r'^(move|move-wide|move-object|array-length|neg-\w+|not-\w+|\w+-to-\w+|'
                      r'\w+/2addr|if-(eq|ne|lt|ge|gt|le)|iget\S*|iput\S*|instance-of|new-array|'
                      r'\w+/lit16|rsub-int|const/4)$')
WIDE_DEST = re.compile(r'^(const-wide\S*|move-result-wide|move-wide\S*|aget-wide|\w+-to-(double|long)|'
                       r'(add|sub|mul|div|rem|neg)-(double|long)\S*)$')

def check(path):
    methods, _ = parse(path)
    errs = []
    for m in methods.values():
        if m.total > 0 and m.locals < 0:
            errs.append(f'{m.name}: bad .locals')
        for op, rest, raw in m.insns:
            regs, other = split_ops(rest)
            where = f'{m.name}: {raw.strip()}'
            if regs[:1] == ['range']:
                a, b = reg_num(m, regs[1]), reg_num(m, regs[2])
                nums = list(range(a, b + 1))
            else:
                nums = [reg_num(m, r) for r in regs]
            for n in nums:
                if n >= m.total:
                    errs.append(f'{where}  -> v{n} outside {m.total} registers')
            if FOUR_BIT.match(op) and any(n > 15 for n in nums):
                errs.append(f'{where}  -> 4-bit operand > v15')
            if op.startswith('invoke-') and '/range' not in op:
                if len(nums) > 5:
                    errs.append(f'{where}  -> more than 5 registers without /range')
                if any(n > 15 for n in nums):
                    errs.append(f'{where}  -> invoke register > v15')
                desc = other[0].split('->', 1)[1]
                ps, _ = sig_params(desc[desc.index('('):])
                need = sum(width(p) for p in ps) + (0 if op == 'invoke-static' else 1)
                if need != len(nums):
                    errs.append(f'{where}  -> passes {len(nums)} regs, signature needs {need}')
            writes_dest = not re.match(r'(aput|sput|iput|if-|invoke|return|throw|monitor|goto|fill)', op)
            if writes_dest and nums:
                hi = nums[0] + (1 if WIDE_DEST.match(op) else 0)
                if hi >= m.locals:
                    errs.append(f'{where}  -> writes into a parameter register (p{hi - m.locals})')
            if WIDE_DEST.match(op) and nums and nums[0] + 1 >= m.total:
                errs.append(f'{where}  -> wide pair overflows registers')
            for o in other:
                if o.startswith(':') and o not in m.labels:
                    errs.append(f'{where}  -> unknown label {o}')
        for t in m.tries:
            for lab in t[1:]:
                if lab not in m.labels:
                    errs.append(f'{m.name}: unknown try label {lab}')
    return errs

# ---------------------------------------------------------------- runtime
class JThrow(Exception):
    def __init__(self, cls, msg=''):
        self.cls, self.msg = cls, msg
    def toString(self):
        return self.cls.replace('/', '.')[1:-1] + (': ' + self.msg if self.msg else '')

class JFile:
    def __init__(self, path): self.path = path
class JReader:
    def __init__(self, text): self.lines = re.split(r'\r\n|\r|\n', text); self.i = 0
    def readLine(self):
        # Java: final line without terminator still returned; trailing empty after last \n is not
        if self.i >= len(self.lines) or (self.i == len(self.lines) - 1 and self.lines[-1] == ''):
            return None
        self.i += 1; return self.lines[self.i - 1]
class JTok:
    def __init__(self, s):
        if s is None: raise JThrow('Ljava/lang/NullPointerException;')
        self.t = [x for x in re.split(r'[ \t\n\r\f]+', s) if x]
    def countTokens(self): return len(self.t)
    def nextToken(self):
        if not self.t: raise JThrow('Ljava/util/NoSuchElementException;')
        return self.t.pop(0)
class JSB:
    def __init__(self): self.s = []
class JWriter:
    def __init__(self, path): self.path, self.buf = path, []

def f32(x): return struct.unpack('<f', struct.pack('<f', x))[0]
def i32(x): x &= 0xffffffff; return x - (1 << 32) if x & 0x80000000 else x
JFLOAT = re.compile(r'[+-]?(\d+\.?\d*([eE][+-]?\d+)?|\.\d+([eE][+-]?\d+)?)[fFdD]?')

class VM:
    def __init__(self, methods, root, mtime=1000):
        self.m, self.root, self.static, self.count = methods, root, {}, 0
        self.mtime = mtime
        self.listing = {}   # path -> names, to emulate cameras that list long names they can't open

    def api(self, op, ref, args):
        cls, _, rest = ref.partition('->'); name = rest[:rest.index('(')]
        a = args
        def jstr(x):
            if x is None: raise JThrow('Ljava/lang/NullPointerException;')
            return x
        if cls == 'Landroid/os/Environment;': return JFile(self.root)
        if cls == 'Ljava/lang/Object;': return None
        if cls == 'Ljava/io/File;':
            f = a[0]
            if name == '<init>':
                f.path = a[1] if len(a) == 2 else os.path.join(a[1].path, a[2]); return
            return {'isDirectory': lambda: int(os.path.isdir(f.path)),
                    'isFile': lambda: int(os.path.isfile(f.path)),
                    'list': lambda: (self.listing[f.path] if f.path in self.listing else
                                     (sorted(os.listdir(f.path)) if os.path.isdir(f.path) else None)),
                    'getName': lambda: os.path.basename(f.path),
                    'length': lambda: os.path.getsize(f.path) if os.path.exists(f.path) else 0,
                    'lastModified': lambda: self.mtime,
                    'delete': lambda: (os.remove(f.path), 1)[1] if os.path.isfile(f.path) else 0}[name]()
        if cls == 'Ljava/lang/String;':
            s = jstr(a[0])
            if name == 'toUpperCase': return s.upper()
            if name == 'endsWith': return int(s.endswith(a[1]))
            if name == 'startsWith': return int(s.startswith(a[1]))
            if name == 'equals': return int(s == a[1])
            if name == 'trim':
                i, j = 0, len(s)
                while i < j and ord(s[i]) <= 32: i += 1
                while j > i and ord(s[j - 1]) <= 32: j -= 1
                return s[i:j]
            if name == 'length': return len(s)
            if name == 'charAt': return ord(s[a[1]])
            if name == 'substring': return s[a[1]:] if len(a) == 2 else s[a[1]:a[2]]
            if name == 'lastIndexOf': return s.rfind(chr(a[1]))
        if cls == 'Ljava/lang/StringBuilder;':
            sb = a[0]
            if name == '<init>': sb.s = []; return
            if name == 'toString': return ''.join(sb.s)
            if name == 'append':
                t = ref[ref.index('(') + 1:ref.index(')')]
                v = a[1]
                sb.s.append(chr(v) if t == 'C' else str(v)); return sb
        if cls == 'Ljava/io/FileReader;':
            if not os.path.isfile(a[1].path): raise JThrow('Ljava/io/FileNotFoundException;', a[1].path)
            a[0].text = open(a[1].path, encoding='latin-1').read(); return
        if cls == 'Ljava/io/BufferedReader;':
            if name == '<init>': a[0].__init__(a[1].text); return
            if name == 'readLine': return a[0].readLine()
            if name == 'close': return
        if cls == 'Ljava/util/StringTokenizer;':
            if name == '<init>': a[0].__init__(a[1]); return
            return getattr(a[0], name)()
        if cls == 'Ljava/lang/Integer;':
            s = jstr(a[0])
            if not re.fullmatch(r'[+-]?\d+', s): raise JThrow('Ljava/lang/NumberFormatException;', s)
            return i32(int(s))
        if cls == 'Ljava/lang/Float;':
            s = jstr(a[0]).strip()
            if not JFLOAT.fullmatch(s): raise JThrow('Ljava/lang/NumberFormatException;', s)
            return f32(float(s.rstrip('fFdD')))
        if cls == 'Ljava/lang/Math;' and name == 'rint': return float(round(a[0]))
        if cls == 'Ljava/io/FileWriter;':
            a[0].__init__(a[1].path); return
        if cls == 'Ljava/io/Writer;':
            w = a[0]
            if name == 'write': w.buf.append(a[1]); return
            if name == 'close':
                open(w.path, 'w', encoding='latin-1', newline='').write(''.join(w.buf)); return
        if cls == 'Ljava/lang/Exception;' and name == '<init>':
            a[0].msg = a[1]; return
        if cls == 'Ljava/lang/Throwable;' and name == 'toString':
            return a[0].toString()
        raise NotImplementedError(ref)

    def new(self, cls):
        return {'Ljava/io/File;': lambda: JFile(None), 'Ljava/lang/StringBuilder;': JSB,
                'Ljava/io/FileReader;': lambda: type('FR', (), {})(), 'Ljava/io/BufferedReader;': lambda: JReader(''),
                'Ljava/util/StringTokenizer;': lambda: JTok(''), 'Ljava/io/FileWriter;': lambda: JWriter(None),
                'Ljava/lang/Exception;': lambda: JThrow('Ljava/lang/Exception;')}[cls]()

    def call(self, name, args):
        m = self.m[name]
        R = [None] * m.total
        k = m.locals
        for p, v in zip(m.params, args):
            R[k] = v; k += width(p)
        pc, last, labels = 0, None, m.labels
        def rv(r): return reg_num(m, r)
        while True:
            op, rest, raw = m.insns[pc]
            self.count += 1
            regs, other = split_ops(rest)
            n = [rv(r) for r in regs] if regs[:1] != ['range'] else []
            nxt = pc + 1
            try:
                if op in ('const/4', 'const/16', 'const', 'const/high16'):
                    R[n[0]] = i32(int(other[0], 0))
                elif op.startswith('const-wide'):
                    v = int(other[0].rstrip('L'), 0) & 0xffffffffffffffff
                    R[n[0]] = ('bits', v)
                elif op == 'const-string':
                    R[n[0]] = bytes(other[0][1:-1], 'utf-8').decode('unicode_escape')
                elif op == 'new-instance':
                    R[n[0]] = self.new(other[0])
                elif op == 'new-array':
                    size = R[n[1]]
                    if size < 0: raise JThrow('Ljava/lang/NegativeArraySizeException;')
                    R[n[0]] = [0.0 if other[0] in ('[F', '[D') else 0] * size
                elif op == 'array-length':
                    if R[n[1]] is None: raise JThrow('Ljava/lang/NullPointerException;')
                    R[n[0]] = len(R[n[1]])
                elif op in ('aget', 'aget-wide', 'aget-object', 'aget-byte'):
                    arr, i = R[n[1]], R[n[2]]
                    if arr is None: raise JThrow('Ljava/lang/NullPointerException;')
                    if not 0 <= i < len(arr): raise JThrow('Ljava/lang/ArrayIndexOutOfBoundsException;', str(i))
                    R[n[0]] = arr[i]
                elif op in ('aput', 'aput-wide', 'aput-byte', 'aput-object'):
                    arr, i = R[n[1]], R[n[2]]
                    if arr is None: raise JThrow('Ljava/lang/NullPointerException;')
                    if not 0 <= i < len(arr): raise JThrow('Ljava/lang/ArrayIndexOutOfBoundsException;', str(i))
                    v = R[n[0]]
                    if isinstance(v, tuple): v = struct.unpack('<d', struct.pack('<Q', v[1]))[0]
                    arr[i] = v
                elif op in ('move', 'move-wide', 'move-object'):
                    R[n[0]] = R[n[1]]
                elif op.startswith('move-result'):
                    R[n[0]] = last
                elif op == 'move-exception':
                    R[n[0]] = last
                elif op == 'int-to-byte':
                    R[n[0]] = ((R[n[1]] & 0xff) ^ 0x80) - 0x80
                elif op == 'int-to-double':
                    R[n[0]] = float(R[n[1]])
                elif op == 'float-to-double':
                    R[n[0]] = float(R[n[1]])
                elif op == 'double-to-int':
                    R[n[0]] = i32(int(self.d(R[n[1]])))
                elif op == 'neg-double':
                    R[n[0]] = -self.d(R[n[1]])
                elif op in ('cmpg-double', 'cmpl-double'):
                    a, b = self.d(R[n[1]]), self.d(R[n[2]])
                    R[n[0]] = (a > b) - (a < b)
                elif re.match(r'(add|sub|mul|div)-double(/2addr)?$', op):
                    if op.endswith('2addr'): a, b, d = R[n[0]], R[n[1]], n[0]
                    else: a, b, d = R[n[1]], R[n[2]], n[0]
                    a, b = self.d(a), self.d(b)
                    R[d] = {'add': a + b, 'sub': a - b, 'mul': a * b, 'div': a / b if b else float('inf')}[op[:3]]
                elif re.match(r'(add|sub|mul|shr|rsub)-int', op):
                    base = op.split('-int')[0]
                    if op.endswith('/2addr'): a, b = R[n[0]], R[n[1]]
                    elif '/lit' in op or base == 'rsub': a, b = R[n[1]], i32(int(other[0], 0))
                    else: a, b = R[n[1]], R[n[2]]
                    R[n[0]] = i32({'add': a + b, 'sub': a - b, 'mul': a * b, 'shr': a >> (b & 31), 'rsub': b - a}[base])
                elif op.startswith('if-'):
                    cond = op[3:]
                    if cond.endswith('z'):
                        a, b = R[n[0]], 0
                        a = 0 if a is None else (1 if not isinstance(a, int) else a)
                        cond = cond[:-1]
                    else:
                        a, b = R[n[0]], R[n[1]]
                    if {'eq': a == b, 'ne': a != b, 'lt': a < b, 'ge': a >= b, 'gt': a > b, 'le': a <= b}[cond]:
                        nxt = labels[other[0]]
                elif op.startswith('goto'):
                    nxt = labels[other[0]]
                elif op in ('sget-boolean', 'sget-object'):
                    R[n[0]] = self.static.get(other[0].split('->')[1].split(':')[0], 0 if op == 'sget-boolean' else None)
                elif op in ('sput-boolean', 'sput-object'):
                    self.static[other[0].split('->')[1].split(':')[0]] = R[n[0]]
                elif op.startswith('invoke-'):
                    ref = other[0]
                    vals = [R[x] for x in n]
                    # collapse wide args (pairs) to single python values
                    cls, _, rest2 = ref.partition('->')
                    ps, _ = sig_params(rest2[rest2.index('('):])
                    if op != 'invoke-static': ps = ['L'] + ps
                    args, i = [], 0
                    for p in ps:
                        v = vals[i]
                        if p in ('D',) and isinstance(v, tuple): v = struct.unpack('<d', struct.pack('<Q', v[1]))[0]
                        args.append(v); i += width(p)
                    if cls == 'Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;':
                        last = self.call(rest2[:rest2.index('(')], args)
                    else:
                        last = self.api(op, ref, args)
                elif op == 'return-void':
                    return None
                elif op in ('return', 'return-wide', 'return-object'):
                    v = R[n[0]]
                    return self.d(v) if op == 'return-wide' else v
                elif op == 'throw':
                    raise R[n[0]]
                else:
                    raise NotImplementedError(op)
            except JThrow as e:
                h = None
                for cls, a, b, handler in m.tries:
                    if labels[a] <= pc < labels[b] and cls in ('Ljava/lang/Throwable;', e.cls, 'Ljava/lang/Exception;'):
                        h = handler; break
                if h is None:
                    raise
                last = e; nxt = labels[h]
            pc = nxt

    @staticmethod
    def d(v):
        if isinstance(v, tuple):
            return struct.unpack('<d', struct.pack('<Q', v[1]))[0]
        return float(v)


def run(smali_path, root, mtime=1000, listing=None):
    methods, _ = parse(smali_path)
    vm = VM(methods, root, mtime)
    vm.listing = listing or {}
    m = vm.call('getMatrix', [])
    g = vm.call('getGamma', [])
    return m, g, vm.count


if __name__ == '__main__':
    errs = check(sys.argv[1])
    print('\n'.join(errs) if errs else 'static check: OK')
