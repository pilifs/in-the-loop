"""What runs in the box of the dark run (dark_run.py): the feed of landings, and what the rules say follows from each.

    python3 -m factory.services.dark_box JOURNAL REPOSITORY

A journal keeps the answers of the code of their time, like the older side does. If landings that were already decided have to be
decided again, for example because a rule says something new about each, raise FORM. The next pass then starts a new journal.
"""
from __future__ import annotations

from collections import defaultdict
import functools
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from factory import ROOT
from factory.base.problem import Problem
from factory.base.refs import PREFIX

KINDS = ROOT / ".itl/events/landings.toml", Path(__file__).with_name("dark-run.toml")    # the second has what only this journal has
FORM = 4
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
named = None    # the modules that version() speaks for, once it was asked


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


def client():
    """The program that talks to itl's journal."""
    if (place := str(ROOT / "engine/python")) not in sys.path:
        sys.path.append(place)
    import itl_work
    return itl_work


def open_journal(at: Path, by: str, code: str | None = None):
    itl = client()

    def run(args, text, directory, timeout):
        done = subprocess.run(args, input=text, cwd=directory, timeout=timeout, capture_output=True, env=own(at))
        return done.returncode, done.stdout, done.stderr.decode(errors="replace")
    return itl.Work(at / "repo", program=program(), by=itl.service(by), code=code, run=run)


def prepare(at: Path, kinds=None) -> None:
    """The journal belongs to an empty repository, which holds the KINDS of events that this checkout declares."""
    copies = at / "repo/.itl/events"
    copies.mkdir(parents=True, exist_ok=True)
    for file in kinds or KINDS:
        shutil.copyfile(file, copies / file.name)
    for words in (["git", "init", "-q"], [program(), "work", "init"], [program(), "work", "kinds", "update", "--by", "service:dark-run"]):
        done = subprocess.run(words, cwd=at / "repo", env=own(at), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if done.returncode:
            raise Problem(f"`{Path(words[0]).name} {' '.join(words[1:4])}` says: {' '.join((done.stdout + done.stderr).split())[:300]}")


def ours(names) -> set[Path]:
    """The files of our code among these loaded modules."""
    files = (getattr(sys.modules[name], "__file__", None) for name in list(names))
    return {Path(file) for file in files if file and Path(file).is_relative_to(ROOT)}


def version(kinds=None) -> str:
    """The main line's revision, if our code here and the KINDS of events are the landed ones. It speaks for the code that is loaded now, so
    whatever a rule can need is loaded before."""
    global named
    from factory.rules import files, reviews
    from git_objects import git_blob_id
    line = git("rev-parse", PREFIX + "line")
    mine = {path.relative_to(ROOT).as_posix(): git_blob_id(path.read_bytes(), len(line)) for path in ours(sys.modules).union(kinds or KINDS)}
    landed = {name: blob for name, (_, _, blob) in reviews.entries(files.Files(REPO), line, mine)}
    named = set(sys.modules)
    return line[:12] + ("" if landed == mine else "-changed")


def nothing_late() -> None:
    """Nothing is recorded for a rule that loaded more code after the version was named."""
    if named is not None and (late := sorted(path.name for path in ours(sys.modules.keys() - named))):
        raise Problem(f"a rule loaded {', '.join(late)} after the version was named. Load it before that")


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
                   actor=UNKNOWN, inputs=[asked], consumers=workers(said["kind"], said["submission"]))]


def from_record(oid: str, said: dict, names: set[str]) -> list:
    """An entry of the landing record is an event already. What it is based on can be older than the record."""
    from itl_work import record, there
    data = said["data"]
    return [record(oid, said["kind"], said["version"], "landing/" + data["submission"] if "submission" in data else "landing-record", data,
                   actor=said["actor"], occurred=said.get("occurred"), consumers=workers(said["kind"], data.get("submission", "")),
                   inputs=[there("landing-record", cause) if isinstance(cause, str) and cause not in names else cause for cause in said["inputs"]])]


def workers(kind: str, submission: str) -> list[str]:
    """A review that is on the main line already lands nothing, but its request has its answer then."""
    return [WORKER] if kind == "CommitLanded" or kind == "SubmissionSatisfied" and submission.startswith(("review/", "review-batch/")) else []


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


