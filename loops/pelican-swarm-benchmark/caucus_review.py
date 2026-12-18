"""Rebuild the two peer disclosures, the repeated votes and the new hearings offline."""
import gc
from time import perf_counter

import charter_review as prior
import board_review
import desk
import packet
import caucus
import exchange_review as audit
import hearing_check
import hearing_review
import paired_review as pairs
from recall_review import triples
from petition_review import majority
import room_review
import treaty
from itl_inference import encode, pin, require

QUESTION = dict(kind="caucus-reading",by=["story"],arm="arm",arms=list(caucus.ARMS),
                where=dict(step="reopen"),measure="initial_reversed")
SWITCHES = dict(kind="caucus-vote",by=["story","role"],arm="arm",
                arms=["marks",*caucus.ARMS],measure="keep")
REPEATS = dict(kind="caucus-grade",by=["story","identity","reader"],measure="yes")
PAIRS = dict(kind="caucus-pair",by=["story","round","action"],arm="arm",arms=list(caucus.ARMS),
             measure="input")
BALLOT = caucus.BALLOT
HEADER = prior.HEADER


def stages(n):
    return prior.stages(n) if n else (*caucus.INITIAL,"challenge","answer",*caucus.VOTERS)


def memo(i):
    return caucus.key("marks","memo",0,i)


def workers(p,i):
    for n in range(max(p.rounds[a,i] for a in caucus.ARMS)+1):
        for s in stages(n):
            if n==1 and p.missing and s in (*caucus.VOTERS,"critic","defender"):
                continue
            yield n,s,[caucus.key(a,s,n,i) for a in caucus.ARMS if n<=p.rounds[a,i]]


def books(p,i):
    return [p.base[i],p.candidate[i],*(p.proposals[a,n,i] for a in caucus.ARMS
                                      for n in range(1,p.rounds[a,i]+1))]


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        self.starts = {k:self.initial[k] for i in p.active for k in
                       (caucus.key("marks","left",0,i),caucus.key("marks","right",0,i),
                        *p.repeat[p.base[i]],*p.repeat[p.candidate[i]])}
        return p


def snapshot(directory):
    """Identify the interrupted recording separately from a completion receipt."""
    require(not (directory/"lock.json").exists(),"expected an interruption")
    files = {}
    for name in ("contract.json","events.jsonl","resources.json","samples.jsonl"):
        path = directory/name
        require(path.is_file() and not path.is_symlink(),"missing interruption evidence")
        files[name] = packet.pin(path)
    return dict(schema="caucus-interruption/v1",files=files)


class Capture(caucus.Caucus):
    """Only the first batch of arguments and blind reports can stop here."""
    def play(self):
        self.missing = set()
        try:
            super().play()
        except desk.IncompleteBatch as batch:
            wave = {k for a in caucus.ARMS for i in self.active for k in
                    (caucus.key(a,"casekeep",1,i),caucus.key(a,"casetake",1,i),
                     *caucus.charter.readings(a,1,i),*caucus.charter.readings(a+"again",1,i))}
            require(self.pending.keys()==wave,"interruption outside first review")
            self.missing = wave-batch.answers.keys()
            self.answers.update(batch.answers)
            for k in wave:
                post = self.posts[k]
                if post.options:
                    v = self.answers[k].value.strip().upper() if k in self.answers else ""
                    post.code = v if v in post.options else "?"
            self.rounds = {(a,i):1 for i in self.active for a in caucus.ARMS}
            self.finalists = []


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "caucus",13,caucus,Source
    form = staticmethod(caucus.form)

    def receipt(self,directory,expected):
        self.interrupted = not (directory/"lock.json").exists()
        if not self.interrupted:
            return super().receipt(directory,expected)
        record = snapshot(directory)
        require(pin(encode(record))==expected,"wrong interruption pin")
        return record["files"]

    def check(self):
        require(self.contract["seed"]==caucus.SEED,"unexpected caucus seed")
        p = self.plan = Capture(self.agents,self.parent.plan,caucus.SEED,self.batch)
        p.play()
        require(len(self.events)==len(self.lines) and bool(p.missing)==self.interrupted,
                "inconsistent end of caucus recording")
        for i in p.active:
            for role,stage in zip(caucus.VOTERS[:2],caucus.INITIAL[:2],strict=True):
                old = self.parent.starts[caucus.key("marks",role,0,i)]
                closed,opened = (self.initial[caucus.key(a,stage,0,i)] for a in caucus.ARMS)
                require(old==closed!=opened,"wrong peer disclosure")
            # Charter already checked original trios against their repeats.
            requests,texts = [],[]
            for j,book in enumerate(books(p,i)):
                for k in (p.repeat[book] if j<2 else p.grades[book]+p.repeat[book]):
                    if k not in self.initial and j>=2:
                        require(k in p.missing,"missing grade")
                        continue
                    requests.append(self.parent.starts[k] if j<2 else self.initial[k])
                    texts.append(p.answers[book].value)
            require(room_review.identities(requests)==room_review.identities(texts),
                    "different grading inputs for identical text or vice versa")
        return p

    def table(self):
        # On an interruption the second completed rewrite holds the four
        # text identities. No later ballot exists.
        anchor = "aopenedit1" if self.interrupted else BALLOT
        return pairs.table(self,HEADER,anchor,books,workers,overlap(self.plan),partial=self.interrupted)


