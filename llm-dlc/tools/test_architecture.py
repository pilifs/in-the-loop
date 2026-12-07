#!/usr/bin/env python3
"""Tests for the pages a reader starts from, ARCHITECTURE.md and README.md, and the guide to the target routes
(examples/tools/targets/README.md): every file they send a reader to is in the repository, and every heading they
link to is on the page they name.

ARCHITECTURE.md says which file owns each decision, so a link there that leads nowhere is the page describing a
repository that is not this one: a file was moved or removed and the map was not updated with it. The import graph and queue writer ownership are also checked against the tools on disk.

Run: python3 llm-dlc/tools/test_architecture.py"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PAGES = ("ARCHITECTURE.md", "README.md", "examples/tools/targets/README.md")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^#{1,6} +(.+?)\s*$")


def prose(text: str) -> list[str]:
    """A page's lines outside its fenced blocks: a diagram's or a command's brackets are not links."""
    out, fenced = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            out.append(line)
    return out


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading: lower case, a link's text without its target, punctuation dropped but for
    hyphens and underscores, and each space a hyphen."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(text: str) -> set[str]:
    """Every anchor of a page: each heading's, and `-1`, `-2` for a heading that repeats."""
    seen: dict[str, int] = {}
    out = set()
    for line in prose(text):
        if m := HEADING.match(line):
            s = slug(m[1])
            n = seen.get(s, 0)
            seen[s] = n + 1
            out.add(s if n == 0 else f"{s}-{n}")
    return out


def broken(page: Path, root: Path) -> list[str]:
    """The links of a page that lead to no file under ROOT, or to no heading of the page they name. Links to
    another site are not followed."""
    out = []
    text = page.read_text()
    for line in prose(text):
        for target in LINK.findall(line):
            if re.match(r"[a-z][a-z0-9+.-]*:", target):
                continue  # https:, mailto:
            path, _, anchor = target.partition("#")
            to = (page.parent / path).resolve() if path else page
            if root.resolve() not in (to, *to.parents) or not to.exists():
                out.append(f"{page.name}: {target}: no such file")
            elif anchor and to.is_file() and to.suffix == ".md" and anchor not in anchors(to.read_text()):
                out.append(f"{page.name}: {target}: no such heading in {to.relative_to(root.resolve())}")
    return out


LAYERS = Path(__file__).with_name("import-layers.json")


def dependencies(folder):
    """All in-tree production imports, including function-local and package imports."""
    modules = {".".join(p.relative_to(folder).with_suffix("").parts).removesuffix(".__init__"): p
               for p in folder.rglob("*.py") if not p.name.startswith("test_")}
    edges, deferred = {}, {}
    for module, path in modules.items():
        imports, local = set(), 0
        def visit(node, depth=0):
            nonlocal local
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                prefix = node.module or ""
                if node.level:
                    parts = module.split(".") if path.stem == "__init__" else module.split(".")[:-1]
                    prefix = ".".join([*parts[:len(parts) - node.level + 1], *([prefix] if prefix else [])])
                names = [prefix, *(f"{prefix}.{a.name}" for a in node.names)]
            else:
                names = []
            targets = {n for n in names if n in modules}
            imports.update(targets)
            local += bool(depth and targets)
            for child in ast.iter_child_nodes(node):
                visit(child, depth + isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)))
        visit(ast.parse(path.read_bytes(), filename=str(path)))
        edges[module], deferred[module] = imports, local
    return edges, deferred


def limits(edges, deferred, layer):
    reach = {}
    for module in edges:
        pending, seen = list(edges[module]), set()
        while pending:
            n = pending.pop()
            if n not in seen:
                seen.add(n)
                pending.extend(edges[n] - seen)
        reach[module] = seen
    return {"upward": sorted(f"{m} -> {n}" for m, deps in edges.items() for n in deps if layer[n] > layer[m]),
            "cyclic": sorted(f"{m} -> {n}" for m, deps in edges.items() for n in deps if m in reach[n]),
            "deferred": {m: n for m, n in sorted(deferred.items()) if n}}


SIZES = LAYERS.with_name("size-limits.json")
BRANCHES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.TryStar, ast.With, ast.AsyncWith,
            ast.BoolOp, ast.IfExp, ast.comprehension, ast.Match)


