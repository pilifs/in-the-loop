#!/usr/bin/env python3
"""What the worker of a delegated case may see, how that is enforced, and how what it saw is reported.

A round's declaration (rounds.py) names a view for each member: `ordinary` (the line as it stands, which is what
every submission saw until 2026-12-05), `blind` (of this repository's work on the upstream project, only what stood
at the view's `snapshot`), `assisted-assets` (the same, and exactly the files the view lists as `assets`, each with
its digest) or `fork`. A transfer experiment is only as good as that boundary: until now both arms of a comparison
ran from the same line, which held every earlier review, hint and component and the campaign's own brief.

There are several routes to what a worker should not see, and they are not all closed the same way. Each is named
here with what is done about it, and a round's receipt says for every member which exposures were found:

  ENFORCED, before generation
    hint discovery     the comparison record names exactly the view's hint assets, or none (`inputs`, which
                       brief_queue.submit_project takes): nothing is discovered under verification/projects/
    earlier report     no `previousReport` is put before a worker whose view does not list it
    earlier-work lookup, and the working tree
                       the worker's checkout holds only the view (`hidden`, `materialize`): its jj workspace is made
                       sparse, so the upstream project's other cases, what the project's cases share, the evaluator's
                       round records and brief, and its siblings' phase files are not on its disk. The lookup of
                       earlier work (earlier_work.py) and every search the worker runs read that checkout
    previous session   every phase of a case starts a session of its own (proof_line.py): none is continued from
                       another case or from the evaluator
    evaluator's notes  what the evaluator must not publish before a round is sealed is kept off every commit
                       (`seal`): the line holds its digest, this machine's state folder the text, and the text is
                       put on the line when the round it names is sealed (`publish_sealed`)
  DETECTED, after the fact, from the logs of the member's own sessions (`exposures`)
    history, other checkouts, the web, other sessions' logs
                       a sparse checkout does not close the repository's history (`jj file show`, `git show`), the
                       other checkouts on this machine, a fetch of this repository's pages, or another session's
                       log. A hidden path or another session's id named in a command, a read or a fetch, and any
                       line of a hidden document that appears in the member's log by whatever route, is reported
                       as an exposure. A log that cannot be read is reported too: unknown is not clean
  NOT BUILT
    a sandbox around a worker's session (a file-system and network boundary the worker cannot leave), and a member
    started as a fork of a named session: such a member takes its view's `fallback` (ARCHITECTURE.md).

A member with an exposure stays in its round's denominator, and a position with an exposed arm is not counted as a
pair (rounds.pairs).

    python3 llm-dlc/tools/worker_view.py seal PARENT NAME FILE --until ROUND   keep FILE off the line until ROUND seals
    python3 llm-dlc/tools/worker_view.py show PARENT NAME                      the evaluator reads its own note back
    python3 llm-dlc/tools/worker_view.py list PARENT                           the notes on record, published or not

Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LOOPS = "llm-dlc/loops"
ROUNDS = LOOPS + "/rounds"
SEALED = "round-sealed/v1"
CASE = re.compile(r"(verification/projects/[^/]+/[^/]+)/([0-9]+)/([^/]+?)(?:/assessments/([^/]+))?")
NAME = re.compile(r"[a-z0-9][a-z0-9.-]{0,63}")
LINE_MIN = 60          # a line of a hidden document this long, found in a worker's log, is taken as that document's
PER_DOCUMENT, DOCUMENTS, DOCUMENT_BYTES = 400, 600, 512 * 1024
INPUT_KEYS = ("input", "arguments", "command", "cmd", "args", "url", "file_path", "path")
PREFIXES = (re.compile(r"^\s*\d+[\t:|→-]\s?"), re.compile(r"^[^\s:]+:\d+[:-]\s?"), re.compile(r"^[+\-<>]\s?"))


class Problem(ValueError):
    pass


def inputs(view: dict) -> dict | None:
    """What a submission is given in place of discovery, for a member under VIEW: None for the ordinary view."""
    if view["mode"] == "ordinary":
        return None
    assets = view.get("assets") or []
    return {"previousReport": any(a.get("role") == "previous-report" for a in assets),
            "projectHints": [a["path"] for a in assets if a.get("role") == "hint"],
            "view": {k: view[k] for k in ("name", "mode", "sha256")}}


# -- the worker's checkout

def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def blobs(root: Path, commit: str, prefix: str) -> dict[str, str] | None:
    """Every file under PREFIX at COMMIT, with its blob: None when the commit cannot be read here."""
    listed = git(root, "ls-tree", "-r", "--full-tree", commit, "--", prefix)
    if listed.returncode:
        return None
    out = {}
    for line in listed.stdout.splitlines():
        meta, _, path = line.partition("\t")
        out[path] = meta.split()[2]
    return out


def own_names(root: Path, entry: dict) -> set[str]:
    names = {entry["name"], entry.get("generatedBy") or entry["name"]}
    try:
        names.add(json.loads((root / entry["project"] / "comparison.json").read_bytes())["entry"])
    except (OSError, ValueError, KeyError):
        pass
    return names


def hidden(root: Path, entry: dict) -> dict | None:
    """What ENTRY's worker is not shown in its checkout: {"hide": paths, "keep": paths it may create, "assets": ...},
    or None under the ordinary view. Of the upstream project's folder it sees its own case, the pin record its
    pair's arms share, what stood at the view's snapshot unchanged, and the view's assets; of llm-dlc/loops/ it does
    not see its parent's round records and brief, nor a sibling's phase files."""
    view = entry.get("view") or {}
    if view.get("mode") in (None, "ordinary"):
        return None
    case = entry["project"]
    match = CASE.fullmatch(case)
    if not match:
        raise Problem(f"{case} is not a case folder: its view cannot be resolved")
    project, pair = match[1], f"{match[1]}/{match[2]}/{match[3]}"
    assets = [a["path"] for a in view.get("assets") or []]
    now = blobs(root, "HEAD", project)
    if now is None:
        raise Problem(f"the line's files under {project} cannot be listed")
    then = blobs(root, view["snapshot"], project) if view.get("snapshot") else {}
    if then is None:
        raise Problem(f"the view's snapshot {view['snapshot'][:12]} is not a commit of this repository")
    shown = lambda path: path == case or path.startswith(case + "/") or any(path == a or path.startswith(a + "/") for a in assets)
    hide = set()
    for path, blob in now.items():
        if shown(path):
            continue
        if path.startswith(pair + "/"):
            rest = path[len(pair) + 1:]
            # Its pair's folder: another arm's assessment is hidden, and so is the original's report when this
            # worker is an assessment and its view does not list that report. The pin record is both arms'.
            if rest.startswith("assessments/") or (case != pair and rest.split("/")[0] in ("review.md", "review.json", "runs", "assembly")):
                hide.add(path)
        elif then.get(path) != blob:
            hide.add(path)   # of the project, and not as it stood at the snapshot: later work, or work the view does not list
    mine = own_names(root, entry)
    sys.path.append(str(REPO / "jobs"))
    import assembly_records
    keep = sorted({path for name in mine for path in assembly_records.entry_files(name) if path.startswith(LOOPS + "/")})
    parent = (entry.get("member") or {}).get("parent")
    loops = root / LOOPS
    if parent:
        hide.add(f"{ROUNDS}/{parent}")
        others = {parent}
        for record in sorted((loops / "rounds" / parent).glob("*/members/*.json")):
            try:
                other = json.loads(record.read_bytes()).get("entry")
            except (OSError, ValueError):
                continue
            if other and other not in mine:
                others.update((other, other + "-brief"))
        for name in sorted(others):
            for path in list(loops.glob(f"{name}-*")) + [loops / f"{name}.md"]:
                relative = str(path.relative_to(root))
                if path.is_file() and relative not in keep and not any(path.name.startswith(own + "-") for own in mine):
                    hide.add(relative)
    return {"hide": compressed(hide, now), "keep": keep, "assets": view.get("assets") or [],
            "view": {k: view.get(k) for k in ("name", "mode", "sha256")}}


def compressed(hide: set[str], listing: dict[str, str]) -> list[str]:
    """HIDE with a folder in place of its files wherever every file the line holds under the folder is hidden."""
    folders = sorted({str(Path(p).parents[i]) for p in hide if p in listing for i in range(len(Path(p).parents) - 1)},
                     key=lambda f: f.count("/"))
    out, taken = set(hide), []
    for folder in folders:
        if any(folder.startswith(t + "/") for t in taken):
            continue
        under = [p for p in listing if p.startswith(folder + "/")]
        if under and all(p in hide for p in under):
            taken.append(folder)
            out -= set(under)
            out.add(folder)
    return sorted(out)


def patterns(root: Path, hide: list[str], keep: list[str]) -> list[str]:
    """The sparse patterns of a checkout that hides HIDE: jj's patterns only include, so every folder on the way to a
    hidden path is listed child by child. KEEP names files the worker may create in such a folder, which a pattern
    made from what exists now would not cover."""
    hidden_ = set(hide)
    out = []

    def walk(relative: str) -> None:
        for child in sorted(os.listdir(root / relative)):
            path = f"{relative}/{child}" if relative else child
            if path in hidden_ or path in (".git", ".jj"):
                continue
            if any(h.startswith(path + "/") for h in hidden_) and (root / path).is_dir():
                walk(path)
            else:
                out.append(path)
    walk("")
    return sorted(set(out) | {k for k in keep if k not in hidden_})


def materialize(root: Path, folder: Path, tree: dict) -> dict:
    """Make the workspace at FOLDER hold only its view. Returns what was done, for the run's record: `enforced` with
    the counts, or not enforced with the reason, in which case the workspace is whole again and the member's
    exposure says so. It never leaves a workspace half sparse."""
    def jj(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["jj", "--quiet", *args], cwd=folder, capture_output=True, text=True)
    try:
        wanted = patterns(root, tree["hide"], tree.get("keep") or [])
        done = jj("sparse", "set", "--clear", *[arg for path in wanted for arg in ("--add", path)])
        if done.returncode:
            raise Problem(f"jj sparse set: {(done.stderr or done.stdout).strip()[-300:]}")
        left = [path for path in tree["hide"] if (folder / path).exists()]
        if left:
            raise Problem(f"{len(left)} hidden path(s) are still in the checkout ({', '.join(left[:3])})")
    except (Problem, OSError) as exc:
        jj("sparse", "reset")
        return {"enforced": False, "why": str(exc), "view": tree.get("view")}
    return {"enforced": True, "hidden": len(tree["hide"]), "patterns": len(wanted), "view": tree.get("view")}


def unavailable_assets(view: dict, read) -> list[str]:
    """The assets of VIEW that the line does not hold with the digest the view names (READ gives a path's bytes on
    the landed line, or None): a member under such a view is refused before anything is generated for it."""
    out = []
    for asset in view.get("assets") or []:
        raw = read(asset["path"])
        if raw is None:
            out.append(f"{asset['path']} is not a file on the landed line")
        elif hashlib.sha256(raw).hexdigest() != asset["sha256"]:
            out.append(f"{asset['path']} is {hashlib.sha256(raw).hexdigest()[:12]} on the landed line, and the view names {asset['sha256'][:12]}")
    return out


# -- what the evaluator keeps off the line until a round is sealed

def sealed_home() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "in-the-loop/sealed"


def sealed_index(checkout: Path, parent: str) -> dict:
    try:
        index = json.loads((checkout / ROUNDS / parent / "sealed.json").read_bytes())
    except (OSError, ValueError):
        return {"schema": SEALED, "parent": parent, "notes": {}}
    return index if isinstance(index, dict) and isinstance(index.get("notes"), dict) else {"schema": SEALED, "parent": parent, "notes": {}}


def seal(checkout: Path, parent: str, name: str, data: bytes, until: str, at: str) -> dict:
    """Keep DATA off every commit until round UNTIL of PARENT is sealed: the text goes to this machine's state folder
    under its digest, and the checkout gets the digest, for the evaluator to commit. A note is sealed once: the same
    bytes again change nothing, and other bytes under the same name are refused."""
    if not NAME.fullmatch(name):
        raise Problem(f"a sealed note's name is 1 to 64 lowercase letters, digits, dots and hyphens: {name!r}")
    digest = hashlib.sha256(data).hexdigest()
    index = sealed_index(checkout, parent)
    known = index["notes"].get(name)
    if known and known["sha256"] != digest:
        raise Problem(f"{name} is sealed already with other content ({known['sha256'][:12]}): a sealed note is not changed, so give this one another name")
    store = sealed_home() / parent
    store.mkdir(parents=True, exist_ok=True)
    os.chmod(store, 0o700)
    target = store / digest
    if not target.is_file():
        target.write_bytes(data)
        os.chmod(target, 0o600)
    if not known:
        index["notes"][name] = {"sha256": digest, "bytes": len(data), "until": str(until), "sealedAt": at}
        path = checkout / ROUNDS / parent / "sealed.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
    return {"name": name, **index["notes"][name], "index": f"{ROUNDS}/{parent}/sealed.json"}


def sealed_text(checkout: Path, parent: str, name: str) -> bytes:
    note = sealed_index(checkout, parent)["notes"].get(name)
    if not note:
        raise Problem(f"{parent} has no sealed note {name}")
    published = checkout / ROUNDS / parent / "sealed" / name
    for source in (published, sealed_home() / parent / note["sha256"]):
        if source.is_file() and hashlib.sha256(source.read_bytes()).hexdigest() == note["sha256"]:
            return source.read_bytes()
    raise Problem(f"the text of {name} ({note['sha256'][:12]}) is not on this machine: it was sealed on another, or its state folder was cleared")


def publish_sealed(root: Path, parent: str, round_: str) -> list[str]:
    """Put on the line each note that was sealed until ROUND, now that the round is: the paths written, for the seal's
    commit. A note whose text is not on this machine stays a digest, and is left out."""
    out = []
    for name, note in sorted(sealed_index(root, parent)["notes"].items()):
        target = root / ROUNDS / parent / "sealed" / name
        if note.get("until") != str(round_) or target.is_file():
            continue
        source = sealed_home() / parent / note["sha256"]
        if source.is_file() and hashlib.sha256(source.read_bytes()).hexdigest() == note["sha256"]:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
            out.append(str(target.relative_to(root)))
    return out


def sealed_now(root: Path, parent: str) -> list[tuple[str, bytes]]:
    """The notes of PARENT that are still off the line, with their text where this machine has it."""
    out = []
    for name, note in sorted(sealed_index(root, parent)["notes"].items()):
        source = sealed_home() / parent / note["sha256"]
        if not (root / ROUNDS / parent / "sealed" / name).is_file() and source.is_file():
            out.append((f"the sealed note {name}", source.read_bytes()))
    return out


# -- what a worker's sessions were shown beyond the view

def strings(value, under_input: bool = False):
    """Every string of a log entry, with whether it is part of what the session asked a tool for."""
    if isinstance(value, str):
        yield under_input, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from strings(item, under_input or key in INPUT_KEYS)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item, under_input)


def log_of(path: Path) -> tuple[str, set[str]]:
    """A session's log as the two things it is searched for: everything it asked its tools for, as one text, and
    every line of 60 characters or more that it holds, with the prefixes a listing puts before a line taken off."""
    asked, lines = [], set()
    with path.open("rb") as stream:
        for raw in stream:
            try:
                entry = json.loads(raw)
            except ValueError:
                continue
            for is_input, text in strings(entry):
                if is_input:
                    asked.append(text)
                    if text[:1] in "{[":   # arguments kept as JSON in a string
                        try:
                            asked.extend(t for _, t in strings(json.loads(text)))
                        except ValueError:
                            pass
                for line in text.splitlines():
                    line = line.strip()
                    if len(line) >= LINE_MIN:
                        lines.add(line)
                        for prefix in PREFIXES:
                            cut = prefix.sub("", line, count=1).strip()
                            if cut != line and len(cut) >= LINE_MIN:
                                lines.add(cut)
    return "\n".join(asked), lines


def logs_of(q, root: Path, run: str) -> tuple[list[Path], str | None]:
    """The logs of RUN's session on this machine, or why there is none to read."""
    record = q.single_run.Run(root, run).read()
    session, folder = record.get("session"), Path(record.get("folder") or root)
    if not session:
        return [], f"{run} has no session on record"
    if (record.get("client") or "claude") == "codex":
        bound = q.single_run.agent_client.binding(session, folder)
        path = q.single_run.agent_client.rollout_of(bound["thread"]) if bound else None
    else:
        path = next((p for p in (q.run_common.transcript(folder, session), q.run_common.transcript(root, session)) if p.is_file()), None)
    if path is None or not path.is_file():
        return [], f"the log of {run}'s session {session} is not on this machine"
    return [path], None


