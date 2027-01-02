"""CAM-05. Manager of a disposable CAM-03 branch. No dispatcher, writer client or canonical ref updates."""
from __future__ import annotations

from contextlib import contextmanager
import threading

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import encoded, full_sha, key
from factory.rules import campaign_branches as branches, campaign_integration as rules
from factory.rules.campaigns import DISPATCHER, digest, owner, require
from factory.rules.pair_dispatch import decode
from factory.services import campaign_trials as trials, campaigns, pair_moves, pairs
from factory.services.campaign_queue import CampaignQueue, OBSERVER
from factory.services.campaign_workspaces import Branches
from factory.services.dispatch_campaign import execution
from factory.services.dispatch_files import Vault

WRITER = itl.service("campaign-return-fixture")
KIND = "CampaignIntegration"


def _last(history, action, **fields):
    return next((e for e in reversed(history) if e["action"] == action
                 and all(e.get(k) == v for k, v in fields.items())), None)


class Integration:
    """Open over the same journal after a lost response. Read evidence by ID before retrying."""
    def __init__(self, journal, campaign):
        self.branch, self.queue = Branches(journal), CampaignQueue(journal)
        require(journal.real, "use the disposable campaign workshop")
        self.work, self.name = journal, pairing.word(campaign)
        self.pointer = campaigns.PREFIX + campaign + "/integration"
        self.vault = Vault(journal.root.parent / "integration-evidence")
        self._deciding = None  # the thread that holds the lock through this object

    @contextmanager
    def deciding(self):
        """A pause, a hold and an abandonment take the same lock. None of them can come between this check and its effect."""
        if self._deciding == threading.get_ident():
            yield
            return
        with campaigns.decision_lock(self.work, self.name):
            self._deciding = threading.get_ident()
            try:
                yield
            finally:
                self._deciding = None

    def history(self):
        rows, last = [], None
        for row in self.work.events(item=self.pointer):
            event = row["event"]
            data, actor = event["data"], event["actor"]
            inputs = sorted([data["membership"], data["branch"]] + ([last] if last else []))
            require(event["kind"] == KIND and event["version"] == 1 and event["inputs"] == inputs
                    and data["campaign"] == self.name and event["id"] == key([KIND, actor, data, inputs]),
                    "forked integration history")
            doc = decode(self.vault.read(data["document"]))
            last = event["id"]
            rows.append(dict(doc, **data, id=last, actor=actor))
        require(self.work.value(self.pointer) == (last, len(rows)), "integration history changed")
        return rows

    def _read(self, actor=None, *, active=False, evidence=False):
        view = self.branch.inspect(self.name)
        require(view["branch"]["pinned"], "reconcile the last branch decision first")
        phase = view["previousState"] if evidence and view["state"] == "paused" else view["state"]
        require(view["protected"] and not view["holds"] and (phase == "active" or
                not active and phase == "consolidating"), "campaign inactive or held")
        if actor is not None:
            require(owner(actor) == view["manager"], "only the current manager integrates")
        if not evidence:
            execution(self.work, view)
        history = self.history()
        require(history and history[0]["action"] == "start", "integration is not commissioned")
        self.branch._place(view["branch"])
        return view, history

    def _pending(self, view, decision, before):
        """Revalidate a recorded transaction before a delayed pin. Do not make a second decision."""
        history = self.history()
        accepted = _last(history, "advance")
        require(accepted and accepted["before"] == before and accepted["after"] == decision["head"]
                and decision["evidence"] == key(accepted["accepted"]) and accepted["actor"] == decision["actor"]
                and accepted["members"] == view["members"], "pending acceptance changed")
        trial = _last(history, "trial", id=accepted["trial"])
        require(trial and trial["result"] == "passed" and trial["checks"] == accepted["checks"]
                and trial["candidate"] == decision["head"], "missing tested inputs")
        # Only the dispatcher can reach this case. The campaign has
        # ended. Restore the recorded pin for custody and seat cleanup,
        # even if fresh checks would no longer permit work on this head.
        if view["state"] == "abandoned":
            return
        members = dict(trial["members"])
        if local := accepted["local"]:
            members[local["task"]] = local
        # A pause or hold may have intervened between the journal and Git.
        # Recheck the exact recorded result instead of retrying the merge.
        boundary = next(i for i, row in enumerate(view["history"]) if row["id"] == decision["membership"])
        if (view["control"] != accepted["control"] or any(e["action"] in ("pause", "hold")
                for e in view["history"][boundary+1:])):
            self._validate_members(history, members)
            place = self.branch._place(self.branch._fold(self.name)[0])
            names = {key(["check", n]) for n in trial["checks"]["named"]}
            require(trials.checks(self.work, place, decision["head"], names) == trial["checks"],
                    "pending move needs the same passing checks")
        execution(self.work, view, members=members)

    def _record(self, view, history, actor, action, doc, *, changes=(), accept=None):
        doc = dict(doc, control=view["control"])
        data = dict(campaign=self.name, membership=view["head"], branch=view["branch"]["decision"],
                    action=action, document=self.vault.save(encoded(doc).encode()))
        inputs = sorted([data["membership"], data["branch"]] + ([history[-1]["id"]] if history else []))
        identity = key([KIND, actor, data, inputs])
        updates = [itl.record(identity, KIND, 1, self.pointer, data, actor=actor, inputs=inputs),
                   itl.put(self.pointer, identity, len(history)), *changes]
        if accept:
            revision, receipt, correction = accept
            self.branch._accept(actor, self.name, data["branch"], revision, receipt,
                                cut=view["snapshot"], changes=updates, correction=correction)
        else:
            with self.deciding():
                self.work.apply(*updates, expect=view["snapshot"], id=identity)
        return identity

    def start(self, actor, independent):
        """Commission the private path before the first assignment. Disable the corresponding stand-ins."""
        view, history = self.branch.inspect(self.name), self.history()
        rules.reviewer(view, owner(independent), independent)
        require(actor == DISPATCHER and not history and view["eligible"] and view["branch"]["pinned"]
                and view["branch"]["heads"] == [view["base"]], "expected a new protected workshop")
        q = self.queue.inspect(self.name)
        require(q["required"] and not q["included"] and q["branch"] == view["base"] and not q["line"]
                and not any(t["attempts"] for t in q["tasks"].values()), "start before contributions")
        checks = trials.checks(self.work, self.branch._place(view["branch"]), view["base"], set())
        require(checks["result"] == "passed", "need a passing starting head")
        return self._record(view, history, actor, "start", dict(reviewer=owner(independent), checks=checks))

    def _reports(self, view, t):
        ticket = t["held"]["work"]
        rounds = campaigns.rounds(self.work, campaign=self.name)
        reports = {}
        for member in view["members"]:
            if member["team"] != ticket["team"]:
                continue
            seat = member["seat"]
            who = view["rounds"].get(seat)
            require(who in rounds and not self.work.value("pairs/moving/" + seat)[0], "no settled open round")
            assigned = rounds[who]
            latest = next(self.work.events(kind="PairHandoff", member=who, newest=True, limit=1), None)
            require(latest, "missing handoff")
            event = latest["event"]
            row = event["data"]
            require(owner(event["actor"]) == member["owner"] and event["inputs"] == [who]
                    and row.get("report") and pairs.Notes(pairing.common_dir(self.work.root)).read(row, "report"),
                    "missing report or different owner")
            reports[member["role"]] = dict(member=who, report=event["id"], owner=member["owner"],
                state=row["state"], phase=row["phase"], revision=row.get("revision"), base=row.get("base"),
                seq=latest["seq"], team=assigned["team"], round=assigned["round"], generation=assigned["generation"])
        return rules.contribution(view, t, reports)

    def _task(self, view, item):
        q = self.queue.inspect(self.name)
        t = next((t for t in q["tasks"].values() if t["held"] and t["held"]["work"]["item"] == item), None)
        require(t and q["branch"] == view["branch"]["head"] and not q["finished"], "assignment or head changed")
        return t, self._reports(view, t)

    def review(self, actor, item, revision, positive):
        """A reviewed status alone has no positive meaning. Bind the explicit answer to BOTH latest reports."""
        view, history = self._read(active=True, evidence=True)
        task, report = self._task(view, item)
        require(owner(actor) == report["reports"]["reviewer"]["owner"] and type(positive) is bool
                and full_sha(revision) == report["revision"], "wrong reviewer, contribution or verdict")
        return self._record(view, history, actor, "review", dict(report, item=item, positive=positive))

    def _review(self, view, history, ref):
        review = _last(history, "review", id=ref)
        require(review and review["control"] == view["control"] and review == _last(history, "review", item=review["item"])
                and review["positive"] is True, "need the current positive verdict")
        task, current = self._task(view, review["item"])
        require(all(review[k] == v for k, v in current.items()), "reviewed inputs changed")
        return task, current

    def _validate_members(self, history, members, *, freeze=False):
        """The original approved report stays authoritative for the exact commit it covered."""
        exceptions = []
        for local in members.values():
            review = _last(history, "review", id=local["review"])
            require(review and review["positive"] and review["revision"] == local["revision"]
                    and review == _last(history, "review", item=review["item"]), "superseded child verdict")
            for report in review["reports"].values():
                events = [r["event"] for r in self.work.events(kind="PairHandoff", member=report["member"], newest=True)]
                final = [e for e in events if e["data"]["state"] == report["state"]]
                original = next((e for e in final if e["id"] == report["report"]), None)
                require(original and owner(original["actor"]) == owner(final[0]["actor"]) == report["owner"]
                        and pairs.Notes(pairing.common_dir(self.work.root)).read(original["data"], "report"),
                        "child report changed or unavailable")
                if any(final[0]["data"].get(k) != report[k] for k in ("revision", "base", "phase")):
                    require(not freeze or events[0]["data"]["state"] == "closed",
                            "reconcile the different open report before returning")
                    exceptions.append(dict(task=local["task"], member=report["member"], report=final[0]["id"],
                                           revision=final[0]["data"]["revision"], reason="outside-acceptance"))
        return sorted(exceptions, key=lambda x: x["report"])

    def _members(self, history, q):
        members, checks = {}, {}
        for name, task in q["tasks"].items():
            if task["accepted"]:
                found = _last(history, "advance", receipt=task["accepted"])
                require(found and key(found["local"]) == task["accepted"] and found["local"]["task"] == name,
                        "missing private acceptance")
                members[name] = found["local"]
                checks.update(task["criteria"])
        return members, checks

    def _freeze(self, view, history):
        frozen = _last(history, "freeze")
        require(frozen and frozen["control"] == view["control"] and frozen["membership"] == view["head"]
                and frozen["branch"] == view["branch"]["decision"],
                "need a current freeze")
        return frozen

    def _line(self):
        return pair_moves.line(self.work.root)

    def refresh_line(self, actor):
        """Only actual canonical ancestors satisfy the queue's canonical prerequisites."""
        view, history = self._read(actor, active=True)
        require(not view.get("correction"), "finish the bounded correction first")
        q, line = self.queue.inspect(self.name), self._line()
        names = {rev for t in q["tasks"].values() for rev in t["canonical"]}
        landed = sorted(r for r in names if self.branch._in(r, line))
        fields = dict(tip=line, landed=landed)
        changes = self.queue._integration(self.name, view["snapshot"], [(OBSERVER, "line", key(fields), fields)])
        require(self._line() == line, "line moved during inspection")
        return self._record(view, history, actor, "line", fields, changes=changes)

    def trial(self, actor, previous, *, review=None):
        """Test a child on the prior passing head, or take in the exact current canonical tip."""
        view, history = self._read(actor, active=review is not None)
        b = view["branch"]
        require(previous == b["decision"], "stale branch decision")
        head, line = b["head"], self._line()
        q = self.queue.inspect(self.name)
        members, criteria = self._members(history, q)
        self._validate_members(history, members)
        op, freeze, child = "line", None, None
        if review:
            child, report = self._review(view, history, review)
            source = report["revision"]
            work = report["work"]
            pair_moves.verify_scope(self.work.root, work["base"], source)
            require(not self.branch._in(source, head), "contribution already on the branch")
            op = "repair" if view.get("correction") else "child"
            if op == "repair":
                require(self.branch._in(view["correction"]["mainline"], line) and work["base"] == head
                        and view["correction"]["generation"] == view["generation"],
                        "changed repair inputs")
            else:
                shared = pair_moves.jj(self.work.root, "log", "-r", f"heads(::{source} & ::{line})",
                                       "--no-graph", "-T", "commit_id")
                require(shared and self.branch._in(shared, b["mainline"]),
                        "a contribution cannot incorporate a newer line")
        else:
            require(not view.get("correction") and self.branch._in(b["mainline"], line)
                    and line != b["mainline"], "need a newer mainline")
            if view["state"] == "consolidating":
                freeze = self._freeze(view, history)["id"]
            source = line
        with trials.lock(self.branch, view):
            place = self.branch._place(b)
            if op == "repair":
                result = trials.repair(self.work, place, head, line, source, criteria, child)
            else:
                result = trials.trial(self.work, place, head, source, members, criteria, child)
            doc = dict(result, before=head, line=line, source=source, operation=op, review=review,
                       members=members, freeze=freeze, queue=q["head"])
            # A trial is evidence, never an accepted branch head. Keep the
            # committed inputs and trial even if the workspace moves again.
            for revision in {source, result.get("candidate", source)}:
                pin = "trials/" + revision
                self.branch._move(self.name, pin, revision, self.branch._ref(self.name, pin))
            changes = []
            if review and result["result"] != "passed":
                # The attempt keeps its reservation. A later handoff needs another review.
                changes = self.queue._integration(self.name, view["snapshot"], [
                    (actor, "correction", key(doc), dict(task=work["task"], item=work["item"]))])
            return self._record(view, history, actor, "trial", doc, changes=changes)

    def verdict(self, actor, subject, positive):
        """Independent review of one tested mainline merge or one frozen return."""
        view, history = self._read(evidence=True)
        rules.reviewer(view, history[0]["reviewer"], actor)
        entry = next((e for e in history if e["id"] == subject), None)
        membership = view["history"][-1]["previous"] if view["state"] == "paused" else view["head"]
        require(type(positive) is bool and entry and entry["membership"] == membership
                and entry["control"] == view["control"] and entry.get("operation") != "child"
                and entry["branch"] == view["branch"]["decision"] and entry["action"] in ("trial", "freeze")
                and entry.get("checks", {}).get("result") == "passed", "need exact tested inputs")
        require(self._line() == entry.get("base", entry.get("line")), "line changed")
        return self._record(view, history, actor, "verdict", dict(subject=subject, positive=positive))

    def _positive(self, view, history, subject):
        found = _last(history, "verdict", subject=subject)
        require(found and found["positive"] and found["membership"] == view["head"], "need positive review")
        rules.reviewer(view, history[0]["reviewer"], found["actor"])
        return found["id"]

    def advance(self, actor, trial):
        """One receipt, queue settlement and branch decision. A lost reply can only finish the original pin."""
        history = self.history()
        done = _last(history, "advance", trial=trial)
        if done:
            require(owner(actor) == self.branch.campaigns.inspect(self.name)["manager"], "not the current manager")
            self.branch.reconcile(actor, self.name)
            return done["id"]
        view, history = self._read(actor)
        b = view["branch"]
        t = _last(history, "trial", id=trial)
        require(t and t["result"] == "passed" and t["membership"] == view["head"] and t["branch"] == b["decision"]
                and t["control"] == view["control"]
                and t == _last(history, "trial", review=t["review"], branch=t["branch"])
                and t["before"] == b["head"] and t["line"] == self._line(), "stale or unsuccessful trial")
        with trials.lock(self.branch, view):
            changes, local, entries = [], None, []
            q = self.queue.inspect(self.name)
            require(t["queue"] == q["head"], "queue changed, test again")
            self._validate_members(history, t["members"])
            source, candidate = t["source"], t["candidate"]
            checks = key(t["checks"])
            included = list(q["included"])
            if t["review"]:
                task, report = self._review(view, history, t["review"])
                work = report["work"]
                require(report["revision"] == source, "different candidate")
                local = dict({k: v for k, v in work.items() if k != "item"}, kind="local-acceptance",
                             revision=source, review=t["review"], checks=checks)
                branches.bound(local, view, b, self.branch._bases(view))
                entries.append((OBSERVER, "review", trial, dict(task=work["task"], item=work["item"],
                    revision=source, review=t["review"], checks=checks, criteria=report["criteria"])))
                included.append(key(local))
            receipt = local
            if t["operation"] != "child":
                verdict = self._positive(view, history, trial)
                if t["freeze"]:
                    self._settled(history, t["freeze"])
                receipt = dict({k: view[k] for k in branches.SCOPE}, kind="mainline-acceptance", membership=view["head"],
                               expectedHead=b["head"], mainline=t["line"], revision=candidate, checks=checks, review=verdict)
            if view["eligible"]:
                entries.append((OBSERVER, "branch", trial, dict(tip=candidate, included=included)))
                if local:
                    entries.append((actor, "accept", trial, dict(task=work["task"], item=work["item"])))
                changes = self.queue._integration(self.name, view["snapshot"], entries)
            doc = dict(trial=trial, before=b["head"], after=candidate, accepted=receipt, members=view["members"],
                       local=local, receipt=key(local) if local else None, checks=t["checks"])
            require(self._line() == t["line"], "mainline moved during acceptance")
            accepted = dict(t["members"])
            if local:
                accepted[local["task"]] = local
            execution(self.work, view, members=accepted)
            correction = local if t["operation"] == "repair" else None
            return self._record(view, history, actor, "advance", doc, changes=changes,
                                accept=(candidate, receipt, correction))

    def freeze(self, actor):
        view, history = self._read(actor)
        b = view["branch"]
        # The line may have moved after queue.finish, before this first
        # freeze. Still record the old inputs so the return can be settled.
        require(view["state"] == "consolidating" and not view["outstanding"], "need a settled queue")
        q = self.queue.inspect(self.name)
        require(q["finished"] and not q["missing"] and not q["assemblies"] and not q["summary"]["open"]
                and not q["summary"]["decisions"], "missing work at consolidation")
        members, criteria = self._members(history, q)
        exceptions = self._validate_members(history, members, freeze=True)
        prior = _last(history, "freeze")
        if prior:
            reply = _last(history, "writer", subject=prior["id"])  # Once settled, the same inputs need a new freeze and a new verdict.
            if (not (reply and reply["result"] in rules.SETTLED) and prior["membership"] == view["head"] and prior["branch"] == b["decision"]
                    and prior["control"] == view["control"] and prior["exceptions"] == exceptions):
                return prior["id"]
            self._settled(history, prior["id"])
        require(members and all(self.branch._in(r["revision"], b["head"]) for r in members.values()),
                "missing private contributions")
        checks = trials.checks(self.work, self.branch._place(b), b["head"], set(criteria.values()) | set(q["required"].values()))
        require(checks["result"] == "passed", "combined checks did not pass")
        execution(self.work, view, members=members)
        return self._record(view, history, actor, "freeze", dict(base=b["mainline"], candidate=b["head"],
                            checks=checks, members=members, required=q["required"], queue=q["head"], exceptions=exceptions))

    def ready(self, frozen, *, sent=False):
        """Read-only. The canonical writer must independently verify the same inputs at admission.
        SENT asks about the attempt that is on its way, and only the writer's side does that."""
        view, history = self._read()
        f = self._freeze(view, history)
        reply = _last(history, "writer", subject=frozen)
        require(f["id"] == frozen and view["state"] == "consolidating" and self._line() == f["base"]
                and (reply["result"] == "unknown" if sent and reply else not sent and not reply), "return stale or already attempted")
        self._positive(view, history, frozen)
        require(self._validate_members(history, f["members"], freeze=True) == f["exceptions"],
                "coverage changed since review")
        require(self.work.ask({"status": {}})["head"] == view["snapshot"], "evidence changed")
        return rules.combined(view, f, _last(history, "verdict", subject=frozen))

    def writer(self, actor, frozen, result, evidence):
        """A synthetic canonical disposition only. This records no landing."""
        require(actor == WRITER, "need an independent writer observation")
        view, history = self._read(evidence=True)
        latest = _last(history, "freeze")
        phase = view["previousState"] if view["state"] == "paused" else view["state"]
        require(latest and latest["id"] == frozen and phase == "consolidating", "different return")
        old = _last(history, "writer", subject=frozen)
        if old and old["result"] == result and old["evidence"] == evidence:
            return old["id"]
        rules.answer(old and old["result"], result)
        return self._record(view, history, actor, "writer", dict(subject=frozen, result=result, evidence=digest(evidence)))

    def _settled(self, history, frozen):
        reply = _last(history, "writer", subject=frozen)
        require(reply and reply["actor"] == WRITER and reply["result"] in rules.SETTLED,
                "need proof of refusal or non-submission")
        return reply

    def reopen(self, actor, trial):
        """No caller-supplied task, team, checks, failure, disposition or new base."""
        require(actor == DISPATCHER, "only the dispatcher may reopen")
        previous = _last(self.history(), "reopen", trial=trial)
        if previous:
            return previous["id"]
        view, history = self._read()
        f = self._freeze(view, history)
        t = _last(history, "trial", id=trial)
        require(t and t["control"] == view["control"] and t["membership"] == view["head"]
                and t["branch"] == view["branch"]["decision"]
                and t == _last(history, "trial", freeze=f["id"]), "stale trial")
        reply = self._settled(history, f["id"])
        fields = rules.ticket(actor, view, f, reply["result"], t, self._line())
        doc = dict(fields, writer=reply["id"], freeze=f["id"])
        changes = self.queue._integration(self.name, view["snapshot"],
                                          [(actor, "reopen", key(doc), dict(fields, tip=f["candidate"]))])
        return self._record(view, history, actor, "reopen", doc, changes=changes)
