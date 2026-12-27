"""Inactive release exercise. Only disposable Git, session custody and two in-memory origins."""
from dataclasses import dataclass
import json

import held_results
from factory.services import session_events as events, session_history as history
from factory.services.session_history import digest, encode
from factory.services.session_release_delivery import KEY, ORIGINS, Interrupted, Object, check, pack


def handle(*values):
    return digest(encode(values))[:32]


def location(origin):
    check(origin in ORIGINS, "unknown destination")
    return handle("disposable-origin", origin)


def address(sid, sha):
    key = f"raw-traces/{sid}/{sha}.jsonl.gz"
    check(KEY.fullmatch(key), "invalid address")
    return key


@dataclass(frozen=True)
class Member:
    name: str
    session: str
    original: str
    original_bytes: int
    sources: tuple
    aliases: tuple
    body: str
    item: Object
    cut: str | None
    grant: str | None


@dataclass(frozen=True)
class Plan:
    base: str
    head: str
    revisions: tuple
    repo: str
    prefix: bytes
    members: tuple
    excluded: int
    jobs: tuple
    route: tuple
    staging: frozenset
    inventory: str
    workspaces: tuple
    marks: frozenset

    def receipt(self):
        # The release tag contains no raw names, private decisions or unapproved digests.
        return encode(dict(form=1, base=self.base, head=self.head, inventory=self.inventory,
                           revisions=len(self.revisions), logs=len(self.members), jobs=len(self.jobs)))


def _grant(view, cut, item, route):
    decision = view.permissions.get((cut, "public"))
    check(decision and view.status(cut, "public", "read") in ("requested", "performed", "verified"),
          "no public delivery request")
    target = view.events[decision]["data"]["target"]
    check(target["destination"] == location(route[0]) and target["environment"] == handle("disposable")
          and target["storeGeneration"] == route[1] and target["receiptFormat"] == "v1"
          and (target["digest"], target["length"]) == (item.sha256, item.size), "wrong public target")
    return decision


