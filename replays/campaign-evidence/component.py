"""One claimed effect per independently selected receipt, in evidence order."""
from factory.campaign_evidence import audit

WATCH = [audit]


def history():
    return iter(())  # The retained sequences are disposable fixtures. No live history is consulted.


def answer(given):
    result = audit.Audit(given["facts"])
    for read in given["reads"]:
        result.current = read
        result.expect("effect", message=read["delivery"])
    result.complete = True
    return result.finish({"verdict": "no scenario"}, full=True)["byFact"]
