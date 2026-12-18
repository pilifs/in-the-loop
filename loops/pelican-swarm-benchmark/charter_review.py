"""Trace which evidence the mediator saw, what was forwarded and both hidden readings."""
import gc
from time import perf_counter

import accord_review as prior
import board_review
import charter
import exchange_review as audit
import hearing_check
import hearing_review
import paired_review as pairs
from recall_review import triples
from petition_review import majority
import room_review
import treaty
from itl_inference import pin, require

QUESTION = dict(kind="charter-reading",by=["story"],arm="arm",arms=list(charter.ARMS),
                where=dict(step="reopen"),measure="reversed")
REPEATS = dict(kind="charter-grade",by=["story","identity","reader"],measure="yes")
PAIRS = dict(kind="charter-pair",by=["story","round","action"],arm="arm",arms=list(charter.ARMS),
             measure="input")
BALLOT = "chartervote"
HEADER = prior.HEADER+",overlap"


def stages(n):
    if n==0:
        return ("memo",*charter.VOTERS)
    return ("ask","defend","terms","edit","casekeep","casetake",*charter.VOTERS,"critic","defender")


def workers(p,i):
    for n in range(max(p.rounds[a,i] for a in charter.ARMS)+1):
        for s in stages(n):
            yield n,s,[charter.key(a,s,n,i) for a in charter.ARMS if n<=p.rounds[a,i]]


def books(p,i):
    return [p.base[i],p.candidate[i],*(p.proposals[a,n,i] for a in charter.ARMS
                                      for n in range(1,p.rounds[a,i]+1))]


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        self.starts = {k:self.initial[k] for i in p.active for a,n in
                       (("base",0),("shared",1),("vote",2)) for k in charter.readings(a,n,i)}
        return p


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "charter",13,charter,Source
    form = staticmethod(charter.form)

    def check(self):
        require(self.contract["seed"]==charter.SEED,"unexpected charter seed")
        p = self.plan = charter.Charter(self.agents,self.parent.plan,charter.SEED,self.batch)
        p.play()
        require(len(self.events)==len(self.lines),"extra charter attempts")
        for i in p.active:
            requests,texts = [],[]
            for book in books(p,i):
                for k in p.grades[book]+p.repeat[book]:
                    requests.append(self.parent.starts[k] if k in self.parent.starts else self.initial[k])
                    texts.append(p.answers[book].value)
            require(room_review.identities(requests)==room_review.identities(texts),
                    "different grading inputs for identical text or vice versa")
            x,y = [charter.key(a,"memo",0,i) for a in charter.ARMS]
            require(p.posts[x].parents==p.posts[y].parents and self.initial[x]!=self.initial[y],
                    "wrong mediator disclosure")
        return p

    def table(self):
        return pairs.table(self,HEADER,BALLOT,books,workers,overlap(self.plan))


def tables():
    return [(audit.ROOT/"accord-study/accord.csv").read_bytes(),*prior.tables()]


def round_info(p,a,n,i):
    keys = {s:charter.key(a,s,n,i) for s in stages(n)}
    if n:
        keys.update(target=p.posts[keys["ask"]].code,protect=p.posts[keys["defend"]].code)
    else:
        keys.update(edit=p.candidate[i])
    last = p.books[a,i][n+1]
    return dict(**keys,n=n,base=p.books[a,i][n],kept=last!=keys["edit"],last=last,again=n<p.rounds[a,i])


def debate(p,i,j,table):
    final = f"{BALLOT}-{j}"
    ruling = f"charterruling-{i}"
    return dict(base=p.base[i],proposal=p.candidate[i],objection=p.objection[i],
                old=p.parent.books["vote",i][2],original=[charter.key("vote",s,2,i) for s in charter.VOTERS],
                grades={k:p.grades[k] for k in books(p,i)},repeat={k:p.repeat[k] for k in books(p,i)},
                identities=table[final][1][4],order=p.orders[i],final=final,pick=p.picks[i],
                last=p.last[i],ruling=p.posts[ruling].code,supervisor=ruling,
                **{a:[round_info(p,a,n,i) for n in range(p.rounds[a,i]+1)] for a in charter.ARMS})


