"""Did the workers choose a manuscript with little reader support?"""
from argparse import ArgumentParser
from collections import Counter

from quick import books, load, panel


def examine(index,rows,story=None):
    groups = Counter()
    for c in index["cases"]:
        i = int(c["id"][-4:])-1
        ids,edits = books(c,rows)
        def code(k):
            return rows[k][1]["code"]
        def vote(n):
            return [f"aduet{s}{n}-{i}" for s in ("left","right","chair")]
        def ballot(n):
            return "".join(code(k)[0] for k in vote(n))
        def polls(n):
            return "".join(code(f"aduet{s}{n}-{i}")[0] for s in ("critic","defender"))
        def shown(k):
            return f"{code(k)} ({rows[k][0]})"
        start,end = c["after"]
        keep = ballot(0).count("K")>=2
        if start!=c["before"][0 if keep else 1]:
            raise ValueError("different starting book")
        before = [v for v,_,_ in panel(c,rows,"before")]
        selected = "Brief" if keep else "File"
        votes = before.count(selected) if "?" not in before else None
        distinct = ids[c["before"][0]]!=ids[c["before"][1]]
        groups["crews"] += 1
        groups["unanimous opening"] += ballot(0) in ("KKK","TTT")
        groups["identical opening"] += not distinct
        if distinct:
            status = ("unclear" if votes is None else "minority" if votes<4 else "majority" if votes>4 else "tie")
            groups[status] += 1
            groups["no reader votes"] += votes==0
        current = start
        accesses = []
        for n,k in enumerate(edits,1):
            opened = code(f"aduetlookup{n}-{i}")
            accesses.append(opened)
            groups[opened] += 1
            take = ballot(n).count("K")<2
            groups["unchanged proposal"] += ids[current]==ids[k]
            groups["accepted with changes"] += take and ids[current]!=ids[k]
            if take:
                current = k
            if n==1:
                first = current
            if n==3:
                third = current
        if current!=end:
            raise ValueError("wrong end")
        groups["both open and skip"] += {"OPEN","SKIP"}<=set(accesses)
        groups["new text at end"] += ids[end]!=ids[start]
        if polls(1)=="DD":
            groups["done twice after one"] += 1
            groups["done twice then changed"] += ids[first]!=ids[end]
        if len(edits)==4:
            groups["fourth"] += 1
            groups["different after fourth"] += ids[third]!=ids[end]
            groups["more twice at cap"] += polls(4)=="MM"
            groups["any more at cap"] += "M" in polls(4)
        entry = code(c["final"])
        pick = c["order"][0 if entry=="?" else int(entry)-1]
        chosen = start if pick=="start" else end
        groups["new text to supervisor"] += ids[chosen]!=ids[start]
        notable = not votes or polls(1)=="DD" or i==529
        if (story is None and notable) or story==i+1:
            print(c["id"],"·",selected,"with",votes,"votes · workers",*map(shown,vote(0)))
            print(" ",len(edits),"edits · access",*accesses,"· votes",*map(ballot,range(1,len(edits)+1)),
                  "· polls",*map(polls,range(1,len(edits)+1)))
            print("  text numbers · start",ids[start],"end",ids[end],"sent",ids[chosen],
                  "· ballot",shown(c["final"]),"· ruling",shown(f"duetruling-{i}"))
    print("All crews",dict(groups))


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--story",type=int)
    examine(*load(),parser.parse_args().story)
