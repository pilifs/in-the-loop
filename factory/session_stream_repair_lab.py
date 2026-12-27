"""Invented loss, immutable backup and retained source. No externally supplied recovery inputs."""
from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import replace
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import artifacts
from factory import ROOT
from factory.base.refs import key
from factory.services import session_capture as capture, session_events as events, session_owner as owners
from factory.services import session_stream_repair as repair
from factory.session_archive_fixture import permission
from factory.session_owner_fixture import Stage, environment, line

need = repair.need


def _empty(top):
    need(artifacts.home() == top / "archive" and artifacts.cache_home() == top / "list-cache" and
         all(not list(artifacts.store_for(access).list("")) for access in ("ordinary", "restricted")),
         "unexpected-store")


def _facts(stage, prefix, revision):
    binding = prefix.view.required(revision)
    cut = binding["pins"][0]["cut"]
    allowed, pending = permission(stage.owner.repo, stage.owner.lookup(cut), binding["binding"], {})
    target = dict(allowed["data"]["target"], purpose="read", encoding="release", access="public",
                  descriptor=capture.opaque(), representation=capture.opaque())
    denied = events.event("CutPermission", capture.opaque(), repo=stage.owner.repo, actor={"kind":"unknown"},
                          occurred=capture.now(), authority=capture.opaque(), allow=False, target=target,
                          binding=binding["binding"])
    return stage.owner.journal.append(allowed, pending, denied, expect=prefix.head)


def _unchanged(view):
    return dict(bindings=key([view.required(rev) for rev in sorted(view.bindings)]),
                pending=key(list(view.effects())), decisions=key(sorted(view.permissions.values())))


def _shape(stage, cut):
    seal = stage.owner.lookup(cut)
    return key([seal.previous, seal.stream, seal.generation, seal.boundary, seal.digest, seal.length,
                seal.decisions, seal.normalizer, seal.redaction,
                stage.owner.db.execute("SELECT digest FROM inputs WHERE cut=?", (cut,)).fetchone()[0]])


def _reopen(stage, *, takeover=False):
    result = Stage(stage.top)
    result.open(takeover=takeover)
    return result


class Example:
    def __init__(self, root, *, bound):
        self.root, self.top, self.folder = root, root / "machine", root / "keeper"
        self.top.mkdir(mode=0o700)
        self.bound = bound

    def create(self):
        with patch.dict(os.environ, environment(self.top), clear=True):
            _empty(self.top)
            source = Stage(self.top)
            source.create()
            with closing(source):
                source.say("alpha", "first")
                if self.bound:
                    commit = source.commit("one.md", "one\n")
                    need(commit["state"] == "accepted", "fixture-commit")
                    prefix = _facts(source, source.book().recover(), commit["candidate"])
                    self.old = prefix.view.required(commit["candidate"])["pins"][0]["cut"]
                    need(len(list(prefix.view.effects())) == 1, "missing-pending")
                else:
                    self.old, = source.capture()["cuts"]
                    prefix = source.owner.journal.read()
                self.facts = _unchanged(prefix.view)

                def during(point):
                    if point != "after-boundary":
                        return
                    source.say("alpha", "second")
                    added, = source.capture()["cuts"]
                    self.evidence, self.suffix = repair.retain(source.owner, added)
                    self.ids = (source.owner.lookup(added).observation, added)

                source.owner.fault = during
                saved = source.checkpoint(self.folder)
                self.snapshot = self.folder, saved["name"]
                self.pin = self.evidence.pin(saved["name"])
                self.policy = source.said
                if self.bound:
                    # Run the uninterrupted control after the snapshot has closed. The
                    # retained provider will already have these extra bytes during repair.
                    source.say("alpha", "following")
                    last, = source.capture()["cuts"]
                    self.control = _shape(source, last)
        # Preserve the entire disposable host as in Q106. No deletion, overwriting or
        # opening an old checkout. The same provider files survive under their original names.
        offline = self.root / "offline"
        self.top.rename(offline)
        self.top.mkdir(mode=0o700)
        (offline / "producer").rename(self.top / "producer")

    def restore(self):
        fresh = Stage(self.top)
        fresh.said = self.policy
        fresh.save()
        fresh.restore([self.snapshot])
        try:
            fresh.owner.establish()
        except owners.Refused as exc:
            need(exc.codes == ("journal-ahead",) and exc.report["journal"]["after"] == list(self.ids),
                 "different-loss")
        else:
            raise ValueError("missing refusal")
        return fresh

    def apply(self, stage, *, evidence=None, suffix=True, pin=None):
        return repair.repair(stage.owner, self.snapshot, evidence or self.evidence,
                             self.suffix if suffix is True else suffix, pin=pin or self.pin)

    def cold(self):
        result = subprocess.run([sys.executable, "-B", "-c",
            "from factory.session_stream_repair_lab import cold; cold()"],
            env=dict(os.environ, PYTHONPATH=str(ROOT)), cwd=self.top, capture_output=True, timeout=15)
        need(result.returncode == 0, "cold-reopen")
        doc = json.loads(result.stdout)
        need(doc["control"] == self.control and doc["prior"] == self.facts
             and doc["sequence"] == self.evidence.prefix["seq"] + 4, "control-mismatch")
        return dict(agrees=True, priorBindings=True, denialUnchanged=True, pending=1, nextAppend=True,
                    repeatedEffects=doc["effects"], sequence=doc["sequence"])


