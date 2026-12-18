"""Check a workshop question and locate the six reports in the selected inputs."""
import caucus
import caucus_policy as policy
from caucus_review import QUESTION
from paired_question import Workshop


def reports(data,views):
    stories = {v["story"] for v in views}
    return ["post/"+k for c in data["cases"] if c["id"] in stories and "caucus" in c
            for book in ("base","proposal") for k in c["caucus"]["grades"][c["caucus"][book]]]


DIMENSIONS = dict(prior="prior_keep",closed="closed_keep",kept="kept",texts="same_text",
                  pick="pick",room="room",split="split",turncoat="turncoat",retry="retried")
_reader = Workshop("caucus",QUESTION,policy,DIMENSIONS,caucus.SLOTS,sources=reports,
                   extra=("initial_reversed","critic_changed","defender_changed"))
inspect,answer = _reader.inspect,_reader.answer


def validate(q,*,interrupted=False):
    _reader.validate(q)
    if interrupted and ("pick" in q["where"] or q["where"]["step"]=="terminal"):
        raise ValueError("decision not reached")
