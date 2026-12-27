#!/usr/bin/env python3
"""Independent offline obligation consumer for first-index JVM array induction (Q206).

Pure Python 3 standard-library consumer (zero SMT solver calls, zero imports from `jvmcontract`
or `lib/python/jvm_array_induction.py`). Starting from an independently named caller request
(`least-index-frame-total-v1` under `initialized-verified-jvm-v1`, following the trusted-kernel
external request precedent in `lib/benchmark/trusted-kernel/protocol.md`) and raw `.class` bytes:

  1. Decodes the JVM class file (JVMS Ch. 4) and method bytecode (JVMS Ch. 6) independently,
     verifies class identity (`SHA-256`), `java/lang/Object` hierarchy, and static initializer
     qualification (`<clinit>` absent or `$assertionsDisabled` assertion switch only).
  2. Recovers the public entry wrapper (`([II)I` or `([JJ)I`), element width (`32` or `64` bits),
     forwarded private/same-class helper (`([IIII)I` or `([JJII)I`) and exact argument order
     `(@array, target, 0, a.length)`, control-flow graph, unique backward branch (`goto head`),
     unique 32-bit integral cursor (`iinc slot, +1` non-aliasing parameters including 2-slot
     `long`), normal hit and miss exits, array reads (`iaload` / `laload`), exceptional edges
     (accounting for `NullPointerException`, `ArrayIndexOutOfBoundsException`, arithmetic, and
     linkage/initialization), and the required unchanged heap (`heap = initial`, refusing any
     reachable heap-mutating instruction in the helper).
  3. Derives the complete expected obligation inventory keyed to bytecode locations without
     consulting either generator (`lib/src/induction.rs` or `lib/python/jvm_array_induction.py`),
     reusing the exact same width-parametric consumer across `ArrayOps#first([II)I` (32-bit) and
     `ArrayOps#wide([JJ)I` (64-bit).
  4. Parses `obligations.smt2` into a sort- and width-checked `QF_ABV` AST (rejecting top-level
     axiom injection outside `(push 1) ... (pop 1)`, quantifiers, unknown operators, undeclared
     symbols, and bit-width mismatches), distinguishes positive `"sat"` domain sanity checks
     (nonempty domain, maximal signed length `2^31 - 1`, and 64-bit distinct elements with equal
     low 32 bits) from refutation-polarity `"unsat"` proof obligations `(and <path> (not <conc>))`,
     verifies the free-variable universal witness convention for index `k : (_ BitVec 32)`, and
     reconstructs `<path>` and `<conc>` to check semantic meaning against every bytecode-keyed
     obligation.
  5. Returns a replayable JSON report containing the bytecode-keyed obligation inventory,
     exceptional-edge accounting, packet/request binding checks, and
     `firstUnsupportedOrMismatchedObligation` (pinpointed even when `certificateSha256` also
     differs).
"""
from __future__ import annotations

if not __debug__:
    raise RuntimeError(
        "array_obligation_consumer.py must not run with Python assertions disabled (-O / PYTHONOPTIMIZE)"
    )

import argparse
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import struct
import sys
from typing import Any

EXPECTED_PACKET_SCHEMA = "jvmcontract-array-induction/v1"
EXPECTED_REQUEST_VERSION = "array-obligations-request/v1"
EXPECTED_THEOREM = "least-index-frame-total-v1"
EXPECTED_ENVIRONMENT = "initialized-verified-jvm-v1"

ACC_PUBLIC = 0x0001
ACC_PRIVATE = 0x0002
ACC_STATIC = 0x0008
ACC_FINAL = 0x0010
ACC_SYNCHRONIZED = 0x0020
ACC_NATIVE = 0x0100
ACC_INTERFACE = 0x0200
ACC_ABSTRACT = 0x0400

BV32_ZERO = 0x00000000
BV32_ONE = 0x00000001
BV32_MAX_SIGNED = 0x7FFFFFFF
BV32_NEG_ONE = 0xFFFFFFFF


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class ConsumerError(Exception):
    def __init__(
        self,
        category: str,
        reason: str,
        *,
        location: str | None = None,
        vc_index: int | None = None,
        role: str | None = None,
    ):
        super().__init__(reason)
        self.category = category
        self.reason = reason
        self.location = location
        self.vc_index = vc_index
        self.role = role

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "category": self.category,
            "reason": self.reason,
        }
        if self.location is not None:
            out["bytecodeLocation"] = self.location
        if self.vc_index is not None:
            out["vcIndex"] = self.vc_index
        if self.role is not None:
            out["obligationRole"] = self.role
        return out


# ---------------------------------------------------------------------------
# 1. External Request Parser (`protocol.md` 6-line format or JSON)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExternalRequest:
    version: str
    theorem: str
    environment: str
    class_name: str
    class_sha256: str
    entry_name: str
    entry_descriptor: str
    companion: tuple[str, str] | None
    request_sha256: str

    @property
    def entry_spec(self) -> str:
        return f"{self.class_name}#{self.entry_name}{self.entry_descriptor}"


def parse_external_request_bytes(raw: bytes) -> ExternalRequest:
    req_sha = sha256_bytes(raw)
    text = raw.decode("utf-8").strip()
    if text.startswith("{"):
        obj = json.loads(text)
        comp = obj.get("companion")
        comp_pair = tuple(comp) if isinstance(comp, list) and len(comp) == 2 else None
        req = ExternalRequest(
            version=str(obj["version"]),
            theorem=str(obj["theorem"]),
            environment=str(obj["environment"]),
            class_name=str(obj["className"]),
            class_sha256=str(obj["classSha256"]).lower(),
            entry_name=str(obj["entryName"]),
            entry_descriptor=str(obj["entryDescriptor"]),
            companion=comp_pair,  # type: ignore[arg-type]
            request_sha256=req_sha,
        )
    else:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if len(lines) != 6:
            raise ConsumerError(
                "invalid_request",
                f"expected 6 lines in external request, got {len(lines)}",
            )
        p0 = lines[0].split()
        p1 = lines[1].split()
        p2 = lines[2].split()
        p3 = lines[3].split()
        p4 = lines[4].split()
        p5 = lines[5].split()
        if (
            len(p0) != 2 or p0[0] != "version"
            or len(p1) != 2 or p1[0] != "theorem"
            or len(p2) != 2 or p2[0] != "environment"
            or len(p3) != 3 or p3[0] != "class"
            or len(p4) != 3 or p4[0] != "entry"
            or p5[0] != "companion" or len(p5) not in (2, 3)
        ):
            raise ConsumerError("invalid_request", "malformed external request line headers or arities")
        if len(p5) == 2:
            if p5[1] != "-":
                raise ConsumerError("invalid_request", f"invalid 2-token companion line: {lines[5]!r}")
            comp_pair = None
        else:
            comp_pair = (p5[1], p5[2])
        req = ExternalRequest(
            version=p0[1],
            theorem=p1[1],
            environment=p2[1],
            class_name=p3[1],
            class_sha256=p3[2].lower(),
            entry_name=p4[1],
            entry_descriptor=p4[2],
            companion=comp_pair,
            request_sha256=req_sha,
        )

    if req.version != EXPECTED_REQUEST_VERSION:
        raise ConsumerError("invalid_request", f"unsupported request version {req.version!r}")
    if req.theorem != EXPECTED_THEOREM:
        raise ConsumerError("invalid_request", f"unsupported theorem {req.theorem!r}")
    if req.environment != EXPECTED_ENVIRONMENT:
        raise ConsumerError("invalid_request", f"unsupported environment {req.environment!r}")
    if len(req.class_sha256) != 64 or any(c not in "0123456789abcdef" for c in req.class_sha256):
        raise ConsumerError("invalid_request", f"invalid class SHA-256 {req.class_sha256!r}")
    return req


# ---------------------------------------------------------------------------
# 2. Independent JVMS Chapter 4 ClassFile & Chapter 6 Bytecode Decoder
# ---------------------------------------------------------------------------


def parse_field_descriptor(desc: str, pos: int = 0) -> tuple[str, int]:
    if pos >= len(desc):
        raise ConsumerError("invalid_classfile", f"empty/truncated descriptor {desc!r}")
    ch = desc[pos]
    if ch in ("B", "C", "D", "F", "I", "J", "S", "Z"):
        return ch, pos + 1
    if ch == "L":
        semi = desc.find(";", pos + 1)
        if semi <= pos + 1:
            raise ConsumerError("invalid_classfile", f"malformed object descriptor {desc!r}")
        return desc[pos : semi + 1], semi + 1
    if ch == "[":
        cur = pos
        while cur < len(desc) and desc[cur] == "[":
            cur += 1
        elem, end = parse_field_descriptor(desc, cur)
        return ("[" * (cur - pos)) + elem, end
    raise ConsumerError("invalid_classfile", f"invalid descriptor char {ch!r} in {desc!r}")


def parse_method_descriptor(desc: str) -> tuple[list[str], str]:
    if not desc.startswith("("):
        raise ConsumerError("invalid_classfile", f"method descriptor missing '(' in {desc!r}")
    pos = 1
    params: list[str] = []
    while pos < len(desc) and desc[pos] != ")":
        t, pos = parse_field_descriptor(desc, pos)
        params.append(t)
    if pos >= len(desc) or desc[pos] != ")":
        raise ConsumerError("invalid_classfile", f"method descriptor missing ')' in {desc!r}")
    pos += 1
    if pos >= len(desc):
        raise ConsumerError("invalid_classfile", f"method descriptor missing return type in {desc!r}")
    if desc[pos] == "V":
        if pos + 1 != len(desc):
            raise ConsumerError("invalid_classfile", f"trailing chars in {desc!r}")
        return params, "V"
    ret, end = parse_field_descriptor(desc, pos)
    if end != len(desc):
        raise ConsumerError("invalid_classfile", f"trailing chars in {desc!r}")
    return params, ret


class _ByteCursor:
    def __init__(self, data: bytes, ctx: str):
        self.data = data
        self.pos = 0
        self.ctx = ctx

    def take(self, n: int) -> bytes:
        if self.pos + n > len(self.data):
            raise ConsumerError("invalid_classfile", f"unexpected EOF in {self.ctx} at {self.pos}")
        out = self.data[self.pos : self.pos + n]
        self.pos += n
        return out

    def u8(self) -> int:
        return self.take(1)[0]

    def i8(self) -> int:
        return struct.unpack(">b", self.take(1))[0]

    def u16(self) -> int:
        return struct.unpack(">H", self.take(2))[0]

    def i16(self) -> int:
        return struct.unpack(">h", self.take(2))[0]

    def u32(self) -> int:
        return struct.unpack(">I", self.take(4))[0]

    def i32(self) -> int:
        return struct.unpack(">i", self.take(4))[0]

    def i64(self) -> int:
        return struct.unpack(">q", self.take(8))[0]


@dataclass(frozen=True)
class MemberRef:
    owner: str
    name: str
    descriptor: str


@dataclass(frozen=True)
class FieldEntry:
    access: int
    name: str
    descriptor: str


@dataclass(frozen=True)
class CodeBlob:
    max_stack: int
    max_locals: int
    code_bytes: bytes
    exception_count: int


@dataclass(frozen=True)
class MethodEntry:
    access: int
    name: str
    descriptor: str
    code: CodeBlob | None

    @property
    def is_static(self) -> bool:
        return bool(self.access & ACC_STATIC)

    @property
    def is_synchronized(self) -> bool:
        return bool(self.access & ACC_SYNCHRONIZED)


@dataclass
class ClassInfo:
    sha256: str
    access: int
    name: str
    super_class: str | None
    interfaces: list[str]
    pool: list[tuple[str, Any] | None]
    fields: list[FieldEntry]
    methods: list[MethodEntry]

    def cp(self, idx: int) -> tuple[str, Any]:
        if idx <= 0 or idx >= len(self.pool) or self.pool[idx] is None:
            raise ConsumerError("invalid_classfile", f"bad constant pool index #{idx}")
        return self.pool[idx]  # type: ignore[return-value]

    def utf8(self, idx: int) -> str:
        t, v = self.cp(idx)
        if t != "Utf8":
            raise ConsumerError("invalid_classfile", f"CP #{idx} expected Utf8, got {t}")
        return v

    def cls_name(self, idx: int) -> str:
        t, v = self.cp(idx)
        if t != "Class":
            raise ConsumerError("invalid_classfile", f"CP #{idx} expected Class, got {t}")
        return self.utf8(v)

    def nat(self, idx: int) -> tuple[str, str]:
        t, (n_i, d_i) = self.cp(idx)
        if t != "NameAndType":
            raise ConsumerError("invalid_classfile", f"CP #{idx} expected NameAndType, got {t}")
        return self.utf8(n_i), self.utf8(d_i)

    def member(self, idx: int) -> MemberRef:
        t, (c_i, nat_i) = self.cp(idx)
        if t not in ("Fieldref", "Methodref", "InterfaceMethodref"):
            raise ConsumerError("invalid_classfile", f"CP #{idx} expected member ref, got {t}")
        n, d = self.nat(nat_i)
        return MemberRef(self.cls_name(c_i), n, d)

    def find_method(self, name: str, descriptor: str) -> MethodEntry | None:
        for m in self.methods:
            if m.name == name and m.descriptor == descriptor:
                return m
        return None


