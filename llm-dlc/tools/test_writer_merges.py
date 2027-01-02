"""Producer admission rehearsals against disposable jj and writer authorities."""
import contextlib
import hashlib
import io
import json
import subprocess
from pathlib import Path
import sys
import unittest
from unittest import mock

from factory.landing import commit_writer
from factory.landing import merge_resolution
from factory.landing import landing_record
from factory.briefs import queue_state
import run_common
from factory.briefs import single_run
from factory.older import sync
from factory.older.sync_commands import writer
import test_commit_writer
import trace_publication
from factory.landing import writer_workspace
from factory.landing import writer_commit
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401



def snapshot(start, count):
    logs = {}
    for n in range(start, start + count):
        digest = hashlib.sha256(str(n).encode()).hexdigest()
        logs[digest] = {"cutId": str(n), "stream": "s", "generation": 1, "bytes": 12, "url": None}
    return {"session_id": "s", "ended": str(start + count), "log": {"sha256": digest}, "logs": logs}


def refused(f):
    """What was asked to land and turned away, and the word for why."""
    return [(row["data"]["submission"], row["data"]["reason"]) for row in f.authority.record.read()["records"] if row["kind"] == "LandingRefused"]


class Merges(unittest.TestCase):
    @cost("tool")
    def test_mailbox_clearance_survives_the_writer_checks_only_while_current(self):
        import os
        from engine.python import itl_work as itl
        from factory.base import pairing, person
        from factory.services import pair_merges, pair_moves
        from factory.services.pairs import Pairs

        f = self.set_writer()
        top = Path(f.tmp.name)
        self.enterContext(mock.patch.dict(os.environ, XDG_STATE_HOME=str(top/"work-state"), ITL_HOOKS="off"))
        incoming = f.commit("Add the reviewed introduction", {"docs/intro.md": "Intro\n"})
        f.jj("new", f.base)
        kinds = f.root / ".itl/events"
        kinds.mkdir(parents=True, exist_ok=True)
        source = Path(__file__).resolve().parents[2] / ".itl/events/pairs.toml"
        (kinds/"pairs.toml").write_bytes(source.read_bytes())
        for args in (["init"], ["kinds", "update", "--by", "service:pairs-test"]):
            subprocess.run(["itl", "work", *args], cwd=f.root, check=True, capture_output=True)

        self.enterContext(mock.patch.object(pairing, "location", side_effect=lambda path: path.name))
        self.enterContext(mock.patch.object(pair_moves, "ready"))
        self.enterContext(mock.patch.object(pair_moves, "verify_scope"))
        self.enterContext(mock.patch.object(pair_merges, "holds"))
        note = top / "verdict"
        note.write_text("Verified the isolated change.")
        watcher = Pairs(f.root, actor=itl.agent("codex", "watcher"))
        watcher.join("Watch", "watcher", "Desk", "duty")
        with mock.patch.object(person, "at_terminal", return_value=True):
            pair_merges.configure(Pairs(f.root, actor=itl.PERSON), "auto", "Watch")
        for name, role in (("Maker", "worker"), ("Peer", "reviewer")):
            path = f.root / name
            path.mkdir()
            editor = Pairs(path, actor=itl.agent("codex", name))
            editor.join(name, role, "Album", "first")
            editor.status("handoff" if role == "worker" else "reviewed", "first", incoming, f.base,
                          note, clear=role == "reviewer")

        def land(sha, *options, **kwargs):
            return f.cli("land-candidate", sha, *options)

        service = f.commit("Service advanced", {"docs/service.md": "Service\n"})
        f.send("service", service)
        with mock.patch.object(person, "actor", return_value=watcher.actor):
            landed = pair_merges.process(watcher, land)
        self.assertEqual(landed["parents"], [service])
        self.assertNotEqual(landed["after"], incoming)
        self.assertEqual(landed["pairReplay"]["original"], incoming)
        self.assertIsNone(pair_merges.process(watcher, self.fail))

    @cost("tool")
    def test_a_late_watcher_refusal_leaves_the_actual_writer_line_unchanged(self):
        f = self.set_writer()
        incoming = f.commit("Review", {"docs/read.md": "read\n"})
        f.jj("new", f.base)
        check = mock.Mock(side_effect=[None, "The watcher setting changed."])
        result = writer_workspace.land_candidate(sync.services(), f.authority, incoming,
                                                 pair_request="e"*64, pair_fence=check)
        self.assertEqual(result["state"], "blocked")
        self.assertEqual(check.call_count, 2)
        self.assertEqual(f.authority.ref(commit_writer.LINE), f.base)

    @cost("tool")
    def test_watcher_forward_then_clean_replay_has_one_parent_and_one_receipt(self):
        from factory.services import pair_merges, pair_evidence, dispatch_line, pair_moves
        from factory.commands import changes
        f = self.set_writer()
        first = f.commit("Reviewed head", {"one": "first\n"})
        f.jj("new", f.base)
        f.commit("Other work", {"two": "second\n"})
        second = f.commit("Keep this message", {"three": "third\n"})
        f.jj("new", f.base)
        request = "d"*64
        with (mock.patch.object(pair_merges, "fence", return_value=None) as guard,
              mock.patch.object(writer_workspace, "merge_candidate", side_effect=AssertionError("unexpected merge"))):
            landed = f.cli("land-candidate", first, "--pair-request", request)
            self.assertEqual(landed["after"], first)
            self.assertGreaterEqual(guard.call_count, 2)
            for call in guard.call_args_list:
                self.assertEqual(call.args[1:], (request, first, f.base))
            replay = f.cli("land-candidate", second, "--pair-request", request)
            after = replay["after"]
            self.assertNotEqual(after, second)
            self.assertFalse(f.authority.ancestor(second, after))
            self.assertEqual(f.authority.call("rev-parse", after+"^^").decode().strip(), first)
            self.assertEqual(f.authority.call("log", "--format=%s", first+".."+after).splitlines(),
                             [b"Keep this message", b"Other work"])
            self.assertEqual(f.authority.call("show", after+":one"), b"first\n")
            self.assertEqual(f.authority.call("show", after+":three"), b"third\n")
            self.assertEqual(f.cli("land-candidate", second, "--pair-request", request)["after"], after)
        result, = pair_evidence.writer(f.authority, [second]).results
        self.assertEqual((result.state, result.incoming, result.after), ("accepted", second, after))
        self.assertTrue(pair_moves.incorporated(f.root, second, after))
        with mock.patch.object(dispatch_line, "repository", return_value=f.root):
            self.assertEqual(dispatch_line.missing(None, [second], strict=True), [])
            self.assertEqual(dispatch_line.replay(None, second, after), (after, first))
            self.assertIsNone(dispatch_line.replay(None, second, first))
            old = f.authority.ref(commit_writer.JOURNAL)
            with mock.patch.object(dispatch_line, "JOURNAL", f.base):
                self.assertEqual(dispatch_line.missing(None, [second], strict=True), [second])
            self.assertEqual(f.authority.ref(commit_writer.JOURNAL), old)
        with mock.patch.object(changes, "ROOT", f.root):
            self.assertEqual(changes.show(second).data["landedAs"], after)
        self.assertEqual(f.authority.ref(commit_writer.LINE), after)

    @cost("tool")
    def test_moving_service_line_rebuilds_only_the_disposable_replay(self):
        f = self.set_writer()
        incoming = f.commit("Reviewed", {"one": "one\n"})
        f.jj("new", f.base)
        old = f.commit("Other work", {"other": "two\n"})
        service = f.commit("Service", {"projection": "three\n"})
        f.send("earlier", old)
        original, seen = writer.Evidence.evaluate, []

        def race(check, request, satisfied):
            if request["submission"].startswith("land-candidate/"):
                seen.append(request)
                if len(seen) == 1:
                    f.send("service", service, expected=old)
            return original(check, request, satisfied)

        with mock.patch.object(writer.Evidence, "evaluate", race):
            result = writer_workspace.land_candidate(sync.services(), f.authority, incoming,
                                                     pair_request="d"*64, pair_fence=lambda *a, **kw: None)
        self.assertEqual([r["before"] for r in seen], [old, service])
        self.assertEqual(result["parents"], [service])
        self.assertEqual(result["predecessor"], seen[0]["attempt"])
        self.assertEqual(result["pairReplay"]["original"], incoming)
        self.assertFalse(f.jj("log", "--no-graph", "-r", "visible_heads() & " + seen[0]["candidate"], "-T", "commit_id"))
        self.assertEqual(f.authority.call("show", result["after"]+":projection"), b"three\n")

    @cost("tool")
    def test_pair_conflict_never_moves_the_line_or_creates_a_resolution_workspace(self):
        f = self.set_writer()
        incoming = f.commit("One claim", {"shared": "first\n"})
        f.jj("new", f.base)
        other = f.commit("Another claim", {"shared": "second\n"})
        f.send("service", other)
        with mock.patch.object(writer_workspace, "_resolution", side_effect=AssertionError("automatic resolution")):
            with self.assertRaisesRegex(commit_writer.WriterError, "Conflicting changes.*shared"):
                writer_workspace.land_candidate(sync.services(), f.authority, incoming,
                                                pair_request="e"*64, pair_fence=lambda *_: None)
        self.assertEqual(f.authority.ref(commit_writer.LINE), other)
        self.assertIsNone(f.authority.receipt("land-candidate/" + incoming))

    @cost("tool")
    def test_automatic_fault_record_exception_preserves_protected_paths_and_prior_evidence(self):
        from factory.services import pair_merges
        f = self.set_writer()
        name = "esc-" + "a"*32
        path = "llm-dlc/regressions/" + name + ".json"
        record = dict(id=name, symptom="Loss", evidence="Test", next="Review", stage="review", paths=["part"])
        valid = f.commit("A fault", {path: json.dumps(record)})
        pair_merges.ordinary_paths(f.root, f.base, valid)
        for file, content in [(path, json.dumps(dict(record, next="New"))), ("CLAUDE.md", "Rules"),
                              ("llm-dlc/regressions/esc-" + "c"*32 + ".json", "{}"), (".claude/settings.json", "{}")]:
            f.jj("new", valid)
            changed = f.commit("Protected", {file: content})
            with self.assertRaisesRegex(pair_merges.Problem, "protected"):
                pair_merges.ordinary_paths(f.root, f.base, changed)

    def test_replaying_a_landing_stops_at_a_reopened_resolution_workspace(self):
        head = "a" * 40
        name = writer_workspace.RESOLUTION_PREFIX + head
        authority = mock.Mock(root=Path("/checkout"))
        folder = Path("/checkout-" + name)
        receipt = {"state": "accepted", "after": "b" * 40}
        with (mock.patch.object(run_common, "workspaces", return_value={name: folder}),
              mock.patch.object(run_common, "working_parents", side_effect=[[head], AssertionError("revisited")]),
              mock.patch.object(writer_workspace, "_retire_resolution", return_value=receipt)):
            writer_workspace._retire_settled(authority, head, receipt)

    def test_cut_only_entries_and_acknowledgments_survive_a_manifest_join(self):
        one, two = snapshot(0, 359), snapshot(1, 360)
        merged = trace_publication.union(one, two)
        self.assertEqual(len(merged["logs"]), 361)
        self.assertEqual(json.loads(merge_resolution.merged_manifest("", json.dumps(one), json.dumps(two))), merged)
        frozen = json.loads(json.dumps(one))
        digest = next(iter(one["logs"]))
        frozen["logs"][digest]["url"] = "published"
        joined = trace_publication.reconcile(one, frozen, two, lambda *_: "published")
        self.assertEqual(len(joined["logs"]), 361)
        self.assertEqual(joined["logs"][digest]["url"], "published")
        for field in trace_publication.CUT_FACTS:
            other = json.loads(json.dumps(two))
            other["logs"][next(iter(two["logs"]))][field] = "different"
            self.assertIsNone(trace_publication.union(one, other))

        # The line settles which cut stands for bytes that both sides sealed. Nothing else may differ.
        digest = next(iter(two["logs"]))
        again = json.loads(json.dumps(two))
        again["logs"][digest].update(cutId="again", generation=2)
        cut = lambda side: [side["logs"][digest][field] for field in trace_publication.CUT_FACTS]
        for bound, stands in ((one["logs"], one), (again["logs"], again), ({}, again)):
            for sides in ((one, again), (again, one)):
                self.assertEqual(cut(trace_publication.union(*sides, bound=bound)), cut(stands))
        for field in ("stream", "bytes"):
            other = json.loads(json.dumps(again))
            other["logs"][digest][field] = "different"
            self.assertIsNone(trace_publication.union(one, other, bound=one["logs"]))
        # A competing cut must not hide a missing or contradictory descriptor.
        broken = json.loads(json.dumps(one))
        broken["logs"][digest]["generation"] += 1
        self.assertIsNone(trace_publication.union(broken, again, bound=one["logs"]))
        del broken["logs"][digest]["generation"]
        self.assertIsNone(trace_publication.union(again, broken, bound=again["logs"]))

        # When the main log is unchanged, a subagent can be sealed again.
        # Its pointer includes the cut fields too. Only those fields may differ.
        def subagent(side):
            return {**two, "logs": {**two["logs"], digest: side["logs"][digest]}, "subagents": [
                {"agent": "worker", "log": {"sha256": digest, **side["logs"][digest]}, "turns": 1}]}

        first, second = subagent(one), subagent(again)
        # On the line, a pointer can already name a later cut than the inventory.
        later = json.loads(json.dumps(first))
        later["subagents"][0]["log"]["cutId"] = "later"
        for sides in ((first, second), (second, first), (later, second), (second, later)):
            self.assertIsNone(trace_publication.union(*sides))
            result = trace_publication.union(*sides, bound=one["logs"])
            self.assertEqual(result["subagents"], first["subagents"])
            self.assertEqual(cut(result), cut(one))
        second["subagents"][0]["turns"] = 2
        self.assertIsNone(trace_publication.union(first, second, bound=one["logs"]))

        # A stored cut can be rendered by a second workspace. Only its own
        # exact prefix can explain a difference in the derived file list.
        checker = mock.Mock(producer_root=Path("/project-side"))
        checker.s.state.without_home.side_effect = str
        current = snapshot(0, 1)
        current["log"]["cutId"] = "c" * 64
        current.update(workspace="/project", files_touched=["/project-side/sub/file.py", "other.py"])
        old = {**current, "files_touched": ["other.py", "sub/file.py"]}
        for a, b in ((current, old), (old, current)):
            joined = writer_commit._join_manifests(checker, a, b)
            self.assertEqual(joined["files_touched"], current["files_touched"])
        for change in ({"files_touched": ["file.py", "other.py"]}, {"stats": {"turns": 5}},
                       {"log": {**old["log"], "cutId": "d" * 64}}, {"workspace": "/elsewhere"}):
            self.assertIsNone(writer_commit._join_manifests(checker, current, {**old, **change}))
        checker.producer_root = Path("/project-other")
        self.assertIsNone(writer_commit._join_manifests(checker, current, old))

    def set_writer(self):
        fixture = test_commit_writer.Writer()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        self.addCleanup(fixture.doCleanups)
        line = subprocess.check_output(["git", "rev-parse", commit_writer.LINE], cwd=fixture.root, text=True)
        self.assertEqual(line.strip(), fixture.base)
        return fixture

    def check_integrations(self, fixture, *expected):
        rows = [r for r in fixture.authority.record.read()["records"] if "integration" in r]
        self.assertEqual([r["integration"] for r in rows], [
            dict(version=1, incoming=head, resolutions=resolutions, generated=generated, candidate=candidate)
            for head, resolutions, generated, candidate in expected])
        for row in rows:
            self.assertEqual(row["kind"], "LandingRequested")
            self.assertNotIn("origin", row)
            self.assertNotIn("integration", row["data"])
            self.assertEqual(row["data"]["candidate"], row["integration"]["candidate"])
            self.assertNotIn("integration", fixture.authority.read(row["data"]["request"])[0])

    @cost("tool")
    def test_two_parent_producer_survives_a_stale_merge_and_lost_acknowledgment(self):
        f = self.set_writer()
        left = f.commit("Private one", {"one": "left"})
        f.jj("new", f.base)
        right = f.commit("Private two", {"two": "right"})
        f.jj("new", left, right)
        incoming = f.commit("Producer merge", {"three": "joined"})
        f.jj("new", f.base)
        earlier = f.commit("Earlier line", {"earlier": "line"})
        advanced = f.commit("Advance during preview", {"other": "update"})
        projection = f.commit("Projection", {"metrics": "update"})
        f.jj("new", earlier)
        f.send("earlier", earlier)
        state = lambda: (f.authority.call("for-each-ref", "refs/itl"), f.jj("log", "--no-graph", "-r", "visible_heads()", "-T", "commit_id"))
        before = state()
        preview = f.cli("land-candidate", incoming, "--dry-run")
        self.assertEqual((preview["state"], preview["integrity"]["errors"]), ("planned", 0))
        self.assertEqual(state(), before)
        f.authority.set_mode("paused")
        with self.assertRaisesRegex(commit_writer.WriterError, "paused"):
            writer_workspace.land_candidate(sync.services(), f.authority, incoming, dry_run=True)
        f.authority.set_mode("active")
        rehearse = writer_workspace._rehearse
        checked = []

        def move(services, authority, old, candidate, folder):
            integrity = rehearse(services, authority, old, candidate, folder)
            checked.append(old)
            if len(checked) == 1:
                f.send("advance", advanced, expected=earlier)
            return integrity

        with mock.patch.object(writer_workspace, "_rehearse", move):
            preview = f.cli("land-candidate", incoming, "--dry-run")
        self.assertEqual(checked, [earlier, advanced])
        self.assertEqual(preview["before"], advanced)
        self.assertIsNone(f.authority.receipt(preview["submission"]))
        original = writer.Evidence.evaluate
        seen = []

        def race(check, request, satisfied):
            if request["submission"].startswith("land-candidate/"):
                seen.append(request)
                if len(seen) == 1:
                    f.send("projection", projection, expected=advanced)
            return original(check, request, satisfied)

        with mock.patch.object(writer.Evidence, "evaluate", race):
            result = f.cli("land-candidate", incoming)
        self.assertNotEqual(seen[0]["candidate"], incoming)
        self.assertEqual(result["parents"], [projection, incoming])
        self.assertEqual(result["predecessor"], seen[0]["attempt"])
        self.assertEqual(result["evidence"]["integrity"]["errors"], 0)
        self.assertEqual(f.authority.saved_attempt(seen[0]["attempt"]), seen[0])
        self.assertFalse(f.jj("log", "--no-graph", "-r", "visible_heads() & " + seen[0]["candidate"], "-T", "commit_id"))
        self.assertEqual(run_common.working_parents(f.root), [result["after"]])
        self.assertEqual(f.cli("land-candidate", incoming)["descriptor"], result["descriptor"])
        # A direct descendant of the current tip fast-forwards without a redundant triangle merge.
        fast = f.commit("Direct follow-up", {"four": "ff"})
        f.jj("new", result["after"])
        ff = f.cli("land-candidate", fast)
        self.assertEqual(ff["after"], fast)
        self.assertEqual(ff["parents"], [result["after"]])
        self.assertEqual(run_common.working_parents(f.root), [fast])
        self.check_integrations(f, (incoming, [], True, seen[0]["candidate"]),
                                (incoming, [], True, result["after"]), (fast, [], False, fast))

    @cost("tool")
    def test_watcher_keeps_both_sentences_while_line_and_producer_move_independently(self):
        f = self.set_writer()
        page = "guide.md"
        costs = merge_resolution.COSTS
        base = f.commit("Setup", {page: "Pin. Retry.\n", costs: "old\n",
            "verification/test-costs/baseline.json.gz": "fixture",
            "lib/tools/test_costs.py": "from pathlib import Path\nimport sys\nPath(sys.argv[-1]).write_text('both')\n"})
        line = f.commit("Rebuild", {page: "Rebuild. Retry.\n", costs: "left\n"})
        f.send("line", line)
        side = f.root.parent / "producer"
        f.jj("workspace", "add", "--name", "producer", "-r", base, str(side))
        (side / page).write_text("Pin. Retry timeouts.\n")
        (side / costs).write_text("right\n")
        writer_workspace.jj(side, "commit", "-m", "Timeout", snapshot=True)
        incoming, = run_common.working_parents(side)
        flag = "--prepare-on-conflict"
        result = f.cli("land-candidate", "producer", flag, status=1)
        self.assertEqual((result["state"], result["before"], result["incoming"]), ("needs-resolution", line, incoming))
        self.assertEqual(refused(f), [("land-candidate/" + incoming, "conflict")])
        self.assertEqual(result["settledByRule"], [costs])
        self.assertEqual(result["pendingGenerated"], [])
        self.assertEqual([row.split()[-1] for row in result["conflicts"][page]], ["Rebuild", "Timeout"])
        folder = Path(result["folder"])
        self.assertEqual((folder / costs).read_text(), "both")
        self.assertEqual(run_common.working_parents(folder), [line, incoming])
        self.assertEqual(f.authority.ref(commit_writer.LINE), line)
        self.assertEqual((f.root / page).read_text(), "Rebuild. Retry.\n")

        (side / "next").write_text("future work")
        writer_workspace.jj(side, "commit", "-m", "Later work", snapshot=True)
        (folder / page).write_text("Rebuild. Retry timeouts.\n")
        later = f.commit("Projection", {"metrics": "rendered"})
        f.send("projection", later, expected=line)
        # The watcher gets its workspace even if the refusal can't be written down.
        with mock.patch.object(landing_record.Record, "turn_away", side_effect=OSError("disk full")) as record:
            retry = f.cli("land-candidate", incoming, flag, status=1)
            record.assert_called_once()
        self.assertEqual((retry["folder"], retry["conflicts"]), (str(folder), {}))
        self.assertEqual((folder / page).read_text(), "Rebuild. Retry timeouts.\n")
        original = writer_workspace.jj(folder, "log", "-r", "@", "--no-graph", "-T", "commit_id", snapshot=True)
        with (mock.patch("capture_store.active_sources", return_value={}),
              mock.patch.object(sync, "running_session", return_value="watcher"),
              contextlib.redirect_stdout(io.StringIO()) as out):
            self.assertEqual(writer_commit.commit(sync.services(), commit_writer.Authority(folder), None, "Keep both"), 0)
        candidate = json.loads(out.getvalue().splitlines()[-1])["candidate"]
        self.assertEqual(run_common.working_parents(folder), [candidate])
        self.assertFalse(f.jj("log", "--no-graph", "-r", "visible_heads() & " + original, "-T", "commit_id"))
        self.assertFalse(writer_workspace.jj(folder, "diff", "--name-only", snapshot=True))
        prepared = f.cli("land-candidate", incoming, flag, status=1)
        self.assertEqual((prepared["state"], prepared["candidate"]), ("needs-admission", candidate))
        (folder / page).write_text("later edit\n")
        landed = f.cli("land-candidate", result["workspace"], flag)
        self.assertEqual(landed["parents"], [later, candidate])
        self.assertEqual(landed["evidence"]["integrity"]["errors"], 0)
        self.assertEqual(landed["resolutionWorkspace"], "retained")
        self.assertEqual((folder / page).read_text(), "later edit\n")
        self.assertEqual((f.root / page).read_text(), "Rebuild. Retry timeouts.\n")
        self.assertTrue((side / "next").is_file())
        self.assertFalse((f.root / "next").exists())
        (folder / page).write_text("Rebuild. Retry timeouts.\n")
        replay = f.cli("land-candidate", result["workspace"], flag)
        self.assertEqual(replay["descriptor"], landed["descriptor"])
        self.assertEqual(replay["resolutionWorkspace"], "retired")
        self.assertFalse((folder / page).exists())
        self.check_integrations(f, (incoming, [candidate], True, landed["after"]))

    @cost("tool")
    def test_a_reviewed_head_lands_as_it_is_with_the_merges_its_watcher_settled(self):
        f, page = self.set_writer(), "lib/a.txt"
        base = f.commit("Guide", {page: "Build. Retry.\n", ".gitignore": "llm-dlc/loop-summaries/\n"})
        f.send("guide", base)
        side = f.root.parent / "stream"
        f.jj("workspace", "add", "--name", "stream", "-r", base, str(side))
        (side / page).write_text("Rebuild. Retry.\n")
        writer_workspace.jj(side, "commit", "-m", "Reviewed work", snapshot=True)
        head, = run_common.working_parents(side)
        entry = {"name": "brief", "state": "final", "runs": {"domain": "brief", "review": "review", "final": "final"},
                 "done": ["domain-start", "review-start", "final-start"], "finalNote": {"status": "ok", "head": [head]}}
        run = single_run.Run(f.root, "brief")
        run.dir.mkdir(parents=True)
        run.update(name="brief", workspace="stream", session="s", legs=[{}])
        self.enterContext(mock.patch.object(queue_state, "read", return_value={"entries": [entry], "defaults": {}}))
        self.enterContext(mock.patch.object(single_run.landing, "commit_pending_decisions"))
        self.enterContext(writer_workspace.queue_landing(f.root, entry))

        def land():
            return writer_workspace.land(run, "stream", None, f.authority)

        def another_brief(text):
            line = f.authority.ref(commit_writer.LINE)
            f.jj("new", line)
            f.send(hashlib.sha256(text.encode()).hexdigest(), f.commit(text, {page: text}), expected=line)

        def settled(incoming, text):
            folder = f.root.with_name(f.root.name + "-" + writer_workspace.RESOLUTION_PREFIX + incoming)
            with self.assertRaisesRegex(run_common.Problem, f"needs-resolution: {page}. Settle it in {folder} "):
                land()
            (folder / page).write_text(text)
            with self.assertRaisesRegex(run_common.Problem, "the merge is not committed"):
                land()
            with (mock.patch("capture_store.active_sources", return_value={}),
                  mock.patch.object(sync, "running_session", return_value="watcher"), contextlib.redirect_stdout(io.StringIO())):
                self.assertEqual(writer_commit.commit(sync.services(), commit_writer.Authority(folder), None, "Keep both"), 0)
            return folder, *run_common.working_parents(folder)

        another_brief("Build. Timeout.\n")
        first, merge = settled(head, "Rebuild. Timeout.\n")
        # Both tries are on record, although neither got as far as a request.
        self.assertEqual([(name.split("/")[0], why) for name, why in refused(f)], [("land", "conflict")] * 2)
        with self.assertRaisesRegex(commit_writer.WriterError, "reserved"):
            writer_workspace.land_candidate(sync.services(), f.authority, merge)
        another_brief("Build. Timeout twice.\n")  # the line moves on before the landing is repeated
        second, final = settled(merge, "Rebuild. Timeout twice.\n")
        # Check both selections at admission, then let the real writer admit the unchanged pair.
        submit = writer.submit

        def check_both(*args, fence, **kwargs):
            parents = run_common.working_parents
            for folder in (first, second):
                with mock.patch.object(run_common, "working_parents", lambda p: [head] if p == folder else parents(p)):
                    self.assertIn("resolution workspace head changed", fence({}))
            return submit(*args, fence=fence, **kwargs)

        with mock.patch.object(writer, "submit", check_both):
            landed = land()
        line = f.authority.ref(commit_writer.LINE)
        self.assertEqual((landed["commit"], f.authority.call("show", f"{line}:{page}")), (line, b"Rebuild. Timeout twice.\n"))
        self.assertTrue(f.authority.ancestor(head, line))
        self.assertEqual(run_common.working_parents(side), [head], "the reviewed head is what landed")
        self.assertFalse((first / page).exists() or (second / page).exists(), "both prepared folders are released")
        self.assertEqual(land()["receipt"], landed["receipt"])
        self.check_integrations(f, (head, [merge, final], False, line))

    def overlap(self):
        """A writer whose line and one producer changed the same line of a file."""
        f, page = self.set_writer(), "lib/a.txt"
        line = f.commit("First", {page: "first\n"})
        f.jj("new", f.base)
        incoming = f.commit("Second", {page: "second\n"})
        f.jj("new", line)
        f.send("line", line)
        return f, page, line, incoming, lambda *args, **kw: f.cli("land-candidate", incoming, "--prepare-on-conflict", *args, **kw)

    def worktree(self, f, folder):
        """What Git says about the entry of FOLDER, or None."""
        said = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=f.root, check=True, capture_output=True, text=True).stdout
        return next((row for row in said.split("\n\n") if row.startswith(f"worktree {folder}\n")), None)

    # guards: esc-be393dc0f47942158238219fff6eee32
    @cost("tool")
    def test_a_resolution_workspace_outlives_a_prune_and_can_be_released_step_by_step(self):
        f, page, line, incoming, ask = self.overlap()
        result = ask(status=1)
        folder, name = Path(result["folder"]), result["workspace"]
        self.assertNotIn("unlocked", result)
        self.assertIn(f"locked Retain the merge resolution of {incoming}", self.worktree(f, folder))
        away = folder.with_name("away")
        folder.rename(away)    # as in a sandbox that doesn't show it
        subprocess.run(["git", "worktree", "prune", "--expire", "now"], cwd=f.root, check=True)
        away.rename(folder)
        self.assertIn("locked", self.worktree(f, folder))
        (folder / page).write_text("both\n")
        writer_workspace.jj(folder, "commit", "-m", "Keep both", snapshot=True)
        merge, = run_common.working_parents(folder)
        landed = f.cli("land-candidate", name, "--prepare-on-conflict")
        self.assertEqual((landed["after"], landed["resolutionWorkspace"]), (merge, "retired"))
        writer_workspace.jj(folder, "sparse", "reset", snapshot=True)    # without its files Git sees deletions and refuses
        for step in (["unlock"], ["remove"]):
            subprocess.run(["git", "worktree", *step, str(folder)], cwd=f.root, check=True, capture_output=True)
        f.jj("workspace", "forget", name)
        self.assertEqual((folder.exists(), self.worktree(f, folder), name in run_common.workspaces(f.root)), (False, None, False))

    # guards: esc-be393dc0f47942158238219fff6eee32 esc-bdf329f18f8e44658eda1d0c8e2aec80
    @cost("tool")
    def test_an_opening_that_stopped_before_its_marker_is_finished_by_the_next_request(self):
        f, page, line, incoming, ask = self.overlap()
        with mock.patch.object(run_common, "lock_workspace", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            ask()
        folder = run_common.workspaces(f.root)[writer_workspace.RESOLUTION_PREFIX + incoming]
        marker = folder / writer_workspace.RESOLUTION_MARKER
        self.assertFalse(marker.exists() or (folder / page).exists())
        # A lock that fails is named and doesn't hold up the merge.
        with mock.patch.object(run_common, "lock_workspace", side_effect=run_common.Problem("made up")):
            result = ask(status=1)
        self.assertEqual((result["state"], result["unlocked"], list(result["conflicts"])), ("needs-resolution", "made up", [page]))
        # The landing of a run says it as well.
        self.assertTrue(str(writer_workspace._unsettled(result)).endswith("repeat this landing. Git can lose this workspace: made up"))
        self.assertEqual(marker.read_text().split(), [line, incoming])
        self.assertIn("<<<<<<<", (folder / page).read_text())
        self.assertNotIn("unlocked", ask(status=1))
        self.assertIn("locked", self.worktree(f, folder))
        # A marker that is lost later stays a stop, because somebody can have worked there.
        marker.unlink()
        with self.assertRaises(FileNotFoundError):
            writer_workspace._resolution(f.authority, line, incoming)

    @cost("tool")
    def test_new_overlap_preserves_the_first_resolution_and_requires_fresh_judgment(self):
        f = self.set_writer()
        page = "lib/a.txt"
        line = f.commit("First", {page: "first\n"})
        f.jj("new", f.base)
        producer = f.commit("Second", {page: "second\n"})
        f.jj("new", line, producer)
        resolved = f.commit("Resolved", {page: "both\n"})
        f.jj("new", line)
        later = f.commit("New decision", {page: "third\n"})
        f.send("later", later)
        with self.assertRaisesRegex(commit_writer.WriterError, "--prepare-on-conflict"):
            writer_workspace.land_candidate(sync.services(), f.authority, resolved)
        result = f.cli("land-candidate", resolved, "--prepare-on-conflict", status=1)
        self.assertEqual(result["state"], "needs-resolution")
        self.assertEqual(run_common.working_parents(Path(result["folder"])), [later, resolved])
        self.assertEqual(f.authority.ref(commit_writer.LINE), later)
        self.assertEqual(f.authority.call("show", resolved + ":" + page), b"both\n")
        self.assertIn("Resolved", result["conflicts"][page][1])
        # A restart with an edited working copy must neither select a new head nor erase the edit.
        folder = Path(result["folder"])
        (folder / page).write_text("third with both\n")
        snapshot = writer_workspace.jj(folder, "log", "-r", "@", "--no-graph", "-T", "commit_id", snapshot=True)
        (folder / page).write_text("work after the snapshot\n")
        with self.assertRaisesRegex(commit_writer.WriterError, "changed during preparation"):
            writer_commit.update_view(folder, resolved, snapshot, [])
        self.assertEqual((folder / page).read_text(), "work after the snapshot\n")

    @cost("tool")
    def test_private_merge_resolves_each_heading_and_refuses_competing_edits(self):
        f = self.set_writer()
        page = merge_resolution.FINDINGS
        first = f.commit("One", {page: "### VF-001\nFirst\n"})
        f.jj("new", f.base)
        second = f.commit("Two", {page: "### VF-002\nSecond\n"})
        f.jj("new", f.base)
        bad = f.commit("Conflict", {page: "### VF-001\nElse\n"})
        f.jj("new", f.base)
        f.send("one", first)
        raw = f.commit("Private file", {"bad/.env": "synthetic"})
        f.jj("new", first)
        heads = f.jj("log", "--no-graph", "-r", "visible_heads()", "-T", "commit_id")
        # The preview refuses what the landing would refuse, at the merge and at admission.
        for candidate, dry_run, reason in ((bad, False, "competing edits"), (bad, True, "competing edits"),
                                           (raw, True, "environment file")):
            with self.assertRaisesRegex(commit_writer.WriterError, reason):
                writer_workspace.land_candidate(sync.services(), f.authority, candidate, dry_run=dry_run)
        self.assertEqual(refused(f), [("land-candidate/" + bad, "conflict")], "a preview asks for nothing")
        self.assertEqual(f.jj("log", "--no-graph", "-r", "visible_heads()", "-T", "commit_id"), heads)
        self.assertEqual(f.authority.ref(commit_writer.LINE), first)
        self.assertEqual(f.jj("log", "--no-graph", "-r", bad, "-T", "commit_id"), bad)
        result = f.cli("land-candidate", second)
        self.assertEqual(result["state"], "accepted")
        self.assertIn("VF-001", (f.root / page).read_text())
        self.assertIn("VF-002", (f.root / page).read_text())

    def merge_in_progress(self, private):
        """A workspace whose @ merges a run's work into the line. The two sides disagree about `page`."""
        f = self.set_writer()
        base = f.commit("Base", {"lib/a.txt": "one\n", "page": "base\n", "both": "1\n2\n3\n"})
        theirs = f.commit("Theirs", {"lib/a.txt": "one\ntheir line\n", "lib/run.txt": "their work\n", "page": "theirs\n",
                                     "both": "1\n2\n3\ntheir last line\n", " é.txt": "their note\n"})
        f.jj("new", base)
        ours = f.commit("Ours", {"lib/line.txt": "the line moved on\n", "page": "ours\n"})
        f.send("line", ours)
        root = f.root
        if private:
            root = f.root.parent / "producer"
            f.jj("workspace", "add", "--name", "producer", "-r", ours, str(root))
        writer_workspace.jj(root, "new", ours, theirs, snapshot=True)
        (root / "note").write_text("somebody's note\n")
        return f, root, ours, theirs

    def commit_only(self, root, *only):
        """The exit status or the refusal, what was printed, and whether a file on disk changed. Without ONLY it commits everything."""
        files = lambda: {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in root.rglob("*")
                         if p.is_file() and p.relative_to(root).parts[0] not in (".jj", ".git")}

        def other_conflicts():
            heads = "visible_heads() & conflicts() ~ working_copies()"
            return set(writer_workspace.jj(root, "log", "--no-graph", "-r", heads, "-T", 'commit_id ++ "\n"').split())

        before, existing = files(), other_conflicts()
        with (mock.patch("capture_store.active_sources", return_value={}), mock.patch.object(sync, "running_session", return_value="me"),
              contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err):
            try:
                code = writer_commit.commit(sync.services(), commit_writer.Authority(root), list(only) or None, "Mine")
            except commit_writer.WriterError as refused:
                code = str(refused)
        self.assertEqual(files(), before, "a file on disk was written")
        self.assertEqual(other_conflicts(), existing, "the writer left a conflicted scratch commit behind")
        return code, out.getvalue(), err.getvalue()

    def only_beside_a_merge(self, private):
        # 2026-12-24: a commit meant as a merge had one parent, and nothing said that the other side was missing. A file
        # that both had changed went in as it was on disk, with the other side's lines under this commit's message.
        f, root, ours, theirs = self.merge_in_progress(private)
        jj = lambda *args: writer_workspace.jj(root, *args, snapshot=True)
        show = lambda path: f.authority.call("show", f"{mine}:{path}").decode()
        (root / "brief").write_text("a brief\n")
        (root / "both").write_text("our first line\n" + (root / "both").read_text())
        (root / "lib/a.txt").write_text("one\ntheir line, changed again\n")
        (root / "lib/run.txt").unlink()  # a file that only the other side has
        (root / "page").write_text("theirs\n")  # the conflict, settled for the other side
        code, out, err = self.commit_only(root, "both", "brief", "lib", "page")
        mine, *rest = run_common.working_parents(root)
        self.assertEqual((code, rest, jj("log", "-r", mine + "-", "--no-graph", "-T", "commit_id")), (1, [theirs], ours))
        self.assertEqual(f.authority.changes(ours, mine), ["both", "brief"])
        origins = [row["origin"] for row in f.authority.record.read()["records"] if "origin" in row]
        [receipt] = [entry for entry in origins if entry["candidate"] == mine]
        self.assertEqual(receipt["parents"], [ours])
        self.assertNotEqual(receipt["source"], receipt["snapshot"])
        self.assertEqual(receipt["selected"], commit_writer.key(["both", "brief"]))
        self.assertNotIn("lib/a.txt", json.dumps(receipt))
        self.assertEqual(show("both"), "our first line\n1\n2\n3\n", "without the other side's last line")
        self.assertEqual((show("lib/a.txt"), show("page")), ("one\n", "ours\n"))
        self.assertIn(f"the other side ({theirs[:12]}) stays out", out)
        self.assertIn("without --only", out)
        self.assertIn("in the commit: both\nin the commit: brief\n{", out)
        for path in ("lib/a.txt", "lib/run.txt", "page"):
            self.assertIn(f"NOT in the commit: {path}: its change is made on top of the merge in progress", out)
        self.assertIn("does NOT hold lib/a.txt lib/run.txt page", err)
        receipt = json.loads(out.splitlines()[-1])
        self.assertEqual((receipt["state"], receipt["mergeInProgress"]), ("prepared" if private else "accepted", [theirs]))
        self.assertEqual(f.authority.ref(commit_writer.LINE), ours if private else mine)
        self.assertEqual(jj("diff", "--name-only").split(), ["lib/a.txt", "lib/run.txt", "note", "page"], "still uncommitted")
        self.assertEqual(merge_resolution.conflicted(root), [])
        return root, jj

    @cost("tool")
    def test_only_beside_a_merge_takes_what_stands_on_the_line_and_says_what_stays_out(self):
        self.only_beside_a_merge(private=True)

    @cost("tool")
    def test_only_beside_a_merge_in_the_shared_checkout_lands_and_makes_no_commit_of_held_files_alone(self):
        root, jj = self.only_beside_a_merge(private=False)
        at = jj("log", "-r", "@", "--no-graph", "-T", "commit_id")
        code, out, _ = self.commit_only(root, "lib/a.txt")
        self.assertIn("no path named after --only has a change that a commit could take", code)
        self.assertIn("NOT in the commit: lib/a.txt: its change is made on top of the merge in progress", out)
        self.assertEqual(jj("log", "-r", "@", "--no-graph", "-T", "commit_id"), at)

    def whole_merge(self, f, root, theirs, *, there, gone):
        """Settle the conflict and commit the whole merge: THERE are its files with their text, and GONE stays gone."""
        (root / "page").write_text("settled\n")
        before = run_common.working_parents(root)[0]
        code, out, _ = self.commit_only(root)
        mine, *rest = run_common.working_parents(root)
        self.assertEqual((code, rest), (0, []), out)
        self.assertEqual(f.authority.call("log", "-1", "--format=%P", mine).decode().split(), [before, theirs])
        files = f.authority.call("ls-tree", "-r", "-z", "--name-only", mine).decode().split("\0")
        for path, text in there.items():
            self.assertEqual(f.authority.call("show", f"{mine}:{path}").decode(), text)
        self.assertEqual([path for path in gone if path in files or (root / path).exists()], [], "a deleted file came back")

    # guards: esc-c37a65f2dd2344a8874b0fcc7f3b945e
    @cost("tool")
    def test_only_beside_a_merge_keeps_both_ends_of_a_move_for_the_whole_merge(self):
        # VF-156: the new end was committed alone, with the other side's text, and the next commit brought the old file back.
        f, root, ours, theirs = self.merge_in_progress(True)
        (root / " é.txt").rename(root / "lib/é.txt")             # the other side added it
        (root / "both").rename(root / "both.txt")                # both have it, and the other side edited it
        (root / "lib/line.txt").rename(root / "lib/own.txt")     # nothing of the other side is in it

        def held(*only):
            code, out, err = self.commit_only(root, *only)
            return code, out, err, {line.split(": ")[1]: line for line in out.splitlines() if line.startswith("NOT in the commit: ")}

        for end, move in (("both.txt", ["both", "both.txt"]), ("lib/own.txt", ["lib/line.txt", "lib/own.txt"])):
            code, _, _, why = held(end)                          # one end is named, and both are held
            self.assertIn("no path named after --only has a change that a commit could take", code)
            self.assertEqual(sorted(why), move)
        self.assertIn("only one of the two is named", why["lib/own.txt"])
        self.assertEqual(run_common.working_parents(root), [ours, theirs])
        code, out, err, why = held("lib", "both", "note")
        mine = run_common.working_parents(root)[0]
        self.assertEqual((code, f.authority.changes(ours, mine)), (1, ["lib/line.txt", "lib/own.txt", "note"]), out)
        for old, new in ((" é.txt", "lib/é.txt"), ("both", "both.txt")):
            for path in (old, new):
                self.assertIn(f": it was moved, {old} to {new}, on top of the merge in progress", why.pop(path))
                self.assertIn(path, err)
        self.assertEqual(why, {})
        self.whole_merge(f, root, theirs, gone=[" é.txt", "both", "lib/line.txt"],
                         there={"lib/é.txt": "their note\n", "both.txt": "1\n2\n3\ntheir last line\n", "lib/own.txt": "the line moved on\n"})

    # guards: esc-e9f8d1664136489a9c6d46f1d4f4a611
    @cost("tool")
    def test_a_copy_beside_a_merge_is_a_file_of_its_own_and_its_original_can_still_be_deleted(self):
        f, root, ours, theirs = self.merge_in_progress(True)
        (root / "copy").write_bytes((root / " é.txt").read_bytes())
        code, out, _ = self.commit_only(root, "copy")
        self.assertEqual((code, f.authority.changes(ours, run_common.working_parents(root)[0])), (0, ["copy"]), out)
        # jj takes the deletion for a move to the committed copy, and names neither.
        (root / " é.txt").unlink()
        self.assertEqual(writer_workspace.jj(root, "diff", "--name-only", snapshot=True).split(), ["note"])
        code, out, _ = self.commit_only(root, " é.txt")
        self.assertIn("no path named after --only has a change that a commit could take", code)
        self.assertIn("NOT in the commit:  é.txt: its change is made on top of the merge in progress", out)
        self.whole_merge(f, root, theirs, there={"copy": "their note\n"}, gone=[" é.txt"])
        # An ordinary commit takes such a name too. The writer refused it until 2026-12-25.
        whole, = run_common.working_parents(root)
        (root / "ü.txt").write_text("new\n")
        code, out, _ = self.commit_only(root, "ü.txt")
        self.assertEqual((code, f.authority.changes(whole, run_common.working_parents(root)[0])), (0, ["ü.txt"]), out)

    @cost("tool")
    def test_an_unresolved_conflict_is_refused_whatever_the_number_of_parents(self):
        f, root, ours, _ = self.merge_in_progress(True)
        jj = lambda *args: writer_workspace.jj(root, *args, snapshot=True)
        head = lambda: jj("log", "-r", "@", "--no-graph", "-T", "commit_id")
        merge = head()

        def refused(*only):
            at = head()
            self.assertRegex(str(self.commit_only(root, *only)[0]), "unresolved conflicts in page")
            self.assertEqual(head(), at, "no commit was made")

        (root / "brief").write_text("a brief\n")
        refused("page", "brief")
        with (root / "page").open("a") as page:
            page.write("a sentence below the markers\n")
        refused("page", "brief")
        self.assertEqual(self.commit_only(root, "brief")[0], 0, "another file's conflict holds nothing up")
        jj("new", ours)
        jj("restore", "--from", merge)  # the merge's files, taken over into an ordinary change
        refused("page")

    @cost("tool")
    def test_workspace_owner_and_head_are_checked_again_before_admission(self):
        f = self.set_writer()
        folder = f.root.parent / "workspace"
        f.jj("workspace", "add", "--name", "producer", "-r", f.base, str(folder))
        (folder / "private").write_text("mine")
        writer_workspace.jj(folder, "commit", "-m", "Producer", snapshot=True)
        with mock.patch.object(writer_workspace, "review_owner", return_value={"domain": "active"}):
            with self.assertRaisesRegex(commit_writer.WriterError, "scoped landing"):
                writer_workspace.land_candidate(sync.services(), f.authority, "producer", prepare_on_conflict=True)
        generated = "early-setup-" + "a" * 32
        gen_dir = f.root.parent / "early-generated"
        f.jj("workspace", "add", "--name", generated, "-r", f.base, str(gen_dir))
        self.assertEqual(writer_workspace.private_phase(gen_dir), {"workspace": generated, "earlySetup": True})
        (gen_dir / "prep.txt").write_text("private setup\n")
        writer_workspace.jj(gen_dir, "commit", "-m", "Private setup", snapshot=True)
        gen_head = run_common.working_parents(gen_dir)[0]
        with self.assertRaisesRegex(commit_writer.WriterError, "scoped landing"):
            writer_workspace.land_candidate(sync.services(), f.authority, generated)
        with self.assertRaisesRegex(commit_writer.WriterError, "scoped landing"):
            writer_workspace.land_candidate(sync.services(), f.authority, gen_head, prepare_on_conflict=True)
        self.assertEqual(refused(f), [("land-candidate/" + gen_head, "owner")])
        adhoc = "early-setup-queue-read-fix"
        adhoc_dir = f.root.parent / "early-adhoc"
        f.jj("workspace", "add", "--name", adhoc, "-r", f.base, str(adhoc_dir))
        self.assertIsNone(writer_workspace.private_phase(adhoc_dir))
        (adhoc_dir / "adhoc.txt").write_text("ordinary fix\n")
        writer_workspace.jj(adhoc_dir, "commit", "-m", "Ordinary fix in similarly named workspace", snapshot=True)
        landed = f.cli("land-candidate", adhoc)
        self.assertEqual(landed["state"], "accepted")
        self.assertEqual((f.root / "adhoc.txt").read_text(), "ordinary fix\n")
        base_after_adhoc = f.authority.ref(commit_writer.LINE)
        original = writer.Evidence.evaluate

        def change(check, request, satisfied):
            writer_workspace.jj(folder, "commit", "-m", "New head", snapshot=True)
            return original(check, request, satisfied)

        with mock.patch.object(writer.Evidence, "evaluate", change):
            with self.assertRaisesRegex(commit_writer.WriterError, "head"):
                writer_workspace.land_candidate(sync.services(), f.authority, "producer", dry_run=True)
            blocked = f.cli("land-candidate", "producer", status=1)
        self.assertEqual(blocked["state"], "blocked")
        self.assertIn("head", blocked["reason"])
        resumed = f.cli("resume", blocked["attempt"], status=1)
        self.assertEqual(resumed["state"], "blocked")
        self.assertIn("head", resumed["reason"])
        self.assertEqual(f.authority.ref(commit_writer.LINE), base_after_adhoc)

    @cost("tool")
    def test_writer_regenerates_conflicted_index_and_verifies_cut_only_inventory(self):
        from capture_store import CaptureStore
        import redactor

        f = self.set_writer()
        path = "llm-dlc/traces/worker_1/manifest.json"
        source = f.root.parent / "fixture"
        policy, changed = (redactor.Redactor(([], name), {}, (bytes(range(32)).hex(), [], []))
                           for name in ("fixtureuser", "anotheruser"))
        digests = []

        def manifest(n, logs=()):
            logs = dict(logs)
            for offset in range(2):
                with source.open("a") as out:
                    out.write(json.dumps({"type": "user", "message": {"role": "user", "content": str(n + offset)}}) + "\n")
                _, log = CaptureStore().snapshot(source, "worker_1", "worker_1", policy)
                digest = log.pop("sha256")
                digests.append(digest)
                logs[digest] = {**log, "url": None}
            return json.dumps({"session_id": "worker_1", "ended": str(n), "log": {"sha256": digest}, "logs": logs})

        tool = """from pathlib import Path
import json, sys
assert sys.argv[1:] == ['regenerate']
p = Path('llm-dlc/traces/worker_1/manifest.json')
Path('llm-dlc/index.json').write_text(json.dumps(sorted(json.loads(p.read_text())['logs'])))
"""
        left = f.commit("Left", {path: manifest(1), "llm-dlc/index.json": "[]", "llm-dlc/tools/sync.py": tool,
                                 "lib/a.txt": "line"})
        # A new scanner seals the last log again. The bytes are the same and the cut ID is not.
        _, again = CaptureStore().snapshot(source, "worker_1", "worker_1", changed)
        self.assertEqual(again.pop("sha256"), digests[-1])
        shared, admitted = digests[-1], json.loads((f.root / path).read_text())["logs"][digests[-1]]
        self.assertNotEqual(again["cutId"], admitted["cutId"])
        f.jj("new", f.base)
        right = f.commit("Right", {path: manifest(3, {shared: {**again, "url": None}}), "llm-dlc/index.json": "{}",
                                   "llm-dlc/tools/sync.py": tool})
        mixed = f.commit("Source overlap", {"lib/a.txt": "work"})
        f.jj("new", f.base)
        f.send("left", left)
        pending = f.cli("land-candidate", mixed, "--prepare-on-conflict", status=1)
        self.assertEqual(set(pending["settledByRule"]), {path, "llm-dlc/index.json"})
        self.assertEqual(list(pending["conflicts"]), ["lib/a.txt"])
        self.assertEqual(json.loads((Path(pending["folder"]) / "llm-dlc/index.json").read_text()), sorted(digests))
        self.assertEqual(f.authority.ref(commit_writer.LINE), left)
        result = f.cli("land-candidate", right)
        self.assertEqual(result["evidence"]["integrity"]["errors"], 0)
        landed = json.loads((f.root / path).read_text())["logs"]
        self.assertEqual((sorted(landed), landed[shared]), (sorted(digests), admitted))
        self.assertEqual(json.loads((f.root / "llm-dlc/index.json").read_text()), sorted(digests))
