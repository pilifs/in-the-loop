"""Replay metadata from invented page sequences only. Private deliveries stay with the reader."""
from factory.base.refs import key
from factory.rules import pair_inbox

WATCH = [pair_inbox]


def history():
    return iter(())


def answer(given):
    def frame(n, labels, held, gap, more):
        if labels is None:
            return dict(status="unavailable", evidence=key(n), held=held, gap=True, more=False,
                        empty=False, cursor="", items=[])
        items = [dict(kind="delivery", identity=key(label), state=state, version=state) for label, state in labels]
        status = "partial" if more or gap else "complete"
        return dict(status=status, evidence=key([n, labels]), held=held, gap=gap, more=more,
                    empty=not (n or items or held or gap or more), items=items,
                    cursor="available.1." + key([n, labels]) if more else "")

    results = []
    for observation in given:
        group = pair_inbox.combine(frame(i, *data) for i, data in enumerate(observation))
        info = group.public()
        results.append([info["status"], info["available"], info["awaitingAck"], info["held"]])
    return results
