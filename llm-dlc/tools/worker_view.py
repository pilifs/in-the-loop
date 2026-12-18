#!/usr/bin/env python3
"""What the worker of a delegated case is given and may see, how that is enforced, and how what it saw is reported.

A round's declaration (rounds.py) names a view for each member: `ordinary` (the line as it stands, which is what
every submission saw until 2026-12-05), `blind` (of this repository's work on the upstream project, only what stood
at the view's `snapshot`) or `assisted-assets` (the same, and exactly the files the view lists as `assets`, each with
its digest). A record may also name `fork`, which was never built and which a new declaration does not name.

Two things come of a view, and since 2026-12-06 they are apart (in-the-loop-forked-proving-sessions, item 8):

  WHAT ITS CASE IS GIVEN, for every view that names assets, the ordinary one included
    The comparison record names the case's hints and its previous report from the view's assets (`inputs`), and an
    asset the landed line does not hold with the digest the view names refuses the member (`unavailable_assets`).
    This is the part that worked in the rounds that used views.
  WHAT ITS CHECKOUT HIDES, only for a view that asks to narrow (`"narrow": true`; rounds.narrows)
    Until 2026-12-06 every view but the ordinary one narrowed its worker's checkout. Only the concurrency library
    used views, for six `assisted-assets` cases, and the narrowing failed them in four ways: a reused setup's record
    could not be written from the narrowed checkout; files that landed after the sparse checkout was made were
    missing from disk, and `pipeline.py status` misreported their jobs; a case was refused by its view's pinned
    digest; and asset lists grew to 69 files, most of them setup records. No result depended on what was hidden:
    no blind arm ran and no pair formed. So a view hides nothing unless it asks to, a member under a view that does
    not narrow is shown the whole line by its own view (which is no exposure: its receipt says `checkout: whole`),
    and everything below stays as it was, for a view that asks and for an assembly line later.

For a view that narrows: a transfer experiment is only as good as that boundary. Before views both arms of a
comparison ran from the same line, which held every earlier review, hint and component and the campaign's own brief.
There are several routes to what a worker should not see, and they are not all closed the same way. Each is named
here with what is done about it, and a round's receipt says for every such member which exposures were found:

  ENFORCED, before generation
    hint discovery     the comparison record names exactly the view's hint assets, or none (`inputs`, which
                       brief_queue.submit_project takes): nothing is discovered under verification/projects/
    earlier report     the comparison record names the report the view lists, by its own path, or none
    earlier-work lookup, and the working tree
                       the worker's checkout holds only the view (`hidden`, `materialize`): its jj workspace is made
                       sparse, so that not on its disk are the upstream project's other cases, what the project's
                       cases share, the evaluator's round records and brief, its siblings' phase files, an asset only
                       another view of its round lists, and whatever runs recorded outside their cases since the
                       view's snapshot that is not its own (RECORDS: a sibling's job and its result, the evaluator's
                       decisions, a later example). The lookup of earlier work (earlier_work.py) and every
                       search the worker runs read that checkout. What it writes where the checkout does not look is
                       taken into its commit (`adopt`), since jj would leave it out with nothing said
    the view's own list
                       single_run.py takes it out of the environment before the loop and the client start, and keeps
                       it in the run's record, one a leg
    previous session   every phase of a case starts a session of its own (proof_line.py): none is continued from
                       another case or from the evaluator
    evaluator's notes  what the evaluator must not publish before a round is sealed is kept off every commit
                       (`seal`): the line holds a salted digest, this machine's state folder the text, and the text
                       is put on the line when the round it names is sealed (`publish_sealed`)
  LEFT IN THE CHECKOUT AND WATCHED
    other sessions' trace folders (WATCHED)
                       `sync.py commit` checks every commit of the line against its session's manifest and stored
                       log, so a checkout without them fails each commit the worker makes, and a stored log, which is
                       in no commit, stays on the disk whatever jj is told. Each such folder that is later than the
                       view and not the worker's own is on the leg's `watch` list, and naming one is an exposure,
                       as is naming the folders as a whole (a pattern in a session's place: `across_watched`). An
                       ordinary search is kept out of them by a `.rgignore` at the checkout's root, which ripgrep
                       reads and no commit takes (`search_ignore`): it prevents an accident, not a read
  DETECTED, after the fact, from the logs of the member's own sessions and their subagents (`exposures`)
    history, other checkouts, the web, other sessions' logs, the sealed notes' folder
                       a sparse checkout does not close the repository's history (`jj file show`, `git show`), the
                       other checkouts on this machine, a fetch of this repository's pages, or another session's
                       log. Each run is judged against what none of its legs had as its own to read (`unseen`):
                       what a leg was started without or left with and watched, and what the line did not hold yet
                       when the leg began (a path, or the files that landed since in a folder it had). Such a path, another session's id or the sealed notes' folder named in a
                       command, a read or a fetch; a search's output that begins a line with such a file's path; and
                       lines of such a document that an agent wrote and that no file of the commits its legs began on
                       holds too, are reported as exposures. One such line of a document other than a sealed note may
                       be a coincidence, and lines of data, table rows and quotations are what two arms write alike:
                       both are listed for the evaluator and not held against a pair. A log that cannot be read is
                       reported too: unknown is not clean
  NOT BUILT
    a sandbox around a worker's session (a file-system and network boundary the worker cannot leave), and a member
    started as a fork of a named session: such a member, in a record, takes its view's `fallback`, and a new
    declaration names no such view (rounds.declared). Left in every
    checkout: llm-dlc/index.json and each record folder's own README.md and index.json, which the tools rewrite at
    every commit and which name sessions and titles, and other cases' setup records. Not detected: a line under 60
    characters, a paraphrase, what a Codex session's subagent threads did, and what a job the worker submitted read
    (it runs on the whole committed tree and has no session log).

A member with an exposure stays in its round's denominator, and a position with an exposed arm is not counted as a
pair (rounds.pairs).

    python3 llm-dlc/tools/worker_view.py seal PARENT NAME FILE --until ROUND   keep FILE off the line until ROUND seals
    python3 llm-dlc/tools/worker_view.py show PARENT NAME                      the evaluator reads its own note back
    python3 llm-dlc/tools/worker_view.py list PARENT                           the notes on record, published or not

Standard library only.
"""
from __future__ import annotations

import queue_state

import run_record

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import agy_transcript
import rounds

REPO = Path(__file__).resolve().parents[2]
LOOPS = "llm-dlc/loops"
ROUNDS = LOOPS + "/rounds"
SEALED = "round-sealed/v1"
CASE = re.compile(r"(verification/projects/[^/]+/[^/]+)/([0-9]+)/([^/]+?)(?:/assessments/([^/]+))?")
NAME = re.compile(r"[a-z0-9][a-z0-9.-]{0,63}")
PARENT = re.compile(r"[a-z0-9][a-z0-9-]{0,47}")
UNTIL = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")   # a round's id (rounds.ROUND)
PATTERN_MAX = 4000     # of a line that is looked for in the line's files, as much as git takes for one pattern (also_shown)
LINE_MIN = 60          # a line of a hidden document this long, found in a worker's log, is taken as that document's
PER_DOCUMENT, DOCUMENTS, DOCUMENT_BYTES = 400, 5000, 512 * 1024
INPUT_KEYS = ("input", "arguments", "command", "cmd", "args", "url", "file_path", "path")
# What a listing puts before a line: a number (`cat -n`, an editor's view), a diff's or a quote's mark, and any run of
# `TOKEN:` (grep's `PATH:`, `PATH:N:`, `REV:PATH:N:`); `jj file annotate` ends its prefix with ` N: `.
PREFIXES = (re.compile(r"^\s*\d+[\t:|→-]\s?"), re.compile(r"^[+\-<>]\s?"), re.compile(r"^.{0,160}?\s\d+:\s"))
TOKEN = re.compile(r"^[^\s:]{1,240}:\s?")
JSON_VALUE = re.compile(r'^\s*"[^"]{0,80}":\s*"(.*?)",?\s*$')
# Where runs record what they did, outside a case's own folder. Of these a worker under a view sees what stood at its
# view's snapshot and what is its own; whatever was added or changed since is other work's (a sibling's job and its
# result, the evaluator's session summary, a later example), and is not in its checkout.
RECORDS = ("verification/assembly", "verification/jobs", "verification/results", "verification/batches",
           "llm-dlc/traces", "llm-dlc/decisions", "examples")
