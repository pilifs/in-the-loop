"""Commits, and what became of them."""
import json
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from ..areas import ROOT, Said, load, tool
from ..run import CHANGE, NO, START, WRONG, Answer, Refused, command
from ..words import cut, when
from . import tests

LINE = "refs/itl/writer/v1/line"
PLACES = (("the line", LINE), ("develop", "refs/remotes/origin/develop"), ("main", "refs/remotes/origin/main"))


def git(*words) -> str | None:
    """What Git says, or None when it says no."""
    asked = subprocess.run(["git", "-C", str(ROOT), *words], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return asked.stdout.strip() if asked.returncode == 0 else None


def commit(revision: str) -> dict | None:
    sha = git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{revision}^{{commit}}")
    if not sha:
        return None
    made, summary = git("log", "-1", "--format=%cI%n%s", sha).split("\n", 1)
    return {"commit": sha, "summary": summary, "made": made,
            "on": {name: git("merge-base", "--is-ancestor", sha, ref) is not None for name, ref in PLACES if git("rev-parse", "--verify", "--quiet", ref)}}


def line() -> dict:
    """The last landing, and the service that does what follows from one."""
    writer = load("commit_writer").Authority(ROOT)
    service = load("writer_maintenance").health(writer) if git("rev-parse", "--verify", "--quiet", LINE) else {}
    return {"last": commit(LINE) or commit("HEAD"), "maintenance": {k: service.get(k) for k in ("state", "operation", "restart")}}


def said_line(data: dict) -> list[str]:
    last, service = data["last"], data["maintenance"]
    lines = [f"last {last['commit'][:12]} at {when(last['made'])}: {cut(last['summary'], 90)}"]
    if service["state"]:
        lines.append(f"maintenance is {service['state']}" + (f", needs a restart: {service['restart']}" if service.get("restart") else ""))
    return lines


def said(data: dict) -> list[str]:
    on = [name for name, there in data["on"].items() if there]
    lines = [f"{data['commit'][:12]}  {data['summary']}", f"  made {when(data['made'])}, {'on ' + ', '.join(on) if on else 'not landed'}"]
    if "the line" in on:
        states = Counter(d["state"] for d in data["followUp"])
        lines.append("  follow-up work: " + (", ".join(f"{n} {s}" for s, n in states.most_common()) or "none on record"))
        lines += [f"    {d['consumer']} is {d['state']}" for d in data["followUp"] if d["state"] != "done"]
    return lines


@command("change show", replaces=["sync.py writer status --commit"])
def show(revision="HEAD"):
    """Where a commit has landed, and what still follows from it."""
    data = commit(revision)
    if data is None:
        raise Refused(f"no commit {revision} here. Give a Git commit ID")
    data["followUp"] = []
    if data["on"].get("the line"):
        with load("commit_writer").Authority(ROOT).ledger() as ledger:
            data["followUp"] = ledger.lookup(commit=data["commit"], deliveries=True)
    return Answer(said(data), data)


RUNNER, GUIDES, RETIRED = tests.RUNNER, "llm-dlc/tools/doc_links.py", "llm-dlc/tools/retired.py"


def changed(since: str | None = None) -> list[str]:
    """The files that are not committed yet, or that changed since a revision."""
    asked = subprocess.run(["jj", "diff", "--name-only", *(["--from", since, "--to", "@"] if since else [])],
                           cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if asked.returncode:
        raise Refused(asked.stderr.strip()[:300] or "jj can't say what changed")
    return asked.stdout.splitlines()


def checks(files: list[str], since: str | None) -> dict[str, tuple]:
    """What to ask before a commit. The register of the tests takes a while, and only a changed test can break it."""
    from_ = ("--from", since) if since else ()
    about_tests = [f for f in files if f.rsplit("/", 1)[-1].startswith("test_") or "/tests/" in f]
    return {"tests": (RUNNER, "run", "--changed", *from_), "guides": (GUIDES, *(from_ or ("--changed",))), "retired names": (RETIRED, "check"),
            **({"test register": (RUNNER, "lint")} if about_tests else {})}


def said_check(name: str, run: Said) -> list[str]:
    word = "STOP" if run.code else "ok  "
    if name == "tests" and tests.account(run.text):
        first, *rest = tests.said(run, 0)
        return [f"{word}  {first.partition(' (')[0]}", *rest]
    return [f"{word}  {name}", *(run.end(5) if run.code else [])]


@command("change check", replaces=["test_costs.py run --changed", "doc_links.py --changed", "retired.py check", "test_costs.py lint"])
def check(*, from_: "REV" = None):
    """What would stop a commit: quick tests, links, retired names and the test register."""
    files = changed(from_)
    if not files:
        raise Refused("nothing has changed")
    asked = checks(files, from_)
    with ThreadPoolExecutor(len(asked)) as side_by_side:
        done = dict(zip(asked, side_by_side.map(lambda words: tool(*words), asked.values())))
    stop = [name for name, run in done.items() if run.code]
    return Answer([line for name, run in done.items() for line in said_check(name, run)],
                  {name: {"exit": run.code, "log": str(run.log)} for name, run in done.items()}, code=NO if stop else 0,
                  next="factory test add FILE ..." if stop == ["test register"] else "" if stop else "factory change commit -m SUMMARY -m PARAGRAPH")


def receipt_of(run: Said) -> dict:
    """The writer's receipt, which its tools print last."""
    last = next((row for row in reversed(run.text.splitlines()) if row.startswith("{")), "{}")
    return json.loads(last)


def said_commit(receipt: dict, summary: str, left: list[str]) -> list[str]:
    state = {"prepared": "prepared, waits for its landing"}.get(receipt.get("state"), receipt.get("state"))
    errors = (receipt.get("integrity") or {}).get("errors")
    return [f"{(receipt.get('candidate') or receipt.get('commit') or '')[:12]}  {summary}", f"  {state}" + (f", {errors} error(s)" if errors is not None else ""),
            f"  submission: {receipt.get('submission')}", f"  left uncommitted: {', '.join(left[:6]) or 'nothing'}" + (f" and {len(left) - 6} more" if len(left) > 6 else "")]


@command("change commit", CHANGE, replaces=["sync.py commit"])
def commit_change(*, m: "TEXT" = (), only: "PATH" = ()):
    """Commit your files, after `change check`.

    The first -m is the summary: what the commit does, as an order, in at most 72 characters. Each further -m is a
    paragraph for a reader who did not see the conversation: what changed, why, and how it was verified. With --only the
    commit takes these whole files and leaves the rest, which a checkout shared with other sessions needs."""
    if not m:
        raise Refused("say what changed: -m SUMMARY -m PARAGRAPH", WRONG)
    done = tool("llm-dlc/tools/sync.py", "commit", *(["--only", *only] if only else []), *(word for text in m for word in ("-m", text)))
    receipt = receipt_of(done)
    if done.code or not receipt.get("state"):
        return Answer([f"not committed (exit {done.code})", *done.end()], {"exit": done.code, "log": str(done.log)}, code=NO)
    left = changed()
    return Answer(said_commit(receipt, m[0], left), {**receipt, "left": left})


def said_landing(receipt: dict) -> list[str]:
    checked = receipt.get("integrity") or {}
    incoming, onto = (receipt.get("incoming") or receipt.get("candidate") or "")[:12], (receipt.get("before") or "")[:12]
    return [f"{incoming}  {receipt['state']}" + (f", onto {onto}" if onto else ""),
            f"  {checked.get('commits', '?')} commits, {checked.get('errors', '?')} errors, integrity {checked.get('status', 'not checked')}"]


def landing(revision: str, *words, **how) -> Answer:
    done = tool("llm-dlc/tools/sync.py", "writer", "land-candidate", revision, *words, **how)
    receipt = receipt_of(done)
    if done.code or not receipt.get("state"):
        return Answer([f"{revision} does not land as it is (exit {done.code})", *done.end()], {"exit": done.code, "log": str(done.log)}, code=NO)
    return Answer(said_landing(receipt), receipt)


@command("change preview", replaces=["sync.py writer land-candidate REV --dry-run"])
def preview(revision):
    """What landing a prepared revision would do. Nothing is landed.

    It names conflicts and integrity errors. The checkout that lands is asked, also from a private workspace."""
    return landing(revision, "--dry-run", root=load("queue_state").watcher_root(ROOT))


@command("change land", START, replaces=["sync.py writer land-candidate"])
def land(revision):
    """Land a prepared revision on the line. The watcher does this when the user has asked for it.

    A conflict in the sources is kept in a workspace of its own, for the watcher to resolve. Look at `change preview`
    first."""
    return landing(revision, "--prepare-on-conflict", slow=True)


@command("workspace fix", CHANGE, replaces=["unstale.py"])
def fix():
    """Put a stale workspace right, and keep the edits in it.

    Read the files it restored before you go on."""
    done = tool("llm-dlc/tools/unstale.py")
    return Answer(done.text.strip().splitlines() or ["nothing to do"], {"exit": done.code, "log": str(done.log)}, code=NO if done.code else 0)