def cold():
    top = Path.cwd()
    need(Path(os.environ["TMPDIR"]) == top and os.environ.get("ITL_UNDER_TEST") == "1", "wrong-place")
    stage = Stage(top)
    stage.open()
    with closing(stage):
        report = stage.establish()
        need(not report["journal"]["after"] and not report["journal"]["unsent"], "not-repaired")
        stage.recover()
        following, = stage.capture()["cuts"]
        shape = _shape(stage, following)
        stage.say("alpha", "new append")
        added, = stage.capture()["cuts"]
        seal = stage.owner.lookup(added)
        need(seal.previous == following and seal.boundary == len(stage.source("alpha").read_bytes()),
             "wrong-extension")
        need(stage.capture()["cuts"] == [added], "duplicate")
        prefix = stage.owner.journal.read()
        need(not stage.effects() and not prefix.view.receipts, "repeated-effect")
        print(json.dumps(dict(control=shape, prior=_unchanged(prefix.view), sequence=prefix.seq,
                              effects=sum(stage.effects().values()))))


class Interrupted(BaseException):
    pass


def _faults(example, stage):
    passed = []
    for edge in ("before-repair", "before-repair-commit", "after-repair"):
        before = repair._rows(stage.owner.db)
        def stop(point):
            if point == edge:
                raise Interrupted
        stage.owner.fault = stop
        try:
            example.apply(stage)
        except Interrupted:
            need(stage.owner.paused and not stage.owner.db.in_transaction, "unfinished recovery")
        else:
            raise ValueError("interruption not reached")
        actual = repair._rows(stage.owner.db)
        need(actual == (example.evidence.custody if edge == "after-repair" else before), "partial writes")
        stage.close()
        stage = _reopen(stage)
        passed.append(edge)
    return stage, dict(interrupted=passed)


def _race(example, stage):
    try:
        _reopen(stage)
    except owners.Held:
        pass
    else:
        raise ValueError("second owner entered")
    replacement = _reopen(stage, takeover=True)
    try:
        example.apply(stage)
    except owners.Fenced:
        pass
    else:
        raise ValueError("former owner entered")
    stage.close()
    return replacement, dict(secondWriter="held", previousOwner="fenced")


def exercise(root, case):
    example = Example(root, bound=case != "siblings")
    example.create()
    with patch.dict(os.environ, environment(example.top), clear=True):
        stage = example.restore()
        try:
            before = stage.owner.journal.read()
            missing = repair.missing(stage.owner, [str(example.folder), example.snapshot[1]])
            need(missing == example.evidence.summary(), "wrong-reported-range")
            result = dict(case=case, initial="journal-ahead", range=missing, authorized=False)
            if case == "interrupt":
                stage, report = _faults(example, stage)
                result.update(report)
            if case == "fence":
                stage, report = _race(example, stage)
                result.update(report)
            if case == "siblings":
                return dict(result, **_siblings(example, stage))
            if case == "refusals":
                return dict(result, **_refusals(example, stage))
            changed = example.apply(stage)
            need(changed["restored"] == (case != "interrupt") and not example.apply(stage)["restored"],
                 "unexpected-repeat")
            after = stage.owner.journal.read()
            need(after.head == before.head and after.digest() == before.digest() and stage.owner.paused
                 and _unchanged(after.view) == example.facts, "unexpected-effect")
            result.update(restored=True, paused=True, duplicateWrites=0, appendedEvents=0)
        finally:
            stage.close()
        return dict(result, **example.cold())

def _expect(code, action):
    try:
        action()
    except owners.Refused as err:
        need(err.codes == (code,), "different-refusal")
        return code
    raise ValueError("expected refusal")