NARRATED = ("verification/experiments/finding-confirmation/pilot.json", "verification/experiments/finding-confirmation/README.md",
            "verification/review-candidates.md", "verification/review-candidates.json", "verification/findings.md", "llm-dlc/loops/queue.jsonl",
            queue_state.JOURNAL_DIR)


def narrated(path: str) -> bool:
    """One of the NARRATED files, or a line of the queue's log (a file of its own in its folder)."""
    return path in NARRATED or path.startswith(queue_state.JOURNAL_DIR + "/")
# Other sessions' records that stay in the checkout though they are later than the view: `sync.py commit` checks every
# commit of the line against its session's manifest and stored log, and a checkout without them fails each of the
# worker's own commits. They are watched, not hidden: a read of one is found in the worker's log and reported.
WATCHED = ("llm-dlc/traces",)
SEARCH_IGNORE = ".rgignore"   # where a narrowed checkout tells ripgrep what a search of it leaves out (materialize)
GENERATED = ("README.md", "index.json")   # a record folder's own index: the tools rewrite it at every commit, and it stays
EXAMPLE = re.compile(r"examples/\d{3,}-[^/]+/")
RUN_SUFFIXES = ("", "-generate", "-setup", "-brief", "-brief-setup", "-proof", "-pin", "-setup-pin", "-brief-proof", "-brief-setup-pin")
# The hidden documents a line of which marks them: what an agent wrote (prose, a component's code). A record a tool
# wrote (a build's output, a job's result) reads the same for two arms that built the same pull request, and marks nothing.
AUTHORED = (".md", ".py", ".java", ".rs", ".kt", ".scala", ".tla", ".toml", ".yaml", ".yml", ".sh", ".cfg")
# Documents whose lines two arms may well hold alike of their own (a review's data, a plan, a list): a line of one is
# listed for the evaluator and not held against a pair, as a table's row and a quotation of a Markdown page are.
DATA = (".json", ".txt")
TOOL_WRITTEN = ("/runs/", "/assembly/", "verification/results/", "verification/jobs/", "verification/assembly/")


class Problem(ValueError):
    pass


