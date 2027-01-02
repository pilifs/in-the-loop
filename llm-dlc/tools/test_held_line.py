"""A kept result in an unpublished collector batch. All inputs and repositories are stand-ins."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from factory.base.refs import key
from factory.landing import commit_writer as writer, held_line
from factory.services import writer_recovery, writer_gc
from factory.older import sync
from git_objects import git_blob_id
import checkpoint
import held_results
import test_checkpoint

sys.path += [str(Path(__file__).resolve().parents[2] / name) for name in ("lib/tools", "jobs")]
from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401
import held_back  # noqa: E402


class Replacement(test_checkpoint.Sandbox):
    def setUp(self):
        super().setUp()
        self.writer = writer.Authority(self.root)
        self.base = self.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
        self.writer.initialize(self.base, "local")
        self.writer.call("update-ref", "refs/remotes/origin/develop", self.base)
        self.case = "verification/experiments/example/runs/local"
        self.job = "20261222-123456-one"
        self.shard = "verification/results/2026/12/22/"
        index = {"results": [{"id": self.job}, {"id": "other"}]}
        self.inventory = Path(self.tmp.name) / "selection.json"
        self.inventory.write_text(json.dumps({"case": self.case, "job": self.job, "real": ["private-marker"]}))
        self.hold = {"id": "H1", "state": held_results.KEPT, "case": self.case, "decided": {}}
        self.enterContext(mock.patch.object(held_results, "holds", return_value=[self.hold]))
        self.title = "Job results · 2 passed, 1 failed"
        self.body = f"Outputs applied for 2 of the 3 job(s). {self.job}: passed: Applied 1 output(s). Other job."
        self.first = self.commit(self.title + "\n\n" + self.body, {
            self.case + "/output": "private-marker",
            self.shard + self.job + "/result.json": json.dumps(
                {"id": self.job, "status": "passed", "outputs": [{"path": self.case + "/output"}]}),
            self.shard + "other/result.json": json.dumps(
                {"id": "other", "status": "passed", "outputs": [{"path": "unchanged"}]}),
            self.shard + "index.json": json.dumps(index, indent=2) + "\n",
            "unchanged": "same\n",
        })
        self.admit(self.first)
        change = self.jj("log", "--no-graph", "-r", self.first, "-T", "change_id")
        manifest = {"commits": [{"change_id": change, "summary": self.title, "body": self.body}]}
        self.old = self.commit("Later", {"llm-dlc/traces/test/manifest.json": json.dumps(manifest, ensure_ascii=False)})
        self.admit(self.old)

    def admit(self, candidate):
        request = self.writer.request(candidate, self.writer.ref(writer.LINE), candidate)
        return self.writer.admit(request["attempt"], lambda *_: {"bindings": []})

    def run_isolation(self, apply=None, collection=None):
        return held_line.isolate(self.writer, "H1", self.inventory, self.old, self.base, apply, collection=collection)

    @cost("tool")
    def test_only_a_pinned_replacement_while_paused_then_refuse_even_a_clean_tree_with_an_old_parent(self):
        a = self.writer
        plan = self.run_isolation()
        new = plan["after"]
        self.assertEqual(a.ref(writer.LINE), self.old)
        self.assertEqual((plan["removed"], plan["outgoing"]), (2, 2))
        with self.assertRaisesRegex(writer.WriterError, "pause"):
            self.run_isolation(new)
        a.set_mode("paused")
        collection = plan["mapping"][self.first]
        with self.assertRaisesRegex(writer.WriterError, "independent"):
            self.run_isolation(new, self.first)
        with self.assertRaisesRegex(writer.WriterError, "differs"):
            self.run_isolation(self.old, collection)
        receipt = self.run_isolation(new, collection)
        self.assertEqual(a.ref(held_line.SAVED + receipt["journal"]), self.old)
        self.assertEqual(a.ref(writer.LINE), new)
        self.assertEqual(a.checked_parent(new), plan["mapping"][self.first])
        from viewer_export import ledger_reader
        snapshot = ledger_reader.read_authority_snapshot(self.root)
        self.assertEqual((snapshot.mode, snapshot.line_sha), ("paused", new))
        self.assertEqual(a.checked_parent(plan["mapping"][self.first]), self.base)
        self.assertEqual(a.call("show", f"{new}:unchanged"), b"same\n")
        self.assertEqual(json.loads(a.call("show", f"{new}:{self.shard}index.json"))["results"], [{"id": "other"}])
        self.assertNotIn(self.job.encode(), a.call("show", f"{new}:llm-dlc/traces/test/manifest.json"))
        with a.ledger() as ledger:
            self.assertEqual(a.reconcile(ledger)["indexed"], 0)
        self.assertFalse(a.ancestor(self.first, new))
        writer_gc.descriptors(a, writer_recovery.refs(a))
        a.set_mode("active")
        create = ("-c", "user.name=Example", "-c", "user.email=a@example.invalid", "commit-tree", new + "^{tree}", "-p", new)
        merge = a.call(*create, "-p", self.old, "-m", "old parent").decode().strip()
        with self.assertRaisesRegex(writer.WriterError, "private history"):
            self.admit(merge)
        self.assertEqual(a.ref(writer.LINE), new)
        reapplied = a.call(*create[:-3], self.old + "^{tree}", "-p", new, "-m", "recollect").decode().strip()
        self.assertIn("retained collection", self.admit(reapplied)["reason"])
        forward = a.call(*create, "-m", "forward").decode().strip()
        self.assertEqual(self.admit(forward)["state"], "accepted")

    @cost("tool")
    def test_visible_retired_commits_and_copied_messages_are_excluded_even_after_another_pause(self):
        a = self.writer
        prior = a.ref(writer.JOURNAL)
        plan = self.run_isolation()
        new = plan["after"]
        a.set_mode("paused")
        self.run_isolation(new, plan["mapping"][self.first])
        with a.lock():
            step = a.record.step()
            step._catch_up(prior)
            self.assertEqual(json.loads(step.objects[-1][1].partition(b"\n\n")[2])["data"]["line"], new)
        a.set_mode("active")
        a.set_mode("paused")
        a.set_mode("active")
        a.call("update-ref", "refs/heads/replacement", new)
        self.jj("git", "import")
        self.assertEqual(self.jj("log", "-r", self.old, "--no-graph", "-T", "commit_id"), self.old)
        both = f"{self.old} | {new} | {self.first}"
        self.assertEqual(self.jj("log", "-r", sync.session_revisions(both), "--no-graph", "-T", "commit_id"), new)
        self.jj("new", new)
        copied = self.commit("innocent summary", {"note": self.body})
        self.assertIn("retained collection", self.admit(copied)["reason"])
        self.assertTrue(checkpoint.held_back(sync.services(), [], copied, self.base))
        self.assertFalse(checkpoint.held_back(sync.services(), [], new, self.base))
        self.jj("new", new)
        waiting = dict(self.hold, id="H9", state=held_results.WAITS, case=self.case + "-later", decided=None)
        other = self.commit("Independent experiment", {waiting["case"] + "/output": "waiting"})
        with mock.patch.object(held_results, "holds", return_value=[self.hold, waiting]):
            self.assertEqual(self.admit(other)["state"], "accepted")
            places = checkpoint.placements(sync.services(), other, [new])
            why = checkpoint.held_back(sync.services(), places, other, new)
            self.assertEqual(len(why), 1)
            self.assertIn("H9", why[0])

    @cost("tool")
    def test_result_pin_keeps_its_digest_and_reads_the_replacement(self):
        import immutable
        import result_inputs
        a = self.writer
        plan = self.run_isolation()
        a.set_mode("paused")
        self.run_isolation(plan["after"], plan["mapping"][self.first])
        raw = b'{"outputs":[]}'
        pin = {"canonicalCommit": self.first, "job": "other", "receiptSha256": immutable.digest(raw)}
        with mock.patch.object(result_inputs, "receipt", return_value=("other", raw)) as read:
            commit, _, _ = result_inputs.verified(a, pin)
            self.assertEqual(commit, plan["mapping"][self.first])
            read.assert_called_once_with(a, commit, "other")
            with self.assertRaisesRegex(ValueError, "digest"):
                result_inputs.verified(a, dict(pin, receiptSha256="different"))

    @cost("tool")
    def test_mapped_metrics_and_stage_identity_follow_the_current_line(self):
        import writer_projections
        import writer_reviews
        from factory.landing import writer_workspace
        import held_back
        a = self.writer
        plan = self.run_isolation()
        a.set_mode("paused")
        self.run_isolation(plan["after"], plan["mapping"][self.first])
        a.set_mode("active")
        self.assertEqual(held_back.jobs(self.root, self.root / "spool", [self.job, "other"]), {self.job})
        self.assertTrue(held_results.before_landing(self.root, [self.case + "/output"]))
        with self.assertRaisesRegex(writer.WriterError, "private history"):
            a.request("stale-work", plan["after"], self.old, prepared=True)
        mapped = writer_workspace.current_receipt(a, {"after": self.old})
        self.assertEqual(mapped["after"], plan["after"])
        with a.ledger() as ledger:
            ledger.db.execute("INSERT INTO views VALUES (?,?,?)", ("projection/metrics", 1, json.dumps({"input": self.old})))
            scope = writer_projections.metric_scope(a, ledger, plan["mapping"][self.first], plan["after"])
            self.assertEqual(scope, {"state": "covered", "revision": plan["after"]})
        cmd = dict(kind="PrepareReview", state="completed", id="check", aggregate="review/case",
                   answer={"revision": self.old}, payload={"source": self.old})
        evidence = dict(kind="ReviewEvidenceAvailable", aggregate="review/case", case="case", revision=self.first)
        with mock.patch.object(a, "receipt", return_value=None) as receipt:
            self.assertFalse(writer_reviews.covers(a, cmd, evidence, plan["after"]))
            receipt.assert_called_once_with("review/check")

    @cost("tool")
    def test_markers_in_deleted_versions_or_messages_refuse_the_preview(self):
        for text, files in [("another", {"later": "private-marker"}), ("private-marker", {})]:
            self.admit(self.commit(text, files))
            self.old = self.commit("last", {"later": "safe"})
            self.admit(self.old)
            with self.assertRaisesRegex(writer.WriterError, "private identifier"):
                self.run_isolation()
            self.assertEqual(self.writer.ref(writer.LINE), self.old)

    @cost("tool")
    def test_no_authority_for_a_different_collection_or_a_partial_hold(self):
        self.inventory.write_text(json.dumps({"case": self.case, "job": "other", "real": []}))
        with self.assertRaisesRegex(writer.WriterError, "own exactly"):
            self.run_isolation()
        self.hold["decided"] = {"mayGo": ["anything"]}
        with self.assertRaisesRegex(writer.WriterError, "whole"):
            self.run_isolation()
        self.hold.update(case="other/directory", decided={})
        with self.assertRaisesRegex(writer.WriterError, "inventory"):
            self.run_isolation()
        self.assertEqual(self.writer.ref(writer.LINE), self.old)


class LetGo(unittest.TestCase):
    """The user lets exact places of a kept result go out. The names, the list and the repository are made up."""

    CASE, JOB, CLAIM = "cases/made-up", "20300101-000000-made-up", "made-up-claim"

    @classmethod
    def setUpClass(cls):
        root = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        subprocess.run(["git", "init", "-q", root], check=True)
        cls.writer, cls.list = writer.Authority(root), root / "places.json"
        cls.base, cls.replaced = cls.commit("Base", {"other": "text"}), cls.commit("Replaced", {"other": "old"})
        cls.files = {"notes": f"one\n{cls.CLAIM}\n", f"{cls.CLAIM}/plan": "two\n", cls.CASE + "/output": "three\n"}
        cls.tip = cls.commit("Say " + cls.CLAIM, cls.files, cls.base)
        cls.places = [["commit", cls.tip], *([p, git_blob_id(text.encode(), 40)] for p, text in cls.files.items())]
        cls.items = [cls.CASE, cls.JOB, [cls.CLAIM]]
        cls.inventory = cls.writer.directory / "private-line" / key(cls.items)
        cls.inventory.parent.mkdir(parents=True)
        cls.inventory.write_text(json.dumps(cls.items))
        cls.mode = {"excluded": [cls.replaced], "replacements": ["one"]}

    def setUp(self):
        self.hold = {"id": "H1", "state": held_results.KEPT, "case": self.CASE, "decided": {}}
        self.holds, self.replacements = [self.hold], {"one": {"hold": "H1", "inventory": self.inventory.name}}
        for owner, name, value in ((held_results, "holds", lambda _: self.holds), (held_line, "PLACES", self.list), (held_line, "LET_GO", {}),
                                   (writer.Authority, "read", lambda _, oid: [self.replacements[oid]])):
            self.enterContext(mock.patch.object(owner, name, value))

    @classmethod
    def commit(cls, message, files, parent=None, other=None):
        lines = ["commit refs/heads/made-up", "mark :1", "committer A <a@example.invalid> 0 +0000", f"data {len(message)}", message]
        lines += [f"from {parent}"] * bool(parent) + [f"merge {other}"] * bool(other)
        for path, text in files.items():
            lines += [f"M 100644 inline {path}", f"data {len(text)}", text]
        return cls.writer.call("fast-import", "--quiet", "--force", data="\n".join([*lines, "get-mark :1", ""]).encode()).decode().strip()

    def decide(self, places):
        self.list.write_text(json.dumps(places))
        held_line.LET_GO["H1"] = key([self.items, places])

    def refused(self, candidate, base=None):
        """None if the guard lets CANDIDATE pass, and otherwise which hold it names."""
        try:
            return held_line.refuse(self.writer, self.mode, candidate, base or self.base)
        except writer.WriterError as error:
            return error.args[0].partition("(")[2].partition(")")[0]

    @cost("tool")
    def test_the_whole_list_passes_and_a_list_without_one_of_its_places_does_not(self):
        self.assertEqual(self.refused(self.tip), "H1")
        for place in self.places:
            self.decide([p for p in self.places if p != place])
            self.assertEqual(self.refused(self.tip), "H1", place[0])
        self.decide(self.places)
        self.assertIsNone(self.refused(self.tip))

    def later(self, files, message="Later"):
        """What the guard says to one more commit on the history that may go out."""
        self.decide(self.places)
        return self.refused(self.commit(message, files, self.tip))

    @cost("tool")
    def test_a_listed_file_is_refused_in_any_other_version(self):
        self.assertEqual(self.later({"notes": self.files["notes"] + self.CLAIM + "\n"}), "H1", "a new place in it")
        self.assertEqual(self.later({"notes": "1\n" + self.CLAIM + "\n"}), "H1", "a change beside the listed place")
        self.assertEqual(self.later({self.CLAIM + "/plan": "2\n"}), "H1", "only its name says it")

    @cost("tool")
    def test_a_place_that_is_not_on_the_list_is_refused(self):
        self.assertEqual(self.later({"copy": self.files["notes"]}), "H1", "listed bytes in another file")
        self.assertEqual(self.later({self.CASE + "/more": "four\n"}), "H1", "another output of the case")
        self.assertEqual(self.later({"other": "new"}, "Say " + self.CLAIM), "H1", "a listed message on another commit")
        self.assertIsNone(self.later({"other": "new"}))

    @cost("tool")
    def test_only_the_decided_list_of_this_hold_counts(self):
        self.decide(self.places)
        later = self.commit("Later", {"copy": self.files["notes"]}, self.tip)
        self.list.write_text(json.dumps([*self.places, ["copy", self.places[1][1]]]))
        self.assertEqual((self.refused(later), self.refused(self.tip)), ("H1", "H1"))
        self.list.unlink()
        self.assertEqual(self.refused(self.tip), "H1")
        self.decide(self.places)
        held_line.LET_GO["H2"] = held_line.LET_GO.pop("H1")
        self.assertEqual(self.refused(self.tip), "H1")

    @cost("tool")
    def test_work_from_before_the_listed_places_needs_the_entry_even_once_they_are_on_the_line(self):
        """The guard compares a merge with each of its parents. To the older one, what the line has had for long is new."""
        older = self.commit("Older", {"mine": "text"}, self.base)
        landing, newer = self.commit("Land it", {"mine": "text"}, self.tip, older), self.commit("Newer", {"mine": "text"}, self.tip)
        self.decide(self.places)
        for answers in ((None, None, False), ("H1", None, True)):
            page = held_line.page_check(self.writer, self.mode)[0](self.files["notes"].encode(), "notes")
            self.assertEqual((self.refused(landing, self.tip), self.refused(newer, self.tip), page), answers)
            held_line.LET_GO.clear()

    def answers(self, pages):
        """What the page check says to each of PAGES, once the guard has said the same to a commit with that page alone."""
        self.decide(self.places)
        refused, _ = held_line.page_check(self.writer, self.mode)
        for path, text in pages:
            with self.subTest(path=path, text=text):
                self.assertEqual(refused(text.encode(), path), bool(self.refused(self.commit("Later", {path: text}, self.tip))))
        return [refused(text.encode(), path) for path, text in pages]

    @cost("tool")
    def test_a_generated_page_is_refused_like_its_commit(self):
        escaped, wide = json.dumps({"path": self.CASE}).replace("/", "\\/"), "\0".join(self.CLAIM)
        self.assertEqual(self.answers([("copy", escaped + wide), (self.CASE + "/x", "x")]), [True, True])
        refused, _ = held_line.page_check(self.writer, self.mode)
        self.assertEqual([refused(escaped.encode()), refused(wide.encode()), refused(b"x\0y")], [True, True, False])

    @cost("tool")
    def test_a_generated_page_passes_only_as_the_listed_version_in_its_place(self):
        listed = self.files["notes"]
        self.assertEqual(self.answers([("notes", listed + "more\n"), ("copy", listed)]), [True, True])
        refused, _ = held_line.page_check(self.writer, self.mode)
        self.assertEqual([refused(text, path) for path, text in (("notes", listed.encode()), ("copy", b"x"), (self.CLAIM + "/x", b"x"))],
                         [False, False, True])

    @cost("tool")
    def test_the_state_of_the_page_check_changes_with_each_decision(self):
        self.decide(self.places)
        state = held_line.page_check(self.writer, self.mode)[1]
        self.assertEqual(held_line.page_check(self.writer, self.mode)[1], state)
        self.decide(self.places[1:])
        self.assertNotEqual(held_line.page_check(self.writer, self.mode)[1], state)
        self.decide(self.places)
        self.list.unlink()
        self.assertNotEqual(held_line.page_check(self.writer, self.mode)[1], state, "the list is missing")
        nothing, other = held_line.page_check(self.writer, {"mode": "active"})
        self.assertIsNone(nothing)
        self.assertNotEqual(other, state)

    def whole_way(self):
        """What a finished result meets on its way: the collect, the landing, the check before a push, and a page that quotes it."""
        services = SimpleNamespace(repo=SimpleNamespace(REPO=self.writer.root))
        staged = self.writer.root / "spool/results" / self.JOB / "result.json"
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_text(json.dumps({"id": self.JOB, "status": "passed", "outputs": [{"path": self.CASE + "/output"}]}))
        with (mock.patch("factory.landing.writer_workspace.configured", lambda _: self.writer),
              mock.patch.object(writer.Authority, "mode", lambda _: self.mode)):
            return (held_back.jobs(self.writer.root, self.writer.root / "spool", [self.JOB, "other"]), self.refused(self.tip),
                    checkpoint.held_back(services, checkpoint.placements(services, self.tip, [self.base]), self.tip, self.base),
                    self.writer.page_check()[0](self.CLAIM.encode()))

    # guards: esc-57b548d0d1444d92b2be6476b273308c
    @cost("tool")
    def test_a_cleared_result_goes_the_whole_way_and_is_refused_once_it_is_kept_again(self):
        stopped = {self.JOB}, "H1", ["the writer could not clear this history against its retained collections"], True
        for state, met in ((held_results.CLEARED, (set(), None, [], False)), (held_results.KEPT, stopped)):
            self.hold["state"] = state
            self.assertEqual(self.whole_way(), met, state)

    # guards: esc-57b548d0d1444d92b2be6476b273308c
    @cost("tool")
    def test_each_of_two_holds_that_share_text_counts_for_itself(self):
        items = ["cases/second", "20300101-000001-second", [self.CLAIM]]
        self.inventory.with_name(key(items)).write_text(json.dumps(items))
        second = {**self.hold, "id": "H2", "case": items[0]}
        self.holds, self.replacements["two"] = [self.hold, second], {"hold": "H2", "inventory": key(items)}
        self.mode = {**self.mode, "replacements": ["one", "two"]}
        shared = self.commit("Later", {"new": self.CLAIM}, self.base)
        kept, cleared, waits = held_results.KEPT, held_results.CLEARED, held_results.WAITS
        for states, by, pages in (((kept, kept), "H1", [True] * 3), ((cleared, kept), "H2", [True, False, True]),
                                  ((waits, cleared), "H1", [True, True, False]), ((cleared, cleared), None, [False] * 3)):
            self.hold["state"], second["state"] = states
            refused, _ = held_line.page_check(self.writer, self.mode)
            self.assertEqual((self.refused(shared), [refused(text.encode()) for text in (self.CLAIM, self.JOB, items[1])]), (by, pages), states)

    @cost("tool")
    def test_clearing_opens_no_old_commit_and_needs_records_that_can_be_read(self):
        self.hold["state"] = held_results.CLEARED
        merge = self.writer.call("-c", "user.name=A", "-c", "user.email=a@example.invalid", "commit-tree", self.base + "^{tree}",
                                 "-p", self.base, "-p", self.replaced, "-m", "Merge").decode().strip()
        with self.assertRaisesRegex(writer.WriterError, "replaced private history"):
            held_line.refuse(self.writer, self.mode, merge, self.base)

        def unreadable(_):
            raise held_results.Problem("cannot read the held results")
        for owner, name, value in ((self, "holds", []), (held_results, "holds", unreadable), (self, "replacements", {"one": {"hold": "H1", "inventory": "0" * 64}})):
            with mock.patch.object(owner, name, value), self.assertRaisesRegex(writer.WriterError, "^cannot "):
                held_line.refuse(self.writer, self.mode, self.tip, self.base)
