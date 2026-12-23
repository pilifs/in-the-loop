"""How far itl is from recording every action itself."""
from collections import Counter

from ..areas import ROOT
from ..run import WRONG, Answer, Refused, command

STATES = ("itself", "in part", "copied", "missing")


def areas() -> dict[str, list[dict]]:
    """The list of all actions (factory/actions.md), by area."""
    found, rows = {}, None
    for line in (ROOT / "factory/actions.md").read_text().splitlines():
        if line.startswith("## "):
            rows = found[line[3:]] = []
        elif rows is not None and line.startswith("| ") and not line.startswith("| Action |"):
            action, by, kept, itl = (cell.strip() for cell in line.strip("|").split("|"))
            rows.append({"action": action, "by": by, "kept": kept, "itl": itl})
    return found


@command("parity show")
def show(area=""):
    """How many of the factory's actions itl records itself, or what is missing in one AREA.

    The list with all of them is factory/actions.md. An area goes by its number there.
    """
    known = areas()
    if area:
        title = next((title for title in known if title.split()[0] == area), None)
        if not title:
            raise Refused(f"there is no area {area}. The areas are {', '.join(known)}", WRONG)
        rows = [row for row in known[title] if row["itl"] != "itself"]
        wide = max((len(row["action"]) for row in rows), default=0)
        return Answer([title, *(f"  {row['itl']:8} {row['action']:{wide}}  kept: {row['kept']}" for row in rows)], {title: known[title]})
    count = {title: Counter(row["itl"] for row in rows) for title, rows in known.items()}
    total, lost = sum(count.values(), Counter()), sum(row["kept"] == "nowhere" for rows in known.values() for row in rows)
    wide = max(map(len, known))
    return Answer([f"itl records {total['itself']} of {total.total()} actions itself, {total['in part']} in part and {total['copied']} as copies. {total['missing']} are missing",
                   f"{'':{wide}}  {'  '.join(f'{state:>7}' for state in STATES)}",
                   *(f"{title:{wide}}  {'  '.join(f'{states[state]:>7}' for state in STATES)}" for title, states in count.items()),
                   f"{lost} of them leave no lasting record anywhere",
                   "`python3 factory parity show 3` says what is missing in area 3"],
                  {"areas": {title: dict(states) for title, states in count.items()}, "nowhere": lost})
