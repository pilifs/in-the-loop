"""The first dark run: itl says what follows from every landing and records it, and never acts on it.

    python3 -m factory.services.dark_run

One pass. `itl-dark-run.timer` starts one every minute, so each runs the code of today. It has three steps:

1. The feed copies what Git says about landings into a journal of its own, from where it stopped.
2. The older side's own rules (factory/rules) are asked what follows from each landing, and whether a review can be requested with the
   evidence that it brought. Their answers are recorded.
3. The answers are compared with those in the older side's ledger. `python3 factory dark show` shows the result.

The first two are in dark_box.py and run in a box: no network, no other process, no home folder, nothing of the older side's store.
They can write to their journal and nowhere else. It can be deleted at any time, since the next pass fills a new one from Git.

After that the other parts have their turn, each with a folder of its own. dark_queue.py is about the job runner's queue.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
import fcntl
import importlib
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
from factory.landing.commit_writer import Authority
from factory.services import dark_box, effects
from factory.services.dark_box import SENTENCES, git, open_journal, program, told
from factory.words import when

LATE, LIVE = timedelta(minutes=10), timedelta(hours=1)
LANDINGS, BRIEFS = 200, 2    # that an area needs before it may switch, live and since its rules last changed
PARTS = {"": "factory.services.dark_run", "jobs": "factory.services.dark_queue"}
COMPARED = ("landings", "reviews", "requests", "uploads", "numbers")    # the replays that both sides have an answer for
NO_ANSWER = {"landings": "A person settled it in the ledger, so there is no answer to compare.",
             "uploads": "A person settled it in the ledger, so there is no list of logs to compare.",
             "numbers": "A person settled it in the ledger, so there are no numbers to compare.",
             "requests": "Somebody asked the older side for this review directly, and nobody recorded that.",
             "reviews": "The older side gave up while requesting the review, or a review had the evidence already. So it has no answer."}
BACK = "python3 llm-dlc/tools/sync.py writer hand-over --to older"
NOT_OURS = "Only the older side has this evidence. That is part of the difference about its landing."


def folder(part: str = "") -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / f"in-the-loop/dark-run{part and '-' + part}"


def known(part: str = "", form: int | None = None, names=COMPARED) -> dict | None:
    """What the last pass found, or None where nobody has set this up."""
    try:
        status = json.loads((folder(part) / "status.json").read_bytes())
        if not isinstance(status, dict) or not datetime.fromisoformat(status["at"]).tzinfo:
            raise ValueError("invalid timestamp")
        if status.get("form") != (form or dark_box.FORM):
            return {**{key: status[key] for key in ("at", "repository") if key in status},
                    "problem": status.get("problem") or "its rules say more than those of the last pass. The next one starts a new journal"}
        if not isinstance(status.get("code", ""), str):
            raise ValueError("invalid code revision")
        compared = status.get("compared", {})
        if not isinstance(compared, dict) or not status.get("problem") and not set(names) <= compared.keys():
            raise ValueError("missing comparisons")
        if any(type(status.get(key, 0)) is not int for key in ("live", "briefs", "broughtIn")):
            raise ValueError("invalid live counts")
        work = status.get("effects", {})
        if not isinstance(work, dict) or any(type(one["itl"]) is not bool or type(one["open"]) is not int
                                             or not isinstance(one["failed"], str | None) for one in work.values()):
            raise ValueError("invalid effects")
        for result in compared.values():
            explained, unexplained = result["explained"], result["unexplained"]
            if (any(type(result[key]) is not int for key in ("all", "same", "waiting"))
                    or not isinstance(explained, dict) or any(type(n) is not int for n in explained.values())
                    or not isinstance(unexplained, list)
                    or any(not isinstance(row["line"], str) or not isinstance(row["what"], list)
                           or not all(isinstance(s, str) for s in row["what"]) for row in unexplained)
                    or any(not isinstance(row[name], str) for row in [*unexplained, *result["ahead"]] for name in ("id", "pin"))):
                raise ValueError("invalid comparison")
        return status
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as no:
        return {"at": datetime.now(timezone.utc).isoformat(), "problem": f"cannot read what it found last: {no}"}


def given() -> list[str]:
    """The work that the writer's control file in Git gives to itl."""
    return Authority(dark_box.REPO).mode().get("itl", [])


