"""Reopening, fencing and snapshots of one disposable session owner. Every input is invented."""
from contextlib import closing, redirect_stderr
import io
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.places import scratch
from factory.base.refs import WriterError
from factory.services import session_capture as capture, session_events as events, session_owner as owners
from factory import session_owner_fixture as fixture
from cost_tier import cost
import trace_cut

ROOT = Path(__file__).resolve().parents[1]


def interrupt(owner, point):
    def fault(where):
        if where == point:
            raise InterruptedError("fixture interruption")
    return patch.object(owner, "fault", fault)


def rendered(text):
    return sha256(trace_cut.serialize(json.loads(fixture.line(text))).encode()).hexdigest()


class Place(unittest.TestCase):
    """One made-up owner in its own scratch folder. Home, state, stores and caches of every process are in it."""

    def setUp(self):
        self.top = Path(self.enterContext(scratch("owner-"))).resolve()
        self.vault = Path(self.enterContext(scratch("vault-"))).resolve()
        self.env = fixture.environment(self.top)
        self.empty_listing()
        self.prepare()

    def empty_listing(self):
        """Before the first check: the archive this owner would use holds nothing."""
        listing = subprocess.check_output([sys.executable, str(ROOT / "llm-dlc/tools/artifacts.py"), "list", "--json"],
                                          cwd=self.top, env=self.env, timeout=10, umask=0o077)
        self.assertEqual(json.loads(listing), [])

    def prepare(self):
        pass

    def process(self, *steps, exits=0):
        """A fresh process: nothing of an earlier one but what is on disk."""
        done = subprocess.run([sys.executable, "-B", "-m", "factory.session_owner_fixture", str(self.top),
                               json.dumps(steps)], cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=60,
                              umask=0o077)
        self.assertEqual(done.returncode, exits, done.stdout[-1500:] + done.stderr[-1500:])
        said = {}
        for row in map(json.loads, done.stdout.splitlines()):
            said.setdefault(row["step"], []).append(row)
        return {name: rows[-1] for name, rows in said.items()} | {"all": said}

    def lose(self):
        """The host is gone: custody, journal, stores, locks, state and the checkout. The producer's files stay."""
        for name in ("custody.sqlite", "journal", "archive", "offline-segments", "locks", "checkout", "state"):
            path = self.top / name
            shutil.rmtree(path) if path.is_dir() else path.unlink(missing_ok=True)


class Here(Place):
    """The same owner inside the test's own process, for what needs two owners at once or a look at one row."""

    def prepare(self):
        self.enterContext(patch.dict(os.environ, self.env, clear=True))
        self.addCleanup(os.umask, os.umask(0o077))
        self.stages = []
        self.addCleanup(lambda: [s.owner.close() for s in self.stages if s.owner])

    def stage(self):
        self.stages.append(fixture.Stage(self.top))
        return self.stages[-1]

    def first(self):
        one = self.stage()
        one.create()
        one.say("alpha", "first")
        return one, one.capture()["cuts"][0]

    def again(self, earlier=None, **options):
        if earlier:
            earlier.owner.close()
        stage = self.stage()
        stage.open(**options)
        return stage


