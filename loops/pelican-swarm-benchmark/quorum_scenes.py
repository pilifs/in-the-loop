"""Which spreads of a rejected manuscript recur at the same position?"""
import room_review
from itl_inference import require


def project(texts):
    """Per-position equality within one story. A dash marks an unusable manuscript."""
    seen = [{} for _ in range(12)]
    labels = []
    for text in texts:
        parts = [tuple(room_review.words(s)) for s in text.split("|")]
        if len(parts)!=12 or not all(parts):
            labels.append("-")
            continue
        labels.append("".join(str(d.setdefault(part,len(d)+1)) for part,d in zip(parts,seen,strict=True)))
    return "+".join(labels)


def compare(winner,rejected,target):
    """One-based positions with full word agreement only on the rejected side."""
    if "-" in (winner,rejected,target):
        return None
    return [i for i,(x,y,z) in enumerate(zip(winner,rejected,target,strict=True),1) if x!=y==z]


def check(keys,labels,ids,events,previous):
    values = labels.split("+")
    require(len(values)==len(keys) and all(s=="-" or len(s)==12 for s in values),"invalid spread labels")
    for j in range(12):
        col = "".join(s[j] for s in values if s!="-")
        require(col==room_review.identities(col),"invalid spread identity")
    by_id,by_text = {},{}
    for k,v in zip(keys,values,strict=True):
        require(by_id.setdefault(k,v)==v,"different labels for one draft")
        if k in ids:
            require(by_text.setdefault(ids[k],v)==v,"different labels for identical writing")
        metrics = events[k]["check"]
        if v=="-":
            # An empty token sequence on one spread can also make a
            # twelve-part manuscript unsuitable for comparison.
            continue
        require(metrics["beats"]==12 and metrics["words"]>=12,"unusable spread input")
        if k in previous and by_id[previous[k]]!="-":
            changed = [j for j,(x,y) in enumerate(zip(by_id[previous[k]],v,strict=True),1) if x!=y]
            require(metrics["changed"]==changed,"spread identities contradict edit")
    return by_id


def assess(h,c,events,keys,labels,ids,previous,source):
    t = c["quorum"]
    text = check(keys,labels,ids,events,previous)
    t["scenes"] = {}
    evidence = h.add("spreads/"+c["id"],"spread-comparison",source,mode="derived",
                     facts=dict(story=c["id"],books=keys,labels=labels),
                     links=[("from","post/"+k,"words per spread") for k in dict.fromkeys(keys)],
                     gaps=dict(text="private word sequences, compared within position"))
    for a in ("solo","reply"):
        start = t[a][0]
        winner = start["last"]
        other = start["edit"] if start["kept"] else start["base"]
        x,y = text[winner],text[other]
        summary = t["scenes"][a] = dict(winner=winner,rejected=other,distinct=compare(x,y,y))
        for step,target in (("first",t[a][1]["edit"]),("terminal",t[a][-1]["last"]),
                            ("ballot",t["last"] if t["pick"]==a else None)):
            facts = dict(story=c["id"],arm=a,step=step,winner=winner,rejected=other)
            gaps = {}
            matched = summary[step] = compare(x,y,text[target]) if target else None
            if target:
                facts.update(book=target)
            if matched is None:
                gaps["matched"] = "unaligned manuscript" if target else "another slot chosen"
            else:
                facts.update(matched=bool(matched),positions=matched,distinct=summary["distinct"])
                # Two earlier incumbents were supplied alongside the two
                # rewrites. Even exact matches can have a competing source.
                if "-" in (text[keys[0]],text[keys[1]]):
                    gaps["earlier"] = "unaligned earlier manuscript"
                else:
                    facts["earlier"] = [j for j in matched if any(text[k][j-1]==y[j-1] for k in keys[:2])]
            h.add(f"scene/{step}/{a}/{c['id']}","quorum-scene",source,mode="derived",
                  facts=facts,gaps=gaps,links=[("uses",evidence,"aligned word labels"),
                                              ("uses","post/"+t["final"],"submission selected"),
                                              ("uses","prompt/"+t[a][1]["ask"],"opening winner"),
                                              *(("from","post/"+k,"submission") for k in [target] if k)])
