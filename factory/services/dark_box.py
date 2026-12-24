"""What runs in the box of the dark run (dark_run.py): the feed of landings, and what the rules say follows from each.

    python3 -m factory.services.dark_box JOURNAL REPOSITORY

A journal keeps the answers of the code of their time, like the older side does. If landings that were already decided have to be
decided again, for example because a rule says something new about each, raise FORM. The next pass then starts a new journal.
"""
from __future__ import annotations

from collections import defaultdict
import functools
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from factory import ROOT
from factory.base.problem import Problem
from factory.base.refs import PREFIX

KINDS = ROOT / ".itl/events/landings.toml", Path(__file__).with_name("dark-run.toml")    # the second has what only this journal has
FORM = 2
WORKER, FEED = "follow-up", "feed/landings"
BATCH = 60    # entries of the feed in one request
OLDER, NEWER = "itl-commit-writer/v1", "itl-landing-record/v1"    # the formats that the feed can read
# What a rule says in a sentence is a word in the journal.
WORDS = {"unexpected registration inside a named caller": "inside-caller", "comparison schema or registered folder mismatch": "mismatch",
         "caller lacks a unique parent or has a competing plan": "parent-unclear", "caller disagrees with its registered parent": "parent-disagrees",
         "supporting caller needs disposition": "needs-disposition", "awaiting a registered caller": "caller-missing",
         "caller receipt disagrees with its registered assessment": "caller-disagrees"}
SENTENCES = {word: sentence for sentence, word in WORDS.items()}
REPO = ROOT    # whose landings are followed. A test has its own


def told(error: Exception) -> str:
    return f"{type(error).__name__}: {error}"[:300]


def git(*args, data=None) -> str:
    import git_objects
    done = git_objects.git(REPO, "--no-replace-objects", *args, data=data)
    if done.returncode:
        raise Problem(f"git {args[0]}: {done.stderr.decode(errors='replace').strip()[:200]}")
    return done.stdout.decode().strip()


def program() -> str:
    if not (itl := os.environ.get("ITL") or shutil.which("itl")):    # the box is told which
        raise Problem("itl isn't installed here")
    return str(Path(itl).resolve())


def own(at: Path) -> dict:
    """The environment in which itl finds the journal in the folder AT, and no other."""
    return {**os.environ, "XDG_STATE_HOME": str(at / "state")}


def open_journal(at: Path, by: str, code: str | None = None):
    sys.path.append(str(ROOT / "engine/python"))
    from itl_work import Work, service

    def run(args, text, directory, timeout):
        done = subprocess.run(args, input=text, cwd=directory, timeout=timeout, capture_output=True, env=own(at))
        return done.returncode, done.stdout, done.stderr.decode(errors="replace")
    return Work(at / "repo", program=program(), by=service(by), code=code, run=run)


