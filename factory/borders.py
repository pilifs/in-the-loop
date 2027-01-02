"""The areas of the code, and what crosses their borders the wrong way.

An area may use the ones before it in `AREAS`, never the ones after it. Then each can be read, tested and changed without
the rest, and a program loads only what it needs. The folder says the area. Part of the code still lies in one flat folder, so
base/area_map.py names the area of each file. Files that have moved leave a short one behind where their old name is still used.
"""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path

from .base import layout, operation_callers
from .base.area_map import AREAS, BARE, FOLDERS, FORWARDS, MOVED, PACKAGES, PREFIXES, RECURSIVE, TEST_SUPPORT, host_destination, module, owner
from .base.area_map import FLAT as FLAT

ROOT = Path(__file__).resolve().parents[1]
DOTTED = tuple(top + "." for top in PACKAGES)
BARE_PREFIXES = tuple(top + "/" for top in BARE)


def _named(word: str) -> str:
    """The one name a module has here, however it is written: build.checks.x and the bare x are the same file."""
    folder, _, stem = word.replace(".", "/").rpartition("/")
    return module(folder, stem) if folder in FOLDERS or folder.startswith(BARE_PREFIXES) else word.replace("/", ".")


def _sources(root):
    """Include namespace packages too. Skip generated directories and never follow linked folders."""
    for folder in RECURSIVE:
        for directory, dirs, files in os.walk(root / folder):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in
                             {"build", "target", "out", "__pycache__", "node_modules"}
                             and (Path(directory) / d).relative_to(root).as_posix() not in TEST_SUPPORT)
            for file in sorted(files):
                if file.endswith(".py") and (not file.startswith("test_") or file == "test_costs.py"):
                    yield Path(directory) / file
    for folder in FOLDERS:
        if folder not in RECURSIVE and not folder.startswith(PREFIXES):
            for path in (root / folder).glob("*.py"):
                if not path.name.startswith("test_") and path.relative_to(root).as_posix() != "verification/pipeline.py":
                    yield path


def _forwards(root: Path, sources=None) -> dict[Path, str]:
    """Each file that only keeps an old name working, with the file it stands for."""
    found = {}
    for path in _sources(root) if sources is None else sources:
        if path.is_symlink():
            raise ValueError(f"linked Python source: {path}")
        if not path.relative_to(root).as_posix().startswith(FORWARDS):
            continue
        with path.open() as source:
            header = source.readline()
            if header.startswith("#!"):
                header = source.readline()
        if (target := MOVED.match(header)) and host_destination(target[1]):
            found[path] = _named(target[1])
    return found


def _name(root, path):
    return module(path.parent.relative_to(root).as_posix(), path.stem)


def destinations(aliases):
    """Resolve each forwarding chain once. Moving a bare module can preserve its import name."""
    resolved = {}
    for name in aliases:
        route = set()
        target = name
        while target in aliases and target not in resolved and aliases[target] != target:
            if target in route:
                raise ValueError(f"circular module forwarding at {target}")
            route.add(target)
            target = aliases[target]
        resolved[name] = resolved.get(target, target)
        resolved.update(dict.fromkeys(route, resolved[name]))
    return resolved


def _aliases(root, forwards):
    aliases = {}
    for path, target in forwards.items():
        name = _name(root, path)
        if aliases.setdefault(name, target) != target:
            raise ValueError(f"conflicting forwarders for {name}")
    return destinations(aliases)


def moved(root: Path = ROOT) -> dict[str, str]:
    """The old names that still work, with the module that each one stands for."""
    return _aliases(root, _forwards(root))


def callers(root: Path = ROOT):
    """Check the same production sources as the import graph, including old entry points."""
    paths = list(_sources(root))
    forwards = _forwards(root, paths)
    aliases = _aliases(root, forwards)
    # A flat launcher such as jobs/old.py can be imported as both old and jobs.old.
    for path in forwards:
        whole = path.relative_to(root).with_suffix("").as_posix().removesuffix("/__init__").replace("/", ".")
        aliases[whole] = aliases[_name(root, path)]
    return operation_callers.check(((p.relative_to(root).as_posix(), p.read_bytes()) for p in paths), aliases)


