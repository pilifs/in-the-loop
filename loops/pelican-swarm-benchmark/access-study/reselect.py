"""Replay eight ways to choose a panel from the same recorded assessments. No calls."""
from collections import Counter
from itertools import product


def reselect(cases, *, verdict_only=False, resolved_only=False, prefer_request=False):
    """Change candidate priority alone. Preserve the model, pair, fallback and desk size."""
    sample = sorted((c for c in cases if c["selected"]), key=lambda c: c["position"])
    count = sum("panel_model" in c for c in sample)
    decisions = []
    for desk in range(count):
        group = sample[desk*len(sample)//count:(desk+1)*len(sample)//count]
        original, = [c for c in group if "panel_model" in c]
        model = original["panel_model"]

        def priority(c):
            votes = c["votes"][model]
            a, b = votes["bundled"], votes["separate"]
            fields = ["verdict"] if verdict_only else ["action", "condition"]
            conflict = any(a[f] != b[f] for f in fields)
            if resolved_only and "?" in (a["verdict"], b["verdict"]):
                conflict = False
            request = any(v["request"] in ("peer", "author") for v in (a,b))
            return (not conflict, prefer_request and conflict and not request)

        chosen = min(group, key=priority)
        a,b = [chosen["votes"][model][k] for k in ("bundled","separate")]
        decisions.append(dict(desk=desk, model=model, original=original["id"], case=chosen["id"],
                              stops=chosen is not original, reads=[a["id"],b["id"]],
                              requested=any(v["request"] in ("peer","author") for v in (a,b)),
                              opposite={a["verdict"],b["verdict"]} == {"Y","N"}))
    return decisions


def summarize(data):
    cases = data["cases"]
    pairs = [votes for c in cases if c["selected"] for votes in c["votes"].values()]
    print("Requests and matched controls by model")
    for model in ("Haiku","Luna"):
        readings = [c["votes"][model] for c in cases if c["selected"]]
        print(model, Counter(v["separate"]["request"] for v in readings))
        print("Menu order and choice", Counter((v["separate"]["first"],v["separate"]["request"]) for v in readings))
    for metric in ("action", "condition", "verdict"):
        print(metric)
        for left, right in (("bundled","separate"), ("closed","peer"), ("closed","author"),
                            ("peer","author"), ("matched","separate")):
            cells = Counter()
            for votes in pairs:
                b = votes[right]
                ref = left if left != "matched" else "closed" if b["shown"] == "none" else b["shown"]
                a = votes[ref]
                cells[a[metric]+b[metric]] += 1
            print(left, "to", right, dict(sorted(cells.items())))
    print("Opposite verdicts by reason shown in Ask first")
    print(Counter(v["separate"]["shown"] for v in pairs
                  if {v["bundled"]["verdict"],v["separate"]["verdict"]} == {"Y","N"}))
    print("Verdict only   Resolved only   Prefer request   Opposite   Requested   New panels")
    policies = []
    for v,r,p in product((False,True), repeat=3):
        route = reselect(cases, verdict_only=v, resolved_only=r, prefer_request=p)
        policies.append(dict(verdict_only=v, resolved_only=r, prefer_request=p, decisions=route))
        changes = [row for row in route if row["stops"]]
        if not any((v,r,p)) and changes:
            raise ValueError("unchanged route differs")
        print(f"{str(v):14} {str(r):15} {str(p):16} {sum(x['opposite'] for x in route):8}"
              f" {sum(x['requested'] for x in route):11} {len(changes):12}")
    if changes:
        print("First changed desk with all three settings",changes[0])
    return policies


if __name__ == "__main__":
    from pathlib import Path
    import argparse
    import json
    import sys
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root.parent))
    import access_review
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="new directory for the page, ledger and discussion")
    args = parser.parse_args()
    raw = (root / "ratings.csv").read_bytes()
    if access_review.pin(raw) != "95168211d0485541f5e85ecea089d274097669c092d5f17b72873310d1526e4a":
        raise SystemExit("Changed trial table")
    h, data = access_review.decode_rows(raw, (root.parent / "roundtable-study/scores.csv").read_bytes())
    pins = ["79cfad30a03efa2e4549783fa0f7beb776a475639ae3e2a9b427a8abda611d45",
            "ce952e122ede4139e8286a0f9357c5eb3a40acaafbaaa02329bd5462d2488ea4"]
    articles = [h.review(**json.loads((root / name).read_bytes()))
                for name in ("investigator.json","independent.json")]
    discussion = h.discuss(*articles, expected=pins)
    print("Inventory", h.revision)
    for review in discussion["reviews"]:
        print(review["reviewer"], review["interpretation"])
    policies = summarize(data)
    if args.out:
        args.out.mkdir(mode=0o700)
        for name, payload in (("history.jsonl", h.export()), ("access.html", access_review.page(data)),
                              ("discussion.json", json.dumps(discussion, indent=2).encode()),
                              ("policies.json", access_review.encode(dict(revision=h.revision, policies=policies)))):
            (args.out / name).write_bytes(payload)
        print("Open", (args.out / "access.html").resolve())
