"""Verify the private handoffs or inspect the public alternatives without their prose."""
from itertools import product
from time import perf_counter

import board_review
import charter_review
import exchange_review as audit
import pact_review as prior
import paired_review as pairs
import quorum_review
import quorum_scenes as scenes
import rivals
import treaty
from itl_inference import pin, require

HEADER = prior.HEADER
FACTORS = dict(priority=list(rivals.ARMS),peer=list(rivals.PEERS),copy=["first","second"])
DESIGN = dict(kind="rivals-draft",by=["story"],arm="slot",
              arms=["/".join(x) for x in product(*FACTORS.values())],measure="addressed")
PREVIOUS = ("base","ask","defend","terms","pledge","counter")


def repeats(p,i):
    for arm,peer in product(rivals.ARMS,rivals.PEERS):
        yield arm,peer,rivals.audits(i,arm,peer)


def books(p,i):
    return [rivals.sources(p.parent,i)[0],*(k for _,_,pair in repeats(p,i) for k in pair),
            *(p.proposals[rivals.ARM,n,i] for n in range(1,p.rounds[rivals.ARM,i]+1))]


class Schedule(quorum_review.Schedule,rivals.Rivals):
    """Check each lane in seed order and verify the recorded barriers separately."""


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(pairs.Lanes,quorum_review.Review):
    workflow, start, scheduler, predecessor = "rivals",13,rivals,Source
    form = staticmethod(rivals.form)

    def check(self):
        return self.verify_lanes(Schedule,repeats)

    def table(self):
        p = self.plan
        labels = {f"{rivals.BALLOT}-{j}":[scenes.project(p.answers[k].value for k in books(p,i))]
                  for j,i in enumerate(p.active)}
        return pairs.table(self,HEADER,rivals.BALLOT,books,repeats,labels)


def tables():
    return [(audit.ROOT/"pact-study/pact.csv").read_bytes(),*prior.tables()]


def debate(c,p,i,j):
    a = rivals.ARM
    old = c["pact"]["rounds"][3]
    start = {k:old[k] for k in (*PREVIOUS,"n","target","protect")}
    drafts = {arm:{s:rivals.audits(i,arm,s) for s in rivals.PEERS} for arm in rivals.ARMS}
    ruling = f"rivalsruling-{i}"
    rounds = [dict(charter_review.round_info(p,a,n,i),
                   **{s:rivals.key(a,s,n,i) for s in ("pledge","counter","challenge","answer")})
              for n in range(1,p.rounds[a,i]+1)]
    return dict(before=dict(books=p.original[i]),prior=start,audits=drafts,shown=p.shown[i],
                start=p.books[a,i][1],opening=p.original[i]+[rivals.key(a,s,0,i) for s in rivals.OPENING],
                rounds=rounds,order=p.orders[i],final=f"{rivals.BALLOT}-{j}",pick=p.picks[i],last=p.last[i],
                supervisor=ruling,ruling=p.posts[ruling].code)


def reuse(h,c,keys,source):
    """Compare both shown rivals with the submission, incumbent and six sealed alternatives."""
    t = c["rivals"]
    words = t["scenes"]
    winner,submitted = t["start"],t["last"]
    rejected = next(k for k in t["before"]["books"] if k!=winner)
    facts = dict(story=c["id"],winner=winner,rejected=rejected,submitted=submitted)
    gaps = {}
    positions = scenes.compare(words[winner],words[rejected],words[submitted])
    if positions is None:
        gaps["positions"] = "unaligned rivals or submission"
    else:
        facts["positions"] = positions
        for k in keys[:9]:
            if k in (winner,rejected):
                continue
            field = "earlier" if k==keys[0] else k
            if words[k]=="-":
                gaps[field] = "unaligned alternative"
            else:
                facts[field] = [j for j in positions if words[k][j-1]==words[submitted][j-1]]
    h.add("rivals/reuse/"+c["id"],"rivals-reuse",source(t["final"]),mode="derived",facts=facts,gaps=gaps,
          links=[("from","rivals/spreads/"+c["id"],"words per position"),
                 ("uses","prompt/"+t["rounds"][0]["ask"],"opening choice"),
                 ("uses","post/"+t["final"],"blind selection")])


