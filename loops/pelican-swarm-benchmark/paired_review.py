"""Project and check aligned contributions without exposing text or reusable hashes."""
from collections import defaultdict

import appeal_review
import exchange_review as audit
import hearing_review
import production
import room_review
from itl_inference import decode, require

FIELDS = ("initial","input","choice","reason")


def table(review,header,ballot,books,workers,extra=None,*,partial=False):
    """Expose equality only within a declared pair or the books of one case."""
    p = review.plan
    start = min(event["started"] for event in review.events.values())
    version = review.workflow+("-interruption" if partial else "")
    rows = [f"{version}/v1,{p.seed},{review.parent.digest}",header]
    pairs = {}
    for i in p.active:
        for _,_,keys in workers(p,i):
            if len(keys)==2 and all(k in p.answers for k in keys):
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
                 "+".join(statuses) or "unobserved",timing or "-",pairs.get(k,"-")]
        if extra is not None:
            cells.extend(extra.get(k,["-"]))
        rows.append(",".join(map(str,cells)))
    return ("\n".join(rows)+"\n").encode("ascii")


def record(h,events,p,k,c,source,row,workflow,form,ballot,*,missing=False):
    line,columns = row
    *fields,status,stats,paired = columns
    if missing and status=="unobserved":
        planned(h,events,p,k,c,source,line,fields,stats)
        return
    seq = status.split("+")
    require(str(len(seq))==fields[0] and (seq[-1]=="ok")!=missing and
            all(t in appeal_review.ERRORS for t in (seq if missing else seq[:-1])),"invalid "+workflow+" attempts")
    post = p.posts[k]
    if post.turn.stage==ballot:
        fields[4] = "-"
    hearing_review.record(h,events,p,k,c,source,fields,error=seq[-1] if missing else None)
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


def planned(h,events,p,k,c,source,line,fields,stats):
    """The barrier declared a slot. No recorded attempt establishes a client input."""
    post = p.posts[k]
    code = "?" if post.options else "-"
    require(fields==["0",code,"?","0",*(["-"]*8)] and stats=="-" and k not in p.feedback,
            "unexpected planned slot")
    error = "no recorded attempt"
    agent = post.turn.agent
    labels = [item.field for item in post.turn.parents]
    facts = dict(story=c["id"],room=c["room"],agent=agent.name,stage=post.turn.stage,
                 model=room_review.MODELS[agent.model],attempts=0)
    events[k] = dict(id=k,**facts,line=line,code=code,leading="?",parents=post.parents,fields=labels,
                     controls=post.controls,feedback=None,options=list(post.options),missing=True,error=error,
                     task=post.turn.task,status="unobserved",metrics=[],bytes=0)
    h.add("prompt/"+k,"prompt",source,mode="gap",facts=dict(capture="unavailable",stage=post.turn.stage),
          gaps=dict(request=error,delivery="unobserved"),
          links=[("references","post/"+key,f"planned {j} {field}") for j,(key,field) in
                 enumerate(zip(post.parents,labels,strict=True),1)])
    h.add("post/"+k,"post",source,mode="gap",facts=facts,gaps=dict(text=error,code=error),
          links=[("references","prompt/"+k,"planned input")])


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


class Lanes:
    def verify_lanes(self, schedule, repeats):
        """Check recorded time as well as the seeded reconstruction order."""
        require(self.contract["seed"]==self.scheduler.SEED and self.contract["workers"]<=108,
                "unexpected peer configuration")
        self.original,self.lines,self.positions,self.index = self.lines,[],[],defaultdict(list)
        for j,line in enumerate(self.original):
            self.index[decode(line)["id"].rsplit("-",1)[0]].append(j)
        p = self.plan = schedule(self.agents,self.parent.plan,self.scheduler.SEED,self.batch)
        p.play()
        require(not self.index and len(self.events)==len(self.original),"extra peer events")
        self.original.clear()
        for i in p.active:
            for _,_,(x,y) in repeats(p,i):
                require(self.initial[x]==self.initial[y],"repeat differs")
        times = {}
        for k in p.posts:
            last = self.events[p.answers[k].id]
            first = self.events[last["id"].rsplit("-",1)[0]+"-1"]
            times[k] = (first["started"]*1000,(last["started"]+last["seconds"])*1000)
        p.check_times(times)
        return p


def identities(h,c,events,source,table,keys,workflow,previous):
    t = c[workflow]
    shape = table[t["final"]][1][4]
    audit.check_versions(keys,shape,events)
    ids = t["ids"] = dict(zip(keys,(int(v,36) for v in shape),strict=True))
    x,y = t["before"]["books"]
    if previous is not None:
        earlier = c[previous]["ids"]
        require((ids[x]==ids[y])==(earlier[x]==earlier[y]),"changed earlier identity")
    h.add(workflow+"/books/"+c["id"],workflow+"-books",source(t["final"]),mode="derived",
          facts=dict(story=c["id"],books=keys,identities=shape),
          links=[("from","post/"+k,"submission") for k in dict.fromkeys(keys)],
          gaps=dict(text="private manuscripts"))
    for r in t["rounds"]:
        k = r["edit"]
        check = events[k]["check"]
        check["identical"] = ids[k]==ids[r["base"]]
        require(not (check["identical"] and check["changed"]),"changes on identical text")

    return ids[x]==ids[y]


def posts(h,cases,events,p,table,source,workflow,on_post=None,*,opening=None):
    times = {}
    for k,post in p.posts.items():
        require(k not in events,"duplicate post")
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        story = c[workflow.ARM]
        base = opening(story,k) if opening and k in p.previous else None
        record(h,events,p,k,dict(c,rounds=story["rounds"],comparison=base),source(k),table[k],
                     workflow.ARM,workflow.form,workflow.BALLOT)
        if on_post:
            on_post(k,post,c)
        metrics = events[k]["metrics"]
        times[k] = (metrics[0]["offset_ms"],metrics[-1]["offset_ms"]+metrics[-1]["duration_ms"])
        require(all(v["offset_ms"]+1>=u["offset_ms"]+u["duration_ms"]
                    for u,v in zip(metrics,metrics[1:])),"retry before attempt")
    p.check_times(times)


def local_identities(review,keys):
    """Publish equality only within one supplied sequence, never a reusable digest."""
    replies = [review.plan.answers[k] for k in keys]
    return "".join(room_review.identities(group) for group in (
        [review.initial[k] for k in keys],
        [review.events[a.id]["input_sha256"] for a in replies],
        [a.value for a in replies],
        [a.reason for a in replies]))


def checked_identities(events,keys,labels):
    """Check the four partitions against observable constraints within a group."""
    n = len(keys)
    require(n>0 and len(labels)==len(FIELDS)*n and len(set(keys))==n,"wrong comparison width")
    rows = [events[k] for k in keys]
    values = {}
    for j,field in enumerate(FIELDS):
        column = labels[n*j:n*(j+1)]
        require(column==room_review.identities(column),"unexpected comparison labels")
        values[field] = column
    for field in ("agent","task","options"):
        require(all(e[field]==rows[0][field] for e in rows),"different comparison task")
    require(values["input"]==room_review.identities(zip(values["initial"],(e["attempts"] for e in rows))),
            "unexpected successful inputs")
    sizes,codes = {},{}
    for j,e in enumerate(rows):
        require(sizes.setdefault(values["initial"][j],e["bytes"])==e["bytes"],"different input length")
        require(codes.setdefault(values["choice"][j],e["code"])==e["code"],"different choice code")
    return {k:{f:col[j] for f,col in values.items()} for j,k in enumerate(keys)}
