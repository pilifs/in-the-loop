#!/usr/bin/env python3
"""A result that might be a security problem waits here, outside Git, until a person has looked at it.

While a case waits, the writer takes no commit that holds it, a push takes nothing of the case or its jobs' results, and no
session log is uploaded, since any of them may describe it. What refuses names only its number: whatever an agent reads
ends up in that agent's log.

    python3 llm-dlc/tools/held_results.py show                  what waits
    python3 llm-dlc/tools/held_results.py show H1               who saw it, and after Enter why it waits
    python3 llm-dlc/tools/held_results.py show H1 --impact      also show affected paths and records locally
    python3 llm-dlc/tools/held_results.py clear H1 --why TEXT   it is no security problem: everything goes on
    python3 llm-dlc/tools/held_results.py keep H1 --why TEXT    it stays on this machine, and so do its sessions' logs

These are a person's, in their private terminal. An agent stops a case with `python3 factory result hold CASE --why TEXT`.

A push also waits for an answer to each new finding, and to each claim that a job found false on the current code. Such a result is
on the line hours before its author's files, and an experiment has no review that could hold the answer. So these answers are
kept here too (`python3 factory result answer`), and a judgment gives its own.
"""
from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import fcntl
import functools
import itertools
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from factory.base import person  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
from cache_files import atomic_write  # noqa: E402
import experiment_results  # noqa: E402
import git_objects  # noqa: E402

SCHEMA = "held-result/v1"
JUDGMENT_SCHEMA = "judgments/v1"
WAITS, CLEARED, KEPT = "waits", "cleared", "kept"
FIELDS = {"schema", "id", "repository", "case", "why", "by", "at", "sessions", "state", "decided"}
TOOL = "python3 llm-dlc/tools/held_results.py"
HOLD = "python3 factory result hold CASE --why TEXT"
ANSWER = "python3 factory result answer"
# Which change is compared, and nothing about what was found. So a brief can land while one of its cases waits.
PINS = {"comparison.json", "routing.json", "handoff.json"}
JUDGMENTS, CANDIDATES = "verification/review-candidates.json", "verification/review-candidates.md"
REVIEW = re.compile(r"verification/projects/.+/review\.json")
RESULT = re.compile(r"verification/results/.+/result\.json")
# A job's own folder, and that of one whose result is only staged: below its day, where the collect will put it (verification/layout.py).
JOB = re.compile(r"(verification/results/(?:(?:\d{4}/\d\d/\d\d|undated)/)?(?!\d{4}/|undated/)[^/]+)/.+")
STAGED = re.compile(r"verification/results/(\d{4})/(\d\d)/(\d\d)/(\1\2\3-[^/]+)")
JUDGED = re.compile(r"verification/(projects|noticed)/.+/judgments\.json")
MEASURED = re.compile(r"(?:assessments/[^/]+/)?(?:callers/[^/]+/)?runs/[^/]+/.+")
# Judged as our own doing, so there is nothing in the project that somebody could use.
OURS = {"wrong-prediction": "no: our own claim was wrong, not the program", "own-setup": "no: our own setup caused it, not the program"}
QUESTION = "Could somebody use this to harm people who use the project?"
THINK = (f"{QUESTION} Think of input from outside that skips a check, reads or writes what it should not, mixes up users, or "
         f"makes the program hang or run out of memory.")
DOUBT = f"If you cannot rule it out, write nothing about it and stop the case: {HOLD}"
ASK = f'{THINK} If not, add "attack": "no: REASON" to it. {DOUBT}'


def answered(value) -> bool:
    """Whether VALUE says no and gives a reason. Nothing else may be written down: a maybe is held instead."""
    return isinstance(value, str) and bool(re.match(r"no\b\W+\w+(\W+\w+){2,}", value.strip(), re.I))


def predicted(plan) -> list[dict]:
    """The claims of PLAN that predict a defect."""
    return [claim for claim in plan.get("claims") or [] if str(claim.get("role")).strip().lower() == "remaining defect"]


def owed(plan) -> list[str]:
    """The predicted defects of PLAN that nobody has answered the question for."""
    return [str(claim.get("id")) for claim in predicted(plan) if not answered(claim.get("attack"))]


