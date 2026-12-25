"""Which compactions during a run's turns were put to its watcher, as the loops of past runs logged them.

Until 2026-12-25 only a compaction with no commit since the last look asked. Each compaction in a case has its second in
the turn, whether the run had committed since, and for how long its question was open."""
from datetime import datetime
from pathlib import Path
import re
import subprocess

from factory.briefs import compaction_watch

WATCH = [compaction_watch]
OUTSIDE_GIT = True
LINE = re.compile(r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\] (.*)")
TURN = re.compile(r"cycle \d+: the instruction is ")
NEXT = re.compile(r"cycle \d+[: ]|no cycles left|summarizing the run|Stopped|the run is to stop")
ASKED = re.compile(r"compacted( after a commit| with no commit|)\b.*: asking the conductor \(event")
SETTLED = re.compile(r"the conductor says |no verdict from the conductor|the turn ended before the conductor")
OPEN = 900  # seconds a question stays open if nobody answers it


def history():
    listed = subprocess.run(["git", "-C", Path(__file__).parents[2], "worktree", "list", "--porcelain"], capture_output=True, text=True, check=True)
    folders = [Path(line[9:], "llm-dlc/loop-summaries") for line in listed.stdout.splitlines() if line.startswith("worktree ")]
    for log in sorted(log for folder in folders for log in folder.glob("single-*/loop.log")):
        yield from turns(log.parent.name, log.read_text(errors="replace"))


def turns(name, log):
    """The turns that are over and in which the session compacted, each as (id, input, recorded answer)."""
    began, found, asked, n = None, [], [], 0
    for at, said in LINE.findall(log):
        at = datetime.fromisoformat(at)
        if TURN.match(said):
            began, found, asked, n = at, [], [], n + 1
        elif began is None:
            continue
        elif said.startswith("compacted (auto)"):
            found.append({"at": int((at - began).total_seconds()), "committed": True})
            asked.append(False)
        elif found and (question := ASKED.match(said)):
            found[-1].update(committed={" after a commit": True, " with no commit": False}.get(question[1]), open=OPEN)
            asked[-1] = True
        elif SETTLED.match(said):
            row = next(row for row, was in zip(reversed(found), reversed(asked)) if was)
            row["open"] = int((at - began).total_seconds()) - row["at"]
        elif found and said.startswith("could not read the last commit"):
            found[-1]["committed"] = None
        elif NEXT.match(said):
            if found:
                yield f"{name}/{n}", {"compactions": found}, {"asks": asked}
            began = None  # a turn that still runs isn't a record yet


def answer(turn):
    if "settlements" in turn:
        # Only explicit observations establish who could honor stop and whether
        # the turn had ended by the last read. Do not infer either from duration.
        return [compaction_watch.settlement(**row) for row in turn["settlements"]]
    asks, says, until, seen = [], [], 0, 0
    for row in turn["compactions"]:
        asks.append(compaction_watch.asks("auto", row["at"] < until))
        if asks[-1]:
            until = row["at"] + row.get("open", OPEN)
            commit = None if row["committed"] is None else {"change": seen + 1 if row["committed"] else seen, "at": 0}
            said = compaction_watch.question(commit, seen, not says, row["at"], 0, row["at"])
            says.append(said["commitSince"])
            seen = commit["change"] if commit else seen
    return {"asks": asks, "commitSince": says}
