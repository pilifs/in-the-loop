"""Inactive checkpoint rehearsal. Only the disposable Q105 Git store and a private writer ledger.

The fixture owner supplies admissions, observations and decisions.
No command, worker registration, timer, transport, or path to an existing store.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import re
import uuid

from factory.base.places import scratch
from factory.base.refs import encoded, full_sha, key
from factory.landing.writer_ledger import Ledger, fact_document
from factory.services import session_release_git
from factory.services.session_release_delivery import Blocked, Interrupted, check


AGGREGATE = "remote/origin/develop"
GATES = {
    "lint": "clean", "claims": "verified", "questions": "none-open",
    "redaction": "impact-reviewed", "custody": "accounted", "guard": "permitted", "preview": "ready",
}
FINAL = ("confirmed", "already-present", "overtaken")


def schedule(policy, now, admissions, triggers):
    """A deadline, never permission. Inputs are pending ordinary admissions and authorized requests."""
    check(policy in ("immediate", "grouped"), "unknown cadence")
    if not admissions:
        return dict(pending=0, oldestSeconds=0, dueAt=None, due=False)
    times = sorted(a["at"] for a in admissions)
    deadlines = [times[0] + (900 if policy == "grouped" else 0)]
    if len(times) >= 5:
        deadlines.append(times[4])
    deadlines.extend(t["at"] for t in triggers)
    return dict(pending=len(times), oldestSeconds=now - times[0], dueAt=min(deadlines), due=now >= min(deadlines))


def request_id(pin):
    """The RequestCheckpoint identity in writer_publication.request_checkpoint."""
    return key([pin["repository"], "RequestCheckpoint", pin["before"], pin["target"]])


def _pending(s):
    return s["admissions"][len(s["covered"]):]


def _schedule(s):
    return schedule(s["policy"], s["now"], _pending(s), s["triggers"])


def _range(git, base, end):
    history = git.range(base, end)
    logs, jobs, denied = git.inventory(base, end, all_snapshots=True)
    check(not denied, "withdrawn session in range")
    return dict(base=base, revision=end, tree=git.tree(end), history=list(history),
                sessions=[list(pair) for pair in sorted(logs)], jobs=sorted(jobs))


def _selection(git, s, start, stop):
    """Rebuild the exact prefix, including side parents. Never replace it with today's tip."""
    rows = s["admissions"][start:stop]
    check(0 <= start < stop <= len(s["admissions"]), "missing admissions")
    basis = s["admissions"][start-1] if start else s["base"]
    last = rows[-1]
    local = _range(git, basis["line"], last["line"])
    projected = basis["line"] != basis["public"] or last["line"] != last["public"]
    public = _range(git, basis["public"], last["public"]) if projected else local
    check(git.contains(s["admissions"][-1]["line"], last["line"]), "line replaced")
    return dict(version=1, repository=s["repository"], destination=key(git.destination()),
                start=start, stop=stop, line=last["line"], before=public["base"], target=public["revision"],
                mapping=rows, local=local, outgoing=public)


def _inspect(git, s, pin):
    check(key(pin) == key(_selection(git, s, pin["start"], pin["stop"])), "selection changed")
    check(pin["destination"] == s["destination"], "destination changed")
    check(git.refs()[0] == s["base"]["public"], "main changed")
    check(s["restrictions"] == "clear", "restrictions unresolved")
    for hold in s["holds"].values():
        kind, subject = hold["kind"], hold["subject"]
        if kind == "revision":
            check(not any(git.contains(tip, subject) for tip in (pin["line"], pin["target"])), "held ancestor")
        elif kind == "session":
            check(all(sid != subject for side in ("local", "outgoing")
                      for sid, _ in pin[side]["sessions"]), "held session")
        else:
            raise Blocked("global no-push decision")


def _test_ranges(pin):
    yield "local", pin["local"]
    if pin["outgoing"] != pin["local"]:
        yield "outgoing", pin["outgoing"]


def _covers(run, span):
    return (type(run) is dict and run.get("from") == span["base"]
            and run.get("revision") == span["revision"] and run.get("tree") == span["tree"])