def _judgment_answers(finding, judgments):
    """A short judgment speaks only for the observation checked by result judge."""
    match = judgments.get(finding["claim"])
    observed = finding.get("observedSha256")
    return bool(match and observed and match.get("seen") == observed[:12]
                and (answered(match.get("attack")) or match.get("outcome") in OURS))


def unanswered(reviews, leaving, public) -> dict[str, list[str]]:
    """The new findings without an answer, by review. REVIEWS are pairs of a path and its content. LEAVING and PUBLIC read
    another file as the push would leave it and as everyone can already read it, or give None."""
    known = set(re.findall(r"RC-[0-9a-f]{10}", (public(CANDIDATES) or b"").decode()))
    judged = json.loads(leaving(JUDGMENTS) or b"{}").get("decisions", {})
    judged = {key for key, row in judged.items() if answered(((row.get("assessments") or [{}])[-1].get("proposal") or {}).get("attack"))}
    answered_ids = known | judged
    found = {}
    for path, data in reviews:
        review = json.loads(data)
        new = [row for row in review.get("findings") or [] if row.get("kind") != "question" and row["id"] not in answered_ids]
        if not new:
            continue
        beside = lambda name: json.loads(leaving(path.removesuffix("review.json") + name) or b"{}")
        said = {claim.get("id") for claim in beside("plan.json").get("claims") or [] if answered(claim.get("attack"))}
        after = {}
        document = beside("judgments.json")
        if document.get("schema") == JUDGMENT_SCHEMA and document.get("by") and document.get("on"):
            for judgment in document.get("results") or []:
                claim = judgment.get("claim")
                after[claim] = judgment if claim not in after else None
        # The plan answered for the behaviour it predicted. Another one needs an answer that was given after the proof.
        new = [row for row in new if not _judgment_answers(row, after) and (
            row["claim"] not in said or row["kind"] != "remaining-defect" or row["shape"] == "not-as-predicted")]
        if new:
            found.setdefault(path, []).extend(row["claim"] for row in new if row["claim"] not in found.get(path, []))
    return found


def home() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "in-the-loop/held"


def repository(root) -> str:
    """The repository behind a checkout. Every jj workspace of it gives the same answer."""
    root = Path(root).resolve()
    link = root / ".jj/repo"
    if link.is_file():  # a further workspace names the first one's
        return str((link.parent / link.read_text().strip()).resolve().parents[1])
    return str(root)


def _read(folder: Path) -> dict:
    row = json.loads((folder / "hold.json").read_text())
    return checked_hold(folder, row)


def checked_hold(folder: Path, row: dict) -> dict:
    """Share the hold format with bounded local readers."""
    if (not isinstance(row, dict) or set(row) != FIELDS or row["schema"] != SCHEMA
            or row["id"] != folder.name or not re.fullmatch(r"H[1-9][0-9]*", folder.name)
            or row["state"] not in (WAITS, CLEARED, KEPT)):
        raise ValueError("invalid hold")
    # Validate the fields used to select the repository, case and sessions before filtering by them.
    case, repo, sessions, decision = row["case"], row["repository"], row["sessions"], row["decided"]
    if (not isinstance(repo, str) or not Path(repo).is_absolute() or str(Path(repo)) != repo or ".." in Path(repo).parts
            or not isinstance(case, str) or "/" not in case or Path(case).is_absolute()
            or str(Path(case)) != case or ".." in Path(case).parts
            or not isinstance(sessions, list) or not all(isinstance(s, str) and s for s in sessions)):
        raise ValueError("invalid hold scope")
    if row["state"] == WAITS:
        if decision is not None:
            raise ValueError("unexpected decision")
    elif (not isinstance(decision, dict) or not all(isinstance(decision.get(k), str) and decision[k].strip() for k in ("why", "at"))
          or not isinstance(decision.get("mayGo", []), list) or not all(isinstance(p, str) and p for p in decision.get("mayGo", []))):
        raise ValueError("missing decision")
    return row


