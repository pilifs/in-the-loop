#!/usr/bin/env python3
"""A caller's runtime class path, taken from a readiness receipt and not written by hand.

A run that observes a caller on a JVM needs the class path of the module it calls into: the module's own jar, the
jars of the sibling modules it needs at the same revision, and every dependency of its runtime scope, in the
build's order. Two runs wrote that list by hand and got it wrong. All six of Tika #3543's caller observations threw
`NoClassDefFoundError` because the list left out a dependency of the MIME registry reader whose exact jar was in the
sealed bundle; Caffeine #2010's setup kept the changed JCache jar without its sibling core jar, and the run asked
setup again mid-run to tell two runtime configurations apart (2026-12-02 and 2026-12-03).

A task of the template that is asked for it (`"runtime": true` in a case's template options) records each kept
module's resolved runtime scope in its inventory, keeps the sibling modules' jars beside the module's own, and the
receipt of its resolution repeats that scope (`offline.outputs[].runtime`). This file makes the class path from it:

    python3 jobs/classpath.py write RECEIPT --module MODULE [--module MODULE ...] [--side fix --side parent]
                              [--without WHAT --why TEXT] [--replace WHAT=BUNDLE-PATH --why TEXT] [--extra BUNDLE-PATH --why TEXT]
                              [--out FILE]
    python3 jobs/classpath.py lay DOCUMENT --jars DIR --m2 DIR [--view DIR] --to DIR [--json]

`write` gives the document (`itl-caller-classpath/v1`): for each side the entries in order, each with where it is
from (the module's own jar, a sibling module's, a module of a repository by its coordinates and its place in the
bundle, a file), its digest, and the two things a caller's runtime file is made of: `classpath` (the names, a side)
and `sha256` (each name's digest). RECEIPT is a receipt's file or its key.

A build's runtime scope leaves out what it expects its host to bring: a sibling a module depends on as `provided`
(Maven) or `compileOnly` (Gradle) is no entry of it. A caller that is that host names the sibling as a module of its
own (`--module` again): each module's own jar and scope follow the ones before, from the same receipt, and nothing
is listed by hand. Tika's parser modules take tika-core that way.

Anything that is not the receipt's scope is an exception, declared and recorded with its reason, never slipped in:
`--without` leaves an entry out (a sibling by its project, a module by GROUP:ARTIFACT), `--replace` puts a file of
the bundle in an entry's place (a released jar where the scope has the sibling's), `--extra` adds a file of the
bundle at the end. Each takes the `--why` that follows it. A file outside the bundle cannot be named at all.

`lay` copies each entry to DIR under its name, from the jars a job built (`--jars`, with a folder a side) and the
view's Maven-layout folder (`--m2`, `$ITL_READINESS_M2`; `--view` for a file the bundle pins elsewhere), and holds
each to the document: a dependency by its bytes, a jar the job built again by its bytes or, where two builds of one
revision differ in times and order alone, by its entries (jobs/archives.py). It prints the class path of each side.

Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(CHECKOUT / "jobs")]    # the runner's modules too, when this file is started by its own path
import archives  # noqa: E402

SCHEMA = "itl-caller-classpath/v1"
SIDES = ("fix", "parent")
ROOT = Path(os.environ.get("VERIFY_REPO") or CHECKOUT)


class Problem(Exception):
    pass


def expanded(receipt: dict) -> dict:
    """Resolve the checkout's compact reference in this machine's storage."""
    if not receipt.get("metadata"):
        return receipt
    import replay_storage
    import storage
    try:
        full = replay_storage.full_readiness(receipt, storage.configured(), storage.ORDINARY)
    except (OSError, ValueError, KeyError, replay_storage.artifacts.ManifestError,
            replay_storage.artifacts.Unavailable, replay_storage.artifacts.StoreError) as exc:
        raise Problem(f"cannot verify readiness metadata for {receipt.get('key', '')[:12]}: {exc}") from None
    if (any(full.get(k) != receipt.get(k) for k in ("key", "state", "level"))
            or full.get("bundle", {}).get("digest") != receipt.get("bundle", {}).get("digest")):
        raise Problem("the readiness summary differs from its verified metadata")
    return full


def receipt_at(named: str, *, expand=True) -> dict:
    """A receipt by its file, or by its key (or the start of it) among the receipts this checkout holds and then the
    machine's store."""
    path = Path(named)
    if not path.is_file():
        folders = [ROOT / "verification/readiness/receipts", Path(os.environ.get("ITL_READINESS_STORE") or Path.home() / ".cache/in-the-loop/readiness") / "receipts"]
        found = [p for folder in folders if folder.is_dir() for p in sorted(folder.glob(f"{named}*.json"))]
        if not found:
            raise Problem(f"no receipt {named} is on file here or in the machine's store")
        if len({p.name for p in found}) > 1:
            raise Problem(f"{named} is the start of more than one receipt's key: {', '.join(sorted({p.stem[:16] for p in found}))}")
        path = found[0]
    try:
        receipt = json.loads(path.read_text())
    except ValueError as e:
        raise Problem(f"{path} is not a receipt: {e}") from None
    if receipt.get("state") != "ready":
        raise Problem(f"the receipt {str(receipt.get('key'))[:12]} is not ready ({receipt.get('state')}, {receipt.get('outcome')}): a withheld task resolved no scope to take a class path from")
    return expanded(receipt) if expand else receipt


