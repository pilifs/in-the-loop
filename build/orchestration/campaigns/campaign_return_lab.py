"""Q242. Reproduce just the incompatible clean merge in the disposable Q113 workshop.

Run from the repository under lib/tools/experiment.py. Output is synthetic JSON on stdout.
This module is never imported by the dispatcher or pilot.
"""
from __future__ import annotations

from copy import deepcopy
import json
import subprocess

from engine.python import itl_work as itl
from factory.base.problem import Problem
from factory.base.refs import key
from factory.campaign_rehearsal import objective
from factory.rules.campaigns import DISPATCHER, owner, require
from factory.services import campaign_fixture as fixture, campaign_rehearsal_runs as runs
from factory.services.campaign_rehearsal_lab import Camp, Record, files, place
from factory.services.dispatch_campaign import permission_slot


def refused(expected, call, *args, **kwargs):
    try:
        call(*args, **kwargs)
    except Problem as exc:
        require(expected in str(exc), "unexpected refusal · " + str(exc))
        return str(exc)
    raise AssertionError("expected a refusal")


def observe():
    """Nothing after the failure edits either contribution or resumes the real workshop."""
    teams = ("Birch", "Cedar")
    with place(teams) as trial:
        record = Record(trial)
        c = Camp(record, "harbour", "Q900", teams, ("kilometres", "time"))
        a, b = c.start("Birch", "birch-1"), c.start("Cedar", "cedar-1")
        runs.merge(c, a)
        good = c.seen
        review = c.hand(b, objective.CAMPAIGN[b])
        attempt, result = c.try_out(review)
        failed = c.entry(attempt)
        require(result == "failed" and good == c.branch.head(c.name), "expected the combined failure")
        for task in (a, b):
            require(c.entry(c.reviewed[task])["positive"] is True, "individual review changed")
        # The queue's automatic correction marker is evidence of the failure only.
        task = c.queue.inspect(c.name)["tasks"][c.tasks[b]]
        require(task["state"] == "in-review" and task["held"]["work"] == c.held[b]
                and task["held"]["corrections"], "original assignment no longer held")
        original = c.desk.signed(c.grant)
        before = c.work.ask({"status": {}})["head"]
        runs.corrects(c, b, review)
        why = dict(revision=record.rows[-1]["data"]["why"],
                   advance=refused("unsuccessful trial", c.integration.advance, c.manager, attempt),
                   reopen=refused("current freeze", c.integration.reopen, DISPATCHER, attempt),
                   manager=refused("only the dispatcher", c.integration.reopen, c.manager, attempt))
        require(c.work.ask({"status": {}})["head"] == before, "a refused operation wrote to Work")
        require(not any(row["action"] in ("freeze", "writer") for row in c.integration.history()),
                "earlier return requires independent settlement")
        c.decide("pause")
        rows = deepcopy(record.catch_up())
        why["paused"] = refused("paused", c.desk.draft, c.manager, c.grant, "revision",
                                item=c.held[b]["item"], review=review)
        require(c.branch.head(c.name) == good == c.seen, "failed candidate moved the head")
        # This is the fork for the isolated comparison. The actual workshop remains paused.
        snapshot = dict(rows=rows, grant=c.grant, terms=original, refusal=why, trial=attempt, good=good,
                        base=c.work.base, tree=key(files(c.work.root, failed["candidate"])),
                        second=review, first=c.reviewed[a], time=trial.now)
        c.revoke()
        revoked = refused("revoked", c.desk.draft, c.manager, c.grant, "revision",
                          item=c.held[b]["item"], review=review)
        require(c.work.value(permission_slot(c.name)) == (None, original["sequence"] + 1)
                and c.branch.campaigns.inspect(c.name)["state"] == "paused"
                and c.branch.head(c.name) == good, "revocation must retain pause and head")
        return snapshot, dict(stop=record.catch_up()[len(rows):], refusal=revoked)


