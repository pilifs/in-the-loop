"""Check the private sequence or reconstruct Pact using public decisions alone."""
from itertools import product
from time import perf_counter

import board_review
import charter_review
import exchange_review as audit
import inquest_review as prior
import pact
import paired_review as pairs
import production
import quorum_review
import quorum_scenes as scenes
import treaty
from itl_inference import pin, require

HEADER = prior.HEADER+",scenes"
FACTORS = dict(display=list(pact.ARMS),peer=list(pact.PEERS),copy=["first","second"])
DESIGN = dict(kind="pact-reading",by=["story"],arm="slot",
              arms=["/".join(x) for x in product(*FACTORS.values())],measure="answer")


def books(p,i):
    return [*p.original[i],*(p.proposals[pact.ARM,n,i] for n in range(1,p.rounds[pact.ARM,i]+1))]


def repeats(p,i):
    for arm,peer in product(pact.ARMS,pact.PEERS):
        yield arm,peer,pact.audits(i,arm,peer)


def inputs(p,i):
    base,ask,defend,_,edit = pact.sources(p.parent,i)
    return [(base,"incumbent"),(ask,"change"),(defend,"protection"),(edit,"proposal")]


class Schedule(quorum_review.Schedule,pact.Pact):
    """Replay each lane in seed order and check actual timestamps separately."""


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(pairs.Lanes,quorum_review.Review):
    workflow, start, scheduler, predecessor = "pact",13,pact,Source
    form = staticmethod(pact.form)

    def batch(self,turns):
        if next(iter(turns)).startswith("pactaudit"):
            for i in self.plan.active:
                ref = f"field/{pact.card(i)}/choice"
                raw = production.compact(self.plan.answers[pact.card(i)].value).encode()
                self.values[ref] = raw
                self.h.add(ref,"spread-check","pact/positions-v1",mode="derived",
                           links=[("from",f"field/{self.answers[k].id}/choice",label)
                                  for k,label in inputs(self.plan,i)],
                           facts=dict(sha256=pin(raw),bytes=len(raw)))
        return super().batch(turns)

    def check(self):
        return self.verify_lanes(Schedule,repeats)

    def table(self):
        p = self.plan
        labels = {f"{pact.BALLOT}-{j}":[scenes.project(p.answers[k].value for k in books(p,i))]
                  for j,i in enumerate(p.active)}
        return pairs.table(self,HEADER,pact.BALLOT,books,repeats,labels)


def tables():
    return [(audit.ROOT/"inquest-study/inquest.csv").read_bytes(),*prior.tables()]


def debate(c,p,i,j):
    a = pact.ARM
    last = c["inquest"]["rounds"][-1]
    prior = {k:last[k] for k in ("n","base","ask","defend","terms","edit","target","protect")}
    audits = {arm:{s:pact.audits(i,arm,s) for s in pact.PEERS} for arm in pact.ARMS}
    released = [pair[0] for pair in audits[p.shown[i]].values()]
    ruling = f"pactruling-{i}"
    rounds = [dict(charter_review.round_info(p,a,n,i),pledge=pact.key(a,"pledge",n,i),
                   counter=pact.key(a,"counter",n,i)) for n in range(1,p.rounds[a,i]+1)]
    return dict(before=dict(books=p.original[i]),prior=prior,audits=audits,shown=p.shown[i],
                start=p.books[a,i][1],opening=released+[pact.key(a,s,0,i) for s in pact.OPENING],
                rounds=rounds,order=p.orders[i],final=f"{pact.BALLOT}-{j}",pick=p.picks[i],last=p.last[i],
                supervisor=ruling,ruling=p.posts[ruling].code)


def check_spread_size(plain, with_card, report):
    """The added comparison occupies one compact UTF-8 line including the newline."""
    require(with_card == plain + len(production.compact(report).encode()) + 1,
            "unexpected spread check size")


def assess(h,c,events,p,i,source,table,labels):
    t = c["pact"]
    identical = pairs.identities(h,c,events,source,table,books(p,i),"pact","inquest")
    old = t["prior"]
    previous = dict(p.previous)
    previous[old["edit"]] = old["base"]
    t["scenes"] = scenes.check(books(p,i),labels,t["ids"],events,previous)
    h.add("pact/spreads/"+c["id"],"spread-comparison",source(t["final"]),mode="derived",
          facts=dict(story=c["id"],books=books(p,i),labels=labels),
          links=[("from","post/"+k,"words per spread") for k in books(p,i)],
          gaps=dict(text="private words compared within each position"))
    check = events[old["edit"]]["check"]
    common = dict(story=c["id"],room=c["room"],shown=t["shown"],identical=identical)
    if "?" not in (old["target"],old["protect"]):
        common["conflict"] = old["target"]==old["protect"]
    if check["kept"] is not None:
        common["loss"] = not check["kept"]
    if check["addressed"] is not None:
        common["addressed"] = check["addressed"]
    for arm,peer,pair in repeats(p,i):
        same = pairs.equality(table,pair,events)
        require(same["initial"],"different repeated requests")
        if arm=="card":
            plain = events[t["audits"]["plain"][peer][0]]
            check_spread_size(plain["bytes"], events[pair[0]]["bytes"], p.answers[pact.card(i)].value)
        for copy,k in zip(FACTORS["copy"],pair,strict=True):
            facts = dict(**common,display=arm,peer=peer,copy=copy,slot="/".join((arm,peer,copy)),
                         input=same["input"],handed=k in t["opening"][:2])
            gaps = {f:"unavailable comparison" for f in ("loss","addressed","conflict") if f not in facts}
            if events[k]["code"]=="?":
                gaps["answer"] = "unclear vote"
            else:
                facts["answer"] = events[k]["code"]
            h.add("pact/reading/"+k,"pact-reading",source(k),mode="derived",facts=facts,gaps=gaps,
                  links=[("from","post/"+k,"vote"),("uses","post/"+pact.card(i),"comparison stratum"),
                         ("uses","pact/books/"+c["id"],"text identity")])
    for r in t["rounds"]:
        record_bargain(h,c,r,events,source)
        follow(h,c,r,source)


