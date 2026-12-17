"""Replay the checked reopening limits from a private factory export.

Only the local binary and itl.py are required. Treat every draft as data.
"""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from itl import History, _encode


def check(folder, *, expected, limit=None, binary="itl"):
    """Recompute a selected proposal, or verify every point and return the last."""
    raw = (folder / "limits.json").read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("different policy inventory")
    doc = json.loads(raw)
    if _encode(doc) != raw or doc.get("schema") != "factory-limits/v1":
        raise ValueError("expected a canonical policy inventory")
    groups = {k: (purpose, estimate) for k, purpose, estimate in doc["eligible"]}
    if len(groups) != len(doc["eligible"]):
        raise ValueError("duplicate eligible request")
    with History.restore((folder / "history.json").read_bytes(), expected=doc["parent"], binary=binary) as h:
        protect = [k for k, c in h.claims.items() if c.verdict == "refuted"]
        if protect != doc["preserve"]:
            raise ValueError("different refutation scope")

        def solve(n):
            return h.plan(doc["proposed"], preserve=protect, eligible=groups, keep=doc["keep"],
                          group_by=lambda node: groups[node.id], max_reopened=n)

        curve = solve(len(h.claims)).curve
        if _encode([row["limit"] for row in doc["rules"]]) != _encode([n for n, _ in curve]):
            raise ValueError("missing or unexpected policy choice")
        if limit is not None and (type(limit) is not int or limit < 0):
            raise ValueError("supply a nonnegative limit")
        chosen = len(curve) - 1 if limit is None else max(i for i, (n, _) in enumerate(curve) if n <= limit)
        for i in range(0 if limit is None else chosen, chosen + 1):
            n, value = curve[i]
            row = doc["rules"][i]
            plan = solve(n)
            if (plan.unresolved or plan.curve != curve[:i + 1] or len(plan.candidate.changed) != value
                    or plan.receipt() != _encode(row["plan"])):
                raise ValueError(f"proposal at limit {n} differs from replay")
        return plan, sha256(row["source"].encode()).hexdigest()


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("expected", help="independently obtained limits.json SHA-256")
    cli.add_argument("--limit", type=int, help="check the best choice up to this number of reopened claims")
    args = cli.parse_args()
    plan, source = check(args.folder, expected=args.expected, limit=args.limit)
    print("All choices checked" if args.limit is None else "Selected choice checked",
          "·", len(plan.candidate.changed), "changed requests")
    print(plan.candidate.summary())
    print("Plan SHA-256", sha256(plan.receipt()).hexdigest())
    print("Draft SHA-256", source)
    print("Graph replay only. Historical inputs and the draft implementation need separate checks.")
