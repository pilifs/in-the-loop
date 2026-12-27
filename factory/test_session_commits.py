"""Isolated commit rehearsal. All provider and writer inputs are invented."""
from contextlib import closing
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.places import scratch
from factory.base.refs import LINE, WriterError
from factory.services import session_capture as capture
from factory.services import dark_box, session_events as events, session_journal, session_redaction as redaction
from capture_store import ProviderPrefix
from cost_tier import cost
import trace_cut


def line(**data):
    return (json.dumps(data) + "\n").encode()


def say(text):
    return line(type="user", message=dict(role="user", content=text))


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def identifier(n):
    return str(uuid.UUID(int=n))


class Fixture(unittest.TestCase):
    def setUp(self):
        top = Path(self.enterContext(scratch("fixture-")))
        env = session_journal._environment(top)
        env.update(ITL=dark_box.program(), ITL_UNDER_TEST="1")
        env["PATH"] += os.pathsep + str(Path(shutil.which("jj")).parent)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        script = Path(__file__).resolve().parents[1] / "llm-dlc/tools/artifacts.py"
        listing = subprocess.check_output([sys.executable, str(script), "list", "--json"], cwd=top, timeout=5)
        self.assertTrue(json.loads(listing) == [])
        policy = redaction.Policy(capture.opaque(), capture.opaque(), (), "", secrets.token_bytes(32),
                                  frozenset(), frozenset())
        self.state = redaction.State(policy, frozenset(), frozenset())
        self.owner = self.enterContext(capture.rehearsal(lambda: self.state, excluded={identifier(9)}))
        self.clients = self.owner.providers
        self.main = put(self.clients.claude / "alpha.jsonl", say("first"))

    def codex(self, n, folder, **more):
        data = line(type="session_meta", payload=dict(cwd=str(folder), id=identifier(n), **more))
        return put(self.clients.codex / "2026/12/01" / f"rollout-demo-{identifier(n)}.jsonl",
                   data + line(type="event_msg", payload=dict(type="user_message", message="example")))

    def child(self):
        return put(self.clients.claude / "alpha/subagents/child.jsonl", say("child"))

    def interrupt(self, point, error=InterruptedError):
        def fault(when):
            if when == point:
                raise error("fixture interruption")
        return patch.object(self.owner, "fault", fault)


