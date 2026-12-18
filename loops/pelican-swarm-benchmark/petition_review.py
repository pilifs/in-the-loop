"""Reproduce the petition, two debates and the blind checks of each complete text."""
import gc
from time import perf_counter

import appeal_review
import board_review
import exchange_review as audit
import hearing_check
import hearing_review
import petition
import production
import room_review
import treaty
import treaty_review as prior
from itl_inference import pin, require

HEADER = appeal_review.HEADER+",metrics"
QUESTION = dict(kind="petition-reading",by=["story"],arm="arm",arms=list(petition.ARMS),
                where=dict(step="second",opened=True),measure="majority")
REPEATS = dict(kind="petition-grade",by=["story","identity"],measure="yes")


def versions(p,i):
    yield p.base[i], "base", 0
    for a in petition.ARMS:
        for n,k in enumerate(p.books[a,i][1:],1):
            yield k,a,n


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        self.starts = {k:self.initial[k] for i in p.active
                       for k in treaty.readings("plain",p.rounds["plain",i],i)}
        return p


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "petition",13,petition,Source
    form = staticmethod(petition.form)

    def check(self):
        require(self.contract["seed"]==petition.SEED,"unexpected petition seed")
        p = self.plan = petition.Petition(self.agents,self.parent.plan,petition.SEED,self.batch)
        p.play()
        require(len(self.events)==len(self.lines),"extra petition attempts")
        for i in p.active:
            requests = [self.parent.starts[k] for k in p.advice[i]]
            texts = [p.answers[p.base[i]].value]*2
            for book,a,n in versions(p,i):
                for k in petition.readings(a,n,i):
                    requests.append(self.initial[k])
                    texts.append(p.answers[book].value)
            require(room_review.identities(requests)==room_review.identities(texts),
                    "grading inputs differ from manuscript identities")
            k,l = (f"j{a}ask1-{i}" for a in petition.ARMS)
            sealed = p.posts[k].parents
            advice = p.advice[i] if p.opened[i] else []
            require(p.posts[l].parents==sealed[:-2]+advice+sealed[-2:] and
                    (self.initial[k]!=self.initial[l])==p.opened[i],"wrong petition disclosure")
            if len(p.stories)==1000:
                readers = set(p.readers[i])
                require(len(readers)==3 and not readers.intersection(p.members[i])
                        and p.parent.posts[p.advice[i][0]].turn.agent not in readers,"reader overlap")
        return p

    def table(self):
        p = self.plan
        start = min(event["started"] for event in self.events.values())
        rows = [f"petition/v1,{p.seed},{self.parent.digest}",HEADER]
        for k,post in p.posts.items():
            i = post.stories[0]
            statuses,size,leading = appeal_review.attempts(self,k)
            shape = "-"
            if post.turn.stage=="petitionvote":
                shape = room_review.identities(p.answers[b].value for b,_,_ in versions(p,i))
            timing = "+".join(audit.measure(self.events[f"{post.turn.agent.name}-{k}-{n}"],start)
                              for n in range(1,len(statuses)+1))
            cells = [k,len(statuses),post.code,leading,size,shape,*hearing_review.metrics(p,k,i),
                     "+".join(statuses),timing]
            rows.append(",".join(map(str,cells)))
        return ("\n".join(rows)+"\n").encode("ascii")


def tables():
    return [(audit.ROOT/"treaty-study/treaty.csv").read_bytes(),*prior.tables()]


def round_info(p,a,n,i):
    keys = {s:f"j{a}{s}{n}-{i}" for s in ("ask","defend","reply","terms","edit","critic","defender")}
    return dict(**keys,n=n,base=p.books[a,i][n-1],grades=petition.readings(a,n,i),
                target=p.posts[keys["ask"]].code,protect=p.posts[keys["defend"]].code,
                again=n<p.rounds[a,i])


def debate(p,i,j,table):
    final = f"petitionvote-{j}"
    ruling = f"petitionruling-{i}"
    votes = p.parent.logs["plain",i][-2:]
    return dict(base=p.base[i],objection=p.objection[i],advice=p.advice[i],petitions=p.petitions[i],
                opened=p.opened[i],requested=any(p.parent.posts[k].code=="MORE" for k in votes),
                grades=petition.readings("base",0,i),identities=table[final][1][4],
                final=final,pick=p.picks[i],last=p.last[i],ruling=p.posts[ruling].code,supervisor=ruling,
                **{a:[round_info(p,a,n,i) for n in range(1,p.rounds[a,i]+1)] for a in petition.ARMS})


def majority(codes):
    return next((v for v in ("YES","NO") if codes.count(v)>=2),"?")


