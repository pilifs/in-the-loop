"""The first dark run: itl says what follows from every landing and records it, and never acts on it.

    python3 -m factory.services.dark_run

One pass. `itl-dark-run.timer` starts one every minute, so each runs the code of today. It has three steps:

1. The feed copies what Git says about landings into a journal of its own, from where it stopped.
2. The older side's own rules (factory/rules) are asked about each landing, and their answers recorded.
3. The answers are compared with those in the older side's ledger. `python3 factory dark show` shows the result.

The first two run in a box: no network, no other process, no home folder, nothing of the older side's store. They can write to
their journal and nowhere else. It can be deleted at any time, since the next pass fills a new one from Git.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
import fcntl
import functools
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback

from factory import ROOT
from factory.base.problem import Problem
from factory.base.refs import PREFIX
from factory.words import when

OWN = Path(__file__).with_name("dark-run.toml")    # the one kind of event that only this journal has
WORKER, FEED = "follow-up", "feed/landings"
LATE, LIVE = timedelta(minutes=10), timedelta(hours=1)
BATCH = 60    # entries of the feed in one request
OLDER, NEWER = "itl-commit-writer/v1", "itl-landing-record/v1"    # the formats that the feed can read
UNCLEAR = {"unexpected registration inside a named caller": "inside-caller", "comparison schema or registered folder mismatch": "mismatch",
           "caller lacks a unique parent or has a competing plan": "parent-unclear", "caller disagrees with its registered parent": "parent-disagrees"}
REPO = ROOT    # whose landings are followed. A test has its own
BY_HAND = "A person settled it in the ledger, so there is no answer to compare."


def folder() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "in-the-loop/dark-run"


def known() -> dict | None:
    """What the last pass found, or None where nobody has set this up."""
    try:
        status = json.loads((folder() / "status.json").read_bytes())
        if not isinstance(status, dict) or not datetime.fromisoformat(status["at"]).tzinfo:
            raise ValueError("invalid timestamp")
        if not status.get("problem") and "landings" not in status:
            raise ValueError("missing landing count")
        counts = ("landings", "same", "live", "briefs", "waiting", "broughtIn")
        explained, unexplained = status.get("explained", {}), status.get("unexplained", [])
        if (any(type(status.get(name, 0)) is not int for name in counts)
                or not isinstance(explained, dict) or any(type(n) is not int for n in explained.values())
                or not isinstance(unexplained, list)
                or any(not isinstance(row["line"], str) or not isinstance(row["what"], list)
                       or not all(isinstance(s, str) for s in row["what"]) for row in unexplained)):
            raise ValueError("invalid comparison")
        return status
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as no:
        return {"at": datetime.now(timezone.utc).isoformat(), "problem": f"cannot read what it found last: {no}"}


def trouble(status: dict, now: datetime) -> str:
    """What somebody has to look at, or nothing."""
    if status.get("problem"):
        return f"the dark run stopped: {status['problem']}"
    if status.get("unexplained"):
        return f"the dark run answers {len(status['unexplained'])} landing(s) differently, and nobody has explained it"
    if now - datetime.fromisoformat(status["at"]) > LATE:
        return f"no dark run since {when(status['at'], now)}. `systemctl --user status itl-dark-run` says why"
    return ""


def told(error: Exception) -> str:
    return f"{type(error).__name__}: {error}"[:300]


def git(*args, data=None) -> str:
    import git_objects
    done = git_objects.git(REPO, "--no-replace-objects", *args, data=data)
    if done.returncode:
        raise Problem(f"git {args[0]}: {done.stderr.decode(errors='replace').strip()[:200]}")
    return done.stdout.decode().strip()


# --- in the box ---------------------------------------------------------------------------------------------------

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
    for file in (ROOT / ".itl/events/landings.toml", OWN):
        shutil.copyfile(file, kinds / file.name)
    for words in (["git", "init", "-q"], [program(), "work", "init"], [program(), "work", "kinds", "update", "--by", "service:dark-run"]):
        done = subprocess.run(words, cwd=at / "repo", env=own(at), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if done.returncode:
            raise Problem(f"{' '.join(words[-2:])}: {done.stderr.strip()[:200]}")


def version() -> str:
    """The main line's revision, if all our code that is loaded here is the landed one."""
    from factory.rules import files, reviews
    from git_objects import git_blob_id
    line = git("rev-parse", PREFIX + "line")
    loaded = [Path(m.__file__) for m in list(sys.modules.values()) if getattr(m, "__file__", None) and Path(m.__file__).is_relative_to(ROOT)]
    mine = {path.relative_to(ROOT).as_posix(): git_blob_id(path.read_bytes(), len(line)) for path in loaded}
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
            raise Problem(f"Git no longer has the entry that was read last. Delete {folder() / 'journal'} to start again")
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
    from factory.rules import landings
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
    for found in reviews:
        yield "ReviewEvidenceAvailable", "review/" + found["case"], line | {k: found[k] for k in ("job", "receipt", "caller", "callerEntry") if found.get(k)}
    for found in unclear:
        yield "RegistrationUnclear", "review/" + found["directory"], {"folder": found["directory"], "reason": UNCLEAR[found["reason"]]}
    for receipt in landings.landed_receipts(files, event["after"], paths):
        seen = landings.receipt_fact(event["repository"], event["after"], receipt)["observations"]
        yield "JobReceiptObserved", "job/" + receipt.job, line | {"receipt": receipt.digest, "reasons": [{k: o[k] for k in ("reason", "level")} for o in seen]}