def parse_class_file(raw: bytes) -> ClassInfo:
    c = _ByteCursor(raw, "classfile")
    if c.u32() != 0xCAFEBABE:
        raise ConsumerError("invalid_classfile", "invalid 0xCAFEBABE magic")
    _minor = c.u16()
    major = c.u16()
    if major < 45 or major > 75:
        raise ConsumerError("invalid_classfile", f"unsupported classfile major version {major}")
    cp_count = c.u16()
    pool: list[tuple[str, Any] | None] = [None] * cp_count
    i = 1
    while i < cp_count:
        tag = c.u8()
        if tag == 1:
            ln = c.u16()
            pool[i] = ("Utf8", c.take(ln).decode("utf-8", errors="strict"))
            i += 1
        elif tag == 3:
            pool[i] = ("Integer", c.i32())
            i += 1
        elif tag == 4:
            pool[i] = ("Float", c.u32())
            i += 1
        elif tag in (5, 6):
            if i + 1 >= cp_count:
                raise ConsumerError("invalid_classfile", f"2-slot CP entry #{i} overflows pool")
            pool[i] = ("Long" if tag == 5 else "Double", c.i64() if tag == 5 else c.take(8))
            pool[i + 1] = None
            i += 2
        elif tag in (7, 8, 16, 19, 20):
            kind = {7: "Class", 8: "String", 16: "MethodType", 19: "Module", 20: "Package"}[tag]
            pool[i] = (kind, c.u16())
            i += 1
        elif tag in (9, 10, 11, 12, 17, 18):
            kind = {
                9: "Fieldref",
                10: "Methodref",
                11: "InterfaceMethodref",
                12: "NameAndType",
                17: "Dynamic",
                18: "InvokeDynamic",
            }[tag]
            pool[i] = (kind, (c.u16(), c.u16()))
            i += 1
        elif tag == 15:
            pool[i] = ("MethodHandle", (c.u8(), c.u16()))
            i += 1
        else:
            raise ConsumerError("invalid_classfile", f"unknown constant pool tag {tag} at #{i}")

    acc = c.u16()
    this_idx = c.u16()
    sup_idx = c.u16()
    info = ClassInfo(
        sha256=sha256_bytes(raw),
        access=acc,
        name="",
        super_class=None,
        interfaces=[],
        pool=pool,
        fields=[],
        methods=[],
    )
    info.name = info.cls_name(this_idx)
    info.super_class = None if sup_idx == 0 else info.cls_name(sup_idx)
    if info.super_class is None and info.name != "java/lang/Object":
        raise ConsumerError("invalid_classfile", f"non-Object class {info.name} lacks superclass")
    info.interfaces = [info.cls_name(c.u16()) for _ in range(c.u16())]

    def skip_or_collect_attrs(cur: _ByteCursor) -> list[tuple[str, bytes]]:
        out = []
        for _ in range(cur.u16()):
            an = info.utf8(cur.u16())
            al = cur.u32()
            out.append((an, cur.take(al)))
        return out

    for _ in range(c.u16()):
        fa = c.u16()
        fn = info.utf8(c.u16())
        fd = info.utf8(c.u16())
        parse_field_descriptor(fd)
        _ = skip_or_collect_attrs(c)
        info.fields.append(FieldEntry(fa, fn, fd))

    for _ in range(c.u16()):
        ma = c.u16()
        mn = info.utf8(c.u16())
        md = info.utf8(c.u16())
        parse_method_descriptor(md)
        attrs = skip_or_collect_attrs(c)
        codes = [b for k, b in attrs if k == "Code"]
        code_blob: CodeBlob | None = None
        if codes:
            cc = _ByteCursor(codes[0], f"Code({mn})")
            ms, ml, clen = cc.u16(), cc.u16(), cc.u32()
            cb = cc.take(clen)
            ex_cnt = cc.u16()
            for _ in range(ex_cnt):
                _ = cc.take(8)
            _ = skip_or_collect_attrs(cc)
            if cc.pos != len(codes[0]):
                raise ConsumerError("invalid_classfile", f"trailing bytes in Code({mn})")
            code_blob = CodeBlob(ms, ml, cb, ex_cnt)
        info.methods.append(MethodEntry(ma, mn, md, code_blob))

    _ = skip_or_collect_attrs(c)
    if c.pos != len(raw):
        raise ConsumerError("invalid_classfile", "trailing bytes after class attributes")
    return info


@dataclass(frozen=True)
class Insn:
    pc: int
    length: int
    mnemonic: str
    kind: str
    arg: Any = None


COND_MAP = ("Eq", "Ne", "Lt", "Ge", "Gt", "Le")
ALOAD_KINDS = {
    0x2E: ("iaload", "Int"),
    0x2F: ("laload", "Long"),
    0x30: ("faload", "Float"),
    0x31: ("daload", "Double"),
    0x32: ("aaload", "Ref"),
    0x33: ("baload", "Byte"),
    0x34: ("caload", "Char"),
    0x35: ("saload", "Short"),
}
ASTORE_KINDS = {
    0x4F: ("iastore", "Int"),
    0x50: ("lastore", "Long"),
    0x51: ("fastore", "Float"),
    0x52: ("dastore", "Double"),
    0x53: ("aastore", "Ref"),
    0x54: ("bastore", "Byte"),
    0x55: ("castore", "Char"),
    0x56: ("sastore", "Short"),
}


def decode_bytecode(cls: ClassInfo, method: MethodEntry) -> list[Insn]:
    if method.code is None:
        raise ConsumerError("unsupported_bytecode_fragment", f"{cls.name}#{method.name}{method.descriptor} has no bytecode")
    raw = method.code.code_bytes
    c = _ByteCursor(raw, f"bytecode({method.name})")
    out: list[Insn] = []

    def target(pc: int, rel: int) -> int:
        dest = pc + rel
        if dest < 0 or dest >= len(raw):
            raise ConsumerError("invalid_classfile", f"branch target {dest} out of range at pc {pc}")
        return dest

    while c.pos < len(raw):
        pc = c.pos
        op = c.u8()
        if op == 0x00:
            out.append(Insn(pc, 1, "nop", "Nop"))
        elif op == 0x01:
            out.append(Insn(pc, 1, "aconst_null", "AConstNull"))
        elif 0x02 <= op <= 0x08:
            v = op - 0x03
            mn = "iconst_m1" if v == -1 else f"iconst_{v}"
            out.append(Insn(pc, 1, mn, "IConst", v))
        elif op in (0x09, 0x0A):
            v = op - 0x09
            out.append(Insn(pc, 1, f"lconst_{v}", "LConst", v))
        elif op == 0x10:
            v = c.i8()
            out.append(Insn(pc, 2, "bipush", "IConst", v))
        elif op == 0x11:
            v = c.i16()
            out.append(Insn(pc, 3, "sipush", "IConst", v))
        elif op in (0x12, 0x13):
            idx = c.u8() if op == 0x12 else c.u16()
            mn = "ldc" if op == 0x12 else "ldc_w"
            tag, val = cls.cp(idx)
            if tag == "Integer":
                out.append(Insn(pc, c.pos - pc, mn, "IConst", int(val)))
            else:
                out.append(Insn(pc, c.pos - pc, mn, "LdcOther", (tag, idx)))
        elif op == 0x14:
            idx = c.u16()
            tag, val = cls.cp(idx)
            if tag == "Long":
                out.append(Insn(pc, 3, "ldc2_w", "LConst", int(val)))
            else:
                out.append(Insn(pc, 3, "ldc2_w", "Ldc2Other", (tag, idx)))
        elif 0x15 <= op <= 0x19:
            k = ("Int", "Long", "Float", "Double", "Ref")[op - 0x15]
            slot = c.u8()
            p_ch = "a" if k == "Ref" else k[0].lower()
            out.append(Insn(pc, 2, f"{p_ch}load", "Load", (k, slot)))
        elif 0x1A <= op <= 0x2D:
            grp = (op - 0x1A) // 4
            slot = (op - 0x1A) % 4
            k = ("Int", "Long", "Float", "Double", "Ref")[grp]
            p_ch = "a" if k == "Ref" else k[0].lower()
            out.append(Insn(pc, 1, f"{p_ch}load_{slot}", "Load", (k, slot)))
        elif op in ALOAD_KINDS:
            mn, ak = ALOAD_KINDS[op]
            out.append(Insn(pc, 1, mn, "ArrayLoad", ak))
        elif 0x36 <= op <= 0x3A:
            k = ("Int", "Long", "Float", "Double", "Ref")[op - 0x36]
            slot = c.u8()
            p_ch = "a" if k == "Ref" else k[0].lower()
            out.append(Insn(pc, 2, f"{p_ch}store", "Store", (k, slot)))
        elif 0x3B <= op <= 0x4E:
            grp = (op - 0x3B) // 4
            slot = (op - 0x3B) % 4
            k = ("Int", "Long", "Float", "Double", "Ref")[grp]
            p_ch = "a" if k == "Ref" else k[0].lower()
            out.append(Insn(pc, 1, f"{p_ch}store_{slot}", "Store", (k, slot)))
        elif op in ASTORE_KINDS:
            mn, ak = ASTORE_KINDS[op]
            out.append(Insn(pc, 1, mn, "ArrayStore", ak))
        elif op in (0x57, 0x58, 0x59):
            mn = {0x57: "pop", 0x58: "pop2", 0x59: "dup"}[op]
            out.append(Insn(pc, 1, mn, "Stack", mn))
        elif op in (0x60, 0x64):
            mn = "iadd" if op == 0x60 else "isub"
            out.append(Insn(pc, 1, mn, "IArith", "Add" if op == 0x60 else "Sub"))
        elif op in (0x68, 0x6C, 0x70, 0x74, 0x78, 0x7A, 0x7C, 0x7E, 0x80, 0x82):
            mn = {
                0x68: "imul", 0x6C: "idiv", 0x70: "irem", 0x74: "ineg",
                0x78: "ishl", 0x7A: "ishr", 0x7C: "iushr", 0x7E: "iand", 0x80: "ior", 0x82: "ixor",
            }[op]
            out.append(Insn(pc, 1, mn, "UnsupportedArith", mn))
        elif op == 0x84:
            slot = c.u8()
            delta = c.i8()
            out.append(Insn(pc, 3, "iinc", "IInc", (slot, delta)))
        elif 0x85 <= op <= 0x93:
            mn_map = {
                0x85: "i2l", 0x86: "i2f", 0x87: "i2d", 0x88: "l2i",
                0x89: "l2f", 0x8A: "l2d", 0x8B: "f2i", 0x8C: "f2l",
                0x8D: "f2d", 0x8E: "d2i", 0x8F: "d2l", 0x90: "d2f",
                0x91: "i2b", 0x92: "i2c", 0x93: "i2s",
            }
            out.append(Insn(pc, 1, mn_map[op], "Convert", mn_map[op]))
        elif op == 0x94:
            out.append(Insn(pc, 1, "lcmp", "LCmp"))
        elif 0x99 <= op <= 0x9E:
            cond = COND_MAP[op - 0x99]
            dest = target(pc, c.i16())
            out.append(Insn(pc, 3, f"if{cond.lower()}", "IfZero", (cond, dest)))
        elif 0x9F <= op <= 0xA4:
            cond = COND_MAP[op - 0x9F]
            dest = target(pc, c.i16())
            out.append(Insn(pc, 3, f"if_icmp{cond.lower()}", "IfICmp", (cond, dest)))
        elif op in (0xA5, 0xA6):
            dest = target(pc, c.i16())
            mn = "if_acmpeq" if op == 0xA5 else "if_acmpne"
            out.append(Insn(pc, 3, mn, "IfACmp", dest))
        elif op == 0xA7:
            dest = target(pc, c.i16())
            out.append(Insn(pc, 3, "goto", "Goto", dest))
        elif op in (0xAC, 0xAD, 0xAE, 0xAF, 0xB0, 0xB1):
            rmap = {
                0xAC: ("ireturn", "Int"),
                0xAD: ("lreturn", "Long"),
                0xAE: ("freturn", "Float"),
                0xAF: ("dreturn", "Double"),
                0xB0: ("areturn", "Ref"),
                0xB1: ("return", None),
            }
            mn, rk = rmap[op]
            out.append(Insn(pc, 1, mn, "Return", rk))
        elif op in (0xB2, 0xB3, 0xB4, 0xB5):
            idx = c.u16()
            sym = cls.member(idx)
            mn = {0xB2: "getstatic", 0xB3: "putstatic", 0xB4: "getfield", 0xB5: "putfield"}[op]
            out.append(Insn(pc, 3, mn, "FieldAccess", (mn, sym)))
        elif op in (0xB6, 0xB7, 0xB8):
            idx = c.u16()
            sym = cls.member(idx)
            mn = {0xB6: "invokevirtual", 0xB7: "invokespecial", 0xB8: "invokestatic"}[op]
            out.append(Insn(pc, 3, mn, "InvokeStatic" if op == 0xB8 else "InvokeOther", sym))
        elif op == 0xB9:
            idx = c.u16()
            _ = c.take(2)
            sym = cls.member(idx)
            out.append(Insn(pc, 5, "invokeinterface", "InvokeOther", sym))
        elif op == 0xBE:
            out.append(Insn(pc, 1, "arraylength", "ArrayLength"))
        elif op == 0xBF:
            out.append(Insn(pc, 1, "athrow", "AThrow"))
        elif op in (0xBB, 0xBD, 0xC0, 0xC1):
            idx = c.u16()
            cn = cls.cls_name(idx)
            mn = {0xBB: "new", 0xBD: "anewarray", 0xC0: "checkcast", 0xC1: "instanceof"}[op]
            out.append(Insn(pc, 3, mn, "TypeOp", (mn, cn)))
        elif op == 0xBC:
            at = c.u8()
            out.append(Insn(pc, 2, "newarray", "NewArray", at))
        else:
            raise ConsumerError(
                "unsupported_bytecode_fragment",
                f"unsupported JVM opcode {op:#04x} at pc {pc} in {cls.name}#{method.name}",
                location=f"{cls.name}#{method.name}@pc={pc}",
            )
    valid_pcs = {ins.pc for ins in out}
    for ins in out:
        if ins.kind in ("IfZero", "IfICmp") and ins.arg[1] not in valid_pcs:
            raise ConsumerError("invalid_classfile", f"branch target {ins.arg[1]} mid-instruction at pc {ins.pc}")
        if ins.kind == "Goto" and ins.arg not in valid_pcs:
            raise ConsumerError("invalid_classfile", f"goto target {ins.arg} mid-instruction at pc {ins.pc}")
    return out


