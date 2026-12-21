"""Verify private requests or reconstruct an Exchange using public observations alone."""
import gc
from pathlib import Path
from time import perf_counter

import appeal_review
import board_review
import exchange
import exchange_policy
import exchange_watch
import hearing_check
import hearing_review
import placement
import placement_review
import production
import recall
import recall_review
import room_review
from itl_inference import pin, require

ROOT = Path(__file__).resolve().parent
QUESTION = dict(kind="exchange-vote",by=["story","round","speaker"],arm="view",
                arms=list(exchange.VIEWS),measure="more")
GRADES = dict(kind="exchange-reading",by=["story","round"],arm="version",
              arms=list(exchange.VERSIONS),measure="yes")


def votes(n,i,s):
    return {v:f"x{v}{s}{n}-{i}" for v in exchange.VIEWS}


def grades(n,i):
    return {s:f"xgrade{s}{n}-{i}" for s in exchange.VERSIONS}


METRICS = ("offset_ms","duration_ms","input","cached","output")


def measure(event,start):
    counts = event.get("usage") or {}
    fields = [round((event["started"]-start)*1000),round(event["seconds"]*1000)]
    for field in METRICS[2:]:
        value = counts.get(field)
        fields.append(value if type(value) is int and 0<=value<10**9 else "-")
    return "/".join(map(str,fields))


def measurements(raw,count):
    """Only relative clocks and explicit token counts can leave the private record."""
    parts = raw.split("+")
    require(len(parts)==count,"missing or extra attempt measurements")
    result = []
    for part in parts:
        row = part.split("/")
        require(len(row)==len(METRICS) and "-" not in row[:2],"invalid attempt measurements")
        result.append({k:room_review.number(v) for k,v in zip(METRICS,row) if v!="-"})
    return result


