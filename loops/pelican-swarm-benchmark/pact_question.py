"""Reopen an assessment of a Pact negotiation."""
from debate_question import Debate, CAP, KEEP, POLL  # noqa: F401  Others read it through this module.
import pact
from pact_review import DESIGN, FACTORS

FILTERS = ("","shift","unstable","split","unknown","both","loss","miss","gap","veto")


class Reader(Debate):
    def __init__(self):
        super().__init__(pact,DESIGN,FILTERS,("base","ask","defend","terms","edit"),"pact/reading/")

    def evidence(self,h,story):
        return dict(card=h["post/"+pact.card(int(story[-4:])-1)])

    def reports(self,h,query):
        watch = h.watch_patterns(**query)
        loss = h.watch_patterns(**dict(query,where=dict(query["where"],loss=True)))
        return watch,dict(answers=watch.crossed(FACTORS,bounds="KEEP"),
                          loss=loss.interaction(FACTORS,"display","peer",bounds="KEEP"))

    def explain(self,engine,data,views,result):
        triples = [(k["id"],v["card"]["id"],v["input"]["id"]) for v in views for k in v["prior"]]
        result["routes"] = engine.bypass(triples,witnesses=True,exclude_labels=["dispatch control"])


reader = Reader()
DISPLAY = reader.display
answer,answers = reader.answer,reader.answers
replay,compare,path = reader.replay,reader.compare,reader.path
selection,sources = reader.selection,reader.sources