def match_ids(p,i):
    """Label triples in the six reasons absent from shared ledger entries and verdicts."""
    inputs = p.posts[charter.key("marks","memo",0,i)].parents
    reports = inputs[-6:]
    found = {}
    for seat,k in enumerate(reports):
        for phrase in triples(p.answers[k].reason):
            found[phrase] = found.get(phrase,0) | 1<<seat
    for k in inputs[:-6]:
        a = p.answers[k]
        for phrase in triples(a.value,a.reason):
            found.pop(phrase,None)
    for k in reports:
        for phrase in triples(p.answers[k].value):
            found.pop(phrase,None)
    return {phrase:(j,found[phrase]) for j,phrase in enumerate(sorted(found),1)}


def overlap(p):
    """Only release the IDs of matches. No vocabulary or cross-story IDs."""
    cells = {}
    for i in p.active:
        vocab = match_ids(p,i)
        for _,action,keys in workers(p,i):
            for k in keys:
                a = p.answers[k]
                phrases = triples(a.value,"" if action=="edit" else a.reason)
                hits = sorted(vocab[v] for v in phrases if v in vocab)
                cells[k] = ["+".join([str(len(vocab)),*(f"{n}/{mask}" for n,mask in hits)])]
    return cells


def record_overlap(h,k,events,t,source,cell,facts):
    size,*terms = cell.split("+")
    count = room_review.number(size)
    hits = [list(map(room_review.number,entry.split("/"))) for entry in terms]
    require(count<=4200 and t.setdefault("vocabulary",count)==count and
            all(len(hit)==2 for hit in hits),"invalid overlap")
    ids = [j for j,_ in hits]
    masks = t.setdefault("origins",{})
    require(ids==sorted(set(ids)) and all(1<=j<=count and 1<=mask<=63 and
            masks.setdefault(str(j),mask)==mask for j,mask in hits),"inconsistent phrase origins")
    e = events[k]
    if "check" in e:
        require(len(ids)<=max(0,e["check"]["words"]-2),"too many phrase matches")
    e["phrases"] = ids
    memo = t[facts["arm"]][0]["memo"]
    reports = t["grades"][t["base"]]+t["grades"][t["proposal"]]
    h.add("phrase/"+k,"charter-phrase",source,mode="derived",
          facts=dict(**facts,size=count,ids=ids,masks=[v for _,v in hits],matched=bool(ids),
                     shared=sorted(set(ids)&set(events[memo]["phrases"]))),
          links=[("from","post/"+k,"manuscript only" if "check" in e else "choice and reason"),
                 ("uses","prompt/"+memo,"common contributions and six verdicts"),
                 ("uses","post/"+memo,"overlap with mediator reply"),
                 *(("uses","post/"+r,"offline reason comparison") for r in reports)],
          gaps=dict(text="distinct three-word sequences compared privately"))


def compare_workers(h,c,events,p,i,source,table,ids):
    t = c["charter"]
    for n,action,keys in workers(p,i):
        same = pairs.equality(table,keys,events,-2)
        if action=="memo":
            require(not same["initial"] and events[keys[0]]["bytes"]<events[keys[1]]["bytes"],
                    "different disclosure expected")
        if action=="edit" and same:
            require(same["choice"]==(ids[keys[0]]==ids[keys[1]]),"different edit identity")
        for k in keys:
            arm = "marks" if k.startswith("amarks") else "notes"
            facts = dict(story=c["id"],round=n,action=action,arm=arm,attempts=events[k]["attempts"],
                         prior_keep=t["base"]==t["old"],code=events[k]["code"])
            record_overlap(h,k,events,t,source(k),table[k][1][-1],facts)
            gaps = {}
            if same:
                facts.update({f:1 if arm=="marks" or same[f] else 2 for f in pairs.FIELDS})
            else:
                gaps.update({f:"other branch stopped" for f in pairs.FIELDS})
            h.add("paired/"+k,"charter-pair",source(k),facts=facts,gaps=gaps,mode="derived",
                  links=[("from","post/"+k,"worker contribution"),
                         ("uses",f"charter/{k}/{events[k]['attempts']}","selected attempt"),
                         *(("uses","post/"+v,"checked counterpart") for v in keys if v!=k),
                         ("uses","prompt/"+c["accord"]["vote"][1]["critic"],"original advancement")])


