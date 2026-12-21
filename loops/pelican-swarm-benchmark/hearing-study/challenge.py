"""When identical starts disagree, how much can we credit the route?"""
from collections import Counter
import json
from pathlib import Path
import sys


def hearing(h, data):
    question = json.loads(Path(__file__).with_name("independent.json").read_bytes())["question"]
    cases = {c["id"]: c for c in data["cases"]}
    print("Hearing", h.revision)
    for where in (question["where"], {"round": 1, "request": "OPEN"}, {"round": 1}):
        result = h.patterns(**dict(question, where=where))
        complete = result["same"] + result["changed"]
        print(where, "complete", len(complete), "unresolved", len(result["unresolved"]),
              "excluded observations", len(result["excluded"]), "unknown filters", len(result["unknown"]))
        totals, flips = Counter(), Counter()
        for row in complete:
            story = row["case"]["story"]
            debate = cases[story]["rounds"][0]
            fixed = "push" if debate["request"] == "OPEN" else "memo"
            grades = {a: row["slots"][a][0]["value"] for a in question["arms"]}
            totals.update(grades)
            totals["matching fixed arm"] += grades[fixed]
            if grades["link"] != grades[fixed]:
                flips["link" if grades["link"] else fixed] += 1
                suffix = "1-" + str(int(story.split("-")[1])-1)
                stages = ("memo", "link", "push", *("rate"+a for a in grades))
                if any(data["events"][s+suffix]["attempts"] > 1 for s in stages):
                    flips["with edit or grade retry"] += 1
        print("YES counts", dict(totals), "only one YES between Link and its repeat", dict(flips))

    # Restore partially rated stories here. Missing Memo or Push cannot erase a Base/Link pair.
    same = Counter()
    for story, c in cases.items():
        if not c["rounds"]:
            continue
        r = c["rounds"][0]
        if r["request"] != "SKIP" or r["identities"][0] != r["identities"][2]:
            continue
        pair = r["grades"]["base"], r["grades"]["link"]
        same[pair] += 1
        if set(pair) == {"YES", "NO"}:
            print(story, "identical original and Link", *pair)
    print("SKIP, unchanged Link manuscript", sum(same.values()), dict(same))


def pool(h):
    """Keep the highlighted observation distinct from the parent recommendation."""
    arms = ["selected", "repeat", "status"]
    result = h.patterns(kind="reading", by=["lookup"], arm="arm", arms=arms, measure="parent")
    print("Pool", h.revision, "incomplete", len(result["unresolved"]))
    groups = Counter()
    for row in result["same"] + result["changed"]:
        keys = [row["slots"][arm][0]["id"].removeprefix("reading/") for arm in arms]
        calls = [h[k]["facts"] for k in keys]
        prompts = [f["prepared"] for f in calls]
        if prompts[0] != prompts[1]:
            raise ValueError("selected and repeat inputs differ")
        groups[len(set(prompts))] += 1
        if any(calls[0][field] != calls[1][field] for field in ("seen", "parent")):
            print(row["case"]["lookup"], "distinct inputs", len(set(prompts)),
                  "seen", *(f["seen"] for f in calls), "parent", *(f["parent"] for f in calls))
    print("Complete lookups by number of distinct inputs", dict(groups))


if __name__ == "__main__":
    from review import load
    hearing(*load())
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "java-formal-verification"))
    import pool_status
    pool(pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN))
