#!/usr/bin/env python3
"""A result that might be a security problem waits here, outside Git, until a person has looked at it.

While a case waits, the writer takes no commit that holds it, a push takes neither the case nor its jobs' results, and no
session log is uploaded, since any of them may describe it. What refuses names only its number: whatever an agent reads
ends up in that agent's log.

    python3 llm-dlc/tools/held_results.py show                  what waits, and why
    python3 llm-dlc/tools/held_results.py clear H1 --why TEXT   it is no security problem: everything goes on
    python3 llm-dlc/tools/held_results.py keep H1 --why TEXT    it stays on this machine, and so do its sessions' logs

These are a person's, at their own terminal. An agent stops a case with `python3 factory result hold CASE --why TEXT`.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import functools
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from factory.base import person  # noqa: E402
from factory.base.problem import Problem  # noqa: E402
from cache_files import atomic_write  # noqa: E402

SCHEMA = "held-result/v1"
WAITS, CLEARED, KEPT = "waits", "cleared", "kept"
FIELDS = {"schema", "id", "repository", "case", "why", "by", "at", "sessions", "state", "decided"}
TOOL = "python3 llm-dlc/tools/held_results.py"
HOLD = "python3 factory result hold CASE --why TEXT"
# Which change is compared, and nothing about what was found. So a brief can land while one of its cases waits.
PINS = {"comparison.json", "routing.json", "handoff.json"}
JUDGMENTS, CANDIDATES = "verification/review-candidates.json", "verification/review-candidates.md"
REVIEW = re.compile(r"verification/projects/.+/review\.json")
RESULT = re.compile(r"verification/results/.+/result\.json")
QUESTION = "Could somebody use this to harm people who use the project?"
ASK = (f'{QUESTION} Think of input from outside that skips a check, reads or writes what it should not, mixes up users, or '
       f'makes the program hang or run out of memory. If not, add "attack": "no: REASON" to it. If you cannot rule it '
       f'out, write nothing about it and stop the case: {HOLD}')


def answered(value) -> bool:
    """Whether VALUE says no and gives a reason. Nothing else may be written down: a maybe is held instead."""
    return isinstance(value, str) and bool(re.match(r"no\b\W+\w+(\W+\w+){2,}", value.strip(), re.I))


def owed(plan) -> list[str]:
    """The predicted defects of PLAN that nobody has answered the question for."""
    return [str(claim.get("id")) for claim in plan.get("claims") or []
            if str(claim.get("role")).strip().lower() == "remaining defect" and not answered(claim.get("attack"))]


def unanswered(reviews, leaving, public) -> dict[str, list[str]]:
    """The new findings without an answer, by review. REVIEWS are pairs of a path and its content. LEAVING and PUBLIC read
    another file as the push would leave it and as everyone can already read it, or give None."""
    reviews = [(path, json.loads(data)) for path, data in reviews]
    if not reviews:
        return {}
    known = set(re.findall(r"RC-[0-9a-f]{10}", (public(CANDIDATES) or b"").decode()))
    judged = json.loads(leaving(JUDGMENTS) or b"{}").get("decisions", {})
    judged = {key for key, row in judged.items() if answered(((row.get("assessments") or [{}])[-1].get("proposal") or {}).get("attack"))}
    found = {}
    for path, review in reviews:
        new = [row for row in review.get("findings") or [] if row.get("kind") != "question" and row["id"] not in known | judged]
        if not new:
            continue
        plan = json.loads(leaving(path.removesuffix("review.json") + "plan.json") or b"{}")
        said = {claim.get("id") for claim in plan.get("claims") or [] if answered(claim.get("attack"))}
        # The plan answered for the behaviour it predicted. Another one needs an answer of its own.
        new = [row for row in new if row["claim"] not in said or row["kind"] != "remaining-defect" or row["shape"] == "not-as-predicted"]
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


def holds(root) -> list[dict]:
    """Every case held for ROOT's repository, in order. One that cannot be read is an error, so that nothing slips past it."""
    found, mine = [], repository(root)
    try:
        for folder in sorted(home().glob("H*"), key=lambda p: int(p.name[1:])):
            row = json.loads((folder / "hold.json").read_text())
            if set(row) != FIELDS or row["schema"] != SCHEMA or row["id"] != folder.name or row["state"] not in (WAITS, CLEARED, KEPT):
                raise ValueError(f"{folder.name} is not a hold")
            if row["repository"] == mine:
                found.append(row)
    except (OSError, ValueError, TypeError) as error:
        raise Problem(f"cannot read the held results in {home()} ({error}). Nothing leaves this machine until a person has repaired them") from None
    return found


