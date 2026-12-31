"""The areas of the code, and what crosses their borders the wrong way.

An area may use the ones before it in `AREAS`, never the ones after it. Then each can be read, tested and changed without
the rest, and a program loads only what it needs. The folder says the area. Part of the code still lies in one flat folder, so
base/area_map.py names the area of each file. Files that have moved leave a short one behind where their old name is still used.
"""
from __future__ import annotations

import re
from pathlib import Path

from .base.area_map import AREAS, FLAT, FOLDERS, FORWARDS, MOVED, PACKAGES, module

ROOT = Path(__file__).resolve().parents[1]
DOTTED = tuple(top.rstrip("/") + "." for top in PACKAGES)


def _named(word: str) -> str:
    """The one name a module has here, however it is written: build.checks.x and the bare x are the same file."""
    folder, _, stem = word.replace(".", "/").rpartition("/")
    return module(folder, stem) if folder in FOLDERS else word


def _forwards(root: Path) -> dict[Path, str]:
    """Each file that only keeps an old name working, with the file it stands for."""
    found = {}
    for path in (path for top in FORWARDS for path in (root / top).rglob("*.py")):
        if path.name.startswith("test_"):
            continue
        with path.open() as source:
            header = source.readline()
            if header.startswith("#!"):
                header = source.readline()
        if target := MOVED.match(header):
            found[path] = _named(target[1])
    return found


def moved(root: Path = ROOT) -> dict[str, str]:
    """The old names that still work, with the module that each one stands for."""
    return {module(path.parent.relative_to(root).as_posix(), path.stem): target for path, target in _forwards(root).items()}


def _names(root: Path):
    """Every module that is not a test: the name it is imported by, its folder and its file."""
    old = _forwards(root)
    for folder in (*FOLDERS, FLAT):
        for path in (root / folder).glob("*.py"):
            if path.name.startswith("test_") and path.name != "test_costs.py" or path in old:
                continue
            name = module(folder, path.stem)
            if name and not (folder == "verification" and path.stem == "pipeline"):    # a forward to the one in jobs
                yield name, folder, path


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
    listed = {name: area for area, names in AREAS.items() for name in names.split()}
    return {name: (listed.get(name, FOLDERS.get(folder)), path) for name, folder, path in _names(root)}


def links(root: Path = ROOT) -> set[tuple[str, str]]:
    """Who uses whom."""
    # A launcher and a package can share an import name (viewer_export).
    # Keep every source file until we have read its imports.
    files = list(_names(root))
    known, old, found = {name for name, _, _ in files}, moved(root), set()
    for name, _, path in files:
        home = name if path.stem == "__init__" else name.rpartition(".")[0]
        words = used(path.read_text(), home)
        targets = {old.get(name, name) for name in map(_named, words)} & known
        # A named submodule already identifies its area, by its old name too. Keep the package itself for direct imports.
        parents = {other.rpartition(".")[0] for other in targets | words & old.keys() if other.startswith(DOTTED)}
        found |= {(name, other) for other in targets - parents - {name}}
    return found


def wrong(root: Path = ROOT) -> set[tuple[str, str]]:
    """The links to an area that comes later. A module that nobody has given an area is left out: the test names it."""
    rank = {area: n for n, area in enumerate(AREAS)}
    place = {name: rank[area] for name, (area, _) in modules(root).items() if area}
    return {(a, b) for a, b in links(root) if a in place and b in place and place[a] < place[b]}


# The links that still break the rule. A cut one leaves this list, and none may join it.
KNOWN = {(user, name) for line in """
    checkpoint: factory.landing.writer_publication factory.landing.writer_workspace
    factory.briefs.brief_intake: brief_lifecycle factory_events intake_events
    factory.briefs.early_dispatch: recording_archive
    factory.briefs.intake_delivery: intake_events
    factory.briefs.preparation_upgrade: recording_archive
    factory.briefs.single_run: factory.older.sync recording_archive run_events
    factory.briefs.upcoming_work: queue_events
    factory.briefs.writer_upcoming: factory.services.writer_backlog
    factory.clients.agent_client: client_events factory.briefs.tool_time loop_events
    factory.landing.commit_writer: writer_events
    factory.landing.landing: factory.briefs.queue_state
    factory.landing.merge_resolution: factory.briefs.queue_state
    factory.landing.prune_workspaces: recording_archive
    factory.landing.writer_commit: factory.briefs.keeper_receipts factory.older.sync factory.older.sync_commands.writer
    factory.landing.writer_effects: factory.briefs.writer_attention factory.briefs.writer_polls factory.briefs.writer_runs
    factory.landing.writer_effects: finding_disclosure writer_projections writer_reviews
    factory.landing.writer_maintenance: factory.briefs.queue_keeping
    factory.landing.writer_shadow: factory.briefs.queue_state
    factory.landing.writer_workspace: factory.briefs.durable_brief factory.briefs.early_setup factory.briefs.queue_order
    factory.landing.writer_workspace: factory.briefs.queue_state factory.briefs.run_record factory.older.sync
    factory.landing.writer_workspace: factory.older.sync_commands.writer
    finding_workflow: factory.older.sync
    job_events: project_evidence
    lean: project_lean project_pr
    merge_discovery: discovery_events
    project_evidence: factory.briefs.run_record
    project_plan: claim_events observation_roster plan_attempts
    project_review: factory.older.sync
    promotion: factory.landing.writer_publication factory.landing.writer_workspace
    promotion_records: default_run
    publication_guard: factory.landing.commit_writer
    publication_guard.gates: factory.landing.writer_publication
    publication_guard.projection: finding_disclosure
    result_inputs: writer_staging
    review_candidates: factory.briefs.queue_state
    trace_uploader: factory.landing.writer_workspace
    viewer_export.disclosure: factory.older.sync
    viewer_export.readers: factory.older.sync
    viewer_snapshot.snapshot_cut: factory.older.sync
    viewer_snapshot.traces: factory.older.sync
""".strip().splitlines() for user, _, names in [line.strip().partition(": ")] for name in names.split()}
