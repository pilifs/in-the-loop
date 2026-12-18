"""Verify a private handoff or reconstruct its public comparisons offline."""
from collections import defaultdict
import gc
from time import perf_counter


import board_review
import quorum_review as prior
import charter_review
import exchange_review as audit
import hearing_review
import paired_review as pairs
from petition_review import majority
import crossing
import quorum_scenes as scenes
import room_review
import treaty
from itl_inference import decode, pin, require


ARMS = crossing.ARMS
QUESTION = dict(kind="crossing-reading",by=["story"],arm="arm",arms=list(ARMS),
                where=dict(step="first"),measure="matched")
CONTROL = dict(kind="crossing-opening",by=["story"],arm="arm",arms=["brief","echo","file"],
               measure="matched")
REPEATS = dict(kind="crossing-grade",by=["story","identity","reader"],measure="yes")
BALLOT = crossing.BALLOT
HEADER = prior.HEADER+",phrases"
key = crossing.key


def books(p,i):
    return [p.base[i],p.rejected[i],*(b for _,n,b in crossing.proposals(p,i) if n)]


def workers(p,i):
    for n in range(1,max(p.rounds[a,i] for a in ARMS)+1):
        for s in charter_review.stages(n):
            if n==1 and s in ("ask","defend","terms"):
                continue
            yield n,s,[key(a,s,n,i) for a in ARMS if n<=p.rounds[a,i]]


def triples(text):
    """Unique sequences of three words, never spanning a spread boundary."""
    result = set()
    for part in text.split("|"):
        w = room_review.words(part)
        result.update(zip(w,w[1:],w[2:]))
    return result


def phrases(p,i):
    # Exploratory alternative to exact spread matches. Remove every phrase
    # available in any of the shared choice or reason fields.
    pool = triples(p.answers[p.rejected[i]].value)
    for k in p.posts[key("brief","edit",1,i)].parents:
        a = p.answers[k]
        pool.difference_update(triples(a.value),triples(a.reason))
    return "+".join(str(len(pool & triples(p.answers[k].value))) for k in books(p,i))


class Schedule(prior.Schedule,crossing.Crossing):
    """Replay the same lanes in seed order and check their recorded overlap."""


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(prior.Review):
    workflow, start, scheduler, predecessor = "crossing",13,crossing,Source
    form = staticmethod(crossing.form)

    def check(self):
        require(self.contract["seed"]==crossing.SEED and self.contract["workers"]<=108,
                "unexpected crossing configuration")
        self.original,self.lines,self.positions,self.index = self.lines,[],[],defaultdict(list)
        for j,line in enumerate(self.original):
            self.index[decode(line)["id"].rsplit("-",1)[0]].append(j)
        p = self.plan = Schedule(self.agents,self.parent.plan,crossing.SEED,self.batch)
        p.play()
        require(not self.index and len(self.events)==len(self.original),"extra crossing events")
        self.original.clear()
        for i in p.active:
            x,y,z = (self.initial[key(a,"edit",1,i)] for a in ("brief",crossing.REPEAT,"file"))
            require(x==y!=z,"wrong repeated or expanded input")
            requests,texts = [],[]
            for _,_,book in crossing.proposals(p,i):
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
        labels = {f"{BALLOT}-{j}":[scenes.project(p.answers[k].value for k in books(p,i)),phrases(p,i)]
                  for j,i in enumerate(p.active)}
        extra = {k:labels.get(k,["-","-"]) for k in p.posts}
        return pairs.table(self,HEADER,BALLOT,books,workers,extra)


def tables():
    return [(audit.ROOT/"quorum-study/quorum.csv").read_bytes(),*prior.tables()]


def round_info(p,a,n,i):
    fields = {s:key(crossing.COMMON if n==1 and s in ("ask","defend","terms") else a,s,n,i)
              for s in charter_review.stages(n)}
    book = p.books[a,i][n]
    return dict(**fields,n=n,base=p.books[a,i][n-1],last=book,kept=book!=fields["edit"],
                target=p.posts[fields["ask"]].code,protect=p.posts[fields["defend"]].code,
                again=n<p.rounds[a,i])


