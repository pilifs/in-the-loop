"""Reopen an early agreement, a blind ballot or a worker negotiation."""
from debate_question import Debate, CAP, KEEP, POLL  # noqa: F401  Others read it through this module.
import recess
from recess_review import DESIGN, FACTORS, PREVIOUS, BLIND, readings

PREVIOUS_TURNS = (*PREVIOUS,"origin","terminal")
FILTERS = ("","shift","unstable","split","unknown","same","early","late","veto")


def thresholds(h,where):
    watch = h.watch_patterns(**dict(BLIND,where=where))
    arms = BLIND["arms"]
    return [watch.threshold_match(arms[:4],arms[4:],minimum=n,bounds=True) for n in (1,2,3,4)]


class Reader(Debate):
    def __init__(self):
        super().__init__(recess,DESIGN,FILTERS,PREVIOUS_TURNS,"recess/reading/")

    def evidence(self,h,story):
        i = int(story[-4:])-1
        return dict(selection=h["recess/cut/"+story],spreads=h["recess/spreads/"+story],
                    ballots=[h["recess/ballot/"+k] for k in readings(i)])

    def reports(self,h,query):
        watch = h.watch_patterns(**query)
        return watch,dict(answers=watch.crossed(FACTORS,bounds="KEEP"),
                          ballots_by_minimum=thresholds(h,query["where"]))

    def explain(self,engine,data,views,result):
        triples = [(s["id"],"post/"+vote["id"].split("/")[-1],v["input"]["id"])
                   for v in views for s in v["prior"] for vote in v["handed"]]
        result["routes"] = engine.bypass(triples,witnesses=True,exclude_labels=["dispatch control"])


reader = Reader()
DISPLAY = reader.display
answer,answers = reader.answer,reader.answers
replay,compare,path = reader.replay,reader.compare,reader.path
selection,sources = reader.selection,reader.sources
