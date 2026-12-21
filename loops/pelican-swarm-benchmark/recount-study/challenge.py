"""Can a mediator get every reversed row wrong and still pass a count check?"""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from runpy import run_path
import sys

HERE = Path(__file__).resolve().parent
LOOPS = HERE.parents[1]
sys.path[:0] = [str(LOOPS.parent/"engine/python"), str(LOOPS/"java-formal-verification")]
import pool_status
from itl_inference import Ledger, require


def members(rows, position, name):
    """Compare IDs even when the two counts agree. Keep unanswered choices open."""
    slots, choices, gaps = [], [], []
    for key, slot, choice in rows:
        if slot in (None, "?") or choice in (None, "?"):
            gaps.append(key)
            continue
        if slot == position:
            slots.append(key)
        if choice == name:
            choices.append(key)
    return slots, choices, gaps


def overlap(rows,position,name):
    """Keep all planned rows, including gaps, and check both sets by ID."""
    h = Ledger()
    q = dict(kind="lookup",by=["case"],left=dict(field="slot",op="eq",value=position),
             right=dict(field="choice",op="eq",value=name))
    for case,key,slot,choice in rows:
        facts,gaps = dict(case=case),{}
        for field,value in (("slot",slot),("choice",choice)):
            if value in (None,"?"):
                gaps[field] = "unavailable lookup"
            else:
                facts[field] = value
        h.add(str(key),"lookup","menu or vote projection",facts=facts,gaps=gaps,mode="derived")
    watch = h.watch_overlap(**q)
    print(position,"and",name,"· groups",watch.summary()["cases"],"· observations",watch.summary()["counts"])
    for case in watch.answer()["groups"]:
        if case["status"]=="equal_count" or case["status"]=="unresolved":
            print(" ",case["case"],case["status"],case["counts"],case["examples"])
    return watch


def pool():
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(), pool_status.PIN)
    print("Commons Pool", h.revision)
    inventory = []
    for item, _ in pool_status.trial.CASES:
        rows = []
        for entry in h.rows():
            f = entry["facts"]
            if entry["kind"] != "lookup" or f["item"] != item:
                continue
            key = f["lookup"]
            letter = h[key]["facts"]["answer"].get("pick")
            actual = f.get("route")
            if letter is not None:
                require(f["order"]["ABC".index(letter)] == actual, "inconsistent lookup")
            rows.append((key, letter, actual))
            inventory.append((item,key,letter,actual))
        for letter, name in zip("ABC", pool_status.trial.RECORDS, strict=True):
            slots, choices, gaps = members(rows, letter, name)
            print(item, letter, len(slots), name, len(choices), "unresolved", len(gaps))
            if len(slots) == len(choices) and slots != choices:
                print(" ", letter, *slots, "·", name, *choices, "· missing", *gaps)
                for key in sorted(set(slots) ^ set(choices)):
                    order = h[key]["facts"]["order"]
                    print(" ", key, order, "→", h[key]["facts"]["route"])
    overlap(inventory,"C","coverage")


