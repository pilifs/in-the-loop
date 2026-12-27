"""Compare pinned store inventories with independently planned representations of allowed cuts."""

from collections import Counter
from contextlib import closing
import hashlib
import re
import zlib


CHUNK = 64 * 1024
LOGICAL = ("occurrence", "stream", "generation", "cutId", "sha256", "bytes", "access")


def _require(ok):
    if not ok:
        raise ValueError("invalid store evidence")


def _matches(row, expected):
    # JSON true must never stand for version, length or count 1.
    return isinstance(row, dict) and all(k in row and type(row[k]) is type(v) and row[k] == v
                                         for k, v in expected.items())


def _exact(row, expected):
    return _matches(row, expected) and row.keys() == expected.keys()


def _part(row):
    _require(isinstance(row["key"], str) and row["key"])
    _require(type(row["bytes"]) is int and row["bytes"] >= 0 and re.fullmatch("[0-9a-f]{64}", row["sha256"]))
    return row["key"], row["bytes"], row["sha256"]


def _listing(inventory, cutoff, counts, issue):
    snapshot, pages = inventory["snapshot"], inventory["pages"]
    _require(isinstance(snapshot, str) and snapshot and isinstance(pages, list))
    complete = bool(pages)
    objects = {}
    for number, page in enumerate(pages, 1):
        _require(isinstance(page, dict))
        complete &= page.keys() == {"page", "snapshot", "last", "objects"}
        complete &= _matches(page, dict(page=number, snapshot=snapshot, last=number == len(pages)))
        _require(isinstance(page["objects"], list))
        for row in page["objects"]:
            _require(isinstance(row, dict) and row.keys() <= {"key", "bytes", "sha256", "file", "receipt"})
            key, size, _ = _part(row)
            counts["objects"] += 1
            counts["bytes"] += size
            counts["receipts"] += int(row.get("receipt") is not None)
            if key in objects:
                issue("duplicate-object")
                complete = False
            objects[key] = row
    final = dict(snapshot=snapshot, through=cutoff, objects=counts["objects"])
    if not complete or not _exact(inventory["reconciled"], final):
        issue("incomplete-listing")
        return None  # A hole in the listing is not evidence of a missing object.
    return objects


def _blocks(parts, read):
    for part in parts:
        digest, remaining = hashlib.sha256(), part["bytes"]
        with read(part["file"]) as source:
            while block := source.read(min(CHUNK, remaining + 1)):
                remaining -= len(block)
                _require(remaining >= 0)
                digest.update(block)
                yield block
        _require(remaining == 0 and digest.hexdigest() == part["sha256"])


def _decoded(blocks, encoding):
    if encoding == "identity":
        yield from blocks
        return
    # A part boundary may split a gzip member, or each part can be a member.
    decoder = None
    for block in blocks:
        while block:
            if decoder is None or decoder.eof:
                decoder = zlib.decompressobj(31)
            yield decoder.decompress(block, CHUNK)
            block = decoder.unused_data if decoder.eof else decoder.unconsumed_tail
    _require(decoder is not None and decoder.eof)


def _verify(identity, parts, read):
    expected, remaining, _, _, encoding = identity
    digest = hashlib.sha256()
    with closing(_blocks(parts, read)) as blocks:
        for block in _decoded(blocks, encoding):
            remaining -= len(block)
            _require(remaining >= 0)
            digest.update(block)
    _require(remaining == 0 and digest.hexdigest() == expected)


def check_store(store, cutoff, allowed, plan, inventory, read, issue):
    """Report only fixed reasons and counts. Only the caller's store-local reader opens data."""
    return check_occurrences(store, cutoff, allowed, plan, inventory, read, issue, set())


def check_occurrences(store, cutoff, allowed, plan, inventory, read, issue, verified):
    """Optionally retain exact matches in caller-owned protected state, including a partial match."""
    verified.clear()
    counts = dict(expected=len(allowed), parts=0, objects=0, bytes=0, receipts=0, verified=0)
    _require(store in ("archive", "private", "legacy", "replacement") and type(cutoff) is int and cutoff > 0)
    pin = dict(store=store, cutoff=cutoff)
    if (not _matches(plan, pin) or plan.keys() != {"store", "cutoff", "items"}
            or not _matches(inventory, dict(pin, source="origin"))
            or inventory.keys() != {"store", "cutoff", "source", "snapshot", "pages", "reconciled"}):
        issue("unverified-store")
        return counts
    _require(isinstance(plan["items"], list))
    seen = Counter(item["occurrence"] for item in plan["items"])
    expected, groups, ambiguous = {}, {}, set()
    for item in plan["items"]:
        occurrence = item["occurrence"]
        if seen[occurrence] > 1:
            issue("duplicate-occurrence")
            continue
        if occurrence not in allowed:
            issue("forbidden-occurrence")
            continue
        record = allowed[occurrence]
        if item.keys() != {*LOGICAL, "parts", "encoding"} or not _matches(item, {k: record[k] for k in LOGICAL}):
            issue("logical-mismatch")
            continue
        if store in ("legacy", "replacement") and item["access"] != "public":
            issue("forbidden-access")
            continue
        if item["encoding"] not in ("identity", "gzip"):
            issue("unverified-encoding")
            continue
        _require(isinstance(item["parts"], list) and item["parts"])
        _require(all(isinstance(p, dict) and p.keys() == {"key", "bytes", "sha256"} for p in item["parts"]))
        parts = tuple(_part(p) for p in item["parts"])
        identity = tuple(item[k] for k in ("sha256", "bytes", "generation", "access", "encoding"))
        for key, size, digest in parts:
            # A and A+B can legitimately use the same encoded part. Only its physical
            # scope and encoding belong here. Verify each ordered whole below.
            spec = (size, digest, item["generation"], item["access"], item["encoding"])
            if expected.setdefault(key, spec) != spec:
                ambiguous.add(key)
        groups.setdefault((identity, parts), []).append(occurrence)

    for _ in allowed.keys() - seen.keys():
        issue("missing-plan")
    counts["parts"] = len(expected)
    objects = _listing(inventory, cutoff, counts, issue)
    if objects is None:
        return counts
    for _ in objects.keys() - expected.keys():
        issue("extra-object")
    for _ in expected.keys() - objects.keys():
        issue("missing-object")
    for _ in ambiguous:
        issue("ambiguous-part")

    ready = {}
    for key, row in objects.items():
        if key not in expected or key in ambiguous:
            continue
        size, digest, generation, access, encoding = expected[key]
        part = dict(key=key, bytes=size, sha256=digest)
        receipt = dict(part, store=store, source="origin", generation=generation, access=access, encoding=encoding)
        if not _matches(row, part):
            issue("physical-mismatch")
        elif not _exact(row.get("receipt"), receipt):
            issue("unverified-receipt")
        elif not isinstance(row.get("file"), str) or not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}", row["file"]):
            issue("unverified-file")
        else:
            ready[key] = row

    # Share one read only after matching each logical occurrence to the independent authority.
    for (identity, parts), occurrences in groups.items():
        if all(key in ready for key, _, _ in parts):
            try:
                _verify(identity, [ready[key] for key, _, _ in parts], read)
            except (OSError, ValueError, zlib.error):
                issue("unverified-bytes")
            else:
                verified.update(occurrences)
                counts["verified"] += len(occurrences)
    return counts