def trouble(status: dict, now: datetime, about: str = "") -> str:
    """What somebody has to look at, or nothing."""
    if status.get("problem"):
        return f"the dark run{about} stopped: {status['problem']}"
    if rows := [row for found in status.get("compared", {}).values() for row in found["unexplained"]]:
        return f"the dark run{about} gives {len(rows)} answer(s) that differ from the older side, and nobody has explained it"
    for name, one in status.get("effects", {}).items():
        if one["itl"] and one["failed"]:
            return f"itl can't do the {name}: {one['failed']}. `{BACK}` gives everything back to the older side"
    if now - datetime.fromisoformat(status["at"]) > LATE:
        return f"no dark run{about} since {when(status['at'], now)}. `systemctl --user status itl-dark-run` says why"
    return ""


def not_ready(status: dict | None, works, root: Path, now: datetime) -> str:
    """What keeps itl from doing these WORKS for the landings in the repository ROOT, or nothing. A person still has to approve it."""
    if status is None:
        return "nobody has set up the dark run on this machine"
    if why := trouble(status, now):
        return why
    if status.get("repository") != str(root):
        return f"the dark run follows {status.get('repository')}"
    if not status.get("code") or status["code"].endswith("-changed"):
        return "the last pass ran code that isn't landed"
    if (not set(works) <= status.get("effects", {}).keys() or datetime.fromisoformat(status["at"]) > now or status.get("refs") != places()
            or not status.get("journal") or status["journal"] != head(folder() / "journal")):
        return "the last pass was about another moment. Wait for the next one, which comes within a minute"
    if not status["compared"]["landings"]["all"] or any(found["waiting"] for found in status["compared"].values()):
        return "the older side hasn't finished everything that itl decided"
    if (live := status.get("live", 0)) < LANDINGS or status.get("briefs", 0) < BRIEFS:
        return f"it decided only {live} of {LANDINGS} landings and {status.get('briefs', 0)} of {BRIEFS} briefs live since the rules last changed"
    if open_ := [f"{one['open']} {name}" for name, one in status.get("effects", {}).items() if one["open"] and not one["itl"]]:
        return f"it hasn't seen everything happen yet: {', '.join(open_)}"
    return ""


def box(at: Path, *words: str, hidden=()) -> list[str]:
    """How to run WORDS where they can only read this checkout and Git, without the HIDDEN folders, and only write to the folder AT."""
    shared, home, itl = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")), str(Path.home()), program()
    env = {"HOME": home, "PATH": "/usr/bin:/bin", "ITL": itl, "TMPDIR": "/tmp", "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    return ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", *(word for path in ("/tmp", "/run", "/srv", home) for word in ("--tmpfs", path)),
            *(str(word) for path in (ROOT, dark_box.REPO, shared, itl) for word in ("--ro-bind", path, path)),
            *(str(word) for path in (shared / "itl-writer-v1", *hidden) if path.is_dir() for word in ("--tmpfs", path)),
            "--bind", str(at), str(at), "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
            *(word for name, value in env.items() for word in ("--setenv", name, value)), "--chdir", str(ROOT), *words]


