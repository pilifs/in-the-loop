"""Check repeated judgments, editorial access and a bounded worker history."""
from collections import defaultdict
from time import perf_counter

import accord_review
import board_review
import charter_review
import crossing_review as prior
import duet
import exchange_review as audit
import paired_review as pairs
import quorum_review
import room_review
import treaty
from itl_inference import decode, pin, require

WHEN = ("before","after")
DESIGN = dict(kind="duet-reading",by=["story","when"],arm="slot",
              arms=["/".join(cell) for cell in duet.CELLS],measure="pick")
HEADER = accord_review.HEADER


def books(p,i):
    return [*p.original[i],*(p.proposals[duet.ARM,n,i] for n in range(1,p.rounds[duet.ARM,i]+1))]


def repeats(p,i):
    for when in WHEN:
        keys = duet.reads(when,i)
        for j in range(0,len(keys),2):
            yield when,j,keys[j:j+2]


class Schedule(quorum_review.Schedule,duet.Duet):
    """Replay independent lanes with the same prerequisite checks as Quorum."""


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(quorum_review.Review):
    workflow, start, scheduler, predecessor = "duet",13,duet,Source
    form = staticmethod(duet.form)

    def check(self):
        require(self.contract["seed"]==duet.SEED and self.contract["workers"]<=108,
                "unexpected Duet configuration")
        self.original,self.lines,self.positions,self.index = self.lines,[],[],defaultdict(list)
        for j,line in enumerate(self.original):
            self.index[decode(line)["id"].rsplit("-",1)[0]].append(j)
        p = self.plan = Schedule(self.agents,self.parent.plan,duet.SEED,self.batch)
        p.play()
        require(not self.index and len(self.events)==len(self.original),"extra Duet events")
        self.original.clear()
        for i in p.active:
            expected,actual = [],[]
            for when in WHEN:
                for k in duet.reads(when,i):
                    post = p.posts[k]
                    expected.append((post.turn.task,*(p.answers[b].value for b in post.parents)))
                    actual.append(self.initial[k])
            require(room_review.identities(expected)==room_review.identities(actual),
                    "reader requests differ from ordered manuscripts")
        times = {}
        for k in p.posts:
            last = self.events[p.answers[k].id]
            first = self.events[last["id"].rsplit("-",1)[0]+"-1"]
            times[k] = (first["started"]*1000,(last["started"]+last["seconds"])*1000)
        p.check_times(times)
        return p

    def table(self):
        return pairs.table(self,HEADER,duet.BALLOT,books,repeats)


def tables():
    return [(audit.ROOT/"crossing-study/crossing.csv").read_bytes(),*prior.tables()]


def debate(p,i,j):
    a = duet.ARM
    rounds = []
    for n in range(1,p.rounds[a,i]+1):
        r = {s:duet.key(a,s,n,i) for s in ("lookup",*charter_review.stages(n))}
        last = p.books[a,i][n+1]
        rounds.append(dict(**r,n=n,base=p.books[a,i][n],last=last,kept=last!=r["edit"],
                           target=p.posts[r["ask"]].code,protect=p.posts[r["defend"]].code,
                           again=n<p.rounds[a,i]))
    ruling = f"duetruling-{i}"
    return dict(**{w:dict(books=p.pair(w,i),reads=duet.reads(w,i)) for w in WHEN},
                opening=[duet.key(a,s,0,i) for s in duet.OPENING],start=p.books[a,i][1],
                rounds=rounds,order=p.orders[i],final=f"{duet.BALLOT}-{j}",pick=p.picks[i],
                last=p.last[i],supervisor=ruling,ruling=p.posts[ruling].code)


def normalized(code,order):
    if code=="?":
        return None
    return int(code) if order=="direct" else 3-int(code)