def tables():
    return [(audit.ROOT/"charter-study/charter.csv").read_bytes(),*prior.tables()]


def round_info(p,a,n,i):
    if n and p.missing:
        keys = {s:caucus.key(a,s,n,i) for s in ("ask","defend","terms","edit","casekeep","casetake")}
        return dict(**keys,n=n,base=p.books[a,i][1],target=p.posts[keys["ask"]].code,
                    protect=p.posts[keys["defend"]].code)
    if n:
        return prior.round_info(p,a,n,i)
    keys = {s:caucus.key(a,s,0,i) for s in stages(0)}
    keep = sum(p.posts[keys[s]].code=="KEEP" for s in caucus.INITIAL)>=2
    last = p.books[a,i][1]
    return dict(**keys,n=0,base=p.base[i],edit=p.candidate[i],memo=memo(i),initial_keep=keep,
                kept=last==p.base[i],last=last,again=True)


def debate(p,i,j,table):
    final = f"{BALLOT}-{j}"
    ruling = f"caucusruling-{i}"
    original = [caucus.key("marks",s,0,i) for s in caucus.VOTERS]
    left,right,chair,advice = [p.parent.posts[k].code for k in (*original,memo(i))]
    split = {left,right}=={"KEEP","TAKE"}
    retried = any(table[caucus.key(a,s,0,i)][1][0]!="1" for a in caucus.ARMS for s in caucus.VOTERS)
    anchor = caucus.key("open","edit",1,i) if p.missing else final
    return dict(anchor=anchor,missing=sorted(k for k in p.missing if p.posts[k].stories==[i]),
                base=p.base[i],proposal=p.candidate[i],objection=p.objection[i],retried=retried,
                old=p.parent.books["marks",i][1],original=original,split=split,
                turncoat=split and {chair,advice}=={"KEEP","TAKE"},
                grades={k:p.grades[k] for k in books(p,i)},repeat={k:p.repeat[k] for k in books(p,i)},
                identities=table[anchor][1][4],order=[] if p.missing else p.orders[i],
                final=None if p.missing else final,pick=p.picks.get(i),
                last=None if p.missing else p.last[i],ruling=None if p.missing else p.posts[ruling].code,
                supervisor=None if p.missing else ruling,
                **{a:[round_info(p,a,n,i) for n in range(p.rounds[a,i]+1)] for a in caucus.ARMS})


def overlap(p):
    """Exclude phrases already in the memo as well as the pre-memo ledger."""
    cells = {}
    for i in p.active:
        old = prior.match_ids(p.parent,i)
        m = p.answers[memo(i)]
        keep = sorted(old.keys()-triples(m.value,m.reason))
        vocab = {term:(j,old[term][1]) for j,term in enumerate(keep,1)}
        for _,action,keys in workers(p,i):
            for k in keys:
                if k in p.missing:
                    continue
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
    h.add("phrase/"+k,"caucus-phrase",source,mode="derived",
          facts=dict(**facts,size=count,ids=ids,masks=[v for _,v in hits],matched=bool(ids)),
          links=[("from","post/"+k,"manuscript only" if "check" in e else "choice and reason"),
                 ("uses","prompt/"+memo,"common contributions and six verdicts"),
                 ("uses","post/"+memo,"exclude memo phrases"),
                 *(("uses","post/"+r,"offline reason comparison") for r in reports)],
          gaps=dict(text="distinct three-word sequences compared privately"))


