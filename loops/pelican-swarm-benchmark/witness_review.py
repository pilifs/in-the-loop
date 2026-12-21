"""Reconstruct which ballots a worker named and which inputs reached the next turn."""
from collections import defaultdict
from itertools import product
from time import perf_counter

import board_review
import charter_review
import duet
import exchange_review as audit
import paired_review as pairs
import production
import quorum_review
import recount_review as prior
import treaty
import witness
from itl_inference import decode, pin, require

HEADER = prior.HEADER
FACTORS = dict(timing=list(witness.ARMS),peer=list(witness.PEERS),copy=["first","second"])
DESIGN = dict(kind="witness-report",by=["story"],arm="slot",
              arms=["/".join(x) for x in product(*FACTORS.values())],measure="labels")


def books(p,i):
    return [*p.original[i],*(p.proposals[witness.ARM,n,i] for n in range(1,p.rounds[witness.ARM,i]+1))]


def repeats(p,i):
    for arm,peer in product(witness.ARMS,witness.PEERS):
        yield arm,peer,witness.audits(i,arm,peer)


class Schedule(quorum_review.Schedule,witness.Witness):
    """Replay each lane in seed order and check actual timestamps separately."""


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(quorum_review.Review):
    workflow, start, scheduler, predecessor = "witness",13,witness,Source
    form = staticmethod(witness.form)

    def batch(self,turns):
        if next(iter(turns)).startswith("witnessaudit"):
            for i in self.plan.active:
                k = f"verifiedtotal-{i}"
                ref = f"field/{k}/choice"
                card = f"field/tallycard-{i}/choice"
                raw = production.compact(witness.total(decode(self.values[card]))).encode()
                self.values[ref] = raw
                self.h.add(ref,"vote-total","witness/total-v1",mode="derived",
                           links=[("from",card,"count Brief")],facts=dict(sha256=pin(raw),bytes=len(raw)))
        return super().batch(turns)

    def check(self):
        require(self.contract["seed"]==witness.SEED and self.contract["workers"]<=108,
                "unexpected Witness configuration")
        self.original,self.lines,self.positions,self.index = self.lines,[],[],defaultdict(list)
        for j,line in enumerate(self.original):
            self.index[decode(line)["id"].rsplit("-",1)[0]].append(j)
        p = self.plan = Schedule(self.agents,self.parent.plan,witness.SEED,self.batch)
        p.play()
        require(not self.index and len(self.events)==len(self.original),"extra Witness events")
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
        return pairs.table(self,HEADER,witness.BALLOT,books,repeats)


def tables():
    return [(audit.ROOT/"recount-study/recount.csv").read_bytes(),*prior.tables()]


def debate(h,p,i,j):
    a = witness.ARM
    card = f"post/tallycard-{i}"
    names = h[card]["facts"]["names"]
    truth = "".join({"Brief":"B","File":"F","unclear":"?"}[name] for name in names)
    count = None if "?" in truth else truth.count("B")
    require(p.answers[f"verifiedtotal-{i}"].value==dict(checked_Brief_votes=count),"wrong total")
    h.add(f"post/verifiedtotal-{i}","vote-total","witness/total-v1",mode="derived",
          facts={} if count is None else dict(count=count),links=[("from",card,"count Brief")],
          gaps=dict(count="missing ballot") if count is None else {})
    audits = {arm:{s:witness.audits(i,arm,s) for s in witness.PEERS} for arm in witness.ARMS}
    released = [pair[0] for pair in audits[p.shown[i]].values()]
    ruling = f"witnessruling-{i}"
    return dict(before=dict(books=p.original[i],reads=duet.reads("before",i)),truth=truth,count=count,
                memo=p.memo(i),audits=audits,shown=p.shown[i],start=p.books[a,i][1],
                opening=released+[witness.key(a,s,0,i) for s in witness.OPENING],
                rounds=[charter_review.round_info(p,a,n,i) for n in range(1,p.rounds[a,i]+1)],
                order=p.orders[i],final=f"{witness.BALLOT}-{j}",pick=p.picks[i],last=p.last[i],
                supervisor=ruling,ruling=p.posts[ruling].code)


def outcome(truth,code):
    facts,gaps = {},{}
    if code!="?":
        facts.update(labels=code,count=code.count("B"))
    else:
        gaps.update(labels="unclear report",count="unclear report")
    if "?" in truth or code=="?":
        gaps.update(exact="incomplete comparison",swap="incomplete comparison",errors="incomplete comparison")
    else:
        facts.update(exact=code==truth,swap=code!=truth and code.count("B")==truth.count("B"),
                     errors=sum(a!=b for a,b in zip(code,truth,strict=True)))
    return facts,gaps


