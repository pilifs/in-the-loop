"""Check the outside assessment against its source and both paths through the debate."""
import gc
from time import perf_counter

import appeal_review
import board_review
import exchange_review as prior
import hearing_check
import hearing_review
import production
import room_review
import treaty
from itl_inference import pin, require

HEADER = appeal_review.HEADER+",metrics"
QUESTION = dict(kind="treaty-reading",by=["story"],arm="arm",arms=list(treaty.ARMS),
                where=dict(step="second"),measure="first")


def books(p,i):
    return [p.base[i],*(k for arm in treaty.ARMS for k in p.books[arm,i][1:])]


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        self.grade_inputs = {k:v for k,v in self.initial.items() if k.startswith("xgrade")}
        return p


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "treaty",13,treaty,Source
    form = staticmethod(treaty.form)

    def check(self):
        require(self.contract["seed"]==treaty.SEED,"unexpected treaty seed")
        p = self.plan = treaty.Treaty(self.agents,self.parent.plan,treaty.SEED,self.batch)
        p.play()
        require(len(self.events)==len(self.lines),"extra treaty attempts")
        for i in p.active:
            # A grading request must change if and only if the manuscript changes.
            requests = [self.parent.grade_inputs[p.advice[i]]]
            texts = [p.answers[p.base[i]].value]
            for a in treaty.SLOTS:
                for n in ([0] if a=="base" else range(1,p.rounds[a,i]+1)):
                    for k in treaty.readings(a,n,i):
                        texts.append(p.answers[p.posts[k].parents[-1]].value)
                        requests.append(self.initial[k])
            require(room_review.identities(requests)==room_review.identities(texts),
                    "different historical or repeated grading request")
            a,b = (p.posts[f"t{arm}ask1-{i}"] for arm in treaty.ARMS)
            require(b.parents==[p.advice[i],*a.parents] and a.turn.task==b.turn.task and
                    self.initial[f"tplainask1-{i}"]!=self.initial[f"tsharedask1-{i}"],
                    "unexpected first intervention")
        return p

    def table(self):
        p = self.plan
        start = min(event["started"] for event in self.events.values())
        rows = [f"treaty/v1,{p.seed},{self.parent.digest}",HEADER]
        for k,post in p.posts.items():
            i = post.stories[0]
            statuses,size,leading = appeal_review.attempts(self,k)
            shape = "-"
            if post.turn.stage=="treatyvote":
                shape = room_review.identities(p.answers[j].value for j in books(p,i))
            cells = [k,len(statuses),post.code,leading,size,shape,*hearing_review.metrics(p,k,i),"+".join(statuses)]
            cells.append("+".join(prior.measure(self.events[f"{post.turn.agent.name}-{k}-{n}"],start)
                                  for n in range(1,len(statuses)+1)))
            rows.append(",".join(map(str,cells)))
        return ("\n".join(rows)+"\n").encode("ascii")


def tables():
    return [(prior.ROOT/"exchange-study/exchange.csv").read_bytes(),*prior.tables()]


def round_info(p,a,n,i):
    keys = {s:f"t{a}{s}{n}-{i}" for s in ("ask","defend","reply","terms","edit","critic","defender")}
    return dict(**keys,n=n,base=p.books[a,i][n-1],grades=treaty.readings(a,n,i),
                target=p.posts[keys["ask"]].code,protect=p.posts[keys["defend"]].code,
                again=n<p.rounds[a,i])


def debate(p,i,j,table):
    final = f"treatyvote-{j}"
    ruling = f"treatyruling-{i}"
    n = p.parent.rounds[i]
    used = p.parent.used[n,i]
    votes = [p.parent.posts[f"x{v}{s}{n}-{i}"].code for s,v in used.items()]
    return dict(base=p.base[i],advice=p.advice[i],objection=p.objection[i],requested="MORE" in votes,
                grades=treaty.readings("base",0,i),identities=table[final][1][4],
                final=final,pick=p.picks[i],last=p.last[i],ruling=p.posts[ruling].code,supervisor=ruling,
                **{a:[round_info(p,a,n,i) for n in range(1,p.rounds[a,i]+1)] for a in treaty.ARMS})


