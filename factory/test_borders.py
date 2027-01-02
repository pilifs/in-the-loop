"""No area uses one that comes after it (borders.py)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import borders, rust_borders  # noqa: E402
from factory.base import deprecation, layout  # noqa: E402
from cost_tier import cost  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))


def production(root, landing, commands, intake):
    """The designated callers of every consequential operation, and nothing else."""
    def put(path, source):
        file = root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(source)
        return file

    wrapper, writer = (folder.replace("/", ".") for folder in (commands + "/sync_commands", landing + "/writer_commit"))
    put(landing + "/writer_commit.py", f"def commit():\n    from {wrapper}.writer import submit\n    submit()\n"
        f"def after_plain_commit():\n    from {wrapper}.writer import submit\n    submit()\n")
    put(landing + "/writer_workspace.py", f"from {wrapper} import writer as w\n"
        "def land(): w.submit()\ndef land_candidate(): w.submit()\n")
    put(commands + "/sync_commands/commit.py", f"import {writer} as w\ndef run():\n    w.commit()\n    w.commit()\n")
    put(commands + "/sync_commands/hook_commit.py",
        f"def run():\n    from {writer} import after_plain_commit\n    after_plain_commit()\n")
    put(commands + "/sync_commands/writer.py", "def submit(): pass\ndef run(): submit()\n")
    put(intake + "/intake_delivery.py", "def apply(): _apply()\ndef _apply(): _finish()\n"
        "def finish(): _finish()\ndef _finish(): pass\n")
    put(intake + "/brief_intake.py", "def _cli():\n    from .intake_delivery import apply as send, finish\n"
        "    send()\n    finish()\n")
    return put


class Borders(unittest.TestCase):
    def test_consequential_operations_have_their_designated_callers(self):
        report = borders.callers()
        self.assertEqual(report, {"errors": [], "gaps": []}, "Review unresolved calls separately from confirmed callers")

    def test_callers_survive_moves_without_granting_the_rest_of_the_area_access(self):
        for landing, commands, intake in (("factory/landing", "factory/older", "factory/briefs"),
                                          ("build/landing", "build/commands", "planning/intake")):
            with self.subTest(landing=landing), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                put = production(root, landing, commands, intake)
                writer, command = landing.replace("/", ".") + ".writer_commit", root / commands / "sync_commands/commit.py"
                if landing == "build/landing":
                    put("factory/landing/writer_commit.py", '"""Moved to build/landing/writer_commit.py."""')
                put("jobs/old.py", '"""Moved to factory/landing/writer_commit.py."""')
                put(commands + "/test_fixture.py", "from old import commit\ncommit()")
                self.assertEqual(borders.callers(root), {"errors": [], "gaps": []})
                command.write_text("from old import commit\ndef run(): commit()\n")
                self.assertEqual(borders.callers(root), {"errors": [], "gaps": []})
                if landing == "build/landing":
                    forward = root / "factory/landing/writer_commit.py"
                    header = forward.read_text()
                    forward.unlink()
                    self.assertIn("unresolved operation module", str(borders.callers(root)["errors"]))
                    forward.write_text(header)
                put("factory/base/illegal.py", f"import {writer}\n")
                self.assertIn(("factory.base.illegal", writer), borders.wrong(root))
                put(commands + "/peer.py", "from jobs.old import commit as save\nsave()\n")
                put(intake + "/deep/peer.py", "from .. import intake_delivery as d\nd.finish()\nd._apply()\n")
                # Landing's own two links to submission are on the real tree's list of known ones.
                submission = commands.replace("/", ".") + ".sync_commands.writer"
                self.assertEqual(borders.wrong(root), {("factory.base.illegal", writer), (writer, submission),
                                                       (landing.replace("/", ".") + ".writer_workspace", submission)})
                errors = borders.callers(root)["errors"]
                self.assertEqual(len(errors), 3, errors)
                for operation in ("old.commit", "intake_delivery.finish", "intake_delivery._apply"):
                    self.assertIn(operation + ": unexpected direct caller", str(errors))
                command.write_text(f"from {writer} import commit\ndef other(): commit()\n")
                errors = borders.callers(root)["errors"]
                self.assertIn("missing direct caller factory/older/sync_commands/commit.py::run", str(errors))
                self.assertIn("other -> " + writer + ".commit: unexpected direct caller", str(errors))
                command.unlink()
                self.assertIn("expected one implementation, found []", str(borders.callers(root)["errors"]))

    def test_the_plain_hook_and_submission_keep_their_callers_across_a_move(self):
        for landing, commands, services in (("factory/landing", "factory/older", "factory/services"),
                                            ("build/landing", "build/commands", "build/orchestration/campaigns")):
            with self.subTest(landing=landing), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                put = production(root, landing, commands, "factory/briefs")
                wrapper = commands.replace("/", ".") + ".sync_commands"
                if landing == "build/landing":
                    put("factory/older/sync_commands/writer.py", f'"""Moved to {commands}/sync_commands/writer.py."""')
                old = ('"""Moved to factory/older/sync_commands/writer.py."""\nimport sys\n'
                       f"from {wrapper} import writer\nsys.modules[__name__] = writer\n")
                put("llm-dlc/tools/sync_commands/writer.py", old)
                exercise = put(services + "/campaign_admission.py", f"from {wrapper} import writer as w\n"
                               "class Admission:\n    def submit(self): w.submit()\n")
                self.assertEqual(borders.callers(root), {"errors": [], "gaps": []})
                exercise.write_text("class Admission: pass\n")
                self.assertIn("listed exercise makes no direct call", str(borders.callers(root)["errors"]))
                exercise.unlink()

                # Nobody else may call, whichever way the module is named, and replacing oneself needs a declared old name.
                put(commands + "/sync_commands/peer.py", "from . import writer\nfrom .writer import submit as send\n"
                    "def run():\n    writer.submit()\n    send()\n")
                put(landing + "/peer.py", "from .writer_commit import after_plain_commit\nafter_plain_commit()\n")
                put("llm-dlc/tools/peer.py", "from sync_commands.writer import submit\nsubmit()\n")
                put(commands + "/undeclared.py", old.partition("\n")[2])
                report = borders.callers(root)
                self.assertEqual(len(report["errors"]), 4, report)
                self.assertTrue(all("unexpected direct caller" in e for e in report["errors"]), report)
                self.assertEqual(len(report["gaps"]), 1, report)
                self.assertIn("undeclared.py", report["gaps"][0])

                # Each production caller is required by itself, and so are the operation and readable code.
                for path, gone in ((commands + "/sync_commands/hook_commit.py", "after_plain_commit: missing"),
                                   (landing + "/writer_workspace.py", "submit: missing"),
                                   (commands + "/sync_commands/writer.py", "submit: expected one operation definition")):
                    file = root / path
                    before = file.read_text()
                    file.write_text("def run(): pass\n")
                    self.assertIn(gone, str(borders.callers(root)["errors"]))
                    file.write_text("def run(:\n")
                    self.assertIn(path + ": cannot check callers", str(borders.callers(root)["errors"]))
                    file.write_text(before)

    def test_dynamic_uses_do_not_supply_a_missing_direct_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "factory/older/sync_commands/commit.py"
            target.parent.mkdir(parents=True)
            target.write_text(
                "from factory.landing import writer_commit as w\n"
                "def run():\n    callback = w.commit\n    callback()\n    getattr(w, name)()\n"
                "def other(w): w.commit()\n"
                "alias = w\nalias.commit()\n")
            peer = root / "factory/peer.py"
            peer.write_text("from factory.areas import load as get\nget(name).commit()\n")
            report = borders.callers(root)
            self.assertIn("missing direct caller factory/older/sync_commands/commit.py::run", str(report["errors"]))
            self.assertEqual(len(report["gaps"]), 5, report)
            for reason in ("indirect use", "dynamic attribute", "w may be shadowed", "dynamic module", "indirect module use"):
                self.assertIn(reason, str(report["gaps"]))
            peer.write_text("import importlib\nimportlib.import_module('factory.briefs.intake_delivery').apply()\n")
            self.assertIn("intake_delivery.apply: unexpected direct caller", str(borders.callers(root)["errors"]))
            peer.write_text("from factory.landing.writer_commit import *\ncommit()\n")
            self.assertIn("writer_commit.commit: commit may be shadowed", str(borders.callers(root)["gaps"]))
            peer.write_text("from factory.areas import load\nfrom factory.landing import writer_commit as w\n"
                            "a = load(name='factory.landing.writer_commit')\na.commit()\n"
                            "b: object = w\n(c := w).commit()\nself.w = w\n")
            gaps = [g for g in borders.callers(root)["gaps"] if g.startswith("factory/peer.py:")]
            self.assertEqual([g.split(": ")[-1] for g in gaps], ["indirect module load"] + ["indirect module use"] * 3)

    # guards: esc-5a62335d2bc9405ca06cf0ad88e295e0
    def test_every_module_has_one_area_and_every_listed_one_is_there(self):
        known, listed = borders.modules(), [name for names in borders.AREAS.values() for name in names.split()]
        self.assertEqual([name for name, (area, _) in known.items() if area is None], [], "give a new module its area in factory/base/area_map.py")
        self.assertEqual([name for name in listed if name not in known], [])
        self.assertEqual(len(listed), len(set(listed)))
        self.assertEqual(known["build.orchestration.campaigns.campaign_evidence.records"][0], "commands")
        # Check every discovered owner through the pinned reader too, using only paths and the real map.
        files = {path.relative_to(borders.ROOT).as_posix(): area for area, path in known.values()}
        maps = [path for path in deprecation.MAPS if path in files]
        self.assertEqual(len(maps), 1)
        table, = maps
        tree = deprecation.snapshot("inventory", {**dict.fromkeys(files, ""), table: (borders.ROOT / table).read_text()})
        self.assertEqual(files, tree.areas)

    def test_no_new_link_breaks_the_order_and_a_cut_one_leaves_the_list(self):
        wrong, order = borders.wrong(), " < ".join(borders.AREAS)
        self.assertEqual(sorted(wrong - borders.KNOWN), [], f"an area uses one that comes after it. The order: {order}. Pass what you need in, or "
                         "move a small helper to factory/base")
        self.assertEqual(borders.borrowed(), set(), "production code uses test support. Move what it needs out of the fixtures")
        self.assertEqual(sorted(borders.KNOWN - wrong), [], "these links are gone: take them out of KNOWN in factory/borders.py")
        # The viewer package and the CLI file have the same name. Check both.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            viewer = root / "build/publication/viewer"
            recording = root / "build/observability/recording"
            (viewer / "viewer_export").mkdir(parents=True)
            recording.mkdir(parents=True)
            (viewer / "viewer_export/__init__.py").write_text("import build.observability.recording.loop_events\n")
            (viewer / "viewer_export.py").write_text("import build.observability.recording.run_events\n")
            (recording / "loop_events.py").touch()
            (recording / "run_events.py").write_text("import brand_new\n")
            (root / borders.FLAT).mkdir(parents=True)
            (root / borders.FLAT / "brand_new.py").write_text("import build.observability.recording.loop_events\n")  # unowned
            self.assertEqual(borders.wrong(root), {("build.publication.viewer.viewer_export", "build.observability.recording." + name)
                                                   for name in ("loop_events", "run_events")})

    def test_a_file_that_moved_leaves_only_its_old_name_behind(self):
        there, moved, left = borders.modules(), borders.moved(), borders._forwards(borders.ROOT)
        self.assertEqual(moved["sync_commands.writer"], "factory.older.sync_commands.writer")
        for name, new in left.items():
            text = name.read_text()
            self.assertIn(moved.get(new, new), there, name)
            self.assertIn(new, set(map(borders._named, borders.used(text))), name)
            self.assertLess(text.count("\n"), 14, f"{name}: the code belongs into {new}")

    @cost("tool")
    def test_every_module_can_be_imported_from_the_checkout_alone(self):
        names = [name for name, (_, path) in borders.modules().items() if name.startswith("factory.") and name != "factory.__main__"]
        code = "import importlib, sys\nfor name in sys.argv[1:]: importlib.import_module(name)\n" \
               "print(importlib.import_module('factory.clients.agent_client').agy_transcript is not None)"
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        said = subprocess.run([sys.executable, "-c", code, *names], cwd=borders.ROOT, env=env, capture_output=True, text=True)
        self.assertEqual((said.stdout, said.stderr), ("True\n", ""))

    def test_a_folder_that_moved_keeps_its_area_and_its_old_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("factory/base", "build/libs", "build/landing", "build/orchestration/queue"):
                (root / folder).mkdir(parents=True)
            (root / "build/libs/refs.py").write_text("import factory.landing\nfrom build.orchestration.queue import order\n")
            (root / "factory/base/refs.py").write_text('"""Moved to build/libs/refs.py. This file keeps the old name working."""\n')
            (root / "build/landing/land.py").write_text("from factory.base import refs\nfrom ..libs import refs\n")
            (root / "build/orchestration/queue/order.py").touch()
            self.assertEqual({name: area for name, (area, _) in borders.modules(root).items()},
                             {"build.libs.refs": "base", "build.landing.land": "landing", "build.orchestration.queue.order": "briefs"})
            # The old package is still there. Whoever takes a module from it uses that module alone.
            (root / "factory/base/__init__.py").touch()
            self.assertEqual(borders.moved(root), {"factory.base.refs": "build.libs.refs"})
            self.assertEqual(borders.links(root), {("build.landing.land", "build.libs.refs"), ("build.libs.refs", "build.orchestration.queue.order")})
            self.assertEqual(borders.wrong(root), {("build.libs.refs", "build.orchestration.queue.order")})

    def test_nested_modules_keep_owners_and_edges_across_a_move(self):
        for old, new in (("factory/base", "build/libs"), ("factory/clients", "build/orchestration/clients"),
                         ("jobs", "build/jobs"), ("lib/tools", "build/checks")):
            for folder in (old, new):
                with self.subTest(folder=folder), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    caller = folder + "/accounting/deep/reader.py"
                    entry = "build/commands/detail/entry.py"
                    alias = "factory/commands/detail/entry.py"
                    sources = {
                        caller: "from . import helper\nfrom factory.commands.detail import entry\n",
                        folder + "/accounting/deep/helper.py": "",
                        folder + "/accounting/deep/__init__.py": "from build.commands.detail import entry\n",
                        entry: "", alias: '"""Moved to build/commands/detail/entry.py."""\n',
                        "factory/commands/query.py": f"import {folder.replace('/', '.')}.accounting.deep.reader\n",
                    }
                    for path, text in sources.items():
                        (root / path).parent.mkdir(parents=True, exist_ok=True)
                        (root / path).write_text(text)
                    files = borders.modules(root)
                    package = borders.module(folder + "/accounting/deep", "__init__")
                    reader = package + ".reader"
                    self.assertEqual(files[reader], (borders.FOLDERS[old], root / caller))
                    self.assertEqual(files[package][0], borders.FOLDERS[old])
                    edges = borders.links(root)
                    self.assertIn((reader, package + ".helper"), edges)
                    self.assertIn(("factory.commands.query", reader), edges)
                    self.assertEqual(borders.wrong(root), {(package, "build.commands.detail.entry"),
                                                           (reader, "build.commands.detail.entry")})
                    sources[deprecation.MAP] = f"FOLDERS = {borders.FOLDERS!r}\nAREAS = {borders.AREAS!r}"
                    tree = deprecation.snapshot("fixture", sources)
                    self.assertEqual(tree.area(caller), borders.FOLDERS[old])
                    users = deprecation.inventory(tree, entry)["callers"]
                    self.assertIn((caller, alias, entry), {(r["caller"], r.get("alias"), r.get("target")) for r in users})

    # guards: esc-3f1b6e35c37047e28860bed4013871c2
    @patch.dict(borders.FOLDERS, {"build/landing/nested": "landing"})    # a folder below build/landing needs an entry of its own
    def test_preexisting_forward_preserves_the_edge_after_another_move(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {
                "factory/base/private/reader.py": "from legacy import read",
                "llm-dlc/tools/legacy.py": '"""Moved to factory/landing/nested/reader.py."""',
                "factory/landing/nested/reader.py": "",
            }
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)
            caller = "factory.base.private.reader"
            self.assertEqual(borders.wrong(root), {(caller, "factory.landing.nested.reader")})
            new = root / "build/landing/nested/reader.py"
            new.parent.mkdir(parents=True)
            new.touch()
            (root / "factory/landing/nested/reader.py").write_text('"""Moved to build/landing/nested/reader.py."""')
            self.assertEqual(borders.wrong(root), {(caller, "build.landing.nested.reader")})
            self.assertEqual(borders.moved(root)["legacy"], "build.landing.nested.reader")
            (root / "factory/landing/nested/reader.py").write_text('"""Moved to factory/landing/other.py."""')
            (root / "factory/landing/other.py").write_text('"""Moved to factory/landing/nested/reader.py."""')
            with self.assertRaisesRegex(ValueError, "circular module forwarding"):
                borders.links(root)

    def test_only_the_test_support_trees_are_outside_production(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = ["jobs/fixtures/dates.py", "build/checks/fixtures/sub/collector.py",
                     "jobs/fixtures_more/work.py", "factory/clients/fixtures/live.py"]
            for path in paths:
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).touch()
            expected = {paths[2]: "jobs", paths[3]: "clients"}
            self.assertEqual({file.relative_to(root).as_posix(): area for area, file in borders.modules(root).values()},
                             expected)
            sources = dict.fromkeys(paths, "")
            sources[deprecation.MAP] = f"FOLDERS = {borders.FOLDERS!r}\nAREAS = {borders.AREAS!r}\n"
            pinned = deprecation.snapshot("fixture", sources)
            self.assertEqual({p: pinned.area(p) for p in paths}, {**dict.fromkeys(paths[:2]), **expected})

    def test_a_new_package_needs_an_owner_and_generated_files_stay_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("factory/unknown/deeper", "build/orchestration/unknown", "build/checks/nested",
                           "factory/base/target", "build/jobs/build", "build/jobs/.state"):
                (root / folder).mkdir(parents=True)
                (root / folder / "reader.py").touch()
                (root / folder / "test_fixture.py").touch()
            found = {name: area for name, (area, _) in borders.modules(root).items()}
            self.assertEqual(found, {"factory.unknown.deeper.reader": None, "build.orchestration.unknown.reader": None,
                                     "nested.reader": "tests"})

    # guards: esc-624f258cef7f4aff80564f911fc2495d
    def test_a_folder_below_a_planned_one_needs_an_owner_of_its_own(self):
        planned = ("landing", "landing/rules", "landing/service", "observability", "observability/recording", "orchestration", "orchestration/campaigns",
                   "orchestration/campaigns/rules", "orchestration/pairs", "orchestration/pairs/rules", "publication", "publication/archive",
                   "publication/sessions", "publication/viewer", "publication/viewer/viewer_export", "publication/viewer/viewer_snapshot")
        with tempfile.TemporaryDirectory() as tmp:
            for folder in planned:
                for name in ("reader.py", "unknown/reader.py", "unknown/deeper/reader.py"):
                    path = Path(tmp) / "build" / folder / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
            found = {name: area for name, (area, _) in borders.modules(Path(tmp)).items()}
        for folder in planned:
            with self.subTest(folder):
                name = f"build.{folder.replace('/', '.')}"
                self.assertIsNotNone(found[f"{name}.reader"])    # the planned files have one
                self.assertEqual([found[f"{name}.unknown.reader"], found[f"{name}.unknown.deeper.reader"]], [None, None])

    # guards: esc-3c2579c4651f487ba1d3c613820b9cb2
    def test_metadata_process_failure_does_not_hide_the_other_workspace(self):
        failed = subprocess.CompletedProcess(["cargo"], 1, stderr="independent failure")
        for error in (FileNotFoundError("missing cargo"), subprocess.TimeoutExpired(["cargo"], 30),
                      subprocess.SubprocessError("could not start")):
            with self.subTest(error=type(error).__name__), patch.object(
                    rust_borders.subprocess, "run", side_effect=[error, failed]) as invoke:
                problems = rust_borders.check(borders.ROOT)
                self.assertEqual(len(problems), 2)
                self.assertIn(type(error).__name__, problems[0])
                self.assertIn("independent failure", problems[1])
                for call, problem in zip(invoke.call_args_list, problems, strict=True):
                    self.assertIn(str(call.kwargs["cwd"] / "Cargo.toml"), problem)
                    self.assertEqual(call.kwargs["timeout"], 30)

        with patch.object(rust_borders.subprocess, "run", return_value=subprocess.CompletedProcess(["cargo"], 0, stdout="{")):
            problems = rust_borders.check(borders.ROOT)
            self.assertEqual(len(problems), 2)
            self.assertTrue(all("malformed cargo metadata" in reason for reason in problems))

    # guards: esc-ec2f77db92fb48b7afd10b205180f7e2
    def test_checker_move_requires_removing_the_old_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old, new = layout.places("lib")
            before, after = (root / place / "Cargo.toml" for place in (old, new))
            before.parent.mkdir(parents=True)
            after.parent.mkdir(parents=True)
            crate = '[package]\nname = "jvmcontract"\n'
            after.write_text(crate)
            self.assertEqual(rust_borders.roots(root, "lib"), [after.parent])
            with patch.dict(rust_borders.WORKSPACES, {"lib": {"jvmcontract": set()}}, clear=True), \
                    patch.object(rust_borders.subprocess, "run") as invoke:
                for text in (f'[workspace]\nmembers = ["../{new}"]\n', crate, "[package\n"):
                    with self.subTest(manifest=text):
                        before.write_text(text)
                        self.assertEqual(rust_borders.check(root), ["lib: expected one Cargo workspace, found 2"])
                invoke.assert_not_called()
            before.unlink()
            before.parent.rmdir()
            before.parent.symlink_to(after.parent, target_is_directory=True)
            self.assertEqual(rust_borders.roots(root, "lib"), [after.parent])

    @cost("tool")
    def test_rust_boundaries_in_both_layouts(self):
        self.assertEqual(rust_borders.check(borders.ROOT), [])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for workspace in rust_borders.WORKSPACES:
                current, = rust_borders.roots(borders.ROOT, workspace)
                here = current.relative_to(borders.ROOT).as_posix()
                planned, = (name for name in layout.places(workspace) if name != here)
                # Cargo reads the manifests and empty target stubs. Nothing builds or resolves dependencies.
                for path in [current / "Cargo.toml", *current.glob("*/Cargo.toml")]:
                    copy = root / planned / path.relative_to(current)
                    (copy.parent / "src").mkdir(parents=True)
                    copy.write_bytes(path.read_bytes())
                    (copy.parent / "src/lib.rs").touch()
                if workspace == "engine":
                    engine, original = root / planned, root / here
            self.assertEqual(rust_borders.check(root), [])
            with (engine / "Cargo.toml").open("a") as out:
                out.write("\n[target.'cfg(windows)'.build-dependencies]\n"
                          'alias = { package = "itl-local", path = "local", optional = true }\n')
            raw = subprocess.check_output(["cargo", "metadata", "--offline", "--locked", "--format-version", "1",
                                           "--no-deps"], cwd=engine, timeout=rust_borders.METADATA_TIMEOUT,
                                           env={**os.environ, "RUSTUP_AUTO_INSTALL": "0"})
            data = json.loads(raw)
            errors = list(rust_borders.violations("engine", data))
            self.assertTrue(any("itl-engine -> itl-local (build, cfg(windows))" in e for e in errors), errors)
            crates = {p["name"]: p for p in data["packages"]}
            dep, = crates["itl-swarm"]["dependencies"]
            dep.update(features=["factory"], uses_default_features=True)
            crates["itl-engine"]["features"]["journal"].append("factory")
            crates["itl-work"]["name"] = "unassigned"
            errors = "\n".join(rust_borders.violations("engine", data))
            for reason in ("disable default features", "unexpected features", "itl-engine/journal", "unclassified crate", "missing crate"):
                self.assertIn(reason, errors)
            original.mkdir(parents=True)
            (original / "Cargo.toml").touch()
            self.assertIn("expected one Cargo workspace, found 2", str(rust_borders.check(root)))
            (engine / "Cargo.toml").unlink()
            (original / "Cargo.toml").unlink()
            self.assertIn("expected one Cargo workspace, found 0", str(rust_borders.check(root)))

    def test_every_form_of_an_import_is_seen(self):
        text = ("import a, b.c as d\nfrom e import (f,\n    g as h)\n    import later  # inside a function\nfrom . import near\nfrom .near import x\n"
                "from ..up import y\ntext = 'import no'\n")
        self.assertEqual(borders.used(text, "p.q"), {"a", "b.c", "e", "e.f", "e.g", "later", "p.q", "p.q.near", "p.q.near.x", "p.up", "p.up.y"})
        # Initializers can introduce dependencies too. Count a named submodule once.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for area in ("base", "briefs", "commands"):
                (root / "factory" / area).mkdir(parents=True)
            (root / "factory/base/__init__.py").write_text("from ..briefs import sample\n")
            (root / "factory/base/reader.py").write_text("from factory import briefs\n")
            (root / "factory/briefs/__init__.py").write_text("import factory.commands\n")
            (root / "factory/briefs/sample.py").touch()
            (root / "factory/commands/__init__.py").touch()
            self.assertEqual(borders.wrong(root), {("factory.base", "factory.briefs.sample"),
                                                  ("factory.base.reader", "factory.briefs"),
                                                  ("factory.briefs", "factory.commands")})


if __name__ == "__main__":
    unittest.main()