class ProviderCuts(Fixture):
    @cost("tool")
    def test_census_ignores_hooks_and_keeps_helpers_and_outputs_private(self):
        self.child()
        put(self.clients.claude / "alpha/tool-results/example.txt", b"tool output")
        self.codex(1, self.owner.workspace)
        self.codex(2, self.owner.workspace, session_id=identifier(1))
        self.codex(3, self.owner.workspace / ".scratch")
        self.codex(4, self.owner.top / "another")
        self.codex(9, self.owner.workspace)
        self.assertEqual(self.owner.coverage(), {"unseen": 5})
        sealed = self.owner.reconcile()
        self.assertCountEqual([s.role for s in sealed], ["main", "child", "main"])
        self.assertEqual(self.owner.coverage(), {"covered": 5})
        self.assertEqual(self.owner.journal.read().seq, 6)
        self.assertEqual(len(self.owner.reconcile(producer="alpha")), 2)
        self.owner.prompt(identifier(1))
        self.assertEqual(len(self.owner.reconcile(producer="alpha")), 3)
        self.assertEqual(len(self.owner.reconcile(producer="alpha", clock=10**11)), 2)
        self.main.write_bytes(say("first") + say("silent end"))
        self.assertEqual(self.owner.coverage()["changed"], 1)
        self.owner.reconcile()
        self.assertEqual(self.owner.coverage(), {"covered": 5})

    @cost("tool")
    def test_antigravity_child_and_disappearing_child(self):
        with closing(sqlite3.connect(self.clients.agy / "conversation_summaries.db")) as db:
            db.execute("CREATE TABLE conversation_summaries(conversation_id, workspace_uris, parent_conversation_id)")
            db.execute("CREATE TABLE conversation_parents(conversation_id, parent_id)")
            for n in (1, 2, 3):
                if n == 3:
                    db.execute("INSERT INTO conversation_parents VALUES(?,?)", (identifier(n), identifier(1)))
                else:
                    db.execute("INSERT INTO conversation_summaries VALUES(?,?,?)",
                               (identifier(n), json.dumps([self.owner.workspace.as_uri()]), identifier(1) if n == 2 else None))
                logs = self.clients.agy / "brain" / identifier(n) / ".system_generated/logs"
                path = put(logs / "transcript_full.jsonl",
                           line(step_index=0, type="USER_INPUT", source="USER_EXPLICIT", content="sample"))
            db.commit()
        sealed = self.owner.reconcile(producer=identifier(1))
        self.assertCountEqual([s.role for s in sealed], ["main", "child", "child"])
        path.unlink()
        with self.assertRaises(events.Gap):
            self.owner.reconcile(producer=identifier(1))

    @cost("tool")
    def test_unhooked_child_is_required_and_an_interior_edit_rotates_the_generation(self):
        child = self.child()
        sealed = self.owner.reconcile(producer="alpha")
        original = next(s.seal for s in sealed if s.role == "main")
        before = self.main.stat()
        self.main.write_bytes(say("other"))
        os.utime(self.main, ns=(before.st_atime_ns, before.st_mtime_ns))
        self.assertEqual(self.main.stat().st_size, before.st_size)
        self.assertEqual(self.owner.coverage()["changed"], 1)
        next_cut = next(s.seal for s in self.owner.reconcile() if s.role == "main")
        self.assertEqual((next_cut.generation, next_cut.previous), (2, original.cut))
        self.assertNotEqual(next_cut.digest, original.digest)
        self.main.write_bytes(b"{")
        with self.assertRaisesRegex(events.Gap, "truncated"):
            self.owner.reconcile()
        self.main.write_bytes(say("other"))
        self.assertEqual(next(s.seal for s in self.owner.reconcile() if s.role == "main"), next_cut)
        self.main.write_bytes(b"{")
        child.unlink()
        self.assertEqual(self.owner.coverage(), {"missing": 1, "truncated": 1})
        with self.assertRaises(events.Gap):
            self.owner.reconcile(producer="alpha")

    @cost("tool")
    def test_pending_tail_replay_resumption_and_new_policy_preserve_the_original(self):
        self.main.write_bytes(say("first") + b'{"ty')
        first, = self.owner.reconcile()
        self.assertEqual(first.seal.boundary, len(say("first")))
        self.assertEqual(self.owner.reconcile(), (first,))
        self.assertEqual(self.owner.work["scans"], 0)
        self.main.write_bytes(say("first") + say("next"))
        second, = self.owner.reconcile()
        self.assertEqual(second.seal.previous, first.seal.cut)
        self.assertEqual(self.owner.work["scans"], 1)
        self.assertEqual(self.owner.work["originalRead"], len(say("next")) - len(b'{"ty'))
        self.state = replace(self.state, policy=replace(self.state.policy, edition=capture.opaque()))
        revised, = self.owner.reconcile()
        self.assertEqual(revised.seal.revises, second.seal.cut)
        self.assertEqual(self.owner.journal.read().view.heads[first.seal.stream], second.seal.cut)
        self.main.unlink()
        body = self.owner.verify(first.seal.cut, materialize=True)
        self.assertEqual(body, trace_cut.serialize(json.loads(say("first"))).encode())
        self.state = replace(self.state, withdrawn=frozenset({second.seal.cut}))
        with self.assertRaises(events.Gap):
            self.owner.authorize(revised.seal.cut, capture.Scanner(self.state.policy))

    @cost("tool")
    def test_a_failed_batch_never_leaves_an_earlier_observation_for_redelivery(self):
        moved = replace(self.state, policy=replace(self.state.policy, edition=capture.opaque()))
        with patch.object(self.owner, "current", side_effect=[self.state, moved]), self.assertRaises(events.Gap):
            self.owner.reconcile()
        self.child().write_bytes(b"{")
        with self.assertRaisesRegex(events.Gap, "complete"):
            self.owner.reconcile(producer="alpha")
        self.owner.flush()
        for table in ("outbox", "sealed", "inputs"):
            self.assertEqual(self.owner.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)
        self.assertEqual(self.owner.journal.read().seq, 0)

    @cost("tool")
    def test_delivery_survives_either_side_of_the_journal_write(self):
        for n, point in enumerate(("before-journal", "after-journal"), 1):
            self.main.write_bytes(self.main.read_bytes() + say(point))
            with self.interrupt(point), self.assertRaises(InterruptedError):
                self.owner.reconcile()
            self.owner.flush()
            self.owner.reconcile()
            self.assertEqual(self.owner.journal.read().seq, 2 * n)

    @cost("tool")
    def test_offline_prefix_reads_only_its_explicit_record_and_never_enrolls(self):
        raw = say("checkpoint")
        path = put(self.clients.offline / "fixture.jsonl", raw + b"incomplete later data")
        put(self.clients.offline / "other.jsonl", say("other"))
        prefix = ProviderPrefix(path, "offline", "offline/pi/one", "pi", len(raw), sha256(raw).hexdigest(),
                                "0" * 64, 1, "1" * 64, lambda rows, cursor: rows, lambda: None)
        before = self.owner.offline(prefix)
        path.write_bytes(raw + say("later"))
        self.assertEqual(self.owner.offline(prefix), before)
        self.assertEqual(self.owner.journal.read().seq, 0)
        self.assertEqual(self.owner.coverage(), {"unseen": 1})
        self.assertEqual([s.session for s in self.owner.reconcile()], ["alpha"])
        with self.assertRaises(events.Gap):
            self.owner.reconcile(producer="offline")


