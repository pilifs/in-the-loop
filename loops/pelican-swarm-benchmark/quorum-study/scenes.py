"""Trace passages that match a rejected opening text, including rival earlier sources."""
from argparse import ArgumentParser
from collections import Counter

from review import load, view
from itl_inference import encode, require


def compare(h,data,*,novel=False,minimum=1):
    """An earlier match is one in either supplied incumbent at the same position."""
    require(type(minimum) is int and 1<=minimum<=12,"choose a minimum from 1 to 12")
    result = {}
    for c in data["cases"]:
        t = c.get("quorum")
        if not t:
            continue
        paths = result[c["id"]] = {}
        for arm in view.quorum.ARMS:
            rows = paths[arm] = {}
            for step in ("first","terminal","ballot"):
                row = h[f"scene/{step}/{arm}/{c['id']}"]
                f = row["facts"]
                where = f.get("positions")
                reason = row["gaps"].get("matched")
                if where is not None:
                    if not f["distinct"]:
                        where,reason = None,"opening words identical"
                    elif novel and where:
                        if "earlier" not in f:
                            where,reason = None,"earlier words unavailable"
                        else:
                            where = [j for j in where if j not in f["earlier"]]
                rows[step] = dict(source=row["source"],earlier=f.get("earlier"),winner=f["winner"],
                                  rejected=f["rejected"],book=f.get("book"),positions=where,
                                  matched=len(where)>=minimum if where is not None else None,gap=reason)
    return result


def report(h,data,*,novel=False,minimum=1):
    result = compare(h,data,novel=novel,minimum=minimum)
    print("Positions matching only the rejected opening version · minimum",minimum,
          "· omit words also in earlier incumbents",novel)
    for step in ("first","terminal","ballot"):
        rows = [(story[-4:],a,r[step]) for story,t in result.items() for a,r in t.items()]
        counts = Counter(r["gap"] or ("match" if r["matched"] else "below minimum") for _,_,r in rows)
        yes = [(s,a,r["positions"]) for s,a,r in rows if r["matched"]]
        print(step,dict(counts),"· examples",yes[:3])
    return result


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--story",type=int)
    p.add_argument("--exclude-earlier",action="store_true",help="remove matches in either supplied incumbent")
    p.add_argument("--minimum",type=int,choices=range(1,13),default=1)
    args = p.parse_args()
    h,data = load()
    print(h.revision)
    result = report(h,data,novel=args.exclude_earlier,minimum=args.minimum)
    if args.story is not None:
        key = f"story-{args.story:04}"
        if key not in result:
            p.error("outside the compared crews")
        print(encode(result[key]).decode())
    print("Only complete, aligned word lists count. Wording can recur independently.")
