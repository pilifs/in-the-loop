"""Rewind the worker review to a millisecond after the first client call."""
from argparse import ArgumentParser
from pathlib import Path
import sys

from quick import ARMS, SOURCE, describe, load

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"engine/python"))
from itl_inference import Ledger, encode, require


def interval(row):
    parts = row["metrics"].split("+")
    ends = [tuple(map(int,p.split("/")[:2])) for p in parts]
    return ends[0][0],sum(ends[-1])


def actions(index,rows):
    """Three decisions common to every path, with their actual vote prerequisites."""
    for story,t in index["stories"].items():
        i = int(story[-4:])-1
        for a,path in describe(rows,t,i)[2].items():
            yield story,a,"rewrite",path[0]["votes"],f"a{a}ask1-{i}"
            yield story,a,"ballot",[f"a{a}{s}1-{i}" for s in ("casekeep","casetake")],path[1]["votes"][0]
            yield story,a,"poll",path[1]["votes"],f"a{a}critic1-{i}"


def evaluate(at,step,story=None):
    """Use only recorded completion times for prerequisites. No projected worker choices."""
    index,rows = load()
    tasks = [(s,a,keys,target) for s,a,stage,keys,target in actions(index,rows) if stage==step]
    require(tasks and (not story or story in index["stories"]),"unknown decision or story")
    groups = {}
    times = {k:interval(rows[k][1]) for _,_,keys,target in tasks for k in (*keys,target)}
    for s,a,keys,_ in tasks:
        for group in ("studio",s,s+"/"+a):
            groups.setdefault(group,[]).extend("post/"+k for k in keys)
    last = max(times[k][1] for _,_,keys,_ in tasks for k in keys)
    if at is None:
        at = last-2
    require(at>=0,"time is milliseconds after the first call")
    # Completion is estimated from independently rounded start and duration.
    # Keep the +/- 1 ms band separate when comparing a dispatch against a cut.
    h = Ledger()
    q = dict(kind="post",modes=["external"],groups=groups)
    w = h.watch_requirements(**q)
    for k in sorted((k for _,_,keys,_ in tasks for k in keys),key=lambda k:times[k][1]):
        when = times[k][1]
        if when>at:
            break
        line,r = rows[k]
        h.add("post/"+k,"post",f"quorum.csv:{line}#{SOURCE}",facts=dict(end_ms=when,code=r["code"]))
        w.update()
    ready = set(w.answer()["ready"])
    counts = dict(studio=0,crew=0,path=0,started=0,completed=0,close=0)
    detail = []
    for s,a,keys,target in tasks:
        path = s+"/"+a
        start,end = times[target]
        counts["studio"] += "studio" in ready
        counts["crew"] += s in ready
        counts["path"] += path in ready
        counts["started"] += start<=at
        counts["completed"] += end<=at
        counts["close"] += abs(start-at)<=1 or any(abs(times[k][1]-at)<=1 for k in keys)
        require(start+1>=max(times[k][1] for k in keys),"turn before prerequisite")
        if not story or s==story:
            detail.append(dict(path=path,target=target,line=rows[target][0],start_ms=start,end_ms=end,
                               prerequisite_ms={k:times[k][1] for k in keys},
                               waiting=w.case(path)["absent"],crew_waiting=w.case(s)["absent"]))
    return dict(revision=index["revision"],step=step,cut_ms=at,last_ms=last,
                projection=w.summary(),total=len(tasks),counts=counts,paths=detail)


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--ms",type=int,help="default is two ms before the last prerequisite")
    p.add_argument("--step",choices=("rewrite","ballot","poll"),default="rewrite")
    p.add_argument("--story",type=int)
    p.add_argument("--json",action="store_true")
    args = p.parse_args()
    result = evaluate(args.ms,args.step,None if args.story is None else f"story-{args.story:04}")
    if args.json:
        print(encode(result).decode())
    else:
        print("Milliseconds after the first call",result["cut_ms"],"· last required reply",result["last_ms"])
        print("Paths with inputs out of",result["total"],"· actual starts and returns of one named turn")
        for key,n in result["counts"].items():
            print(f"{n:4}  {key}")
        print("close counts paths with a start or required reply within 1 ms of the cut.")
        print("The table orders events by dependency. Times use the client clock.")
        print("A different waiting rule can change inputs and timing. No new duration is estimated.")
        if args.story is not None:
            for r in result["paths"]:
                print(r["path"],r["target"],"· quorum.csv line",r["line"],"· start",r["start_ms"],"ms")
                print(" Waiting for",*r["waiting"] or ["nothing on this path"])
                print(" Crew waits for",*r["crew_waiting"] or ["nothing on either path"])