def debate(p,i,j,table):
    final = f"{BALLOT}-{j}"
    ruling = f"crossingruling-{i}"
    return dict(base=p.base[i],rejected=p.rejected[i],eligible=crossing.eligible(p.parent,i),
                path=p.paths[i],archive=p.archive[i],memo=f"crossingmemo-{i}",objection=p.objection[i],
                echo=key(crossing.REPEAT,"edit",1,i),grades={b:p.grades[b] for _,_,b in crossing.proposals(p,i)},
                identities=table[final][1][4],order=p.orders[i],final=final,pick=p.picks[i],last=p.last[i],
                ruling=p.posts[ruling].code,supervisor=ruling,scenes={},
                **{a:[round_info(p,a,n,i) for n in range(1,p.rounds[a,i]+1)] for a in ARMS})


def check_pairs(p,i,t,events,table,ids):
    x,y,z = (events[k] for k in (t["brief"][0]["edit"],t["echo"],t["file"][0]["edit"]))
    require(all(x[f]==y[f] for f in ("agent","parents","fields","task","bytes")) and
            z["parents"]==t["archive"]+x["parents"] and z["bytes"]>x["bytes"],"wrong disclosure")
    for n,s,keys in workers(p,i):
        same = pairs.equality(table,keys,events,-3)
        if n==1 and s=="edit":
            require(not same["initial"],"unchanged expanded input")
        if same and s=="edit":
            require(same["choice"]==(ids[keys[0]]==ids[keys[1]]),"different edit identity")