class Restarts(Place):
    @cost("tool")
    def test_a_fresh_process_continues_capture_and_projects_a_landing_without_asking_git_again(self):
        made = self.process(["create"], ["say", "alpha", "first"], ["capture"], ["commit", "a", "one\n"], ["journal"])
        cut, revision = made["capture"]["cuts"][0], made["commit"]["candidate"]
        self.assertEqual((made["commit"]["state"], made["journal"]["seq"]), ("accepted", 3))
        # Reopened state is paused: no bytes leave before consistency and ownership are established.
        self.assertEqual(self.process(["open"], ["bytes", cut], exits=3)["bytes"]["refused"], "Paused")
        later = self.process(["open"], ["inspect"], ["establish"], ["recover"], ["effects"], ["bytes", cut],
                             ["say", "alpha", "second"], ["capture"], ["coverage"], ["journal"])
        self.assertEqual((later["open"]["generation"], later["open"]["paused"], later["establish"]["paused"]), (3, True, False))
        self.assertEqual(later["inspect"]["journal"], dict(seq=3, recorded=3, lost=[], conflicting=[], acknowledged=[],
                                                          unsent=[], after=[], adopted=[], reordered=False))
        self.assertEqual(later["establish"]["originals"], {"hashed": len(fixture.line("first")), "rebuilt": 1})
        # The landing that Git made is projected. No request and no admission is asked of Git for it.
        self.assertEqual((later["recover"]["outcomes"], later["effects"]), ({revision: "accepted"}, {"step": "effects"}))
        self.assertEqual(later["bytes"]["sha256"], rendered("first"))
        # Capture goes on from the stored original: only the new bytes of the source are read.
        self.assertEqual((later["capture"]["read"], later["capture"]["generations"], later["coverage"]["covered"]),
                         (len(fixture.line("second")), [1], 1))
        self.assertEqual(later["journal"]["kinds"], {"CutObserved": 2, "CutSealed": 2, "CutBindingPrepared": 1,
                                                    "CutGitObserved": 1, "CutBindingAccepted": 1})

    @cost("tool")
    def test_a_kill_on_either_side_of_the_journal_write_leaves_each_cut_once(self):
        self.process(["create"], ["say", "alpha", "first"], ["capture"])
        for n, point in enumerate(("before-journal", "after-journal"), 2):
            self.process(["open"], ["establish"], ["say", "alpha", point], ["die", point], ["capture"], exits=-9)
            said = self.process(["open"], ["inspect"], ["establish"], ["journal"], ["capture"], ["journal"])
            # Before the write the two events wait in custody. After it only the acknowledgment was lost.
            waiting = said["inspect"]["journal"]
            self.assertEqual((len(waiting["unsent"]), len(waiting["acknowledged"])),
                             (2, 0) if point == "before-journal" else (0, 2))
            self.assertEqual(said["all"]["journal"][0]["kinds"], {"CutObserved": n, "CutSealed": n})
            self.assertEqual(said["all"]["journal"][1], said["all"]["journal"][0])   # the same cut, not a second one
            self.assertEqual(said["capture"]["read"], 0)

    @cost("tool")
    def test_a_kill_before_the_binding_leaves_no_preparation_and_nothing_to_ask_git(self):
        base = self.process(["create"], ["say", "alpha", "first"], ["capture"], ["line"])["line"]["line"]
        for point in ("before-candidate", "before-binding"):
            self.process(["open"], ["establish"], ["die", point], ["commit", point, "edit\n"], exits=-9)
            said = self.process(["open"], ["establish"], ["attempts"], ["recover"], ["effects"], ["line"], ["journal"])
            self.assertEqual((said["attempts"]["open"], said["effects"], said["line"]["line"]), ([], {"step": "effects"}, base))
            self.assertEqual((said["recover"]["prepared"], said["journal"]["kinds"]), (0, {"CutObserved": 1, "CutSealed": 1}))

    @cost("tool")
    def test_a_kill_after_the_binding_or_the_request_leaves_one_preparation_under_its_own_attempt(self):
        self.process(["create"], ["say", "alpha", "first"], ["capture"])
        bound = []
        for point in ("after-binding", "after-request"):
            self.process(["open"], ["establish"], ["die", point], ["commit", point, "edit\n"], exits=-9)
            said = self.process(["open"], ["establish"], ["attempts"], ["line"], ["recover"], ["effects"], ["attempts"],
                                ["admit_open"], ["recover"], ["attempts"], ["line"], ["effects"])
            (first, asked, landed), (before, after) = said["all"]["attempts"], said["all"]["line"]
            # The durable preparation is registered once, under its own attempt, and recovery never admits it.
            self.assertEqual((len(first["open"]), first["requested"][-1], asked["requested"][-1], asked["open"]),
                             (1, False, True, first["open"]))
            self.assertEqual(said["all"]["effects"][0].get("request", 0), 1 if point == "after-binding" else 0)
            self.assertNotIn("admit", said["all"]["effects"][0])
            self.assertEqual(said["all"]["recover"][0]["bound"], sorted(bound))            # nothing landed by itself
            bound.append(landed["revisions"][-1])
            self.assertEqual((said["admit_open"]["state"], after["line"], landed["open"]), ("accepted", bound[-1], []))
            self.assertEqual((sorted(said["recover"]["bound"]), said["effects"].get("admit")), (sorted(bound), 1))
            self.assertNotEqual(before["line"], after["line"])
        self.assertEqual(len(set(bound)), 2)

    @cost("tool")
    def test_a_kill_around_admission_outcome_and_join_leaves_one_landing(self):
        self.process(["create"], ["say", "alpha", "first"], ["capture"])
        self.process(["open"], ["establish"], ["die", "before-admission"], ["commit", "a", "one\n"], exits=-9)
        # Git accepts, and the process is gone before custody or the journal hears of it.
        said = self.process(["open"], ["establish"], ["recover"], ["effects"], ["attempts"], ["die", "after-admission"],
                            ["admit_open"], exits=-9)
        self.assertEqual((said["recover"]["bound"], said["effects"], len(said["attempts"]["open"])),
                         ([], {"step": "effects"}, 1))                                      # asked, not landed
        for point in ("before-outcome", "before-join", "after-join"):
            self.process(["open"], ["establish"], ["die", point], ["recover"], exits=-9)
        said = self.process(["open"], ["establish"], ["recover"], ["effects"], ["attempts"], ["journal"], ["line"],
                            ["recover"])
        revision, = said["attempts"]["revisions"]
        self.assertEqual((said["recover"]["outcomes"], said["line"]["line"]), ({revision: "accepted"}, revision))
        self.assertEqual(said["effects"], {"step": "effects"})                                 # no second admission
        self.assertEqual(said["journal"]["kinds"], {"CutObserved": 1, "CutSealed": 1, "CutBindingPrepared": 1,
                                                   "CutGitObserved": 1, "CutBindingAccepted": 1})
        self.assertEqual((said["attempts"]["outcomes"], said["attempts"]["open"]), (["accepted"], []))

    @cost("tool")
    def test_a_process_that_stood_still_is_passed_on_purpose_and_can_change_nothing_when_it_goes_on(self):
        self.process(["create"], ["say", "alpha", "first"], ["capture"])
        mark, go = self.vault / "held", self.vault / "go"
        stuck = subprocess.Popen([sys.executable, "-B", "-m", "factory.session_owner_fixture", str(self.top), json.dumps(
            [["open"], ["establish"], ["await_", str(mark), str(go)], ["say", "alpha", "late"], ["capture"]])],
            cwd=ROOT, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, umask=0o077)
        self.addCleanup(stuck.kill)
        for _ in range(400):
            if mark.exists():
                break
            self.assertIsNone(stuck.poll(), "the holder ended early")
            __import__("time").sleep(0.05)
        self.assertEqual(self.process(["open"], exits=3)["open"]["refused"], "Held")     # alive, so not by accident
        taken = self.process(["open", {"takeover": True}], ["establish"], ["say", "alpha", "second"], ["capture"], ["journal"])
        self.assertEqual((taken["open"]["generation"], taken["journal"]["kinds"]["CutSealed"]), (3, 2))
        go.write_text("go")
        out, _ = stuck.communicate(timeout=30)
        last = json.loads(out.splitlines()[-1])
        self.assertEqual((stuck.returncode, last["step"], last["refused"]), (3, "capture", "Fenced"))
        self.assertEqual(self.process(["open"], ["establish"], ["journal"])["journal"]["kinds"]["CutSealed"], 2)

    @cost("tool")
    def test_the_same_source_comes_back_longer_or_edited_inside_and_old_versions_outlive_the_producer(self):
        made = self.process(["create"], ["write", "alpha", ["first", "second"]], ["capture"])
        cut, size = made["capture"]["cuts"][0], made["write"]["bytes"]
        longer = self.process(["open"], ["establish"], ["say", "alpha", "third"], ["capture"], ["coverage"])
        self.assertEqual((longer["capture"]["generations"], longer["capture"]["read"]), ([1], longer["say"]["bytes"] - size))
        # An interior edit is another input: a new generation, read in full, and the old cuts stay what they were.
        edited = self.process(["open"], ["establish"], ["write", "alpha", ["FIRST", "second", "third"]], ["coverage"],
                              ["capture"], ["bytes", cut])
        self.assertEqual((edited["coverage"].get("changed"), edited["capture"]["generations"]), (1, [2]))
        self.assertEqual(edited["capture"]["read"], edited["write"]["bytes"])
        expected = sha256(b"".join(trace_cut.serialize(json.loads(fixture.line(t))).encode() for t in ("first", "second")))
        self.assertEqual(edited["bytes"]["sha256"], expected.hexdigest())
        shutil.rmtree(self.top / "producer")
        gone = self.process(["open"], ["establish"], ["bytes", cut], ["bytes", longer["capture"]["cuts"][0]], ["coverage"])
        self.assertEqual(gone["all"]["bytes"][0]["sha256"], expected.hexdigest())
        self.assertEqual((gone["establish"]["cuts"]["verified"], gone["coverage"]), (3, {"step": "coverage", "missing": 1}))

    @cost("tool")
    def test_a_snapshot_taken_during_appends_restores_in_a_fresh_process_and_names_what_came_later(self):
        base = str(self.vault / "base")
        # A capture lands while the snapshot copies. It is after the declared boundary.
        made = self.process(["create"], ["say", "alpha", "first"], ["capture"], ["commit", "a", "one\n"], ["recover"],
                            ["during", "after-boundary", [["say", "alpha", "meanwhile"], ["capture"]]],
                            ["checkpoint", base], ["meanwhile_"], ["journal"])
        cut, name, boundary = made["capture"]["cuts"][0], made["checkpoint"]["name"], made["checkpoint"]["boundary"]
        later = made["meanwhile_"]["said"][1]["cuts"]
        self.assertEqual((boundary["journal"]["seq"], made["journal"]["seq"]), (5, 7))
        second = self.process(["open"], ["establish"], ["checkpoint", str(self.vault / "next"), [base, name]])["checkpoint"]
        self.assertEqual(second["boundary"]["journal"]["seq"], 7)
        for path in (*self.vault.rglob("*"),):
            self.assertFalse(path.lstat().st_mode & 0o077, path.name)

        # The base alone: everything through its boundary is back, and the two later events are named, not lost.
        self.lose()
        alone = self.process(["restore", [[base, name]]], ["establish"], exits=3)
        self.assertEqual((alone["restore"]["paused"], alone["establish"]["codes"]), (True, ["journal-ahead"]))
        self.assertEqual((len(alone["establish"]["report"]["journal"]["after"]), alone["establish"]["report"]["cuts"]["verified"]), (2, 1))
        self.assertIn(later[0], alone["establish"]["report"]["journal"]["after"])
        # With the increment the later ones are recovered too, byte for byte, and capture continues.
        self.lose()
        whole = self.process(["restore", [[base, name], [str(self.vault / "next"), second["name"]]]],
                             ["establish"], ["recover"], ["effects"], ["bytes", cut], ["bytes", later[0]],
                             ["say", "alpha", "afterwards"], ["capture"], ["coverage"], ["journal"], ["line"])
        self.assertEqual((whole["establish"]["journal"]["after"], whole["establish"]["cuts"]["verified"]), ([], 2))
        self.assertEqual((whole["effects"], whole["recover"]["outcomes"]),
                         ({"step": "effects"}, {made["commit"]["candidate"]: "accepted"}))
        self.assertEqual(whole["all"]["bytes"][0]["sha256"], rendered("first"))
        self.assertEqual((whole["capture"]["read"], whole["coverage"]["covered"], whole["journal"]["seq"]),
                         (len(fixture.line("afterwards")), 1, 9))
        self.assertEqual(whole["line"]["line"], made["commit"]["candidate"])

    @cost("tool")
    def test_a_snapshot_whose_maker_was_killed_has_no_name_and_the_next_one_is_whole(self):
        made = self.process(["create"], ["say", "alpha", "first"], ["capture"])
        self.process(["open"], ["establish"], ["die", "after-copy"], ["checkpoint", str(self.vault / "torn")], exits=-9)
        self.assertFalse((self.vault / "torn/manifest.json").exists())
        good = self.process(["open"], ["establish"], ["checkpoint", str(self.vault / "good")])["checkpoint"]
        self.lose()
        torn = self.process(["restore", [[str(self.vault / "torn"), good["name"]]]], exits=3)["restore"]
        self.assertEqual((torn["codes"], (self.top / "custody.sqlite").exists()), (["missing-snapshot"], False))
        whole = self.process(["restore", [[str(self.vault / "good"), good["name"]]]], ["establish"], ["bytes", made["capture"]["cuts"][0]])
        self.assertEqual(whole["bytes"]["sha256"], rendered("first"))


