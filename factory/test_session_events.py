"""Invented session events. No service, production journal, identity or log input."""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import tomllib
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.services import dark_box, session_events as cuts, session_journal
from cost_tier import cost


def ref(n):
    return f"{n:032x}"


REPO, REVISION = ref(500), "a" * 40
WHEN = "2026-12-27T00:00:00.000Z"
VISIBLE = b"made up\n"
DIGEST = hashlib.sha256(VISIBLE).hexdigest()


def say(n, kind, **facts):
    return cuts.event(kind, ref(n), repo=REPO, occurred=WHEN, actor={"kind": "unknown"}, **facts)


def turn(n, stream, boundary=1, generation=1, **prior):
    return [say(n, "CutObserved", session=ref(2000 + stream), stream=ref(stream), generation=generation, source=ref(1000 + n),
                boundary=boundary, **prior),
            say(n + 1, "CutSealed", observation=ref(n), normalizer=ref(201), redaction=ref(202),
                decisions=ref(203), length=len(VISIBLE), digest=DIGEST)]


def association():
    pins = [dict(cut=ref(2), activity=ref(41), basis="ambiguous", authors=[ref(61), ref(62)]),
            dict(cut=ref(4), childOf=ref(2), activity=ref(42), basis="unknown", authors=[])]
    return [*turn(1, 11), *turn(3, 12), say(5, "CutBindingPrepared", revision=REVISION, change=ref(40),
                                           attempt=ref(31), pins=pins),
            say(6, "CutGitObserved", revision=REVISION, attempt=ref(31), landing="c"*40, line="b"*40, outcome="accepted")]


def binding():
    rows = association()
    return [*rows, *cuts.replay(REPO, rows).joins()]


def target(n, permission, **fields):
    return dict({"cut": ref(2), "access": "ordinary", "purpose": "archive", "permission": permission,
                 "descriptor": ref(300+n), "representation": ref(5000), "encoding": "rendered",
                 "length": len(VISIBLE), "digest": DIGEST, "destination": ref(71), "environment": ref(81),
                 "storeGeneration": 1, "receiptFormat": "v1"}, **fields)


def request(n, accepted, where, **prior):
    return [say(n, "CutPermission", binding=accepted, target=where, allow=True, authority=ref(600+n), **prior),
            say(n+1, "CutEffectRequested", decision=ref(n), descriptor=where["descriptor"])]


def attempt(n, req, where, result="performed", **prior):
    return say(n, "CutEffectAttempted", request=ref(req), descriptor=where["descriptor"], result=result, **prior)


def receipt(n, req, tried, where, observed="verified"):
    return say(n, "CutReceipt", request=ref(req), attempt=ref(tried), target=where, observed=observed)


def location(where):
    return tuple(where[k] for k in ("destination", "environment", "storeGeneration", "access", "representation"))


def readback(stores, n, req, tried, where):
    """Test adapter only. A read of the exact fixture location, outside replay."""
    body = stores.get(location(where))
    if body is None:
        return receipt(n, req, tried, where, "absent")
    matches = len(body) == where["length"] and hashlib.sha256(body).hexdigest() == where["digest"]
    return receipt(n, req, tried, where, "verified" if matches else "mismatch")


def relocated(stores=None):
    """A legacy transfer, a held-back fixture receipt and a reused alias with a new store generation."""
    start = binding()
    accepted = start[-1]["id"]
    old = target(20, 1, receiptFormat="legacy-v1", destination=ref(70))
    fixture = target(25, 2)
    private = target(28, 3, storeGeneration=2)
    if stores is None:
        stores = {}
    stores[location(old)] = stores[location(fixture)] = VISIBLE
    return [*start, *request(20, accepted, old), attempt(22, 21, old, "refused"),
            attempt(23, 21, old, previous=ref(22)), readback(stores, 24, 21, 23, old),
            *request(25, accepted, fixture, previous=ref(20)), attempt(27, 26, fixture),
            *request(28, accepted, private, previous=ref(25)), readback(stores, 30, 26, 27, fixture)]