def holds(root) -> list[dict]:
    """Every case held for ROOT's repository, in order. One that cannot be read is an error, so that nothing slips past it."""
    found, mine = [], repository(root)
    try:
        try:
            folders = [p for p in home().iterdir() if p.name.startswith("H")]
        except FileNotFoundError:
            return []
        for folder in sorted(folders, key=lambda p: int(p.name[1:])):
            row = _read(folder)
            if row["repository"] == mine:
                found.append(row)
    except (OSError, ValueError, TypeError):
        raise Problem("cannot read the held results. Nothing leaves this machine until a person has repaired them") from None
    return found


def waiting(root) -> list[dict]:
    return [row for row in holds(root) if row["state"] == WAITS]


def _named(rows) -> str:
    return " and ".join(row["id"] for row in rows)


def _part(path: str, case: str) -> str | None:
    """PATH as the held CASE names it, or None when it lies outside. The case's own registration only says which change is
    compared. public/comparison.json has the questions and their input, so it counts."""
    if path == case:
        return "."
    rest = path.removeprefix(case + "/")
    return None if rest == path or rest in PINS else rest


def _let_go(part: str, row) -> bool:
    """Whether the person who kept the case said that this part of it may leave."""
    named = (row["decided"] or {}).get("mayGo", []) if row["state"] == KEPT else []
    return any(part == one or part.startswith(one + "/") for one in named)


STOPPED = "it holds something of a case that waits for a person or stays private"


def turned_away(reason) -> bool:
    """writer_checks separates independent problems with ' | '. Only a hold alone permits a new selection."""
    return isinstance(reason, str) and reason.startswith(f"candidate refused: {STOPPED} (H") and " | " not in reason


def _blocks(row, path, free):
    part = _part(path, row["case"])
    return bool(part and not free(part) and not _let_go(part, row))


def _stopped(rows, paths, free=lambda part: False) -> list[str]:
    """Why files at PATHS may not go on: they belong to a held case, and are neither FREE nor let go by a person."""
    held = [row for row in rows if row["state"] != CLEARED and any(_blocks(row, path, free) for path in paths)]
    return [f"{STOPPED} ({_named(held)}). Only a person can let it go: "
            f"{TOOL} show {held[0]['id']}"] if held else []


def reasons(check):
    """A check that lists why something may not go on, and lists nothing when it may. Holds nobody can read are a reason."""
    @functools.wraps(check)
    def asked(*args):
        try:
            return check(*args)
        except Problem as error:
            return [str(error)]
    return asked


def landing_stops(rows, paths):
    """The local rule for one snapshot of holds. Kept results have fewer exceptions than waiting results."""
    kept = _stopped([row for row in rows if row["state"] == KEPT], paths)
    return kept or _stopped(rows, [path for path in paths if not path.startswith(experiment_results.FOLDER)], free=MEASURED.fullmatch)


@reasons
def before_landing(root, paths) -> list[str]:
    """Why a commit with files at PATHS may not reach the line. It names the hold, never the case or the reason. What a job
    measured may, and so may all of an experiment: the collector puts every result there at once, and refusing one would keep
    the others waiting."""
    return landing_stops(holds(root), paths)


@reasons
def before_a_push(root, places, contents, leaving, public) -> list[str]:
    """Why what would leave may not. PLACES are (id, path), CONTENTS gives the bytes of some of them in order, and
    LEAVING and PUBLIC read a file as in `unanswered`."""
    active = [row for row in holds(root) if row["state"] != CLEARED]
    if problems := _stopped(active, [path for _, path in places]):
        return problems
    reviews = [place for place in places if REVIEW.fullmatch(place[1])]
    judged = [place for place in places if JUDGED.fullmatch(place[1])]
    try:
        for data in contents([place for place in places if active and RESULT.fullmatch(place[1])]):
            if problems := _in_record(active, data):
                return problems
        missing = unanswered(zip((path for _, path in reviews), contents(reviews), strict=True), leaving, public) if reviews else {}
        # What somebody noticed beside the claims is in no review.
        for (_, path), data in zip(judged, contents(judged) if judged else (), strict=True):
            if silent := [str(item.get("name")) for item in json.loads(data).get("noticed") or [] if not answered(item.get("attack"))]:
                missing.setdefault(path, []).extend(silent)
        unsaid = _from_jobs(root, places, contents)
    except (ValueError, KeyError, TypeError, AttributeError):
        return ["could not read an outgoing job result, a review or its answers. Check them before trying again"]
    return [f"{path}: nobody has answered for {', '.join(claims)}. Record a judgment with its answer first "
            f"(llm-dlc/finding-confirmation.md). {ASK}" for path, claims in missing.items()] + [
        f"{folder}: nobody has answered for {' '.join(map(shlex.quote, claims))}. {THINK} If not, "
        f"{'judge the case or ' if folder.startswith('verification/projects/') else ''}say so for each: "
        f'{ANSWER} {folder.removeprefix(experiment_results.FOLDER)} CLAIM... --why "no: REASON". If it asks again after that, add --earlier. {DOUBT}'
        for folder, claims in unsaid.items()]


