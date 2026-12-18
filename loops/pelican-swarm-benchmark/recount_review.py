"""Verify the vote-to-manuscript mapping, isolated reports and worker debate."""
from collections import defaultdict
from time import perf_counter

import accord_review
import board_review
import charter_review
import duet_review as prior
import duet
import production
import recount
import exchange_review as audit
import paired_review as pairs
import quorum_review
import treaty
from itl_inference import decode, pin, require

FACTORS = dict(display=list(recount.ARMS),copy=["first","second"])
DESIGN = dict(kind="recount-report",by=["story"],arm="slot",
              arms=[a+"/"+b for a in recount.ARMS for b in FACTORS["copy"]],measure="count")
HEADER = accord_review.HEADER


def books(p,i):
    return [*p.original[i],*(p.proposals[recount.ARM,n,i] for n in range(1,p.rounds[recount.ARM,i]+1))]


def repeats(p,i):
    for arm in recount.ARMS:
        yield i,arm,recount.audits(i,arm)


class Schedule(quorum_review.Schedule,recount.Recount):
    """Replay independent lanes with the same prerequisite checks as Quorum."""


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(quorum_review.Review):
    workflow, start, scheduler, predecessor = "recount",13,recount,Source
    form = staticmethod(recount.form)

    def batch(self,turns):
        if next(iter(turns)).startswith("recountaudit"):
            for i in self.plan.active:
                ref = f"field/tallycard-{i}/choice"
                raw = production.compact(recount.card(self.parent.plan,i)).encode()
                self.values[ref] = raw
                links = []
                for k in duet.reads("before",i):
                    key = self.answers[k].id
                    links.extend([("from",f"field/{key}/choice","vote"),
                                  ("uses","prompt/"+key,"manuscript order")])
                self.h.add(ref,"vote-card","recount/card-v1",mode="derived",links=links,
                           facts=dict(sha256=pin(raw),bytes=len(raw)))
        return super().batch(turns)

    def check(self):
        require(self.contract["seed"]==recount.SEED and self.contract["workers"]<=108,
                "unexpected Recount configuration")
        self.original,self.lines,self.positions,self.index = self.lines,[],[],defaultdict(list)
        for j,line in enumerate(self.original):
            self.index[decode(line)["id"].rsplit("-",1)[0]].append(j)
        p = self.plan = Schedule(self.agents,self.parent.plan,recount.SEED,self.batch)
        p.play()
        require(not self.index and len(self.events)==len(self.original),"extra Recount events")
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

    def table(self):
        return pairs.table(self,HEADER,recount.BALLOT,books,repeats)


def tables():
    return [(audit.ROOT/"duet-study/duet.csv").read_bytes(),*prior.tables()]


def debate(p,i,j):
    a = recount.ARM
    rounds = []
    for n in range(1,p.rounds[a,i]+1):
        r = {s:recount.key(a,s,n,i) for s in charter_review.stages(n)}
        last = p.books[a,i][n+1]
        rounds.append(dict(**r,n=n,base=p.books[a,i][n],last=last,kept=last!=r["edit"],
                           target=p.posts[r["ask"]].code,protect=p.posts[r["defend"]].code,
                           again=n<p.rounds[a,i]))
    ruling = f"recountruling-{i}"
    return dict(before=dict(books=p.original[i],reads=duet.reads("before",i)),
                audits={a:recount.audits(i,a) for a in recount.ARMS},shown=p.shown[i],
                opening=[recount.key(a,s,0,i) for s in recount.OPENING],start=p.books[a,i][1],
                rounds=rounds,order=p.orders[i],final=f"{recount.BALLOT}-{j}",pick=p.picks[i],
                last=p.last[i],supervisor=ruling,ruling=p.posts[ruling].code)


def map_votes(h,p,i,t):
    # Check the card against Duet's independent slot normalization.
    sources = ["duet/read/"+k for k in t["before"]["reads"]]
    votes = [h[k]["facts"].get("pick") for k in sources]
    names = ["unclear" if v is None else recount.POSITIONS[v-1] for v in votes]
    require(names==recount.card(p.parent,i)["manuscripts_in_vote_order"],"wrong mapping")
    t["count"] = None if None in votes else votes.count(1)
    # The retrospective identity check in duet/read includes later edits.
    # Only the choices and presentation orders reached the card.
    links = []
    for k in t["before"]["reads"]:
        links.extend([("from","post/"+k,"vote"),("uses","prompt/"+k,"manuscript order")])
    h.add(f"post/tallycard-{i}","vote-card","recount/card-v1",mode="derived",
          facts=dict(names=names),links=links)