def answers(work) -> tuple[dict, set, float | None]:
    """What the journal says about each landing, its logs and each piece of evidence, in the form of the replays and by what the
    ledger calls it. And the requests of private commits that are over."""
    landings, uploads, numbers, evidence, made, requests, private, over = {}, {}, {}, {}, {}, {}, set(), set()
    began = None
    for row in work.events():
        if began is None:
            began = row["recorded"]["at"] / 1000
        event, data = row["event"], row["event"]["data"]
        kind, item, cause = event["kind"], event["item"].partition("/")[2], next((i for i in event["inputs"] if isinstance(i, str)), None)
        if kind == "CommitLanded":
            landings[event["id"]] = {"key": data["landing"], "about": data["landing"], "submission": data["submission"], "occurred": event.get("occurred"),
                                     "at": None, "answer": {"reviews": [], "projections": [], "ambiguousInputs": [], "jobs": {}}}
            uploads[event["id"]] = {"key": data["landing"], "about": data["landing"], "answer": {"logs": []}}
        elif kind == "FindingsNumbered":
            numbers[event["id"]] = {"key": data["line"], "about": data["line"], "answer": {"numbers": data["numbers"]}}
        elif kind == "LogsNeeded":
            uploads[cause]["answer"]["logs"] = sorted([log["session"], log["log"]] for log in data["logs"])
        elif kind == "CommitPrepared":
            private.add(data["attempt"])
        elif kind == "SubmissionSatisfied":
            over.add(data["attempt"])
        elif kind == "FollowUpDecided" and cause in landings:    # a request that was satisfied already has one too
            landings[cause] |= {"at": row["recorded"]["at"] / 1000, "code": row["recorded"].get("code")}
        elif kind == "ProjectionRequested":
            landings[cause]["answer"]["projections"].append(item)
        elif kind == "ReviewEvidenceAvailable":
            landings[cause]["answer"]["reviews"].append({"case": item} | {k: data[k] for k in ("job", "caller", "callerEntry") if k in data})
            evidence[event["id"]] = {"key": of_evidence(data["line"], item, data), "about": item}
        elif kind == "ReviewReady":
            evidence[cause]["answer"] = {"waitsFor": None, "member": None}
        elif kind == "ReviewRefused":
            evidence[cause]["answer"] = {"waitsFor": data["reason"], "member": None}
        elif kind == "PrepareReview":
            made[event["id"]] = {"plan": data["plan"], "registration": data["registration"], "receipts": data["jobs"]}
            if row["command"]["state"] == "recorded":
                requests[event["id"]] = {"key": event["id"], "about": event["id"], "answer": made[event["id"]] | {"published": False}}
        elif kind == "ReviewSettled":
            wrong = {} if data["current"] else {"current": False}    # the older side publishes no such review
            requests[event["id"]] = {"key": data["named"], "about": data["named"], "answer": next(made[name] for name in event["inputs"] if name in made) | {"published": True} | wrong}
        elif kind == "ReviewWaiting":
            if data["reason"] == "case-missing":
                sentence = "awaiting canonical case " + item
            elif data["reason"] == "caller-missing" and data.get("missing") == "comparison.json":
                sentence = "awaiting canonical comparison"
            else:
                sentence = SENTENCES[data["reason"]]
            evidence[cause]["answer"] = {"waitsFor": sentence, "member": data.get("missing", "comparison.json")}
        elif kind == "RegistrationUnclear":
            landings[cause]["answer"]["ambiguousInputs"].append({"directory": item, "reason": SENTENCES[data["reason"]]})
        elif kind == "JobReceiptObserved":
            landings[cause]["answer"]["jobs"][item] = [[r["reason"], r["level"]] for r in data["reasons"]]
    if len({row["key"] for row in landings.values()}) != len(landings):
        raise Problem("more than one CommitLanded names the same Git descriptor")
    if any("answer" not in row for row in evidence.values()):
        raise Problem("review evidence has no recorded decision. Check the journal and the rebuild instructions in factory/README.md")
    if undecided := [row for row in landings.values() if not row["at"]]:
        raise Problem(f"{len(undecided)} landing(s) are in the journal and nobody decided what follows")
    by_key = {name: {row["key"]: row for row in rows.values()} for name, rows in (
        ("landings", landings), ("uploads", uploads), ("numbers", numbers), ("reviews", evidence), ("requests", requests))}
    return by_key, private & over, began


def subject(line: str, case: str, data: dict) -> tuple:
    """What the landing replay retains after trimming a receipt."""
    return line, case, data.get("job"), data.get("caller"), data.get("callerEntry")


def of_evidence(line: str, case: str, data: dict) -> tuple:
    return subject(line, case, data), data.get("receipt")