def _from_jobs(root, places, contents) -> dict[str, list[str]]:
    """What the results of experiments, cases and examples say is false, and nobody has answered for."""
    inside = [place for place in places if experiment_results.PLACE.fullmatch(place[1])]
    if not inside:
        return {}
    text = [place for place in inside if place[1].endswith((".json", ".jsonl"))]
    files = [(path, b"") for _, path in inside] + list(zip((path for _, path in text), contents(text), strict=True))
    records, jobs = [place for place in places if experiment_results.RECORD.fullmatch(place[1])], []
    for (_, path), data in zip(records, contents(records), strict=True):
        try:
            jobs.append(json.loads(data))
        except ValueError:
            raise Problem(f"cannot read the job's record {path}, so nobody knows what it found. Repair it before trying again") from None
    known = answers(root)
    return experiment_results.unanswered(experiment_results.false_claims(files, jobs, known), known, _same_claim(root))


# Where the author of a folder says what a claim is, and the code that it is about.
REGISTERED = re.compile(r"(?:plan|registration)[\w.-]*\.json|(?:public/)?comparison\.json|schedule-cover\.json|claims/[\w.-]+\.json")
CODE = (".java", ".kt", ".kts", ".groovy", ".gradle", ".scala", ".tla", ".cfg", ".lean")


def _same_claim(root):
    """Whether a claim says at one commit what it said at another: what its folder registers for it is the same, and so is all the code
    that was there. Of a claim that isn't registered nobody knows."""
    git = functools.partial(git_objects.git, Path(repository(root)))

    def look(commit, folder) -> tuple[list, set]:
        rows = git("ls-tree", "-r", "-z", commit, "--", folder).stdout.decode(errors="replace").split("\0")
        files, said = {path: about.split()[2] for about, _, path in (row.partition("\t") for row in rows if row) if "/runs/" not in path}, []
        for path in sorted(files):
            if REGISTERED.fullmatch(path.removeprefix(folder + "/")):
                with contextlib.suppress(ValueError):
                    said.append(json.loads(git_objects.read(git, "blob", files[path]).stdout))
        return said, {(path, oid) for path, oid in files.items() if path.endswith(CODE)}

    @functools.cache
    def at(commit, folder) -> tuple[list, set]:
        said, code = look(commit, folder)
        routes = [plan["route"] for plan in said if isinstance(plan, dict) and isinstance(plan.get("route"), dict)]
        for asset in sorted({route["asset"] for route in routes if isinstance(route.get("asset"), str)}):
            more = look(commit, asset)  # a plan can name a program that lies elsewhere, with its questions
            said, code = said + more[0], code | more[1]
        return said, code

    @functools.cache
    def entry(commit, folder, name) -> list:
        """Each part of a name can be registered, as in A1/java-21, and so can the whole. A file's name says nothing about a claim."""
        parts = [name] if name.endswith((".json", ".jsonl")) else dict.fromkeys((name, *name.split("/")))
        return [experiment_results.stated(at(commit, folder)[0], part) for part in parts]

    def same(folder, name, then, now) -> bool:
        said = entry(then, folder, name)
        return any(said) and said == entry(now, folder, name) and at(then, folder)[1] <= at(now, folder)[1]
    return same