def assess(h,c,events,p,i,source,table):
    t = c["witness"]
    keys = books(p,i)
    shape = table[t["final"]][1][4]
    audit.check_versions(keys,shape,events)
    ids = t["ids"] = dict(zip(keys,map(int,shape),strict=True))
    x,y = t["before"]["books"]
    earlier = c["recount"]["ids"]
    require((ids[x]==ids[y])==(earlier[x]==earlier[y]),"changed earlier identity")
    h.add("witness/books/"+c["id"],"witness-books",source(t["final"]),mode="derived",
          facts=dict(story=c["id"],books=keys,identities=shape),
          links=[("from","post/"+k,"submission") for k in dict.fromkeys(keys)],
          gaps=dict(text="private manuscripts"))
    for r in t["rounds"]:
        k = r["edit"]
        check = events[k]["check"]
        check["identical"] = ids[k]==ids[r["base"]]
        require(not (check["identical"] and check["changed"]),"changes on identical text")

    def report(k,peer,**attributes):
        facts,gaps = outcome(t["truth"],events[k]["code"])
        facts.update(story=c["id"],room=c["room"],peer=peer,shown=t["shown"],identical=ids[x]==ids[y],
                     agent=events[k]["agent"],**attributes)
        if "?" not in t["truth"]:
            facts["split"] = t["truth"][::2]!=t["truth"][1::2]
        h.add("witness/report/"+k,"witness-report",source(k),mode="derived",facts=facts,gaps=gaps,
              links=[("from","post/"+k,"reported choices"),("uses",f"post/tallycard-{i}","check only")])

    delta = len(production.compact(p.answers[f"verifiedtotal-{i}"].value).encode())+1
    for arm,peer,pair in repeats(p,i):
        same = pairs.equality(table,pair,events)
        require(same["initial"],"different repeated requests")
        if arm=="early":
            late = t["audits"]["late"][peer][0]
            require(events[pair[0]]["bytes"]==events[late]["bytes"]+delta,"unexpected total size")
        for copy,k in zip(FACTORS["copy"],pair,strict=True):
            report(k,peer,timing=arm,copy=copy,slot="/".join((arm,peer,copy)),input=same["input"],
                   handed=k in t["opening"][:2],step="initial")
    for peer,k in zip((*witness.PEERS,"mediator"),t["opening"][3:6],strict=True):
        report(k,peer,timing=t["shown"],slot="update/"+peer,step="update")


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"witness/v1,{witness.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong Witness source")
    h,data,previous = prior.reconstruct(parent,*before)
    p,table = board_review.schedule(lines[2:-1],16,previous,witness.SEED,Schedule)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"witness.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["witness"] = debate(h,p,i,j)
    times = {}
    for k,post in p.posts.items():
        require(k not in events,"duplicate post")
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        c = cases[post.stories[0]]
        pairs.record(h,events,p,k,dict(c,rounds=c["witness"]["rounds"]),source(k),table[k],
                     "witness",witness.form,witness.BALLOT)
        metrics = events[k]["metrics"]
        times[k] = (metrics[0]["offset_ms"],metrics[-1]["offset_ms"]+metrics[-1]["duration_ms"])
        require(all(v["offset_ms"]+1>=u["offset_ms"]+u["duration_ms"]
                    for u,v in zip(metrics,metrics[1:])),"retry before attempt")
    p.check_times(times)
    for i in p.active:
        assess(h,cases[i],events,p,i,source,table)
    require(all("same" in events[k] or row[-1]=="-" for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,witness=h.revision,witnessSeed=p.seed),p


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def compact(data):
    cases,events = [],{}
    for c in data["cases"]:
        t = c.get("witness")
        if not t:
            continue
        keys = c["events"][c["events"].index(t["audits"]["early"]["critic"][0]):]
        cases.append(dict(id=c["id"],room=c["room"],events=keys,witness=t))
        for k in [*t["before"]["books"],*t["before"]["reads"],t["memo"],*keys]:
            events[k] = data["events"][k]
    return dict(cases=cases,events=events,witness=data["witness"],startStory=390)
def write_page(path,study):
    from replay import viewer_chunks
    with path.open("x",encoding="utf-8") as out:
        out.writelines(viewer_chunks(study,template="witness.html",marker="__WITNESS_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(witness.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"witness",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"witness.csv").write_bytes(raw)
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