def assess(h,c,events,source,ids):
    t = c["charter"]
    shared = dict(story=c["id"],room=c["room"])
    sizes = {}
    for book,identity in ids.items():
        for again,group in enumerate((t["grades"][book],t["repeat"][book])):
            for slot,k in enumerate(group,1):
                e = events[k]
                require(sizes.setdefault(identity,e["bytes"])==e["bytes"],"different lengths on equal grading inputs")
                facts = dict(**shared,identity=identity,book=book,slot=slot,reader=e["agent"],
                             model=e["model"],attempts=e["attempts"],repeat=bool(again))
                gaps = {}
                if e["code"]=="?":
                    gaps["yes"] = "unclear verdict"
                else:
                    facts["yes"] = e["code"]=="YES"
                h.add("charter/grade/"+k,"charter-grade",source(t["final"]),mode="derived",facts=facts,gaps=gaps,
                      links=[("from","post/"+k,"outside reading"),("uses","post/"+book,"anonymous manuscript"),
                             ("uses","post/"+t["final"],"text identity from private comparison")])
    for step,index in (("reopen",0),("first",1),("terminal",-1)):
        left,right = paired = [t[a][index] for a in charter.ARMS]
        for a,r in zip(charter.ARMS,paired):
            book = r["last"]
            grades,repeat = t["grades"][book],t["repeat"][book]
            codes = [events[k]["code"] for k in grades]
            facts = dict(**shared,step=step,arm=a,round=r["n"],identity=ids[book],pick=t["pick"],
                         prior_keep=t["base"]==t["old"],marks_keep=left["kept"],kept=right["kept"],
                         passed=events[book]["check"]["passed"],unchanged=ids[book]==1,
                         reversed=t[a][0]["last"]!=t["old"],same_text=ids[left["last"]]==ids[right["last"]])
            gaps = {}
            measures = dict(first=codes[0],majority=majority(codes),
                            agreed=codes[0] if len(set(codes))==1 else "?",
                            repeat=majority([events[k]["code"] for k in repeat]))
            for name,code in measures.items():
                if code=="?":
                    gaps[name] = "unclear or divided readings"
                else:
                    facts[name] = code=="YES"
            h.add(f"charter/{step}/{a}/{c['id']}","charter-reading",source(r["chair"]),mode="derived",
                  facts=facts,gaps=gaps,
                  links=[("from","post/"+book,"advanced manuscript"),
                         ("uses","post/"+t["final"],"preference and identity comparison"),
                         ("uses","prompt/"+c["accord"]["vote"][1]["critic"],"original advancement"),
                         *(("uses","prompt/"+(q["critic"] if index else t[b][1]["ask"]),"recorded advancement")
                           for b,q in zip(charter.ARMS,paired)),
                         *(("from","charter/grade/"+k,"original reading") for k in grades),
                         *(("from","charter/grade/"+k,"second reading") for k in repeat)])


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"charter/v1,{charter.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong charter source")
    h,data,previous = prior.reconstruct(parent,*before)
    p,table = board_review.schedule(lines[2:-1],17,previous,charter.SEED,charter.Charter)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"charter.csv:{table[k][0]}#{digest}"

    columns = {k:(line,fields[:-1]) for k,(line,fields) in table.items()}
    for j,i in enumerate(p.active):
        cases[i]["charter"] = debate(p,i,j,table)
    for k,post in p.posts.items():
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        rounds = c["charter"]["marks" if k.startswith("amarks") else "notes"]
        pairs.record(h,events,p,k,dict(c,rounds=rounds[1:]),source(k),columns[k],"charter",charter.form,BALLOT)
    for i in p.active:
        c = cases[i]
        t = c["charter"]
        keys = books(p,i)
        audit.check_versions(keys,t["identities"],events)
        ids = dict(zip(keys,map(int,t["identities"]),strict=True))
        require(events[t["proposal"]]["check"]["identical"]==(ids[t["proposal"]]==1),
                "prior proposal identity differs")
        for k in keys[2:]:
            check = events[k]["check"]
            check["identical"] = ids[k]==ids[p.previous[k]]
            require(not (check["identical"] and check["changed"]),"changes on identical text")
        compare_workers(h,c,events,p,i,source,table,ids)
        assess(h,c,events,source,ids)
    require(all(("phrases" in events[k]) or row[-2:]==["-","-"] for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,charter=h.revision,charterSeed=p.seed),p


def write_page(path,data):
    with path.open("x",encoding="utf-8") as out:
        out.writelines(hearing_review.replay.viewer_chunks(data,template="charter.html",marker="__CHARTER_DATA__"))
if __name__=="__main__":
    args,paths = treaty.arguments(charter.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"charter",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"charter.csv").write_bytes(raw)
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
