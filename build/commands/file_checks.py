"""Run checks of the files in this checkout. `change check` asks the same commands. Nothing here can publish."""
from concurrent.futures import ThreadPoolExecutor

import script_targets

from factory.areas import tool


def execute(plan, since=None):
    """Each check keeps its own exit code and the log of all it said."""
    def run(item):
        said = tool(*script_targets.words(item["action"], since))
        last = next((line.strip()[:300] for line in reversed(said.text.splitlines()) if line.strip()), "It said nothing.")
        return dict(name=item["name"], action=item["action"], ok=said.code == 0, detail=last, exit=said.code, log=str(said.log)), said

    with ThreadPoolExecutor(len(plan["checks"])) as side_by_side:
        done = list(side_by_side.map(run, plan["checks"]))
    rows = [row for row, _ in done]
    lines = [line for row, said in done for line in (
        [f"{row['name']}  passed  {row['detail']}"] if row["ok"] else [f"{row['name']}  stopped  exit {row['exit']}", *said.end(5)])]
    return lines, dict(target=plan["target"], base=since, revision="working copy", results=rows, ok=all(row["ok"] for row in rows), published=False)
