"""Challenge the comparison. Can we recover smaller fragments or only whole spreads?"""
from argparse import ArgumentParser
from collections import Counter


def report(data,minimum=1,*,story=None):
    counts = Counter()
    records = []
    events = data["events"]
    for c in data["cases"]:
        if "crossing" not in c:
            continue
        t = c["crossing"]
        pool = t["phrases"]
        size = pool[t["rejected"]]
        if not size:
            counts["no candidates"] += 1
        elif size<minimum:
            counts["below threshold"] += 1
        for a in ("brief","echo","file"):
            first = t["echo"] if a=="echo" else t[a][0]["edit"]
            records.append((c["id"],a,"first",first,size,pool[first],t["scenes"][a]["first"]))
            if a=="echo":
                continue
            terminal = t[a][-1]["last"]
            records.append((c["id"],a,"terminal",terminal,size,pool[terminal],t["scenes"][a]["terminal"]))
            if pool[first]>=minimum:
                counts[a,"first vetoed" if t[a][0]["kept"] else "first advanced"] += 1
                counts[a,"final also reached threshold" if pool[terminal]>=minimum else "final below threshold"] += 1
    print("Minimum",minimum,"distinct triples from the rejected manuscript, absent from shared choices and reasons")
    print("No candidates",counts["no candidates"],"· some but below threshold",counts["below threshold"])
    for step in ("first","terminal"):
        for a in (("brief","echo","file") if step=="first" else ("brief","file")):
            group = [r for r in records if r[1:3]==(a,step) and r[4]>=minimum]
            positive = [r for r in group if r[5]>=minimum]
            print(a,step,len(positive),"of",len(group),"· of those, no whole spread match",
                  sum(r[6]==[] for r in positive),"· unaligned",sum(r[6] is None for r in positive),
                  "· triples across stories",sum(r[5] for r in group))
    for a in ("brief","file"):
        print(a,{k[1]:v for k,v in counts.items() if k[0]==a})
    if story:
        for case,a,step,k,size,n,positions in records:
            if case==f"story-{story:04}":
                print(case,a,step,k,"·",n,"of",size,"· spreads",positions,
                      "· changed from immediate predecessor",events[k]["check"].get("changed"))
    print("A recurring triple can be incidental. Later counts alone cannot show continuity or meaning.")


if __name__=="__main__":
    from review import load
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--minimum",type=int,default=1)
    parser.add_argument("--story",type=int)
    args = parser.parse_args()
    if args.minimum<1 or args.story is not None and not 1<=args.story<=1000:
        parser.error("use a positive threshold and story 1 to 1000")
    h,data = load()
    print(h.revision)
    report(data,args.minimum,story=args.story)