def older_side() -> dict:
    """What the ledger says now, for each component of the replays: the landings and the evidence that the older side has finished with."""
    from factory.rules import review_inputs
    import replay
    found = {}
    for component in replay.components(COMPARED):
        found[component.name] = component, {}
        for event, answer in component.recorded(dark_box.REPO):
            if answer and "jobs" in answer:    # the journal says why somebody has to look, not the text for them
                answer["jobs"] = {job: [[seen["reason"], seen["level"]] for seen in all_] for job, all_ in answer["jobs"].items()}
            if answer and event.get("asked") is False:    # no request came of it
                answer = {"waitsFor": word, "member": None} if (word := review_inputs.refusal(answer["waitsFor"])) else None
            line = event.get("after") or event["revision"]
            key = event.get("descriptor") or event.get("request") or (of_evidence(line, event["case"], event) if "case" in event else line)
            found[component.name][1][key] = event["id"], line, answer
    return found


def compare(work, older: dict) -> dict:
    """Both sides' answers. The replays know which differences are explained. OLDER was read before the pass, so ours are never behind."""
    import replay
    mine, brought_in, began = answers(work)
    compared, omitted = {}, set()
    for name in COMPARED:
        ours, (component, theirs) = mine[name], older[name]
        explained = {(id_, pin): why for why, group in replay.known(component).items() for id_, pin in group.items()}
        alone = {key: (key if isinstance(key, str) else json.dumps(key), replay.agreement(None, row["answer"])) for key, row in ours.items() if key not in theirs}
        same, reasons, unexplained = 0, Counter(explained[one] for one in alone.values() if one in explained), []
        # Until the older side has seen all evidence for a case, it can still wait where we no longer do. So nothing of the case is compared.
        ahead = {key: one for key, one in alone.items() if one not in explained}
        behind, waiting = {ours[key]["about"] for key in ahead}, len(ahead)
        for key, (id_, line, old) in theirs.items():
            new = ours.get(key)
            if new and new["about"] in behind:
                waiting += 1
                continue
            # Only a difference already reported at the landing can account for a missing review.
            if name == "landings" and old and new:
                omitted.update(subject(line, r["case"], r) for r in old["reviews"] if r not in new["answer"]["reviews"])
            if old is None and (new or name == "requests") or (not new and name == "reviews" and key[0] in omitted):
                reasons[NO_ANSWER[name] if old is None else NOT_OURS] += 1
            elif new and replay.same(old, new["answer"]):
                same += 1
            elif why := explained.get((id_, pin := replay.agreement(old, new and new["answer"]))):
                reasons[why] += 1
            else:
                unexplained.append({"id": id_, "line": line, "pin": pin,
                                    "what": replay.difference(old, new["answer"]) if new else ["only the older side has an answer"]})
        compared[name] = {"all": len(ours.keys() | theirs.keys()), "same": same, "explained": dict(reasons.most_common()), "unexplained": unexplained,
                          "waiting": waiting, "ahead": [{"id": id_, "pin": pin} for id_, pin in ahead.values()]}
    landings, component = mine["landings"].values(), older["landings"][0]
    fresh = live(landings, {rules for component, _ in older.values() for rules in component.WATCH}, began)
    return {"compared": compared, "broughtIn": component.still_open(dark_box.REPO, brought_in),
            "last": max((row["occurred"] for row in landings if row["occurred"]), default=None),
            "live": len(fresh), "briefs": component.brief_count(dark_box.REPO, [row["submission"] for row in fresh])}


def live(rows, rules, began: float | None) -> list[dict]:
    """The landings that were decided soon after they happened, by landed code no older than the last change to these RULES."""
    if began is None:
        return []
    line, paths = PREFIX + "line", [Path(module.__file__).relative_to(ROOT).as_posix() for module in rules]
    since = git("log", "-1", "--first-parent", "--format=%H", line, "--", *paths)
    current = {oid[:12] for oid in (since, *git("rev-list", "--first-parent", f"{since}..{line}").split())} if since else set()
    # A new journal imports recent history too. Only later landings can count as live.
    return [row for row in rows if row["occurred"] and row["code"] in current
            and (occurred := datetime.fromisoformat(row["occurred"]).timestamp()) > began
            and 0 <= row["at"] - occurred < LIVE.total_seconds()]


