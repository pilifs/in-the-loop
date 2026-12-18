"""Trace one story or replay an appeal policy without calling a model."""
import argparse
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import clinic
import clinic_review
import policies
from itl_inference import decode, encode, pin, require

SOURCE = "0f954382f799bb36dfa82613ec03781550099cea0d56136d1a034c87edcd59e9"
PINS = ["4249e52dcd503da1794ebef7c413727fd5d15faa06dbc5de73b75e7b16d2a98d", "bb02a686035230cae168ca5cab4b52f79cc7d1e0b2852150bd102a92506d9619"]


def load():
    raw = (HERE/"clinic.csv").read_bytes()
    require(pin(raw)==SOURCE,"changed clinic table")
    return clinic_review.decode_rows(raw,(HERE.parent/"council-study/council.csv").read_bytes(),
                                   (HERE.parent/"room-study/posts.csv").read_bytes())


def explain(h, data, story):
    i = story-1
    require(0 <= i < len(data["cases"]),"no such story")
    c, e = data["cases"][i], data["events"]
    print(c["id"],c["theme"],c["model"],"required word",c["word"],"critic requested",c["ask"])
    print("Manuscript       Spreads   First   Inside   Last   Stale    Result    Supplied check")
    for name in c["events"]:
        x = e[name]
        if name != c["base"] and x["stage"] not in clinic.EDITS and not x["stage"].startswith("revise"):
            continue
        t = x["check"]
        print(f"{name:16} {t['beats']:7} {t['open']:7} {t['middle']:8} {t['close']:6} {t['stale']:7}",
              "    pass" if t["passed"] else "    miss","   ",x.get("feedback","none"))
    print("Quiet and Twin repeat the starting request. Report adds")
    print(h["test/"+c["base"]]["facts"]["report"])
    print("Reader saw",*e[f"choose-{i}"]["parents"],"vote",e[f"choose-{i}"]["code"],"advanced",c["chosen"])
    print("Appeal",c["appeal"],"reopened",c["reopened"],"elected",c["selected"])
    if c["selected"]:
        print("Supervisor questioned",e[f"inquire-{i}"]["code"],"judgment",e[f"judge-{i}"]["code"])
    print("Last text",c["last"],"after",c["rounds"],"rounds")
    print("Source",h[c["last"]]["source"])


def outcome(h,data):
    cs,e = data["cases"],data["events"]
    def passed(key):
        return e[key]["check"]["passed"]
    print("Critic requests",dict(Counter(c["ask"] for c in cs)))
    print("Check patterns in Quiet, Twin, Report order")
    q = dict(kind="revision",by=["story"],arm="stage",arms=clinic.EDITS,measure="passed")
    for r in h.watch_patterns(**q).directions()["directions"]:
        print(" ",*r["values"],r["cases"])
    print("Group  stories  base  Quiet  Twin  Report  blind pick  after appeal  last")
    groups = dict(all=lambda c:True,miss=lambda c:not passed(c["base"]),passed=lambda c:passed(c["base"]),
                  same=lambda c:c["old"]==c["word"],changed=lambda c:c["old"]!=c["word"])
    for field in ("ask","model"):
        for k in sorted({c[field] for c in cs}):
            groups[k] = lambda c,f=field,v=k:c[f]==v
    for label,include in groups.items():
        counts = Counter()
        for i,c in enumerate(cs):
            if not include(c):
                continue
            a = c["chosen"]
            b = f"revise5-{i}" if c["reopened"] else a
            keys = [c["base"],*[f"{s}-{i}" for s in clinic.EDITS],a,b,c["last"]]
            counts.update({j:int(passed(k)) for j,k in enumerate(keys)})
            counts["size"] += 1
        print(f"{label:8}",counts["size"],*(counts[j] for j in range(7)))
    print("Identical Quiet and Report",sum(c["identities"][0]==c["identities"][2] for c in cs))
    print("Passes on Quiet, Report and which advanced",dict(Counter(
        (passed(f"quiet-{i}"),passed(f"report-{i}"),c["pick"]) for i,c in enumerate(cs))))
    print("Blind pick passed, appeal, next pass",dict(Counter(
        (passed(c["chosen"]),c["appeal"],passed(f"revise5-{i}") if c["reopened"] else None)
        for i,c in enumerate(cs))))
    print("Rounds",dict(sorted(Counter(c["rounds"] for c in cs).items())))
    print("Changed spreads per stage · edits, any word change, any interior change, incomparable interiors")
    for stage in [*clinic.EDITS, *(f"revise{n}" for n in range(5,11))]:
        group = [r["check"] for r in e.values() if r["stage"]==stage]
        print(stage,len(group),sum(bool(t["changed"]) for t in group),
              sum(bool(t.get("interior")) for t in group),sum("interior" not in t for t in group))
    for stage in ["choose",*(f"settle{n}" for n in range(6,11)),"inquire","judge"]:
        print(stage,dict(Counter(x["code"] for x in e.values() if x["stage"]==stage)))
    print("Last pass and supervisor",dict(Counter(
        (passed(c["last"]),e[f"judge-{i}"]["code"]) for i,c in enumerate(cs) if c["selected"])))
    for stage in ("promote","prefer","endorse"):
        nominations = Counter()
        for x in e.values():
            if x["stage"] != stage:
                continue
            if x["code"]=="?" and stage=="endorse":
                print(x["model"],"unresolved")
                continue
            winner = x["parents"][0 if x["code"]=="?" else int(x["code"])-1]
            i = int(e[winner]["story"].split("-")[-1])-1
            nominations[passed(winner),e[f"judge-{i}"]["code"]] += 1
            if stage=="endorse":
                print(x["model"],e[winner]["story"],winner,e[winner]["check"])
        print(stage,"pass and supervisor",dict(nominations))


