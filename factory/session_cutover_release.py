"""Coordinate two synthetic Q105 release origins. No Worker binding or live promotion entry point."""
from base64 import b64decode, b64encode
from collections import Counter
from contextlib import closing
import sqlite3

from factory.services import session_other_stores, session_release as release
from factory.services.session_archive_store import digest, encode
from factory.services.session_cutover import Stop, Switches, need
from factory.services.session_release_delivery import Blocked, Delivery, Interrupted, ORIGINS, worker
from factory.session_release_fixture import alias, example


class Serving:
    """Storage generations stay fixed. A separate binding epoch fences the simulated clients."""

    def __init__(self, case, switches):
        self.case, self.switches = case, switches
        self.routes = {}
        self.checks = Counter()
        self.unknown = {release.address(alias(n), "0"*64) for n in (30, 31, 32)}
        self.delivery = Delivery("legacy", 1)
        self.select("legacy", 0)

    def select(self, name, epoch):
        # Install no network route. Drop prior served proofs even when returning to the same store.
        c, old = self.case, self.delivery
        incoming = Delivery(name, old.generation)
        incoming.origins, incoming.denied, incoming.pending = old.origins, old.denied, old.pending
        incoming.effects = old.effects
        self.delivery = incoming
        self.routes = {role: (name, epoch) for role in ("worker", "upload", "readback", "deny", "retry")}
        c.doc.update(origin=name, staging=list(set(ORIGINS)-{name}), required=list(c.grants))
        c.pin = digest(encode(c.doc))
        c.plan = c.freeze()
        c.rights.update(decision=c.pin, reviewed=c.pin, staging=set(c.doc["staging"]))
        previous = c.service
        c.service = release.Release(c.plan, c.git, c.events, c.custody, incoming, lambda: c.rights, c.render)
        c.service.notices, c.service.restricted = previous.notices, previous.restricted
        c.service.owed, c.service.complete = previous.owed, previous.complete

    def stamp(self):
        d, c = self.delivery, self.case
        return digest(encode([c.pin, d.generation, sorted(d.denied.items()), sorted(d.pending),
                              [c.rights[k] for k in ("decision", "reviewed", "scan", "tested", "passed")],
                              sorted(c.rights["staging"]),
                              sorted(c.rights["eligible"]), sorted(c.rights["closed"]),
                              sorted((k, sorted(v)) for k, v in c.rights["workspaces"].items()),
                              c.rights["holds"], self.routes]))

    def allowed(self):
        c, d = self.case, self.delivery
        need(not d.pending and not c.service.owed and c.service.complete, "pending denial")
        denied = release.affected(c.plan.members, set(d.denied) | c.rights["closed"])
        members = [m for m in c.plan.members if m.item.key not in denied]
        data = {}
        for m in members:
            c.service._permit(m.name)
            if m.name != m.body:
                c.custody.read(m.name, m.original.split("/")[-1][:64], m.original_bytes)
            body = c.custody.read(m.body, m.item.sha256, m.item.size)
            need(c.render(m) == body, "render changed")
            data[m.name] = body
        return members, data

    def copy(self, role):
        c, d = self.case, self.delivery
        need(role == d.selected or role in c.rights["staging"], "unapproved staging")
        need(len(set(self.routes.values())) == 1, "split binding")
        if role == d.selected:
            owner, epoch, pending = self.switches.state("release")
            need(pending is None and self.routes["upload"] == (role, epoch), "publication paused")
            self.switches.guard("release", owner, epoch)
        members, data = self.allowed()
        pin = self.stamp()
        for m in members:
            def permit():
                need(self.stamp() == pin, "selection moved")
                c.service._permit(m.name)
            d.transfer(role, m.item, data[m.name], permit)
        d.reconcile(role, members, data)

    def inspect(self, role, epoch, *, selected):
        """Use both actual inventories even for a denial. A warm query must honor the same key."""
        d = self.delivery
        pin = self.stamp()
        members, data = self.allowed()
        active = {m.item.key: m.item for m in members}
        denied = set(d.denied) | self.unknown | {m.original for m in members if m.item.key != m.original}
        need(not denied.intersection(active), "ambiguous route")
        d.reconcile(role, members, data)
        # Reopen the exact store for this epoch. The complete inventory must exist before readback.
        writes = len(d.effects)
        for member in members:
            d.transfer(role, member.item, data[member.name], lambda: need(self.stamp() == pin, "late denial"))
        need(writes == len(d.effects), "verification tried to stage an object")
        if selected:
            need(role == d.selected and set(self.routes.values()) == {(role, epoch)}, "split binding")
            d.verify(list(active.values()), lambda: need(self.stamp() == pin, "late denial"))
        result = session_other_stores.public(role, 7, 1, d, members, data)
        need(result["status"] == "verified" and result["selected"] == selected, "unverified public origin")
        payload = {name: {k: b64encode(o.get(o.reader, k)).decode() for k in o.objects}
                   for name, o in d.origins.items()}
        methods = (("HEAD", ""), ("GET", ""), ("GET", "?warm=1"))
        requests = [dict(key=k, method=m, query=q) for k in sorted(set(active) | denied) for m, q in methods]
        answer = worker(dict(selected=role, generation=epoch+1, origins=payload, requests=requests,
                             approved={k: v.approval() for k, v in active.items()}, denied=sorted(denied)))
        for req, reply in zip(requests, answer["responses"], strict=True):
            item = active.get(req["key"])
            if item is None:
                need(reply["status"] == 404 and not reply["body"], "denied route returned data")
            else:
                need(reply["status"] == 200 and reply["digest"] == item.sha256, "wrong served identity")
                if req["method"] == "GET":
                    item.verify(b64decode(reply["body"], validate=True))
        need(answer["hits"] >= len(active) and self.stamp() == pin, "warm cache or policy changed")
        self.checks.update(approved=len(active), denied=len(denied), hits=answer["hits"], reads=answer["reads"])
        return True

    def switch(self, operation, role, epoch, *, prior=None, drift=False):
        mode = "events" if role == "replacement" else "compat"
        pin = self.stamp()
        book = self.switches
        book.pause(operation, "release", epoch, mode, book.tip(), pin, obligations={"legacy", "events"},
                   supersedes=prior, authorize=self.stamp)

        def reconcile():
            try:
                return self.inspect(role, epoch+1, selected=False)
            except Blocked:
                raise Stop("origin mismatch") from None

        if drift:
            book.finish(operation, self.stamp, reconcile, approved=True)
            raise AssertionError("drift accepted")
        try:
            book.finish(operation, self.stamp, reconcile, approved=False)
        except Stop:
            pass
        else:
            raise AssertionError("missing simulated serving approval")
        # Lose the reply after the owner transaction, then recover the same epoch from its receipt.
        book.finish(operation, self.stamp, reconcile, approved=True)
        actual = book.finish(operation, self.stamp, reconcile, approved=True)
        book.guard("release", mode, actual)
        need(actual == epoch + 1, "double switch")
        self.select(role, actual)
        self.inspect(role, actual, selected=True)


