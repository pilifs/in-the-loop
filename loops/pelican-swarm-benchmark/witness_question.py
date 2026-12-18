"""Reopen a paired question or change the evidence and stopping rules offline."""
from collections import Counter
from functools import lru_cache
from itertools import product
from urllib.parse import parse_qsl

import duet
from itl_inference import decode, encode, require
from paired_question import Workshop
import witness
from witness_review import DESIGN, FACTORS
from recount_question import CAP, KEEP, POLL, revisions

TIMING = ("chosen",*witness.ARMS)
FILTERS = ("","exact","miss","swap","unstable","unknown","fixed","lost","minority")


def path(t,events,timing,keep,poll,cap):
    if timing!="chosen" and t["shown"]!=timing:
        # Both initial pairs were observed. Only one reached the author.
        return dict(status="timing",rounds=0,book=None,unsupported=[t["opening"][2]])
    return revisions(t,events,keep,poll,cap,witness.ARM)


def replay(data,timing="chosen",keep="majority",poll="staged",cap=CAP[-1]):
    require(timing in TIMING and keep in KEEP and poll in POLL and
            type(cap) is int and cap in CAP,"unknown Witness policy")
    stories = [dict(story=c["id"],**path(c["witness"],data["events"],timing,keep,poll,cap))
               for c in data["cases"] if "witness" in c]
    counts = Counter(r["status"] for r in stories)
    summary = dict(timing=timing,keep=keep,poll=poll,cap=cap,crews=len(stories),
                   retained=counts["same"],stopped={s:counts[s] for s in
                     ("timing","start","vote","continue","selection")})
    return dict(revision=data["witness"],selected=summary,stories=stories)


def compare(data):
    return [replay(data,*policy)["selected"] for policy in product(TIMING,KEEP,POLL,CAP)]


def selection(shown="",texts="",room=""):
    require(shown in ("",*witness.ARMS) and texts in ("","same","diff") and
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
    return ["post/"+k for c in data["cases"] if c["id"] in stories for k in c["witness"]["before"]["reads"]]


class Reader(Workshop):
    def __init__(self):
        super().__init__("witness",DESIGN,None,{},duet.SLOTS,sources=sources)

    def reports(self,h,query):
        watch = h.watch_patterns(**query)
        other = h.watch_patterns(**dict(query,measure="exact"))
        return watch,watch.crossed(FACTORS),other.crossed(FACTORS)

    def inspect(self,h,data,fragment):
        require(type(fragment) is str and len(fragment)<=1024 and fragment.startswith("#"),"invalid view")
        pairs = parse_qsl(fragment[1:],keep_blank_values=True,strict_parsing=True,max_num_fields=7)
        p = dict(pairs)
        require(set(p)=={"witness1","story","turn","shown","room","texts","filter"}
                and p["witness1"]==h.revision==data["witness"] and p["filter"] in FILTERS,
                "wrong view or revision")
        story,turn = p["story"],p["turn"]
        case = next((c for c in data["cases"] if c["id"]==story),None)
        require(case and "witness" in case,"unknown story")
        t = case["witness"]
        require(turn in t["before"]["books"] or turn in t["before"]["reads"] or turn==t["memo"] or
                turn in case["events"][case["events"].index(t["audits"]["early"]["critic"][0]):],"turn outside story")
        query = selection(p["shown"],p["texts"],p["room"])
        watch,labels,exact = self.reports(h,query)
        details = watch.case(dict(story=story))
        i = int(story.removeprefix("story-"))-1
        return dict(story=story,turn=turn,query=query,labels=labels,exact=exact,
                    in_scope=details is not None,case=details,example_filter=p["filter"],
                    input=h["prompt/"+turn],post=h["post/"+turn],card=h[f"post/tallycard-{i}"],
                    total=h[f"post/verifiedtotal-{i}"],memo=h["post/"+t["memo"]],
                    exchange=[h["witness/report/"+t["opening"][j]] for j in (0,1,3,4,5)])

    def explain(self,engine,data,views,result):
        triples = [(src,v["total"]["id"],v["input"]["id"]) for v in views
                   for _,src,_ in v["card"]["links"] if src.startswith("post/")]
        result["routes"] = engine.bypass(triples,witnesses=True,exclude_labels=["dispatch control"])


answer = Reader().answer


def answers(h,data,questions):
    """Reuse repeated scopes in a batch. Each result is an independent snapshot."""
    revision = h.revision

    @lru_cache(maxsize=8)
    def scope(raw):
        watch,labels,exact = Reader().reports(h,decode(raw))
        return watch,encode(labels),encode(exact)

    class Batch(Reader):
        def reports(self,h,query):
            watch,labels,exact = scope(encode(query))
            return watch,decode(labels),decode(exact)

    reader = Batch()
    for raw in questions:
        require(h.revision==revision,"history changed during review")
        yield reader.answer(h,data,raw)
