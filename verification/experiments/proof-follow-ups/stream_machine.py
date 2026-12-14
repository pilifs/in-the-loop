"""Execute released class files over concrete values, free selector bits and symbolic words.

One instruction is executed as the JVM specification defines it, or the run stops at that instruction
and says which one. Nothing is approximated: a branch the values do not decide is handed to the caller
of the machine, and a JDK method without a body here is one of the operations named in `Machine.trusted`.
"""
from collections import Counter
import hashlib
from pathlib import Path
import struct
import zipfile

M32 = 0xffffffff
M64 = (1 << 64) - 1


def s8(x):
    x &= 0xff
    return x - 256 if x >> 7 else x


def s32(x):
    x &= M32
    return x - (1 << 32) if x >> 31 else x


def s64(x):
    x &= M64
    return x - (1 << 64) if x >> 63 else x


class Refuse(Exception):
    """The first operation the machine does not execute as the JVM does."""


class Thrown(Exception):
    """A Java exception left the entry method."""

    def __init__(self, cls, site):
        super().__init__(f"{cls} at {site}")
        self.cls, self.site = cls, site


# ---------------------------------------------------------------------------------------------------------
# Class files


class Method:
    __slots__ = ("owner", "name", "desc", "flags", "code", "locals", "handlers", "sha256", "targets")

    @property
    def key(self):
        return f"{self.owner.name}.{self.name}{self.desc}"


class ClassFile:
    def __init__(self, data, origin):
        if data[:4] != b"\xca\xfe\xba\xbe":
            raise Refuse(f"{origin}: not a class file")
        self.sha256 = hashlib.sha256(data).hexdigest()
        self.origin = origin
        count = struct.unpack_from(">H", data, 8)[0]
        pool, i, at = {}, 1, 10
        sizes = {3: 4, 4: 4, 5: 8, 6: 8, 7: 2, 8: 2, 9: 4, 10: 4, 11: 4, 12: 4, 15: 3, 16: 2, 17: 4, 18: 4, 19: 2, 20: 2}
        while i < count:
            tag = data[at]
            at += 1
            if tag == 1:
                size = struct.unpack_from(">H", data, at)[0]
                pool[i] = (1, data[at + 2:at + 2 + size].decode("utf-8", "surrogatepass"))
                at += 2 + size
            elif tag in sizes:
                raw = data[at:at + sizes[tag]]
                pool[i] = (tag, struct.unpack(">HH", raw) if tag in (9, 10, 11, 12, 17, 18) else
                           struct.unpack(">H", raw)[0] if sizes[tag] == 2 else raw)
                at += sizes[tag]
            else:
                raise Refuse(f"{origin}: constant pool tag {tag}")
            i += 2 if tag in (5, 6) else 1
        self.pool = pool
        self.flags, this, parent, n = struct.unpack_from(">HHHH", data, at)
        at += 8
        self.name = self.utf(pool[this][1])
        self.parent = self.utf(pool[parent][1]) if parent else None
        self.interfaces = [self.utf(pool[struct.unpack_from(">H", data, at + 2 * k)[0]][1]) for k in range(n)]
        at += 2 * n
        self.fields, self.methods = {}, {}
        for table in (self.fields, self.methods):
            members = struct.unpack_from(">H", data, at)[0]
            at += 2
            for _ in range(members):
                flags, name, desc, attributes = struct.unpack_from(">HHHH", data, at)
                at += 8
                constant = code = None
                for _ in range(attributes):
                    attribute, size = struct.unpack_from(">HI", data, at)
                    body = data[at + 6:at + 6 + size]
                    at += 6 + size
                    if self.utf(attribute) == "ConstantValue":
                        constant = struct.unpack(">H", body)[0]
                    elif self.utf(attribute) == "Code":
                        code = body
                if table is self.fields:
                    table[self.utf(name)] = (flags, self.utf(desc), constant)
                    continue
                m = Method()
                m.owner, m.name, m.desc, m.flags = self, self.utf(name), self.utf(desc), flags
                m.code = m.handlers = m.sha256 = m.targets = None
                if code is not None:
                    _, m.locals, size = struct.unpack_from(">HHI", code, 0)
                    m.code = code[8:8 + size]
                    entries = struct.unpack_from(">H", code, 8 + size)[0]
                    m.handlers = [struct.unpack_from(">HHHH", code, 10 + size + 8 * k) for k in range(entries)]
                    m.sha256 = hashlib.sha256(m.code).hexdigest()
                table[m.name, m.desc] = m

    def utf(self, index):
        return self.pool[index][1]

    def class_at(self, index):
        tag, name = self.pool[index]
        if tag != 7:
            raise Refuse(f"{self.name}: constant {index} is not a class")
        return self.utf(name)

    def member(self, index):
        _, (owner, pair) = self.pool[index]
        name, desc = self.pool[pair][1]
        return self.class_at(owner), self.utf(name), self.utf(desc)


