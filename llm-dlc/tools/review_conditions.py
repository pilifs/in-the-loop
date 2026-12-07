"""Render links and conditions from a recorded setup."""
import os
from pathlib import Path


def relative(path, directory):
    return os.path.relpath(path, directory)


def setup_conditions(review, directory=Path(".")):
    """The lines a review says of the setup it rests on, in the review itself: where the setup turned the project's own
    verification off, edited its build files, or built against an input that is a reconstruction. Until 2026-12-03
    only the setup record said them (guided-java-pr-calibration-10 J11, J13), and a reader of the review saw none."""
    rows = [(task, condition) for task in (review.get("setup") or {}).get("tasks") or [] for condition in task.get("conditions") or []]
    if not rows:
        return []
    lines, seen = ["**Setup conditions**", ""], set()
    for task, condition in rows:
        key = (condition.get("kind"), condition.get("what"))
        sides = sorted({c.get("side") for t, c in rows if (c.get("kind"), c.get("what")) == key and c.get("side")})
        if key in seen:
            continue
        seen.add(key)
        where = "" if sides in ([], ["both"]) else f" at the {' and the '.join(sides)}"
        by = f" ({', '.join(condition['by'])})" if condition.get("by") else ""
        receipt = f" [Setup receipt]({relative(task['receipt'], directory)})" if task.get("receipt") else ""
        lines.append(f"- `{task['task']}`{where}: {condition['what']}{by}.{receipt}")
    return [*lines, ""]