def scope_of(receipt: dict, side: str, module: str, scope_name="runtime") -> tuple[dict, dict]:
    """A module's resolved runtime scope at one side, and that side's archives by name, as the receipt records them."""
    row = next((o for o in (receipt.get("offline") or {}).get("outputs") or [] if str(o.get("path", "")).endswith(f"artifacts-{side}.json")), None)
    if row is None:
        raise Problem(f"the receipt {receipt['key'][:12]} records no inventory of the {side} (artifacts-{side}.json)")
    scopes = row.get("runtime") if scope_name == "runtime" else (row.get("scopes") or {}).get(scope_name)
    if scope_name != "runtime" and not scopes:
        # Older collectors preserve extensions nested in a module's runtime record.
        scopes = {name:runtime["scopes"][scope_name] for name,runtime in (row.get("runtime") or {}).items()
                  if scope_name in runtime.get("scopes", {})}
    if scope_name != "runtime" and (not scopes or module not in scopes):
        raise Problem(f"no {scope_name} classpath of {module} at {side}")
    if not isinstance(scopes, dict):
        raise Problem(f"the receipt {receipt['key'][:12]} records no runtime scope at the {side}: its task was not asked to keep one. Say \"runtime\": true "
                      "in the case's template options and ask for the task again (`setup.py expand`, `tasks`), or write the class path as before, by hand")
    if module not in scopes:
        raise Problem(f"the receipt {receipt['key'][:12]} records no runtime scope of {module} at the {side}: it has " + (", ".join(sorted(scopes)) or "none"))
    return scopes[module], {a["name"]: a for a in row.get("archives") or []}


def matches(row: dict, what: str) -> bool:
    """Whether an exception names this entry: a sibling by its project (`:caffeine`) or its jar, a module by
    GROUP:ARTIFACT or its full coordinates, anything by its file's name."""
    return what in (row.get("project"), row.get("jar"), row.get("file"), row.get("coordinates"), ":".join(str(row.get("coordinates") or "").split(":")[:2]))