class Deployment:
    """An ordered class path and the JDK's module image, read as the application loader would."""

    def __init__(self, paths, jdk):
        self.paths = [Path(p) for p in paths]
        self.jdk = Path(jdk)
        self.loaded = {}
        self._archives = {}

    def _read(self, path, name):
        if path.is_dir():
            file = path / (name + ".class")
            return file.read_bytes() if file.is_file() else None
        if path not in self._archives:
            self._archives[path] = zipfile.ZipFile(path)
        try:
            return self._archives[path].read(name + ".class")
        except KeyError:
            return None

    def find(self, name):
        if name in self.loaded:
            return self.loaded[name]
        if name.startswith(("java/", "jdk/", "sun/")):
            # The boot and platform loaders answer first for their own packages.
            jmod = self.jdk / "jmods/java.base.jmod"
            if jmod not in self._archives:
                self._archives[jmod] = zipfile.ZipFile(jmod)
            try:
                found = ClassFile(self._archives[jmod].read("classes/" + name + ".class"), "jdk:java.base")
            except KeyError:
                raise Refuse("no class " + name) from None
        else:
            found = None
            for path in self.paths:
                data = self._read(path, name)
                if data is not None:
                    found = ClassFile(data, path.name)
                    break
            if found is None:
                raise Refuse("no class " + name)
        if found.name != name:
            raise Refuse(f"{found.origin}: {name} holds {found.name}")
        self.loaded[name] = found
        return found

    def has(self, name):
        try:
            self.find(name)
            return True
        except Refuse:
            return False

    def chain(self, name):
        while name:
            cls = self.find(name)
            yield cls
            name = cls.parent

    def subtype(self, name, wanted):
        seen, todo = set(), [name]
        while todo:
            current = todo.pop()
            if current == wanted:
                return True
            if current in seen:
                continue
            seen.add(current)
            cls = self.find(current)
            todo.extend(cls.interfaces)
            if cls.parent:
                todo.append(cls.parent)
        return False

    def method(self, owner, name, desc):
        """Method resolution in the superclasses, then the superinterfaces."""
        for cls in self.chain(owner):
            if (name, desc) in cls.methods:
                return cls.methods[name, desc]
        seen, todo = set(), [owner]
        while todo:
            cls = self.find(todo.pop())
            for parent in filter(None, [cls.parent, *cls.interfaces]):
                if parent not in seen:
                    seen.add(parent)
                    todo.append(parent)
                    candidate = self.find(parent).methods.get((name, desc))
                    if candidate is not None and candidate.code is not None:
                        return candidate
        raise Refuse(f"no method {owner}.{name}{desc}")

    def field(self, owner, name):
        seen, todo = set(), [owner]
        while todo:
            cls = self.find(todo.pop(0))
            if name in cls.fields:
                return cls, cls.fields[name]
            for parent in filter(None, [*cls.interfaces, cls.parent]):
                if parent not in seen:
                    seen.add(parent)
                    todo.append(parent)
        raise Refuse(f"no field {owner}.{name}")


# ---------------------------------------------------------------------------------------------------------
# Free selector bits


def _and(x, y):
    if x == 0 or y == 0:
        return 0
    if x == 1:
        return y
    if y == 1 or x == y:
        return x
    if x == y ^ 1:
        return 0
    raise Refuse("two free selector bits combine in one bit")


def _xor(x, y):
    if x < 2:
        return y ^ x
    if y < 2:
        return x ^ y
    if x == y:
        return 0
    if x == y ^ 1:
        return 1
    raise Refuse("two free selector bits combine in one bit")


def _or(x, y):
    return _and(x ^ 1, y ^ 1) ^ 1


class Bits:
    """A 32-bit word whose bits are each 0, 1, a free selector bit or the complement of one."""
    __slots__ = ("a",)

    def __init__(self, atoms):
        self.a = tuple(atoms)

    def __eq__(self, other):
        return isinstance(other, Bits) and self.a == other.a

    def __hash__(self):
        return hash(self.a)

    def __repr__(self):
        return "bits:" + "".join("01"[t] if t < 2 else ("~" if t & 1 else "") + chr(97 + (t >> 1) - 1) for t in self.a[::-1])

    @staticmethod
    def free(pattern):
        """`pattern` lists the bits from the least significant: 0, 1 or the number of a free bit as ('v', k)."""
        return Bits(t if t in (0, 1) else 2 * t[1] + 2 for t in pattern)

    @staticmethod
    def atoms(x):
        if isinstance(x, Bits):
            return x.a
        if type(x) is int:
            return tuple((x >> i) & 1 for i in range(32))
        raise Refuse("a selector word meets a symbolic word")

    @staticmethod
    def word(atoms):
        atoms = tuple(atoms)
        if all(t < 2 for t in atoms):
            return s32(sum(t << i for i, t in enumerate(atoms)))
        return Bits(atoms)

    def bounds(self):
        if self.a[31] > 1:
            raise Refuse("the sign of a selector word is free")
        low = sum(1 << i for i, t in enumerate(self.a[:31]) if t == 1)
        high = sum(1 << i for i, t in enumerate(self.a[:31]) if t != 0)
        bias = -(1 << 31) if self.a[31] else 0
        return low + bias, high + bias


def bits_op(op, x, y):
    a, b = Bits.atoms(x), Bits.atoms(y)
    if op in ("iand", "ior", "ixor"):
        f = {"iand": _and, "ior": _or, "ixor": _xor}[op]
        return Bits.word(f(p, q) for p, q in zip(a, b))
    if op in ("iadd", "isub"):
        carry, out = (1 if op == "isub" else 0), []
        for p, q in zip(a, b):
            if op == "isub":
                q ^= 1
            out.append(_xor(_xor(p, q), carry))
            carry = _or(_and(p, q), _and(carry, _xor(p, q)))
        return Bits.word(out)
    if op in ("ishl", "ishr", "iushr"):
        if type(y) is not int:
            raise Refuse("a shift distance holds a free selector bit")
        k = y & 31
        if op == "ishl":
            return Bits.word((0,) * k + a[:32 - k])
        return Bits.word(a[k:] + ((a[31] if op == "ishr" else 0),) * k)
    if op in ("idiv", "irem"):
        if type(y) is not int or y <= 0 or y & (y - 1) or a[31] != 0:
            raise Refuse(f"{op} of a selector word needs a non-negative dividend and a positive power of two")
        k = y.bit_length() - 1
        return Bits.word(a[k:] + (0,) * k) if op == "idiv" else Bits.word(a[:k] + (0,) * (32 - k))
    raise Refuse(f"{op} on a selector word")


# ---------------------------------------------------------------------------------------------------------
# Symbolic words


class Sym:
    """A hash-consed bit-vector term. Equal terms are the same object."""
    __slots__ = ("op", "args", "bits", "lo", "hi", "n")

    def __repr__(self):
        return f"<{self.op}/{self.bits}#{self.n}>"

    def __deepcopy__(self, memo):
        return self

    def __copy__(self):
        return self