class Refusals(Here):
    @cost("tool")
    def test_reopening_refuses_wrong_missing_truncated_or_mixed_state_and_creates_nothing(self):
        one, cut = self.first()
        one.say("alpha", "second")
        with interrupt(one.owner, "before-journal"), self.assertRaises(InterruptedError):
            one.capture()                                       # two events stay unsent in custody
        stream, other = one.owner.lookup(cut).stream, capture.opaque()
        one.owner.close()
        custody, state = self.top / "custody.sqlite", self.top / "journal/state"

        def refused(code, *, establish=False, **options):
            stage = fixture.Stage(self.top)
            with self.assertRaises(owners.Refused) as caught:
                stage.open(**options)
                self.stages.append(stage)
                stage.establish()
            self.assertEqual(caught.exception.codes, (code,))
            self.assertEqual(bool(stage.owner), establish)
            if stage.owner:
                self.assertTrue(stage.owner.paused)
                stage.owner.close()

        def change(sql, *values):
            with closing(sqlite3.connect(custody)) as db, db:
                db.execute(sql, values)

        def generation():
            with closing(sqlite3.connect(custody)) as db:
                return db.execute("SELECT generation FROM owner").fetchone()[0]

        self.assertEqual(generation(), 1)
        with self.assertRaises(owners.Refused) as caught:       # creation is another entry, and never over a state
            owners.create(self.top, one.said["repo"], one.state, policies=one.said["policies"])
        self.assertEqual(caught.exception.codes, ("not-empty",))
        mask = os.umask(0o022)                                  # Git, ITL and SQLite would make readable files
        refused("unprotected-process")
        os.umask(mask)
        refused("wrong-owner", repo=capture.opaque())
        refused("policy-history", policies=[capture.opaque()])
        refused("policy-history", policies=[capture.opaque(), *one.said["policies"]][::-1])
        os.chmod(custody, 0o640)
        refused("unprotected-state")
        os.chmod(custody, 0o600)
        (self.top / "archive/link").symlink_to(self.top / "producer")
        refused("unprotected-state")
        (self.top / "archive/link").unlink()
        change("UPDATE owner SET schema=2")
        refused("wrong-custody")
        change("UPDATE owner SET schema=1")
        custody.rename(self.top / "kept")
        refused("missing-custody")
        self.assertFalse(custody.exists())                      # a missing database is never made anew
        (self.top / "kept").rename(custody)
        state.rename(self.top / "kept")
        refused("missing-journal")
        self.assertFalse(state.exists())                        # and neither is a journal
        (self.top / "kept").rename(state)
        # Also where ITL itself would start one: the repository no longer names a journal at all.
        named = self.top / "journal/repo/.git/itl"
        state.rename(self.top / "kept"), named.rename(self.top / "kept-name")
        refused("missing-journal")
        self.assertFalse(state.exists())
        (self.top / "kept").rename(state), (self.top / "kept-name").rename(named)
        self.assertEqual(generation(), 1)                       # no refused attempt took a generation

        # From here the state opens, and stays paused, because what it holds does not agree.
        change("UPDATE outbox SET sent=1 WHERE sent=0")         # custody says sent, the journal has not got them
        refused("journal-behind", establish=True)
        change("UPDATE outbox SET sent=0 WHERE id NOT IN (SELECT id FROM outbox ORDER BY rowid LIMIT 2)")
        change("UPDATE names SET alias=? WHERE alias=?", other, stream)
        refused("missing-alias", establish=True)
        change("UPDATE names SET alias=? WHERE alias=?", stream, other)
        self.assertEqual(generation(), 3)                       # each opening took one, and none was given back
        last = self.again()
        last.establish()
        self.assertEqual((last.journal()["seq"], last.owner.generation), (4, 4))   # the two waiting events went out, once

    @cost("tool")
    def test_a_lost_segment_is_a_missing_old_cut_by_name_and_is_never_returned(self):
        one, first = self.first()
        one.say("beta", "another")
        second = [c for c in one.capture()["cuts"] if c != first]
        stream = one.owner.db.execute("SELECT stream FROM sealed WHERE cut=?", (first,)).fetchone()[0]
        shutil.rmtree(one.owner.store.stream(stream) / "cuts")
        two = self.again(one)
        with self.assertRaises(owners.Refused) as caught:
            two.establish()
        self.assertEqual((caught.exception.codes, caught.exception.report["cuts"]["missing"]), (("missing-cut",), [first]))
        self.assertTrue(two.owner.paused)
        report = two.establish(accept_missing=[first])           # an operator names the loss
        self.assertEqual((report["cuts"]["missing"], report["cuts"]["verified"]), ([first], 1))
        with self.assertRaises((events.Gap, WriterError)):
            two.bytes(first)
        self.assertEqual(two.bytes(second[0])["sha256"], rendered("another"))

    @cost("tool")
    def test_every_owner_has_the_guard_and_only_a_reopened_one_can_refuse_through_it(self):
        one, _ = self.first()
        with capture.rehearsal(one.state) as plain:
            self.assertIsNone(plain.guard())                    # a reader calls it without asking which owner it has
        self.assertIsNone(one.owner.guard())
        two = self.stage()
        two.open(takeover=True)
        for owner, refusal in ((one.owner, owners.Fenced), (two.owner, owners.Paused)):
            with self.assertRaises(refusal):
                owner.guard()

    @cost("tool")
    def test_a_position_is_continued_only_by_a_journal_that_holds_all_of_it(self):
        one, _ = self.first()
        early = one.owner.journal.read()
        one.say("alpha", "second")
        one.capture()
        late = one.owner.journal.read()
        there = owners.position(early)
        self.assertEqual((there["seq"], owners.position(late)["seq"]), (2, 4))
        self.assertTrue(owners.extends(there, late) and owners.extends(there, early))
        self.assertFalse(owners.extends(owners.position(late), early))                    # a shorter journal
        for wrong in (dict(there, digest="0" * 64), dict(there, repo=capture.opaque()), dict(there, seq=-1),
                      dict(there, seq=1), dict(there, form=2), None):
            self.assertFalse(owners.extends(wrong, late), wrong)