def _names(root: Path, sources, old):
    """Every production module, including any whose area is still unknown."""
    listed = {name: area for area, names in AREAS.items() for name in names.split()}
    for path in sources:
        if path not in old and (name := _name(root, path)):
            folder = path.parent.relative_to(root).as_posix()
            yield name, listed.get(name, owner(folder, FOLDERS)), path


IMPORT = re.compile(r"^[ \t]*(?:from[ \t]+([\w.]+)[ \t]+import[ \t]+(\([^)]*\)|[^\n#;]+)|import[ \t]+([^\n#;]+))", re.M)
WORD = re.compile(r"([\w.]+)(?:[ \t]+as[ \t]+\w+)?")


def used(text: str, home: str = "") -> set[str]:
    """Every name that a file may import a module by. HOME is its package. Read by pattern: parsing all files takes seconds,
    and this runs with every commit."""
    found = set()
    for source, names, plain in IMPORT.findall(text):
        if source.startswith("."):
            up = len(source) - len(source.lstrip("."))
            source = ".".join([*home.split(".")[:len(home.split(".")) - up + 1], *filter(None, [source.lstrip(".")])])
        found |= {source, *(f"{source}.{name}" for name in WORD.findall(names))} if source else set(WORD.findall(plain))
    return found


def modules(root: Path = ROOT) -> dict[str, tuple[str | None, Path]]:
    """Each module with its area, or None for one that nobody has given one."""
    sources = list(_sources(root))
    return {name: (area, path) for name, area, path in _names(root, sources, _forwards(root, sources))}


def borrowed(root: Path = ROOT) -> set[tuple[str, str]]:
    """Production files that use a test support module, which has no area and so no links. A literal path or name counts too.
    A place that the support files will move to counts as well, whoever owns it. The syntax decides, so a comment is no use."""
    support = {}
    for folder in {place for old in TEST_SUPPORT for place in layout.places(old)}:
        bare = folder.rpartition("/")[0].replace("/", ".") + "."
        for path in (root / folder).rglob("*.py"):
            file = path.relative_to(root).as_posix()
            whole = file.removesuffix(".py").removesuffix("/__init__").replace("/", ".")
            for name, used_file in ((file, file), (whole, file), (whole.removeprefix(bare), file), (folder.replace("/", ".") + ".*", folder), ("fixtures.*", folder)):
                support.setdefault(name, set()).add(used_file)
    found = set()
    for path in _sources(root) if support else ():
        text, file = path.read_text(), path.relative_to(root).as_posix()
        if "fixtures" in text:
            try:
                tree = ast.parse(text)
            except SyntaxError:
                found.add((file, "not readable as Python"))
                continue
            found |= {(file, used_file) for name in _mentioned(tree, path.parent.relative_to(root).parts) for used_file in support.get(name, ())}
    return found


