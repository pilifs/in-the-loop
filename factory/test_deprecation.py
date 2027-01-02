"""Small controls for the policy language, pinned reader and public answers."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base import deprecation as d
from cost_tier import cost

RULE = "factory/deprecations/legacy.json"
TARGET = "llm-dlc/tools/legacy.py"
CALLER = "factory/commands/read.py"
BASE = {"id": "legacy", "schema": "factory-deprecation/v1", "owner": "base", "mode": "no-new-uses",
        "reason": "Use the public API.", "replacement": {"pythonModule": "factory.base.api"}, "targets": {"files": [TARGET]}}


def tree(**options):
    return {RULE: json.dumps(BASE | options), TARGET: "", "factory/base/api.py": ""}


class Decisions(unittest.TestCase):
    def test_reject_malformed_and_circular_records(self):
        cases = [dict(typo=True), dict(owner=""), dict(targets={}), dict(targets={"files": []}),
                 dict(targets={"areas": ["missing"]}), dict(interfaces={}), dict(interfaces={"tool": 1}),
                 dict(replacement={"path": TARGET}), dict(replacement={"pythonModule": "absent"}),
                 dict(noNewFiles=True, mode="warn"), dict(visibleTo={"trees": ["pkg/"]})]
        for path in ("/other", "./other", "a//b", "..", "a/../b", "a/*.py", "missing", "LLM-dlc/tools/legacy.py"):
            cases.append(dict(targets={"files": [path]}))
        base = tree()
        other = "factory/deprecations/other.json"
        for invalid in [tree(**change) for change in cases] + [
            {RULE: base[RULE].replace('"id":', '"id":"another","id":')}, {other: base[RULE]},
            {other: json.dumps(dict(BASE, id="reverse", targets={"files": ["factory/base/api.py"]}, replacement={"path": TARGET}))}
        ]:
            with self.subTest(invalid=invalid):
                decision = d.replay(base, base | invalid)
                self.assertFalse(decision["ok"])
                self.assertIn("factory/deprecations/", decision["gaps"][0]["reason"])

    def test_visibility_is_independent_of_public_entry_and_other_rules(self):
        base = tree(mode="visibility", targets={"trees": ["factory/base/"]}, visibleTo={"trees": ["factory/base/"]},
                    public=["factory/base/api.py"])
        base["factory/base/storage.py"] = ""
        edit = {CALLER: "from ..base import api", "factory/base/api.py": "from . import storage"}
        self.assertTrue(d.replay(base, base | edit)["ok"])
        bad = {CALLER: "from ..base import storage"}
        self.assertFalse(d.replay(base, base | bad)["ok"])
        second = dict(BASE, id="another", mode="warn", targets={"files": ["factory/base/storage.py"]})
        base["factory/deprecations/another.json"] = json.dumps(second)
        self.assertEqual({r["stop"] for r in d.replay(base, base | bad)["findings"]}, {True, False})

    def test_area_rules_follow_membership_without_allowing_self_exemption(self):
        base = tree(targets={"areas": ["old"]}, noNewFiles=True)
        area_map = "FOLDERS = {'factory/base': 'base'}\nAREAS = {'base': '', 'old': 'legacy another'}"
        base[d.MAP] = area_map
        base["llm-dlc/tools/another.py"] = ""
        self.assertFalse(d.replay(base, base | {CALLER: "import legacy", d.MAP: area_map.replace("legacy ", "")})["ok"])
        proposed = d.snapshot("example", base | {d.MAP: area_map.replace("another", "another proposed")})
        self.assertEqual(d.lookup(proposed, "llm-dlc/tools/proposed.py")["area"], "old")
        self.assertFalse(d.replay(base, base | {d.MAP: area_map.replace("another", "another proposed"),
                                              "llm-dlc/tools/proposed.py": ""})["ok"])
        self.assertTrue(d.replay(base, base | {"llm-dlc/tools/test_legacy.py": ""})["ok"])

    def test_operation_uses_declared_words_and_ignores_options(self):
        base = tree(mode="warn", interfaces={"tool": True, "subcommands": ["writer land-candidate"]})
        src = f"from factory.areas import tool\ntool('{TARGET}', 'hold', '--reason', 'a')"
        base[CALLER] = src
        self.assertFalse(d.replay(base, base | {CALLER: src.replace("'a'", "'b'")})["findings"])
        for spelling, verb in (("'another'", "another"), ("'writer','land-candidate'", "writer land-candidate")):
            after = base | {CALLER: src.replace("'hold'", spelling)}
            result = d.replay(base, after)
            self.assertTrue(result["ok"])
            self.assertEqual([row["operation"] for row in result["findings"]], [verb])

    def test_unreadable_source_stops_strict_checks_and_dynamic_uses_stay_advisory(self):
        for mode in ("warn", "no-new-uses"):
            base = tree(mode=mode)
            result = d.replay(base, base | {CALLER: "this is invalid python"})
            self.assertEqual(result["ok"], mode == "warn")
            self.assertTrue(result["gaps"])
        for edit in ({CALLER: "from factory.areas import load\nload(name)"},
                     {CALLER: "import legacy", "jobs/legacy.py": ""}):
            result = d.replay(base, base | edit)
            self.assertTrue(result["ok"])
            self.assertTrue(result["gaps"])
        after = base | {TARGET: '"""Moved to factory/base/missing.py."""', CALLER: "import legacy"}
        self.assertFalse(d.replay(base, after)["ok"])

    def test_retirement_needs_a_complete_entry_and_same_id(self):
        base = tree()
        register = """# Register