def written(receipt: dict, module, sides=SIDES, without=(), replace=(), extra=(), scope_name="runtime", classifiers=()) -> dict:
    """The class path document of one module from one receipt, or of several in the order given: each module's own
    jar and resolved scope after the ones before it, an entry already there not repeated. `without`: [(what, why)];
    `replace`: [(what, bundle path, why)]; `extra`: [(bundle path, why)].

    Several modules are how a caller gets what a build's runtime scope leaves to its host: a module that depends on
    a sibling as `provided` (Maven) or `compileOnly` (Gradle) has no entry for it, and the caller names the sibling
    as a module of its own, whose scope the same receipt holds."""
    modules = [module] if isinstance(module, str) else list(module)
    if not modules:
        raise Problem("a class path is of at least one module")
    bundle = {f["path"]: f for f in (receipt.get("bundle") or {}).get("files") or []}
    by_digest = {f["sha256"]: f["path"] for f in bundle.values() if f["path"].startswith("m2/")}

    def of_bundle(path: str, why: str, how: str) -> dict:
        if not str(why or "").strip():
            raise Problem(f"an exception says why: {how} {path}")
        if path not in bundle:
            raise Problem(f"{path} is not a file of the bundle the receipt {receipt['key'][:12]} names: an exception to the receipt's scope is a file "
                          "the resolution fetched and verified, by its path there (m2/GROUP/ARTIFACT/VERSION/FILE, downloads/...)")
        return {"kind": "exception", "file": f"dependencies/{Path(path).name}", "sha256": bundle[path]["sha256"], "bundle": path, "why": why.strip()}

    out, exceptions = {}, []
    for side in sides:
        rows, used, entries = [], set(), []
        for module in modules:
            scope, kept = scope_of(receipt, side, module, scope_name)
            requested = []
            for classifier in classifiers:
                jars = (scope.get("attached") or {}).get(classifier)
                if not jars:
                    raise Problem(f"no attached {classifier} classifier for {module} at {side}")
                requested.extend(jars)
            # (A receipt of before 2026-12-03's fix may list, as a module's own, a jar it packs beside itself: Tika's
            # tika-core had its test jar with dependencies there.)
            for name in [*archives.main_jars(scope.get("own") or []), *requested]:
                if name not in kept:
                    raise Problem(f"the receipt's inventory of the {side} does not hold {module}'s own jar {name}")
                rows.append({"kind": "own", "file": f"{side}/{name}", "sha256": kept[name]["sha256"], **({"module": module} if len(modules) > 1 else {}),
                             **({"entries": kept[name]["entries"]} if kept[name].get("entries") else {})})
            entries += scope.get("entries") or []
        own = {row["file"] for row in rows}
        module = modules[0] if len(modules) == 1 else ", ".join(modules)
        for entry in entries:
            if entry.get("kind") == "project" and f"{side}/{entry.get('jar')}" in own:
                continue        # a sibling that is one of the modules asked for: its own jar is there already
            if entry.get("unpacked"):
                raise Problem(f"{module}'s runtime scope at the {side} has an entry that was no file when the build read it ({entry.get('path')}): "
                              "a class path cannot be made of it")
            gone = next((w for w in without if matches(entry, w[0])), None)
            swap = next((r for r in replace if matches(entry, r[0])), None)
            if gone:
                if not str(gone[1] or "").strip():
                    raise Problem(f"an exception says why: without {gone[0]}")
                used.add(("without", gone[0]))
                continue
            if swap:
                used.add(("replace", swap[0]))
                rows.append({**of_bundle(swap[1], swap[2], f"replace {swap[0]} by"), "inPlaceOf": entry.get("project") or entry.get("coordinates") or entry.get("file")})
                continue
            if entry["kind"] == "project":
                held = kept.get(entry["jar"])
                if held is None:
                    raise Problem(f"the receipt's inventory of the {side} does not hold the sibling jar {entry['jar']} of {entry.get('project')}")
                rows.append({"kind": "sibling", "project": entry["project"], "file": f"{side}/{entry['jar']}", "sha256": held["sha256"],
                             **({"entries": held["entries"]} if held.get("entries") else {})})
            else:
                rows.append({"kind": entry["kind"], **({"coordinates": entry["coordinates"]} if entry.get("coordinates") else {}),
                             "file": f"dependencies/{entry['file']}", "sha256": entry["sha256"],
                             # Where the bundle holds those bytes; a file the task's base already had is in no bundle, and is found in the view by its digest.
                             **({"bundle": by_digest[entry["sha256"]]} if entry["sha256"] in by_digest else {"bundle": None})})
        for path, why in extra:
            rows.append(of_bundle(path, why, "extra"))
        unused = [f"--without {w[0]}" for w in without if ("without", w[0]) not in used] + [f"--replace {r[0]}" for r in replace if ("replace", r[0]) not in used]
        if unused:
            raise Problem(f"{module}'s runtime scope at the {side} has no entry these name: {', '.join(unused)}")
        seen, once = {}, []
        for row in rows:
            if row["file"].startswith("dependencies/"):
                if (row["file"],row["sha256"]) not in seen:
                    once.append(row)
                    seen[row["file"],row["sha256"]] = True
                continue
            if row["file"] not in seen:
                once.append(row)
            if seen.setdefault(row["file"], row["sha256"]) != row["sha256"]:
                raise Problem(f"two entries of {module}'s class path at the {side} are named {row['file']} and are not the same bytes")
        out[side] = once
    exceptions += [{"how": "without", "what": w[0], "why": w[1].strip()} for w in without]
    exceptions += [{"how": "replace", "what": r[0], "by": r[1], "sha256": bundle[r[1]]["sha256"], "why": r[2].strip()} for r in replace]
    exceptions += [{"how": "extra", "what": e[0], "sha256": bundle[e[0]]["sha256"], "why": e[1].strip()} for e in extra]
    by_path = {}
    for rows in out.values():
        for row in rows:
            by_path.setdefault(row["file"],set()).add(row["sha256"])
    for rows in out.values():
        for row in rows:
            if row["file"].startswith("dependencies/") and len(by_path[row["file"]]) > 1:
                row["file"] = f"dependencies/{row['sha256']}/{Path(row['file']).name}"
    names = {side: list(dict.fromkeys(row["file"] for row in rows)) for side, rows in out.items()}
    digests: dict = {}
    for side, rows in out.items():
        for row in rows:
            if digests.setdefault(row["file"], row["sha256"]) != row["sha256"]:
                raise Problem(f"{row['file']} is not the same bytes at both sides: a name of a class path has one digest")
    return {"schema": SCHEMA, "receipt": receipt["key"], "bundle": (receipt.get("bundle") or {}).get("digest"), "module": modules[0],
            **({"modules": modules} if len(modules) > 1 else {}),
            **({"scope": scope_name} if scope_name != "runtime" else {}),
            **({"classifiers": list(classifiers)} if classifiers else {}),
            "from": (f"the receipt's resolved {scope_name} scope" if len(modules) == 1 else f"the receipt's resolved {scope_name} scopes of {len(modules)} modules, in the order given")
                    + ("" if not exceptions else f", with {len(exceptions)} declared exception(s)"),
            "exceptions": exceptions, "sides": out, "classpath": names, "sha256": digests}


