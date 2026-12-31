"""The queue makes no observations in a real installation. Replay explicit invented evidence."""
import sys
from pathlib import Path

code: Path
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from factory.base.problem import Problem
    from factory.rules import campaign_queue as queue
finally:
    sys.path.pop(0)

WATCH = [queue]


def history():
    return iter(())


def answer(given):
    # The captured membership is already active and protected. Each step
    # supplies the exact Work head used for its decision.
    view = dict(given["view"], outstanding={})
    state = queue.empty(view)
    results = []
    for change in given["steps"]:
        view["head"] = change["membership"]
        try:
            state, effect = queue.step(state, view, change["action"], change["reason"], change["fields"])
        except Problem as error:
            results.append(dict(refusal=str(error)))
            continue
        if effect:
            if effect["action"] == "open":
                view["outstanding"][effect["item"]] = effect["team"]
            else:
                del view["outstanding"][effect["item"]]
        report = queue.inspect(state, view)
        results.append(dict(effect=effect, next=report["summary"]["next"], open=report["summary"]["open"],
                            available=report["available"], ready=report["readyToReturn"],
                            states={n: t["state"] for n, t in report["tasks"].items()}))
    return results