def assess(h,c,events,p,i,source,table,labels):
    t = c["rivals"]
    keys = books(p,i)
    identical = pairs.identities(h,c,events,source,table,keys,"rivals",None)
    t["scenes"] = scenes.check(keys,labels,t["ids"],events,p.previous)
    h.add("rivals/spreads/"+c["id"],"spread-comparison",source(t["final"]),mode="derived",
          facts=dict(story=c["id"],books=keys,labels=labels),
          links=[("from","post/"+k,"words per spread") for k in keys],
          gaps=dict(text="private words compared within each position"))
    old = t["prior"]
    common = dict(story=c["id"],room=c["room"],shown=t["shown"],identical=identical)
    if "?" not in (old["target"],old["protect"]):
        common["conflict"] = old["target"]==old["protect"]
    for arm,peer,pair in repeats(p,i):
        same = pairs.equality(table,pair,events)
        x,y = pair
        require(same["initial"] and same["choice"]==(t["ids"][x]==t["ids"][y]),
                "inconsistent repeated drafts")
        for copy,k in zip(FACTORS["copy"],pair,strict=True):
            handed = k in t["before"]["books"]
            facts = dict(**common,priority=arm,peer=peer,copy=copy,slot="/".join((arm,peer,copy)),
                         input=same["input"],handed=handed)
            gaps = {} if "conflict" in facts else dict(conflict="unreadable demand")
            check = events[k]["check"]
            check["identical"] = t["ids"][k]==t["ids"][keys[0]]
            require(not (check["identical"] and check["changed"]),"change on identical rival")
            for field in ("addressed","kept"):
                if check[field] is None:
                    gaps[field] = "unavailable position comparison"
                else:
                    facts[field] = check[field]
            if None in (check["addressed"],check["kept"]):
                gaps["both"] = "unavailable position comparison"
            else:
                facts["both"] = check["addressed"] and check["kept"]
            h.add("rivals/draft/"+k,"rivals-draft",source(k),mode="derived",facts=facts,gaps=gaps,
                  links=[("from","post/"+k,"whole manuscript"),
                         ("uses","rivals/books/"+c["id"],"text identity"),
                         ("uses","prompt/"+t["opening"][2],"released pair"),
                         *(("uses","post/"+old[f],f) for f in ("base","ask","defend"))])
    reuse(h,c,keys,source)
    for r in t["rounds"]:
        prior.record_bargain(h,c,r,events,source,"rivals")
        prior.follow(h,c,r,source,"rivals")


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"rivals/v1,{rivals.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong Rivals source")
    h,data,previous = prior.reconstruct(parent,*before)
    cases,events = data["cases"],data["events"]
    p,table = board_review.schedule(lines[2:-1],17,previous,rivals.SEED,Schedule)
    labels = {k:row.pop() for k,(_,row) in table.items()}
    require(all(v=="-" for k,v in labels.items() if p.posts[k].turn.stage!=rivals.BALLOT),
            "unexpected spread labels")
    digest = pin(raw)

    def source(k):
        return f"rivals.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["rivals"] = debate(cases[i],p,i,j)
    pairs.posts(h,cases,events,p,table,source,rivals,
                opening=lambda t,k:t["prior"] if k.startswith("rivalsdraft") else None)
    for i in p.active:
        assess(h,cases[i],events,p,i,source,table,labels[cases[i]["rivals"]["final"]])
    require(all("same" in events[k] or row[-1]=="-" for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,rivals=h.revision,rivalsSeed=p.seed),p


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def compact(data):
    cases,events = [],{}
    for c in data["cases"]:
        t = c.get("rivals")
        if not t:
            continue
        keys = c["events"][c["events"].index(t["audits"]["protect"]["critic"][0]):]
        cases.append(dict(id=c["id"],room=c["room"],events=keys,rivals=t))
        for k in [*(t["prior"][s] for s in PREVIOUS),*keys]:
            events[k] = data["events"][k]
    return dict(cases=cases,events=events,rivals=data["rivals"],
                startStory=461 if any(c["id"]=="story-0461" for c in cases) else int(cases[0]["id"][-4:]))
def write_page(path,study):
    from replay import viewer_chunks
    with path.open("x",encoding="utf-8") as out:
        out.writelines(viewer_chunks(study,template="rivals.html",marker="__RIVALS_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(rivals.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"rivals",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"rivals.csv").write_bytes(raw)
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
