"""Decode just the class-file features and opcodes needed by the #1875 evidence."""
from dataclasses import dataclass
import hashlib


class Unchecked(ValueError):
    pass


def check(condition, message):
    if not condition:
        raise Unchecked(message)


class Input:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def take(self, n):
        end = self.pos + n
        check(end <= len(self.data), "Truncated class file")
        parts = self.data[self.pos:end]
        self.pos = end
        return parts

    def u1(self):
        return self.take(1)[0]

    def u2(self):
        return int.from_bytes(self.take(2), "big")

    def u4(self):
        return int.from_bytes(self.take(4), "big")

    def done(self):
        check(self.pos == len(self.data), "Trailing class-file bytes")


@dataclass
class Method:
    owner: str
    name: str
    desc: str
    flags: int
    pool: object
    code: bytes
    handlers: list
    max_stack: int
    max_locals: int

    def decoded(self):
        # Only the evidence methods are decoded. Anything else in one of their bodies leaves the case open.
        r = Input(self.code)
        instructions = {}
        while r.pos < len(r.data):
            pc = r.pos
            opcode = r.u1()
            if 0x02 <= opcode <= 0x08:
                name, arg = "iconst", opcode - 3
            elif 0x1a <= opcode <= 0x1d:
                name, arg = "iload", opcode - 0x1a
            elif 0x2a <= opcode <= 0x2d:
                name, arg = "aload", opcode - 0x2a
            elif 0x3b <= opcode <= 0x3e:
                name, arg = "istore", opcode - 0x3b
            elif 0x4b <= opcode <= 0x4e:
                name, arg = "astore", opcode - 0x4b
            elif opcode in (0x15, 0x19, 0x36, 0x3a):
                name, arg = {0x15:"iload", 0x19:"aload", 0x36:"istore", 0x3a:"astore"}[opcode], r.u1()
            elif opcode in (0x10, 0x11):
                name = "iconst"
                arg = int.from_bytes(r.take(1 if opcode == 0x10 else 2), "big", signed=True)
            elif opcode in (0x12, 0x13):
                name = "ldc"
                arg = self.pool.literal(r.u1() if opcode == 0x12 else r.u2())
            elif opcode in (0xb6, 0xb7, 0xb8, 0xb9):
                name = {0xb6:"invokevirtual",0xb7:"invokespecial",0xb8:"invokestatic",0xb9:"invokeinterface"}[opcode]
                arg = self.pool.ref(r.u2(), interface=(opcode == 0xb9))
                if opcode == 0xb9:
                    check(r.u1() == 1 and r.u1() == 0, "Unexpected interface invocation operands")
            elif opcode in (0xbb, 0xbd):
                name, arg = ("new" if opcode == 0xbb else "anewarray"), self.pool.class_name(r.u2())
            elif opcode == 0x84:
                name, arg = "iinc", (r.u1(), int.from_bytes(r.take(1), "big", signed=True))
            elif opcode in BRANCH:
                name, arg = BRANCH[opcode], pc + int.from_bytes(r.take(2), "big", signed=True)
            else:
                check(opcode in SIMPLE, f"Opcode {opcode:#x} outside this rule at {self.name} PC {pc}")
                name, arg = SIMPLE[opcode], None
            instructions[pc] = (name, arg, r.pos)
        for pc,(op,arg,nxt) in instructions.items():
            if op in BRANCH.values():
                check(arg in instructions and arg > pc, "Invalid or cyclic branch in registered body")
            if op not in ("goto","ireturn","areturn","return","athrow"):
                check(nxt in instructions, "Missing instruction fall-through")
        return instructions


BRANCH = dict(zip(range(0x99,0xa7),
                  ["ifeq","ifne","iflt","ifge","ifgt","ifle","if_icmpeq","if_icmpne","if_icmplt",
                   "if_icmpge","if_icmpgt","if_icmple","if_acmpeq","if_acmpne"]))
BRANCH.update({0xa7:"goto", 0xc6:"ifnull", 0xc7:"ifnonnull"})
SIMPLE = {0x01:"aconst_null",0x53:"aastore",0x59:"dup",0x60:"iadd",0x64:"isub",0x65:"lsub",
          0x85:"i2l",0x94:"lcmp",0xac:"ireturn",0xb0:"areturn",0xb1:"return",0xbf:"athrow"}


class Class:
    def __init__(self, data):
        self.digest = hashlib.sha256(data).hexdigest()
        r = Input(data)
        check(r.u4() == 0xcafebabe, "Class magic")
        self.version = (r.u2(), r.u2())
        count = r.u2()
        self.cp = [None]
        while len(self.cp) < count:
            tag = r.u1()
            if tag == 1:
                v = r.take(r.u2()).replace(b'\xc0\x80', b'\0').decode('utf-8','surrogatepass')
            elif tag in (3,4):
                v = int.from_bytes(r.take(4),'big',signed=True)
            elif tag in (5,6):
                self.cp.append((tag,r.take(8)))
                self.cp.append(None)
                continue
            elif tag in (7,8,16,19,20):
                v = r.u2()
            elif tag in (9,10,11,12,17,18):
                v = (r.u2(),r.u2())
            elif tag == 15:
                v = (r.u1(),r.u2())
            else:
                raise Unchecked(f"Unknown constant tag {tag}")
            self.cp.append((tag,v))
        self.flags = r.u2()
        self.name = self.class_name(r.u2())
        r.u2()
        r.take(2*r.u2())
        for _ in range(r.u2()):
            r.take(6)
            self.attributes(r)
        self.methods = {}
        for _ in range(r.u2()):
            flags = r.u2()
            name,desc = self.value(r.u2(),1),self.value(r.u2(),1)
            for attr,body in self.attributes(r):
                if attr != "Code":
                    continue
                a = Input(body)
                max_stack,max_locals = a.u2(),a.u2()
                code = a.take(a.u4())
                handlers = []
                for _ in range(a.u2()):
                    handlers.append((a.u2(),a.u2(),a.u2(),a.u2()))
                self.attributes(a)
                a.done()
                check((name,desc) not in self.methods, "Duplicate method body")
                self.methods[name,desc] = Method(self.name,name,desc,flags,self,code,handlers,max_stack,max_locals)
        self.attributes(r)
        r.done()

    def value(self, i, tag):
        check(0<i<len(self.cp) and self.cp[i] is not None and self.cp[i][0] == tag, "Constant-pool type mismatch")
        return self.cp[i][1]

    def attributes(self,r):
        return [(self.value(r.u2(),1),r.take(r.u4())) for _ in range(r.u2())]

    def class_name(self,i):
        return self.value(self.value(i,7),1)

    def literal(self,i):
        if self.cp[i][0] == 3:
            return self.value(i,3)
        return self.value(self.value(i,8),1)

    def ref(self,i,interface=False):
        owner,nt = self.value(i,11 if interface else 10)
        name,desc = self.value(nt,12)
        return self.class_name(owner),self.value(name,1),self.value(desc,1)
