"""Verify independently progressing debates and compare an unchanged repeat with disclosure."""
from collections import defaultdict
import gc
from time import perf_counter


import accord_review
import board_review
import caucus_review as prior
import charter_review
import exchange_review as audit
import hearing_check
import hearing_review
import paired_review as pairs
from petition_review import majority
import quorum
import quorum_scenes as scenes
import room_review
import treaty
from itl_inference import decode, pin, require

QUESTION = dict(kind="quorum-reading",by=["story"],arm="arm",arms=list(quorum.ARMS),
                where=dict(step="reopen"),measure="agrees")
SWITCHES = dict(kind="quorum-position",by=["story"],arm="view",arms=["solo","echo","reply"],measure="keep")
REPEATS = dict(kind="quorum-grade",by=["story","identity","reader"],measure="yes")
PAIRS = dict(kind="quorum-pair",by=["story","round","action"],arm="arm",arms=list(quorum.ARMS),
             measure="input")
BALLOT = quorum.BALLOT
HEADER = accord_review.HEADER+",scenes"
key = quorum.key


def workers(p,i):
    for n in range(max(p.rounds[a,i] for a in quorum.ARMS)+1):
        for s in charter_review.stages(n) if n else quorum.OPENING:
            yield n,s,[key(a,s,n,i) for a in quorum.ARMS if n<=p.rounds[a,i]]


def books(p,i):
    return [p.base[i],p.candidate[i],*(p.proposals[a,n,i] for a in quorum.ARMS
                                      for n in range(1,p.rounds[a,i]+1))]


def versions(p,i):
    # Both dossiers start with an earlier incumbent.
    return [p.history[i][1],p.history[i][6],*books(p,i)]


class Schedule(quorum.Quorum):
    """Visit lanes in seed order for a stable table. Check time in recording order."""
    def play(self):
        self.waves = []
        self.path = None
        super().play()

    def lane(self,path):
        self.path = path
        super().lane(path)
        self.path = None

    def send(self):
        self.waves.append((self.path,list(self.pending)))
        super().send()

    def check_times(self,intervals):
        shared,latest = 0,0
        lanes = {}
        for path,keys in self.waves:
            start = min(intervals[k][0] for k in keys)
            end = max(intervals[k][1] for k in keys)
            # Start offsets and durations are rounded independently to ms.
            require(start+1 >= (lanes.get(path,shared) if path else latest),
                    "turn began before its prerequisites")
            if path:
                lanes[path] = end
            else:
                shared = end
            latest = max(end,latest)


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "quorum",13,quorum,Source
    form = staticmethod(quorum.form)

    def line_number(self,n):
        return self.positions[n]+1

    def batch(self,turns):
        # Visit the original lines in their recorded order within each batch.
        indices = sorted(j for k in turns for j in self.index.pop(turns[k].agent.name+"-"+k,()))
        self.positions.extend(indices)
        self.lines.extend(self.original[j] for j in indices)
        answers = super().batch(turns)
        require(len(self.events)==len(self.lines),"extra event in batch")
        return answers

    def check(self):
        require(self.contract["seed"]==quorum.SEED and self.contract["workers"]<=144,
                "unexpected quorum configuration")
        self.original,self.lines,self.positions,self.index = self.lines,[],[],defaultdict(list)
        for j,line in enumerate(self.original):
            self.index[decode(line)["id"].rsplit("-",1)[0]].append(j)
        p = self.plan = Schedule(self.agents,self.parent.plan,quorum.SEED,self.batch)
        p.play()
        require(not self.index and len(self.events)==len(self.original),"extra quorum events")
        self.original.clear()
        for i in p.active:
            solo,reply = (self.initial[key(a,"scout",0,i)] for a in quorum.ARMS)
            require(solo==self.initial[f"quorumecho-{i}"]!=reply,"different defender repeat")
            requests,texts = [],[]
            for book in books(p,i):
                for k in p.grades[book]:
                    requests.append(self.initial[k])
                    texts.append(p.answers[book].value)
            require(room_review.identities(requests)==room_review.identities(texts),
                    "different blind inputs for identical text or vice versa")
        times = {}
        for k in p.posts:
            last = self.events[p.answers[k].id]
            first = self.events[last["id"].rsplit("-",1)[0]+"-1"]
            times[k] = (first["started"]*1000,(last["started"]+last["seconds"])*1000)
        p.check_times(times)
        return p

    def table(self):
        p = self.plan
        labels = {f"{BALLOT}-{j}":[scenes.project(p.answers[k].value for k in versions(p,i))]
                  for j,i in enumerate(p.active)}
        return pairs.table(self,HEADER,BALLOT,books,workers,labels)


def tables():
    return [(audit.ROOT/"caucus-study/caucus.csv").read_bytes(),*prior.tables()]


