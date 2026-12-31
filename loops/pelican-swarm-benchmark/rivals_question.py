"""Which alternatives reached debate, and what would a wider choice have offered?"""
from debate_question import Debate, CAP, KEEP, POLL  # noqa: F401  Others read it through this module.
import rivals
from rivals_review import DESIGN, FACTORS, PREVIOUS

FILTERS = ("","shift","unstable","conflict","unknown","both","loss","miss","gap","veto")


def shortlists(h,query):
    """Group by the seeded assignment. Within each group the same two slots were shared."""
    results = {}
    for shown,other in (rivals.ARMS,rivals.ARMS[::-1]):
        where = query["where"]
        if where.get("shown",shown)!=shown:
            continue
        watch = h.watch_patterns(**dict(query,measure="both",where=dict(where,shown=shown,conflict=False)))
        shared = [shown+"/critic/first",other+"/defender/first"]
        results[shown] = watch.any_match(shared,query["arms"],bounds=True)
    return results


class Reader(Debate):
    def __init__(self):
        super().__init__(rivals,DESIGN,FILTERS,PREVIOUS,"rivals/draft/")

    def evidence(self,h,story):
        return dict(reuse=h["rivals/reuse/"+story],spreads=h["rivals/spreads/"+story])

    def reports(self,h,query):
        watch = h.watch_patterns(**query)
        return watch,dict(answers=watch.crossed(FACTORS,bounds=True),shortlists=shortlists(h,query))

    def explain(self,engine,data,views,result):
        triples = [(source["id"],"post/"+draft["id"].split("/")[-1],v["input"]["id"])
                   for v in views for source in v["prior"] for draft in v["readings"]]
        result["routes"] = engine.bypass(triples,witnesses=True,exclude_labels=["dispatch control"])


reader = Reader()
DISPLAY = reader.display
answer,answers = reader.answer,reader.answers
replay,compare,path = reader.replay,reader.compare,reader.path
selection,sources = reader.selection,reader.sources