def waiting(root) -> list[dict]:
    return [row for row in holds(root) if row["state"] == WAITS]


def _named(rows) -> str:
    return " and ".join(row["id"] for row in rows)


def _inside(path: str, case: str, values: bool = False) -> bool:
    """Whether PATH belongs to the held CASE. What a job measured (`runs/`) counts only when VALUES do: the collector puts
    it on the line for every case, and refusing it there would keep other results waiting too."""
    if path != case and not path.startswith(case + "/"):
        return False
    parts = path[len(case) + 1:].split("/")
    return parts[-1] not in PINS and (values or "runs" not in parts[:-1])


def reasons(check):
    """A check that lists why something may not go on, and lists nothing when it may. Holds nobody can read are a reason."""
    @functools.wraps(check)
    def asked(*args):
        try:
            return check(*args)
        except Problem as error:
            return [str(error)]
    return asked


@reasons
def before_landing(root, paths) -> list[str]:
    """Why a commit with files at PATHS may not reach the line. It names the hold, never the case or the reason."""
    stopped = [row for row in holds(root) if row["state"] != CLEARED and any(_inside(path, row["case"]) for path in paths)]
    return [f"it holds a case that waits for a person or stays private ({_named(stopped)})"] if stopped else []


@reasons
def before_a_push(root, blobs, contents, leaving, public) -> list[str]:
    """Why what would leave may not. BLOBS are (id, size, path), CONTENTS gives the bytes of some of them in order, and
    LEAVING and PUBLIC read a file as in `unanswered`."""
    paths = [path for *_, path in blobs]
    problems = before_landing(root, paths)
    if rows := waiting(root):
        results = list(contents([blob for blob in blobs if RESULT.fullmatch(blob[2])]))
        if named := [row for row in rows if any(row["case"].encode() in data for data in results)
                     or any("runs" in path.split("/") and _inside(path, row["case"], values=True) for path in paths)]:
            problems.append(f"it holds what a job measured for a case that waits for a person ({_named(named)})")
    reviews = [blob for blob in blobs if REVIEW.fullmatch(blob[2])]
    missing = unanswered(zip((path for *_, path in reviews), contents(reviews)), leaving, public)
    return problems + [f"{path}: nobody has answered for {', '.join(claims)}. Record a judgment with its answer first "
                       f"(llm-dlc/finding-confirmation.md). {ASK}" for path, claims in missing.items()]


@reasons
def before_a_job(root, case, plan) -> list[str]:
    """Why no job may run for CASE with this PLAN: it waits, or a predicted defect has no answer."""
    stopped = [row for row in holds(root) if row["state"] != CLEARED and row["case"] == str(case)]
    missing = owed(plan)
    return ([f"this case waits for a person or stays private ({_named(stopped)}). Go on with another one"] if stopped else
            [f"{', '.join(missing)}: {ASK}"] if missing else [])


@reasons
def before_an_upload(root, session) -> list[str]:
    """Why this session's log may not be uploaded now."""
    open_ = waiting(root)
    kept = [row for row in holds(root) if row["state"] == KEPT and session in row["sessions"]]
    return ([f"no session log is uploaded while a case waits for a person's look ({_named(open_)})"] if open_ else
            [f"this session's log stays on this machine ({_named(kept)})"] if kept else [])


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write(folder: Path, row) -> dict:
    atomic_write(folder / "hold.json", json.dumps(row, ensure_ascii=False, indent=1) + "\n", private=True)
    return row


