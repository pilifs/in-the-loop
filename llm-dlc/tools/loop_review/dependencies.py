"""Bind identities once. Keep a separate projection for each ordered output inventory."""
from collections import namedtuple
from graphlib import TopologicalSorter

from . import native


Cause = namedtuple("Cause", "source via first")
STATES = dict(A="available", B="blocked", U="unknown")


class PortableGraph:
    """Independent reference for the source-only reader and parity checks."""

    def __init__(self, rows):
        self.rows = rows
        self.order = list(TopologicalSorter(dict(enumerate(rows))).static_order())

    def propagate(self, first, second):
        marks = [0] * len(self.rows)
        for i in first:
            marks[i] = 1
        for i in second:
            marks[i] |= 2
        for i in self.order:
            for parent in self.rows[i]:
                inherited = marks[parent] & 255
                marks[i] |= inherited | (inherited << 8)
        return marks

    def impact(self, outputs, changes, missing):
        """Project both causes independently. A known change wins over missing evidence."""
        marks = self.propagate(changes, missing)
        changed = set(changes)
        blocked = {i for i, mask in enumerate(marks) if mask & 1}
        gaps = {i for i, mask in enumerate(marks) if mask & 2}
        vertices = "".join("S" if i in changed and mask & (1 << 8) else "B" if i in blocked
                           else "U" if i in gaps else "A" for i, mask in enumerate(marks))
        states = []
        tagged = indirect = incomplete = context_only = 0
        for primary, context, tag in outputs:
            needed = primary + context
            if blocked.isdisjoint(needed):
                states.append("A" if needed and gaps.isdisjoint(needed) else "U")
            else:
                states.append("B")
                tagged += tag
                indirect += changed.isdisjoint(primary)
                context_only += blocked.isdisjoint(primary) and gaps.isdisjoint(primary)
                incomplete += not gaps.isdisjoint(needed)
        counts = dict(tagged=tagged, indirect=indirect, incomplete=incomplete, context_only=context_only)
        return vertices, dict(states="".join(states), counts=counts)

    def explain(self, changes, marked):
        changes, marked = set(changes), set(marked)
        causes = {}
        for i in self.order:
            parent = next((p for p in self.rows[i] if p in causes), None)
            if parent is not None:
                source, first = causes[parent]
            elif i in changes:
                source, parent, first = i, i, None
            else:
                continue
            if first is None and i in marked:
                first = i
            causes[i] = source, first
            yield i, source, parent, first

    def required(self, roots):
        needed = set(roots)
        for i in reversed(self.order):
            if i in needed:
                needed.update(self.rows[i])
        return needed

    def consumers(self, selected, outputs):
        users = [set() for _ in self.rows]
        for n, roots in enumerate(outputs):
            for i in roots:
                users[i].add(n)
        for i in reversed(self.order):
            for parent in self.rows[i]:
                users[parent].update(users[i])
        return ((i, n) for i in selected for n in sorted(users[i]))

    def sweep(self, changes, outputs):
        # Python integers are unbounded bit vectors.
        masks = [0] * len(self.rows)
        for i, roots in enumerate(changes):
            for key in roots:
                masks[key] |= 1 << i
        for i in self.order:
            for parent in self.rows[i]:
                masks[i] |= masks[parent]
        for n, roots in enumerate(outputs):
            bits = 0
            for key in roots:
                bits |= masks[key]
            while bits:
                yield (bits & -bits).bit_length() - 1, n
                bits &= bits - 1

    def routes(self, sources, targets):
        depth = {i: 0 for i in sources}
        via = {}

        def closest(ids):
            return min((i for i in ids if i in depth), key=depth.get, default=None)

        for i in self.order:
            if i not in depth and (parent := closest(self.rows[i])) is not None:
                via[i] = parent
                depth[i] = depth[parent] + 1
        for ids in targets:
            node = closest(ids)
            route = []
            while node is not None:
                route.append(node)
                node = via.get(node)
            yield route[::-1]


