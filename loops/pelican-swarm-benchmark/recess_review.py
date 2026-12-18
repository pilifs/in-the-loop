"""Verify the stop rule, the fields disclosed, the two ballot orders and the new debate."""
from itertools import product
from time import perf_counter

import board_review
import charter_review
import exchange_review as audit
import pact_review
import paired_review as pairs
import quorum_review
import quorum_scenes as scenes
import recess
from recess import ARM, ARMS, BALLOT, OPENING, PEERS, TIMES
import reserve_review as prior
import room_review
import treaty
from itl_inference import pin, require

HEADER = prior.HEADER
PREVIOUS = ("base","ask","defend","terms","edit","left","right","chair","critic","defender")
FACTORS = dict(display=list(ARMS),peer=list(PEERS),copy=["first","second"])
DESIGN = dict(pact_review.DESIGN,kind="recess-reading",
              arms=["/".join(x) for x in product(*FACTORS.values())])
BLIND = dict(kind="recess-ballot",by=["story"],arm="slot",measure="endpoint",
             arms=[f"{when}/{n}" for when in TIMES for n in range(1,5)])


def books(p,i):
    return [*prior.books(p.parent,i),*(p.proposals[ARM,n,i] for n in range(1,p.rounds[ARM,i]+1))]


def repeats(p,i):
    for arm,peer in product(ARMS,PEERS):
        yield arm,peer,recess.audits(i,arm,peer)
    for when in TIMES:
        keys = recess.reads(i,when)
        yield when,"direct",keys[:2]
        yield when,"reverse",keys[2:]


def readings(i):
    return [k for when in TIMES for k in recess.reads(i,when)]


class Schedule(quorum_review.Schedule,recess.Recess):
    """Visit each concurrent path in seed order and check real wave times."""


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(pairs.Lanes,quorum_review.Review):
    workflow, start, scheduler, predecessor = ARM,13,recess,Source
    form = staticmethod(recess.form)

    def check(self):
        return self.verify_lanes(Schedule,repeats)

    def table(self):
        p = self.plan
        labels = {k:["-","-"] for k in p.posts}
        for j,i in enumerate(p.active):
            labels[f"{BALLOT}-{j}"] = [scenes.project(p.answers[k].value for k in books(p,i)),
                                      pairs.local_identities(self,readings(i))]
        return pairs.table(self,HEADER,BALLOT,books,repeats,labels)


def tables():
    return [(audit.ROOT/"reserve-study/reserve.csv").read_bytes(),*prior.tables()]


def debate(c,p,i,j):
    old = c["reserve"]
    cut = old["rounds"][p.cuts[i]-1]
    previous = {s:cut[s] for s in (*PREVIOUS,"n","last","target","protect")}
    previous.update(origin=old["start"],terminal=old["rounds"][-1]["last"])
    audits = {a:{s:recess.audits(i,a,s) for s in PEERS} for a in ARMS}
    released = [pair[0] for pair in audits[p.shown[i]].values()]
    ruling = f"recessruling-{i}"
    rounds = [dict(charter_review.round_info(p,ARM,n,i),
                   **{s:recess.key(ARM,s,n,i) for s in ("pledge","counter","challenge","answer")})
              for n in range(1,p.rounds[ARM,i]+1)]
    return dict(before=dict(books=p.original[i]),prior=previous,audits=audits,shown=p.shown[i],
                origin=old["start"],terminal=old["rounds"][-1]["last"],
                reads={when:recess.reads(i,when) for when in TIMES},
                start=p.books[ARM,i][1],opening=released+[recess.key(ARM,s,0,i) for s in OPENING],
                rounds=rounds,order=p.orders[i],final=f"{BALLOT}-{j}",pick=p.picks[i],last=p.last[i],
                supervisor=ruling,ruling=p.posts[ruling].code)


def eligible(h,c,p,i,digest):
    # Stop the search for a first agreement at the poll itself.
    n = p.cuts.get(i)
    votes = [k for j in range(1,(n or 3)+1) for k in recess.polls(i,j)]
    h.add("recess/cut/"+c["id"],"recess-selection","reserve.csv#"+digest,mode="derived",
          facts=dict(story=c["id"],room=c["room"],selected=n is not None,round=n or 0),
          links=[("uses","post/"+k,"continuation poll") for k in votes])