def descriptor(files, landing: dict) -> dict | None:
    """What the commit writer wrote down about the landing. None if an earlier one had answered the request already."""
    data = landing["data"]
    event = json.loads(files.call("cat-file", "commit", data["landing"]).partition(b"\n\n")[2])
    if event.get("schema") == OLDER and event.get("after") == data["line"]:
        same = event.get("submission") == data["submission"]
        if same and event.get("kind") == landing["kind"] and event.get("attempt") == data["attempt"]:
            return event
        if (landing["kind"] == "SubmissionSatisfied" and event.get("kind") in ("CommitLanded", "SubmissionSatisfied")
                and event.get("attempt") and event["attempt"] != data["attempt"]):
            # As in Authority.receipt, an earlier batch can also answer one of its members.
            from factory.landing.commit_writer import review_aliases
            if same or data["submission"] in review_aliases(event["submission"], event["evidence"]):
                return None
    raise Problem("the landing record and its Git descriptor disagree")


def follows(files, landing: dict, event: dict):
    """What the rules say follows from a landing: kind, item and facts of each event."""
    from factory.rules import findings, landings
    data = landing["data"]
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


def tell(cause: str, kind: str, item: str, data: dict, *also: str):
    """The event that says what was decided because of another one, and what it is ALSO based on. The same decision always has the same ID."""
    from factory.services.effects import ASKS
    from itl_work import record, service
    return record(identity(kind, cause, item, data), kind, 1, item, data, actor=service("dark-run"), inputs=[cause, *also],
                  consumers=[ASKS[kind]] if kind in ASKS else [])


class Reviews:
    """What is open about reviews: for each case the evidence that waits for more, and its requests, the one in force last."""

    def __init__(self, work):
        ready = {row["event"]["inputs"][0] for row in work.events(kind="ReviewReady")}
        self.waiting, self.requests = defaultdict(list), defaultdict(list)
        for event in (row["event"] for row in work.events(kind="ReviewEvidenceAvailable")):
            if event["id"] not in ready:
                self.waiting[event["item"]].append(event)
        for row in work.events(kind="PrepareReview"):
            event = row["event"]
            self.keep(event["item"], event["id"], row["command"]["state"], event["data"])

    def keep(self, case: str, name: str, state: str, data: dict) -> None:
        self.requests[case].append({"id": name, "state": state, "plan": data["plan"], "registration": data["registration"], "receipts": data["jobs"]})

    def ask(self, files, line: str, evidence: list) -> list:
        """Whether a review can be requested now with new EVIDENCE, as the main line stands after a landing. What still waits for its
        case is asked about again once there is more for that case."""
        by_case, changes = defaultdict(list), []
        for new in evidence:
            by_case[new["item"]].append(new)
        for case, new in by_case.items():
            asked, self.waiting[case] = self.waiting.pop(case, []) + new, []
            for one in asked:
                more, waits = self.request(files, line, one)
                changes += more
                if waits:
                    self.waiting[case].append(one)
        return changes

    def request(self, files, line: str, evidence: dict) -> tuple[list, bool]:
        """What this evidence leads to, and whether it has to wait."""
        from factory.rules import review_inputs, reviews
        from itl_work import answer, issue, service
        item, rows = evidence["item"], self.requests[evidence["item"]]
        found = reviews.ready(files, line, evidence["data"] | {"case": item.removeprefix("review/")})
        if "state" in found:
            return [tell(evidence["id"], "ReviewWaiting", item, {"line": line} | why(found))], True
        try:
            with tempfile.TemporaryDirectory() as home:
                name, _, asks = review_inputs.request(files, line, found["pair"], {"jobs": found["jobs"]}, Path(home))
            known = any(row["id"] == name for row in rows)    # it would be made from the same inputs
            if rows and not known and (missing := review_inputs.lost(rows[-1], asks)):
                raise review_inputs.Refused("results-missing", *missing)
        except review_inputs.Refused as no:
            return [tell(evidence["id"], "ReviewRefused", item, {"line": line, "reason": no.reason, "jobs": list(no.jobs)})], True
        ready = tell(evidence["id"], "ReviewReady", item, {"line": line, "request": name})
        if known:
            return [ready], False
        now = {"line": asks["source"], "folder": asks["input"], "contents": asks["digest"], "plan": asks["plan"], "registration": asks["registration"],
               "checker": asks["handler"], "jobs": asks["receipts"], **{ours: asks[theirs] for ours, theirs in (("brief", "brief"), ("selector", "selectorQualifierSha256"))
                                                                         if asks.get(theirs)}}
        changes = [issue(name, "PrepareReview", 1, item, now, actor=service("dark-run"), inputs=[evidence["id"]], expect=len(rows)), ready]
        if rows and rows[-1]["state"] == "recorded":    # only the latest request counts
            changes.append(answer(rows[-1]["id"], "cancelled", name))
            rows[-1]["state"] = "cancelled"
        self.keep(item, name, "recorded", now)
        return changes, False

    def settle(self, files, landing: dict, event: dict) -> list:
        """The requests that have their review now, because it landed or was on the main line already."""
        from factory.rules import review_inputs
        from itl_work import answer
        changes, names = [], review_inputs.answered(event)
        cases = {row["id"]: item for item, rows in self.requests.items() for row in rows}
        cases = {name: cases[name] for name in names if name in cases}
        # Older code gave the same request another name. If one name and one case are left, the review is for the latest request of that case.
        brought = {"review/" + path.removesuffix("/review.json") for path in event["evidence"].get("changedPaths", []) if path.endswith("/review.json")}
        unknown, left = [name for name in names if name not in cases], [item for item in brought - set(cases.values()) if self.requests.get(item)]
        if len(unknown) == len(left) == 1:
            cases[unknown[0]] = left[0]
        for name, item in cases.items():
            rows = self.requests[item]
            asked = next((row for row in rows if row["id"] == name), rows[-1])
            told = tell(landing["id"], "ReviewSettled", item, {
                "line": event["after"], "named": name,
                "current": not review_inputs.outdated(files, event["before"], item.removeprefix("review/"), asked)}, asked["id"])
            changes.append(told)
            if asked["state"] != "completed":
                changes.append(answer(asked["id"], "completed", told["record"]["id"]))
                asked["state"] = "completed"
        return changes