def assess(h,c,events,p,i,source,table):
    t = c["crossing"]
    shared = dict(story=c["id"],room=c["room"],path=t["path"],pick=t["pick"],
                  eligible="both" if len(t["eligible"])==2 else "one")
    keys = books(p,i)
    audit.check_versions(keys,t["identities"],events)
    ids = dict(zip(keys,map(int,t["identities"]),strict=True))
    check_pairs(p,i,t,events,table,ids)
    base,rejected = keys[:2]
    older = c["quorum"]
    previous = dict(zip(older["grades"],older["identities"],strict=True))
    require((ids[base]==ids[rejected])==(previous[base]==previous[rejected]),"different prior identities")
    labels,counts = table[t["final"]][1][-2:]
    text = scenes.check(keys,labels,ids,events,p.previous)
    original = h["spreads/"+c["id"]]["facts"]
    old = dict(zip(original["books"],original["labels"].split("+"),strict=True))
    require(scenes.compare(text[base],text[rejected],text[rejected])==
            scenes.compare(old[base],old[rejected],old[rejected]) and
            all((text[k]=="-")==(old[k]=="-") for k in keys[:2]),"different prior spreads")
    counts = counts.split("+")
    require(len(counts)==len(keys) and all(n.isascii() and n.isdecimal() and len(n)<=6 and str(int(n))==n
                                            for n in counts),"invalid phrase counts")
    pool = t["phrases"] = dict(zip(keys,map(int,counts),strict=True))
    seen = {}
    for k in keys:
        require(pool[base]==0 and pool[k]<=min(pool[rejected],max(events[k]["check"]["words"]-2,0))
                and seen.setdefault(ids[k],pool[k])==pool[k],"inconsistent phrase counts")
        if k in p.previous:
            check = events[k]["check"]
            check["identical"] = ids[k]==ids[p.previous[k]]
            require(not (check["identical"] and check["changed"]),"changes on identical text")
    evidence = h.add("crossing/spreads/"+c["id"],"spread-comparison",source(t["final"]),mode="derived",
                     facts=dict(story=c["id"],books=keys,labels=labels,phrases=list(pool.values())),
                     links=[("from","post/"+k,"words per spread") for k in keys]+
                           [("uses","prompt/"+t["brief"][0]["edit"],"common fields for phrase exclusion")],
                     gaps=dict(text="private word sequences"))
    sizes = {}
    for book,trio in t["grades"].items():
        for slot,k in enumerate(trio,1):
            e = events[k]
            require(sizes.setdefault(ids[book],e["bytes"])==e["bytes"],"different blind sizes")
            facts = dict(story=c["id"],slot=slot,identity=ids[book],book=book,reader=e["agent"])
            gaps = {}
            if e["code"]=="?":
                gaps["yes"] = "unclear verdict"
            else:
                facts["yes"] = e["code"]=="YES"
            h.add("crossing/grade/"+k,"crossing-grade",source(k),mode="derived",facts=facts,gaps=gaps,
                  links=[("from","post/"+k,"outside reading"),("uses",evidence,"submission identity")])

    for a in ("brief","echo","file"):
        first = t["echo"] if a=="echo" else t[a][0]["edit"]
        positions = t["scenes"][a] = {}
        targets = {"first":first}
        if a!="echo":
            targets["terminal"] = t[a][-1]["last"]
        for step,book in targets.items():
            matched = positions[step] = scenes.compare(text[base],text[rejected],text[book])
            facts = dict(**shared,step=step,arm=a,identity=ids[book],book=book,unchanged=ids[book]==1,
                         passed=events[book]["check"]["passed"],phrases=pool[book],available=pool[rejected])
            gaps = {}
            if matched is None:
                gaps["matched"] = "unaligned manuscript"
            else:
                facts.update(positions=matched,matched=bool(matched))
            grades = t["grades"][book]
            verdict = majority([events[k]["code"] for k in grades])
            if verdict=="?":
                gaps["majority"] = "unclear blind majority"
            else:
                facts["majority"] = verdict=="YES"
            links = [("uses",evidence,"spread and phrase comparisons"),
                     ("from","post/"+book,"manuscript"),("uses","prompt/"+first,"initial handoff"),
                     ("uses","post/"+t["final"],"blind choice"),
                     *(("from","crossing/grade/"+k,"blind reading") for k in grades)]
            if step=="first":
                h.add(f"crossing/opening/{a}/{c['id']}","crossing-opening",source(first),mode="derived",
                      facts=facts,gaps=gaps,links=links)
            else:
                links.append(("uses","prompt/"+t["final"],"ballot submissions"))
            if a!="echo":
                h.add(f"crossing/{step}/{a}/{c['id']}","crossing-reading",source(first),mode="derived",
                      facts=facts,gaps=gaps,links=links)


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"crossing/v1,{crossing.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong crossing source")
    h,data,previous = prior.reconstruct(parent,*before)
    p,table = board_review.schedule(lines[2:-1],18,previous,crossing.SEED,Schedule)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"crossing.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["crossing"] = debate(p,i,j,table)
    times = {}
    for k,post in p.posts.items():
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        t = c["crossing"]
        arm = "file" if k.startswith("afile") else "brief"
        pairs.record(h,events,p,k,dict(c,rounds=t[arm]),source(k),(table[k][0],table[k][1][:-2]),
                     "crossing",crossing.form,BALLOT)
        metrics = events[k]["metrics"]
        times[k] = (metrics[0]["offset_ms"],metrics[-1]["offset_ms"]+metrics[-1]["duration_ms"])
        require(all(v["offset_ms"]+1>=u["offset_ms"]+u["duration_ms"]
                    for u,v in zip(metrics,metrics[1:])),"retry before attempt")
    p.check_times(times)
    for i in p.active:
        assess(h,cases[i],events,p,i,source,table)
    require(all(k.startswith(BALLOT+"-") or row[-2:]==["-","-"] for k,(_,row) in table.items()),
            "unexpected word comparison")
    require(all("same" in events[k] or row[-3]=="-" for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,crossing=h.revision,crossingSeed=p.seed),p


def write_page(path,data):
    with path.open("x",encoding="utf-8") as out:
        out.writelines(hearing_review.replay.viewer_chunks(data,template="crossing.html",marker="__CROSSING_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(crossing.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"crossing",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"crossing.csv").write_bytes(raw)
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
