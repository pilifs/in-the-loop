#!/usr/bin/env python3
"""Independent offline validator for relocated two-version dependency closures (Q204).

Pure Python 3 standard library implementation (zero imports from `jvmcontract`,
other experiment folders, or the extraction driver). Consumes original `.class`
bytes from independently specified ordered old and new class paths, a target
relocation prefix, entry points, and emitted relocated `.class` bytes:

  1. Decodes JVMS Chapter 4 class files (preserving raw modified-UTF-8 bytes for
     every `CONSTANT_Utf8` entry alongside decoded text so isolated-surrogate and
     shared-UTF-8 `CONSTANT_String` literals are checked byte-for-byte) and
     JVMS Chapter 6 method bytecode streams independently.
  2. Derives winning providers and shadowed candidates across `[oldBuild, *oldLibraries]`
     and `newClasspath`, computes the entry-point transitive closure, accounts
     separately for intentionally extra copies (`oldBuild` unreferenced classes
     and conservative UTF-8-mention library pulls), and computes the new-only
     absent set (`new_classes - old_classes`) without trusting the producer's
     returned inventory.
  3. Checks complete class, interface, field, method, generic `Signature`,
     `Exceptions`, `Code.exception_table` catch-type, `StackMapTable` object-tag,
     branch-target, resolved-operand, and byte-exact literal rewriting across
     100% of emitted classes and instructions, verifying shared `CONSTANT_Utf8`
     input entries where `CONSTANT_Class`/descriptors must move under `<prefix>/`
     while `CONSTANT_String` literals remain unprefixed text.
  4. Distinguishes five verdicts:
       - `accepted`           (exit 0): valid closure selection and relocation
       - `mismatch`           (exit 1): wrong provider, missing/extra class,
                                        cross-version redirection, altered literal,
                                        wrong rewritten operand/catch-type, or pin mismatch
       - `invalid_classfile`  (exit 2): malformed `.class` bytes or undecodable bytecode
       - `unsupported_scope`  (exit 3): unnamed-package class, runtime annotations,
                                        dynamic linkage (`invokedynamic` / `MethodHandle`),
                                        reflective `Class.forName`/`ClassLoader`/`Class.getName`,
                                        or JDK-package shadowing
       - `unresolved_linkage` (exit 4): missing entry point or class reference absent
                                        from both old and new class paths
"""
from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import struct
import sys
from typing import Any

JDK_PACKAGE_PREFIXES = ("java/", "javax/", "jdk/", "sun/", "com/sun/")

ANNOTATION_ATTR_NAMES = frozenset(
    {
        "RuntimeVisibleAnnotations",
        "RuntimeInvisibleAnnotations",
        "RuntimeVisibleParameterAnnotations",
        "RuntimeInvisibleParameterAnnotations",
        "RuntimeVisibleTypeAnnotations",
        "RuntimeInvisibleTypeAnnotations",
        "AnnotationDefault",
    }
)

MODULE_ATTR_NAMES = frozenset({"Module", "ModulePackages", "ModuleMainClass"})

REFLECTIVE_OWNERS = frozenset(
    {
        "java/lang/ClassLoader",
        "java/lang/invoke/MethodHandles",
        "java/lang/invoke/MethodHandles$Lookup",
        "java/lang/invoke/MethodHandle",
        "java/lang/invoke/VarHandle",
        "java/util/ServiceLoader",
    }
)

REFLECTIVE_CLASS_METHODS = frozenset(
    {
        "forName",
        "getName",
        "getTypeName",
        "getCanonicalName",
        "getSimpleName",
        "getPackageName",
        "getPackage",
        "getClassLoader",
        "getResource",
        "getResourceAsStream",
        "getDeclaredField",
        "getField",
        "getDeclaredMethod",
        "getMethod",
        "getDeclaredConstructor",
        "getConstructor",
    }
)

ACC_PUBLIC = 0x0001
ACC_STATIC = 0x0008
ACC_NATIVE = 0x0100
ACC_INTERFACE = 0x0200
ACC_ABSTRACT = 0x0400
ACC_MODULE = 0x8000