def follow(h,c,r,source,workflow="pact"):
    """The proposal, vote, terminal text and submission can give different answers."""
    t = c[workflow]
    labels = t["scenes"]
    versions = dict(proposed=r["edit"],advanced=r["last"],terminal=t["rounds"][-1]["last"],
                    submitted=t["last"])
    facts = dict(story=c["id"],round=r["n"],veto=r["kept"],**versions)
    gaps = {}
    for role,field in (("critic","target"),("defender","protect")):
        for step,k in versions.items():
            key = role+"_"+step
            if r[field]=="?":
                gaps[key] = "unreadable demand"
            elif "-" in (labels[r["base"]],labels[k]):
                gaps[key] = "unaligned spreads"
            else:
                j = int(r[field])-1
                same = labels[r["base"]][j]==labels[k][j]
                facts[key] = same if role=="defender" else not same
    h.add(workflow+"/outcome/"+r["edit"],workflow+"-outcome",source(t["final"]),mode="derived",
          facts=facts,gaps=gaps,links=[("uses",workflow+"/bargain/"+r["edit"],"demands and decision"),
            ("uses",workflow+"/spreads/"+c["id"],"compare aligned tokens"),
            ("uses","post/"+t["final"],"blind choice"),
            ("uses","prompt/"+t["final"],"terminal versions and dispatch controls")])


def record_bargain(h,c,r,events,source,workflow="pact"):
    check = events[r["edit"]]["check"]
    facts = dict(story=c["id"],room=c["room"],round=r["n"],veto=r["kept"],
                 identical=check["identical"],advanced=r["last"],again=r["again"])
    gaps = {}
    for k in ("pledge","counter","ask","defend","critic","defender"):
        code = events[r[k]]["code"]
        if code=="?":
            gaps[k] = "unclear response"
        else:
            facts[k] = code
    for k in ("addressed","kept","changed"):
        if check[k] is None:
            gaps[k] = "unavailable comparison"
        else:
            facts[k] = check[k]
    exchange = [k for k in ("challenge","answer") if k in r]
    h.add(workflow+"/bargain/"+r["edit"],workflow+"-bargain",source(r["edit"]),mode="derived",
          links=[("from","post/"+r[k],k) for k in
                 ("base","ask","defend","terms","pledge","counter","edit",
                  "casekeep","casetake",*exchange,"left","right","chair","critic","defender")]+
                [("uses",workflow+"/books/"+c["id"],"text identity")],facts=facts,gaps=gaps)


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"pact/v1,{pact.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong Pact source")
    h,data,previous = prior.reconstruct(parent,*before)
    cases,events = data["cases"],data["events"]

    class Public(Schedule):
        @staticmethod
        def measure(parent,i):
            _,ask,defend,_,edit = pact.sources(parent,i)
            return pact.report(events[ask]["code"],events[defend]["code"],events[edit]["check"]["changed"])

    p,table = board_review.schedule(lines[2:-1],17,previous,pact.SEED,Public)
    labels = {k:row.pop() for k,(_,row) in table.items()}
    require(all(v=="-" for k,v in labels.items() if p.posts[k].turn.stage!=pact.BALLOT),
            "unexpected spread labels")
    digest = pin(raw)

    def source(k):
        return f"pact.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["pact"] = debate(cases[i],p,i,j)
        h.add("post/"+pact.card(i),"spread-check","pact/positions-v1",mode="derived",
              facts=p.answers[pact.card(i)].value,gaps=dict(text="private manuscripts"),
              links=[("from","post/"+k,label) for k,label in inputs(p,i)])
    pairs.posts(h,cases,events,p,table,source,pact)
    for i in p.active:
        assess(h,cases[i],events,p,i,source,table,labels[cases[i]["pact"]["final"]])
    require(all("same" in events[k] or row[-1]=="-" for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,pact=h.revision,pactSeed=p.seed),p


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def compact(data):
    cases,events = [],{}
    for c in data["cases"]:
        t = c.get("pact")
        if not t:
            continue
        keys = c["events"][c["events"].index(t["audits"]["plain"]["critic"][0]):]
        cases.append(dict(id=c["id"],room=c["room"],events=keys,pact=t))
        for k in [*(t["prior"][s] for s in ("base","ask","defend","terms","edit")),*keys]:
            events[k] = data["events"][k]
    return dict(cases=cases,events=events,pact=data["pact"],startStory=461 if any(c["id"]=="story-0461" for c in cases) else int(cases[0]["id"][-4:]))


def write_page(path,study):
    from replay import viewer_chunks
    with path.open("x",encoding="utf-8") as out:
        out.writelines(viewer_chunks(study,template="pact.html",marker="__PACT_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(pact.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"pact",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"pact.csv").write_bytes(raw)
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
