"""Finding ids that cannot collide: an agent writes a finding under a provisional id, and the line gives the number.

`verification/findings.md` numbers its entries `VF-NNN`, never reused. Until 2026-12-04 whoever wrote an entry took
the next number where they stood. A run's agent, in its workspace, and the watcher, on the line, then both took the
same one, and the watcher renumbered by hand at the landing: the redact-by-default run's VF-113 and VF-114 landed as
VF-115 and VF-114, and its commit message still says VF-113.

So nobody types a number any more:

- **An entry is written under a provisional id**, `VF-NEW-SLUG` (SLUG: lower-case letters, digits and dashes, and
  particular to the work, a run's or brief's name with the subject, say), in its heading and wherever else it is
  cited: a results page, a note, a comment in code, a commit message.
- **The line numbers it.** The writer's finding-numbers projection uses the committed page and citations.
  It assigns numbers in page order, rewrites tracked citations and records the mapping in
  `verification/finding-ids.json`. The standalone `number` command can also do this in the default workspace.
- **What cannot be rewritten still resolves.** A commit message, a published session log and an immutable record
  keep the provisional id; `resolve ID` and the map say which number it became. A reference written after the
  numbering (a workspace that kept citing the provisional id) is rewritten by the next `number`.

Commands (python3 llm-dlc/tools/finding_numbers.py COMMAND):

  new SLUG            print the provisional id for SLUG, after checking that nothing here uses it yet
  number [--dry-run]  on the line (the default workspace): number the provisional entries that are committed
                      there, rewrite their citations and commit the result. A file with another
                      session's uncommitted change is left as it is. Prints what it did, as data. --dry-run
                      changes nothing and runs anywhere
  check [--json]      exit 1 on a number that two entries have or a provisional id that two entries have; says
                      which entries still wait for a number, and which citations of a numbered id are stale
  resolve ID          the number a provisional id was given, or the provisional id a number was written under

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from factory.base.headings import headings, slug
from factory.base.problem import Problem
from queue_lock import writer

REPO = Path(__file__).resolve().parents[2]
PAGE = "verification/findings.md"
MAP = "verification/finding-ids.json"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
PREFIX = "VF-NEW-"
FRAGMENT = "findings.md#"
GREP_PATTERNS = ("-e", PREFIX, "-e", FRAGMENT + PREFIX.lower())
ANCHOR = rf"{PREFIX.lower()}[\w-]+"
CITATION = re.compile(rf"{PREFIX}{SLUG.pattern}|(?<![\w.-]){re.escape(FRAGMENT)}{ANCHOR}")
LOCAL_CITATION = re.compile(CITATION.pattern + rf"|(?<![\w./-])#{ANCHOR}")
# An entry of the page: its heading. `VF-NNN`, with a letter where an entry was once split, or a provisional id.
HEADING = re.compile(r"^#{2,4}[ \t]+(VF-(?:\d+[a-z]?|NEW-[a-z0-9]+(?:-[a-z0-9]+)*))(?=[:\s]|$)", re.M)
# What a numbering never rewrites: generated trace files and the queue's and the watcher's append-only logs, results
# and job descriptions as they were collected and submitted, records that are named by their own digest or are a
# phase's published evidence, and the map itself. A provisional id that stays in one of these resolves by the map.
KEPT = ("itl/changes/", "llm-dlc/traces/", "llm-dlc/index.json", "llm-dlc/decisions/", "llm-dlc/loops/queue.jsonl", "llm-dlc/loops/queue-journal/",
        "verification/results/",
        "verification/jobs/", "verification/readiness/", "verification/assembly/", "verification/batches/",
        "verification/test-costs/", "lib/tests/costs.json", MAP,
        # A case's and a setup's records: a plan and its revisions are chained by their digests, a handoff and a
        # comparison are read against the ones a phase froze, and a case's brief is compared byte for byte with its
        # frozen copy. None of them is rewritten, whatever it cites.
        "verification/projects/", "verification/setups/")
# Keep the brief as queued and replay data as recorded. A provisional id may itself
# be the input under test or the key of the expected answer.
KEPT_NAMED = re.compile(r"llm-dlc/loops/[^/]+-brief\.md|replays/[^/]+/[^/]+\.json")


def kept(path: str) -> bool:
    return path.startswith(KEPT) or bool(KEPT_NAMED.fullmatch(path))


def uncommitted(root: Path) -> set[str] | None:
    """The files of ROOT's working copy that hold an uncommitted change, which on the line is another session's work
    in progress: a numbering leaves each of them exactly as it is. None where ROOT is no jj workspace (a made-up
    checkout), where nothing is known to be anyone's."""
    try:
        r = subprocess.run(["jj", "diff", "-r", "@", "--name-only"], cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    except OSError:
        return None
    return set(r.stdout.splitlines()) if r.returncode == 0 else None


def read_map(root: Path) -> dict[str, str]:
    try:
        data = json.loads((root / MAP).read_text())
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise Problem(f"cannot read {MAP}: {e}")
    numbered = data.get("numbered") if isinstance(data, dict) else None
    if not isinstance(numbered, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in numbered.items()):
        raise Problem(f"{MAP} is not a map of provisional ids to numbers")
    return numbered


def entries(text: str) -> list[str]:
    """The ids of the page's entries, in the page's order."""
    return [m.group(1) for m in HEADING.finditer(text)]


def number_of(entry: str) -> int | None:
    found = re.fullmatch(r"VF-(\d+)[a-z]?", entry)
    return int(found.group(1)) if found else None


def numbers_for(text: str, before: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    """The number of each new entry on the page TEXT, and why one can't get a number. BEFORE has the numbers given so far."""
    ids = entries(text)
    waiting = [e for e in ids if e.startswith(PREFIX)]
    clashes = {e: f"two entries of {PAGE} share it: give one of them a slug of its own, in its heading and where it is cited"
               for e in waiting if waiting.count(e) > 1}
    clashes.update({e: f"it was numbered before ({before[e]}, {MAP}) and heads a new entry of {PAGE}: give the new entry a "
                       f"slug of its own" for e in waiting if e in before})
    taken = [n for n in map(number_of, [*ids, *before.values()]) if n is not None]
    following = max(taken, default=0) + 1
    # The page is newest first: the provisional entry lowest on the page is the oldest, and gets the lowest number.
    due = [e for e in reversed(waiting) if e not in clashes]
    return {entry: f"VF-{following + i:03d}" for i, entry in enumerate(due)}, clashes


def citing(root: Path, *, include_kept: bool = True) -> list[str]:
    """The tracked files that hold a provisional id, by one search of the checkout (Git's own, over its index)."""
    excludes = [] if include_kept else [f":!{prefix.rstrip('/')}" for prefix in KEPT]
    r = subprocess.run(["git", "grep", "-l", "-I", "-F", *GREP_PATTERNS, "--", ".", *excludes], cwd=root, capture_output=True, text=True,
                       stdin=subprocess.DEVNULL)
    if r.returncode not in (0, 1) and "not a git repository" not in r.stderr:
        raise Problem(f"could not search the checkout for provisional ids: {r.stderr.strip()[-300:]}")
    # A checkout Git cannot search (a jj repository that is not colocated) is numbered on its page alone.
    found = set(r.stdout.splitlines()) if r.returncode == 0 else set()
    return sorted(found | ({PAGE} if (root / PAGE).is_file() else set()))


def link_targets(page: str, numbers: dict[str, str]) -> dict[str, tuple[str, str]]:
    """Map both a provisional id and a full provisional heading in a link to the same numbered heading."""
    by_number = {number: entry for entry, number in numbers.items()}
    links = defaultdict(list)
    for heading in headings(page):
        match = HEADING.match(page, heading.start)
        if not match:
            continue
        entry = match[1] if match[1] in numbers else by_number.get(match[1])
        if not entry:
            continue
        # The title itself may cite a second provisional id. Match the old title and emit the new one.
        words = re.sub(r"\s+#+$", "", heading.words)
        full = entry.lower() + slug(words).removeprefix(match[1].lower())
        anchor = slug(rewritten(words, numbers)[0])
        for prefix in (FRAGMENT, "#"):
            for key in {entry.lower(), full}:
                links[prefix + key].append((entry, prefix + anchor))
    # A whole heading can spell another entry's short id. Page order cannot resolve that choice.
    return {key: choices[0] for key, choices in links.items() if len(choices) == 1}


def cited_ids(text: str, links: dict[str, tuple[str, str]], path: str) -> set[str]:
    pattern = LOCAL_CITATION if path == PAGE else CITATION
    return {links[key][0] if key in links else key for key in pattern.findall(text)}


def rewritten(text: str, numbers: dict[str, str], links: dict[str, tuple[str, str]] | None = None, *, path: str = "") -> tuple[str, int]:
    """TEXT with each provisional id of NUMBERS replaced by its number, and how many were. An id is replaced whole:
    one that another, longer id begins with is left alone inside the longer one."""
    count = 0

    def swap(found: re.Match) -> str:
        nonlocal count
        key = found[0]
        if links and key in links:
            count += 1
            return links[key][1]
        if key in numbers:
            count += 1
            return numbers[key]
        return key
    pattern = LOCAL_CITATION if path == PAGE else CITATION
    return pattern.sub(swap, text), count


def survey(root: Path) -> dict:
    """What `check` says, as data."""
    try:
        text = (root / PAGE).read_text()
    except FileNotFoundError:
        return {"page": None, "duplicates": [], "duplicateProvisional": [], "waiting": [], "stale": {}, "unknown": {}}
    ids, numbered = entries(text), read_map(root)
    seen: dict[str, int] = {}
    for entry in ids:
        seen[entry] = seen.get(entry, 0) + 1
    waiting = [e for e in dict.fromkeys(ids) if e.startswith(PREFIX)]
    links = link_targets(text, {**numbered, **{e: e for e in waiting}})
    stale, unknown = {}, {}
    for path in citing(root, include_kept=False):
        if kept(path):
            continue
        try:
            found = cited_ids((root / path).read_text(errors="replace"), links, path)
        except OSError:
            continue
        if old := sorted(found & set(numbered)):
            stale[path] = old
        if new := sorted(found - set(numbered) - set(waiting)):
            unknown[path] = new
    return {"page": PAGE,
            "duplicates": sorted(e for e, n in seen.items() if n > 1 and not e.startswith(PREFIX)),
            # Two entries under one provisional id, or a new entry under an id that was numbered before.
            "duplicateProvisional": sorted({e for e, n in seen.items() if n > 1 and e.startswith(PREFIX)} | (set(waiting) & set(numbered))),
            "waiting": waiting, "stale": stale, "unknown": unknown}


def number(root: Path, dry_run: bool = False, others: set[str] | None = None, originals: dict | None = None,
           *, include_left: bool = True, citations=None) -> dict:
    """Give every provisional entry of the page its number, rewrite its citations (and stale citations of ids
    numbered before), and record the numbers. Returns {"numbered": {provisional: number}, "files": [paths rewritten],
    "left": {path: [ids]} for what is kept as it is and resolves by the map}. Nothing to do is not a problem.

    OTHERS are the files that hold another session's uncommitted change (uncommitted): none of them is read for a
    new entry or rewritten, since the commit of the numbering would take that session's work with it (`skipped`).
    When the page itself is one of them, no entry is numbered now (`deferred`): the next numbering does it, once
    the page is as its last commit has it. An id that cannot be numbered (two entries under it, or one that was
    numbered before and heads a new entry) is left with its entry and said (`clashes`), and everything else is
    numbered: one clash never holds up the rest. ORIGINALS, when given, receives what each file held before, so
    that a caller whose commit fails can put it back."""
    page = root / PAGE
    if not page.is_file():
        return {"numbered": {}, "files": [], "left": {}}
    others = others or set()
    text, before = page.read_text(), read_map(root)
    fresh, clashes = numbers_for(text, before)
    deferred = []
    if PAGE in others:
        deferred, fresh = [e for e in entries(text) if e in fresh], {}
    # An id that heads a new entry though it was numbered before is rewritten nowhere: its citations cannot be told apart.
    numbers = {**{k: v for k, v in before.items() if k not in clashes}, **fresh}
    # An uncommitted title must not determine a link in another file's commit.
    links = {} if PAGE in others else link_targets(text, numbers)
    files, left, skipped, written = [], {}, [], {}
    if numbers and citations is None:
        citations = citing(root, include_kept=include_left)
    for path in citations if numbers else []:
        if path == MAP:
            continue
        try:
            old = (root / path).read_bytes().decode()  # bytes, so that a file's line endings stay its own
        except (OSError, UnicodeDecodeError):
            continue
        new, count = rewritten(old, numbers, links, path=path)
        if not count:
            continue
        if kept(path):
            left[path] = sorted(cited_ids(old, links, path) & set(numbers))
            continue
        if path in others:
            skipped.append(path)
            continue
        files.append(path)
        if not dry_run:
            try:
                (root / path).write_bytes(new.encode())
                written[path] = old
            except OSError as e:
                put_back(root, written)  # all or nothing: a page numbered with no map would never be numbered again
                raise Problem(f"cannot rewrite {path} ({e}): nothing was numbered, and every file is as it was") from None
    if fresh and not dry_run:
        written[MAP] = (root / MAP).read_text() if (root / MAP).is_file() else None
        (root / MAP).write_text(json.dumps({"schema": "finding-ids/v1", "numbered": dict(sorted({**before, **fresh}.items()))}, indent=1) + "\n")
    if originals is not None:
        originals.update(written)
    return {"numbered": fresh, "files": sorted(files), "left": left,
            **({"clashes": clashes} if clashes else {}), **({"deferred": deferred} if deferred else {}),
            **({"skipped": sorted(skipped)} if skipped else {}), **({"dryRun": True} if dry_run else {})}


def put_back(root: Path, originals: dict) -> None:
    """Each file as it was before a numbering: its text, or gone where there was none."""
    for path, old in originals.items():
        if old is None:
            (root / path).unlink(missing_ok=True)
        else:
            (root / path).write_bytes(old.encode())


def at_landing(root: Path) -> dict | None:
    """Standalone numbering in the default workspace. Leave files with pending edits alone.
    Return None without a page or outside the line. A failed commit restores the originals.
    If the commit succeeded and its subsequent check reported an error, keep the new numbers."""
    if not (root / PAGE).is_file():
        return None
    others = uncommitted(root)
    if others is not None and not on_the_line(root):
        return None
    originals: dict = {}
    try:
        out = number(root, others=others, originals=originals, include_left=False)
    except Problem as e:
        raise Problem(f"source landed, the finding numbers are still due: {e}") from None
    paths = [*out["files"], *([MAP] if out["numbered"] else [])]
    sync = root / "llm-dlc" / "tools" / "sync.py"
    if paths and sync.exists():
        told = "; ".join(f"{old} is {new}" for old, new in sorted(out["numbered"].items(), key=lambda kv: kv[1])) or \
            "citations of ids numbered before were brought up to their numbers"
        wrote = subprocess.run([sys.executable, str(sync), "commit", "--only", *paths, "-m", "Number the findings the landing brought",
                                "-m", f"A finding is written under a provisional id and numbered on the line, where one "
                                      f"writer works at a time, so that two sessions never take the same number "
                                      f"(llm-dlc/tools/finding_numbers.py): {told}. The ids were rewritten in "
                                      f"{len(out['files'])} file(s), and {MAP} records each, for the commit messages "
                                      f"and logs that keep the provisional id."],
                               cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if wrote.returncode:
            said = (wrote.stderr or wrote.stdout).strip()[-500:]
            # sync.py also exits 1 when its commit was made and the check after it found an error somewhere. Then
            # the numbers are on the line, and putting the files back would leave an uncommitted reversal of that
            # commit, which every later numbering would take for another session's work.
            still = uncommitted(root)
            if still is not None and not (set(paths) & still):
                raise Problem(f"source landed and its findings are numbered and committed; the check after that "
                                         f"commit reported: {said}")
            put_back(root, originals)  # as they were: the next landing finds the same entries waiting
            raise Problem(f"source landed, the finding numbers are still due: recording them needs attention, and "
                                     f"every file is as it was, so that landing again numbers again: {said}")
    return out


def on_the_line(root: Path) -> bool:
    """Whether ROOT is the default workspace, where the line is and where numbers are given."""
    r = subprocess.run(["jj", "--ignore-working-copy", "workspace", "root", "--name", "default"], cwd=root, capture_output=True,
                       text=True, stdin=subprocess.DEVNULL)
    return r.returncode == 0 and Path(r.stdout.strip()).resolve() == root.resolve()


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("new").add_argument("slug")
    sub.add_parser("number").add_argument("--dry-run", action="store_true")
    sub.add_parser("check").add_argument("--json", action="store_true")
    sub.add_parser("resolve").add_argument("id")
    a = ap.parse_args(argv)
    root = a.root or root
    try:
        if a.command == "new":
            if not SLUG.fullmatch(a.slug):
                raise Problem(f"a slug is lower-case letters, digits and single dashes: {a.slug!r}")
            entry = PREFIX + a.slug
            page = (root / PAGE).read_text() if (root / PAGE).is_file() else ""
            if entry in read_map(root) or entry in entries(page):
                raise Problem(f"{entry} is in use here already: take a slug particular to this work")
            print(entry)
            return 0
        if a.command == "number":
            if not a.dry_run and not on_the_line(root):
                raise Problem("numbers are given on the line, in the default workspace, by its landing: a finding written "
                              "in a run's workspace keeps its provisional id until it lands (--dry-run shows what the "
                              "line would do)")
            if a.dry_run:
                print(json.dumps(number(root, dry_run=True), indent=1))
                return 0
            with writer(root):
                print(json.dumps(at_landing(root), indent=1))
            return 0
        if a.command == "resolve":
            numbered = read_map(root)
            back = {v: k for k, v in numbered.items()}
            found = numbered.get(a.id) or back.get(a.id)
            if not found:
                raise Problem(f"{a.id} is not in {MAP}: a provisional id that has not landed yet, or a number that was "
                              f"written as a number")
            print(found)
            return 0
        said = survey(root)
        if a.json:
            print(json.dumps(said, indent=1))
        else:
            for entry in said["duplicates"]:
                print(f"ERROR  two entries of {PAGE} are numbered {entry}: a number is never reused")
            for entry in said["duplicateProvisional"]:  # number() leaves such an entry and numbers the rest
                print(f"ERROR  the provisional id {entry} heads more than one entry, or was numbered before: give the new "
                      f"entry a slug of its own")
            for path, ids in said["stale"].items():
                print(f"warn   {path} cites {', '.join(ids)}, numbered since: `finding_numbers.py number` on the line rewrites it")
            for path, ids in said["unknown"].items():
                print(f"note   {path} cites {', '.join(ids)}, which heads no entry of {PAGE}")
            if said["waiting"]:
                print(f"note   {len(said['waiting'])} finding(s) wait for the line to number them: {', '.join(said['waiting'])}")
        return 1 if said["duplicates"] or said["duplicateProvisional"] else 0
    except Problem as e:
        print(f"finding_numbers.py: {e}", file=sys.stderr)
        return 1