def documents(root: Path, hide: list[str]) -> list[tuple[str, Path]]:
    out = []
    for path in hide:
        target = root / path
        files = [target] if target.is_file() else sorted(p for p in target.rglob("*") if p.is_file()) if target.is_dir() else []
        out.extend((str(f.relative_to(root)), f) for f in files)
        if len(out) >= DOCUMENTS:
            break
    return out[:DOCUMENTS]


def long_lines(data: bytes) -> list[str]:
    try:
        text = data[:DOCUMENT_BYTES].decode()
    except UnicodeDecodeError:
        return []
    return list(dict.fromkeys(line.strip() for line in text.splitlines() if len(line.strip()) >= LINE_MIN))[:PER_DOCUMENT]


def fingerprints(root: Path, tree: dict, entry: dict, extra: list[tuple[str, bytes]]) -> dict[str, str]:
    """Each line that marks a hidden document: {line: document}. A line the worker's own case or one of its assets
    also holds marks nothing, since the worker could have it from there."""
    own = set()
    for path in [root / entry["project"], *[root / a["path"] for a in tree.get("assets") or []]]:
        for file in ([path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else []):
            try:
                own.update(long_lines(file.read_bytes()))
            except OSError:
                pass
    marks = {}
    sources = [(name, file.read_bytes()) for name, file in documents(root, tree["hide"]) if file.stat().st_size <= DOCUMENT_BYTES] + list(extra)
    for name, data in sources:
        for line in long_lines(data):
            if line not in own:
                marks.setdefault(line, name)
    return marks


def exposures(q, root: Path, declaration: dict, records: dict, outcomes: dict, children: list[dict]) -> dict:
    """For each member under a view other than the ordinary one: what its sessions were shown beyond the view, by
    route. {slot: [{"route", "kind", "what"}]}; a member with nothing found has no row."""
    found = {}
    data = q.read(root)
    parent = next((e for e in q.dead_letter.everywhere(data) if e["name"] == declaration["parent"]), None) or {}
    theirs = {p["session"]: f"the evaluator's phase {p.get('phase')}" for p in parent.get("phases") or [] if p.get("session")}
    by_slot = {}
    for child in children:
        by_slot.setdefault((child.get("member") or {}).get("slot"), []).append(child)
    sessions = {slot: {row.get("session") for row in ((outcome.get("effective") or {}).get("runs") or {}).values() if row.get("session")}
                for slot, outcome in outcomes.items()}
    for slot, record in records.items():
        chain = by_slot.get(slot) or []
        view = (chain[-1].get("view") if chain else None) or {}
        if not chain or view.get("mode") in (None, "ordinary"):
            continue
        rows = found.setdefault(slot, [])
        if view.get("fallbackTaken"):
            rows.append({"route": "session", "kind": "fallback", "what": view["fallbackTaken"]})
        try:
            tree = hidden(root, chain[-1])
        except Problem as exc:
            rows.append({"route": "working tree", "kind": "unresolved", "what": f"its view could not be resolved when the round was sealed: {exc}"})
            continue
        marks = fingerprints(root, tree, chain[-1], sealed_now(root, declaration["parent"]))
        paths = [p for p in tree["hide"] if len(p) >= 24]
        others = {**theirs, **{s: f"the member {other}" for other, ids in sessions.items() if other != slot for s in ids}}
        for entry in chain:
            for phase, run in (entry.get("runs") or {}).items():
                seen = q.single_run.Run(root, run).read().get("view")
                if not (seen or {}).get("enforced"):
                    rows.append({"route": "working tree", "kind": "not enforced", "run": run,
                                 "what": (seen or {}).get("why") or f"the checkout of {run} was not made to hold only its view"})
                logs, why = logs_of(q, root, run)
                if why:
                    rows.append({"route": "session log", "kind": "unread", "run": run, "what": f"{why}: what it was shown is not known"})
                for log in logs:
                    asked, lines = log_of(log)
                    named = [(p, asked.count(p)) for p in paths if p in asked]
                    for path, times in named[:8]:
                        rows.append({"route": "a hidden path named in a command, a read or a fetch (history, another checkout, the web)",
                                     "kind": "detected", "run": run, "what": f"{path}, {times} time(s)"})
                    if len(named) > 8:
                        rows.append({"route": "a hidden path named in a command, a read or a fetch (history, another checkout, the web)",
                                     "kind": "detected", "run": run, "what": f"and {len(named) - 8} further hidden path(s)"})
                    for session, whose in sorted(others.items()):
                        if session in asked:
                            rows.append({"route": "another session's log", "kind": "detected", "run": run, "what": f"the session {session} of {whose}"})
                    hits = {}
                    for line in lines & set(marks):
                        hits[marks[line]] = hits.get(marks[line], 0) + 1
                    for document, count in sorted(hits.items(), key=lambda kv: -kv[1])[:8]:
                        rows.append({"route": "content of a hidden document", "kind": "detected", "run": run,
                                     "what": f"{count} line(s) of {document} are in its log"})
        if not rows:
            del found[slot]
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=Path.cwd(), help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("seal", help="keep a file off the line until a round is sealed")
    p.add_argument("parent")
    p.add_argument("name")
    p.add_argument("file", type=Path)
    p.add_argument("--until", required=True, help="the round whose seal publishes it")
    p = sub.add_parser("show", help="the text of a sealed note")
    p.add_argument("parent")
    p.add_argument("name")
    p = sub.add_parser("list", help="the sealed notes of a brief")
    p.add_argument("parent")
    a = ap.parse_args(argv)
    try:
        if a.command == "seal":
            from datetime import datetime, timezone
            out = seal(a.root, a.parent, a.name, a.file.read_bytes(), a.until, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
            print(json.dumps({**out, "next": f"commit {out['index']}: the line holds the digest, and the text is published when round {out['until']} is sealed. "
                                             f"Don't commit {a.file} itself"}, indent=1))
        elif a.command == "show":
            sys.stdout.write(sealed_text(a.root, a.parent, a.name).decode(errors="replace"))
        else:
            index = sealed_index(a.root, a.parent)
            for name, note in sorted(index["notes"].items()):
                state = "published" if (a.root / ROUNDS / a.parent / "sealed" / name).is_file() else f"sealed until round {note['until']}"
                print(f"{name}  {note['sha256'][:12]}  {note['bytes']} bytes  {state}")
    except (Problem, OSError) as exc:
        print(f"worker_view.py: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
