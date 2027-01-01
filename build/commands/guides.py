"""The guides, one section at a time."""
from .areas import ROOT, load
from .run import Answer, Refused, command


@command("guide", replaces=["doc_links.py --read"])
def guide(page, *, interface=False):
    """One section of a guide, as PAGE#SECTION.

    Without a section, the guide's headings.

    With --interface give a source path, Factory command name or scripts target.
    Try guide build/libs/headings.py --interface, guide 'change explain' --interface
    or guide 'scripts guides' --interface. Reads declarations in this checkout.
    No command, provider or tool probe runs. Use change callers PATH for observed uses and gaps."""
    if interface:
        from factory.services import interfaces
        from . import scripts

        try:
            data = interfaces.describe(ROOT, page, scripts)
        except (OSError, ValueError, RuntimeError) as error:
            raise Refused(str(error)) from None
        return Answer(interfaces.lines(data), data)
    try:
        text = load("factory.older.doc_links").read_guide(ROOT, page)
    except ValueError as no:
        raise Refused(str(no)) from None
    return Answer(text.splitlines(), {"page": page, "text": text}, whole=True)