def discussion(h, drafts=None):
    paths = drafts or [HERE/"investigator.json", HERE/"independent.json"]
    pairs = []
    for path in paths:
        draft = decode(path.read_bytes())
        require(draft["revision"]==h.revision, "draft inventory differs")
        query = draft["question"]
        where = query.get("where", {})
        require(isinstance(where,dict) and
                {k:v for k,v in query.items() if k!="where"} ==
                dict(kind="revision",by=["story"],arm="stage",arms=list(clinic.EDITS),measure="passed"),
                "expected a clinic comparison")
        for key,v in where.items():
            require((key in ("base_passed","swapped") and type(v) is bool) or
                    (key=="room" and type(v) is int and 1<=v<=10) or
                    (key=="model" and v in ("Haiku","Luna")) or
                    (key=="ask" and v in ("CHECK","SKIP","?")), "unknown clinic filter")
        pairs.append(h.review(**draft))
    # Shipped assessments have independent pins. User-supplied drafts
    # create fresh local returns, without authenticating their authors.
    return h.discuss(*pairs,expected=[pin(r) for r in pairs] if drafts else PINS)


def annotated(data, reviews):
    accounts = []
    for r in reviews["reviews"]:
        answer = r["answer"]
        counts = {key:len(answer[key]) for key in ("same","changed","unresolved")}
        fields = ("reviewer","sha256","cites","interpretation","challenge","experiment")
        accounts.append(dict(counts=counts,where=answer["question"]["where"],**{k:r[k] for k in fields}))
    return clinic_review.page(dict(data,accounts=accounts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="new directory for the page, history, rules and assessments")
    parser.add_argument("--story", type=int, help="story number, 1 to 1000")
    parser.add_argument("--reopen", choices=policies.RULES, default="either")
    parser.add_argument("--preserve", action="store_true", help="keep a passing pick when its repair misses")
    parser.add_argument("--minimum", type=int, choices=range(1,6), default=2)
    parser.add_argument("--drafts", type=Path, nargs=2, metavar=("LEFT","RIGHT"),
                        help="recalculate two reviewer drafts on this inventory")
    args = parser.parse_args()
    h, data = load()
    print("Inventory",h.revision,len(h),"observations")
    if args.story is None:
        outcome(h,data)
    else:
        explain(h,data,args.story)
    result = policies.compare(data,args.reopen,args.preserve,args.minimum)
    print("Replay",result["selected"])
    if args.story is not None:
        print(result["stories"][args.story-1])
    reviews = discussion(h, args.drafts)
    if args.story is None:
        for r in reviews["reviews"]:
            print(r["reviewer"],r["interpretation"])
    if args.out:
        args.out.mkdir(mode=0o700)
        for name,raw in (("clinic.html",annotated(data,reviews)), ("discussion.json",encode(reviews)),
                         ("policies.json",encode(result)), ("history.jsonl",h.export())):
            (args.out/name).write_bytes(raw)


if __name__=="__main__":
    main()
