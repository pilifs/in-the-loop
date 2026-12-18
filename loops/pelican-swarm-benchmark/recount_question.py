"""Reopen a paired question or change the evidence and stopping rules offline."""
from collections import Counter
from itertools import product
from urllib.parse import parse_qsl

import duet
from itl_inference import require
from paired_question import Workshop
import recount
from recount_review import DESIGN, FACTORS

ACCESS = ("chosen","always","never")
MEMO = ("chosen",*recount.ARMS)
KEEP = ("majority","unanimous","single")
POLL = ("staged","either","both")
CAP = tuple(range(4,recount.LIMIT+1))
FILTERS = ("","exact","miss","unstable","unknown","minority","open","skip")


def path(t,events,memo,access,keep,poll,cap):
    """Stop before the first new input. Both peers may need fresh replies."""
    def stop(status,n,book,keys):
        return dict(status=status,rounds=n,book=book,unsupported=keys)

    opening = t["opening"]
    if memo!="chosen" and t["shown"]!=memo:
        return stop("memo",0,None,opening[:2])
    changed = [reply for request,reply in zip(opening[:2],opening[2:4],strict=True)
               if access!="chosen" and (events[request]["code"]=="OPEN")!=(access=="always")]
    if changed:
        return stop("access",0,None,changed)
    return revisions(t,events,keep,poll,cap,recount.ARM)


def revisions(t,events,keep,poll,cap,workflow):
    """Replay the three votes, continuation polls and ballot in any Recount workshop."""
    def stop(status,n,book,keys):
        return dict(status=status,rounds=n,book=book,unsupported=keys)

    def code(k):
        return events[k]["code"]

    def retained(keys):
        return sum(code(k)=="KEEP" for k in keys)>={"majority":2,"unanimous":3,"single":1}[keep]

    votes = t["opening"][-3:]
    brief = retained(votes)
    if brief!=(sum(code(k)=="KEEP" for k in votes)>=2):
        return stop("start",0,t["before"]["books"][0 if brief else 1],[t["rounds"][0]["ask"]])
    for r in t["rounds"]:
        n = r["n"]
        keep_old = retained([r[k] for k in ("left","right","chair")])
        if keep_old!=r["kept"]:
            return stop("vote",n,r["base"] if keep_old else r["edit"],[r["critic"],r["defender"]])
        needed = 0 if n<4 else {"staged":recount.threshold(n),"both":2,"either":1}[poll]
        again = n<cap and sum(code(r[k])=="MORE" for k in ("critic","defender"))>=needed
        if again!=r["again"]:
            # An earlier submission changes ballot controls even on identical text.
            if again:
                i = int(r["ask"].split("-")[-1])
                return stop("continue",n,r["last"],[recount.key(workflow,"ask",n+1,i)])
            return stop("selection",n,r["last"],[t["final"]])
    return dict(**stop("same",len(t["rounds"]),t["rounds"][-1]["last"],[]),
                chosen=t["last"],ruling=t["ruling"])


def replay(data,memo="chosen",access="chosen",keep="majority",poll="staged",cap=recount.LIMIT):
    require(memo in MEMO and access in ACCESS and keep in KEEP and poll in POLL and
            type(cap) is int and cap in CAP,"unknown Recount policy")
    stories = [dict(story=c["id"],**path(c["recount"],data["events"],memo,access,keep,poll,cap))
               for c in data["cases"] if "recount" in c]
    counts = Counter(r["status"] for r in stories)
    summary = dict(memo=memo,access=access,keep=keep,poll=poll,cap=cap,crews=len(stories),
                   retained=counts["same"],stopped={s:counts[s] for s in
                     ("memo","access","start","vote","continue","selection")})
    return dict(revision=data["recount"],selected=summary,stories=stories)


def compare(data):
    return [replay(data,*policy)["selected"] for policy in product(MEMO,ACCESS,KEEP,POLL,CAP)]


def selection(shown="",texts="",room=""):
    require(shown in ("",*recount.ARMS) and texts in ("","same","diff") and
            room in ("",*map(str,range(1,11))),"unknown report filter")
    where = {}
    if shown:
        where["shown"] = shown
    if texts:
        where["identical"] = texts=="same"
    if room:
        where["room"] = int(room)
    return dict(DESIGN,where=where)


def sources(data,views):
    stories = {v["story"] for v in views}
    return ["post/"+k for c in data["cases"] if c["id"] in stories for k in c["recount"]["before"]["reads"]]


class Reader(Workshop):
    def inspect(self,h,data,fragment):
        require(type(fragment) is str and len(fragment)<=1024 and fragment.startswith("#"),"invalid view")
        pairs = parse_qsl(fragment[1:],keep_blank_values=True,strict_parsing=True,max_num_fields=7)
        p = dict(pairs)
        require(set(p)=={"recount1","story","turn","shown","room","texts","filter"}
                and p["recount1"]==h.revision==data["recount"] and p["filter"] in FILTERS,
                "wrong view or revision")
        story,turn = p["story"],p["turn"]
        case = next((c for c in data["cases"] if c["id"]==story),None)
        require(case and "recount" in case,"unknown story")
        t = case["recount"]
        require(turn in t["before"]["books"] or turn in t["before"]["reads"] or
                turn in case["events"][case["events"].index(t["audits"]["raw"][0]):],"turn outside story")
        query = selection(p["shown"],p["texts"],p["room"])
        watch = h.watch_patterns(**query)
        details = watch.case(dict(story=story))
        report = t["audits"][t["shown"]][0]
        card = h["post/tallycard-"+str(int(story.removeprefix("story-"))-1)]
        return dict(story=story,turn=turn,query=query,counts=watch.crossed(FACTORS),
                    exact=h.watch_patterns(**dict(query,measure="exact")).directions(),
                    in_scope=details is not None,case=details,example_filter=p["filter"],
                    input=h["prompt/"+turn],post=h["post/"+turn],card=card,
                    handed=h["post/"+report],recount=h["post/"+t["opening"][5]])

    def explain(self,engine,data,views,result):
        cases = {c["id"]:c["recount"] for c in data["cases"] if "recount" in c}
        triples = []
        for v in views:
            t = cases[v["story"]]
            memo = t["audits"][t["shown"]][0]
            triples.extend(("post/"+k,"post/"+memo,v["input"]["id"]) for k in t["before"]["reads"])
        result["routes"] = engine.bypass(triples,witnesses=True,exclude_labels=["dispatch control"])


answer = Reader("recount",DESIGN,None,{},duet.SLOTS,sources=sources).answer
