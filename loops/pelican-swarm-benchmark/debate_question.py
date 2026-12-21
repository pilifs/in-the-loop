"""Reopen a paired question or change the evidence and stopping rules offline."""
from collections import Counter
from functools import lru_cache
from itertools import product
from urllib.parse import parse_qsl

import duet
from itl_inference import decode, encode, require
from paired_question import Workshop
from recount_question import CAP, KEEP, POLL, revisions


class Debate(Workshop):
    """Each workshop defines the opening evidence and measures on its selected slots."""
    def __init__(self,protocol,question,filters,previous,record,*,drafts=None):
        super().__init__(protocol.ARM,question,None,{},duet.SLOTS,sources=self.sources)
        self.arms,self.peers = protocol.ARMS,protocol.PEERS
        self.display = ("chosen",*self.arms)
        self.drafts = self.arms if drafts is None else drafts
        self.filters,self.previous,self.record = filters,previous,record

    def path(self,t,events,display,keep,poll,cap):
        if display!="chosen" and t["shown"]!=display:
            # Only one pair of contributions reached the other worker.
            return dict(status="display",rounds=0,book=None,unsupported=t["opening"][2:4])
        return revisions(t,events,keep,poll,cap,self.name)

    def replay(self,data,display="chosen",keep="majority",poll="staged",cap=CAP[-1]):
        require(display in self.display and keep in KEEP and poll in POLL and
                type(cap) is int and cap in CAP,"unknown debate policy")
        stories = [dict(story=c["id"],**self.path(c[self.name],data["events"],display,keep,poll,cap))
                   for c in data["cases"] if self.name in c]
        counts = Counter(r["status"] for r in stories)
        summary = dict(display=display,keep=keep,poll=poll,cap=cap,crews=len(stories),
                       retained=counts["same"],stopped={s:counts[s] for s in
                         ("display","start","vote","continue","selection")})
        return dict(revision=data[self.name],selected=summary,stories=stories)

    def compare(self,data):
        return [self.replay(data,*policy)["selected"] for policy in product(self.display,KEEP,POLL,CAP)]

    def selection(self,shown="",texts="",room=""):
        require(shown in ("",*self.arms) and texts in ("","same","diff") and
                room in ("",*map(str,range(1,11))),"unknown report filter")
        where = {}
        if shown:
            where["shown"] = shown
        if texts:
            where["identical"] = texts=="same"
        if room:
            where["room"] = int(room)
        return dict(self.question,where=where)

    def sources(self,data,views):
        stories = {v["story"] for v in views}
        return ["post/"+c[self.name]["prior"][s] for c in data["cases"] if c["id"] in stories
                for s in self.previous]

    def inspect(self,h,data,fragment):
        require(type(fragment) is str and len(fragment)<=1024 and fragment.startswith("#"),"invalid view")
        pairs = parse_qsl(fragment[1:],keep_blank_values=True,strict_parsing=True,max_num_fields=11)
        p = dict(pairs)
        required = {self.name+"1","story","turn","shown","room","texts","filter"}
        rules = {"display","keep","poll","cap"}
        require(len(p)==len(pairs) and set(p) in (required,required|rules)
                and p[self.name+"1"]==h.revision==data[self.name] and p["filter"] in self.filters,
                "wrong view or revision")
        story,turn = p["story"],p["turn"]
        case = next((c for c in data["cases"] if c["id"]==story),None)
        require(case and self.name in case,"unknown story")
        t = case[self.name]
        prior = [t["prior"][s] for s in self.previous]
        start = case["events"].index(t["audits"][self.drafts[0]][self.peers[0]][0])
        require(turn in prior or turn in case["events"][start:],"turn outside story")
        query = self.selection(p["shown"],p["texts"],p["room"])
        watch,reports = self.reports(h,query)
        details = watch.case(dict(story=story))
        rounds = [r for r in t["rounds"] if turn in r.values()]
        result = dict(story=story,turn=turn,query=query,**reports,**self.evidence(h,story),
                    in_scope=details is not None,case=details,example_filter=p["filter"],
                    input=h["prompt/"+turn],post=h["post/"+turn],
                    prior=[h["post/"+k] for k in prior],
                    readings=[h[self.record+k] for arm in self.drafts for peer in self.peers
                              for k in t["audits"][arm][peer]],
                    handed=[h[self.record+k] for k in t["opening"][:2]],
                    bargains=[h[self.name+"/bargain/"+r["edit"]] for r in rounds],
                    outcomes=[h[self.name+"/outcome/"+r["edit"]] for r in rounds])

        cap = p.get("cap","7")
        require(cap in map(str,CAP),"unknown round limit")
        policy = p.get("display","chosen"),p.get("keep","majority"),p.get("poll","staged"),int(cap)
        # Example filters navigate within the scope. A cited story may
        # be outside the current scope and still have a supported path.
        result.update(policy=self.scenario(data,query,policy),path=self.path(t,data["events"],*policy))
        return result

    def scenario(self,data,query,policy):
        where = query["where"]

        def included(c):
            t = c[self.name]
            x,y = t["before"]["books"]
            facts = dict(room=c["room"],shown=t["shown"],identical=t["ids"][x]==t["ids"][y])
            return all(facts[k]==v for k,v in where.items())

        cases = [c for c in data["cases"] if self.name in c and included(c)]
        return self.replay(dict(data,cases=cases),*policy)["selected"]

    def answers(self,h,data,questions):
        """Reuse repeated scopes in a batch. Each result is an independent snapshot."""
        revision = h.revision

        @lru_cache(maxsize=8)
        def scope(raw):
            watch,reports = self.reports(h,decode(raw))
            return watch,encode(reports)

        @lru_cache(maxsize=32)
        def scenario(raw,policy):
            return encode(self.scenario(data,decode(raw),policy))

        class Batch(type(self)):
            def scenario(self,data,query,policy):
                return decode(scenario(encode(query),policy))

            def reports(self,h,query):
                watch,reports = scope(encode(query))
                return watch,decode(reports)

        reader = Batch()
        for raw in questions:
            require(h.revision==revision,"history changed during review")
            yield reader.answer(h,data,raw)