def _record_stops(rows, data: bytes):
    """A job's own record repeats what its program said, so it leaves with the files it brought back or not at all."""
    # Most jobs mention no held case. A JSON escape can hide a path from a raw byte search.
    if b"\\/" not in data and b"\\u" not in data and not any(row["case"].encode() in data for row in rows):
        return
    record = json.loads(data)
    text = json.dumps(record, ensure_ascii=False)
    for row in rows:
        # A sibling assessment such as follow-up-2 must remain independent of follow-up.
        if re.search(re.escape(row["case"]) + r"(?![\w.-])", text):
            brought = [output["path"] for output in record.get("outputs") or [] if _part(output["path"], row["case"])]
            if problems := _stopped([row], brought or [f"{row['case']}/runs/{record['id']}"]):
                yield row, problems


def _in_record(rows, data: bytes) -> list[str]:
    # Preserve the checkpoint's first refusal. The diagnostic also needs the other affected holds.
    return next((problems for _, problems in _record_stops(rows, data)), [])


@reasons
def before_a_job(root, case, plan) -> list[str]:
    """Why no job may run for CASE with this PLAN: it waits, or a predicted defect has no answer."""
    stopped = [row for row in holds(root) if row["state"] != CLEARED and _part(str(case), row["case"])]
    missing = owed(plan)
    return ([f"this case waits for a person or stays private ({_named(stopped)}). Go on with another one"] if stopped else
            [f"{', '.join(missing)}: {ASK}"] if missing else [])


@reasons
def before_an_upload(root, session) -> list[str]:
    """Why this session's log may not be uploaded now."""
    rows = holds(root)
    open_ = [row for row in rows if row["state"] == WAITS]
    kept = [row for row in rows if row["state"] == KEPT and session in row["sessions"]]
    return ([f"no session log is uploaded while a case waits for a person's look ({_named(open_)})"] if open_ else
            [f"this session's log stays on this machine ({_named(kept)})"] if kept else [])


def answers(root) -> dict[str, dict[str, set[str]]]:
    """The claims in each folder for which somebody said that nobody can use them, each with the commits whose results had called it
    false by then. A line that can't be read counts for nothing, so its claims are asked about again."""
    found, mine = {}, repository(root)
    try:
        lines = (home() / "answers.jsonl").read_text(errors="replace").splitlines()
    except OSError:
        return {}
    for line in lines:
        try:
            row = json.loads(line)
            folder, claims = row["folder"], {claim: set(commits) for claim, commits in row["claims"].items()}
            if row["repository"] == mine:
                for claim, commits in claims.items():
                    found.setdefault(folder, {}).setdefault(claim, set()).update(commits)
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    return found


def folder_of(text) -> str:
    """The folder that an experiment's name or a path stands for."""
    folder = text.rstrip("/") if "/" in text.rstrip("/") else experiment_results.FOLDER + text.rstrip("/")
    place = experiment_results.PLACE.fullmatch(f"{folder}/file")
    if not place or place[1] != folder:
        raise Problem(f"name an experiment by its folder in {experiment_results.FOLDER}, or give the whole folder of a case or an example")
    return folder


def _results(root, folder) -> tuple[list, list]:
    """The files in FOLDER, here and in the main checkout, and the records of the jobs that wrote there. The main checkout has them."""
    main, files, jobs = Path(repository(root)), [], []
    for top in {Path(root).resolve(), main}:
        for place in (top / folder, *top.glob(f"verification/results/*/*/*/*/outputs/{folder}")):
            files += [(path.relative_to(top).as_posix(), path.read_bytes() if path.suffix in (".json", ".jsonl") else b"")
                      for path in place.rglob("*") if path.is_file()]
    for path in main.glob("verification/results/*/*/*/*/result.json"):
        if f"{folder}/".encode() in (data := path.read_bytes()):
            with contextlib.suppress(ValueError):  # the push reads the whole one in Git
                jobs.append(json.loads(data))
    return files, jobs


def asked(root, folder) -> list[str] | None:
    """What a push would ask about FOLDER now. None if it has no results here."""
    (files, jobs), known = _results(root, folder), answers(root)
    found = experiment_results.false_claims(files, jobs, known)
    return experiment_results.unanswered(found, known, _same_claim(root)).get(folder, []) if files else None


