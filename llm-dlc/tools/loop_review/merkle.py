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
        return self._select(mask, positions, 0)

    def since(self, count, mask):
        """Only new matches plus the commitments needed to authenticate both cuts."""
        if type(count) is not int or not 0 < count <= self.count:
            raise ValueError("invalid evidence prefix")
        if self.table:
            return self.table.query({"EvidenceSince": [count, mask]})
        return self._select(mask, (), count)

    def _select(self, mask, positions, cut):
        selected, hidden = [], []

        def visit(start, end):
            n = (end - start - 1).bit_length()
            node = self.levels[n][start >> n]
            if end <= cut or start >= cut and not mask & node[0]:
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
    return _verify(root, shown, hidden)


def _verify(root, shown, hidden, store=None, prior=None):
    cut = prior[0] if prior else 0
    frontier = []
    entries, siblings = iter(shown), iter(hidden)
    current = next(entries, None)
    omitted = 0

    def rebuild(start, end):
        nonlocal current, omitted
        revealed = current is not None and current[0] < end
        if not revealed and not start < cut < end:
            node = next(siblings, None)
            if node is None:
                raise ValueError("missing evidence node")
            if end <= cut:
                frontier.append(node)
            else:
                omitted |= node[0]
        elif end - start == 1:
            if current[0] != start:
                raise ValueError("unordered or repeated evidence")
            record, current = current, next(entries, None)
            node = _leaf(start, record[1:])
        else:
            mid = _split(start, end)
            node = _join(rebuild(start, mid), rebuild(mid, end))
        if store:
            store(start, end, node, revealed)
        return node

    if not 0 < root[0] < 2**64 or rebuild(0, root[0]) != root[1] or current is not None or next(siblings, None) is not None:
        raise ValueError("selection differs from the evidence root")
    if prior:
        prefix = frontier.pop()
        while frontier:
            prefix = _join(frontier.pop(), prefix)
        if prefix != prior[1]:
            raise ValueError("extension rewrites an earlier record")
    return omitted


class Withheld(ValueError):
    def __init__(self, start, length):
        self.start, self.length = start, length
        super().__init__(f"missing disclosure at positions {start} through {start + length - 1}")


