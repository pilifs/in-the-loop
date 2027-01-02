"""Offline checks of the two Q99 originals inventories and two Q105 trial origins.

The operator pins each generation and supplies independent expected occurrences.
Only the optional caller-owned outcomes map retains occurrence names.
"""
from collections import Counter
from copy import copy
from hashlib import sha256

from factory.landing import session_inventory as inventory, session_parity, session_stores
from factory.services.session_release import Member, affected
from factory.services.session_release_delivery import Blocked, Delivery, KEY, ORIGINS

ACCESS = {"archive": "ordinary", "private": "restricted"}
INVALID = (OSError, IndexError, *session_parity.INVALID)


def _positive(value):
    return inventory.natural(value) and value > 0


def _report(role, boundary, generation):
    return dict(role=role, boundary=boundary if _positive(boundary) else None,
                generation=generation if _positive(generation) else None,
                logical=dict(expected=0, verified=0), physical=dict(objects=0, bytes=0, parts=0, receipts=0),
                gaps=Counter(), differences=Counter())


def _finish(report, outcomes, states):
    report["status"] = "incomplete" if report["gaps"] else "differs" if report["differences"] else "verified"
    if outcomes is not None:
        outcomes.clear()
        outcomes.update(states)
    return report


def _scope(plan, listing, unrelated, report, issue):
    """Verify the complete page sequence *before* subtracting independently pinned job objects."""
    if not isinstance(unrelated, dict):
        report["gaps"]["missing-scope"] += 1
        return None
    if not unrelated:
        return listing
    objects = session_stores._listing(listing, report["boundary"], Counter(), issue)
    if objects is None:
        return None
    required = {part["key"] for item in plan["items"] for part in item["parts"]}
    for key, pin in unrelated.items():
        if (key in required or key not in objects or pin.keys() != {"bytes", "sha256"}
                or not session_stores._matches(objects[key], pin)):
            report["gaps"]["unresolved-scope"] += 1
            return None
    report["excluded"] = len(unrelated)
    pages = [dict(page, objects=[row for row in page["objects"] if row["key"] not in unrelated])
             for page in listing["pages"]]
    return dict(listing, pages=pages, reconciled=dict(listing["reconciled"], objects=len(objects) - len(unrelated)))


def original(role, boundary, generation, bundle, allowed, unrelated, *, observed_generation=None, outcomes=None):
    """Check one Q99 bundle area. An explicit empty unrelated map declares a session-only inventory."""
    inventory.require(role in ACCESS)
    report = _report(role, boundary, generation)
    report["excluded"] = 0
    states = {}

    def issue(reason):
        target = report["gaps"] if reason.startswith(("unverified", "incomplete")) else report["differences"]
        target[reason] += 1

    try:
        if not isinstance(allowed, dict) or not allowed:
            issue("unverified-population")
            return _finish(report, outcomes, states)
        states = dict.fromkeys(allowed, "incomplete")
        report["logical"]["expected"] = len(states)
        if not _positive(observed_generation) or observed_generation != report["generation"]:
            issue("unverified-generation")
        elif not isinstance(bundle, session_parity.Bundle) or bundle.cutoff != report["boundary"]:
            issue("unverified-boundary")
        elif any(row["access"] != ACCESS[role] or row["occurrence"] != name or row["state"] != "verified"
                 for name, row in allowed.items()):
            issue("unverified-scope")
        else:
            plan = bundle.load("plan-" + role)
            listing = _scope(plan, bundle.load(role), unrelated, report, issue)
            if listing is not None:
                def read(file):
                    return bundle.read(role, file)

                verified = set()
                counts = session_stores.check_occurrences(role, boundary, allowed, plan, listing, read, issue, verified)
                report["physical"] = {name: counts[name] for name in report["physical"]}
                report["logical"]["verified"] = counts["verified"]
                for name in states:
                    if name in verified:
                        states[name] = "verified"
                    elif not report["gaps"]:
                        states[name] = "differs"
    except INVALID:
        issue("unverified-input")
    return _finish(report, outcomes, states)


def _intact(observer, origin, members, data):
    """After a whole-origin failure, check each approved address in its actual physical scope."""
    matched = set()
    for member in members:
        key = member.item.key
        if key not in origin.objects or key not in origin.receipts:
            continue
        single = copy(origin)
        single.objects = {key: origin.objects[key]}
        single.parts = {k: origin.parts[k] for k in single.objects[key] if k in origin.parts}
        single.receipts = {key: origin.receipts[key]}
        observer.origins = {origin.name: single}
        try:
            observer.reconcile(origin.name, (member,), data)
        except Blocked:
            continue
        matched.add(member.name)
    return matched


def public(role, boundary, generation, delivery, members, data, *, outcomes=None):
    """Use Q105's exact frozen members and rendered bodies, never infer eligibility from the origin."""
    inventory.require(role in ORIGINS)
    report = _report(role, boundary, generation)
    report.update(selected=False, served=0, staged=0)
    states = {}
    try:
        if not isinstance(members, (list, tuple)) or not members:
            report["gaps"]["missing-population"] += 1
            return _finish(report, outcomes, states)
        states = {m.name: "incomplete" for m in members}
        report["logical"]["expected"] = len(members)
        if not report["boundary"] or type(delivery) is not Delivery or delivery.selected not in ORIGINS:
            report["gaps"]["unverified-boundary"] += 1
        elif not _positive(delivery.generation) or delivery.generation != report["generation"]:
            report["gaps"]["unverified-generation"] += 1
        elif len(states) != len(members):
            report["differences"]["duplicate-occurrence"] += 1
        else:
            report["selected"] = delivery.selected == role
            for member in members:
                item, body = member.item, data[member.name]
                inventory.require(type(member) is Member and inventory.label(member.name) and KEY.fullmatch(item.key)
                                  and item.key.endswith("/" + item.sha256 + ".jsonl.gz")
                                  and (member.cut is None or member.cut == member.name and inventory.label(member.grant))
                                  and type(body) is bytes and len(body) == item.size and sha256(body).hexdigest() == item.sha256)
            blocked = affected(members, delivery.denied)
            if delivery.pending:
                report["gaps"]["pending-removal"] += 1
            # Delivery's direct reads count bytes. Give the observer its own counters.
            observer = copy(delivery)
            origin = copy(delivery.origins[role])
            inventory.require(origin.name == role)
            origin.work = Counter()
            observer.origins = {role: origin}
            report["physical"] = dict(objects=len(origin.objects), parts=len(origin.parts),
                                      bytes=sum(map(len, origin.parts.values())), receipts=len(origin.receipts))
            if set(origin.receipts) != set(origin.objects):
                report["gaps"]["unverified-receipt"] += 1
            try:
                observer.reconcile(role, members, data)
                matched = set(states)
            except Blocked:
                report["differences"]["origin-mismatch"] += 1
                matched = _intact(observer, origin, members, data)
            for member in members:
                target = role, generation, member.item
                if member.item.key in blocked:
                    report["differences"]["denied-object"] += 1
                    states[member.name] = "differs"
                elif member.name not in matched:
                    states[member.name] = "differs"
                elif target not in delivery.direct:
                    report["gaps"]["unverified-direct"] += 1
                elif report["selected"] and target not in delivery.served:
                    report["gaps"]["unverified-service"] += 1
                else:
                    states[member.name] = "verified"
                    report["logical"]["verified"] += 1
                    report["served" if report["selected"] else "staged"] += 1
    except Blocked:
        report["differences"]["origin-mismatch"] += 1
    except INVALID:
        report["gaps"]["unverified-input"] += 1
    return _finish(report, outcomes, states)
