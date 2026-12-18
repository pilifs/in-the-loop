"""Reopen both sides of a Quorum question and locate each cited critic."""
from collections import Counter

import quorum
import quorum_policy
from paired_question import Workshop
from quorum_review import QUESTION


def critics(data,views):
    stories = {v["story"] for v in views}
    return ["post/"+c["quorum"]["lead"] for c in data["cases"]
            if c["id"] in stories and "quorum" in c]


class QuorumWorkshop(Workshop):
    """Recompute the repeat comparison and replay counts inside the saved filters."""

    def inspect(self,h,data,fragment):
        result = super().inspect(h,data,fragment)
        query = result["query"]
        where = query["where"]
        scope = {}
        for case in data["cases"]:
            if "quorum" not in case:
                continue
            story = case["id"]
            facts = h[f"quorum/{where['step']}/solo/{story}"]["facts"]
            # The schedule gives both paths the same story-level filters.
            if all(facts.get(k)==v for k,v in where.items()):
                scope[story] = case["quorum"]
        if query["measure"]=="agrees":
            totals = dict(solo=0,echo=0,reply=0)
            clear = 0
            for t in scope.values():
                ids = t["lead"],t["solo"][0]["scout"],t["echo"],t["reply"][0]["scout"]
                lead,*votes = [h["post/"+k]["facts"]["code"] for k in ids]
                if lead=="?" or "?" in votes:
                    continue
                clear += 1
                for seat,vote in zip(totals,votes,strict=True):
                    totals[seat] += lead==vote
            result["opening_agreement"] = dict(stories=len(scope),clear=clear,agreed=totals)
        if "policy" in result:
            rules = result["policy"]
            replay = quorum_policy.replay(data,rules["keep"],rules["rule"],rules["cap"])
            counts = Counter(r["status"] for r in replay["stories"] if r["story"] in scope)
            result["policy_scope"] = dict(crews=len(scope),retained=counts["same"],
                                          new_ballot=counts["ballot"],new_debate=counts["debate"])
        return result


DIMENSIONS = dict(prior="lead_keep",solo="solo_keep",kept="kept",texts="same_text",pick="pick",
                  room="room",opening="same_opening",echo="echo_changed",retry="retried")
_reader = QuorumWorkshop("quorum",QUESTION,quorum_policy,DIMENSIONS,quorum.SLOTS,
                         sources=critics,extra=("agrees","changed"))
validate,inspect,answer = _reader.validate,_reader.inspect,_reader.answer
