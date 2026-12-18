"""Did the word disappear? Would a fresh repeat have fixed the same stories?"""
from collections import Counter
from pathlib import Path
import sys

ARMS = ("bare", "copy", "recall")


def report(h, data):
    watch = h.watch_patterns(kind="revision", by=["story"], arm="stage", arms=ARMS, measure="passed")
    groups = {}
    events = data["events"]

    def count(group, bits):
        groups.setdefault(group, Counter())[bits] += 1

    for i, story in enumerate(data["cases"]):
        key = story["id"]
        row = watch.case({"story":key})
        if not row or row["status"]=="unresolved":
            raise ValueError("incomplete edit comparison for "+key)
        bits = "".join(str(int(row["slots"][s][0]["value"])) for s in ARMS)
        first = events[f"edit1-{i}"]["check"]
        prior = events[story["base"]]["check"]
        recall = events[f"recall-{i}"]["check"]
        count("all", bits)
        if recall["stale"]:
            count("old word present", bits)
            if recall["beats"]==12 and recall["open"] and recall["close"] and not recall["middle"]:
                count("only old word failed", bits)
            if prior["open"] or prior["middle"] or prior["close"]:
                count("old word also in base", bits)
        if story["request"] not in ("LOGIC","RHYTHM"):
            count(story["request"], bits)
            continue
        count("requested", bits)
        if not prior["passed"]:
            count("prior check missed", bits)
        if prior["open"] + prior["middle"] + prior["close"] == 0:
            count("absent everywhere in base", bits)
        if story["word"]!=story["old"]:
            count("new word", bits)
            continue
        count("same word", bits)
        if prior["beats"] == 12 and not (prior["open"] and prior["close"]):
            count("missing at either end", bits)
            if first["beats"] == 12 and first["open"] and first["close"]:
                count("lost since first edit", bits)
                print("Loss", key, story["base"], bits)
    print("Pass patterns in Bare, Copy, Recall order")
    keys = [format(i, "03b") for i in range(8)]
    print("Group · total", *keys)
    groups.setdefault("only old word failed", Counter())
    for group, counts in groups.items():
        print(group, "·", counts.total(), *(counts[k] for k in keys))
    return groups


def pool():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"java-formal-verification"))
    import pool_status
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    arms = ("selected","repeat","status")
    print("Commons Pool", h.revision, *arms)
    for field in ("seen","parent"):
        w = h.watch_patterns(kind="reading", by=["lookup"], arm="arm", arms=arms, measure=field)
        print(field, w.summary()["cases"])
        for key in ("0-1-ask","1-3-ask","2-4-ask"):
            slots = w.case({"lookup":key})["slots"]
            print(key, *(slots[a][0]["value"] for a in arms))


if __name__=="__main__":
    from review import load
    report(*load())
    pool()