def _refusals(example, stage):
    owner, e = stage.owner, example.evidence
    before, head = repair._rows(owner.db), owner.journal.read().head
    refused = {}
    def probe(code, *, label=None, **options):
        refused[label or code] = _expect(code, lambda: example.apply(stage, **options))
        need(owner.paused and repair._rows(owner.db) == before and owner.journal.read().head == head,
             "changed-after-refusal")

    probe("missing-protected-suffix", suffix=None)
    probe("protected-bytes-differ", suffix=b"x" * len(example.suffix))
    probe("wrong-repair-pin", evidence=replace(e, generation=e.generation + 1))
    probe("different-stream", evidence=replace(e, generation=e.generation + 1),
          pin=replace(e, generation=e.generation + 1).pin(example.snapshot[1]))

    state = owner.current()
    revised = replace(state, policy=replace(state.policy, edition=capture.opaque()))
    with patch.object(owner, "current", return_value=revised):
        probe("authority-changed")
    with patch.object(owner, "current", return_value=replace(state, withdrawn=frozenset({e.cut}))):
        probe("authority-changed", label="disposition-changed")
        withdrawn = replace(e, policy=repair._authority(owner))
        probe("prior-denial", evidence=withdrawn, pin=withdrawn.pin(example.snapshot[1]))
    target = stage.source("alpha")
    body, read = target.read_bytes(), Path.open
    alternate = body.replace(b"second", b"forged")
    need(len(alternate) == len(body) and alternate != body, "ineffective-control")
    def divergent(path, *args, **kwargs):
        if path == target and args == ("rb",):
            return io.BytesIO(alternate)
        return read(path, *args, **kwargs)
    with patch.object(Path, "open", divergent):
        probe("source-diverged")
    restore = owner.store.restore
    def missing(session, digest, cut_id, **options):
        return None if cut_id == e.descriptor else restore(session, digest, cut_id, **options)
    with patch.object(owner.store, "restore", missing):
        probe("missing-descriptor")
    # Replacing a digest in the caller's report cannot move the journal.
    wrong = replace(e, prefix=dict(e.prefix, digest=key("other")))
    probe("wrong-journal", evidence=wrong, pin=wrong.pin(example.snapshot[1]))
    def late_debt(point):
        if point == "before-repair-commit":
            owner.db.execute("INSERT INTO owed VALUES('unrelated',1,'pending')")
    with patch.object(owner, "fault", late_debt):
        probe("incomplete-restoration", label="pending-work-changed")
    refused["snapshot-mismatch"] = _expect("wrong-snapshot", lambda:
        repair.missing(owner, (example.folder, key("other snapshot"))))
    need(repair._rows(owner.db) == before and owner.journal.read().head == head, "changed-after-refusal")
    return dict(refused=sorted(refused), paused=True, incomplete=True, changed=False,
                next="Keep the original and the verified snapshot. Seek the exact missing evidence.")


def _siblings(example, stage):
    owner = stage.owner
    _expect("missing-protected-suffix", lambda: example.apply(stage, suffix=None))
    # The known IDs come from before the loss. This is the explicit Q174 operator control,
    # entirely separate from repair. The normal refusal above is still required first.
    stage.establish(accept_after=example.ids)
    stage.say("beta", "unrelated")
    before = owner.journal.read()
    _expect("stream-ahead", stage.capture)
    _expect("stream-ahead", lambda: owner.capture_independent("alpha"))
    _expect("requires-independent-producer", lambda: owner.capture_independent(["beta"]))
    need(owner.journal.read().head == before.head and not owner.inspect()["journal"]["unsent"],
         "refused-work-escaped")
    frozen, = owner.capture_independent("beta")
    need(frozen.session == "beta" and owner.verify(frozen.seal.cut, materialize=True), "missing-sibling")
    need(owner.capture_independent("beta") == (frozen,), "sibling-duplicated")
    report = owner.inspect()
    need(report["inputs"] == 2 and report["journal"]["after"] == list(example.ids)
         and report["journal"]["seq"] == before.seq + 2 and not report["journal"]["unsent"],
         "incomplete-stream-lost")
    owner.prompt("alpha")
    _expect("stream-ahead", lambda: owner.capture_independent("beta"))
    # Simulate the earlier provider becoming unavailable. Do not remove any source.
    found = owner.providers.list()
    remaining = {name:item for name,item in found.items() if item.session != "alpha"}
    line, position = stage.line(), stage.journal()
    with patch.object(owner.providers, "list", return_value=remaining):
        _expect("stream-ahead", lambda: owner.capture_independent("beta"))
        _expect("stream-ahead", lambda: stage.commit("joint.md", "joint", producer="beta"))
    need(not stage.effects() and stage.line() == line and stage.journal() == position,
         "joint-commit-escaped")
    stage.close()
    fresh = _reopen(stage)
    with closing(fresh):
        _expect("journal-ahead", fresh.owner.establish)
        need(fresh.inspect()["journal"]["after"] == list(example.ids), "lost-refusal")
    return dict(healthy=1, incomplete=1, joint="blocked", missingMember="blocked",
                protectedInput="unavailable", unsent=0, reopened="journal-ahead",
                next="Keep the missing stream and its joint commits on hold.")
