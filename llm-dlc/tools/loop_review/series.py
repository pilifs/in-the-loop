"""Share related private files or restore one independently pinned version."""
import hashlib
from pathlib import Path
import struct
import sys

from . import PORTABLE, bundle, digest, encode, files, native

LIMIT = 64 << 20
AUDIT = 1 << 30
MAGIC = b"ITLSER01"
HEADER = struct.Struct("<32sQ")


def read(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("series or input exceeds 64 MiB")
    return raw


def _source(raw, pin, *, selected=None, audit=None):
    """Independent zipapp reader. Index literal ranges without expanding other members."""
    if digest(raw) != pin or not raw.startswith(MAGIC) or len(raw) == len(MAGIC):
        raise ValueError("invalid series or different transport digest")
    view = memoryview(raw)
    blocks, ends, rows = [], [0], []
    pos = len(MAGIC)
    output = bytearray()

    def word():
        nonlocal pos
        if pos + 4 > len(raw):
            raise ValueError("truncated series instruction")
        pos += 4
        return int.from_bytes(view[pos - 4:pos], "little")

    while pos < len(raw):
        if len(rows) == 65536 or pos + HEADER.size > len(raw):
            raise ValueError("too many files or truncated series")
        claimed, length = HEADER.unpack_from(raw, pos)
        pos += HEADER.size
        extract = selected is not None and len(rows) == selected[0]
        if length > 256 << 20 or extract and (length > LIMIT or claimed.hex() != selected[1]):
            raise ValueError("series member too large or different digest")
        if audit is not None:
            if length > audit:
                raise ValueError("series audit exceeds byte limit")
            audit -= length
        check = hashlib.sha256() if extract or audit is not None else None
        left = length
        while left:
            tag = word()
            if tag >> 31:
                start = word()
                stop = start + (tag & 0x7fffffff)
                if start == stop or stop > len(blocks):
                    raise ValueError("unknown series blocks")
            else:
                if not 1 <= tag <= 8192 or tag < 512 and tag != left or pos + tag > len(raw):
                    raise ValueError("invalid series literal")
                start, stop = len(blocks), len(blocks) + 1
                blocks.append(view[pos:pos + tag])
                ends.append(ends[-1] + tag)
                pos += tag
            left -= ends[stop] - ends[start]
            if left < 0:
                raise ValueError("series member overrun")
            if check:
                for k in range(start, stop):
                    check.update(blocks[k])
                    if extract:
                        output.extend(blocks[k])
        if check and check.digest() != claimed:
            raise ValueError(f"digest mismatch for series member {len(rows) + 1}")
        rows.append([claimed.hex(), length, pos])
    if selected is None:
        return rows
    if selected[0] >= len(rows):
        raise ValueError("missing series member")
    return bytes(output)


def _check(raw, pin):
    bundle.unhex(pin)
    if type(raw) is not bytes or len(raw) > LIMIT:
        raise ValueError("expected immutable series bytes up to 64 MiB")


def inventory(raw, pin, *, audit=False):
    """List claimed hashes and sizes. Only audit=True verifies every member."""
    _check(raw, pin)
    budget = AUDIT if audit else None
    if native.library():
        return native.read(raw, {"Series": {"List": [pin, budget]}})
    return _source(raw, pin, audit=budget)


def restore(raw, pin, number, expected):
    """Members are one-based in the CLI and scripts. Require both original pins."""
    _check(raw, pin)
    bundle.unhex(expected)
    if type(number) is not int or not 1 <= number <= 65536:
        raise ValueError("expected a positive member number up to 65536")
    if native.library():
        return native.read(raw, {"Series": {"Restore": [pin, number - 1, expected, LIMIT]}}, binary=True)
    return _source(raw, pin, selected=(number - 1, expected))


def member(path, selection, expected):
    number, pin = selection
    return restore(read(path), pin, int(number), expected)


class Writer:
    """Hold uncommitted fragments privately until the caller accepts the entire input."""

    def __init__(self, base=None):
        if not native.library():
            raise ValueError("writing a series needs the compiled checkout engine")
        self._writer = native.Series()
        self._start = self._count = 0
        self._base = None
        self._transport = hashlib.sha256()
        self._length = 0
        self._parts = []
        self._members = []
        if base is not None:
            raw, pin = base
            _check(raw, pin)
            self._start = self._count = self._writer.resume(raw, pin)
            self._base = pin
            self._transport.update(raw)
            self._length = len(raw)

    def add(self, data, *, append=False):
        if type(data) is not bytes or len(data) > LIMIT:
            raise ValueError("expected immutable input bytes up to 64 MiB")
        if self._writer is None:
            raise ValueError("reopen a pinned series after an interrupted append")
        # The native writer may have advanced before a host failure.
        # Mark the cursor unusable until the complete fragment is retained.
        cursor, self._writer = self._writer, None
        part = cursor.write(data, self._count, append)
        pin, size = HEADER.unpack_from(part, 0 if self._count else len(MAGIC))
        if self._length + len(part) > LIMIT or size > LIMIT:
            raise ValueError("series or member exceeds 64 MiB")
        self._transport.update(part)
        self._length += len(part)
        self._parts.append(part)
        self._count += 1
        self._members.append([pin.hex(), size, self._length])
        self._writer = cursor
        return pin.hex()

    def save(self, path):
        if self._writer is None:
            raise ValueError("cannot save after an interrupted append")
        if not self._parts:
            raise ValueError("expected at least one new member")
        packet = b"".join(self._parts)
        files.put(path, packet)
        pin = self._transport.hexdigest()
        return dict(sha256=pin, bytes=self._length, after=self._start,
                    baseSha256=self._base, addedBytes=len(packet), addedSha256=digest(packet) if self._base else pin,
                    members=[row.copy() for row in self._members])


def _portable(copies, replay):
    """Reference walk. The caller has audited all file bytes, including duplicates."""
    known, points, children, tips = {}, [], {}, []
    for i in sorted(range(len(copies)), key=lambda i: (-copies[i][0], copies[i][1])):
        if copies[i] in known:
            continue
        parent = None
        path = replay(i)
        if not path or path[-1] != copies[i]:
            raise ValueError("replay did not reach the expected boundary")
        previous = 0
        for n, cut in enumerate(path, 1):
            if cut[0] <= previous:
                raise ValueError("invalid journal boundary")
            previous = cut[0]
            if cut in known:
                if points[known[cut]]["parent"] != parent:
                    raise ValueError("inconsistent journal parents")
            else:
                if parent is None and points:
                    raise ValueError("different signed registrations")
                known[cut] = len(points)
                children.setdefault(parent, []).append(len(points))
                points.append(dict(parent=parent, copy=i, records=n))
            parent = known[cut]
        tips.append(parent)
    forks = [[p, children[p]] for p in children if len(children[p]) > 1]
    forks.sort(key=lambda pair: (points[pair[0]]["records"], pair[0]))
    return dict(points=points, copies=[known[cut] for cut in copies], tips=tips, forks=forks)


def histories(copies, verify, *, transport=None):
    """Audit loose bytes or a series before using the engine's replay plan.
    verify(index, raw, sha) must check the entire file and return (length,
    digest) tuples for all verified boundaries, including the last one.
    """
    if transport is None:
        loose = []
        total = 0
        for raw in copies:
            if type(raw) is not bytes or len(raw) > LIMIT or len(loose) >= 65536:
                raise ValueError("expected up to 65536 immutable copies of at most 64 MiB each")
            total += len(raw)
            if total > AUDIT:
                raise ValueError("copies exceed the audit limit")
            loose.append(raw)
        pins = [(len(raw), digest(raw)) for raw in loose]
        load = loose.__getitem__
    else:
        packet = copies
        # Only audited bytes may be covered by a longer replay. A supplied
        # header or a matching outer pin alone cannot establish a prefix.
        pins = [(size, sha) for sha, size, _ in inventory(packet, transport, audit=True)]

        def load(i):
            return restore(packet, transport, i + 1, pins[i][1])

    if not pins or any(not size for size, _ in pins):
        raise ValueError("expected nonempty copies of one journal")

    def replay(i):
        return verify(i, load(i), pins[i][1])

    if not native.library():
        return _portable(pins, replay)
    plan = native.Prepared({"Copies": pins})
    result = plan.query({"Copies": None})
    while type(result) is int:
        result = plan.query({"Copies": [result, replay(result)]})
    if isinstance(result, str):
        if result == "Root":
            raise ValueError("different signed registrations")
        raise ValueError(f"inconsistent journal boundaries ({result})")
    return result


def arguments(parser):
    parser.add_argument("file", type=Path, help="private series, or a new output file with --add")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--expect", help="require this SHA-256 of the entire series")
    if not PORTABLE:
        mode.add_argument("--add", type=Path, nargs="+", metavar="FILE", help="encode these files in order")
        parser.add_argument("--after", nargs=2, metavar=("BASE", "SHA256"),
                            help="with --add write only the extension to this pinned series")
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--audit", action="store_true", help="check every member digest, up to 1 GiB expanded")
    operation.add_argument("--get", nargs=2, metavar=("NUMBER", "SHA256"),
                           help="check and extract one member by position (from 1) and original digest")
    parser.add_argument("--out", type=Path, help="new file for --get")


def run(args, offline):
    sys.addaudithook(offline)
    if bool(args.out) != bool(args.get):
        raise ValueError("use --get NUMBER SHA256 with --out FILE")
    if args.expect is None:
        if args.get or args.audit:
            raise ValueError("use --expect to read an existing series")
        writer = Writer((read(args.after[0]), args.after[1]) if args.after else None)
        for path in args.add:
            writer.add(read(path))
        result = writer.save(args.file)
    else:
        if getattr(args, "after", None):
            raise ValueError("--after needs --add")
        raw = read(args.file)
        if args.get:
            number, sha = args.get
            member = restore(raw, args.expect, int(number), sha)
            files.put(args.out, member)
            result = dict(member=int(number), bytes=len(member), sha256=sha)
        else:
            members = inventory(raw, args.expect, audit=args.audit)
            result = dict(sha256=args.expect, bytes=len(raw), members=members, audited=args.audit)
    print(encode(result).decode())
    return 0
