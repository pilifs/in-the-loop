"""Entry point for a finite rule candidate. Restore the publisher's self-control alias per call."""
import hashlib
import json
from pathlib import Path
import sys


def agrees(expected, actual):
    # public_comparison.agrees, on predictions checked by the reader.
    if "contains" in expected:
        return (isinstance(actual.get("return"), str) and all(part in actual["return"] for part in expected["contains"])
                and all(actual.get(k) == v for k, v in expected.items() if k != "contains"))
    return actual == expected


def omissions(same):
    yield "Without the control", None
    for key in ("domain", "falsifier"):
        yield "Without the " + key, (0, key)
    for i, name in enumerate(("question",) if same else ("question", "control")):
        for side in ("parent", "fix"):
            yield f"Without the {side} {name} reading", (i, "sides", side)
            yield f"Without the {side} {name} receipt", (i, "sides", side, "receipt")


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def inputs(value):
    # The candidate can observe iteration order. Retain it from the original
    # UTF-8 registration, including through the per-call copy below.
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode("ascii")


def answer(groups, qualify):
    # Intern identical results so thousands of fail-closed checks fit in the bounded reply.
    unique, order = {}, []
    for pair, challenge in groups:
        same = pair[0]["id"] == pair[1]["id"]
        original = inputs(pair)
        tests = list(omissions(same)) if challenge else []
        for _, path in [("", ()), *tests]:
            args = json.loads(original)
            if same:
                args[1] = args[0]
            if path is None:
                args[1] = None
            elif path:
                target = args
                for key in path[:-1]:
                    target = target[key]
                del target[path[-1]]
            try:
                decision = qualify(*args, agrees)
                result = dict(verdict=decision.verdict, sides=decision.sides, reason=decision.reason)
                raw = _encode(result)
            except Exception as exc:
                # Stop at the first unsupported call. Neither private exception details
                # nor successful answers for an incomplete prefix cross the boundary.
                return dict(stopped=len(order), error=type(exc).__name__)
            order.append(unique.setdefault(raw, len(unique)))
    return dict(decisions=[json.loads(raw) for raw in unique], order=order)


if __name__ == "__main__":
    import finite_review

    _, _, questions, _, out = sys.argv
    raw = Path(questions).read_bytes()
    result = answer(json.loads(raw), finite_review.qualify)
    Path(out).write_bytes(_encode(dict(result, inputsSha256=hashlib.sha256(raw).hexdigest())) + b"\n")