class CommitFixture(Fixture):
    def setUp(self):
        super().setUp()
        from factory.session_commit_fixture import Checkout, environment
        self.enterContext(patch.dict(os.environ, environment(self.owner), clear=True))
        script = Path(__file__).resolve().parents[1] / "llm-dlc/tools/artifacts.py"
        empty = subprocess.check_output([sys.executable, str(script), "list", "--json"], cwd=self.owner.top, timeout=5)
        self.assertTrue(json.loads(empty) == [])
        self.shop = Checkout(self.owner)
        self.git, self.book = self.shop.authority, self.shop.book

    def paths(self, revision):
        return self.git.call("ls-tree", "-r", "--name-only", revision).decode().splitlines()

    def plain(self, changes=None, **options):
        snapshot = self.shop.snapshot(changes or {"a": b"edit\n"})
        return self.book.prepare(snapshot, "alpha", **options)


class Preparation(CommitFixture):
    @cost("tool")
    def test_private_selection_survives_a_later_edit_and_does_not_grant_publication(self):
        beta = put(self.clients.claude / "beta.jsonl", say("second"))
        self.child()
        self.owner.prompt("beta")
        snapshot = self.shop.snapshot({"a": b"original\n", "b": b"held\n"})
        (self.shop.root / "a").write_bytes(b"later\n")
        request = self.book.prepare(snapshot, "alpha", only=["a"], private=True)
        rev = request["candidate"]
        self.assertEqual(self.paths(rev), ["a", "handwritten.md"])
        self.assertEqual(self.git.call("show", rev + ":a"), b"original\n")
        self.assertEqual((self.shop.root / "a").read_bytes(), b"later\n")
        self.assertEqual(self.git.ref(LINE), self.shop.base)
        details = self.book.details(rev)
        self.assertEqual(details["maker"], "alpha")
        self.assertEqual([x[0] for x in details["links"]], ["alpha", "beta"])
        self.assertEqual(len(details["pins"]), 3)
        view = self.owner.journal.read().view
        self.assertFalse(view.bindings or view.permissions)
        self.assertNotIn("alpha", json.dumps(view.events))
        self.assertNotIn("beta", json.dumps(view.events))
        with self.assertRaises(events.Gap):
            self.book.admit(request["attempt"])
        beta.unlink()
        self.assertEqual(self.book.request(request["attempt"]), request)

    @cost("tool")
    def test_a_plain_commit_needs_the_child_and_protected_maker_evidence(self):
        self.child()
        request = self.plain()
        revision = request["candidate"]
        detail = self.book.details(revision)
        self.assertEqual(self.paths(revision), ["a", "handwritten.md"])
        self.assertEqual(detail["origin"]["snapshot"], detail["origin"]["source"])
        self.assertEqual(detail["maker"], "alpha")
        child = next(p["cut"] for p in detail["pins"] if "childOf" in p)
        self.owner.db.execute("DELETE FROM sealed WHERE cut=?", (child,))
        self.owner.db.commit()
        answer, _ = self.book.admit(request["attempt"])
        self.assertEqual(answer["state"], "blocked")
        self.assertEqual(self.git.ref(LINE), self.shop.base)
        self.assertFalse(self.owner.journal.read().view.bindings)

    @cost("tool")
    def test_rewrite_retains_both_exact_occurrences_and_refuses_an_unbound_trailer(self):
        first = self.plain(private=True)
        one = first["candidate"]
        description = self.git.call("show", "-s", "--format=%B", one).decode()
        self.main.write_bytes(self.main.read_bytes() + say("second"))
        with self.assertRaises(WriterError):
            self.plain({"a": b"rewrite"}, message=description)
        second = self.plain({"a": b"rewrite"}, message=description, carry=one)
        detail = self.book.details(second["candidate"])
        self.assertEqual(len(detail["links"]), 2)
        self.assertEqual(detail["retained"], self.book.details(one)["pins"])
        self.assertEqual(self.book.admit(second["attempt"])[0]["evidence"]["integrity"]["bindings"], 2)
        self.assertFalse(self.git.ancestor(one, second["candidate"]))

    @cost("tool")
    def test_a_missed_original_warns_without_reversing_git_and_a_retry_does_not_duplicate(self):
        with self.interrupt("original", OSError):
            request = self.plain()
            with patch.object(sys, "stderr") as log:
                log.write.side_effect = OSError
                accepted, warnings = self.book.admit(request["attempt"])
        self.assertEqual((accepted["state"], len(warnings)), ("accepted", 1))
        self.assertIn("NOT archived", warnings[0])
        self.assertEqual(self.owner.coverage()["owed"], 1)
        self.main.write_bytes(self.main.read_bytes() + say("continued"))
        prior, warnings = self.book.admit(request["attempt"])
        self.assertEqual(prior["descriptor"], accepted["descriptor"])
        self.assertFalse(warnings)
        self.assertEqual(self.owner.coverage(), {"changed": 1})

    @cost("tool")
    def test_admission_keeps_file_and_policy_checks(self):
        request = self.plain({".env": b"only a fixture\n"})
        self.assertEqual(self.book.admit(request["attempt"])[0]["state"], "blocked")
        snapshot = self.shop.snapshot({"a": b"edit\n"})
        request = self.book.prepare(snapshot, "alpha")
        self.main.write_bytes(self.main.read_bytes() + say("late"))
        self.assertEqual(self.book.prepare(snapshot, "alpha"), request)
        self.state = replace(self.state, policy=replace(self.state.policy, edition=capture.opaque()))
        self.assertEqual(self.book.admit(request["attempt"])[0]["state"], "blocked")
        self.assertEqual(self.git.ref(LINE), self.shop.base)
        new = self.book.prepare(snapshot, "alpha")
        self.assertEqual(request["submission"], new["submission"])
        self.assertEqual(self.book.admit(new["attempt"])[0]["state"], "accepted")
        view = self.book.recover().view
        self.assertEqual(set(view.bindings), {new["candidate"]})
        self.assertEqual(view.events[view.git[request["attempt"]]]["data"]["outcome"], "refused")