def decided(files, landing: dict, claim: str) -> list:
    """The changes that record what follows from a landing, and that nobody has to ask again."""
    from itl_work import record, service, settle

    def tell(kind, item, data):
        return record(identity(kind, landing["id"], item, data), kind, 1, item, data, actor=service("dark-run"), inputs=[landing["id"]])
    facts = [tell(*found) for found in follows(files, landing)]
    end = tell("FollowUpDecided", landing["item"], {"line": landing["data"]["line"], "follows": len(facts)})
    return [*facts, end, settle(WORKER, landing["id"], claim, "done", end["record"]["id"])]


def decide(work, files) -> int:
    """Ask about every landing that is due, oldest first. The first one that a rule can't answer ends the pass."""
    from itl_work import claim, retry
    count = 0
    # Only one pass runs at a time. So what is claimed now belonged to one that was stopped, whatever the clock says.
    if left := [retry(WORKER, row["event"]["id"], leased=True) for row in work.events(consumer=WORKER, state="leased", data=False)]:
        work.apply(*left)
    while (held := work.one(claim(WORKER, 3600, limit=20)))["work"]:
        changes = []
        try:
            for landing in (item["event"] for item in held["work"]):
                changes += decided(files, landing, held["claim"])
                count += 1
        except Exception as error:
            raise Problem(f"no rule could say what follows from the landing {landing['data']['line'][:12]}. {told(error)}") from error
        finally:
            if changes:    # those before it
                work.apply(*changes)
    return count


def in_the_box(at: Path) -> dict:
    from factory.rules import files, landings  # noqa: F401  the version is that of what is loaded
    prepare(at)
    code = version()
    work = open_journal(at, "dark-run", code)
    fed = feed(work)
    return {"code": code, "fed": fed, "decided": decide(work, files.Files(REPO))}


# --- outside ------------------------------------------------------------------------------------------------------

def program() -> str:
    if not (itl := os.environ.get("ITL") or shutil.which("itl")):    # the box is told which
        raise Problem("itl isn't installed here")
    return str(Path(itl).resolve())


def box(at: Path, *words: str) -> list[str]:
    """How to run WORDS where they can only read this checkout and Git, and only write to the folder AT."""
    shared, home, itl = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")), str(Path.home()), program()
    env = {"HOME": home, "PATH": "/usr/bin:/bin", "ITL": itl, "TMPDIR": "/tmp", "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    return ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", *(word for path in ("/tmp", "/run", "/srv", home) for word in ("--tmpfs", path)),
            *(str(word) for path in (ROOT, REPO, shared, itl) for word in ("--ro-bind", path, path)), "--tmpfs", str(shared / "itl-writer-v1"),
            "--bind", str(at), str(at), "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
            *(word for name, value in env.items() for word in ("--setenv", name, value)), "--chdir", str(ROOT), *words]


def answers(work) -> tuple[dict, set, float | None]:
    """The follow-up to each landing, the private requests that are over, and when this journal began."""
    found, private, over = {}, set(), set()
    began = None
    for row in work.events():
        if began is None:
            began = row["recorded"]["at"] / 1000
        event, data = row["event"], row["event"]["data"]
        kind, item, cause = event["kind"], event["item"].partition("/")[2], next((i for i in event["inputs"] if isinstance(i, str)), None)
        if kind == "CommitLanded":
            found[event["id"]] = {"landing": data["landing"], "submission": data["submission"], "occurred": event.get("occurred"), "at": None,
                                  "answer": {"reviews": [], "projections": [], "ambiguousInputs": [], "jobs": {}}}
        elif kind == "CommitPrepared":
            private.add(data["attempt"])
        elif kind == "SubmissionSatisfied":
            over.add(data["attempt"])
        elif kind == "FollowUpDecided":
            found[cause] |= {"at": row["recorded"]["at"] / 1000, "code": row["recorded"].get("code")}
        elif kind == "ProjectionRequested":
            found[cause]["answer"]["projections"].append(item)
        elif kind == "ReviewEvidenceAvailable":
            found[cause]["answer"]["reviews"].append({"case": item} | {k: data[k] for k in ("job", "caller", "callerEntry") if k in data})
        elif kind == "RegistrationUnclear":
            found[cause]["answer"]["ambiguousInputs"].append({"directory": item, "reason": next(text for text, word in UNCLEAR.items() if word == data["reason"])})
        elif kind == "JobReceiptObserved":
            found[cause]["answer"]["jobs"][item] = [[r["reason"], r["level"]] for r in data["reasons"]]
    by_landing = {row["landing"]: row for row in found.values()}
    if len(by_landing) != len(found):
        raise Problem("more than one CommitLanded names the same Git descriptor")
    return by_landing, private & over, began