class Words:
    """Bit-vector terms with constant folding, unit laws and the rewrites listed in RULES.

    Each rewrite, and each unit law, is an equation between bit-vectors that the Lean bridge states and
    the kernel checks. Folding two constants is evaluation at the term's width.
    """
    RULES = {
        "byte_mask": "(sext32 b) & 0xff = zext32 b",
        "byte_store": "low8 (sext32 b) = b",
        "unsigned_widening": "(sext64 h) & 0xffffffff = zext64 h",
        "long_count": "low32 ((sext64 h) + t) = h + low32 t",
        "long_byte_mask": "(sext64 b) & 0xff = zext64 b",
        "low_mask": "low32 (x & 0xffffffff) = low32 x",
        "low_or": "low32 (x | y) = low32 x | low32 y",
        "low_shift": "low32 (x << k) = low32 x << k",
        "low_zext": "low32 (zext64 b) = zext32 b",
        "sign_twice": "sext64 (sext32 b) = sext64 b",
    }

    def __init__(self):
        self.table = {}
        self.applied = Counter()

    def _mk(self, op, bits, args, lo=None, hi=None):
        key = (op, bits, args)
        found = self.table.get(key)
        if found is None:
            found = Sym()
            found.op, found.bits, found.args, found.lo, found.hi, found.n = op, bits, args, lo, hi, len(self.table)
            self.table[key] = found
        return found

    def var(self, name, bits=32, lo=None, hi=None):
        return self._mk("var", bits, (name,), lo, hi)

    @staticmethod
    def signed(x, bits):
        x &= (1 << bits) - 1
        return x - (1 << bits) if x >> (bits - 1) else x

    def ext(self, op, x, bits):
        """sext or zext of a narrower term or value to `bits`."""
        if type(x) is int:
            return self.signed(x, bits)  # a concrete value is kept signed at its own width
        if x.bits >= bits:
            raise Refuse("extension to a narrower width")
        if op == "sext" and x.op == "sext":
            self.applied["sign_twice"] += 1
            return self.ext("sext", x.args[0], bits)
        lo, hi = (x.lo, x.hi) if op == "sext" else (None, None)
        return self._mk(op, bits, (x,), lo, hi)

    def low(self, x, bits):
        if type(x) is int:
            return self.signed(x, bits)
        if x.bits == bits:
            return x
        if bits == 8 and x.op == "sext" and x.args[0].bits == 8:
            self.applied["byte_store"] += 1
            return x.args[0]
        if bits == 32 and x.bits == 64 and x.op == "bvadd" and isinstance(x.args[0], Sym) \
                and x.args[0].op == "sext" and x.args[0].args[0].bits == 32:
            self.applied["long_count"] += 1
            return self.op("bvadd", 32, x.args[0].args[0], self.low(x.args[1], 32))
        if bits == 32 and x.bits == 64:
            # A little-endian word assembled in a long and narrowed: the narrowing goes to the bytes.
            if x.op == "bvand" and x.args[1] == M32:
                self.applied["low_mask"] += 1
                return self.low(x.args[0], 32)
            if x.op == "bvor":
                self.applied["low_or"] += 1
                return self.op("bvor", 32, self.low(x.args[0], 32), self.low(x.args[1], 32))
            if x.op == "bvshl" and x.args[1] < 32:
                self.applied["low_shift"] += 1
                return self.op("bvshl", 32, self.low(x.args[0], 32), x.args[1])
            if x.op == "zext" and x.args[0].bits == 8:
                self.applied["low_zext"] += 1
                return self.ext("zext", x.args[0], 32)
        return self._mk("low", bits, (x,))

    def op(self, op, bits, a, b):
        mask = (1 << bits) - 1
        if type(a) is int and type(b) is int:
            k = b & (bits - 1)
            ua, ub = a & mask, b & mask
            value = {"bvadd": ua + ub, "bvsub": ua - ub, "bvmul": ua * ub, "bvand": ua & ub, "bvor": ua | ub,
                     "bvxor": ua ^ ub, "bvshl": ua << k, "bvlshr": ua >> k,
                     "bvashr": self.signed(a, bits) >> k}[op]
            return self.signed(value, bits)
        if op in ("bvshl", "bvlshr", "bvashr"):
            if type(b) is not int:
                raise Refuse("a symbolic shift distance")
            b &= bits - 1  # the JVM uses the low five or six bits of the distance
        if type(b) is int and b == 0 and op in ("bvadd", "bvsub", "bvor", "bvxor", "bvshl", "bvlshr", "bvashr"):
            return a
        if type(a) is int and a == 0 and op in ("bvadd", "bvor", "bvxor"):
            return b
        if op == "bvand" and type(b) is int and isinstance(a, Sym) and a.op == "sext":
            inner = a.args[0]
            if bits == 32 and inner.bits == 8 and b & mask == 0xff:
                self.applied["byte_mask"] += 1
                return self.ext("zext", inner, 32)
            if bits == 64 and inner.bits == 32 and b & mask == M32:
                self.applied["unsigned_widening"] += 1
                return self.ext("zext", inner, 64)
            if bits == 64 and inner.bits == 8 and b & mask == 0xff:
                self.applied["long_byte_mask"] += 1
                return self.ext("zext", inner, 64)
        lo = hi = None
        if op in ("bvadd", "bvsub") and isinstance(a, Sym) and a.lo is not None and type(b) is int:
            shift = b if op == "bvadd" else -b
            top = (1 << (bits - 1)) - 1
            if -top - 1 <= a.lo + shift and a.hi + shift <= top:
                lo, hi = a.lo + shift, a.hi + shift
        args = tuple(x if isinstance(x, Sym) else x & mask for x in (a, b))
        return self._mk(op, bits, args, lo, hi)

    # Rendering -------------------------------------------------------------------------------------------

    def variables(self, term, into=None):
        into = {} if into is None else into
        todo, seen = [term], set()
        while todo:
            t = todo.pop()
            if not isinstance(t, Sym) or t in seen:
                continue
            seen.add(t)
            if t.op == "var":
                into[t.args[0]] = t.bits
            todo.extend(t.args)
        return into

    def lean(self, term, bits=None, names=None):
        """A Lean 4 expression over `BitVec`, with every operator parenthesised."""
        if not isinstance(term, Sym):
            width = bits
            return f"(0x{term & ((1 << width) - 1):0{width // 4}x} : BitVec {width})"
        if term.op == "var":
            name = term.args[0]
            return names.get(name, name) if names else name
        if term.op in ("sext", "zext"):
            method = "signExtend" if term.op == "sext" else "zeroExtend"
            return f"({self.lean(term.args[0], names=names)}.{method} {term.bits})"
        if term.op == "low":
            return f"({self.lean(term.args[0], names=names)}.setWidth {term.bits})"
        a, b = term.args
        sign = {"bvadd": "+", "bvsub": "-", "bvmul": "*", "bvand": "&&&", "bvor": "|||", "bvxor": "^^^",
                "bvshl": "<<<", "bvlshr": ">>>"}.get(term.op)
        if sign is None:
            raise Refuse("no Lean reading of " + term.op)
        left = self.lean(a, term.bits, names)
        right = str(b) if term.op in ("bvshl", "bvlshr") else self.lean(b, term.bits, names)
        return f"({left} {sign} {right})"

    def text(self, term, bits=32):
        """A compact prefix reading, for a diagnostic."""
        if not isinstance(term, Sym):
            return f"#x{term & ((1 << bits) - 1):0{bits // 4}x}"
        if term.op == "var":
            return term.args[0]
        return "(" + term.op + " " + " ".join(self.text(a, term.bits) for a in term.args) + ")"


