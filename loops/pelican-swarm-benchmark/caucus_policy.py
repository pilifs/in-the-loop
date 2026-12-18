"""Change the binding vote or continuation rule while holding earlier advice fixed."""
from itertools import product

from charter_policy import CAP, KEEP, RULES, compare_paths
import caucus


def replay(data,keep="majority",rule="both",cap=2):
    return compare_paths(data,"caucus",caucus.ARMS,keep,rule,cap)


def compare(data,*args):
    result = replay(data,*args)
    result["policies"] = [replay(data,*q)["selected"] for q in product(KEEP,RULES,CAP)]
    return result
