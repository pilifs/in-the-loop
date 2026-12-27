"""Explicit reviewer decisions on an invented series in an isolated ITL journal."""
from dataclasses import replace
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.python import itl_work as itl
from factory import ROOT
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import encoded, key
from factory.rules.pair_verdicts import Target
from factory.services import pair_evidence, pair_moves, pair_verdicts as verdicts, pairs
from cost_tier import cost


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class Journal(unittest.TestCase):
    def setUp(self):
        top = Path(self.enterContext(tempfile.TemporaryDirectory()))
        env = dict(HOME=str(top / "home"), TMPDIR=str(top), PATH=os.environ["PATH"], ITL_HOOKS="off",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_ALLOW_PROTOCOL="file",
                   GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                   GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid",
                   JJ_USER="Fixture", JJ_EMAIL="fixture@example.invalid",
                   ITL_ORIGINALS_STORE="dir:" + str(top / "store"), ITL_ORIGINALS_CACHE=str(top / "list-cache"),
                   ITL_ORIGINALS_HOME=str(top / "archive"), ITL_ORIGINALS_UPLOAD="manual",
                   ITL_TRANSFERS_HOME=str(top / "transfers"), ITL_DEFAULT_CHECKOUT=str(top / "root"))
        for name in ("CONFIG", "STATE", "DATA", "CACHE", "RUNTIME"):
            env["XDG_" + name + ("_DIR" if name == "RUNTIME" else "_HOME")] = str(top / name)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.top, self.root = top, top / "root"
        self.root.mkdir()
        self.run_at("git", "init", "-q", "--template=")
        tree = self.run_at("git", "write-tree")
        self.base = self.run_at("git", "commit-tree", tree, "-m", "Base")
        self.rev = self.run_at("git", "commit-tree", tree, "-p", self.base, "-m", "Reviewed")
        self.run_at("git", "update-ref", "refs/heads/trial", self.rev)
        self.run_at("jj", "git", "init", "--colocate", ".")
        self.kinds = self.root / ".itl/events"
        self.kinds.mkdir(parents=True)
        shutil.copy(ROOT / ".itl/events/pairs.toml", self.kinds)
        self.run_at("itl", "work", "init")
        self.register()
        self.repo = (self.root / ".git/itl/repository").read_text().strip()
        self.enterContext(patch.object(pairing, "location", side_effect=lambda root: root.name))
        self.enterContext(patch.object(pair_moves, "ready"))
        self.worker, self.assignment = self.join("one", "worker")
        self.reviewer, self.member = self.join("two", "reviewer")
        self.worker_report = self.write("handoff", "One synthetic revision")
        self.review_report = self.write("report", "Detailed manual review with limitations")
        self.details = self.write("details", encoded(dict(limitations=["Quick checks only"], blockers=[])))
        self.scope()

    def register(self):
        self.run_at("itl", "work", "kinds", "update", "--by", "service:verdict-fixture")

    def enable(self):
        shutil.copy(verdicts.DECLARATION, self.kinds)
        self.register()

    def run_at(self, *cmd):
        return subprocess.run(cmd, cwd=self.root, text=True, check=True, capture_output=True, timeout=6).stdout.strip()

    def room(self, name, actor=None):
        folder = self.root / name
        folder.mkdir(exist_ok=True)
        return pairs.Pairs(folder, actor=itl.agent("codex", actor or name))

    def join(self, name, role):
        room = self.room(name)
        return room, room.join(name, role, "team", "round")

    def write(self, name, text):
        path = self.top / name
        path.write_text(text)
        return path

    def scope(self, phase="build", reviewers=None):
        target = Target(self.repo, "team", "round", phase, self.assignment, tuple(sorted(reviewers or [self.member])),
                        self.base, self.rev, key("edition"), digest(self.worker_report), "")
        self.series = self.write("checks", encoded(dict(version=1, repository=self.repo, scope=target.scope,
                                                       base=self.base, revision=self.rev, run="1" * 32,
                                                       status="passed", complete=True)))
        self.target = replace(target, series=digest(self.series))

    def status(self, room=None):
        return (room or self.worker).status("reviewed" if room else "handoff", self.target.phase, self.rev,
                                            self.base, self.review_report if room else self.worker_report)

    def decide(self, review, disposition="clear", previous=None, room=None, request=None):
        return verdicts.record(room or self.reviewer, self.target, review, disposition=disposition,
                               series=self.series, details=self.details, previous=previous,
                               request=request or key([review, disposition, previous]))

    def answer(self, state, *, target=None, line=None):
        result = verdicts.read(self.worker, target or self.target, line or self.rev)
        self.assertEqual(result["disposition"], state, result)
        self.assertEqual(result["nextCheck"], state == "clear")
        self.assertFalse(result["authorized"])
        return result

    @cost("tool")
    def test_v1_reports_survive_as_manual_evidence_only(self):
        self.review_report.write_text("Approved. Ready to land.")
        handoff, review = self.status(), self.status(self.reviewer)
        evidence = pair_evidence.journal(self.worker.work, self.repo)
        self.assertFalse(evidence.problem)
        self.assertFalse(verdicts.read(self.worker, self.target, self.rev)["nextCheck"])
        self.enable()
        self.answer("undecided")
        first = self.decide(review)
        result = self.answer("clear")
        self.assertEqual(result["handoff"], handoff)
        self.assertEqual(result["responses"][0]["decision"], first)
        changed = self.decide(review, "changes", previous=first)
        self.answer("changes")
        self.assertEqual(self.decide(review), first)
        self.answer("changes")
        self.assertEqual(verdicts.inspect(self.reviewer, first)["review"], self.review_report.read_text())
        self.assertEqual(verdicts.inspect(self.reviewer, changed)["details"]["limitations"], ["Quick checks only"])
        replay = pair_evidence.journal(self.worker.work, self.repo)
        self.assertEqual(evidence.events, replay.events)
        self.assertEqual(evidence.bindings, replay.bindings)

    @cost("tool")
    def test_review_first_restart_and_independent_line_move(self):
        self.enable()
        review = self.status(self.reviewer)
        decision = self.decide(review)
        self.answer("missing")
        handoff = self.status()
        self.worker, self.reviewer = self.room("one"), self.room("two")
        before = self.answer("clear")
        after = self.answer("clear", line="f" * 40)
        self.assertEqual(before | {"expectedLine": "f" * 40}, after)
        self.assertEqual(after["handoff"], handoff)
        self.assertEqual(self.decide(review), decision)
        self.assertEqual(self.answer("clear"), before)
        self.worker.status("working", "build")
        self.status()
        self.answer("stale")

    @cost("tool")
    def test_complete_roster_and_two_phases(self):
        self.enable()
        other, third = self.join("three", "reviewer")
        before = self.target
        self.scope(reviewers=[self.member, third])
        self.status()
        self.decide(self.status(self.reviewer))
        self.answer("missing", target=before)
        self.answer("undecided")
        self.decide(self.status(other), room=other)
        self.answer("clear")
        self.scope("second", [self.member, third])
        self.status()
        self.answer("stale")

    @cost("tool")
    def test_exact_review_owner_and_immutable_evidence(self):
        self.enable()
        self.status()
        review = self.status(self.reviewer)
        with self.assertRaises(Problem):
            self.decide(review, room=self.worker)
        decision = self.decide(review)
        self.answer("clear")
        for path in (self.series, self.worker_report, self.review_report, self.details):
            with self.subTest(file=path.name):
                kept = self.worker.notes.folder / digest(path)
                old = kept.read_bytes()
                kept.write_bytes(b"different")
                self.answer("missing")
                kept.write_bytes(old)
        self.answer("stale", target=replace(self.target, edition=key("new edition")))
        self.decide(review, "withdrawn", previous=decision)
        self.answer("withdrawn")
        self.status(self.reviewer)
        self.answer("stale")
        replacement = self.room("two", "new")
        replacement.join("two", "reviewer", "team", "round", replace=self.member)
        self.answer("stale")
        with self.assertRaises(Problem):
            self.decide(review)