# ---------------------------------------------------------------------------
# 3. Typed `QF_ABV` SMT-LIB AST, Parser, Typechecker, & Semantic Matcher
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SmtSort:
    kind: str  # "Bool", "BitVec", "Array"
    width: int = 0
    elem_width: int = 0

    def __str__(self) -> str:
        if self.kind == "Bool":
            return "Bool"
        if self.kind == "BitVec":
            return f"(_ BitVec {self.width})"
        return f"(Array (_ BitVec {self.width}) (_ BitVec {self.elem_width}))"


SORT_BOOL = SmtSort("Bool")
SORT_BV32 = SmtSort("BitVec", 32)


def sort_bv(w: int) -> SmtSort:
    return SmtSort("BitVec", w)


def sort_array(elem_w: int) -> SmtSort:
    return SmtSort("Array", 32, elem_w)


@dataclass(frozen=True)
class SmtExpr:
    op: str  # "bool", "bv", "var", "extract", or operator name
    sort: SmtSort
    args: tuple[Any, ...] = ()

    def pretty(self) -> str:
        if self.op == "bool":
            return "true" if self.args[0] else "false"
        if self.op == "bv":
            val, w = self.args
            return f"#x{val:0{w // 4}x}"
        if self.op == "var":
            return str(self.args[0])
        if self.op == "extract":
            hi, lo, child = self.args
            return f"((_ extract {hi} {lo}) {child.pretty()})"
        inner = " ".join(a.pretty() for a in self.args)
        return f"({self.op} {inner})"


def bv32(val: int) -> SmtExpr:
    return SmtExpr("bv", SORT_BV32, (val & 0xFFFFFFFF, 32))


def smt_var(name: str, sort: SmtSort) -> SmtExpr:
    return SmtExpr("var", sort, (name,))


def smt_app(op: str, sort: SmtSort, *args: SmtExpr) -> SmtExpr:
    return SmtExpr(op, sort, tuple(args))


def tokenize_smt2(text: str) -> list[tuple[str, int]]:
    tokens: list[tuple[str, int]] = []
    i = 0
    n = len(text)
    line = 1
    while i < n:
        ch = text[i]
        if ch == "\n":
            line += 1
            i += 1
        elif ch in (" ", "\t", "\r"):
            i += 1
        elif ch == ";":
            while i < n and text[i] != "\n":
                i += 1
        elif ch in ("(", ")"):
            tokens.append((ch, line))
            i += 1
        elif ch == "|":
            raise ConsumerError("unsupported_smt_fragment", f"quoted symbols are unsupported at line {line}")
        elif ch == '"':
            raise ConsumerError("unsupported_smt_fragment", f"string literals are unsupported at line {line}")
        else:
            start = i
            while i < n and text[i] not in (" ", "\t", "\r", "\n", "(", ")", ";"):
                i += 1
            tokens.append((text[start:i], line))
    return tokens


def parse_sexprs(text: str) -> list[Any]:
    tokens = tokenize_smt2(text)
    pos = 0

    def read_one() -> Any:
        nonlocal pos
        if pos >= len(tokens):
            raise ConsumerError("unsupported_smt_fragment", "unexpected EOF inside S-expression")
        tok, ln = tokens[pos]
        pos += 1
        if tok == ")":
            raise ConsumerError("unsupported_smt_fragment", f"unexpected ')' at line {ln}")
        if tok == "(":
            items = []
            while True:
                if pos >= len(tokens):
                    raise ConsumerError("unsupported_smt_fragment", f"unclosed '(' from line {ln}")
                if tokens[pos][0] == ")":
                    pos += 1
                    return items
                items.append(read_one())
        return tok

    out = []
    while pos < len(tokens):
        out.append(read_one())
    return out


def parse_smt_sort(raw: Any) -> SmtSort:
    if raw == "Bool":
        return SORT_BOOL
    if isinstance(raw, list) and len(raw) == 3 and raw[0] == "_" and raw[1] == "BitVec":
        try:
            w = int(raw[2])
        except ValueError as exc:
            raise ConsumerError("unsupported_smt_fragment", f"invalid BitVec width {raw[2]!r}") from exc
        if w not in (32, 64):
            raise ConsumerError("unsupported_smt_fragment", f"unsupported BitVec width {w}")
        return sort_bv(w)
    if isinstance(raw, list) and len(raw) == 3 and raw[0] == "Array":
        idx_s = parse_smt_sort(raw[1])
        el_s = parse_smt_sort(raw[2])
        if idx_s != SORT_BV32 or el_s.kind != "BitVec":
            raise ConsumerError("unsupported_smt_fragment", f"unsupported Array sort {raw!r}")
        return sort_array(el_s.width)
    raise ConsumerError("unsupported_smt_fragment", f"unrecognized SMT sort {raw!r}")


def parse_smt_expr(raw: Any, env: dict[str, SmtSort], *, vc_index: int) -> SmtExpr:
    if isinstance(raw, str):
        if raw == "true":
            return SmtExpr("bool", SORT_BOOL, (True,))
        if raw == "false":
            return SmtExpr("bool", SORT_BOOL, (False,))
        if raw.startswith("#x"):
            hex_digits = raw[2:]
            if len(hex_digits) not in (8, 16) or any(c not in "0123456789abcdefABCDEF" for c in hex_digits):
                raise ConsumerError(
                    "unsupported_smt_fragment",
                    f"unsupported hex bit-vector literal {raw!r}",
                    vc_index=vc_index,
                )
            w = len(hex_digits) * 4
            return SmtExpr("bv", sort_bv(w), (int(hex_digits, 16), w))
        if raw.startswith("#b"):
            raise ConsumerError(
                "unsupported_smt_fragment",
                f"binary bit-vector literal {raw!r} outside supported hex fragment",
                vc_index=vc_index,
            )
        if raw not in env:
            raise ConsumerError(
                "unsupported_smt_fragment",
                f"undeclared symbol {raw!r} in VC {vc_index}",
                vc_index=vc_index,
            )
        return smt_var(raw, env[raw])

    if not isinstance(raw, list) or not raw:
        raise ConsumerError("unsupported_smt_fragment", f"empty/invalid expression {raw!r}", vc_index=vc_index)

    head = raw[0]
    # Indexed extract operator: ((_ extract hi lo) arg)
    if isinstance(head, list):
        if len(head) == 4 and head[0] == "_" and head[1] == "extract" and len(raw) == 2:
            try:
                hi = int(head[2])
                lo = int(head[3])
            except ValueError as exc:
                raise ConsumerError("unsupported_smt_fragment", f"bad extract bounds {head!r}", vc_index=vc_index) from exc
            child = parse_smt_expr(raw[1], env, vc_index=vc_index)
            if child.sort.kind != "BitVec" or not (0 <= lo <= hi < child.sort.width):
                raise ConsumerError(
                    "unsupported_smt_fragment",
                    f"invalid extract [{hi}:{lo}] on sort {child.sort}",
                    vc_index=vc_index,
                )
            out_w = hi - lo + 1
            if out_w not in (32, 64):
                raise ConsumerError(
                    "unsupported_smt_fragment",
                    f"unsupported extract output width {out_w}",
                    vc_index=vc_index,
                )
            return SmtExpr("extract", sort_bv(out_w), (hi, lo, child))
        raise ConsumerError("unsupported_smt_fragment", f"unrecognized compound operator {head!r}", vc_index=vc_index)

    if not isinstance(head, str):
        raise ConsumerError("unsupported_smt_fragment", f"invalid operator {head!r}", vc_index=vc_index)

    if head in ("forall", "exists", "let", "!", "as"):
        raise ConsumerError(
            "unsupported_smt_fragment",
            f"unsupported binder/annotation {head!r} in QF_ABV consumer",
            vc_index=vc_index,
        )

    args = [parse_smt_expr(a, env, vc_index=vc_index) for a in raw[1:]]

    if head == "not":
        if len(args) != 1 or args[0].sort != SORT_BOOL:
            raise ConsumerError("unsupported_smt_fragment", "ill-typed 'not'", vc_index=vc_index)
        return smt_app("not", SORT_BOOL, args[0])
    if head in ("and", "or"):
        if len(args) < 2 or any(a.sort != SORT_BOOL for a in args):
            raise ConsumerError("unsupported_smt_fragment", f"ill-typed {head!r}", vc_index=vc_index)
        return smt_app(head, SORT_BOOL, *args)
    if head == "=>":
        if len(args) != 2 or args[0].sort != SORT_BOOL or args[1].sort != SORT_BOOL:
            raise ConsumerError("unsupported_smt_fragment", "ill-typed '=>'", vc_index=vc_index)
        return smt_app("=>", SORT_BOOL, *args)
    if head in ("=", "distinct"):
        if len(args) != 2 or args[0].sort != args[1].sort:
            raise ConsumerError(
                "unsupported_smt_fragment",
                f"sort/width mismatch in {head!r}: {[str(a.sort) for a in args]}",
                vc_index=vc_index,
            )
        return smt_app(head, SORT_BOOL, *args)
    if head == "ite":
        if len(args) != 3 or args[0].sort != SORT_BOOL or args[1].sort != args[2].sort:
            raise ConsumerError("unsupported_smt_fragment", "ill-typed 'ite'", vc_index=vc_index)
        return smt_app("ite", args[1].sort, *args)
    if head in ("bvsle", "bvslt", "bvsge", "bvsgt"):
        if len(args) != 2 or args[0].sort.kind != "BitVec" or args[0].sort != args[1].sort:
            raise ConsumerError(
                "unsupported_smt_fragment",
                f"ill-typed signed BV comparison {head!r}: {[str(a.sort) for a in args]}",
                vc_index=vc_index,
            )
        return smt_app(head, SORT_BOOL, *args)
    if head in ("bvadd", "bvsub"):
        if len(args) != 2 or args[0].sort.kind != "BitVec" or args[0].sort != args[1].sort:
            raise ConsumerError("unsupported_smt_fragment", f"ill-typed {head!r}", vc_index=vc_index)
        return smt_app(head, args[0].sort, *args)
    if head == "select":
        if len(args) != 2 or args[0].sort.kind != "Array" or args[1].sort != SORT_BV32:
            raise ConsumerError("unsupported_smt_fragment", "ill-typed 'select'", vc_index=vc_index)
        return smt_app("select", sort_bv(args[0].sort.elem_width), *args)
    if head == "store":
        if (
            len(args) != 3
            or args[0].sort.kind != "Array"
            or args[1].sort != SORT_BV32
            or args[2].sort != sort_bv(args[0].sort.elem_width)
        ):
            raise ConsumerError("unsupported_smt_fragment", "ill-typed 'store'", vc_index=vc_index)
        return smt_app("store", args[0].sort, *args)

    raise ConsumerError(
        "unsupported_smt_fragment",
        f"unrecognized SMT-LIB operator {head!r} in VC {vc_index}",
        vc_index=vc_index,
    )


@dataclass
class ParsedSmtScript:
    logic: str
    declarations: dict[str, SmtSort]
    queries: list[SmtExpr]