def assess(h,c,events,p,i,source,table,labels,comparisons):
    t = c[ARM]
    keys = books(p,i)
    identical = pairs.identities(h,c,events,source,table,keys,ARM,"reserve")
    t["scenes"] = scenes.check(keys,labels,t["ids"],events,p.previous)
    for k in prior.books(p.parent,i):
        require(all(t[field][k]==c["reserve"][field][k] for field in ("ids","scenes")),
                "different earlier manuscript")
    h.add("recess/spreads/"+c["id"],"spread-comparison",source(t["final"]),mode="derived",
          facts=dict(story=c["id"],books=keys,labels=labels),
          links=[("from","post/"+k,"words per spread") for k in keys],
          gaps=dict(text="private words compared within each position"))
    common = dict(story=c["id"],room=c["room"],shown=t["shown"],identical=identical,
                  early_same=t["ids"][t["origin"]]==t["ids"][t["prior"]["last"]],
                  late_same=t["ids"][t["origin"]]==t["ids"][t["terminal"]])
    blind = readings(i)
    parts = pairs.checked_identities(events,blind,comparisons)
    orders = [tuple(t["ids"][b] for b in events[k]["parents"]) for k in blind]
    require(room_review.identities(orders)==comparisons[:len(blind)],"different anonymous ballot")
    for a,role,pair in repeats(p,i):
        same = pairs.equality(table,pair,events)
        require(same["initial"],"different repeated inputs")
        for j,k in enumerate(pair):
            code = events[k]["code"]
            facts = dict(**common,input=same["input"],copy=FACTORS["copy"][j])
            if a in ARMS:
                kind,field,value = "reading","answer",code
                facts.update(display=a,peer=role,slot="/".join((a,role,facts["copy"])),
                             handed=k in t["opening"][:2])
                if a=="notes":
                    other = t["audits"]["marks"][role][j]
                    require(events[k]["bytes"]>events[other]["bytes"],"missing vote reasons")
            else:
                number = blind.index(k)%4+1
                kind,field,value = "ballot","endpoint",code==("2" if number<=2 else "1")
                facts.update(when=a,order=role,slot=f"{a}/{number}",labels=parts[k])
                require(all((parts[pair[0]][f]==parts[pair[1]][f])==same[f] for f in pairs.FIELDS),
                        "inconsistent repeated ballot")
                events[k]["comparison"] = parts[k]
            gaps = {}
            if code=="?":
                gaps[field] = "unclear vote"
            else:
                facts[field] = value
            h.add(f"recess/{kind}/"+k,"recess-"+kind,source(k),mode="derived",facts=facts,gaps=gaps,
                  links=[("from","post/"+k,"recorded vote"),("uses","prompt/"+k,"ordered fields"),
                         ("uses","recess/books/"+c["id"],"text identity"),
                         ("uses","recess/cut/"+c["id"],"first early agreement")])
    for r in t["rounds"]:
        pact_review.record_bargain(h,c,r,events,source,ARM)
        pact_review.follow(h,c,r,source,ARM)


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"recess/v1,{recess.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong Recess source")
    h,data,previous = prior.reconstruct(parent,*before)
    cases,events = data["cases"],data["events"]
    p,table = board_review.schedule(lines[2:-1],18,previous,recess.SEED,Schedule)
    extra = {}
    for k,(_,row) in table.items():
        extra[k] = row[-2:]
        del row[-2:]
        require(p.posts[k].turn.stage==BALLOT or extra[k]==["-","-"],"unexpected comparisons")
    digest = pin(raw)

    def source(k):
        return f"recess.csv:{table[k][0]}#{digest}"

    parent_digest = pin(parent)
    for i in previous.active:
        eligible(h,cases[i],p,i,parent_digest)
    for j,i in enumerate(p.active):
        cases[i][ARM] = debate(cases[i],p,i,j)
    pairs.posts(h,cases,events,p,table,source,recess)
    for i in p.active:
        assess(h,cases[i],events,p,i,source,table,*extra[cases[i][ARM]["final"]])
    require(all("same" in events[k] or row[-1]=="-" for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,recess=h.revision,recessSeed=p.seed),p


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def compact(data):
    cases,events = [],{}
    for c in data["cases"]:
        t = c.get(ARM)
        if not t:
            continue
        first = t["audits"]["marks"]["critic"][0]
        keys = c["events"][c["events"].index(first):]
        cases.append(dict(id=c["id"],room=c["room"],events=keys,recess=t))
        for k in [t["origin"],t["terminal"],*(t["prior"][s] for s in PREVIOUS),*keys]:
            events[k] = data["events"][k]
    return dict(cases=cases,events=events,recess=data[ARM],
                startStory=989 if any(c["id"]=="story-0989" for c in cases) else int(cases[0]["id"][-4:]))


def write_page(path,study):
    from replay import viewer_chunks
    with path.open("x",encoding="utf-8") as out:
        out.writelines(viewer_chunks(study,template="recess.html",marker="__RECESS_DATA__"))

if __name__=="__main__":
    args,paths = treaty.arguments(recess.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"recess",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"recess.csv").write_bytes(raw)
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
