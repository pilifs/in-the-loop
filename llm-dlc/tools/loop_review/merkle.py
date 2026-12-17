"""Ordered commitments in the local engine, with a separate source-only reader."""

from bisect import bisect_left
import re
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


class _Table(native.Prepared):
    def common_prefix(self, other):
        # Both handles stay live during the call.
        return self.query({"CommonPrefix": other._handle})


class Index:
    """Prepare once. Inputs are validated application records in canonical order."""

    def __init__(self, records):
        if not records:
            raise ValueError("empty evidence index")
        self.count = len(records)
        self.table = _Table({"Evidence": records}) if native.library() else None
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

    def first(self, mask):
        """Select by original position. A negative result carries just the root."""
        if self.table:
            return self.table.query({"FirstEvidence": mask})
        position = next((i for i, node in enumerate(self.levels[0]) if node[0] & mask), None)
        return self.select(0, [] if position is None else [position])

    def common_prefix(self, other):
        """Return a record count, including when the shorter stream is a prefix."""
        if self.table:
            return self.table.common_prefix(other.table)
        for i, (a, b) in enumerate(zip(self.levels[0], other.levels[0])):
            if a != b:
                return i
        return min(self.count, other.count)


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


def verify_first(root, mask, shown, hidden):
    """Require one matching position with a clear prefix, or a clear root."""
    if len(shown) > 1:
        raise ValueError("expected at most one matching position")
    if native.library():
        try:
            return native.query({"VerifyFirst": [mask, [root, shown, hidden]]})
        except ValueError as exc:
            raise ValueError("invalid path or selection is not the first match") from exc
    omitted = verify(root, shown, hidden)
    if shown:
        position, labels, _ = shown[0]
        if not labels & mask or any(n[0] & mask for n in hidden[:position.bit_count()]):
            raise ValueError("selection is not the first match")
    elif omitted & mask:
        raise ValueError("selection omitted the first match")
    return omitted


def verify_boundary(position, left, right):
    """Each side supplies a trusted root, a record or EOF, and its path."""
    def valid(n):
        return type(n) is int and 0 <= n < 2**64

    def parts(value, size):
        if type(value) not in (list, tuple) or len(value) != size:
            raise ValueError("invalid comparison shape")
        return value

    def pair(raw):
        label, pin = parts(raw, 2)
        if not valid(label) or type(pin) is not str or not re.fullmatch("[0-9a-f]{64}", pin):
            raise ValueError("invalid comparison opening")
        return [label, pin]

    def checked(side):
        root, record, hidden = parts(side, 3)
        n, node = parts(root, 2)
        if (not valid(n) or not n or position > n or type(hidden) not in (list, tuple)
                or len(hidden) > 64 or (position == n) != (record is None) or record is None and hidden):
            raise ValueError("invalid comparison boundary")
        return [n, pair(node)], None if record is None else pair(record), list(map(pair, hidden))

    def prior(root, record, hidden):
        if record is None:
            return root[1]
        verify(root, [(position, *record)], hidden)
        node = None
        for sibling in reversed(hidden[:position.bit_count()]):
            node = sibling if node is None else _join(sibling, node)
        return node

    if not valid(position):
        raise ValueError("invalid common prefix length")
    left, right = checked(left), checked(right)
    if native.library():
        ok = native.query({"VerifyBoundary": [position, left, right]})
    else:
        ok = prior(*left) == prior(*right) and (left[1] is None or left[1] != right[1])
    if not ok:
        raise ValueError("first difference disagrees with the supplied roots")
