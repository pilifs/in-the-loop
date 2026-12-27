#!/usr/bin/env python3
"""Independent translation validator for read-only Java helper lifting (Q182).

Pure Python 3 standard library implementation (zero imports from `jvmcontract` or
the extraction driver). Decodes JVM class files (JVMS Chapter 4) and method
bytecode (JVMS Chapter 6) independently, derives the read-only fragment
eligibility and qualified receiver field reads directly from the original class
bytes (never trusting an issuer-supplied list of transformed reads), verifies
abstract operand-stack and local-slot frame types (including 2-slot `long` pairs
and per-field tagged primitive array references) on both original and lifted
methods, reconciles 100% of the instruction inventory on both sides, and reports
one of four distinct verdicts:

  - `accepted`             (exit 0): valid original fragment and valid step-preserving static lift
  - `mismatch`             (exit 1): decodable class files and supported original fragment, but lifted
                                     method violates the lift translation, lifted frame/slot bounds, or pins
  - `invalid_classfile`    (exit 2): malformed `.class` binary structure, constant pool, or bytecode stream
                                     (JVMS Ch. 4 format / Ch. 6 instruction decoding; does not claim full
                                     JVMS 4.10 StackMapTable verification of arbitrary non-target methods)
  - `unsupported_fragment` (exit 3): decodable `.class` file, but original (or static callee) uses
                                     features outside the supported read-only lift fragment (including
                                     `volatile` fields or non-allowlisted JDK callees)
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import struct
import sys
from typing import Any

# Exact pure, total, state-free JDK integer/long static methods (excluding throwing `*Exact` / `divideUnsigned`).
APPROVED_JDK_PURE_STATIC_METHODS = frozenset(
    {
        ("java/lang/Math", "max", "(II)I"),
        ("java/lang/Math", "max", "(JJ)J"),
        ("java/lang/Math", "min", "(II)I"),
        ("java/lang/Math", "min", "(JJ)J"),
        ("java/lang/StrictMath", "max", "(II)I"),
        ("java/lang/StrictMath", "max", "(JJ)J"),
        ("java/lang/StrictMath", "min", "(II)I"),
        ("java/lang/StrictMath", "min", "(JJ)J"),
        ("java/lang/Integer", "compare", "(II)I"),
        ("java/lang/Integer", "compareUnsigned", "(II)I"),
        ("java/lang/Integer", "bitCount", "(I)I"),
        ("java/lang/Integer", "numberOfLeadingZeros", "(I)I"),
        ("java/lang/Integer", "numberOfTrailingZeros", "(I)I"),
        ("java/lang/Integer", "highestOneBit", "(I)I"),
        ("java/lang/Integer", "lowestOneBit", "(I)I"),
        ("java/lang/Integer", "reverse", "(I)I"),
        ("java/lang/Integer", "reverseBytes", "(I)I"),
        ("java/lang/Integer", "rotateLeft", "(II)I"),
        ("java/lang/Integer", "rotateRight", "(II)I"),
        ("java/lang/Integer", "signum", "(I)I"),
        ("java/lang/Long", "compare", "(JJ)I"),
        ("java/lang/Long", "compareUnsigned", "(JJ)I"),
        ("java/lang/Long", "bitCount", "(J)I"),
        ("java/lang/Long", "numberOfLeadingZeros", "(J)I"),
        ("java/lang/Long", "numberOfTrailingZeros", "(J)I"),
        ("java/lang/Long", "highestOneBit", "(J)J"),
        ("java/lang/Long", "lowestOneBit", "(J)J"),
        ("java/lang/Long", "reverse", "(J)J"),
        ("java/lang/Long", "reverseBytes", "(J)J"),
        ("java/lang/Long", "rotateLeft", "(JI)J"),
        ("java/lang/Long", "rotateRight", "(JI)J"),
        ("java/lang/Long", "signum", "(J)I"),
    }
)

NON_FLOAT_PRIMS = frozenset({"Z", "B", "C", "S", "I", "J"})

ACC_PUBLIC = 0x0001
ACC_PRIVATE = 0x0002
ACC_PROTECTED = 0x0004
ACC_STATIC = 0x0008
ACC_FINAL = 0x0010
ACC_SYNCHRONIZED = 0x0020
ACC_VOLATILE = 0x0040
ACC_NATIVE = 0x0100
ACC_INTERFACE = 0x0200
ACC_ABSTRACT = 0x0400
ACC_ANNOTATION = 0x2000


class InvalidClassFileError(Exception):
    def __init__(self, reason: str, *, where: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.where = where


class UnsupportedFragmentError(Exception):
    def __init__(self, reason: str, *, pc: int | None = None, mnemonic: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.pc = pc
        self.mnemonic = mnemonic


class LiftMismatchError(Exception):
    def __init__(
        self,
        category: str,
        reason: str,
        *,
        step_index: int | None = None,
        original_pc: int | None = None,
        original_insn: str | None = None,
        lifted_pc: int | None = None,
        lifted_insn: str | None = None,
    ):
        super().__init__(reason)
        self.category = category
        self.reason = reason
        self.step_index = step_index
        self.original_pc = original_pc
        self.original_insn = original_insn
        self.lifted_pc = lifted_pc
        self.lifted_insn = lifted_insn


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Descriptors (JVMS 4.3)
# ---------------------------------------------------------------------------


def parse_field_descriptor(desc: str, pos: int = 0) -> tuple[str, int]:
    if pos >= len(desc):
        raise InvalidClassFileError(f"empty or truncated descriptor: {desc!r}")
    ch = desc[pos]
    if ch in ("B", "C", "D", "F", "I", "J", "S", "Z"):
        return ch, pos + 1
    if ch == "L":
        semi = desc.find(";", pos + 1)
        if semi <= pos + 1:
            raise InvalidClassFileError(f"malformed object descriptor in {desc!r}")
        name = desc[pos + 1 : semi]
        if any(c in name for c in (".", ";", "[")):
            raise InvalidClassFileError(f"invalid internal class name in descriptor {desc!r}")
        return desc[pos : semi + 1], semi + 1
    if ch == "[":
        dim = 0
        cur = pos
        while cur < len(desc) and desc[cur] == "[":
            dim += 1
            cur += 1
        if dim > 255:
            raise InvalidClassFileError("array descriptor exceeds 255 dimensions")
        elem, end = parse_field_descriptor(desc, cur)
        return ("[" * dim) + elem, end
    raise InvalidClassFileError(f"invalid field descriptor char {ch!r} in {desc!r}")


def validate_field_descriptor(desc: str) -> str:
    parsed, end = parse_field_descriptor(desc, 0)
    if end != len(desc):
        raise InvalidClassFileError(f"trailing characters in field descriptor {desc!r}")
    return parsed


def parse_method_descriptor(desc: str) -> tuple[list[str], str]:
    if not desc.startswith("("):
        raise InvalidClassFileError(f"method descriptor missing '(' in {desc!r}")
    pos = 1
    params: list[str] = []
    while pos < len(desc) and desc[pos] != ")":
        t, pos = parse_field_descriptor(desc, pos)
        params.append(t)
    if pos >= len(desc) or desc[pos] != ")":
        raise InvalidClassFileError(f"method descriptor missing ')' in {desc!r}")
    pos += 1
    if pos >= len(desc):
        raise InvalidClassFileError(f"method descriptor missing return type in {desc!r}")
    if desc[pos] == "V":
        if pos + 1 != len(desc):
            raise InvalidClassFileError(f"trailing characters after V in {desc!r}")
        return params, "V"
    ret, end = parse_field_descriptor(desc, pos)
    if end != len(desc):
        raise InvalidClassFileError(f"trailing characters in method descriptor {desc!r}")
    return params, ret


def type_slots(desc: str) -> int:
    if desc == "V":
        return 0
    return 2 if desc in ("J", "D") else 1


def type_kind(desc: str) -> str:
    if desc == "J":
        return "Long"
    if desc == "F":
        return "Float"
    if desc == "D":
        return "Double"
    if desc.startswith(("L", "[")):
        return "Ref"
    if desc in ("Z", "B", "C", "S", "I"):
        return "Int"
    raise InvalidClassFileError(f"cannot map descriptor {desc!r} to computational kind")


def package_of(internal_name: str) -> str:
    return internal_name.rsplit("/", 1)[0] if "/" in internal_name else ""


# ---------------------------------------------------------------------------
# Independent JVMS Chapter 4 Class File Reader
# ---------------------------------------------------------------------------


def decode_modified_utf8(raw: bytes) -> str:
    units: list[int] = []
    i = 0
    n = len(raw)
    while i < n:
        b0 = raw[i]
        if b0 == 0 or b0 >= 0xF0:
            raise InvalidClassFileError(f"invalid modified UTF-8 lead byte {b0:#x}")
        if b0 < 0x80:
            units.append(b0)
            i += 1
        elif (b0 & 0xE0) == 0xC0:
            if i + 1 >= n:
                raise InvalidClassFileError("truncated 2-byte modified UTF-8 sequence")
            b1 = raw[i + 1]
            if (b1 & 0xC0) != 0x80:
                raise InvalidClassFileError("invalid 2-byte modified UTF-8 continuation")
            val = ((b0 & 0x1F) << 6) | (b1 & 0x3F)
            if val != 0 and val < 0x80:
                raise InvalidClassFileError("overlong 2-byte modified UTF-8 sequence")
            units.append(val)
            i += 2
        elif (b0 & 0xF0) == 0xE0:
            if i + 2 >= n:
                raise InvalidClassFileError("truncated 3-byte modified UTF-8 sequence")
            b1, b2 = raw[i + 1], raw[i + 2]
            if (b1 & 0xC0) != 0x80 or (b2 & 0xC0) != 0x80:
                raise InvalidClassFileError("invalid 3-byte modified UTF-8 continuation")
            val = ((b0 & 0x0F) << 12) | ((b1 & 0x3F) << 6) | (b2 & 0x3F)
            if val < 0x800:
                raise InvalidClassFileError("overlong 3-byte modified UTF-8 sequence")
            units.append(val)
            i += 3
        else:
            raise InvalidClassFileError(f"invalid modified UTF-8 byte {b0:#x}")

    chars: list[str] = []
    j = 0
    while j < len(units):
        u = units[j]
        if 0xD800 <= u <= 0xDBFF and j + 1 < len(units) and 0xDC00 <= units[j + 1] <= 0xDFFF:
            cp = 0x10000 + ((u - 0xD800) << 10) + (units[j + 1] - 0xDC00)
            chars.append(chr(cp))
            j += 2
        elif 0xD800 <= u <= 0xDFFF:
            chars.append(f"\\u{u:04x}")
            j += 1
        else:
            chars.append(chr(u))
            j += 1
    return "".join(chars)


class _ByteCursor:
    def __init__(self, data: bytes, context: str = "classfile"):
        self.data = data
        self.pos = 0
        self.context = context

    def take(self, n: int) -> bytes:
        if self.pos + n > len(self.data):
            raise InvalidClassFileError(
                f"unexpected EOF in {self.context} at byte {self.pos} (wanted {n}, remaining {len(self.data) - self.pos})"
            )
        chunk = self.data[self.pos : self.pos + n]
        self.pos += n
        return chunk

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
class MemberSym:
    owner: str
    name: str
    descriptor: str
    interface: bool = False


@dataclass(frozen=True)
class ExceptionEntry:
    start_pc: int
    end_pc: int
    handler_pc: int
    catch_type: str | None


@dataclass
class CodeAttr:
    max_stack: int
    max_locals: int
    code_bytes: bytes
    exception_table: list[ExceptionEntry]


@dataclass
class FieldInfo:
    access: int
    name: str
    descriptor: str

    @property
    def is_static(self) -> bool:
        return bool(self.access & ACC_STATIC)

    @property
    def is_volatile(self) -> bool:
        return bool(self.access & ACC_VOLATILE)


@dataclass
class MethodInfo:
    access: int
    name: str
    descriptor: str
    code: CodeAttr | None

    @property
    def is_static(self) -> bool:
        return bool(self.access & ACC_STATIC)

    @property
    def is_volatile(self) -> bool:
        return bool(self.access & ACC_VOLATILE)

    @property
    def is_private(self) -> bool:
        return bool(self.access & ACC_PRIVATE)

    @property
    def is_public(self) -> bool:
        return bool(self.access & ACC_PUBLIC)

    @property
    def is_final(self) -> bool:
        return bool(self.access & ACC_FINAL)

    @property
    def is_native(self) -> bool:
        return bool(self.access & ACC_NATIVE)

    @property
    def is_abstract(self) -> bool:
        return bool(self.access & ACC_ABSTRACT)

    @property
    def is_synchronized(self) -> bool:
        return bool(self.access & ACC_SYNCHRONIZED)


@dataclass
class ParsedClass:
    sha256: str
    byte_length: int
    minor: int
    major: int
    pool: list[tuple[str, Any] | None]
    access: int
    name: str
    super_class: str | None
    interfaces: list[str]
    fields: list[FieldInfo]
    methods: list[MethodInfo]
    permitted_subclasses: list[str] = field(default_factory=list)

    @property
    def is_interface(self) -> bool:
        return bool(self.access & ACC_INTERFACE)

    @property
    def is_final(self) -> bool:
        return bool(self.access & ACC_FINAL)

    @property
    def is_public(self) -> bool:
        return bool(self.access & ACC_PUBLIC)

    def cp_entry(self, idx: int) -> tuple[str, Any]:
        if idx <= 0 or idx >= len(self.pool) or self.pool[idx] is None:
            raise InvalidClassFileError(f"constant pool index #{idx} out of bounds or unusable in {self.name}")
        return self.pool[idx]  # type: ignore[return-value]

    def cp_utf8(self, idx: int) -> str:
        tag, val = self.cp_entry(idx)
        if tag != "Utf8":
            raise InvalidClassFileError(f"constant pool #{idx} expected Utf8, got {tag} in {self.name}")
        return val

    def cp_class(self, idx: int) -> str:
        tag, name_idx = self.cp_entry(idx)
        if tag != "Class":
            raise InvalidClassFileError(f"constant pool #{idx} expected Class, got {tag} in {self.name}")
        return self.cp_utf8(name_idx)

    def cp_nat(self, idx: int) -> tuple[str, str]:
        tag, (n_idx, d_idx) = self.cp_entry(idx)
        if tag != "NameAndType":
            raise InvalidClassFileError(f"constant pool #{idx} expected NameAndType, got {tag} in {self.name}")
        return self.cp_utf8(n_idx), self.cp_utf8(d_idx)

    def cp_fieldref(self, idx: int) -> MemberSym:
        tag, payload = self.cp_entry(idx)
        if tag != "Fieldref":
            raise InvalidClassFileError(f"constant pool #{idx} expected Fieldref, got {tag} in {self.name}")
        c_idx, nat_idx = payload
        owner = self.cp_class(c_idx)
        name, desc = self.cp_nat(nat_idx)
        validate_field_descriptor(desc)
        return MemberSym(owner=owner, name=name, descriptor=desc, interface=False)

    def cp_methodref(self, idx: int, *, allow_interface: bool, require_interface: bool = False) -> MemberSym:
        tag, payload = self.cp_entry(idx)
        if require_interface and tag != "InterfaceMethodref":
            raise InvalidClassFileError(f"constant pool #{idx} expected InterfaceMethodref, got {tag}")
        if not allow_interface and tag != "Methodref":
            raise InvalidClassFileError(f"constant pool #{idx} expected Methodref, got {tag}")
        if tag not in ("Methodref", "InterfaceMethodref"):
            raise InvalidClassFileError(f"constant pool #{idx} expected method ref, got {tag}")
        c_idx, nat_idx = payload
        owner = self.cp_class(c_idx)
        name, desc = self.cp_nat(nat_idx)
        parse_method_descriptor(desc)
        return MemberSym(owner=owner, name=name, descriptor=desc, interface=(tag == "InterfaceMethodref"))


def parse_class_bytes(raw: bytes, label: str = "<class>") -> ParsedClass:
    cur = _ByteCursor(raw, label)
    magic = cur.u32()
    if magic != 0xCAFEBABE:
        raise InvalidClassFileError(f"bad classfile magic {magic:#010x} in {label}")
    minor = cur.u16()
    major = cur.u16()
    if major < 45 or major > 75:
        raise InvalidClassFileError(f"unsupported classfile major version {major} in {label}")
    cp_count = cur.u16()
    if cp_count < 1:
        raise InvalidClassFileError(f"invalid constant_pool_count {cp_count} in {label}")

    pool: list[tuple[str, Any] | None] = [None] * cp_count
    i = 1
    while i < cp_count:
        tag = cur.u8()
        if tag == 1:
            ln = cur.u16()
            pool[i] = ("Utf8", decode_modified_utf8(cur.take(ln)))
            i += 1
        elif tag == 3:
            pool[i] = ("Integer", cur.i32())
            i += 1
        elif tag == 4:
            pool[i] = ("Float", cur.u32())
            i += 1
        elif tag == 5:
            if i + 1 >= cp_count:
                raise InvalidClassFileError(f"2-slot Long constant at #{i} overflows pool count {cp_count}")
            pool[i] = ("Long", cur.i64())
            pool[i + 1] = None
            i += 2
        elif tag == 6:
            if i + 1 >= cp_count:
                raise InvalidClassFileError(f"2-slot Double constant at #{i} overflows pool count {cp_count}")
            pool[i] = ("Double", cur.take(8))
            pool[i + 1] = None
            i += 2
        elif tag == 7:
            pool[i] = ("Class", cur.u16())
            i += 1
        elif tag == 8:
            pool[i] = ("String", cur.u16())
            i += 1
        elif tag == 9:
            pool[i] = ("Fieldref", (cur.u16(), cur.u16()))
            i += 1
        elif tag == 10:
            pool[i] = ("Methodref", (cur.u16(), cur.u16()))
            i += 1
        elif tag == 11:
            pool[i] = ("InterfaceMethodref", (cur.u16(), cur.u16()))
            i += 1
        elif tag == 12:
            pool[i] = ("NameAndType", (cur.u16(), cur.u16()))
            i += 1
        elif tag == 15:
            pool[i] = ("MethodHandle", (cur.u8(), cur.u16()))
            i += 1
        elif tag == 16:
            pool[i] = ("MethodType", cur.u16())
            i += 1
        elif tag == 17:
            pool[i] = ("Dynamic", (cur.u16(), cur.u16()))
            i += 1
        elif tag == 18:
            pool[i] = ("InvokeDynamic", (cur.u16(), cur.u16()))
            i += 1
        elif tag == 19:
            pool[i] = ("Module", cur.u16())
            i += 1
        elif tag == 20:
            pool[i] = ("Package", cur.u16())
            i += 1
        else:
            raise InvalidClassFileError(f"unknown constant pool tag {tag} at #{i} in {label}")

    access = cur.u16()
    this_idx = cur.u16()
    super_idx = cur.u16()

    tmp_cls = ParsedClass(
        sha256=sha256_bytes(raw),
        byte_length=len(raw),
        minor=minor,
        major=major,
        pool=pool,
        access=access,
        name="<pending>",
        super_class=None,
        interfaces=[],
        fields=[],
        methods=[],
    )

    # Validate constant pool structural references up front.
    for idx in range(1, cp_count):
        entry = pool[idx]
        if entry is None:
            continue
        etag, epayload = entry
        if etag in ("Class", "String", "MethodType", "Module", "Package"):
            tmp_cls.cp_utf8(epayload)
        elif etag == "NameAndType":
            tmp_cls.cp_utf8(epayload[0])
            tmp_cls.cp_utf8(epayload[1])
        elif etag in ("Fieldref", "Methodref", "InterfaceMethodref"):
            tmp_cls.cp_class(epayload[0])
            tmp_cls.cp_nat(epayload[1])
        elif etag in ("Dynamic", "InvokeDynamic"):
            tmp_cls.cp_nat(epayload[1])

    tmp_cls.name = tmp_cls.cp_class(this_idx)
    if super_idx == 0:
        if tmp_cls.name != "java/lang/Object":
            raise InvalidClassFileError(f"non-Object class {tmp_cls.name} has super_class=0")
        tmp_cls.super_class = None
    else:
        tmp_cls.super_class = tmp_cls.cp_class(super_idx)

    iface_count = cur.u16()
    tmp_cls.interfaces = [tmp_cls.cp_class(cur.u16()) for _ in range(iface_count)]

    def read_raw_attrs(c: _ByteCursor) -> list[tuple[str, bytes]]:
        cnt = c.u16()
        out = []
        for _ in range(cnt):
            aname = tmp_cls.cp_utf8(c.u16())
            alen = c.u32()
            out.append((aname, c.take(alen)))
        return out

    field_count = cur.u16()
    for _ in range(field_count):
        f_acc = cur.u16()
        f_name = tmp_cls.cp_utf8(cur.u16())
        f_desc = validate_field_descriptor(tmp_cls.cp_utf8(cur.u16()))
        _ = read_raw_attrs(cur)
        tmp_cls.fields.append(FieldInfo(access=f_acc, name=f_name, descriptor=f_desc))

    method_count = cur.u16()
    for _ in range(method_count):
        m_acc = cur.u16()
        m_name = tmp_cls.cp_utf8(cur.u16())
        m_desc = tmp_cls.cp_utf8(cur.u16())
        parse_method_descriptor(m_desc)
        m_attrs = read_raw_attrs(cur)
        code_blobs = [adata for aname, adata in m_attrs if aname == "Code"]
        if len(code_blobs) > 1:
            raise InvalidClassFileError(f"multiple Code attributes on {tmp_cls.name}.{m_name}{m_desc}")
        if (m_acc & (ACC_NATIVE | ACC_ABSTRACT)) and code_blobs:
            raise InvalidClassFileError(f"native/abstract method {tmp_cls.name}.{m_name}{m_desc} has Code attribute")
        if not (m_acc & (ACC_NATIVE | ACC_ABSTRACT)) and not code_blobs:
            raise InvalidClassFileError(f"concrete method {tmp_cls.name}.{m_name}{m_desc} missing Code attribute")
        code_attr = None
        if code_blobs:
            cc = _ByteCursor(code_blobs[0], f"Code({tmp_cls.name}.{m_name})")
            max_stack = cc.u16()
            max_locals = cc.u16()
            code_len = cc.u32()
            if code_len == 0 or code_len >= 65536:
                raise InvalidClassFileError(f"invalid code_length {code_len} in {tmp_cls.name}.{m_name}")
            c_bytes = cc.take(code_len)
            ex_len = cc.u16()
            ex_table: list[ExceptionEntry] = []
            for _ in range(ex_len):
                sp, ep, hp, ct_idx = cc.u16(), cc.u16(), cc.u16(), cc.u16()
                if not (0 <= sp < ep <= code_len) or hp >= code_len:
                    raise InvalidClassFileError(f"invalid exception range [{sp}, {ep}) -> {hp} in {tmp_cls.name}.{m_name}")
                ct_name = None if ct_idx == 0 else tmp_cls.cp_class(ct_idx)
                ex_table.append(ExceptionEntry(sp, ep, hp, ct_name))
            _ = read_raw_attrs(cc)
            if cc.pos != len(code_blobs[0]):
                raise InvalidClassFileError(f"trailing bytes in Code attribute of {tmp_cls.name}.{m_name}")
            code_attr = CodeAttr(
                max_stack=max_stack,
                max_locals=max_locals,
                code_bytes=c_bytes,
                exception_table=ex_table,
            )
        tmp_cls.methods.append(MethodInfo(access=m_acc, name=m_name, descriptor=m_desc, code=code_attr))

    cls_attrs = read_raw_attrs(cur)
    for aname, adata in cls_attrs:
        if aname == "PermittedSubclasses":
            pc_cur = _ByteCursor(adata, "PermittedSubclasses")
            n_sub = pc_cur.u16()
            tmp_cls.permitted_subclasses = [tmp_cls.cp_class(pc_cur.u16()) for _ in range(n_sub)]
            if pc_cur.pos != len(adata):
                raise InvalidClassFileError("trailing bytes in PermittedSubclasses")

    if cur.pos != len(raw):
        raise InvalidClassFileError(f"{len(raw) - cur.pos} trailing bytes after class attributes in {label}")
    return tmp_cls


# ---------------------------------------------------------------------------
# Independent JVMS Chapter 6 Bytecode Decoder
# ---------------------------------------------------------------------------


COND_NAMES = ("Eq", "Ne", "Lt", "Ge", "Gt", "Le")
KIND4_NAMES = ("Int", "Long", "Float", "Double")
ARRAY_LOAD_KINDS = {
    0x2E: "Int",
    0x2F: "Long",
    0x30: "Float",
    0x31: "Double",
    0x32: "Ref",
    0x33: "Byte",
    0x34: "Char",
    0x35: "Short",
}
ARRAY_STORE_KINDS = {
    0x4F: "Int",
    0x50: "Long",
    0x51: "Float",
    0x52: "Double",
    0x53: "Ref",
    0x54: "Byte",
    0x55: "Char",
    0x56: "Short",
}
NEWARRAY_TYPES = {
    4: "Boolean",
    5: "Char",
    6: "Float",
    7: "Double",
    8: "Byte",
    9: "Short",
    10: "Int",
    11: "Long",
}
STACK_OPS = {
    0x57: "Pop",
    0x58: "Pop2",
    0x59: "Dup",
    0x5A: "DupX1",
    0x5B: "DupX2",
    0x5C: "Dup2",
    0x5D: "Dup2X1",
    0x5E: "Dup2X2",
    0x5F: "Swap",
}
ARITH_RANGES = (
    (0x60, "Add"),
    (0x64, "Sub"),
    (0x68, "Mul"),
    (0x6C, "Div"),
    (0x70, "Rem"),
    (0x74, "Neg"),
)
BITWISE_OPS = {
    0x78: ("Shl", "Int"),
    0x79: ("Shl", "Long"),
    0x7A: ("Shr", "Int"),
    0x7B: ("Shr", "Long"),
    0x7C: ("Ushr", "Int"),
    0x7D: ("Ushr", "Long"),
    0x7E: ("And", "Int"),
    0x7F: ("And", "Long"),
    0x80: ("Or", "Int"),
    0x81: ("Or", "Long"),
    0x82: ("Xor", "Int"),
    0x83: ("Xor", "Long"),
}
CONVERT_OPS = {
    0x85: ("Int", "Long"),
    0x86: ("Int", "Float"),
    0x87: ("Int", "Double"),
    0x88: ("Long", "Int"),
    0x89: ("Long", "Float"),
    0x8A: ("Long", "Double"),
    0x8B: ("Float", "Int"),
    0x8C: ("Float", "Long"),
    0x8D: ("Float", "Double"),
    0x8E: ("Double", "Int"),
    0x8F: ("Double", "Long"),
    0x90: ("Double", "Float"),
    0x91: ("Int", "Byte"),
    0x92: ("Int", "Char"),
    0x93: ("Int", "Short"),
}
CMP_OPS = {
    0x94: ("Long", 0),
    0x95: ("Float", -1),
    0x96: ("Float", 1),
    0x97: ("Double", -1),
    0x98: ("Double", 1),
}
RETURN_OPS = {
    0xAC: "Int",
    0xAD: "Long",
    0xAE: "Float",
    0xAF: "Double",
    0xB0: "Ref",
    0xB1: None,
}


@dataclass(frozen=True)
class DecodedInsn:
    pc: int
    length: int
    raw_opcode: int
    op: str
    arg: Any
    encoding_note: str
    targets: tuple[int, ...] = ()

    def describe(self) -> str:
        if self.arg is None:
            return f"{self.op} ({self.encoding_note})"
        return f"{self.op} {self.arg!r} ({self.encoding_note})"


def decode_method_bytecode(cls: ParsedClass, method: MethodInfo) -> list[DecodedInsn]:
    assert method.code is not None
    raw = method.code.code_bytes
    cur = _ByteCursor(raw, f"bytecode({cls.name}.{method.name})")
    insns: list[DecodedInsn] = []
    valid_pcs: set[int] = set()

    def rel_target(base_pc: int, offset: int) -> int:
        dest = base_pc + offset
        if dest < 0 or dest >= len(raw):
            raise InvalidClassFileError(
                f"branch target {dest} out of [0, {len(raw)}) at pc {base_pc} in {cls.name}.{method.name}"
            )
        return dest

    while cur.pos < len(raw):
        pc = cur.pos
        valid_pcs.add(pc)
        op = cur.u8()
        insn: DecodedInsn

        if op == 0x00:
            insn = DecodedInsn(pc, 1, op, "Nop", None, "nop")
        elif op == 0x01:
            insn = DecodedInsn(pc, 1, op, "AConstNull", None, "aconst_null")
        elif 0x02 <= op <= 0x08:
            v = op - 0x03
            insn = DecodedInsn(pc, 1, op, "PushInt", v, f"iconst_{'m1' if v == -1 else v}")
        elif op in (0x09, 0x0A):
            v = op - 0x09
            insn = DecodedInsn(pc, 1, op, "PushLong", v, f"lconst_{v}")
        elif 0x0B <= op <= 0x0D:
            insn = DecodedInsn(pc, 1, op, "PushFloat", op - 0x0B, f"fconst_{op - 0x0B}")
        elif op in (0x0E, 0x0F):
            insn = DecodedInsn(pc, 1, op, "PushDouble", op - 0x0E, f"dconst_{op - 0x0E}")
        elif op == 0x10:
            v = cur.i8()
            insn = DecodedInsn(pc, 2, op, "PushInt", v, f"bipush {v}")
        elif op == 0x11:
            v = cur.i16()
            insn = DecodedInsn(pc, 3, op, "PushInt", v, f"sipush {v}")
        elif op in (0x12, 0x13):
            cp_idx = cur.u8() if op == 0x12 else cur.u16()
            mnem = "ldc" if op == 0x12 else "ldc_w"
            tag, val = cls.cp_entry(cp_idx)
            if tag in ("Long", "Double"):
                raise InvalidClassFileError(f"{mnem} at pc {pc} references category-2 {tag} #{cp_idx}")
            if tag == "Integer":
                insn = DecodedInsn(pc, cur.pos - pc, op, "PushInt", val, f"{mnem} #{cp_idx}")
            elif tag == "Float":
                insn = DecodedInsn(pc, cur.pos - pc, op, "PushFloat", val, f"{mnem} #{cp_idx}")
            elif tag in ("String", "Class", "MethodType", "MethodHandle", "Dynamic"):
                if tag == "Dynamic":
                    _, d_desc = cls.cp_nat(val[1])
                    if d_desc in ("J", "D"):
                        raise InvalidClassFileError(f"{mnem} at pc {pc} references category-2 Dynamic #{cp_idx}")
                insn = DecodedInsn(pc, cur.pos - pc, op, "LdcObject", (tag, cp_idx), f"{mnem} #{cp_idx}")
            else:
                raise InvalidClassFileError(f"{mnem} at pc {pc} references non-loadable {tag} #{cp_idx}")
        elif op == 0x14:
            cp_idx = cur.u16()
            tag, val = cls.cp_entry(cp_idx)
            if tag == "Long":
                insn = DecodedInsn(pc, 3, op, "PushLong", val, f"ldc2_w #{cp_idx}")
            elif tag == "Double":
                insn = DecodedInsn(pc, 3, op, "PushDouble", val, f"ldc2_w #{cp_idx}")
            elif tag == "Dynamic":
                _, d_desc = cls.cp_nat(val[1])
                if d_desc not in ("J", "D"):
                    raise InvalidClassFileError(f"ldc2_w at pc {pc} references category-1 Dynamic #{cp_idx}")
                insn = DecodedInsn(pc, 3, op, "Ldc2Dynamic", cp_idx, f"ldc2_w #{cp_idx}")
            else:
                raise InvalidClassFileError(f"ldc2_w at pc {pc} references non-category-2 {tag} #{cp_idx}")
        elif 0x15 <= op <= 0x19:
            kind = ("Int", "Long", "Float", "Double", "Ref")[op - 0x15]
            slot = cur.u8()
            insn = DecodedInsn(pc, 2, op, "Load", (kind, slot), f"{kind[0].lower()}load {slot}")
        elif 0x1A <= op <= 0x2D:
            grp = (op - 0x1A) // 4
            slot = (op - 0x1A) % 4
            kind = ("Int", "Long", "Float", "Double", "Ref")[grp]
            insn = DecodedInsn(pc, 1, op, "Load", (kind, slot), f"{kind[0].lower()}load_{slot}")
        elif op in ARRAY_LOAD_KINDS:
            ak = ARRAY_LOAD_KINDS[op]
            insn = DecodedInsn(pc, 1, op, "ArrayLoad", ak, f"{ak.lower()}_aload")
        elif 0x36 <= op <= 0x3A:
            kind = ("Int", "Long", "Float", "Double", "Ref")[op - 0x36]
            slot = cur.u8()
            insn = DecodedInsn(pc, 2, op, "Store", (kind, slot), f"{kind[0].lower()}store {slot}")
        elif 0x3B <= op <= 0x4E:
            grp = (op - 0x3B) // 4
            slot = (op - 0x3B) % 4
            kind = ("Int", "Long", "Float", "Double", "Ref")[grp]
            insn = DecodedInsn(pc, 1, op, "Store", (kind, slot), f"{kind[0].lower()}store_{slot}")
        elif op in ARRAY_STORE_KINDS:
            ak = ARRAY_STORE_KINDS[op]
            insn = DecodedInsn(pc, 1, op, "ArrayStore", ak, f"{ak.lower()}_astore")
        elif op in STACK_OPS:
            sop = STACK_OPS[op]
            insn = DecodedInsn(pc, 1, op, "Stack", sop, sop.lower())
        elif 0x60 <= op <= 0x77:
            base_op, a_name = next((b, n) for b, n in reversed(ARITH_RANGES) if op >= b)
            k = KIND4_NAMES[op - base_op]
            insn = DecodedInsn(pc, 1, op, "Arith", (a_name, k), f"{k[0].lower()}{a_name.lower()}")
        elif op in BITWISE_OPS:
            a_name, k = BITWISE_OPS[op]
            insn = DecodedInsn(pc, 1, op, "Arith", (a_name, k), f"{k[0].lower()}{a_name.lower()}")
        elif op == 0x84:
            slot = cur.u8()
            delta = cur.i8()
            insn = DecodedInsn(pc, 3, op, "IInc", (slot, delta), f"iinc {slot}, {delta}")
        elif op in CONVERT_OPS:
            f_k, t_k = CONVERT_OPS[op]
            insn = DecodedInsn(pc, 1, op, "Convert", (f_k, t_k), f"{f_k[0].lower()}2{t_k[0].lower()}")
        elif op in CMP_OPS:
            ck, nan_mode = CMP_OPS[op]
            insn = DecodedInsn(pc, 1, op, "Cmp", (ck, nan_mode), f"{ck[0].lower()}cmp")
        elif 0x99 <= op <= 0x9E:
            cond = COND_NAMES[op - 0x99]
            dest = rel_target(pc, cur.i16())
            insn = DecodedInsn(pc, 3, op, "IfZero", (cond, dest), f"if{cond.lower()} {dest}", targets=(dest,))
        elif 0x9F <= op <= 0xA4:
            cond = COND_NAMES[op - 0x9F]
            dest = rel_target(pc, cur.i16())
            insn = DecodedInsn(pc, 3, op, "IfICmp", (cond, dest), f"if_icmp{cond.lower()} {dest}", targets=(dest,))
        elif op in (0xA5, 0xA6):
            eq = op == 0xA5
            dest = rel_target(pc, cur.i16())
            insn = DecodedInsn(pc, 3, op, "IfACmp", (eq, dest), f"if_acmp{'eq' if eq else 'ne'} {dest}", targets=(dest,))
        elif op == 0xA7:
            dest = rel_target(pc, cur.i16())
            insn = DecodedInsn(pc, 3, op, "Goto", dest, f"goto {dest}", targets=(dest,))
        elif op == 0xA8:
            dest = rel_target(pc, cur.i16())
            insn = DecodedInsn(pc, 3, op, "Jsr", dest, f"jsr {dest}", targets=(dest,))
        elif op == 0xA9:
            slot = cur.u8()
            insn = DecodedInsn(pc, 2, op, "Ret", slot, f"ret {slot}")
        elif op == 0xAA:
            while cur.pos % 4 != 0:
                cur.u8()
            default_dest = rel_target(pc, cur.i32())
            low = cur.i32()
            high = cur.i32()
            if high < low or high - low > 65536:
                raise InvalidClassFileError(f"invalid tableswitch range [{low}, {high}] at pc {pc}")
            t_list = [rel_target(pc, cur.i32()) for _ in range(high - low + 1)]
            insn = DecodedInsn(
                pc,
                cur.pos - pc,
                op,
                "TableSwitch",
                (default_dest, low, high, tuple(t_list)),
                "tableswitch",
                targets=(default_dest, *t_list),
            )
        elif op == 0xAB:
            while cur.pos % 4 != 0:
                cur.u8()
            default_dest = rel_target(pc, cur.i32())
            npairs = cur.i32()
            if npairs < 0 or npairs > 65536:
                raise InvalidClassFileError(f"invalid lookupswitch npairs {npairs} at pc {pc}")
            pairs = [(cur.i32(), rel_target(pc, cur.i32())) for _ in range(npairs)]
            insn = DecodedInsn(
                pc,
                cur.pos - pc,
                op,
                "LookupSwitch",
                (default_dest, tuple(pairs)),
                "lookupswitch",
                targets=(default_dest, *(d for _, d in pairs)),
            )
        elif op in RETURN_OPS:
            rk = RETURN_OPS[op]
            insn = DecodedInsn(pc, 1, op, "Return", rk, f"{rk[0].lower() if rk else ''}return")
        elif op in (0xB2, 0xB3, 0xB4, 0xB5):
            cp_idx = cur.u16()
            sym = cls.cp_fieldref(cp_idx)
            op_name = {0xB2: "GetStatic", 0xB3: "PutStatic", 0xB4: "GetField", 0xB5: "PutField"}[op]
            insn = DecodedInsn(pc, 3, op, op_name, sym, f"{op_name.lower()} #{cp_idx}")
        elif op in (0xB6, 0xB7, 0xB8):
            cp_idx = cur.u16()
            allow_if = op in (0xB7, 0xB8) and cls.major >= 52
            sym = cls.cp_methodref(cp_idx, allow_interface=allow_if)
            op_name = {0xB6: "InvokeVirtual", 0xB7: "InvokeSpecial", 0xB8: "InvokeStatic"}[op]
            insn = DecodedInsn(pc, 3, op, op_name, sym, f"{op_name.lower()} #{cp_idx}")
        elif op == 0xB9:
            cp_idx = cur.u16()
            count_byte = cur.u8()
            zero_byte = cur.u8()
            if count_byte == 0 or zero_byte != 0:
                raise InvalidClassFileError(f"malformed invokeinterface operands at pc {pc}")
            sym = cls.cp_methodref(cp_idx, allow_interface=True, require_interface=True)
            insn = DecodedInsn(pc, 5, op, "InvokeInterface", sym, f"invokeinterface #{cp_idx}")
        elif op == 0xBA:
            cp_idx = cur.u16()
            if cur.u16() != 0:
                raise InvalidClassFileError(f"non-zero invokedynamic reserved bytes at pc {pc}")
            etag, _ = cls.cp_entry(cp_idx)
            if etag != "InvokeDynamic":
                raise InvalidClassFileError(f"invokedynamic #{cp_idx} points to {etag}")
            insn = DecodedInsn(pc, 5, op, "InvokeDynamic", cp_idx, f"invokedynamic #{cp_idx}")
        elif op == 0xBB:
            cname = cls.cp_class(cur.u16())
            insn = DecodedInsn(pc, 3, op, "New", cname, f"new {cname}")
        elif op == 0xBC:
            atype = cur.u8()
            if atype not in NEWARRAY_TYPES:
                raise InvalidClassFileError(f"invalid newarray type {atype} at pc {pc}")
            insn = DecodedInsn(pc, 2, op, "NewArray", NEWARRAY_TYPES[atype], f"newarray {NEWARRAY_TYPES[atype]}")
        elif op == 0xBD:
            cname = cls.cp_class(cur.u16())
            insn = DecodedInsn(pc, 3, op, "ANewArray", cname, f"anewarray {cname}")
        elif op == 0xBE:
            insn = DecodedInsn(pc, 1, op, "ArrayLength", None, "arraylength")
        elif op == 0xBF:
            insn = DecodedInsn(pc, 1, op, "AThrow", None, "athrow")
        elif op == 0xC0:
            cname = cls.cp_class(cur.u16())
            insn = DecodedInsn(pc, 3, op, "CheckCast", cname, f"checkcast {cname}")
        elif op == 0xC1:
            cname = cls.cp_class(cur.u16())
            insn = DecodedInsn(pc, 3, op, "InstanceOf", cname, f"instanceof {cname}")
        elif op == 0xC2:
            insn = DecodedInsn(pc, 1, op, "MonitorEnter", None, "monitorenter")
        elif op == 0xC3:
            insn = DecodedInsn(pc, 1, op, "MonitorExit", None, "monitorexit")
        elif op == 0xC4:
            wop = cur.u8()
            slot = cur.u16()
            if 0x15 <= wop <= 0x19:
                kind = ("Int", "Long", "Float", "Double", "Ref")[wop - 0x15]
                insn = DecodedInsn(pc, 4, op, "Load", (kind, slot), f"wide {kind[0].lower()}load {slot}")
            elif 0x36 <= wop <= 0x3A:
                kind = ("Int", "Long", "Float", "Double", "Ref")[wop - 0x36]
                insn = DecodedInsn(pc, 4, op, "Store", (kind, slot), f"wide {kind[0].lower()}store {slot}")
            elif wop == 0x84:
                delta = cur.i16()
                insn = DecodedInsn(pc, 6, op, "IInc", (slot, delta), f"wide iinc {slot}, {delta}")
            elif wop == 0xA9:
                insn = DecodedInsn(pc, 4, op, "Ret", slot, f"wide ret {slot}")
            else:
                raise InvalidClassFileError(f"invalid wide sub-opcode {wop:#x} at pc {pc}")
        elif op == 0xC5:
            cname = cls.cp_class(cur.u16())
            dims = cur.u8()
            if dims == 0:
                raise InvalidClassFileError(f"multianewarray dims=0 at pc {pc}")
            insn = DecodedInsn(pc, 4, op, "MultiANewArray", (cname, dims), f"multianewarray {cname} {dims}")
        elif op in (0xC6, 0xC7):
            nonnull = op == 0xC7
            dest = rel_target(pc, cur.i16())
            insn = DecodedInsn(
                pc,
                3,
                op,
                "IfNullCheck",
                (nonnull, dest),
                f"if{'nonnull' if nonnull else 'null'} {dest}",
                targets=(dest,),
            )
        elif op == 0xC8:
            dest = rel_target(pc, cur.i32())
            insn = DecodedInsn(pc, 5, op, "Goto", dest, f"goto_w {dest}", targets=(dest,))
        elif op == 0xC9:
            dest = rel_target(pc, cur.i32())
            insn = DecodedInsn(pc, 5, op, "Jsr", dest, f"jsr_w {dest}", targets=(dest,))
        else:
            raise InvalidClassFileError(f"unknown JVM opcode {op:#x} at pc {pc} in {cls.name}.{method.name}")

        insns.append(insn)

    for insn in insns:
        for dest in insn.targets:
            if dest not in valid_pcs:
                raise InvalidClassFileError(
                    f"branch target {dest} from pc {insn.pc} lands mid-instruction in {cls.name}.{method.name}"
                )
    for ex in method.code.exception_table:
        if ex.start_pc not in valid_pcs or (ex.end_pc != len(raw) and ex.end_pc not in valid_pcs) or ex.handler_pc not in valid_pcs:
            raise InvalidClassFileError(
                f"exception table entry [{ex.start_pc}, {ex.end_pc}) -> {ex.handler_pc} lands mid-instruction"
            )
    return insns


# ---------------------------------------------------------------------------
# Class Hierarchy, Field Resolution & Independent Fragment / Frame Verifier
# ---------------------------------------------------------------------------


@dataclass(frozen=True, order=True)
class QualifiedField:
    declared_by: str
    name: str
    descriptor: str

    def to_dict(self) -> dict[str, str]:
        return {"declaredBy": self.declared_by, "name": self.name, "descriptor": self.descriptor}


class ApplicationHierarchy:
    def __init__(self, classes: dict[str, ParsedClass]):
        self.classes = classes

    def superclass_chain(self, name: str) -> list[ParsedClass]:
        chain: list[ParsedClass] = []
        seen: set[str] = set()
        cur: str | None = name
        while cur is not None and cur != "java/lang/Object":
            if cur in seen:
                raise InvalidClassFileError(f"cyclic inheritance involving {cur}")
            seen.add(cur)
            cls = self.classes.get(cur)
            if cls is None:
                raise UnsupportedFragmentError(
                    f"superclass {cur!r} of {name!r} is absent from supplied application classpath"
                )
            chain.append(cls)
            cur = cls.super_class
        return chain

    def is_subtype(self, sub: str, sup: str) -> bool:
        if sub == sup or sup == "java/lang/Object":
            return True
        cls = self.classes.get(sub)
        if cls is None:
            return False
        if cls.super_class and self.is_subtype(cls.super_class, sup):
            return True
        return any(self.is_subtype(iface, sup) for iface in cls.interfaces)

    def hides_fields(self, class_name: str) -> bool:
        seen_names: set[str] = set()
        for cls in self.superclass_chain(class_name):
            for f in cls.fields:
                if f.name in seen_names:
                    return True
                seen_names.add(f.name)
        return False

    def resolve_instance_field(self, receiver_class: str, sym: MemberSym) -> QualifiedField:
        if not self.is_subtype(receiver_class, sym.owner):
            raise UnsupportedFragmentError(
                f"getfield {sym.owner}.{sym.name}:{sym.descriptor} is not on receiver {receiver_class}"
            )
        for cls in self.superclass_chain(sym.owner):
            for f in cls.fields:
                if f.name == sym.name and f.descriptor == sym.descriptor:
                    if f.is_static:
                        raise UnsupportedFragmentError(
                            f"field {cls.name}.{f.name}:{f.descriptor} is static, read via getfield"
                        )
                    if f.is_volatile:
                        raise UnsupportedFragmentError(
                            f"field {cls.name}.{f.name}:{f.descriptor} is volatile (acquire semantics not preserved by parameter lifting)"
                        )
                    return QualifiedField(declared_by=cls.name, name=f.name, descriptor=f.descriptor)
        raise UnsupportedFragmentError(
            f"field {sym.owner}.{sym.name}:{sym.descriptor} not declared on supplied class hierarchy"
        )

    def find_method(self, owner: str, name: str, descriptor: str) -> tuple[ParsedClass, MethodInfo] | None:
        if owner not in self.classes:
            return None
        for cls in self.superclass_chain(owner):
            for m in cls.methods:
                if m.name == name and m.descriptor == descriptor:
                    return cls, m
        return None


def _check_supported_signature(params: list[str], ret: str, where: str) -> None:
    for p in params:
        if p in ("F", "D"):
            raise UnsupportedFragmentError(f"{where} has floating-point parameter {p}")
        if p not in NON_FLOAT_PRIMS:
            raise UnsupportedFragmentError(f"{where} takes non-primitive parameter {p}")
    if ret == "V":
        raise UnsupportedFragmentError(f"{where} returns void")
    if ret in ("F", "D"):
        raise UnsupportedFragmentError(f"{where} returns floating-point {ret}")
    if ret not in NON_FLOAT_PRIMS:
        raise UnsupportedFragmentError(f"{where} returns non-primitive {ret}")


def _check_supported_field_type(qf: QualifiedField) -> None:
    d = qf.descriptor
    if d in NON_FLOAT_PRIMS:
        return
    if d.startswith("[") and not d.startswith("[["):
        elem = d[1:]
        if elem in NON_FLOAT_PRIMS:
            return
        if elem in ("F", "D"):
            raise UnsupportedFragmentError(f"reads floating-point array field {qf.declared_by}.{qf.name}:{d}")
        raise UnsupportedFragmentError(f"reads reference array field {qf.declared_by}.{qf.name}:{d}")
    if d.startswith("[["):
        raise UnsupportedFragmentError(f"reads multi-dimensional array field {qf.declared_by}.{qf.name}:{d}")
    if d in ("F", "D"):
        raise UnsupportedFragmentError(f"reads floating-point field {qf.declared_by}.{qf.name}:{d}")
    raise UnsupportedFragmentError(f"reads object reference field {qf.declared_by}.{qf.name}:{d}")


# Frame verification tags:
#   ("Int",)
#   ("LongLo",) and ("LongHi",)  -- two adjacent stack or local slots for 64-bit long
#   ("Receiver",)                -- original local 0 / transient before getfield
#   ("Array", QualifiedField)    -- 1D primitive array read from a specific receiver field
#   ("Unset",)                   -- uninitialized or invalidated local slot
Tag = tuple[Any, ...]


def verify_method_frames(
    *,
    cls: ParsedClass,
    method: MethodInfo,
    insns: list[DecodedInsn],
    initial_locals: list[Tag],
    hierarchy: ApplicationHierarchy | None,
    receiver_class: str | None,
    is_lifted: bool,
) -> dict[int, tuple[Tag, ...]]:
    """Abstract dataflow verifier over stack and local slots for every reachable instruction."""
    assert method.code is not None
    max_stack = method.code.max_stack
    max_locals = method.code.max_locals
    if len(initial_locals) > max_locals:
        err_cls = LiftMismatchError if is_lifted else UnsupportedFragmentError
        if is_lifted:
            raise LiftMismatchError("max_locals", f"lifted max_locals={max_locals} smaller than entry slots {len(initial_locals)}")
        raise err_cls(f"max_locals={max_locals} smaller than entry slots {len(initial_locals)}")

    locals0 = list(initial_locals) + [("Unset",)] * (max_locals - len(initial_locals))
    pc_to_idx = {insn.pc: idx for idx, insn in enumerate(insns)}
    _, ret_desc = parse_method_descriptor(method.descriptor)
    expected_ret_kind = type_kind(ret_desc)

    frames: list[tuple[list[Tag], list[Tag]] | None] = [None] * len(insns)
    frames[0] = ([], locals0)
    work = [0]

    def fail(idx: int, msg: str) -> None:
        ins = insns[idx]
        if is_lifted:
            raise LiftMismatchError(
                "frame_type_or_bounds",
                msg,
                lifted_pc=ins.pc,
                lifted_insn=ins.describe(),
            )
        raise UnsupportedFragmentError(msg, pc=ins.pc, mnemonic=ins.describe())

    while work:
        idx = work.pop()
        cur_frame = frames[idx]
        assert cur_frame is not None
        stk = list(cur_frame[0])
        loc = list(cur_frame[1])
        ins = insns[idx]

        def push_tag(t: Tag) -> None:
            stk.append(t)
            if len(stk) > max_stack:
                fail(idx, f"operand stack height {len(stk)} exceeds max_stack={max_stack}")

        def push_int() -> None:
            push_tag(("Int",))

        def push_long() -> None:
            push_tag(("LongLo",))
            push_tag(("LongHi",))

        def pop_any() -> Tag:
            if not stk:
                fail(idx, "operand stack underflow")
            return stk.pop()

        def pop_int_word(role: str = "int operand") -> None:
            t = pop_any()
            if t != ("Int",):
                fail(idx, f"expected Int on stack for {role}, got {t}")

        def pop_long_words(role: str = "long operand") -> None:
            hi = pop_any()
            lo = pop_any()
            if lo != ("LongLo",) or hi != ("LongHi",):
                fail(idx, f"expected 2-slot Long on stack for {role}, got ({lo}, {hi})")

        def write_local(slot: int, tags: list[Tag]) -> None:
            if slot < 0 or slot + len(tags) > max_locals:
                fail(idx, f"local write at slot {slot}..{slot + len(tags)} exceeds max_locals={max_locals}")
            # Clobbering half of an existing 2-slot long invalidates its partner slot!
            if loc[slot] == ("LongHi",) and slot - 1 >= 0 and loc[slot - 1] == ("LongLo",):
                loc[slot - 1] = ("Unset",)
            end_last = slot + len(tags) - 1
            if loc[end_last] == ("LongLo",) and end_last + 1 < max_locals and loc[end_last + 1] == ("LongHi",):
                loc[end_last + 1] = ("Unset",)
            for off, t in enumerate(tags):
                loc[slot + off] = t

        fallthrough = True
        op = ins.op
        arg = ins.arg

        if op == "Nop":
            pass
        elif op == "PushInt":
            push_int()
        elif op == "PushLong":
            push_long()
        elif op == "Load":
            k, slot = arg
            width = 2 if k == "Long" else 1
            if slot < 0 or slot + width > max_locals:
                fail(idx, f"local load {k} at slot {slot} exceeds max_locals={max_locals}")
            if k == "Int":
                if loc[slot] != ("Int",):
                    fail(idx, f"iload slot {slot} holds {loc[slot]}, expected Int")
                push_int()
            elif k == "Long":
                if loc[slot] != ("LongLo",) or loc[slot + 1] != ("LongHi",):
                    fail(idx, f"lload slots {slot}..{slot + 1} hold ({loc[slot]}, {loc[slot + 1]}), expected Long")
                push_long()
            elif k == "Ref":
                t = loc[slot]
                if t[0] not in ("Receiver", "Array"):
                    fail(idx, f"aload slot {slot} holds {t}, expected Receiver or Receiver-field Array")
                push_tag(t)
            else:
                fail(idx, f"unsupported load kind {k}")
        elif op == "Store":
            k, slot = arg
            if k == "Int":
                pop_int_word("istore")
                write_local(slot, [("Int",)])
            elif k == "Long":
                pop_long_words("lstore")
                write_local(slot, [("LongLo",), ("LongHi",)])
            elif k == "Ref":
                t = pop_any()
                if t[0] != "Array":
                    fail(idx, f"astore slot {slot} stores {t}; only receiver-field primitive arrays may be stored")
                write_local(slot, [t])
            else:
                fail(idx, f"unsupported store kind {k}")
        elif op == "IInc":
            slot, _ = arg
            if slot < 0 or slot >= max_locals or loc[slot] != ("Int",):
                fail(idx, f"iinc slot {slot} does not hold Int")
        elif op == "GetField":
            if is_lifted or hierarchy is None or receiver_class is None:
                fail(idx, "lifted static method must not execute getfield")
            recv = pop_any()
            if recv != ("Receiver",):
                fail(idx, f"getfield receiver is {recv}, expected Receiver from local 0")
            qf = hierarchy.resolve_instance_field(receiver_class, arg)
            _check_supported_field_type(qf)
            if qf.descriptor.startswith("["):
                push_tag(("Array", qf))
            elif qf.descriptor == "J":
                push_long()
            else:
                push_int()
        elif op == "ArrayLength":
            arr = pop_any()
            if arr[0] != "Array":
                fail(idx, f"arraylength on non-field-array {arr}")
            push_int()
        elif op == "ArrayLoad":
            pop_int_word("array index")
            arr = pop_any()
            if arr[0] != "Array":
                fail(idx, f"array load {arg} on non-field-array {arr}")
            qf: QualifiedField = arr[1]
            elem = qf.descriptor[1:]
            ok_elem = (
                (arg == "Int" and elem == "I")
                or (arg == "Long" and elem == "J")
                or (arg == "Byte" and elem in ("B", "Z"))
                or (arg == "Char" and elem == "C")
                or (arg == "Short" and elem == "S")
            )
            if not ok_elem:
                fail(idx, f"array load {arg} mismatches field {qf.declared_by}.{qf.name}:{qf.descriptor}")
            if arg == "Long":
                push_long()
            else:
                push_int()
        elif op == "Arith":
            a_name, k = arg
            if k not in ("Int", "Long"):
                fail(idx, f"unsupported arithmetic kind {k}")
            pop_fn = pop_long_words if k == "Long" else pop_int_word
            if a_name == "Neg":
                pop_fn(a_name)
            elif a_name in ("Shl", "Shr", "Ushr"):
                pop_int_word(f"{a_name} shift amount")
                pop_fn(f"{a_name} value")
            else:
                pop_fn(f"{a_name} rhs")
                pop_fn(f"{a_name} lhs")
            if k == "Long":
                push_long()
            else:
                push_int()
        elif op == "Convert":
            f_k, t_k = arg
            if f_k == "Int" and t_k == "Long":
                pop_int_word("i2l")
                push_long()
            elif f_k == "Long" and t_k == "Int":
                pop_long_words("l2i")
                push_int()
            elif f_k == "Int" and t_k in ("Byte", "Char", "Short"):
                pop_int_word(f"i2{t_k[0].lower()}")
                push_int()
            else:
                fail(idx, f"unsupported conversion {f_k} -> {t_k}")
        elif op == "Cmp":
            ck, _ = arg
            if ck != "Long":
                fail(idx, f"unsupported comparison kind {ck}")
            pop_long_words("lcmp rhs")
            pop_long_words("lcmp lhs")
            push_int()
        elif op == "IfZero":
            pop_int_word("if<cond>")
        elif op == "IfICmp":
            pop_int_word("if_icmp rhs")
            pop_int_word("if_icmp lhs")
        elif op == "Goto":
            fallthrough = False
        elif op == "Return":
            if arg != expected_ret_kind:
                fail(idx, f"return kind {arg} mismatches method return kind {expected_ret_kind}")
            if arg == "Long":
                pop_long_words("lreturn")
            elif arg == "Int":
                pop_int_word("ireturn")
            else:
                fail(idx, f"unsupported return kind {arg}")
            fallthrough = False
        elif op == "InvokeStatic":
            sym: MemberSym = arg
            c_params, c_ret = parse_method_descriptor(sym.descriptor)
            for p_desc in reversed(c_params):
                if p_desc == "J":
                    pop_long_words(f"arg to {sym.owner}.{sym.name}")
                elif p_desc in NON_FLOAT_PRIMS:
                    pop_int_word(f"arg to {sym.owner}.{sym.name}")
                else:
                    fail(idx, f"unsupported static call parameter {p_desc}")
            if c_ret == "J":
                push_long()
            elif c_ret in NON_FLOAT_PRIMS:
                push_int()
            else:
                fail(idx, f"unsupported static call return {c_ret}")
        elif op == "Stack":
            sop = arg
            if sop == "Pop":
                t = pop_any()
                if t in (("LongLo",), ("LongHi",)):
                    fail(idx, "pop splits 2-slot Long")
            elif sop == "Pop2":
                t1 = pop_any()
                t2 = pop_any()
                if t1 == ("LongHi",):
                    if t2 != ("LongLo",):
                        fail(idx, "malformed pop2 on Long")
                elif t1 in (("LongLo",),) or t2 in (("LongLo",), ("LongHi",)):
                    fail(idx, "pop2 splits 2-slot Long")
            elif sop == "Dup":
                t = pop_any()
                if t in (("LongLo",), ("LongHi",)):
                    fail(idx, "dup on category-2 Long")
                push_tag(t)
                push_tag(t)
            elif sop == "Dup2":
                t1 = pop_any()
                t2 = pop_any()
                if t1 == ("LongHi",) and t2 == ("LongLo",):
                    push_tag(t2)
                    push_tag(t1)
                    push_tag(t2)
                    push_tag(t1)
                elif t1 not in (("LongLo",), ("LongHi",)) and t2 not in (("LongLo",), ("LongHi",)):
                    push_tag(t2)
                    push_tag(t1)
                    push_tag(t2)
                    push_tag(t1)
                else:
                    fail(idx, "dup2 splits 2-slot Long")
            elif sop == "DupX1":
                t1 = pop_any()
                t2 = pop_any()
                if any(x in (("LongLo",), ("LongHi",)) for x in (t1, t2)):
                    fail(idx, "dup_x1 on category-2 Long")
                push_tag(t1)
                push_tag(t2)
                push_tag(t1)
            elif sop == "DupX2":
                t1 = pop_any()
                t2 = pop_any()
                t3 = pop_any()
                if t1 in (("LongLo",), ("LongHi",)):
                    fail(idx, "dup_x2 top is category-2")
                if t2 == ("LongHi",) and t3 != ("LongLo",):
                    fail(idx, "dup_x2 broken Long")
                push_tag(t1)
                push_tag(t3)
                push_tag(t2)
                push_tag(t1)
            elif sop == "Dup2X1":
                t1 = pop_any()
                t2 = pop_any()
                t3 = pop_any()
                if t3 in (("LongLo",), ("LongHi",)):
                    fail(idx, "dup2_x1 under is category-2")
                push_tag(t2)
                push_tag(t1)
                push_tag(t3)
                push_tag(t2)
                push_tag(t1)
            elif sop == "Dup2X2":
                t1 = pop_any()
                t2 = pop_any()
                t3 = pop_any()
                t4 = pop_any()
                push_tag(t2)
                push_tag(t1)
                push_tag(t4)
                push_tag(t3)
                push_tag(t2)
                push_tag(t1)
            elif sop == "Swap":
                t1 = pop_any()
                t2 = pop_any()
                if any(x in (("LongLo",), ("LongHi",)) for x in (t1, t2)):
                    fail(idx, "swap on category-2 Long")
                push_tag(t1)
                push_tag(t2)
        else:
            fail(idx, f"unsupported instruction {op}")

        succs = [pc_to_idx[t] for t in ins.targets]
        if fallthrough:
            if idx + 1 >= len(insns):
                fail(idx, "execution can fall off the end of method bytecode")
            succs.append(idx + 1)

        for s_idx in succs:
            existing = frames[s_idx]
            if existing is None:
                frames[s_idx] = (list(stk), list(loc))
                work.append(s_idx)
            else:
                old_stk, old_loc = existing
                if len(old_stk) != len(stk):
                    fail(s_idx, f"inconsistent operand stack heights {len(old_stk)} vs {len(stk)} at join")
                for a, b in zip(old_stk, stk):
                    if a != b:
                        fail(s_idx, f"incompatible stack values {a} vs {b} at control-flow join")
                merged_loc = [a if a == b else ("Unset",) for a, b in zip(old_loc, loc)]
                # Ensure orphaned LongLo/LongHi halves after join mismatch become Unset!
                for li in range(len(merged_loc)):
                    if merged_loc[li] == ("LongLo",) and (li + 1 >= len(merged_loc) or merged_loc[li + 1] != ("LongHi",)):
                        merged_loc[li] = ("Unset",)
                    elif merged_loc[li] == ("LongHi",) and (li - 1 < 0 or merged_loc[li - 1] != ("LongLo",)):
                        merged_loc[li] = ("Unset",)
                if merged_loc != old_loc:
                    frames[s_idx] = (old_stk, merged_loc)
                    work.append(s_idx)

    return {insns[i].pc: tuple(frames[i][0]) for i in range(len(insns)) if frames[i] is not None}  # type: ignore[index]


# ---------------------------------------------------------------------------
# Original Fragment Analysis & Step-by-Step Translation Validation
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LogicalStep:
    step_index: int
    entry_pc: int
    byte_span: int
    kind: str
    operand: Any
    raw_insns: tuple[DecodedInsn, ...]

    def mnemonic(self) -> str:
        return "; ".join(i.describe() for i in self.raw_insns)


def _is_nonzero_const_insn(ins: DecodedInsn, expected_kind: str) -> bool:
    if expected_kind == "Int" and ins.op == "PushInt":
        return int(ins.arg) != 0
    if expected_kind == "Long" and ins.op == "PushLong":
        return int(ins.arg) != 0
    return False


def _validate_static_callee(
    hierarchy: ApplicationHierarchy,
    sym: MemberSym,
    call_stack: list[tuple[str, str, str]],
    verified_callees: set[tuple[str, str, str]],
) -> tuple[str, str, str]:
    if (sym.owner, sym.name, sym.descriptor) in APPROVED_JDK_PURE_STATIC_METHODS:
        c_params, c_ret = parse_method_descriptor(sym.descriptor)
        _check_supported_signature(c_params, c_ret, f"JDK arithmetic callee {sym.owner}.{sym.name}")
        return (sym.owner, sym.name, sym.descriptor)

    found = hierarchy.find_method(sym.owner, sym.name, sym.descriptor)
    if found is None:
        raise UnsupportedFragmentError(
            f"calls {sym.owner}.{sym.name}{sym.descriptor}, which is outside application classes and allowlisted pure JDK methods"
        )
    decl_cls, decl_m = found
    declared_id = (decl_cls.name, decl_m.name, decl_m.descriptor)
    if declared_id in call_stack:
        raise UnsupportedFragmentError(f"recursive static call cycle reaching {decl_cls.name}.{decl_m.name}{decl_m.descriptor}")
    if decl_cls.is_interface or not decl_m.is_static or decl_m.is_native or decl_m.is_abstract or decl_m.is_synchronized:
        raise UnsupportedFragmentError(
            f"callee {decl_cls.name}.{decl_m.name}{decl_m.descriptor} is not a plain concrete static class method"
        )
    for anc in hierarchy.superclass_chain(decl_cls.name):
        if any(m.name == "<clinit>" for m in anc.methods):
            raise UnsupportedFragmentError(
                f"callee {decl_cls.name}.{decl_m.name} depends on class {anc.name} with a <clinit> static initializer"
            )
    c_params, c_ret = parse_method_descriptor(decl_m.descriptor)
    _check_supported_signature(c_params, c_ret, f"callee {decl_cls.name}.{decl_m.name}")
    if declared_id in verified_callees:
        return declared_id

    assert decl_m.code is not None
    if decl_m.code.exception_table:
        raise UnsupportedFragmentError(f"callee {decl_cls.name}.{decl_m.name} has an exception handler")
    c_insns = decode_method_bytecode(decl_cls, decl_m)
    c_targets = {t for ins in c_insns for t in ins.targets}

    for idx, ins in enumerate(c_insns):
        _check_common_insn_fragment(
            cls=decl_cls,
            insns=c_insns,
            idx=idx,
            targets=c_targets,
            root=False,
            hierarchy=hierarchy,
            call_stack=[*call_stack, declared_id],
            verified_callees=verified_callees,
        )

    init_loc: list[Tag] = []
    for p in c_params:
        if p == "J":
            init_loc.extend([("LongLo",), ("LongHi",)])
        else:
            init_loc.append(("Int",))
    verify_method_frames(
        cls=decl_cls,
        method=decl_m,
        insns=c_insns,
        initial_locals=init_loc,
        hierarchy=None,
        receiver_class=None,
        is_lifted=False,
    )
    verified_callees.add(declared_id)
    return declared_id


def _check_common_insn_fragment(
    *,
    cls: ParsedClass,
    insns: list[DecodedInsn],
    idx: int,
    targets: set[int],
    root: bool,
    hierarchy: ApplicationHierarchy,
    call_stack: list[tuple[str, str, str]],
    verified_callees: set[tuple[str, str, str]],
) -> None:
    ins = insns[idx]
    op = ins.op
    arg = ins.arg

    if op in (
        "AConstNull",
        "PushFloat",
        "PushDouble",
        "LdcObject",
        "Ldc2Dynamic",
        "ArrayStore",
        "IfACmp",
        "IfNullCheck",
        "Jsr",
        "Ret",
        "TableSwitch",
        "LookupSwitch",
        "GetStatic",
        "PutStatic",
        "PutField",
        "InvokeVirtual",
        "InvokeSpecial",
        "InvokeInterface",
        "InvokeDynamic",
        "New",
        "NewArray",
        "ANewArray",
        "MultiANewArray",
        "AThrow",
        "CheckCast",
        "InstanceOf",
        "MonitorEnter",
        "MonitorExit",
    ):
        raise UnsupportedFragmentError(f"unsupported instruction {op} ({ins.encoding_note})", pc=ins.pc, mnemonic=ins.describe())

    if op in ("Load", "Store"):
        k, slot = arg
        if k in ("Float", "Double"):
            raise UnsupportedFragmentError(f"floating-point {op.lower()} at pc {ins.pc}", pc=ins.pc, mnemonic=ins.describe())
        if k == "Ref":
            if not root:
                raise UnsupportedFragmentError(f"static callee handles a reference at pc {ins.pc}", pc=ins.pc, mnemonic=ins.describe())
            if op == "Store" and slot == 0:
                raise UnsupportedFragmentError("overwrites receiver local slot 0", pc=ins.pc, mnemonic=ins.describe())
        elif root and slot == 0:
            raise UnsupportedFragmentError("reuses receiver local slot 0 for a primitive", pc=ins.pc, mnemonic=ins.describe())
    elif op == "IInc":
        slot, _ = arg
        if root and slot == 0:
            raise UnsupportedFragmentError("increments receiver local slot 0", pc=ins.pc, mnemonic=ins.describe())
    elif op == "ArrayLength":
        if not root:
            raise UnsupportedFragmentError("static callee executes arraylength", pc=ins.pc, mnemonic=ins.describe())
    elif op == "ArrayLoad":
        if not root:
            raise UnsupportedFragmentError("static callee executes array load", pc=ins.pc, mnemonic=ins.describe())
        if arg in ("Float", "Double", "Ref"):
            raise UnsupportedFragmentError(f"unsupported array load kind {arg}", pc=ins.pc, mnemonic=ins.describe())
    elif op == "Arith":
        a_name, k = arg
        if k in ("Float", "Double"):
            raise UnsupportedFragmentError(f"floating-point arithmetic {a_name}", pc=ins.pc, mnemonic=ins.describe())
        if a_name in ("Div", "Rem"):
            if idx == 0 or ins.pc in targets or not _is_nonzero_const_insn(insns[idx - 1], k):
                raise UnsupportedFragmentError(
                    f"{k.lower()} {a_name.lower()} divisor is not an unbranched non-zero constant (may throw ArithmeticException)",
                    pc=ins.pc,
                    mnemonic=ins.describe(),
                )
    elif op == "Convert":
        f_k, t_k = arg
        if f_k in ("Float", "Double") or t_k in ("Float", "Double"):
            raise UnsupportedFragmentError(f"floating-point conversion {f_k}->{t_k}", pc=ins.pc, mnemonic=ins.describe())
    elif op == "Cmp":
        ck, _ = arg
        if ck != "Long":
            raise UnsupportedFragmentError(f"floating-point comparison {ck}", pc=ins.pc, mnemonic=ins.describe())
    elif op == "Return":
        if arg not in ("Int", "Long"):
            raise UnsupportedFragmentError(f"unsupported return kind {arg}", pc=ins.pc, mnemonic=ins.describe())
    elif op == "InvokeStatic":
        _validate_static_callee(hierarchy, arg, call_stack, verified_callees)


def analyze_original_and_build_steps(
    hierarchy: ApplicationHierarchy,
    target_owner: str,
    target_name: str,
    target_desc: str,
) -> dict[str, Any]:
    found = hierarchy.find_method(target_owner, target_name, target_desc)
    if found is None:
        raise UnsupportedFragmentError(f"target method {target_owner}.{target_name}{target_desc} not found on classpath")
    orig_cls, orig_m = found
    if orig_cls.is_interface or (orig_cls.access & ACC_ANNOTATION):
        raise UnsupportedFragmentError(f"declaring class {orig_cls.name} is an interface")
    if orig_m.is_static:
        raise UnsupportedFragmentError(f"{orig_cls.name}.{target_name}{target_desc} is already static")
    if orig_m.is_native or orig_m.is_abstract:
        raise UnsupportedFragmentError(f"{orig_cls.name}.{target_name}{target_desc} has no bytecode")
    if orig_m.is_synchronized:
        raise UnsupportedFragmentError(f"{orig_cls.name}.{target_name}{target_desc} is synchronized")

    orig_params, orig_ret = parse_method_descriptor(orig_m.descriptor)
    _check_supported_signature(orig_params, orig_ret, f"{orig_cls.name}.{orig_m.name}")

    # Check sealed / subclass override safety on supplied classpath.
    if not (orig_m.is_private or orig_m.is_final or orig_cls.is_final):
        for sub_n in orig_cls.permitted_subclasses:
            if sub_n not in hierarchy.classes:
                raise UnsupportedFragmentError(f"permitted subclass {sub_n} of sealed {orig_cls.name} missing from classpath")
        for cand_name, cand_cls in sorted(hierarchy.classes.items()):
            if cand_name == orig_cls.name:
                continue
            if hierarchy.is_subtype(cand_name, orig_cls.name):
                for cm in cand_cls.methods:
                    if cm.name == orig_m.name and cm.descriptor == orig_m.descriptor and not cm.is_static and not cm.is_private:
                        raise UnsupportedFragmentError(
                            f"subclass {cand_name} overrides {orig_cls.name}.{orig_m.name}{orig_m.descriptor}"
                        )

    if hierarchy.hides_fields(orig_cls.name):
        raise UnsupportedFragmentError(f"class hierarchy of {orig_cls.name} hides fields by name")

    assert orig_m.code is not None
    if orig_m.code.exception_table:
        raise UnsupportedFragmentError(f"{orig_cls.name}.{orig_m.name} has an exception handler")

    orig_insns = decode_method_bytecode(orig_cls, orig_m)
    orig_targets = {t for ins in orig_insns for t in ins.targets}

    derived_reads_in_order: list[QualifiedField] = []
    direct_callees: list[MemberSym] = []
    verified_callees: set[tuple[str, str, str]] = set()
    root_id = (orig_cls.name, orig_m.name, orig_m.descriptor)

    steps: list[LogicalStep] = []
    pc_to_step: dict[int, int] = {}
    i = 0
    while i < len(orig_insns):
        ins = orig_insns[i]
        if ins.op == "Load" and ins.arg == ("Ref", 0):
            if i + 1 >= len(orig_insns) or orig_insns[i + 1].op != "GetField":
                raise UnsupportedFragmentError(
                    "receiver local 0 loaded without an immediately consuming getfield",
                    pc=ins.pc,
                    mnemonic=ins.describe(),
                )
            gf_ins = orig_insns[i + 1]
            if gf_ins.pc in orig_targets:
                raise UnsupportedFragmentError(
                    "control flow branches directly into getfield after aload_0",
                    pc=gf_ins.pc,
                    mnemonic=gf_ins.describe(),
                )
            qf = hierarchy.resolve_instance_field(orig_cls.name, gf_ins.arg)
            _check_supported_field_type(qf)
            derived_reads_in_order.append(qf)
            s_idx = len(steps)
            pc_to_step[ins.pc] = s_idx
            steps.append(
                LogicalStep(
                    step_index=s_idx,
                    entry_pc=ins.pc,
                    byte_span=ins.length + gf_ins.length,
                    kind="ReadReceiverField",
                    operand=qf,
                    raw_insns=(ins, gf_ins),
                )
            )
            i += 2
            continue

        if ins.op == "GetField":
            raise UnsupportedFragmentError(
                "getfield is not preceded by aload_0 (reads field of non-receiver reference)",
                pc=ins.pc,
                mnemonic=ins.describe(),
            )

        _check_common_insn_fragment(
            cls=orig_cls,
            insns=orig_insns,
            idx=i,
            targets=orig_targets,
            root=True,
            hierarchy=hierarchy,
            call_stack=[root_id],
            verified_callees=verified_callees,
        )
        if ins.op == "InvokeStatic":
            direct_callees.append(ins.arg)

        s_idx = len(steps)
        pc_to_step[ins.pc] = s_idx
        steps.append(
            LogicalStep(
                step_index=s_idx,
                entry_pc=ins.pc,
                byte_span=ins.length,
                kind=ins.op,
                operand=ins.arg,
                raw_insns=(ins,),
            )
        )
        i += 1

    # Verify initial frame types & full path dataflow on the original method.
    init_locals: list[Tag] = [("Receiver",)]
    for p in orig_params:
        if p == "J":
            init_locals.extend([("LongLo",), ("LongHi",)])
        else:
            init_locals.append(("Int",))
    orig_stack_at_pc = verify_method_frames(
        cls=orig_cls,
        method=orig_m,
        insns=orig_insns,
        initial_locals=init_locals,
        hierarchy=hierarchy,
        receiver_class=orig_cls.name,
        is_lifted=False,
    )

    unique_reads = sorted(set(derived_reads_in_order))
    return {
        "orig_cls": orig_cls,
        "orig_m": orig_m,
        "orig_params": orig_params,
        "orig_ret": orig_ret,
        "orig_insns": orig_insns,
        "orig_steps": steps,
        "orig_pc_to_step": pc_to_step,
        "orig_stack_at_pc": orig_stack_at_pc,
        "derived_reads": unique_reads,
        "derived_read_occurrences": len(derived_reads_in_order),
        "direct_callees": direct_callees,
    }


def _check_direct_callee_accessibility_from_lifted(
    hierarchy: ApplicationHierarchy,
    lifted_class_name: str,
    direct_callees: list[MemberSym],
) -> None:
    lifted_pkg = package_of(lifted_class_name)
    for sym in direct_callees:
        if (sym.owner, sym.name, sym.descriptor) in APPROVED_JDK_PURE_STATIC_METHODS:
            continue
        found = hierarchy.find_method(sym.owner, sym.name, sym.descriptor)
        assert found is not None
        decl_cls, decl_m = found
        same_pkg = package_of(decl_cls.name) == lifted_pkg
        accessible = (decl_m.is_public and decl_cls.is_public) or (same_pkg and not decl_m.is_private)
        if not accessible:
            raise LiftMismatchError(
                "callee_accessibility",
                f"lifted class {lifted_class_name} cannot access static callee {decl_cls.name}.{decl_m.name}{decl_m.descriptor}",
            )


def validate_pair(
    *,
    original_class_bytes_list: list[bytes],
    lifted_class_bytes: bytes,
    request: dict[str, Any],
    verify_pins: bool = True,
) -> dict[str, Any]:
    """Run full independent validation and return a structured machine-readable verdict dict."""
    target = request["targetMethod"]
    target_owner = target["owner"]
    target_name = target["name"]
    target_desc = target["descriptor"]
    lifted_spec = request["liftedMethod"]
    req_lifted_owner = lifted_spec["owner"]
    req_lifted_name = lifted_spec["name"]
    req_lifted_desc = lifted_spec.get("descriptor")

    try:
        # 1. Parse all supplied original application classes and the lifted class via independent decoder.
        parsed_originals: dict[str, ParsedClass] = {}
        orig_digests: dict[str, str] = {}
        for idx, blob in enumerate(original_class_bytes_list):
            pcls = parse_class_bytes(blob, f"original[{idx}]")
            if pcls.name in parsed_originals:
                raise InvalidClassFileError(f"duplicate class definition for {pcls.name} in original classpath")
            parsed_originals[pcls.name] = pcls
            orig_digests[pcls.name] = pcls.sha256

        lifted_cls = parse_class_bytes(lifted_class_bytes, "liftedClass")

        # Decode every method in lifted_cls up front so malformed bytecode anywhere in lifted_cls is caught as invalid_classfile.
        for lm in lifted_cls.methods:
            if lm.code is not None:
                _ = decode_method_bytecode(lifted_cls, lm)

        # 2. Verify caller-owned artifact & tool/source provenance pins without inferring missing values.
        pins_checked = False
        if verify_pins:
            pins = request.get("pins")
            if not pins or not isinstance(pins, dict):
                raise LiftMismatchError("missing_pin", "request.pins must be a non-empty object unless --skip-pins is set")
            exp_orig = pins.get("originalClassSha256ByInternalName")
            if not exp_orig or not isinstance(exp_orig, dict):
                raise LiftMismatchError("missing_pin", "request.pins missing originalClassSha256ByInternalName")
            for cname in sorted(set(orig_digests) | set(exp_orig)):
                if cname not in exp_orig or not exp_orig[cname]:
                    raise LiftMismatchError(
                        "missing_pin",
                        f"supplied original class {cname} is missing from request.pins.originalClassSha256ByInternalName",
                    )
                if cname not in orig_digests or orig_digests[cname] != exp_orig[cname]:
                    raise LiftMismatchError(
                        "source_pin_mismatch",
                        f"original class {cname} sha256 {orig_digests.get(cname)} != pinned {exp_orig[cname]}",
                    )
            exp_lift_sha = pins.get("liftedClassSha256")
            if not exp_lift_sha or not isinstance(exp_lift_sha, str):
                raise LiftMismatchError("missing_pin", "request.pins missing liftedClassSha256")
            if lifted_cls.sha256 != exp_lift_sha:
                raise LiftMismatchError(
                    "lifted_pin_mismatch",
                    f"lifted class sha256 {lifted_cls.sha256} != pinned {exp_lift_sha}",
                )
            for req_meta_key in ("javaSourceSha256", "producerRustFiles", "toolIdentities"):
                meta_block = pins.get(req_meta_key)
                if not meta_block or not isinstance(meta_block, dict):
                    raise LiftMismatchError("missing_pin", f"request.pins missing required {req_meta_key}")
                for k, v in meta_block.items():
                    if not v or not isinstance(v, str):
                        raise LiftMismatchError("missing_pin", f"empty pin value for {req_meta_key}.{k}")
            pins_checked = True

        # 3. Analyze original method fragment and derive receiver field read footprint independently.
        hierarchy = ApplicationHierarchy(parsed_originals)
        orig_analysis = analyze_original_and_build_steps(hierarchy, target_owner, target_name, target_desc)
        orig_cls: ParsedClass = orig_analysis["orig_cls"]
        orig_m: MethodInfo = orig_analysis["orig_m"]
        orig_params: list[str] = orig_analysis["orig_params"]
        orig_ret: str = orig_analysis["orig_ret"]
        orig_insns: list[DecodedInsn] = orig_analysis["orig_insns"]
        orig_steps: list[LogicalStep] = orig_analysis["orig_steps"]
        orig_pc_to_step: dict[int, int] = orig_analysis["orig_pc_to_step"]
        orig_stack_at_pc: dict[int, tuple[Tag, ...]] = orig_analysis["orig_stack_at_pc"]
        derived_reads: list[QualifiedField] = orig_analysis["derived_reads"]

        # 4. Reconcile caller-requested fieldOrder against independently derived reads and receiver declarations.
        raw_field_order = request.get("fieldOrder")
        if not isinstance(raw_field_order, list):
            raise LiftMismatchError("invalid_field_order", "request.fieldOrder must be an explicit ordered list")

        ordered_fields: list[QualifiedField] = []
        seen_qf: set[QualifiedField] = set()
        seen_name_desc: set[tuple[str, str]] = set()
        for entry in raw_field_order:
            if not isinstance(entry, dict) or not all(k in entry for k in ("declaredBy", "name", "descriptor")):
                raise LiftMismatchError("invalid_field_order", f"malformed fieldOrder entry: {entry!r}")
            sym = MemberSym(owner=entry["declaredBy"], name=entry["name"], descriptor=entry["descriptor"])
            resolved_qf = hierarchy.resolve_instance_field(orig_cls.name, sym)
            if resolved_qf.declared_by != entry["declaredBy"]:
                raise LiftMismatchError(
                    "field_declarer_mismatch",
                    f"field {sym.name}:{sym.descriptor} declared by {resolved_qf.declared_by}, request claimed {entry['declaredBy']}",
                )
            _check_supported_field_type(resolved_qf)
            if resolved_qf in seen_qf or (resolved_qf.name, resolved_qf.descriptor) in seen_name_desc:
                raise LiftMismatchError("duplicate_field_order", f"duplicate or ambiguous field {resolved_qf} in fieldOrder")
            seen_qf.add(resolved_qf)
            seen_name_desc.add((resolved_qf.name, resolved_qf.descriptor))
            ordered_fields.append(resolved_qf)

        missing_reads = [qf for qf in derived_reads if qf not in seen_qf]
        if missing_reads:
            m0 = missing_reads[0]
            raise LiftMismatchError(
                "omitted_read_field",
                f"original method reads {m0.declared_by}.{m0.name}:{m0.descriptor}, which is omitted from request.fieldOrder",
            )

        # 5. Validate lifted class & method header, descriptor, flags, and callee accessibility.
        if lifted_cls.name != req_lifted_owner:
            raise LiftMismatchError(
                "lifted_class_name",
                f"lifted class internal name is {lifted_cls.name!r}, expected {req_lifted_owner!r}",
            )
        if lifted_cls.is_interface:
            raise LiftMismatchError("lifted_class_flags", f"lifted class {lifted_cls.name} must not be an interface")
        if package_of(lifted_cls.name) != package_of(orig_cls.name):
            raise LiftMismatchError(
                "lifted_package_mismatch",
                f"lifted package {package_of(lifted_cls.name)!r} != original package {package_of(orig_cls.name)!r}",
            )

        expected_lifted_desc = "(" + "".join(orig_params) + "".join(f.descriptor for f in ordered_fields) + ")" + orig_ret
        if req_lifted_desc is not None and req_lifted_desc != expected_lifted_desc:
            raise LiftMismatchError(
                "lifted_descriptor_mismatch",
                f"requested lifted descriptor {req_lifted_desc!r} != derived {expected_lifted_desc!r}",
            )

        matching_methods = [m for m in lifted_cls.methods if m.name == req_lifted_name and m.descriptor == expected_lifted_desc]
        if not matching_methods:
            same_name = [m.descriptor for m in lifted_cls.methods if m.name == req_lifted_name]
            raise LiftMismatchError(
                "lifted_method_missing",
                f"lifted class {lifted_cls.name} has no method {req_lifted_name}{expected_lifted_desc} (same-name descriptors: {same_name})",
            )
        lifted_m = matching_methods[0]
        if not lifted_m.is_static or not lifted_m.is_public or lifted_m.is_native or lifted_m.is_abstract or lifted_m.is_synchronized:
            raise LiftMismatchError(
                "lifted_method_flags",
                f"lifted method {lifted_cls.name}.{lifted_m.name} must be public static concrete non-synchronized (access={lifted_m.access:#x})",
            )
        assert lifted_m.code is not None
        if lifted_m.code.exception_table:
            raise LiftMismatchError("lifted_exception_table", "lifted method has a non-empty exception_table")

        _check_direct_callee_accessibility_from_lifted(hierarchy, lifted_cls.name, orig_analysis["direct_callees"])

        # 6. Compute exact slot mapping:
        #    - receiver local 0 removed
        #    - original params 1..P -> lifted 0..P-1
        #    - fieldOrder fields -> lifted P..P+W-1 (2 slots for long J, 1 for int/short/byte/char/boolean/1D-array)
        #    - other locals s > P -> lifted s - 1 + W
        orig_param_slots = sum(type_slots(p) for p in orig_params)
        field_slot_map: dict[QualifiedField, int] = {}
        protected_field_slots: dict[int, QualifiedField] = {}
        lifted_init_locals: list[Tag] = []
        for p in orig_params:
            if p == "J":
                lifted_init_locals.extend([("LongLo",), ("LongHi",)])
            else:
                lifted_init_locals.append(("Int",))

        next_slot = orig_param_slots
        for qf in ordered_fields:
            field_slot_map[qf] = next_slot
            w = type_slots(qf.descriptor)
            for off in range(w):
                protected_field_slots[next_slot + off] = qf
            if qf.descriptor == "J":
                lifted_init_locals.extend([("LongLo",), ("LongHi",)])
            elif qf.descriptor.startswith("["):
                lifted_init_locals.append(("Array", qf))
            else:
                lifted_init_locals.append(("Int",))
            next_slot += w
        field_widths = next_slot - orig_param_slots

        def map_orig_local(orig_slot: int, width: int) -> int:
            if orig_slot <= 0:
                raise LiftMismatchError("receiver_slot_survives", f"unexpected original slot {orig_slot}")
            if orig_slot <= orig_param_slots:
                if orig_slot + width - 1 > orig_param_slots:
                    raise LiftMismatchError(
                        "straddling_parameter_slot",
                        f"2-slot access at original slot {orig_slot} straddles parameter boundary {orig_param_slots}",
                    )
                return orig_slot - 1
            return orig_slot - 1 + field_widths

        # 7. Decode lifted bytecode & verify lifted frames independently.
        lift_insns = decode_method_bytecode(lifted_cls, lifted_m)
        lift_pc_to_step = {ins.pc: idx for idx, ins in enumerate(lift_insns)}

        # Check field-parameter immutability and instruction correspondence step-by-step FIRST so a wrong local write
        # or wrong opcode reports its exact first offending step before or alongside frame verification!
        harmless_changes: list[dict[str, Any]] = []
        max_steps = max(len(orig_steps), len(lift_insns))
        for k in range(max_steps):
            if k >= len(lift_insns):
                ostep = orig_steps[k]
                raise LiftMismatchError(
                    "missing_lifted_instruction",
                    f"lifted method ends after {len(lift_insns)} steps; missing step {k} for original {ostep.mnemonic()}",
                    step_index=k,
                    original_pc=ostep.entry_pc,
                    original_insn=ostep.mnemonic(),
                )
            if k >= len(orig_steps):
                lins = lift_insns[k]
                raise LiftMismatchError(
                    "extra_lifted_instruction",
                    f"lifted method has extra unmapped instruction at step {k}: {lins.describe()}",
                    step_index=k,
                    lifted_pc=lins.pc,
                    lifted_insn=lins.describe(),
                )

            ostep = orig_steps[k]
            lins = lift_insns[k]

            # Forbid mutating any field-parameter slot in the lifted method.
            if lins.op in ("Store", "IInc"):
                l_slot = lins.arg[0] if lins.op == "IInc" else lins.arg[1]
                l_width = 2 if (lins.op == "Store" and lins.arg[0] == "Long") else 1
                for touched in range(l_slot, l_slot + l_width):
                    if touched in protected_field_slots:
                        qf_hit = protected_field_slots[touched]
                        raise LiftMismatchError(
                            "field_parameter_mutated",
                            f"lifted instruction {lins.describe()} mutates field-parameter slot {touched} ({qf_hit.declared_by}.{qf_hit.name}:{qf_hit.descriptor})",
                            step_index=k,
                            original_pc=ostep.entry_pc,
                            original_insn=ostep.mnemonic(),
                            lifted_pc=lins.pc,
                            lifted_insn=lins.describe(),
                        )

            if ostep.kind == "ReadReceiverField":
                qf = ostep.operand
                exp_kind = type_kind(qf.descriptor)
                exp_slot = field_slot_map[qf]
                if lins.op != "Load" or lins.arg != (exp_kind, exp_slot):
                    raise LiftMismatchError(
                        "wrong_field_slot_mapping",
                        f"receiver field read {qf.declared_by}.{qf.name}:{qf.descriptor} must map to Load({exp_kind}, slot={exp_slot}), got {lins.describe()}",
                        step_index=k,
                        original_pc=ostep.entry_pc,
                        original_insn=ostep.mnemonic(),
                        lifted_pc=lins.pc,
                        lifted_insn=lins.describe(),
                    )
            elif ostep.kind in ("Load", "Store"):
                okind, oslot = ostep.operand
                width = 2 if okind == "Long" else 1
                exp_slot = map_orig_local(oslot, width)
                if lins.op != ostep.kind or lins.arg != (okind, exp_slot):
                    raise LiftMismatchError(
                        "wrong_local_slot_mapping",
                        f"original {ostep.kind}({okind}, slot={oslot}) must map to {ostep.kind}({okind}, slot={exp_slot}), got {lins.describe()}",
                        step_index=k,
                        original_pc=ostep.entry_pc,
                        original_insn=ostep.mnemonic(),
                        lifted_pc=lins.pc,
                        lifted_insn=lins.describe(),
                    )
                if ostep.raw_insns[0].raw_opcode != lins.raw_opcode or ostep.entry_pc != lins.pc:
                    harmless_changes.append(
                        {
                            "stepIndex": k,
                            "originalPc": ostep.entry_pc,
                            "liftedPc": lins.pc,
                            "originalEncoding": ostep.raw_insns[0].encoding_note,
                            "liftedEncoding": lins.encoding_note,
                        }
                    )
            elif ostep.kind == "IInc":
                oslot, delta = ostep.operand
                exp_slot = map_orig_local(oslot, 1)
                if lins.op != "IInc" or lins.arg != (exp_slot, delta):
                    raise LiftMismatchError(
                        "wrong_iinc_mapping",
                        f"original IInc(slot={oslot}, delta={delta}) must map to IInc(slot={exp_slot}, delta={delta}), got {lins.describe()}",
                        step_index=k,
                        original_pc=ostep.entry_pc,
                        original_insn=ostep.mnemonic(),
                        lifted_pc=lins.pc,
                        lifted_insn=lins.describe(),
                    )
            elif ostep.kind in ("IfZero", "IfICmp"):
                ocond, otarget_pc = ostep.operand
                exp_target_step = orig_pc_to_step[otarget_pc]
                if lins.op != ostep.kind or lins.arg[0] != ocond:
                    raise LiftMismatchError(
                        "wrong_branch_condition",
                        f"expected {ostep.kind}({ocond}, target_step={exp_target_step}), got {lins.describe()}",
                        step_index=k,
                        original_pc=ostep.entry_pc,
                        original_insn=ostep.mnemonic(),
                        lifted_pc=lins.pc,
                        lifted_insn=lins.describe(),
                    )
                got_target_step = lift_pc_to_step[lins.arg[1]]
                if got_target_step != exp_target_step:
                    raise LiftMismatchError(
                        "wrong_branch_destination",
                        f"branch target step mismatch at {ostep.kind}({ocond}): original targets step {exp_target_step} (pc {otarget_pc}), lifted targets step {got_target_step} (pc {lins.arg[1]})",
                        step_index=k,
                        original_pc=ostep.entry_pc,
                        original_insn=ostep.mnemonic(),
                        lifted_pc=lins.pc,
                        lifted_insn=lins.describe(),
                    )
            elif ostep.kind == "Goto":
                exp_target_step = orig_pc_to_step[ostep.operand]
                if lins.op != "Goto":
                    raise LiftMismatchError(
                        "wrong_branch_opcode",
                        f"expected Goto(target_step={exp_target_step}), got {lins.describe()}",
                        step_index=k,
                        original_pc=ostep.entry_pc,
                        original_insn=ostep.mnemonic(),
                        lifted_pc=lins.pc,
                        lifted_insn=lins.describe(),
                    )
                got_target_step = lift_pc_to_step[lins.arg]
                if got_target_step != exp_target_step:
                    raise LiftMismatchError(
                        "wrong_branch_destination",
                        f"goto target step mismatch: original targets step {exp_target_step} (pc {ostep.operand}), lifted targets step {got_target_step} (pc {lins.arg})",
                        step_index=k,
                        original_pc=ostep.entry_pc,
                        original_insn=ostep.mnemonic(),
                        lifted_pc=lins.pc,
                        lifted_insn=lins.describe(),
                    )
                if ostep.raw_insns[0].raw_opcode != lins.raw_opcode or ostep.entry_pc != lins.pc:
                    harmless_changes.append(
                        {
                            "stepIndex": k,
                            "originalPc": ostep.entry_pc,
                            "liftedPc": lins.pc,
                            "originalEncoding": ostep.raw_insns[0].encoding_note,
                            "liftedEncoding": lins.encoding_note,
                        }
                    )
            else:
                # PushInt, PushLong, Arith, Convert, Cmp, ArrayLength, ArrayLoad, Stack, Nop, Return, InvokeStatic
                if lins.op != ostep.kind or lins.arg != ostep.operand:
                    raise LiftMismatchError(
                        "operation_mismatch",
                        f"expected resolved operation {ostep.kind}({ostep.operand!r}), got {lins.describe()}",
                        step_index=k,
                        original_pc=ostep.entry_pc,
                        original_insn=ostep.mnemonic(),
                        lifted_pc=lins.pc,
                        lifted_insn=lins.describe(),
                    )
                if ostep.raw_insns[0].encoding_note != lins.encoding_note or ostep.entry_pc != lins.pc:
                    harmless_changes.append(
                        {
                            "stepIndex": k,
                            "originalPc": ostep.entry_pc,
                            "liftedPc": lins.pc,
                            "originalEncoding": ostep.raw_insns[0].encoding_note,
                            "liftedEncoding": lins.encoding_note,
                        }
                    )

        # 8. Verify lifted method frame types, max_stack, max_locals, and pre-step stack-kind equality!
        lift_stack_at_pc = verify_method_frames(
            cls=lifted_cls,
            method=lifted_m,
            insns=lift_insns,
            initial_locals=lifted_init_locals,
            hierarchy=None,
            receiver_class=None,
            is_lifted=True,
        )
        for k, (ostep, lins) in enumerate(zip(orig_steps, lift_insns)):
            o_reachable = ostep.entry_pc in orig_stack_at_pc
            l_reachable = lins.pc in lift_stack_at_pc
            if o_reachable != l_reachable:
                raise LiftMismatchError(
                    "reachability_mismatch",
                    f"reachability differs at step {k}: original={o_reachable}, lifted={l_reachable}",
                    step_index=k,
                    original_pc=ostep.entry_pc,
                    original_insn=ostep.mnemonic(),
                    lifted_pc=lins.pc,
                    lifted_insn=lins.describe(),
                )
            if o_reachable and orig_stack_at_pc[ostep.entry_pc] != lift_stack_at_pc[lins.pc]:
                raise LiftMismatchError(
                    "stack_kind_mismatch",
                    f"pre-step stack tags differ at step {k}: original={orig_stack_at_pc[ostep.entry_pc]} vs lifted={lift_stack_at_pc[lins.pc]}",
                    step_index=k,
                    original_pc=ostep.entry_pc,
                    original_insn=ostep.mnemonic(),
                    lifted_pc=lins.pc,
                    lifted_insn=lins.describe(),
                )

        # Build human-readable slot map summary.
        param_slot_summary = []
        p_cur = 1
        for p_idx, p_desc in enumerate(orig_params):
            w = type_slots(p_desc)
            l_start = p_cur - 1
            param_slot_summary.append(
                {
                    "paramIndex": p_idx,
                    "descriptor": p_desc,
                    "originalSlots": list(range(p_cur, p_cur + w)),
                    "liftedSlots": list(range(l_start, l_start + w)),
                }
            )
            p_cur += w

        field_slot_summary = [
            {
                **qf.to_dict(),
                "unreadExtraField": qf not in set(derived_reads),
                "liftedSlots": list(range(field_slot_map[qf], field_slot_map[qf] + type_slots(qf.descriptor))),
            }
            for qf in ordered_fields
        ]

        return {
            "verdict": "accepted",
            "exitCode": 0,
            "requestId": request.get("requestId"),
            "targetMethod": f"{orig_cls.name}.{orig_m.name}{orig_m.descriptor}",
            "liftedMethod": f"{lifted_cls.name}.{lifted_m.name}{lifted_m.descriptor}",
            "artifacts": {
                "originalClassesSha256": orig_digests,
                "liftedClassSha256": lifted_cls.sha256,
                "classBytePinsVerified": pins_checked,
                "provenanceMetadataRecorded": pins_checked,
            },
            "derivedFootprint": {
                "reads": [qf.to_dict() for qf in derived_reads],
                "readSiteCount": orig_analysis["derived_read_occurrences"],
                "directStaticCallees": [
                    {"owner": c.owner, "name": c.name, "descriptor": c.descriptor}
                    for c in orig_analysis["direct_callees"]
                ],
            },
            "slotMapping": {
                "receiverRemovedFromOriginalSlot": 0,
                "parameters": param_slot_summary,
                "fields": field_slot_summary,
                "otherLocalShiftDelta": -1 + field_widths,
            },
            "instructionInventory": {
                "originalDecodedInstructions": len(orig_insns),
                "originalFusedFieldReadPairs": orig_analysis["derived_read_occurrences"],
                "logicalStepsChecked": len(orig_steps),
                "liftedDecodedInstructions": len(lift_insns),
                "unaccountedOriginalInstructions": 0,
                "unaccountedLiftedInstructions": 0,
                "reachableSteps": len(lift_stack_at_pc),
                "harmlessEncodingDifferenceCount": len(harmless_changes),
                "harmlessEncodingDifferencesSample": harmless_changes[:12],
            },
            "trustedAssumptions": [
                "Independent Python JVMS Ch. 4/6 decoder and abstract frame verifier on target, reachable static callees, and lifted method (not full JVMS 4.10 verification of unrelated methods)",
                "Non-null receiver at original call site (null receiver handled by caller/adapter)",
                "Fixed classpath resolution with no dynamically loaded overriding subclasses",
                "Verified, already-initialized classes, non-volatile fields, and interference-free heap during the call",
                "Sufficient JVM stack and heap resources (no VirtualMachineError)",
                "Unmechanized bisimulation proof linking step-by-step slot/CFG bijection to JVM frame execution",
            ],
        }

    except InvalidClassFileError as exc:
        return {
            "verdict": "invalid_classfile",
            "exitCode": 2,
            "requestId": request.get("requestId"),
            "reason": exc.reason,
            "where": exc.where,
        }
    except UnsupportedFragmentError as exc:
        return {
            "verdict": "unsupported_fragment",
            "exitCode": 3,
            "requestId": request.get("requestId"),
            "firstOffendingInstruction": (
                {"originalPc": exc.pc, "originalInsn": exc.mnemonic} if exc.pc is not None else None
            ),
            "reason": exc.reason,
        }
    except LiftMismatchError as exc:
        return {
            "verdict": "mismatch",
            "exitCode": 1,
            "requestId": request.get("requestId"),
            "category": exc.category,
            "firstOffendingInstruction": {
                "stepIndex": exc.step_index,
                "originalPc": exc.original_pc,
                "originalInsn": exc.original_insn,
                "liftedPc": exc.lifted_pc,
                "liftedInsn": exc.lifted_insn,
            },
            "reason": exc.reason,
        }


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------


def load_artifacts_from_request(request_path: Path, request: dict[str, Any]) -> tuple[list[bytes], bytes]:
    base_dir = request_path.parent
    if "artifactBundle" in request:
        bundle_path = (base_dir / request["artifactBundle"]).resolve()
        bundle = json.loads(bundle_path.read_text())
        orig_blobs = []
        for row in bundle["originalClasses"]:
            raw = bytes.fromhex(row["bytesHex"])
            if sha256_bytes(raw) != row["sha256"]:
                raise InvalidClassFileError(f"artifact bundle sha256 mismatch for {row.get('internalName')}")
            orig_blobs.append(raw)
        lifted_raw = bytes.fromhex(bundle["liftedClass"]["bytesHex"])
        if sha256_bytes(lifted_raw) != bundle["liftedClass"]["sha256"]:
            raise InvalidClassFileError("artifact bundle sha256 mismatch for liftedClass")
        return orig_blobs, lifted_raw

    orig_blobs = []
    for rel in request["originalClassFiles"]:
        orig_blobs.append((base_dir / rel).resolve().read_bytes())
    lifted_raw = (base_dir / request["liftedClassFile"]).resolve().read_bytes()
    return orig_blobs, lifted_raw


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--request", type=Path, required=True, help="Caller-owned lift validation request JSON")
    parser.add_argument("--original-class", type=Path, action="append", help="Override original .class file(s)")
    parser.add_argument("--lifted-class", type=Path, help="Override lifted .class file")
    parser.add_argument("--skip-pins", action="store_true", help="Skip request.pins SHA-256 provenance check")
    parser.add_argument("--json", action="store_true", help="Print full JSON decision")
    args = parser.parse_args(argv)

    req_path = args.request.resolve()
    req = json.loads(req_path.read_text())
    if args.original_class or args.lifted_class:
        if not (args.original_class and args.lifted_class):
            parser.error("provide both --original-class and --lifted-class when overriding class files")
        orig_blobs = [p.read_bytes() for p in args.original_class]
        lifted_raw = args.lifted_class.read_bytes()
    else:
        orig_blobs, lifted_raw = load_artifacts_from_request(req_path, req)

    report = validate_pair(
        original_class_bytes_list=orig_blobs,
        lifted_class_bytes=lifted_raw,
        request=req,
        verify_pins=not args.skip_pins,
    )
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=False))
    else:
        verdict = report["verdict"]
        if verdict == "accepted":
            inv = report["instructionInventory"]
            print(
                f"ACCEPTED {report['requestId']}: {report['targetMethod']} -> {report['liftedMethod']} "
                f"({inv['logicalStepsChecked']} steps, {inv['originalDecodedInstructions']} orig insns, "
                f"{inv['liftedDecodedInstructions']} lifted insns, {inv['harmlessEncodingDifferenceCount']} harmless encoding diffs)"
            )
        else:
            print(f"REJECTED ({verdict}) {report.get('requestId')}: {report.get('reason')}")
    return int(report["exitCode"])


if __name__ == "__main__":
    raise SystemExit(main())