def _clean(run):
    """The same predicate admits a first result and identifies adverse results to retain."""
    return (run.get("endTree") == run["tree"] and run.get("treeVerified") is True
            and run.get("result") == "clean-pass" and run.get("firstAttempt") is True
            and run.get("complete") is True and type(run.get("executed")) is int and run["executed"] > 0
            and type(run.get("skipped")) is int and run["skipped"] == 0 and run.get("replays") == "matched")


def _adverse(pin, epoch, evidence):
    if (type(evidence) is not dict or evidence.get("subject") != key([pin, epoch])
            or type(evidence.get("quick")) is not dict):
        return False
    for name, span in _test_ranges(pin):
        run = evidence["quick"].get(name)
        if _covers(run, span) and not _clean(run):
            return True
    return False


def _checks(pin, epoch, evidence, now):
    """Consume a trusted observation of each gate. Missing, mixed and retried runs cannot pass."""
    subject = key([pin, epoch])
    check(type(evidence) is dict and set(evidence) == {"subject", "checkedAt", "quick", *GATES}
          and evidence["subject"] == subject and type(evidence["checkedAt"]) is int
          and max(a["at"] for a in pin["mapping"]) <= evidence["checkedAt"] <= now,
          "incomplete or stale checks")
    for gate, decision in GATES.items():
        item = evidence[gate]
        check(type(item) is dict and set(item) == {"subject", "gate", "decision", "complete", "receipt"}
              and item.get("subject") == subject and item.get("decision") == decision
              and item.get("gate") == gate and item.get("complete") is True
              and item.get("receipt") == key(["invented", gate, decision, subject, evidence["checkedAt"]]),
              f"missing or adverse {gate}")
    expected = dict(_test_ranges(pin))
    check(type(evidence["quick"]) is dict and set(evidence["quick"]) == set(expected), "missing test range")
    for name, span in expected.items():
        run = evidence["quick"][name]
        fields = {"inputs", "from", "revision", "tree", "endTree", "treeVerified", "result",
                  "firstAttempt", "complete", "executed", "skipped", "replays"}
        check(_covers(run, span) and set(run) == fields and _clean(run)
              and run["inputs"] == key([subject, name, "quick-changed/v1", span, evidence["checkedAt"]]),
              f"unverified {name} tests")


def _authorized(git, ledger, s, pin):
    _inspect(git, s, pin)
    check(s["enabled"] is True, "shadow only")
    permission = s["permissions"].get(key(pin))
    check(permission and permission["selection"] == key(pin)
          and permission["epoch"] == s["epoch"] and s["now"] < permission["until"],
          "missing, revoked or expired authority")
    _checks(pin, s["epoch"], permission["evidence"], s["now"])
    fact = fact_document(pin["repository"], "FixtureCheckpointGrant", AGGREGATE, key(permission), permission)
    check(ledger.lookup(event=fact["id"]) == [fact], "unverified grant history")
    return key(permission)


class _Store:
    """A private fixture transaction fences changes of authority through the develop CAS."""

    def __init__(self, folder, git, policy):
        self.path = folder / "trial.sqlite"
        self.git = git
        self.repository = uuid.uuid4().hex
        base = git.commit()
        git.seed(base)
        state = dict(version=1, repository=self.repository, destination=key(git.destination()),
                     policy=policy, base=dict(line=base, public=base), now=0, admissions=[],
                     triggers=[], requests={}, covered={}, receipts=[], enabled=False,
                     holds={}, epoch=0, epochAt=0, restrictions="unknown", permissions={}, failedFirst={}, intended=None)
        with Ledger(self.path) as ledger:
            ledger.db.execute("INSERT INTO progress VALUES ('checkpoint-trial',?)", (encoded(state),))

    @contextmanager
    def transaction(self):
        check(self.path.is_file(), "missing journal")
        with Ledger(self.path) as ledger, ledger.transaction():
            row = ledger.db.execute("SELECT value FROM progress WHERE name='checkpoint-trial'").fetchone()
            check(row, "missing controller state")
            state = json.loads(row[0])
            check(state["version"] == 1 and state["repository"] == self.repository, "wrong journal")
            yield ledger, state
            if (value := encoded(state)) != row[0]:
                ledger.db.execute("UPDATE progress SET value=? WHERE name='checkpoint-trial'", (value,))


