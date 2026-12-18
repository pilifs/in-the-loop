"""Which disagreements would we miss by following only two matching requests?"""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import json
import sys

LOOPS = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(LOOPS.parent/"engine/python"), str(LOOPS/"java-formal-verification"),
                str(LOOPS/"pelican-swarm-benchmark/quorum-study"), str(LOOPS/"pelican-swarm-benchmark")]
import quick as prior
import pool_status
import rooms
from itl_inference import Ledger, require


def unanimous(h, groups, kind, mode, field, value):
    """Keep an unobserved pair distinct from two available answers."""
    w = h.watch_requirements(groups=groups,kind=kind,modes=[mode],field=field,value=value)
    for key in groups:
        r = w.case(key)
        yield key, "missing" if r["absent"] or r["unknown"] else "both" if r["ready"] else "other"


def paths(index, rows):
    """Replay the last completed rewrite per path. Each book has its own trio."""
    for story,t in index["stories"].items():
        i = int(story[-4:])-1
        grades,ids,debates = prior.describe(rows,t,i)
        for a,rounds in debates.items():
            n = len(rounds)-1
            r = rounds[-1]
            keys = [f"a{a}{s}{n}-{i}" for s in ("critic","defender")]
            advanced = r["last"]
            rejected = r["edit"] if r["kept"] else r["base"]
            votes = [prior.code(rows,k) for k in r["votes"]]
            yield story+"/"+a,dict(story=story,n=n,keys=keys,split=len(set(votes))>1,
                                    same=ids[advanced]==ids[rejected],books=[advanced,rejected],
                                    panels=[grades[advanced],grades[rejected]])


def draw(index, choices, seed, show_all):
    """Rebuild the source draw in the scheduled order, before any Crossing replies."""
    # Room shuffles and assignments advance the random stream even
    # though this continuation inherits the earlier crews.
    rng = rooms.Rooms(rooms.studio.roster("mixed","swarm",1000),seed,None).rng
    drawn = {}
    totals = {}
    for story,t in sorted(index["stories"].items(),key=lambda pair:int(pair[1]["final"].split("-")[1])):
        options = choices.get(story)
        if not options:
            continue
        selected = rng.choice(options)
        order = rng.sample(("base","brief","file"),3)
        drawn[story] = selected["path"].split("/")[1],order
        for test in ("split","same","no","rival"):
            c = totals.setdefault(test,Counter())
            c["minimum"] += all(d[test] for d in options)
            c["drawn"] += selected[test]
            c["maximum"] += any(d[test] for d in options)
        rivals = [d["path"] for d in options if d["rival"]]
        if show_all or rivals:
            print("Selected",selected["path"],"· rival on",*(rivals or ["none"]))
    if seed==319846:
        actual = json.loads(Path(__file__).with_name("selection.json").read_bytes())["stories"]
        require(drawn=={k:(v["path"],v["order"]) for k,v in actual.items() if "path" in v},
                "seeded path or ballot order differs from the recording")
    print("One path per eligible crew · seed",seed,"· bounds over all allowed choices")
    for test,c in totals.items():
        print(test,dict(c))


def pelican(show_all, seed):
    index,rows = prior.load()
    print("Quorum",index["revision"])
    h = Ledger()
    debates = dict(paths(index,rows))
    groups = {name:d["keys"] for name,d in debates.items()}
    for pair in groups.values():
        for k in pair:
            vote = prior.code(rows,k)
            require(vote in ("MORE","DONE"),"expected a clear peer poll")
            h.add(k,"post",f"quorum.csv:{rows[k][0]}#{prior.SOURCE}",facts=dict(code=vote))
    totals = {}
    crews,choices = {},{}
    for name,status in unanimous(h,groups,"post","external","code","MORE"):
        d = debates[name]
        require(status!="both" or d["n"]==2,"unexpected early stop")
        bucket = "after one" if d["n"]==1 else "after two, "+status
        c = totals.setdefault(bucket,Counter())
        c["paths"] += 1
        c["split ballot"] += d["split"]
        advanced,rejected = [prior.majority(rows,g) for g in d["panels"]]
        c["NO"] += advanced=="NO"
        c["unclear panel"] += "?" in (advanced,rejected)
        opposite = (advanced,rejected)==("NO","YES")
        c["NO vs YES"] += opposite
        c["NO vs YES, different text"] += opposite and not d["same"]
        if status=="both":
            flags = dict(path=name,split=d["split"],same=d["same"],no=advanced=="NO",
                         rival=opposite and not d["same"])
            choices.setdefault(d["story"],[]).append(flags)
        crews.setdefault(d["story"],[]).append((status=="both",advanced=="NO"))
        if show_all or d["story"][-4:] in ("0447","0882","0901","0947"):
            def ballots(keys):
                return " ".join(f"{prior.code(rows,k)}({rows[k][0]})" for k in keys)
            print(name,"round",d["n"],ballots(d["keys"]),"· advanced / rejected",
                  "· same text" if d["same"] else "· different text")
            for k,g in zip(d["books"],d["panels"],strict=True):
                print(" ",k,ballots(g))
    print("Numbers in parentheses are quorum.csv lines. NO refers to the advanced version.")
    for label,c in sorted(totals.items()):
        print(label,dict(c))
    for n in range(3):
        sample = [v for v in crews.values() if sum(selected for selected,_ in v)==n]
        print(n,"qualifying paths in",len(sample),"crews · crews by count of NO majorities",
              dict(Counter(sum(no for _,no in v) for v in sample)))
    draw(index,choices,seed,show_all)
    print("A panel for a book used on both paths counts on both. Check story totals too.")


def pool(show_all):
    h = pool_status.inventory(pool_status.RECEIPTS.read_bytes(),pool_status.PIN)
    print("Commons Pool",h.revision)
    ref = {item:h[primary]["facts"]["disposition"] for item,primary in pool_status.trial.CASES}
    groups = {r["facts"]["lookup"]:["reading/"+r["facts"]["lookup"].removesuffix("ask")+a for a in ("selected","repeat")]
              for r in h.rows() if r["kind"]=="lookup"}
    counts = {}
    for name,status in unanimous(h,groups,"reading","derived","parent","open"):
        c = counts.setdefault(status,Counter())
        c["lookups"] += 1
        f = h["choice/"+name]["facts"]
        reference = ref[f["item"]]
        a,b,s = [h[k]["facts"].get("parent") for k in [*groups[name],"reading/"+name.removesuffix("ask")+"status"]]
        if status!="missing":
            c["split"] += a!=b
            c["both unlike reference"] += a==b!=reference
            c["then match with status"] += a==b!=reference==s
        if show_all or (a==b!=reference and a is not None) or a!=b:
            print(name,f["item"],"· selected, repeat, status",a,b,s,"· registered",reference)
    print("Both original readings leave the claim open", {k:dict(v) for k,v in counts.items()})
    print("The registered result may be absent from a reader's request.")


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--all",action="store_true",help="show all paths and planned lookups")
    p.add_argument("--seed",type=int,default=319846,help="redraw prior paths only")
    args = p.parse_args()
    pelican(args.all,args.seed)
    pool(args.all)
