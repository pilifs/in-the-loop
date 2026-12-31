"""Where the folders go in the restructure (restructure.md#folder-map). A reader accepts both places until a move is over.

Only a folder that moves whole is here. One that the map splits (factory/briefs, factory/services, llm-dlc/tools) gets its rows
with the change that splits it. This moves nothing and says nothing of whether a move has happened.
"""
from __future__ import annotations

JAVA = "projects/java-proof-workflow"
PLANNED = {
    "briefs": "planning",
    "engine": "core/engine",
    "examples": f"{JAVA}/examples",
    "factory/base": "build/libs",
    "factory/clients": "build/orchestration/clients",
    "factory/commands": "build/scripts",
    "factory/landing": "build/landing",
    "factory/operational": "build/observability",
    "jobs": "build/jobs",
    "lib": f"{JAVA}/jvmcontract",
    "lib/tools": "build/checks",
    "loops/java-formal-verification": f"{JAVA}/workflow",
    "loops/pelican-swarm-benchmark": "projects/pelican-swarm-benchmark",
    "verification/projects": f"{JAVA}/verification/projects",
}
ROOTS = frozenset(place.partition("/")[0] for place in PLANNED.values())


def planned(path: str) -> str | None:
    """The path that a file of today's layout gets, or None where no whole folder above it moves."""
    folder = path
    while folder := folder.rpartition("/")[0]:
        if folder in PLANNED:
            return PLANNED[folder] + path[len(folder):]
    return None