# This declaration exists only in a separate, temporary proposal journal.
DECLARATION = """schema = "itl-events/v1"

[ReturnExampleStep]
version = 1
role = "input"
says = "One simulated Q242 step, never a campaign instruction"
facts = { scope = "digest", step = "name", evidence = "digest" }

[ReturnExampleInbox]
version = 1
role = "decision"
says = "A simulated request for one trial owner"
facts = { scope = "digest", owner = "digest", request = "event" }
"""


def proposal(source):
    """A second repository and journal. No campaign participant or production command consumes these kinds."""
    from factory.services import campaign_return_example as model
    window = model.observation(source)
    lab = fixture.Journal()
    try:
        (lab.root / ".itl/events/return-example.toml").write_text(DECLARATION)
        subprocess.run(["itl", "work", "kinds", "update", "--by", "service:return-example"],
                       cwd=lab.root, env=lab.env, check=True, capture_output=True, timeout=5)

        def journal(actor):
            return itl.Work(lab.root, by=actor, run=lab._run, timeout=5)

        def inspect():
            records = list(lab.events())
            require(all(r["recorded"]["by"] == r["event"]["actor"] for r in records), "wrong recording owner")
            return [dict(seq=r["seq"], by=r["recorded"]["by"], event=r["event"],
                         outcome={k: r["command"][k] for k in ("state", "answer") if k in r.get("command", {})})
                    for r in records]

        def append(name, actor, live):
            work = journal(actor)
            cut = work.ask({"status": {}})["head"]
            rows = inspect()
            past = model.verify(source, window, rows)
            existing = next((step for step in past if step["data"]["step"] == name), None)
            if existing:
                require(existing["actor"] == actor, "wrong retry owner")
                return existing["id"]
            effect = model.event(source, window, live, past, name, actor)
            ref = effect["id"]
            operations = [itl.record(ref, "ReturnExampleStep", 1, "example/" + ref, effect["data"],
                                     actor=actor, inputs=effect["inputs"])]
            if name == "request":
                for recipient in (window.owner, window.reviewer):
                    delivery, data = model.delivery(window, ref, recipient)
                    operations.append(itl.issue(delivery, "ReturnExampleInbox", 1, "example/" + delivery,
                                                data, actor=actor, inputs=[ref], expect=0))
            elif name.endswith("-read"):
                request = next(row for row in past if row["data"]["step"] == "request")
                delivery, data = model.delivery(window, request["id"], owner(actor))
                selected = work.show(delivery)
                require(selected["event"]["data"] == data and selected["command"]["state"] == "recorded",
                        "missing the owner's original request")
                operations.append(itl.answer(delivery, "completed", ref, states=["recorded"]))
            work.apply(*operations, expect=cut, id=ref)
            return ref

        # A real campaign could not use these acts. The specific answer, resumption
        # and independent reviews are explicit scenario inputs by invented actors.
        from dataclasses import replace
        for name, actor in model.STEPS:
            if name == "answer":
                require(model.check(source, inspect()) == "uncovered · answer", "silence was counted")
            if name == "reopen":
                refused("wrong actor", append, name, model.MANAGER, window)
            if name == "worker-read":
                refused("wrong actor", append, name, fixture.agent("Birch-W"), window)
            if name == "edit":
                refused("blocks progress", append, name, actor, replace(window, revoked=True))
                refused("blocks progress", append, name, actor, replace(window, paused=True))
            if name in ("request", "worker-read", "accept-example"):
                append(name, actor, window)  # Forget the returned ID and reconstruct from the next Work read.
            append(name, actor, window)
        records = inspect()
        require(model.check(source, records) == "proposal complete", "incomplete proposal")
        return records
    finally:
        lab._temp.cleanup()


def main():
    import experiment
    experiment.require()
    if not __debug__:
        raise SystemExit("Run the isolated exercise with assertions enabled")
    from factory.services import campaign_return_example as model
    source, revocation = observe()
    example = proposal(source)
    result = dict(format="q242-example/1", throughPause=source, revocationControl=revocation,
                  independentProposal=example)
    model.replay(result)
    print(json.dumps(result, ensure_ascii=True, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