def panels():
    """Use all 54 earlier panels before reading the new reports."""
    before = run_path(str(HERE.parent/"duet-study/quick.py"))
    index, rows = before["load"]()
    print("Duet", index["revision"])
    strata = Counter()
    cases = {}
    inventory = []
    for case in sorted(index["cases"], key=lambda c: c["id"]):
        story = case["id"]
        panel = list(before["panel"](case, rows, "before"))
        slots, votes, gaps = members(((line, code, pick) for pick, line, code in panel), "1", "Brief")
        inventory.extend((story,line,code,pick) for pick,line,code in panel)
        require(not gaps and all(pick in ("Brief", "File") for pick, _, _ in panel),
                "opening vote unresolved")
        same = len(slots) == len(votes)
        require(len(set(slots) ^ set(votes)) == 4, "expected four reversed positions")
        strata["same total" if same else "different totals", "tie" if len(votes) == 4 else "winner"] += 1
        i = int(story[-4:]) - 1
        old_votes = [rows[f"aduet{s}0-{i}"][1]["code"] for s in ("left", "right", "chair")]
        cases[story] = slots, votes, old_votes.count("KEEP") >= 2
        if same:
            print(story, "duet.csv lines · 1", *slots, "· Brief", *votes)
    print("Earlier votes", dict(strata))
    watch = overlap(inventory,"1","Brief")
    for story,(slots,votes,_) in cases.items():
        group = watch.case(dict(case=story))
        require(group["status"]==("equal_count" if len(slots)==len(votes) else "different_count")
                and [int(r["id"]) for r in group["records"] if r["left"]]==slots
                and [int(r["id"]) for r in group["records"] if r["right"]]==votes,
                "different ballot membership")
    return cases


def compare(cases, index, rows, show_all=False):
    """Compare two reports under each representation on the very same panel."""
    print("Recount", index["revision"])
    h = Ledger()
    wrong_totals = Counter()
    for story, (slots, picks, kept) in cases.items():
        position, count = len(slots), len(picks)
        panel = h.add(f"before/{story}", "panel", "duet.csv", mode="derived",
                      facts=dict(story=story, first_lines=slots, brief_lines=picks))
        i = int(story[-4:]) - 1
        distinct = position != count
        for arm in ("raw", "named"):
            keys = [f"recountaudit{arm}{copy}-{i}" for copy in (1, 2)]
            codes = []
            for key in keys:
                line, row = rows[key]
                code = row["code"]
                require(code in "012345678?" and len(code) == 1, "unexpected count")
                h.add(key, "audit", f"recount.csv:{line}", facts=dict(code=code))
                codes.append(code)
            exact = [str(count)] * 2
            facts = dict(story=story, arm=arm, distinct=distinct)
            gaps = {}
            if "?" in codes:
                gaps["both"] = "unclear count"
            else:
                facts["both"] = codes == exact
            h.add(f"{arm}/{story}", "summary", index["revision"], mode="derived",
                  links=[("from", panel, "lines counted"), *(("from", k, "count") for k in keys)],
                  facts=facts, gaps=gaps)
            wrong = distinct and codes == [str(position)] * 2
            if wrong:
                wrong_totals[arm] += 1
            if show_all or wrong or story in ("story-0049", "story-0256", "story-0562"):
                print(story, "position 1", position, "Brief", count, "·", arm, *codes,
                      "· lines", *(rows[k][0] for k in keys), "· repeated wrong total" if wrong else "")
        if story in ("story-0256", "story-0562"):
            votes = [rows[f"arecount{s}0-{i}"][1]["code"] for s in ("left", "right", "chair")]
            line, report = rows[f"arecountcheck0-{i}"]
            print(story, "· recount", report["code"], "at", line, "· worker votes", *votes,
                  "· old start", "Brief" if kept else "File",
                  "· new start", "Brief" if votes.count("KEEP") >= 2 else "File")
    print("Both reports matched a wrong position total", {k: wrong_totals[k] for k in ("raw", "named")})
    for distinct in (False, True):
        watch = h.watch_pairs(kind="summary", by=["story"], arm="arm", left="raw",
                              right="named", measure="both", where=dict(distinct=distinct))
        result = watch.directions()
        print("Different totals" if distinct else "Same total", "· both exact, raw → named",
              result["cases"], result["directions"])
        if distinct:
            difference = sum((row["right"] - row["left"]) * row["cases"] for row in result["directions"])
            print("Forecast", "unresolved" if result["cases"]["unresolved"] else
                  "held" if difference > 0 else "failed", "· named minus raw on complete cases", difference)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="show all pairs of reports")
    args = parser.parse_args()
    cases = panels()
    pool()
    from quick import load
    compare(cases, *load(), args.all)
