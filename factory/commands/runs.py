"""Agents at work, each on one brief or one task."""
from ..areas import ROOT, load, tool, whole
from ..run import CHANGE, LATER, Answer, Refused, command
from ..words import cut, home, when


def place(name: str = "") -> object:
    """The checkout that keeps the runs: the watcher's, unless this one holds the run asked for."""
    if name and (ROOT / f"llm-dlc/loop-summaries/single-{name}").is_dir():
        return ROOT
    queue = load("queue_state")
    try:
        return queue.watcher_root(ROOT)
    except queue.Problem as no:
        raise Refused(str(no)) from None


def known() -> list[dict]:
    return load("single_run").known_runs(place())


def at_work(rows: list[dict]) -> list[str]:
    working = [r for r in rows if r["running"]]
    return [*(f"needs a person: {r['name']}: {cut(r['needs'])}" for r in rows if r.get("needs")),
            *(f"{r['name']}  since {when(r['started'])}, in {r['workspace']}" for r in working)] or ["none at work"]


def said(r: dict) -> list[str]:
    cycle, turns = r["cycle"] or {}, r["turnCosts"] or {}
    head = f"running for {r['elapsed']}" if r["running"] else (
        f"ended {when(r['ended'])}, {'landed as ' + r['landed'].split()[0][:12] if r.get('landed') else 'not landed'}")
    lines = [f"{r['name']}  {head}", f"  {r['client']} {r['model']} {r['effort'] or ''} in {r['workspace']}{' (gone)' if r.get('workspaceGone') else ''}, session {r['session']}"]
    if r.get("needs"):
        lines.append(f"  needs a person: {cut(r['needs'].get('say'))}")
    if r["question"]:
        lines.append(f"  asks (question {r['question']['n']}): {r['question']['type']}")
    lines.append(f"  cycle {cycle.get('cycle', '-')} {cycle.get('state') or ''}" + (f", last output {cycle['lastOutput']}" if cycle.get("lastOutput") else "")
                 + (f", ${r['spent']:.2f}" if r["spent"] is not None else "") + (f" in {turns['turns']} turns" if turns.get("turns") else ""))
    if not r.get("workspaceGone"):  # its commits and its record went with it
        lines.append(f"  commits: {len(r['commits'])}" + (f", last: {cut(r['commits'][-1].partition(' ')[2], 90)}" if r["commits"] else ""))
        lines += [f"  record: {home(r['record'])}"] if r.get("record") else []
    return [*lines, *([f"  output: {home(r['output'])}"] if r.get("output") else [])]


@command("run show", replaces=["single_run.py status", "single_run.py list"])
def show(name=None):
    """Where a run stands: cycle, cost, commits and an open question.

    Without a name, the runs at work and the last five that ended."""
    if name is None:
        rows = known()
        ended = sorted((r for r in rows if not r["running"] and r["ended"]), key=lambda r: r["ended"], reverse=True)
        return Answer([*at_work(rows), *(f"ended {when(r['ended'])}: {r['name']}" for r in ended[:5])], rows)
    runs = load("single_run")
    try:
        data = runs.state(runs.Run(place(name), name), jobs=False)
    except (runs.Problem, runs.run_common.Problem) as no:
        raise Refused(str(no), next="factory run show") from None
    return Answer(said(data), data, next="factory job list" if data["running"] else "")


RUNS = "llm-dlc/tools/single_run.py"


@command("run wait", replaces=["single_run.py wait"])
def wait(name, *, timeout: "SECONDS" = 3300):
    """Wait until a run asks something, ends or is due for a summary.

    For its watcher, who acts on the answer. Exit code 3 when nothing happened in time."""
    return whole(tool(RUNS, "wait", name, "--timeout", str(timeout)), {3: LATER})


@command("run answer", CHANGE, replaces=["single_run.py answer"])
def answer(name, verdict: "continue|stop", *, reason: "TEXT", confidence: "high|medium" = "high"):
    """Tell a run that asks whether it goes on, and why. For its watcher."""
    return whole(tool(RUNS, "answer", name, verdict, "--reason", reason, "--confidence", confidence))
