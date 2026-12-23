"""Commits, and what became of them."""
from collections import Counter

from ..areas import ROOT, load
from ..run import LATER, Answer, Refused, command
from ..words import cut, when

LINE = "refs/itl/writer/v1/line"
PLACES = (("the line", LINE), ("develop", "refs/remotes/origin/develop"), ("main", "refs/remotes/origin/main"))


def git(*words) -> str | None:
    """What Git says, or None when it says no."""
    asked = load("git_objects").git(ROOT, "--no-replace-objects", *words, data=b"")
    return asked.stdout.decode(errors="replace").strip() if asked.returncode == 0 else None


def commit(revision: str) -> dict | None:
    sha = git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{revision}^{{commit}}")
    if not sha:
        return None
    details = git("log", "-1", "--no-show-signature", "--format=%cI%n%s", sha)
    if not details:
        raise Refused(f"cannot read commit {sha}")
    made, _, summary = details.partition("\n")
    return {"commit": sha, "summary": summary, "made": made,
            "on": {name: git("merge-base", "--is-ancestor", sha, ref) is not None for name, ref in PLACES if git("rev-parse", "--verify", "--quiet", ref)}}


def line() -> dict:
    """The last landing, and the service that does what follows from one."""
    writer = load("commit_writer").Authority(ROOT)
    service = load("writer_maintenance").health(writer) if git("rev-parse", "--verify", "--quiet", LINE) else {}
    return {"last": commit(LINE) or commit("HEAD"), "maintenance": {k: service.get(k) for k in ("state", "operation", "restart")}}


def said_line(data: dict) -> list[str]:
    last, service = data["last"], data["maintenance"]
    lines = [f"last {last['commit'][:12]} at {when(last['made'])}: {cut(last['summary'], 90)}" if last else "no commit yet"]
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
    """Where a commit has landed, and what still follows from it.

    Returns 3 when the follow-up ledger for a commit on the writer line is unavailable.
    """
    data = commit(revision)
    if data is None:
        raise Refused(f"no commit {revision} here. Give a Git commit ID")
    data["followUp"] = []
    if data["on"].get("the line"):
        import sqlite3
        writer = load("commit_writer").Authority(ROOT)
        try:
            with load("writer_ledger").Ledger(writer.directory / "events.sqlite", readonly=True) as ledger:
                data["followUp"] = ledger.lookup(commit=data["commit"], deliveries=True)
        except (sqlite3.Error, ValueError) as exc:
            raise Refused(f"cannot read follow-up work for {data['commit'][:12]} on the line: {exc}", LATER) from None
    return Answer(said(data), data)
