"""Show how a rejected version reached the two selected turns."""
from itertools import product

from charter_policy import CAP, KEEP, RULES, compare_paths
import crossing
from crossing_review import QUESTION
from paired_question import Workshop
from itl_inference import require


def replay(data,keep="majority",rule="both",cap=3):
    return compare_paths(data,"crossing",crossing.ARMS,keep,rule,cap,minimum=2)


def compare(data,*args):
    result = replay(data,*args)
    result["policies"] = [replay(data,*q)["selected"] for q in product(KEEP,RULES,CAP)]
    return result


def rejected(data,views):
    stories = {v["story"] for v in views}
    return ["post/"+c["crossing"]["rejected"] for c in data["cases"]
            if c["id"] in stories and "crossing" in c]


class CrossingWorkshop(Workshop):
    def step(self,data,t,params):
        count = max(len(t[a]) for a in crossing.ARMS) if t else 1
        require(params["step"] in map(str,range(1,count+1)),"unknown round")
        return params["when"]

    def explain(self,engine,data,views,result):
        cases = {c["id"]:c for c in data["cases"]}
        triples,held = [],{}
        for v in views:
            t = cases[v["story"]].get("crossing")
            if t and "input" in v:
                held["post/"+t["base"]] = None
                triples.append(("post/"+t["rejected"],"post/"+t["memo"],v["input"]["id"]))
        if triples:
            result["all_routes"] = engine.bypass(triples,witnesses=True)
            result["without_dispatch"] = engine.bypass(triples,witnesses=True,
                                                       exclude_labels=["dispatch control"])
            result["incumbent_held"] = engine.bypass(triples,witnesses=True,hold=list(held),
                                                     exclude_labels=["dispatch control"])


_reader = CrossingWorkshop("crossing",QUESTION,None,{k:k for k in ("path","eligible","room","pick")},
                           crossing.SLOTS,sources=rejected)
_reader.options.update(step=("first","terminal"),eligible=("one","both"),path=("solo","reply"))
_reader.measures = ("matched","majority","passed")
validate,inspect,answer = _reader.validate,_reader.inspect,_reader.answer