class Fence(Here):
    @cost("tool")
    def test_a_live_owner_is_not_displaced_by_accident_and_a_former_one_can_change_nothing(self):
        one, cut = self.first()
        request = one.commit("a", "one\n", admit=False)
        two = self.stage()
        with self.assertRaises(owners.Held):
            two.open()                                          # a live process holds the generation
        self.assertEqual((two.owner, one.owner.held(), one.owner.generation), (None, True, 1))
        two.open(takeover=True)                                 # the stale lease: on purpose only
        self.assertEqual((two.owner.generation, one.owner.held(), two.owner.held()), (2, False, True))

        # The former owner is stopped before any effect, and its connection is stopped inside the database.
        one.say("alpha", "second")
        before = one.owner.journal.read().seq
        for call in (one.capture, one.recover, lambda: one.admit(request["attempt"]), lambda: one.bytes(cut),
                     one.owner.flush, lambda: one.owner.prompt("alpha"), lambda: one.owner.checkpoint(self.vault / "x")):
            with self.assertRaises(owners.Fenced):
                call()
        for sql in ("INSERT INTO outbox(id,event) VALUES('x','{}')", "UPDATE inputs SET size=0", "DELETE FROM sealed",
                    "UPDATE attempts SET outcome='accepted'", "INSERT OR IGNORE INTO names VALUES('a','b')"):
            with self.assertRaisesRegex(sqlite3.IntegrityError, owners.FENCED):
                one.owner.db.execute(sql)
            one.owner.db.rollback()
        self.assertEqual((one.owner.journal.read().seq, one.effects()), (before, {"request": 1}))
        self.assertFalse((self.vault / "x").exists())

        # The new owner makes the next transition, once.
        two.establish()
        self.assertEqual(two.recover()["bound"], [])
        self.assertEqual(two.admit(request["attempt"])["state"], "accepted")
        self.assertEqual(two.recover()["outcomes"], {request["candidate"]: "accepted"})
        self.assertEqual(two.capture()["boundaries"], [len(fixture.line("first") + fixture.line("second"))])
        kinds = two.journal()["kinds"]
        self.assertEqual((kinds["CutSealed"], kinds["CutBindingAccepted"], two.effects()), (2, 1, {"admit": 1}))

    @cost("tool")
    def test_two_processes_that_reopen_at_once_do_not_both_get_the_next_generation(self):
        one, _ = self.first()
        one.owner.close()
        stages, results = [fixture.Stage(self.top) for _ in range(4)], []

        def race(stage):
            try:
                results.append(stage.open()["generation"])
                self.stages.append(stage)
            except owners.Held:
                results.append("held")

        threads = [threading.Thread(target=race, args=(stage,)) for stage in stages]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(sorted(map(str, results)), ["2", "held", "held", "held"])
        winner, = (s for s in stages if s.owner)
        winner.establish()
        winner.say("alpha", "second")
        self.assertEqual(len(winner.capture()["cuts"]), 1)

    @cost("tool")
    def test_a_recovery_read_changes_nothing_and_a_new_policy_does_not_send_old_work(self):
        one, cut = self.first()
        with interrupt(one.owner, "after-binding"), self.assertRaises(InterruptedError):
            one.commit("a", "one\n")                            # prepared in custody, never asked of Git
        one.policy()                                            # the policy moves while it waits
        custody = lambda: sha256((self.top / "custody.sqlite").read_bytes()).hexdigest()
        two = self.again(one)
        kept, seq = custody(), two.owner.journal.read().seq
        report = two.inspect()
        self.assertEqual((report["attempts"], len(report["journal"]["unsent"])), ({"unrequested": 1}, 1))
        self.assertEqual((custody() == kept, two.owner.journal.read().seq), (True, seq))   # looking changed nothing
        two.establish()
        said = two.recover()
        # The waiting fact reaches the journal under its own ID. The old intent is not sent under the new policy.
        self.assertEqual((said["prepared"], said["bound"], two.effects()), (1, [], {}))
        self.assertEqual((two.attempts()["outcomes"], two.inspect()["attempts"]), (["superseded"], {"superseded": 1}))
        with self.assertRaisesRegex(events.Gap, "policy changed"):
            two.owner.authorize(cut, capture.Scanner(two.state().policy))
        fresh = two.commit("a", "one\n")                         # a new delivery, under the current policy
        self.assertEqual((fresh["state"], two.effects()), ("accepted", {"request": 1, "admit": 1}))

    @cost("tool")
    def test_a_lease_that_ran_out_stops_its_holder_and_lets_the_next_owner_in(self):
        now = [1000.0]
        one = self.stage()
        one.lease = dict(term=60, clock=lambda: now[0])
        one.create()
        one.say("alpha", "first")
        one.capture()
        two = self.stage()
        two.lease = one.lease
        with self.assertRaises(owners.Held):
            two.open()                                          # within its term a live holder stays
        now[0] += 45
        one.say("alpha", "second")
        one.capture()                                           # working keeps the lease: now until 1105
        now[0] += 45
        with self.assertRaises(owners.Held):
            two.open()
        now[0] += 30                                            # 1120: nobody has taken over yet
        one.say("alpha", "third")
        with self.assertRaises(owners.Stale):
            one.capture()                                       # and still the holder stops by itself
        self.assertEqual((one.owner.held(), one.journal()["kinds"]["CutSealed"]), (True, 2))
        two.open()                                              # no takeover is needed any more
        self.assertEqual((two.owner.generation, one.owner.held()), (2, False))
        two.establish()
        self.assertEqual(two.capture()["boundaries"], [sum(len(fixture.line(t)) for t in ("first", "second", "third"))])
        with self.assertRaises(owners.Fenced):
            one.capture()

    @cost("tool")
    def test_the_owner_is_asked_again_inside_the_writers_lock_before_the_line_moves(self):
        one, _ = self.first()
        request = one.commit("a", "one\n", admit=False)
        two, admit, line = self.stage(), one.shop.authority.admit, one.line()

        def passed(*args, **options):
            two.open(takeover=True)                             # after the adapter's own checks, before Git's lock
            return admit(*args, **options)

        one.shop.authority.admit = passed
        self.assertEqual(one.admit(request["attempt"])["state"], "blocked")
        self.assertEqual((one.line(), one.owner.held()), (line, False))
        with self.assertRaises(owners.Fenced):
            one.book().git.request("commit/x", line["line"], request["candidate"], attempt=capture.opaque())
        # The writer answered the former owner with a refusal. That stands: the new owner asks again on purpose.
        two.establish()
        self.assertEqual((two.recover()["bound"], two.attempts()["outcomes"]), ([], ["refused"]))
        with self.assertRaisesRegex(events.Gap, "refused attempt"):
            two.admit(request["attempt"])
        self.assertEqual(two.retry(request["candidate"], request["attempt"])["state"], "accepted")
        self.assertEqual((two.recover()["outcomes"], two.line()["line"]), ({request["candidate"]: "accepted"}, request["candidate"]))

    @cost("tool")
    def test_an_earlier_refusal_and_a_warning_of_a_missed_original_outlive_the_process(self):
        one, _ = self.first()
        first, second = one.commit("a", "one\n", admit=False), one.commit("b", "two\n", admit=False)
        self.assertEqual([one.admit(r["attempt"])["state"] for r in (first, second)], ["accepted", "stale"])
        one.recover()
        one.say("alpha", "second")

        def fault(where):
            if where == "original":
                raise sqlite3.OperationalError("fixture: the private store is full")

        with patch.object(one.owner, "fault", fault):
            one.capture()                                       # sealed, but its original could not be kept
        two = self.again(one)
        report = two.establish()
        self.assertEqual((report["owed"], report["attempts"], report["originals"].get("unverified")),
                         (1, {"accepted": 1, "refused": 1}, 1))
        two.recover()
        with self.assertRaisesRegex(events.Gap, "refused attempt"):
            two.admit(second["attempt"])                        # still refused: only an explicit retry may follow
        self.assertEqual((two.effects(), two.journal()["kinds"]["CutGitObserved"]), ({}, 2))
        with redirect_stderr(io.StringIO()):
            self.assertIn("1 private original(s) NOT archived yet", " ".join(two.book()._after()))
        two.owner.retry_originals()                             # the unchanged source supplies the exact version
        self.assertEqual((two.inspect()["owed"], two.book()._after()), (0, []))

    @cost("tool")
    def test_establishing_writes_nothing_on_a_lease_that_ran_out_and_is_all_or_nothing(self):
        now = [1000.0]
        one = self.stage()
        one.lease = dict(term=60, clock=lambda: now[0])
        one.create()
        one.say("alpha", "first")
        one.capture()
        request = one.commit("a", "one\n", admit=False)
        one.during("after-boundary", [["admit", request["attempt"]], ["recover"]])   # an outcome to take back later
        made = one.checkpoint(self.vault / "base")
        one.say("alpha", "second")
        with interrupt(one.owner, "before-journal"), self.assertRaises(InterruptedError):
            one.capture()
        one.owner.close()
        self.lose()
        two = self.stage()
        two.lease = one.lease
        two.restore([[str(self.vault / "base"), made["name"]]])
        custody = lambda: sha256((self.top / "custody.sqlite").read_bytes()).hexdigest()
        kept, later = custody(), now[0]
        now[0] += 120                                           # the lease of the reopening has run out
        with self.assertRaises(owners.Stale):
            two.establish()
        self.assertEqual((custody(), two.owner.paused, two.attempts()["outcomes"]), (kept, True, [None]))
        now[0] = later
        with interrupt(two.owner, "established"), self.assertRaises(InterruptedError):
            two.establish()                                     # stopped at the very end
        with self.assertRaises(owners.Paused):
            two.owner.guard()                                   # so it is as paused as it was
        report = two.establish()
        self.assertEqual((report["paused"], two.attempts()["outcomes"], two.owner.guard()), (False, ["accepted"], None))

    @cost("tool")
    def test_custody_that_lost_a_sealed_row_or_holds_a_changed_preparation_is_not_established(self):
        one, first = self.first()
        landed = one.commit("a", "one\n")
        one.recover()
        one.policy()
        one.say("alpha", "second")
        second = [c for c in one.capture()["cuts"] if c != first]
        one.owner.close()
        custody = self.top / "custody.sqlite"

        def change(sql, *values):
            with closing(sqlite3.connect(custody)) as db, db:
                return db.execute(sql, values).fetchall()

        def refused(*codes, **options):
            stage = self.stage()
            with self.assertRaises(owners.Refused) as caught:
                stage.open(**options)
                stage.establish()
            if stage.owner:
                self.assertTrue(stage.owner.paused)
                stage.owner.close()
            self.assertEqual(caught.exception.codes, codes)
            return caught.exception.report

        row, = change("SELECT * FROM sealed WHERE cut=?", first)
        change("DELETE FROM sealed WHERE cut=?", first)        # the cut the landed revision pins
        report = refused("missing-cut", "damaged-preparation")   # and the preparation that pins it is not whole
        self.assertEqual((report["cuts"]["missing"], report["cuts"]["damaged"]), ([first], [landed["candidate"]]))
        # The journal still says under which edition it was sealed, whatever custody has left of it.
        refused("policy-history", policies=one.said["policies"][1:])
        change("INSERT INTO sealed VALUES(?,?,?,?,?,?,?,?)", *row)
        identity, = change("SELECT identity FROM preparations")[0]
        change("UPDATE preparations SET identity=?", "0" * 64)
        self.assertEqual(refused("damaged-preparation")["cuts"]["damaged"], [landed["candidate"]])
        change("UPDATE preparations SET identity=?", identity)
        seal = json.loads(row[5])
        change("UPDATE sealed SET seal=? WHERE cut=?", json.dumps(dict(seal, length=seal["length"] + 1)), first)
        self.assertEqual(refused("missing-cut")["cuts"]["missing"], [first])   # not the cut the journal has
        change("UPDATE sealed SET seal=? WHERE cut=?", row[5], first)
        last = self.again()
        self.assertEqual(last.establish()["cuts"]["verified"], 1 + len(second))

    @cost("tool")
    def test_no_entry_of_the_adapter_or_of_the_originals_writes_before_the_owner_is_asked(self):
        now = [1000.0]
        one = self.stage()
        one.lease = dict(term=60, clock=lambda: now[0])
        one.create()
        one.say("alpha", "first")
        one.capture()
        request = one.commit("a", "one\n", private=True)
        one.say("alpha", "second")

        def fault(where):
            if where == "original":
                raise sqlite3.OperationalError("fixture: the private store is full")

        with patch.object(one.owner, "fault", fault):
            one.capture()                                       # one original is owed
        rows = lambda: [one.owner.db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("attempts", "outbox", "owed", "originals")]
        kept, book = rows(), one.book()
        now[0] += 120                                           # the lease ran out, and nobody has taken over
        for call in (lambda: book.submit_prepared(request["candidate"]), lambda: book.request(request["attempt"]),
                     book.recover, one.owner.retry_originals, lambda: one.commit("b", "two\n")):
            with self.assertRaises(owners.Stale):
                call()
            self.assertEqual(rows(), kept)
        two = self.stage()
        two.lease = one.lease
        two.open()
        with self.assertRaises(owners.Paused):
            two.owner.retry_originals()                         # a paused owner repairs nothing either
        self.assertEqual(rows(), kept)
        for call in (lambda: book.submit_prepared(request["candidate"]), one.owner.retry_originals):
            with self.assertRaises(owners.Fenced):
                call()
        # Past the guard, the database itself refuses, and the adapter says so in the owner's words.
        with patch.object(one.owner, "guard", lambda: None), patch.object(one.owner, "renew", lambda: None):
            for call in (lambda: book.submit_prepared(request["candidate"]), one.owner.retry_originals):
                with self.assertRaises(owners.Fenced):
                    call()
        self.assertEqual(rows(), kept)
        two.establish()
        two.owner.retry_originals()
        self.assertEqual(two.inspect()["owed"], 0)

    @cost("tool")
    def test_another_journal_of_the_same_length_is_refused_before_a_generation_is_taken(self):
        one, _ = self.first()
        one.owner.close()
        elsewhere = self.vault / "elsewhere"
        other = owners.create(elsewhere, one.said["repo"], one.state, policies=one.said["policies"])
        self.addCleanup(other.close)
        (other.providers.claude / "alpha.jsonl").write_bytes(fixture.line("another history"))
        other.reconcile()
        self.assertEqual(other.journal.read().seq, 2)           # as long as the first one's, and not the same events
        other.close()
        (self.top / "journal").rename(self.top / "kept")
        shutil.move(elsewhere / "journal", self.top / "journal")
        with self.assertRaises(owners.Refused) as caught:
            self.stage().open()
        self.assertIn(caught.exception.codes, (("wrong-journal",), ("missing-journal",)))
        shutil.rmtree(self.top / "journal")
        (self.top / "kept").rename(self.top / "journal")
        with closing(sqlite3.connect(self.top / "custody.sqlite")) as db:
            self.assertEqual(db.execute("SELECT generation FROM owner").fetchone()[0], 1)
        self.assertEqual(self.again().owner.generation, 2)
        self.assertEqual(caught.exception.codes, ("wrong-journal",))


