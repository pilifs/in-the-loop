"""Findings about the tools and the proofs."""
from ..areas import ROOT, load
from ..run import Answer, Refused, command


@command("finding show", replaces=["doc_links.py --read verification/findings.md#vf-N"])
def show(number):
    """One finding by its number, as VF-137 or 137."""
    n = number.lower().removeprefix("vf-")
    try:
        text = load("factory.older.doc_links").read_guide(ROOT, f"verification/findings.md#vf-{int(n)}")
    except ValueError:
        raise Refused(f"there is no finding {number}") from None
    return Answer(text.splitlines(), {"number": int(n), "text": text}, whole=True)