class Recovery(CommitFixture):
    @cost("tool")
    def test_both_sides_of_preparation_leave_no_false_landing(self):
        with self.interrupt("before-binding"), self.assertRaises(InterruptedError):
            self.plain()
        self.assertFalse(self.book.recover().view.prepared)
        for point in ("after-binding", "after-request"):
            with self.interrupt(point), self.assertRaises(InterruptedError):
                self.plain({point: b"fixture\n"}, private=True)
            prefix = self.book.recover()
            self.assertFalse(prefix.view.git or prefix.view.bindings)
            self.assertEqual(self.book.recover().head, prefix.head)
        self.assertEqual(len(prefix.view.prepared), 2)
        self.assertEqual(self.git.ref(LINE), self.shop.base)

    @cost("tool")
    def test_recover_a_merge_and_all_parents_after_the_producer_is_gone(self):
        from factory.services.session_commits import Commits
        from factory.landing.commit_writer import Authority
        left = self.plain({"left": b"first\n"}, private=True)["candidate"]
        self.main.write_bytes(self.main.read_bytes() + say("second"))
        right = self.plain({"right": b"second\n"}, private=True)["candidate"]
        snapshot = self.shop.snapshot({"right": b"second\n"}, parents=[left, right])
        req = self.book.prepare(snapshot, "alpha")
        rev = req["candidate"]
        self.assertEqual(self.paths(rev), ["handwritten.md", "left", "right"])
        self.assertEqual(req["parents"], [left, right])
        # The two private parents have not been admitted. Submit the whole reachability
        # range against the actual base, as an integrator would.
        req = self.book.submit_prepared(rev)
        with self.interrupt("before-admission"), self.assertRaises(InterruptedError):
            self.book.admit(req["attempt"])
        self.assertFalse(self.book.recover().view.bindings)
        with self.interrupt("after-admission"), self.assertRaises(InterruptedError):
            self.book.admit(req["attempt"])
        self.assertEqual(self.git.ref(LINE), rev)
        self.assertFalse(self.owner.journal.read().view.bindings)
        shutil.rmtree(self.clients.root)
        with closing(sqlite3.connect(self.owner.top / "custody.sqlite")) as db, patch.object(self.owner, "db", db):
            db.row_factory = sqlite3.Row
            reader = Commits(self.owner, Authority(self.shop.root), self.shop.services)
            for point in ("before-outcome", "before-join", "after-join"):
                with self.interrupt(point), self.assertRaises(InterruptedError):
                    reader.recover()
            prefix = reader.recover()
            self.assertEqual(set(prefix.view.bindings), {left, right, rev})
            self.assertEqual(prefix.view.required(rev)["outcome"], "accepted")
            for commit in (left, right):
                bound = prefix.view.required(commit)
                self.assertEqual((bound["outcome"], bound["line"]), ("satisfied", rev))
                self.assertEqual(bound["pins"], reader.details(commit)["pins"])
            first = prefix.view.required(left)["pins"][0]["cut"]
            second = prefix.view.required(right)["pins"][0]["cut"]
            self.assertNotEqual(first, second)
            self.assertEqual(self.owner.verify(first, materialize=True), trace_cut.serialize(json.loads(say("first"))).encode())
            self.assertEqual(reader.recover().head, prefix.head)

    @cost("tool")
    def test_refused_retried_and_satisfied_are_not_three_landings(self):
        req = self.plain()
        rev, attempt = req["candidate"], req["attempt"]
        seal = self.book.details(rev)["pins"][0]["cut"]
        row = self.owner.db.execute("SELECT * FROM sealed WHERE cut=?", (seal,)).fetchone()
        path = self.owner.store.stream(row["stream"]) / "cuts" / row["descriptor"]
        path.rename(path.with_suffix(".held"))
        try:
            self.assertEqual(self.book.admit(attempt)[0]["state"], "blocked")
            view = self.book.recover().view
            self.assertEqual(view.events[view.git[attempt]]["data"]["outcome"], "refused")
            self.assertFalse(view.bindings)
        finally:
            path.with_suffix(".held").rename(path)
        new = self.book.submit_prepared(rev, replaces=attempt)["attempt"]
        accepted, _ = self.book.admit(new)
        self.assertEqual(accepted["state"], "accepted")
        before = self.book.recover().view
        self.assertEqual(before.required(rev)["attempt"], new)
        again = self.book.submit_prepared(rev)["attempt"]
        self.assertEqual(self.book.admit(again)[0]["state"], "satisfied")
        result = self.book.recover()
        self.assertEqual(result.view.events[result.view.git[again]]["data"]["outcome"], "satisfied")
        self.assertEqual(result.view.bindings, before.bindings)
        self.assertEqual(self.book.admit(new)[0]["descriptor"], accepted["descriptor"])
        self.assertEqual(self.book.recover().head, result.head)

    @cost("tool")
    def test_only_a_separate_verified_archive_request_can_restore_this_occurrence(self):
        from io import BytesIO
        from factory.services import session_archive as archive, session_archive_store as store
        req = self.plain()
        self.book.admit(req["attempt"])
        prefix = self.book.recover()
        binding = prefix.view.required(req["candidate"])
        self.assertFalse(prefix.view.permissions or list(prefix.view.effects()))
        cut = binding["pins"][0]["cut"]
        seal = self.owner.lookup(cut)
        layout = store.Layout(*(store.Location(capture.opaque(), capture.opaque(), 1, "fixture-" + role)
                                for role in ("sessions", "originals", "restricted", "public")))
        where = layout.sessions
        target = dict(cut=cut, access="ordinary", purpose="archive", permission=1, descriptor=capture.opaque(),
                      representation=capture.opaque(), encoding="rendered", length=seal.length, digest=seal.digest,
                      destination=where.destination, environment=where.environment, storeGeneration=1, receiptFormat="v1")

        def fact(kind, **values):
            return events.event(kind, capture.opaque(), repo=self.owner.repo, actor={"kind":"unknown"},
                                occurred=capture.now(), **values)

        grant = fact("CutPermission", binding=binding["binding"], target=target, allow=True, authority=capture.opaque())
        request = fact("CutEffectRequested", decision=grant["id"], descriptor=target["descriptor"])
        prefix = self.owner.journal.append(grant, request, expect=prefix.head)
        def current():
            return archive.Authority(prefix.view, {target["descriptor"]: "ordinary"}, lambda _: False, lambda _: False)

        origin = self.enterContext(store.rehearsal(layout))
        from factory.services.session_archive_source import Writer
        writer = Writer(layout, origin, origin.reader, origin.writer, current)
        lease = writer.claim(30)
        self.main.unlink()
        with self.book.archive_source(request["id"], current, where) as source:
            ack = writer.perform(request["id"], source, lease, attempt=capture.opaque(), receipt=capture.opaque(),
                                 occurred=capture.now())
        prefix = self.owner.journal.append(*ack, expect=prefix.head)
        output = BytesIO()
        writer.restore(request["id"], output)
        self.assertEqual((output.tell(), sha256(output.getvalue()).hexdigest()), (seal.length, seal.digest))
        with self.assertRaises(events.Gap):
            self.book.archive_source(request["id"], current, where)
        self.assertFalse(list(self.book.recover().view.effects()))
        self.assertFalse(writer.perform(request["id"], None, lease, attempt=capture.opaque(), receipt=capture.opaque(),
                                        occurred=capture.now()))
        self.assertEqual(prefix.head, self.book.recover().head)

    def branches(self, stale):
        side = self.plain({"side": b"one\n"})
        main = self.plain({"main": b"two\n"})
        self.assertEqual(self.book.admit(main["attempt"])[0]["state"], "accepted")
        if stale:
            self.assertEqual(self.book.admit(side["attempt"])[0]["state"], "stale")
        snapshot = self.shop.snapshot({"side": b"one\n"}, parents=[main["candidate"], side["candidate"]])
        merge = self.book.prepare(snapshot, "alpha")
        return side, main, merge

    # guards: esc-b18a6d3e22f34aa59e2ebd1bac89d118
    @cost("tool")
    def test_merge_uses_one_eligibility_rule_for_an_open_or_stale_parent(self):
        side, main, merge = self.branches(stale=False)
        self.assertEqual(self.book.admit(merge["attempt"])[0]["state"], "accepted")
        # The ordinary request can get its own, different answer after the merge.
        self.assertEqual(self.book.admit(side["attempt"])[0]["state"], "stale")
        view = self.book.recover().view
        self.assertEqual(view.events[view.git[side["attempt"]]]["data"]["outcome"], "refused")
        self.assertEqual(set(view.bindings), {r["candidate"] for r in (main, merge, side)})
        self.assertEqual(view.required(side["candidate"])["outcome"], "satisfied")
        self.assertEqual(view.required(merge["candidate"])["outcome"], "accepted")

    # guards: esc-b18a6d3e22f34aa59e2ebd1bac89d118
    @cost("tool")
    def test_a_stale_parent_blocks_the_merge_before_its_refusal_reaches_itl(self):
        side, main, merge = self.branches(stale=True)
        self.assertTrue(self.git.record.answer_to(side["attempt"]))
        self.assertEqual(self.book.admit(merge["attempt"])[0]["state"], "blocked")
        self.assertEqual(self.git.ref(LINE), main["candidate"])
        self.assertEqual(set(self.book.recover().view.bindings), {main["candidate"]})

    def interrupted_policy(self, when):
        snapshot = self.shop.snapshot({"early": b"old\n"})
        with self.interrupt(when), self.assertRaises(InterruptedError):
            self.book.prepare(snapshot, "alpha")
        old = self.owner.db.execute("SELECT * FROM attempts").fetchone()
        self.state = replace(self.state, policy=replace(self.state.policy, edition=capture.opaque()))
        fresh = self.plain({"later": b"new\n"})
        self.assertEqual(self.book.admit(fresh["attempt"])[0]["state"], "accepted")
        view = self.book.recover().view
        self.assertEqual(set(view.bindings), {fresh["candidate"]})
        return snapshot, old, fresh

    # guards: esc-db1e2ae9ccf64844a807480e3c18eae0
    @cost("tool")
    def test_policy_change_separates_unsent_work_from_a_lost_writer_reply(self):
        snapshot, old, fresh = self.interrupted_policy("after-binding")
        with self.assertRaises(WriterError):
            self.git.saved_attempt(old["id"])
        new = self.book.prepare(snapshot, "alpha")
        self.assertNotEqual(new["attempt"], old["id"])
        self.assertEqual(self.git.ref(LINE), fresh["candidate"])

    # guards: esc-db1e2ae9ccf64844a807480e3c18eae0
    @cost("tool")
    def test_policy_change_can_replay_a_recorded_request_but_cannot_authorize_it(self):
        snapshot, old, fresh = self.interrupted_policy("after-request")
        self.assertEqual(self.book.prepare(snapshot, "alpha"), self.git.saved_attempt(old["id"]))
        self.assertEqual(self.book.admit(old["id"])[0]["state"], "stale")
        self.state = replace(self.state, policy=replace(self.state.policy, edition=capture.opaque()))
        self.assertEqual(self.book.request(fresh["attempt"]), fresh)
        self.assertEqual(self.book.prepare(self.book.details(fresh["candidate"])["origin"]["snapshot"], "alpha"),
                         fresh)
        self.assertEqual(set(self.book.recover().view.bindings), {fresh["candidate"]})
