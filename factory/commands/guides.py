"""The guides, one section at a time."""
from ..areas import ROOT, load
from ..run import Answer, Refused, command


@command("guide", replaces=["doc_links.py --read"])
def guide(page):
    """One section of a guide, as PAGE#SECTION.

    Without a section, the guide's headings."""
    try:
        text = load("factory.older.doc_links").read_guide(ROOT, page)
    except ValueError as no:
        raise Refused(str(no)) from None
    return Answer(text.splitlines(), {"page": page, "text": text}, whole=True)
