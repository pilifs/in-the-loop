"""Queue format and transition controls, with made-up entries and isolated files."""
import copy
import json
import os
from pathlib import Path
import tempfile
import sys
from unittest import mock
import unittest

from factory.briefs import queue_history
from factory.briefs import queue_state as q


class Lifecycle(unittest.TestCase):
    def entry(self):
        return {"name": "sample", "state": "queued", "done": [], "runs": {}}

    def test_table_refuses_out_of_order_steps_and_unauthorized_changes_without_mutation(self):
        entry = self.entry()
        def refused(subject, event, actor, **fields):
            before = copy.deepcopy(subject)
            with self.assertRaises(q.Problem):
                q.transition(subject, event, actor, "control", **fields)
            self.assertEqual(subject, before)
        refused(entry, "step-finished", "queue", step="domain-land")
        refused(entry, "phase-start", "run", phase="domain")
        refused(entry, "bind-run", "run", phase="setup", record="rerun")
        refused(entry, "follow-run", "queue", phase="setup", record="rerun")
        aside = self.entry() | {"deadLetter": {"blocker": {"kind": "setup"}}}
        with q.collecting() as events:
            q.transition(aside, "follow-run", "watcher", "operator selected a run", phase="setup", record="rerun")
        self.assertEqual(aside["runs"], {"setup": "rerun"})
        self.assertEqual((events[0]["event"], events[0]["actor"]), ("follow-run", "watcher"))
        refused(self.entry() | {"state": "removed"}, "follow-run", "person", phase="setup", record="rerun")
        for actor in ("person", "watcher", "run"):
            refused(aside | {"state": "removed"}, "follow-run", actor, phase="setup", record="replacement")


        entry.update(state="removed", generation="gen", disposition="withdrawn")
        refused(entry, "reopen", "watcher", phase="queued", generation="gen")
        refused(entry, "reopen", "person", phase="queued", generation="another")
        entry["disposition"] = "superseded"
        refused(entry, "reopen", "person", phase="queued", generation="gen")
        hold = {"hold": {"by": "a person, at their terminal", "since": "now", "reason": "watch"}}
        refused(hold, "resume", "run")
        q.transition(hold, "hold", "watcher", "update reason", record={"by": "other", "since": "later", "reason": "changed"})
        self.assertEqual(hold["hold"]["by"], "a person, at their terminal")
        self.assertEqual(hold["hold"]["reason"], "changed")

    def test_session_migration_preserves_client_and_kind_and_unknown_legacy_owner(self):
        data = q.migrate({"lastSessions": {"claude": "a"}, "lastSession": "a", "lastSessionClient": "claude",
                          "lastSessionKinds": {"claude": "product"}, "lastSessionsByKind": {"product": {"claude": "a"}},
                          "lastGenerateSession": "g"})
        self.assertNotIn("generate", data["sessionHistory"])
        self.assertEqual(q.previous_domain(data, "claude", "product"), "a")
        self.assertIsNone(q.previous_domain(data, "codex", "product"))
        self.assertIsNone(q.previous_domain(data, "claude", "pull-requests"))
        with self.assertRaises(q.Problem):
            q.previous_domain(q.migrate({"lastSession": "old"}), "codex")
        self.assertEqual(q.migrate(copy.deepcopy(data)), data)

    def test_bad_version_fields_and_inconsistent_lifecycle_are_rejected(self):
        for entry in [self.entry() | {"unknown": 7}, self.entry() | {"done": ["setup-land"]}, self.entry() | {"state": "awaiting"},
                      self.entry() | {"done": False}, self.entry() | {"runs": {"domain": 17}},
                      self.entry() | {"runs": {"other": "run"}}, self.entry() | {"deadLetter": {"blocker": "x"}}]:
            with self.assertRaises(q.Problem):
                q.validate({"version": 1, "defaults": {}, "entries": [entry]})
        with self.assertRaises(q.Problem):
            q.migrate({"version": 2})
        for malformed in ({"deadLetter": False}, {"lastSessions": []}, {"lastSessionsByKind": {"product": 4}}):
            with self.assertRaises(q.Problem):
                q.migrate(malformed)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            queue = root / q.QUEUE
            queue.parent.mkdir(parents=True)
            queue.write_text('{"version": 1, "defaults": {}}')
            with self.assertRaisesRegex(q.Problem, "entries"):
                q.read(root)


