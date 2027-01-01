"""The collector of outstanding revisions. Off until somebody switches it on for one folder."""
from .. import ROOT
from .run import CHANGE, LATER, Answer, Refused, command


@command("pairs collect", CHANGE)
def collect(folder, *, follow=False):
    """List what pairs have handed over and the line doesn't have, and what needs a decision.

    Shadow mode only. It reads the shared journal and the writer's record and saves its view in
    FOLDER, nothing else. It asks no model, tells nobody and never lands. FOLDER/mode.json has to
    name this repository first. See factory/watcher-collector.md. --follow looks again after each
    change and at each deadline, and speaks only when something new needs somebody. It ends when
    that file goes. Exit 3 means off, unavailable evidence or changed code."""
    from factory.services import watcher_collector as service

    def said(view):
        calm = all(why in service.rules.CALM for why in view["sources"].values())
        return Answer(service.summary(view, collector.folder / service.VIEW), view, code=0 if calm else LATER, details=tuple(service.details(view)))

    try:
        collector = service.Collector(ROOT, folder)
        if not follow:
            return said(collector.look())
    except service.Off as no:
        raise Refused(str(no), LATER) from None

    def answers():
        try:
            for view in service.follow(collector, code=lambda: service.loaded(ROOT)):
                if view["first"] or any(d["new"] for d in view["decisions"]):
                    yield said(view)
        except service.Off as no:
            yield Answer([str(no)[:1].upper() + str(no)[1:]], dict(state="off"), code=LATER)
        else:
            yield Answer(["Its own code has changed. Start it again."], dict(state="restart-required"), code=LATER)
    return answers()
