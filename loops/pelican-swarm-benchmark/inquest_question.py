"""Reopen a paired question or change the evidence and stopping rules offline."""
from collections import Counter
from functools import lru_cache
from itertools import product
from urllib.parse import parse_qsl

import duet
from itl_inference import decode, encode, require
from paired_question import Workshop
import inquest
from inquest_review import DESIGN, FACTORS
from recount_question import CAP, KEEP, POLL, revisions

DISPLAY = ("chosen",*inquest.ARMS)
FILTERS = ("","exact","miss","unstable","unknown","minority","conflict","overlap","overlooked")


def path(t,events,display,keep,poll,cap):
    if display!="chosen" and t["shown"]!=display:
        # Only one pair of answers reached the other worker.
        return dict(status="display",rounds=0,book=None,unsupported=t["opening"][2:4])
    return revisions(t,events,keep,poll,cap,inquest.ARM)


def replay(data,display="chosen",keep="majority",poll="staged",cap=CAP[-1]):
    require(display in DISPLAY and keep in KEEP and poll in POLL and
            type(cap) is int and cap in CAP,"unknown Inquest policy")
    stories = [dict(story=c["id"],**path(c["inquest"],data["events"],display,keep,poll,cap))
               for c in data["cases"] if "inquest" in c]
    counts = Counter(r["status"] for r in stories)
    summary = dict(display=display,keep=keep,poll=poll,cap=cap,crews=len(stories),
                   retained=counts["same"],stopped={s:counts[s] for s in
                     ("display","start","vote","continue","selection")})
    return dict(revision=data["inquest"],selected=summary,stories=stories)


def compare(data):
    return [replay(data,*policy)["selected"] for policy in product(DISPLAY,KEEP,POLL,CAP)]


def selection(shown="",texts="",room=""):
    require(shown in ("",*inquest.ARMS) and texts in ("","same","diff") and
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
    return ["post/"+k for c in data["cases"] if c["id"] in stories for k in c["inquest"]["before"]["reads"]]


class Reader(Workshop):
    def __init__(self):
        super().__init__("inquest",DESIGN,None,{},duet.SLOTS,sources=sources)

    def reports(self,h,query):
        watch = h.watch_patterns(**query)
        other = h.watch_patterns(**dict(query,measure="exact"))
        return watch,watch.crossed(FACTORS),other.crossed(FACTORS,bounds=True)

    def inspect(self,h,data,fragment):
        require(type(fragment) is str and len(fragment)<=1024 and fragment.startswith("#"),"invalid view")
        pairs = parse_qsl(fragment[1:],keep_blank_values=True,strict_parsing=True,max_num_fields=7)
        p = dict(pairs)
        require(set(p)=={"inquest1","story","turn","shown","room","texts","filter"}
                and p["inquest1"]==h.revision==data["inquest"] and p["filter"] in FILTERS,
                "wrong view or revision")
        story,turn = p["story"],p["turn"]
        case = next((c for c in data["cases"] if c["id"]==story),None)
        require(case and "inquest" in case,"unknown story")
        t = case["inquest"]
        require(turn in t["before"]["books"] or turn in t["before"]["reads"] or turn==t["memo"] or turn in t["prior"] or
                turn in case["events"][case["events"].index(t["lookups"]["critic"]):],"turn outside story")
        query = selection(p["shown"],p["texts"],p["room"])
        watch,answers,exact = self.reports(h,query)
        details = watch.case(dict(story=story))
        i = int(story.removeprefix("story-"))-1
        return dict(story=story,turn=turn,query=query,answers=answers,exact=exact,
                    in_scope=details is not None,case=details,example_filter=p["filter"],
                    input=h["prompt/"+turn],post=h["post/"+turn],card=h[f"post/tallycard-{i}"],
                    total=h[f"post/verifiedtotal-{i}"],memo=h["post/"+t["memo"]],
                    original=[h["duet/read/"+k] for k in t["before"]["reads"]],
                    lookups=[h["post/"+t["lookups"][peer]] for peer in inquest.PEERS],
                    handed=[h["inquest/reading/"+k] for k in t["opening"][:2]])

    def explain(self,engine,data,views,result):
        triples = []
        for v in views:
            i = int(v["story"][-4:])-1
            for peer,request in zip(inquest.PEERS,v["lookups"],strict=True):
                n = request["facts"]["code"]
                if n in inquest.POSITIONS:
                    triples.append((f"post/duetbefore{n}-{i}","post/"+inquest.checked(i,peer),v["input"]["id"]))
        if triples:
            result["routes"] = engine.bypass(triples,witnesses=True,exclude_labels=["dispatch control"])


answer = Reader().answer


def answers(h,data,questions):
    """Reuse repeated scopes in a batch. Each result is an independent snapshot."""
    revision = h.revision

    @lru_cache(maxsize=8)
    def scope(raw):
        watch,answers,exact = Reader().reports(h,decode(raw))
        return watch,encode(answers),encode(exact)

    class Batch(Reader):
        def reports(self,h,query):
            watch,answers,exact = scope(encode(query))
            return watch,decode(answers),decode(exact)

    reader = Batch()
    for raw in questions:
        require(h.revision==revision,"history changed during review")
        yield reader.answer(h,data,raw)
