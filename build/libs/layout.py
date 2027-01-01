"""Where the folders go in the restructure (restructure.md#folder-map). A reader accepts both places until a move is over.

A long-running program compares the code it loaded with the code on disk, and the code that takes over has to come to the
same answer. So its list names the new places before the first file moves (own_code.py, services/writer_service.py). A file
that goes to a place not named here needs its row in an earlier landing. This moves nothing and says nothing of whether a
move has happened.
"""
from __future__ import annotations

JAVA = "projects/java-proof-workflow"
# What of the flat folder jobs/ belongs to the Java project: how a case is set up and built, its class paths and its theorems.
# Every other module there is the runner's and goes to build/jobs. The runner works without these (jobs/test_runner_alone.py).
# lean and project_inputs are still in jobs/: their bytes at that path are in the work keys of registered proofs.
JAVA_JOBS = ("case_task", "catalog_inputs", "classpath", "jdk", "lean", "project_inputs", "rebuild", "setup", "setup_prepare", "template",
             "workloads/verification")
BUILD_ENTRIES = ("build/__init__.py", "build/__main__.py")
# What moves whole. The job records stay in verification/, and so does verification/schema: records of the first format name it
# by a relative path, and its two files have the names of the second format's in jobs/schema.
PLANNED = {
    "briefs": "planning",
    "engine": "core/engine",
    "examples": f"{JAVA}/examples",
    "factory/base": "build/libs",
    # What defines and admits a brief. The rest of factory/briefs runs it and is split below.
    **{f"factory/briefs/{name}.py": f"planning/briefs/{name}.py" for name in ("brief_artifacts", "brief_authoring", "brief_read", "durable_brief")},
    **{f"factory/briefs/{name}.py": f"planning/intake/{name}.py" for name in ("brief_inbox", "brief_intake", "intake_delivery")},
    "factory/clients": "build/orchestration/clients",
    "factory/commands": "build/commands",
    "factory/areas.py": "build/commands/areas.py",
    "factory/calls.py": "build/commands/calls.py",
    "factory/run.py": "build/commands/run.py",
    "factory/words.py": "build/commands/words.py",
    "factory/deprecations": "build/checks/deprecations",
    "factory/landing": "build/landing",
    "factory/operational": "build/observability",
    **{f"jobs/{name}.py": f"{JAVA}/workloads/{name.rpartition('/')[2]}.py" for name in JAVA_JOBS},
    "jobs/profiles": f"{JAVA}/workloads/profiles",
    "jobs/schema": "build/jobs/schema",
    "jobs/systemd": "build/jobs/systemd",
    "lib": f"{JAVA}/jvmcontract",
    "lib/tools": "build/checks",
    "loops/discovery": "projects/discovery",
    "loops/java-formal-verification": f"{JAVA}/workflow",
    "loops/pelican-swarm-benchmark": "projects/pelican-swarm-benchmark",
    "verification/capture.py": "build/jobs/capture.py",
    "verification/layout.py": "build/jobs/layout.py",
    "verification/projects": f"{JAVA}/verification/projects",
}
SPLIT = {    # folders whose files go to several places
    "factory/briefs": ("build/orchestration/queue", "build/orchestration/runs", "planning/briefs", "planning/intake"),
    "factory/older": ("build/publication", "build/commands"),
    "factory/rules": ("build/orchestration/campaigns", "build/orchestration/pairs", f"{JAVA}/workflow"),
    "factory/services": ("build/landing", "build/observability", "build/orchestration/campaigns", "build/orchestration/pairs"),
    # The runner's modules, and the tests and guides of both sides. JAVA_JOBS names what goes to the project.
    "jobs": ("build/jobs", f"{JAVA}/workloads"),
    "jobs/workloads": ("build/jobs/workloads", f"{JAVA}/workloads"),
    "llm-dlc/tools": ("build/libs", "build/observability", "build/publication", "build/commands", f"{JAVA}/verification"),
}
ROOTS = frozenset(place.partition("/")[0] for place in PLANNED.values())


def places(path: str) -> tuple[str, ...]:
    """Where a file or folder of today's layout can be: here first, then each place the nearest row gives it."""
    folder = path
    while folder and folder not in PLANNED and folder not in SPLIT:
        folder = folder.rpartition("/")[0]
    if not folder:
        return (path,)
    rest = path[len(folder):]
    return (path, *(place + rest for place in ((PLANNED[folder],) if folder in PLANNED else SPLIT[folder])))


def planned(path: str) -> str | None:
    """The one path that a file of today's layout gets, or None where it stays or its folder is split."""
    found = places(path)
    return found[1] if len(found) == 2 else None