class Disclosure:
    """One owner per sparse view. No state indexed by the claimed history size."""

    def __init__(self, root, packets):
        if type(root[0]) is not int or not 0 < root[0] < 2**64:
            raise ValueError("invalid evidence count")
        self.root = root
        self.table = native.Prepared({"Disclosure": [root, packets]}) if native.library() else None
        if not self.table:
            self.nodes, self.expanded = {(0, root[0]): root[1]}, set()

            def retain(start, end, node, revealed):
                self.nodes[start, end] = node
                if revealed:
                    self.expanded.add((start, end))

            for shown, hidden in packets:
                _verify(root, shown, hidden, retain)

    def advance(self, root, mask, shown, hidden):
        """Accept an exact suffix under a new authenticated root or retain the entire old view."""
        cut = self.root[0]
        if (type(root[0]) is not int or not cut <= root[0] < 2**64
                or any(type(i) is not int or i < cut or not labels & mask for i, labels, _ in shown)):
            raise ValueError("unexpected record in evidence extension")
        if self.table:
            self.table.query({"AdvanceEvidence": [cut, mask, [root, shown, hidden]]})
        else:
            nodes, expanded, replaced = {}, set(), []

            def retain(start, end, node, revealed):
                span = start, end
                nodes[span] = node
                if end <= cut:
                    replaced.append(span)
                    revealed = span in self.expanded
                elif start < cut:
                    # A boundary can be split solely to check the old
                    # root. Keep its children only for actual openings.
                    mid = _split(start, end)
                    revealed = (start, mid) in expanded or (mid, end) in expanded
                    if not revealed:
                        del nodes[start, mid], nodes[mid, end]
                if revealed:
                    expanded.add(span)

            if _verify(root, shown, hidden, retain, self.root) & mask:
                raise ValueError("missing matching evidence in extension")
            if cut < root[0]:
                # Remove opaque siblings absorbed by a larger hidden span,
                # and the former right spine. Verified subtrees stay intact.
                for span in replaced:
                    self.nodes.pop(span, None)
                start = 0
                while (cut - start).bit_count() > 1:
                    self.nodes.pop((start, cut), None)
                    self.expanded.discard((start, cut))
                    start = _split(start, cut)
                self.nodes.update(nodes)
                self.expanded.update(expanded)
        self.root = root

    def bounds(self, masks):
        if self.table:
            return self.table.query({"HiddenBounds": masks})
        hidden = [(node[0], end - start) for (start, end), node in self.nodes.items()
                  if (start, end) not in self.expanded]
        return [[sum(bool(labels & mask) for labels, _ in hidden),
                 sum(n for labels, n in hidden if labels & mask)] for mask in masks]

    def revise(self, replacements, totals=()):
        """Return a hypothetical root and low-bit counts. Keep the original paths."""
        return self._revise(replacements, totals, None, False)

    def select_after(self, replacements, totals, mask, *, first=False):
        """Return root, totals, hits and the original paths for hits plus edits."""
        if type(mask) is not int or not 0 <= mask < 2**64 or type(first) is not bool:
            raise ValueError("invalid evidence query")
        return self._revise(replacements, totals, mask, first)

    def _revise(self, replacements, totals, mask, first):
        count = self.root[0]
        if len(totals) > 64 or any(type(n) is not int or not 0 <= n <= count for n in totals):
            raise ValueError("invalid evidence totals")
        previous = -1
        for position, labels, pin in replacements:
            if (type(position) is not int or not previous < position < count
                    or type(labels) is not int or not 0 <= labels < 2**64
                    or type(pin) is not str or not re.fullmatch("[0-9a-f]{64}", pin)):
                raise ValueError("invalid evidence replacement")
            previous = position
        if self.table:
            args = [self.root, replacements, totals]
            op = {"ReviseEvidence": args} if mask is None else {"SelectAfter": [args, mask, first]}
            answer = self.table.query(op)
            if type(answer[0]) is int:
                raise Withheld(*answer)
            return tuple(answer)

        # Independent portable fold. Consume replacements in position order.
        edits = iter(replacements)
        current = next(edits, None)
        retained, added = list(totals), [0] * len(totals)
        unchanged = 0
        hits, positions, hidden = [], [], []

        def visit(start, end):
            nonlocal current, unchanged
            old = self.nodes[start, end]
            edited = current is not None and current[0] < end
            if not edited:
                unchanged |= old[0]
                if mask is None:
                    return old
                if not old[0] & mask or first and hits:
                    hidden.append(old)
                    return old
            if (start, end) not in self.expanded:
                raise Withheld(start, end - start)
            if end - start == 1:
                if mask is not None:
                    positions.append(start)
                    labels = current[1] if edited else old[0]
                    if labels & mask and not (first and hits):
                        hits.append(start)
                if not edited:
                    return old
                new = _leaf(start, current[1:])
                for i in range(len(totals)):
                    retained[i] -= (old[0] >> i) & 1
                    added[i] += (new[0] >> i) & 1
                current = next(edits, None)
                return new
            mid = _split(start, end)
            left, right = visit(start, mid), visit(mid, end)
            return _join(left, right) if edited else old

        root = [count, visit(0, count)]
        for i, n in enumerate(retained):
            if not 0 <= n <= count - len(replacements) or bool(n) != bool(unchanged & (1 << i)):
                raise ValueError("evidence totals disagree with replacements")
        totals = [a + b for a, b in zip(retained, added)]
        return (root, totals) if mask is None else (root, totals, hits, positions, hidden)

    def select(self, mask, positions, *, first=False):
        if self.table:
            answer = self.table.query({"FirstEvidence": mask} if first else {"Evidence": [mask, positions]})
            if len(answer) == 2:
                raise Withheld(*answer)
            return answer
        selected, hidden = [], []

        def visit(start, end):
            node = self.nodes[start, end]
            i = bisect_left(positions, start)
            if first and selected or not mask & node[0] and (i == len(positions) or positions[i] >= end):
                hidden.append(node)
            elif (start, end) not in self.expanded:
                raise Withheld(start, end - start)
            elif end - start == 1:
                selected.append(start)
            else:
                mid = _split(start, end)
                visit(start, mid)
                visit(mid, end)

        visit(0, self.root[0])
        return [self.root, selected, hidden]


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
