#!/usr/bin/env python3
"""Check maintained entry routes and independently enforce queue and credential ownership."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from factory import copies
from factory.older.doc_links import (MODEL_HISTORY, broken, broken_in_reports, changed_paths, guides, links, prompt_errors, read_guide, read_result,
                       root_manual, slug)
from factory.briefs import queue_settings
from factory.briefs import run_record
from session_table import INDEX_BEGIN, INDEX_END

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

PAGES = ("README.md", "CLAUDE.md", "GEMINI.md", "docs/architecture.md", "docs/planning-triage.md",
         "briefs/README.md", "llm-dlc/early-setup.md", "llm-dlc/publication-guard.md",
         "examples/tools/targets/README.md", "loops/java-formal-verification/README.md",
         "llm-dlc/loops/product-planning-handoff-v2.md", "llm-dlc/loops/review-agent-template.md")


TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]


# These are the workflows that operate on a queue entry in memory. Reports of the same
# shape are built elsewhere; the durable-file check applies to every production module.
QUEUE_WORKFLOWS = {"brief_queue", "brief_intake", "intake_delivery", "early_setup", "early_dispatch", "project_register",
                   "queue_order", "dead_letter", "session_record"}
ENTRY_NAMES = {"entry", "e", "child", "parent", "target", "made", "old", "mine"}
QUEUE_SCHEMA = json.loads((ROOT / "build/orchestration/queue/queue.schema.json").read_bytes())
ENTRY_FIELDS = set(QUEUE_SCHEMA["$defs"]["entry"]["properties"]) | {"nextStep"}
QUEUE_FIELDS = set(QUEUE_SCHEMA["properties"])


def queue_writes(tree, workflow):
    """Find direct queue-file writes and changes to the lifecycle dictionary in callers."""
    errors = []
    def queue_path(node, aliases):
        if isinstance(node, ast.Name):
            return node.id == "QUEUE" or node.id in aliases
        if isinstance(node, ast.Attribute):
            return node.attr == "QUEUE"
        if isinstance(node, ast.Constant):
            return isinstance(node.value, str) and node.value.rsplit("/", 1)[-1] == "queue.json"
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return queue_path(node.right, aliases)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Path":
            return any(queue_path(arg, aliases) for arg in node.args)
        return False

    def protected(node):
        while isinstance(node, ast.Subscript):
            if isinstance(node.value, ast.Name) and isinstance(node.slice, ast.Constant):
                return (node.value.id in ENTRY_NAMES and node.slice.value in ENTRY_FIELDS
                        or node.value.id in {"data", "queue"} and node.slice.value in QUEUE_FIELDS)
            node = node.value
        return False

    def visit(node, aliases):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            aliases = set(aliases)
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    if queue_path(node.value, aliases):
                        aliases.add(target.id)
                    else:
                        aliases.discard(target.id)
        if workflow and isinstance(node, ast.Subscript) and isinstance(node.ctx, (ast.Store, ast.Del)) and protected(node):
            errors.append((node.lineno, "direct queue field write"))
        if isinstance(node, ast.Call):
            attr = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            receiver = node.func.value if isinstance(node.func, ast.Attribute) else None
            if attr in {"write_text", "write_bytes", "unlink", "rename", "replace", "atomic_write", "write_durably"}:
                if attr in {"rename", "replace"}:
                    paths = [receiver, *node.args]
                elif attr in {"write_text", "write_bytes", "unlink"}:
                    paths = [receiver]
                else:
                    paths = node.args[:1]
                if any(queue_path(p, aliases) for p in paths):
                    errors.append((node.lineno, "direct queue file write"))
            elif attr == "open":
                mode = next((k.value for k in node.keywords if k.arg == "mode"), None)
                is_method = queue_path(receiver, aliases)
                args = node.args if is_method else node.args[1:]
                mode = mode if mode is not None else args[0] if args else None
                if (is_method or node.args and queue_path(node.args[0], aliases)) and mode and (
                        not isinstance(mode, ast.Constant) or any(c in str(mode.value) for c in "wax+")):
                    errors.append((node.lineno, "direct queue file open for writing"))
            if workflow and attr in {"update", "append", "extend", "insert", "remove", "clear", "pop", "setdefault"}:
                if protected(receiver):
                    errors.append((node.lineno, "direct queue field mutation"))
                if isinstance(receiver, ast.Name):
                    fields = ENTRY_FIELDS if receiver.id in ENTRY_NAMES else QUEUE_FIELDS if receiver.id in {"data", "queue"} else set()
                    keys = {k.arg for k in node.keywords} if attr == "update" else set()
                    if node.args and attr in {"pop", "setdefault"} and isinstance(node.args[0], ast.Constant):
                        keys.add(node.args[0].value)
                    if node.args and attr == "update" and isinstance(node.args[0], ast.Dict):
                        keys.update(k.value for k in node.args[0].keys if isinstance(k, ast.Constant))
                    if keys & fields:
                        errors.append((node.lineno, "direct queue field mutation"))
        for child in ast.iter_child_nodes(node):
            visit(child, aliases)
    visit(tree, set())
    return errors


class Ownership(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Run both checks on one tree at a time. Retain only paths and diagnostics.
        cls.readers, cls.bad_calls, cls.queue_errors = set(), [], []
        # Include path construction and imports through an alias as well as calls to the reader.
        protected = {"R2_CREDENTIALS", "PURGE_TOKEN", "WRANGLER_CONFIGS", "ORIGINALS_CREDENTIALS",
                     "read_r2_credentials", "cloudflare-token", "r2-credentials", "r2-originals-*",
                     "r2-originals-writer", "r2-originals-reader", ".wrangler"}
        for path in (*TOOLS.rglob("*.py"), *(path for folder in ("factory", "build", "planning/briefs", "planning/intake") for path in (ROOT / folder).rglob("*.py"))):
            if path.name.startswith("test_"):
                continue
            text = path.read_text()  # a file that mentions none of the names has nothing to find, and most don't
            if path.stem not in QUEUE_WORKFLOWS and not any(name in text for name in (*protected, "R2Client", "storage_literals", "QUEUE", "queue.json")):
                continue
            tree = ast.parse(text)
            if path.stem != "queue_state":
                for line, reason in queue_writes(tree, path.stem in QUEUE_WORKFLOWS):
                    cls.queue_errors.append(f"{path.name}:{line}: {reason}")
            parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    names = {node.value, *node.value.split("/")}
                elif isinstance(node, ast.ImportFrom):
                    names = {alias.name for alias in node.names}
                else:
                    names = {getattr(node, "id", None), getattr(node, "attr", None)}
                if names & protected:
                    cls.readers.add(path.relative_to(ROOT).as_posix())
                if "R2Client" in names and path.name != "trace_uploader.py":
                    parent = parents.get(node)
                    call = parents.get(parent)
                    base = isinstance(parent, ast.ClassDef) and node in parent.bases
                    transport = (isinstance(parent, ast.keyword) and parent.arg == "client" and isinstance(call, ast.Call)
                                 and ast.unparse(call.func) in {"trace_uploader.delete_log", "trace_uploader.put_log",
                                                               "trace_uploader.upload_jobs"})
                    if not (path.name == "sync.py" and (base or transport)):
                        cls.bad_calls.append(f"{path.name}:{node.lineno}")
                if "storage_literals" in names and path.name != "trace_literals.py":
                    scope = parents.get(node)
                    while scope and not isinstance(scope, ast.FunctionDef):
                        scope = parents.get(scope)
                    if not (path.name == "sync.py" and scope and scope.name == "personal_literals"):
                        cls.bad_calls.append(f"{path.name}:{node.lineno}")

    def test_storage_credentials_have_only_their_transport_archive_and_redaction_readers(self):
        self.assertEqual(self.bad_calls, [])
        # A forward may move the reader, never add a fourth one or change the redaction owner.
        expected = {"llm-dlc/tools/trace_literals.py"}
        for name in ("trace_uploader.py", "artifacts.py"):
            old, new = "llm-dlc/tools/" + name, "build/publication/archive/" + name
            with (ROOT / old).open() as source:
                header = source.readline()
                if header.startswith("#!"):
                    header = source.readline()
            expected.add(new if header.startswith(f'"""Moved to {new}.') else old)
        self.assertEqual(self.readers, expected)

    def test_only_the_store_writes_the_queue_file_and_lifecycle_fields(self):
        cases = ["(root / QUEUE).write_bytes(b'x')", "p = root / 'queue.json'\np.open('w')",
                 "entry['awaiting']['settled'] = {}", "entry['done'].append('domain-land')",
                 "data.update(hold={})", "entry.pop('state')", "entry.update({'runs': {}})",
                 "entry['retries'] = 3", "data['defaults'].update(model='test')"]
        for source in cases:
            with self.subTest(source=source):
                self.assertTrue(queue_writes(ast.parse(source), True))
        self.assertFalse(queue_writes(ast.parse("p = root / QUEUE\np.open('rb')\nreport.update(state='done')"), True))
        self.assertEqual(self.queue_errors, [])


class TheCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name: str, text: str) -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_a_link_to_a_file_or_a_heading_that_is_not_there_is_found(self):
        self.put("tools/owner.py", "pass\n")
        self.put("docs/other.md", "# Other\n\n## A single agent's run\n\n## Twice\n\n## Twice\n")
        page = self.put("PAGE.md", "# Page\n\n## Who owns what\n\n"
                        "[here](tools/owner.py), [gone](tools/moved.py), [up](../outside.md), [site](https://example.org/x).\n"
                        "[a run](docs/other.md#a-single-agents-run), [second](docs/other.md#twice-1), [no](docs/other.md#thrice),\n"
                        "[own](#who-owns-what), [own, gone](#who-owned-what), [a folder](tools/).\n\n"
                        "```mermaid\nA[\"a box\"](not-a-link.md)\n```\n")
        self.assertEqual(broken(page, self.root),
                         ["PAGE.md:5: tools/moved.py: no such local target", "PAGE.md:5: ../outside.md: no such local target",
                          "PAGE.md:6: docs/other.md#thrice: no such heading or anchor in docs/other.md",
                          "PAGE.md:7: #who-owned-what: no such heading or anchor in PAGE.md"])

    def test_a_source_line_link_breaks_when_only_its_target_gets_shorter(self):
        code = self.put("engine/src/example.rs", "fn example() {\r\n    check();\r\n}")
        page = self.put("engine/README.md", "[one](src/example.rs#L1)\n[range](src/example.rs#L2-L3)\n"
                        "[elsewhere](https://example.org/old.rs#L99) [symbol](src/example.rs#example)")
        self.assertEqual(broken(page, self.root), [])
        code.write_text("fn example() {}\n")
        errors = broken(page, self.root, {code})
        self.assertEqual(len(errors), 1)
        self.assertIn("engine/README.md:2: src/example.rs#L2-L3", errors[0])
        self.assertIn("1..1", errors[0])
        self.assertEqual(broken(page, self.root, {self.root / "unrelated"}), [])
        data = self.put("engine/data.csv", "heading\nvalue\n")
        page.write_text("[zero](data.csv#L0) [backwards](data.csv#L2-L1) [ok](data.csv#L2)")
        self.assertEqual(len(broken(page, self.root, {data})), 2)

    def test_a_moved_guide_or_anchor_invalidates_unchanged_callers(self):
        other = self.put("guide A.md", '<a id="tag-boot"></a>\n## Notes\n')
        caller = self.put("docs/index.md", "[link](../guide%20A.md#tag-boot)\n"
                          "[`code`](../guide%20A.md#notes)\n`[example](gone)`\n"
                          "~~~md\n[example](gone)\n~~~\n")
        self.assertEqual(broken(caller, self.root), [])
        other.write_text('<a name="tag-boot"></a>\n## More\n')
        self.assertEqual(len(broken(caller, self.root, {other})), 1)
        other.rename(self.root / "moved.md")
        self.assertEqual(len(broken(caller, self.root, {other})), 2)
        self.assertEqual(broken(caller, self.root, {self.root / "unrelated.md"}), [])

        self.put("llm-dlc/README.md", f"# Guide\n{INDEX_BEGIN}\n<a id='row'></a>\n{INDEX_END}\n")
        caller.write_text("[link](../llm-dlc/README.md#row)\n")
        self.assertEqual(len(broken(caller, self.root)), 1)
        self.put("docs/a(b).md", "# Guide")
        caller.write_text(r"[guide](a\(b\).md#guide) and \[literal](nothing) and [dynamic]({report})")
        self.assertEqual(broken(caller, self.root), [])
        self.put("ARCHITECTURE.md", "# Old guide")
        caller.write_text("[old](../ARCHITECTURE.md)")
        self.assertEqual(len(broken(caller, self.root)), 1)

    def test_guide_discovery_includes_live_callers_but_leaves_records_alone(self):
        target = self.put("engine/python/support.md", "## Changed\n")
        callers = ["factory/operational/README.md", "factory/operational/pairs.md",
                   "engine/python/inference.md", ".agents/agents/worker.md", ".itl/examples/clock/README.md",
                   "loops/worker/runs/README.md", ".claude/skills/worker/SKILL.md", "examples/tools/contracts/README.md",
                   "examples/apps/crosscut/spec/README.md", "lib/models/README.md", "examples/setup/README.md"]
        contract = "factory/contracts/pairs_board_v1/README.md"
        frozen = self.put(contract, "[read](../../../engine/python/support.md#original)")
        folder = self.root / "factory/operational"
        folder.symlink_to(frozen.parent, target_is_directory=True)
        self.assertNotIn(folder / "README.md", guides(self.root))
        folder.unlink()
        for path in callers + ["factory/operational/archive/README.md",
                               "llm-dlc/loops/task-results.md", "briefs/accepted/name.md", "loops/worker/runs/old.md",
                               "examples/123-archived/README.md", "verification/results/old/README.md"]:
            self.put(path, f"[read]({'../' * path.count('/')}engine/python/support.md#original)")
        alias = "factory/operational/alias.md"
        (self.root / alias).symlink_to(frozen)
        pages = guides(self.root)
        for name in (contract, alias):
            self.assertNotIn(self.root / name, pages)
            with self.assertRaises(ValueError):
                read_guide(self.root, name)
        errors = [error for p in pages for error in broken(p, self.root, {target})]
        self.assertCountEqual([error.split(':')[0] for error in errors], callers)
        target.write_text("## Original\n")
        self.assertFalse([error for p in pages for error in broken(p, self.root, {target})])
        # A citation in a frozen input stays visible without exempting the
        # rest of that guide or another page pointing at the same old plugin.
        path, target = MODEL_HISTORY
        citation = f"[history]({target})"
        frozen = self.put(path, f"## Model\n{citation}\n[lost](absent.tla)")
        notes = []
        self.assertEqual(broken(frozen, self.root, notes=notes), [f"{path}:3: absent.tla: no such local target"])
        self.assertEqual(len(notes), 1)
        self.assertIn("examples/README.md#subject-systems", read_guide(self.root, path + "#model"))
        self.assertEqual(len(broken(self.put("examples/apps/new/spec/README.md", citation), self.root)), 1)

    @cost("tool")
    def test_read_guide_before_the_job_and_run_tools_are_available(self):
        for tool in ("doc_links.py", "session_table.py"):
            self.put("llm-dlc/tools/" + tool, (TOOLS / tool).read_text())
        copies.bring(self.root)
        self.put("jobs/README.md", "## Offline\nFirst step\n## Later\nAnother step\n")
        cmd = [sys.executable, "-E", "-S", "llm-dlc/tools/doc_links.py", "--read"]
        result = subprocess.run([*cmd, "jobs/README.md#offline"], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("First step", result.stdout)
        self.assertNotIn("Another step", result.stdout)
        board = "factory/operational/pairs.md"
        self.put(board, "## Check, refuse and recover\nRecovery text.\n## Later\nAnother step.\n")
        result = subprocess.run([*cmd, board + "#check-refuse-and-recover"], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, board + ":1\n## Check, refuse and recover\nRecovery text.\n")
        missing = subprocess.run([*cmd, "jobs/README.md#lost"], cwd=self.root, capture_output=True, text=True)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("jobs/README.md#lost", missing.stderr)
        self.assertNotIn("Traceback", missing.stderr)

    def test_a_retained_brief_finds_the_named_report_only_for_the_accepted_definition(self):
        from factory.briefs import durable_brief

        doc = durable_brief.build(brief_id="trial", body="# Goal\n\n## Stopping point\nOriginal criterion.",
                                  flat_settings={}, origins={}, embed_templates=False)
        raw = durable_brief.render_definition_only(doc)
        retained = self.put("run-inputs/" + durable_brief.sha256_bytes(raw.encode()), raw)
        named = "briefs/accepted/trial.md"
        accepted = self.put(named, durable_brief.render(doc))
        line = accepted.read_text().splitlines().index("## Stopping point") + 1
        for source in (named, str(retained)):
            self.assertIn("#stopping-point", read_guide(self.root, source))
            self.assertEqual(read_guide(self.root, source + "#stopping-point"),
                             f"{source}:{line}\n## Stopping point\nOriginal criterion.")
            self.assertNotIn("durable-brief-record", read_guide(self.root, source))
        with self.assertRaisesRegex(ValueError, "no report"):
            read_result(self.root, named)
        report = "llm-dlc/loops/trial-results.md"
        page = self.put(report, "# Progress\n## Direction in progress\nStill open.\n## Checks\n[old](gone.md)")
        self.assertNotIn(page, guides(self.root))
        outline = read_result(self.root, str(retained))
        self.assertEqual(outline, read_result(self.root, named))
        self.assertIn(doc["definitionSha256"], outline)
        self.assertIn(report, outline)
        self.assertNotIn("Original criterion", outline)
        heading = "#direction-in-progress"
        self.assertEqual(read_result(self.root, str(retained) + heading).split("\n", 1)[1],
                         read_guide(self.root, report + heading))
        page.unlink()
        page.symlink_to(accepted)
        with self.assertRaises(ValueError):
            read_result(self.root, named)
        page.unlink()
        page.write_text("# Later")
        other = durable_brief.build(brief_id="trial", body="# New goal", flat_settings={}, origins={},
                                    revision=2, predecessor=doc["definitionSha256"], embed_templates=False)
        accepted.write_text(durable_brief.render(other))
        with self.assertRaisesRegex(ValueError, "accepted definition"):
            read_result(self.root, str(retained))
        with self.assertRaisesRegex(ValueError, "accepted definition"):
            read_guide(self.root, str(retained))
        retained.write_text(durable_brief.render_definition_only(other))
        with self.assertRaisesRegex(ValueError, "filename digest"):
            read_result(self.root, str(retained))

    @cost("tool")
    def test_reopen_a_pinned_report_after_the_brief_is_amended(self):
        from factory.landing import change_log
        from factory.briefs import durable_brief

        def jj(*args):
            return subprocess.check_output(["jj", *args], cwd=self.root, text=True, stderr=subprocess.PIPE).strip()

        jj("git", "init", "--colocate")
        original = durable_brief.build(brief_id="trial", body="## Goal\nInitial criterion.",
                                       flat_settings={}, origins={}, embed_templates=False)
        raw = durable_brief.render_definition_only(original)
        retained = "run-inputs/" + durable_brief.sha256_bytes(raw.encode())
        self.put(retained, raw)
        named = "briefs/accepted/trial.md"
        accepted = self.put(named, durable_brief.render(original))
        report = "llm-dlc/loops/trial-results.md"
        page = self.put(report, "# Progress\n## Checks\nOriginal observation.\n## Later\nMore.")

        def note(slug, data):
            doc = change_log.describe("capability", slug, "Try", "Experiment", {report: data}, brief="trial")
            path, contents = change_log.render(doc, "2026/12")
            self.put(path, contents.decode())
            return path

        good = note("first", page.read_bytes())
        bad = note("wrong-pin", b"Another report")
        jj("new")
        revision = jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
        amended = durable_brief.build(brief_id="trial", body="## Goal\nNew criterion.",
                                      revision=2, predecessor=original["definitionSha256"],
                                      flat_settings={}, origins={}, embed_templates=False)
        accepted.write_text(durable_brief.render(amended))
        page.write_text("## Checks\nNew observation.")
        jj("new")
        newer = jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
        self.assertIn("New observation", read_result(self.root, named + "#checks"))
        for source, at in ((good, None), (retained, revision), (named, revision)):
            with self.subTest(source=source):
                goal = read_guide(self.root, source + "#goal", at=at)
                self.assertIn("Initial criterion", goal)
                self.assertNotIn("durable-brief:", goal)
                checks = read_result(self.root, source + "#checks", at=at)
                self.assertIn(revision, checks)
                self.assertIn(original["definitionSha256"], checks)
                self.assertIn("Original observation", checks)
                self.assertNotIn("New observation", checks)
                self.assertNotIn("More.", checks)
        with self.assertRaisesRegex(ValueError, "evidence digest"):
            read_result(self.root, bad)
        with self.assertRaisesRegex(ValueError, "evidence digest"):
            read_guide(self.root, bad)
        with self.assertRaisesRegex(ValueError, "accepted definition"):
            read_result(self.root, retained, at=newer)
        for at in ("HEAD", revision[:10], revision + ":README.md"):
            with self.assertRaisesRegex(ValueError, "full local Git"):
                read_result(self.root, named, at=at)
        with self.assertRaises(ValueError):
            read_guide(self.root, "README.md", at=revision)
        with self.assertRaises(ValueError):
            read_result(self.root, good, at=revision)
        (self.root / good).write_text("# Replacement")
        with self.assertRaisesRegex(ValueError, "committed copy"):
            read_result(self.root, good)

        (self.root / good).unlink()
        self.assertIn("Original observation", read_result(self.root, good + "#checks"))
        page.unlink()
        page.symlink_to(accepted)
        jj("new")
        link = jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
        with self.assertRaisesRegex(ValueError, "regular file"):
            read_result(self.root, named, at=link)

    def test_read_an_example_anchor_and_continue_to_the_numbered_page(self):
        report = "examples/017-trial/README.md"
        path = "examples/README.md"
        row = '- <a id="tag-loop"></a>**loop** (2): Repeat. [017](017-trial/README.md), [005](005-early/example.json)'
        page = self.put(path, "# Guide\n## All\nBefore\n<!-- examples:begin -->\nMany links\n"
                        "<!-- examples:end -->\nAfter\n## Tags\n" + row + '\n- <a id="approach-b8"></a>Other\n'
                        '~~~md\n' + row + '\n~~~\n')
        self.put(report, "# Trial\n## Witness\nFirst call.\n## Output\nMany lines.")
        table = read_guide(self.root, path + "#all")
        self.assertIn("Before", table)
        self.assertIn("After", table)
        self.assertIn("--id NNN", table)
        self.assertNotIn("Many links", table)
        self.assertIn("   9  #tag-loop", read_guide(self.root, path + "#tags"))
        tag = read_guide(self.root, path + "#tag-loop")
        self.assertIn("README.md:9", tag)
        self.assertIn("Repeat. 017, 005", tag)
        self.assertNotIn("Other", tag)
        self.assertIn("Other", read_guide(self.root, path + "#approach-b8"))
        self.assertEqual(read_guide(self.root, report + "#witness"), report + ":2\n## Witness\nFirst call.")
        self.assertNotIn(self.root / report, guides(self.root))
        page.write_text(page.read_text() + row)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            read_guide(self.root, path + "#tag-loop")
        for name in ("examples/017-trial/private/README.md", "examples/017-trial/notes.md"):
            self.put(name, "# Other")
            with self.assertRaises(ValueError):
                read_guide(self.root, name)

    def test_read_one_heading_without_printing_its_children_or_the_session_table(self):
        page = self.put("llm-dlc/README.md", "# Guide\n## Try\nFirst\n## Try\nUse this.\n~~~md\n## Sample\n~~~\n"
                        "### Next\nOmitted\n## End\n" + INDEX_BEGIN + "\n## Generated\n" + INDEX_END)
        outline = read_guide(self.root, "llm-dlc/README.md")
        self.assertIn("#try-1", outline)
        self.assertNotIn("#sample", outline)
        self.assertNotIn("#generated", outline)
        self.assertEqual(read_guide(self.root, "llm-dlc/README.md#try-1"),
                         "llm-dlc/README.md:4\n## Try\nUse this.\n~~~md\n## Sample\n~~~\n"
                         "Subsections (open separately)\n   9  #next")
        end = read_guide(self.root, "llm-dlc/README.md#end")
        self.assertNotIn("Generated", end)
        self.assertIn(INDEX_BEGIN + INDEX_END, end)
        original = page.read_text()
        for damaged in (original.replace(INDEX_END, ""), original + INDEX_BEGIN,
                        original.replace(INDEX_BEGIN, "").replace(INDEX_END, "")):
            page.write_text(damaged)
            for fragment in ("", "#end", "#generated"):
                with self.assertRaisesRegex(ValueError, "index markers"):
                    read_guide(self.root, "llm-dlc/README.md" + fragment)
        page.write_text(original)
        other = self.put("records/log.md", "# Log")
        (page.parent / "alias.md").symlink_to(other)
        for target in ("llm-dlc/README.md#missing", "records/log.md", "llm-dlc/alias.md", str(page)):
            with self.subTest(target=target), self.assertRaises(ValueError):
                read_guide(self.root, target)

    def test_a_finding_opens_by_its_number_and_a_page_without_headings_opens_whole(self):
        self.put("verification/findings.md", "# Findings\n## Open\n### VF-138: a longer number\nNot this.\n"
                 "### VF-13: the short one\nThis.\n#### Later\nOmitted\n"
                 "## Decided and closed\n### VF-092: closed\nFound it.\n")
        for number in ("vf-13", "VF-13", "vf-13-the-short-one"):
            self.assertEqual(read_guide(self.root, "verification/findings.md#" + number),
                             "verification/findings.md:5\n### VF-13: the short one\nThis.\n"
                             "Subsections (open separately)\n   7  #later")
        for number in ("vf-92", "VF-092", "vf-092-closed"):
            self.assertEqual(read_guide(self.root, "verification/findings.md#" + number),
                             "verification/findings.md:10\n### VF-092: closed\nFound it.")
        with self.assertRaisesRegex(ValueError, "no such Markdown heading"):
            read_guide(self.root, "verification/findings.md#vf-1")
        self.put("docs/short.md", "No headings.\n")
        self.assertEqual(read_guide(self.root, "docs/short.md"), "docs/short.md:1\nNo headings.")

    def test_the_root_manual_is_reported_when_it_comes_back(self):
        self.assertEqual(root_manual(self.root), [])
        self.put("ARCHITECTURE.md", "# Architecture\n")
        self.assertIn("ARCHITECTURE.md", root_manual(self.root)[0])

    @cost("tool")
    def test_jj_rename_keeps_the_old_file_and_directory_in_scope(self):
        def jj(*args):
            subprocess.run(["jj", *args], cwd=self.root, check=True, capture_output=True)

        jj("git", "init", "--colocate")
        page = self.put("README.md", "[guide](old/first%20guide.md) and [folder](old/)")
        old = self.put("old/first guide.md", "# Title")
        jj("new")
        old.rename(self.root / "new.md")
        old.parent.rmdir()
        for base in (None, "@-"):
            changed = changed_paths(self.root, base)
            self.assertNotIn(page, changed)
            self.assertIn(self.root / "new.md", changed)
            self.assertEqual(len(broken(page, self.root, changed)), 2)

    # guards: esc-5812ef2b75ed4632a7e1fe37b8d842ff
    def test_a_changed_page_of_a_run_answers_for_its_new_links_under_any_name(self):
        loops, line = "llm-dlc/loops/", {}
        before = {"verification/findings.md": "### VF-12: A title", loops + "older.md": "[dead](old.md)", loops + "answers.md": "[dead](old.md)\n",
                  loops + "trial-results.md": "[dead](old.md)\n", loops + 'odd "one"\n.md': "[dead](old.md)", loops + "queue.jsonl": json.dumps({"brief": loops + "03-brief.md"})}

        def jj(args, **_):  # each revision is a dictionary of files. The tests below ask the real program
            if "log" in args:
                return "\n".join(line)
            asked = "diff" not in args and json.loads(args[-1].partition(":")[2])
            files = line[args[args.index("--from" if "diff" in args else "-r") + 1]]
            if "list" in args:
                return "".join(name + "\0" for name in files if Path(name).match(asked))
            if "show" in args:
                return files[asked]
            now = {p.relative_to(self.root).as_posix(): p.read_text() for p in self.root.rglob("*") if p.is_file()}
            return "".join(f"{name}\0{name}\0" for name in {*files, *now} if files.get(name) != now.get(name))

        found = lambda base=None: broken_in_reports(self.root, changed_paths(self.root, base), base)
        line["one"] = before
        for name, text in before.items():
            self.put(name, text)
        with mock.patch("factory.older.doc_links.subprocess.check_output", jj):
            self.assertEqual(found(), (0, []))
            row = "[dead](old.md)\n| [fine](../../verification/findings.md#vf-12-a-title) | [new](../../verification/findings.md#vf-new-a-title) |"
            for name in ("answers.md", "trial-results.md", "fresh.md"):
                self.put(loops + name, row.replace("old.md", "fresh.md") if name == "fresh.md" else row)
            for name in ("03-brief.md", "review-agent-template.md", "rounds/deeper.md"):
                self.put(loops + name, "[another check or none](missing.md)")
            self.put(loops + 'odd "one"\n.md', "More of [dead](old.md)")
            alias = self.root / loops / "alias.md"
            alias.symlink_to(self.put("verification/elsewhere.md", "[outside the folder](missing.md)"))
            self.assertEqual(broken_in_reports(self.root, {alias}, "one"), (0, []))
            wrong = [f"{loops}{name}:2: ../../verification/findings.md#vf-new-a-title: no such heading or anchor in verification/findings.md"
                     for name in ("answers.md", "fresh.md", "trial-results.md")]
            self.assertEqual((found(), found("one")), ((4, wrong), (4, wrong)))
            for name in ("answers.md", "trial-results.md", "fresh.md"):
                page = self.root / loops / name
                page.write_text(page.read_text().replace("#vf-new-a-title", "#vf-12-a-title"))
            self.assertEqual((found(), found("one")), ((4, []), (4, [])))
            log = self.root / loops / "queue.jsonl"
            log.rename(self.root / "log")
            log.symlink_to(self.root / "log")
            with self.assertRaisesRegex(SystemExit, "through a link"):
                found()
            self.assertEqual(broken_in_reports(self.root, {self.root / loops / "review-agent-template.md"}, "one"), (0, []))
            log.unlink()
            log.mkdir()
            with self.assertRaisesRegex(SystemExit, "can't be read"):
                found()
            log.rmdir()
            (self.root / "log").rename(log)
            # A merge answers only for what neither side had.
            line["two"] = before | {loops + "answers.md": "[dead](other.md)"}
            self.put(loops + "answers.md", "[dead](old.md) [dead](other.md) [new](merged.md)")
            self.assertEqual(found()[1], [loops + "answers.md:1: merged.md: no such local target"])
        with self.assertRaisesRegex(ValueError, "expected a guide"):
            read_guide(self.root, loops + "answers.md")

    @cost("tool")
    def test_a_changed_report_answers_for_the_links_it_gained(self):
        def jj(*args):
            return subprocess.check_output(["jj", *args], cwd=self.root, text=True, stderr=subprocess.PIPE).strip()

        jj("git", "init", "--colocate")
        self.put("docs/there.md", "# Title")
        report = self.put("llm-dlc/loops/first-results.md", "[gone since](old.md)")
        self.put("llm-dlc/loops/second-results.md", "[gone since](old.md)")
        self.put("llm-dlc/loops/notes.md", "[no report](nowhere.md)")
        jj("new")
        found = lambda base=None: broken_in_reports(self.root, changed_paths(self.root, base), base)
        self.assertEqual(found(), (0, []))
        report.write_text("[gone since](old.md), [fine](../../docs/there.md#title) and\n[new](missing.md)")
        self.put("llm-dlc/loops/third-results.md", "[never there](old.md)")
        wrong = ["llm-dlc/loops/first-results.md:2: missing.md: no such local target", "llm-dlc/loops/third-results.md:1: old.md: no such local target"]
        self.assertEqual((found(), found("@-")), ((2, wrong), (2, wrong)))
        # Whoever merges doesn't answer for the reports of either side.
        jj("new", "@-")
        self.put("other.md", "text")
        jj("new", "@", "children(@-) ~ @")
        self.assertEqual(found(), (2, []))

    @cost("tool")
    def test_clean_merge_checks_links_across_the_parent_lines(self):
        def jj(*args):
            return subprocess.check_output(["jj", *args], cwd=self.root, text=True, stderr=subprocess.PIPE).strip()

        jj("git", "init", "--colocate")
        page = self.put("README.md", "# Guide\n")
        target = self.put("docs/details.md", "## Original\n")
        unrelated = self.put("docs/draft.md", "[draft](unrelated.md)")
        jj("new")
        target.write_text("## Renamed\n")
        jj("new", "@-")
        page.write_text("[read](docs/details.md#original)")
        jj("new", "@", "children(@-) ~ @")
        self.assertEqual(jj("diff", "--name-only"), "")
        changed = changed_paths(self.root)
        self.assertTrue({page, target} <= changed)
        self.assertNotIn(unrelated, changed)
        errors = [error for p in guides(self.root) for error in broken(p, self.root, changed)]
        self.assertEqual(len(errors), 1)
        self.assertIn("README.md:1: docs/details.md#original", errors[0])

    def test_a_headings_anchor_is_the_one_github_gives_it(self):
        for heading, anchor in (("A single agent's run", "a-single-agents-run"),
                                ("For agents making changes: submitting a job", "for-agents-making-changes-submitting-a-job"),
                                ("Backends: other machines and the cloud", "backends-other-machines-and-the-cloud"),
                                ("plugin-and-runtime-mode", "plugin-and-runtime-mode"),
                                ("The `check` and [its page](x.md)", "the-check-and-its-page")):
            self.assertEqual(slug(heading), anchor)

    def test_a_continuation_needs_its_own_inputs_and_output_destinations(self):
        self.assertEqual(prompt_errors(REPO), [])
        for name in (queue_settings.KINDS, run_record.SETUP_TEMPLATE, run_record.REVIEW_TEMPLATE):
            self.put(name, (REPO / name).read_text())
        for path in REPO.glob(queue_settings.PROMPT_TEMPLATE.format("*")):
            self.put(path.relative_to(REPO), path.read_text())
        self.put("docs/new-idea.md", "## Continue message\nA partial example with {unknown}.")
        self.assertEqual(prompt_errors(self.root), [])
        for name, field in ((run_record.REVIEW_TEMPLATE, "section"), (run_record.SETUP_TEMPLATE, "record"),
                            (queue_settings.PROMPT_TEMPLATE.format("aspirational"), "brief")):
            page = self.root / name
            original = page.read_text()
            before, heading, after = original.partition("## Continue message")
            page.write_text(before + heading + after.replace("{" + field + "}", "{typo}"))
            with self.subTest(name=name, field=field):
                missing, unknown = prompt_errors(self.root)
                self.assertIn("Continue message: missing prompt field(s) {" + field + "}", missing)
                self.assertIn("unknown prompt field(s) {typo}", unknown)
            page.write_text(original)
        (self.root / run_record.SETUP_TEMPLATE).unlink()
        self.assertIn(run_record.SETUP_TEMPLATE, prompt_errors(self.root)[0])


class ThePages(unittest.TestCase):
    def test_every_link_of_the_front_pages_leads_somewhere(self):
        for name in PAGES:
            with self.subTest(page=name):
                self.assertEqual(broken(REPO / name, REPO), [])
        self.assertEqual(root_manual(REPO), [])

    def test_entry_points_reach_the_decisions_they_delegate(self):
        routes = {
            "README.md": ["engine/cli/README.md", "loops/README.md", "briefs/README.md", "llm-dlc/project-proof.md"],
            "CLAUDE.md": ["docs/architecture.md", "llm-dlc/operating-notes.md", "jobs/README.md",
                          "llm-dlc/publication-guard.md", "loops/java-formal-verification/README.md"],
            "GEMINI.md": ["CLAUDE.md"],
            "examples/tools/targets/README.md": ["loops/java-formal-verification/README.md"],
        }
        for name, owners in routes.items():
            page = REPO / name
            targets = {(page.parent / t.partition("#")[0]).resolve() for _, t in links(page.read_text())}
            for owner in owners:
                self.assertIn(REPO / owner, targets, name)


if __name__ == "__main__":
    unittest.main()
