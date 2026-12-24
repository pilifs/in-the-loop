"""What could be told to other projects."""
from collections import Counter

from ..areas import ROOT, load
from ..run import NO, Answer, Refused, command
from ..words import cut
from . import results as cases

KIND = {"report": "report", "ask": "question"}


def view() -> list[dict]:
    return load("upstream_results").results(ROOT)


def plain(rows: list[dict]) -> list[dict]:
    """Without what only the text of a report needs."""
    return [{key: value for key, value in row.items() if key not in ("parts", "strength")} for row in rows]


def line(row: dict) -> str:
    parts = row["url"].split("/")[3:7]
    project = "/".join(parts[:2]) + (f" #{parts[3]}" if len(parts) == 4 else "")
    more = f" (and {row['alike']} more of the same cause)" if row["alike"] else ""
    return f"{row['id']}  {KIND.get(row['outcome'], 'result'):8} {project}: {cut(row['title'], 110)}{more}"


def short(rows: list[dict]) -> str:
    """One line for `factory now`."""
    steps = Counter(row["step"] for row in rows)
    return f"{steps['file'] or 'nothing'} ready for you, {sum(steps[step] for step in load('upstream_results').FOR_AN_AGENT)} for an agent: python3 factory upstream"


@command("upstream")
def upstream(project=""):
    """What could be told to other projects: what is ready for you, and what still needs an agent.

    PROJECT, such as spring-boot, shows its results one by one, each with what it needs next.
    """
    tool = load("upstream_results")
    rows = [row for row in view() if project.lower() in tool.project(row).lower()]
    if not rows:
        raise Refused(f"no result of a project called {project}", next="upstream")
    ready, steps = [row for row in rows if row["step"] == "file"], Counter(row["step"] for row in rows)
    lines = [*cases.said(cases.waiting()), f"{len(ready) or 'nothing'} ready for you" + (", the strongest first" if len(ready) > 1 else ""),
             *(f"  {line(row)}" for row in ready)]
    if project:
        for step, words in tool.FOR_AN_AGENT.items():
            group = [row for row in rows if row["step"] == step]
            together = f": python3 factory result check {' '.join(dict.fromkeys(map(tool.project, group)))}" if step == "check" else ""
            lines += [f"{len(group)} {words}{together}"] if group else []
            for row in group:
                lines += [f"  {line(row)}"] + ([] if together else [f"    {row['needs']}"])
    else:
        lines.append(f"{sum(steps[step] for step in tool.FOR_AN_AGENT)} for an agent. One project at a time: python3 factory upstream PROJECT")
        lines += [f"  {name:42} " + ", ".join(f"{many[step]} {words}" for step, words in tool.FOR_AN_AGENT.items() if many[step]) for name, many in tool.by_project(rows)]
    lines.append(", ".join([f"{steps['told']} reported", f"{steps['done']} settled", *([f"{steps['land']} judged and waiting for their landing"] if steps["land"] else []),
                            f"{steps['open']} open until something else is known"]))
    return Answer(lines, plain(rows), next=f"upstream show {ready[0]['id']}" if ready else "")


@command("upstream show")
def show(id):
    """The text of a report or question, where it goes, and how to note that you sent it.

    For a GitHub source link this reads the cited file and the project's current file. It never sends the report.
    """
    row = next((row for row in view() if row["id"].lower() == id.lower()), None)
    if not row:
        raise Refused(f"no result {id}. Another one with the same cause can stand for it", next="upstream")
    tool = load("upstream_results")
    if row["step"] != "file":
        said = {**tool.FOR_AN_AGENT, "land": "judged", "open": "open until something else is known", "told": "reported", "done": "settled"}[row["step"]]
        return Answer([line(row), row["newest"], f"{said[0].upper()}{said[1:]}. {row['needs']}"], plain([row])[0], code=NO)
    text = tool.report(ROOT, row)
    choice, file = f"python3 llm-dlc/tools/review_candidates.py choice {row['id']}", f"{row['case']}/judgments.json"
    noted = ([f'Sent: write "told": "LINK" beside "name": "{row["claim"]}" in {file}, or let an agent do it', 'Not worth their time: the same with "no: REASON"']
             if row["id"].startswith("NT-") else [f"Sent: {choice} reported --issue URL --why TEXT", f"Not worth their time: {choice} declined --why TEXT"])
    on_main = tool.on_main(text["cause"])
    return Answer([line(row), row["newest"], *([on_main] if on_main else []), f"Who notices: {text['notice']['who']} ({text['notice']['effect']}, {text['notice']['input']} input)",
                   f"Against it: {text['against']}", *([f"They ask for: {text['wants']}"] if text["wants"] else []), "", f"# {row['title']}", "", text["text"],
                   f"Send it here: {text['to']}", *noted],
                  {**plain([row])[0], **text, "onMain": on_main}, whole=True)