def parse_smt2_script(text: str, *, expected_cell_bits: int) -> ParsedSmtScript:
    forms = parse_sexprs(text)
    if not forms:
        raise ConsumerError("unsupported_smt_fragment", "empty SMT-LIB script")
    if forms[0] != ["set-logic", "QF_ABV"]:
        raise ConsumerError(
            "unsupported_smt_fragment",
            f"expected (set-logic QF_ABV) as first command, got {forms[0]!r}",
        )
    env: dict[str, SmtSort] = {}
    queries: list[SmtExpr] = []
    idx = 1
    in_queries = False
    while idx < len(forms):
        cmd = forms[idx]
        if not isinstance(cmd, list) or not cmd or not isinstance(cmd[0], str):
            raise ConsumerError("unsupported_smt_fragment", f"malformed SMT command {cmd!r}")
        op = cmd[0]
        if op == "declare-const":
            if in_queries:
                raise ConsumerError("unsupported_smt_fragment", "declare-const after query blocks started")
            if len(cmd) != 3 or not isinstance(cmd[1], str):
                raise ConsumerError("unsupported_smt_fragment", f"malformed declare-const {cmd!r}")
            sym = cmd[1]
            if sym in env:
                raise ConsumerError("unsupported_smt_fragment", f"duplicate declaration of {sym!r}")
            env[sym] = parse_smt_sort(cmd[2])
            idx += 1
        elif op == "push":
            in_queries = True
            if (
                cmd != ["push", "1"]
                or idx + 3 >= len(forms)
                or not isinstance(forms[idx + 1], list)
                or len(forms[idx + 1]) != 2
                or forms[idx + 1][0] != "assert"
                or forms[idx + 2] != ["check-sat"]
                or forms[idx + 3] != ["pop", "1"]
            ):
                raise ConsumerError(
                    "unsupported_smt_fragment",
                    f"expected isolated (push 1) (assert <phi>) (check-sat) (pop 1) block at VC {len(queries)}",
                    vc_index=len(queries),
                )
            vc_idx = len(queries)
            phi = parse_smt_expr(forms[idx + 1][1], env, vc_index=vc_idx)
            if phi.sort != SORT_BOOL:
                raise ConsumerError("unsupported_smt_fragment", f"non-Boolean assert in VC {vc_idx}", vc_index=vc_idx)
            queries.append(phi)
            idx += 4
        else:
            raise ConsumerError(
                "unsupported_smt_fragment",
                f"disallowed or unrecognized top-level SMT command {op!r} (no global assertions/options permitted)",
            )

    # Verify required symbol widths against descriptor-derived cell width!
    required_sorts = {
        "length": SORT_BV32,
        "cursor": SORT_BV32,
        "k": SORT_BV32,
        "target": sort_bv(expected_cell_bits),
        "initial": sort_array(expected_cell_bits),
        "heap": sort_array(expected_cell_bits),
    }
    for sym, want_sort in required_sorts.items():
        got_sort = env.get(sym)
        if got_sort is None:
            raise ConsumerError("unsupported_smt_fragment", f"missing required declaration {sym!r}")
        if got_sort != want_sort:
            raise ConsumerError(
                "width_mismatch",
                f"declaration {sym!r} has sort {got_sort}, expected {want_sort} for {expected_cell_bits}-bit descriptor",
            )
    return ParsedSmtScript(logic="QF_ABV", declarations=env, queries=queries)


# ---------------------------------------------------------------------------
# 4. Canonical Semantic Formula Normalization & Meaning Checkers
# ---------------------------------------------------------------------------


def flatten_and(e: SmtExpr) -> list[SmtExpr]:
    if e.op == "and":
        out: list[SmtExpr] = []
        for a in e.args:
            out.extend(flatten_and(a))
        return out
    return [e]


def canonicalize_atom(e: SmtExpr) -> SmtExpr:
    """Normalize harmless Boolean/relational duals (`bvsge` -> `bvsle`, `not (= a b)` -> `distinct`,
    `not (not p)` -> `p`, symmetric `=`/`distinct` argument order) without collapsing distinct
    variables or tautologies like `(= initial initial)` vs `(= heap initial)`."""
    while e.op == "not" and e.args[0].op == "not":
        e = e.args[0].args[0]

    if e.op == "not":
        inner = e.args[0]
        if inner.op == "=":
            return canonicalize_atom(smt_app("distinct", SORT_BOOL, *inner.args))
        if inner.op == "distinct":
            return canonicalize_atom(smt_app("=", SORT_BOOL, *inner.args))
        return smt_app("not", SORT_BOOL, canonicalize_atom(inner))

    if e.op == "bvsge":
        return smt_app("bvsle", SORT_BOOL, canonicalize_atom(e.args[1]), canonicalize_atom(e.args[0]))
    if e.op == "bvsgt":
        return smt_app("bvslt", SORT_BOOL, canonicalize_atom(e.args[1]), canonicalize_atom(e.args[0]))
    if e.op in ("bvsle", "bvslt", "bvadd", "bvsub", "select", "store", "=>"):
        return smt_app(e.op, e.sort, *(canonicalize_atom(a) for a in e.args))
    if e.op == "ite":
        return smt_app("ite", e.sort, *(canonicalize_atom(a) for a in e.args))
    if e.op == "extract":
        return SmtExpr("extract", e.sort, (e.args[0], e.args[1], canonicalize_atom(e.args[2])))
    if e.op in ("=", "distinct"):
        a0 = canonicalize_atom(e.args[0])
        a1 = canonicalize_atom(e.args[1])
        ordered = tuple(sorted((a0, a1), key=lambda x: x.pretty()))
        return smt_app(e.op, SORT_BOOL, *ordered)
    if e.op == "and":
        flat = [canonicalize_atom(x) for x in flatten_and(e)]
        uniq = list(dict.fromkeys(flat))
        return uniq[0] if len(uniq) == 1 else smt_app("and", SORT_BOOL, *uniq)
    if e.op == "or":
        parts = [canonicalize_atom(a) for a in e.args]
        return smt_app("or", SORT_BOOL, *parts)
    return e


def conj_set(e: SmtExpr) -> frozenset[SmtExpr]:
    return frozenset(canonicalize_atom(x) for x in flatten_and(e))


def contains_extract(e: SmtExpr) -> bool:
    if e.op == "extract":
        return True
    return any(isinstance(a, SmtExpr) and contains_extract(a) for a in e.args)


def free_vars(e: SmtExpr) -> set[str]:
    if e.op == "var":
        return {str(e.args[0])}
    out: set[str] = set()
    for a in e.args:
        if isinstance(a, SmtExpr):
            out |= free_vars(a)
    return out


def is_between_32(e: SmtExpr, lo: SmtExpr, mid: SmtExpr, hi: SmtExpr) -> bool:
    cs = conj_set(e)
    want = frozenset(
        {
            canonicalize_atom(smt_app("bvsle", SORT_BOOL, lo, mid)),
            canonicalize_atom(smt_app("bvslt", SORT_BOOL, mid, hi)),
        }
    )
    return cs == want


def is_prefix_absence_atom(
    e: SmtExpr, *, array_var: str, upper_bound: SmtExpr, cell_bits: int
) -> bool:
    c = canonicalize_atom(e)
    if c.op != "=>":
        return False
    guard, body = c.args
    k_var = smt_var("k", SORT_BV32)
    arr = smt_var(array_var, sort_array(cell_bits))
    tgt = smt_var("target", sort_bv(cell_bits))
    if not is_between_32(guard, bv32(BV32_ZERO), k_var, upper_bound):
        return False
    want_body = canonicalize_atom(smt_app("distinct", SORT_BOOL, smt_app("select", sort_bv(cell_bits), arr, k_var), tgt))
    return body == want_body


def recognize_cell_target_guard(
    e: SmtExpr, *, array_var: str, index_expr: SmtExpr, cell_bits: int
) -> str | None:
    """Return `'eq'` if `e` semantically asserts `select(array_var, index_expr) == target` at full
    `cell_bits` width, `'neq'` if it asserts full-width disequality, or `None` otherwise."""
    if contains_extract(e):
        return None
    c = canonicalize_atom(e)
    arr = smt_var(array_var, sort_array(cell_bits))
    sel = canonicalize_atom(smt_app("select", sort_bv(cell_bits), arr, index_expr))
    tgt = smt_var("target", sort_bv(cell_bits))

    if c == canonicalize_atom(smt_app("=", SORT_BOOL, sel, tgt)):
        return "eq"
    if c == canonicalize_atom(smt_app("distinct", SORT_BOOL, sel, tgt)):
        return "neq"

    # 64-bit `lcmp` trichotomy: (ite (= sel target) #x00000000 (ite (bvslt sel target) #xffffffff #x00000001))
    if cell_bits == 64 and c.op in ("=", "distinct"):
        z = bv32(BV32_ZERO)
        lcmp_expr = canonicalize_atom(
            smt_app(
                "ite",
                SORT_BV32,
                smt_app("=", SORT_BOOL, sel, tgt),
                z,
                smt_app(
                    "ite",
                    SORT_BV32,
                    smt_app("bvslt", SORT_BOOL, sel, tgt),
                    bv32(BV32_NEG_ONE),
                    bv32(BV32_ONE),
                ),
            )
        )
        if c == canonicalize_atom(smt_app("=", SORT_BOOL, lcmp_expr, z)):
            return "eq"
        if c == canonicalize_atom(smt_app("distinct", SORT_BOOL, lcmp_expr, z)):
            return "neq"
    return None


def expected_invariant_conjuncts(
    index_expr: SmtExpr, heap_var: str, cell_bits: int
) -> frozenset[SmtExpr]:
    length_v = smt_var("length", SORT_BV32)
    heap_e = smt_var(heap_var, sort_array(cell_bits))
    init_e = smt_var("initial", sort_array(cell_bits))
    k_v = smt_var("k", SORT_BV32)
    tgt_v = smt_var("target", sort_bv(cell_bits))
    prefix = smt_app(
        "=>",
        SORT_BOOL,
        smt_app(
            "and",
            SORT_BOOL,
            smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), k_v),
            smt_app("bvslt", SORT_BOOL, k_v, index_expr),
        ),
        smt_app("distinct", SORT_BOOL, smt_app("select", sort_bv(cell_bits), heap_e, k_v), tgt_v),
    )
    return frozenset(
        {
            canonicalize_atom(smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), index_expr)),
            canonicalize_atom(smt_app("bvsle", SORT_BOOL, index_expr, length_v)),
            canonicalize_atom(smt_app("=", SORT_BOOL, heap_e, init_e)),
            canonicalize_atom(prefix),
        }
    )


# ---------------------------------------------------------------------------
# 5. Independent Bytecode Recovery & Obligation Inventory Builder
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExpectedObligation:
    role: str
    bytecode_location: str
    expected_answer: str  # "sat" or "unsat"
    description: str


def qualify_initializer(cls: ClassInfo) -> str:
    clinit = cls.find_method("<clinit>", "()V")
    if clinit is None:
        return "absent"
    # Match trusted-kernel / induction platform `$assertionsDisabled` exception on `java/util/Arrays` only.
    if cls.name == "java/util/Arrays" and cls.super_class == "java/lang/Object" and not cls.interfaces:
        insns = decode_bytecode(cls, clinit)
        if [x.mnemonic for x in insns] == [
            "ldc", "invokevirtual", "ifne", "iconst_1", "goto", "iconst_0", "putstatic", "return"
        ]:
            return "assertion switch only"
    raise ConsumerError(
        "unqualified_initializer",
        f"class {cls.name} defines an unqualified <clinit>()V static initializer",
        location=f"{cls.name}#<clinit>()V",
    )