class Snapshots(Here):
    @cost("tool")
    def test_a_landing_acknowledged_after_the_boundary_is_taken_back_under_its_own_identity(self):
        one, cut = self.first()
        request = one.commit("a", "one\n", admit=False)
        one.during("after-boundary", [["admit", request["attempt"]], ["recover"]])   # Git accepts while the copy runs
        made = one.checkpoint(self.vault / "base")
        self.assertEqual((made["boundary"]["journal"]["seq"], one.journal()["seq"]), (3, 5))
        one.owner.close()
        self.lose()
        two = self.stage()
        two.restore([[str(self.vault / "base"), made["name"]]])
        self.assertEqual(two.inspect()["attempts"], {"open": 1})  # custody is at the boundary: asked, not answered
        report = two.establish()
        self.assertEqual((len(report["journal"]["adopted"]), report["journal"]["after"]), (1, []))
        said = two.recover()
        self.assertEqual((said["outcomes"], two.effects(), two.attempts()["outcomes"]),
                         ({request["candidate"]: "accepted"}, {}, ["accepted"]))
        kinds = two.journal()["kinds"]
        self.assertEqual((kinds["CutGitObserved"], kinds["CutBindingAccepted"], two.journal()["seq"]), (1, 1, 5))
        self.assertEqual((two.line()["line"], two.bytes(cut)["sha256"]), (request["candidate"], rendered("first")))

    @cost("tool")
    def test_a_snapshot_put_together_from_two_moments_restores_nothing_and_leaves_the_place_empty(self):
        from factory.base.refs import encoded, key
        one, cut = self.first()
        early = one.checkpoint(self.vault / "early")
        one.say("alpha", "second")
        one.capture()
        late = one.checkpoint(self.vault / "late")
        one.owner.close()
        self.lose()
        # The later custody with the earlier journal, under a manifest that is right about every file in it.
        mixed = self.vault / "mixed"
        shutil.copytree(self.vault / "late", mixed)
        shutil.rmtree(mixed / "journal-backup")
        shutil.copytree(self.vault / "early/journal-backup", mixed / "journal-backup")
        old, new = (json.loads((self.vault / n / "manifest.json").read_text()) for n in ("early", "late"))
        swap = lambda doc: [f for f in doc["files"] if f[0].startswith("journal-backup/")]
        doc = dict(new, journal=old["journal"], files=sorted([f for f in new["files"] if f not in swap(new)] + swap(old)))
        (mixed / "manifest.json").write_text(encoded(doc))
        with self.assertRaises(owners.Refused) as caught:
            self.stage().restore([[str(mixed), key(doc)]])
        self.assertEqual(caught.exception.codes, ("journal-behind",))
        self.assertEqual([n for n in (*owners.PROTECTED, "restoring", "checkout") if (self.top / n).exists()], [])
        two = self.stage()                                      # so the right snapshot can follow at once
        two.restore([[str(self.vault / "late"), late["name"]]])
        self.assertEqual((two.establish()["cuts"]["verified"], two.bytes(cut)["sha256"]), (2, rendered("first")))
        self.assertGreater(late["written"], early["written"] - 1)

    @cost("tool")
    def test_an_accepted_loss_keeps_its_stream_from_being_captured_and_the_others_go_on(self):
        one, cut = self.first()
        one.during("after-boundary", [["say", "alpha", "meanwhile"], ["capture"]])
        made = one.checkpoint(self.vault / "base")
        one.owner.close()
        self.lose()
        two = self.stage()
        two.restore([[str(self.vault / "base"), made["name"]]])
        with self.assertRaises(owners.Refused) as caught:
            two.establish()
        after = caught.exception.report["journal"]["after"]
        self.assertEqual((caught.exception.codes, len(after)), (("journal-ahead",), 2))
        report = two.establish(accept_after=after)              # an operator names both
        self.assertEqual((report["paused"], report["journal"]["after"]), (False, after))
        # The journal is ahead on this stream. A new cut of it would be refused there, so none is staged.
        two.say("beta", "another")
        seq = two.journal()["seq"]
        with self.assertRaises(owners.Refused) as caught:
            two.capture()
        self.assertEqual((caught.exception.codes, two.inspect()["journal"]["unsent"], two.journal()["seq"]), (("stream-ahead",), [], seq))
        self.assertEqual(two.bytes(cut)["sha256"], rendered("first"))
        two.source("alpha").unlink()                            # without that source the other stream goes on
        self.assertEqual((len(two.capture()["cuts"]), two.journal()["seq"]), (1, seq + 2))
        three = self.again(two)                                 # and the acceptance is asked for again, by name
        with self.assertRaises(owners.Refused):
            three.establish()
        three.establish(accept_after=after)

    @cost("tool")
    def test_a_chain_is_restored_only_under_the_kept_names_and_in_its_order(self):
        one, _ = self.first()
        base = one.checkpoint(self.vault / "base")
        one.say("alpha", "second")
        one.capture()
        first, other = [str(self.vault / "base"), base["name"]], str(self.vault / "next")
        second = [other, one.checkpoint(other, previous=first)["name"]]
        with interrupt(one.owner, "after-copy"), self.assertRaises(InterruptedError):
            one.checkpoint(self.vault / "torn")
        one.owner.close()
        self.lose()
        for chain, code in (([[str(self.vault / "torn"), base["name"]]], "missing-snapshot"), ([[first[0], "0" * 64]], "wrong-snapshot"),
                            ([[first[0], second[1]]], "wrong-snapshot"), ([second, first], "broken-chain"),
                            ([first, first], "broken-chain"), ([], None)):
            with self.subTest(code=code, links=len(chain)), self.assertRaises(events.Gap) as caught:
                self.stage().restore(chain)
            self.assertEqual(getattr(caught.exception, "codes", (None,)), (code,))
            self.assertFalse((self.top / "custody.sqlite").exists())
        # The earlier one alone is whole. A snapshot that names a later one as its predecessor would go back.
        two = self.stage()
        two.restore([first])
        self.assertEqual(two.establish()["cuts"]["verified"], 1)
        with self.assertRaises(owners.Refused) as caught:
            two.checkpoint(self.vault / "back", previous=second)
        self.assertEqual((caught.exception.codes, (self.vault / "back/manifest.json").exists()), (("broken-chain",), False))
        two.owner.close()
        self.lose()
        three = self.stage()
        three.restore([first, second])                          # each link checked, the last one restored
        self.assertEqual(three.establish()["cuts"]["verified"], 2)

    @cost("tool")
    def test_a_restore_holds_git_against_the_boundary_and_never_goes_over_a_checkout(self):
        from factory.base.refs import encoded, key
        one, _ = self.first()
        landed = [one.commit("a", "one\n")["candidate"]]
        one.recover()
        early = one.checkpoint(self.vault / "early")
        landed.append(one.commit("b", "two\n")["candidate"])
        one.recover()
        late = one.checkpoint(self.vault / "late")
        self.assertEqual(sorted(late["boundary"]["git"].values())[0:0], [])
        self.assertIn(landed[1], late["boundary"]["git"].values())
        one.owner.close()
        doc = json.loads((self.vault / "late/manifest.json").read_text())

        def variant(name, files):
            # A manifest that is right about every file in it, as a keeper's own mistake would make it.
            folder = self.vault / name
            shutil.copytree(self.vault / "late", folder)
            changed = dict(doc, files=files(folder))
            (folder / "manifest.json").write_text(encoded(changed))
            return [str(folder), key(changed)]

        def older(folder):
            shutil.copyfile(self.vault / "early/git.bundle", folder / "git.bundle")
            bundle = json.loads((self.vault / "early/manifest.json").read_text())["files"]
            return sorted([f for f in doc["files"] if f[0] != "git.bundle"] + [f for f in bundle if f[0] == "git.bundle"])

        def none(folder):
            (folder / "git.bundle").unlink()
            return [f for f in doc["files"] if f[0] != "git.bundle"]

        empty = lambda: [n for n in (*owners.PROTECTED, "restoring", "checkout") if (self.top / n).exists()]
        for chain, code in ((variant("older-git", older), "git-behind"), (variant("no-git", none), "wrong-snapshot")):
            self.lose()
            with self.subTest(code=code), self.assertRaises(owners.Refused) as caught:
                self.stage().restore([chain])
            self.assertEqual((caught.exception.codes, empty()), ((code,), []))
        (self.top / "checkout").mkdir()                         # a checkout that is there is never gone over
        with self.assertRaises(owners.Refused) as caught:
            self.stage().restore([[str(self.vault / "late"), late["name"]]])
        self.assertEqual((caught.exception.codes, empty()), (("not-empty",), ["checkout"]))
        (self.top / "checkout").rmdir()
        two = self.stage()
        two.restore([[str(self.vault / "late"), late["name"]]])
        two.establish()
        self.assertEqual((two.line()["line"], sorted(two.recover()["bound"])), (landed[1], sorted(landed)))

    @cost("tool")
    def test_a_stream_whose_writer_was_killed_in_the_middle_of_a_write_is_still_copied_whole(self):
        one, cut = self.first()
        stream = one.owner.db.execute("SELECT stream FROM sealed WHERE cut=?", (cut,)).fetchone()[0]
        index = one.owner.store.stream(stream) / "index.sqlite"
        killed = subprocess.run([sys.executable, "-c", "import os, signal, sqlite3, sys\ndb = sqlite3.connect(sys.argv[1])\n"
                                 "db.execute('PRAGMA cache_size=1')\ndb.execute('BEGIN IMMEDIATE')\n"
                                 "db.execute('CREATE TABLE torn(x)')\n"
                                 "db.executemany('INSERT INTO torn VALUES(?)', [('x' * 3000,)] * 40)\n"
                                 "os.kill(os.getpid(), signal.SIGKILL)", str(index)], env=self.env, umask=0o077)
        self.assertEqual((killed.returncode, index.with_name("index.sqlite-journal").exists()), (-9, True))
        made = one.checkpoint(self.vault / "base")              # the rollback is finished first, then the copy
        one.owner.close()
        self.lose()
        two = self.stage()
        two.restore([[str(self.vault / "base"), made["name"]]])
        self.assertEqual((two.establish()["cuts"]["verified"], two.bytes(cut)["sha256"]), (1, rendered("first")))

    @cost("tool")
    def test_a_copy_that_lacks_a_sealed_cut_gets_no_name_and_a_changed_one_restores_nothing(self):
        one, _ = self.first()

        def spoil(where):
            if where == "after-copy":
                for folder in (self.vault / "bad/archive/trace-cuts/streams").glob("*/cuts"):
                    shutil.rmtree(folder)

        with patch.object(one.owner, "fault", spoil), self.assertRaises(owners.Refused) as caught:
            one.checkpoint(self.vault / "bad")
        self.assertEqual(caught.exception.codes, ("inconsistent-snapshot",))
        self.assertFalse((self.vault / "bad/manifest.json").exists())
        made = one.checkpoint(self.vault / "good")
        one.say("alpha", "second")
        one.capture()

        def spoil_next(where):                                  # the same for one that names a predecessor
            if where == "after-copy":
                for folder in (self.vault / "bad-next/archive/trace-cuts/streams").glob("*/cuts"):
                    shutil.rmtree(folder)

        with patch.object(one.owner, "fault", spoil_next), self.assertRaises(owners.Refused) as caught:
            one.checkpoint(self.vault / "bad-next", previous=[str(self.vault / "good"), made["name"]])
        self.assertEqual((caught.exception.codes, (self.vault / "bad-next/manifest.json").exists()), (("inconsistent-snapshot",), False))
        one.owner.close()
        self.lose()
        copy = self.vault / "good/custody.sqlite"
        data = bytearray(copy.read_bytes())
        data[-1] ^= 1
        copy.write_bytes(bytes(data))
        with self.assertRaises(owners.Refused) as caught:
            self.stage().restore([[str(self.vault / "good"), made["name"]]])
        self.assertEqual((caught.exception.codes, (self.top / "custody.sqlite").exists()), (("damaged-snapshot",), False))


