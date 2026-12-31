"""Ask which manuscripts reached the jury and which workers selected them."""
from debate_question import Debate, CAP, KEEP, POLL  # noqa: F401  Others read it through this module.
import reserve
from reserve_review import DESIGN, PREVIOUS
import rivals

FILTERS = ("","opened","skipped","replaced","gained","lost","split","unstable","conflict","unknown","veto")


class Reader(Debate):
    def __init__(self):
        super().__init__(reserve,DESIGN,FILTERS,PREVIOUS,"reserve/draft/",drafts=rivals.ARMS)

    def path(self,t,events,display,keep,poll,cap):
        # All three openings ran. Only the seeded one has subsequent replies.
        if display!="chosen" and t["shown"]!=display:
            b = t["branches"][display]
            votes = sum(events[k]["code"]=="KEEP" for k in b["opening"][-3:])
            keep_first = votes>={"majority":2,"unanimous":3,"single":1}[keep]
            return dict(status="display",rounds=0,book=b["books"][0 if keep_first else 1],
                        unsupported=[t["rounds"][0]["ask"]])
        return super().path(t,events,display,keep,poll,cap)

    def inspect(self,h,data,fragment):
        result = super().inspect(h,data,fragment)
        turn = result["turn"]
        if "comparison" in data["events"][turn]:
            row = h["reserve/turn/"+turn]
            step = row["facts"]["step"]
            i = int(result["story"][-4:])-1
            group = ("one","two") if step=="blind" else (step,)
            result["peers"] = [h["reserve/turn/"+reserve.branch(a,s,i)]
                               for a in reserve.ARMS for s in group]
        return result

    def evidence(self,h,story):
        i = int(story[-4:])-1
        controls = [h["reserve/control/"+reserve.branch("plain",s,i)] for s in reserve.OPENING[:2]]
        return dict(controls=controls,spreads=h["reserve/spreads/"+story])

    def reports(self,h,query):
        watch = h.watch_patterns(**query)
        separate = h.watch_patterns(**dict(query,where=dict(query["where"],conflict=False)))
        return watch,dict(coverage=watch.coverage(),
                          nominees=separate.selected_match("repeat","swap",bounds=True),
                          winners=separate.selected_match("repeat_winner","swap_winner",bounds=True))

    def explain(self,engine,data,views,result):
        triples = [(source["id"],"post/"+draft["id"].split("/")[-1],v["input"]["id"])
                   for v in views for source in v["prior"] for draft in v["readings"]]
        result["routes"] = engine.bypass(triples,witnesses=True,exclude_labels=["dispatch control"])


reader = Reader()
DISPLAY = reader.display
answer,answers = reader.answer,reader.answers
replay,compare,path = reader.replay,reader.compare,reader.path
selection,sources = reader.selection,reader.sources