def recover_first_index_cfg_and_inventory(
    cls: ClassInfo,
    request: ExternalRequest,
) -> dict[str, Any]:
    """Independently recover forwarding helper, 32-bit cursor, CFG paths, array reads, exits,
    exceptional-edge accounting, and expected bytecode-keyed obligation inventory."""
    if cls.name != request.class_name or cls.sha256 != request.class_sha256:
        raise ConsumerError(
            "request_binding_mismatch",
            f"class file ({cls.name}, sha256={cls.sha256}) does not match request "
            f"({request.class_name}, sha256={request.class_sha256})",
        )
    if cls.access & ACC_INTERFACE:
        raise ConsumerError("unsupported_bytecode_fragment", f"{cls.name} is an interface")
    if cls.super_class != "java/lang/Object" or cls.interfaces:
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"{cls.name} has non-Object hierarchy (super={cls.super_class}, interfaces={cls.interfaces})",
        )
    init_status = qualify_initializer(cls)

    desc = request.entry_descriptor
    if desc == "([II)I":
        cell_bits = 32
        elem_kind = "Int"
        expected_helper_desc = "([IIII)I"
    elif desc == "([JJ)I":
        cell_bits = 64
        elem_kind = "Long"
        expected_helper_desc = "([JJII)I"
    else:
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"first-index specification requires ([II)I or ([JJ)I entry descriptor, got {desc!r}",
        )

    entry_m = cls.find_method(request.entry_name, desc)
    if entry_m is None:
        raise ConsumerError(
            "request_binding_mismatch",
            f"entry method {request.entry_name}{desc} is absent in {cls.name}",
        )
    if not entry_m.is_static or entry_m.is_synchronized or entry_m.code is None or entry_m.code.exception_count != 0:
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"entry {request.entry_name}{desc} must be an unsynchronized static method without exception handlers",
            location=f"{cls.name}#{request.entry_name}{desc}",
        )

    entry_insns = decode_bytecode(cls, entry_m)
    exceptional_edges: list[dict[str, Any]] = []

    # Symbolically execute entry wrapper to recover forwarding helper & exact argument order!
    e_locals: dict[int, tuple[str, Any]] = {
        0: ("RefArray", "@array"),
        1: (elem_kind, "target"),
    }
    if cell_bits == 64:
        e_locals[2] = ("LongHighHalf", "<target_hi>")
    e_stack: list[tuple[str, Any]] = []
    helper_ref: MemberRef | None = None
    entry_call_pc: int | None = None
    entry_return_pc: int | None = None

    for idx, ins in enumerate(entry_insns):
        loc = f"{cls.name}#{entry_m.name}{desc}@pc={ins.pc}"
        if ins.kind == "Load":
            k, slot = ins.arg
            if slot not in e_locals or e_locals[slot][0] == "LongHighHalf":
                raise ConsumerError("unsupported_bytecode_fragment", f"invalid entry load slot {slot}", location=loc)
            sk, sv = e_locals[slot]
            expected_load_k = "Ref" if sk == "RefArray" else sk
            if k != expected_load_k:
                raise ConsumerError("unsupported_bytecode_fragment", f"entry load type mismatch at {loc}", location=loc)
            e_stack.append((sk, sv))
        elif ins.kind == "IConst":
            e_stack.append(("Int", int(ins.arg)))
        elif ins.kind == "ArrayLength":
            if not e_stack or e_stack[-1] != ("RefArray", "@array"):
                raise ConsumerError("unsupported_bytecode_fragment", "entry arraylength not on @array", location=loc)
            e_stack.pop()
            e_stack.append(("Int", "length"))
            exceptional_edges.append(
                {
                    "method": f"{cls.name}#{entry_m.name}{desc}",
                    "pc": ins.pc,
                    "instruction": "arraylength",
                    "exception": "java/lang/NullPointerException",
                    "disposition": "impossible under admitted request premise (non-null allocated @array in slot 0)",
                }
            )
        elif ins.kind == "InvokeStatic" and helper_ref is None:
            sym: MemberRef = ins.arg
            if sym.owner != cls.name or sym.descriptor != expected_helper_desc:
                raise ConsumerError(
                    "unsupported_bytecode_fragment",
                    f"entry calls unexpected helper {sym.owner}#{sym.name}{sym.descriptor} (expected {cls.name}#*{expected_helper_desc})",
                    location=loc,
                )
            if len(e_stack) != 4:
                raise ConsumerError("unsupported_bytecode_fragment", f"unexpected stack depth {len(e_stack)} at helper call", location=loc)
            if (
                e_stack[0] != ("RefArray", "@array")
                or e_stack[1] != (elem_kind, "target")
                or e_stack[2] != ("Int", 0)
                or e_stack[3] != ("Int", "length")
            ):
                raise ConsumerError(
                    "unsupported_bytecode_fragment",
                    f"entry forwards wrong arguments {e_stack!r}; expected (@array, target, 0, length)",
                    location=loc,
                )
            e_stack = [("Int", "helper_result")]
            helper_ref = sym
            entry_call_pc = ins.pc
            exceptional_edges.append(
                {
                    "method": f"{cls.name}#{entry_m.name}{desc}",
                    "pc": ins.pc,
                    "instruction": f"invokestatic {sym.owner}#{sym.name}{sym.descriptor}",
                    "exception": "java/lang/LinkageError | java/lang/ExceptionInInitializerError",
                    "disposition": f"impossible under admitted initialized-verified-jvm-v1 environment (<clinit> {init_status})",
                }
            )
        elif ins.kind == "Return" and ins.arg == "Int" and helper_ref is not None and idx == len(entry_insns) - 1:
            if e_stack != [("Int", "helper_result")]:
                raise ConsumerError("unsupported_bytecode_fragment", "entry does not return helper result", location=loc)
            entry_return_pc = ins.pc
        else:
            raise ConsumerError(
                "unsupported_bytecode_fragment",
                f"unsupported instruction {ins.mnemonic!r} in entry wrapper at pc {ins.pc}",
                location=loc,
            )

    if helper_ref is None or entry_return_pc is None:
        raise ConsumerError("unsupported_bytecode_fragment", "entry wrapper did not call helper and ireturn")
    if request.companion is not None and (helper_ref.name, helper_ref.descriptor) != request.companion:
        raise ConsumerError(
            "request_binding_mismatch",
            f"recovered helper {helper_ref.name}{helper_ref.descriptor} != requested companion {request.companion}",
        )

    # Analyze recovered forwarding helper
    helper_m = cls.find_method(helper_ref.name, helper_ref.descriptor)
    if helper_m is None:
        raise ConsumerError("request_binding_mismatch", f"helper {helper_ref.name}{helper_ref.descriptor} absent")
    if not helper_m.is_static or helper_m.is_synchronized or helper_m.code is None or helper_m.code.exception_count != 0:
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"helper {helper_ref.name}{helper_ref.descriptor} must be unsynchronized static without exception handlers",
            location=f"{cls.name}#{helper_ref.name}{helper_ref.descriptor}",
        )

    h_insns = decode_bytecode(cls, helper_m)
    h_prefix = f"{cls.name}#{helper_m.name}{helper_m.descriptor}"

    # Check for any heap-mutating instructions in helper!
    for ins in h_insns:
        if ins.kind in ("ArrayStore", "FieldAccess", "NewArray") or (
            ins.kind == "TypeOp" and ins.arg[0] in ("new", "anewarray")
        ):
            raise ConsumerError(
                "heap_mutation_in_helper",
                f"helper {h_prefix} contains heap-mutating/allocating instruction {ins.mnemonic!r} at pc {ins.pc}, "
                "violating least-index-frame-total-v1 unchanged-heap specification",
                location=f"{h_prefix}@pc={ins.pc}",
            )

    back_gotos = [ins for ins in h_insns if ins.kind == "Goto" and int(ins.arg) <= ins.pc]
    iincs = [ins for ins in h_insns if ins.kind == "IInc"]
    if len(back_gotos) != 1 or len(iincs) != 1:
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"expected exactly 1 backward goto and 1 iinc cursor in {h_prefix}, "
            f"found {len(back_gotos)} back-gotos and {len(iincs)} iincs",
            location=h_prefix,
        )
    head_pc = int(back_gotos[0].arg)
    back_pc = back_gotos[0].pc
    cursor_slot, cursor_delta = iincs[0].arg
    iinc_pc = iincs[0].pc
    if cursor_delta != 1:
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"expected unit positive 32-bit cursor increment (iinc {cursor_slot}, 1), got delta={cursor_delta}",
            location=f"{h_prefix}@pc={iinc_pc}",
        )

    from_slot = 3 if cell_bits == 64 else 2
    to_slot = 4 if cell_bits == 64 else 3
    reserved_param_slots = {0, 1, from_slot, to_slot} | ({2} if cell_bits == 64 else set())
    if cursor_slot in reserved_param_slots:
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"32-bit cursor slot {cursor_slot} aliases a helper parameter slot in {sorted(reserved_param_slots)}",
            location=f"{h_prefix}@pc={head_pc}",
        )

    pc_to_idx = {ins.pc: i for i, ins in enumerate(h_insns)}
    head_ins = h_insns[pc_to_idx[head_pc]]
    if head_ins.kind != "Load" or head_ins.arg != ("Int", cursor_slot):
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"loop head at pc {head_pc} does not load 32-bit int cursor slot {cursor_slot}",
            location=f"{h_prefix}@pc={head_pc}",
        )

    # Symbolic CFG walk for helper
    def cond_expr(cond_name: str, lhs: SmtExpr, rhs: SmtExpr) -> SmtExpr:
        op = {
            "Eq": "=",
            "Ne": "distinct",
            "Lt": "bvslt",
            "Le": "bvsle",
            "Gt": "bvsgt",
            "Ge": "bvsge",
        }[cond_name]
        return smt_app(op, SORT_BOOL, lhs, rhs)

    def walk_cfg(
        start_pc: int,
        init_locals: dict[int, Any],
        init_stack: list[Any],
        init_path: list[SmtExpr],
        *,
        stop_pc: int,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        exits: list[dict[str, Any]] = []
        array_reads: list[dict[str, Any]] = []

        def dfs(pc: int, loc: dict[int, Any], stk: list[Any], path: list[SmtExpr], seen: set[int], trace_pcs: list[int]) -> None:
            if pc == stop_pc:
                exits.append({"kind": "head", "pc": pc, "locals": dict(loc), "stack": list(stk), "path": list(path), "tracePcs": list(trace_pcs)})
                return
            if pc in seen or pc not in pc_to_idx:
                raise ConsumerError(
                    "unsupported_bytecode_fragment",
                    f"unrepresented cycle or invalid branch at pc {pc} in {h_prefix}",
                    location=f"{h_prefix}@pc={pc}",
                )
            seen2 = seen | {pc}
            trace2 = [*trace_pcs, pc]
            idx = pc_to_idx[pc]
            ins = h_insns[idx]
            next_pc = h_insns[idx + 1].pc if idx + 1 < len(h_insns) else -1
            here = f"{h_prefix}@pc={pc}"

            if ins.kind == "Load":
                k, sl = ins.arg
                if sl not in loc or loc[sl] == "<long_hi>":
                    raise ConsumerError("unsupported_bytecode_fragment", f"unbound local {sl} at {here}", location=here)
                val = loc[sl]
                if k == "Ref" and val != "@array":
                    raise ConsumerError("unsupported_bytecode_fragment", f"non-@array Ref load at {here}", location=here)
                if k == "Long" and (not isinstance(val, SmtExpr) or val.sort != sort_bv(64)):
                    raise ConsumerError("unsupported_bytecode_fragment", f"non-64-bit lload at {here}", location=here)
                if k == "Int" and (not isinstance(val, SmtExpr) or val.sort != SORT_BV32):
                    raise ConsumerError("unsupported_bytecode_fragment", f"non-32-bit iload at {here}", location=here)
                dfs(next_pc, loc, [*stk, val], path, seen2, trace2)
            elif ins.kind == "Store":
                k, sl = ins.arg
                if not stk:
                    raise ConsumerError("unsupported_bytecode_fragment", f"stack underflow at {here}", location=here)
                val = stk[-1]
                if k != "Int" or not isinstance(val, SmtExpr) or val.sort != SORT_BV32:
                    raise ConsumerError("unsupported_bytecode_fragment", f"unsupported local store {ins.mnemonic} at {here}", location=here)
                loc2 = dict(loc)
                loc2[sl] = val
                dfs(next_pc, loc2, stk[:-1], path, seen2, trace2)
            elif ins.kind == "IConst":
                dfs(next_pc, loc, [*stk, bv32(int(ins.arg))], path, seen2, trace2)
            elif ins.kind == "IArith":
                if len(stk) < 2:
                    raise ConsumerError("unsupported_bytecode_fragment", f"stack underflow at {here}", location=here)
                l_v, r_v = stk[-2], stk[-1]
                op_s = "bvadd" if ins.arg == "Add" else "bvsub"
                dfs(next_pc, loc, [*stk[:-2], smt_app(op_s, SORT_BV32, l_v, r_v)], path, seen2, trace2)
            elif ins.kind == "IInc":
                sl, dl = ins.arg
                cur_v = loc.get(sl)
                if not isinstance(cur_v, SmtExpr) or cur_v.sort != SORT_BV32:
                    raise ConsumerError("unsupported_bytecode_fragment", f"iinc on non-int slot {sl} at {here}", location=here)
                loc2 = dict(loc)
                loc2[sl] = smt_app("bvadd", SORT_BV32, cur_v, bv32(int(dl)))
                dfs(next_pc, loc2, stk, path, seen2, trace2)
            elif ins.kind == "ArrayLoad":
                ak = ins.arg
                want_ak = "Long" if cell_bits == 64 else "Int"
                if ak != want_ak:
                    raise ConsumerError(
                        "width_mismatch",
                        f"array load {ins.mnemonic} at {here} disagrees with {cell_bits}-bit descriptor",
                        location=here,
                    )
                if len(stk) < 2 or stk[-2] != "@array" or not isinstance(stk[-1], SmtExpr) or stk[-1].sort != SORT_BV32:
                    raise ConsumerError("unsupported_bytecode_fragment", f"malformed array load stack at {here}", location=here)
                idx_e: SmtExpr = stk[-1]
                array_reads.append({"pc": pc, "mnemonic": ins.mnemonic, "indexExpr": idx_e, "path": list(path)})
                sel_e = smt_app("select", sort_bv(cell_bits), smt_var("heap", sort_array(cell_bits)), idx_e)
                dfs(next_pc, loc, [*stk[:-2], sel_e], path, seen2, trace2)
            elif ins.kind == "LCmp":
                if cell_bits != 64:
                    raise ConsumerError("width_mismatch", f"unexpected lcmp in 32-bit helper at {here}", location=here)
                if len(stk) < 2 or stk[-2].sort != sort_bv(64) or stk[-1].sort != sort_bv(64):
                    raise ConsumerError("width_mismatch", f"lcmp operands not 64-bit at {here}", location=here)
                l_v, r_v = stk[-2], stk[-1]
                tri = smt_app(
                    "ite",
                    SORT_BV32,
                    smt_app("=", SORT_BOOL, l_v, r_v),
                    bv32(BV32_ZERO),
                    smt_app("ite", SORT_BOOL if False else SORT_BV32, smt_app("bvslt", SORT_BOOL, l_v, r_v), bv32(BV32_NEG_ONE), bv32(BV32_ONE)),
                )
                dfs(next_pc, loc, [*stk[:-2], tri], path, seen2, trace2)
            elif ins.kind in ("IfZero", "IfICmp"):
                cond_name, dest = ins.arg
                if ins.kind == "IfZero":
                    if len(stk) < 1 or not isinstance(stk[-1], SmtExpr) or stk[-1].sort != SORT_BV32:
                        raise ConsumerError("unsupported_bytecode_fragment", f"bad if* operand at {here}", location=here)
                    lhs, rhs = stk[-1], bv32(BV32_ZERO)
                    rem = stk[:-1]
                else:
                    if len(stk) < 2 or stk[-2].sort != SORT_BV32 or stk[-1].sort != SORT_BV32:
                        raise ConsumerError("unsupported_bytecode_fragment", f"bad if_icmp* operands at {here}", location=here)
                    lhs, rhs = stk[-2], stk[-1]
                    rem = stk[:-2]
                g = cond_expr(cond_name, lhs, rhs)
                dfs(dest, loc, rem, [*path, g], seen2, trace2)
                dfs(next_pc, loc, rem, [*path, smt_app("not", SORT_BOOL, g)], seen2, trace2)
            elif ins.kind == "Goto":
                dfs(int(ins.arg), loc, stk, path, seen2, trace2)
            elif ins.kind == "Return":
                if ins.arg != "Int" or len(stk) != 1 or not isinstance(stk[0], SmtExpr) or stk[0].sort != SORT_BV32:
                    raise ConsumerError("unsupported_bytecode_fragment", f"unexpected return at {here}", location=here)
                exits.append({"kind": "ireturn", "pc": pc, "returnExpr": stk[0], "locals": dict(loc), "path": list(path), "tracePcs": list(trace_pcs)})
            else:
                raise ConsumerError(
                    "unsupported_bytecode_fragment",
                    f"unsupported reachable instruction {ins.mnemonic!r} at {here}",
                    location=here,
                )

        dfs(start_pc, init_locals, init_stack, init_path, set(), [])
        return exits, array_reads

    domain_atom = smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), smt_var("length", SORT_BV32))
    init_locals: dict[int, Any] = {
        0: "@array",
        1: smt_var("target", sort_bv(cell_bits)),
        from_slot: bv32(BV32_ZERO),
        to_slot: smt_var("length", SORT_BV32),
    }
    if cell_bits == 64:
        init_locals[2] = "<long_hi>"

    entry_paths, entry_reads = walk_cfg(0, init_locals, [], [domain_atom], stop_pc=head_pc)
    if not entry_paths or entry_reads or any(p["kind"] != "head" or p["stack"] for p in entry_paths):
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"helper entry does not cleanly reach loop head at pc {head_pc}",
            location=f"{h_prefix}@pc=0->pc={head_pc}",
        )
    if len(entry_paths) != 1 or entry_paths[0]["locals"].get(cursor_slot) != bv32(BV32_ZERO):
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"helper entry does not initialize cursor slot {cursor_slot} to 0 before head pc {head_pc}",
            location=f"{h_prefix}@pc=0->pc={head_pc}",
        )

    # Body paths from `after(head_pc)`
    after_head_pc = h_insns[pc_to_idx[head_pc] + 1].pc
    cursor_v = smt_var("cursor", SORT_BV32)
    length_v = smt_var("length", SORT_BV32)
    inv_conj = expected_invariant_conjuncts(cursor_v, "heap", cell_bits)
    inv_expr = smt_app(
        "and",
        SORT_BOOL,
        smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), cursor_v),
        smt_app("bvsle", SORT_BOOL, cursor_v, length_v),
        smt_app("=", SORT_BOOL, smt_var("heap", sort_array(cell_bits)), smt_var("initial", sort_array(cell_bits))),
        smt_app(
            "=>",
            SORT_BOOL,
            smt_app("and", SORT_BOOL, smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), smt_var("k", SORT_BV32)), smt_app("bvslt", SORT_BOOL, smt_var("k", SORT_BV32), cursor_v)),
            smt_app("distinct", SORT_BOOL, smt_app("select", sort_bv(cell_bits), smt_var("heap", sort_array(cell_bits)), smt_var("k", SORT_BV32)), smt_var("target", sort_bv(cell_bits))),
        ),
    )
    body_locals = dict(entry_paths[0]["locals"])
    body_locals[cursor_slot] = cursor_v
    body_exits, body_reads = walk_cfg(
        after_head_pc, body_locals, [cursor_v], [domain_atom, inv_expr], stop_pc=head_pc
    )

    if len(body_reads) != 1 or body_reads[0]["indexExpr"] != cursor_v:
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"expected 1 array load at cursor in loop body, got {len(body_reads)}",
            location=h_prefix,
        )
    read_info = body_reads[0]
    read_pc = int(read_info["pc"])
    exceptional_edges.append(
        {
            "method": h_prefix,
            "pc": read_pc,
            "instruction": read_info["mnemonic"],
            "exception": "java/lang/NullPointerException",
            "disposition": "impossible under admitted non-null @array premise (slot 0 unchanged across loop)",
        }
    )
    exceptional_edges.append(
        {
            "method": h_prefix,
            "pc": read_pc,
            "instruction": read_info["mnemonic"],
            "exception": "java/lang/ArrayIndexOutOfBoundsException",
            "disposition": (
                f"queried in refutation polarity by safety:array_bounds@pc={read_pc} "
                "(asks whether an out-of-bounds read is possible; no solver answer certified offline; "
                "independently safe under 0 <=s cursor from the loop invariant and cursor <s length from the not-if_icmpge branch)"
            ),
        }
    )
    exceptional_edges.append(
        {
            "method": h_prefix,
            "pc": iinc_pc,
            "instruction": f"iinc {cursor_slot}, 1",
            "exception": "java/lang/ArithmeticException",
            "disposition": "impossible (JVMS iinc never throws; signed 32-bit wraparound is prevented by cursor <s length <=s 0x7fffffff and variant obligation)",
        }
    )

    back_exits = [e for e in body_exits if e["kind"] == "head"]
    miss_exits = [e for e in body_exits if e["kind"] == "ireturn" and e["returnExpr"] == bv32(BV32_NEG_ONE)]
    hit_exits = [e for e in body_exits if e["kind"] == "ireturn" and e["returnExpr"] == cursor_v]
    if len(back_exits) != 1 or len(miss_exits) != 1 or len(hit_exits) != 1 or len(body_exits) != 3:
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"expected 1 back-edge, 1 miss exit (-1), and 1 hit exit (cursor) in {h_prefix}; "
            f"found back={len(back_exits)}, miss={len(miss_exits)}, hit={len(hit_exits)}, total={len(body_exits)}",
            location=h_prefix,
        )

    miss_pc = int(miss_exits[0]["pc"])
    hit_pc = int(hit_exits[0]["pc"])

    # Verify non-cursor locals unchanged across back edge and cursor updated to `bvadd cursor 1`
    next_cursor_expected = smt_app("bvadd", SORT_BV32, cursor_v, bv32(BV32_ONE))
    if back_exits[0]["locals"].get(cursor_slot) != next_cursor_expected or back_exits[0]["stack"]:
        raise ConsumerError(
            "unsupported_bytecode_fragment",
            f"unexpected cursor update or non-empty stack across back edge {back_pc}->{head_pc}",
            location=f"{h_prefix}@pc={back_pc}->pc={head_pc}",
        )
    for k_sl, v_sl in body_locals.items():
        if k_sl != cursor_slot and back_exits[0]["locals"].get(k_sl) != v_sl:
            raise ConsumerError(
                "unsupported_bytecode_fragment",
                f"untracked local slot {k_sl} modified across back edge {back_pc}->{head_pc}",
                location=f"{h_prefix}@pc={back_pc}->pc={head_pc}",
            )

    expected_inventory: list[ExpectedObligation] = [
        ExpectedObligation(
            role="domain:nonempty",
            bytecode_location=f"{cls.name}#{entry_m.name}{desc}@entry",
            expected_answer="sat",
            description="Admitted input-domain set {length >=s 0} is non-empty (sat; includes empty arrays length = 0).",
        ),
        ExpectedObligation(
            role="domain:max_signed_length",
            bytecode_location=f"{cls.name}#{entry_m.name}{desc}@entry(max_length=0x7fffffff)",
            expected_answer="sat",
            description="Admitted domain includes maximal signed 32-bit Java array length 2^31 - 1.",
        ),
    ]
    if cell_bits == 64:
        expected_inventory.append(
            ExpectedObligation(
                role="domain:wide_low32_collision",
                bytecode_location=f"{cls.name}#{entry_m.name}{desc}@entry(64bit_low32_collision)",
                expected_answer="sat",
                description="64-bit domain admits distinct long elements sharing identical low 32 bits.",
            )
        )
    expected_inventory.extend(
        [
            ExpectedObligation(
                role="init:entry_to_head",
                bytecode_location=f"{h_prefix}@pc=0->pc={head_pc}",
                expected_answer="unsat",
                description="Entry path [0 -> head] establishes loop invariant at cursor=0, heap=initial.",
            ),
            ExpectedObligation(
                role=f"safety:array_bounds@pc={read_pc}",
                bytecode_location=f"{h_prefix}@pc={read_pc}({read_info['mnemonic']})",
                expected_answer="unsat",
                description=f"Array read at pc={read_pc} is within signed bounds 0 <=s cursor <s length.",
            ),
            ExpectedObligation(
                role=f"exit:miss_postcondition@pc={miss_pc}",
                bytecode_location=f"{h_prefix}@pc={miss_pc}(ireturn -1)",
                expected_answer="unsat",
                description=f"Miss exit at pc={miss_pc} returns -1 and guarantees target is absent on [0, length).",
            ),
            ExpectedObligation(
                role=f"exit:miss_frame@pc={miss_pc}",
                bytecode_location=f"{h_prefix}@pc={miss_pc}(ireturn -1 frame)",
                expected_answer="unsat",
                description=f"Miss exit at pc={miss_pc} preserves input heap (heap = initial).",
            ),
            ExpectedObligation(
                role=f"loop:preserve_invariant@pc={back_pc}->head={head_pc}",
                bytecode_location=f"{h_prefix}@pc={back_pc}->pc={head_pc}(iinc@{iinc_pc})",
                expected_answer="unsat",
                description=f"Back edge {back_pc}->{head_pc} preserves bounds, heap frame, and prefix absence at cursor+1.",
            ),
            ExpectedObligation(
                role=f"loop:variant_decrease@pc={back_pc}->head={head_pc}",
                bytecode_location=f"{h_prefix}@pc={back_pc}->pc={head_pc}(variant)",
                expected_answer="unsat",
                description=f"Back edge {back_pc}->{head_pc} strictly decreases nonnegative signed 32-bit variant (length - cursor).",
            ),
            ExpectedObligation(
                role=f"exit:hit_least_match@pc={hit_pc}",
                bytecode_location=f"{h_prefix}@pc={hit_pc}(ireturn cursor)",
                expected_answer="unsat",
                description=f"Hit exit at pc={hit_pc} returns cursor in [0, length) matching target with target absent on [0, cursor).",
            ),
            ExpectedObligation(
                role=f"exit:hit_frame@pc={hit_pc}",
                bytecode_location=f"{h_prefix}@pc={hit_pc}(ireturn cursor frame)",
                expected_answer="unsat",
                description=f"Hit exit at pc={hit_pc} preserves input heap (heap = initial).",
            ),
        ]
    )

    return {
        "cellBits": cell_bits,
        "indexBits": 32,
        "initializerStatus": init_status,
        "entryWrapper": {
            "method": f"{cls.name}#{entry_m.name}{desc}",
            "invokePc": entry_call_pc,
            "returnPc": entry_return_pc,
            "forwardedHelper": f"{cls.name}#{helper_m.name}{helper_m.descriptor}",
            "forwardedArgumentOrder": ["@array", "target", "#x00000000", "length"],
        },
        "helperCfg": {
            "method": h_prefix,
            "helperName": helper_m.name,
            "helperDescriptor": helper_m.descriptor,
            "instructions": [{"pc": ins.pc, "op": ins.mnemonic} for ins in h_insns],
            "loopHeadPc": head_pc,
            "loopHeadReachableFromEntry": True,
            "loopHeadReachabilityBasis": (
                f"unconditional branch-free bytecode prefix from entry {cls.name}#{entry_m.name}{desc} "
                f"forwarding (@array, target, 0, length) into {h_prefix} pc=0..{head_pc} "
                "(no separate SMT check-sat reachability query; witnessed on every admissible JVM input including [] and [7])"
            ),
            "cursorSlot": cursor_slot,
            "cursorBits": 32,
            "cursorIncrementPc": iinc_pc,
            "cursorDelta": cursor_delta,
            "backEdgePc": back_pc,
            "arrayReadPc": read_pc,
            "arrayReadOp": read_info["mnemonic"],
            "hitReturnPc": hit_pc,
            "missReturnPc": miss_pc,
            "requiredHeapFrame": "(= heap initial)",
        },
        "exceptionalEdges": exceptional_edges,
        "expectedInventory": expected_inventory,
        "invConjunctsAtCursor": inv_conj,
    }


