"""Reopen a paired question or change the evidence and stopping rules offline."""
from collections import Counter
from functools import lru_cache
from itertools import product
from urllib.parse import parse_qsl

import duet
from itl_inference import decode, encode, require
from paired_question import Workshop
import pact
from pact_review import DESIGN, FACTORS
from recount_question import CAP, KEEP, POLL, revisions

DISPLAY = ("chosen",*pact.ARMS)
FILTERS = ("","shift","unstable","split","unknown","both","loss","miss","gap","veto")


def path(t,events,display,keep,poll,cap):
    if display!="chosen" and t["shown"]!=display:
        # Only one pair of answers reached the other worker.
        return dict(status="display",rounds=0,book=None,unsupported=t["opening"][2:4])
    return revisions(t,events,keep,poll,cap,pact.ARM)


def replay(data,display="chosen",keep="majority",poll="staged",cap=CAP[-1]):
    require(display in DISPLAY and keep in KEEP and poll in POLL and
            type(cap) is int and cap in CAP,"unknown Pact policy")
    stories = [dict(story=c["id"],**path(c["pact"],data["events"],display,keep,poll,cap))
               for c in data["cases"] if "pact" in c]
    counts = Counter(r["status"] for r in stories)
    summary = dict(display=display,keep=keep,poll=poll,cap=cap,crews=len(stories),
                   retained=counts["same"],stopped={s:counts[s] for s in
                     ("display","start","vote","continue","selection")})
    return dict(revision=data["pact"],selected=summary,stories=stories)


def compare(data):
    return [replay(data,*policy)["selected"] for policy in product(DISPLAY,KEEP,POLL,CAP)]


def selection(shown="",texts="",room=""):
    require(shown in ("",*pact.ARMS) and texts in ("","same","diff") and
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
    return ["post/"+c["pact"]["prior"][s] for c in data["cases"] if c["id"] in stories
            for s in ("base","ask","defend","terms","edit")]


class Reader(Workshop):
    def __init__(self):
        super().__init__("pact",DESIGN,None,{},duet.SLOTS,sources=sources)

    def reports(self,h,query):
        watch = h.watch_patterns(**query)
        loss = h.watch_patterns(**dict(query,where=dict(query["where"],loss=True)))
        return watch,watch.crossed(FACTORS,bounds="KEEP"),loss.interaction(FACTORS,"display","peer",bounds="KEEP")

    def inspect(self,h,data,fragment):
        require(type(fragment) is str and len(fragment)<=1024 and fragment.startswith("#"),"invalid view")
        pairs = parse_qsl(fragment[1:],keep_blank_values=True,strict_parsing=True,max_num_fields=11)
        p = dict(pairs)
        required = {"pact1","story","turn","shown","room","texts","filter"}
        rules = {"display","keep","poll","cap"}
        require(len(p)==len(pairs) and set(p) in (required,required|rules)
                and p["pact1"]==h.revision==data["pact"] and p["filter"] in FILTERS,
                "wrong view or revision")
        story,turn = p["story"],p["turn"]
        case = next((c for c in data["cases"] if c["id"]==story),None)
        require(case and "pact" in case,"unknown story")
        t = case["pact"]
        prior = [t["prior"][s] for s in ("base","ask","defend","terms","edit")]
        start = case["events"].index(t["audits"]["plain"]["critic"][0])
        require(turn in prior or turn in case["events"][start:],"turn outside story")
        query = selection(p["shown"],p["texts"],p["room"])
        watch,answers,loss = self.reports(h,query)
        details = watch.case(dict(story=story))
        i = int(story.removeprefix("story-"))-1
        rounds = [r for r in t["rounds"] if turn in r.values()]
        result = dict(story=story,turn=turn,query=query,answers=answers,loss=loss,
                    in_scope=details is not None,case=details,example_filter=p["filter"],
                    input=h["prompt/"+turn],post=h["post/"+turn],
                    card=h["post/"+pact.card(i)],prior=[h["post/"+k] for k in prior],
                    readings=[h["pact/reading/"+k] for arm in pact.ARMS for peer in pact.PEERS
                              for k in t["audits"][arm][peer]],
                    handed=[h["pact/reading/"+k] for k in t["opening"][:2]],
                    bargains=[h["pact/bargain/"+r["edit"]] for r in rounds],
                    outcomes=[h["pact/outcome/"+r["edit"]] for r in rounds])

        cap = p.get("cap","7")
        require(cap in map(str,CAP),"unknown round limit")
        policy = p.get("display","chosen"),p.get("keep","majority"),p.get("poll","staged"),int(cap)
        # Example filters navigate within the scope. A cited story may
        # be outside the current scope and still have a supported path.
        result.update(policy=self.scenario(data,query,policy),path=path(t,data["events"],*policy))
        return result

    def scenario(self,data,query,policy):
        where = query["where"]

        def included(c):
            t = c["pact"]
            facts = dict(room=c["room"],shown=t["shown"],
                         identical=data["events"][t["prior"]["edit"]]["check"]["identical"])
            return all(facts[k]==v for k,v in where.items())

        cases = [c for c in data["cases"] if "pact" in c and included(c)]
        return replay(dict(data,cases=cases),*policy)["selected"]

    def explain(self,engine,data,views,result):
        triples = [(k["id"],v["card"]["id"],v["input"]["id"]) for v in views for k in v["prior"]]
        result["routes"] = engine.bypass(triples,witnesses=True,exclude_labels=["dispatch control"])


answer = Reader().answer


def answers(h,data,questions):
    """Reuse repeated scopes in a batch. Each result is an independent snapshot."""
    revision = h.revision

    @lru_cache(maxsize=8)
    def scope(raw):
        watch,answers,loss = Reader().reports(h,decode(raw))
        return watch,encode(answers),encode(loss)

    @lru_cache(maxsize=32)
    def scenario(raw,policy):
        return encode(Reader().scenario(data,decode(raw),policy))

    class Batch(Reader):
        def scenario(self,data,query,policy):
            return decode(scenario(encode(query),policy))

        def reports(self,h,query):
            watch,answers,loss = scope(encode(query))
            return watch,decode(answers),decode(loss)

    reader = Batch()
    for raw in questions:
        require(h.revision==revision,"history changed during review")
        yield reader.answer(h,data,raw)