def assess(h,c,events,p,i,source,table):
    t = c["recount"]
    keys = books(p,i)
    shape = table[t["final"]][1][4]
    audit.check_versions(keys,shape,events)
    ids = t["ids"] = dict(zip(keys,map(int,shape),strict=True))
    earlier = c["duet"]["ids"]
    x,y = t["before"]["books"]
    require((ids[x]==ids[y])==(earlier[x]==earlier[y]),"changed earlier identity")
    h.add("recount/books/"+c["id"],"recount-books",source(t["final"]),mode="derived",
          facts=dict(story=c["id"],books=keys,identities=shape),
          links=[("from","post/"+k,"submission") for k in dict.fromkeys(keys)],
          gaps=dict(text="private manuscripts"))
    for r in t["rounds"]:
        k = r["edit"]
        check = events[k]["check"]
        check["identical"] = ids[k]==ids[r["base"]]
        require(not (check["identical"] and check["changed"]),"changes on identical text")
    k = recount.audits(i,"named")[0]
    delta = len(production.compact(recount.card(p.parent,i)).encode())+1
    require(events[k]["bytes"]==events[recount.audits(i,"raw")[0]]["bytes"]+delta,
            "unexpected card size")
    for _,arm,pair in repeats(p,i):
        same = pairs.equality(table,pair,events)
        require(same["initial"],"different repeated requests")
        for copy,k in zip(FACTORS["copy"],pair,strict=True):
            e = events[k]
            facts = dict(story=c["id"],room=c["room"],display=arm,copy=copy,slot=arm+"/"+copy,
                         identical=ids[x]==ids[y],shown=t["shown"],handed=k==t["audits"][t["shown"]][0],
                         input=same["input"],agent=e["agent"])
            gaps = {}
            if e["code"]=="?":
                gaps["count"] = "unclear report"
            else:
                facts["count"] = int(e["code"])
            if t["count"] is None or gaps:
                gaps["exact"] = "incomplete comparison"
            else:
                facts.update(exact=facts["count"]==t["count"],error=facts["count"]-t["count"])
            h.add("recount/report/"+k,"recount-report",source(k),mode="derived",facts=facts,gaps=gaps,
                  links=[("from","post/"+k,"reported total"),("uses",f"post/tallycard-{i}","check only")])


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"recount/v1,{recount.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong Recount source")
    h,data,previous = prior.reconstruct(parent,*before)
    p,table = board_review.schedule(lines[2:-1],16,previous,recount.SEED,Schedule)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"recount.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["recount"] = debate(p,i,j)
        map_votes(h,p,i,cases[i]["recount"])
    times = {}
    for k,post in p.posts.items():
        require(k not in events,"duplicate post")
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        pairs.record(h,events,p,k,dict(c,rounds=c["recount"]["rounds"]),source(k),table[k],
                     "recount",recount.form,recount.BALLOT)
        metrics = events[k]["metrics"]
        times[k] = (metrics[0]["offset_ms"],metrics[-1]["offset_ms"]+metrics[-1]["duration_ms"])
        require(all(v["offset_ms"]+1>=u["offset_ms"]+u["duration_ms"]
                    for u,v in zip(metrics,metrics[1:])),"retry before attempt")
    p.check_times(times)
    for i in p.active:
        assess(h,cases[i],events,p,i,source,table)
    require(all("same" in events[k] or row[-1]=="-" for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,recount=h.revision,recountSeed=p.seed),p


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def compact(data):
    """Only the active crews, the earlier submissions, readings and the Recount posts."""
    cases,events = [],{}
    for c in data["cases"]:
        t = c.get("recount")
        if not t:
            continue
        keys = c["events"][c["events"].index(t["audits"]["raw"][0]):]
        cases.append(dict(id=c["id"],room=c["room"],events=keys,recount=t))
        for k in [*t["before"]["books"],*t["before"]["reads"],*keys]:
            events[k] = data["events"][k]
    return dict(cases=cases,events=events,recount=data["recount"],startStory=699)


def write_page(path,study):
    from replay import viewer_chunks
    with path.open("x",encoding="utf-8") as out:
        out.writelines(viewer_chunks(study,template="recount.html",marker="__RECOUNT_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(recount.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"recount",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"recount.csv").write_bytes(raw)
    with (args.out/"attempts.jsonl").open("xb") as f:
        r.h.write(f)
    print("Checked",len(r.events),"attempts",round(perf_counter()-start,2),"seconds",
          len(r.h),"observations",r.h.revision,"table",pin(raw),flush=True)

    import gc
    answers = p.answers.copy()
    del r,p
    gc.collect()
    h,data = decode_rows(raw,*tables())
    study = compact(data)
    for k,e in study["events"].items():
        a = answers[k]
        e.update(choice=a.value,reason=a.reason)
    write_page(args.out/"private.html",study)
    print("Public revision",h.revision,len(h),"observations",round(perf_counter()-start,2),"seconds")