class Transfers(Here):
    """STAND-IN for the archive service: the journal facts of Q101 are made by hand, and nothing is sent anywhere.
    What stays open is a kill around a real performance with a store that outlives the process (Q173, Q175)."""

    # guards: esc-84ee34e0cbbe4a0691d7adaba866a59b
    @cost("tool")
    def test_a_waiting_transfer_gets_its_bytes_only_from_the_established_current_owner(self):
        from factory.services import session_archive as archive, session_archive_store as store
        one, cut = self.first()
        landed = one.commit("a", "one\n")
        prefix = one.book().recover()
        binding, seal = prefix.view.required(landed["candidate"]), one.owner.lookup(cut)
        where = store.Location(capture.opaque(), capture.opaque(), 1, "fixture-sessions")
        target = dict(cut=cut, access="ordinary", purpose="archive", permission=1, descriptor=capture.opaque(),
                      representation=capture.opaque(), encoding="rendered", length=seal.length, digest=seal.digest,
                      destination=where.destination, environment=where.environment, storeGeneration=1, receiptFormat="v1")

        def fact(kind, **values):
            return events.event(kind, capture.opaque(), repo=one.owner.repo, actor={"kind": "unknown"},
                                occurred=capture.now(), **values)

        grant = fact("CutPermission", binding=binding["binding"], target=target, allow=True, authority=capture.opaque())
        request = fact("CutEffectRequested", decision=grant["id"], descriptor=target["descriptor"])
        one.owner.journal.append(grant, request, expect=prefix.head)

        def current(stage):
            return lambda: archive.Authority(stage.owner.journal.read().view, {target["descriptor"]: "ordinary"},
                                             lambda _: False, lambda _: False)

        def subject(stage):
            return archive._subject(stage.owner.journal.read().view, request["id"], where)

        one.source("alpha").unlink()                            # the producer is gone
        two = self.again(one)
        with self.assertRaises(owners.Paused):
            two.owner.book(None, None)                          # nothing leaves a state that is not established
        two.establish()
        seq = two.journal()["seq"]
        view = two.book().recover().view
        self.assertEqual(([e["state"] for e in view.effects()], two.journal()["seq"], two.effects()), (["requested"], seq, {}))
        # The source is read in pieces, and the owner is asked when it opens and around every read.
        with two.book().archive_source(request["id"], current(two), where) as source:
            cursor, pieces = source.reader(subject(two)), []
            while piece := cursor.read(16):
                pieces.append(piece)
            self.assertEqual((sha256(b"".join(pieces)).hexdigest(), source.returned), (rendered("first"), seal.length))
            self.assertGreater(len(pieces), 1)
        with two.book().archive_source(request["id"], current(two), where) as source:
            cursor = source.reader(subject(two))
            self.assertEqual(len(cursor.read(16)), 16)          # a transfer is under way
            three = self.stage()
            three.open(takeover=True)
            for refused in (lambda: cursor.read(16), lambda: source.reader(subject(two)), source.check):
                with self.assertRaises(owners.Fenced):
                    refused()                                   # and gets no further byte from the former owner
            self.assertEqual(source.returned, 16)
        with self.assertRaises(owners.Fenced):
            two.book().archive_source(request["id"], current(two), where)
        with self.assertRaises(owners.Paused):
            three.owner.book(None, None)                        # nor from the next one before it is established
        three.establish()
        three.policy()                                          # the policy moves while the transfer waits
        with self.assertRaisesRegex(events.Gap, "policy changed"):
            three.book().archive_source(request["id"], current(three), where)
        self.assertEqual(three.journal()["seq"], seq)


if __name__ == "__main__":
    unittest.main()
