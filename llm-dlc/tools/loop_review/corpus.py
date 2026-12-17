"""Compare ordered observations from a pinned experiment without exporting their contents."""
from . import digest, encode, merkle, native

SCHEMA = "itl-replay-comparison/v1"


def _record(basis, entry):
    return [0, digest(encode([SCHEMA, basis, entry]))]


class Tape:
    """Entries are (public checkpoint name, observation). Retain only typed commitments."""

    def __init__(self, basis, observations):
        if not _pin(basis):
            raise ValueError("invalid replay basis")
        self.basis = basis
        self.entries = [[name, digest(encode(value))] for name, value in observations]
        if any(type(key) is not str or not key for key, _ in self.entries):
            raise ValueError("expected nonempty checkpoint names")
        # Position zero commits to the experiment even if no observations arrived.
        self.index = merkle.Index([_record(basis, None)] + [_record(basis, e) for e in self.entries])
        self.root = self.index.select(0, [])[0]

    def opening(self, common):
        if not 0 <= common <= len(self.entries):
            raise ValueError("position outside replay")
        if common == len(self.entries):
            return [None, []]
        _, _, path = self.index.select(0, [common + 1])
        return [self.entries[common], path]

    def compare(self, other):
        if self.basis != other.basis:
            raise ValueError("different replay inputs")
        common = self.index.common_prefix(other.index) - 1
        receipt = dict(schema=SCHEMA, basisSha256=self.basis, common=common,
                       expected=self.root, observed=other.root,
                       before=self.opening(common), after=other.opening(common))
        verify(receipt, self.basis, self.root, other.root)
        return receipt


def verify(receipt, basis, expected, observed):
    """Require independent roots. Return True for an exact match, False for a verified difference."""
    def side(root, opening):
        if type(opening) is not list or len(opening) != 2:
            raise ValueError("invalid replay opening")
        entry, hidden = opening
        if entry is not None:
            if type(entry) is not list or len(entry) != 2:
                raise ValueError("invalid checkpoint")
            name, pin = entry
            if type(name) is not str or not name or not _pin(pin):
                raise ValueError("invalid checkpoint")
        return root, None if entry is None else _record(basis, entry), hidden

    if (type(receipt) is not dict or set(receipt) != {
            "schema", "basisSha256", "expected", "observed", "common", "before", "after"}
            or receipt["schema"] != SCHEMA or receipt["basisSha256"] != basis or not _pin(basis)
            or encode(receipt["expected"]) != encode(expected) or encode(receipt["observed"]) != encode(observed)
            or type(receipt["common"]) is not int or receipt["common"] < 0):
        raise ValueError("different replay basis or roots")
    merkle.verify_boundary(receipt["common"] + 1, side(expected, receipt["before"]), side(observed, receipt["after"]))
    return encode(expected) == encode(observed)


def _pin(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def regression(groups, *, required=(), witnesses=()):
    """Select intact groups, preserving each category's first observed event.

    Each group covers interchangeable labels in canonical byte order. A
    witness pairs a group index with an independent category in bytes.
    Return sorted group positions and the original first witness positions.
    """
    groups = [keys if isinstance(keys, (set, frozenset)) else set(keys) for keys in groups]
    required, events = list(required), list(witnesses)
    labels = set().union(*groups)
    if (any(type(label) is not bytes for label in labels)
            or any(type(category) is not bytes for _, category in events)
            or any(type(i) is not int or not 0 <= i < len(groups) for i in required)
            or any(type(i) is not int or not 0 <= i < len(groups) for i, _ in events)):
        raise ValueError("invalid regression label or group")
    if native.library():
        keys = {key: i for i, key in enumerate(sorted(labels))}
        categories = {}
        rows = [[keys[k] for k in group] for group in groups]
        seen = [(i, categories.setdefault(label, len(categories))) for i, label in events]
        result = native.query({"Regression": [rows, required, seen]})
        return result["groups"], result["witnesses"]
    return _reference(groups, required, events)


def _reference(groups, required, events):
    """Independent scalar selection for portable replay and differential checks."""
    from collections import Counter, defaultdict

    fixed, first = set(required), {}
    for pos, (i, label) in enumerate(events):
        if label not in first:
            fixed.add(i)
            first[label] = pos
    providers = defaultdict(list)
    for i, keys in enumerate(groups):
        for key in keys:
            providers[key].append(i)
    remaining, selected = set(providers), list(fixed)
    for i in fixed:
        remaining.difference_update(groups[i])
    for key in sorted(providers, key=lambda k: (len(providers[k]), k)):
        if key in remaining:
            group = min(providers[key], key=lambda i: (-len(groups[i] & remaining), i))
            selected.append(group)
            remaining.difference_update(groups[group])
    counts = Counter(label for i in selected for label in groups[i])
    kept = []
    for i in reversed(selected):
        if i not in fixed and all(counts[k] > 1 for k in groups[i]):
            counts.subtract(groups[i])
        else:
            kept.append(i)
    return sorted(kept), list(first.values())