## Entries

### legacy

- **Status:** retired
- **What it was:** compatibility
- **Replaced by:** package
- **Names:** `legacy`
- **Files:** `llm-dlc/tools/legacy.py`
- **Removed in:** change `kkkkllllmmmm`
"""
        for text in ("", register.replace("retired", "planned"), register.replace("### legacy", "### other"), register):
            after = {"llm-dlc/retired.md": text}
            self.assertEqual(d.replay(base, after)["ok"], text == register)

    def test_reverse_paths_separate_test_mentions_and_dynamic_calls(self):
        paths = tree() | {CALLER: "import legacy\nfrom factory.areas import load\nload(name)",
                          "test_read.py": "from factory.commands import read", "README.md": TARGET}
        result = d.inventory(d.snapshot("example", paths), TARGET)
        self.assertEqual(result["groups"], {"confirmed import": 1, "text mention": 1})
        self.assertEqual(result["indirect"], [["test_read.py", CALLER, TARGET]])
        self.assertEqual(result["gaps"][0]["line"], 3)

    # guards: esc-31d968b15969455981ca6b044c1968fe esc-f7650faa9b2345108160e1495626987d
    def test_a_guide_that_moved_is_still_read_for_mentions(self):
        read = ("README.md", "factory/clients/README.md", "build/orchestration/clients/README.md", "factory/base/README.md", "build/libs/README.md",
                "core/engine/guide.md", "build/checks/README.md", "build/anywhere/deep/README.md", ".claude/skills/pairs/pair.md", "llm-dlc/tools/feature-loop.sh")
        records = ("verification/experiments/one/README.md", "nowhere/deep/README.md", "llm-dlc/loops/one-results.md", "llm-dlc/README.md", "core/engine/guide.txt")
        result = d.inventory(d.snapshot("example", tree() | {path: "see " + TARGET for path in read + records}), TARGET)
        self.assertEqual({row["caller"] for row in result["callers"] if row["kind"] == "mention"}, set(read))

    def test_a_folder_moves_with_its_rule_map_and_rules_and_stays_closed(self):
        old, new = "factory/base/", "build/libs/"
        rule = dict(BASE, mode="visibility", targets={"files": [old + "a.py", old + "b.py"]}, visibleTo={"trees": [old]},
                    replacement={"pythonModule": "factory.base.api"})
        base = {RULE: json.dumps(rule), old + "a.py": "A = 1", old + "b.py": "B = 1", old + "api.py": "from . import a, b",
                d.MAP: "FOLDERS = {'factory/base': 'base', 'build/libs': 'base', 'factory/commands': 'commands'}\nAREAS = {'base': '', 'commands': ''}"}
        there = {path.replace(old, new): data for path, data in base.items() if path.startswith(old)}
        gone = dict.fromkeys(path for path in base if path.startswith(old))
        place = "build/checks/deprecations/legacy.json"
        there[place] = base[RULE].replace(old, new).replace("factory.base", "build.libs")

        def after(*edits):
            tree = dict(base)
            for edit in edits:
                tree.update(edit)
            return {path: data for path, data in tree.items() if data is not None}

        moved = after(gone, {RULE: None}, there)
        self.assertTrue(d.replay(base, moved)["ok"], d.replay(base, moved))
        self.assertEqual(d.lookup(d.snapshot("moved", moved), new + "a.py")["area"], "base")
        self.assertFalse(d.replay(moved, moved | {CALLER: "from build.libs import a"})["ok"])
        self.assertTrue(d.replay(moved, moved | {CALLER: "from build.libs import api"})["ok"])
        # An edit on the way, a file left out of the rule and a second set of rules each need a look of their own.
        self.assertFalse(d.replay(base, moved | {new + "b.py": "B = 2"})["ok"])
        self.assertFalse(d.replay(base, moved | {place: there[place].replace(f', "{new}b.py"', "")})["ok"])
        for twice in ({RULE: base[RULE], old + "a.py": "A = 1", old + "b.py": "B = 1", old + "api.py": ""}, {d.MAP: base[d.MAP]}):
            self.assertIn("at two places", d.replay(moved, moved | twice)["gaps"][0]["reason"])
        # A name left behind is no second map, and it still leads to the file.
        left = moved | {d.MAP: '"""Moved to build/libs/area_map.py."""', CALLER: "import factory.base.area_map"}
        self.assertTrue(d.replay(moved, left)["ok"])
        self.assertEqual(d.snapshot("left", left).moves, {d.MAP: new + "area_map.py"})

    def test_the_test_runner_keeps_an_old_name_although_it_is_called_like_a_test(self):
        """A rule about the moved runner reaches a caller of its bare name. A real test leaves no name that leads anywhere."""
        names = {stem: (f"lib/tools/{stem}.py", f"build/checks/{stem}.py") for stem in ("test_costs", "test_replay")}
        left = {old: f'#!/usr/bin/env python3\n"""Moved to {new}. This file keeps the old name working."""' for old, new in names.values()}
        old, new = names["test_costs"]
        rule = json.dumps(BASE | {"targets": {"files": [new]}, "replacement": {"procedure": "Ask."}})
        base = left | {new: "" for _, new in names.values()} | {RULE: rule}
        self.assertEqual(d.snapshot("left", base).moves, {old: new})
        decision = d.replay(base, base | {CALLER: "import test_costs"})
        self.assertEqual([(row["alias"], row["target"]) for row in decision["findings"] if row["stop"]], [(old, new)])

    # guards: esc-eecbcd1f7be54bd3acce972f8d720955
    def test_a_bare_name_beside_its_own_destination_is_one_module_and_every_other_pair_stays_two(self):
        old, new, call = "lib/tools/tool.py", "build/checks/tool.py", {CALLER: "import tool"}
        rule = json.dumps(BASE | {"targets": {"files": [new]}, "replacement": {"procedure": "Ask."}})
        left = {old: f'"""Moved to {new}. This file keeps the old name working."""', new: ""}
        # Closing the destination or the name left behind stops a new use, and a use that was there stays allowed.
        for target in (new, old):
            base = left | {RULE: rule.replace(new, target)}
            decision = d.replay(base, base | call)
            self.assertEqual([(row["alias"], row["target"]) for row in decision["findings"] if row["stop"]], [(old, new)], target)
            self.assertTrue(d.replay(base | call, base | call | {CALLER: "import tool\nX = 1"})["ok"])
        # The bare name can be what a rule recommends.
        self.assertTrue(d.replay(left | tree(), left | tree(replacement={"pythonModule": "tool"}))["ok"])
        for other in ({old: "X = 1"}, {"llm-dlc/tools/tool.py": left[old]}, {"jobs/tool.py": ""}):
            two = left | other | {RULE: rule}
            decision = d.replay(two, two | call)
            self.assertEqual([gap["reason"] for gap in decision["gaps"]], ["ambiguous module"], other)
        # A chain of two forwarders still reaches the final owner, and a forwarding cycle stops admission.
        flat, mid, final = "llm-dlc/tools/chained.py", "factory/landing/chained.py", "build/landing/chained.py"
        chained = {flat: f'"""Moved to {mid}. This file keeps the old name working."""',
                   mid: f'"""Moved to {final}. This file keeps the old name working."""',
                   final: "", RULE: json.dumps(BASE | {"targets": {"files": [final]}, "replacement": {"procedure": "Ask."}})}
        decision = d.replay(chained, chained | {CALLER: "import chained"})
        self.assertEqual([(row["alias"], row["target"]) for row in decision["findings"] if row["stop"]], [(flat, final)])
        self.assertFalse(decision["ok"])
        a, b = "factory/landing/loop_a.py", "factory/landing/loop_b.py"
        cycle = {a: f'"""Moved to {b}. This file keeps the old name working."""',
                 b: f'"""Moved to {a}. This file keeps the old name working."""',
                 RULE: json.dumps(BASE | {"targets": {"files": [a]}, "replacement": {"procedure": "Ask."}})}
        cyclic = d.replay(cycle, cycle | {CALLER: "import factory.landing.loop_a"})
        self.assertFalse(cyclic["ok"])
        self.assertEqual([gap["reason"] for gap in cyclic["gaps"] if gap["stop"]], ["circular module forwarding"])

    def test_new_tool_resolution_rechecks_unchanged_users(self):
        base = tree(targets={"trees": ["scripts/"]})
        base.update({"scripts/one": "", CALLER: "from factory.areas import tool\ntool('./scripts/two', 'run')"})
        old, new = d.snapshot("a", base), d.snapshot("b", base | {"scripts/two": ""})
        for cold in (False, True):
            self.assertFalse(d.compare(old, new, {"scripts/two"}, cold=cold)["ok"])

    def test_closed_helper_folders_allow_existing_launchers_and_external_callers(self):
        root = Path(__file__).resolve().parents[1]
        for folder, dest in (("factory/base", "build/libs"), ("lib/tools", "build/checks")):
            with self.subTest(folder=folder):
                rule = "build/checks/deprecations/" + folder.replace("/", "-") + "-legacy-tree.json"
                old, new = folder + "/launch.py", dest + "/launch.py"
                stub = f'"""Moved to {new}."""\n'
                before = {rule: (root / rule).read_text(), old: stub, new: "", folder + "/other.py": ""}
                self.assertTrue(d.replay(before, before | {old: stub + "# maintenance"})["ok"])
                self.assertTrue(d.replay(before, before | {dest + "/more.py": ""})["ok"])
                for item in ("more.py", "nested/data.json"):
                    result = d.replay(before, before | {folder + "/" + item: ""})
                    self.assertFalse(result["ok"])
                    self.assertEqual(result["findings"][0]["message"], "closed to new files")
                use = f'from build.commands.areas import tool\ntool("{old}", "run")'
                self.assertTrue(d.replay(before, before | {"build/commands/client.py": use})["ok"])
                self.assertFalse(d.replay(before, before | {folder + "/other.py": use})["ok"])

    def test_core_and_projects_forwarders_are_recognized_and_checked(self):
        root = Path(__file__).resolve().parents[1]
        folder = "build/checks/deprecations"
        base = {
            "engine/python/itl.py": '"""Moved to core/engine/python/itl.py."""\n',
            "core/engine/python/itl.py": "",
            "jobs/jdk.py": '"""Moved to projects/java-proof-workflow/workloads/jdk.py."""\n',
            "projects/java-proof-workflow/workloads/jdk.py": "",
            "core/engine/README.md": "",
            "core/engine/python/README.md": "",
            "loops/run_review.py": '"""Moved to projects/run_review.py."""\n',
            "projects/run_review.py": "",
            "projects/README.md": "",
            "loops/pelican-swarm-benchmark/art.py": '"""Moved to projects/pelican-swarm-benchmark/art.py."""\n',
            "projects/pelican-swarm-benchmark/art.py": "",
            "build/libs/area_map.py": (root / "build/libs/area_map.py").read_text(),
        }
        # Exercise the shipped rules, including their caller scopes and real target lists.
        for name in ("engine-legacy-tree", "engine-python-old-imports", "loops-shared-review-old-paths",
                     "llm-dlc-tools-moved-forwarders"):
            path = f"{folder}/{name}.json"
            base[path] = (root / path).read_text()
            for target in json.loads(base[path])["targets"].get("files", []):
                base.setdefault(target, "")
        snap = d.snapshot("moved", base)
        self.assertEqual(snap.moves["engine/python/itl.py"], "core/engine/python/itl.py")
        self.assertEqual(snap.moves["loops/run_review.py"], "projects/run_review.py")
        launcher = d.lookup(snap, "jobs/jdk.py")
        self.assertEqual((launcher["area"], launcher["forwarding"]),
                         ("base", "projects/java-proof-workflow/workloads/jdk.py"))
        self.assertEqual(d.lookup(snap, "loops/pelican-swarm-benchmark/art.py")["forwarding"],
                         "projects/pelican-swarm-benchmark/art.py")
        self.assertFalse(d.replay(base, base | {"engine/extra.py": ""})["ok"])
        warning = d.replay(base, base | {CALLER: "from engine.python import itl\n"})
        self.assertTrue(warning["ok"])
        self.assertEqual([r["rule"] for r in warning["findings"]], ["engine-python-old-imports"])
        for text, rule in (("from loops import run_review", "loops-shared-review-old-paths"),
                           ("import case_material", "llm-dlc-tools-moved-forwarders"),
                           ('from build.commands.areas import tool\ntool("engine/python/itl.py")', "engine-legacy-tree")):
            with self.subTest(text=text):
                after = base | {"build/commands/client.py": text}
                result = d.replay(base, after)
                self.assertEqual([r["rule"] for r in result["findings"] if r["stop"]], [rule])
                self.assertTrue(d.replay(after, after | {"build/commands/client.py": text + "\n"})["ok"])
        self.assertTrue(d.replay(base, base | {CALLER: "from projects import run_review"})["ok"])
        self.assertTrue(d.replay(base, base | {"factory/commands/test_compat.py": "from loops import run_review"})["ok"])

    # guards: esc-cde7fdad113343e386b970ace90f8154
    def test_a_folder_without_an_area_is_held_to_the_rules_for_production(self):
        root = Path(__file__).resolve().parents[1]
        rule = "build/checks/deprecations/llm-dlc-tools-moved-forwarders.json"
        before = {rule: (root / rule).read_text(), "build/libs/area_map.py": (root / "build/libs/area_map.py").read_text()}
        for target in json.loads(before[rule])["targets"]["files"]:
            before.setdefault(target, "")
        for path, ok in (("build/landing/more.py", False), ("build/landing/new/more.py", False), ("build/publication/new/more.py", False),
                         ("build/observability/new/deep/more.py", False), ("build/orchestration/pairs/new/more.py", False), ("factory/unknown/more.py", False),
                         ("build/landing/new/test_more.py", True), ("jobs/fixtures/more.py", True), ("verification/projects/one/more.py", True), ("briefs/more.py", True)):
            with self.subTest(path):
                result = d.replay(before, before | {path: "import queue_state\n"})
                self.assertEqual(result["ok"], ok, [row["message"] for row in result["findings"]])
        # An existing use stays as it is, and one that loses its area is no new freedom either.
        old = before | {"build/landing/new/more.py": "import queue_state\n"}
        self.assertTrue(d.replay(old, old | {"build/landing/new/more.py": "import queue_state\n# edited\n"})["ok"])
        self.assertFalse(d.replay(old, old | {"build/landing/new/more.py": "import queue_state\nimport queue_keeping\n"})["ok"])

    def test_a_file_in_a_folder_without_an_owner_is_refused_until_the_map_names_it(self):
        root = Path(__file__).resolve().parents[1]
        rule, table = "build/checks/deprecations/doc-links-short-name.json", "build/libs/area_map.py"
        before = {rule: (root / rule).read_text(), table: (root / table).read_text(), "llm-dlc/tools/doc_links.py": "", "factory/older/doc_links.py": "",
                  "build/landing/land.py": "", "factory/briefs/order.py": "", "build/libs/refs.py": ""}

        def owned(*folders):
            return {table: before[table].replace("FOLDERS = {", "FOLDERS = {" + "".join(f'"{folder}": "commands", ' for folder in folders), 1)}

        def stops(after):
            return [(row["path"], row["message"], row["action"]) for row in d.replay(before, before | after)["findings"] if row["stop"]]

        for folder in ("build/landing/new", "build/orchestration/new", "build/orchestration/pairs/new", "build/publication/viewer/new", "factory/unknown/deeper"):
            file = f"{folder}/reader.py"
            # A forbidden link into the folder changes nothing. The border tests ask about the link, and this check about the owner.
            for link in ({}, {"build/libs/refs.py": f"from {folder.replace('/', '.')} import reader\n"}):
                with self.subTest(folder, link=bool(link)):
                    (path, message, action), = stops({file: "", **link})
                    self.assertEqual((path, message), (file, f"the folder {folder} has no owner"))
                    self.assertIn(f'Add "{folder}" with its area to FOLDERS in {table}', action)
                    self.assertEqual(stops({file: "", **link, **owned(folder)}), [])
        # A move passes if it brings the folder and its entry together, or if the folder has one already.
        gone = {path: text for path, text in before.items() if path != "factory/briefs/order.py"}
        for target, entry in (("build/orchestration/queue/order.py", {}), ("build/orchestration/new/order.py", owned("build/orchestration/new"))):
            self.assertTrue(d.replay(before, gone | {target: "", "factory/briefs/order.py": f'"""Moved to {target}."""\n', **entry})["ok"], target)
        self.assertFalse(d.replay(before, gone | {"build/orchestration/new/order.py": ""})["ok"])
        # A module in the flat folder gets its area by name. An entry that is taken away leaves its files without an owner.
        self.assertIn("AREAS", stops({"llm-dlc/tools/brand_new_helper.py": ""})[0][2])
        later = before | owned("build/landing/new") | {"build/landing/new/reader.py": ""}
        self.assertFalse(d.replay(later, later | {table: before[table]})["ok"])
        for path in ("build/landing/new/test_reader.py", "build/landing/new/events.toml", "jobs/fixtures/new/dates.py", "build/jobs/target/made.py", "build/landing/new/.cache/made.py",
                     "verification/projects/one/new/check.py", "projects/one/new/tool.py", "build/landing/more.py", "jobs/new/part.py",
                     "build/jobs/__init__.py", "build/checks/__init__.py", "build/landing/__init__.py"):
            with self.subTest(path):
                self.assertEqual(stops({path: ""}), [])

    # guards: esc-80b5913e641e4bd9959b0d2ebd64e373
    def test_the_admission_and_the_border_check_agree_on_who_needs_an_owner(self):
        from factory import borders
        root = Path(__file__).resolve().parents[1]
        table = (root / "build/libs/area_map.py").read_text()
        kinds = {"plain.py": "", "__init__.py": "", "test_plain.py": "", "test_costs.py": "", "into_project.py": '"""Moved to projects/one/tool.py."""\n',
                 "into_host.py": '"""Moved to build/libs/refs.py."""\n', "target/made.py": "", ".hidden/made.py": "", "deep/plain.py": ""}
        folders = ("factory/unplanned", "build/landing/new", "build/landing", "build/jobs", "build/checks/new", "jobs", "llm-dlc/tools", "llm-dlc/tools/new", "planning/new", "planning/briefs", "jobs/fixtures")
        for folder in folders:    # one tree for each, because bare folders share their names
            files = {f"{folder}/{name}": text for name, text in kinds.items()} | {"projects/one/tool.py": "", "build/libs/refs.py": ""}
            with self.subTest(folder), tempfile.TemporaryDirectory() as tmp:
                for path, text in files.items():
                    (Path(tmp) / path).parent.mkdir(parents=True, exist_ok=True)
                    (Path(tmp) / path).write_text(text)
                reported = {file.relative_to(tmp).as_posix() for area, file in borders.modules(Path(tmp)).values() if area is None}
                tree = d.snapshot("made up", files | {"build/libs/area_map.py": table})
                refused = {path for path in files if tree.unclaimed(path)}
                self.assertEqual(refused - {"llm-dlc/tools/__init__.py"}, reported)    # nobody can import that one, so the border check has no name for it
                if folder == "factory/unplanned":
                    self.assertEqual({path.removeprefix(folder + "/") for path in refused}, {"plain.py", "__init__.py", "test_costs.py", "into_project.py", "deep/plain.py"})

    # guards: esc-19bea0af02487af385da708851524cd8
    def test_the_last_owner_counts_like_any_other_and_a_lost_map_is_no_answer(self):
        root = Path(__file__).resolve().parents[1]
        table, tool = "build/libs/area_map.py", "factory/example/tool.py"

        def text(folders):
            return f"FOLDERS = {folders!r}\nAREAS = {{'base': ''}}\n"

        def stops(before, after):
            return [row["message"] for row in d.replay(before, after)["findings"] if row["stop"]]

        before = {table: text({"factory/example": "base", "build/libs": "base"}), tool: "x = 1\n"}
        lost = "the area map is missing or empty, so no file has an owner"
        for name, after, said in (
                ("one of two", {table: text({"build/libs": "base"})}, "the folder factory/example has no owner"),
                ("the last one", {table: text({})}, lost), ("no map", {}, lost), ("renamed", {"build/libs/areas.py": before[table]}, lost),
                ("moved on", {"factory/base/area_map.py": '"""Moved to build/other/area_map.py."""\n', "build/other/area_map.py": before[table]}, lost)):
            with self.subTest(name):
                self.assertEqual(stops(before, after | {tool: "x = 1\n"}), [said])
        for name, broken in (("empty file", ""), ("not Python", "FOLDERS = {"), ("one table", "FOLDERS = {}\n"), ("no literal", "FOLDERS = dict(a='base')\nAREAS = {'base': ''}\n")):
            with self.subTest(name):
                self.assertFalse(d.replay(before, before | {table: broken})["ok"])
        # Between the two known places it can move. A tree that holds this checker needs a map, even if the one before had lost it.
        self.assertTrue(d.replay({"factory/base/area_map.py": before[table], tool: "x = 1\n"}, before)["ok"])
        blind = {"build/libs/deprecation.py": "", "build/libs/areas.py": before[table], tool: "x = 1\n"}
        self.assertEqual(stops(blind, blind | {"factory/example/more.py": ""}), [lost])
        self.assertEqual(stops(blind, blind | before), [], "the way back")
        self.assertTrue(d.replay({tool: "x = 1\n"}, {tool: "x = 2\n"})["ok"], "a small made-up tree never had a map")

        # The flat folder holds modules of many areas. There only a name counts, for a launcher into a project too.
        real = {table: (root / table).read_text(), "projects/one/tool.py": ""}
        whole = {table: real[table].replace("FOLDERS = {", 'FOLDERS = {"llm-dlc/tools": "commands", ', 1)}
        general = "llm-dlc/tools holds modules of many areas, so the folder can't have one"
        self.assertEqual(stops(real, real | whole), [general])
        for code in ("", '"""Moved to projects/one/tool.py."""\n'):
            self.assertEqual(stops(real, real | whole | {"llm-dlc/tools/free_example.py": code}), [general, "the module free_example has no owner"])
        named = {table: real[table].replace("raw_logs_until_itl", "raw_logs_until_itl free_example", 1)}
        self.assertTrue(d.replay(real, real | named | {"llm-dlc/tools/free_example.py": ""})["ok"])

    # guards: esc-5c6d4e840c5fce03cd48132cdddb34e8
    def test_a_folder_that_needs_no_owner_still_obeys_every_older_rule(self):
        """An exception from the question about the owner opens no other rule. As window 0 tried it on a draft."""
        root = Path(__file__).resolve().parents[1]
        rule, table = "build/checks/deprecations/llm-dlc-tools-moved-forwarders.json", "build/libs/area_map.py"
        before = {path: (root / path).read_text() for path in (rule, table, *json.loads((root / rule).read_text())["targets"]["files"])}
        before |= {found[1] + ".py": "" for text in before.values() if (found := d.area_map.MOVED.search(text[:200]))}
        for path in ("build/landing/out/tried.py", "build/landing/target/tried.py", "build/landing/.hidden/tried.py", "factory/build/tried.py", "jobs/node_modules/tried.py",
                     "build/jobs/__init__.py", "build/checks/__init__.py", "jobs/__init__.py"):
            with self.subTest(path):
                self.assertEqual([row for row in d.replay(before, before | {path: "A = 1\n"})["findings"] if row["stop"]], [], "nobody asks for an owner here")
                stops = [row for row in d.replay(before, before | {path: "import merge_resolution\n"})["findings"] if row["stop"]]
                self.assertEqual([(row["rule"], row["path"]) for row in stops], [("llm-dlc-tools-moved-forwarders", path)])
        nested = [row for row in d.replay(before, before | {"build/landing/nested/tried.py": "import merge_resolution\n"})["findings"] if row["stop"]]
        self.assertEqual({row.get("rule") for row in nested}, {"llm-dlc-tools-moved-forwarders", None}, "here both answers stop it")

    def test_a_second_move_keeps_an_old_tool_name_closed_and_the_new_names_open(self):
        root = Path(__file__).resolve().parents[1]
        rule = "build/checks/deprecations/llm-dlc-tools-moved-forwarders.json"
        old, middle, new = (f"{folder}/queue_state.py" for folder in ("llm-dlc/tools", "factory/briefs", "build/orchestration/queue"))
        first = {rule: (root / rule).read_text(), "build/libs/area_map.py": (root / "build/libs/area_map.py").read_text(),
                 old: f'"""Moved to {middle}."""\n', middle: ""}
        for target in json.loads(first[rule])["targets"]["files"]:
            first.setdefault(target, "")
        second = first | {middle: f'"""Moved to {new}."""\n', new: ""}
        self.assertTrue(d.replay(first, second)["ok"])
        caller = {"build/commands/caller.py": "import queue_state\n"}
        self.assertFalse(d.replay(first | caller, second | caller)["ok"], "a caller left on the old name gets another target, so correct it first")
        for text, ok in (("import queue_state", False), (f'from build.commands.areas import tool\ntool("{old}")', False),
                         ("from factory.briefs import queue_state", True), ("from build.orchestration.queue import queue_state", True)):
            for folder in ("build/commands", "build/landing", "build/orchestration/queue"):
                with self.subTest(text=text, folder=folder):
                    self.assertEqual(d.replay(second, second | {f"{folder}/more.py": text})["ok"], ok)


class Pins(unittest.TestCase):
    @cost("tool")
    def test_merge_checks_each_parent_and_reads_git_objects_after_checkout_changes(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, JJ_USER="Fixture", JJ_EMAIL="test@example.invalid", JJ_CONFIG=os.devnull):
            root = Path(folder)

            def jj(*args):
                return subprocess.check_output(["jj", "--quiet", *args], cwd=root, text=True).strip()

            jj("git", "init", "--colocate")
            for name, data in tree().items():
                (root / name).parent.mkdir(exist_ok=True, parents=True)
                (root / name).write_text(data)
            jj("commit", "-m", "base")
            base = d.revisions(root)[1][0]
            (root / CALLER).parent.mkdir(parents=True)
            (root / CALLER).write_text("import legacy")
            a = d.revisions(root)[0]
            jj("new", base)
            (root / "keep").touch()
            b = d.revisions(root)[0]
            jj("new", a, b)
            local = d.local(root)
            self.assertEqual(sorted(r["ok"] for r in local["comparisons"]), [False, True])
            self.assertFalse(local["ok"])
            self.assertTrue(d.local(root, a)["ok"])
            self.assertFalse(d.local(root, b)["ok"])
            self.assertEqual(d.explain(root, TARGET)["rules"][0]["id"], "legacy")
            (root / CALLER).write_text("import factory.base.api")
            self.assertTrue(d.local(root, b)["ok"])
            self.assertFalse(d.check(root, b, a)["ok"])
            self.assertFalse(d.check(root, "0" * 40, a)["ok"])
            (root / RULE).unlink()
            (root / RULE).symlink_to(root / CALLER)
            self.assertIn("regular", d.local(root, b)["gaps"][0]["reason"])
