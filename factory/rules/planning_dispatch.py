"""One exact instruction per source. Free text and the transport channel never select work."""
from __future__ import annotations

from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import EARLIER_WORK, QUICK_WORK, canonical, identity, landed, validate_packet

VERSION = "planning-dispatch/1"
STATUS = "What is the current status?"
INFORMATION = ("question", "answer", "close")


class IntakeError(Problem):
    """Do not turn a missing or retired source into a different approval route."""


def need(ok, reason="unverified intake scope"):
    if not ok:
        raise IntakeError(reason)


def claim(unit):
    """One scope, independent of personal, group or delegated issuer."""
    return key(["work", unit["queue"]]) if unit.get("queue") else key([unit["kind"], unit["evidence"]])


def section(unit, handle, *, legacy=False):
    kind = unit["kind"]
    if kind == "question":
        text = STATUS
    elif kind == "answer":
        text = "Read the recorded status. No action requested."
    elif kind == "close":
        text = "Confirm the landing and close this round. Start no new work."
    else:
        text = f"Join {unit['round']}. Work only on the verified scope below. {EARLIER_WORK if legacy else QUICK_WORK}"
        if "selection" in unit.get("spec", {}):
            text += " References are read only and outside the work scope."
        if unit.get("finalRequires"):
            text += " Fixtures only until the exact prerequisites are complete. Final check waits for " + ", ".join(unit["finalRequires"]) + "."
    return dict(members=unit["members"], text=f"{text}\nSource {identity(handle)}")


def packet(units, expires, *, legacy=False):
    sections = [section(u, handle, legacy=legacy) for handle, u in units]
    return dict(message="Verified scope", everybody="Use only the scope in your section.",
                sections=sections, seats=[name for s in sections for name in s["members"]], expires=expires)


def exact(doc, units, requests, *, frozen=False):
    """Landing conditions can delay a signed instruction. They cannot change its terms."""
    validate_packet(doc)
    need("expires" in doc and len(units) == len(requests) == len(doc["sections"]))
    expected = packet(units, doc["expires"])
    if frozen and [s["text"] for s in doc["sections"]] != [s["text"] for s in expected["sections"]]:
        # A previous edition must still match in full. No substitutions within a packet.
        expected = packet(units, doc["expires"], legacy=True)
    for current, planned, (_, unit), request in zip(doc["sections"], expected["sections"], units, requests):
        if unit.get("landings"):
            need(landed(current) == unit["landings"], "preserve the accepted landing condition")
        if landed(current):
            planned["after"] = current["after"]
        need(canonical(request) == canonical(unit.get("request", {})), "different source declaration")
    need(canonical(expected) == canonical(doc), "unbound message, attachment, audience or section")


def shortage(*, verified, missing, busy, unresolved, remaining, expired, parked=0):
    """Report the reasons together. A pending decision cannot stand in for a ready source."""
    reasons = []
    if missing:
        reasons.append("evidence unavailable")
    if expired:
        reasons.append("permission expired or inactive")
    if unresolved:
        reasons.append("delivery unresolved")
    if busy:
        reasons.append("seats unavailable")
    if remaining <= 0:
        reasons.append("limit reached")
    if not verified and not missing:
        reasons.append("need more agreed work")
    return dict(verified=verified, remaining=remaining, deferred=parked, reasons=reasons)