class InvalidClassFileError(Exception):
    def __init__(self, reason: str, *, where: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.where = where


class UnsupportedScopeError(Exception):
    def __init__(self, reason: str, *, class_name: str | None = None, detail: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.class_name = class_name
        self.detail = detail


class UnresolvedLinkageError(Exception):
    def __init__(self, reason: str, *, symbol: str | None = None, referenced_from: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.symbol = symbol
        self.referenced_from = referenced_from


class RelocationMismatchError(Exception):
    def __init__(
        self,
        category: str,
        reason: str,
        *,
        class_name: str | None = None,
        method: str | None = None,
        step_index: int | None = None,
        original_pc: int | None = None,
        relocated_pc: int | None = None,
    ):
        super().__init__(reason)
        self.category = category
        self.reason = reason
        self.class_name = class_name
        self.method = method
        self.step_index = step_index
        self.original_pc = original_pc
        self.relocated_pc = relocated_pc


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_jdk_internal_name(name: str) -> bool:
    return name.startswith(JDK_PACKAGE_PREFIXES)


def validate_prefix(prefix: str) -> str:
    if not prefix or prefix.startswith("/") or prefix.endswith("/") or "//" in prefix:
        raise RelocationMismatchError("invalid_prefix", f"invalid relocation prefix {prefix!r}")
    for seg in prefix.split("/"):
        if not seg or any(c in seg for c in (".", ";", "[", "<", ">")):
            raise RelocationMismatchError("invalid_prefix", f"invalid segment {seg!r} in prefix {prefix!r}")
    if is_jdk_internal_name(prefix + "/"):
        raise UnsupportedScopeError(f"relocation prefix {prefix!r} shadows a reserved JDK package")
    return prefix


# ---------------------------------------------------------------------------
# JVMS 4.3 / 4.7.9.1 Descriptors, Signatures & Structural Rewriting
# ---------------------------------------------------------------------------


def parse_field_descriptor(desc: str, pos: int = 0) -> tuple[str, list[str], int]:
    """Parse one field descriptor at `pos`, returning `(slice, referenced_internal_classes, end_pos)`."""
    if pos >= len(desc):
        raise InvalidClassFileError(f"empty or truncated descriptor: {desc!r}")
    ch = desc[pos]
    if ch in ("B", "C", "D", "F", "I", "J", "S", "Z"):
        return ch, [], pos + 1
    if ch == "L":
        semi = desc.find(";", pos + 1)
        if semi <= pos + 1:
            raise InvalidClassFileError(f"malformed object descriptor in {desc!r}")
        name = desc[pos + 1 : semi]
        if any(c in name for c in (".", ";", "[")):
            raise InvalidClassFileError(f"invalid internal class name in descriptor {desc!r}")
        return desc[pos : semi + 1], [name], semi + 1
    if ch == "[":
        dim = 0
        cur = pos
        while cur < len(desc) and desc[cur] == "[":
            dim += 1
            cur += 1
        if dim > 255:
            raise InvalidClassFileError("array descriptor exceeds 255 dimensions")
        elem, refs, end = parse_field_descriptor(desc, cur)
        return ("[" * dim) + elem, refs, end
    raise InvalidClassFileError(f"invalid field descriptor char {ch!r} in {desc!r}")


def validate_field_descriptor(desc: str) -> list[str]:
    _, refs, end = parse_field_descriptor(desc, 0)
    if end != len(desc):
        raise InvalidClassFileError(f"trailing characters in field descriptor {desc!r}")
    return refs


def validate_method_descriptor(desc: str) -> list[str]:
    if not desc.startswith("("):
        raise InvalidClassFileError(f"method descriptor missing '(' in {desc!r}")
    pos = 1
    refs: list[str] = []
    while pos < len(desc) and desc[pos] != ")":
        _, r, pos = parse_field_descriptor(desc, pos)
        refs.extend(r)
    if pos >= len(desc) or desc[pos] != ")":
        raise InvalidClassFileError(f"method descriptor missing ')' in {desc!r}")
    pos += 1
    if pos >= len(desc):
        raise InvalidClassFileError(f"method descriptor missing return type in {desc!r}")
    if desc[pos] == "V":
        if pos + 1 != len(desc):
            raise InvalidClassFileError(f"trailing characters after V in {desc!r}")
        return refs
    _, r, end = parse_field_descriptor(desc, pos)
    if end != len(desc):
        raise InvalidClassFileError(f"trailing characters in method descriptor {desc!r}")
    refs.extend(r)
    return refs


def refs_from_class_or_array_internal(name: str) -> list[str]:
    if name.startswith("["):
        return validate_field_descriptor(name)
    if any(c in name for c in (".", ";", "[")) or not name:
        raise InvalidClassFileError(f"invalid CONSTANT_Class internal name {name!r}")
    return [name]


def rewrite_internal_or_array_name(name: str, rewrite_set: set[str], prefix: str) -> str:
    if name.startswith("["):
        return rewrite_field_descriptor(name, rewrite_set, prefix)
    return f"{prefix}/{name}" if name in rewrite_set else name


def rewrite_field_descriptor(desc: str, rewrite_set: set[str], prefix: str) -> str:
    out: list[str] = []

    def rec(pos: int) -> int:
        ch = desc[pos]
        if ch in ("B", "C", "D", "F", "I", "J", "S", "Z"):
            out.append(ch)
            return pos + 1
        if ch == "[":
            out.append("[")
            return rec(pos + 1)
        if ch == "L":
            semi = desc.index(";", pos + 1)
            cname = desc[pos + 1 : semi]
            mapped = f"{prefix}/{cname}" if cname in rewrite_set else cname
            out.append(f"L{mapped};")
            return semi + 1
        raise InvalidClassFileError(f"invalid descriptor {desc!r}")

    end = rec(0)
    if end != len(desc):
        raise InvalidClassFileError(f"trailing chars in descriptor {desc!r}")
    return "".join(out)


def rewrite_method_descriptor(desc: str, rewrite_set: set[str], prefix: str) -> str:
    validate_method_descriptor(desc)
    close = desc.index(")")
    out = ["("]
    pos = 1
    while pos < close:
        piece, _, nxt = parse_field_descriptor(desc, pos)
        out.append(rewrite_field_descriptor(piece, rewrite_set, prefix))
        pos = nxt
    out.append(")")
    ret = desc[close + 1 :]
    out.append("V" if ret == "V" else rewrite_field_descriptor(ret, rewrite_set, prefix))
    return "".join(out)


def extract_and_rewrite_signature(sig: str, rewrite_set: set[str], prefix: str) -> tuple[list[str], str]:
    """Parse classtype tokens `L<internal>` terminated by `;` or `<` inside a JVMS 4.7.9.1 generic Signature."""
    refs: list[str] = []
    out: list[str] = []
    i = 0
    n = len(sig)
    while i < n:
        if sig[i] == "L":
            end = i + 1
            while end < n and sig[end] not in (";", "<", "."):
                end += 1
            if end < n and end > i + 1:
                cname = sig[i + 1 : end]
                if "/" in cname or cname in rewrite_set:
                    refs.append(cname)
                mapped = f"{prefix}/{cname}" if cname in rewrite_set else cname
                out.append("L" + mapped)
                i = end
                continue
        out.append(sig[i])
        i += 1
    return refs, "".join(out)


# ---------------------------------------------------------------------------
# Independent JVMS Chapter 4 Class File Reader
# ---------------------------------------------------------------------------


def decode_modified_utf8_units(raw: bytes) -> tuple[tuple[int, ...], str | None]:
    """Decode JVMS 4.4.7 modified UTF-8 into UTF-16 code units, plus Python str when surrogate-free."""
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
    well_formed = True
    while j < len(units):
        u = units[j]
        if 0xD800 <= u <= 0xDBFF and j + 1 < len(units) and 0xDC00 <= units[j + 1] <= 0xDFFF:
            cp = 0x10000 + ((u - 0xD800) << 10) + (units[j + 1] - 0xDC00)
            chars.append(chr(cp))
            j += 2
        elif 0xD800 <= u <= 0xDFFF:
            well_formed = False
            j += 1
        else:
            chars.append(chr(u))
            j += 1
    return tuple(units), ("".join(chars) if well_formed else None)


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
class Utf8Entry:
    raw_bytes: bytes
    units: tuple[int, ...]
    text: str | None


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
    stack_map_object_classes: list[str]
    attr_names: list[str]


@dataclass
class FieldInfo:
    access: int
    name: str
    descriptor_utf8_idx: int
    descriptor: str
    signature: str | None
    const_value: tuple[str, Any] | None
    attr_names: list[str]


@dataclass
class MethodInfo:
    access: int
    name: str
    descriptor_utf8_idx: int
    descriptor: str
    signature: str | None
    exceptions: list[str]
    code: CodeAttr | None
    attr_names: list[str]


@dataclass
class ParsedClass:
    sha256: str
    byte_length: int
    minor: int
    major: int
    pool: list[tuple[str, Any] | None]
    access: int
    this_idx: int
    name: str
    super_class: str | None
    interfaces: list[str]
    fields: list[FieldInfo]
    methods: list[MethodInfo]
    signature: str | None = None
    inner_classes: list[str] = field(default_factory=list)
    enclosing_class: str | None = None
    nest_host: str | None = None
    nest_members: list[str] = field(default_factory=list)
    permitted_subclasses: list[str] = field(default_factory=list)
    attr_names: list[str] = field(default_factory=list)

    def cp_entry(self, idx: int) -> tuple[str, Any]:
        if idx <= 0 or idx >= len(self.pool) or self.pool[idx] is None:
            raise InvalidClassFileError(f"constant pool index #{idx} out of bounds or unusable in {self.name}")
        return self.pool[idx]  # type: ignore[return-value]

    def cp_utf8_entry(self, idx: int) -> Utf8Entry:
        tag, val = self.cp_entry(idx)
        if tag != "Utf8":
            raise InvalidClassFileError(f"constant pool #{idx} expected Utf8, got {tag} in {self.name}")
        return val

    def cp_utf8(self, idx: int) -> str:
        ent = self.cp_utf8_entry(idx)
        if ent.text is None:
            raise InvalidClassFileError(f"constant pool #{idx} holds unpaired surrogate in identifier/descriptor in {self.name}")
        return ent.text

    def cp_class(self, idx: int) -> str:
        tag, name_idx = self.cp_entry(idx)
        if tag != "Class":
            raise InvalidClassFileError(f"constant pool #{idx} expected Class, got {tag} in {self.name}")
        cname = self.cp_utf8(name_idx)
        refs_from_class_or_array_internal(cname)
        return cname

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
        validate_method_descriptor(desc)
        return MemberSym(owner=owner, name=name, descriptor=desc, interface=(tag == "InterfaceMethodref"))

    def cp_const_value(self, idx: int) -> tuple[str, Any]:
        tag, payload = self.cp_entry(idx)
        if tag == "String":
            ent = self.cp_utf8_entry(payload)
            return ("String", ent.raw_bytes)
        if tag in ("Integer", "Float", "Long", "Double"):
            return (tag, payload)
        raise InvalidClassFileError(f"invalid ConstantValue entry #{idx} ({tag}) in {self.name}")


def _parse_stack_map_table_objects(cls: ParsedClass, raw: bytes) -> list[str]:
    """Extract all `Object_variable_info` CONSTANT_Class names inside a JVMS 4.7.4 `StackMapTable`."""
    cur = _ByteCursor(raw, f"StackMapTable({cls.name})")
    num_entries = cur.u16()
    objs: list[str] = []

    def read_vtype() -> None:
        vtag = cur.u8()
        if vtag in (0, 1, 2, 3, 4, 5, 6):
            return
        if vtag == 7:  # ITEM_Object
            objs.append(cls.cp_class(cur.u16()))
            return
        if vtag == 8:  # ITEM_Uninitialized
            _ = cur.u16()
            return
        raise InvalidClassFileError(f"unknown StackMapTable verification_type_info tag {vtag} in {cls.name}")

    for _ in range(num_entries):
        ft = cur.u8()
        if ft <= 63:
            pass
        elif ft <= 127:
            read_vtype()
        elif ft == 247:
            _ = cur.u16()
            read_vtype()
        elif 248 <= ft <= 250 or ft == 251:
            _ = cur.u16()
        elif 252 <= ft <= 254:
            _ = cur.u16()
            for _ in range(ft - 251):
                read_vtype()
        elif ft == 255:
            _ = cur.u16()
            n_loc = cur.u16()
            for _ in range(n_loc):
                read_vtype()
            n_stk = cur.u16()
            for _ in range(n_stk):
                read_vtype()
        else:
            raise InvalidClassFileError(f"reserved StackMapTable frame_type {ft} in {cls.name}")
    if cur.pos != len(raw):
        raise InvalidClassFileError(f"trailing bytes in StackMapTable of {cls.name}")
    return objs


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
            rbytes = cur.take(ln)
            units, txt = decode_modified_utf8_units(rbytes)
            pool[i] = ("Utf8", Utf8Entry(raw_bytes=rbytes, units=units, text=txt))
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

    cls = ParsedClass(
        sha256=sha256_bytes(raw),
        byte_length=len(raw),
        minor=minor,
        major=major,
        pool=pool,
        access=access,
        this_idx=this_idx,
        name="<pending>",
        super_class=None,
        interfaces=[],
        fields=[],
        methods=[],
    )

    for idx in range(1, cp_count):
        entry = pool[idx]
        if entry is None:
            continue
        etag, epayload = entry
        if etag == "Class":
            cls.cp_class(idx)
        elif etag == "String":
            cls.cp_utf8_entry(epayload)
        elif etag in ("MethodType", "Module", "Package"):
            cls.cp_utf8(epayload)
        elif etag == "NameAndType":
            cls.cp_utf8(epayload[0])
            cls.cp_utf8(epayload[1])
        elif etag in ("Fieldref", "Methodref", "InterfaceMethodref"):
            cls.cp_class(epayload[0])
            cls.cp_nat(epayload[1])
        elif etag in ("Dynamic", "InvokeDynamic"):
            cls.cp_nat(epayload[1])

    cls.name = cls.cp_class(this_idx)
    if super_idx == 0:
        if cls.name != "java/lang/Object" and not (access & ACC_MODULE):
            raise InvalidClassFileError(f"non-Object class {cls.name} has super_class=0")
        cls.super_class = None
    else:
        cls.super_class = cls.cp_class(super_idx)

    iface_count = cur.u16()
    cls.interfaces = [cls.cp_class(cur.u16()) for _ in range(iface_count)]

    def read_raw_attrs(c: _ByteCursor) -> list[tuple[str, bytes]]:
        cnt = c.u16()
        out = []
        for _ in range(cnt):
            aname = cls.cp_utf8(c.u16())
            alen = c.u32()
            out.append((aname, c.take(alen)))
        return out

    field_count = cur.u16()
    for _ in range(field_count):
        f_acc = cur.u16()
        f_name = cls.cp_utf8(cur.u16())
        if any(c in f_name for c in ("/", ".", ";", "[")) or not f_name:
            raise InvalidClassFileError(f"invalid unqualified field name {f_name!r} in {cls.name}")
        f_desc_idx = cur.u16()
        f_desc = cls.cp_utf8(f_desc_idx)
        validate_field_descriptor(f_desc)
        f_attrs = read_raw_attrs(cur)
        f_sig = None
        f_cval = None
        for aname, adata in f_attrs:
            if aname == "Signature":
                ac = _ByteCursor(adata, "Field.Signature")
                f_sig = cls.cp_utf8(ac.u16())
                if ac.pos != len(adata):
                    raise InvalidClassFileError("trailing bytes in Field.Signature")
            elif aname == "ConstantValue":
                ac = _ByteCursor(adata, "Field.ConstantValue")
                f_cval = cls.cp_const_value(ac.u16())
                if ac.pos != len(adata):
                    raise InvalidClassFileError("trailing bytes in Field.ConstantValue")
        cls.fields.append(
            FieldInfo(
                access=f_acc,
                name=f_name,
                descriptor_utf8_idx=f_desc_idx,
                descriptor=f_desc,
                signature=f_sig,
                const_value=f_cval,
                attr_names=[n for n, _ in f_attrs],
            )
        )

    method_count = cur.u16()
    for _ in range(method_count):
        m_acc = cur.u16()
        m_name = cls.cp_utf8(cur.u16())
        if m_name not in ("<init>", "<clinit>") and (any(c in m_name for c in ("/", ".", ";", "[", "<", ">")) or not m_name):
            raise InvalidClassFileError(f"invalid unqualified method name {m_name!r} in {cls.name}")
        m_desc_idx = cur.u16()
        m_desc = cls.cp_utf8(m_desc_idx)
        validate_method_descriptor(m_desc)
        m_attrs = read_raw_attrs(cur)
        code_blobs = [adata for aname, adata in m_attrs if aname == "Code"]
        if len(code_blobs) > 1:
            raise InvalidClassFileError(f"multiple Code attributes on {cls.name}.{m_name}{m_desc}")
        if (m_acc & (ACC_NATIVE | ACC_ABSTRACT)) and code_blobs:
            raise InvalidClassFileError(f"native/abstract method {cls.name}.{m_name}{m_desc} has Code attribute")
        if not (m_acc & (ACC_NATIVE | ACC_ABSTRACT)) and not code_blobs:
            raise InvalidClassFileError(f"concrete method {cls.name}.{m_name}{m_desc} missing Code attribute")

        m_sig = None
        m_excs: list[str] = []
        for aname, adata in m_attrs:
            if aname == "Signature":
                ac = _ByteCursor(adata, "Method.Signature")
                m_sig = cls.cp_utf8(ac.u16())
                if ac.pos != len(adata):
                    raise InvalidClassFileError("trailing bytes in Method.Signature")
            elif aname == "Exceptions":
                ac = _ByteCursor(adata, "Method.Exceptions")
                n_ex = ac.u16()
                m_excs = [cls.cp_class(ac.u16()) for _ in range(n_ex)]
                if ac.pos != len(adata):
                    raise InvalidClassFileError("trailing bytes in Method.Exceptions")

        code_attr = None
        if code_blobs:
            cc = _ByteCursor(code_blobs[0], f"Code({cls.name}.{m_name})")
            max_stack = cc.u16()
            max_locals = cc.u16()
            code_len = cc.u32()
            if code_len == 0 or code_len >= 65536:
                raise InvalidClassFileError(f"invalid code_length {code_len} in {cls.name}.{m_name}")
            c_bytes = cc.take(code_len)
            ex_len = cc.u16()
            ex_table: list[ExceptionEntry] = []
            for _ in range(ex_len):
                sp, ep, hp, ct_idx = cc.u16(), cc.u16(), cc.u16(), cc.u16()
                if not (0 <= sp < ep <= code_len) or hp >= code_len:
                    raise InvalidClassFileError(f"invalid exception range [{sp}, {ep}) -> {hp} in {cls.name}.{m_name}")
                ct_name = None if ct_idx == 0 else cls.cp_class(ct_idx)
                ex_table.append(ExceptionEntry(sp, ep, hp, ct_name))
            c_sub_attrs = read_raw_attrs(cc)
            if cc.pos != len(code_blobs[0]):
                raise InvalidClassFileError(f"trailing bytes in Code attribute of {cls.name}.{m_name}")
            sm_objs: list[str] = []
            for saname, sadata in c_sub_attrs:
                if saname == "StackMapTable":
                    sm_objs.extend(_parse_stack_map_table_objects(cls, sadata))
            code_attr = CodeAttr(
                max_stack=max_stack,
                max_locals=max_locals,
                code_bytes=c_bytes,
                exception_table=ex_table,
                stack_map_object_classes=sm_objs,
                attr_names=[n for n, _ in c_sub_attrs],
            )

        cls.methods.append(
            MethodInfo(
                access=m_acc,
                name=m_name,
                descriptor_utf8_idx=m_desc_idx,
                descriptor=m_desc,
                signature=m_sig,
                exceptions=m_excs,
                code=code_attr,
                attr_names=[n for n, _ in m_attrs],
            )
        )

    cls_attrs = read_raw_attrs(cur)
    cls.attr_names = [n for n, _ in cls_attrs]
    for aname, adata in cls_attrs:
        if aname == "Signature":
            ac = _ByteCursor(adata, "Class.Signature")
            cls.signature = cls.cp_utf8(ac.u16())
            if ac.pos != len(adata):
                raise InvalidClassFileError("trailing bytes in Class.Signature")
        elif aname == "InnerClasses":
            ac = _ByteCursor(adata, "InnerClasses")
            n_ic = ac.u16()
            for _ in range(n_ic):
                ic_i, oc_i, _in_i, _acc = ac.u16(), ac.u16(), ac.u16(), ac.u16()
                if ic_i != 0:
                    cls.inner_classes.append(cls.cp_class(ic_i))
                if oc_i != 0:
                    cls.inner_classes.append(cls.cp_class(oc_i))
            if ac.pos != len(adata):
                raise InvalidClassFileError("trailing bytes in InnerClasses")
        elif aname == "EnclosingMethod":
            ac = _ByteCursor(adata, "EnclosingMethod")
            c_i, _m_i = ac.u16(), ac.u16()
            cls.enclosing_class = cls.cp_class(c_i)
            if ac.pos != len(adata):
                raise InvalidClassFileError("trailing bytes in EnclosingMethod")
        elif aname == "NestHost":
            ac = _ByteCursor(adata, "NestHost")
            cls.nest_host = cls.cp_class(ac.u16())
            if ac.pos != len(adata):
                raise InvalidClassFileError("trailing bytes in NestHost")
        elif aname == "NestMembers":
            ac = _ByteCursor(adata, "NestMembers")
            n_nm = ac.u16()
            cls.nest_members = [cls.cp_class(ac.u16()) for _ in range(n_nm)]
            if ac.pos != len(adata):
                raise InvalidClassFileError("trailing bytes in NestMembers")
        elif aname == "PermittedSubclasses":
            ac = _ByteCursor(adata, "PermittedSubclasses")
            n_ps = ac.u16()
            cls.permitted_subclasses = [cls.cp_class(ac.u16()) for _ in range(n_ps)]
            if ac.pos != len(adata):
                raise InvalidClassFileError("trailing bytes in PermittedSubclasses")

    if cur.pos != len(raw):
        raise InvalidClassFileError(f"{len(raw) - cur.pos} trailing bytes after class attributes in {label}")
    return cls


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
            f_bits = struct.unpack(">I", struct.pack(">f", float(op - 0x0B)))[0]
            insn = DecodedInsn(pc, 1, op, "PushFloat", f_bits, f"fconst_{op - 0x0B}")
        elif op in (0x0E, 0x0F):
            d_bytes = struct.pack(">d", float(op - 0x0E))
            insn = DecodedInsn(pc, 1, op, "PushDouble", d_bytes, f"dconst_{op - 0x0E}")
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
            elif tag == "String":
                ent = cls.cp_utf8_entry(val)
                insn = DecodedInsn(pc, cur.pos - pc, op, "LdcString", ent.raw_bytes, f"{mnem} #{cp_idx}")
            elif tag == "Class":
                cname = cls.cp_class(cp_idx)
                insn = DecodedInsn(pc, cur.pos - pc, op, "LdcClass", cname, f"{mnem} #{cp_idx}")
            elif tag in ("MethodType", "MethodHandle", "Dynamic"):
                if tag == "Dynamic":
                    _, d_desc = cls.cp_nat(val[1])
                    if d_desc in ("J", "D"):
                        raise InvalidClassFileError(f"{mnem} at pc {pc} references category-2 Dynamic #{cp_idx}")
                insn = DecodedInsn(pc, cur.pos - pc, op, "LdcDynamicMeta", (tag, cp_idx), f"{mnem} #{cp_idx}")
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
                insn = DecodedInsn(pc, 3, op, "LdcDynamicMeta", ("Dynamic2", cp_idx), f"ldc2_w #{cp_idx}")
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
                f"exception table entry [{ex.start_pc}, {ex.end_pc}) -> {ex.handler_pc} lands mid-instruction in {cls.name}.{method.name}"
            )
    return insns


# ---------------------------------------------------------------------------
# Scope Enforcement, Reference Extraction, and Shared-UTF8 Inspection
# ---------------------------------------------------------------------------


def check_supported_class_scope(cls: ParsedClass) -> dict[str, list[DecodedInsn]]:
    """Enforce restrictions on packages, metadata, dynamic linkage, and reflection; return decoded methods."""
    if cls.access & ACC_MODULE:
        raise UnsupportedScopeError("module-info classes are outside ordinary relocation scope", class_name=cls.name)
    if "/" not in cls.name:
        raise UnsupportedScopeError(
            f"unnamed-package class {cls.name!r} is outside relocation scope (unqualified names can collide with member/attribute UTF-8 entries)",
            class_name=cls.name,
        )
    if is_jdk_internal_name(cls.name):
        raise UnsupportedScopeError(f"application class {cls.name!r} shadows a reserved JDK package", class_name=cls.name)

    for idx, entry in enumerate(cls.pool):
        if entry is None:
            continue
        etag, _ = entry
        if etag in ("MethodHandle", "MethodType", "Dynamic", "InvokeDynamic"):
            raise UnsupportedScopeError(
                f"dynamic linkage constant {etag} at #{idx} in {cls.name} is outside supported static relocation scope",
                class_name=cls.name,
            )

    def check_attrs(names: list[str], where: str) -> None:
        for an in names:
            if an in ANNOTATION_ATTR_NAMES:
                raise UnsupportedScopeError(
                    f"annotation metadata attribute {an} on {where} indexes CONSTANT_Utf8 directly without CONSTANT_String protection",
                    class_name=cls.name,
                )
            if an in MODULE_ATTR_NAMES:
                raise UnsupportedScopeError(f"module metadata attribute {an} on {where} is unsupported", class_name=cls.name)

    check_attrs(cls.attr_names, cls.name)
    for f in cls.fields:
        check_attrs(f.attr_names, f"{cls.name}.{f.name}")

    decoded_methods: dict[str, list[DecodedInsn]] = {}
    for m in cls.methods:
        if m.access & ACC_NATIVE:
            raise UnsupportedScopeError(f"JNI native method {cls.name}.{m.name}{m.descriptor} is unsupported", class_name=cls.name)
        check_attrs(m.attr_names, f"{cls.name}.{m.name}{m.descriptor}")
        if m.code is not None:
            check_attrs(m.code.attr_names, f"Code({cls.name}.{m.name}{m.descriptor})")
            insns = decode_method_bytecode(cls, m)
            for ins in insns:
                if ins.op in ("InvokeDynamic", "LdcDynamicMeta", "Jsr", "Ret"):
                    raise UnsupportedScopeError(
                        f"unsupported dynamic/subroutine instruction {ins.op} at pc {ins.pc} in {cls.name}.{m.name}",
                        class_name=cls.name,
                    )
                if ins.op in ("InvokeVirtual", "InvokeSpecial", "InvokeStatic", "InvokeInterface"):
                    sym: MemberSym = ins.arg
                    if sym.owner in REFLECTIVE_OWNERS or (sym.owner == "java/lang/Class" and sym.name in REFLECTIVE_CLASS_METHODS):
                        raise UnsupportedScopeError(
                            f"reflective or class-loader call {sym.owner}.{sym.name}{sym.descriptor} in {cls.name}.{m.name} is outside pure static relocation scope",
                            class_name=cls.name,
                        )
            decoded_methods[f"{m.name}{m.descriptor}"] = insns
    return decoded_methods


def extract_structural_class_refs(cls: ParsedClass, decoded_methods: dict[str, list[DecodedInsn]]) -> set[str]:
    """Extract every internal class name structurally referenced by `cls` (excluding primitives and self)."""
    refs: set[str] = set()
    if cls.super_class:
        refs.add(cls.super_class)
    refs.update(cls.interfaces)
    if cls.signature:
        srefs, _ = extract_and_rewrite_signature(cls.signature, set(), "p")
        refs.update(srefs)
    refs.update(cls.inner_classes)
    if cls.enclosing_class:
        refs.add(cls.enclosing_class)
    if cls.nest_host:
        refs.add(cls.nest_host)
    refs.update(cls.nest_members)
    refs.update(cls.permitted_subclasses)

    for f in cls.fields:
        refs.update(validate_field_descriptor(f.descriptor))
        if f.signature:
            srefs, _ = extract_and_rewrite_signature(f.signature, set(), "p")
            refs.update(srefs)

    for m in cls.methods:
        refs.update(validate_method_descriptor(m.descriptor))
        if m.signature:
            srefs, _ = extract_and_rewrite_signature(m.signature, set(), "p")
            refs.update(srefs)
        refs.update(m.exceptions)
        if m.code is not None:
            for ex in m.code.exception_table:
                if ex.catch_type is not None:
                    refs.update(refs_from_class_or_array_internal(ex.catch_type))
            for sm_obj in m.code.stack_map_object_classes:
                refs.update(refs_from_class_or_array_internal(sm_obj))
            for ins in decoded_methods[f"{m.name}{m.descriptor}"]:
                if ins.op in ("LdcClass", "New", "ANewArray", "CheckCast", "InstanceOf"):
                    refs.update(refs_from_class_or_array_internal(ins.arg))
                elif ins.op == "MultiANewArray":
                    refs.update(refs_from_class_or_array_internal(ins.arg[0]))
                elif ins.op in ("GetStatic", "PutStatic", "GetField", "PutField"):
                    sym: MemberSym = ins.arg
                    refs.update(refs_from_class_or_array_internal(sym.owner))
                    refs.update(validate_field_descriptor(sym.descriptor))
                elif ins.op in ("InvokeVirtual", "InvokeSpecial", "InvokeStatic", "InvokeInterface"):
                    sym = ins.arg
                    refs.update(refs_from_class_or_array_internal(sym.owner))
                    refs.update(validate_method_descriptor(sym.descriptor))

    refs.discard(cls.name)
    return {r for r in refs if not is_jdk_internal_name(r)}


def extract_utf8_library_mentions(cls: ParsedClass, candidate_names: set[str]) -> set[str]:
    """Identify library names mentioned in any `CONSTANT_Utf8` entry (matching `with_closure`'s conservative scan)."""
    out: set[str] = set()
    for entry in cls.pool:
        if entry is None or entry[0] != "Utf8":
            continue
        txt = entry[1].text
        if txt is None:
            continue
        if txt in candidate_names:
            out.add(txt)
        pos = 0
        while True:
            idx = txt.find("L", pos)
            if idx < 0:
                break
            pos = idx + 1
            semi = txt.find(";", pos)
            lt = txt.find("<", pos)
            ends = [e for e in (semi, lt) if e >= 0]
            end = min(ends) if ends else len(txt)
            cand = txt[pos:end]
            if cand in candidate_names:
                out.add(cand)
                pos = end
    out.discard(cls.name)
    return out


def find_shared_utf8_class_or_desc_and_string(cls: ParsedClass, rewrite_set: set[str]) -> list[dict[str, Any]]:
    """Find every input `CONSTANT_Utf8` index genuinely shared between a `CONSTANT_String` and a renamed Class/descriptor."""
    string_by_utf8: dict[int, list[int]] = {}
    class_by_utf8: dict[int, list[int]] = {}
    nat_desc_by_utf8: dict[int, list[int]] = {}
    member_desc_by_utf8: dict[int, list[str]] = {}

    for idx, entry in enumerate(cls.pool):
        if entry is None:
            continue
        etag, epayload = entry
        if etag == "String":
            string_by_utf8.setdefault(epayload, []).append(idx)
        elif etag == "Class":
            class_by_utf8.setdefault(epayload, []).append(idx)
        elif etag == "NameAndType":
            nat_desc_by_utf8.setdefault(epayload[1], []).append(idx)

    for f in cls.fields:
        member_desc_by_utf8.setdefault(f.descriptor_utf8_idx, []).append(f"field:{f.name}")
    for m in cls.methods:
        member_desc_by_utf8.setdefault(m.descriptor_utf8_idx, []).append(f"method:{m.name}")

    shared_records: list[dict[str, Any]] = []
    for u_idx, str_indices in sorted(string_by_utf8.items()):
        ent = cls.cp_utf8_entry(u_idx)
        if ent.text is None:
            continue
        is_renamed_name = ent.text in rewrite_set
        is_renamed_desc = ("L" in ent.text) and (
            ent.text.startswith("(")
            and rewrite_method_descriptor(ent.text, rewrite_set, "p") != ent.text
            or (not ent.text.startswith("(") and ent.text.endswith(";") and rewrite_field_descriptor(ent.text, rewrite_set, "p") != ent.text)
        )
        if not (is_renamed_name or is_renamed_desc):
            continue
        sharers = {
            "classEntries": class_by_utf8.get(u_idx, []),
            "nameAndTypeDescriptors": nat_desc_by_utf8.get(u_idx, []),
            "memberDescriptors": member_desc_by_utf8.get(u_idx, []),
        }
        if any(sharers.values()):
            shared_records.append(
                {
                    "className": cls.name,
                    "utf8Index": u_idx,
                    "originalText": ent.text,
                    "stringPoolIndices": str_indices,
                    "sharedWith": sharers,
                }
            )
    return shared_records


# ---------------------------------------------------------------------------
# Class-by-Class & Method-by-Method Relocation Equivalence Checker
# ---------------------------------------------------------------------------


def compare_relocated_class(
    *,
    orig_cls: ParsedClass,
    orig_methods: dict[str, list[DecodedInsn]],
    reloc_cls: ParsedClass,
    rewrite_set: set[str],
    prefix: str,
) -> dict[str, Any]:
    exp_name = rewrite_internal_or_array_name(orig_cls.name, rewrite_set, prefix)
    if reloc_cls.name != exp_name:
        raise RelocationMismatchError(
            "wrong_class_name",
            f"relocated class name {reloc_cls.name!r} != expected {exp_name!r}",
            class_name=orig_cls.name,
        )
    if (reloc_cls.minor, reloc_cls.major) != (orig_cls.minor, orig_cls.major):
        raise RelocationMismatchError(
            "class_version_mismatch",
            f"classfile version {(reloc_cls.minor, reloc_cls.major)} != {(orig_cls.minor, orig_cls.major)} in {reloc_cls.name}",
            class_name=orig_cls.name,
        )
    if reloc_cls.access != orig_cls.access:
        raise RelocationMismatchError(
            "class_access_mismatch",
            f"class access {reloc_cls.access:#x} != {orig_cls.access:#x} in {reloc_cls.name}",
            class_name=orig_cls.name,
        )
    exp_super = None if orig_cls.super_class is None else rewrite_internal_or_array_name(orig_cls.super_class, rewrite_set, prefix)
    if reloc_cls.super_class != exp_super:
        raise RelocationMismatchError(
            "wrong_super_class",
            f"super_class {reloc_cls.super_class!r} != expected {exp_super!r} in {reloc_cls.name}",
            class_name=orig_cls.name,
        )
    exp_ifaces = [rewrite_internal_or_array_name(x, rewrite_set, prefix) for x in orig_cls.interfaces]
    if reloc_cls.interfaces != exp_ifaces:
        raise RelocationMismatchError(
            "wrong_interfaces",
            f"interfaces {reloc_cls.interfaces} != expected {exp_ifaces} in {reloc_cls.name}",
            class_name=orig_cls.name,
        )
    if orig_cls.signature is not None:
        _, exp_csig = extract_and_rewrite_signature(orig_cls.signature, rewrite_set, prefix)
        if reloc_cls.signature != exp_csig:
            raise RelocationMismatchError(
                "wrong_class_signature",
                f"class Signature {reloc_cls.signature!r} != expected {exp_csig!r}",
                class_name=orig_cls.name,
            )

    # Verify every CONSTANT_String literal in `orig_cls` survives byte-for-byte in `reloc_cls` (multiset of raw UTF-8 bytes)
    # AND every `ldc` string instruction resolves byte-for-byte identically below.
    reloc_methods = check_supported_class_scope(reloc_cls)

    # Complete field inventory comparison.
    if len(reloc_cls.fields) != len(orig_cls.fields):
        raise RelocationMismatchError(
            "field_inventory_mismatch",
            f"field count {len(reloc_cls.fields)} != {len(orig_cls.fields)} in {reloc_cls.name}",
            class_name=orig_cls.name,
        )
    for of, rf in zip(orig_cls.fields, reloc_cls.fields):
        exp_fdesc = rewrite_field_descriptor(of.descriptor, rewrite_set, prefix)
        if rf.name != of.name or rf.access != of.access:
            raise RelocationMismatchError(
                "field_header_mismatch",
                f"field ({rf.name}, {rf.access:#x}) != ({of.name}, {of.access:#x}) in {reloc_cls.name}",
                class_name=orig_cls.name,
            )
        if rf.descriptor != exp_fdesc:
            raise RelocationMismatchError(
                "wrong_rewritten_descriptor",
                f"field {of.name} descriptor {rf.descriptor!r} != expected {exp_fdesc!r} in {reloc_cls.name}",
                class_name=orig_cls.name,
            )
        if of.signature is not None:
            _, exp_fsig = extract_and_rewrite_signature(of.signature, rewrite_set, prefix)
            if rf.signature != exp_fsig:
                raise RelocationMismatchError(
                    "wrong_rewritten_signature",
                    f"field {of.name} Signature {rf.signature!r} != expected {exp_fsig!r}",
                    class_name=orig_cls.name,
                )
        if rf.const_value != of.const_value:
            if of.const_value and of.const_value[0] == "String":
                raise RelocationMismatchError(
                    "altered_string_literal",
                    f"field {of.name} ConstantValue String bytes {rf.const_value!r} != original {of.const_value!r} in {reloc_cls.name}",
                    class_name=orig_cls.name,
                )
            raise RelocationMismatchError(
                "constant_value_mismatch",
                f"field {of.name} ConstantValue {rf.const_value!r} != {of.const_value!r}",
                class_name=orig_cls.name,
            )

    # Complete method inventory comparison (allowing method ordering only if exact bijective match; `javac` & `relocate` preserve order,
    # and recompile controls may reorder synthetic helpers only if mapped by `(name, expected_descriptor)`).
    exp_methods_by_key: dict[tuple[str, str], MethodInfo] = {}
    for om in orig_cls.methods:
        exp_mdesc = rewrite_method_descriptor(om.descriptor, rewrite_set, prefix)
        key = (om.name, exp_mdesc)
        exp_methods_by_key[key] = om

    rel_methods_by_key = {(rm.name, rm.descriptor): rm for rm in reloc_cls.methods}
    if len(rel_methods_by_key) != len(reloc_cls.methods) or set(rel_methods_by_key.keys()) != set(exp_methods_by_key.keys()):
        raise RelocationMismatchError(
            "method_inventory_mismatch",
            f"relocated methods {sorted(rel_methods_by_key)} != expected {sorted(exp_methods_by_key)} in {reloc_cls.name}",
            class_name=orig_cls.name,
        )

    total_insns = 0
    harmless_diffs = 0
    string_literals_checked = 0
    catch_types_checked = 0

    for (mname, exp_mdesc), om in sorted(exp_methods_by_key.items()):
        rm = rel_methods_by_key[(mname, exp_mdesc)]
        m_label = f"{orig_cls.name}.{om.name}{om.descriptor}"
        if rm.access != om.access:
            raise RelocationMismatchError(
                "method_access_mismatch",
                f"method access {rm.access:#x} != {om.access:#x} on {m_label}",
                class_name=orig_cls.name,
                method=m_label,
            )
        exp_excs = [rewrite_internal_or_array_name(e, rewrite_set, prefix) for e in om.exceptions]
        if rm.exceptions != exp_excs:
            raise RelocationMismatchError(
                "wrong_method_exceptions",
                f"Exceptions attribute {rm.exceptions} != expected {exp_excs} on {m_label}",
                class_name=orig_cls.name,
                method=m_label,
            )
        if om.signature is not None:
            _, exp_msig = extract_and_rewrite_signature(om.signature, rewrite_set, prefix)
            if rm.signature != exp_msig:
                raise RelocationMismatchError(
                    "wrong_rewritten_signature",
                    f"method Signature {rm.signature!r} != expected {exp_msig!r} on {m_label}",
                    class_name=orig_cls.name,
                    method=m_label,
                )

        if om.code is None:
            if rm.code is not None:
                raise RelocationMismatchError("unexpected_code_attr", f"abstract method {m_label} gained Code")
            continue
        assert rm.code is not None

        o_insns = orig_methods[f"{om.name}{om.descriptor}"]
        r_insns = reloc_methods[f"{rm.name}{rm.descriptor}"]
        if len(r_insns) != len(o_insns):
            raise RelocationMismatchError(
                "instruction_count_mismatch",
                f"instruction count {len(r_insns)} != {len(o_insns)} in {m_label}",
                class_name=orig_cls.name,
                method=m_label,
            )

        o_pc_to_step = {ins.pc: idx for idx, ins in enumerate(o_insns)}
        r_pc_to_step = {ins.pc: idx for idx, ins in enumerate(r_insns)}
        o_end_pc = len(om.code.code_bytes)
        r_end_pc = len(rm.code.code_bytes)

        # Exception table & catch_type rewriting check!
        if len(rm.code.exception_table) != len(om.code.exception_table):
            raise RelocationMismatchError(
                "exception_table_mismatch",
                f"exception_table length {len(rm.code.exception_table)} != {len(om.code.exception_table)} in {m_label}",
                class_name=orig_cls.name,
                method=m_label,
            )
        for oex, rex in zip(om.code.exception_table, rm.code.exception_table):
            o_end_step = len(o_insns) if oex.end_pc == o_end_pc else o_pc_to_step[oex.end_pc]
            r_end_step = len(r_insns) if rex.end_pc == r_end_pc else r_pc_to_step[rex.end_pc]
            if (
                o_pc_to_step[oex.start_pc] != r_pc_to_step[rex.start_pc]
                or o_end_step != r_end_step
                or o_pc_to_step[oex.handler_pc] != r_pc_to_step[rex.handler_pc]
            ):
                raise RelocationMismatchError(
                    "exception_range_mismatch",
                    f"exception handler steps differ in {m_label}: {oex} vs {rex}",
                    class_name=orig_cls.name,
                    method=m_label,
                )
            exp_catch = None if oex.catch_type is None else rewrite_internal_or_array_name(oex.catch_type, rewrite_set, prefix)
            if rex.catch_type != exp_catch:
                raise RelocationMismatchError(
                    "wrong_catch_type",
                    f"catch_type {rex.catch_type!r} != expected {exp_catch!r} in {m_label}",
                    class_name=orig_cls.name,
                    method=m_label,
                )
            if exp_catch is not None:
                catch_types_checked += 1

        # StackMapTable Object_variable_info rewriting check (when present on both).
        if om.code.stack_map_object_classes and rm.code.stack_map_object_classes:
            exp_sm = [rewrite_internal_or_array_name(c, rewrite_set, prefix) for c in om.code.stack_map_object_classes]
            if rm.code.stack_map_object_classes != exp_sm:
                raise RelocationMismatchError(
                    "wrong_stackmap_type",
                    f"StackMapTable Object types {rm.code.stack_map_object_classes} != expected {exp_sm} in {m_label}",
                    class_name=orig_cls.name,
                    method=m_label,
                )

        # 100% instruction-by-instruction comparison.
        for step_idx, (oins, rins) in enumerate(zip(o_insns, r_insns)):
            total_insns += 1
            if rins.op != oins.op:
                raise RelocationMismatchError(
                    "operation_mismatch",
                    f"step {step_idx} opcode {rins.op} ({rins.encoding_note}) != expected {oins.op} ({oins.encoding_note}) in {m_label}",
                    class_name=orig_cls.name,
                    method=m_label,
                    step_index=step_idx,
                    original_pc=oins.pc,
                    relocated_pc=rins.pc,
                )

            op = oins.op
            if op == "LdcString":
                string_literals_checked += 1
                if rins.arg != oins.arg:
                    raise RelocationMismatchError(
                        "altered_string_literal",
                        f"String literal bytes at step {step_idx} changed from {oins.arg!r} to {rins.arg!r} in {m_label}",
                        class_name=orig_cls.name,
                        method=m_label,
                        step_index=step_idx,
                        original_pc=oins.pc,
                        relocated_pc=rins.pc,
                    )
            elif op in ("LdcClass", "New", "ANewArray", "CheckCast", "InstanceOf"):
                exp_cls = rewrite_internal_or_array_name(oins.arg, rewrite_set, prefix)
                if rins.arg != exp_cls:
                    raise RelocationMismatchError(
                        "wrong_rewritten_reference",
                        f"{op} operand {rins.arg!r} != expected {exp_cls!r} at step {step_idx} in {m_label}",
                        class_name=orig_cls.name,
                        method=m_label,
                        step_index=step_idx,
                        original_pc=oins.pc,
                        relocated_pc=rins.pc,
                    )
            elif op == "MultiANewArray":
                exp_arg = (rewrite_internal_or_array_name(oins.arg[0], rewrite_set, prefix), oins.arg[1])
                if rins.arg != exp_arg:
                    raise RelocationMismatchError(
                        "wrong_rewritten_reference",
                        f"MultiANewArray operand {rins.arg!r} != expected {exp_arg!r} at step {step_idx} in {m_label}",
                        class_name=orig_cls.name,
                        method=m_label,
                        step_index=step_idx,
                        original_pc=oins.pc,
                        relocated_pc=rins.pc,
                    )
            elif op in ("GetStatic", "PutStatic", "GetField", "PutField"):
                osym: MemberSym = oins.arg
                exp_sym = MemberSym(
                    owner=rewrite_internal_or_array_name(osym.owner, rewrite_set, prefix),
                    name=osym.name,
                    descriptor=rewrite_field_descriptor(osym.descriptor, rewrite_set, prefix),
                    interface=False,
                )
                if rins.arg != exp_sym:
                    raise RelocationMismatchError(
                        "wrong_rewritten_reference",
                        f"{op} operand {rins.arg} != expected {exp_sym} at step {step_idx} in {m_label}",
                        class_name=orig_cls.name,
                        method=m_label,
                        step_index=step_idx,
                        original_pc=oins.pc,
                        relocated_pc=rins.pc,
                    )
            elif op in ("InvokeVirtual", "InvokeSpecial", "InvokeStatic", "InvokeInterface"):
                osym = oins.arg
                exp_sym = MemberSym(
                    owner=rewrite_internal_or_array_name(osym.owner, rewrite_set, prefix),
                    name=osym.name,
                    descriptor=rewrite_method_descriptor(osym.descriptor, rewrite_set, prefix),
                    interface=osym.interface,
                )
                if rins.arg != exp_sym:
                    raise RelocationMismatchError(
                        "wrong_rewritten_reference",
                        f"{op} operand {rins.arg} != expected {exp_sym} at step {step_idx} in {m_label}",
                        class_name=orig_cls.name,
                        method=m_label,
                        step_index=step_idx,
                        original_pc=oins.pc,
                        relocated_pc=rins.pc,
                    )
            elif op in ("IfZero", "IfICmp", "IfACmp", "IfNullCheck"):
                ocond, odest = oins.arg
                rcond, rdest = rins.arg
                if rcond != ocond or r_pc_to_step[rdest] != o_pc_to_step[odest]:
                    raise RelocationMismatchError(
                        "wrong_branch_target",
                        f"{op} ({rcond}, step={r_pc_to_step[rdest]}) != expected ({ocond}, step={o_pc_to_step[odest]}) at step {step_idx} in {m_label}",
                        class_name=orig_cls.name,
                        method=m_label,
                        step_index=step_idx,
                        original_pc=oins.pc,
                        relocated_pc=rins.pc,
                    )
            elif op == "Goto":
                if r_pc_to_step[rins.arg] != o_pc_to_step[oins.arg]:
                    raise RelocationMismatchError(
                        "wrong_branch_target",
                        f"Goto target step {r_pc_to_step[rins.arg]} != expected {o_pc_to_step[oins.arg]} at step {step_idx} in {m_label}",
                        class_name=orig_cls.name,
                        method=m_label,
                        step_index=step_idx,
                        original_pc=oins.pc,
                        relocated_pc=rins.pc,
                    )
            elif op == "TableSwitch":
                odef, olo, ohi, otlist = oins.arg
                rdef, rlo, rhi, rtlist = rins.arg
                if (
                    (rlo, rhi) != (olo, ohi)
                    or r_pc_to_step[rdef] != o_pc_to_step[odef]
                    or [r_pc_to_step[t] for t in rtlist] != [o_pc_to_step[t] for t in otlist]
                ):
                    raise RelocationMismatchError(
                        "wrong_branch_target",
                        f"tableswitch targets differ at step {step_idx} in {m_label}",
                        class_name=orig_cls.name,
                        method=m_label,
                        step_index=step_idx,
                    )
            elif op == "LookupSwitch":
                odef, opairs = oins.arg
                rdef, rpairs = rins.arg
                if (
                    r_pc_to_step[rdef] != o_pc_to_step[odef]
                    or [(k, r_pc_to_step[d]) for k, d in rpairs] != [(k, o_pc_to_step[d]) for k, d in opairs]
                ):
                    raise RelocationMismatchError(
                        "wrong_branch_target",
                        f"lookupswitch targets differ at step {step_idx} in {m_label}",
                        class_name=orig_cls.name,
                        method=m_label,
                        step_index=step_idx,
                    )
            else:
                # PushInt, PushLong, PushFloat, PushDouble, Load, Store, IInc, ArrayLoad, ArrayStore,
                # Stack, Arith, Convert, Cmp, NewArray, ArrayLength, AThrow, Monitor*, Return, Nop, AConstNull
                if rins.arg != oins.arg:
                    raise RelocationMismatchError(
                        "operation_mismatch",
                        f"{op} operand {rins.arg!r} != expected {oins.arg!r} at step {step_idx} in {m_label}",
                        class_name=orig_cls.name,
                        method=m_label,
                        step_index=step_idx,
                        original_pc=oins.pc,
                        relocated_pc=rins.pc,
                    )

            if rins.encoding_note != oins.encoding_note or rins.pc != oins.pc:
                harmless_diffs += 1

    return {
        "originalClass": orig_cls.name,
        "relocatedClass": reloc_cls.name,
        "fieldsChecked": len(orig_cls.fields),
        "methodsChecked": len(orig_cls.methods),
        "instructionsChecked": total_insns,
        "stringLiteralsChecked": string_literals_checked,
        "catchTypesChecked": catch_types_checked,
        "harmlessEncodingOrPoolDiffs": harmless_diffs,
    }


# ---------------------------------------------------------------------------
# End-to-End Closure & Relocation Validation Entry Point
# ---------------------------------------------------------------------------


@dataclass
class ProviderUnit:
    provider_id: str
    classes: dict[str, bytes]  # internal_name -> raw .class bytes


def validate_relocation(
    *,
    old_build: ProviderUnit,
    old_libraries: list[ProviderUnit],
    new_classpath: list[ProviderUnit],
    relocated_classes: dict[str, bytes],
    request: dict[str, Any],
    verify_pins: bool = True,
) -> dict[str, Any]:
    try:
        prefix = validate_prefix(str(request["prefix"]))
        entry_points = request.get("entryPoints")
        if not isinstance(entry_points, list) or not entry_points:
            raise RelocationMismatchError("invalid_entry_points", "request.entryPoints must be a non-empty list")

        # 1. Enforce unique provider IDs and caller-owned ordered provider lists when declared in `request`.
        all_units = [old_build, *old_libraries, *new_classpath]
        seen_pids: set[str] = set()
        for u in all_units:
            if u.provider_id in seen_pids:
                raise RelocationMismatchError(
                    "duplicate_provider_id",
                    f"duplicate providerId {u.provider_id!r} across supplied classpath units",
                )
            seen_pids.add(u.provider_id)

        if "oldBuildProvider" in request and request["oldBuildProvider"] != old_build.provider_id:
            raise RelocationMismatchError(
                "provider_order_mismatch",
                f"oldBuild providerId {old_build.provider_id!r} != request.oldBuildProvider {request['oldBuildProvider']!r}",
            )
        if "oldLibraryOrder" in request:
            actual_old_lib_order = [u.provider_id for u in old_libraries]
            if request["oldLibraryOrder"] != actual_old_lib_order:
                raise RelocationMismatchError(
                    "provider_order_mismatch",
                    f"supplied oldLibraries order {actual_old_lib_order} != request.oldLibraryOrder {request['oldLibraryOrder']}",
                )
        if "newClasspathOrder" in request:
            actual_new_order = [u.provider_id for u in new_classpath]
            if request["newClasspathOrder"] != actual_new_order:
                raise RelocationMismatchError(
                    "provider_order_mismatch",
                    f"supplied newClasspath order {actual_new_order} != request.newClasspathOrder {request['newClasspathOrder']}",
                )

        # 2. Parse all `.class` files in oldBuild, oldLibraries, newClasspath, and relocatedClasses.
        def parse_provider(unit: ProviderUnit, role: str) -> tuple[dict[str, ParsedClass], dict[str, str]]:
            parsed_map: dict[str, ParsedClass] = {}
            sha_map: dict[str, str] = {}
            for path_key, blob in sorted(unit.classes.items()):
                pcls = parse_class_bytes(blob, f"{role}:{unit.provider_id}:{path_key}")
                if pcls.name != path_key:
                    raise InvalidClassFileError(
                        f"class internal name {pcls.name!r} does not match path entry {path_key!r} in {unit.provider_id}"
                    )
                parsed_map[path_key] = pcls
                sha_map[path_key] = pcls.sha256
            return parsed_map, sha_map

        parsed_old_build, sha_old_build = parse_provider(old_build, "oldBuild")
        parsed_old_libs: list[tuple[str, dict[str, ParsedClass], dict[str, str]]] = []
        for u in old_libraries:
            pm, sm = parse_provider(u, "oldLibrary")
            parsed_old_libs.append((u.provider_id, pm, sm))

        parsed_new_cp: list[tuple[str, dict[str, ParsedClass], dict[str, str]]] = []
        for u in new_classpath:
            pm, sm = parse_provider(u, "newClasspath")
            parsed_new_cp.append((u.provider_id, pm, sm))

        parsed_relocated: dict[str, ParsedClass] = {}
        sha_relocated: dict[str, str] = {}
        for path_key, blob in sorted(relocated_classes.items()):
            pcls = parse_class_bytes(blob, f"relocated:{path_key}")
            if pcls.name != path_key:
                raise InvalidClassFileError(
                    f"relocated class internal name {pcls.name!r} does not match emitted path {path_key!r}"
                )
            parsed_relocated[path_key] = pcls
            sha_relocated[path_key] = pcls.sha256

        # 2. Verify cryptographic `.class` byte pins vs recorded provenance metadata (no checkout inference).
        pins_checked = False
        if verify_pins:
            pins = request.get("pins")
            if not pins or not isinstance(pins, dict):
                raise RelocationMismatchError("missing_pin", "request.pins must be a non-empty object unless --skip-pins is set")

            if not isinstance(pins.get("oldLibraryOrder", request.get("oldLibraryOrder")), list) and verify_pins:
                raise RelocationMismatchError(
                    "missing_pin",
                    "request must explicitly declare caller-owned oldLibraryOrder when verify_pins=True",
                )
            if "oldBuildProvider" not in request or "oldLibraryOrder" not in request or "newClasspathOrder" not in request:
                raise RelocationMismatchError(
                    "missing_pin",
                    "request must explicitly declare caller-owned oldBuildProvider, oldLibraryOrder, and newClasspathOrder when verify_pins=True",
                )

            actual_provider_digests = {
                old_build.provider_id: sha_old_build,
                **{pid: sm for pid, _, sm in parsed_old_libs},
                **{pid: sm for pid, _, sm in parsed_new_cp},
            }
            exp_prov = pins.get("providerClassSha256")
            if not exp_prov or not isinstance(exp_prov, dict):
                raise RelocationMismatchError("missing_pin", "request.pins missing providerClassSha256")
            if set(exp_prov.keys()) != set(actual_provider_digests.keys()):
                raise RelocationMismatchError(
                    "missing_pin",
                    f"pinned provider set {sorted(exp_prov)} != actual providers {sorted(actual_provider_digests)}",
                )
            for pid, actual_map in sorted(actual_provider_digests.items()):
                exp_map = exp_prov[pid]
                if not isinstance(exp_map, dict) or set(exp_map.keys()) != set(actual_map.keys()):
                    raise RelocationMismatchError("missing_pin", f"class pin set mismatch on provider {pid}")
                for cname, actual_sha in sorted(actual_map.items()):
                    if exp_map.get(cname) != actual_sha:
                        raise RelocationMismatchError(
                            "source_pin_mismatch",
                            f"provider {pid} class {cname} sha256 {actual_sha} != pinned {exp_map.get(cname)}",
                        )

            exp_reloc = pins.get("relocatedClassSha256")
            if not isinstance(exp_reloc, dict):
                raise RelocationMismatchError("missing_pin", "request.pins missing relocatedClassSha256")
            if set(exp_reloc.keys()) != set(sha_relocated.keys()):
                raise RelocationMismatchError(
                    "relocated_pin_mismatch",
                    f"pinned relocated class set {sorted(exp_reloc)} != supplied {sorted(sha_relocated)}",
                )
            for cname, actual_sha in sorted(sha_relocated.items()):
                if exp_reloc.get(cname) != actual_sha:
                    raise RelocationMismatchError(
                        "relocated_pin_mismatch",
                        f"relocated class {cname} sha256 {actual_sha} != pinned {exp_reloc.get(cname)}",
                    )

            for meta_key in ("producerRustFiles", "toolIdentities"):
                mblock = pins.get(meta_key)
                if not mblock or not isinstance(mblock, dict):
                    raise RelocationMismatchError("missing_pin", f"request.pins missing {meta_key}")
                for k, v in mblock.items():
                    if not v or not isinstance(v, str):
                        raise RelocationMismatchError("missing_pin", f"empty pin value for {meta_key}.{k}")
            pins_checked = True

        # 3. Independently resolve ordered old providers (`[oldBuild, *oldLibraries]`) and `newClasspath`.
        ordered_old_units = [(old_build.provider_id, parsed_old_build), *[(pid, pm) for pid, pm, _ in parsed_old_libs]]
        old_selected: dict[str, tuple[str, ParsedClass, list[dict[str, str]]]] = {}
        all_old_names: set[str] = set()
        for pid, pmap in ordered_old_units:
            all_old_names.update(pmap.keys())
        for cname in sorted(all_old_names):
            hits = [(pid, pmap[cname]) for pid, pmap in ordered_old_units if cname in pmap]
            win_pid, win_cls = hits[0]
            shadowed = [{"provider": spid, "sha256": scls.sha256} for spid, scls in hits[1:]]
            old_selected[cname] = (win_pid, win_cls, shadowed)

        new_selected: dict[str, tuple[str, ParsedClass]] = {}
        for pid, pmap, _ in parsed_new_cp:
            for cname, pcls in pmap.items():
                if cname not in new_selected:
                    new_selected[cname] = (pid, pcls)

        # Check newClasspath contains no pre-existing collision with `<prefix>/...`
        for nc in sorted(new_selected.keys()):
            if nc.startswith(prefix + "/"):
                raise RelocationMismatchError(
                    "prefix_collision_with_new",
                    f"new deployment already defines {nc!r} under relocation prefix {prefix!r}",
                )

        # 4. Enforce scope & decode bytecode on all selected old candidate classes that could enter the closure.
        decoded_cache: dict[str, dict[str, list[DecodedInsn]]] = {}
        structural_refs_cache: dict[str, set[str]] = {}

        def ensure_analyzed(cname: str) -> tuple[ParsedClass, dict[str, list[DecodedInsn]], set[str]]:
            _, pcls, _ = old_selected[cname]
            if cname not in decoded_cache:
                dm = check_supported_class_scope(pcls)
                decoded_cache[cname] = dm
                structural_refs_cache[cname] = extract_structural_class_refs(pcls, dm)
            return pcls, decoded_cache[cname], structural_refs_cache[cname]

        # 5. Verify entryPoints exist in `old_selected` and derive `entryReachableClosure` independently.
        entry_roots: list[str] = []
        for ep in entry_points:
            owner = ep["owner"]
            mname = ep["name"]
            mdesc = ep["descriptor"]
            if owner not in old_selected:
                raise UnresolvedLinkageError(
                    f"entry point class {owner!r} not found on oldClasspath",
                    symbol=f"{owner}.{mname}{mdesc}",
                )
            pcls, _, _ = ensure_analyzed(owner)
            if not any(m.name == mname and m.descriptor == mdesc for m in pcls.methods):
                raise UnresolvedLinkageError(
                    f"entry point method {owner}.{mname}{mdesc} not declared on selected old class (provider {old_selected[owner][0]})",
                    symbol=f"{owner}.{mname}{mdesc}",
                )
            if owner not in entry_roots:
                entry_roots.append(owner)

        entry_reachable: set[str] = set()
        new_only_referenced: set[str] = set()
        q: deque[str] = deque(entry_roots)
        while q:
            cur_c = q.popleft()
            if cur_c in entry_reachable:
                continue
            entry_reachable.add(cur_c)
            _, _, srefs = ensure_analyzed(cur_c)
            for ref in sorted(srefs):
                if ref in old_selected:
                    if ref not in entry_reachable:
                        q.append(ref)
                elif ref in new_selected:
                    new_only_referenced.add(ref)
                else:
                    raise UnresolvedLinkageError(
                        f"class {cur_c!r} references missing class {ref!r} absent from both oldClasspath and newClasspath",
                        symbol=ref,
                        referenced_from=cur_c,
                    )

        # 6. Derive `intentionallyExtraCopies` (unreferenced `oldBuild` classes + conservative UTF-8 library mentions)
        #    and verify every extra copy is also well-scoped and free of dangling linkage.
        old_lib_names = set(all_old_names) - set(parsed_old_build.keys())
        extra_from_old_build: set[str] = set(parsed_old_build.keys()) - entry_reachable
        full_expected_copied: set[str] = set(entry_reachable) | set(parsed_old_build.keys())
        extra_from_utf8_mention: set[str] = set()

        wq: deque[str] = deque(sorted(full_expected_copied))
        seen_w: set[str] = set()
        while wq:
            cur_c = wq.popleft()
            if cur_c in seen_w:
                continue
            seen_w.add(cur_c)
            pcls, _, srefs = ensure_analyzed(cur_c)
            for ref in sorted(srefs):
                if ref in old_selected:
                    if ref not in full_expected_copied:
                        full_expected_copied.add(ref)
                        wq.append(ref)
                elif ref in new_selected:
                    new_only_referenced.add(ref)
                else:
                    raise UnresolvedLinkageError(
                        f"copied class {cur_c!r} references missing class {ref!r} absent from both oldClasspath and newClasspath",
                        symbol=ref,
                        referenced_from=cur_c,
                    )
            utf8_mentions = extract_utf8_library_mentions(pcls, old_lib_names)
            for mref in sorted(utf8_mentions):
                if mref not in full_expected_copied and mref in old_selected:
                    full_expected_copied.add(mref)
                    if mref not in entry_reachable:
                        extra_from_utf8_mention.add(mref)
                    wq.append(mref)

        extra_structural_from_build = (full_expected_copied - entry_reachable) - extra_from_old_build - extra_from_utf8_mention
        expected_absent_new_only = set(new_selected.keys()) - set(old_selected.keys())
        expected_rewrite_set = set(full_expected_copied) | expected_absent_new_only

        # 7. Reconcile 100% of the emitted relocated class inventory against `full_expected_copied` & `expected_absent_new_only`.
        expected_emitted_names = {f"{prefix}/{c}" for c in full_expected_copied}
        actual_emitted_names = set(parsed_relocated.keys())

        # Explicitly check that NO new-only absent class was emitted under `<prefix>/` or unprefixed!
        for n_only in sorted(expected_absent_new_only):
            pref_n = f"{prefix}/{n_only}"
            if pref_n in actual_emitted_names or n_only in actual_emitted_names:
                raise RelocationMismatchError(
                    "absent_new_only_class_emitted",
                    f"new-only class {n_only!r} must remain absent from relocated output, but {pref_n!r} was emitted",
                    class_name=n_only,
                )

        missing_emitted = sorted(expected_emitted_names - actual_emitted_names)
        if missing_emitted:
            raise RelocationMismatchError(
                "missing_relocated_class",
                f"missing required relocated class(es): {missing_emitted}",
                class_name=missing_emitted[0],
            )
        extra_emitted = sorted(actual_emitted_names - expected_emitted_names)
        if extra_emitted:
            raise RelocationMismatchError(
                "unexpected_relocated_class",
                f"unexpected extra relocated class(es) emitted outside derived closure: {extra_emitted}",
                class_name=extra_emitted[0],
            )

        # 8. Compare every copied class, field, method, exception handler, constant literal, and instruction 1-to-1!
        per_class_reports = []
        shared_utf8_verifications = []
        provider_bindings = []

        for orig_name in sorted(full_expected_copied):
            win_pid, orig_cls, shadowed = old_selected[orig_name]
            orig_methods = decoded_cache[orig_name]
            reloc_name = f"{prefix}/{orig_name}"
            reloc_cls = parsed_relocated[reloc_name]

            shared_utf8_verifications.extend(find_shared_utf8_class_or_desc_and_string(orig_cls, expected_rewrite_set))
            cls_rep = compare_relocated_class(
                orig_cls=orig_cls,
                orig_methods=orig_methods,
                reloc_cls=reloc_cls,
                rewrite_set=expected_rewrite_set,
                prefix=prefix,
            )
            per_class_reports.append(cls_rep)
            role = (
                "entry_reachable"
                if orig_name in entry_reachable
                else (
                    "extra_old_build_root"
                    if orig_name in extra_from_old_build
                    else ("extra_utf8_mention" if orig_name in extra_from_utf8_mention else "extra_build_transitive")
                )
            )
            provider_bindings.append(
                {
                    "internalName": orig_name,
                    "relocatedName": reloc_name,
                    "closureRole": role,
                    "selectedProvider": win_pid,
                    "selectedOriginalSha256": orig_cls.sha256,
                    "emittedRelocatedSha256": reloc_cls.sha256,
                    "shadowedOldProviders": shadowed,
                    "alsoDefinedInNewDeployment": orig_name in new_selected,
                    "oldOnlyClass": orig_name not in new_selected,
                }
            )

        unreferenced_old_libs = sorted(set(old_selected.keys()) - full_expected_copied)

        return {
            "verdict": "accepted",
            "exitCode": 0,
            "requestId": request.get("requestId"),
            "prefix": prefix,
            "artifacts": {
                "classBytePinsVerified": pins_checked,
                "provenanceMetadataRecorded": pins_checked,
                "relocatedClassCount": len(parsed_relocated),
            },
            "closureSummary": {
                "entryReachableClasses": sorted(entry_reachable),
                "intentionallyExtraFromOldBuild": sorted(extra_from_old_build | extra_structural_from_build),
                "intentionallyExtraFromUtf8Mention": sorted(extra_from_utf8_mention),
                "uncopiedUnreferencedOldLibraryClasses": unreferenced_old_libs,
                "newOnlyAbsentClasses": sorted(expected_absent_new_only),
                "newOnlyReferencedByCopiedClasses": sorted(new_only_referenced),
            },
            "providerBindings": provider_bindings,
            "sharedUtf8ClassAndStringEntries": shared_utf8_verifications,
            "inventoryTotals": {
                "classesChecked": len(per_class_reports),
                "fieldsChecked": sum(r["fieldsChecked"] for r in per_class_reports),
                "methodsChecked": sum(r["methodsChecked"] for r in per_class_reports),
                "instructionsChecked": sum(r["instructionsChecked"] for r in per_class_reports),
                "stringLiteralsChecked": sum(r["stringLiteralsChecked"] for r in per_class_reports),
                "catchTypesChecked": sum(r["catchTypesChecked"] for r in per_class_reports),
                "harmlessEncodingOrPoolDiffs": sum(r["harmlessEncodingOrPoolDiffs"] for r in per_class_reports),
                "unaccountedEmittedClasses": 0,
                "unaccountedInstructions": 0,
            },
            "trustedBoundary": [
                "Independent Python JVMS Ch. 4/6 structural decoder and closure/operand checker (does not claim full JVMS 4.10 StackMapTable frame type-inference; physical JVM runs use java -Xverify:all separately)",
                "classBytePinsVerified checks exact SHA-256 digests of supplied .class bytes; provenanceMetadataRecorded checks non-empty recorded tool/source strings without checkout inference",
            ],
            "scopeRestrictions": [
                "Packaged ordinary Java classes only (unnamed-package classes and JDK-package shadowing refused)",
                "No runtime/invisible annotation metadata attributes (which reference CONSTANT_Utf8 directly without CONSTANT_String indirection)",
                "No invokedynamic, MethodHandle, MethodType, or Dynamic constants",
                "No reflective Class.forName / Class.getName / ClassLoader / ServiceLoader lookups inside relocated code without Previous::binary_name modeling",
                "Fixed ordered built-in classpath loader; <clinit> initializers must not mutate shared non-relocated JDK global state",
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
    except UnsupportedScopeError as exc:
        return {
            "verdict": "unsupported_scope",
            "exitCode": 3,
            "requestId": request.get("requestId"),
            "className": exc.class_name,
            "reason": exc.reason,
        }
    except UnresolvedLinkageError as exc:
        return {
            "verdict": "unresolved_linkage",
            "exitCode": 4,
            "requestId": request.get("requestId"),
            "symbol": exc.symbol,
            "referencedFrom": exc.referenced_from,
            "reason": exc.reason,
        }
    except RelocationMismatchError as exc:
        return {
            "verdict": "mismatch",
            "exitCode": 1,
            "requestId": request.get("requestId"),
            "category": exc.category,
            "offendingSite": {
                "className": exc.class_name,
                "method": exc.method,
                "stepIndex": exc.step_index,
                "originalPc": exc.original_pc,
                "relocatedPc": exc.relocated_pc,
            },
            "reason": exc.reason,
        }


# ---------------------------------------------------------------------------
# Request / Directory / Bundle Loader & CLI
# ---------------------------------------------------------------------------


def _load_dir_classes(root: Path) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    for cf in sorted(root.rglob("*.class")):
        if cf.name in ("module-info.class", "package-info.class"):
            continue
        rel = cf.relative_to(root).with_suffix("").as_posix()
        out[rel] = cf.read_bytes()
    return out


def load_units_from_request(
    request_path: Path, request: dict[str, Any]
) -> tuple[ProviderUnit, list[ProviderUnit], list[ProviderUnit], dict[str, bytes]]:
    base_dir = request_path.parent
    if "artifactBundle" in request:
        bundle_path = (base_dir / request["artifactBundle"]).resolve()
        bundle = json.loads(bundle_path.read_text())

        def decode_class_rows(rows: list[dict[str, Any]], label: str) -> dict[str, bytes]:
            cmap: dict[str, bytes] = {}
            for row in rows:
                iname = row["internalName"]
                if iname in cmap:
                    raise InvalidClassFileError(f"duplicate class key {iname!r} in {label}")
                raw = bytes.fromhex(row["bytesHex"])
                if sha256_bytes(raw) != row["sha256"]:
                    raise InvalidClassFileError(f"bundle sha256 mismatch for {label}:{iname}")
                cmap[iname] = raw
            return cmap

        def decode_unit(uobj: dict[str, Any]) -> ProviderUnit:
            pid = uobj["providerId"]
            return ProviderUnit(provider_id=pid, classes=decode_class_rows(uobj["classes"], pid))

        old_b = decode_unit(bundle["oldBuild"])

        def order_units(raw_list: list[dict[str, Any]], req_order_key: str, section_label: str) -> list[ProviderUnit]:
            by_id: dict[str, ProviderUnit] = {}
            for uobj in raw_list:
                unit = decode_unit(uobj)
                if unit.provider_id in by_id:
                    raise InvalidClassFileError(f"duplicate providerId {unit.provider_id!r} in bundle.{section_label}")
                by_id[unit.provider_id] = unit
            if req_order_key in request:
                wanted_order = request[req_order_key]
                if not isinstance(wanted_order, list) or len(wanted_order) != len(set(wanted_order)):
                    raise InvalidClassFileError(f"request.{req_order_key} must be a duplicate-free list of provider IDs")
                if set(wanted_order) != set(by_id.keys()):
                    raise InvalidClassFileError(
                        f"request.{req_order_key} {wanted_order} does not match bundle.{section_label} providers {sorted(by_id)}"
                    )
                # Caller-owned request order governs provider precedence!
                return [by_id[pid] for pid in wanted_order]
            return [decode_unit(u) for u in raw_list]

        old_libs = order_units(bundle["oldLibraries"], "oldLibraryOrder", "oldLibraries")
        new_cp = order_units(bundle["newClasspath"], "newClasspathOrder", "newClasspath")
        reloc_map = decode_class_rows(bundle["relocatedClasses"], "relocated")
        return old_b, old_libs, new_cp, reloc_map

    # Filesystem directory tree mode (for replaying on a second input tree without JSON hex bundles!).
    def load_fs_unit(spec: dict[str, Any]) -> ProviderUnit:
        p = (base_dir / spec["path"]).resolve()
        return ProviderUnit(provider_id=spec["providerId"], classes=_load_dir_classes(p))

    old_b = load_fs_unit(request["oldBuildDir"])
    old_libs = [load_fs_unit(s) for s in request["oldLibraryDirs"]]
    new_cp = [load_fs_unit(s) for s in request["newClasspathDirs"]]
    reloc_dir = (base_dir / request["relocatedOutputDir"]).resolve()
    return old_b, old_libs, new_cp, _load_dir_classes(reloc_dir)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--request", type=Path, required=True, help="Caller-owned relocation validation request JSON")
    parser.add_argument("--skip-pins", action="store_true", help="Skip request.pins provenance verification")
    parser.add_argument("--json", action="store_true", help="Print full JSON decision")
    args = parser.parse_args(argv)

    req_path = args.request.resolve()
    req = json.loads(req_path.read_text())
    try:
        old_b, old_libs, new_cp, reloc_map = load_units_from_request(req_path, req)
    except InvalidClassFileError as exc:
        report = {
            "verdict": "invalid_classfile",
            "exitCode": 2,
            "requestId": req.get("requestId"),
            "reason": exc.reason,
            "where": exc.where,
        }
    else:
        report = validate_relocation(
            old_build=old_b,
            old_libraries=old_libs,
            new_classpath=new_cp,
            relocated_classes=reloc_map,
            request=req,
            verify_pins=not args.skip_pins,
        )

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=False))
    else:
        verdict = report["verdict"]
        if verdict == "accepted":
            inv = report["inventoryTotals"]
            print(
                f"ACCEPTED {report.get('requestId')} (prefix={report['prefix']!r}): "
                f"{inv['classesChecked']} classes, {inv['methodsChecked']} methods, "
                f"{inv['instructionsChecked']} insns, {len(report['sharedUtf8ClassAndStringEntries'])} shared-UTF8 literals verified"
            )
        else:
            print(f"REJECTED ({verdict}) {report.get('requestId')}: {report.get('reason')}")
    return int(report["exitCode"])


if __name__ == "__main__":
    raise SystemExit(main())
