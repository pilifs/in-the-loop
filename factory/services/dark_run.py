"""The first dark run: itl says what follows from every landing and records it, and never acts on it.

    python3 -m factory.services.dark_run

One pass. `itl-dark-run.timer` starts one every minute, so each runs the code of today. It has two steps:

1. The feed copies what Git says about landings into a journal of its own, from where it stopped.
2. The older side's own rules (factory/rules) are asked about each landing, and their answers recorded.

Both run in a box: no network, no other process, no home folder, nothing of the older side's store. They can write to
their journal and nowhere else. It can be deleted at any time, since the next pass fills a new one from Git.
"""
from __future__ import annotations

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
LATE = timedelta(minutes=10)
BATCH = 60    # entries of the feed in one request
OLDER, NEWER = "itl-commit-writer/v1", "itl-landing-record/v1"    # the formats that the feed can read
UNCLEAR = {"unexpected registration inside a named caller": "inside-caller", "comparison schema or registered folder mismatch": "mismatch",
           "caller lacks a unique parent or has a competing plan": "parent-unclear", "caller disagrees with its registered parent": "parent-disagrees"}
REPO = ROOT    # whose landings are followed. A test has its own


def folder() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "in-the-loop/dark-run"


def known() -> dict | None:
    """What the last pass found, or None where nobody has set this up."""
    try:
        return json.loads((folder() / "status.json").read_bytes())
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as no:
        return {"at": datetime.now(timezone.utc).isoformat(), "problem": f"cannot read what it found last: {no}"}


def trouble(status: dict, now: datetime) -> str:
    """What somebody has to look at, or nothing."""
    if status.get("problem"):
        return f"the dark run stopped: {status['problem']}"
    if now - datetime.fromisoformat(status["at"]) > LATE:
        return f"no dark run since {when(status['at'], now)}. `systemctl --user status itl-dark-run` says why"
    return ""


def told(error: Exception) -> str:
    return f"{type(error).__name__}: {error}"[:300]


def git(*args, data=None) -> str:
    import git_objects
    done = git_objects.git(REPO, *args, data=data)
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
    for oid, _, text in git_objects.commit_objects(functools.partial(git_objects.git, REPO), oids, 1000):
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
    event = json.loads(files.call("cat-file", "commit", landing["data"]["landing"]).partition(b"\n\n")[2])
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


def one_pass(here: Path, before: dict) -> dict:
    """Look whether anything is new. If so, let the box catch up."""
    at = here / "journal"
    refs = git("for-each-ref", "--format=%(objectname)", *(PREFIX + name for name in ("line", "journal", "record"))).split()
    status = {**before, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "refs": refs}
    if at.exists() and before.get("refs") == refs and not before.get("problem"):
        return status
    status.pop("problem", None)
    at.mkdir(exist_ok=True)
    try:
        done = subprocess.run(box(at, sys.executable, "-m", "factory.services.dark_run", "--in-the-box", str(at), str(REPO)),
                              capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if done.returncode:
            raise Problem((done.stderr.strip().splitlines() or [f"the box ended with {done.returncode}"])[-1][:400])
        status |= json.loads(done.stdout)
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