def add(root, case, why, *, by=None, sessions=None) -> dict:
    """Stop CASE, a file or folder of this checkout. Its content is copied, so that it can leave the workspace."""
    root = Path(root).resolve()
    source = (root / case).resolve()
    name = source.relative_to(root).as_posix() if source.is_relative_to(root) else ""
    if name.count("/") < 1 or not source.exists():
        raise Problem("name the case's folder, as it lies in this checkout")
    if not why.strip():
        raise Problem("say why it might be a security problem. Only a person reads it")
    if same := [row for row in holds(root) if row["case"] == name and row["state"] != CLEARED]:
        return same[0]
    own = next((os.environ[mark] for mark, _ in person.SESSIONS if os.environ.get(mark)), None)
    row = {"schema": SCHEMA, "repository": repository(root), "case": name, "why": why.strip(), "by": by or person.session(),
           "at": now(), "sessions": sorted(filter(None, sessions if sessions is not None else [own])), "state": WAITS, "decided": None}
    try:
        home().mkdir(mode=0o700, parents=True, exist_ok=True)
        # The hold appears whole or not at all: under its number only once its content is there.
        with tempfile.TemporaryDirectory(prefix=".new-", dir=home()) as folder:
            new = Path(folder) / "hold"
            new.mkdir(mode=0o700)
            shutil.copytree(source, new / "case", symlinks=True) if source.is_dir() else shutil.copy2(source, new / "case")
            for number in itertools.count(max((int(p.name[1:]) for p in home().glob("H*")), default=0) + 1):
                row["id"] = f"H{number}"
                _write(new, row)
                try:
                    new.rename(home() / row["id"])
                    return row
                except OSError:
                    if not (home() / row["id"]).exists():  # otherwise another agent took this number just now
                        raise
    except OSError as error:
        raise Problem(f"cannot hold it here ({error}). Leave the case uncommitted, and tell the watcher only that it has to wait for a person") from None


def decide(root, ident, state, why, sessions=()) -> dict:
    """A person's word on a held case. It can be changed: `keep` after `clear` stops what has not left yet."""
    if not person.at_terminal():
        raise Problem("only a person at their own terminal decides this")
    row = next((row for row in holds(root) if row["id"].lower() == ident.lower()), None)
    if not row:
        raise Problem(f"there is no held case {ident}")
    if not why.strip():
        raise Problem("say why, for your own record. It stays on this machine")
    return _write(home() / row["id"], {**row, "state": state, "sessions": sorted({*row["sessions"], *sessions}),
                                       "decided": {"at": now(), "why": why.strip()}})


def described(row) -> list[str]:
    """What a person needs to decide. For their own terminal only."""
    copy = home() / row["id"] / "case"
    try:
        url = json.loads((copy / "comparison.json").read_text()).get("url")
    except (OSError, ValueError):
        url = None
    lines = [f"{row['id']}  {row['state']} since {(row['decided'] or row)['at']}", *([f"  change  {url}"] if url else []),
             f"  case    {row['case']}", f"  copy    {copy}", f"  by      {row['by']}", f"  why     {row['why']}"]
    if row["decided"]:
        lines.append(f"  you     {row['decided']['why']}")
    if row["state"] == WAITS:
        lines += ["", f"  No security problem:  {TOOL} clear {row['id']} --why TEXT", f"  Keep it private:      {TOOL} keep {row['id']} --why TEXT"]
    return lines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("show", "clear", "keep"))
    parser.add_argument("id", nargs="?")
    parser.add_argument("--why", default="")
    parser.add_argument("--session", action="append", default=[], help="keep: another session that saw it, such as the reviewer's or the watcher's")
    args = parser.parse_args(argv)
    try:
        if not person.at_terminal():
            raise Problem("only a person at their own terminal can do this")
        if args.action == "show":
            rows = [row for row in holds(ROOT) if (row["id"].lower() == args.id.lower() if args.id else row["state"] == WAITS)]
            print("\n\n".join("\n".join(described(row)) for row in rows) or "nothing waits")
        elif not args.id:
            raise Problem(f"say which one, as in {TOOL} {args.action} H1 --why TEXT")
        elif args.action == "clear":
            row = decide(ROOT, args.id, CLEARED, args.why)
            print(f"{row['id']} is cleared. Its case can land, and logs are uploaded again as before.")
        else:
            row = decide(ROOT, args.id, KEPT, args.why, args.session)
            print(f"{row['id']} stays private: its case can't land or be pushed, and these sessions' logs are never uploaded:")
            print("\n".join(f"  {name}" for name in row["sessions"]) or "  none")
            print("Name the others that saw it with --session: the reviewer's and the watcher's, for example.")
            print("What its jobs measured may be on the line already. It holds values, not the program or what was claimed, and goes out with the next push.")
    except Problem as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
