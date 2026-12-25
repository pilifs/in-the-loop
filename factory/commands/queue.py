"""Briefs and their order."""
from ..areas import ROOT, load, tool, whole
from ..run import CHANGE, START, Answer, Refused, command
from ..words import cut, home, when


def view() -> dict:
    """The one queue of this machine, which lies in the watcher's checkout."""
    queue = load("factory.briefs.brief_queue")
    try:
        return queue.describe(ROOT if (ROOT / queue.QUEUE).is_file() else queue.watcher_root(ROOT))
    except ValueError as no:
        raise Refused(str(no)) from None


def said(view: dict, short: bool = False) -> list[str]:
    hold, aside = view.get("hold") or {}, view["deadLetter"]
    away = {row["name"] for row in aside}
    rows = [row for row in view["queue"] if row["state"] not in ("done", "removed") and row["name"] not in away]
    working, waiting = [r for r in rows if r["state"] != "queued"], [r for r in rows if r["state"] == "queued"]
    lines = [f"on hold since {when(hold.get('at') or hold.get('since'))}: {cut(hold.get('reason'))}" if hold else "the queue is running"]
    if plan := view.get("plannedHold"):
        lines += [] if plan.get("heldSince") else [f"to be held {'again ' if hold else ''}after {', '.join(plan['awaited']) or 'the next step'}: "
                                                   f"{cut(plan.get('reason') or 'planned ' + when(plan['since']))}"]
        lines += [f"goes on to its landing under the hold: {', '.join(plan['goesOn'])}"] if plan["goesOn"] and not short else []
        lines += [f"lands its setup under the hold, the domain run waits: {', '.join(plan['landsSetup'])}"] if plan["landsSetup"] and not short else []
        lines += [f"the hold stops the early setup of {', '.join(plan['stopsSetups'])}"] if plan["stopsSetups"] else []
    line = lambda row: f"{row['name']}  {row['state']}, next {row['nextStep'] or 'nothing'}  ({cut(row['agent'].split(', session')[0], 60)})"
    if short:
        lines.append(f"at work: {', '.join(r['name'] for r in working) or 'nothing'}. Waiting: {len(waiting)}" + (f", first {waiting[0]['name']}" if waiting else ""))
    else:
        lines += [f"at work: {len(working) or 'nothing'}", *(f"  {line(r)}" for r in working)]
        lines += [f"waiting: {len(waiting) or 'nothing'}", *(f"  {line(r)}" for r in waiting)]
    lines += [f"needs a person: {row['run']}: {cut(row.get('reason'))}" for row in view["needsAPerson"]]
    if not short:
        lines += [f"set aside: {r['name']}  since {when(r.get('since'))}: {cut((r.get('blocker') or {}).get('why'), 110)}" for r in aside]
        lines.append(f"finished: {sum(r['state'] == 'done' for r in view['queue'])}")
    return lines


@command("queue list", replaces=["brief_queue.py list", "brief_queue.py status"])
def listing():
    """The briefs at work, what comes next, holds, and what is stuck."""
    data = view()
    return Answer(said(data), data)


def noted(note) -> str:
    """What the queue wrote down about a step: how it ended, when, and why where it says so."""
    if not isinstance(note, dict):
        return cut(note, 400)
    return " ".join(str(part) for part in (note.get("status"), when(note["at"]) if note.get("at") else None) if part) + (
        f": {cut(note['reason'], 300)}" if note.get("reason") else "")


def one(row: dict) -> list[str]:
    costs = row.get("costs") or {}
    return [f"{row['name']}  {row['state']}" + (f", next {row['nextStep']}" if row["nextStep"] else ""),
            f"  agent: {row['agent']}", *([f"  review: {row['review']}"] if row.get("review") else []),
            *(f"  {phase} run: {run}" + (f"  ${costs[phase]['usd']:.2f}" if phase in costs else "") for phase, run in row["runs"].items()),
            *(f"  {word}: {noted(row[key])}" for word, key in (("problem", "problem"), ("waits for", "waitingFor"), ("reviewed", "reviewNote"),
                                                              ("last changes", "finalNote")) if row.get(key)),
            f"  text: {home(row['source'])}"]


@command("brief show", replaces=["brief_queue.py list", "brief_queue.py intake show"])
def show(name):
    """Settings, runs, cost and state of one brief."""
    rows = view()["queue"]
    row = next((r for r in rows if r["name"] == name), None)
    if row is None:
        near = [r["name"] for r in rows if name in r["name"]]
        raise Refused(f"no brief is called {name}" + (f". Close: {', '.join(near[:6])}" if near else ""), next="queue list")
    runs = [run.split(" ")[0] for run in row["runs"].values()]
    return Answer(one(row), row, next=f"run show {runs[-1]}" if runs else "")


QUEUE = "llm-dlc/tools/brief_queue.py"


@command("queue next", START, replaces=["brief_queue.py next"])
def following(*, finished: "RUN" = None):
    """Land what has finished and start what is due. For the queue's watcher.

    --finished names the run that stopped."""
    return whole(tool(QUEUE, "next", *(["--finished", finished] if finished else []), slow=True))


@command("queue hold", CHANGE, replaces=["brief_queue.py hold"])
def hold(name=None, *, reason: "TEXT", after: "NAME" = (), finish_setup: "NAME" = ()):
    """Let what runs finish and start nothing new.

    With a name, only that brief waits. --after holds the queue once these briefs have landed. They may be running now, and
    `queue list` shows the plan until then. --finish-setup lets an early setup that is under way finish as well.

    Without --after a brief at work stops before its review and its final pass."""
    return whole(tool(QUEUE, "hold", *([name] if name else []), *(["--after", *after] if after else []),
                      *(["--finish-setup", *finish_setup] if finish_setup else []), "--reason", reason))


@command("queue resume", CHANGE, replaces=["brief_queue.py resume"])
def resume():
    """End a hold of the queue, or withdraw a planned one.

    Read its reason in `queue list` first. A hold that the user set is the user's to end."""
    return whole(tool(QUEUE, "resume"))