def debate(p,i,j,table):
    final = f"{BALLOT}-{j}"
    ruling = f"quorumruling-{i}"
    lead,echo = f"quorumlead-{i}",f"quorumecho-{i}"
    solo,reply = (key(a,"scout",0,i) for a in quorum.ARMS)
    x,y = p.posts[solo].code,p.posts[echo].code
    shape = table[final][1][4]
    require(len(shape)>=2,"missing text comparison")
    paths = {}
    for a in quorum.ARMS:
        one = dict(n=0,base=p.base[i],edit=p.candidate[i],last=p.books[a,i][1],again=True,
                   kept=p.books[a,i][1]==p.base[i],**{s:key(a,s,0,i) for s in quorum.OPENING})
        paths[a] = [one,*(charter_review.round_info(p,a,n,i) for n in range(1,p.rounds[a,i]+1))]
    return dict(base=p.base[i],proposal=p.candidate[i],objection=p.objection[i],lead=lead,echo=echo,
                same_opening=shape[0]==shape[1],solo_keep=paths["solo"][0]["kept"],kept=paths["reply"][0]["kept"],
                lead_keep=None if p.posts[lead].code=="?" else p.posts[lead].code=="KEEP",
                echo_changed=None if "?" in (x,y) else x!=y,retried=any(table[k][1][0]!="1" for k in (solo,echo,reply)),
                grades={k:p.grades[k] for k in books(p,i)},identities=shape,order=p.orders[i],
                final=final,pick=p.picks[i],last=p.last[i],ruling=p.posts[ruling].code,supervisor=ruling,**paths)


def compare_workers(h,c,events,p,i,source,table,ids):
    t = c["quorum"]
    for n,action,keys in workers(p,i):
        same = pairs.equality(table,keys,events,-2)
        if action=="scout":
            x,y = (events[k] for k in keys)
            echo = events[t["echo"]]
            require(not same["initial"] and x["bytes"]<y["bytes"] and
                    all(x[f]==echo[f] for f in ("task","agent","parents","fields","bytes")) and
                    y["parents"]==[*x["parents"],t["lead"]],"different defender disclosure")
        if action=="edit" and same:
            require(same["choice"]==(ids[keys[0]]==ids[keys[1]]),"different edit identity")
        for k in keys:
            arm = "solo" if k.startswith("asolo") else "reply"
            facts = dict(story=c["id"],round=n,action=action,arm=arm,attempts=events[k]["attempts"],
                         same_opening=t["same_opening"],code=events[k]["code"])
            gaps = {}
            if same:
                facts.update({f:1 if arm=="solo" or same[f] else 2 for f in pairs.FIELDS})
            else:
                gaps.update({f:"other branch stopped" for f in pairs.FIELDS})
            h.add("paired/"+k,"quorum-pair",source(k),facts=facts,gaps=gaps,mode="derived",
                  links=[("from","post/"+k,"worker contribution"),
                         ("uses",f"quorum/{k}/{events[k]['attempts']}","selected attempt"),
                         *(("uses","post/"+v,"checked counterpart") for v in keys if v!=k),
                         ("uses","post/"+t["final"],"opening identities")])