def compare_workers(h,c,events,p,i,source,table,ids):
    t = c["caucus"]
    for j,role in enumerate(("critic","defender")):
        stage = caucus.INITIAL[j]
        for a in ("marks",*caucus.ARMS):
            k = t["original"][j] if a=="marks" else t[a][0][stage]
            e = events[k]
            prev = events[t["original"][j]]
            require(e["task"]==prev["task"] and e["agent"]==prev["agent"] and
                    (a=="open" or (e["parents"],e["fields"],e["bytes"])==
                     (prev["parents"],prev["fields"],prev["bytes"])),"different control request")
            facts = dict(story=c["id"],role=role,arm=a,attempts=e["attempts"],bytes=e["bytes"],
                         split=t["split"],turncoat=t["turncoat"],direct_reports=a=="open")
            gaps = {}
            if e["code"]=="?":
                gaps["keep"] = "unclear vote"
            else:
                facts["keep"] = e["code"]=="KEEP"
            h.add("vote/"+k,"caucus-vote",h["post/"+k]["source"],facts=facts,gaps=gaps,mode="derived",
                  links=[("from","post/"+k,"initial peer vote"),("uses","prompt/"+k,"prepared input"),
                         *(("uses","post/"+v,"original dispute") for v in (*t["original"],memo(i)))])
    for n,action,keys in workers(p,i):
        observed = [k for k in keys if k not in p.missing]
        same = pairs.equality(table,observed,events,-2) if observed else None
        if action in caucus.INITIAL[:2]:
            require(not same["initial"] and events[keys[0]]["bytes"]<events[keys[1]]["bytes"],
                    "missing change in peer disclosure")
        if action=="edit" and same:
            require(same["choice"]==(ids[keys[0]]==ids[keys[1]]),"different edit identity")
        for k in observed:
            arm = "closed" if k.startswith("aclosed") else "open"
            facts = dict(story=c["id"],round=n,action=action,arm=arm,attempts=events[k]["attempts"],
                         prior_keep=t["base"]==t["old"],code=events[k]["code"])
            record_overlap(h,k,events,t,source(k),table[k][1][-1],facts)
            gaps = {}
            if same:
                facts.update({f:1 if arm=="closed" or same[f] else 2 for f in pairs.FIELDS})
            else:
                reason = "other reply missing" if len(observed)!=len(keys) else "other branch stopped"
                gaps.update({f:reason for f in pairs.FIELDS})
            h.add("paired/"+k,"caucus-pair",source(k),facts=facts,gaps=gaps,mode="derived",
                  links=[("from","post/"+k,"worker contribution"),
                         ("uses",f"caucus/{k}/{events[k]['attempts']}","selected attempt"),
                         *(("uses","post/"+v,"checked counterpart") for v in keys if v!=k),
                         ("uses","prompt/"+c["charter"]["marks"][1]["ask"],"original advancement")])