def assess(h,c,events,p,i,source):
    t = c["petition"]
    keys = [book for book,_,_ in versions(p,i)]
    audit.check_versions(keys,t["identities"],events)
    ids = dict(zip(keys,map(int,t["identities"]),strict=True))
    prior_codes = [events[k]["code"] for k in t["advice"]]
    sizes = {1:events[t["advice"][0]]["bytes"]}
    require(events[t["advice"][1]]["bytes"]==sizes[1],"prior sizes differ")
    sealed,choice = (events[t[a][0]["ask"]]["bytes"] for a in petition.ARMS)
    require(choice>sealed if t["opened"] else choice==sealed,"wrong opening lengths")
    baseline = majority([events[k]["code"] for k in t["grades"]])
    shared = dict(story=c["id"],room=c["room"],opened=t["opened"],requested=t["requested"])
    for book,a,n in versions(p,i):
        if n:
            r = t[a][n-1]
            check = events[book]["check"]
            check["identical"] = ids[book]==ids[r["base"]]
            require(not (check["identical"] and check["changed"]),"changes on repeated text")
        for slot,k in enumerate(petition.readings(a,n,i),1):
            e = events[k]
            require(sizes.setdefault(ids[book],e["bytes"])==e["bytes"],"different lengths on equal grading inputs")
            facts = dict(**shared,identity=ids[book],arm=a,round=n,slot=slot,reader=e["agent"],
                         model=e["model"],attempts=e["attempts"],clean=e["attempts"]==1)
            gaps = {}
            if e["code"]=="?":
                gaps["yes"] = "unclear verdict"
            else:
                facts["yes"] = e["code"]=="YES"
            h.add("grade/"+k,"petition-grade",source(k),mode="derived",facts=facts,gaps=gaps,
                  links=[("from","post/"+k,"outside reading"),("uses","post/"+book,"anonymous manuscript"),
                         ("uses","post/"+t["final"],"text identity from private comparison"),
                         ("uses","post/"+t["petitions"][-1],"access decision for grouping"),
                         *(("uses","post/"+v,"previous worker request") for v in p.parent.logs["plain",i][-2:])])
    for step,index in (("first",0),("second",1),("terminal",-1)):
        left,right = paired = [t[a][index] for a in petition.ARMS]
        for a,r in zip(petition.ARMS,paired):
            book = r["edit"]
            codes = [events[k]["code"] for k in r["grades"]]
            facts = dict(**shared,step=step,arm=a,round=r["n"],identity=ids[book],pick=t["pick"],
                         prior=majority(prior_codes).replace("?","mixed"),baseline=baseline,
                         passed=events[book]["check"]["passed"],unchanged=ids[book]==1,
                         same_text=ids[left["edit"]]==ids[right["edit"]],
                         no_retries=all(events[k]["attempts"]==1 for row in paired for k in row["grades"]))
            gaps = {}
            for name,code in (("first",codes[0]),("majority",majority(codes)),
                              ("agreed",codes[0] if len(set(codes))==1 else "?")):
                if code=="?":
                    gaps[name] = "unclear or divided readings"
                else:
                    facts[name] = code=="YES"
            h.add(f"petition/{step}/{book}","petition-reading",source(book),mode="derived",
                  facts=facts,gaps=gaps,
                  links=[("from","post/"+book,"manuscript and check"),
                         ("uses","post/"+t["final"],"preference and identity comparison"),
                         *(("from","grade/"+k,"outside reading") for k in r["grades"]),
                         *(("uses","grade/"+k,"other branch retry count")
                           for row in paired if row!=r for k in row["grades"]),
                         *(("uses","post/"+k,"earlier verdict") for k in t["advice"]),
                         *(("uses","grade/"+k,"unchanged text") for k in t["grades"])])


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"petition/v1,{petition.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong petition source")
    h,data,previous = prior.reconstruct(parent,*before)
    p,table = board_review.schedule(lines[2:-1],15,previous,petition.SEED,petition.Petition)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"petition.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["petition"] = debate(p,i,j,table)
    for k,post in p.posts.items():
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        t = c["petition"]
        rounds = t["choice" if k.startswith("jchoice") else "sealed"]
        *fields,status,stats = table[k][1]
        seq = status.split("+")
        require(str(len(seq))==fields[0] and seq[-1]=="ok" and
                all(t in appeal_review.ERRORS for t in seq[:-1]),"invalid petition attempts")
        if post.turn.stage=="petitionvote":
            fields[4] = "-"
        hearing_review.record(h,events,p,k,dict(c,rounds=rounds),source(k),fields)
        e = events[k]
        e.update(task=post.turn.task,status=status,line=table[k][0],metrics=audit.measurements(stats,len(seq)))
        for n,(state,values) in enumerate(zip(seq,e["metrics"]),1):
            links = [("from","prompt/"+k,"initial prepared inputs")]
            if n>1:
                links.append(("retry",f"petition/{k}/{n-1}","previous failure"))
            gaps = dict(delivery="unobserved",response="withheld" if state=="ok" else state)
            gaps.update({f:"unreported" for f in audit.METRICS if f not in values})
            h.add(f"petition/{k}/{n}","petition-attempt",source(k),mode="derived",links=links,
                  facts=dict(**values,stage=post.turn.stage,attempt=n,state=state,selected=state=="ok",
                             capture="prepared",form=petition.form(post.turn),
                             bytes=e["bytes"]+(n-1)*len(("\n"+production.RETRY).encode())),gaps=gaps)
    for i in p.active:
        assess(h,cases[i],events,p,i,source)
    return h,dict(data,petition=h.revision,petitionSeed=p.seed),p


def write_page(path,data):
    with path.open("x",encoding="utf-8") as out:
        out.writelines(hearing_review.replay.viewer_chunks(data,template="petition.html",marker="__PETITION_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(("petition",))
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"petition",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"petition.csv").write_bytes(raw)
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
    write_page(args.out/"private.html",data)
    print("Public revision",h.revision,len(h),"observations",round(perf_counter()-start,2),"seconds")