def why(found: dict) -> dict:
    """What evidence waits for, in the words of the journal."""
    if found["reason"] == "awaiting canonical comparison":
        return {"reason": "caller-missing", "missing": "comparison.json"}
    if found["reason"].startswith("awaiting canonical case "):
        return {"reason": "case-missing", "missing": found["member"]}
    return {"reason": WORDS[found["reason"]]}


def decided(files, landing: dict, reviews: Reviews) -> list:
    """The events that say what follows from a landing."""
    line, changes = landing["data"]["line"], []
    if event := descriptor(files, landing):
        changes = [tell(landing["id"], *found) for found in follows(files, landing, event)] if landing["kind"] == "CommitLanded" else []
        evidence = [change["record"] for change in changes if change["record"]["kind"] == "ReviewEvidenceAvailable"]
        changes += reviews.settle(files, landing, event) + reviews.ask(files, line, evidence)
    facts = sum("answer" not in change for change in changes)
    return [*changes, tell(landing["id"], "FollowUpDecided", landing["item"], {"line": line, "follows": facts})]


def decide(work, files) -> int:
    """Ask about every landing that is due, oldest first. The first one that a rule can't answer ends the pass."""
    from itl_work import claim, retry, settle
    count, reviews = 0, Reviews(work)
    # Only one pass runs at a time. So what is claimed now belonged to one that was stopped, whatever the clock says.
    if left := [retry(WORKER, row["event"]["id"], leased=True) for row in work.events(consumer=WORKER, state="leased", data=False)]:
        work.apply(*left)
    while (held := work.one(claim(WORKER, 3600, limit=20)))["work"]:
        changes = []
        try:
            for landing in (row["event"] for row in held["work"]):
                facts = decided(files, landing, reviews)
                nothing_late()
                changes += [*facts, settle(WORKER, landing["id"], held["claim"], "done", facts[-1]["record"]["id"])]
                count += 1
        except Exception as error:
            raise Problem(f"no rule could say what follows from the landing {landing['data']['line'][:12]}. {told(error)}") from error
        finally:
            if changes:    # those before it are decided
                work.apply(*changes)
    return count


def in_the_box(at: Path) -> dict:
    from factory.rules import files, findings, landings, review_inputs  # noqa: F401
    from factory.services import effects  # noqa: F401
    for name in ("certificate_details", "job_attention", "project_first_evidence", "project_formal_predicate", "project_lean", "project_plan",
                 "promotion_records", "records"):
        importlib.import_module(name)
    client()
    prepare(at)
    code = version()
    work = open_journal(at, "dark-run", code)
    return {"code": code, "fed": feed(work), "decided": decide(work, files.Files(REPO))}


if __name__ == "__main__":
    REPO = Path(sys.argv[2])
    print(json.dumps(in_the_box(Path(sys.argv[1]))))
