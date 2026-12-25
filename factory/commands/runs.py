"""Agents at work, each on one brief or one task."""
import re

from ..areas import ROOT, load, tool, whole
from ..run import CHANGE, LATER, Answer, command
from ..words import cut, home, when


def place(name: str = "") -> object:
    """The checkout that keeps the runs: the watcher's, unless this one holds the run asked for."""
    if name and (ROOT / f"llm-dlc/loop-summaries/single-{name}").is_dir():
        return ROOT
    return load("factory.briefs.queue_state").watcher_root(ROOT)


def known() -> list[dict]:
    return load("factory.briefs.single_run").known_runs(place())


def at_work(rows: list[dict]) -> list[str]:
    working = [r for r in rows if r["running"]]
    return [*(f"needs a person: {r['name']}: {cut(r['needs'])}" for r in rows if r.get("needs")),
            *(line for r in working for line in (f"{r['name']}  since {when(r['started'])}, in {r['workspace']}", *urgent(r)))] or ["none at work"]


TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)")


def stop_said(stop: dict) -> str:
    """That a stop was asked proves neither that the agent has heard of it nor that its turn is over, so each is said."""
    at = lambda stamp: f" {when(stamp)}" if TIME.fullmatch(str(stamp)) else ""  # nothing else is repeated here
    agent = str(stop.get("agent") or "").partition(": ")[0]  # what follows explains it
    if agent.startswith("was told at "):
        agent = "was told" + at(agent.removeprefix("was told at "))
    turn = stop.get("turn") if agent != "has ended its turn" else None
    return (f"  {'overdue stop' if stop.get('late') else 'stop'}, asked{at(stop.get('asked'))}: "
            + (f"the agent {agent}" if agent else "not known if the agent was told") + (f", its turn is {turn}" if turn else ""))


def scratch_said(kept: dict) -> list[str]:
    """What is wrong with the last copy of the scratch, and how much newer work a copy holds. Never a reason or a name."""
    wrong = ["failed"] if kept.get("failed") else []
    if kept.get("notCompared") or not wrong and "since" not in kept:
        wrong.append("was not compared with the last commit")
    rows, says = kept.get("newer") or [], [f"the last copy {' and '.join(wrong)}"] if wrong else []
    if rows:  # they are of the last copy that was compared, and only so many folders are kept
        most = load("factory.briefs.scratch_newer").ROWS
        says.append(f"{'an earlier' if wrong else 'the last'} copy has work newer than the last commit "
                    f"({'at least ' if len(rows) >= most else ''}{sum(row['files'] for row in rows)} file(s) in {len(rows)} folder(s))")
    return [f"  scratch: {', '.join(says)}"] if says else []


def urgent(r: dict) -> list[str]:
    """What its watcher acts on. The list of runs has it too, for a run at work."""
    return [*(["  not known if it asks something: its events can't be read"] if r.get("unread") else []),
            *([f"  asks (question {r['question']['number']}): {r['question']['type']}"] if r.get("question") else []),
            *([stop_said(r["stop"])] if r.get("stop") else []), *(scratch_said(r["scratch"]) if r.get("scratch") else [])]


def said(r: dict) -> list[str]:
    cycle, turns = r["cycle"] or {}, r["turnCosts"] or {}
    head = f"running for {r['elapsed']}" if r["running"] else (
        f"ended {when(r['ended'])}, {'landed as ' + r['landed'].split()[0][:12] if r.get('landed') else 'not landed'}")
    lines = [f"{r['name']}  {head}", f"  {r['client']} {r['model']} {r['effort'] or ''} in {r['workspace']}{' (gone)' if r.get('workspaceGone') else ''}, session {r['session']}"]
    if r.get("needs"):
        lines.append(f"  needs a person: {cut(r['needs'].get('say'))}")
    lines += urgent(r)
    lines.append(f"  cycle {cycle.get('cycle', '-')} {cycle.get('state') or ''}" + (f", last output {cycle['lastOutput']}" if cycle.get("lastOutput") else "")
                 + (f", ${r['spent']:.2f}" if r["spent"] is not None else "") + (f" in {turns['turns']} turns" if turns.get("turns") else ""))
    if not r.get("workspaceGone"):  # its commits and its record went with it
        lines.append(f"  commits: {len(r['commits'])}" + (f", last: {cut(r['commits'][-1].partition(' ')[2], 90)}" if r["commits"] else ""))
        lines += [f"  record: {home(r['record'])}"] if r.get("record") else []
    return [*lines, *([f"  output: {home(r['output'])}"] if r.get("output") else [])]


@command("run show", replaces=["single_run.py status", "single_run.py list"])
def show(name=None):
    """Where a run stands: cycle, cost, commits and an open question.

    It also says if a stop is under way or overdue, and if a copy of the scratch failed or holds newer work.
    Without a name, the runs at work and the last five that ended. A run at work then
    names an open question, an overdue stop and a failed copy."""
    if name is None:
        rows = known()
        ended = sorted((r for r in rows if not r["running"] and r["ended"]), key=lambda r: r["ended"], reverse=True)
        return Answer([*at_work(rows), *(f"ended {when(r['ended'])}: {r['name']}" for r in ended[:5])], rows)
    runs = load("factory.briefs.single_run")
    data = runs.state(runs.Run(place(name), name), jobs=False)
    return Answer(said(data), data, next="job list" if data["running"] else "")


RUNS = "llm-dlc/tools/single_run.py"


@command("run wait", replaces=["single_run.py wait"])
def wait(name, *, timeout: "SECONDS" = 3300):
    """Wait until a run asks something, ends or is due for a summary.

    For its watcher, who acts on the answer. Exit code 3 when nothing happened in time."""
    return whole(tool(RUNS, "wait", name, "--timeout", str(timeout)), {3: LATER})


@command("run answer", CHANGE, replaces=["single_run.py answer"])
def answer(name, verdict: "continue|stop", *, question: "NUMBER" = "", reason: "TEXT", confidence: "high|medium" = "high"):
    """Tell a run that asks whether it goes on, and why. For its watcher.

    NUMBER is the question's, as `run wait` prints it. Without it the run gets no answer."""
    return whole(tool(RUNS, "answer", name, verdict, *(["--question", question] if question else []), "--reason", reason, "--confidence", confidence))
