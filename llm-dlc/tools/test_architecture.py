#!/usr/bin/env python3
"""Tests for the pages a reader starts from, ARCHITECTURE.md and README.md, and the guide to the target routes
(examples/tools/targets/README.md): every file they send a reader to is in the repository, and every heading they
link to is on the page they name.

ARCHITECTURE.md says which file owns each decision, so a link there that leads nowhere is the page describing a
repository that is not this one: a file was moved or removed and the map was not updated with it. Two boundaries
are also checked against the tools on disk: only the queue's store writes the queue file and an entry's lifecycle
fields, and only the transport, archive and redaction modules read the storage credentials.

Run: python3 llm-dlc/tools/test_architecture.py"""
from __future__ import annotations

import ast
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PAGES = ("ARCHITECTURE.md", "README.md", "briefs/README.md", "llm-dlc/early-setup.md", "llm-dlc/publication-guard.md", "examples/tools/targets/README.md")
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


TOOLS = Path(__file__).parent


# These are the workflows that operate on a queue entry in memory. Reports of the same
# shape are built elsewhere; the durable-file check applies to every production module.
QUEUE_WORKFLOWS = {"brief_queue", "brief_intake", "intake_delivery", "early_setup", "early_dispatch", "project_submission", "proof_line",
                   "round_handoff", "rounds", "queue_blockers", "queue_merge", "dead_letter", "families",
                   "proving", "session_record"}
ENTRY_NAMES = {"entry", "e", "child", "parent", "target", "made", "old", "mine"}
QUEUE_SCHEMA = json.loads((TOOLS / "queue.schema.json").read_bytes())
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


class Ownership(unittest.TestCase):
    def test_storage_credentials_have_only_their_transport_archive_and_redaction_readers(self):
        # Include path construction and imports through an alias as well as calls to the reader.
        protected = {"R2_CREDENTIALS", "PURGE_TOKEN", "WRANGLER_CONFIGS", "ORIGINALS_CREDENTIALS",
                     "read_r2_credentials", "cloudflare-token", "r2-credentials", "r2-originals-*",
                     "r2-originals-writer", "r2-originals-reader", ".wrangler"}
        readers = set()
        for path in TOOLS.rglob("*.py"):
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
                    readers.add(path.relative_to(TOOLS).as_posix())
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
        for path in TOOLS.rglob("*.py"):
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
