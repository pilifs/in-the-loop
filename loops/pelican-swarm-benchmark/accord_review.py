"""Trace a proposal, its disposition, the resulting text and both outside readings."""

import accord
import appeal_review
import board_review
import exchange_review as audit
import hearing_check
import hearing_review
import petition
import petition_review as prior
import production
import room_review
import treaty
from itl_inference import pin, require

QUESTION = dict(kind="accord-reading",by=["story"],arm="arm",arms=list(accord.ARMS),
                where=dict(step="second"),measure="majority")
REPEATS = dict(kind="accord-grade",by=["story","identity","reader"],measure="yes")


def versions(p,i):
    yield p.base[i],"base",0
    yield p.proposals["shared",1,i],"shared",1
    for a in accord.ARMS:
        for n in range(2,p.rounds[a,i]+1):
            yield p.proposals[a,n,i],a,n


def panels(p,i):
    yield from versions(p,i)
    for a in accord.ARMS:
        yield p.books[a,i][-1],a,0


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        self.starts = {k:self.initial[k] for i in p.active
                       for a,n in (("base",0),("choice",1)) for k in petition.readings(a,n,i)}
        return p


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "accord",13,accord,Source
    form = staticmethod(accord.form)

    def check(self):
        require(self.contract["seed"]==accord.SEED,"unexpected accord seed")
        p = self.plan = accord.Accord(self.agents,self.parent.plan,accord.SEED,self.batch)
        p.play()
        require(len(self.events)==len(self.lines),"extra accord attempts")
        for i in p.active:
            requests,texts = [],[]
            for book,a,n in panels(p,i):
                for k in accord.readings(a,n,i):
                    requests.append(self.initial[k])
                    texts.append(p.answers[book].value)
                if a in ("base","shared"):
                    k = petition.readings("base" if not n else "choice",n,i)[0]
                    require(requests[-1]==self.parent.starts[k],"changed grading request")
            require(room_review.identities(requests)==room_review.identities(texts),
                    "different grading inputs for identical text or vice versa")
            for s in ("critic","defender"):
                keys = [accord.key(a,s,1,i) for a in accord.ARMS]
                same = p.books["adopt",i][1]==p.books["vote",i][1]
                require(not same or self.initial[keys[0]]==self.initial[keys[1]],"different control inputs")
        return p

    def table(self):
        p = self.plan
        start = min(event["started"] for event in self.events.values())
        rows = [f"accord/v1,{p.seed},{self.parent.digest}",prior.HEADER]
        for k,post in p.posts.items():
            i = post.stories[0]
            statuses,size,leading = appeal_review.attempts(self,k)
            shape = "-"
            if post.turn.stage=="accordvote":
                shape = room_review.identities(p.answers[b].value for b,_,_ in versions(p,i))
            timing = "+".join(audit.measure(self.events[f"{post.turn.agent.name}-{k}-{n}"],start)
                              for n in range(1,len(statuses)+1))
            cells = [k,len(statuses),post.code,leading,size,shape,*hearing_review.metrics(p,k,i),
                     "+".join(statuses),timing]
            rows.append(",".join(map(str,cells)))
        return ("\n".join(rows)+"\n").encode("ascii")


def tables():
    return [(audit.ROOT/"petition-study/petition.csv").read_bytes(),*prior.tables()]


def round_info(p,a,n,i):
    branch = "shared" if n==1 else a
    keys = {s:accord.key(branch,s,n,i) for s in ("casekeep","casetake","left","right","chair")}
    keys.update({s:accord.key(a,s,n,i) for s in ("critic","defender")})
    author = p.parent if n==1 else p
    prefix = "jchoice" if n==1 else "a"+a
    keys.update({s:f"{prefix}{s}{n}-{i}" for s in ("ask","defend","terms","edit")})
    last = p.books[a,i][n]
    return dict(**keys,n=n,base=p.books[a,i][n-1],grades=accord.readings(branch,n,i),
                target=author.posts[keys["ask"]].code,protect=author.posts[keys["defend"]].code,
                kept=last!=keys["edit"],last=last,again=n<p.rounds[a,i])


def debate(p,i,j,table):
    final = f"accordvote-{j}"
    ruling = f"accordruling-{i}"
    return dict(base=p.base[i],objection=p.objection[i],opened=p.parent.opened[i],
                grades=accord.readings("base",0,i),identities=table[final][1][4],
                repeat={a:accord.readings(a,0,i) for a in accord.ARMS},order=p.orders[i],
                final=final,pick=p.picks[i],last=p.last[i],ruling=p.posts[ruling].code,supervisor=ruling,
                **{a:[round_info(p,a,n,i) for n in range(1,p.rounds[a,i]+1)] for a in accord.ARMS})