def assess(h,c,events,p,i,source,table):
    t = c["duet"]
    keys = books(p,i)
    shape = table[t["final"]][1][4]
    audit.check_versions(keys,shape,events)
    ids = t["ids"] = dict(zip(keys,map(int,shape),strict=True))
    old = c["crossing"]
    earlier = dict(zip(prior.books(p.parent,i),old["identities"],strict=True))
    x,y = t["before"]["books"]
    require((ids[x]==ids[y])==(earlier[x]==earlier[y]),"changed earlier identity")
    stamp = h.add("duet/books/"+c["id"],"duet-books",source(t["final"]),mode="derived",
                  facts=dict(story=c["id"],books=keys,identities=shape),
                  links=[("from","post/"+k,"submission") for k in dict.fromkeys(keys)],
                  gaps=dict(text="private manuscripts"))
    for r in t["rounds"]:
        k = r["edit"]
        check = events[k]["check"]
        check["identical"] = ids[k]==ids[r["base"]]
        require(not (check["identical"] and check["changed"]),"changes on identical text")
        seen = [v for v in events[k]["parents"] if v in t["before"]["reads"]]
        require(seen==(t["before"]["reads"] if events[r["lookup"]]["code"]=="OPEN" else []),
                "wrong author access")
    for _,_,pair in repeats(p,i):
        require(pairs.equality(table,pair,events)["initial"],"different repeated requests")
    sizes = {}
    for when in WHEN:
        x,y = t[when]["books"]
        for k,cell in zip(t[when]["reads"],duet.CELLS,strict=True):
            e = events[k]
            fields = dict(zip(duet.FACTORS,cell,strict=True))
            require(e["fields"]==["choice","choice"] and
                    sizes.setdefault((when,fields["question"]),e["bytes"])==e["bytes"],
                    "unexpected reader fields")
            pick = normalized(e["code"],fields["order"])
            facts = dict(story=c["id"],room=c["room"],when=when,slot="/".join(cell),**fields,
                         identical=ids[x]==ids[y],reader=e["agent"],initial=e["same"]["initial"],
                         input=e["same"]["input"])
            gaps = {}
            if pick is None:
                gaps["pick"] = "unclear vote"
            else:
                facts.update(pick=pick,book=(x,y)[pick-1])
            h.add("duet/read/"+k,"duet-reading",source(k),mode="derived",facts=facts,gaps=gaps,
                  links=[("from","post/"+k,"reader choice"),("uses","prompt/"+k,"presentation order"),
                         ("uses",stamp,"retrospective identity check")])


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"duet/v1,{duet.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong Duet source")
    h,data,previous = prior.reconstruct(parent,*before)
    p,table = board_review.schedule(lines[2:-1],16,previous,duet.SEED,Schedule)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"duet.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["duet"] = debate(p,i,j)
    times = {}
    for k,post in p.posts.items():
        require(k not in events,"duplicate post")
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        pairs.record(h,events,p,k,dict(c,rounds=c["duet"]["rounds"]),source(k),table[k],
                     "duet",duet.form,duet.BALLOT)
        metrics = events[k]["metrics"]
        times[k] = (metrics[0]["offset_ms"],metrics[-1]["offset_ms"]+metrics[-1]["duration_ms"])
        require(all(v["offset_ms"]+1>=u["offset_ms"]+u["duration_ms"]
                    for u,v in zip(metrics,metrics[1:])),"retry before attempt")
    p.check_times(times)
    for i in p.active:
        assess(h,cases[i],events,p,i,source,table)
    require(all("same" in events[k] or row[-1]=="-" for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,duet=h.revision,duetSeed=p.seed),p


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def compact(data):
    """Only the active crews, their two earlier submissions and the Duet posts."""
    cases,events = [],{}
    for c in data["cases"]:
        t = c.get("duet")
        if not t:
            continue
        keys = c["events"][c["events"].index(t["before"]["reads"][0]):]
        cases.append(dict(id=c["id"],room=c["room"],events=keys,duet=t))
        for k in [*t["before"]["books"],*keys]:
            events[k] = data["events"][k]
    return dict(cases=cases,events=events,duet=data["duet"],startStory=530)


def write_page(path,study):
    from replay import viewer_chunks
    with path.open("x",encoding="utf-8") as out:
        out.writelines(viewer_chunks(study,template="duet.html",marker="__DUET_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(duet.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"duet",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"duet.csv").write_bytes(raw)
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