# ---------------------------------------------------------------------------
# 6. Semantic Obligation Classification & Full Packet Validation
# ---------------------------------------------------------------------------


def classify_obligation_formula(
    phi: SmtExpr,
    *,
    vc_index: int,
    declared_expected: str,
    cfg: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    """Reconstruct the semantic meaning of `phi` and return `(matched_role, details)` or raise `ConsumerError`."""
    cell_bits = int(cfg["cellBits"])
    h_cfg = cfg["helperCfg"]
    head_pc = int(h_cfg["loopHeadPc"])
    back_pc = int(h_cfg["backEdgePc"])
    read_pc = int(h_cfg["arrayReadPc"])
    miss_pc = int(h_cfg["missReturnPc"])
    hit_pc = int(h_cfg["hitReturnPc"])

    length_v = smt_var("length", SORT_BV32)
    cursor_v = smt_var("cursor", SORT_BV32)
    k_v = smt_var("k", SORT_BV32)
    tgt_v = smt_var("target", sort_bv(cell_bits))
    init_arr = smt_var("initial", sort_array(cell_bits))
    heap_arr = smt_var("heap", sort_array(cell_bits))
    dom_atom = canonicalize_atom(smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), length_v))

    # --- Positive satisfiability sanity checks (`expected == "sat"`) ---
    if phi.op != "not" and not (phi.op == "and" and phi.args[-1].op == "not"):
        # Candidate positive formula; verify `declared_expected == "sat"`!
        if declared_expected != "sat":
            raise ConsumerError(
                "polarity_mismatch",
                f"VC {vc_index} is asserted positively without refutation negation `(not <conc>)`, "
                f"but metadata declares expected={declared_expected!r}",
                vc_index=vc_index,
            )
        cs = conj_set(phi)
        if cs == frozenset({dom_atom}):
            return "domain:nonempty", {"polarity": "positive_sat", "quantification": "existential_model_witness"}
        max_atom = canonicalize_atom(smt_app("=", SORT_BOOL, length_v, bv32(BV32_MAX_SIGNED)))
        if cs == frozenset({dom_atom, max_atom}):
            return "domain:max_signed_length", {"polarity": "positive_sat", "quantification": "existential_model_witness"}
        if cell_bits == 64:
            pos_len = canonicalize_atom(smt_app("bvslt", SORT_BOOL, bv32(BV32_ZERO), length_v))
            sel0 = smt_app("select", sort_bv(64), init_arr, bv32(BV32_ZERO))
            neq64 = canonicalize_atom(smt_app("distinct", SORT_BOOL, sel0, tgt_v))
            eq_lo32 = canonicalize_atom(
                smt_app(
                    "=",
                    SORT_BOOL,
                    SmtExpr("extract", SORT_BV32, (31, 0, sel0)),
                    SmtExpr("extract", SORT_BV32, (31, 0, tgt_v)),
                )
            )
            if cs == frozenset({dom_atom, pos_len, neq64, eq_lo32}):
                return "domain:wide_low32_collision", {
                    "polarity": "positive_sat",
                    "quantification": "existential_64bit_collision_witness",
                }
        raise ConsumerError(
            "mismatched_obligation",
            f"VC {vc_index} positive 'sat' formula does not match any required domain sanity question: {phi.pretty()}",
            vc_index=vc_index,
        )

    # --- Refutation-polarity universal proof obligations (`(and <path> (not <conclusion>))`) ---
    if declared_expected != "unsat":
        raise ConsumerError(
            "polarity_mismatch",
            f"VC {vc_index} has refutation shape `(and <path> (not <conclusion>))` requiring 'unsat', "
            f"but metadata declares expected={declared_expected!r}",
            vc_index=vc_index,
        )
    if phi.op != "and" or len(phi.args) != 2 or phi.args[1].op != "not":
        raise ConsumerError(
            "polarity_mismatch",
            f"VC {vc_index} expected `(and <path> (not <conclusion>))` refutation structure, got {phi.pretty()}",
            vc_index=vc_index,
        )

    path_expr = phi.args[0]
    conc_expr = phi.args[1].args[0]
    path_cs = conj_set(path_expr)
    conc_canon = canonicalize_atom(conc_expr)

    # Check narrower-than-cell extract smuggling anywhere in universal proof obligations!
    if cell_bits == 64 and (contains_extract(path_expr) or contains_extract(conc_expr)):
        raise ConsumerError(
            "narrowed_width_in_comparison",
            f"VC {vc_index} narrows a 64-bit long value via bit-extract inside a proof obligation",
            location=f"{h_cfg['method']}@pc=15(lcmp)",
            vc_index=vc_index,
        )

    # 1. Initiation: path == {0 <=s length}, conc == Inv(0, initial)
    if path_cs == frozenset({dom_atom}):
        want_init = expected_invariant_conjuncts(bv32(BV32_ZERO), "initial", cell_bits)
        if conj_set(conc_expr) == want_init:
            return "init:entry_to_head", {
                "polarity": "refutation_unsat",
                "quantification": "universal_qf_skolem_k_in_negated_conclusion",
            }
        raise ConsumerError(
            "mismatched_obligation",
            f"VC {vc_index} at entry->head path fails initiation invariant check: {conc_expr.pretty()}",
            location=f"{h_cfg['method']}@pc=0->pc={head_pc}",
            vc_index=vc_index,
            role="init:entry_to_head",
        )

    base_loop_cs = frozenset({dom_atom}) | expected_invariant_conjuncts(cursor_v, "heap", cell_bits)
    if not base_loop_cs.issubset(path_cs):
        raise ConsumerError(
            "mismatched_obligation",
            f"VC {vc_index} loop obligation is missing domain or loop-invariant premises in <path>",
            location=f"{h_cfg['method']}@pc={head_pc}",
            vc_index=vc_index,
        )
    extra_guards = list(path_cs - base_loop_cs)

    in_loop_guard = canonicalize_atom(
        smt_app("not", SORT_BOOL, smt_app("bvsle", SORT_BOOL, length_v, cursor_v))
    )
    exit_loop_guard = canonicalize_atom(smt_app("bvsle", SORT_BOOL, length_v, cursor_v))

    # 2. Safe array access: extra_guards == [not (length <=s cursor)]
    if frozenset(extra_guards) == frozenset({in_loop_guard}):
        if is_between_32(conc_expr, bv32(BV32_ZERO), cursor_v, length_v):
            return f"safety:array_bounds@pc={read_pc}", {
                "polarity": "refutation_unsat",
                "quantification": "universal_qf_free_vars",
            }
        raise ConsumerError(
            "mismatched_obligation",
            f"VC {vc_index} at array-read path has wrong bounds conclusion: {conc_expr.pretty()}",
            location=f"{h_cfg['method']}@pc={read_pc}",
            vc_index=vc_index,
            role=f"safety:array_bounds@pc={read_pc}",
        )

    # 3. Miss exit (`cursor >=s length`, i.e. `length <=s cursor`): postcondition or frame
    if frozenset(extra_guards) == frozenset({exit_loop_guard}):
        want_frame = canonicalize_atom(smt_app("=", SORT_BOOL, heap_arr, init_arr))
        if conc_canon == want_frame:
            return f"exit:miss_frame@pc={miss_pc}", {
                "polarity": "refutation_unsat",
                "quantification": "universal_qf_heap_equality",
            }
        # Check if `conc_canon` is a tampered/vacuous frame equality (e.g. `(= initial initial)`)
        if conc_canon.op == "=" and conc_canon != want_frame:
            raise ConsumerError(
                "mismatched_obligation",
                f"VC {vc_index} at miss exit pc={miss_pc} has invalid frame condition {conc_expr.pretty()} "
                f"(expected `(= heap initial)` binding current `heap` to `initial`)",
                location=f"{h_cfg['method']}@pc={miss_pc}(ireturn -1 frame)",
                vc_index=vc_index,
                role=f"exit:miss_frame@pc={miss_pc}",
            )
        # Check miss postcondition: exact 2-disjunct `(or absent first_at_neg1)`
        neg1 = bv32(BV32_NEG_ONE)
        if conc_canon.op == "or" and len(conc_canon.args) == 2:
            d0_cs = conj_set(conc_canon.args[0])
            d1_cs = conj_set(conc_canon.args[1])
            want_abs_neg1 = frozenset(
                {
                    canonicalize_atom(smt_app("=", SORT_BOOL, neg1, neg1)),
                    canonicalize_atom(
                        smt_app(
                            "=>",
                            SORT_BOOL,
                            smt_app("and", SORT_BOOL, smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), k_v), smt_app("bvslt", SORT_BOOL, k_v, length_v)),
                            smt_app("distinct", SORT_BOOL, smt_app("select", sort_bv(cell_bits), init_arr, k_v), tgt_v),
                        )
                    ),
                }
            )
            want_hit_neg1 = frozenset(
                {
                    canonicalize_atom(smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), neg1)),
                    canonicalize_atom(smt_app("bvslt", SORT_BOOL, neg1, length_v)),
                    canonicalize_atom(
                        smt_app("=", SORT_BOOL, smt_app("select", sort_bv(cell_bits), init_arr, neg1), tgt_v)
                    ),
                    canonicalize_atom(
                        smt_app(
                            "=>",
                            SORT_BOOL,
                            smt_app("and", SORT_BOOL, smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), k_v), smt_app("bvslt", SORT_BOOL, k_v, neg1)),
                            smt_app("distinct", SORT_BOOL, smt_app("select", sort_bv(cell_bits), init_arr, k_v), tgt_v),
                        )
                    ),
                }
            )
            if {d0_cs, d1_cs} == {want_abs_neg1, want_hit_neg1}:
                return f"exit:miss_postcondition@pc={miss_pc}", {
                    "polarity": "refutation_unsat",
                    "quantification": "universal_qf_skolem_k_over_full_array",
                }
        raise ConsumerError(
            "mismatched_obligation",
            f"VC {vc_index} at miss exit pc={miss_pc} fails miss/frame meaning check: {conc_expr.pretty()}",
            location=f"{h_cfg['method']}@pc={miss_pc}",
            vc_index=vc_index,
        )

    # 4 & 5. Inside loop after element comparison (`len(extra_guards) == 2`, containing `in_loop_guard`)
    if len(extra_guards) == 2 and in_loop_guard in extra_guards:
        cmp_guard = next(g for g in extra_guards if g != in_loop_guard)
        rel = recognize_cell_target_guard(
            cmp_guard, array_var="heap", index_expr=cursor_v, cell_bits=cell_bits
        )
        if rel == "neq":
            # Back-edge path: either invariant preservation or variant decrease!
            next_cur = smt_app("bvadd", SORT_BV32, cursor_v, bv32(BV32_ONE))
            want_pres = expected_invariant_conjuncts(next_cur, "heap", cell_bits)
            if conj_set(conc_expr) == want_pres:
                return f"loop:preserve_invariant@pc={back_pc}->head={head_pc}", {
                    "polarity": "refutation_unsat",
                    "quantification": "universal_qf_skolem_k_shared_with_invariant",
                }
            before_v = smt_app("bvsub", SORT_BV32, length_v, cursor_v)
            after_v = smt_app("bvsub", SORT_BV32, length_v, next_cur)
            want_var = frozenset(
                {
                    canonicalize_atom(smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), after_v)),
                    canonicalize_atom(smt_app("bvslt", SORT_BOOL, after_v, before_v)),
                    canonicalize_atom(smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), before_v)),
                }
            )
            if conj_set(conc_expr) == want_var:
                return f"loop:variant_decrease@pc={back_pc}->head={head_pc}", {
                    "polarity": "refutation_unsat",
                    "quantification": "universal_qf_signed_32bit_measure",
                }
            raise ConsumerError(
                "mismatched_obligation",
                f"VC {vc_index} on back-edge path {back_pc}->{head_pc} matches neither invariant preservation "
                f"nor signed decreasing variant: {conc_expr.pretty()}",
                location=f"{h_cfg['method']}@pc={back_pc}->pc={head_pc}",
                vc_index=vc_index,
            )

        if rel == "eq":
            # Hit-exit path: either least-match postcondition or frame preservation!
            want_frame = canonicalize_atom(smt_app("=", SORT_BOOL, heap_arr, init_arr))
            if conc_canon == want_frame:
                return f"exit:hit_frame@pc={hit_pc}", {
                    "polarity": "refutation_unsat",
                    "quantification": "universal_qf_heap_equality",
                }
            if conc_canon.op == "=" and conc_canon != want_frame:
                raise ConsumerError(
                    "mismatched_obligation",
                    f"VC {vc_index} at hit exit pc={hit_pc} has invalid frame condition {conc_expr.pretty()} "
                    f"(expected `(= heap initial)` binding current `heap` to `initial`)",
                    location=f"{h_cfg['method']}@pc={hit_pc}(ireturn cursor frame)",
                    vc_index=vc_index,
                    role=f"exit:hit_frame@pc={hit_pc}",
                )
            if conc_canon.op == "or" and len(conc_canon.args) == 2:
                abs_cur_cs = conj_set(conc_canon.args[0])
                first_cs = conj_set(conc_canon.args[1])
                want_abs_cur = frozenset(
                    {
                        canonicalize_atom(smt_app("=", SORT_BOOL, cursor_v, bv32(BV32_NEG_ONE))),
                        canonicalize_atom(
                            smt_app(
                                "=>",
                                SORT_BOOL,
                                smt_app("and", SORT_BOOL, smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), k_v), smt_app("bvslt", SORT_BOOL, k_v, length_v)),
                                smt_app("distinct", SORT_BOOL, smt_app("select", sort_bv(cell_bits), init_arr, k_v), tgt_v),
                            )
                        ),
                    }
                )
                want_first = frozenset(
                    {
                        canonicalize_atom(smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), cursor_v)),
                        canonicalize_atom(smt_app("bvslt", SORT_BOOL, cursor_v, length_v)),
                        canonicalize_atom(
                            smt_app("=", SORT_BOOL, smt_app("select", sort_bv(cell_bits), init_arr, cursor_v), tgt_v)
                        ),
                        canonicalize_atom(
                            smt_app(
                                "=>",
                                SORT_BOOL,
                                smt_app("and", SORT_BOOL, smt_app("bvsle", SORT_BOOL, bv32(BV32_ZERO), k_v), smt_app("bvslt", SORT_BOOL, k_v, cursor_v)),
                                smt_app("distinct", SORT_BOOL, smt_app("select", sort_bv(cell_bits), init_arr, k_v), tgt_v),
                            )
                        ),
                    }
                )
                if {abs_cur_cs, first_cs} == {want_abs_cur, want_first}:
                    return f"exit:hit_least_match@pc={hit_pc}", {
                        "polarity": "refutation_unsat",
                        "quantification": "universal_qf_skolem_k_over_strict_prefix",
                    }
            raise ConsumerError(
                "mismatched_obligation",
                f"VC {vc_index} at hit exit pc={hit_pc} fails least-index match or frame check: {conc_expr.pretty()}",
                location=f"{h_cfg['method']}@pc={hit_pc}",
                vc_index=vc_index,
            )

    raise ConsumerError(
        "mismatched_obligation",
        f"VC {vc_index} has unrecognized or tampered <path> guards: {path_expr.pretty()}",
        location=h_cfg["method"],
        vc_index=vc_index,
    )