def size_exceptions(sources):
    """Physical lines and AST branch points, including the nested work a function contains."""
    sizes = {"modules": {}, "lines": {}, "branches": {}}
    def visit(node, name):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            name += "." + node.name
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lines = node.end_lineno - node.lineno + 1
            branches = sum(isinstance(child, BRANCHES) for child in ast.walk(node))
            if lines > 100:
                sizes["lines"][name] = lines
            if branches > 50:
                sizes["branches"][name] = branches
        for child in ast.iter_child_nodes(node):
            visit(child, name)
    for module, source in sources:
        lines = len(source.splitlines())
        if lines > 1500:
            sizes["modules"][module] = lines
        visit(ast.parse(source), module)
    return sizes


def production_sizes():
    return size_exceptions((".".join(path.relative_to(LAYERS.parent).with_suffix("").parts), path.read_text())
                           for path in sorted(LAYERS.parent.rglob("*.py"))
                           if not path.name.startswith("test_") and path.name != "conftest.py" and "fixtures" not in path.parts)


def increases(old, new):
    """A removed exception cannot return, even when the aggregate stays flat."""
    errors = []
    for group, values in new.items():
        before = old[group]
        if isinstance(values, list):
            errors.extend(f"{group}: {key}" for key in sorted(set(values) - set(before)))
        else:
            errors.extend(f"{group}: {key} grew to {value}" for key, value in values.items()
                          if value > before.get(key, 0))
    return errors


def limit_history(path, field=None):
    """Check successive committed budgets and the working tree, including a committed relaxation at HEAD."""
    rel = str(path.relative_to(REPO))
    def git(*args):
        return subprocess.check_output(["git", "-C", str(REPO), *args], text=True)
    revisions = git("log", "--first-parent", "--reverse", "--format=%H", "HEAD", "--", rel).split()
    previous = None
    errors = []
    for rev in [*revisions, None]:
        doc = json.loads(git("show", f"{rev}:{rel}") if rev else path.read_bytes())
        current = doc[field] if field else doc
        if previous is not None:
            errors.extend(increases(previous, current))
        previous = current
    return errors


# These are the workflows that operate on a queue entry in memory. Reports of the same
# shape are built elsewhere; the durable-file check applies to every production module.
QUEUE_WORKFLOWS = {"brief_queue", "project_submission", "proof_line", "round_handoff", "rounds",
                   "queue_blockers", "queue_merge", "dead_letter", "families", "proving", "session_record"}
ENTRY_NAMES = {"entry", "e", "child", "parent", "target", "made", "old", "mine"}
QUEUE_SCHEMA = json.loads(LAYERS.with_name("queue.schema.json").read_bytes())
ENTRY_FIELDS = set(QUEUE_SCHEMA["$defs"]["entry"]["properties"]) | {"nextStep", "awaitingRound"}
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