def answer(root, folder, claims, why, *, earlier=False, by=None) -> dict:
    """Say WHY nobody can use these false CLAIMS in FOLDER to harm people. It holds for every job that repeats them unchanged. An answer
    given before the result would say nothing, so each name must be false in a result here. EARLIER covers all that has returned: a
    push also publishes results that another job has replaced since, and asks."""
    folder, found = folder_of(folder), {}
    files, jobs = _results(root, folder)
    false = experiment_results.false_claims(files, jobs, answers(root)).get(folder, {})
    if (unknown := sorted(set(claims) - set(false))) and not earlier:
        raise Problem(f"no result here calls these false: {shlex.join(unknown)}. Check their names. If a push asked about them all the same, "
                      f"add --earlier")
    for claim in sorted(set(claims)):
        found[claim] = false.get(claim, set()) | ({experiment_results.source(job) for job in jobs} if earlier else set())
    return _note(root, folder, found, why, by=by)


def judged(root, folder, attacks) -> None:
    """A judgment answers for its claim too, so no push asks a second time. ATTACKS has for each judged claim why nobody can use it,
    and the job that it speaks about. What can't be noted here, the push asks after all."""
    with contextlib.suppress(Problem):
        open_, commits = set(asked(root, folder) or ()), {job["id"]: experiment_results.source(job) for job in _results(root, folder)[1]}
        for claim, (why, job) in attacks.items():
            if claim in open_ and job in commits:
                _note(root, folder, {claim: {commits[job]}}, why)


