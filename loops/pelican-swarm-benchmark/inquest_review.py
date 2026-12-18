"""Verify one requested reference per worker and reconstruct the ensuing debate."""
from collections import defaultdict
from itertools import product
from time import perf_counter

import board_review
import charter_review
import exchange_review as audit
import paired_review as pairs
import production
import quorum_review
import witness_review as prior
import treaty
import inquest
from itl_inference import decode, pin, require

HEADER = prior.HEADER
FACTORS = dict(display=list(inquest.ARMS),peer=list(inquest.PEERS),copy=["first","second"])
DESIGN = dict(kind="inquest-reading",by=["story"],arm="slot",
              arms=["/".join(x) for x in product(*FACTORS.values())],measure="answer")


def books(p,i):
    return [*p.original[i],*(p.proposals[inquest.ARM,n,i] for n in range(1,p.rounds[inquest.ARM,i]+1))]


def repeats(p,i):
    for arm,peer in product(inquest.ARMS,inquest.PEERS):
        yield arm,peer,inquest.audits(i,arm,peer)


class Schedule(quorum_review.Schedule,inquest.Inquest):
    """Replay each lane in seed order and check actual timestamps separately."""


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(quorum_review.Review):
    workflow, start, scheduler, predecessor = "inquest",13,inquest,Source
    form = staticmethod(inquest.form)

    def batch(self,turns):
        if next(iter(turns)).startswith("inquestaudit"):
            for i in self.plan.active:
                for peer in inquest.PEERS:
                    request = inquest.lookup(i,peer)
                    position = self.plan.posts[request].code
                    if position not in inquest.POSITIONS:
                        continue
                    ref = f"field/{inquest.checked(i,peer)}/choice"
                    card = f"field/tallycard-{i}/choice"
                    raw = production.compact(inquest.label(decode(self.values[card]),position)).encode()
                    self.values[ref] = raw
                    self.h.add(ref,"checked-pick","inquest/pick-v1",mode="derived",
                               links=[("from",card,"ballot "+position),
                                      ("uses",f"field/{self.answers[request].id}/choice","position")],
                               facts=dict(sha256=pin(raw),bytes=len(raw)))
        return super().batch(turns)

    def check(self):
        require(self.contract["seed"]==inquest.SEED and self.contract["workers"]<=108,
                "unexpected Inquest configuration")
        self.original,self.lines,self.positions,self.index = self.lines,[],[],defaultdict(list)
        for j,line in enumerate(self.original):
            self.index[decode(line)["id"].rsplit("-",1)[0]].append(j)
        p = self.plan = Schedule(self.agents,self.parent.plan,inquest.SEED,self.batch)
        p.play()
        require(not self.index and len(self.events)==len(self.original),"extra Inquest events")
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
        return pairs.table(self,HEADER,inquest.BALLOT,books,repeats)


def tables():
    return [(audit.ROOT/"witness-study/witness.csv").read_bytes(),*prior.tables()]


def debate(c,p,i,j):
    a = inquest.ARM
    old = c["witness"]
    lookups = {peer:inquest.lookup(i,peer) for peer in inquest.PEERS}
    audits = {arm:{s:inquest.audits(i,arm,s) for s in inquest.PEERS} for arm in inquest.ARMS}
    released = [pair[0] for pair in audits[p.shown[i]].values()]
    ruling = f"inquestruling-{i}"
    return dict(before=old["before"],truth=old["truth"],memo=old["memo"],prior=old["opening"][:3],
                lookups=lookups,audits=audits,shown=p.shown[i],start=p.books[a,i][1],
                opening=released+[inquest.key(a,s,0,i) for s in inquest.OPENING],
                rounds=[charter_review.round_info(p,a,n,i) for n in range(1,p.rounds[a,i]+1)],
                order=p.orders[i],final=f"{inquest.BALLOT}-{j}",pick=p.picks[i],last=p.last[i],
                supervisor=ruling,ruling=p.posts[ruling].code)


def reference(h,t,p,i,peer):
    request = t["lookups"][peer]
    position = p.posts[request].code
    if position not in inquest.POSITIONS:
        return None,None
    pick = inquest.checked(i,peer)
    names = h[f"post/tallycard-{i}"]["facts"]["names"]
    value = dict(ballot=int(position),checked_pick=names[int(position)-1])
    require(p.answers[pick].value==value,"different checked name")
    h.add("post/"+pick,"checked-pick","inquest/pick-v1",mode="derived",facts=value,
          links=[("from",f"post/tallycard-{i}","ballot "+position),("uses","post/"+request,"position")])
    return int(position),value["checked_pick"].upper()


