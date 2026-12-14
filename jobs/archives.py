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
record can be checked with this file.

A long list of entries is a record of its own. An archive of more than `INLINE_ENTRIES` entries (a shaded bundle, a
jar with its dependencies) is recorded with `membersRecord` in place of `members`:

    {"sha256": ..., "entries": {"count": 582962, "sha256": E}, "membersRecord": {"sha256": E, "count": 582962, "bytes": N}}

The record is the list the entries digest is made of, `[[name, SHA-256 of the entry's bytes], ...]` by name, so its
address is the entries digest the row already carries: whoever has the list can check it against the row, wherever
it came from. It is kept gzipped as `E.json.gz` in a folder of such records (`keep_list`; the readiness store's
`entries/`), and `listed` reads a row's entries the same way whichever form it has. A list that is not on this
machine is `Unavailable`, which says so and from where it can be taken back: it is never read as an empty list.
XTable #906's bundled jar has 582,962 entries, which made its receipt 196 MB (VF-103, 2026-12-03).

Standard library only.
"""
from __future__ import annotations

import argparse
import functools
import gzip
import hashlib
import json
import mmap
import os
import secrets
import subprocess
import sys
import zipfile
from pathlib import Path

LEVELS = ("archive", "entries")
SUFFIXES = (".jar", ".war", ".ear", ".aar", ".zip")       # what a receipt records entries for
# An archive of more entries than this has its list kept as a record of its own, named by the entries digest
# (`membersRecord`). A module's own jar has hundreds (the most in a receipt before 2026-12-04 was 1,373, apart from
# two jars of Tika's tests with their dependencies, 7,630); a bundle has hundreds of thousands, 150 bytes each.
INLINE_ENTRIES = 2000


class Unavailable(ValueError):
    """A list of entries a record names by its digest, and that is in none of the folders asked."""


def is_archive(path: Path | str) -> bool:
    return str(path).lower().endswith(SUFFIXES)


_ARCHIVE_SCHEMA = "jvmcontract-archive-id/v1"


@functools.lru_cache(maxsize=12)
def _supports_archive_id(binary: Path, identity: tuple[int, ...]) -> bool:
    # As with jvm_inspect, probing a launcher by executing it can itself
    # record a proof attempt. Its file identity invalidates the cached probe.
    try:
        with binary.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
            return data.find(_ARCHIVE_SCHEMA.encode()) >= 0
    except (OSError, ValueError):
        return False


def _native(path: Path, listed: bool):
    """Read the same canonical record from the installed checker, if available.

    Bootstrapping and old checker trees still need the standard-library reader.
    Python also handles CP437 names and compression outside the JAR subset.
    """
    binary = Path(os.environ.get("JVMCONTRACT") or Path(__file__).resolve().parents[1] / "lib/target/release/jvmcontract")
    if not binary.is_file() or not os.access(binary, os.X_OK):
        return None
    try:
        binary = binary.resolve()
        stat = binary.stat()
        if not _supports_archive_id(binary, (stat.st_dev, stat.st_ino, stat.st_ctime_ns, stat.st_size)):
            return None
        proc = subprocess.run([binary, "archive-id", "--json", *(["--members"] if listed else []), "--", path],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
        if proc.returncode:
            return None
        record = json.loads(proc.stdout)
        if not isinstance(record, dict) or record.pop("schema", None) != _ARCHIVE_SCHEMA:
            return None
        if (record.get("bytes") != Path(path).stat().st_size or not isinstance(record.get("entries"), dict)
                or not isinstance(record.get("sha256"), str) or len(record["sha256"]) != 64):
            return None
        if listed and (not isinstance(record.get("members"), dict) or len(record["members"]) != record["entries"].get("count")):
            return None
        return record
    except (OSError, ValueError):
        return None


def members(path: Path) -> dict[str, str]:
    native = _native(path, True)
    return native["members"] if native else _python_members(path)


def _python_members(path: Path) -> dict[str, str]:
    """Every entry of an archive by its name, with the SHA-256 of its bytes (a folder's entry has none: the digest
    of nothing). Repeated directory and byte-identical shaded entries have one identity. Reject a repeated
    name with different contents because two class loaders can resolve it differently."""
    found: dict[str, str] = {}
    try:
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                with archive.open(info) as contents:
                    value = hashlib.file_digest(contents, "sha256").hexdigest()
                if found.setdefault(info.filename, value) != value:
                    raise ValueError(f"{Path(path).name} holds {info.filename} twice with different bytes")
    except (zipfile.BadZipFile, OSError, NotImplementedError, RuntimeError) as e:
        raise ValueError(f"{Path(path).name} cannot be read as an archive: {e}") from None
    return found


def list_bytes(listed: dict[str, str]) -> bytes:
    """A list of entries as the bytes its digest is made of: `[[name, digest], ...]` by name, with no space."""
    return json.dumps(sorted(listed.items()), separators=(",", ":")).encode()


def entries_of(listed: dict[str, str]) -> dict:
    """The entries digest of a list of entries: how many, and the SHA-256 of the list by name."""
    return {"count": len(listed), "sha256": hashlib.sha256(list_bytes(listed)).hexdigest()}


def list_path(folder: Path, digest: str) -> Path:
    return Path(folder) / f"{digest}.json.gz"


def _read_list(path: Path, digest: str) -> dict[str, str]:
    """The list a record file holds, held to its name: a file that is not the list its name says is refused."""
    try:
        data = gzip.decompress(path.read_bytes())
    except (OSError, EOFError, ValueError) as e:
        raise ValueError(f"{path} cannot be read as a list of entries: {e}") from None
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"{path} is not the list of entries its name says: its bytes give another digest")
    return {name: value for name, value in json.loads(data)}


def keep_list(folder: Path, listed: dict[str, str]) -> dict:
    """Keep a list of entries as a record in FOLDER, by its digest, and say what was kept: {"sha256", "count",
    "bytes"}. A record that is there already and is the list its name says is left as it is; anything else at that
    path is written again. The record is read back before this returns, so what is named is what is on disk."""
    data = list_bytes(listed)
    digest = hashlib.sha256(data).hexdigest()
    path = list_path(folder, digest)
    try:
        if path.is_file():
            _read_list(path, digest)
            return {"sha256": digest, "count": len(listed), "bytes": len(data)}
    except ValueError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}")
    tmp.write_bytes(gzip.compress(data, compresslevel=6, mtime=0))
    os.replace(tmp, path)
    _read_list(path, digest)
    return {"sha256": digest, "count": len(listed), "bytes": len(data)}


def read_list(folders, digest: str, count: int | None = None, of: str = "an archive") -> dict[str, str]:
    """The list of entries with this digest, from the first of FOLDERS that holds its record. Raises `Unavailable`
    when none does: a list that is not here is not an empty list."""
    for folder in folders or []:
        path = list_path(Path(folder), digest)
        if path.is_file():
            found = _read_list(path, digest)
            if count is not None and len(found) != count:
                raise ValueError(f"{path} lists {len(found)} entries, and the record that names it says {count}")
            return found
    where = ", ".join(str(f) for f in folders or []) or "no folder was asked"
    raise Unavailable(f"the list of {of}'s {f'{count:,} ' if count is not None else ''}entries ({digest[:12]}) is not on this machine "
                      f"({where}): the record names it by its digest and keeps it out of its own file. "
                      "`python3 jobs/readiness.py entries RECEIPT --from FILE` takes it back from any file that lists the archive "
                      "(the lists its resolution job wrote out beside the receipt, the receipt itself where it was written before "
                      "2026-12-04, or the inventory of a task that built the same revision: all are job outputs in the private "
                      "archive, `python3 llm-dlc/tools/artifacts.py list --job ID`)")


def listed(row: dict, folders=None) -> dict[str, str] | None:
    """Every entry a record names, by name with its digest: the ones it lists (`members`), or the list it names by
    digest (`membersRecord`), read from FOLDERS and held to that digest. None for a record that never listed its
    entries; `Unavailable` for a list that is named and not here."""
    if isinstance(row.get("members"), dict):
        return row["members"]
    named = row.get("membersRecord")
    if isinstance(named, dict) and named.get("sha256"):
        return read_list(folders, named["sha256"], named.get("count"), of=str(row.get("name") or "an archive"))
    return None


def by_reference(row: dict, folder: Path | None, most: int = INLINE_ENTRIES) -> tuple[dict, dict | None]:
    """An archive's record with a long list of entries named by its digest in place of the list: the record, and
    what was moved ({"sha256", "count", "bytes"}), or the record as it is and None when its list is short, or it has
    none. With a FOLDER the list is kept there first (`keep_list`); with None nothing is written, and the record
    is what it would be. The row keeps the entries digest it had, and the record names the list by the list's own
    digest: the two are the same wherever the row was right about its entries, and a row that was not shows it."""
    members = row.get("members")
    if not isinstance(members, dict) or len(members) <= most:
        return row, None
    data = list_bytes(members)
    moved = {"sha256": hashlib.sha256(data).hexdigest(), "count": len(members), "bytes": len(data)}
    said = row.get("entries") if isinstance(row.get("entries"), dict) else None
    if folder is not None:
        kept = keep_list(folder, members)
        assert kept == moved, (kept, moved)
    out = {}
    for key, value in row.items():
        if key == "members":
            if not said:
                out["entries"] = {"count": moved["count"], "sha256": moved["sha256"]}
            out["membersRecord"] = moved
        else:
            out[key] = value
    return out, moved


def entries(path: Path) -> dict | None:
    """An archive's entries digest, or None for a file that cannot be read as one (the record then has its bytes'
    digest alone, and it can be bound at that level only)."""
    try:
        native = _native(path, False)
        return native["entries"] if native else entries_of(_python_members(path))
    except ValueError:
        return None


def identity(path: Path, with_members: bool = False) -> dict:
    """An archive's record: its bytes' digest, its size and its entries digest; with `with_members`, every entry too."""
    native = _native(path, with_members)
    if native:
        return native
    return _python_identity(path, with_members)


def _python_identity(path: Path, with_members: bool = False) -> dict:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    record = {"sha256": h.hexdigest(), "bytes": Path(path).stat().st_size}
    try:
        listed = _python_members(path)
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
    import re
    stems = {n[:-4] for n in names if n.endswith(".jar")}
    def variant(stem):
        for other in stems:
            if stem.startswith(other + "-"):
                suffix = stem[len(other)+1:]
                if re.search(r"-\d",other) or re.fullmatch(r"(?:test[s]?|test-.+|sources|javadoc|all|shaded|fixtures|jar-with-dependencies)",suffix):
                    return True
        return False
    return [n for n in names if n.endswith(".jar") and not variant(n[:-4])]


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


def bind(first: dict[str, dict], second: dict[str, dict], records=None) -> dict:
    """Two inventories, archive by archive: the level each pair is bound at, and what is not bound and why.
    `records`: the folders a list named by its digest is read from (`listed`), to name the entries that differ."""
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
            else:
                lists, lacking = [], []
                for one in (a, b):
                    try:
                        lists.append(listed(one, records))
                    except ValueError as e:      # a list named by its digest that is not here, or is not that list
                        lists.append(None)
                        lacking.append(str(e))
                if lists[0] is not None and lists[1] is not None:
                    row["differences"] = differences(lists[0], lists[1])
                    row["why"] = "its entries differ: " + said(row["differences"])
                else:
                    row["why"] = (f"its entries differ ({entries_in(a)['count']} against {entries_in(b)['count']} entries, digests "
                                  f"{entries_in(a)['sha256'][:12]} and {entries_in(b)['sha256'][:12]})"
                                  + (f"; which ones cannot be named here: {lacking[0]}" if lacking else ""))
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
