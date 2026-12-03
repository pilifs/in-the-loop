#!/usr/bin/env python3
"""An archive's identity at two levels: its bytes, and its entries.

Two builds of one revision need not give the same bytes. A JAR holds each entry's time, and the order a tool happened
to write them in; a build that is not byte-reproducible gives another SHA-256 for the same classes and resources.
A check that binds a claim to "the archive that was built" by its whole-file digest alone then reads the second build
as a different one. Two builds of Kafka #24440 differed so in 9 archives a side, while every member of each was the
same (407 and 408 of `kafka-group-coordinator`'s), and the run copied the first build's files about to get round the
check (VF-097 item 14, 2026-12-02).

So an archive is recorded with both:

    {"sha256": the file's, "bytes": its size,
     "entries": {"count": how many, "sha256": the digest of the list of [name, SHA-256 of the entry's bytes], by name}}

and two records are **bound** at the level `archive` when the files' digests are equal, else at the level `entries`
when the lists are: the same names with the same contents, whatever their times and order. Anything else is not bound,
and `differences` names the entries that were added, removed or changed. A changed class or resource is another
entries digest, so it still fails.

    python3 jobs/archives.py identity FILE...          each file's record, as JSON
    python3 jobs/archives.py compare A B               the level two files are bound at (exit 1: none, with what differs)
    python3 jobs/archives.py bind FIRST SECOND [--first-files DIR] [--second-files DIR] [--json]
                                                       two inventories, archive by archive (exit 1: one is not bound)

An inventory is a JSON document with rows under `jars`, `files` or `classpath`, each with a `name` (or `path`, or
`file`), a `sha256` and, where its writer recorded them, `entries` or `members` (every entry's digest by name). A row
that has neither is read from its file where `--first-files`/`--second-files` say the folder it is in, and is
otherwise bound by its archive digest or not at all: nothing is assumed about entries nobody recorded.

The entries digest is the one `runtime-binding.json` of Kafka #24440 recorded by hand (`memberListSha256`), so that
record can be checked with this file. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

LEVELS = ("archive", "entries")
SUFFIXES = (".jar", ".war", ".ear", ".aar", ".zip")       # what a receipt records entries for


def is_archive(path: Path | str) -> bool:
    return str(path).lower().endswith(SUFFIXES)


def members(path: Path) -> dict[str, str]:
    """Every entry of an archive by its name, with the SHA-256 of its bytes (a folder's entry has none: the digest
    of nothing). Raises ValueError for a file that is no archive, or that holds one name twice: which of the two a
    class loader takes is then not something a list of names can say."""
    found: dict[str, str] = {}
    try:
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                if info.filename in found:
                    raise ValueError(f"{Path(path).name} holds {info.filename} twice")
                with archive.open(info) as contents:
                    found[info.filename] = hashlib.file_digest(contents, "sha256").hexdigest()
    except (zipfile.BadZipFile, OSError, NotImplementedError, RuntimeError) as e:
        raise ValueError(f"{Path(path).name} cannot be read as an archive: {e}") from None
    return found


def entries_of(listed: dict[str, str]) -> dict:
    """The entries digest of a list of entries: how many, and the SHA-256 of the list by name."""
    rows = sorted(listed.items())
    return {"count": len(rows), "sha256": hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()}


def entries(path: Path) -> dict | None:
    """An archive's entries digest, or None for a file that cannot be read as one (the record then has its bytes'
    digest alone, and it can be bound at that level only)."""
    try:
        return entries_of(members(path))
    except ValueError:
        return None


def identity(path: Path, with_members: bool = False) -> dict:
    """An archive's record: its bytes' digest, its size and its entries digest; with `with_members`, every entry too."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    record = {"sha256": h.hexdigest(), "bytes": Path(path).stat().st_size}
    try:
        listed = members(path)
    except ValueError as e:
        return {**record, "entries": None, "unreadable": str(e)}
    return {**record, "entries": entries_of(listed), **({"members": listed} if with_members else {})}


def entries_in(row: dict) -> dict | None:
    """The entries digest a record carries: said (`entries`), or made from the entries it lists (`members`)."""
    if isinstance(row.get("entries"), dict) and row["entries"].get("sha256"):
        return row["entries"]
    if isinstance(row.get("members"), dict):
        return entries_of(row["members"])
    return None


def bound(first: dict, second: dict) -> str | None:
    """The level two archive records are bound at: `archive` (the same bytes), `entries` (the same names with the
    same contents), or None. Records that lack entries are bound by their bytes or not at all."""
    if first.get("sha256") and first.get("sha256") == second.get("sha256"):
        return "archive"
    a, b = entries_in(first), entries_in(second)
    if a and b and a.get("sha256") == b.get("sha256") and a.get("count") == b.get("count"):
        return "entries"
    return None


def main_jars(names) -> list[str]:
    """Of the jars one module's build made, the ones that are its own artifact and no variant of it with a
    classifier: `NAME.jar` beside `NAME-test-resources.jar` or `NAME-test-jar-with-dependencies.jar` is the module,
    and the others are what it packs beside itself. A caller's class path starts with the module, and a jar of its
    tests with their dependencies in front of it would answer for every class of it."""
    stems = {n[:-4] for n in names if n.endswith(".jar")}
    return [n for n in names if n.endswith(".jar") and not any(n[:-4].startswith(other + "-") for other in stems if other != n[:-4])]


def differences(first: dict[str, str], second: dict[str, str]) -> dict:
    """What differs between two lists of entries: the names only one has, and the ones whose contents differ."""
    return {"added": sorted(set(second) - set(first)), "removed": sorted(set(first) - set(second)),
            "changed": sorted(name for name in set(first) & set(second) if first[name] != second[name])}


