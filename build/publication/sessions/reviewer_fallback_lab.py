"""Inactive publication-review exercise. Only invented actors in a fresh throwaway repository.

    python3 lib/tools/experiment.py -- python3 -m factory.services.reviewer_fallback_lab

The checklist cannot authorize a transfer. The example person supplies separate,
specific consent. Nothing reads quotas, contacts a provider or writes to a live seat.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

from engine.python import itl_work as itl
from factory import ROOT
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import encoded, key
from factory.rules import pair_verdicts as rule, pairs as overview
from factory.services import dispatch_sources, pair_evidence, pair_moves, pair_verdicts as verdicts, pairs


@dataclass(frozen=True)
class Capacity:
    """Fictitious supported status supplied by a person. No account identifiers."""
    provider: str
    pool: str
    observed: int
    expires: int
    available: bool
    source: str = "trial status"

    def summary(self, now, provider, pool):
        if (self.source != "trial status" or (self.provider, self.pool) != (provider, pool)
                or not provider or not pool or type(self.available) is not bool
                or any(type(v) is not int for v in (now, self.observed, self.expires))
                or not self.observed <= now < self.expires):
            return "unknown"
        return "available" if self.available else "unavailable"


@dataclass(frozen=True)
class Transfer:
    reviewer: str
    owner: str
    generation: int
    alternate: str
    provider: str
    pool: str
    target: rule.Target
    primary_provider: str
    primary_pool: str


def preflight(change, now, evidence, *, stopped, notice, consent, eligible, independent,
              budget, privacy, ordinary, paused):
    """An advisory tabletop decision. Silence, unsupported status and a stop are different facts."""
    if ordinary is not True or paused is not False:
        return "preserve reservation or pause"
    if stopped is not True:
        return "wait for confirmed stop"
    if notice != "reconciled":
        return "reconcile delivery"
    scopes = change.primary_provider, change.primary_pool, change.provider, change.pool
    if not all(isinstance(value, str) and value.strip() for value in scopes):
        return "wait for capacity evidence"
    primary, pool, alternate, other = (value.strip().casefold() for value in scopes)
    if primary == alternate or pool == other:
        return "shared outage"
    if not all(flag is True for flag in (eligible, independent, budget, privacy)):
        return "wait for eligibility"
    if not isinstance(evidence, Capacity) or evidence.summary(now, change.provider, change.pool) != "available":
        return "wait for capacity evidence"
    if (not change.target.valid() or change.target.reviewers != (change.reviewer,) or
            change.owner == change.alternate or not change.owner or not change.alternate or
            type(change.generation) is not int or change.generation < 1 or change != consent):
        return "wait for the person"
    return "check the current seat in person"


def route(*, registered, closed, original_folder, on_line):
    """Options to put to the person. Neither is permission to join."""
    if registered is True:
        if closed is True and on_line is True:
            return "request a fresh round"
        if closed is True and on_line is False:
            return "ask about an additional reviewer"
        return "wait"
    if registered is False and original_folder is True:
        return "ask about same-seat continuation"
    return "wait"


def same_owner(expected, observed):
    return (all(isinstance(row, tuple) and len(row) == 2 and isinstance(row[0], str) and row[0].strip()
                and type(row[1]) is int and row[1] > 0 for row in (expected, observed)) and observed == expected)


def agree(readers, *, current_owner, fresh_review):
    """Reader agreement alone never proves that a finding was resolved."""
    return current_owner is True and fresh_review is True and readers == ("reviewed", "observed-match", True)


def _readers(worker, target, seat):
    """Exercise the short list, the current-owner overview and the dispatch source check."""
    short, = worker.board(seat)
    assert short["assignment"] in target.reviewers
    cut = pair_evidence.journal(worker.work, target.repository)
    assert not cut.problem
    by_id = {binding.member: binding for binding in cut.bindings}
    people = [overview.observe([e for e in cut.events if e.member == member], by_id[member])
              for member in (target.assignment, *target.reviewers)]
    current = overview.coverage(people, cut.events)["state"]
    try:
        dispatch_sources.reviewed(worker, dict(team=target.team, round=target.round,
                                               reviewer=seat, revision=target.revision))
        accepted = True
    except Problem:
        accepted = False
    print(target.round, seat, short["state"], current, "source matches" if accepted else "source refused")
    return short["state"], current, accepted


def _write(path, content):
    path.write_text(content, encoding="utf-8")
    return sha256(path.read_bytes()).hexdigest()


def _repository(root):
    """Small local history. Only synthetic workspaces, no remote, real client or writer."""
    def run(*cmd):
        return subprocess.run(cmd, cwd=root, text=True, timeout=6, check=True,
                              capture_output=True).stdout.strip()
    run("git", "init", "-q", "--template=")
    tree = run("git", "write-tree")
    base = run("git", "commit-tree", tree, "-m", "Base")
    first = run("git", "commit-tree", tree, "-p", base, "-m", "Label repair")
    second = run("git", "commit-tree", tree, "-p", first, "-m", "Later label repair")
    run("git", "update-ref", "refs/heads/trial", second)
    run("jj", "git", "init", "--colocate", ".")
    run("jj", "new", base)
    kinds = root / ".itl/events"
    kinds.mkdir(parents=True)
    for source in (ROOT / ".itl/events/pairs.toml", verdicts.DECLARATION):
        shutil.copy(source, kinds)
    run("itl", "work", "init")
    run("itl", "work", "kinds", "update", "--by", "service:review-lab")
    for name in ("author", "reader", "ivy"):
        run("jj", "workspace", "add", "--colocate", "--name", name, "-r", base, str(root.parent / name))
    return (root / ".git/itl/repository").read_text().strip(), base, first, second


def _refused(call, *args, reason=None, **kwargs):
    try:
        call(*args, **kwargs)
    except Problem as error:
        if reason:
            assert reason in str(error), str(error)
            print("refused ·", str(error))
        return
    raise AssertionError("expected a refusal")


def _exercise(root):
    repository, base, first, second = _repository(root)
    workspace, review = root.parent / "author", root.parent / "reader"
    worker = pairs.Pairs(workspace, actor=itl.agent("codex", "Maple"))
    old = pairs.Pairs(review, actor=itl.agent("codex", "Oak"))
    alternate = pairs.Pairs(review, actor=itl.agent("claude", "Willow"))
    assignment = worker.join("Maple", "worker", "album", "labels")
    member = old.join("Oak", "reviewer", "album", "labels")
    report, note, series, details = [root.parent / file for file in ("report", "note", "series", "details")]

    def handoff(revision, number="labels"):
        digest = _write(report, "Review labeling for " + revision)
        worker.status("handoff", "repair", revision, base, report)
        target = rule.Target(repository, "album", number, "repair", assignment, (member,), base, revision,
                             key("frozen album edition 1"), digest, "")
        receipt = dict(version=1, repository=repository, scope=target.scope, base=base, revision=revision,
                       run=key(["invented combined checks", revision])[:32], status="passed", complete=True)
        return replace(target, series=_write(series, encoded(receipt)))

    def answer(target, wanted):
        row = verdicts.read(worker, target, target.revision)
        assert row["disposition"] == wanted and row["nextCheck"] == (wanted == "clear")
        assert row["authorized"] is False

    def review_event(room, target, text):
        _write(note, text)
        return room.status("reviewed", target.phase, target.revision, target.base, note)

    def record(room, target, event, previous=None, *, blockers=(), decision="clear"):
        _write(details, encoded(dict(limitations=["Invented series"], blockers=list(blockers))))
        return verdicts.record(room, target, event, previous=previous, disposition=decision, series=series,
                               details=details, request=key([event, decision]))

    pair_moves.jj(workspace, "new", first, snapshot=True)
    target = handoff(first)
    original = review_event(old, target, "Oak checked the first candidate")
    prior = record(old, target, original)
    answer(target, "clear")
    owner_key = pairs.address("owner", "Oak")
    owner, generation = worker.work.value(owner_key)
    assert owner == pairing.session(old.actor)
    transfer = Transfer(member, owner, generation, pairing.session(alternate.actor), "West", "West-independent", target,
                        "North", "North-shared")
    capacity = Capacity("West", "West-independent", 100, 150, True)
    facts = dict(stopped=True, notice="reconciled", eligible=True, independent=True, budget=True, privacy=True,
                 ordinary=True, paused=False, consent=transfer)
    # This table has no path to join. The person can always wait, even on the last row.
    before = worker.work.ask({"status": {}})["head"]
    same = replace(transfer, provider="North", pool="North-shared")
    for name, proposal, observation, overrides, reason in (
        ("shared outage", same, replace(capacity, provider=same.provider, pool=same.pool), dict(consent=same), "shared outage"),
        ("quiet", transfer, capacity, dict(stopped=False), "wait for confirmed stop"),
        ("permission missing", transfer, capacity, dict(consent=None), "wait for the person"),
        ("notice unknown", transfer, capacity, dict(notice="unknown"), "reconcile delivery"),
        ("wrong generation", replace(transfer, generation=generation+1), capacity, {}, "wait for the person"),
        ("later revision", replace(transfer, target=replace(target, revision=second)), capacity, {}, "wait for the person"),
        ("expired", transfer, replace(capacity, expires=110), {}, "wait for capacity evidence"),
        ("missing", transfer, None, {}, "wait for capacity evidence"),
        ("independent", transfer, capacity, {}, "check the current seat in person"),
    ):
        result = preflight(proposal, 110, observation, **(facts | overrides))
        assert result == reason
        print(name, "·", result)
    assert before == worker.work.ask({"status": {}})["head"]

    # A named alternate with an existing seat is a different case from a new session.
    own = root.parent / "ivy"
    ivy = pairs.Pairs(own, actor=itl.agent("claude", "Ivy"))
    ivy.join("Ivy", "reviewer", "folio", "prior")
    assert route(registered=True, closed=False, original_folder=False, on_line=False) == "wait"
    _refused(ivy.join, "Oak", "reviewer", "album", "labels", replace=member)
    ivy.close()
    _refused(ivy.join, "Oak", "reviewer", "album", "labels", replace=member)
    _refused(pairs.Pairs(review, actor=ivy.actor).join, "Oak", "reviewer", "album", "labels", replace=member)
    _refused(pairs.Pairs(own, actor=alternate.actor).join, "Oak", "reviewer", "album", "labels", replace=member)
    assert agree(_readers(worker, target, "Oak"), current_owner=True, fresh_review=True)
    # Separate, explicit participant action with stand-in evidence of the person's exact approval.
    assert preflight(transfer, 110, capacity, **facts) == "check the current seat in person"
    assert facts["consent"] == transfer and worker.work.value(owner_key) == (owner, generation)
    assert alternate.actor != worker.actor and pairing.session(alternate.actor) == transfer.alternate
    _refused(alternate.join, "Oak", "reviewer", "album", "labels", replace=key("wrong"))
    assert alternate.join("Oak", "reviewer", "album", "labels", replace=member) == member
    assert worker.work.value(owner_key) == (transfer.alternate, generation+1)
    assert alternate.current()[0].id == member
    _refused(old.current)
    _refused(old.status, "working", "repair")
    answer(target, "stale")
    assert _readers(worker, target, "Oak") == ("reviewed", "unmatched", True)
    _refused(record, alternate, target, original, prior)
    alternate.status("working", "repair")
    assert _readers(worker, target, "Oak") == ("working", "unmatched", False)
    fresh = review_event(alternate, target, "Willow checked the exact range and found an unresolved label")
    assert _readers(worker, target, "Oak") == ("reviewed", "observed-match", False)
    _refused(record, alternate, target, fresh, prior, blockers=["label"])
    issue = record(alternate, target, fresh, prior, blockers=["label"], decision="changes")
    answer(target, "changes")
    assert issue == record(alternate, target, fresh, prior, blockers=["label"], decision="changes")
    print("replacement · one current owner · prior clearance stale · finding preserved")

    pair_moves.jj(workspace, "new", second, snapshot=True)
    later = handoff(second)
    answer(target, "missing")
    answer(later, "stale")
    _refused(record, alternate, later, fresh, issue)
    checked = review_event(alternate, later, "Willow checked the new range, prior finding and combined checks")
    # A stale series receipt cannot support the new review.
    _refused(record, alternate, replace(later, series=target.series), checked, issue)
    settled = record(alternate, later, checked, issue)
    assert settled == record(alternate, later, checked, issue)
    answer(later, "clear")
    for other in (replace(later, phase="other"), replace(later, base=first), replace(later, edition=key("other"))):
        assert not verdicts.read(worker, other, second)["nextCheck"]
    _refused(old.current)
    rows = list(worker.work.events(kind=rule.KIND, member=member))
    assert [row["event"]["id"] for row in rows] == [prior, issue, settled]
    assert worker.work.value(owner_key) == (transfer.alternate, generation+1)
    print("later revision · fresh review · three distinct dispositions including the original · no authorization")
    print("trial range", base, first, second, "· owner generations", generation, generation+1)

    # Negative control. A separate fictional person-authorized return shows why
    # the stable assignment ID cannot attest to the owner or their generation.
    assert old.join("Oak", "reviewer", "album", "labels", replace=member) == member
    changed = worker.work.value(owner_key)
    assert changed == (owner, generation+2) and not same_owner((transfer.alternate, generation+1), changed)
    _refused(alternate.current)
    answer(later, "stale")
    print("separate return · generation", changed[1], "· reconcile before relying on any earlier review")

    # No authority to abandon the worker's private parent or to drop Oak.
    assert pair_moves.line(workspace) == base and pair_moves.inspect(workspace).parent == second
    _refused(worker.close, reason="integrate the previous assignment")
    _refused(pair_moves.sync, worker, reason="unlanded work")
    assert route(registered=True, closed=True, original_folder=False, on_line=False) == "ask about an additional reviewer"
    named = replace(transfer, alternate=pairing.session(ivy.actor), generation=changed[1], target=later)
    assert preflight(named, 110, capacity, **facts) == "wait for the person"
    # The fictional person separately named Ivy to examine this revision.
    assert preflight(named, 110, capacity, **(facts | dict(consent=named))) == "check the current seat in person"
    assert same_owner((named.owner, named.generation), worker.work.value(owner_key))
    review_event(old, later, "Historical primary report before the outage")
    extra = ivy.join("Ivy", "reviewer", "album", "labels")
    expanded = replace(later, reviewers=tuple(sorted((member, extra))))
    assert _readers(worker, expanded, "Ivy") == ("assigned", "partial", False)
    assert pair_moves.sync(ivy, partner="Maple", revision=second)["parent"] == second
    check = review_event(ivy, expanded, "Ivy checked findings and the entire unlanded range afresh")
    decision = record(ivy, expanded, check)
    assert decision == record(ivy, expanded, check)
    assert _readers(worker, expanded, "Ivy") == ("reviewed", "observed-match", False)
    assert not verdicts.read(worker, expanded, second)["nextCheck"]
    old.status("incomplete", "repair")
    assert _readers(worker, expanded, "Ivy") == ("reviewed", "partial", False)
    assert len(list(worker.work.events(kind=rule.KIND, member=extra))) == 1
    assert worker.current()[0].id == assignment and pair_moves.inspect(workspace).parent == second
    print("additional reviewer · two registrations · no automatic decision or close")

    # Supply a later integration fact separately. There is no real writer or landing.
    pair_moves.jj(root, "new", second, snapshot=True)
    assert pair_moves.line(workspace) == second
    assert route(registered=True, closed=True, original_folder=False, on_line=True) == "request a fresh round"
    pair_moves.sync(worker)
    pair_moves.sync(ivy)
    ivy.close()
    worker.close()
    plan = (named, "labels-2", "Maple", "Ivy")
    assignment = worker.join(plan[2], "worker", "album", plan[1])
    member = ivy.join(plan[3], "reviewer", "album", plan[1])
    expected = worker.work.value(pairs.address("owner", "Ivy"))
    assert expected[0] == named.alternate
    ivy.status("working", "repair")
    independent = handoff(second, "labels-2")
    answer(independent, "undecided")
    _refused(old.join, "Oak", "reviewer", "album", "labels-2")
    review_event(old, later, "Late old-round report")
    assert _readers(worker, independent, "Ivy") == ("working", "unmatched", False)
    new = review_event(ivy, independent, "Independent full-range check including the unresolved label")
    result = record(ivy, independent, new)
    assert result == record(ivy, independent, new)
    answer(independent, "clear")
    observed = _readers(worker, independent, "Ivy")
    assert agree(observed, current_owner=same_owner(expected, worker.work.value(pairs.address("owner", "Ivy"))),
                 fresh_review=True)
    assert len(list(worker.work.events(kind=rule.KIND, member=member))) == 1
    print("fresh round · only Ivy reviewed · one new decision · no landing authorization")


def main():
    import experiment
    experiment.require()
    if not __debug__:
        raise SystemExit("Enable assertions for this exercise")
    with tempfile.TemporaryDirectory(prefix="fallback-") as folder:
        root = Path(folder).resolve()
        env = dict(PATH=os.environ["PATH"], HOME=str(root / "home"), TMPDIR=str(root),
                   ITL_HOOKS="off", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_ALLOW_PROTOCOL="file", GIT_AUTHOR_NAME="Trial", GIT_AUTHOR_EMAIL="trial@example.invalid",
                   GIT_COMMITTER_NAME="Trial", GIT_COMMITTER_EMAIL="trial@example.invalid",
                   GIT_AUTHOR_DATE="2001-01-01T12:00:00Z", GIT_COMMITTER_DATE="2001-01-01T12:00:00Z",
                   JJ_USER="Trial", JJ_EMAIL="trial@example.invalid", ITL_DEFAULT_CHECKOUT=str(root / "repo"),
                   ITL_ORIGINALS_STORE="dir:" + str(root / "store"), ITL_ORIGINALS_CACHE=str(root / "list-cache"),
                   ITL_ORIGINALS_HOME=str(root / "archive"), ITL_ORIGINALS_UPLOAD="manual",
                   ITL_TRANSFERS_HOME=str(root / "transfers"))
        for name in ("CONFIG", "STATE", "DATA", "CACHE", "RUNTIME"):
            env["XDG_" + name + ("_DIR" if name == "RUNTIME" else "_HOME")] = str(root / name)
        with patch.dict(os.environ, env, clear=True):
            (root / "repo").mkdir()
            _exercise(root / "repo")


if __name__ == "__main__":
    main()
