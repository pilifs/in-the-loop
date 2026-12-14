"""Changed copies of a release, each differing from it in one instruction of one named method.

A control keeps the class and method names and the method's length, so nothing but the digest and
the behaviour tells the copy from the original. The instruction is found by decoding the method and
must be the only one of its kind there; a release whose method reads differently has no such control.
"""
import hashlib
import struct
import zipfile

from stream_machine import ClassFile, Refuse, instructions

CODEC = "org/apache/commons/codec/digest/XXHash32"
SAFE = "net/jpountz/xxhash/StreamingXXHash32JavaSafe"
BASE = "net/jpountz/xxhash/AbstractStreamingXXHash32Java"
FACTORY = "net/jpountz/xxhash/XXHashFactory"
UTILS = "net/jpountz/util/SafeUtils"


def _decoded(cls, method):
    code = method.code
    return code, [(pc, o, code[pc + 1:pc + size]) for pc, o, size in instructions(code)]


def _only(found, what):
    if len(found) != 1:
        raise Refuse(f"control site: {len(found)} candidates for {what}")
    return found[0]


def _drop_write(field):
    """Replace the one `putfield field` of the method by `pop2`: the receiver and the value are dropped."""
    def change(cls, method):
        code, rows = _decoded(cls, method)
        pc = _only([pc for pc, o, arg in rows if o == 0xb5 and cls.member(struct.unpack(">H", arg)[0])[1] == field],
                   "the write of " + field)
        return pc, code[pc:pc + 3], bytes([0x58, 0, 0])
    return change


def _short_copy(field):
    """Turn the `16 - field` of the stripe-completing copy into `15 - field`."""
    def change(cls, method):
        code, rows = _decoded(cls, method)
        sites = []
        for i, (pc, o, arg) in enumerate(rows[:-3]):
            following = rows[i + 1:i + 4]
            if (o == 0x10 and arg == b"\x10" and following[0][1] == 0x2a and following[1][1] == 0xb4
                    and cls.member(struct.unpack(">H", following[1][2])[0])[1] == field and following[2][1] == 0x64):
                sites.append(pc)
        if not sites:
            raise Refuse("control site: no 16 - " + field)
        pc = sites[0]  # the first is the copy that completes a stripe
        return pc, code[pc:pc + 2], bytes([0x10, 15])
    return change


def _signed_return(cls, method):
    """Drop the mask of the returned long, so that an int with bit 31 set is widened with its sign."""
    code, rows = _decoded(cls, method)
    sites = []
    for i, (pc, o, arg) in enumerate(rows[:-2]):
        if o == 0x14 and rows[i + 1][1] == 0x7f and rows[i + 2][1] == 0xad:
            tag, raw = cls.pool[struct.unpack(">H", arg)[0]]
            if tag == 5 and struct.unpack(">q", raw)[0] == 0xffffffff:
                sites.append(pc)
    pc = _only(sites, "the mask of the returned long")
    return pc, code[pc:pc + 4], bytes(4)


def _reversed_check(cls, method):
    """Make the factory's first self-check throw where the two digests are equal."""
    code, rows = _decoded(cls, method)
    sites = []
    for pc, o, arg in rows:
        if o == 0x9f:
            new = code[pc + 3]
            if new == 0xbb and cls.class_at(struct.unpack_from(">H", code, pc + 4)[0]) == "java/lang/AssertionError":
                sites.append(pc)
    pc = _only(sites, "the 32-bit self-check")
    return pc, code[pc:pc + 1], bytes([0xa0])


def _wrong_shift(cls, method):
    """Read the second byte of a little-endian word nine bits up."""
    code, rows = _decoded(cls, method)
    # `8` as a shift distance, or as the factor of one (`8 * i`), and not as a bound on a length.
    sites = [pc for i, (pc, o, arg) in enumerate(rows[:-2]) if o == 0x10 and arg == b"\x08"
             and (rows[i + 1][1] == 0x78 or rows[i + 2][1] == 0x68)]
    pc = _only(sites, "the shift of the second byte")
    return pc, code[pc:pc + 2], bytes([0x10, 9])


CONTROLS = {
    "codec": {
        "stale-reset": (CODEC, "reset", "()V", _drop_write("pos"),
                        "a reset that leaves the earlier tail live"),
        "missing-crossing-byte": (CODEC, "update", "([BII)V", _short_copy("pos"),
                                  "the copy that completes a stripe takes one byte fewer"),
        "signed-widening": (CODEC, "getValue", "()J", _signed_return,
                            "the digest is widened with its sign"),
        # 1.13 assembles a word in fromLittleEndian, where every later byte moves with the second; 1.14 in getInt.
        "swapped-helper": (CODEC, ("fromLittleEndian", "getInt"), ("([BII)J", "([BI)I"), _wrong_shift,
                           "the little-endian read shifts its second byte by nine"),
    },
    "lz4": {
        "stale-reset": (BASE, "reset", "()V", _drop_write("memSize"),
                        "a reset that leaves the earlier tail live"),
        "missing-crossing-byte": (SAFE, "update", "([BII)V", _short_copy("memSize"),
                                  "the copy that completes a stripe takes one byte fewer"),
        "throwing-self-check": (FACTORY, "<init>", "(Ljava/lang/String;)V", _reversed_check,
                                "the factory's self-check throws on equal digests"),
        "swapped-helper": (UTILS, "readIntLE", "([BI)I", _wrong_shift,
                           "the little-endian read shifts its second byte by nine"),
    },
}


def changed(jar, dest, family, name):
    """Write the changed archive. Return where it differs and both class digests."""
    owner, method, desc, change, meaning = CONTROLS[family][name]
    site = None
    with zipfile.ZipFile(jar) as source, zipfile.ZipFile(dest, "w") as target:
        for entry in source.infolist():
            raw = source.read(entry)
            if entry.filename == owner + ".class":
                cls = ClassFile(raw, jar.name)
                if isinstance(method, tuple):  # the first helper of that role this release has
                    method, desc = next(k for k in zip(method, desc) if k in cls.methods)
                body = cls.methods[method, desc]
                pc, old, new = change(cls, body)
                if raw.count(body.code) != 1 or len(old) != len(new):
                    raise Refuse(f"control site: {owner}.{method} is not a unique body")
                patched = body.code[:pc] + new + body.code[pc + len(new):]
                site = {"class": owner, "method": method + desc, "pc": pc, "was": old.hex(), "is": new.hex(),
                        "meaning": meaning, "originalClassSha256": cls.sha256}
                raw = raw.replace(body.code, patched, 1)
                site["changedClassSha256"] = hashlib.sha256(raw).hexdigest()
            target.writestr(entry, raw)
    if site is None:
        raise Refuse(f"control site: {jar.name} has no {owner}")
    with open(dest, "rb") as stream:
        site["archiveSha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    return site