def assess(h,c,events,source,ids):
    t = c["caucus"]
    shared = dict(story=c["id"],room=c["room"])
    sizes = {}
    for book,identity in ids.items():
        for again,group in enumerate((t["grades"][book],t["repeat"][book])):
            for slot,k in enumerate(group,1):
                e = events[k]
                if e["attempts"]:
                    require(sizes.setdefault(identity,e["bytes"])==e["bytes"],"different lengths on equal grading inputs")
                facts = dict(**shared,identity=identity,book=book,slot=slot,reader=e["agent"],
                             model=e["model"],attempts=e["attempts"],repeat=bool(again))
                gaps = {}
                if e["code"]=="?":
                    gaps["yes"] = e.get("error","unclear verdict")
                else:
                    facts["yes"] = e["code"]=="YES"
                h.add("caucus/grade/"+k,"caucus-grade",source(t["anchor"]),
                      mode="gap" if e.get("missing") else "derived",facts=facts,gaps=gaps,
                      links=[("from","post/"+k,"outside reading"),("uses","post/"+book,"anonymous manuscript"),
                             ("uses","post/"+t["anchor"],"text identity from private comparison")])
    interrupted = t["final"] is None
    steps = [("reopen",0),("first",1)]
    if not interrupted:
        steps.append(("terminal",-1))
    for step,index in steps:
        paired = [t[a][index] for a in caucus.ARMS]
        left,right = [t[a][0] for a in caucus.ARMS] if interrupted else paired
        field = "edit" if interrupted and index else "last"
        for a,r in zip(caucus.ARMS,paired):
            book = r[field]
            grades,repeat = t["grades"][book],t["repeat"][book]
            codes = [events[k]["code"] for k in grades]
            facts = dict(**shared,step=step,arm=a,round=r["n"],identity=ids[book],submission=book,proposal_only=field=="edit",
                         prior_keep=t["base"]==t["old"],closed_keep=left["kept"],kept=right["kept"],
                         passed=events[book]["check"]["passed"],unchanged=ids[book]==1,
                         reversed=t[a][0]["last"]!=t["old"],same_text=ids[paired[0][field]]==ids[paired[1][field]])
            initial = t[a][0]
            facts.update(initial_reversed=initial["initial_keep"]!=facts["prior_keep"],
                         split=t["split"],turncoat=t["turncoat"],retried=t["retried"])
            gaps = {}
            if interrupted:
                gaps["pick"] = "ballot not reached"
            else:
                facts["pick"] = t["pick"]
            for j,attribute in enumerate(("critic_changed","defender_changed")):
                old,new = events[t["original"][j]]["code"],events[initial[caucus.INITIAL[j]]]["code"]
                if "?" in (old,new):
                    gaps[attribute] = "unclear peer vote"
                else:
                    facts[attribute] = old!=new
            measures = dict(first=codes[0],majority=majority(codes),
                            agreed=codes[0] if len(set(codes))==1 else "?",
                            repeat=majority([events[k]["code"] for k in repeat]))
            for name,code in measures.items():
                if code=="?":
                    gaps[name] = ("no second panel at round two" if name=="repeat" and not repeat
                                  else "unclear or divided readings")
                else:
                    facts[name] = code=="YES"
            anchor = r["chair"] if "chair" in r else book
            facts.update(readings=sum(not events[k].get("missing",False) for k in grades),
                         rereadings=sum(not events[k].get("missing",False) for k in repeat))
            h.add(f"caucus/{step}/{a}/{c['id']}","caucus-reading",source(anchor),mode="derived",
                  facts=facts,gaps=gaps,
                  links=[("from","post/"+book,"new proposal" if field=="edit" else "advanced manuscript"),
                         ("uses","post/"+t["anchor"],"submission identities" if interrupted else "preference and identities"),
                         ("uses","prompt/"+c["charter"]["marks"][1]["ask"],"original advancement"),
                         *(("uses","post/"+k,"original vote or advice") for k in (*t["original"],initial["memo"])),
                         *(("uses","post/"+initial[s],"preliminary vote") for s in caucus.INITIAL),
                         *(("uses","post/"+t[b][0][s],"binding vote and attempts")
                           for b in caucus.ARMS for s in caucus.VOTERS),
                         *(("uses","prompt/"+(q["critic"] if index and not interrupted else t[b][1]["ask"]),
                            "recorded advancement") for b,q in zip(caucus.ARMS,paired)),
                         *(("from","caucus/grade/"+k,"original reading") for k in grades),
                         *(("from","caucus/grade/"+k,"second reading") for k in repeat)])


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    partial = lines[0].startswith("caucus-interruption/")
    version = "caucus-interruption" if partial else "caucus"
    require(lines[:2]==[f"{version}/v1,{caucus.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong caucus source")
    h,data,previous = prior.reconstruct(parent,*before)
    missing = set()
    for line in lines[2:-1]:
        cells = line.split(",")
        require(len(cells)==17,"wrong caucus row width")
        if cells[13].split("+")[-1]!="ok":
            require(cells[-2:]==["-","-"],"unexpected missing reply comparison")
            missing.add(cells[0])
    require(partial==bool(missing),"interruption differs from declared slots")
    p,table = board_review.schedule(lines[2:-1],17,previous,caucus.SEED,Capture,missing=missing)
    require(missing==p.missing,"wrong interruption boundary")
    anchor = "aopenedit1" if partial else BALLOT
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"caucus.csv:{table[k][0]}#{digest}"

    columns = {k:(line,fields[:-1]) for k,(line,fields) in table.items()}
    for j,i in enumerate(p.active):
        cases[i]["caucus"] = debate(p,i,j,table)
    for k,post in p.posts.items():
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        rounds = c["caucus"]["closed" if k.startswith("aclosed") else "open"]
        pairs.record(h,events,p,k,dict(c,rounds=rounds[1:]),source(k),columns[k],"caucus",caucus.form,anchor,missing=k in missing)
    for i in p.active:
        c = cases[i]
        t = c["caucus"]
        keys = books(p,i)
        audit.check_versions(keys,t["identities"],events)
        ids = dict(zip(keys,map(int,t["identities"]),strict=True))
        require(c["charter"]["identities"][:2]==t["identities"][:2],
                "prior proposal identity differs")
        for k in keys[2:]:
            check = events[k]["check"]
            check["identical"] = ids[k]==ids[p.previous[k]]
            require(not (check["identical"] and check["changed"]),"changes on identical text")
        compare_workers(h,c,events,p,i,source,table,ids)
        assess(h,c,events,source,ids)
    require(all(("phrases" in events[k]) or row[-2:]==["-","-"] for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,caucus=h.revision,caucusSeed=p.seed,caucusInterrupted=partial,
                  caucusMissing=sorted(missing,key=lambda k:(not events[k]["attempts"],k))),p


def write_page(path,data):
    with path.open("x",encoding="utf-8") as out:
        out.writelines(hearing_review.replay.viewer_chunks(data,template="caucus.html",marker="__CAUCUS_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(caucus.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"caucus",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"caucus.csv").write_bytes(raw)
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
