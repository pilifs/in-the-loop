"""Ordered commitments in the local engine, with a separate source-only reader."""

from bisect import bisect_left
import struct

from . import digest, native


def _pair(node):
    return struct.pack(">Q", node[0]) + bytes.fromhex(node[1])


def _leaf(offset, record):
    return [record[0], digest(struct.pack(">BQ", 0, offset) + _pair(record))]


def _join(a, b):
    return [a[0] | b[0], digest(b"\x01" + _pair(a) + _pair(b))]


def _split(start, end):
    return start + (1 << ((end - start - 1).bit_length() - 1))


class Index:
    """Prepare once. Inputs are validated application records in canonical order."""

    def __init__(self, records):
        if not records:
            raise ValueError("empty evidence index")
        self.count = len(records)
        self.table = native.Prepared({"Evidence": records}) if native.library() else None
        if not self.table:
            # Bottom-up paired levels, carrying an odd final range unchanged.
            level = [_leaf(i, record) for i, record in enumerate(records)]
            self.levels = [level]
            while len(level) > 1:
                level = [_join(a, b) for a, b in zip(level[::2], level[1::2])] + (level[-1:] if len(level) % 2 else [])
                self.levels.append(level)

    def select(self, mask, positions):
        if self.table:
            return self.table.query({"Evidence": [mask, positions]})
        selected, hidden = [], []

        def visit(start, end):
            n = (end - start - 1).bit_length()
            node = self.levels[n][start >> n]
            if not mask & node[0]:
                i = bisect_left(positions, start)
                if i == len(positions) or positions[i] >= end:
                    hidden.append(node)
                    return
            if end - start == 1:
                selected.append(start)
                return
            mid = _split(start, end)
            visit(start, mid)
            visit(mid, end)

        visit(0, self.count)
        return [[self.count, self.levels[-1][0]], selected, hidden]


def verify(root, shown, hidden):
    """Given checked shapes, sorted positions and digests, return all omitted bits."""
    if native.library():
        return native.query({"VerifyEvidence": [root, shown, hidden]})
    entries, siblings = iter(shown), iter(hidden)
    current = next(entries, None)
    omitted = 0

    def rebuild(start, end):
        nonlocal current, omitted
        if current is None or current[0] >= end:
            node = next(siblings, None)
            if node is None:
                raise ValueError("missing evidence node")
            omitted |= node[0]
            return node
        if end - start == 1:
            record, current = current, next(entries, None)
            return _leaf(start, record[1:])
        mid = _split(start, end)
        return _join(rebuild(start, mid), rebuild(mid, end))

    if rebuild(0, root[0]) != root[1] or current is not None or next(siblings, None) is not None:
        raise ValueError("selection differs from the evidence root")
    return omitted