def freeze(git, prefix, census, pin):
    """Consume the independently pinned Q104 census and Q103 accepted pins, never latest heads."""
    check(digest(census) == pin, "decision snapshot changed")
    doc = json.loads(census)
    check(encode(doc) == census, "noncanonical selection")
    base, head = doc["base"], doc["revision"]
    check(git.refs() == (base, head) and base != head, "stale range")
    revisions = git.range(base, head)
    check(doc["revisions"] == list(revisions), "incomplete ancestry")
    route = doc["origin"], doc["generation"]
    check(route[0] in ORIGINS and type(route[1]) is int and route[1] > 0, "missing route")
    staging = frozenset(doc["staging"])
    check(staging <= set(ORIGINS) - {route[0]}, "bad staging plan")
    workspaces = tuple(doc["workspaces"])
    check(workspaces and len(set(workspaces)) == len(workspaces), "incomplete workspace census")
    history_pin = history.Pin(doc["repo"], head, doc["eventHead"], doc["seq"], doc["prefix"], pin, pin)
    view = history._replay(history_pin, prefix)
    rows, _, _ = history._census(view, doc["occurrences"])
    logs, jobs, denied = git.inventory(base, head)
    check(jobs == doc["jobs"].keys(), "job inventory mismatch")
    originals = tuple((name, *doc["jobs"][name]) for name in sorted(jobs))
    check(all(len(doc["jobs"][name]) == 2 for name in jobs), "job evidence missing")

    aliases, subjects, approvals = doc["aliases"], doc["required"], doc["approvals"]
    check(set(aliases) == {r["session"] for r in rows.values()} and len(set(aliases.values())) == len(aliases),
          "ambiguous public names")
    check(len(subjects) == len(set(subjects)) and set(subjects) == approvals.keys(), "incomplete decisions")
    # One coverage declaration per commit keeps a missing preparation from looking like legacy history.
    check(doc["coverage"].keys() == set(revisions), "missing commit obligations")
    for rev in revisions:
        pins = [p["cut"] for p in view.required(rev)["pins"]] if rev in view.bindings else []
        check(doc["coverage"][rev] == pins, "accepted pins differ")
    # Every CutRevised inherits the root observation, including revisions of revisions.
    # These aliases are symmetric. A previous boundary only affects its extensions.
    families = {}
    for row in rows.values():
        if row["cut"]:
            fact = view.cut(row["cut"])
            families.setdefault(fact["observation"], set()).add(address(aliases[row["session"]], fact["digest"]))

    members, accounted, keys = [], set(), {}
    for name, row in rows.items():
        sid, sha, cut = aliases[row["session"]], row["sha256"], row["cut"]
        linked = bool(set(row["commits"]) & set(revisions))
        named = (sid, sha) in logs
        if row["visibility"] != "public":
            check(name not in approvals and row["visibility"] in
                  ("private", "unrelated", "excluded", "absent", "withdrawn"), "unsettled obligation")
            if row["visibility"] == "withdrawn":
                check((sid, sha) in denied or (cut and view.status(cut, "public", "read") == "withdrawn"),
                      "unconfirmed withdrawal")
                denied.add((sid, sha))
                if named:
                    accounted.add((sid, sha))
            else:
                check(not named and (not linked or (row["visibility"] == "private" and
                      row["access"] == "restricted")), "missing required activity")
            continue
        check(name in approvals and row["state"] == "verified" and row["access"] == "ordinary"
              and row["kind"] != "tool-output", "ineligible occurrence")
        provider = row["origin"] == "providers" and row["kind"] == "uncommitted" and not row["commits"]
        check((cut and linked) or (not cut and (named or provider)), "not selected by the range")
        if named:
            accounted.add((sid, sha))
        grant = approvals[name]
        obj = Object(**grant["object"])
        check(obj.key == address(sid, obj.sha256), "approval alias differs")
        source = address(sid, sha)
        material = grant["body"]
        check((material == name) == (obj.sha256 == sha), "correction needs a new identity")
        check(not cut or name == cut, "custody occurrence differs")
        check(keys.setdefault(obj.key, obj) == obj, "ambiguous representation")
        family = families[view.cut(cut)["observation"]] if cut else {source}
        ancestors = set(family)
        if cut:
            prior = view.cut(cut).get("previous")
            while prior:
                fact = view.cut(prior)
                if fact["generation"] != row["generation"]:
                    break
                ancestors.update(families[fact["observation"]])
                prior = fact.get("previous")
        decision = _grant(view, cut, obj, route) if cut else None
        check(type(row["bytes"]) is int, "missing original length")
        members.append(Member(name, row["session"], source, row["bytes"], tuple(sorted(ancestors)),
                              tuple(sorted(family)), material, obj, cut, decision))
    check(accounted == logs and len(members) == len(approvals), "missing legacy name or extra decision")
    return Plan(base, head, revisions, view.repo, prefix, tuple(members), len(rows) - len(members),
                originals, route, staging, pin, workspaces, frozenset(address(*pair) for pair in denied))


def affected(members, keys):
    """Follow representations and longer cuts of that stream, never mere part sharing."""
    found = set(keys)
    while True:
        prior = len(found)
        for entry in members:
            if entry.item.key in found or found.intersection(entry.sources):
                found.update((entry.original, entry.item.key, *entry.aliases))
        if len(found) == prior:
            return found


def _record(view, name, kind, **data):
    grant = view.events[name]
    return events.event(kind, handle(name, kind), repo=view.repo, occurred=grant["occurred"],
                        actor={"kind": "unknown"}, **data)


def _receipt(view, member):
    """Record only after direct and served readback of this public target."""
    decision = member.grant
    target = view.events[decision]["data"]["target"]
    if view.verification(target):
        return []
    request = view.requests[decision]
    if view.status(member.cut, "public", "read") == "performed":
        return [_record(view, decision, "CutReceipt", request=request, attempt=view.attempts[request],
                        target=target, observed="verified")]
    attempt = _record(view, decision, "CutEffectAttempted", request=request,
                      descriptor=target["descriptor"], result="performed")
    return [attempt, _record(view, decision, "CutReceipt", request=request, attempt=attempt["id"],
                             target=target, observed="verified")]