class J:
    """A Java long: one stack slot of category two."""
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v

    def __eq__(self, other):
        return isinstance(other, J) and (self.v is other.v if isinstance(self.v, Sym) else self.v == other.v)

    def __hash__(self):
        return hash(("J", self.v))

    def __repr__(self):
        return f"J({self.v})"


# ---------------------------------------------------------------------------------------------------------
# Heap


class Obj:
    __slots__ = ("cls", "fields")

    def __init__(self, cls):
        self.cls, self.fields = cls, {}


class Arr:
    __slots__ = ("kind", "cells")

    def __init__(self, kind, cells):
        self.kind, self.cells = kind, list(cells)


class Str:
    """A java.lang.String by its characters. Its identity is never compared."""
    __slots__ = ("text",)

    def __init__(self, text):
        self.text = text


class Token:
    """A JDK object the machine holds without its fields: a class, a loader, a reflected field, a generator."""
    __slots__ = ("kind", "value")

    def __init__(self, kind, value=None):
        self.kind, self.value = kind, value


class Dead:
    """A cell whose value the relation no longer vouches for. Reading it stops the run."""

    def __repr__(self):
        return "dead"

    def __deepcopy__(self, memo):
        return self


DEAD = Dead()


class _Caught(Exception):
    """A handler of the running thread took the exception."""


class Frame:
    __slots__ = ("method", "pc", "locals", "stack", "initialiser")

    def __init__(self, method, args, initialiser=False):
        self.method, self.pc, self.stack, self.initialiser = method, 0, [], initialiser
        self.locals = [None] * max(method.locals, len(args) + sum(isinstance(a, J) for a in args))
        at = 0
        for a in args:
            self.locals[at] = a
            at += 2 if isinstance(a, J) else 1


def parameters(desc):
    """The number of parameter values of a method descriptor."""
    count, i = 0, 1
    while desc[i] != ")":
        while desc[i] == "[":
            i += 1
        i = desc.index(";", i) + 1 if desc[i] == "L" else i + 1
        count += 1
    return count


def instructions(code):
    """(pc, opcode, size) of each instruction of a method body."""
    pc = 0
    while pc < len(code):
        o = code[pc]
        size = LENGTH.get(o)
        if o in (0xaa, 0xab):
            base = (pc + 4) & ~3
            if o == 0xaa:
                low, high = struct.unpack_from(">ii", code, base + 4)
                size = base + 12 + 4 * (high - low + 1) - pc
            else:
                size = base + 8 + 8 * struct.unpack_from(">i", code, base + 4)[0] - pc
        elif o == 0xc4:
            size = 6 if code[pc + 1] == 0x84 else 4
        elif size is None:
            raise Refuse(f"instruction 0x{o:02x}")
        yield pc, o, size
        pc += size


def branch_targets(code):
    """Program counters that some branch of the method jumps back to."""
    back = set()
    for pc, o, _ in instructions(code):
        if 0x99 <= o <= 0xa7 or o in (0xc6, 0xc7):
            target = pc + struct.unpack_from(">h", code, pc + 1)[0]
            if target <= pc:
                back.add(target)
    return back


LENGTH = {**{o: 1 for o in range(0x00, 0x10)}, 0x10: 2, 0x11: 3, 0x12: 2, 0x13: 3, 0x14: 3,
          **{o: 2 for o in range(0x15, 0x1a)}, **{o: 1 for o in range(0x1a, 0x36)},
          **{o: 2 for o in range(0x36, 0x3b)}, **{o: 1 for o in range(0x3b, 0x84)}, 0x84: 3,
          **{o: 1 for o in range(0x85, 0x99)}, **{o: 3 for o in range(0x99, 0xa9)}, 0xa9: 2,
          **{o: 1 for o in range(0xac, 0xb2)}, **{o: 3 for o in range(0xb2, 0xb9)}, 0xb9: 5, 0xba: 5,
          0xbb: 3, 0xbc: 2, 0xbd: 3, 0xbe: 1, 0xbf: 1, 0xc0: 3, 0xc1: 3, 0xc2: 1, 0xc3: 1, 0xc5: 4,
          0xc6: 3, 0xc7: 3, 0xc8: 5, 0xc9: 5}

INT_OPS = {0x60: "iadd", 0x64: "isub", 0x68: "imul", 0x6c: "idiv", 0x70: "irem", 0x78: "ishl", 0x7a: "ishr",
           0x7c: "iushr", 0x7e: "iand", 0x80: "ior", 0x82: "ixor"}
LONG_OPS = {0x61: "ladd", 0x65: "lsub", 0x69: "lmul", 0x79: "lshl", 0x7b: "lshr", 0x7d: "lushr", 0x7f: "land",
            0x81: "lor", 0x83: "lxor"}
TERM = {"add": "bvadd", "sub": "bvsub", "mul": "bvmul", "shl": "bvshl", "shr": "bvashr", "ushr": "bvlshr",
        "and": "bvand", "or": "bvor", "xor": "bvxor"}
THROWABLE = ("java/lang/IllegalArgumentException", "java/lang/AssertionError", "java/lang/IllegalStateException",
             "java/lang/ArrayIndexOutOfBoundsException", "java/lang/IndexOutOfBoundsException",
             "java/lang/RuntimeException", "java/lang/Exception", "java/lang/Error", "java/lang/Throwable",
             "java/lang/ExceptionInInitializerError", "java/lang/NullPointerException",
             "java/lang/ClassNotFoundException", "java/lang/NoSuchFieldException")