def _mentioned(tree, package):
    """Each name that the syntax imports, and each literal that is a whole name or path. PACKAGE is the folder of the file."""
    docs = {id(node.body[0].value) for node in ast.walk(tree) if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and node.body and isinstance(node.body[0], ast.Expr)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (name.name for name in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = ".".join([*(package[:len(package) - node.level + 1] if node.level else ()), *filter(None, [node.module])])
            yield from (base, *(f"{base}.{name.name}" for name in node.names))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and "*" not in node.value and id(node) not in docs:    # a star is for imports
            yield node.value.strip("/")


def _graph(root):
    # A launcher and a package can share an import name (viewer_export).
    # Keep every source file until we have read its imports.
    sources = list(_sources(root))
    forwards = _forwards(root, sources)
    files = list(_names(root, sources, forwards))
    old = _aliases(root, forwards)
    known, found = {}, set()
    for name, area, path in files:
        if name in known and known[name] != area:
            raise ValueError(f"conflicting areas for {name} at {path}")
        known[name] = area
    for name, _, path in files:
        home = name if path.stem == "__init__" else name.rpartition(".")[0]
        words = used(path.read_text(), home)
        targets = {old.get(name, name) for name in map(_named, words)} & known.keys()
        # A named submodule already identifies its area, by its old name too. Keep the package itself for direct imports.
        parents = {other.rpartition(".")[0] for other in targets | words & old.keys() if other.startswith(DOTTED)}
        found |= {(name, other) for other in targets - parents - {name}}
    return known, found


def links(root: Path = ROOT) -> set[tuple[str, str]]:
    """Who uses whom."""
    return _graph(root)[1]


def wrong(root: Path = ROOT) -> set[tuple[str, str]]:
    """The links to an area that comes later. A link to or from a module without an area is left out. So always ask `modules` for those too,
    as the border tests and the rehearsal of a move do. Once such a module has an area, its links count here."""
    rank = {area: n for n, area in enumerate(AREAS)}
    areas, edges = _graph(root)
    return {(a, b) for a, b in edges if areas[a] and areas[b] and rank[areas[a]] < rank[areas[b]]}


# The links that still break the rule. A cut one leaves this list, and none may join it.
KNOWN = {(user, name) for line in """
    checkpoint: build.landing.writer_publication build.landing.writer_workspace
    planning.intake.brief_intake: build.publication.viewer.brief_lifecycle factory_events build.observability.recording.intake_events
    build.orchestration.queue.early_dispatch: recording_archive
    planning.intake.intake_delivery: build.observability.recording.intake_events
    build.orchestration.queue.preparation_upgrade: recording_archive
    build.orchestration.runs.single_run: factory.older.sync recording_archive build.observability.recording.run_events
    build.orchestration.queue.upcoming_work: build.observability.recording.queue_events
    build.orchestration.queue.writer_upcoming: build.landing.service.writer_backlog
    build.orchestration.clients.agent_client: build.observability.recording.client_events build.orchestration.runs.tool_time build.observability.recording.loop_events
    build.landing.commit_writer: writer_events
    build.landing.landing: build.orchestration.queue.queue_state
    build.landing.merge_resolution: build.orchestration.queue.queue_state
    build.landing.prune_workspaces: recording_archive
    build.landing.writer_commit: build.orchestration.queue.keeper_receipts factory.older.sync factory.older.sync_commands.writer
    build.landing.writer_effects: build.orchestration.queue.writer_attention build.orchestration.queue.writer_polls build.orchestration.runs.writer_runs
    build.landing.writer_effects: finding_disclosure writer_projections writer_reviews
    build.landing.writer_maintenance: build.orchestration.queue.queue_keeping
    build.landing.writer_shadow: build.orchestration.queue.queue_state
    build.landing.writer_workspace: planning.briefs.durable_brief build.orchestration.queue.early_setup build.orchestration.queue.queue_order
    build.landing.writer_workspace: build.orchestration.queue.queue_state build.orchestration.runs.run_record factory.older.sync
    build.landing.writer_workspace: factory.older.sync_commands.writer
    finding_workflow: factory.older.sync
    job_events: project_evidence
    lean: project_lean project_pr
    merge_discovery: build.observability.recording.discovery_events
    project_evidence: build.orchestration.runs.run_record
    project_plan: claim_events build.observability.recording.observation_roster build.observability.recording.plan_attempts
    project_review: factory.older.sync
    promotion: build.landing.writer_publication build.landing.writer_workspace
    promotion_records: default_run
    publication_guard: build.landing.commit_writer
    publication_guard.gates: build.landing.writer_publication
    publication_guard.projection: finding_disclosure
    result_inputs: writer_staging
    review_candidates: build.orchestration.queue.queue_state
    build.publication.archive.trace_uploader: build.landing.writer_workspace
    build.publication.viewer.viewer_export.disclosure: factory.older.sync
    build.publication.viewer.viewer_export.readers: factory.older.sync
    build.publication.viewer.viewer_snapshot.snapshot_cut: factory.older.sync
    build.publication.viewer.viewer_snapshot.traces: factory.older.sync
""".strip().splitlines() for user, _, names in [line.strip().partition(": ")] for name in names.split()}
