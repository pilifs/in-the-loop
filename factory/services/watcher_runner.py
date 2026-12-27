"""Manual by default. Only the disposable watcher_runner_lab can supply a target and a grant."""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from time import monotonic

from factory.base.refs import JOURNAL, LINE, key, WriterError
from factory.landing import watcher_exceptions as cases, writer_maintenance as locks, writer_workspace as workspace
from factory.older.sync_commands.writer import check_owners
from factory.rules import watcher_gates as rules
from factory.services import watcher_gate_git as graph, watcher_gate_paths as paths, watcher_gates as gates
from factory.services import watcher_runner_checks as checks, watcher_runner_evidence as evidence
from factory.services.watcher_runner_checks import require
from factory.services.watcher_runner_lab import _Trial

MAX_GROUP = 3
FINAL = {"accepted", "satisfied", "indirect", "refused", "deferred", "manual"}


@contextmanager
def _owner(folder):
    try:
        with locks.exclusive(folder/"runner.lock", wait=False):
            yield
    except BlockingIOError:
        raise WriterError("runner.busy") from None


def _member(item):
    return dict(id=item["id"], member=cases.member(item), after=item["after"], state="queued")


def _outcome(writer, revision, submission):
    """A verified receipt or ancestry, never a guess from the current tip's tree."""
    receipt = writer.receipt(submission)
    line = writer.ref(LINE)
    if receipt:
        require(receipt["state"] in ("accepted", "satisfied") and receipt["submission"] == submission
                and receipt["repository"] == writer.baseline()["repository"]
                and writer.saved_attempt(receipt["attempt"])["candidate"] == receipt["candidate"]
                and writer.ancestor(revision, receipt["candidate"])
                and writer.ancestor(revision, receipt["after"]) and writer.ancestor(receipt["after"], line),
                "receipt.inconsistent")
        return dict(state=receipt["state"], receipt=receipt["descriptor"], line=receipt["after"],
                    acceptedAttempt=receipt["attempt"], acceptedCandidate=receipt["candidate"])
    if writer.ancestor(revision, line):
        return dict(state="indirect", line=line)