class FixtureAuthority:
    """Separate owner of the simulated clock, writer admissions and protected decisions."""

    def __init__(self, store):
        self._store = store

    def advance(self, seconds):
        check(type(seconds) is int and seconds >= 0, "clock reversal")
        with self._store.transaction() as (_, s):
            s["now"] += seconds

    def admit(self, revision, public, receipt):
        """One ordinary local admission and its explicit public mapping. A push stop never lands or unlands anything."""
        git = self._store.git
        with self._store.transaction() as (_, s):
            previous = s["admissions"][-1] if s["admissions"] else s["base"]
            check(session_release_git.DIGEST.fullmatch(receipt) and
                  all(a["receipt"] != receipt for a in s["admissions"]), "missing or repeated admission")
            check(git.range(previous["line"], revision) and git.range(previous["public"], public),
                  "not a forward admission")
            s["admissions"].append(dict(at=s["now"], line=revision, public=public, receipt=receipt))

    def trigger(self, kind, revision):
        """Only this fixture owner can present a manual or dependency request. No grant is issued."""
        with self._store.transaction() as (_, s):
            check(kind in ("manual", "dependency") and any(a["line"] == revision for a in _pending(s)),
                  "unknown trigger")
            if not any((t["kind"], t["line"]) == (kind, revision) for t in s["triggers"]):
                s["triggers"].append(dict(kind=kind, line=revision, at=s["now"]))

    @staticmethod
    def _invalidate(s):
        s["epoch"] += 1
        s["epochAt"] = s["now"]
        s["permissions"].clear()

    def mode(self, enabled):
        check(type(enabled) is bool, "unknown fixture mode")
        with self._store.transaction() as (_, s):
            if s["enabled"] != enabled:
                self._invalidate(s)
                s["enabled"] = enabled

    def restrictions(self, state):
        check(state in ("unknown", "restricted", "clear"), "unknown disposition")
        with self._store.transaction() as (_, s):
            self._invalidate(s)
            s["restrictions"] = state

    def hold(self, kind="global", subject=None):
        with self._store.transaction() as (_, s):
            check((kind == "global" and subject is None)
                  or (kind == "revision" and full_sha(subject))
                  or (kind == "session" and isinstance(subject, str)
                      and re.fullmatch(session_release_git.SESSION, subject)), "unknown hold scope")
            self._invalidate(s)
            token = key([s["repository"], s["epoch"], kind, subject])
            s["holds"][token] = dict(kind=kind, subject=subject)
            return token

    def release(self, token):
        with self._store.transaction() as (_, s):
            check(token in s["holds"], "unknown release")
            self._invalidate(s)
            del s["holds"][token]

    def revoke(self):
        with self._store.transaction() as (_, s):
            self._invalidate(s)

    def grant(self, pin, evidence, until):
        with self._store.transaction() as (ledger, s):
            _inspect(self._store.git, s, pin)
            check(s["enabled"], "shadow only")
            check(type(until) is int and until > s["now"], "expired grant")
            selection = key(pin)
            check(selection not in s["failedFirst"], "first attempt failed for this selection")
            try:
                _checks(pin, s["epoch"], evidence, s["now"])
                previous = s["permissions"].get(selection)
                checked = evidence["checkedAt"]
                check(checked >= s["epochAt"], "checks predate the current authority")
                if previous:
                    prior = previous["evidence"]["checkedAt"]
                    check(checked >= prior and (until <= previous["until"] or checked > prior),
                          "a longer grant requires newer checks")
                    check(s["now"] < previous["until"] or checked >= previous["until"], "checks expired")
            except Blocked as exc:
                # Keep adverse results even if the caller catches the refusal or the controller restarts.
                if _adverse(pin, s["epoch"], evidence):
                    s["failedFirst"][selection] = key(evidence)
                if selection in s["permissions"]:
                    self._invalidate(s)
                refusal = exc
            else:
                approval = dict(epoch=s["epoch"], until=until, evidence=evidence, selection=selection)
                s["permissions"][selection] = approval
                ledger.fact(s["repository"], "FixtureCheckpointGrant", AGGREGATE, key(approval), approval)
                return
        raise refusal


