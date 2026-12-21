"""Recompute the votes in one or two Charter views."""
import charter
import charter_policy as policy
from charter_review import QUESTION
from paired_question import MEASURES, SETTINGS, WHEN, Workshop

DIMENSIONS = dict(prior="prior_keep",marks="marks_keep",kept="kept",texts="same_text",pick="pick",room="room")
_reader = Workshop("charter",QUESTION,policy,DIMENSIONS,charter.SLOTS)
validate,inspect,answer = _reader.validate,_reader.inspect,_reader.answer