def places() -> list[str]:
    """Where Git is: the main line, both records of landings, and who does what."""
    return git("for-each-ref", "--format=%(objectname)", *(PREFIX + name for name in ("line", "journal", "record", "control"))).split()


def head(at: Path) -> str | None:
    """Where the journal is now. A restored or half-made one is not where the last pass left it."""
    try:
        return open_journal(at, "dark-run").status()["head"]
    except Exception:
        return None


def one_pass(here: Path, before: dict) -> dict:
    """Look whether anything is new or still open. If so, let the box catch up, and compare."""
    at = here / "journal"
    refs = places()
    status = {**before, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "refs": refs}
    open_ = (before.get("problem") or any(found["waiting"] or found["unexplained"] for found in before.get("compared", {}).values())
             or any(one["open"] for one in before.get("effects", {}).values()))
    if (before.get("refs"), before.get("form")) == (refs, dark_box.FORM) and not open_ and before.get("journal") and before["journal"] == head(at):
        return status
    status.pop("problem", None)
    try:
        if at.exists() and before.get("form") != dark_box.FORM:
            shutil.rmtree(at)
        at.mkdir(exist_ok=True)
        # A failed replacement must leave the old form due for replacement on the next pass.
        status["form"] = dark_box.FORM
        older = older_side()
        done = subprocess.run(box(at, sys.executable, "-m", "factory.services.dark_box", str(at), str(dark_box.REPO)),
                              capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if done.returncode:
            raise Problem((done.stderr.strip().splitlines() or [f"the box ended with {done.returncode}"])[-1][:400])
        code = json.loads(done.stdout)["code"]
        work = open_journal(at, "dark-run", code)
        status |= {"code": code, "effects": effects.work_off(Authority(dark_box.REPO), work, before.get("effects", {})), **compare(work, older)}
        status["journal"] = head(at)
    except Problem as no:
        status["problem"] = str(no)
    except Exception as no:
        traceback.print_exc()
        status["problem"] = told(no)
    return status


def bind(here: Path, before: dict) -> None:
    """Under the folder lock, remember whose journal this is before any pass can replace it."""
    current = str(dark_box.REPO)
    marker = here / "repository"
    if (owner := before.get("repository", current)) != current:
        raise Problem(f"{here} belongs to the dark run of {owner}")
    try:
        owner = marker.read_text()
    except FileNotFoundError:
        # A folder from an older version has only the status. Never let a stand-in claim that folder.
        if "repository" not in before and dark_box.REPO != ROOT and (here / "status.json").exists():
            raise Problem(f"{here} belongs to an earlier dark run")
        pending = here / "repository.new"
        pending.write_text(current)
        pending.replace(marker)
        return
    if owner != current:
        raise Problem(f"{here} belongs to the dark run of {owner}")


def follow(part: str, area) -> None:
    """One pass of one part, in a folder of its own. It says once what somebody has to look at."""
    here = folder(part)
    here.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (here / "lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Problem("another pass of the dark run is at work") from None
        before = area.known() or {}
        bind(here, before)
        status = area.one_pass(here, before) | {"repository": str(dark_box.REPO)}
        (here / "status.new").write_text(json.dumps(status, indent=1) + "\n")
        (here / "status.new").replace(here / "status.json")
    now = datetime.now(timezone.utc)
    if (new := area.trouble(status, now)) != area.trouble({**before, "at": status["at"]}, now) and new:
        print(new, file=sys.stderr)    # once, not every minute


def main() -> None:
    """Every part has its turn, also if another one can't have it."""
    wrong = []
    for part, name in PARTS.items():
        try:
            follow(part, importlib.import_module(name))
        except Problem as no:
            wrong.append(str(no))
        except Exception as no:
            traceback.print_exc()
            wrong.append(told(no))
    if wrong:
        raise Problem(". ".join(wrong))


if __name__ == "__main__":
    try:
        main()
    except Problem as no:
        raise SystemExit(str(no)) from None