class Source(placement.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "exchange",13,exchange,Source
    form = staticmethod(exchange.form)

    def check(self):
        require(self.contract["seed"]==exchange.SEED,"unexpected exchange seed")
        p = self.plan = exchange.Exchange(self.agents,self.parent.plan,exchange.SEED,self.batch)
        p.play()
        require(len(self.events)==len(self.lines),"extra exchange attempts")
        for i in p.active:
            for n in range(1,p.rounds[i]+1):
                for s in recall.SPEAKERS:
                    a,b,c,d = (self.initial[k] for k in votes(n,i,s).values())
                    require(a==b!=c==d,"different repeats or identical order treatments")
                texts = [p.answers[k].value for k in p.versions(n,i).values()]
                requests = [self.initial[k] for k in grades(n,i).values()]
                require(room_review.identities(texts)==room_review.identities(requests),
                        "blind readings differ from text identities")
        return p

    def table(self):
        p = self.plan
        start = min(event["started"] for event in self.events.values())
        rows = [f"exchange/v2,{p.seed},{self.parent.digest}",appeal_review.HEADER+",metrics"]
        for k,post in p.posts.items():
            i,stage = post.stories[0],post.turn.stage
            statuses,size,leading = appeal_review.attempts(self,k)
            shape = "-"
            if stage.startswith("xread"):
                books = p.versions(int(stage[-1]),i).values()
                shape = room_review.identities(p.answers[j].value for j in books)
            elif stage=="exchangevote":
                shape = room_review.identities(p.answers[j].value for j in p.winners[i])
            cells = [k,len(statuses),post.code,leading,size,shape,*hearing_review.metrics(p,k,i),"+".join(statuses)]
            cells.append("+".join(measure(self.events[f"{post.turn.agent.name}-{k}-{n}"],start)
                                  for n in range(1,len(statuses)+1)))
            rows.append(",".join(map(str,cells)))
        return ("\n".join(rows)+"\n").encode("ascii")


def tables():
    files = ["recall-study/placement.csv","recall-study/recall.csv","forum-study/focus.csv",
             *(f"{s}-study/{s}.csv" for s in recall_review.forum_review.TABLES[:-1]),"room-study/posts.csv"]
    return [(ROOT/f).read_bytes() for f in files]


def restore(raw,previous,*before):
    h,data,prior = recall_review.reconstruct(previous,*before)
    placement_review.project(raw,h,data,pin(previous))

    def batch(turns):
        return {k:production.Contribution(k,h["post/"+k]["facts"]["code"],"") for k in turns}

    agents = production.roster("mixed","swarm",len(prior.stories))
    p = placement.Placement(agents,prior,placement.SEED,batch)
    p.play()
    return h,data,p


def debate(p,n,i,table):
    ballot = f"xread{n}-{i}"
    return dict(n=n,base=p.winners[i][n-1],target=p.posts[f"xobject{n}-{i}"].code,
                protect=p.posts[f"xguard{n}-{i}"].code,versions=p.versions(n,i),
                pick=p.picks[n,i],order=p.ballots[n,i],ballot=ballot,identities=table[ballot][1][4],
                grades=grades(n,i),votes={s:votes(n,i,s) for s in recall.SPEAKERS},
                used=p.used[n,i],again=n<p.rounds[i],last=p.winners[i][n])


def check_versions(keys,shape,events):
    keys = list(keys)
    require(len(shape)==len(keys) and shape==room_review.identities(shape),"invalid text identity")
    for j,key in enumerate(keys):
        first = keys[shape.index(shape[j])]
        require(shape[keys.index(key)]==shape[j] and all(events[key]["check"][f]==events[first]["check"][f]
                for f in (*hearing_review.clinic_review.FIELDS,"words")),"inconsistent identical manuscripts")


def assess(h,events,c,source):
    x = c["exchange"]
    check_versions([x["base"],*(r["last"] for r in x["rounds"])],x["identities"],events)
    for r in x["rounds"]:
        n,shape = r["n"],r["identities"]
        check_versions(r["versions"].values(),shape,events)
        require((x["identities"][n-1]==x["identities"][n])==
                (shape[0]==shape[exchange.VERSIONS.index(r["pick"])]),"different round and final identities")
        shared = dict(story=c["id"],room=c["room"],branch=x["branch"],round=n)
        clean = all(events[g]["attempts"]==1 for g in r["grades"].values())
        for j,(s,k) in enumerate(r["grades"].items()):
            version = r["versions"][s]
            if j:
                check = events[version]["check"]
                check["identical"] = shape[j]==shape[0]
                require(not (check["identical"] and check["changed"]),"changes on repeated text")
            e = events[k]
            same = r["grades"][exchange.VERSIONS[shape.index(shape[j])]]
            require(e["bytes"]==events[same]["bytes"],"different lengths on equal text")
            facts = dict(**shared,version=s,manuscript=version,identity=int(shape[j]),
                         prepared=[int(shape[j]),e["attempts"]],attempts=e["attempts"],clean=clean,
                         chosen=s==r["pick"],passed=events[version]["check"]["passed"],code=e["code"])
            gaps = {}
            if e["code"]=="?":
                gaps["yes"] = "unclear grade"
            else:
                facts["yes"] = e["code"]=="YES"
            h.add("grade/"+k,"exchange-reading",source(k),mode="derived",facts=facts,gaps=gaps,
                  links=[("from","post/"+k,"separate reading"),("uses","post/"+version,"anonymous text"),
                         ("uses","post/"+r["ballot"],"selection compared after both replies")])
        for s,group in r["votes"].items():
            require(len({events[k]["bytes"] for k in group.values()})==1,"unequal vote request lengths")
            clean = all(events[v]["attempts"]==1 for v in group.values())
            for v,k in group.items():
                e = events[k]
                facts = dict(**shared,speaker=s,view=v,used=v==r["used"][s],code=e["code"],
                             clean=clean,prepared=[e["reminder"],e["attempts"]],
                             order=e["reminder"],bytes=e["bytes"],attempts=e["attempts"])
                gaps = {}
                if e["code"]=="?":
                    gaps["more"] = "unclear request"
                else:
                    facts["more"] = e["code"]=="MORE"
                h.add("vote/"+k,"exchange-vote",source(k),mode="derived",facts=facts,gaps=gaps,
                      links=[("from","post/"+k,"worker response"),("uses","post/"+r["last"],"winner"),
                             ("uses","post/"+x["lookup"],"archive choice")])


def decode_rows(raw,parent,*before):
    return reconstruct(raw,parent,*before)[:2]


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    timed = lines[0].startswith("exchange/v2,")
    version,header = ("v2",appeal_review.HEADER+",metrics") if timed else ("v1",appeal_review.HEADER)
    require(lines[:2]==[f"exchange/{version},{exchange.SEED},{pin(parent)}",header]
            and lines[-1]=="","wrong exchange source")
    h,data,previous = restore(parent,*before)
    p,table = board_review.schedule(lines[2:-1],15 if timed else 14,previous,exchange.SEED,exchange.Exchange)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"exchange.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        final = f"exchangevote-{j}"
        cases[i]["exchange"] = dict(branch=p.branch[i],lookup=p.lookup[i],opened=p.opened[i],
            request=previous.posts[p.lookup[i]].code,base=p.winners[i][0],last=p.last[i],
            rounds=[debate(p,n,i,table) for n in range(1,p.rounds[i]+1)],final=final,
            identities=table[final][1][4],ruling=p.posts[f"exchangeruling-{i}"].code)
    for k,post in p.posts.items():
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        *fields,status = table[k][1][:-1] if timed else table[k][1]
        seq = status.split("+")
        require(str(len(seq))==fields[0] and seq[-1]=="ok" and
                all(t in appeal_review.ERRORS for t in seq[:-1]),"invalid exchange attempts")
        if post.turn.stage.startswith("xread") or post.turn.stage=="exchangevote":
            fields[4] = "-"
        hearing_review.record(h,events,p,k,dict(c,rounds=c["exchange"]["rounds"]),source(k),fields)
        e = events[k]
        e.update(task=post.turn.task,status=status,line=table[k][0])
        if timed:
            e["metrics"] = measurements(table[k][1][-1],len(seq))
        # Expose corrective text and the status of each attempt independently.
        # These rows describe what the recorder verified in private.
        for n,state in enumerate(seq,1):
            ref = f"exchange/{k}/{n}"
            links = [("from","prompt/"+k,"initial prepared inputs")]
            if n>1:
                links.append(("retry",f"exchange/{k}/{n-1}","previous failure"))
            stats = e["metrics"][n-1] if timed else {}
            gaps = dict(delivery="unobserved",response="withheld" if state=="ok" else state)
            if timed:
                gaps.update({key:"unreported" for key in METRICS if key not in stats})
            h.add(ref,"exchange-attempt",source(k),mode="derived",links=links,
                  facts=dict(**stats,stage=post.turn.stage,attempt=n,state=state,selected=state=="ok",
                             capture="prepared",form=exchange.form(post.turn),
                             bytes=e["bytes"]+(n-1)*len(("\n"+production.RETRY).encode())),
                  gaps=gaps)
        form = exchange.form(post.turn)
        if form.startswith("note:"):
            e["reminder"] = production.reminder(form[5:].split(","))
    for i in p.active:
        assess(h,events,cases[i],source)
    return h,dict(data,exchange=h.revision,exchangeSeed=p.seed),p


def write_page(path,data):
    with path.open("x",encoding="utf-8") as out:
        out.writelines(hearing_review.replay.viewer_chunks(data,template="exchange.html",marker="__EXCHANGE_DATA__"))


if __name__=="__main__":
    args,paths = exchange.arguments()
    require(args.out and not args.out.resolve().is_relative_to(ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"exchange",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"exchange.csv").write_bytes(raw)
    with (args.out/"attempts.jsonl").open("xb") as f:
        r.h.write(f)
    print("Checked",len(r.events),"attempts",round(perf_counter()-start,2),"seconds",
          len(r.h),"observations",r.h.revision,"table",pin(raw),flush=True)
    answers = p.answers.copy()
    monitor = exchange_watch.Watch(r.contract)
    with (args.root/"exchange/events.jsonl").open("rb") as f:
        monitor.poll(f)
    receipt = r.receipt(args.root/"exchange",args.pin)
    require(monitor.digest.hexdigest()==receipt["events.jsonl"],"changed event stream")
    del r,p
    gc.collect()
    h,data = decode_rows(raw,*tables())
    for k,e in data["events"].items():
        if not e.get("missing"):
            a = answers[k.removeprefix("worker-")]
            e.update(choice=a.value,reason=a.reason)
    exchange_watch.compare(monitor.report(),h,QUESTION,GRADES)
    data["scenarios"] = exchange_policy.scenarios(data)
    write_page(args.out/"private.html",data)
    print("Public revision",h.revision,len(h),"observations",round(perf_counter()-start,2),"seconds")
