"""Learn from a change using only the records another workspace receives."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from build.checks import escapes, replay  # noqa: E402
from build.checks.cost_tier import cost  # noqa: E402
from factory.commands import changes, tests  # noqa: E402
from factory.run import render  # noqa: E402
from factory.landing import finding_numbers  # noqa: E402


def capture(root, **facts):
    record = {"id": "esc-" + uuid4().hex, "paths": ["jobs/read.py"], "stage": "review",
              "symptom": "Refused the first entry", "evidence": "example.md#first", "next": "Check the reader", **facts}
    path = root / escapes.FOLDER / (record["id"] + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record))
    return record


class Escapes(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(tests, "ROOT", self.root))
        self.enterContext(mock.patch("factory.base.deprecation.explain", return_value=dict(ok=True, findings=[])))
        self.enterContext(mock.patch("factory.base.deprecation.local", return_value=dict(ok=True, findings=[], gaps=[])))

    def test_a_minimal_capture_is_visible_before_attribution_or_a_guard(self):
        first = capture(self.root)
        self.assertEqual(tests.escapes(first["id"]).data["records"], [first])
        self.assertEqual(tests.escapes(search="first ENTRY").data["records"], [first])
        self.assertEqual(tests.escapes("jobs/read.py.bak").data["records"], [])
        with mock.patch("build.checks.test_costs.changed_paths", return_value=["jobs/read.py"]) as diff:
            shown = tests.escapes(changed=True, from_="base")
            diff.assert_called_once_with(self.root, "base")
        self.assertEqual(shown.data["guardHealth"], "no linked guards")
        self.assertIn("No guard recorded", " ".join(shown.lines))
        self.assertIn(first["next"], " ".join(shown.lines))
        query = tests.escapes(needs_work=True).data
        self.assertEqual(query["needsWork"], [first["id"]])
        self.assertEqual(query["followUp"][0]["needs"], ["classification"])
        self.assertEqual(query["followUp"][0]["landedAtDetection"], "unknown")
        capture(self.root, **first, classification="escape")
        self.assertEqual(tests.escapes(needs_work=True).data["followUp"][0]["needs"], ["guard or owned gap", "fix"])
        waiting = dict(first, classification="escape", gap="No safe sample", owner="reader", settledBy="Read the first entry")
        capture(self.root, **waiting)
        item, = tests.escapes(needs_work=True).data["followUp"]
        self.assertTrue(item["ownedGap"])
        self.assertEqual(item["needs"], ["owned gap", "fix", "confirmation"])
        capture(self.root, **dict(waiting, owner="unknown"))
        self.assertFalse(tests.escapes(needs_work=True).data["followUp"][0]["ownedGap"])
        capture(self.root, **first, classification="disputed")
        self.assertEqual(tests.escapes(needs_work=True).data["followUp"][0]["needs"], ["classification"])
        capture(self.root, **first)
        for kind in ("suspected flake", "pre-existing", "new requirement"):
            capture(self.root, classification=kind)
        overview = tests.escapes(patterns=True).data
        self.assertEqual(overview["counts"], {"unknown": 1, "suspected flake": 1, "pre-existing": 1, "new requirement": 1})
        self.assertFalse(overview["patterns"]["cause"])

    def test_an_additional_sighting_and_a_repeat_after_a_fix_count_differently(self):
        selector = "jobs/test_read.py::Reader.test_first"
        facts = dict(vf="VF-102", classification="escape", invariant="Readable entries", component="reader",
                     cause="vocabulary", miss="weak assertion", lesson="Read the first entry.",
                     guards=[{"selector": selector}, {"selector": "replays/reads/pin.json"}])
        first = capture(self.root, **facts, originalRun="first-run", head="a" * 40, fix="b" * 40)
        more = {"run": "later", "stage": "integration", "evidence": "later.md#failure"}
        updated = capture(self.root, **first, sightings=[more])
        self.assertEqual(tests.escapes(patterns=True).data["families"], [])
        repeat = capture(self.root, **facts, head="c" * 40, recurrenceOf=first["id"], stage="automated checks")
        for query in ("VF-102", selector, "jobs/test_read.py", "replays/reads/component.py", "replays/reads/pin.json", "jobs"):
            self.assertCountEqual(tests.escapes(query).data["records"], [updated, repeat])
        self.assertEqual(tests.escapes(selector[:-1]).data["records"], [])
        self.assertEqual(tests.escapes(first["id"]).data["records"], [updated])
        data = tests.escapes(patterns=True).data
        self.assertEqual((data["counts"], data["sightings"]), ({"escape": 2}, 1))
        with mock.patch.object(escapes, "_commits", return_value=set()):
            self.assertCountEqual(tests.escapes(needs_work=True).data["needsWork"], [updated["id"], repeat["id"]])
        family, = data["families"]
        self.assertCountEqual(family["ids"], [first["id"], repeat["id"]])
        self.assertEqual(family["sightings"], 1)
        for changed in ({"miss": "missing integration"}, {"classification": "unknown"}, {"invariant": "Different"}):
            self.assertFalse(escapes.patterns([updated, {**repeat, **changed}])[1]["families"])
        for key in escapes.GROUPS:
            group = data["patterns"][key][facts[key]]
            self.assertCountEqual(group["ids"], [first["id"], repeat["id"]])
            self.assertEqual((group["defects"], group["sightings"]), (2, 1))

    # guards: esc-d5d46656954e4cd2b60c61a3ca3f258d
    def test_a_merge_including_the_fix_cannot_establish_when_the_fault_landed(self):
        import git_objects

        first, fix, merged = ("a"*40, "b"*40, "c"*40)
        (self.root / "audit.md").write_text("# Order\n")
        row = capture(self.root, classification="escape", firstFailure=first, integrated=merged,
                      fix=fix, landedAtDetection="yes", landingEvidence="audit.md#order")

        def read(result, **fields):
            capture(self.root, **{**row, **fields})

            def ancestor(root, *args, **kwargs):
                self.assertEqual(args[:3], ("merge-base", "--is-ancestor", fix))
                return SimpleNamespace(returncode=1 if args[3] == first else result)

            with (mock.patch.object(escapes, "_commits", return_value={first, fix, merged}),
                  mock.patch.object(git_objects, "git", side_effect=ancestor)):
                return tests.escapes(needs_work=True).data["followUp"][0]

        self.assertEqual(read(1)["landedAtDetection"], "yes")
        for code in (0, 128):
            self.assertEqual(read(code)["landedAtDetection"], "unknown")
            self.assertEqual(read(code)["integrated"], "unknown")
        self.assertEqual(read(1, integrated=fix)["landedAtDetection"], "unknown")
        self.assertEqual(read(1, firstFailure=fix)["landedAtDetection"], "unknown")

    # guards: esc-7cceeef719564c5ea95658e00ab147fd esc-5abb12dee55e42beb32f153f2d68ac4b
    def test_each_guard_and_each_landing_fact_needs_its_own_current_evidence(self):
        from build.checks import guard_links

        case = self.root / "test_read.py"
        names = ["Read.test_first", "Read.test_again"]
        folder = self.root / "lib/tests"
        folder.mkdir(parents=True)
        (folder / "costs.json").write_text(json.dumps({"python": [
            dict(file=case.name, name=n, tier="unit") for n in names]}))
        proof = dict(kind="historical", evidence="check.md#control")
        page = self.root / "check.md"
        page.write_text("# Control\n")
        guards = [dict(selector=case.name + "::" + name, claim="Check input", control="Valid input passes") for name in names]
        guards[0]["demonstration"] = proof
        record = capture(self.root, id=escapes.PIN, vf="VF-150", classification="escape", guards=guards,
                         submitted="a"*40, firstFailure="b"*40, fix="c"*40, integrated="d"*40,
                         landingEvidence=proof["evidence"], settledBy="First use", confirmedBy="absent.md")
        marker = "    # guards: " + record["id"] + "\n"
        text = "class Read(unittest.TestCase):\n" + "".join(
            marker + "    def " + name.split(".")[1] + "(self): pass\n" for name in names)
        case.write_text(text)

        def read(**fields):
            capture(self.root, **{**record, **fields})
            with mock.patch.object(replay, "ask", side_effect=AssertionError("follow-up must never replay")):
                return tests.escapes("VF-150", needs_work=True).data["followUp"][0]

        with (mock.patch.object(escapes, "_commits", return_value={ch*40 for ch in "abcd"}),
              mock.patch.object(escapes, "_without_fix", return_value=True)):
            item = read()
            self.assertEqual(item["needs"], ["proof", "confirmation"])
            self.assertEqual(item["unproved"], [guards[1]["selector"]])
            self.assertEqual(item["landedAtDetection"], "unknown")
            self.assertEqual(read(landedAtDetection="no")["landedAtDetection"], "no")
            self.assertEqual(read(landedAtDetection="yes")["landedAtDetection"], "yes")
            self.assertEqual(read(landedAtDetection="yes", integrated="e"*40)["landedAtDetection"], "unknown")
            self.assertEqual(read(fix="stale")["fix"], "unknown")
            guards[1]["demonstration"] = proof
            self.assertEqual(read(confirmedBy=proof["evidence"])["needs"], [])
            for ref, expected, landed in [("check.md#", ["proof", "confirmation"], "unknown"), ("check.md", [], "yes")]:
                proof["evidence"] = ref
                result = read(landedAtDetection="yes", landingEvidence=ref, confirmedBy=ref)
                self.assertEqual((result["needs"], result["landedAtDetection"]), (expected, landed))
            proof["evidence"] = "check.md#control"
            case.write_text(text.replace(marker, "", 1))
            self.assertEqual(read()["unlinked"], [guards[0]["selector"]])
            self.assertEqual(read()["unproved"], [guards[0]["selector"]])
            # The record and test can both be unchanged when the reader lands.
            changed = ["lib/tools/guard_links.py"]
            self.assertEqual(guard_links.validate(self.root, changed, ()),
                             ["test_read.py · source guards and escape records disagree"])
            case.write_text(text)
            self.assertFalse(guard_links.validate(self.root, changed, ()))
            case.write_text(text + marker)
            self.assertIn("link", read(confirmedBy=proof["evidence"])["needs"])
            case.write_text(text)
            page.write_text("# Gone\n")
            stale = read(landedAtDetection="yes", confirmedBy=proof["evidence"])
            self.assertEqual(stale["needs"], ["proof", "confirmation"])
            self.assertEqual(stale["landedAtDetection"], "unknown")
            advisory = tests.escapes(needs_work=True).data
            self.assertIn("0 demonstrated", advisory["guardHealth"])
            self.assertFalse(any(g["demonstrated"] for g in advisory["guards"]))

    def test_a_directory_covers_children_but_not_neighboring_names_or_other_selectors(self):
        row = capture(self.root, paths=["jobs"], component="pins", symbols=["jobs/setup.py::_obtain"])
        self.assertEqual(escapes.lookup(self.root, files=["jobs/other.py"]), [row])
        self.assertEqual(escapes.lookup(self.root, "jobs/other.py"), [row])
        self.assertEqual(escapes.lookup(self.root, "jobs/setup.py::different"), [])
        self.assertEqual(escapes.lookup(self.root, files=["jobs2/other.py"]), [])
        self.assertEqual(escapes.lookup(self.root, "jobs2"), [])
        for word in ("pins", "_obtain"):
            self.assertEqual(tests.escapes(search=word).data["records"], [row])
        for args in ({"search": " "}, {"query": "./"}):
            with self.assertRaises(tests.Refused):
                tests.escapes(**args)

    def test_a_bad_id_or_non_repository_path_cannot_disappear_from_the_count(self):
        first = capture(self.root)
        path = self.root / escapes.FOLDER / (first["id"] + ".json")
        invalid = ("/outside", "./jobs/setup.py", "jobs/setup.py/", "jobs//setup.py", "jobs/../setup.py")
        for contents in ("{", json.dumps(dict(first, id="other")), *(json.dumps(dict(first, paths=[p])) for p in invalid)):
            path.write_text(contents)
            with self.assertRaises(tests.Refused):
                tests.escapes(patterns=True)
        path.unlink()
        path.parent.rmdir()
        path.parent.write_text("misplaced file")
        with self.assertRaises(tests.Refused):
            tests.escapes(patterns=True)

    def test_handoff_uses_the_existing_diff_and_keeps_the_check_verdict(self):
        record = capture(self.root, owner="reader", next="Ask about the first real delivery")
        file = f"{escapes.FOLDER}/{record['id']}.json"
        result = tests.Said(0, '- Escapes none\nITL test evidence {"run":"r1","suites":[]}\ndefault tier: 1 passed', Path("log"))
        with (mock.patch("build.checks.test_costs.changed_paths", return_value=[file]) as changed,
              mock.patch.object(changes, "tool", return_value=result)):
            check = changes.check(from_="base")
            changed.assert_called_once()
            self.assertEqual(check.code, 0)
            self.assertEqual(check.data["tests"]["run"], "r1")
            self.assertEqual(check.data["tests"]["related"], [record["id"]])
            self.assertEqual(check.data["tests"]["changedIds"], [record["id"]])
            self.assertIn("Changed escape records  " + record["id"], check.lines)
            self.assertNotIn("guardSelection", check.data["tests"])
            self.assertIn(record["next"], "\n".join(check.lines))
            self.assertIn("guard health no linked guards", "\n".join(check.lines))
            self.assertNotIn("Guard comparison", render(check))
            empty = self.rendered_check(file, guardSelection=[])
            self.assertEqual(empty.data["tests"]["guardSelection"], [])
            self.assertNotIn("Guard comparison", render(empty))
            selector = "jobs/test_read.py::Reader.test_first"
            capture(self.root, **record, guards=[dict(selector=selector)])
            item = dict(escape=record["id"], selector=selector, status="matched")
            for values, expected in (([item], "matched"), ([item, item], "ambiguous"),
                                     ([dict(item, escape="different")], "unavailable"),
                                     ([dict(item, status="time filter")], "time filter"),
                                     ([dict(item, status="planned")], "unavailable")):
                lines, data = tests.handoff([file], None, 'ITL test evidence ' + json.dumps(dict(run="r1", guardSelection=values)))
                self.assertEqual(data["guardSelection"], [dict(item, status=expected)])
                self.assertEqual(any(line.startswith("Guard " + expected) for line in lines), expected != "matched")
            self.comparison_with_a_linked_guard(file, item)
            (self.root / file).write_text("{")
            check = changes.check()
            self.assertEqual(check.code, 0)
            self.assertEqual(check.data["tests"]["changedIds"], [record["id"]])
            self.assertIn("lessons unavailable", "\n".join(check.lines))
            with mock.patch.object(changes, "tool", return_value=tests.Said(1, "failed", Path("log"))):
                self.assertEqual(changes.check().code, 1)

    def rendered_check(self, file, *, failed=False, crowded=True, **evidence):
        suites = [dict(state="verified-retry", target=f"test_{i}.py") for i in range(17)] if crowded else []
        if failed:
            suites.append(dict(state="failed/incomplete", target="test_bad.py", firstFailure=dict(names=["Bad.test_one"])))
        receipt = dict(run="r1", suites=suites, **evidence)
        message = "" if "guardSelection" in evidence else "guards of earlier defects: not compared, ValueError: private details differ\n"
        text = message + "ITL test evidence " + json.dumps(receipt) + "\ndefault tier: " + ("17 of 18" if failed else "17 of 17") + " passed"

        def answer(path, *args):
            return tests.Said(int(failed), text, Path("log")) if path == changes.RUNNER else tests.Said(0, "", Path("log"))

        with (mock.patch("build.checks.test_costs.changed_paths", return_value=[file]) as diff, mock.patch.object(changes, "tool", side_effect=answer) as tools):
            check = changes.check()
            diff.assert_called_once()
            self.assertEqual(sum(c.args[0] == changes.RUNNER for c in tools.call_args_list), 1)
        self.assertEqual(check.code, int(failed))
        if crowded:
            self.assertIn("more lines with --full", render(check))
        self.assertNotIn("private details", render(check, full=True))
        return check

    def comparison_with_a_linked_guard(self, file, item):
        source = self.root / "jobs/test_read.py"
        source.parent.mkdir(exist_ok=True)
        source.write_text(f"class Reader(unittest.TestCase):\n    # guards: {item['escape']}\n    def test_first(self): pass\n")
        inventory = self.root / "lib/tests/costs.json"
        inventory.parent.mkdir(parents=True)
        inventory.write_text(json.dumps(dict(python=[dict(file="jobs/test_read.py", name="Reader.test_first", tier="unit")])))
        missing = self.rendered_check(file)
        self.assertIn("ok    tests: 17 of 17 passed", render(missing))
        self.assertIn("Guard comparison missing", render(missing))
        self.assertIn("1 linked", render(missing, full=True))
        self.assertNotIn("guardSelection", json.loads(render(missing, as_json=True))["tests"])
        for values, status in (([item], "matched"), ([], "unavailable"), (None, "unavailable"),
                               (["private details differ"], "unavailable"), ([item, item], "ambiguous"),
                               ([dict(item, status="time filter")], "time filter"), ([dict(item, selector="other")], "unavailable")):
            with self.subTest(values=values):
                shown = self.rendered_check(file, guardSelection=values)
                data = json.loads(render(shown, as_json=True))["tests"]
                self.assertEqual(data["guardHealth"], missing.data["tests"]["guardHealth"])
                self.assertEqual(data["guardSelection"], [dict(item, status=status)])
                self.assertIn("1 " + status, render(shown))
                self.assertNotIn("Guard comparison missing", render(shown))
                self.assertIn(item["selector"], render(shown, full=True))
        failed = self.rendered_check(file, failed=True)
        for line in ("STOP  tests", "Guard comparison missing", "failed: test_bad.py", "Bad.test_one"):
            self.assertIn(line, render(failed))

    def test_replay_refusal_follows_the_exact_case_even_at_equal_totals(self):
        from build.checks import default_run, guard_evidence, run_evidence

        folder = self.root / "replays/example"
        folder.mkdir(parents=True)
        (folder / "component.py").touch()
        component = SimpleNamespace(name="example", folder=folder, broken=None)
        for key in "abc":
            case = dict(id=key, input=key, answer=True)
            (folder / f"{key}.json").write_text(json.dumps(case))
            guard = dict(selector=f"replays/example/{key}.json", caseId=key, digest=replay.case_digest(case))
            capture(self.root, id="esc-" + key*32, guards=[guard])
        file = "jobs/read.py"
        plan = guard_evidence.planned(self.root, [file], dict(python=[], rust=[]), [], [], True)
        run = SimpleNamespace(folder=self.root / "r1", doc=dict(schema="test-run/v1", id="r1", result="clean-pass",
                              treeVerified=True, tree="d"*40, endTree="d"*40))
        path = self.root / "outcomes.json"
        for refused in "ab":
            def answer(_, key):
                if key == refused:
                    raise replay.Refused("private details")
                return True if key == "c" else {"raises": "ValueError", "says": "private details"}

            with mock.patch.object(replay, "ROOT", self.root), mock.patch.object(replay, "components", return_value=[component]), \
                    mock.patch.object(replay, "ask", side_effect=answer):
                _, complete = replay.run(outcomes=(cases := []))
            path.write_text(json.dumps(dict(schema="saved-replays/v1", complete=complete, history="not requested", cases=cases)))
            run_evidence.Run.saved_replays(run, path, 0)
            selected = guard_evidence.selection(self.root, plan, run)
            self.assertEqual(run.doc["replaySummary"]["counts"], {"refused": 1, "unavailable": 1, "matched": 1})
            for failed in (False, True):
                shown = self.rendered_check(file, failed=failed, crowded=failed, guardSelection=selected,
                                            replaySummary=run.doc["replaySummary"])
                short, full = render(shown), render(shown, full=True)
                verdict = short.splitlines()[0]
                self.assertTrue(verdict.startswith("STOP" if failed else "ok"))
                for status in ("refused", "unavailable", "matched"):
                    self.assertIn("1 " + status, verdict)
                for key in "ab":
                    status = "refused" if key == refused else "unavailable"
                    line = f"Guard {status}  esc-{key*32}  replays/example/{key}.json"
                    self.assertIn(line, full.splitlines())
                    if not failed:
                        self.assertIn(line, short.splitlines())
                self.assertEqual(json.loads(render(shown, as_json=True))["tests"]["guardSelection"], selected)

        missing = self.rendered_check(file)
        self.assertNotIn("guardSelection", missing.data["tests"])
        self.assertIn("Guard comparison missing", render(missing).splitlines()[0])
        passed = next(row for row in selected if row["status"] == "matched")
        for rows, expected in (([], "unavailable"), ([passed, passed], "ambiguous"),
                               ([dict(passed, selector="other")], "unavailable"),
                               ([dict(passed, escape=selected[0]["escape"])], "unavailable"),
                               ([dict(passed, status="private details differ")], "unavailable"),
                               ([dict(passed, status="planned")], "unavailable"),
                               ([dict(passed, status="left out")], "unavailable"),
                               ([dict(passed, status=["matched"])], "unavailable")):
            check = self.rendered_check(file, guardSelection=rows)
            self.assertEqual([g["status"] for g in check.data["tests"]["guardSelection"]], ["unavailable", "unavailable", expected])

        # The runner checked the end tree once. Guard selection checks it again and may lose the diff.
        run.doc["endTree"] = "e"*40
        with mock.patch.object(default_run, "_out", side_effect=["verification/results/example"] + [None] * len(plan)):
            run.doc["treeVerified"] = default_run.covers(run.doc["tree"], run.doc["endTree"], self.root)
            stale = guard_evidence.selection(self.root, plan, run)
        self.assertEqual([g["status"] for g in stale], ["stale tree"] * 3)
        shown = self.rendered_check(file, guardSelection=stale)
        self.assertIn("3 stale tree", render(shown).splitlines()[0])
        self.assertEqual(shown.data["tests"]["guardSelection"], stale)

    @cost("tool")
    def test_two_independent_captures_survive_merge_numbering_and_replay_maintenance(self):
        # Two work trees and indexes on the same Git parent. No real run, shared record or counter.
        root = self.root / "line"
        root.mkdir()
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}

        def git(*args, tree=root):
            local = dict(env, GIT_DIR=str(root / ".git"), GIT_INDEX_FILE=str(self.root / (tree.name + ".index")))
            return subprocess.check_output(["git", "-C", str(root), "--work-tree=" + str(tree), "-c", "user.name=t",
                                            "-c", "user.email=t@example.invalid", *args], env=local, text=True).strip()

        git("init", "-q")
        vf = finding_numbers.PREFIX + "reader-example"
        page = root / finding_numbers.PAGE
        page.parent.mkdir()
        page.write_text(f"### {vf}: reader\n")
        git("add", ".")
        base = git("commit-tree", git("write-tree"), "-m", "fixture")
        heads, discoveries = [], []
        for name in ("a", "b"):
            tree = self.root / name
            tree.mkdir()
            git("read-tree", "--reset", "-u", base, tree=tree)
            row = capture(tree, vf=vf, paths=[f"{name}.py"], symptom=f"broken {name}", classification="escape")
            discoveries.append(row)
            git("add", ".", tree=tree)
            heads.append(git("commit-tree", git("write-tree", tree=tree), "-p", base, "-m", name))
        git("read-tree", "--reset", "-u", git("merge-tree", "--write-tree", *heads))
        with mock.patch.dict(os.environ, GIT_INDEX_FILE=str(self.root / "line.index")):
            number = finding_numbers.number(root, others=set())["numbered"][vf]
        expected = [dict(r, vf=number) for r in discoveries]
        folder = root / "replays/reads"
        folder.mkdir(parents=True)
        reader = SimpleNamespace(name="reads", folder=folder, answer=lambda x: "now",
                                 history=lambda: iter([("one", {}, "now")]))
        with mock.patch.object(replay, "ROOT", root):
            replay.save_made_up(reader, "first", "old answer", {}, "before")
            replay.accept(reader, "corrected")
        self.assertEqual(replay.right(next(iter(replay.cases(reader).values()))), "now")
        self.assertCountEqual(escapes.lookup(root, vf), expected)
        self.assertCountEqual(escapes.lookup(root, number), expected)


if __name__ == "__main__":
    unittest.main()
