"""Project and check aligned contributions without exposing text or reusable hashes."""
import appeal_review
import exchange_review as audit
import hearing_review
import production
import room_review
from itl_inference import require

FIELDS = ("initial","input","choice","reason")


def table(review,header,ballot,books,workers,extra=None):
    """Expose equality only within a declared pair or the books of one case."""
    p = review.plan
    start = min(event["started"] for event in review.events.values())
    rows = [f"{review.workflow}/v1,{p.seed},{review.parent.digest}",header]
    pairs = {}
    for i in p.active:
        for _,_,keys in workers(p,i):
            if len(keys)==2:
                x,y = keys
                l,r = p.answers[x],p.answers[y]
                equal = (review.initial[x]==review.initial[y],
                         review.events[l.id]["input_sha256"]==review.events[r.id]["input_sha256"],
                         l.value==r.value,l.reason==r.reason)
                pairs[x] = pairs[y] = "".join(str(int(v)) for v in equal)
    for k,post in p.posts.items():
        i = post.stories[0]
        statuses,size,leading = appeal_review.attempts(review,k)
        shape = "-"
        if post.turn.stage==ballot:
            shape = room_review.identities(p.answers[b].value for b in books(p,i))
        timing = "+".join(audit.measure(review.events[f"{post.turn.agent.name}-{k}-{n}"],start)
                          for n in range(1,len(statuses)+1))
        cells = [k,len(statuses),post.code,leading,size,shape,*hearing_review.metrics(p,k,i),
                 "+".join(statuses),timing,pairs.get(k,"-")]
        if extra is not None:
            cells.extend(extra.get(k,["-"]))
        rows.append(",".join(map(str,cells)))
    return ("\n".join(rows)+"\n").encode("ascii")


def record(h,events,p,k,c,source,row,workflow,form,ballot):
    line,columns = row
    *fields,status,stats,paired = columns
    seq = status.split("+")
    require(str(len(seq))==fields[0] and seq[-1]=="ok" and
            all(t in appeal_review.ERRORS for t in seq[:-1]),"invalid "+workflow+" attempts")
    post = p.posts[k]
    if post.turn.stage==ballot:
        fields[4] = "-"
    hearing_review.record(h,events,p,k,c,source,fields)
    e = events[k]
    e.update(task=post.turn.task,status=status,line=line,metrics=audit.measurements(stats,len(seq)))
    for n,(state,values) in enumerate(zip(seq,e["metrics"]),1):
        links = [("from","prompt/"+k,"initial prepared inputs")]
        if n>1:
            links.append(("retry",f"{workflow}/{k}/{n-1}","previous failure"))
        gaps = dict(delivery="unobserved",response="withheld" if state=="ok" else state)
        gaps.update({f:"unreported" for f in audit.METRICS if f not in values})
        h.add(f"{workflow}/{k}/{n}",workflow+"-attempt",source,mode="derived",links=links,
              facts=dict(**values,stage=post.turn.stage,attempt=n,state=state,selected=state=="ok",
                         capture="prepared",form=form(post.turn),
                         bytes=e["bytes"]+(n-1)*len(("\n"+production.RETRY).encode())),gaps=gaps)


def equality(table,keys,events,column=-1):
    mask = table[keys[0]][1][column]
    if len(keys)<2:
        require(mask=="-","comparison without counterpart")
        return None
    x,y = (events[k] for k in keys)
    require(mask==table[keys[1]][1][column] and len(mask)==len(FIELDS) and set(mask)<={"0","1"},
            "different worker comparison")
    same = dict(zip(FIELDS,(b=="1" for b in mask),strict=True))
    require(x["task"]==y["task"] and x["agent"]==y["agent"] and
            (not same["initial"] or x["bytes"]==y["bytes"]) and
            (same["input"]==(same["initial"] and x["attempts"]==y["attempts"])) and
            (not same["choice"] or x["code"]==y["code"]),"inconsistent identical input or choice")
    x["same"] = y["same"] = same
    return same