def readings(h,c,events,p,i,source,table,identical,refs):
    t = c["inquest"]
    for peer,request in t["lookups"].items():
        position,expected = refs[i,peer]
        common = dict(story=c["id"],room=c["room"],peer=peer,shown=t["shown"],identical=identical)
        if position:
            common.update(position=position,reverse=position in (3,4,7,8))
        for arm in inquest.ARMS:
            pair = t["audits"][arm][peer]
            same = pairs.equality(table,pair,events)
            require(same["initial"],"different repeated requests")
            if arm=="named":
                raw = events[t["audits"]["raw"][peer][0]]
                delta = 0
                if position:
                    label = p.answers[inquest.checked(i,peer)].value
                    delta = len(production.compact(label).encode())+1
                require(events[pair[0]]["bytes"]==raw["bytes"]+delta,"unexpected name size")
            for copy,k in zip(FACTORS["copy"],pair,strict=True):
                code = events[k]["code"]
                facts = dict(**common,display=arm,copy=copy,slot="/".join((arm,peer,copy)),
                             input=same["input"],handed=k in t["opening"][:2])
                gaps = {}
                if code in ("BRIEF","FILE"):
                    facts["answer"] = code
                else:
                    gaps["answer"] = "abstention" if code=="UNKNOWN" else "unclear answer"
                if expected not in ("BRIEF","FILE"):
                    gaps["exact"] = "unclear ballot" if position else "no valid request"
                elif "answer" in gaps:
                    gaps["exact"] = gaps["answer"]
                else:
                    facts["exact"] = code==expected
                links = [("from","post/"+k,"answer"),("uses","post/"+request,"position")]
                if position:
                    links.append(("uses","post/"+t["before"]["reads"][position-1],"source ballot"))
                h.add("inquest/reading/"+k,"inquest-reading",source(k),mode="derived",
                      facts=facts,gaps=gaps,links=links)


def assess(h,c,events,p,i,source,table,refs):
    t = c["inquest"]
    keys = books(p,i)
    shape = table[t["final"]][1][4]
    audit.check_versions(keys,shape,events)
    ids = t["ids"] = dict(zip(keys,map(int,shape),strict=True))
    x,y = t["before"]["books"]
    earlier = c["witness"]["ids"]
    require((ids[x]==ids[y])==(earlier[x]==earlier[y]),"changed earlier identity")
    h.add("inquest/books/"+c["id"],"inquest-books",source(t["final"]),mode="derived",
          facts=dict(story=c["id"],books=keys,identities=shape),
          links=[("from","post/"+k,"submission") for k in dict.fromkeys(keys)],
          gaps=dict(text="private manuscripts"))
    for r in t["rounds"]:
        k = r["edit"]
        check = events[k]["check"]
        check["identical"] = ids[k]==ids[r["base"]]
        require(not (check["identical"] and check["changed"]),"changes on identical text")

    readings(h,c,events,p,i,source,table,ids[x]==ids[y],refs)


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"inquest/v1,{inquest.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong Inquest source")
    h,data,previous = prior.reconstruct(parent,*before)
    p,table = board_review.schedule(lines[2:-1],16,previous,inquest.SEED,Schedule)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"inquest.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["inquest"] = debate(cases[i],p,i,j)
    times,refs = {},{}
    for k,post in p.posts.items():
        require(k not in events,"duplicate post")
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        pairs.record(h,events,p,k,dict(c,rounds=c["inquest"]["rounds"]),source(k),table[k],
                     "inquest",inquest.form,inquest.BALLOT)
        for peer,request in c["inquest"]["lookups"].items():
            if k==request:
                i = post.stories[0]
                refs[i,peer] = reference(h,c["inquest"],p,i,peer)
        metrics = events[k]["metrics"]
        times[k] = (metrics[0]["offset_ms"],metrics[-1]["offset_ms"]+metrics[-1]["duration_ms"])
        require(all(v["offset_ms"]+1>=u["offset_ms"]+u["duration_ms"]
                    for u,v in zip(metrics,metrics[1:])),"retry before attempt")
    p.check_times(times)
    for i in p.active:
        assess(h,cases[i],events,p,i,source,table,refs)
    require(all("same" in events[k] or row[-1]=="-" for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,inquest=h.revision,inquestSeed=p.seed),p


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def compact(data):
    cases,events = [],{}
    for c in data["cases"]:
        t = c.get("inquest")
        if not t:
            continue
        keys = c["events"][c["events"].index(t["lookups"]["critic"]):]
        cases.append(dict(id=c["id"],room=c["room"],events=keys,inquest=t))
        for k in [*t["before"]["books"],*t["before"]["reads"],t["memo"],*t["prior"],*keys]:
            events[k] = data["events"][k]
    return dict(cases=cases,events=events,inquest=data["inquest"],startStory=390)


def write_page(path,study):
    from replay import viewer_chunks
    with path.open("x",encoding="utf-8") as out:
        out.writelines(viewer_chunks(study,template="inquest.html",marker="__INQUEST_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(inquest.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"inquest",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"inquest.csv").write_bytes(raw)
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