def _owners(db, book, evidence, tip):
    """Use aggregate checks from independent fixtures to rehearse sequencing, never to issue a grant."""
    facts = {
        "capture": evidence["providers"]["sealed"] == 15 and evidence["import"]["finalLag"] == 0,
        "transfer": (evidence["import"]["sessions"]["status"] == "verified"
                     and all(evidence[edge]["receiptCount"] == 1 and not evidence[edge]["pending"]
                             for edge in ("before", "after"))),
        "readers": evidence["readers"]["members"] == 5 and evidence["retirement"]["restored"] == 4,
        "commits": all(evidence[edge]["accepted"] == 1 and not evidence[edge]["extraTracked"]
                       for edge in ("before", "after")),
    }
    def pin():
        return digest(encode(evidence))

    def lose():
        raise InterruptedError

    moves = 0
    for mode in ("events", "compat", "events"):
        for stage in (reversed(facts) if mode == "compat" else facts):
            operation = "move-" + str(moves)
            epoch = book.state(stage)[1]
            book.pause(operation, stage, epoch, mode, book.tip(), pin(), obligations={"legacy", "events"})
            def reconcile():
                return facts[stage]
            try:
                book.finish(operation, pin, reconcile, approved=True, before=lose)
            except InterruptedError:
                need(book.state(stage)[2] == operation, "pause did not survive")
            else:
                raise Stop("lost reply not exercised")
            book.finish(operation, pin, reconcile, approved=True)
            # Re-read the durable answer after losing its acknowledgement.
            replayed = Switches(db).finish(operation, pin, reconcile, approved=True)
            book.guard(stage, mode, replayed)
            need(replayed == epoch+1, "duplicated ownership change")
            moves += 1
            if stage == "commits" and book.tip() is None:
                book.accept(replayed, None, tip)
    need(book.tip() == tip, "rollback changed accepted history")
    return moves


