"""Reconstruct three juries from a public table or verify private input bytes."""
from time import perf_counter

import board_review
import charter_review
import exchange_review as audit
import pact_review
import paired_review as pairs
import production
import quorum_review
import quorum_scenes as scenes
import reserve
import room_review
from reserve import ARMS, ARM, BALLOT, OPENING, PEERS, branch
import rivals_review as prior
import treaty
from itl_inference import pin, require

HEADER, PREVIOUS = prior.HEADER+",comparisons",prior.PREVIOUS
DESIGN = dict(prior.DESIGN,kind="reserve-draft",measure="both")


def repeats(p,i):
    for a in ARMS:
        yield a,"read",[branch(a,s,i) for s in ("one","two")]


def books(p,i):
    return [*prior.books(p.parent,i)[:9],
            *(p.proposals[ARM,n,i] for n in range(1,p.rounds[ARM,i]+1))]


class Schedule(quorum_review.Schedule,reserve.Reserve):
    """Verify all wave barriers while visiting debate paths in seed order."""


class Source(prior.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        self.control = {(i,s):self.initial[reserve.key("rivals",s,0,i)]
                        for i in p.active for s in OPENING[:2]}
        return p


def compare_card(old,new):
    """One bounded substitution only. Do not erase the original difference."""
    if old.card==new.card:
        return "identical"
    a,b = (f"{r.contract['credits']} credits".encode() for r in (old,new))
    require(old.card.count(a)==1 and old.card.replace(a,b)==new.card,"unexpected assignment change")
    return "credits"


class Review(pairs.Lanes,quorum_review.Review):
    workflow, start, scheduler, predecessor = ARM,13,reserve,Source
    form = staticmethod(reserve.form)

    def check(self):
        p = self.verify_lanes(Schedule,repeats)
        compare_card(self.parent,self)
        prefix = production.RULES.encode()
        for i in p.active:
            for s in OPENING[:2]:
                k = branch("plain",s,i)
                first = p.answers[k].id.rsplit("-",1)[0]+"-1"
                raw = (self.directory/"calls"/(first+".in")).read_bytes()
                require(pin(raw)==self.initial[k] and raw.startswith(prefix+self.card),
                        "different checked challenge")
                baseline = prefix+self.parent.card+raw[len(prefix+self.card):]
                require(pin(baseline)==self.parent.control[i,s],"different challenge beyond assignment")
            for a,_,reads in repeats(p,i):
                for b,_,other in repeats(p,i):
                    equal = p.answers[p.books[a,i][1]].value==p.answers[p.books[b,i][1]].value
                    require(equal==(self.initial[reads[0]]==self.initial[other[0]]),
                            "blind reading differs from manuscript identity")
        return p

    def table(self):
        p = self.plan
        labels = {f"{BALLOT}-{j}":[scenes.project(p.answers[k].value for k in books(p,i))]
                  for j,i in enumerate(p.active)}
        for j,i in enumerate(p.active):
            labels[f"{BALLOT}-{j}"].append("+".join(pairs.local_identities(self,keys) for _,keys in groups(i)))
        for k in p.posts:
            labels.setdefault(k,["-","-"])
        raw = pairs.table(self,HEADER,BALLOT,books,repeats,labels)
        return raw.replace(b"\n",b","+compare_card(self.parent,self).encode()+b"\n",1)


def tables():
    return [(audit.ROOT/"rivals-study/rivals.csv").read_bytes(),*prior.tables()]


def debate(c,p,i,j):
    old = c["rivals"]
    branches = {}
    for a,_,reads in repeats(p,i):
        nominees = p.nominations[a,i]
        branches[a] = dict(books=nominees,opening=nominees+[branch(a,s,i) for s in OPENING],
                           invites=p.invites[a,i],start=p.books[a,i][1],reads=reads)
    chosen = branches[p.shown[i]]
    ruling = f"reserveruling-{i}"
    rounds = [dict(charter_review.round_info(p,ARM,n,i),
                   **{s:reserve.key(ARM,s,n,i) for s in ("pledge","counter","challenge","answer")})
              for n in range(1,p.rounds[ARM,i]+1)]
    return dict(before=dict(books=chosen["books"]),prior=old["prior"],audits=old["audits"],
                priority=old["shown"],control=dict(opening=old["opening"],start=old["start"]),
                original=p.original[i],shown=p.shown[i],branches=branches,
                start=chosen["start"],opening=chosen["opening"],rounds=rounds,order=p.orders[i],
                final=f"{BALLOT}-{j}",pick=p.picks[i],last=p.last[i],supervisor=ruling,ruling=p.posts[ruling].code)


def groups(i):
    for s in OPENING:
        yield s,[branch(a,s,i) for a in ARMS]
    yield "blind",[branch(a,s,i) for a in ARMS for s in ("one","two")]


def compare_openings(h,c,events,i,labels,source):
    """Keep equality local to one role and step. No attribution to a private choice."""
    t = c[ARM]
    for (step,keys),label in zip(groups(i),labels.split("+"),strict=True):
        parts = pairs.checked_identities(events,keys,label)
        blind = step=="blind"
        if blind:
            names = [t["ids"][t["branches"][a]["start"]] for a in ARMS for _ in range(2)]
            require(room_review.identities(names)==label[:len(keys)],"unexpected blind identity")
        for j,k in enumerate(keys):
            a = ARMS[j//2 if blind else j]
            b = t["branches"][a]
            values = parts[k]
            if blind and j%2:
                require(all((values[f]==parts[keys[j-1]][f])==events[k]["same"][f] for f in pairs.FIELDS),
                        "different blind pair")
            events[k]["comparison"] = dict(step=step,**values)
            h.add("reserve/turn/"+k,"reserve-turn",source(t["final"]),mode="derived",
                  facts=dict(story=c["id"],step=step,arm=a,slot=j,**values),
                  links=[("uses","prompt/"+k,"prepared request"),("from","post/"+k,"response"),
                         ("uses",f"reserve/{k}/{events[k]['attempts']}","selected attempt")],
                  gaps=dict(text="local equality labels only"))
            if not blind:
                for prior_arm in ARMS[:j]:
                    other = branch(prior_arm,step,i)
                    x,y = events[k],events[other]
                    same = all(events[u]["comparison"][f]==events[v]["comparison"][f]
                               for u,v in zip(x["parents"][8:],y["parents"][8:],strict=True)
                               for f in ("choice","reason"))
                    same_books = b["books"]==t["branches"][prior_arm]["books"]
                    same_texts = [t["ids"][v] for v in b["books"]]==[
                        t["ids"][v] for v in t["branches"][prior_arm]["books"]]
                    # Distinct submissions with identical text can still have different reasons.
                    if same_books or not same or not same_texts:
                        require((values["initial"]==parts[other]["initial"])==(same_books and same),
                                "opening changed independently of supplied replies")


def assess(h,c,events,p,i,source,table,labels):
    t = c[ARM]
    keys = books(p,i)
    identical = pairs.identities(h,c,events,source,table,keys,ARM,"rivals")
    t["scenes"] = scenes.check(keys,labels,t["ids"],events,p.previous)
    for k in keys[:9]:
        require(all(t[field][k]==c["rivals"][field][k] for field in ("ids","scenes")),
                "different historical manuscript")
    h.add("reserve/spreads/"+c["id"],"spread-comparison",source(t["final"]),mode="derived",
          facts=dict(story=c["id"],books=keys,labels=labels),
          links=[("from","post/"+k,"words per spread") for k in keys],
          gaps=dict(text="private words compared within each position"))
    shared = dict(story=c["id"],room=c["room"],shown=t["shown"],identical=identical)
    for a,_,reads in repeats(p,i):
        b = t["branches"][a]
        same = pairs.equality(table,reads,events)
        require(same["initial"],"different repeated reading")
        for k in reads:
            code = events[k]["code"]
            h.add("reserve/read/"+k,"reserve-read",source(k),mode="derived",
                  facts=dict(**shared,arm=a,book=b["start"],input=same["input"],
                             **({} if code=="?" else dict(yes=code=="YES"))),
                  gaps=dict(yes="unclear reading") if code=="?" else {},
                  links=[("from","post/"+k,"anonymous reading"),
                         ("uses","prompt/"+k,"objection and winning manuscript")])
    for k in keys[1:9]:
        old = h["rivals/draft/"+k]
        facts = dict(old["facts"],**shared)
        links = [("from",old["id"],"original comparison")]
        for a,b in t["branches"].items():
            offer = next((v for v in b["invites"].values() if k==v["offer"]),None)
            facts[a] = k in b["books"]
            facts[a+"_winner"] = k==b["start"]
            if offer:
                decision = offer["decision"]
                facts.update(offer=a,opened=bool(decision))
                links.append(("uses","post/"+offer["request"],"private request"))
                if decision:
                    links.append(("uses","post/"+decision,"private decision"))
            links.extend([("uses","prompt/"+b["opening"][2],a+" pair"),
                          ("uses","prompt/"+b["reads"][0],a+" winner")])
        h.add("reserve/draft/"+k,"reserve-draft",source(t["final"]),mode="derived",
              facts=facts,gaps=old["gaps"],links=links+[("uses","reserve/books/"+c["id"],"text identity")])
    for r in t["rounds"]:
        pact_review.record_bargain(h,c,r,events,source,ARM)
        pact_review.follow(h,c,r,source,ARM)


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    card = lines[0].split(",")[-1]
    require(card in ("identical","credits") and
            lines[:2]==[f"reserve/v1,{reserve.SEED},{pin(parent)},{card}",HEADER] and lines[-1]=="",
            "wrong Reserve source")
    h,data,previous = prior.reconstruct(parent,*before)
    cases,events = data["cases"],data["events"]
    p,table = board_review.schedule(lines[2:-1],18,previous,reserve.SEED,Schedule)
    comparisons = {k:row.pop() for k,(_,row) in table.items()}
    require(all(v=="-" for k,v in comparisons.items() if p.posts[k].turn.stage!=BALLOT),
            "unexpected vote comparisons")
    labels = {k:row.pop() for k,(_,row) in table.items()}
    require(all(v=="-" for k,v in labels.items() if p.posts[k].turn.stage!=reserve.BALLOT),
            "unexpected spread labels")
    digest = pin(raw)

    def source(k):
        return f"reserve.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        cases[i]["reserve"] = debate(cases[i],p,i,j)
    pairs.posts(h,cases,events,p,table,source,reserve)
    for i in p.active:
        t = cases[i][ARM]
        t["control"]["card"] = card
        for s in OPENING[:2]:
            new = events[branch("plain",s,i)]
            old = events[reserve.key("rivals",s,0,i)]
            require(all(new[f]==old[f] for f in ("task","bytes","agent","parents","fields")),
                    "different Plain challenge")
            h.add("reserve/control/"+new["id"],"reserve-control",source(new["id"]),mode="derived",
                  facts=dict(story=cases[i]["id"],assignment=card,same_input=card=="identical"),
                  gaps=dict(raw="private initial requests"),
                  links=[("from","prompt/"+k,"initial challenge") for k in (old["id"],new["id"])])
        assess(h,cases[i],events,p,i,source,table,labels[t["final"]])
        compare_openings(h,cases[i],events,i,comparisons[t["final"]],source)
    require(all("same" in events[k] or row[-1]=="-" for k,(_,row) in table.items()),
            "unexpected comparison")
    return h,dict(data,reserve=h.revision,reserveSeed=p.seed),p


def decode_rows(raw,*before):
    return reconstruct(raw,*before)[:2]


def compact(data):
    cases,events = [],{}
    for c in data["cases"]:
        t = c.get("reserve")
        if not t:
            continue
        fresh = c["events"].index(t["branches"]["repeat"]["invites"]["critic"]["request"])
        keys = [k for role in t["audits"].values() for pair in role.values() for k in pair]
        keys += t["control"]["opening"][2:]+c["events"][fresh:]
        cases.append(dict(id=c["id"],room=c["room"],events=keys,reserve=t))
        for k in [*(t["prior"][s] for s in PREVIOUS),*keys]:
            events[k] = data["events"][k]
    return dict(cases=cases,events=events,reserve=data["reserve"],
                startStory=86 if any(c["id"]=="story-0086" for c in cases) else int(cases[0]["id"][-4:]))


def write_page(path,study):
    from replay import viewer_chunks
    with path.open("x",encoding="utf-8") as out:
        out.writelines(viewer_chunks(study,template="reserve.html",marker="__RESERVE_DATA__"))


if __name__=="__main__":
    args,paths = treaty.arguments(reserve.PARENTS)
    require(args.out and not args.out.resolve().is_relative_to(audit.ROOT.parents[1]),"use private scratch")
    start = perf_counter()
    r = Review(args.root/"reserve",args.pin,*paths)
    p = r.check()
    raw = r.table()
    args.out.mkdir(mode=0o700)
    (args.out/"reserve.csv").write_bytes(raw)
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