def said(delta: dict, most: int = 6) -> str:
    parts = [f"{len(delta[kind])} {kind} ({', '.join(delta[kind][:most])}{', ...' if len(delta[kind]) > most else ''})"
             for kind in ("changed", "added", "removed") if delta[kind]]
    return "; ".join(parts) or "no entry differs"


def compare(first: Path, second: Path) -> dict:
    """Two files: the level they are bound at, and what differs when it is none."""
    a, b = identity(first, True), identity(second, True)
    level = bound(a, b)
    out = {"level": level, "first": {k: a[k] for k in ("sha256", "bytes", "entries")}, "second": {k: b[k] for k in ("sha256", "bytes", "entries")}}
    if level is None:
        out["differences"] = differences(a["members"], b["members"]) if "members" in a and "members" in b else None
    return out


def rows_of(document: dict) -> dict[str, dict]:
    """An inventory's archive rows by file name. Its rows are under `jars`, `files` or `classpath`; one that names
    its side's rows under `sides` is read side by side by the caller."""
    rows = {}
    for key in ("jars", "files", "classpath"):
        for row in document.get(key) or []:
            if not isinstance(row, dict) or not row.get("sha256"):
                continue
            name = Path(str(row.get("name") or row.get("path") or row.get("file") or "")).name
            if not name:
                continue
            if name in rows:
                raise ValueError(f"the inventory names {name} twice: its rows cannot be told apart by name")
            rows[name] = row
    return rows


def completed(rows: dict[str, dict], folder: Path | None) -> dict[str, dict]:
    """The rows, each with its entries digest read from its file where the row has none and the file is there (and
    is the file the row names by its digest: one that is not says so, and is bound at no level)."""
    if folder is None:
        return rows
    out = {}
    for name, row in rows.items():
        path = folder / name
        if entries_in(row) is None and path.is_file():
            read = identity(path, True)
            if read["sha256"] != row["sha256"]:
                out[name] = {**row, "problem": f"{path} is not the file the inventory names ({read['sha256'][:12]}, not {row['sha256'][:12]})"}
                continue
            row = {**row, **{k: read[k] for k in ("entries", "members") if read.get(k)}}
        out[name] = row
    return out


def bind(first: dict[str, dict], second: dict[str, dict]) -> dict:
    """Two inventories, archive by archive: the level each pair is bound at, and what is not bound and why."""
    rows, unbound = [], []
    for name in sorted(set(first) | set(second)):
        a, b = first.get(name), second.get(name)
        if a is None or b is None:
            unbound.append({"name": name, "why": f"only the {'second' if a is None else 'first'} inventory has it"})
            continue
        problem = a.get("problem") or b.get("problem")
        level = None if problem else bound(a, b)
        row = {"name": name, "level": level, "first": a["sha256"], "second": b["sha256"]}
        if level is None:
            if problem:
                row["why"] = problem
            elif entries_in(a) is None or entries_in(b) is None:
                row["why"] = "the archives' bytes differ, and an inventory records no entries for it: nothing says its contents are the same"
            elif isinstance(a.get("members"), dict) and isinstance(b.get("members"), dict):
                row["differences"] = differences(a["members"], b["members"])
                row["why"] = "its entries differ: " + said(row["differences"])
            else:
                row["why"] = (f"its entries differ ({entries_in(a)['count']} against {entries_in(b)['count']} entries, digests "
                              f"{entries_in(a)['sha256'][:12]} and {entries_in(b)['sha256'][:12]})")
            unbound.append(row)
        rows.append(row)
    levels = {level: sum(1 for r in rows if r["level"] == level) for level in LEVELS}
    return {"schema": "itl-archive-binding/v1", "bound": not unbound, "archives": len(rows), "levels": levels, "rows": rows, "unbound": unbound}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="archives.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("identity", help="each file's record: its digest, its size and its entries digest")
    p.add_argument("files", nargs="+")
    p.add_argument("--members", action="store_true", help="every entry's digest too")
    p = sub.add_parser("compare", help="the level two files are bound at")
    p.add_argument("first")
    p.add_argument("second")
    p = sub.add_parser("bind", help="two inventories, archive by archive")
    p.add_argument("first")
    p.add_argument("second")
    p.add_argument("--first-files", help="the folder the first inventory's archives are in")
    p.add_argument("--second-files", help="the folder the second inventory's archives are in")
    p.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "identity":
        print(json.dumps({name: identity(Path(name), args.members) for name in args.files}, indent=1))
        return 0
    if args.command == "compare":
        result = compare(Path(args.first), Path(args.second))
        print(json.dumps(result, indent=1))
        return 0 if result["level"] else 1
    try:
        first = completed(rows_of(json.loads(Path(args.first).read_text())), Path(args.first_files) if args.first_files else None)
        second = completed(rows_of(json.loads(Path(args.second).read_text())), Path(args.second_files) if args.second_files else None)
    except (OSError, ValueError) as e:
        print(f"archives.py: {e}", file=sys.stderr)
        return 2
    result = bind(first, second)
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        for row in result["rows"]:
            print(f"{row['name']}: " + (f"bound at the level of the {row['level']}" if row["level"] else f"NOT BOUND: {row['why']}"))
        for row in result["unbound"]:
            if "level" not in row:
                print(f"{row['name']}: NOT BOUND: {row['why']}")
        print(f"{result['archives']} archive(s): {result['levels']['archive']} by their bytes, {result['levels']['entries']} by their entries, "
              f"{len(result['unbound'])} not bound")
    return 0 if result["bound"] else 1


if __name__ == "__main__":
    sys.exit(main())