def _note(root, folder, claims, why, *, by=None) -> dict:
    if not answered(why):
        raise Problem(f'say no and why, as in --why "no: the caller gets its own data back". {THINK} {DOUBT}')
    row = {"repository": repository(root), "folder": folder, "claims": {claim: sorted(commits) for claim, commits in claims.items()},
           "why": why.strip(), "by": by or person.session(), "at": now()}
    try:
        home().mkdir(mode=0o700, parents=True, exist_ok=True)
        with open(os.open(home() / "answers.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            file.write("\n" + json.dumps(row, ensure_ascii=False) + "\n")  # a line that somebody broke off before it ends here
    except OSError:
        raise Problem("cannot note the answer on this machine") from None
    return row


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write(folder: Path, row) -> dict:
    atomic_write(folder / "hold.json", json.dumps(row, ensure_ascii=False, indent=1) + "\n", private=True)
    return row


# The separator written by _update. A note may itself span several paragraphs.
ADDITION = re.compile(r"\n\nAdded \d{4}-\d{2}-\d{2}T\S+ by [^\n]+:\n")


def _update(previous, sessions, decision=None, more="", by=None):
    """Serialize decisions, new reporting sessions and what they add to the reason, so that none overwrites another. MORE goes into
    the reason itself: a workspace on older code takes a hold with a new field for damaged, and then stops everything."""
    folder = home() / previous["id"]
    try:
        with (folder / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            current = _read(folder)
            if current["repository"] != previous["repository"] or current["case"] != previous["case"]:
                raise ValueError("changed hold")
            added = False
            if decision:
                current.update(decision)
            elif current["state"] == CLEARED:
                return current
            elif more and more not in ADDITION.split(current["why"]):
                current["why"] += f"\n\nAdded {now()} by {by}:\n{more}"
                added = True
            if decision or added or not set(sessions).issubset(current["sessions"]):
                current["sessions"] = sorted({*current["sessions"], *sessions})
                _write(folder, current)
            # Only the locked read tells which caller added it. Keep the reply flag out of the shared record.
            return current if decision else {**current, "added": added}
    except (OSError, ValueError, TypeError):
        raise Problem(f"cannot update {previous['id']}. Ask a person to check the held results") from None


def add(root, case, why, *, by=None, sessions=None) -> dict:
    """Stop CASE, a file or folder of this checkout. Its content is copied, so that it can leave the workspace. For a case that is held
    already, WHY is added to the reason, and `added` in the answer says whether it was new."""
    root = Path(root).resolve()
    source = (root / case).resolve()
    name = source.relative_to(root).as_posix() if source.is_relative_to(root) else ""
    if inside := JOB.fullmatch(name):    # its record, its row in the index and the commit message tell of each file in it
        name, source = inside[1], root / inside[1]
    why, by = why.strip(), by or person.session()
    if not why:
        raise Problem("say why it might be a security problem. Only a person reads it")
    own = next((os.environ[mark] for mark, _ in person.SESSIONS if os.environ.get(mark)), None)
    sessions = sorted(set(filter(None, sessions if sessions is not None else [own])))

    def join():
        for old in holds(root):
            if old["case"] == name and old["state"] != CLEARED:
                updated = _update(old, sessions, more=why, by=by)
                if updated["state"] != CLEARED:
                    return updated

    # Once the copy is held, a session can still join after the source leaves the workspace.
    if joined := join():
        return joined
    # What a job brought back is in the main checkout first, and in its author's workspace later. Before that it is staged, and only a
    # name that will be its folder's may stand for it: any other would hold nothing.
    main = Path(repository(root))
    places = [source, main / name]
    if (job := STAGED.fullmatch(name)) and not (main / f"verification/jobs/{job[4]}.json").exists():
        places.append(main / "verification/.state/results" / job[4])
    source = next((place for place in places if place.exists()), None)
    if name.count("/") < 1 or not source:
        raise Problem("name the case's folder, as it lies in this checkout. What a job brought back that did not pass is in the "
                      "job's own folder, verification/results/YEAR/MONTH/DAY/JOB")
    row = {"schema": SCHEMA, "repository": str(main), "case": name, "why": why, "by": by,
           "at": now(), "sessions": sessions, "state": WAITS, "decided": None}
    try:
        home().mkdir(mode=0o700, parents=True, exist_ok=True)
        # The hold appears whole or not at all: under its number only once its content is there.
        with tempfile.TemporaryDirectory(prefix=".new-", dir=home()) as folder:
            new = Path(folder) / "hold"
            new.mkdir(mode=0o700)
            shutil.copytree(source, new / "case", symlinks=True) if source.is_dir() else shutil.copy2(source, new / "case")
            for number in itertools.count(max((int(p.name[1:]) for p in home().glob("H*")), default=0) + 1):
                # Another session may have held the same case during the copy or won the previous number.
                if joined := join():
                    return joined
                row["id"] = f"H{number}"
                _write(new, row)
                try:
                    new.rename(home() / row["id"])
                    return row
                except OSError:
                    if not (home() / row["id"]).exists():  # otherwise another agent took this number just now
                        raise
    except OSError:
        raise Problem("cannot hold it here. Leave the case uncommitted, and tell the watcher only that it has to wait for a person") from None


def _find(root, ident) -> dict:
    row = next((row for row in holds(root) if row["id"].lower() == ident.lower()), None)
    if not row:
        raise Problem(f"there is no held case {ident}")
    return row


def decide(root, ident, state, why, sessions=(), may_go=()) -> dict:
    """A person's word on a held case. It can be changed: `keep` after `clear` stops what has not left yet. MAY_GO names the
    files or folders of a kept case that may leave all the same."""
    if not person.at_terminal():
        raise Problem("only a person at their own terminal decides this")
    row = _find(root, ident)
    if not why.strip():
        raise Problem("say why, for your own record. It stays on this machine")
    parts = [os.path.normpath(part.removeprefix(row["case"] + "/")) for part in may_go]
    if any(part.startswith(("/", "..")) or part == "." for part in parts):
        raise Problem("name files or folders inside the case, such as runs")
    return _update(row, sessions, {"state": state, "decided": {"at": now(), "by": person.actor(), "why": why.strip(), **({"mayGo": sorted(set(parts))} if parts else {})}})


def described(row) -> list[str]:
    """What waits, without the reason. A window that agents read may show it."""
    state = {WAITS: "waits", CLEARED: "was cleared", KEPT: "stays private"}[row["state"]]
    lines = [f"{row['id']}  {state} since {(row['decided'] or row)['at']}", f"  case    {row['case']}",
             f"  seen by {', '.join(row['sessions']) or 'no session that is known'}"]
    if row["state"] == WAITS:
        lines.append("  waits   the landing of this case, each push with something of it, and the upload of every session's log")
    if row["state"] == KEPT:
        lines.append(f"  may go  {', '.join(row['decided'].get('mayGo', [])) or 'nothing'}")
    return lines


def reason(row) -> list[str]:
    """Why it is held, and what each choice does. For a person's private terminal only."""
    copy = home() / row["id"] / "case"
    try:
        comparison = json.loads((copy / "comparison.json").read_text())
        url = comparison.get("url") if isinstance(comparison, dict) else None
    except (OSError, ValueError):
        url = None
    lines = [*([f"  change  {url}"] if url else []), f"  copy    {copy}", f"  by      {row['by']}",
             "  why     " + row["why"].replace("\n", "\n          ")]
    if row["decided"]:
        lines.append(f"  you     {row['decided']['why']}")
    if row["state"] != CLEARED:
        lines += ["", f"  It is no security problem:  {TOOL} clear {row['id']} --why TEXT",
                  "    The case can land. The logs of all sessions that saw it can be uploaded, with the reason if it is in them.",
                  f"  Keep it private:  {TOOL} keep {row['id']} --why TEXT",
                  "    The case and the logs of the sessions listed above stay on this machine. Name every other session that saw it with",
                  "    --session, such as the reviewer's and the watcher's. --may-go runs lets these files of the case go all the same."]
    return lines


def show(row, impact=()) -> int:
    """The reason comes only after an answer, because agents can read a normal window."""
    print("\n".join([*described(row), *impact]))
    print("\nThe reason comes next. Other agents can read a normal window, and what they read ends up in their logs.\n"
          "Go on only in your private terminal.")
    try:
        confirmed = input("Press Enter alone to show the reason. Ctrl+C or any other answer stops. ") == ""
    except (KeyboardInterrupt, EOFError):
        confirmed = False
    if not confirmed:
        print("\nStopped. The reason was not shown.")
        return 1
    print("\n".join(reason(row)))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("show", "clear", "keep"))
    parser.add_argument("id", nargs="?")
    parser.add_argument("--impact", action="store_true", help="show ID: include private local checkpoint details")
    parser.add_argument("--why", default="")
    parser.add_argument("--session", action="append", default=[], help="keep: another session that saw it, such as the reviewer's or the watcher's")
    parser.add_argument("--may-go", action="append", default=[], metavar="PATH", help="keep: a file or folder of the case that may be published all the same")
    args = parser.parse_args(argv)
    try:
        if not person.at_terminal():
            raise Problem("only a person at their own terminal can do this")
        if args.impact:
            if args.action != "show" or not args.id:
                raise Problem("--impact requires show and a hold number")
            print("This shows private paths, records and session names. Use a private terminal.")
            try:
                if input("Press Enter alone to inspect the impact. Anything else stops. "):
                    return 1
            except (EOFError, KeyboardInterrupt):
                return 1
            import hold_impact
            return show(*hold_impact.private_impact(ROOT, args.id))
        if args.action == "show":
            if args.id:
                return show(_find(ROOT, args.id))
            print("\n".join(f"{row['id']}  {row['at']}  {row['case']}" for row in waiting(ROOT)) or "nothing waits")
        elif not args.id:
            raise Problem(f"say which one, as in {TOOL} {args.action} H1 --why TEXT")
        elif args.action == "clear":
            row = decide(ROOT, args.id, CLEARED, args.why)
            print(f"{row['id']} is cleared. Its case can land, and logs are uploaded again as before.")
        else:
            row = decide(ROOT, args.id, KEPT, args.why, args.session, args.may_go)
            print(f"{row['id']} stays private: its case can't land or be pushed, and these sessions' logs are never uploaded:")
            print("\n".join(f"  {name}" for name in row["sessions"]) or "  none")
            print("Name the others that saw it with --session: the reviewer's and the watcher's, for example.")
            if not row["decided"].get("mayGo"):
                print("The line holds what its jobs measured as soon as they have finished, and then no push goes out. Look at the case's runs folder. "
                      "If it may be published, decide again with --may-go runs.")
    except Problem as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