def validate_packet(
    *,
    request: ExternalRequest,
    class_bytes: bytes,
    packet_json: dict[str, Any],
    smt2_bytes: bytes,
) -> dict[str, Any]:
    """Validate a saved `induce --emit-only` JSON + `obligations.smt2` packet against `request` and `class_bytes`.

    Even when `certificateSha256` differs from `sha256(smt2_bytes)` (e.g., an ad-hoc reviewer edit to
    `obligations.smt2` without recomputing `packet.json`), continues to parse and semantically check
    all formulas so `firstUnsupportedOrMismatchedObligation` is always pinpointed.
    """
    actual_smt_sha = sha256_bytes(smt2_bytes)
    declared_smt_sha = packet_json.get("certificateSha256")
    cert_digest_matched = declared_smt_sha == actual_smt_sha

    first_issue: dict[str, Any] | None = None
    matched_rows: list[dict[str, Any]] = []
    cfg_summary: dict[str, Any] | None = None

    try:
        cls = parse_class_file(class_bytes)
        cfg = recover_first_index_cfg_and_inventory(cls, request)
        cfg_summary = {k: v for k, v in cfg.items() if k != "invConjunctsAtCursor"}

        # Check packet envelope bindings against request and independently decoded class/helper
        if packet_json.get("schema") != EXPECTED_PACKET_SCHEMA:
            raise ConsumerError("packet_metadata_mismatch", f"unexpected packet schema {packet_json.get('schema')!r}")
        if packet_json.get("status") != "generated" or packet_json.get("solver") is not None:
            raise ConsumerError(
                "packet_metadata_mismatch",
                f"expected offline --emit-only packet (status='generated', solver=None), "
                f"got status={packet_json.get('status')!r}, solver={packet_json.get('solver')!r}",
            )
        if packet_json.get("entry") != request.entry_spec or packet_json.get("rule") != "first-index":
            raise ConsumerError(
                "request_binding_mismatch",
                f"packet entry/rule ({packet_json.get('entry')!r}, {packet_json.get('rule')!r}) "
                f"!= requested ({request.entry_spec!r}, 'first-index')",
            )
        if packet_json.get("heapCellBits") != cfg["cellBits"] or packet_json.get("indexBits") != 32:
            raise ConsumerError(
                "width_mismatch",
                f"packet widths (heapCellBits={packet_json.get('heapCellBits')}, indexBits={packet_json.get('indexBits')}) "
                f"!= descriptor widths ({cfg['cellBits']}, 32)",
            )
        classes_map = packet_json.get("classes") or {}
        cls_rec = classes_map.get(request.class_name)
        if not isinstance(cls_rec, dict) or cls_rec.get("sha256") != request.class_sha256:
            raise ConsumerError(
                "request_binding_mismatch",
                f"packet classes[{request.class_name!r}].sha256={None if not isinstance(cls_rec, dict) else cls_rec.get('sha256')!r} "
                f"!= requested class SHA-256 {request.class_sha256!r}",
            )
        if cls_rec.get("initializer") != cfg["initializerStatus"]:
            raise ConsumerError(
                "request_binding_mismatch",
                f"packet initializer {cls_rec.get('initializer')!r} != decoded {cfg['initializerStatus']!r}",
            )

        # Reconcile packet `bytecode` trace against independently decoded helper bytecode
        pkt_bc = [{"pc": int(r["pc"]), "op": str(r["op"])} for r in (packet_json.get("bytecode") or [])]
        if pkt_bc != cfg["helperCfg"]["instructions"]:
            raise ConsumerError(
                "bytecode_trace_mismatch",
                "packet bytecode trace differs from independently decoded forwarding helper instructions",
                location=cfg["helperCfg"]["method"],
            )

        # Parse and typecheck `obligations.smt2`
        smt_text = smt2_bytes.decode("utf-8", errors="strict")
        script = parse_smt2_script(smt_text, expected_cell_bits=cfg["cellBits"])
        pkt_obs = packet_json.get("obligations")
        if not isinstance(pkt_obs, list) or len(pkt_obs) != len(script.queries):
            raise ConsumerError(
                "obligation_count_mismatch",
                f"packet JSON lists {None if not isinstance(pkt_obs, list) else len(pkt_obs)} obligations, "
                f"but obligations.smt2 contains {len(script.queries)} (check-sat) queries",
            )

        expected_by_role = {ob.role: ob for ob in cfg["expectedInventory"]}
        seen_roles: dict[str, int] = {}

        for vc_idx, (row_meta, phi) in enumerate(zip(pkt_obs, script.queries)):
            if not isinstance(row_meta, dict) or row_meta.get("expected") not in ("sat", "unsat"):
                raise ConsumerError(
                    "polarity_mismatch",
                    f"VC {vc_idx} has invalid expected answer {row_meta!r}",
                    vc_index=vc_idx,
                )
            declared_exp = str(row_meta["expected"])
            role, details = classify_obligation_formula(
                phi, vc_index=vc_idx, declared_expected=declared_exp, cfg=cfg
            )
            pkt_name = str(row_meta.get("name", ""))
            read_pc = int(cfg["helperCfg"]["arrayReadPc"])
            expected_label_by_prefix = (
                ("domain:nonempty", "nonempty input domain"),
                ("domain:max_signed_length", "maximal signed length admitted"),
                ("domain:wide_low32_collision", "distinct elements can have identical low 32 bits"),
                ("init:entry_to_head", "entry establishes invariant"),
                (f"safety:array_bounds@pc={read_pc}", f"safe array access at {read_pc}"),
                ("exit:miss_postcondition@", "return the earliest match or minus one"),
                ("exit:hit_least_match@", "return the earliest match or minus one"),
                ("exit:miss_frame@", "preserve the input heap"),
                ("exit:hit_frame@", "preserve the input heap"),
                ("loop:preserve_invariant@", "iteration preserves invariant"),
                ("loop:variant_decrease@", "nonnegative strictly decreasing Java-int variant"),
            )
            for pref, exp_lbl in expected_label_by_prefix:
                if role == pref or (pref.endswith("@") and role.startswith(pref)):
                    if pkt_name != exp_lbl:
                        raise ConsumerError(
                            "label_formula_alignment_mismatch",
                            f"VC {vc_idx} formula reconstructs as role {role!r} ({exp_lbl!r}), "
                            f"but packet metadata labels it {pkt_name!r}",
                            location=expected_by_role[role].bytecode_location,
                            vc_index=vc_idx,
                            role=role,
                        )
                    break
            if role in seen_roles:
                raise ConsumerError(
                    "duplicate_obligation",
                    f"VC {vc_idx} duplicates obligation role {role!r} already satisfied by VC {seen_roles[role]}",
                    location=expected_by_role[role].bytecode_location,
                    vc_index=vc_idx,
                    role=role,
                )
            seen_roles[role] = vc_idx
            exp_ob = expected_by_role[role]
            matched_rows.append(
                {
                    "vcIndex": vc_idx,
                    "packetName": row_meta.get("name"),
                    "expectedAnswer": declared_exp,
                    "matchedRole": role,
                    "bytecodeLocation": exp_ob.bytecode_location,
                    "polarity": details["polarity"],
                    "quantification": details["quantification"],
                    "description": exp_ob.description,
                }
            )

        # Verify EVERY independently derived expected obligation is present!
        for exp_ob in cfg["expectedInventory"]:
            if exp_ob.role not in seen_roles:
                raise ConsumerError(
                    "missing_obligation",
                    f"emitted packet omits required obligation {exp_ob.role!r} ({exp_ob.description})",
                    location=exp_ob.bytecode_location,
                    role=exp_ob.role,
                )

    except UnicodeDecodeError as exc:
        first_issue = {
            "category": "unsupported_smt_fragment",
            "reason": f"invalid UTF-8 in obligations.smt2: {exc}",
        }
    except ConsumerError as exc:
        first_issue = exc.to_dict()

    accepted = (first_issue is None) and cert_digest_matched
    verdict = (
        "accepted_inventory"
        if accepted
        else ("rejected_formula_or_binding" if first_issue is not None else "rejected_certificate_digest_mismatch")
    )

    out: dict[str, Any] = {
        "schema": "q206-array-obligation-check/v1",
        "verdict": verdict,
        "accepted": accepted,
        "note": (
            "A checked inventory verifies that all necessary first-index induction and frame questions "
            "were asked with exact widths, paths, quantification conventions, and polarities; it does "
            "not by itself prove solver answers without discharging the SMT queries."
        ),
        "request": {
            "requestSha256": request.request_sha256,
            "theorem": request.theorem,
            "environment": request.environment,
            "entry": request.entry_spec,
            "classSha256": request.class_sha256,
        },
        "certificateSha256": {
            "declaredInPacket": declared_smt_sha,
            "actualSmt2Sha256": actual_smt_sha,
            "matched": cert_digest_matched,
            "smt2Bytes": len(smt2_bytes),
        },
        "firstUnsupportedOrMismatchedObligation": first_issue,
        "replayableInventory": matched_rows,
    }
    if cfg_summary is not None:
        out["recoveredSpecification"] = {
            "cellBits": cfg_summary["cellBits"],
            "indexBits": cfg_summary["indexBits"],
            "initializerStatus": cfg_summary["initializerStatus"],
            "entryWrapper": cfg_summary["entryWrapper"],
            "helperCfg": cfg_summary["helperCfg"],
            "exceptionalEdges": cfg_summary["exceptionalEdges"],
            "expectedObligationCount": len(cfg_summary["expectedInventory"]),
        }
    return out


# ---------------------------------------------------------------------------
# 7. CLI Entry Point
# ---------------------------------------------------------------------------


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--request", type=Path, required=True, help="Path to external request (.txt or .json).")
    ap.add_argument("--class-file", type=Path, required=True, help="Path to compiled .class file.")
    ap.add_argument("--packet-json", type=Path, required=True, help="Path to induce --emit-only JSON output.")
    ap.add_argument("--smt2", type=Path, required=True, help="Path to induce --emit-only obligations.smt2.")
    args = ap.parse_args()

    req = parse_external_request_bytes(args.request.read_bytes())
    cls_bytes = args.class_file.read_bytes()
    pkt = json.loads(args.packet_json.read_bytes())
    smt_bytes = args.smt2.read_bytes()

    report = validate_packet(
        request=req,
        class_bytes=cls_bytes,
        packet_json=pkt,
        smt2_bytes=smt_bytes,
    )
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["accepted"] else 1)


if __name__ == "__main__":
    main()