def retained_file(side: Path, filename: str, expected: str) -> Path | None:
    """Find a generated dependency by its recorded bytes, including older name-based staging."""
    folder = side / "runtime"
    for name in (expected, filename):
        path = folder / Path(name).name
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected:
            return path
    return None


def dependency(row: dict, side: Path, m2: Path, view: Path | None = None, held=()) -> Path | None:
    """Locate the receipt's exact bytes even when the build renamed a timestamped snapshot."""
    name = Path(row["file"]).name
    expected = row["sha256"]
    if local := retained_file(side, name, expected):
        return local

    def candidates():
        # Some modules also pack this file beside their own archive.
        if row.get("kind") == "file":
            yield side / name
        bundle = row.get("bundle")
        if bundle and view is not None:
            yield view / bundle
        if bundle and bundle.startswith("m2/"):
            yield m2 / bundle[3:]
        if row.get("coordinates") and len(row["coordinates"].split(":")) == 3:
            group, artifact, version = row["coordinates"].split(":")
            yield m2 / group.replace(".", "/") / artifact / version / name
        # Older receipts can name only the file. A rebuilt input can live beside the view.
        for tree in (m2, *held):
            yield from sorted(Path(tree).expanduser().rglob(name))

    return next((p for p in candidates() if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == expected), None)


def laid(document: dict, jars: Path, m2: Path, to: Path, view: Path | None = None, held: list[Path] | tuple[Path, ...] = ()) -> dict:
    """Each entry copied to `to` under its name and held to the document. Returns what each was bound by, and the
    class path of each side."""
    bound, paths = {}, {}
    for side, rows in document["sides"].items():
        bound[side], paths[side] = [], []
        for row in rows:
            target = to / row["file"]
            if row["kind"] in ("own", "sibling"):
                source = jars / row["file"]
                if not source.is_file():
                    raise Problem(f"the job built no {row['file']} under {jars}: the class path's own jars are the ones its steps build again")
                level = archives.bound({"sha256": row["sha256"], **({"entries": row["entries"]} if row.get("entries") else {})}, archives.identity(source))
                if level is None:
                    raise Problem(f"{row['file']} is not the build the receipt proved: neither its bytes nor its entries are the recorded ones")
            else:
                level = "archive"
                source = dependency(row, jars / side, m2, view, held)
                if source is None:
                    raise Problem(f"the view holds no {Path(row['file']).name} with the digest the receipt records ({row['sha256'][:12]})")
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() != hashlib.sha256(source.read_bytes()).hexdigest():
                raise Problem(f"two entries are laid at {row['file']} with other bytes")
            shutil.copyfile(source, target)
            bound[side].append({"file": row["file"], "sha256": hashlib.sha256(target.read_bytes()).hexdigest(), "boundBy": level})
            if str(target) not in paths[side]:
                paths[side].append(str(target))
    return {"schema": SCHEMA, "receipt": document["receipt"], "module": document["module"], "exceptions": document.get("exceptions") or [],
            "bound": bound, "classPath": {side: os.pathsep.join(entries) for side, entries in paths.items()}}


