"""Inspect a saved workshop question offline. The author's words are untrusted data."""
from urllib.parse import parse_qsl

import charter
import charter_policy as policy
from charter_review import QUESTION
from itl_inference import decode, encode, pin, require

DIMENSIONS = dict(prior="prior_keep",marks="marks_keep",kept="kept",texts="same_text",pick="pick",room="room")
WHEN = {"0":"reopen","1":"first","-1":"terminal"}
SETTINGS = {"keep","rule","cap"}
MEASURES = ("reversed","first","majority","agreed","unchanged","passed","repeat")


def validate(q):
    options = dict(step=WHEN.values(),prior_keep=(True,False),kept=(True,False),
                   marks_keep=(True,False),pick=charter.SLOTS,room=range(1,11),same_text=(True,False))
    require(q["measure"] in MEASURES and q==dict(QUESTION,where=q["where"],measure=q["measure"])
            and "step" in q["where"],"expected a paired reading at one step")
    for k,v in q["where"].items():
        require(k in options and any(encode(v)==encode(choice) for choice in options[k]),"unknown reading filter")


def inspect(h,data,fragment):
    require(type(fragment) is str and len(fragment)<=1024 and fragment.startswith("#"),"invalid view")
    pairs = parse_qsl(fragment[1:],keep_blank_values=True,strict_parsing=True,max_num_fields=18)
    params = dict(pairs)
    required = {"charter1","story","turn","step","when","test","filter",*DIMENSIONS}
    require(len(params)==len(pairs) and set(params) in (required,required|SETTINGS)
            and params["charter1"]==h.revision,"wrong view or revision")
    story,turn = params["story"],params["turn"]
    case = next((c for c in data["cases"] if c["id"]==story),None)
    require(case and turn in case["events"],"turn outside story")
    t = case.get("charter")
    require(params["step"]=="0" or (t and (params["step"] in ("1","-1") or
            params["step"]=="2" and any(len(t[a])==3 for a in charter.ARMS))),"unknown debate")
    where = dict(step=WHEN.get(params["when"]))
    for name,field in DIMENSIONS.items():
        value = params[name]
        if value:
            if name=="room":
                value = int(value)
            elif name=="texts":
                value = {"same":True,"diff":False}.get(value)
            elif name!="pick":
                value = {"true":True,"false":False}.get(value)
            where[field] = value
    query = dict(QUESTION,where=where,measure=params["test"])
    validate(query)
    # The examples dropdown is navigation only. Recompute the full selection,
    # including when the cited story is outside the selected population.
    result = dict(story=story,turn=turn,query=query,counts=h.watch_patterns(**query).directions(),
                  example_filter_unchecked=params["filter"])
    if t:
        result["observations"] = [h[f"charter/{where['step']}/{a}/{story}"] for a in charter.ARMS]
        result["in_scope"] = all(all(r["facts"].get(k)==v for k,v in where.items())
                                 for r in result["observations"])
    else:
        result["in_scope"] = False
    if "rule" in params:
        require(t,"scenario outside comparison")
        replay = policy.replay(data,params["keep"],params["rule"],int(params["cap"]))
        result.update(policy=replay["selected"],path=next(s for s in replay["stories"] if s["story"]==story))
    try:
        result["input"] = h["prompt/"+turn]
    except KeyError:
        result["gap"] = "no prompt under this ID"
    return result


def answer(h,data,raw,*,binary=None):
    require(len(raw)<=32768,"oversize question")
    question = decode(raw)
    require(isinstance(question,dict) and question.get("format")=="pelican-charter/1"
            and isinstance(question.get("question"),str) and len(question["question"])<=3000
            and set(question) in ({"format","question","view"},{"format","question","view","other"}),
            "invalid question")
    refs = [question[k] for k in ("other","view") if k in question]
    require(len(refs)==1 or refs[0]!=refs[1],"duplicate view")
    views = [inspect(h,data,v) for v in refs]
    result = dict(revision=h.revision,sha256=pin(raw),question=question["question"],views=views)
    if binary and len(views)==2 and all("input" in v for v in views):
        with h.native(binary) as engine:
            pair = tuple(v["input"]["id"] for v in views)
            result["comparison"] = engine.input_diffs([pair])["comparisons"][0]
    return result
