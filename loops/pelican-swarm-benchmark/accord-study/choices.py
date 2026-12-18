"""When would another worker rule change the selection, with and without new calls?"""
from collections import Counter, defaultdict
from itertools import product

from quick import describe, load, majority

RULES = ("majority","both","either","critic","defender","never")


def keep(rows,r,rule):
    left,right,chair = (rows[k][1]["code"]=="KEEP" for k in r["votes"])
    return {"majority":left+right+chair>=2, "both":left and right, "either":left or right,
            "critic":left,"defender":right,"never":False}[rule]


def limits(rows,books,ids,paths):
    # One vote per reader per distinct manuscript through the second
    # submission. No third round or endpoint repeat enters these sets.
    votes = defaultdict(lambda:[set(),set(),set()])
    keys = [paths["vote"][0]["edit"],paths["vote"][1]["edit"],paths["adopt"][1]["edit"]]
    for k in [next(iter(books)),*keys]:
        for slot,grade in enumerate(books[k]):
            code = rows[grade][1]["code"]
            votes[ids[k]][slot].update([0,1] if code=="?" else [int(code=="YES")])
    return {text:tuple(int(sum(fn(v) for v in group)>=2) for fn in (min,max))
            for text,group in votes.items()}


def compare(index,rows):
    totals = defaultdict(Counter)
    for story,t in index["stories"].items():
        books,ids,paths,_ = describe(rows,t,int(story.split("-")[1])-1)
        first,second = paths["vote"][:2]
        forced = paths["adopt"][1]["last"]
        ranges = limits(rows,books,ids,paths)
        flo,fhi = ranges[ids[forced]]
        for opening,later in product(RULES,repeat=2):
            counts = totals[opening,later]
            if keep(rows,first,opening)!=first["kept"]:
                # A changed source would have required a new second
                # negotiation, even if an earlier proposal copied the text.
                counts["unknown"] += 1
                counts["low"] -= fhi
                counts["high"] += 1-flo
                continue
            veto = keep(rows,second,later)
            book = first["last"] if veto else second["edit"]
            counts["changed"] += book!=second["last"]
            counts[majority(rows,books[book])] += 1
            if ids[book]!=ids[forced]:
                lo,hi = ranges[ids[book]]
                counts["low"] += lo-fhi
                counts["high"] += hi-flo
    return totals


if __name__=="__main__":
    print("Round two · count YES on the selected submission where available.")
    print("A different first choice needs a new debate. A different second choice needs new worker replies.")
    print("Range = net YES over Adopt if each reader casts one consistent vote on each text.")
    print("Allow either vote for conflicting or unclear readings and either outcome for missing debates.")
    print("First     Second     Need debate  Changed second pick  YES  NO   ?   Net range")
    for (opening,later),n in compare(*load()).items():
        print(f"{opening:10}{later:12}{n['unknown']:6}{n['changed']:21}{n['YES']:6}{n['NO']:4}"
              f"{n['?']:4}   {n['low']:+4} to {n['high']:+4}")