class Machine:
    """One JVM thread over a deployment. `run` returns at the entry method's return, a fork or a merge point."""

    def __init__(self, deployment, words=None):
        self.deployment = deployment
        self.words = words or Words()
        self.frames = []
        self.statics = {}
        self.ready = set()
        self.methods = {}      # executed method -> SHA-256 of its code
        self.sites = set()     # executed (method, pc)
        self.calls = Counter() # trusted JDK operations by name
        self.work = Counter()  # instructions executed, shared with every clone
        self.trusted = dict(TRUSTED)
        self.tokens = {}       # JDK classes held as a Token: class name -> its initial value
        self.merge_at = None   # pcs of the entry method where `run` returns ("merge", pc)

    # State ---------------------------------------------------------------------------------------------

    def clone(self):
        """An independent copy of the thread and its heap. Classes, terms and records stay shared."""
        memo = {}

        def copy(v):
            if isinstance(v, (Obj, Arr)):
                if id(v) not in memo:
                    if isinstance(v, Obj):
                        memo[id(v)] = made = Obj(v.cls)
                        made.fields = {k: copy(x) for k, x in v.fields.items()}
                    else:
                        memo[id(v)] = made = Arr(v.kind, ())
                        made.cells = [copy(x) for x in v.cells]
                return memo[id(v)]
            return v

        other = Machine.__new__(Machine)
        other.__dict__.update(self.__dict__)
        other.frames = []
        for f in self.frames:
            g = Frame.__new__(Frame)
            g.method, g.pc, g.initialiser = f.method, f.pc, f.initialiser
            g.locals, g.stack = [copy(v) for v in f.locals], [copy(v) for v in f.stack]
            other.frames.append(g)
        other.statics = {k: copy(v) for k, v in self.statics.items()}
        other.ready = set(self.ready)
        return other

    def snapshot(self, dead=lambda obj: ()):
        """A canonical reading of the thread and the heap it reaches. Cells `dead` names become DEAD."""
        ids, out = {}, []

        def value(v):
            if isinstance(v, (Obj, Arr)):
                if id(v) not in ids:
                    ids[id(v)] = len(ids)
                    if isinstance(v, Obj):
                        for array, start in dead(v):
                            array.cells[start:] = [DEAD] * (len(array.cells) - start)
                        body = ("o", v.cls, tuple((k, value(x)) for k, x in sorted(v.fields.items())))
                    else:
                        body = ("a", v.kind, tuple(value(x) for x in v.cells))
                    out.append((ids[id(v)], body))
                return ("ref", ids[id(v)])
            if isinstance(v, Sym):
                return ("sym", v.n)
            if isinstance(v, J):
                return ("J", value(v.v))
            if isinstance(v, Str):
                return ("str", v.text)
            if isinstance(v, Token):
                return ("token", v.kind, str(v.value))
            if isinstance(v, Dead):
                return "dead"
            return v

        frames = tuple((f.method.key, f.pc, tuple(value(v) for v in f.locals), tuple(value(v) for v in f.stack))
                       for f in self.frames)
        statics = tuple((k, value(v)) for k, v in sorted(self.statics.items()))
        return frames, statics, tuple(sorted(self.ready)), tuple(out)

    # Calls ---------------------------------------------------------------------------------------------

    def enter(self, method, args, initialiser=False):
        if method.code is None:
            raise Refuse("no body for " + method.key)
        self.methods.setdefault(method.key, method.sha256)
        if method.targets is None:
            method.targets = branch_targets(method.code)
        self.frames.append(Frame(method, args, initialiser))

    def start(self, owner, name, desc, args):
        """Make `owner.name` the entry method, after the initialisers its first use runs."""
        self.frames = []
        method = self.deployment.method(owner, name, desc)
        while self.initialise(method.owner.name):
            if self.run()[0] != "return":
                raise Refuse(f"the initialiser of {owner} did not return")
        self.enter(method, args)

    def call(self, owner, name, desc, args):
        """Run one method to its return on the current heap. A fork or a throw stops the run."""
        saved = self.frames
        try:
            self.start(owner, name, desc, args)
            result = self.run()
            if result[0] != "return":
                raise Refuse(f"{owner}.{name}{desc}: {result[:2]}")
            return result[1]
        finally:
            self.frames = saved

    def initialise(self, name):
        """Start the class's initialiser when this is its first active use. True when a frame was pushed."""
        if name in self.ready:
            return False
        cls = self.deployment.find(name)
        if cls.parent and cls.parent not in self.ready and self.initialise(cls.parent):
            return True
        self.ready.add(name)
        if cls.origin.startswith("jdk:"):
            return False  # JDK initialisers are part of the trusted start of the JVM
        for field, (flags, desc, constant) in cls.fields.items():
            if flags & 8:
                self.statics[name, field] = self.constant(cls, constant) if constant else self.default(desc)
        if ("<clinit>", "()V") in cls.methods:
            self.enter(cls.methods["<clinit>", "()V"], [], initialiser=True)
            return True
        return False

    @staticmethod
    def default(desc):
        return J(0) if desc == "J" else 0 if desc in "ZBCSI" else None

    def constant(self, cls, index):
        tag, raw = cls.pool[index]
        if tag == 3:
            return struct.unpack(">i", raw)[0]
        if tag == 5:
            return J(struct.unpack(">q", raw)[0])
        if tag == 8:
            return Str(cls.utf(raw))
        if tag == 7:
            return Token("java/lang/Class", cls.utf(raw))
        raise Refuse(f"{cls.name}: constant of tag {tag}")

    def throw(self, thrown, site):
        """Unwind to the nearest handler that catches the class, or leave the entry method."""
        obj = thrown if isinstance(thrown, Obj) else Obj(thrown)
        while self.frames:
            frame = self.frames[-1]
            if frame.initialiser:
                raise Refuse(f"{obj.cls} thrown in the initialiser {frame.method.key}")
            for start, end, handler, catch in frame.method.handlers:
                if start <= frame.pc < end and (
                        catch == 0 or self.deployment.subtype(obj.cls, frame.method.owner.class_at(catch))):
                    frame.stack[:] = [obj]
                    frame.pc = handler
                    raise _Caught()
            self.frames.pop()
        raise Thrown(obj.cls, site)

    @staticmethod
    def outcomes(a, b):
        """The values `lcmp` can push for two longs: every one the known ranges leave possible."""
        if a is b:
            return {0}
        ranges = []
        for x in (a, b):
            if type(x) is int:
                ranges.append((x, x))
            elif isinstance(x, Sym) and x.lo is not None:
                ranges.append((x.lo, x.hi))
            else:
                return {-1, 0, 1}
        (alo, ahi), (blo, bhi) = ranges
        return {v for v, possible in ((-1, alo < bhi), (0, alo <= bhi and blo <= ahi), (1, ahi > blo)) if possible}

    # Arithmetic ----------------------------------------------------------------------------------------

    def int_op(self, name, a, b, site):
        if type(a) is int and type(b) is int:
            if name in ("idiv", "irem"):
                if b == 0:
                    self.throw("java/lang/ArithmeticException", site)
                q = abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
                return s32(q) if name == "idiv" else s32(a - q * b)
            k = b & 31
            return s32({"iadd": a + b, "isub": a - b, "imul": a * b, "ishl": a << k, "ishr": a >> k,
                        "iushr": (a & M32) >> k, "iand": a & b, "ior": a | b, "ixor": a ^ b}[name])
        if isinstance(a, Bits) or isinstance(b, Bits):
            return bits_op(name, a, b)
        if name in ("idiv", "irem"):
            raise Refuse(f"{site}: symbolic {name}")
        return self.words.op(TERM[name[1:]], 32, a, b)

    def long_op(self, name, a, b, site):
        a = a.v
        b = b.v if isinstance(b, J) else b
        if type(a) is int and type(b) is int:
            k = b & 63
            return J(s64({"ladd": a + b, "lsub": a - b, "lmul": a * b, "lshl": a << k, "lshr": a >> k,
                          "lushr": (a & M64) >> k, "land": a & b, "lor": a | b, "lxor": a ^ b}[name]))
        if isinstance(b, Bits):
            raise Refuse(f"{site}: a selector word in long arithmetic")
        return J(self.words.op(TERM[name[1:]], 64, a, b))

    def decide(self, cond, a, b, site):
        """`a cond b` over ints, where cond is 0..5 for eq, ne, lt, ge, gt, le. A free bit returns a fork."""
        if type(a) is int and type(b) is int:
            return (a == b, a != b, a < b, a >= b, a > b, a <= b)[cond]
        if isinstance(a, Bits) or isinstance(b, Bits):
            if type(b) is int and b == 0 and cond < 2:
                free = [t for t in a.a if t > 1]
                if any(t == 1 for t in a.a):
                    return cond == 1
                if len(free) == 1:
                    return ("bit", (free[0] >> 1) - 1, (cond == 1) != bool(free[0] & 1))
                raise Refuse(f"{site}: a test of several free selector bits at once")
            if isinstance(a, Bits) and type(b) is int:
                low, high = a.bounds()
            elif isinstance(b, Bits) and type(a) is int:
                low, high = b.bounds()
                cond = {0: 0, 1: 1, 2: 4, 3: 5, 4: 2, 5: 3}[cond]
                a, b = b, a
            else:
                raise Refuse(f"{site}: two selector words compared")
            for answer in (True, False):
                holds = {0: low == high == b, 1: b < low or b > high, 2: high < b, 3: low >= b, 4: low > b,
                         5: high <= b}[cond if answer else cond ^ 1]
                if holds:
                    return answer
            raise Refuse(f"{site}: the selector's bounds [{low}, {high}] do not decide a comparison with {b}")
        if a is b:
            return cond in (0, 3, 5)
        ranges = []
        for x in (a, b):
            if type(x) is int:
                ranges.append((x, x))
            elif isinstance(x, Sym) and x.lo is not None:
                ranges.append((x.lo, x.hi))
            else:
                return ("opaque", cond, a, b)
        (alo, ahi), (blo, bhi) = ranges
        for answer in (True, False):
            holds = {0: alo == ahi == blo == bhi, 1: ahi < blo or bhi < alo, 2: ahi < blo, 3: alo >= bhi,
                     4: alo > bhi, 5: ahi <= blo}[cond if answer else cond ^ 1]
            if holds:
                return answer
        return ("opaque", cond, a, b)

    # The interpreter -----------------------------------------------------------------------------------

    @property
    def steps(self):
        return self.work["steps"]

    def run(self):
        while True:
            try:
                result = self.step()
            except _Caught:
                continue
            if result is not None:
                return result

    def take(self, operands, pc):
        """Leave a fork: drop the branch's operands and continue at the side the caller chose."""
        frame = self.frames[-1]
        del frame.stack[len(frame.stack) - operands:]
        frame.pc = pc

    def step(self):
        frame = self.frames[-1]
        method, code, stack, loc = frame.method, frame.method.code, frame.stack, frame.locals
        pc = frame.pc
        o = code[pc]
        site = f"{method.key}@{pc}"
        self.work["steps"] += 1
        self.sites.add((method.key, pc))
        nxt = pc + LENGTH.get(o, 1)
        u1 = lambda: code[pc + 1]
        u2 = lambda: (code[pc + 1] << 8) | code[pc + 2]

        def need(value, kind, what):
            if not isinstance(value, kind):
                raise Refuse(f"{site}: {what}")
            return value

        def index(array, i):
            need(array, Arr, "an array access through null or a non-array")
            if type(i) is not int:
                raise Refuse(f"{site}: an array index that is not concrete")
            if not 0 <= i < len(array.cells):
                self.throw("java/lang/ArrayIndexOutOfBoundsException", site)
            return i

        if o == 0x00:
            pass
        elif o == 0x01:
            stack.append(None)
        elif 0x02 <= o <= 0x08:
            stack.append(o - 3)
        elif o in (0x09, 0x0a):
            stack.append(J(o - 9))
        elif o == 0x10:
            stack.append(s8(u1()))
        elif o == 0x11:
            stack.append(struct.unpack_from(">h", code, pc + 1)[0])
        elif o in (0x12, 0x13, 0x14):
            stack.append(self.constant(method.owner, u1() if o == 0x12 else u2()))
        elif o in (0x15, 0x16, 0x19):
            stack.append(loc[u1()])
        elif 0x1a <= o <= 0x1d:
            stack.append(loc[o - 0x1a])
        elif 0x1e <= o <= 0x21:
            stack.append(loc[o - 0x1e])
        elif 0x2a <= o <= 0x2d:
            stack.append(loc[o - 0x2a])
        elif o in (0x2e, 0x2f, 0x32, 0x33, 0x34, 0x35):
            i = stack.pop()
            array = stack.pop()
            cell = need(array, Arr, "an array load through null").cells[index(array, i)]
            if cell is DEAD:
                raise Refuse(f"{site}: read of a dead cell [{i}]")
            if o == 0x33 and isinstance(cell, Sym):
                cell = self.words.ext("sext", cell, 32)
            stack.append(cell)
        elif o in (0x36, 0x37, 0x3a):
            loc[u1()] = stack.pop()
        elif 0x3b <= o <= 0x3e:
            loc[o - 0x3b] = stack.pop()
        elif 0x3f <= o <= 0x42:
            loc[o - 0x3f] = stack.pop()
        elif 0x4b <= o <= 0x4e:
            loc[o - 0x4b] = stack.pop()
        elif o in (0x4f, 0x50, 0x53, 0x54, 0x55, 0x56):
            v = stack.pop()
            i = stack.pop()
            array = stack.pop()
            i = index(array, i)
            if o == 0x54:
                if isinstance(v, Bits):
                    raise Refuse(f"{site}: a selector word stored in a byte array")
                v = self.words.low(v, 8) if array.kind == "B" else (v & 1 if type(v) is int else v)
            elif o in (0x55, 0x56):
                raise Refuse(f"{site}: char or short array store")
            array.cells[i] = v
        elif o == 0x57:
            stack.pop()
        elif o == 0x58:
            if not isinstance(stack.pop(), J):
                stack.pop()
        elif o == 0x59:
            stack.append(stack[-1])
        elif o == 0x5a:
            stack.insert(-2, stack[-1])
        elif o == 0x5b:
            stack.insert(-2 if isinstance(stack[-2], J) else -3, stack[-1])
        elif o == 0x5c:
            stack.extend(stack[-1:] if isinstance(stack[-1], J) else stack[-2:])
        elif o == 0x5f:
            stack[-1], stack[-2] = stack[-2], stack[-1]
        elif o in INT_OPS:
            b = stack.pop()
            stack.append(self.int_op(INT_OPS[o], stack.pop(), b, site))
        elif o in LONG_OPS:
            b = stack.pop()
            stack.append(self.long_op(LONG_OPS[o], stack.pop(), b, site))
        elif o == 0x74:
            stack.append(self.int_op("isub", 0, stack.pop(), site))
        elif o == 0x75:
            stack.append(self.long_op("lsub", J(0), stack.pop(), site))
        elif o == 0x84:
            loc[u1()] = self.int_op("iadd", loc[u1()], s8(code[pc + 2]), site)
        elif o == 0x85:
            v = stack.pop()
            if isinstance(v, Bits):
                raise Refuse(f"{site}: a selector word widened")
            stack.append(J(self.words.ext("sext", v, 64)))
        elif o == 0x88:
            stack.append(self.words.low(stack.pop().v, 32))
        elif o == 0x91:
            v = stack.pop()
            if isinstance(v, Bits):
                raise Refuse(f"{site}: a selector word narrowed")
            stack.append(s8(v) if type(v) is int else self.words.ext("sext", self.words.low(v, 8), 32))
        elif o == 0x94:
            b = stack.pop().v
            a = stack.pop().v
            possible = self.outcomes(a, b)
            # A comparison the ranges do not settle stays whole until the branch that reads it.
            stack.append(possible.pop() if len(possible) == 1 else Token("lcmp", (a, b, frozenset(possible))))
        elif 0x99 <= o <= 0xa6:
            if o >= 0xa5:
                b, a = stack.pop(), stack.pop()
                taken = (a is b) == (o == 0xa5)
            else:
                b = stack.pop() if o >= 0x9f else 0
                a = stack.pop()
                cond = (o - 0x99) % 6
                if isinstance(a, Token) and a.kind == "lcmp":
                    answers = {self.decide(cond, v, b, site) for v in a.value[2]} if type(b) is int else {0, 1}
                    taken = answers.pop() if len(answers) == 1 else ("opaque", cond, a.value[0], a.value[1])
                else:
                    taken = self.decide(cond, a, b, site)
            if taken is not True and taken is not False:
                operands = [a] if o < 0x9f else [a, b]
                stack.extend(operands)  # the caller of the machine decides, then calls `take`
                return ("fork", taken, (pc + struct.unpack_from(">h", code, pc + 1)[0], nxt), len(operands))
            if taken:
                nxt = pc + struct.unpack_from(">h", code, pc + 1)[0]
        elif o == 0xa7:
            nxt = pc + struct.unpack_from(">h", code, pc + 1)[0]
        elif o in (0xc6, 0xc7):
            if (stack.pop() is None) == (o == 0xc6):
                nxt = pc + struct.unpack_from(">h", code, pc + 1)[0]
        elif o in (0xac, 0xad, 0xb0, 0xb1):
            value = stack.pop() if o != 0xb1 else None
            self.frames.pop()
            if not self.frames:
                return ("return", value)
            if not frame.initialiser:
                # The caller waited at its invoke instruction, so that a handler's range reads true.
                caller = self.frames[-1]
                caller.pc += LENGTH[caller.method.code[caller.pc]]
                if o != 0xb1:
                    caller.stack.append(value)
            return None
        elif o in (0xb2, 0xb3):
            owner, name, desc = method.owner.member(u2())
            holder, _ = self.deployment.field(owner, name)
            if self.initialise(holder.name):
                return None
            if holder.origin.startswith("jdk:"):
                raise Refuse(f"{site}: static field {holder.name}.{name} of the JDK")
            if o == 0xb2:
                stack.append(self.statics[holder.name, name])
            else:
                self.statics[holder.name, name] = stack.pop()
        elif o in (0xb4, 0xb5):
            owner, name, desc = method.owner.member(u2())
            value = stack.pop() if o == 0xb5 else None
            obj = need(stack.pop(), Obj, f"field {name} of null or of an object held without fields")
            if not self.deployment.subtype(obj.cls, owner):
                raise Refuse(f"{site}: {obj.cls} is not a {owner}")
            if o == 0xb5:
                obj.fields[name] = value
            else:
                if name not in obj.fields:
                    raise Refuse(f"{site}: field {obj.cls}.{name} is outside the stated premise")
                stack.append(obj.fields[name])
        elif o in (0xb6, 0xb7, 0xb8, 0xb9):
            owner, name, desc = method.owner.member(u2())
            count = parameters(desc) + (o != 0xb8)
            args = stack[len(stack) - count:]
            if o == 0xb8:
                if not owner.startswith("java/") and self.initialise(owner):
                    return None
                target = owner
            elif o == 0xb7:
                target = owner
            else:
                receiver = args[0]
                if receiver is None:
                    self.throw("java/lang/NullPointerException", site)
                target = (receiver.cls if isinstance(receiver, Obj) else "[" + receiver.kind
                          if isinstance(receiver, Arr) else "java/lang/String" if isinstance(receiver, Str)
                          else receiver.kind)
            del stack[len(stack) - count:]
            handler = self.trusted.get((target, name, desc))
            if handler is None and target in THROWABLE and name == "<init>":
                handler = lambda machine, values, at: None
            if handler is not None:
                self.calls[f"{target}.{name}{desc}"] += 1
                value = handler(self, args, site)
                if not desc.endswith(")V"):
                    stack.append(value)
            else:
                resolved = self.deployment.method(target, name, desc)
                if resolved.code is None:
                    raise Refuse(f"{site}: {resolved.key} has no body and is not a trusted operation")
                self.enter(resolved, args)
                return None
        elif o == 0xbb:
            name = method.owner.class_at(u2())
            if not name.startswith("java/") and self.initialise(name):
                return None
            if name in self.tokens:
                stack.append(Token(name, self.tokens[name]()))
            else:
                made = Obj(name)
                for cls in self.deployment.chain(name):
                    for field, (flags, desc, _) in cls.fields.items():
                        if not flags & 8:
                            made.fields.setdefault(field, self.default(desc))
                stack.append(made)
        elif o == 0xbc:
            n = stack.pop()
            kind = {4: "Z", 5: "C", 8: "B", 9: "S", 10: "I", 11: "J"}.get(u1())
            if type(n) is not int or kind is None:
                raise Refuse(f"{site}: array allocation of type {u1()} and length {n}")
            if n < 0:
                self.throw("java/lang/NegativeArraySizeException", site)
            stack.append(Arr(kind, [J(0) if kind == "J" else 0] * n))
        elif o == 0xbd:
            n = stack.pop()
            if type(n) is not int or n < 0:
                raise Refuse(f"{site}: reference array of length {n}")
            stack.append(Arr("L" + method.owner.class_at(u2()), [None] * n))
        elif o == 0xbe:
            stack.append(len(need(stack.pop(), Arr, "length of null or of a non-array").cells))
        elif o == 0xbf:
            thrown = stack.pop()
            self.throw(thrown.cls if isinstance(thrown, Obj) else "java/lang/NullPointerException", site)
        elif o in (0xc0, 0xc1):
            name = method.owner.class_at(u2())
            v = stack[-1]
            if v is None:
                fits = o == 0xc0
            elif isinstance(v, Arr):
                fits = name in ("[" + v.kind, "java/lang/Object") or (v.kind.startswith("L") and name == "[" + v.kind + ";")
            elif isinstance(v, Obj):
                fits = self.deployment.subtype(v.cls, name)
            elif isinstance(v, Str):
                fits = name in ("java/lang/String", "java/lang/Object", "java/lang/CharSequence")
            else:
                raise Refuse(f"{site}: a cast of a JDK object to {name}")
            if o == 0xc1:
                stack[-1] = int(fits and v is not None)
            elif not fits:
                self.throw("java/lang/ClassCastException", site)
        elif o in (0xc2, 0xc3):
            stack.pop()  # one thread: a monitor is always free
        else:
            raise Refuse(f"{site}: instruction 0x{o:02x}")
        frame.pc = nxt
        if nxt < pc and len(self.frames) == 1 and self.merge_at is not None and nxt in self.merge_at:
            return ("merge", nxt)
        return None