class WhatFamiliesLeft(unittest.TestCase):
    """A queue file that families, the assembly line and forked proving sessions still wrote to (llm-dlc/retired.md)."""

    def old(self, **fields):
        begun = dict(state="domain", done=["setup-start", "setup-land", "notes", "domain-start"], settings={})
        return {"version": 1, "defaults": {}, "assembly": {"setup": 2}, "assemblyLedger": {"starts": 4}, "deadLetterChecked": 3, "batchPreparation": None,
                "proving": {"p": {"flags": [{"session": "forked", "entry": "case", "at": "then", "why": "stopped"}]}},
                "sessions": {"parent": {"worked": [{"run": "stopped-run"}]}},
                "families": {"active": "one", "parks": {"two": {"at": "2026-12-20T00:00:00Z"}}, "deferredDomains": {"three": {}}},
                "deadLetter": [{"name": "filtered", "state": "domain", "done": [], "runs": {"domain": "stopped-run"},
                                "deadLetter": {"since": "then", "blocker": {"kind": "policy", "stage": "domain", "why": "a filter"}}}],
                "entries": [{"name": "one", "runs": {"domain": "one"}, **begun}, {"name": "two", "runs": {"domain": "two"}, **begun},
                            {"name": "three", "runs": {"domain": "three"}, **begun}], **fields}

    def test_its_controls_go_its_flagged_sessions_stay_and_the_briefs_it_parked_hold_the_queue(self):
        data = q.migrate(self.old())
        self.assertFalse([key for key in q.RETIRED_KEYS if key in data])
        self.assertEqual({s: f["entry"] for s, f in data["flaggedSessions"].items()}, {"forked": "case", "parent": "filtered"})
        self.assertEqual(data["hold"]["since"], "2026-12-20T00:00:00Z")
        self.assertIn("two, three was parked when the queue still worked in families", data["hold"]["reason"])
        q.validate(data)
        self.assertEqual(q.migrate(copy.deepcopy(data)), data, "read again, nothing more changes")
        # Policy holds predate both the flags map and the retired dispatcher controls.
        old = {k: v for k, v in self.old().items() if k not in q.RETIRED_KEYS}
        old["sessions"]["other"] = {"worked": [{"run": "unrelated"}]}
        without_controls = q.migrate(old)
        q.validate(without_controls)
        self.assertEqual(q.flag_of(without_controls, "parent"), q.flag_of(data, "parent"))
        self.assertIsNone(q.flag_of(without_controls, "other"))
        self.assertEqual(q.migrate(copy.deepcopy(without_controls)), without_controls)
        held = {"by": "a person, at their terminal", "since": "now", "reason": "mine", "source": "person"}
        self.assertEqual(q.migrate(self.old(hold=held))["hold"], held, "a hold that stands is kept as it is")
        self.assertNotIn("hold", q.migrate(self.old(families={"active": "one"})), "nothing waited")

    def test_the_first_write_keeps_the_old_file_once_beside_the_queue(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / q.QUEUE
            path.parent.mkdir(parents=True)
            old = self.old()
            path.write_text(json.dumps(old))
            kept = path.with_name("queue.with-families.json")
            with q.locked(root) as data:
                data["defaults"]["effort"] = "high"
            self.assertEqual(json.loads(kept.read_bytes()), old)
            self.assertNotIn("families", json.loads(path.read_bytes()))
            kept.write_text("untouched")
            with q.locked(root) as data:
                data["defaults"]["effort"] = "max"
            self.assertEqual(kept.read_text(), "untouched")

    def test_an_early_setup_is_stored_with_the_family_older_workspaces_ask_for(self):
        entry = {**q.new_entry("demo"), "preparation": {"status": "reserved"}}
        stored = q.storage_record({"entries": [entry], "earlySetup": {"whileHeld": {"name": "demo"}}})
        self.assertEqual((stored["entries"][0]["preparation"]["family"], stored["earlySetup"]["whileHeld"]["family"]), ("demo", "demo"))
        self.assertNotIn("family", entry["preparation"], "the queue's own record is not touched")


class TwoChangesAtOnce(unittest.TestCase):
    """What `next` did while it landed, and what a command changed in the file meanwhile (merge_queue)."""

    def setUp(self):
        self.base = {"defaults": {"effort": "max"}, "landings": {"n": 1}, "entries": [
            {"name": "a", "state": "domain", "done": ["domain-start"], "runs": {"domain": "a"}, "settings": {}},
            {"name": "b", "state": "queued", "done": [], "runs": {}, "settings": {}},
            {"name": "c", "state": "queued", "done": [], "runs": {}, "settings": {}}]}

    def both(self, mine, theirs):
        base, kept = copy.deepcopy(self.base), (copy.deepcopy(mine), copy.deepcopy(theirs))
        out = q.merge_queue(base, mine, theirs)
        self.assertEqual((base, mine, theirs), (self.base, *kept), "it changes none of them")
        return out

    def test_what_the_handover_did_and_what_a_command_changed_meanwhile_are_both_kept(self):
        mine, theirs = copy.deepcopy(self.base), copy.deepcopy(self.base)
        mine["entries"][0].update(state="done", done=["domain-start", "domain-land"], ended="t9")
        mine["entries"][1].update(state="setup", runs={"setup": "b-setup"}, done=["setup-start"])
        mine["landings"]["n"] = 2
        mine["lastSessions"] = {"claude": "s1"}
        theirs["entries"].append({"name": "added", "state": "queued", "done": [], "runs": {}, "settings": {}})   # add
        theirs["entries"][2]["settings"]["effort"] = "high"                                                        # set
        theirs["hold"] = {"since": "t5", "by": "a person", "reason": "a look"}                                     # hold
        theirs["defaults"]["effort"] = "high"                                                                      # defaults
        out = self.both(mine, theirs)
        self.assertEqual([(e["name"], e["state"]) for e in out["entries"]], [("a", "done"), ("b", "setup"), ("c", "queued"), ("added", "queued")])
        self.assertEqual((out["entries"][0]["done"], out["entries"][2]["settings"], out["hold"]["by"], out["defaults"], out["landings"], out["lastSessions"]),
                         (["domain-start", "domain-land"], {"effort": "high"}, "a person", {"effort": "high"}, {"n": 2}, {"claude": "s1"}))
        theirs["entries"] = [theirs["entries"][i] for i in (0, 2, 1, 3)]   # move c --before b
        self.assertEqual([e["name"] for e in self.both(mine, theirs)["entries"]], ["a", "c", "b", "added"])

    def test_an_entry_set_aside_stays_set_aside_and_a_removal_stays_a_removal(self):
        mine, theirs = copy.deepcopy(self.base), copy.deepcopy(self.base)
        aside = mine["entries"].pop(1)
        aside["deadLetter"] = {"blocker": {"kind": "person", "why": "x"}}
        mine["deadLetter"] = [aside]
        mine["entries"][0].update(state="done", done=["domain-start", "domain-land"])
        theirs["entries"][1]["settings"]["effort"] = "low"      # set on the entry that is being set aside
        theirs["entries"][0].update(state="removed", disposition="withdrawn")   # remove of the entry that is being landed
        out = self.both(mine, theirs)
        self.assertEqual(([e["name"] for e in out["entries"]], [e["name"] for e in out["deadLetter"]]), (["a", "c"], ["b"]))
        self.assertEqual((out["deadLetter"][0]["settings"], out["deadLetter"][0]["deadLetter"]["blocker"]["kind"]), ({"effort": "low"}, "person"))
        self.assertEqual((out["entries"][0]["state"], out["entries"][0]["disposition"], out["entries"][0]["done"]),
                         ("removed", "withdrawn", ["domain-start", "domain-land"]), "the person's removal stands, with what the landing recorded")

    def test_a_release_leaves_no_mark_and_an_entry_removed_while_it_is_set_aside_is_among_the_entries(self):
        self.base["entries"][1]["deadLetter"] = {"blocker": {"kind": "person", "why": "x"}, "hold": None}
        self.base["deadLetter"] = [self.base["entries"].pop(1)]
        mine, theirs = copy.deepcopy(self.base), copy.deepcopy(self.base)
        mine["deadLetter"][0]["deadLetter"]["archive"] = None
        freed = theirs["deadLetter"].pop()
        freed.pop("deadLetter")
        theirs["entries"].insert(1, freed)
        out = self.both(mine, theirs)
        self.assertEqual(([e["name"] for e in out["entries"]], out.get("deadLetter")), (["a", "b", "c"], []))
        self.assertNotIn("deadLetter", out["entries"][1])
        mine, theirs = copy.deepcopy(self.base), copy.deepcopy(self.base)
        aside = mine["entries"].pop()
        aside["deadLetter"] = {"blocker": {"kind": "person", "why": "y"}, "hold": None}
        mine["deadLetter"].append(aside)
        theirs["entries"][-1].update(state="removed", disposition="withdrawn")
        out = self.both(mine, theirs)
        self.assertEqual(([(e["name"], e["state"]) for e in out["entries"]], [e["name"] for e in out["deadLetter"]]),
                         ([("a", "domain"), ("c", "removed")], ["b"]))

    def test_nothing_changed_on_one_side_gives_the_other(self):
        mine = copy.deepcopy(self.base)
        mine["entries"][0]["state"] = "done"
        self.assertEqual(q.merge_queue(self.base, mine, copy.deepcopy(self.base)), mine)
        self.assertEqual(q.merge_queue(self.base, copy.deepcopy(self.base), mine), mine)


class DurableQueue(unittest.TestCase):
    def test_private_v1_workspaces_can_still_read_the_owner_through_a_final_handover(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = {"version": 1, "entries": [], "defaults": {}}
            q.write(root, data)
            entry = q.new_entry("demo")
            entry.update(state="final", runs={"domain": "demo", "review": "fixer", "final": "author"},
                         done=["domain-start", "review-start", "final-start"], reviewNote={"status": "ok"})
            data["entries"].append(entry)
            for phase in ("final", "done"):
                if phase == "done":
                    entry.update(state="done", finalNote={"status": "ok", "head": ["a"*40]})
                    entry["done"].extend(["domain-land", "checkpoint", "cleanup"])
                with q.locked(root) as live:
                    live["entries"] = copy.deepcopy(data["entries"])
                raw = json.loads((root / q.QUEUE).read_bytes())["entries"][0]
                self.assertEqual(raw["state"], "review" if phase == "final" else "done")
                self.assertEqual(raw["runs"], {"domain": "demo", "review": "fixer"})
                self.assertNotIn("final-start", raw["done"])
                self.assertNotIn("finalNote", raw)
                self.assertEqual(q.read(root), data)
                self.assertFalse(q.intent(root).exists())
            self.assertIn("finalPass", q.storage_record({"entries": [{**entry, "reviewNote": None}]})["entries"][0]["reviewNote"])

    def test_cuts_before_state_after_state_and_after_append_recover_exactly_once(self):
        sys.path.insert(0, str(Path(q.__file__).resolve().parents[2] / "jobs"))
        import attempts
        for cut in ("before state", "after state", "after append"):
            with self.subTest(cut=cut), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                doc = {"version": 1, "entries": [], "defaults": {}}
                q.write(root, doc)
                target = root / q.QUEUE
                changed = {**doc, "entries": [q.new_entry("sample")]}
                write, recover, unlink = attempts.write_durably, q.recover_audit, Path.unlink
                def cut_write(path, data):
                    if path == target and cut == "before state":
                        raise InterruptedError(cut)
                    write(path, data)
                    if path == target and cut == "after state":
                        raise InterruptedError(cut)
                def cut_unlink(path, *args, **kwargs):
                    if path == q.intent(root) and cut == "after append":
                        raise InterruptedError(cut)
                    return unlink(path, *args, **kwargs)
                with mock.patch.object(attempts, "write_durably", cut_write), mock.patch.object(Path, "unlink", cut_unlink):
                    with self.assertRaises(InterruptedError):
                        q.write(root, changed, before=doc)
                q.recover_audit(root)
                q.recover_audit(root)
                self.assertEqual(q.read(root)["entries"], [] if cut == "before state" else changed["entries"])
                records = q.journal_rows(root)
                self.assertEqual(len(records), int(cut != "before state"))
                self.assertFalse((root / q.JOURNAL).exists(), "the frozen log is never written")
                self.assertFalse(q.intent(root).exists())

    def cut_after_the_state(self, root):
        """A queue whose last change, of two decisions, is saved and not yet in its log. The plan for that."""
        self.enterContext(mock.patch.object(os, "fsync"))  # no need to wait for the disk
        doc = {"version": 1, "entries": [], "defaults": {}}
        q.write(root, doc)
        with mock.patch.object(q, "recover_audit", side_effect=[None, InterruptedError]), self.assertRaises(InterruptedError):
            q.write(root, {**doc, "entries": [q.new_entry("one"), q.new_entry("two")]}, before=doc)
        return json.loads(q.intent(root).read_bytes())

    def test_a_damaged_plan_stops_before_its_first_row_and_stays(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan = self.cut_after_the_state(root)
            one, two = plan["files"]
            queue, target = (root / q.QUEUE).read_bytes(), root / two

            def refused(why, files, held=(), **more):
                q.intent(root).write_text(json.dumps({**plan, "files": files, **more}))
                kept = q.intent(root).read_bytes()
                with self.subTest(why, files=files), self.assertRaisesRegex(q.Problem, f"{why}.*Nothing was written.*transition-intent"):
                    q.recover_audit(root)
                self.assertEqual((q.journal_rows(root), q.intent(root).read_bytes(), (root / q.QUEUE).read_bytes()), (list(held), kept, queue))
            day, name = two.rsplit("/", 2)[1:]
            for files, why in (([one], "names 1 file"), ([one, two, two], "names 3 file"), ([], "names 0 file"), (None, "names no file"), ("ab", "names no file"),
                               ([one, one], "decision 2"), ([two, one], "decision 1"), ([one, two[:-17] + "0" * 12 + ".json"], "decision 2"),
                               ([one, two.replace(f"{day}/", "2020-01-01/")], "decision 2"), ([one, two.replace(f"/{name[:8]}T", "/20261399T")], "decision 2"),
                               ([one, "../" + two], "decision 2"), ([one, 7], "decision 2")):
                refused(why, files)
            target.parent.mkdir(parents=True)
            target.write_text('{"action": "another"}\n')
            refused("already holds something else", plan["files"], [{"action": "another"}])
            target.unlink()
            for put, away in ((target.mkdir, target.rmdir), (lambda: os.mkfifo(target), target.unlink), (lambda: target.symlink_to("nowhere"), target.unlink)):
                put()
                refused("no ordinary file", plan["files"])
                away()
            target.parent.rmdir()
            for folder in (target.parent, root / q.JOURNAL_DIR):
                folder.symlink_to(root)
                refused("no ordinary file", plan["files"])
                folder.unlink()
                if folder == target.parent:
                    folder.parent.rmdir()
            q.intent(root).write_text(json.dumps({k: v for k, v in plan.items() if k != "files"}))
            with self.assertRaisesRegex(q.Problem, "names no file"):  # nor is it an older plan, which had an offset instead
                q.recover_audit(root)
            self.assertEqual(q.journal_rows(root), [])
            for rows in ([], None, [plan["rows"][0], 7]):
                refused("has none, or something else", plan["files"][:len(rows or [])], rows=rows)
            target.parent.mkdir(parents=True)
            # The first row is there already. That makes a plan without names no older one.
            (root / one).write_bytes(q.row_bytes(plan["rows"][0]))
            refused("names 0 file", [], plan["rows"][:1])
            q.intent(root).write_text(json.dumps(plan))
            q.recover_audit(root)
            self.assertEqual((q.journal_rows(root), q.intent(root).exists()), (plan["rows"], False))

    def test_a_recovery_that_is_cut_off_goes_on_with_the_same_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan, put = self.cut_after_the_state(root), q._put

            def one_row(root, name, raw):
                if name != plan["files"][0]:
                    raise InterruptedError
                put(root, name, raw)
            with mock.patch.object(q, "_put", one_row), self.assertRaises(InterruptedError):
                q.recover_audit(root)
            self.assertEqual(q.journal_rows(root), plan["rows"][:1])
            with mock.patch.object(Path, "unlink", side_effect=InterruptedError), self.assertRaises(InterruptedError):
                q.recover_audit(root)
            q.append_command(root, {"action": "set", "name": "later"})
            for _ in range(2):
                q.recover_audit(root)
                self.assertEqual(q.journal_rows(root), [*plan["rows"], {"action": "set", "name": "later"}])
            self.assertEqual([str(p.relative_to(root)) for p in q.journal_files(root)][:2], plan["files"])
            self.assertFalse(q.intent(root).exists())

    def test_an_intent_from_before_the_folder_writes_only_the_rows_the_log_lacks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            doc = {"version": 1, "entries": [], "defaults": {}}
            q.write(root, doc)
            changed = {**doc, "entries": [q.new_entry("sample"), q.new_entry("other")]}
            with mock.patch.object(q, "recover_audit", side_effect=[None, InterruptedError("killed after write")]):
                with self.assertRaises(InterruptedError):
                    q.write(root, changed, before=doc)
            plan = json.loads(q.intent(root).read_bytes())
            first, second = plan["rows"]
            # The intent as it was written until 2026-12-07, with the first row already appended to the one file.
            q.intent(root).write_text(json.dumps({k: plan[k] for k in ("before", "after", "rows")} | {"offset": 0, "inode": None}))
            (root / q.JOURNAL).parent.mkdir(parents=True, exist_ok=True)
            (root / q.JOURNAL).write_bytes(q.row_bytes(first))
            q.append_command(root, {"action": "move", "name": "sample"})
            q.recover_audit(root)
            self.assertEqual(q.journal_rows(root), [first, {"action": "move", "name": "sample"}, second])
            self.assertFalse(q.intent(root).exists())

    def test_each_line_is_a_file_named_after_every_line_before_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / q.JOURNAL).parent.mkdir(parents=True)
            (root / q.JOURNAL).write_text('{"action": "add", "name": "old"}\n')
            with mock.patch.object(q.time, "time_ns", return_value=1_796_681_654_000_000_000):  # one instant for all
                for n in range(3):
                    q.append_command(root, {"action": "set", "name": f"e{n}"})
            names = [str(p.relative_to(root)) for p in q.journal_files(root)]
            self.assertEqual(len(set(names)), 3)
            self.assertTrue(all(q.JOURNAL_NAME.fullmatch(n.removeprefix(q.JOURNAL_DIR + "/")) for n in names), names)
            self.assertEqual([r["name"] for r in q.journal_rows(root)], ["old", "e0", "e1", "e2"])
            self.assertEqual([p.read_bytes().count(b"\n") for p in q.journal_files(root)], [1, 1, 1], "a file holds one line")
            self.assertFalse(list((root / q.QUEUE).parent.glob(".journal.*")), "no partial file is left")

    def test_a_decision_is_read_whole_whatever_its_text_holds(self):
        rows = [{"action": "transition", "name": "sample", "reason": f"first{mark}second"}
                for mark in ("\n", "\r\n", "\x0c", "\x1c", "\x85", "\u2028", "\u2029")]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for n, raw in enumerate(map(q.row_bytes, rows)):
                file = root / q.journal_name(n, raw)
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(raw)
            frozen = [q.row_bytes(row).removesuffix(b"\n") for row in rows]
            for ending in (b"\n", b"\r\n", b"\r"):
                with self.subTest(ending=ending):
                    (root / q.JOURNAL).write_bytes(ending.join([*frozen, b"cut off"]))
                    self.assertEqual(q.journal_rows(root), rows * 2)

    def test_old_removed_names_cannot_collapse_during_merge(self):
        gone = {**q.new_entry("sample"), "state": "removed"}
        with self.assertRaisesRegex(q.Problem, "duplicate"):
            q.validate({"version": 1, "defaults": {}, "entries": [gone | {"generation": "a"}, gone | {"generation": "b"}]})

    def test_two_parent_read_pins_the_ordered_first_parent_for_every_path(self):
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".jj").mkdir()
            with mock.patch.object(q.run_common, "jj", side_effect=[subprocess.CompletedProcess([], 0, "first\nsecond", ""),
                                                                    subprocess.CompletedProcess([], 0, "{}", "")]) as called:
                line = q.Landed(root)
                self.assertEqual(line.commit, "first")
                self.assertEqual(line.json("file.json"), {})
            self.assertIn("parents.map", called.call_args_list[0].args[-1])
            self.assertIn("first", called.call_args_list[1].args)
            self.assertTrue(all(call.kwargs["snapshot"] is False for call in called.call_args_list))

    def test_unknown_audit_events_and_a_missing_queue_entry_fail_the_shadow_comparison(self):
        for rows in [[{"action": "transition", "event": "unknown", "from": "queued", "to": "done", "actor": "run"}],
                     [{"action": "add", "name": "unaccounted"}]]:
            self.assertTrue(queue_history.replay(rows, {"defaults": {}, "entries": []})["differences"])


if __name__ == "__main__":
    unittest.main()
