"""Fixed, invented observations for the inactive watcher controller. No caller-supplied destinations."""
import json

from factory.base.refs import key
from factory.services.session_release_delivery import Delivery, check
from factory.services.session_release_git import DEVELOP
from factory.services.watcher_checkpoint import rehearsal


def evidence(pin, status):
    """Stand-ins supplied by the exercise owner outside the controller."""
    subject = key([pin, status["epoch"]])
    result = dict(subject=subject, checkedAt=status["now"], quick={})
    for gate, decision in (
        ("lint", "clean"), ("claims", "verified"), ("questions", "none-open"),
        ("redaction", "impact-reviewed"), ("custody", "accounted"), ("guard", "permitted"),
        ("preview", "ready"),
    ):
        result[gate] = dict(subject=subject, gate=gate, decision=decision, complete=True,
                            receipt=key(["invented", gate, decision, subject, status["now"]]))
    for side in ("local", "outgoing"):
        span = pin[side]
        if side == "outgoing" and span == pin["local"]:
            continue
        result["quick"][side] = {
            "inputs": key([subject, side, "quick-changed/v1", span, status["now"]]), "from": span["base"],
            "revision": span["revision"], "tree": span["tree"], "endTree": span["tree"],
            "firstAttempt": True, "result": "clean-pass", "treeVerified": True, "complete": True,
            "executed": 2, "skipped": 0, "replays": "matched",
        }
    return result


def authorize(owner, controller, pin):
    status = controller.handback()
    owner.grant(pin, evidence(pin, status), status["now"] + 60)
    return controller.enqueue(pin)["id"]


def observe(policy):
    """Use the same nine admissions, request and observation times in both runs."""
    with rehearsal(policy) as (git, owner, resume):
        stores = Delivery("legacy", 1)
        protected = git._refs()
        head = protected[DEVELOP]
        owner.restrictions("clear")
        owner.mode(True)
        controller = resume()
        for at in (0, 120, 240, 360, 480, 600, 900, 1250, 1800, 1920):
            owner.advance(at - controller.handback()["now"])
            if at != 1800:  # A clock tick at the oldest outstanding deadline.
                head = git.commit([head])
                owner.admit(head, head, key(["ordinary", at]))
            if at == 600:
                owner.trigger("dependency", head)
            pin = controller.select()
            if pin:
                if at == 600:
                    owner.advance(15)  # Simulated time spent checking the dependency.
                identity = authorize(owner, controller, pin)
                check(resume().deliver(identity)["state"] == "confirmed", "unconfirmed transition")
        owner.advance(60)
        status = resume().handback()
        last = status["requests"][status["receipts"][-1]["request"]]
        check(git._refs() == {**protected, DEVELOP: last["receipt"]["after"]},
              "unexpected ref change")
        check(all(not (o.objects or o.parts or o.work or o.receipts) for o in stores.origins.values())
              and not stores.effects, "unexpected store access")
        return dict(checkpoints=status["checkpoints"], pending=status["pending"],
                    oldestSeconds=status["oldestSeconds"],
                    maxAgeAtCheckpoint=max(r["oldestSeconds"] for r in status["receipts"]),
                    dependencySeconds=[n for r in status["receipts"] for n in r["dependencySeconds"]])


if __name__ == "__main__":
    print(json.dumps({policy: observe(policy) for policy in ("immediate", "grouped")}, sort_keys=True))
