"""Compare ordered observations from a pinned experiment without exporting their contents."""
from . import digest, encode, merkle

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