# ---------------------------------------------------------------------------------------------------------
# JDK operations taken by their specification


def _arraycopy(machine, args, site):
    src, i, dst, j, n = args
    if not isinstance(src, Arr) or not isinstance(dst, Arr) or src.kind != dst.kind:
        raise Refuse(f"{site}: arraycopy between {src} and {dst}")
    if not all(type(x) is int for x in (i, j, n)):
        raise Refuse(f"{site}: arraycopy with a position that is not concrete")
    if i < 0 or j < 0 or n < 0 or i + n > len(src.cells) or j + n > len(dst.cells):
        machine.throw("java/lang/ArrayIndexOutOfBoundsException", site)
    moved = src.cells[i:i + n]
    if any(c is DEAD for c in moved):
        raise Refuse(f"{site}: arraycopy reads a dead cell")
    dst.cells[j:j + n] = moved


def _clone(machine, args, site):
    if any(c is DEAD for c in args[0].cells):
        raise Refuse(f"{site}: clone reads a dead cell")
    return Arr(args[0].kind, args[0].cells)


def _equals(machine, args, site):
    a, b = args
    if a is b:
        return 1
    if a is None or b is None:
        return 0
    if len(a.cells) != len(b.cells):
        return 0
    for x, y in zip(a.cells, b.cells):
        if x is DEAD or y is DEAD:
            raise Refuse(f"{site}: Arrays.equals reads a dead cell")
        if x is y:
            continue
        if type(x) is int and type(y) is int:
            if x != y:
                return 0
            continue
        raise Refuse(f"{site}: Arrays.equals over cells that are not decided")
    return 1


TRUSTED = {
    ("java/lang/System", "arraycopy", "(Ljava/lang/Object;ILjava/lang/Object;II)V"): _arraycopy,
    ("[B", "clone", "()Ljava/lang/Object;"): _clone,
    ("java/util/Arrays", "equals", "([B[B)Z"): _equals,
}