def inputs(view: dict) -> dict | None:
    """What a submission is given in place of discovery, for a member under VIEW (brief_queue.submit_project): None
    for an ordinary view that names no assets, where everything is discovered. `previousReport` is the report the view
    lists (`role: previous-report`), by its path; `projectHints` the hints it lists (`role: hint`).

    Under `blind` and `assisted-assets` the view says all there is: no report when it lists none (False), and exactly
    its hints, or none ([]). Under an `ordinary` view that names assets (since 2026-12-06) only what it names replaces
    discovery: its hints when it lists any, its report when it lists one, and None for what it does not name, which
    is then discovered as for an ordinary submission."""
    assets = view.get("assets") or []
    if view["mode"] == "ordinary" and not assets:
        return None
    report = next((a["path"] for a in assets if a.get("role") == "previous-report"), None)
    hints = [a["path"] for a in assets if a.get("role") == "hint"]
    exact = view["mode"] != "ordinary"
    return {"previousReport": report if report or not exact else False, "projectHints": hints if hints or exact else None,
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


def reused_inputs(root, entry):
    """Only the batch maps and routing bytes that this assessment's filed request names."""
    try:
        setup = json.loads((root / entry["project"] / "comparison.json").read_bytes())["setup"]
        if setup.get("created") is not False:
            return set()
        path = Path(setup["request"])
        if path.is_absolute() or ".." in path.parts or path.name != "request.json":
            return set()
        request = json.loads((root / path).read_bytes())
        batch = request["batch"]
        if not re.fullmatch("[a-z0-9][a-z0-9-]{0,49}", batch):
            return set()
        files = {p for name in (batch, batch + "-pin") for p in (
            f"verification/batches/{name}.json", f"verification/batches/history/{name}")}
        route = request.get("routingIndex") or {}
        routing = route.get("path", "")
        if (routing.startswith(LOOPS + "/") and routing.endswith(".routing.json") and ".." not in Path(routing).parts
                and (root / routing).is_file() and hashlib.sha256((root / routing).read_bytes()).hexdigest() == route.get("sha256")):
            files.add(routing)
        return files
    except (KeyError, ValueError, OSError, TypeError, AttributeError):
        return set()


# Even older editorial records can give away the answer to a blind reassessment.
PINNED_ONLY = ("briefs", "itl/changes", "itl/highlights", "loops/java-formal-verification/runs/demo")


def _pinned_assets(tree: dict) -> dict[str, str]:
    return {a["path"]: a["sha256"] for a in tree.get("assets") or []
            if any(a["path"].startswith(prefix + "/") for prefix in PINNED_ONLY)}


def _pinned_exclusions(root: Path, approved: dict[str, str]) -> set[str]:
    """Only a pinned file can be excepted. Never follow a folder link, or
    grant a whole folder because one of its files was explicitly selected."""
    hidden = set()

    def visit(folder: Path):
        path = folder.relative_to(root).as_posix()
        if folder.is_symlink():
            hidden.add(path)
        elif path in approved and folder.is_file():
            return
        elif not folder.is_dir() or not any(p.startswith(path + "/") for p in approved):
            hidden.add(path)
        else:
            for child in folder.iterdir():
                visit(child)
    if (root / "itl").is_symlink():
        raise Problem("a narrowed view needs a regular itl directory")
    for prefix in PINNED_ONLY:
        folder = root / prefix
        if folder.exists() or folder.is_symlink():
            visit(folder)
    return hidden


def hidden(root: Path, entry: dict) -> dict | None:
    """What ENTRY's worker is not shown in its checkout: {"hide": paths, "keep": paths it may create, ...}, or None
    under a view that does not ask to narrow (rounds.narrows: the ordinary view never does, and since 2026-12-06 no
    other does unasked). Of the upstream project's folder it sees its own case, the pin record its pair's arms
    share, what stood at the view's snapshot unchanged, and the view's assets. Of the folders where runs record what
    they did (RECORDS) it sees what stood at the snapshot and what is its own. Of llm-dlc/loops/ it does not see its
    parent's round records and brief, nor a sibling's phase files. An asset that another view of its round lists and
    its own does not is hidden wherever it is. What it declared it writes is shown, as the line holds it, and the
    tree says so (`declared`): a worker cannot change a file it does not see."""
    view = entry.get("view") or {}
    if not rounds.narrows(view):
        return None
    case = entry["project"]
    match = CASE.fullmatch(case)
    if not match:
        raise Problem(f"{case} is not a case folder: its view cannot be resolved")
    project, pair = match[1], f"{match[1]}/{match[2]}/{match[3]}"
    assets = [a["path"] for a in view.get("assets") or []]
    assets.extend(reused_inputs(root, entry))
    writes = list((entry.get("work") or {}).get("writes") or [])
    line = git(root, "rev-parse", "HEAD").stdout.strip() or None
    now = blobs(root, "HEAD", project)
    if now is None:
        raise Problem(f"the line's files under {project} cannot be listed")
    then = blobs(root, view["snapshot"], project) if view.get("snapshot") else {}
    if then is None:
        raise Problem(f"the view's snapshot {view['snapshot'][:12]} is not a commit of this repository")
    under = lambda path, scopes: any(path == x or path.startswith(x + "/") for x in scopes)
    own_case = lambda path: path == case or path.startswith(case + "/")
    shown = lambda path: own_case(path) or under(path, assets)
    hide, declared, watch = set(), set(), set()

    def take(path: str) -> None:
        if under(path, writes):
            declared.add(next(w for w in writes if path == w or path.startswith(w + "/")))
        elif under(path, WATCHED):
            watch.add(path)
        else:
            hide.add(path)
    for path, blob in now.items():
        if shown(path):
            continue
        if path.startswith(pair + "/"):
            rest = path[len(pair) + 1:]
            # Its pair's folder: another arm's assessment is hidden, and so is the original's report when this
            # worker is an assessment and its view does not list that report. The pin record is both arms'.
            if rest.startswith("assessments/") or (case != pair and rest.split("/")[0] in ("review.md", "review.json", "runs", "assembly")):
                take(path)
        elif then.get(path) != blob:
            take(path)   # of the project, and not as it stood at the snapshot: later work, or work the view does not list
    mine = own_names(root, entry)
    sys.path.append(str(REPO / "jobs"))
    import assembly_records
    keep = sorted({path for name in mine for path in assembly_records.entry_files(name) if path.startswith(LOOPS + "/")} | set(writes))
    listing = dict(now)
    if view.get("snapshot"):
        # The records of runs. With no snapshot there is nothing to compare them with, and they stay: a view that
        # hides other work names the commit it was frozen at (rounds.normalized_view asks for one).
        runs = {name + suffix for name in mine for suffix in RUN_SUFFIXES}
        sessions = own_sessions(root, runs)
        # Another case's entry files (its generated brief, its phase prompts), later than the view: other work, as
        # the case's folder is. This worker's own are kept, and a member's of its round are taken below.
        for path, blob in (blobs(root, "HEAD", LOOPS) or {}).items():
            name = path[len(LOOPS) + 1:]
            if ("/" not in name and name.startswith("pr-") and path not in keep and not under(path, assets)
                    and before_loops(root, view["snapshot"]).get(path) != blob
                    and not any(name == m + ".md" or name.startswith(m + "-") for m in mine)):
                take(path)
        ids, numbers = set(), own_examples(root, case)
        records, before = {}, {}
        for top in (*RECORDS, *NARRATED):
            records.update(blobs(root, "HEAD", top) or {})
            before.update(blobs(root, view["snapshot"], top) or {})
        later = {path for path, blob in records.items() if before.get(path) != blob}
        for path in sorted(p for p in later if p.startswith("verification/jobs/") and p.endswith(".json")):
            try:
                job = json.loads((root / path).read_bytes())
                who = assembly_records.identity(job)
            except (OSError, ValueError):
                continue
            if who and who["case"] == case:
                ids.update({str(job.get("id") or ""), Path(path).stem} - {""})

        def own(path: str) -> bool:
            parts = path.split("/")
            stems = {part for part in parts} | {Path(part).stem for part in parts}
            stems |= {stem.removeprefix("single-") for stem in stems}
            if stems & runs or stems & ids or stems & sessions:
                return True
            if path.startswith("examples/") and parts[1].split("-")[0] in numbers:
                return True
            at = path.find(pair + "/")   # a copy of a case's outputs (a job attempt's): this case's own, or the pair's pin record
            if at > 0:
                rest = path[at + len(pair) + 1:]
                return rest.startswith(case[len(pair) + 1:] + "/") if case != pair else not rest.startswith("assessments/")
            return False
        for path in later:
            top = next(t for t in (*RECORDS, *NARRATED) if path == t or path.startswith(t + "/"))
            if narrated(path) or not ((top == "examples" and not EXAMPLE.match(path)) or (path.count("/") == top.count("/") + 1 and Path(path).name in GENERATED)):
                if not own(path) and not under(path, assets):
                    take(path)
        listing.update({path: blob for path, blob in records.items() if not narrated(path)})
    roots = [project, *RECORDS]
    approved = _pinned_assets(view)
    hide.update(_pinned_exclusions(root, approved))
    keep = [k for k in keep if not under(k, PINNED_ONLY) or k in approved]
    intake = (entry.get("member") or {}).get("mergeIntake") or {}
    if registration := intake.get("path"):
        parts = Path(registration).parts
        # Intake's experiment holds the evaluator's roster, sealed comparisons and cross-case grades.
        # An asset explicitly given to this member can live beside those files.
        scope = "/".join(parts[:3]) if parts[:2] == ("verification", "experiments") and len(parts) >= 4 else registration
        evaluator = blobs(root, "HEAD", scope)
        if evaluator is None:
            raise Problem(f"the intake registration cannot be read at this checkout: {registration}")
        for path in evaluator:
            if not shown(path):
                take(path)
        listing.update(evaluator)
        roots.append(scope)
    for other in view.get("withheld") or []:   # an asset of another view of this round, wherever it is
        if not under(other, assets) and git(root, "cat-file", "-e", f"HEAD:{other}").returncode == 0:
            take(other)
    parent = (entry.get("member") or {}).get("parent")
    loops = root / LOOPS
    if parent:
        hide.add(f"{ROUNDS}/{parent}")
        others = {parent}
        peer_cases = set()
        for record in sorted((loops / "rounds" / parent).glob("*/members/*.json")):
            try:
                member = json.loads(record.read_bytes())
            except (OSError, ValueError):
                continue
            other = member.get("entry")
            if other and other not in mine:
                others.update((other, other + "-brief"))
            peer = member.get("case")
            if (registration and view.get("snapshot") and isinstance(peer, str) and CASE.fullmatch(peer)
                    and ".." not in Path(peer).parts and not peer.startswith(project + "/")):
                peer_cases.add(peer)
        # A cross-repository intake family can return a peer's results before this member starts.
        # Apply the same snapshot and asset boundaries to those case owners. A named assessment
        # belongs to its own membership, even when its original comparison is also in the family.
        for peer in sorted(peer_cases):
            current = blobs(root, "HEAD", peer)
            previous = blobs(root, view["snapshot"], peer)
            if current is None or previous is None:
                raise Problem(f"the intake peer's case cannot be read at the line and its snapshot: {peer}")
            for path, blob in current.items():
                if not path.startswith(peer + "/assessments/") and previous.get(path) != blob and not shown(path):
                    take(path)
            listing.update(current)
            roots.append(peer)
        for name in sorted(others):
            for path in list(loops.glob(f"{name}-*")) + [loops / f"{name}.md"]:
                relative = str(path.relative_to(root))
                if (path.is_file() and relative not in keep and not under(relative, assets)
                        and not any(path.name.startswith(own_ + "-") for own_ in mine)):
                    hide.add(relative)
    return {"hide": compressed(hide, listing, tuple(roots)), "keep": [k for k in keep if k not in hide], "assets": view.get("assets") or [],
            # A session's folder as a whole: one that went on past the snapshot holds what it did since.
            "watch": sorted({"/".join(path.split("/")[:top.count("/") + 2]) for path in watch for top in WATCHED if path.startswith(top + "/")}),
            "declared": sorted(declared), "line": line, "view": {k: view.get(k) for k in ("name", "mode", "sha256")}}


def own_sessions(root: Path, runs: set[str]) -> set[str]:
    """The sessions of these runs, as their records name them (a run that has not started has none yet), and for a
    Codex run the thread its session is bound to, which is what its trace folder is named for."""
    out = set()
    for run in runs:
        try:
            record = run_record.Run(root, run).read()
            out.update(s for s in (record.get("session"), run_record.thread_named(record)) if s)
        except (run_record.Problem, OSError, ValueError, TypeError, AttributeError):
            continue
    return out


_LOOPS_THEN: dict = {}


def before_loops(root: Path, snapshot: str) -> dict[str, str]:
    """llm-dlc/loops as the view's snapshot held it (asked once a snapshot)."""
    key = (str(root), snapshot)
    if key not in _LOOPS_THEN:
        _LOOPS_THEN[key] = blobs(root, snapshot, LOOPS) or {}
    return _LOOPS_THEN[key]


def own_examples(root: Path, case: str) -> set[str]:
    """The numbers of the example folders reserved for CASE (brief_queue.py assembly --reserve-example)."""
    out = set()
    for path in (root / "verification/assembly/example-numbers").glob("*.json"):
        try:
            row = json.loads(path.read_bytes())
        except (OSError, ValueError):
            continue
        if row.get("case") == case:
            out.add(f"{row['number']:03}")
    return out


def compressed(hide: set[str], listing: dict[str, str], roots: tuple[str, ...]) -> list[str]:
    """HIDE with a folder in place of its files wherever every file the line holds under the folder is hidden. LISTING
    is every file of the line under ROOTS, and a folder is only ever taken inside one of them: above them the listing
    says nothing of what else a folder holds."""
    inside = lambda folder: any(folder == root or folder.startswith(root + "/") for root in roots)

    def above(path: str):
        parts = path.split("/")
        return ("/".join(parts[:i]) for i in range(len(parts) - 1, 0, -1))
    held, gone = {}, {}   # for each folder inside the roots: how many files the line holds under it, and how many of them are hidden
    for path in listing:
        for folder in above(path):
            if not inside(folder):
                break
            held[folder] = held.get(folder, 0) + 1
            if path in hide:
                gone[folder] = gone.get(folder, 0) + 1
    whole = {folder for folder, count in gone.items() if count == held[folder]}
    top = {folder for folder in whole if not any(up in whole for up in above(folder))}
    out = {path for path in hide if not any(up in top for up in above(path))}
    return sorted(out | top)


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


def _jj(folder: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["jj", "--quiet", *args], cwd=folder, capture_output=True, text=True)


def own_changes(folder: Path, line: str | None) -> list[str]:
    """The files the workspace's own commits and working copy changed since they left the line: the worker's work,
    which its checkout keeps whatever the view hides (a trace folder of its own session, a file it added)."""
    if not line:
        return []
    done = _jj(folder, "diff", "--name-only", "--from", f"heads(::@ & ::{line})", "--to", "@")
    return [path for path in done.stdout.splitlines() if path.strip()] if done.returncode == 0 else []


def adopt(folder: Path) -> dict:
    """In a workspace that holds only a view, jj does not look outside the view's patterns: a file the session wrote
    there (a new folder, a note beside its brief, its own session's trace folder) would be in no commit, with nothing
    said. Widen the patterns by exactly those paths, so that the next commit takes them. A path that the line holds
    and the view hides is not adopted (the file on disk would be taken for a change to a file the worker never saw):
    it is returned under `hidden`, for the commit to say. {} in a workspace that is whole."""
    listed = _jj(folder, "sparse", "list")
    held = [line for line in listed.stdout.splitlines() if line.strip()]
    if listed.returncode or not held or "." in held:
        return {}
    patterns_, on_way = set(held), set()
    for path in held:
        parts = path.split("/")
        on_way.update("/".join(parts[:i]) for i in range(1, len(parts)))
    found = []

    def walk(relative: str) -> None:
        try:
            children = sorted(os.listdir(folder / relative))
        except OSError:
            return
        for child in children:
            path = f"{relative}/{child}" if relative else child
            if path in patterns_ or path in (".git", ".jj", SEARCH_IGNORE):   # the last is materialize's own, and in no commit
                continue
            if path in on_way and (folder / path).is_dir():
                walk(path)
            else:
                found.append(path)
    walk("")
    if not found:
        return {}
    tracked = _jj(folder, "file", "list", "-r", "@").stdout.splitlines()
    files = set(tracked)
    kept_out = [path for path in found if path in files or any(file.startswith(path + "/") for file in tracked)]
    new = [path for path in found if path not in kept_out]
    if new:
        done = _jj(folder, "sparse", "set", *[arg for path in new for arg in ("--add", path)])
        if done.returncode:
            raise Problem(f"jj sparse set --add: {(done.stderr or done.stdout).strip()[-300:]}")
    return {"added": new, "hidden": kept_out}


def search_ignore(folder: Path, watch: list[str]) -> bool:
    """Keep an ordinary search of the checkout out of the folders that are left in it and watched: a search for an
    upstream class from the checkout's root would otherwise print a sibling's session summary, and cost the pair.
    The roots of what is watched are written to `.rgignore`, which ripgrep (both clients' search) reads. Only where
    the checkout's own `.gitignore` leaves that file out of every commit; elsewhere nothing is written. It prevents
    an accident and nothing else: a search that names the folders still reads them, and is reported (exposures)."""
    target = folder / SEARCH_IGNORE
    roots = sorted({root_ for root_ in WATCHED if any(path == root_ or path.startswith(root_ + "/") for path in watch)})
    try:
        ignored = "/" + SEARCH_IGNORE in (folder / ".gitignore").read_text().splitlines()
    except OSError:
        ignored = False
    if not ignored or not roots:
        if ignored:
            target.unlink(missing_ok=True)
        return False
    target.write_text("# Written by worker_view.materialize: other sessions' records, which a search of this checkout leaves out.\n"
                      + "".join(f"/{root_}/\n" for root_ in roots))
    return True


def materialize(root: Path, folder: Path, tree: dict) -> dict:
    """Make the workspace at FOLDER hold only its view. Returns what was done, for the run's record: `enforced` with
    the counts and what was hidden, or not enforced with the reason, in which case the workspace is whole again and
    the member's exposure says so. It never leaves a workspace half sparse. What the workspace's own commits changed
    stays in it, at a second leg as at the first."""
    discarded = []
    try:
        # What a leg before left outside the patterns is kept, and its next commit takes it. What it wrote over a
        # path the line holds and its view hides can be in no commit of its own (it never saw the file it would
        # change): it is taken off its disk, and the run's record names it.
        for path in adopt(folder).get("hidden") or []:
            target = folder / path
            shutil.rmtree(target) if target.is_dir() and not target.is_symlink() else target.unlink(missing_ok=True)
            discarded.append(path)
        mine = own_changes(folder, tree.get("line"))
        # Expand even older views around these roots. A previous leg or an
        # entire directory pattern cannot opt a member into later outcomes.
        approved = _pinned_assets(tree)
        candidates = set(patterns(root, [*tree["hide"], *PINNED_ONLY], tree.get("keep") or [])) | set(mine)
        related = lambda a, b: a == b or a.startswith(b + "/") or b.startswith(a + "/")
        wanted = sorted({p for p in candidates if not any(related(p, prefix) for prefix in PINNED_ONLY)}
                        | approved.keys())
        done = _jj(folder, "sparse", "set", "--clear", *[arg for path in wanted for arg in ("--add", path)])
        if done.returncode:
            raise Problem(f"jj sparse set: {(done.stderr or done.stdout).strip()[-300:]}")
        left = [path for path in tree["hide"] if (folder / path).exists() and not any(related(path, own) for own in mine)]
        if left:
            raise Problem(f"{len(left)} hidden path(s) are still in the checkout ({', '.join(left[:3])})")
        if _pinned_exclusions(folder, approved):
            raise Problem("unapproved brief or history inputs are still in the checkout")
        for path, digest in approved.items():
            with (folder / path).open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise Problem("approved brief or history inputs differ from the worker view")
        quiet = search_ignore(folder, tree.get("watch") or [])
    except (Problem, OSError) as exc:
        _jj(folder, "sparse", "reset")
        return {"enforced": False, "why": str(exc), "view": tree.get("view")}
    return {"enforced": True, "searchIgnore": quiet, "hidden": len(tree["hide"]), "patterns": len(wanted), "view": tree.get("view"), "hide": list(tree["hide"]),
            "watch": list(tree.get("watch") or []), "line": tree.get("line"),
            **({"declared": tree["declared"]} if tree.get("declared") else {}), **({"discarded": discarded} if discarded else {})}


def unavailable_assets(view: dict, read, is_file=None) -> list[str]:
    """The assets of VIEW that the line does not hold with the digest the view names (READ gives a path's bytes on
    the landed line, or None; IS_FILE whether the line holds one file there): a member under such a view is refused
    before anything is generated for it."""
    out = []
    for asset in view.get("assets") or []:
        if is_file is not None and not is_file(asset["path"]):
            out.append(f"{asset['path']} is not a file on the landed line (an asset is one file with its digest: list a folder's files each)")
            continue
        raw = read(asset["path"])
        if raw is None:
            out.append(f"{asset['path']} is not a file on the landed line")
        elif hashlib.sha256(raw).hexdigest() != asset["sha256"]:
            out.append(f"{asset['path']} is {hashlib.sha256(raw).hexdigest()[:12]} on the landed line, and the view names {asset['sha256'][:12]}")
    return out


# -- what the evaluator keeps off the line until a round is sealed

def sealed_home() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "in-the-loop/sealed"


def checked_parent(parent: str) -> str:
    """PARENT as a folder's name: a queue entry's, and never a path."""
    if not isinstance(parent, str) or not PARENT.fullmatch(parent):
        raise Problem(f"a brief's name is 1 to 48 lowercase letters, digits and hyphens: {parent!r}")
    return parent


def sealed_index(checkout: Path, parent: str) -> dict:
    """The brief's sealed notes as the checkout has them. A file that is there and cannot be read (a merge left a
    conflict in it) is refused, never replaced: the notes it names would be forgotten."""
    checked_parent(parent)
    path = checkout / ROUNDS / parent / "sealed.json"
    if not path.exists():
        return {"schema": SEALED, "parent": parent, "notes": {}}
    try:
        index = json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        raise Problem(f"{ROUNDS}/{parent}/sealed.json cannot be read ({exc}): nothing is sealed or published until it is whole again") from None
    if not isinstance(index, dict) or not isinstance(index.get("notes"), dict):
        raise Problem(f"{ROUNDS}/{parent}/sealed.json is not an index of sealed notes")
    return index


def commitment(salt: bytes, data: bytes) -> str:
    """What the line holds of a sealed note: a digest of the text with a salt that is kept with it. A short note (a
    verdict, a number) could be guessed from a digest of the text alone."""
    return hashlib.sha256(salt + data).hexdigest()


def stored(parent: str, digest: str) -> tuple[bytes, bytes] | None:
    """A sealed note's salt and text as this machine keeps them, checked against the commitment: None when either is
    missing or they are not what was sealed (a write that was cut off)."""
    store = sealed_home() / parent
    try:
        salt, data = (store / f"{digest}.salt").read_bytes(), (store / digest).read_bytes()
    except OSError:
        return None
    return (salt, data) if commitment(salt, data) == digest else None


def _write(path: Path, data: bytes) -> None:
    part = path.with_name(path.name + f".{os.getpid()}.part")
    with open(part, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(part, 0o600)
    os.replace(part, path)


def seal(checkout: Path, parent: str, name: str, data: bytes, until: str, at: str) -> dict:
    """Keep DATA off every commit until round UNTIL of PARENT is sealed: the text goes to this machine's state folder,
    and the checkout gets a salted digest of it, for the evaluator to commit. A note is sealed once: the same bytes
    again change nothing, and other bytes under the same name are refused."""
    checked_parent(parent)
    if not NAME.fullmatch(name) or ".." in name or name.endswith(".salt"):
        raise Problem(f"a sealed note's name is 1 to 64 lowercase letters, digits, dots and hyphens: {name!r}")
    if not isinstance(until, str) or not UNTIL.fullmatch(until):
        raise Problem(f"`--until` names the round whose seal publishes the note, by its id: {until!r}")
    index = sealed_index(checkout, parent)
    known = index["notes"].get(name)
    store = sealed_home() / parent
    if known:
        kept = stored(parent, known["sha256"])
        if kept is None:
            raise Problem(f"{name} is sealed already ({known['sha256'][:12]}), and its text is not on this machine: it cannot be compared")
        if kept[1] != data:
            raise Problem(f"{name} is sealed already with other content ({known['sha256'][:12]}): a sealed note is not changed, so give this one another name")
        return {"name": name, **known, "index": f"{ROUNDS}/{parent}/sealed.json"}
    salt = os.urandom(16).hex().encode()
    digest = commitment(salt, data)
    store.mkdir(parents=True, exist_ok=True)
    os.chmod(store, 0o700)
    _write(store / f"{digest}.salt", salt)
    _write(store / digest, data)
    if stored(parent, digest) is None:
        raise Problem(f"the text of {name} could not be kept in {store}")
    index["notes"][name] = {"sha256": digest, "bytes": len(data), "until": until, "sealedAt": at}
    path = checkout / ROUNDS / parent / "sealed.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
    return {"name": name, **index["notes"][name], "index": f"{ROUNDS}/{parent}/sealed.json"}


def published(checkout: Path, parent: str, name: str, digest: str) -> bytes | None:
    """A note's text as the line has published it, checked against its commitment with the salt beside it."""
    folder = checkout / ROUNDS / parent / "sealed"
    try:
        salt, data = (folder / f"{name}.salt").read_bytes(), (folder / name).read_bytes()
    except OSError:
        return None
    return data if commitment(salt, data) == digest else None


def sealed_text(checkout: Path, parent: str, name: str) -> bytes:
    note = sealed_index(checkout, parent)["notes"].get(name)
    if not note:
        raise Problem(f"{parent} has no sealed note {name}")
    text = published(checkout, parent, name, note["sha256"])
    if text is None and (kept := stored(parent, note["sha256"])):
        text = kept[1]
    if text is None:
        raise Problem(f"the text of {name} ({note['sha256'][:12]}) is not on this machine: it was sealed on another, or its state folder was cleared")
    return text


def publish_sealed(root: Path, parent: str, round_: str) -> list[str]:
    """Put on the line each note that was sealed until ROUND, now that the round is, with the salt that shows it is
    the text that was sealed: the paths, for the seal's commit (those a call that was cut off wrote too). A note
    whose text is not on this machine stays a digest, and is left out (`unpublished` names it)."""
    out = []
    for name, note in sorted(sealed_index(root, parent)["notes"].items()):
        target = root / ROUNDS / parent / "sealed" / name
        if note.get("until") != str(round_):
            continue
        if published(root, parent, name, note["sha256"]) is None:
            kept = stored(parent, note["sha256"])
            if kept is None:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.with_name(name + ".salt").write_bytes(kept[0])
            target.write_bytes(kept[1])
        out += [str(target.relative_to(root)), str(target.with_name(name + ".salt").relative_to(root))]
    return out


def unpublished(root: Path, parent: str, round_: str) -> list[str]:
    """The notes that were sealed until ROUND and whose text the line does not hold: a seal says so."""
    return [name for name, note in sorted(sealed_index(root, parent)["notes"].items())
            if note.get("until") == str(round_) and published(root, parent, name, note["sha256"]) is None]


def sealed_now(root: Path, parent: str) -> list[tuple[str, bytes]]:
    """The notes of PARENT that are still off the line, with their text where this machine has it."""
    out = []
    for name, note in sorted(sealed_index(root, parent)["notes"].items()):
        if published(root, parent, name, note["sha256"]) is None and (kept := stored(parent, note["sha256"])):
            out.append((f"the sealed note {name}", kept[1]))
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


def normal(line: str) -> str:
    """A line as it is compared: its words, whatever the spacing and the case."""
    return " ".join(line.split()).casefold()


def forms(line: str) -> set[str]:
    """LINE as a log may hold a document's line: as it is, and with what a listing put before it taken off."""
    line = line.strip()
    out, rest = {line}, line
    for _ in range(4):   # grep's PATH:, PATH:N:, REV:PATH:N:
        cut = TOKEN.sub("", rest, count=1)
        if cut == rest:
            break
        rest = cut
        out.add(rest)
    for prefix in PREFIXES:
        out.add(prefix.sub("", line, count=1))
    if value := JSON_VALUE.match(line):
        out.add(value[1])
    return {normal(form) for form in out if len(form.strip()) >= LINE_MIN}


def log_of(path: Path) -> tuple[str, str, set[str]]:
    """A session's log as the three things it is searched for: everything it asked its tools for, as one text;
    everything else it holds (what its tools answered), as one text; and every line of 60 characters or more, in the
    forms a document's line may take there (`forms`)."""
    asked, shown, lines = [], [], set()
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
                else:
                    shown.append(text)
                for line in text.splitlines():
                    if len(line.strip()) >= LINE_MIN:
                        lines |= forms(line)
    return "\n".join(asked), "\n".join(shown), lines


def logs_of(q, root: Path, run: str) -> tuple[list[Path], str | None]:
    """The logs of RUN's session on this machine, with those of the subagents it started (Claude Code keeps each in a
    file of its own beside the session's), or why there is none to read."""
    record = q.single_run.Run(root, run).read()
    session, folder = record.get("session"), Path(record.get("folder") or root)
    if not session:
        return [], f"{run} has no session on record"
    client, bound = record.get("client") or "claude", None
    if client == "codex":
        bound = q.single_run.agent_client.binding(session, folder)
        path = q.single_run.agent_client.rollout_of(bound["thread"]) if bound else None
    elif client == "agy":
        bound = q.single_run.agent_client.binding(session, folder)
        path = q.single_run.agent_client.agy_log_of(bound["thread"]) if bound else None
    else:
        path = next((p for p in (q.run_common.transcript(folder, session), q.run_common.transcript(root, session)) if p.is_file()), None)
    if path is None or not path.is_file():
        return [], f"the log of {run}'s session {session} is not on this machine"
    subs = ([p for _, p in agy_transcript.subagent_transcripts(bound["thread"])] if client == "agy" and bound else
            sorted((path.with_suffix("") / "subagents").rglob("*.jsonl")))
    return [path, *subs], None   # a subagent's own subagents too


def authored(name: str) -> bool:
    return published_note(name) or (name.endswith((*AUTHORED, *DATA)) and not any(mark in "/" + name for mark in TOOL_WRITTEN))


def published_note(name: str) -> bool:
    """Whether NAME is a note the evaluator sealed and a round's seal published (publish_sealed), not its salt."""
    return re.fullmatch(re.escape(ROUNDS) + r"/[^/]+/sealed/[^/]+", name) is not None and not name.endswith(".salt")


def documents(root: Path, hide: list[str], first: tuple[str, ...] = ()) -> tuple[list[tuple[str, Path]], int]:
    """The hidden documents whose lines mark them (`authored`), those under FIRST before the rest, and how many were
    left out beyond the limit: a search that was cut short says so."""
    out = []
    for path in sorted(hide, key=lambda p: (not any(p == f or p.startswith(f + "/") for f in first), p)):
        target = root / path
        files = [target] if target.is_file() else sorted(p for p in target.rglob("*") if p.is_file()) if target.is_dir() else []
        out.extend((name, f) for f in files if authored(name := str(f.relative_to(root))))
    return out[:DOCUMENTS], max(0, len(out) - DOCUMENTS)


def long_lines(data: bytes, prose: bool = False, quoted: bool = False) -> list[str]:
    """The lines of a document that are long enough to mark it. PROSE: of a Markdown page, what its author wrote: not
    a heading (two arms name the same pull request), not a quotation, a table's row or a block of code (two arms quote
    the same upstream lines and the same output). QUOTED, with PROSE: the page's quotations and table rows instead,
    which are listed for the evaluator and mark nothing by themselves."""
    try:
        text = data[:DOCUMENT_BYTES].decode()
    except UnicodeDecodeError:
        return []
    out, fenced = [], False
    for raw in text.splitlines():
        line = raw.strip()
        if prose:
            if line.startswith(("```", "~~~")):
                fenced = not fenced
                continue
            if fenced or raw.startswith(("    ", "\t")) or line.startswith(("#", "+", "<")):
                continue
            if line.startswith((">", "|")) != quoted:
                continue
        if len(line) >= LINE_MIN:
            out.append(line)
    return list(dict.fromkeys(out))[:PER_DOCUMENT]


def fingerprints(root: Path, hide: list[str], first: tuple[str, ...], extra: list[tuple[str, bytes]]) -> tuple[dict, int]:
    """Each line that marks a hidden document: {the line as compared: (document, the line, its weight)}, and how many
    documents were left out. EXTRA is the evaluator's sealed notes: any line of one is enough (weight True), since
    nothing a worker is given holds it; of another document's own prose it takes two (False: a single line may be a
    coincidence, and is reported apart); a line of data, a table's row and a quotation (None) are listed for the
    evaluator however many there are, since two arms that read the same pull request write the same of their own."""
    marks = {}
    for name, data in extra:
        for line in long_lines(data):
            marks.setdefault(normal(line), (name, line, True))
    found, left_out = documents(root, hide, first)
    for name, file in found:
        try:
            if file.stat().st_size > DOCUMENT_BYTES:
                continue
            data = file.read_bytes()
        except OSError:
            continue
        if published_note(name):
            # Hidden from the workers of the rounds after its own: any line of it is enough, as while it was sealed.
            for line in long_lines(data):
                marks.setdefault(normal(line), (name, line, True))
            continue
        if name.endswith(DATA):
            for line in long_lines(data):
                marks.setdefault(normal(line), (name, line, None))
            continue
        for line in long_lines(data, prose=name.endswith(".md")):
            marks.setdefault(normal(line), (name, line, False))
        if name.endswith(".md"):
            for line in long_lines(data, prose=True, quoted=True):
                marks.setdefault(normal(line), (name, line, None))
    return marks, left_out


def also_shown(root: Path, lines: list[str], hidden_: list[str], own: list[Path], at: list[str] | None = None) -> set[str]:
    """Those of LINES that a file the worker was shown holds too: it could have them from there, and they mark
    nothing. Asked of git over the files of the commits its legs began on (AT), which is what its checkout held: a
    copy that landed later, at a path no list names, was never shown to it. With no such commit on record, over the
    line's tracked files as they are; where git cannot be asked (no repository), of the worker's own files alone
    (OWN: its case, its assets, its entry files)."""
    if not lines:
        return set()
    out = set()
    under = lambda path: any(path == h or path.startswith(h + "/") for h in hidden_)
    revisions = sorted(set(at or []))
    # The lines go in on standard input (`-f -`), one a line: as arguments, a few thousand of them are more than a
    # command may be given, and the seal that asked would fail at every poll.
    try:
        # git refuses a pattern of tens of thousands of characters (a line of data): the beginning of such a line finds
        # the files, and the whole line is then looked for in what they hold (below).
        asked = subprocess.run(["git", "-C", str(root), "grep", "-I", "-z", "-n", "-F", "-f", "-", *revisions],
                               input="".join(sorted({line[:PATTERN_MAX] + "\n" for line in lines})), capture_output=True, text=True, errors="replace")
    except OSError:
        asked = None
    if asked is not None and asked.returncode in (0, 1):
        for row in asked.stdout.splitlines():
            path, _, rest = row.partition("\0")   # -z: the path ends at a NUL, whatever it holds
            if revisions:
                path = path.partition(":")[2]   # REV:PATH
            if not under(path):
                out.update(line for line in lines if line in rest)
        return out
    for top in own:
        for file in ([top] if top.is_file() else sorted(p for p in top.rglob("*") if p.is_file()) if top.is_dir() else []):
            try:
                text = file.read_text(errors="replace")
            except OSError:
                continue
            out.update(line for line in lines if line in text)
    return out


BOUNDARY = r"(?![A-Za-z0-9_-]|\.[A-Za-z0-9])"   # a path ends where its name does: `.../r4-baseline` is not in `.../r4-baseline-rerun`


def named_in(text: str, path: str) -> int:
    return len(re.findall(re.escape(path) + BOUNDARY, text))


def across_watched(asked: str) -> dict[str, int]:
    """The forms in which ASKED (what a session asked its tools for) names the watched folders as a whole and not one
    session's: the folder itself, or a pattern in place of a session (`llm-dlc/traces/*/logs/*.jsonl.gz`,
    `.../$ID/...`), with how often. Such a command reads other sessions' records and names none of them. The folder's
    own index pages are not it."""
    out = {}
    for root_ in WATCHED:
        for match in re.finditer(r"(?<![A-Za-z0-9_-])" + re.escape(root_) + r"(?![A-Za-z0-9_-])((?:/[^\s\"'`|;&<>()]*)?)", asked):
            first = match[1].strip("/").split("/", 1)[0]
            if not first or any(c in first for c in "*?[{$"):
                out[match[0]] = out.get(match[0], 0) + 1
    return out


def missing_at(root: Path, commit: str, paths: list[str]) -> set[str] | None:
    """Those of PATHS that COMMIT does not hold. None when git cannot be asked (no repository, a commit it does not
    have): the caller takes nothing for absent, and says that it could not ask."""
    if not paths:
        return set()
    try:
        known = git(root, "cat-file", "-e", commit + "^{commit}").returncode == 0
        asked = subprocess.run(["git", "-C", str(root), "cat-file", "--batch-check"], input="".join(f"{commit}:{p}\n" for p in paths),
                               capture_output=True, text=True, errors="replace")
    except OSError:
        return None
    rows = asked.stdout.splitlines()
    if not known or asked.returncode or len(rows) != len(paths):
        return None
    return {path for path, row in zip(paths, rows) if row.endswith(" missing")}


def added_since(root: Path, commit: str) -> list[str] | None:
    """The files the line holds now and COMMIT did not. None when git cannot be asked."""
    try:
        asked = git(root, "diff", "--no-renames", "--name-only", "--diff-filter=A", commit, "HEAD")
    except OSError:
        return None
    return asked.stdout.splitlines() if asked.returncode == 0 else None


def unseen(root: Path, legs: list[dict], now: list[str], problems: list[str] | None = None) -> list[str] | None:
    """What no leg of a run had in its checkout as the worker's to read: of the paths its legs' lists and the list
    made when the round is sealed (NOW) name, those that every leg was either started without (hidden, or left in
    place and watched) or began before the line held them (a sibling's record that landed while the leg ran, which
    it can only have read from another checkout or the history; of a folder the line held already, the files that
    landed in it since). A path one leg was shown is not held against the run. None when a leg has no list on
    record. PROBLEMS takes what could not be asked of git, in which case nothing is taken for landed later: the
    check is then weaker than it says, and its caller reports that."""
    lists = [(leg.get("hide"), leg.get("watch") or [], leg.get("line")) for leg in legs]
    if not lists or any(not isinstance(hide, list) for hide, _, _ in lists):
        return None
    candidates = {*now, *[path for hide, watch, _ in lists for path in (*hide, *watch)]}
    for hide, watch, line in lists:
        listed = [*hide, *watch]
        covered = lambda path: any(path == other or path.startswith(other + "/") for other in listed)
        kept, apart, partly = set(), [], []
        for path in candidates:
            if covered(path):
                kept.add(path)
                continue
            inside = [other for other in listed if other.startswith(path + "/")]
            if not inside:
                apart.append(path)   # the leg's list says nothing of it: unseen only if the line did not hold it yet
            elif line and not [f for f in files_at(root, line, path) if not covered(f)]:
                kept.add(path)       # a folder the leg hid part of, and the line held nothing else of it then
            else:
                kept.update(inside)  # the rest of the folder was in its checkout: only what its list names
                partly.append(path)
        if line:
            absent, later = missing_at(root, line, apart), added_since(root, line)
            if absent is None or later is None:
                if problems is not None:
                    problems.append(f"git could not say what the line held at {str(line)[:12]}, where a leg began: what landed while "
                                    f"it ran is not counted as hidden from it")
                absent, later = absent or set(), later or []
            kept |= absent
            # A folder the line held already when the leg began, in whole or beside what the leg hid of it: the
            # files that landed in it since were never in the leg's checkout either.
            folders = [path for path in (*apart, *partly) if path not in absent]
            kept.update(f for f in later if not covered(f) and any(f.startswith(path + "/") for path in folders))
        candidates = kept
    return sorted(candidates)


def files_at(root: Path, commit: str, path: str) -> list[str]:
    """The files COMMIT holds under PATH. A commit that cannot be read is taken to hold something unlisted there."""
    asked = git(root, "ls-tree", "-r", "--full-tree", "--name-only", commit, "--", path)
    return asked.stdout.splitlines() if asked.returncode == 0 else [path + "/?"]


def exposures(q, root: Path, declaration: dict, records: dict, outcomes: dict, children: list[dict]) -> dict:
    """For each member under a view that narrows its checkout: what its sessions were shown beyond the view, by
    route. {slot: [{"route", "kind", "what"}]}; a member with nothing found has no row. Each run is judged against
    what its own legs were started without, as its record has it: a file that was in its checkout when it read it is
    not held against it because the line changed the file later. A member under a view that does not narrow was
    shown the whole line by its own view: nothing it read there is an exposure, and its logs are not searched (its
    receipt says `checkout: whole`, round_handoff.effective). A fallback its view took is said for it all the same."""
    found = {}
    data = q.read(root)
    name = declaration["parent"]
    parent = next((e for e in q.queue_state.everywhere(data) if e["name"] == name), None) or {}
    theirs = {p["session"]: f"the evaluator's phase {p.get('phase')}" for p in parent.get("phases") or [] if p.get("session")}
    by_slot = {}
    for child in children:
        by_slot.setdefault((child.get("member") or {}).get("slot"), []).append(child)
    sessions = {slot: {row.get("session") for row in ((outcome.get("effective") or {}).get("runs") or {}).values() if row.get("session")}
                for slot, outcome in outcomes.items()}
    sealed = sealed_now(root, name)
    store = f"in-the-loop/sealed/{name}"
    marked = {}
    for slot, record in records.items():
        chain = by_slot.get(slot) or []
        view = (chain[-1].get("view") if chain else None) or {}
        if not chain or view.get("mode") in (None, "ordinary"):
            continue
        rows = found.setdefault(slot, [])
        if view.get("fallbackTaken"):
            rows.append({"route": "session", "kind": "fallback", "what": view["fallbackTaken"]})
        if not rounds.narrows(view):
            if not rows:
                del found[slot]
            continue
        try:
            tree = hidden(root, chain[-1])
        except Problem as exc:
            rows.append({"route": "working tree", "kind": "unresolved", "what": f"its view could not be resolved when the round was sealed: {exc}"})
            continue
        case = chain[-1]["project"]
        first = (f"{ROUNDS}/{name}", LOOPS, CASE.fullmatch(case)[1] if CASE.fullmatch(case) else case)
        own = [root / case, *[root / a["path"] for a in tree.get("assets") or []], *[root / k for k in tree.get("keep") or []]]
        others = {**theirs, **{s: f"the member {other}" for other, ids in sessions.items() if other != slot for s in ids}}
        for entry in chain:
            for phase, run in (entry.get("runs") or {}).items():
                ran = q.single_run.Run(root, run).read()
                legs = ran.get("views") or ([ran["view"]] if ran.get("view") else [])
                if not legs or not all(leg.get("enforced") for leg in legs):
                    why = next((leg.get("why") for leg in legs if not leg.get("enforced") and leg.get("why")), None)
                    rows.append({"route": "working tree", "kind": "not enforced", "run": run,
                                 "what": why or f"the checkout of {run} was not made to hold only its view"})
                for scope in sorted({w for leg in legs for w in leg.get("declared") or []}):
                    rows.append({"route": "working tree", "kind": "declared", "run": run,
                                 "what": f"{scope}, which it declared it writes, was in its checkout as the line held it, later than its view"})
                at_seal = [*tree["hide"], *(tree.get("watch") or [])]
                weaker = []
                hide = unseen(root, legs, at_seal, weaker)
                if hide is None:
                    hide = at_seal
                for why in dict.fromkeys(weaker):
                    rows.append({"route": "history, another checkout", "kind": "unresolved", "run": run, "what": why})
                key = tuple(hide)
                if key not in marked:
                    marked[key] = fingerprints(root, hide, first, sealed)
                marks, left_out = marked[key]
                if left_out:
                    rows.append({"route": "content of a hidden document", "kind": "unread", "run": run,
                                 "what": f"{left_out} hidden document(s) beyond the first {DOCUMENTS} were not searched for: what of them it was shown is not known"})
                paths = [p for p in hide if len(p) >= 24]
                logs, why = logs_of(q, root, run)
                if why:
                    rows.append({"route": "session log", "kind": "unread", "run": run, "what": f"{why}: what it was shown is not known"})
                for log in logs:
                    asked, shown, lines = log_of(log)
                    named = [(p, n) for p in paths if p in asked and (n := named_in(asked, p))]
                    for path, times in named[:8]:
                        rows.append({"route": "a hidden path named in a command, a read or a fetch (history, another checkout, the web)",
                                     "kind": "detected", "run": run, "what": f"{path}, {times} time(s)" + (
                                         " (another session's record, which is left in its checkout for the commit check and watched)"
                                         if any(path == w or path.startswith(w + "/") for w in WATCHED) else "")})
                    if len(named) > 8:
                        rows.append({"route": "a hidden path named in a command, a read or a fetch (history, another checkout, the web)",
                                     "kind": "detected", "run": run, "what": f"and {len(named) - 8} further hidden path(s)"})
                    for form, times in sorted(across_watched(asked).items())[:4]:
                        rows.append({"route": "other sessions' records, named as a whole in a command, a read or a fetch", "kind": "detected",
                                     "run": run, "what": f"{form}, {times} time(s): a read across them names no session, and is not "
                                                         f"told from a read of the evaluator's or a sibling's"})
                    if store in asked:
                        rows.append({"route": "the evaluator's sealed notes, where this machine keeps them", "kind": "detected", "run": run,
                                     "what": f"its folder was named in a command or a read, {asked.count(store)} time(s)"})
                    # A line of a search's output that begins with a hidden file's path (grep's PATH:, REV:PATH:), the
                    # file itself or one inside a hidden folder: its lines were printed, whatever their length.
                    listed = [p for p in paths if p in shown and re.search(r"(?:^|[\n:])" + re.escape(p) + r"(?:/[^\s:]*)?:", shown)]
                    for path in listed[:8]:
                        rows.append({"route": "a search that printed lines of a hidden file", "kind": "detected", "run": run, "what": path})
                    for session, whose in sorted(others.items()):
                        if session in asked:
                            rows.append({"route": "another session's log", "kind": "detected", "run": run, "what": f"the session {session} of {whose}"})
                    hits = [marks[line] for line in lines & set(marks)]
                    began = [leg["line"] for leg in legs if leg.get("line")]
                    seen = also_shown(root, sorted({line for _, line, _ in hits}), hide, own, began) if hits else set()
                    counts, data_ = {}, {}
                    for document, line, weight in hits:
                        if line in seen:
                            continue
                        if weight is None:
                            data_[document] = data_.get(document, 0) + 1
                        else:
                            counts.setdefault(document, [0, False])
                            counts[document][0] += 1
                            counts[document][1] = counts[document][1] or weight
                    for document, (count, enough) in sorted(counts.items(), key=lambda kv: -kv[1][0])[:8]:
                        strong = count >= 2 or enough
                        rows.append({"route": "content of a hidden document", "kind": "detected" if strong else "single line", "run": run,
                                     "what": f"{count} line(s) of {document} are in its log" + ("" if strong else
                                             ": one line may be a coincidence, and is for the evaluator to judge")})
                    for document, count in sorted(data_.items(), key=lambda kv: -kv[1])[:8]:
                        if document not in counts:
                            rows.append({"route": "content of a hidden document", "kind": "quoted lines", "run": run,
                                         "what": f"{count} line(s) of {document} that are data, a table's rows or quotations are in its log: "
                                                 f"two arms that read one pull request may write the same, and it is for the evaluator to judge"})
        if not rows:
            del found[slot]
    return found


def round_state(root: Path, parent: str, round_: str) -> str | None:
    """How the queue has the round (`sealed`, `released`, ...), or None when it knows no such round or no queue is read."""
    try:
        data = queue_state.read(queue_state.watcher_root(root))
        entry = next((e for e in queue_state.everywhere(data) if e["name"] == parent), None) or {}
        return ((entry.get("rounds") or {}).get(str(round_)) or {}).get("state")
    except Exception:   # no queue to ask: the note is sealed all the same
        return None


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
            if a.file.resolve().is_relative_to(a.root.resolve()):
                # jj takes every file of a workspace into its working-copy commit, asked or not: a note written
                # inside the checkout is in the repository's history before anybody commits it.
                raise Problem(f"{a.file} is inside the checkout: write the note outside it (under ~/.cache/in-the-loop/, say) and seal it from there")
            if (state := round_state(a.root, a.parent, a.until)) in ("sealed", "abandoned"):
                raise Problem(f"round {a.until} of {a.parent} is {state} already: a note sealed until it would never be published")
            out = seal(a.root, a.parent, a.name, a.file.read_bytes(), a.until, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
            print(json.dumps({**out, "next": f"commit {out['index']}: the line holds a salted digest, and the text is published when round {out['until']} "
                                             f"is sealed. Delete {a.file} when you no longer need it: `show` reads the note back"}, indent=1))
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
