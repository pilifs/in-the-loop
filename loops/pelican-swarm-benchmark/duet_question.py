"""Check a saved Duet question and replay alternative worker handoffs."""
from collections import Counter
from itertools import product
from urllib.parse import parse_qsl

import duet
from duet_review import DESIGN, WHEN
from paired_question import Workshop
from itl_inference import require

ACCESS = ("chosen","always","never")
KEEP = ("majority","unanimous","single")
POLL = ("either","both")
CAP = (1,2,3,4)


def path(t,events,access,keep,poll,cap):
    """Follow observed posts until the first different decision input on each route."""
    def retain(keys):
        return sum(events[k]["code"]=="KEEP" for k in keys)>={"majority":2,"unanimous":3,"single":1}[keep]

    def stop(status,n,book,keys):
        return dict(status=status,rounds=n,book=book,unsupported=keys)

    votes = t["opening"][-3:]
    initial = retain(votes)
    if initial!=(sum(events[k]["code"]=="KEEP" for k in votes)>=2):
        # The first lookup sees the opening argument and votes even when
        # the rule changes. The first critic gets the selected manuscript.
        return stop("start",0,t["before"]["books"][0 if initial else 1],[t["rounds"][0]["ask"]])
    for r in t["rounds"]:
        n = r["n"]
        opened = events[r["lookup"]]["code"]=="OPEN"
        if access!="chosen" and opened!=(access=="always"):
            return stop("access",n-1,r["base"],[r["edit"]])
        veto = retain([r[k] for k in ("left","right","chair")])
        if veto!=r["kept"]:
            return stop("vote",n-1,r["base"] if veto else r["edit"],[r["critic"],r["defender"]])
        requests = sum(events[r[k]]["code"]=="MORE" for k in ("critic","defender"))
        again = n<cap and (n<3 or requests>=(1 if poll=="either" else 2))
        if not again:
            if r["again"]:
                # Different cutoff and controls even when two entries happen
                # to have identical prose. Do not transfer the later ruling.
                return stop("selection",n,r["last"],[*t["after"]["reads"],t["final"]])
            return dict(**stop("same",n,r["last"],[]),chosen=t["last"],ruling=t["ruling"])
    raise ValueError("missing worker debate")


def replay(data,access="chosen",keep="majority",poll="either",cap=4):
    require(access in ACCESS and keep in KEEP and poll in POLL and type(cap) is int and cap in CAP,
            "unknown Duet policy")
    stories = [dict(story=c["id"],**path(c["duet"],data["events"],access,keep,poll,cap))
               for c in data["cases"] if "duet" in c]
    counts = Counter(r["status"] for r in stories)
    summary = dict(access=access,keep=keep,poll=poll,cap=cap,crews=len(stories),retained=counts["same"],
                   stopped={s:counts[s] for s in ("start","access","vote","selection")},
                   recorded_rounds=sum(r["rounds"] for r in stories))
    return dict(revision=data["duet"],selected=summary,stories=stories)


def compare(data):
    return [replay(data,*policy)["selected"] for policy in product(ACCESS,KEEP,POLL,CAP)]


def selection(when,texts="",room=""):
    require(when in WHEN and texts in ("","same","diff") and room in ("",*map(str,range(1,11))),
            "unknown reader filter")
    where = dict(when=when)
    if texts:
        where["identical"] = texts=="same"
    if room:
        where["room"] = int(room)
    return dict(DESIGN,where=where)


def sources(data,views):
    stories = {v["story"] for v in views}
    return ["post/"+k for c in data["cases"] if c["id"] in stories for k in c["duet"]["before"]["reads"]]


class Reader(Workshop):
    def inspect(self,h,data,fragment):
        require(type(fragment) is str and len(fragment)<=1024 and fragment.startswith("#"),"invalid view")
        pairs = parse_qsl(fragment[1:],keep_blank_values=True,strict_parsing=True,max_num_fields=8)
        p = dict(pairs)
        require(set(p)=={"duet1","story","turn","when","axis","room","texts","filter"}
                and p["duet1"]==h.revision and p["axis"] in duet.FACTORS
                and p["filter"] in ("","none","some","all","unknown"),"wrong view or revision")
        story,turn = p["story"],p["turn"]
        case = next((c for c in data["cases"] if c["id"]==story),None)
        require(case and "duet" in case,"unknown story")
        t = case["duet"]
        require(turn in t["before"]["books"] or turn in case["events"][case["events"].index(
                t["before"]["reads"][0]):],"turn outside story")
        query = selection(p["when"],p["texts"],p["room"])
        watch = h.watch_patterns(**query)
        result = watch.crossed(duet.FACTORS)
        details = watch.case(dict(story=story,when=p["when"]))
        return dict(story=story,turn=turn,query=query,counts=result,axis=p["axis"],
                    in_scope=details is not None,case=details,example_filter=p["filter"],
                    input=h["prompt/"+turn],post=h["post/"+turn])

    def explain(self,engine,data,views,result):
        cases = {c["id"]:c["duet"] for c in data["cases"] if "duet" in c}
        triples = []
        for v in views:
            t = cases[v["story"]]
            for k in t["before"]["reads"]:
                triples.append(("post/"+k,"post/"+t["opening"][-1],v["input"]["id"]))
        result["routes"] = engine.bypass(triples,witnesses=True,exclude_labels=["dispatch control"])


answer = Reader("duet",DESIGN,None,{},duet.SLOTS,sources=sources).answer