class Controller:
    """Synchronous calls only. The caller chooses when to inspect, queue, deliver or recover."""

    def __init__(self, store):
        self._store = store

    def select(self):
        with self._store.transaction() as (_, s):
            if not _schedule(s)["due"]:
                return None
            git = self._store.git
            pin = _selection(git, s, len(s["covered"]), len(s["admissions"]))
            check(git.refs()[1] == pin["before"], "reconcile remote before selecting")
            s["intended"] = pin
            return pin

    def enqueue(self, pin):
        with self._store.transaction() as (ledger, s):
            git = self._store.git
            start, stop = pin["start"], pin["stop"]
            check(start == len(s["covered"]), "stale admission boundary")
            lines = {a["line"] for a in pin["mapping"]}
            prompts = [t for t in s["triggers"] if t["line"] in lines]
            check(schedule(s["policy"], s["now"], s["admissions"][start:stop], prompts)["due"],
                  "not due")
            if not s["enabled"]:
                _inspect(git, s, pin)
                return dict(state="intended", shadow=True, selection=key(pin))
            grant = _authorized(git, ledger, s, pin)
            identity = request_id(pin)
            prior = s["requests"].get(identity)
            check(not prior or prior["pin"] == pin, "checkpoint identity already pinned")
            if prior and prior["state"] in FINAL:
                return prior
            if not prior or prior["state"] != "uncertain":
                check(git.refs()[1] == pin["before"], "remote changed during checks")

            # Same logical command, payload and pending delivery as the writer. Rich pins
            # are private companions and never extend the writer's command vocabulary.
            repo = pin["repository"]
            ledger.issue(repo, identity, "RequestCheckpoint", AGGREGATE,
                         dict(before=pin["before"], target=pin["target"]), ["checkpoint"], select=False)
            ledger.fact(repo, "FixtureCheckpointSelected", AGGREGATE, key([identity, grant]),
                        dict(request=identity, pin=pin, grant=grant))
            request = s["requests"].setdefault(identity, dict(id=identity, pin=pin, attempts=0))
            request["grant"] = grant
            if request.get("state") != "uncertain":
                request.update(state="queued", reason=None)
            return request

    def _current(self, ledger, s, identity):
        r = s["requests"][identity]
        pin = r["pin"]
        cmd = ledger.command(identity)
        check(cmd and request_id(pin) == identity and cmd["kind"] == "RequestCheckpoint"
              and cmd["aggregate"] == AGGREGATE and cmd["payload"] == dict(before=pin["before"], target=pin["target"]),
              "wrong writer request")
        if r["state"] in FINAL:
            check(cmd["state"] == "completed" and cmd["answer"] == r["answer"], "wrong writer answer")
        else:
            check(cmd["state"] == "recorded" and _authorized(self._store.git, ledger, s, pin) == r["grant"],
                  "renew the queued checks")
            choice = fact_document(pin["repository"], "FixtureCheckpointSelected", AGGREGATE,
                                   key([identity, r["grant"]]), dict(request=identity, pin=pin, grant=r["grant"]))
            check(ledger.lookup(event=choice["id"]) == [choice], "missing writer selection")
        return r

    @staticmethod
    def _finish(ledger, r, state, answer):
        ledger.answer(r["id"], "completed", answer)
        ledger.cover_command(r["id"], "checkpoint", answer)
        r.update(state=state, answer=answer)
        return r

    def _readback(self, ledger, s, r):
        """No transport. Only the exact marked transition can advance local coverage."""
        git, pin = self._store.git, r["pin"]
        before, head = pin["before"], pin["target"]
        seen = git.refs()[1]
        check(seen, "unavailable develop")
        r["observed"] = seen
        marked = "intent" in r and git.witnessed(head, key(r["intent"]))
        if seen != head or not marked:
            check(not marked and "receipt" not in r, "inconsistent readback")
            if seen == head or git.contains(seen, head):
                state = "already-present" if seen == head else "overtaken"
                answer = dict(state="subsumed" if seen != head else state,
                              selected=head, observed=seen, individualTransition="unconfirmed")
                return self._finish(ledger, r, state, answer)
            r.update(state="failed", reason="unchanged" if seen == before else "remote-moved")
            return r

        check(pin["start"] == len(s["covered"]), "coverage moved")
        receipt = dict(schema="fixture-checkpoint/v1", remote=pin["destination"], bookmark="develop",
                       before=before, after=head, tree=git.tree(seen), observed=seen,
                       selection=key(pin), intent=key(r["intent"]), checked=r["intent"]["grant"])
        check(receipt["tree"] == pin["outgoing"]["tree"], "tree changed")
        check(r.setdefault("receipt", receipt) == receipt, "conflicting transition receipt")
        return r

    def recover(self, identity):
        """Reconcile first. A negative readback requires a separate retry."""
        with self._store.transaction() as (ledger, s):
            r = self._current(ledger, s, identity)
            if r["state"] in FINAL or r["state"] == "queued":
                return r
            self._readback(ledger, s, r)
            if r["state"] != "uncertain":
                return r
            receipt, pin = r["receipt"], r["pin"]
            fact = ledger.fact(pin["repository"], "DevelopCheckpointPublished", AGGREGATE, identity,
                               dict(before=receipt["before"], after=receipt["after"], receiptSha256=key(receipt)))
            covered = {a["line"]: dict(request=identity, public=a["public"], observed=receipt["after"])
                       for a in pin["mapping"]}
            s["covered"].update(covered)
            delays = [s["now"] - t["at"] for t in s["triggers"]
                      if t["line"] in covered and t["kind"] == "dependency"]
            s["triggers"] = [t for t in s["triggers"] if t["line"] not in covered]
            s["receipts"].append(dict(request=identity, at=s["now"], dependencySeconds=delays,
                                      oldestSeconds=s["now"] - pin["mapping"][0]["at"]))
            return self._finish(ledger, r, "confirmed", fact)

    def deliver(self, identity, *, interrupt=None):
        """Persist intent before touching the ref. Serialize the last check with the local effect."""
        with self._store.transaction() as (ledger, s):
            r = self._current(ledger, s, identity)
            if r["state"] in FINAL:
                return r
            queued = r["state"] == "queued"
            if queued:
                r["attempts"] += 1
                r["intent"] = dict(request=identity, selection=key(r["pin"]), grant=r["grant"], tryNumber=r["attempts"])
                r["state"] = "uncertain"
                marker = key(r["intent"])
        if not queued:
            return self.recover(identity)
        if interrupt == "before-send":
            raise Interrupted()
        with self._store.transaction() as (ledger, s):
            r = self._current(ledger, s, identity)
            check(r["state"] == "uncertain" and key(r["intent"]) == marker
                  and r["grant"] == r["intent"]["grant"], "stale delivery")
            git, pin = self._store.git, r["pin"]
            if git.refs()[1] == pin["before"]:
                check(pin["start"] == len(s["covered"]), "stale coverage")
                git.checkpoint(pin["before"], pin["target"], marker=marker)
                if interrupt == "before-receipt":
                    raise Interrupted()
            self._readback(ledger, s, r)
        if interrupt == "after-receipt":
            raise Interrupted()
        return self.recover(identity)

    def handback(self):
        with self._store.transaction() as (ledger, s):
            approvals = {f["cause"]: f for f in ledger.lookup() if f["kind"] == "FixtureCheckpointGrant"}
            return dict(**_schedule(s), policy=s["policy"], shadow=not s["enabled"], epoch=s["epoch"], now=s["now"],
                        intended=s["intended"], failedFirst=s["failedFirst"], approvalHistory=approvals,
                        restrictions=s["restrictions"], holds=list(s["holds"].values()),
                        checkpoints=len(s["receipts"]), receipts=s["receipts"], covered=s["covered"],
                        waiting=[a["line"] for a in _pending(s)],
                        dependencySeconds=[s["now"] - t["at"] for t in s["triggers"] if t["kind"] == "dependency"],
                        requests=s["requests"])


@contextmanager
def rehearsal(policy="immediate"):
    """No live input. A new disposable bare destination and ledger for every exercise."""
    schedule(policy, 0, [], [])
    with scratch("checkpoint-trial-") as name, session_release_git.rehearsal() as git:
        store = _Store(Path(name), git, policy)
        yield git, FixtureAuthority(store), lambda: Controller(store)