def assess(h,c,events,p,i,source):
    t = c["treaty"]
    keys = books(p,i)
    prior.check_versions(keys,t["identities"],events)
    identities = dict(zip(keys,t["identities"],strict=True))
    old = events[t["advice"]]
    sizes = {"1":old["bytes"]}
    tests = [(r["edit"],r["grades"]) for a in treaty.ARMS for r in t[a]]
    for book,grades in [(t["base"],t["grades"]),*tests]:
        for k in grades:
            require(sizes.setdefault(identities[book],events[k]["bytes"])==events[k]["bytes"],
                    "different lengths on equal grading inputs")
    require(events[t["plain"][0]["ask"]]["bytes"]<events[t["shared"][0]["ask"]]["bytes"],
            "assessment absent from opening request")
    fresh = [events[k]["code"] for k in t["grades"]]
    prior_code = old["code"]
    stable = prior_code if prior_code!="?" and fresh==[prior_code]*2 else "mixed"
    for a in treaty.ARMS:
        for r in t[a]:
            check = events[r["edit"]]["check"]
            check["identical"] = identities[r["edit"]]==identities[r["base"]]
            require(not (check["identical"] and check["changed"]),"changes on repeated text")
        for step,index in (("first",0),("second",1),("terminal",-1)):
            r = t[a][index]
            key = r["edit"]
            grade,echo = [events[k] for k in r["grades"]]
            facts = dict(story=c["id"],room=c["room"],step=step,arm=a,round=r["n"],
                         requested=t["requested"],prior=prior_code,baseline=stable,
                         identity=int(identities[key]),unchanged=identities[key]=="1",
                         passed=events[key]["check"]["passed"],
                         clean=grade["attempts"]==echo["attempts"]==1)
            gaps = {}
            for field,row in (("first",grade),("repeat",echo)):
                if row["code"]=="?":
                    gaps[field] = "unclear reading"
                else:
                    facts[field] = row["code"]=="YES"
            if not gaps and facts["first"]==facts["repeat"]:
                facts["agreed"] = facts["first"]
            else:
                gaps["agreed"] = "unclear or split readings"
            links = [("from","post/"+key,"anonymous manuscript"),
                     ("uses","post/"+t["advice"],"earlier assessment for comparison"),
                     *(("uses","post/"+k,"baseline") for k in t["grades"]),
                     *(("from","post/"+k,"fresh reading") for k in r["grades"])]
            h.add(f"reading/{step}/{key}","treaty-reading",source(key),mode="derived",
                  links=links,facts=facts,gaps=gaps)


def decode_rows(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"treaty/v1,{treaty.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong treaty source")
    h,data,previous = prior.reconstruct(parent,*before)
    p,table = board_review.schedule(lines[2:-1],15,previous,treaty.SEED,treaty.Treaty)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"treaty.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["treaty"] = debate(p,i,j,table)
    for k,post in p.posts.items():
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        t = c["treaty"]
        rounds = t["shared" if k.startswith("tshared") else "plain"]
        *fields,status,stats = table[k][1]
        seq = status.split("+")
        require(str(len(seq))==fields[0] and seq[-1]=="ok" and
                all(t in appeal_review.ERRORS for t in seq[:-1]),"invalid treaty attempts")
        if post.turn.stage=="treatyvote":
            fields[4] = "-"
        hearing_review.record(h,events,p,k,dict(c,rounds=rounds),source(k),fields)
        e = events[k]
        e.update(task=post.turn.task,status=status,line=table[k][0],metrics=prior.measurements(stats,len(seq)))
        for n,(state,values) in enumerate(zip(seq,e["metrics"]),1):
            links = [("from","prompt/"+k,"initial prepared inputs")]
            if n>1:
                links.append(("retry",f"treaty/{k}/{n-1}","previous failure"))
            gaps = dict(delivery="unobserved",response="withheld" if state=="ok" else state)
            gaps.update({f:"unreported" for f in prior.METRICS if f not in values})
            h.add(f"treaty/{k}/{n}","treaty-attempt",source(k),mode="derived",links=links,
                  facts=dict(**values,stage=post.turn.stage,attempt=n,state=state,selected=state=="ok",
                             capture="prepared",form=treaty.form(post.turn),
                             bytes=e["bytes"]+(n-1)*len(("\n"+production.RETRY).encode())),gaps=gaps)
    for i in p.active:
        assess(h,cases[i],events,p,i,source)
    return h,dict(data,treaty=h.revision,treatySeed=p.seed)


if __name__=="__main__":
    args,paths = treaty.arguments()
    require(args.out and not args.out.resolve().is_relative_to(prior.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"treaty",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"treaty.csv").write_bytes(raw)
    with (args.out/"attempts.jsonl").open("xb") as f:
        r.h.write(f)
    print("Checked",len(r.events),"attempts",round(perf_counter()-start,2),"seconds",
          len(r.h),"observations",r.h.revision,"table",pin(raw),flush=True)
    answers = p.answers.copy()
    del r,p
    gc.collect()
    h,data = decode_rows(raw,*tables())
    for k,e in data["events"].items():
        if not e.get("missing"):
            a = answers[k.removeprefix("worker-")]
            e.update(choice=a.value,reason=a.reason)
    with (args.out/"private.html").open("x",encoding="utf-8") as out:
        out.writelines(hearing_review.replay.viewer_chunks(data,template="treaty.html",marker="__TREATY_DATA__"))
    print("Public revision",h.revision,len(h),"observations",round(perf_counter()-start,2),"seconds")