def compare(work) -> dict:
    """Each landing that the older side has finished with. The replays know what the ledger says and which differences are explained."""
    import replay
    component = next(replay.components(["landings"]))
    explained = {(name, pin): why for why, group in replay.known(component).items() for name, pin in group.items()}
    mine, brought_in, began = answers(work)
    left, same, reasons, unexplained = dict(mine), 0, Counter(), []
    for event, old in component.recorded(REPO):
        new = left.pop(event["descriptor"], None)
        if old is None:
            reasons[BY_HAND] += 1
            continue
        # The journal says why somebody has to look, not the text for them.
        old["jobs"] = {job: [[seen["reason"], seen["level"]] for seen in all_] for job, all_ in old["jobs"].items()}
        if new and new["at"] and replay.same(old, new["answer"]):
            same += 1
        elif new and new["at"] and (why := explained.get((event["id"], replay.agreement(old, new["answer"])))):
            reasons[why] += 1
        else:
            what = replay.difference(old, new["answer"]) if new and new["at"] else ["only the older side has an answer"]
            unexplained.append({"id": event["id"], "line": event["after"], "what": what})
    fresh = live(mine.values(), component.WATCH, began)
    return {"landings": sum(1 for row in mine.values() if row["at"]), "same": same, "explained": dict(reasons.most_common()), "unexplained": unexplained,
            "waiting": len(left), "broughtIn": component.still_open(REPO, brought_in),
            "last": max((row["occurred"] for row in mine.values() if row["occurred"]), default=None),
            "live": len(fresh), "briefs": component.brief_count(REPO, [row["submission"] for row in fresh])}


def live(rows, rules, began: float | None) -> list[dict]:
    """The landings that were decided soon after they happened, by landed code no older than the last change to these RULES."""
    if began is None:
        return []
    line, paths = PREFIX + "line", [Path(module.__file__).relative_to(ROOT).as_posix() for module in rules]
    since = git("log", "-1", "--first-parent", "--format=%H", line, "--", *paths)
    current = {oid[:12] for oid in (since, *git("rev-list", "--first-parent", f"{since}..{line}").split())} if since else set()
    # A new journal imports recent history too. Only later landings can count as live.
    return [row for row in rows if row["at"] and row["occurred"] and row["code"] in current
            and (occurred := datetime.fromisoformat(row["occurred"]).timestamp()) > began
            and 0 <= row["at"] - occurred < LIVE.total_seconds()]


def one_pass(here: Path, before: dict) -> dict:
    """Look whether anything is new or still open. If so, let the box catch up, and compare."""
    at = here / "journal"
    refs = git("for-each-ref", "--format=%(objectname)", *(PREFIX + name for name in ("line", "journal", "record"))).split()
    status = {**before, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "refs": refs}
    # A pass rebuilding a deleted journal can stop after creating its directory but before saving a new status.
    if (at.is_dir() and before.get("journalModified") == at.stat().st_mtime_ns and before.get("refs") == refs
            and not any(before.get(open_) for open_ in ("problem", "waiting", "unexplained"))):
        return status
    status.pop("problem", None)
    at.mkdir(exist_ok=True)
    try:
        done = subprocess.run(box(at, sys.executable, "-m", "factory.services.dark_run", "--in-the-box", str(at), str(REPO)),
                              capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if done.returncode:
            raise Problem((done.stderr.strip().splitlines() or [f"the box ended with {done.returncode}"])[-1][:400])
        status |= {"code": json.loads(done.stdout)["code"], **compare(open_journal(at, "dark-run-comparison"))}
        status["journalModified"] = at.stat().st_mtime_ns
    except Problem as no:
        status["problem"] = str(no)
    except Exception as no:
        traceback.print_exc()
        status["problem"] = told(no)
    return status


def main(words: list[str]) -> None:
    global REPO
    if words[:1] == ["--in-the-box"]:
        REPO = Path(words[2])
        print(json.dumps(in_the_box(Path(words[1]))))
        return
    here = folder()
    here.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (here / "lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Problem("another pass of the dark run is at work") from None
        before = known() or {}
        status = one_pass(here, before)
        (here / "status.new").write_text(json.dumps(status, indent=1) + "\n")
        (here / "status.new").replace(here / "status.json")
    now = datetime.now(timezone.utc)
    if (new := trouble(status, now)) != trouble({**before, "at": status["at"]}, now) and new:
        print(new, file=sys.stderr)    # once, not every minute


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Problem as no:
        raise SystemExit(str(no)) from None