def prepare(at: Path) -> None:
    """The journal belongs to an empty repository, which holds the kinds of events that this checkout declares."""
    kinds = at / "repo/.itl/events"
    kinds.mkdir(parents=True, exist_ok=True)
    for file in KINDS:
        shutil.copyfile(file, kinds / file.name)
    for words in (["git", "init", "-q"], [program(), "work", "init"], [program(), "work", "kinds", "update", "--by", "service:dark-run"]):
        done = subprocess.run(words, cwd=at / "repo", env=own(at), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if done.returncode:
            raise Problem(f"`{Path(words[0]).name} {' '.join(words[1:4])}` says: {' '.join((done.stdout + done.stderr).split())[:300]}")


def loaded() -> set[Path]:
    """The files of our code that this process uses."""
    return {Path(m.__file__) for m in list(sys.modules.values()) if getattr(m, "__file__", None) and Path(m.__file__).is_relative_to(ROOT)}


def version() -> str:
    """The main line's revision, if our code here and the kinds of events are the landed ones."""
    from factory.rules import files, reviews
    from git_objects import git_blob_id
    line = git("rev-parse", PREFIX + "line")
    mine = {path.relative_to(ROOT).as_posix(): git_blob_id(path.read_bytes(), len(line)) for path in loaded().union(KINDS)}
    landed = {name: blob for name, (_, _, blob) in reviews.entries(files.Files(REPO), line, mine)}
    return line[:12] + ("" if landed == mine else "-changed")


def happened(after):
    """What Git says about landings after its entry AFTER, oldest first: each entry with the changes that record it. The
    landing record says it since 23 December 2026, and only the landing journal before that."""
    new, old = chain("record"), []
    names = set(new)
    if after in names:
        new = new[new.index(after) + 1:]
    else:
        old, (_, start) = chain("journal"), next(entries(new[:1], NEWER))
        old = old[old.index(git("rev-parse", PREFIX + "base")) + 1:old.index(start["data"]["landing"]) + 1]
        if after and after not in old:
            raise Problem("Git no longer has the entry that was read last. Find out why, then delete the journal to start again")
        old = old[old.index(after) + 1:] if after else old
    for oid, said in entries(old, OLDER):
        yield oid, from_journal(oid, said)
    for oid, said in entries(new, NEWER):
        yield oid, from_record(oid, said, names)


def chain(name: str) -> list[str]:
    return git("rev-list", "--reverse", "--first-parent", PREFIX + name).split()


def entries(oids: list[str], schema: str):
    import git_objects
    read = functools.partial(git_objects.git, REPO, "--no-replace-objects")
    for oid, _, text in git_objects.commit_objects(read, oids, 1000):
        said = json.loads(text)
        if said["schema"] != schema:
            raise Problem(f"the entry {oid[:12]} has the format {said['schema']}, which the feed can't read")
        yield oid, said


def from_journal(oid: str, said: dict) -> list:
    """An entry of the landing journal stands for two events, and says neither when they happened nor who landed."""
    from itl_work import UNKNOWN, agent, record
    item, asked = "landing/" + said["submission"], identity("asked", said["attempt"])
    return [record(asked, "LandingRequested", 1, item, {name: said[name] for name in ("submission", "attempt", "candidate", "before")},
                   actor=agent("unknown", said["producer"], known="stated") if said.get("producer") else UNKNOWN, inputs=[]),
            record("landed/" + oid, said["kind"], 1, item, dict(submission=said["submission"], attempt=said["attempt"], landing=oid, line=said["after"]),
                   actor=UNKNOWN, inputs=[asked], consumers=workers(said["kind"]))]


def from_record(oid: str, said: dict, names: set[str]) -> list:
    """An entry of the landing record is an event already. What it is based on can be older than the record."""
    from itl_work import record, there
    data = said["data"]
    return [record(oid, said["kind"], said["version"], "landing/" + data["submission"] if "submission" in data else "landing-record", data,
                   actor=said["actor"], occurred=said.get("occurred"), consumers=workers(said["kind"]),
                   inputs=[there("landing-record", cause) if isinstance(cause, str) and cause not in names else cause for cause in said["inputs"]])]


def workers(kind: str) -> list[str]:
    return [WORKER] if kind == "CommitLanded" else []


def identity(*parts) -> str:
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def feed(work) -> int:
    """Each entry is recorded together with the feed's place. So a crash loses nothing, and a second feed is refused."""
    from itl_work import put
    after, generation = work.value(FEED)
    rows = list(happened(after))
    for at in range(0, len(rows), BATCH):
        batch = rows[at:at + BATCH]
        work.apply(*(change for _, changes in batch for change in changes), put(FEED, batch[-1][0], generation))
        generation += 1
    return len(rows)


def follows(files, landing: dict):
    """What the rules say follows from a landing: kind, item and facts of each event."""
    from factory.rules import findings, landings
    data = landing["data"]
    event = json.loads(files.call("cat-file", "commit", data["landing"]).partition(b"\n\n")[2])
    if (event.get("schema") != OLDER or event.get("kind") != "CommitLanded"
            or event.get("after") != data["line"] or event.get("submission") != data["submission"]
            or event.get("attempt") != data["attempt"]):
        raise Problem("the landing record and its Git descriptor disagree")
    line, paths = {"line": event["after"]}, event["evidence"].get("changedPaths", [])
    reviews, pages, unclear = landings.wanted(files, event)
    for page in sorted(pages):
        yield "ProjectionRequested", "projection/" + page, line
    if "finding-numbers" in pages:
        yield "FindingsNumbered", "findings", line | {"numbers": findings.numbers(files, event["after"])}
    for found in reviews:
        yield "ReviewEvidenceAvailable", "review/" + found["case"], line | {k: found[k] for k in ("job", "receipt", "caller", "callerEntry") if found.get(k)}
    for found in unclear:
        yield "RegistrationUnclear", "review/" + found["directory"], {"folder": found["directory"], "reason": WORDS[found["reason"]]}
    if logs := landings.logs(event):
        yield "LogsNeeded", "landing/" + data["submission"], line | {"logs": logs}
    for receipt in landings.landed_receipts(files, event["after"], paths):
        seen = landings.receipt_fact(event["repository"], event["after"], receipt)["observations"]
        yield "JobReceiptObserved", "job/" + receipt.job, line | {"receipt": receipt.digest, "reasons": [{k: o[k] for k in ("reason", "level")} for o in seen]}


def request(files, line: str, evidence: dict):
    """Whether a review can be requested with this evidence, as the main line stands after a landing. Kind and facts of the answer."""
    from factory.rules import reviews
    found = reviews.ready(files, line, evidence["data"] | {"case": evidence["item"].removeprefix("review/")})
    if "state" not in found:
        return "ReviewReady", {"line": line}
    if found["reason"] == "awaiting canonical comparison":
        return "ReviewWaiting", {"line": line, "reason": "caller-missing", "missing": "comparison.json"}
    if found["reason"].startswith("awaiting canonical case "):
        return "ReviewWaiting", {"line": line, "reason": "case-missing", "missing": found["member"]}
    return "ReviewWaiting", {"line": line, "reason": WORDS[found["reason"]]}


def tell(cause: str, kind: str, item: str, data: dict):
    """The event that says what was decided because of another one. The same decision always has the same ID."""
    from itl_work import record, service
    return record(identity(kind, cause, item, data), kind, 1, item, data, actor=service("dark-run"), inputs=[cause])


def decided(files, landing: dict, waiting: dict) -> list:
    """The events that say what follows from a landing. Evidence that is WAITING is asked about again once there is more for its case."""
    facts = [tell(landing["id"], *found) for found in follows(files, landing)]
    line, evidence = landing["data"]["line"], defaultdict(list)
    for new in (fact["record"] for fact in facts):
        if new["kind"] == "ReviewEvidenceAvailable":
            evidence[new["item"]].append(new)
    for case, new in evidence.items():
        asked, waiting[case] = waiting.pop(case, []) + new, []
        for one in asked:
            kind, answer = request(files, line, one)
            facts.append(tell(one["id"], kind, case, answer))
            if kind == "ReviewWaiting":
                waiting[case].append(one)
    return [*facts, tell(landing["id"], "FollowUpDecided", landing["item"], {"line": line, "follows": len(facts)})]


def still_waiting(work) -> dict:
    """The evidence that no review could be requested with so far, by case."""
    ready = {row["event"]["inputs"][0] for row in work.events(kind="ReviewReady")}
    waiting = defaultdict(list)
    for event in (row["event"] for row in work.events(kind="ReviewEvidenceAvailable")):
        if event["id"] not in ready:
            waiting[event["item"]].append(event)
    return waiting


def decide(work, files) -> int:
    """Ask about every landing that is due, oldest first. The first one that a rule can't answer ends the pass."""
    from itl_work import claim, retry, settle
    count, waiting = 0, still_waiting(work)
    # Only one pass runs at a time. So what is claimed now belonged to one that was stopped, whatever the clock says.
    if left := [retry(WORKER, row["event"]["id"], leased=True) for row in work.events(consumer=WORKER, state="leased", data=False)]:
        work.apply(*left)
    while (held := work.one(claim(WORKER, 3600, limit=20)))["work"]:
        changes = []
        try:
            for landing in (row["event"] for row in held["work"]):
                facts = decided(files, landing, waiting)
                changes += [*facts, settle(WORKER, landing["id"], held["claim"], "done", facts[-1]["record"]["id"])]
                count += 1
        except Exception as error:
            raise Problem(f"no rule could say what follows from the landing {landing['data']['line'][:12]}. {told(error)}") from error
        finally:
            if changes:    # those before it are decided
                work.apply(*changes)
    return count


def in_the_box(at: Path) -> dict:
    # The version speaks for the code that is loaded, so whatever a rule can need is loaded before.
    from factory.rules import files, findings, landings  # noqa: F401
    import job_attention, promotion_records  # noqa: E401, F401
    prepare(at)
    code = version()
    work = open_journal(at, "dark-run", code)
    before = loaded()
    done = {"code": code, "fed": feed(work), "decided": decide(work, files.Files(REPO))}
    if late := sorted(path.name for path in loaded() - before):
        raise Problem(f"a rule loaded {', '.join(late)} after the version was named. Load it in dark_box.in_the_box")
    return done


if __name__ == "__main__":
    REPO = Path(sys.argv[2])
    print(json.dumps(in_the_box(Path(sys.argv[1]))))