class SessionEvents(unittest.TestCase):
    def test_git_outcomes_in_either_order_recover_exact_pins_and_keep_ambiguity(self):
        rows = association()
        join, = cuts.replay(REPO, rows).joins()
        rows[-2:] = reversed(rows[-2:])
        before = cuts.replay(REPO, rows)
        self.assertEqual(list(before.joins()), [join])
        with self.assertRaises(cuts.Gap):
            before.required(REVISION)
        view = cuts.replay(REPO, [*rows, join, join, *turn(7, 11, 2, previous=ref(2))])
        self.assertEqual(view.heads, {ref(11): ref(8), ref(12): ref(4)})
        self.assertFalse(list(view.joins()))
        a, b = view.required(REVISION)["pins"]
        self.assertEqual((a["cut"], b["cut"], b["childOf"]), (ref(2), ref(4), ref(2)))
        self.assertEqual((a["basis"], a["authors"], b["authors"]), ("ambiguous", [ref(61), ref(62)], []))
        self.assertEqual(view.cut(a["cut"])["digest"], view.cut(b["cut"])["digest"])
        self.assertNotEqual(view.cut(a["cut"])["session"], view.cut(b["cut"])["session"])
        self.assertNotEqual(view.cut(a["cut"])["source"], view.cut(b["cut"])["source"])
        rows[-2] = say(6, "CutGitObserved", revision=REVISION, attempt=ref(31), outcome="refused")
        self.assertFalse(list(cuts.replay(REPO, rows).joins()))
        with self.assertRaises(cuts.Invalid):
            cuts.replay(REPO, [*rows, join])
        rows[-2]["data"]["revision"] = "d"*40
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, rows)

    def test_recovery_joins_a_revision_once_and_does_not_choose_between_different_pins(self):
        rows = association()
        prep, git = deepcopy(rows[-2:])
        prep["id"], git["id"] = ref(7), ref(8)
        prep["data"]["attempt"] = git["data"]["attempt"] = ref(32)
        git["data"]["outcome"] = "satisfied"
        for order in ([*rows, prep, git], [*rows[:4], git, prep, *rows[-2:]]):
            joins = list(cuts.replay(REPO, order).joins())
            self.assertEqual(len(joins), 1)
            bound = cuts.replay(REPO, [*order, *joins]).required(REVISION)
            self.assertEqual((bound["outcome"], bound["line"]), ("accepted", "b"*40))
        prep["data"]["pins"][0]["activity"] = ref(81)
        with self.assertRaises(cuts.Conflict):
            list(cuts.replay(REPO, [*rows, prep, git]).joins())

    def test_a_gap_accounts_for_a_missing_generation(self):
        gap = say(9, "CutGap", stream=ref(11), generation=1, reason="missing")
        view = cuts.replay(REPO, [gap, *turn(1, 11, generation=2)])
        self.assertEqual(view.heads, {ref(11): ref(2)})
        later = say(10, "CutGap", stream=ref(11), generation=2, previous=ref(2), reason="unreadable")
        self.assertFalse(cuts.replay(REPO, [*turn(1, 11), later, *turn(3, 11, generation=3, previous=ref(2))]).gaps)

    def test_gaps_stop_a_seal_and_stale_writers_cannot_move_the_head(self):
        old = turn(1, 11)
        next_turn = turn(3, 11, 2, previous=ref(2))
        with self.assertRaises(cuts.Gap):
            cuts.replay(REPO, next_turn)
        gap = say(9, "CutGap", stream=ref(11), generation=1, reason="unreadable", previous=ref(2))
        missing = [*old, next_turn[0], gap]
        self.assertEqual(cuts.replay(REPO, missing).gaps, {ref(11): ref(9)})
        with self.assertRaises(cuts.Gap):
            cuts.replay(REPO, [*missing, next_turn[1]])
        successor = turn(5, 11, generation=2, previous=ref(2))
        self.assertFalse(cuts.replay(REPO, [*missing, *successor]).gaps)
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, [*old, *next_turn, *successor])
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, [*old, *turn(3, 11, 1, previous=ref(2))])
        next_turn[0]["data"]["session"] = ref(812)
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, [*old, *next_turn])

    def test_closed_fields_exact_envelopes_and_no_previous_body_in_a_turn(self):
        rows = association()
        for where, change in [(0, {"body": "invented"}), (0, {"stream": "unapproved"}),
                              (1, {"length": True}), (4, {"path": "private"}), (5, {"reason": "invented"})]:
            copy = deepcopy(rows)
            copy[where]["data"].update(change)
            with self.assertRaises(cuts.Invalid):
                cuts.replay(REPO, copy)
        for change in [dict(actor={"kind": "person"}), dict(inputs=[]), dict(version=True), dict(extra="unknown")]:
            with self.assertRaises(cuts.Invalid):
                cuts.replay(REPO, [rows[0], dict(rows[1], **change)])
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, [*rows, dict(rows[0], occurred="2026-12-27T00:00:01.000Z")])
        many = [r for i in range(80) for r in turn(100+i*2, 11, 2+i, previous=ref(99+i*2 if i else 2))]
        view = cuts.replay(REPO, [*rows[:2], *many])
        self.assertEqual(view.heads[ref(11)], ref(259))
        self.assertLess(len(cuts._encode(many[-2:])) - len(cuts._encode(many[:2])), 4)
        with patch.object(cuts, "LIMIT", 2), self.assertRaises(cuts.Gap):
            cuts.replay(REPO, rows)
        with self.assertRaises(cuts.Invalid), session_journal.rehearsal("not an opaque reference"):
            self.fail("a destination is not a repository")

    def test_an_old_or_wrong_target_cannot_verify_a_new_operation(self):
        rows = relocated()
        view = cuts.replay(REPO, rows)
        effect, = view.effects()
        where = effect["target"]
        self.assertEqual(view.stale, {ref(30)})
        self.assertEqual((effect["request"], where["storeGeneration"], effect["state"]), (ref(29), 2, "requested"))
        rows.append(attempt(31, 29, where))
        for field, wrong in dict(cut=ref(4), access="raw", purpose="read", permission=2, descriptor=ref(325),
                                 representation=ref(90), length=1, digest="2"*64, destination=ref(70),
                                 environment=ref(82), storeGeneration=1, receiptFormat="legacy-v1").items():
            with self.subTest(field=field), self.assertRaises(cuts.Conflict):
                cuts.replay(REPO, [*rows, receipt(32, 29, 31, {**where, field: wrong})])
        rows.append(receipt(32, 29, 31, where))
        confirmed = cuts.replay(REPO, rows)
        self.assertEqual(list(confirmed.effects()), [])
        self.assertEqual(confirmed.verification(where), ref(32))
        self.assertIsNone(confirmed.verification(dict(where, environment=ref(82))))
        self.assertIsNone(confirmed.verification(target(25, 2)))
        rows.append(say(33, "CutCorrected", receipt=ref(32), reason="wrong-object"))
        self.assertEqual(cuts.replay(REPO, rows).status(ref(2), "ordinary"), "corrected")
        rows.extend([attempt(34, 29, where, previous=ref(31)), receipt(35, 29, 34, where)])
        self.assertFalse(list(cuts.replay(REPO, rows).effects()))
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, [*rows, receipt(35, 29, 34, where, "absent")])

    def test_a_candidate_does_not_authorize_a_public_read_or_a_raw_copy(self):
        start = binding()
        accepted = start[-1]["id"]
        stage = target(50, 1, access="public", purpose="candidate", encoding="release", representation=ref(91))
        rows = [*start, *request(50, accepted, stage), attempt(52, 51, stage)]
        self.assertEqual(cuts.replay(REPO, rows).status(ref(2), "public", "candidate"), "performed")
        rows.append(receipt(53, 51, 52, stage))
        staged = cuts.replay(REPO, rows)
        self.assertEqual(staged.status(ref(2), "public", "candidate"), "verified")
        self.assertEqual(staged.status(ref(2), "public", "read"), "unauthorized")
        read = dict(stage, permission=2, purpose="read", descriptor=ref(92))
        rows.extend(request(54, accepted, read, previous=ref(50)))
        view = cuts.replay(REPO, rows)
        self.assertEqual(view.status(ref(2), "raw"), "unauthorized")
        self.assertEqual(view.status(ref(2), "ordinary"), "unauthorized")
        self.assertEqual(view.status(ref(2), "public", "read"), "requested")
        self.assertEqual(list(view.effects())[0]["target"]["purpose"], "read")
        with self.assertRaises(cuts.Invalid):
            cuts.replay(REPO, [*rows, *request(56, accepted, dict(read, access="raw", permission=1, descriptor=ref(93)))])
        self.assertEqual(cuts.replay(REPO, [*rows, attempt(56, 55, read), receipt(57, 55, 56, read)]).status(
            ref(2), "public", "read"), "verified")

    def test_a_withdrawal_is_terminal_even_without_a_prior_grant(self):
        start = binding()
        accepted = start[-1]["id"]
        where = target(40, 1)
        old = [*start, *request(40, accepted, where)]
        closed = say(42, "CutWithdrawn", cut=ref(2), access="ordinary", permission=2, previous=ref(40), authority=ref(642))
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, [*old, closed, *request(43, accepted, target(43, 3), previous=ref(42))])
        before = say(45, "CutWithdrawn", cut=ref(2), access="ordinary", permission=1, authority=ref(645))
        view = cuts.replay(REPO, [*start, before])
        self.assertEqual(view.status(ref(2), "ordinary"), "withdrawn")
        self.assertEqual(view.status(ref(2), "raw"), "unauthorized")
        with self.assertRaises(cuts.Conflict):
            cuts.replay(REPO, [*start, before, *request(46, accepted, target(46, 2), previous=ref(45))])

    def test_revising_an_earlier_cut_moves_neither_its_binding_nor_the_head(self):
        revised = say(17, "CutRevised", revises=ref(2), normalizer=ref(201), redaction=ref(211),
                      decisions=ref(212), length=len(VISIBLE), digest=DIGEST)
        rows = [*binding(), *turn(9, 11, 2, previous=ref(2)), revised]
        view = cuts.replay(REPO, rows)
        self.assertEqual(view.heads[ref(11)], ref(10))
        self.assertEqual(view.required(REVISION)["pins"][0]["cut"], ref(2))
        self.assertEqual(view.cut(ref(17))["source"], view.cut(ref(2))["source"])
        self.assertNotEqual(view.cut(ref(17))["decisions"], view.cut(ref(2))["decisions"])
        self.assertEqual(view.status(ref(17), "ordinary"), "unauthorized")
        with self.assertRaises(cuts.Invalid):
            cuts.replay(REPO, [*rows, *request(60, view.bindings[REVISION], target(60, 1, cut=ref(17)))])

    @cost("tool")
    @unittest.skipUnless(os.environ.get("ITL") or shutil.which("itl"), "needs itl work")
    def test_exact_receipts_survive_journal_replay_without_a_second_send(self):
        with session_journal.rehearsal(REPO) as journal:
            folder = journal._work._directory
            actual = subprocess.check_output([journal._work._program, "work", "kinds"], cwd=folder,
                                             env=session_journal._environment(folder.parent), timeout=5)
            self.assertEqual({entry["kind"] for entry in json.loads(actual)["kinds"]}, set(cuts.DECLARATIONS))
            stores = {}
            rows = relocated(stores)
            prefix = journal.append(*rows)
            self.assertEqual(journal.append(*rows).head, prefix.head)
            self.assertEqual(prefix.view.stale, {ref(30)})
            target_now = next(prefix.view.effects())["target"]
            self.assertEqual(list(stores.values()), [VISIBLE, VISIBLE])
            self.assertNotIn(location(target_now), stores)
            self.assertIsNone(prefix.view.verification(target_now))
            tried = [attempt(31, 29, target_now), readback(stores, 32, 29, 31, target_now)]
            absent = journal.append(*tried, expect=prefix.head)
            self.assertEqual(next(absent.view.effects())["state"], "absent")
            stores[location(target_now)] = VISIBLE
            retry = [attempt(33, 29, target_now, previous=ref(31)), attempt(34, 29, target_now, previous=ref(33))]
            done = readback(stores, 35, 29, 34, target_now)
            verified = journal.append(*retry, done, expect=absent.head)
            self.assertFalse(list(verified.view.effects()))
            self.assertEqual(verified.view.verification(target_now), ref(35))
            with self.assertRaises(cuts.Conflict):
                journal.append(receipt(35, 29, 34, target_now, "mismatch"))
            self.assertEqual(verified.head, journal.read().head)
            withdrawn = say(36, "CutWithdrawn", cut=ref(2), access="ordinary", permission=4,
                            previous=ref(28), authority=ref(636))
            delayed = readback(stores, 37, 29, 33, target_now)
            closed = journal.append(withdrawn, delayed, done)
            self.assertEqual(closed.view.status(ref(2), "ordinary"), "withdrawn")
            self.assertEqual(closed.view.stale, {ref(30), ref(37)})
            self.assertIsNone(closed.view.verification(target_now))
            self.assertFalse(list(closed.view.effects()))
            with session_journal.rehearsal(REPO) as restored:
                with self.assertRaises(cuts.Invalid):
                    restored.restore(prefix.export()[:-1], prefix.digest())
                for invalid in (b"not json", b"[]", b"{}", b'{"events":null}'):
                    with self.subTest(invalid=invalid), self.assertRaises(cuts.Invalid):
                        restored.restore(invalid, hashlib.sha256(invalid).hexdigest())
                copied = restored.restore(prefix.export(), prefix.digest())
                self.assertEqual(copied.digest(), prefix.digest())
                again = restored.append(*tried, *retry, done)
                self.assertEqual(again.digest(), verified.digest())
                self.assertFalse(list(again.view.effects()))
                self.assertEqual(restored.append(withdrawn, delayed, done).digest(), closed.digest())

    # guards: esc-20f1971f19e84b7ebae078540c62b4ed
    @cost("tool")
    @unittest.skipUnless(os.environ.get("ITL") or shutil.which("itl"), "needs itl work")
    def test_a_racing_seal_is_fenced_and_only_the_declared_fields_enter_itl(self):
        with session_journal.rehearsal(REPO) as journal:
            work = journal._work
            first = journal.append(*binding())
            # Quiescent, unpacked test prefix only. The original Git repository and identity stay put.
            root = work._directory.parent
            journal_dir, = (root / "state/itl/repositories").iterdir()
            copy = root / "restored"
            # ITL checks every level. mkdir(parents=True) leaves intermediate modes to the shell.
            dest = root
            for part in (copy.name, "state", "itl", "repositories", journal_dir.name):
                dest = dest / part
                dest.mkdir(mode=0o700)
            for file in ("home", "ends", "events"):
                with (journal_dir / file).open("rb") as source, open(
                        dest / file, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as output:
                    shutil.copyfileobj(source, output)
            barrier = threading.Barrier(2, timeout=4)
            apply = work.apply

            def together(*changes, **options):
                barrier.wait()
                return apply(*changes, **options)

            def advance(n):
                try:
                    journal.append(*turn(n, 11, 2, previous=ref(2)), expect=first.head)
                    return True
                except cuts.Conflict:
                    return False

            with patch.object(work, "apply", together), ThreadPoolExecutor(max_workers=2) as pool:
                self.assertCountEqual(pool.map(advance, [71, 73]), [True, False])
            after = journal.read()
            self.assertEqual(after.seq, first.seq + 2)
            recovered = json.loads(subprocess.check_output(
                [work._program, "work", "ask"], cwd=work._directory, env=session_journal._environment(copy),
                input=b'{"questions":[{"list":{"limit":100}}]}', timeout=5))
            self.assertEqual((recovered["head"], recovered["seq"]), (first.head, first.seq))
            self.assertEqual([row["event"] for row in recovered["answers"][0]["events"]], list(first.view.events.values()))
            self.assertIn(after.view.heads[ref(11)], {ref(72), ref(74)})
            self.assertEqual(first.view.required(REVISION), after.view.required(REVISION))
            with self.assertRaises(cuts.Gap):
                journal.append(*turn(87, 11, 3, previous=ref(86)))
            bad = turn(90, 20)[0]
            bad["data"]["body"] = "unapproved"
            with self.assertRaises(cuts.Invalid):
                journal.append(bad)
            with self.assertRaises(dark_box.client().WorkError):
                work.apply({"record": bad})
            self.assertEqual(journal.read().head, after.head)

    @cost("tool")
    @unittest.skipUnless(os.environ.get("ITL") or shutil.which("itl"), "needs itl work")
    def test_existing_landing_reader_keeps_its_two_files_and_old_events(self):
        from factory.services import dark_run
        itl = dark_box.client()
        program = dark_box.program()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = dict(session_journal._environment(root), ITL=program)
            with patch.dict(os.environ, env, clear=True):
                dark_box.prepare(root)
                work = dark_box.open_journal(root, "landing-fixture")
                schema = subprocess.check_output([program, "work", "kinds"], cwd=root / "repo", env=dark_box.own(root))
                actual = {row["kind"] for row in json.loads(schema)["kinds"]}
                self.assertEqual([f.name for f in dark_box.KINDS], ["landings.toml", "dark-run.toml"])
                expected = set().union(*(tomllib.loads(f.read_text()) for f in dark_box.KINDS)) - {"schema"}
                self.assertEqual(actual, expected)
                self.assertTrue(actual.isdisjoint(cuts.DECLARATIONS))
                oid = "3"*40
                changes = dark_box.from_journal(oid, dict(kind="CommitLanded", submission="sample", attempt="one",
                                                          before="2"*40, candidate=REVISION, after=REVISION))
                for kind, data in (("FollowUpDecided", dict(line=REVISION, follows=1)),
                                   ("LogsNeeded", dict(line=REVISION, logs=[dict(session="sample", log=DIGEST)]))):
                    changes.append(itl.record(kind, kind, 1, "landing/sample", data, actor=itl.UNKNOWN, inputs=["landed/"+oid]))
                changes.append(itl.record("archived", "LogsArchived", 1, "landing/sample", dict(occurrences=["fixture"]),
                                          actor=itl.UNKNOWN, inputs=["LogsNeeded"]))
                work.apply(*changes)
                answers, _, _ = dark_run.answers(work)
                self.assertEqual(answers["uploads"][oid]["answer"]["logs"], [["sample", DIGEST]])
                with self.assertRaises(itl.WorkError):
                    work.apply({"record": turn(1, 11)[0]})