class ImportLayers(unittest.TestCase):
    def test_workflow_imports_respect_the_recorded_layers_and_limits(self):
        config = json.loads(LAYERS.read_bytes())
        edges, deferred = dependencies(LAYERS.parent)
        layer = {m: n for n, group in enumerate(config["layers"]) for m in group["modules"]}
        self.assertEqual(set(layer), set(edges), "assign each production module a layer")
        self.assertEqual(sum(len(g["modules"]) for g in config["layers"]), len(layer), "a module has one layer")
        self.assertEqual(limits(edges, deferred, layer), config["limits"],
                         "remove retired exceptions alongside the dependency; a new exception needs architectural review")


    @cost("tool")
    def test_size_and_import_budgets_can_only_shrink(self):
        self.assertEqual(production_sizes(), json.loads(SIZES.read_bytes()),
                         "reduce new code or lower the recorded exception after a reduction")
        self.assertEqual(limit_history(SIZES) + limit_history(LAYERS, "limits"), [])
        example = "def sample():\n" + "    pass\n" * 100
        measured = size_exceptions([("fixture", example)])
        self.assertEqual(measured["lines"], {"fixture.sample": 101})
        self.assertTrue(increases({"lines": {}}, {"lines": measured["lines"]}))
        self.assertTrue(increases({"cyclic": ["a -> b"]}, {"cyclic": ["b -> a"]}))
        self.assertFalse(increases({"deferred": {"a": 2}}, {"deferred": {"a": 1}}))

    def test_storage_credentials_have_only_their_transport_archive_and_redaction_readers(self):
        # Include path construction and imports through an alias as well as calls to the reader.
        protected = {"R2_CREDENTIALS", "PURGE_TOKEN", "WRANGLER_CONFIGS", "ORIGINALS_CREDENTIALS",
                     "read_r2_credentials", "cloudflare-token", "r2-credentials", "r2-originals-*",
                     "r2-originals-writer", "r2-originals-reader", ".wrangler"}
        readers = set()
        for path in LAYERS.parent.rglob("*.py"):
            if path.name.startswith("test_"):
                continue
            tree = ast.parse(path.read_bytes())
            parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    names = {node.value, *node.value.split("/")}
                elif isinstance(node, ast.ImportFrom):
                    names = {alias.name for alias in node.names}
                else:
                    names = {getattr(node, "id", None), getattr(node, "attr", None)}
                if names & protected:
                    readers.add(path.relative_to(LAYERS.parent).as_posix())
                if "R2Client" in names and path.name != "trace_uploader.py":
                    parent = parents.get(node)
                    call = parents.get(parent)
                    base = isinstance(parent, ast.ClassDef) and node in parent.bases
                    transport = (isinstance(parent, ast.keyword) and parent.arg == "client" and isinstance(call, ast.Call)
                                 and ast.unparse(call.func) in {"trace_uploader.delete_log", "trace_uploader.put_log",
                                                               "trace_uploader.upload_jobs"})
                    self.assertTrue(path.name == "sync.py" and (base or transport), str(path))
                if "storage_literals" in names and path.name != "trace_literals.py":
                    scope = parents.get(node)
                    while scope and not isinstance(scope, ast.FunctionDef):
                        scope = parents.get(scope)
                    self.assertTrue(path.name == "sync.py" and scope and scope.name == "personal_literals", str(path))
        self.assertEqual(readers, {"trace_uploader.py", "trace_literals.py", "artifacts.py"})

    def test_only_the_store_writes_the_queue_file_and_lifecycle_fields(self):
        cases = ["(root / QUEUE).write_bytes(b'x')", "p = root / 'queue.json'\np.open('w')",
                 "entry['awaiting']['settled'] = {}", "entry['done'].append('domain-land')",
                 "data.update(hold={})", "entry.pop('state')", "entry.update({'runs': {}})",
                 "entry['retries'] = 3", "data['defaults'].update(model='test')"]
        for source in cases:
            with self.subTest(source=source):
                self.assertTrue(queue_writes(ast.parse(source), True))
        self.assertFalse(queue_writes(ast.parse("p = root / QUEUE\np.open('rb')\nreport.update(state='done')"), True))
        errors = []
        for path in LAYERS.parent.rglob("*.py"):
            if path.stem == "queue_state" or path.name.startswith("test_"):
                continue
            for line, reason in queue_writes(ast.parse(path.read_bytes()), path.stem in QUEUE_WORKFLOWS):
                errors.append(f"{path.name}:{line}: {reason}")
        self.assertEqual(errors, [])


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
                         ["PAGE.md: tools/moved.py: no such file", "PAGE.md: ../outside.md: no such file",
                          "PAGE.md: docs/other.md#thrice: no such heading in docs/other.md",
                          "PAGE.md: #who-owned-what: no such heading in PAGE.md"])

    def test_a_headings_anchor_is_the_one_github_gives_it(self):
        for heading, anchor in (("A single agent's run", "a-single-agents-run"),
                                ("For agents making changes: submitting a job", "for-agents-making-changes-submitting-a-job"),
                                ("Backends: other machines and the cloud", "backends-other-machines-and-the-cloud"),
                                ("plugin-and-runtime-mode", "plugin-and-runtime-mode"),
                                ("The `check` and [its page](x.md)", "the-check-and-its-page")):
            self.assertEqual(slug(heading), anchor)


class ThePages(unittest.TestCase):
    def test_every_link_of_the_front_pages_leads_somewhere(self):
        for name in PAGES:
            with self.subTest(page=name):
                self.assertEqual(broken(REPO / name, REPO), [])

    def test_the_architecture_page_names_its_owners_by_links(self):
        # the control for the test above: the page has links for it to follow, into each part of the repository
        targets = {t.partition("#")[0] for line in prose((REPO / "ARCHITECTURE.md").read_text()) for t in LINK.findall(line)}
        for part in ("llm-dlc/tools/", "verification/", "examples/tools/", "lib/"):
            self.assertTrue(any(t.startswith(part) for t in targets), part)
        self.assertGreater(len(targets), 30)


if __name__ == "__main__":
    unittest.main()