class _Why(argparse.Action):
    """`--why` belongs to the exception before it."""
    def __call__(self, parser, namespace, values, option_string=None):
        asked = getattr(namespace, "exceptions", None) or []
        if not asked or asked[-1][2] is not None:
            parser.error("--why says why the exception before it is made: --without, --replace or --extra first")
        asked[-1][2] = values
        namespace.exceptions = asked


class _Exception(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        namespace.exceptions = [*(getattr(namespace, "exceptions", None) or []), [option_string.lstrip("-"), values, None]]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    w = sub.add_parser("write")
    w.add_argument("receipt")
    w.add_argument("--module", required=True, action="append", help="repeatable: each module's own jar and scope, in the order given")
    w.add_argument("--side", action="append", choices=SIDES)
    w.add_argument("--scope", default="runtime", help="Maven scope or Gradle configuration captured by the receipt")
    w.add_argument("--classifier", action="append", default=[], help="include this attached classifier (repeatable)")
    for flag in ("--without", "--replace", "--extra"):
        w.add_argument(flag, action=_Exception)
    w.add_argument("--why", action=_Why)
    w.add_argument("--out")
    lay = sub.add_parser("lay")
    lay.add_argument("document")
    lay.add_argument("--jars", required=True)
    lay.add_argument("--m2", required=True)
    lay.add_argument("--view")
    lay.add_argument("--held", action="append", default=[], help="repeatable: Maven-layout tree of rebuilt inputs held at the door")
    lay.add_argument("--to", required=True)
    lay.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "write":
            asked = getattr(args, "exceptions", None) or []
            if any(a[2] is None for a in asked):
                raise Problem("every exception says why (`--why TEXT` after it): " + ", ".join(f"--{a[0]} {a[1]}" for a in asked if a[2] is None))
            swaps = []
            for how, what, why in asked:
                if how == "replace":
                    if "=" not in what:
                        raise Problem(f"--replace takes WHAT=BUNDLE-PATH, not {what}")
                    swaps.append((*what.split("=", 1), why))
            document = written(receipt_at(args.receipt), args.module, tuple(args.side or SIDES),
                               without=[(what, why) for how, what, why in asked if how == "without"], replace=swaps,
                               extra=[(what, why) for how, what, why in asked if how == "extra"],
                               scope_name=args.scope, classifiers=args.classifier)
            text = json.dumps(document, indent=1, sort_keys=True) + "\n"
            if args.out:
                Path(args.out).parent.mkdir(parents=True, exist_ok=True)
                Path(args.out).write_text(text)
                print(f"{args.out}: {', '.join(document.get('modules') or [document['module']])} from receipt {document['receipt'][:12]}: " + ", ".join(f"{len(rows)} entries at the {side}" for side, rows in document["sides"].items())
                      + (f"; {len(document['exceptions'])} declared exception(s)" if document["exceptions"] else "; no exception"))
            else:
                sys.stdout.write(text)
            return 0
        document = json.loads(Path(args.document).read_text())
        if document.get("schema") != SCHEMA:
            raise Problem(f"{args.document} is not a class path document ({SCHEMA})")
        said = laid(document, Path(args.jars), Path(args.m2), Path(args.to), Path(args.view) if args.view else None,
                    [Path(p) for p in args.held])
        if args.json:
            print(json.dumps(said, indent=1, sort_keys=True))
        else:
            for side, path in said["classPath"].items():
                print(f"{side}: {path}")
        return 0
    except Problem as e:
        print(f"classpath: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