def checkpoint(git, base, head, scanned):
    """A separate disposable develop checkpoint. No release permission, test receipt or public IO."""
    check(scanned == head and git.refs()[1] == base, "missing checkpoint checks")
    git.checkpoint(base, head)


class Release:
    """Serialized stand-in. Owner supplies independent, current restrictions at each boundary."""

    def __init__(self, plan, git, journal, custody, delivery, current, render):
        self.plan, self.git, self.events = plan, git, journal
        self.custody, self.delivery = custody, delivery
        self.current, self.render = current, render
        self.notices, self.restricted, self.owed = [], {}, set()
        self.complete = True

    def _view(self):
        p = self.plan
        rows = json.loads(p.prefix)["events"]
        check(rows == self.events[:len(rows)], "missing original prefix")
        return events.replay(p.repo, self.events)

    def _permit(self, only=None, *, drained=False):
        check(self.complete, "incomplete restore")
        p, rights = self.plan, self.current()
        check((self.delivery.selected, self.delivery.generation) == p.route, "new serving generation")
        check(rights["decision"] == p.inventory and rights["tested"] == p.head and rights["passed"] is True
              and rights["reviewed"] == p.inventory and rights["scan"] == p.head, "approval or test gap")
        check(set(p.workspaces) == rights["workspaces"].keys()
              and all(isinstance(s, (set, frozenset)) for s in
                      (rights["eligible"], rights["closed"], *rights["workspaces"].values())),
              "missing workspace evidence")
        holds = rights["holds"]
        check(isinstance(holds, list) and all(h["state"] in
              (held_results.KEPT, held_results.WAITS, held_results.CLEARED) for h in holds),
              "unknown hold")
        marks = set(p.marks).union(*rights["workspaces"].values())
        check(all(KEY.fullmatch(key) for key in marks | rights["closed"]), "invalid withdrawal")
        # A workspace can disappear before a retry. Preserve even an otherwise unknown mark.
        withdrawn = affected(p.members, marks)
        if any(self.delivery.denied.get(k) != "withdrawn" for k in withdrawn):
            self.delivery.fence(withdrawn, "withdrawn")
            self.notices.append(dict(keys=sorted(withdrawn), reason="withdrawn"))
            self._close_public_reads(withdrawn, True)
        if self.delivery.pending:
            check(not drained, "denials changed during cleanup")
            self.delivery.cleanup()
            check(not self.delivery.pending, "removal still pending")
            # Both served checks may wait. Discard the pre-cleanup rights snapshot.
            return self._permit(only, drained=True)
        blocked = affected(p.members, set(self.delivery.denied) | rights["closed"])
        view = self._view()
        for m in p.members:
            if only is not None and m.name != only:
                continue
            check(not held_results.upload_stops(holds, m.session)
                  and not held_results.upload_stops(holds, m.item.key.split("/")[1]) and m.item.key not in blocked
                  and m.name in rights["eligible"], "held or denied")
            if m.cut:
                check(_grant(view, m.cut, m.item, p.route) == m.grant, "superseded grant")

    def _materialize(self):
        self._permit()
        data = {}
        for job, sha, size in self.plan.jobs:
            self.custody.read(job, sha, size)
        for m in self.plan.members:
            obj = m.item
            if m.name != m.body:
                self.custody.read(m.name, m.original.split("/")[-1][:64], m.original_bytes)
            body = self.custody.read(m.body, obj.sha256, obj.size)
            check(self.render(m) == body, "render or marker changed")
            obj.verify(pack(body))
            data[m.name] = body
        self._permit()
        return data

    def stage(self, origin, wait=lambda: None):
        """A staged or rollback copy has separate receipts. Neither can complete promotion."""
        check(origin in self.plan.staging and origin in self.current()["staging"], "unauthorized staging store")
        data = self._materialize()
        for member in self.plan.members:
            def final():
                self._permit()
                check(origin in self.current()["staging"], "staging permission changed")
            wait()
            self.delivery.transfer(origin, member.item, data[member.name], final)
        self.delivery.reconcile(origin, self.plan.members, data)

    def promote(self, *, person, wait=lambda: None):
        p = self.plan
        check(person is True, "promotion requires a person")
        check(self.complete, "incomplete restore")
        # Reconcile the remote first. A confirmed Git success must never send the logs again.
        if self.git.published(p.base, p.head, p.receipt()):
            return "recovered"
        contents = self._materialize()
        for member in p.members:
            wait()
            self.delivery.transfer(p.route[0], member.item, contents[member.name], self._permit)
        self.delivery.reconcile(p.route[0], p.members, contents)
        self.delivery.verify([m.item for m in p.members], self._permit)
        wait()
        self.delivery.reconcile(p.route[0], p.members, self._materialize())
        view = self._view()
        additions = [event for m in p.members if m.cut for event in _receipt(view, m)]
        observed = events.replay(p.repo, [*self.events, *additions])
        for m in p.members:
            if m.cut:
                target = observed.events[m.grant]["data"]["target"]
                check(observed.verification(target), "public readback missing")
        self._permit()
        check(not self.delivery.pending, "removal still pending")
        self.events.extend(additions)
        self.git.promote(p.base, p.head, p.receipt())
        if "git" in self.delivery.fail:
            self.delivery.fail.remove("git")
            raise Interrupted("git")
        check(self.git.published(p.base, p.head, p.receipt()), "remote outcome unknown")
        return "promoted"

    def verify_read(self, name):
        """Recheck one release receipt and its served bytes after a take-down."""
        p = self.plan
        member = next((m for m in p.members if m.name == name), None)
        check(member and (*p.route, member.item) in self.delivery.served and
              self.git.published(p.base, p.head, p.receipt()), "no verified release")
        self._permit(name)
        if member.cut:
            view = self._view()
            target = view.events[member.grant]["data"]["target"]
            check(view.verification(target), "receipt no longer current")
        self.delivery.verify([member.item], lambda: self._permit(name))
        return member.item.sha256, member.item.size

    def _close_public_reads(self, keys, withdrawal):
        view = self._view()
        changes = []
        for member in self.plan.members:
            if not member.cut or member.item.key not in keys:
                continue
            prior = view.permissions[member.cut, "public"]
            if view.events[prior]["kind"] == "CutWithdrawn":
                continue
            grant = view.events[prior]["data"]
            old = grant["target"]
            step = old["permission"] + 1
            common = dict(previous=prior, authority=handle("removal", prior))
            if withdrawal:
                changes.append(_record(view, prior, "CutWithdrawn", cut=member.cut, access="public",
                                       permission=step, **common))
            elif grant["allow"]:
                target = dict(old, permission=step, descriptor=handle("unpublished", prior))
                changes.append(_record(view, prior, "CutPermission", allow=False,
                                       binding=grant["binding"], target=target, **common))
        events.replay(self.plan.repo, [*self.events, *changes])
        self.events.extend(changes)

    def remove(self, key, *, person, withdrawal):
        check(person is True and type(withdrawal) is bool and KEY.fullmatch(key), "removal requires a person")
        keys = affected(self.plan.members, {key})
        reason = "withdrawn" if withdrawal else "unpublished"
        self.delivery.fence(keys, reason)
        self.notices.append(dict(keys=sorted(keys), reason=reason))
        try:
            self._close_public_reads(keys, withdrawal)
            if withdrawal:
                self.owed.update(m.name for m in self.plan.members if m.item.key in keys)
                for m in self.plan.members:
                    if m.item.key in keys:
                        obj = m.item
                        self.restricted[m.name] = self.custody.preserve(m.body, obj.sha256, obj.size, pack, obj.encoded)
                        self.owed.discard(m.name)
        finally:
            self.delivery.cleanup()

    def backup(self):
        body = encode(self.notices)
        return body, (len(self.notices), digest(body))

    def restore(self, body, pin):
        """The expected high-water mark comes from the independent owner."""
        self.complete = False
        rows = json.loads(body)
        check(type(rows) is list and (len(rows), digest(body)) == pin and encode(rows) == body, "missing denial batch")
        check(rows[:len(self.notices)] == self.notices, "denial history moved backwards")
        for row in rows:
            keys = affected(self.plan.members, row["keys"])
            self.delivery.fence(keys, row["reason"])
            self._close_public_reads(keys, row["reason"] == "withdrawn")
        self.notices = rows
        self.complete = True