def _indices(ids, keys):
    try:
        return list(map(ids.__getitem__, keys))
    except KeyError as exc:
        raise ValueError(f"unknown dependency {exc.args[0]}") from exc


class Projection:
    """Retain the exact same support for forward trials and reverse explanations."""

    def __init__(self, index, outputs, missing=()):
        # A study can own its projection. Avoid retaining the whole study
        # (and the native handle) in a reference cycle.
        self.keys, self.ids = index.keys, index.ids
        self.count = len(outputs)
        gaps = index.indices(missing)
        if isinstance(index.graph, native.Graph) and self.count <= native.PAIR_LIMIT:
            self.table = native.Projection(index.graph, outputs, [], gaps)
        else:
            self.table = None
            self.graph = index.graph
            self.outputs = [(list(a), list(b), tag) for a, b, tag in outputs]
            self.gaps = gaps

    def trial(self, changed, missing=()):
        edits, gaps = _indices(self.ids, changed), _indices(self.ids, missing)
        vertices, result = (self.table.trial(edits, gaps) if self.table else
                            self.graph.impact(self.outputs, edits, self.gaps + gaps))
        if len(vertices) != len(self.keys) or len(result["states"]) != self.count:
            raise ValueError("incomplete dependency projection")
        return vertices, result

    def consumers(self, selected):
        ids = list(dict.fromkeys(_indices(self.ids, selected)))
        users = {self.keys[i]: [] for i in ids}
        pairs = (self.table.consumers(ids) if self.table else
                 self.graph.consumers(ids, [a + b for a, b, _ in self.outputs]))
        for i, n in pairs:
            users[self.keys[i]].append(n)
        return users


class Index:
    """One immutable topology and stable traversal order per study."""

    def __init__(self, nodes, *, reference=False):
        self.keys = tuple(nodes)
        self.ids = {k: i for i, k in enumerate(self.keys)}
        rows = [self.indices(row["needs"]) for row in nodes.values()]
        self.graph = (PortableGraph if reference or not native.library() else native.Graph)(rows)
        self.order = tuple(self.keys[i] for i in self.graph.order)

    def __iter__(self):
        return iter(self.order)

    def indices(self, keys):
        return _indices(self.ids, keys)

    def impact(self, outputs, changed, missing):
        """Use primary and context indices bound to this topology for a single trial."""
        vertices, result = self.graph.impact(outputs, self.indices(changed), self.indices(missing))
        if len(vertices) != len(self.keys) or len(result["states"]) != len(outputs):
            raise ValueError("incomplete dependency projection")
        return vertices, result

    def explain(self, changes, marked=()):
        """First affected parent wins. Include the first marked key on its path."""
        keys = self.keys
        return {keys[i]: Cause(keys[source], keys[via], None if first is None else keys[first])
                for i, source, via, first in self.graph.explain(self.indices(changes), self.indices(marked))}

    def required(self, roots):
        return {self.keys[i] for i in self.graph.required(self.indices(roots))}

    def consumers(self, selected, outputs):
        ids = list(dict.fromkeys(self.indices(selected)))
        users = {self.keys[i]: [] for i in ids}
        for i, n in self.graph.consumers(ids, [self.indices(q["needs"]) for q in outputs]):
            users[self.keys[i]].append(n)
        return users

    def sweep(self, alternatives, outputs):
        """Project many alternative sets of changed inputs on one pinned topology."""
        changes = [self.indices(keys) for keys in alternatives]
        reached = [[] for _ in changes]
        for i, n in self.graph.sweep(changes, [self.indices(q["needs"]) for q in outputs]):
            reached[i].append(n)
        return reached

    def propagate(self, first, second):
        marks = self.graph.propagate(self.indices(first), self.indices(second))
        return zip(self.keys, marks, strict=True)

    def routes(self, sources, targets):
        routes = self.graph.routes(self.indices(sources), [self.indices(row["needs"]) for row in targets])
        return [[self.keys[i] for i in path] for path in routes]
