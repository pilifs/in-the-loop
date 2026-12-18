"""Reopen the Pool status trial offline, including every missing decision."""
from argparse import ArgumentParser
from pathlib import Path

import pool_trial as trial

RECEIPTS = trial.HERE / "pool-status.jsonl"
PIN = "7bfb6d7410f2ab7167405b5adf760f0cb43000ef87a489ab5ded00dcd3cd2798"


def inventory(raw, expected, private=None):
    """Extend the verified history with a row per planned lookup and per decision slot."""
    h = trial.verify(raw, expected, private)
    trial.require(h["trial"]["source"] == "pool-status/v1", "expected status experiment")
    attempts = {r["id"]: r["facts"] for r in h.rows()
                if r["kind"] == "attempt" and "stage" in r["facts"]}
    source = "pool-status/slots-v1"
    for n, wave in enumerate(trial.schedule(status=True)):
        for i, task in enumerate(wave):
            lookup = f"{n}-{i}-ask"
            pick = attempts.get(lookup)
            key = dict(item=task["item"], model=task["model"], order=task["order"],
                       view=task["view"], lookup=lookup)
            links = [("uses", "trial", "planned lookup")]
            if pick:
                links.append(("uses", lookup, "letter selected"))
            if pick and pick["answer"]:
                key["route"] = pick["route"]
                gap = {}
            else:
                gap = {"route": (pick["error"] or "no valid choice") if pick else "trial stopped"}
            choice = h.add("choice/" + lookup, "lookup", source, facts=key, gaps=gap, links=links,
                           mode="gap" if gap else "derived")
            for arm in trial.ARMS:
                event = f"{n}-{i}-{arm}"
                result = attempts.get(event)
                facts = dict(key, arm=arm)
                links = [("uses", choice, "lookup for these three readings")]
                if result:
                    links.append(("uses", event, "recorded reply"))
                if result and result["answer"]:
                    facts.update(result["answer"], attached=result["attached"])
                    gaps = {}
                else:
                    why = gap.get("route", "trial stopped")
                    if result:
                        why = result["error"] or "unrecognized reply"
                    gaps = dict(gap, seen=why, parent=why)
                h.add("reading/" + event, "reading", source, facts=facts, gaps=gaps, links=links,
                      mode="gap" if gaps else "derived")
    return h


def reading_groups(h, scope):
    """Which comparisons have a parent reading in every declared slot?"""
    trial.require(scope in ("lookup", "both menus", "both models", "both menus and models"),
                  "unknown comparison scope")
    groups = {}
    for n, wave in enumerate(trial.schedule(status=True)):
        for i, task in enumerate(wave):
            common = task["item"] + "/" + "-".join(task["order"])
            group = {"lookup": f"{n}-{i}-ask", "both menus": common + "/" + task["model"],
                     "both models": common + "/" + task["view"], "both menus and models": common}[scope]
            groups.setdefault(group, []).extend(f"reading/{n}-{i}-{arm}" for arm in trial.ARMS)
    return h.watch_requirements(kind="reading", modes=["derived"], groups=groups, field="parent")


def report(h):
    rows = list(h.rows())
    calls = [r for r in rows if r["kind"] == "attempt" and "stage" in r["facts"]]
    empty = [r["id"] for r in calls if not r["facts"]["answer"]]
    print(f"Verified {len(calls)} calls of 144 possible · {len(empty)} without usable answers")
    if empty:
        print("Inspect", *empty)
    print("Inventory", h.revision)
    print("All three parent readings on file · same case and menu order")
    for scope in ("lookup", "both menus", "both models", "both menus and models"):
        result = reading_groups(h, scope).summary()
        print(scope, result["ready"], "of", result["groups"], "groups")
    print("Lookup by menu, plain → domain")
    menu = h.watch_pairs(kind="lookup", by=["item", "model", "order"], arm="view",
                         left="plain", right="domain", measure="route").directions()
    print(menu["cases"], menu["directions"])
    print("Disposition by lookup · columns are selected / repeat / status")
    for item, _ in trial.CASES:
        for r in rows:
            if r["kind"] != "lookup" or r["facts"]["item"] != item:
                continue
            f = r["facts"]
            values = [h["reading/" + f["lookup"].removesuffix("ask") + a]["facts"] for a in trial.ARMS]
            print(item, f["lookup"], f["model"], f["view"], f.get("route", "—"),
                  " / ".join(v.get("parent", "—") for v in values),
                  "· violation", " / ".join(v.get("seen", "—") for v in values))
        for arm in trial.ARMS[1:]:
            pairs = h.watch_pairs(kind="reading", by=["lookup"], arm="arm", left="selected",
                                  right=arm, measure="parent", where=dict(item=item)).directions()
            print(item, "· selected →", arm, pairs["cases"], pairs["directions"])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", type=Path, default=RECEIPTS)
    parser.add_argument("--pin", default=PIN)
    parser.add_argument("--private", type=Path, help="also check original client inputs and replies")
    parser.add_argument("--history", type=Path, help="new file for an offline inference ledger")
    args = parser.parse_args()
    h = inventory(args.receipts.read_bytes(), args.pin, args.private)
    if args.history:
        with args.history.open("xb") as stream:
            h.write(stream)
    report(h)


if __name__ == "__main__":
    main()