def assess(h,c,events,source,ids):
    t = c["quorum"]
    shared = dict(story=c["id"],room=c["room"],same_opening=t["same_opening"])
    positions = {a:t[a][0]["scout"] for a in quorum.ARMS}
    positions["echo"] = t["echo"]
    for a,k in positions.items():
        e = events[k]
        facts = dict(**shared,view=a,attempts=e["attempts"],bytes=e["bytes"],informed=a=="reply")
        gaps = {}
        if e["code"]=="?":
            gaps["keep"] = "unclear position"
        else:
            facts["keep"] = e["code"]=="KEEP"
        h.add("position/"+k,"quorum-position",source(k),facts=facts,gaps=gaps,mode="derived",
              links=[("from","post/"+k,"defender"),("uses","prompt/"+k,"initial client request"),
                     ("uses","post/"+t["final"],"opening identities")])
    sizes = {}
    for book,identity in ids.items():
        for slot,k in enumerate(t["grades"][book],1):
            e = events[k]
            require(sizes.setdefault(identity,e["bytes"])==e["bytes"],"different lengths on equal reading inputs")
            facts = dict(**shared,identity=identity,book=book,slot=slot,reader=e["agent"],
                         model=e["model"],attempts=e["attempts"])
            gaps = {}
            if e["code"]=="?":
                gaps["yes"] = "unclear verdict"
            else:
                facts["yes"] = e["code"]=="YES"
            h.add("quorum/grade/"+k,"quorum-grade",source(k),mode="derived",facts=facts,gaps=gaps,
                  links=[("from","post/"+k,"outside reading"),("uses","post/"+book,"anonymous manuscript"),
                         ("uses","post/"+t["final"],"text identity from private comparison")])
    for step,index in (("reopen",0),("first",1),("terminal",-1)):
        left,right = paired = [t[a][index] for a in quorum.ARMS]
        for a,r in zip(quorum.ARMS,paired):
            book = r["last"]
            grades = t["grades"][book]
            codes = [events[k]["code"] for k in grades]
            vote = events[positions[a]]["code"]
            facts = dict(**shared,step=step,arm=a,round=r["n"],identity=ids[book],pick=t["pick"],
                         solo_keep=t["solo_keep"],kept=t["kept"],retried=t["retried"],
                         passed=events[book]["check"]["passed"],unchanged=ids[book]==1,
                         same_text=ids[left["last"]]==ids[right["last"]])
            gaps = dict(repeat="one trio per submission")
            for field in ("lead_keep","echo_changed"):
                if t[field] is None:
                    gaps[field] = "unclear opening position"
                else:
                    facts[field] = t[field]
            if t["lead_keep"] is None:
                gaps["reversed"] = "unclear critic position"
            else:
                facts["reversed"] = book!=(t["base"] if t["lead_keep"] else t["proposal"])
            for field,k in (("agrees",t["lead"]),("changed",t["echo"])):
                other = events[k]["code"]
                if "?" in (vote,other):
                    gaps[field] = "unclear opening position"
                else:
                    facts[field] = (vote==other)==(field=="agrees")
            for name,code in dict(first=codes[0],majority=majority(codes),
                                  agreed=codes[0] if len(set(codes))==1 else "?").items():
                if code=="?":
                    gaps[name] = "unclear or divided readings"
                else:
                    facts[name] = code=="YES"
            h.add(f"quorum/{step}/{a}/{c['id']}","quorum-reading",source(r["chair"]),mode="derived",
                  facts=facts,gaps=gaps,
                  links=[("from","post/"+book,"advanced manuscript"),
                         ("uses","post/"+t["final"],"preference and identities"),
                         ("uses","post/"+t["lead"],"common critic"),
                         *(("uses","position/"+k,"opening comparison") for k in positions.values()),
                         *(("uses","post/"+t[b][0][s],"binding vote") for b in quorum.ARMS
                           for s in quorum.charter.VOTERS),
                         *(("uses","prompt/"+(q["critic"] if index else t[b][1]["ask"]),"recorded advancement")
                           for b,q in zip(quorum.ARMS,paired)),
                         *(("from","quorum/grade/"+k,"blind reading") for k in grades)])


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"quorum/v1,{quorum.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong quorum source")
    h,data,previous = prior.reconstruct(parent,*before)
    p,table = board_review.schedule(lines[2:-1],17,previous,quorum.SEED,Schedule)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"quorum.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["quorum"] = debate(p,i,j,table)
    times = {}
    for k,post in p.posts.items():
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        rounds = c["quorum"]["solo" if k.startswith("asolo") else "reply"]
        pairs.record(h,events,p,k,dict(c,rounds=rounds[1:]),source(k),(table[k][0],table[k][1][:-1]),"quorum",quorum.form,BALLOT)
        metrics = events[k]["metrics"]
        times[k] = (metrics[0]["offset_ms"],metrics[-1]["offset_ms"]+metrics[-1]["duration_ms"])
        require(all(v["offset_ms"]+1>=u["offset_ms"]+u["duration_ms"]
                    for u,v in zip(metrics,metrics[1:])),"retry before attempt")
    p.check_times(times)
    for i in p.active:
        c = cases[i]
        t = c["quorum"]
        keys = books(p,i)
        audit.check_versions(keys,t["identities"],events)
        ids = dict(zip(keys,map(int,t["identities"]),strict=True))
        require(t["same_opening"]==events[c["caucus"]["closed"][1]["edit"]]["same"]["choice"],
                "prior proposal identity differs")
        for k in keys[2:]:
            check = events[k]["check"]
            check["identical"] = ids[k]==ids[p.previous[k]]
            require(not (check["identical"] and check["changed"]),"changes on identical text")
        compare_workers(h,c,events,p,i,source,table,ids)
        assess(h,c,events,source,ids)
        scenes.assess(h,c,events,versions(p,i),table[t["final"]][1][-1],ids,p.previous,source(t["final"]))
    require(all(k.startswith(BALLOT+"-") or row[-1]=="-" for k,(_,row) in table.items()),
            "unexpected scene comparison")
    require(all("same" in events[k] or row[-2]=="-" for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,quorum=h.revision,quorumSeed=p.seed),p


def write_page(path,data):
    with path.open("x",encoding="utf-8") as out:
        out.writelines(hearing_review.replay.viewer_chunks(data,template="quorum.html",marker="__QUORUM_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(quorum.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"quorum",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"quorum.csv").write_bytes(raw)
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