class Runner:
    """One bounded drain. Reopen the local record before each call, including after loss of a reply."""

    def __init__(self, trial):
        require(type(trial) is _Trial and trial.isolated(), "fixture.required")
        self.lab, self.writer = trial, trial.writer
        self.file = trial.top/"drain.json"

    def _save(self):
        locks.write(self.file, dict(body=self.state, digest=key(self.state)))

    def _load(self):
        doc = locks.read(self.file)
        require(doc and key(doc["body"]) == doc["digest"] and doc["body"]["repository"] == self.lab.repository,
                "record.inconsistent")
        return doc["body"]

    def _issue(self, row, kind, reason):
        pin = row["member"]
        subject = (key("land-candidate/"+pin["revision"]) if kind == "unknown-effect"
                   else key([kind, pin["revision"], pin["scope"]]))
        prior = self.lab.book.get(cases.identity(pin, kind, subject))
        issue = self.lab.book.report(pin, kind, subject, previous=prior and prior["token"])
        row.update(issue=issue["id"], reason=reason)

    def _disjoint(self, row, *, before_request=True):
        """A different name is insufficient. Require known ancestry and no overlapping writes."""
        pin = row["member"]
        revision = pin["revision"]
        resolved = self.lab.verified_repair(revision, before_request=before_request)
        outstanding = [issue for issue in self.lab.book.outstanding() if issue["id"] != resolved]
        if not outstanding:
            return True
        parents = {}
        for line in self.writer.call("rev-list", "--parents", revision).decode().splitlines():
            commit, *prior = line.split()
            parents[commit] = prior
        if revision in cases.deferred(outstanding, self.lab.repository, parents):
            return False

        current = self.writer.ref(LINE)

        def paths_of(member):
            paths = {path for path, _ in checks.changed(self.writer, current, member["revision"])}
            require(paths, "unknown.scope")
            return paths

        try:
            changed = paths_of(pin)
            return all(i["kind"] != "unknown-effect" and changed.isdisjoint(paths_of(i["member"]))
                       for i in outstanding)
        except (WriterError, rules.Refusal):
            # A bounded comparison cannot settle an open exception for already included work.
            return False

    def _retire(self, row, reason):
        if row.get("request") and not row.get("answered") and not self.writer.record.answer_to(row["attempt"]):
            self.writer.pending(row["request"], "blocked", why="checks", reason=reason)
        p = row.get("proposal")
        if p and p["candidate"] != p["revision"]:
            workspace.abandon_candidate(self.writer.root, p["candidate"], failed=True)

    def _refuse(self, row, reason, kind="check", *, stop=False):
        self._retire(row, reason)
        self._issue(row, kind, reason)
        row["state"] = "refused"
        self.state["stopped"] |= stop
        self._save()

    def _recover(self, row):
        w = self.writer
        w.settle_before_retry()
        p = row["member"]
        submission = "land-candidate/" + p["revision"]
        found = _outcome(w, p["revision"], submission)
        if found:
            if found.get("acceptedAttempt") == row.get("attempt") and "attempt" in row:
                doc = w.receipt(submission)
                require(doc["candidate"] == row["proposal"]["candidate"]
                        and doc["evidence"]["watcherTrial"] == row["seal"], "receipt.mismatch")
            elif row.get("request") and not w.record.answer_to(row["attempt"]):
                # A manual admission won while this separate attempt was waiting.
                if found["state"] == "indirect":
                    w.pending(row["request"], "stale", expected=row["proposal"]["expectedLine"], observed=w.ref(LINE))
                else:
                    require(w.accepted(row["request"]), "receipt.missing")
            row.update(found)
            self.lab.reconcile()
            self._save()
            return True
        return False

    def _prepare(self, row, line, control):
        w, pin = self.writer, row["member"]
        rev = pin["revision"]
        pin["expectedLine"] = line
        checks.scope(w, line, rev)
        check_owners(w, line, rev)
        w.guard_candidate(rev, preparing=True, base=line)
        candidate = (rev if w.ancestor(line, rev) else workspace.merge_candidate(w.root, line, rev, ["Merge " + rev]))
        tree = w.call("show", "-s", "--format=%T", candidate).decode().strip()
        mode = w.mode()
        p = dict(rules.identity(pin), version=1, writerRepository=w.baseline()["repository"], candidate=candidate,
                 tree=tree, grant=key(control["grant"]), policy=self.lab.policy, generation=mode["generation"],
                 control=mode["ref"], submission="land-candidate/"+rev)
        p["attempt"] = key(["watcher-fixture/v1", p, row["id"]])
        objects = graph.inspect(w.call, p)
        added, touched = graph.coverage(p, objects)
        graph.helpers(objects)
        owners = self.lab.owners
        require(all(owners.get(c) == dict(kind="ordinary", assignment=pin["assignment"],
                    scope=pin["scope"], predecessors=[]) for c in added if c != candidate or candidate == rev),
                "owners.reserved")
        require(all(not paths.reason(path, modes, checks.RUNNER) and checks.DOCUMENT.fullmatch(path)
                    for path, modes in touched.items()), "paths.excluded")
        row.update(state="checking", proposal=p, attempt=p["attempt"], objects=key(objects), mode=mode)
        self._save()  # An interruption from this point cannot be treated as an untried candidate.
        data = checks.snapshot(w, p, objects)
        inputs = key(data)
        require(inputs not in self.state["first"], "quick.already-tried")
        row["guards"] = checks.guards(w.root, p, objects)
        first = self.state["first"][inputs] = dict(member=row["id"], status="interrupted")
        self._save()
        row["quick"] = checks.quick(data)
        first.update(status=row["quick"]["status"], receipt=key(row["quick"]))
        self._save()
        require(row["quick"]["status"] == "passed", "quick.failed")
        row["state"] = "verified"
        self._save()

    def _freeze(self, row):
        w, p = self.writer, row["proposal"]
        rev, line, candidate = p["revision"], p["expectedLine"], p["candidate"]
        require(w.ref(LINE) == line and row["mode"] == w.mode(), "writer.moved")
        require(key(self.lab.controls().get("grant")) == p["grant"], "grant.moved")
        selection = dict(incoming=rev, mode=row["mode"])
        check_owners(w, line, candidate)
        self.lab.verified_repair(rev, before_request=True)
        request = w.request(p["submission"], line, candidate, attempt=row["attempt"], selection=selection,
                            producer=p["assignment"], policy=self.lab.evaluator.policy(candidate),
                            integration=workspace._integration(rev, [], candidate))
        row.update(request=request, state="frozen")
        self._save()
        self.lab.fault("frozen", row["id"])

    def _integrity(self, row):
        request = self.writer.saved_attempt(row["attempt"])
        require(row["request"] == request, "request.changed")
        integrity = self.lab.evaluator.evaluate(request, False)
        row.update(integrity=integrity, bindings=evidence.binding(integrity))
        require(row["bindings"] and not integrity["legacyLinks"], "custody.incomplete")
        self._save()

    def _admit(self, row):
        w, trial, p = self.writer, self.lab, row["proposal"]
        require(row.get("bindings") and row.get("quick", {}).get("status") == "passed"
                and row["quick"]["firstAttempt"] is True and row["quick"]["failed"] == [], "verification.incomplete")
        source = evidence.Observation(trial, p, row)
        with trial.guard():
            source.fenced = True
            plan = gates.examine(p, source)
            source.fenced = False
        if plan.report["disposition"] != "eligible":
            return self._gate_failure(row, plan.report)
        seal = key([p, row["request"], row["quick"], row["guards"], row["integrity"], plan.report["evidence"]])
        row.update(state="deciding", plan=plan.report, seal=seal)
        self._save()
        trial.fault("planned", row["id"])

        def evaluate(request, satisfied):
            require(not satisfied and request == row["request"], "attempt.moved")
            checked = trial.evaluator.evaluate(request, satisfied)
            require(evidence.verified(checked) == evidence.verified(row["integrity"]), "custody.changed")
            return dict(checked, watcherTrial=seal)

        def checked(request):
            require(trial.isolated() and self._disjoint(row, before_request=False), "scope.changed")
            evidence.selected(trial, request)
            objects = graph.inspect(w.call, p)
            inputs = key(checks.snapshot(w, p, objects))
            saved = self._load()
            require(key(objects) == row["objects"] and inputs == row["quick"]["inputs"]
                    and saved["rows"][row["id"]]["seal"] == seal
                    and saved["first"][inputs] == dict(member=row["id"], status="passed", receipt=key(row["quick"])),
                    "candidate.changed")
            return plan.fence(request)

        def final(request):
            try:
                return checked(request)
            except (Exception, SystemExit):
                # A failure here precedes the Git transaction. The writer can end it as a
                # known refusal. Never pass exception text from private inputs to the receipt.
                row["fenceFailure"] = "fence.unavailable"
                return "Watcher runner could not verify the final inputs"

        # All fixture controls, Pairs reports and their owner are frozen through Git's transaction,
        # including after the writer's last callback returns. Nothing here grants a live fence.
        with trial.guard():
            source.fenced = True
            receipt = w.admit(p["attempt"], evaluate, fence=final)
            source.fenced = False
        trial.fault("reply", row["id"])
        row["answered"] = True
        row["final"] = plan.last
        if self._recover(row):
            return
        if plan.last and plan.last["disposition"] != "eligible":
            return self._gate_failure(row, plan.last)
        self._refuse(row, row.get("fenceFailure", "writer."+receipt["state"]), stop=True)

    def _gate_failure(self, row, report):
        reason = report["reason"]
        kind = "hold" if reason == "holds.active" else "review" if reason.startswith("verdict.") else "check"
        self._refuse(row, reason, kind, stop=report["violationScope"] != "revision")

    def _one(self, row):
        if self._recover(row):
            return
        if row["state"] == "checking":
            return self._refuse(row, "quick.interrupted", stop=True)
        if row["state"] == "queued":
            if not self._disjoint(row):
                row.update(state="deferred", reason="shared-scope")
                return
            self._prepare(row, self.writer.ref(LINE), self.lab.controls())
        self.lab.fault("verified", row["id"])
        if row["state"] == "verified":
            with self.lab.guard():
                self._freeze(row)
        if row["state"] == "frozen" and not row.get("bindings"):
            self._integrity(row)
        self._admit(row)

    def _drain(self, ids):
        for name in ids:
            row = self.state["rows"][name]
            if row["state"] in FINAL:
                continue
            if self.state["stopped"]:
                break
            c = self.lab.controls()
            if (c["mode"] != "execute" or c["stopped"] or c["frozen"] or not c["complete"] or c["reliable"] is not True
                    or not c.get("grant") or not c["grant"]["since"] <= self.lab.clock < c["grant"]["until"]
                    or c["grant"]["members"].get(row["member"]["handoff"]) != self.lab.subject(row["member"]["handoff"])):
                self.state["stopped"] = True
                self._save()
                break
            if self.lab.clock < c["idleSince"] + c["idleFor"]:
                row["waitingUntil"] = c["idleSince"] + c["idleFor"]
                self._save()
                break
            row.pop("waitingUntil", None)
            if any(self.state["rows"].get(i, {}).get("state") not in ("accepted", "satisfied", "indirect")
                   for i in row["after"]):
                row.update(state="deferred", reason="dependency")
                self._save()
                continue
            start = monotonic()
            try:
                self._one(row)
            except workspace.SourceConflict:
                self._refuse(row, "source.conflict", "authored")
            except (Exception, SystemExit) as exc:
                independent = str(exc) in ("quick.failed", "owners.reserved", "paths.outside-pilot", "paths.excluded")
                if row["state"] == "deciding":
                    # A transport exception cannot say which side of the ref transaction failed.
                    row["state"] = "uncertain"
                    self.state["stopped"] = True
                    self._save()
                    if not self._recover(row):
                        self._issue(row, "unknown-effect", "receipt.unknown")
                else:
                    known = {"writer.moved", "grant.moved", "guards.unknown", "quick.already-tried",
                             "custody.incomplete", "custody.unavailable"}
                    reason = str(exc) if independent or str(exc) in known else "verification.incomplete"
                    kind = "trace" if reason.startswith("custody.") else "check"
                    self._refuse(row, reason, kind, stop=not independent)
            row["elapsedMs"] = round((monotonic()-start)*1000)
            self._save()

    def handback(self):
        """Remove the grant first. Recover what Git proves, preserving every outstanding question."""
        require(self.lab.isolated(), "fixture.required")
        self.lab.update(mode="off")
        with _owner(self.lab.top):
            self.state = self._load()
            self.state["stopped"] = True
            for row in self.state["rows"].values():
                if row["state"] in FINAL or self._recover(row):
                    continue
                if row["state"] in ("uncertain", "deciding"):
                    if not self.writer.record.answer_to(row["attempt"]):
                        row["state"] = "uncertain"
                        self._issue(row, "unknown-effect", "receipt.unknown")
                    else:
                        self._retire(row, "writer.ended")
                        row.update(state="refused", reason="writer.ended")
                    continue
                self._retire(row, "returned to manual owner")
                row.update(state="manual", reason="handback")
            self._save()
            return deepcopy(self.state)

    def checkpoints(self):
        """Only locally admitted tips with verified individual receipts, in writer order. No transport."""
        require(self.lab.isolated(), "fixture.required")
        with _owner(self.lab.top), self.lab.guard():
            state = self._load()
            pins = []
            for group in state["groups"]:
                for name in group["open"]:
                    row = state["rows"][name]
                    if row["state"] != "accepted" or row.get("attempt") != row["acceptedAttempt"]:
                        continue
                    p = row["proposal"]
                    receipt = self.writer.receipt(p["submission"])
                    require(receipt and receipt["descriptor"] == row["receipt"]
                            and receipt["before"] == p["expectedLine"]
                            and receipt["after"] == p["candidate"] == row["line"]
                            and receipt["attempt"] == p["attempt"] and receipt["tree"] == p["tree"]
                            and receipt["evidence"]["watcherTrial"] == row["seal"]
                            and self.writer.ancestor(row["line"], self.writer.ref(LINE)), "receipt.changed")
                    pin = dict(version=1, repository=p["writerRepository"], before=p["expectedLine"],
                               revision=p["revision"], line=row["line"], tree=p["tree"], attempt=p["attempt"],
                               receipt=row["receipt"], checked=row["seal"], authorized=False)
                    if pin not in pins:
                        pins.append(pin)
            # A producer may have merged the old line as its second parent. Only the
            # descriptor chain always has the previous admission as its first parent.
            chain = self.writer.call("rev-list", "--reverse", "--first-parent", self.writer.ref(JOURNAL))
            order = {oid: i for i,oid in enumerate(chain.decode().split())}
            require(all(pin["receipt"] in order for pin in pins), "receipt.unreachable")
            return sorted(pins, key=lambda pin: order[pin["receipt"]])

    def run(self):
        require(self.lab.isolated(), "fixture.required")
        with _owner(self.lab.top):
            mode = self.lab.controls()["mode"]
            if mode == "off":
                return dict(mode="off")
            if mode == "shadow":
                return self.lab.collect()
            require(mode == "execute", "runner.off")
            self.state = self._load()
            left = list(dict.fromkeys(i for g in self.state["groups"] for i in g["open"]
                                     if self.state["rows"][i]["state"] not in FINAL))
            for name in left:
                if self.state["rows"][name]["state"] in ("uncertain", "deciding"):
                    self._recover(self.state["rows"][name])
            if not left and not self.state["stopped"]:
                view = self.lab.collect()
                require(not view["unchecked"] and all(s == "ok" for s in view["sources"].values()), "collector.unknown")
                items = {item["id"]:item for item in view["items"]}

                def available(name):
                    prior = self.state["rows"].get(name)
                    if not prior:
                        return True
                    return (prior["state"] == "deferred" and not items[name]["after"]
                            and not prior.get("attempt") and self._disjoint(prior))

                group = next((g for g in view["proposals"] if g["state"] == "due"
                              and any(available(i) for i in g["open"])), None)
                if group:
                    require(not group["blockers"] and 0 < len(group["open"]) <= MAX_GROUP, "group.unknown")
                    for name in group["open"]:
                        if available(name):
                            self.state["rows"][name] = _member(items[name])
                            left.append(name)
                    if left:
                        self.state["groups"].append(dict(group, open=left))
                        self._save()
            self._drain(left)
            return deepcopy(self.state)