def serve(root, evidence, tip):
    """Old approvals are supplied by a frozen release, independent of the physical listing."""
    with example("legacy") as case, closing(sqlite3.connect(root / "switches.sqlite")) as db:
        book = Switches(db, create=True)
        app = Serving(case, book)
        app.copy("legacy")
        app.inspect("legacy", 0, selected=True)
        moves = _owners(db, book, evidence, tip)
        need(app.delivery.selected == "legacy" and not app.delivery.origins["replacement"].objects,
             "private switch changed serving")
        # Hold and incomplete eligibility must stop a stage before its first write.
        for key, value in (("holds", [{"id": "fixture", "state": "waits"}]), ("eligible", set())):
            saved, case.rights[key] = case.rights[key], value
            try:
                app.copy("replacement")
            except Blocked:
                need(not app.delivery.origins["replacement"].objects, "held publication")
            else:
                raise Stop("incomplete release accepted")
            finally:
                case.rights[key] = saved
        old_keys = set(app.delivery.origins["legacy"].objects)
        app.delivery.fail.add("put")
        try:
            app.copy("replacement")
        except Interrupted:
            app.copy("replacement")
        else:
            raise AssertionError("expected uncertain staged write")
        need(not any(r[0] == "replacement" for r in app.delivery.served), "stage supplied serving proof")
        # A late unpublication applies to both stores. Purge fails once during staging.
        app.delivery.fail.add("purge")
        try:
            case.service.remove(case.member("child").original, person=True, withdrawal=False)
        except Interrupted:
            need(app.delivery.pending, "lost pending unpublication")
            app.delivery.fail.clear()
            app.delivery.cleanup()
        else:
            raise AssertionError("expected pending unpublication")
        app.switch("out", "replacement", 0)
        need(set(app.delivery.origins["replacement"].objects) < old_keys, "late denial missed")
        # New explicit non-committer approval after selection. It has its own private copy.
        case.add("later", 12, b'{"new":true}\n', "providers", [], kind="uncommitted")
        case.rights["eligible"].add("later")
        app.select("replacement", 1)
        app.copy("replacement")
        app.inspect("replacement", 1, selected=True)
        new = case.member("later").item.key
        withdrawn = case.member("neighbor").original
        app.delivery.fail.add("delete")
        try:
            case.service.remove(withdrawn, person=True, withdrawal=True)
        except Interrupted:
            need(withdrawn in app.delivery.pending and case.service.restricted, "missing restricted custody")
        else:
            raise AssertionError("expected delayed cleanup")
        legacy = app.delivery.origins["legacy"]
        need(withdrawn in legacy.objects and new not in legacy.objects, "expected drift")
        try:
            app.switch("unsafe", "legacy", 1, drift=True)
        except Stop as error:
            need(str(error) == "pending denial" and book.state("release")[2] == "unsafe", "rollback not paused")
        app.delivery.fail.clear()
        app.delivery.cleanup()
        body, keeper = case.service.backup()
        try:
            case.service.restore(b"[]", keeper)
        except Blocked:
            need(not case.service.complete, "partial restore opened")
        else:
            raise AssertionError("missing denials accepted")
        case.service.restore(body, keeper)
        app.delivery.cleanup()
        try:
            app.switch("missing", "legacy", 1, prior="unsafe", drift=True)
        except Stop as error:
            need(str(error) == "origin mismatch" and book.state("release")[2] == "missing",
                 "missing publication was not checked separately")
        app.copy("legacy")
        app.switch("repaired", "legacy", 1, prior="missing")
        app.inspect("replacement", 2, selected=False)
        need(withdrawn not in legacy.objects and new in legacy.objects and case.service.restricted,
             "incomplete rollback")
        app.routes["retry"] = ("replacement", 1)
        try:
            app.inspect("legacy", 2, selected=True)
        except Stop:
            pass
        else:
            raise AssertionError("split binding allowed")
        app.routes["retry"] = ("legacy", 2)
        app.inspect("legacy", 2, selected=True)
        need(book.tip() == tip, "serving move changed accepted history")
        return dict(privateMoves=moves, servingMoves=2, unchangedTip=True, rollbackRefusals=2,
                    rollback="refused then reconciled", worker=worker(), checks=dict(app.checks),
                    preserved=len(case.service.restricted),
                    denied=len(app.delivery.denied), pending=len(app.delivery.pending),
                    origin={k: dict(o.work, retainedBytes=sum(map(len, o.parts.values())),
                                    objects=len(o.objects)) for k, o in app.delivery.origins.items()})
