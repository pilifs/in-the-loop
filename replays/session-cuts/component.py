"""Only explicit synthetic inputs. Never read a journal or perform a proposed join."""
from factory.services import session_events as cuts

WATCH = [cuts]


def history():
    return iter(())


def answer(given):
    events = (cuts.event(kind, key, occurred=given["time"], actor={"kind": "unknown"},
                         repo=given["repo"], **facts) for key, kind, facts in given["facts"])
    view = cuts.replay(given["repo"], events)
    return dict(heads=view.heads, joins=[row["data"] for row in view.joins()], bound=list(view.bindings))
