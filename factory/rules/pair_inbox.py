"""Decode protected availability metadata. No native receipt, acknowledgment or instruction text."""
from dataclasses import dataclass
import re

from factory.base.refs import key
from factory.rules.pair_mailbox import Item, Source

FIELDS = {"status", "items", "held", "gap", "more", "cursor", "empty", "evidence"}
DIGEST = r"[0-9a-f]{64}"
FAILED = ("ownership-changed", "unavailable")


def check(valid):
    if not valid:
        raise ValueError("incompatible availability response")


def page(data, *, first):
    """Check the closed schema before keeping any values. Never interpret a collection as a probe."""
    check(type(data) is dict and set(data) == FIELDS)
    check(all(type(data[k]) is bool for k in ("held", "gap", "more", "empty")))
    check(re.fullmatch(DIGEST, data["evidence"]))
    check(type(data["items"]) is list and len(data["items"]) <= 64)
    check(type(data["cursor"]) is str and data["more"] == bool(data["cursor"]))
    if data["status"] in FAILED:
        check(data["gap"] and not (data["items"] or data["more"] or data["empty"]))
        return ()
    if data["more"]:
        check(re.fullmatch(r"available\.[1-9a-f][0-9a-f]{0,15}\." + DIGEST, data["cursor"]))
    check(data["status"] == ("partial" if data["gap"] or data["more"] else "complete"))
    check(data["empty"] == (first and not (data["items"] or data["held"] or data["more"] or data["gap"])))
    items = []
    for row in data["items"]:
        check(type(row) is dict and set(row) == {"identity", "kind", "state", "version"})
        check(row["kind"] == "delivery" and re.fullmatch(DIGEST, row["identity"]))
        check(row["state"] in ("unread", "read") and row["version"] == row["state"])
        items.append(Item(**row))
    return tuple(items)


@dataclass(frozen=True)
class Observation:
    status: str = "unavailable"
    items: tuple = ()
    evidence: str = ""
    held: bool = False

    def source(self, recipient):
        return Source(recipient, self.evidence, self.items, self.status)

    def public(self):
        # An unmet condition is not an actionable item. Keep observing it.
        available = None if self.status == "unavailable" else len(self.items)
        return dict(status=self.status, available=available, held=self.held,
                    awaitingAck=None if available is None else sum(i.state == "read" for i in self.items))


def combine(pages):
    """Drain a native continuation in order. An uncertain binding invalidates the whole observation."""
    items, stamps, cursors, identities = [], [], set(), set()
    gap, held, more = False, False, True
    for data in pages:
        check(more)
        batch = page(data, first=not stamps)
        if data["status"] == "ownership-changed" or (not stamps and data["status"] == "unavailable"):
            return Observation()
        # A terminal unavailable page can be an older ticket gap after a verified neighbor.
        for item in batch:
            check(item.identity not in identities)
            items.append(item)
            identities.add(item.identity)
        stamps.append(data["evidence"])
        gap |= data["gap"]
        held |= data["held"]
        more = data["more"]
        check(data["cursor"] not in cursors)
        cursors.add(data["cursor"])
    if not stamps:
        return Observation()
    return Observation("partial" if gap or more else "complete", tuple(items), key(stamps), held)
