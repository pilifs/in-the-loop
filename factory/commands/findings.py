"""Findings about the tools and the proofs."""
import re

from ..areas import ROOT, load
from ..run import Answer, Refused, command
from ..words import cut

PAGE = "verification/findings.md"


@command("finding show", replaces=["doc_links.py --read verification/findings.md#vf-N"])
def show(number):
    """One finding by its number, as VF-137 or 137."""
    n = number.lower().removeprefix("vf-")
    try:
        text = load("factory.older.doc_links").read_guide(ROOT, f"{PAGE}#vf-{int(n)}")
    except ValueError:
        raise Refused(f"there is no finding {number}") from None
    return Answer(text.splitlines(), {"number": int(n), "text": text}, whole=True)


def opened(page: str) -> list[dict]:
    """The entries under "Open", the most important first and the newest first among equals. One that doesn't say how
    important it is comes before all others: somebody has to look at it."""
    # A quoted example can contain its own findings or a section end.
    page = "\n".join(line for _, line in load("factory.older.doc_links").prose(page))
    section = re.search(r"(?ms)^## Open$(.*?)(?=^## |\Z)", page)
    found = []
    for entry in re.split(r"(?m)^(?=### )", section[1] if section else "")[1:]:
        head = re.match(r"### (VF-[\w-]+): (.*)", entry)
        if head:
            said = re.search(r"(?m)^- \*\*Importance\*\*: ([1-4])$", entry)
            found.append({"id": head[1], "title": head[2], "importance": int(said[1]) if said else None})
    return sorted(found, key=lambda one: one["importance"] or 0)


@command("finding list", replaces=["doc_links.py --read verification/findings.md"])
def list_open():
    """The open findings, the most important first."""
    found = opened((ROOT / PAGE).read_text())
    lines = [f"{one['importance'] or '?'}  {one['id']}  {cut(one['title'], 100)}" for one in found]
    return Answer(lines or ["no finding is open"], found, next="finding show NUMBER" if found else "")
