"""Where a commit keeps the source of the checker, jvmcontract. The job runner that builds it and the review that grades its
evidence ask here, each at the job's own commit, so an old job and a new one both find theirs.

The two places are those of `lib` in factory/base/layout.py. They are written out because this file is part of what
project_first_evidence.py pins (IMPLEMENTATION), and a pinned reader must not follow a table that changes later.
"""
from __future__ import annotations

import tomllib

NAME = "jvmcontract"
PLACES = ("lib", "projects/java-proof-workflow/jvmcontract")


class Unclear(ValueError):
    """Two places of one commit hold a checker. Neither is a guess to make."""


def find(git, commit: str) -> tuple[str, str] | None:
    """The checker's folder at COMMIT and that folder's Git tree, or None where the commit has none or isn't known.

    GIT runs a Git command and answers its finished process, with text output. A folder counts by its Cargo.toml: what stays
    behind at an old place after a move (a note, a link, a manifest that only points on) is no checker.
    """
    listed = git("ls-tree", "-t", "-z", "--full-tree", commit, "--", *(path for place in PLACES for path in (place, f"{place}/Cargo.toml")))
    if listed.returncode:
        return None
    found = {path: (kind, oid) for row in listed.stdout.split("\0") if row
             for (_, kind, oid), path in [(row.partition("\t")[0].split(), row.partition("\t")[2])]}
    held = [place for place in PLACES if found.get(f"{place}/Cargo.toml", ("",))[0] == "blob"]
    if len(held) > 1:
        held = [place for place in held if _is_checker(git("cat-file", "blob", found[f"{place}/Cargo.toml"][1]))]
    if len(held) > 1:
        raise Unclear(f"{' and '.join(held)} both hold the source of {NAME} at {commit[:12]}")
    return (held[0], found[held[0]][1]) if held else None


def _is_checker(manifest) -> bool:
    """An unreadable manifest counts, so that it ends in a refusal and not in the other place's favour."""
    try:
        return manifest.returncode != 0 or tomllib.loads(manifest.stdout).get("package", {}).get("name") == NAME
    except (tomllib.TOMLDecodeError, AttributeError):
        return True
