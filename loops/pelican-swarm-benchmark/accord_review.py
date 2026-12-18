"""Trace a proposal, its disposition, the resulting text and both outside readings."""

import gc
from time import perf_counter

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


PAIRS = dict(kind="accord-pair",by=["story","round","action"],arm="arm",arms=list(accord.ARMS),
             measure="input")
HEADER = prior.HEADER+",paired"
FIELDS = ("initial","input","choice","reason")


def workers(p,i):
    for n in range(1,max(p.rounds[a,i] for a in accord.ARMS)+1):
        stages = ("critic","defender")
        if n>1:
            stages = ("ask","defend","terms","edit","casekeep","casetake","left","right","chair",*stages)
        for stage in stages:
            yield n,stage,[accord.key(a,stage,n,i) for a in accord.ARMS if n<=p.rounds[a,i]]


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

    def comparisons(self):
        """Release four equality bits on aligned turns, with no reusable fingerprints."""
        p = self.plan
        result = {}
        for i in p.active:
            for _,_,keys in workers(p,i):
                if len(keys)<2:
                    continue
                x,y = keys
                l,r = p.answers[x],p.answers[y]
                equal = (self.initial[x]==self.initial[y],
                         self.events[l.id]["input_sha256"]==self.events[r.id]["input_sha256"],
                         l.value==r.value,l.reason==r.reason)
                result[x] = result[y] = "".join(str(int(v)) for v in equal)
        return result

    def table(self):
        p = self.plan
        start = min(event["started"] for event in self.events.values())
        rows = [f"accord/v1,{p.seed},{self.parent.digest}",HEADER]
        pairs = self.comparisons()
        for k,post in p.posts.items():
            i = post.stories[0]
            statuses,size,leading = appeal_review.attempts(self,k)
            shape = "-"
            if post.turn.stage=="accordvote":
                shape = room_review.identities(p.answers[b].value for b,_,_ in versions(p,i))
            timing = "+".join(audit.measure(self.events[f"{post.turn.agent.name}-{k}-{n}"],start)
                              for n in range(1,len(statuses)+1))
            cells = [k,len(statuses),post.code,leading,size,shape,*hearing_review.metrics(p,k,i),
                     "+".join(statuses),timing,pairs.get(k,"-")]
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
    *fields,status,stats,paired = columns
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


def compare_workers(h,c,events,p,i,source,table):
    t = c["accord"]
    for n,action,keys in workers(p,i):
        mask = table[keys[0]][1][-1]
        if len(keys)==2:
            x,y = (events[k] for k in keys)
            require(mask==table[keys[1]][1][-1] and len(mask)==len(FIELDS) and set(mask)<={"0","1"},
                    "different worker comparison")
            same = dict(zip(FIELDS,(b=="1" for b in mask),strict=True))
            require(x["task"]==y["task"] and x["agent"]==y["agent"] and
                    (not same["initial"] or x["bytes"]==y["bytes"]) and
                    (same["input"]==(same["initial"] and x["attempts"]==y["attempts"])) and
                    (not same["choice"] or x["code"]==y["code"]),"inconsistent identical input or choice")
            require(n!=1 or t["vote"][0]["kept"] or same["initial"],"different control inputs")
            if action=="edit":
                require(same["choice"]==(ids_for(t,x["id"])==ids_for(t,y["id"])),"different edit identity")
            x["same"] = y["same"] = same
        else:
            require(mask=="-","comparison without counterpart")
        for k in keys:
            arm = "adopt" if k.startswith("aadopt") else "vote"
            facts = dict(story=c["id"],round=n,action=action,arm=arm,attempts=events[k]["attempts"],
                         first_keep=t["vote"][0]["kept"],code=events[k]["code"])
            gaps = {}
            if len(keys)==2:
                facts.update({f:1 if arm=="adopt" or same[f] else 2 for f in FIELDS})
            else:
                gaps.update({f:"other branch stopped" for f in FIELDS})
            h.add("paired/"+k,"accord-pair",source(k),facts=facts,gaps=gaps,mode="derived",
                  links=[("from","post/"+k,"worker contribution"),
                         ("uses",f"accord/{k}/{events[k]['attempts']}","selected attempt"),
                         *(("uses","post/"+v,"checked counterpart") for v in keys if v!=k),
                         ("uses","prompt/"+t["vote"][0]["critic"],"first advancement")])


def ids_for(t,book):
    books = [t["base"],*(r["edit"] for r in t["adopt"]),*(r["edit"] for r in t["vote"][1:])]
    return t["identities"][books.index(book)]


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
    require(lines[:2]==[f"accord/v1,{accord.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong accord source")
    h,data,previous = prior.reconstruct(parent,*before)
    p,table = board_review.schedule(lines[2:-1],16,previous,accord.SEED,accord.Accord)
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
        compare_workers(h,cases[i],events,p,i,source,table)
        assess(h,cases[i],events,p,i,source)
    require(all(row[-1]=="-" or "same" in events[k] for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,accord=h.revision,accordSeed=p.seed),p


def write_page(path,data):
    with path.open("x",encoding="utf-8") as out:
        out.writelines(hearing_review.replay.viewer_chunks(data,template="accord.html",marker="__ACCORD_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(accord.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"accord",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"accord.csv").write_bytes(raw)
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