def record(h,events,p,c,k,source,row):
    t = c["accord"]
    rounds = t["vote" if k.startswith("avote") else "adopt"]
    line,columns = row
    *fields,status,stats = columns
    seq = status.split("+")
    require(str(len(seq))==fields[0] and seq[-1]=="ok" and
            all(t in appeal_review.ERRORS for t in seq[:-1]),"invalid accord attempts")
    post = p.posts[k]
    if post.turn.stage=="accordvote":
        fields[4] = "-"
    hearing_review.record(h,events,p,k,dict(c,rounds=rounds),source,fields)
    e = events[k]
    e.update(task=post.turn.task,status=status,line=line,metrics=audit.measurements(stats,len(seq)))
    for n,(state,values) in enumerate(zip(seq,e["metrics"]),1):
        links = [("from","prompt/"+k,"initial prepared inputs")]
        if n>1:
            links.append(("retry",f"accord/{k}/{n-1}","previous failure"))
        gaps = dict(delivery="unobserved",response="withheld" if state=="ok" else state)
        gaps.update({f:"unreported" for f in audit.METRICS if f not in values})
        h.add(f"accord/{k}/{n}","accord-attempt",source,mode="derived",links=links,
              facts=dict(**values,stage=post.turn.stage,attempt=n,state=state,selected=state=="ok",
                         capture="prepared",form=accord.form(post.turn),
                         bytes=e["bytes"]+(n-1)*len(("\n"+production.RETRY).encode())),gaps=gaps)


def assess(h,c,events,p,i,source):
    t = c["accord"]
    keys = [book for book,_,_ in versions(p,i)]
    audit.check_versions(keys,t["identities"],events)
    ids = dict(zip(keys,map(int,t["identities"]),strict=True))
    first = t["vote"][0]
    require(events[first["edit"]]["check"]["identical"]==(ids[first["edit"]]==1),
            "shared proposal differs from prior identity")
    shared = dict(story=c["id"],room=c["room"])
    initial,sizes = {},{}
    for book,a,n in panels(p,i):
        grades = accord.readings(a,n,i)
        again = a in accord.ARMS and n==0
        if not again:
            initial[book] = grades
        if n>=2:
            check = events[book]["check"]
            check["identical"] = ids[book]==ids[p.previous[book]]
            require(not (check["identical"] and check["changed"]),"changes on identical text")
        for slot,k in enumerate(grades,1):
            e = events[k]
            require(sizes.setdefault(ids[book],e["bytes"])==e["bytes"],"different lengths on equal grading inputs")
            facts = dict(**shared,identity=ids[book],arm=a,round=n,slot=slot,reader=e["agent"],
                         model=e["model"],attempts=e["attempts"],repeat=again)
            gaps = {}
            if e["code"]=="?":
                gaps["yes"] = "unclear verdict"
            else:
                facts["yes"] = e["code"]=="YES"
            h.add("grade/"+k,"accord-grade",source(k),mode="derived",facts=facts,gaps=gaps,
                  links=[("from","post/"+k,"outside reading"),("uses","post/"+book,"anonymous manuscript"),
                         ("uses","post/"+t["final"],"text identity from private comparison")])
    for step,index in (("first",0),("second",1),("terminal",-1)):
        left,right = paired = [t[a][index] for a in accord.ARMS]
        for a,r in zip(accord.ARMS,paired):
            book = r["last"]
            grades = initial[book]
            codes = [events[k]["code"] for k in grades]
            facts = dict(**shared,step=step,arm=a,round=r["n"],identity=ids[book],pick=t["pick"],
                         opened=t["opened"],kept=right["kept"],first_keep=first["kept"],
                         passed=events[book]["check"]["passed"],unchanged=ids[book]==1,
                         same_text=ids[left["last"]]==ids[right["last"]])
            gaps = {}
            measures = dict(first=codes[0],majority=prior.majority(codes),
                            agreed=codes[0] if len(set(codes))==1 else "?")
            repeat = []
            if step=="terminal":
                repeat = t["repeat"][a]
                measures["repeat"] = prior.majority([events[k]["code"] for k in repeat])
            else:
                gaps["repeat"] = "only measured at endpoints"
            for name,code in measures.items():
                if code=="?":
                    gaps[name] = "unclear or divided readings"
                else:
                    facts[name] = code=="YES"
            h.add(f"accord/{step}/{a}/{c['id']}","accord-reading",source(r["critic"]),mode="derived",
                  facts=facts,gaps=gaps,
                  links=[("from","post/"+book,"advanced manuscript"),
                         ("uses","post/"+t["final"],"preference and identity comparison"),
                         ("uses","post/"+c["petition"]["petitions"][-1],"opening decision"),
                         *(("uses","prompt/"+q["critic"],"recorded advancement")
                           for q in (left,right)),
                         *(("from","grade/"+k,"original reading") for k in grades),
                         *(("from","grade/"+k,"endpoint repeat") for k in repeat)])


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"accord/v1,{accord.SEED},{pin(parent)}",prior.HEADER] and lines[-1]=="",
            "wrong accord source")
    h,data,previous = prior.reconstruct(parent,*before)
    p,table = board_review.schedule(lines[2:-1],15,previous,accord.SEED,accord.Accord)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"accord.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["accord"] = debate(p,i,j,table)
    for k,post in p.posts.items():
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        record(h,events,p,cases[post.stories[0]],k,source(k),table[k])
    for i in p.active:
        assess(h,cases[i],events,p,i,source)
    return h,dict(data,accord=h.revision,accordSeed=p.seed),p
