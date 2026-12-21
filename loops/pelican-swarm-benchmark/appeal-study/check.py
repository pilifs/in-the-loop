"""Check the disclosure paths and late readings. Optionally time replicated observations."""
import argparse
from collections import Counter
from itertools import combinations
from statistics import median
from time import perf_counter

from review import load, QUESTION
from itl_inference import Ledger, encode, pin, require

PAIRS = list(combinations(QUESTION["arms"],2))


def routes(h, data, binary):
    queries, expected = [], []
    for i,c in enumerate(data["cases"]):
        if not c["active"]:
            continue
        edit = f"prompt/rework1-{i}"
        for s in QUESTION["arms"]:
            shown = c["access"]=="four" or c["lead"]==s
            grade = f"post/{s}0-{i}"
            # A disclosed judgment reaches the author directly and through
            # the critic. All four readers saw the fixed question.
            queries.extend([(grade,f"post/clash1-{i}",edit),(f"post/issue-{i}",grade,edit)])
            expected.extend([(shown,shown),(shown,True)])
    start = perf_counter()
    with h.native(binary) as index:
        index.bypass(queries[:1])
        print("Index and first path (ms)",round(1000*(perf_counter()-start),3))
        start = perf_counter()
        result = index.bypass(queries,exclude_labels=["dispatch control"])
        rows = [(x["through"],x["bypass"]) for x in result["comparisons"]]
        require(rows==expected and not result["unmatched_labels"],"different disclosure path")
        print("Through and around",dict(Counter(rows)),"ms",round(1000*(perf_counter()-start),3))


def replay(rows, copies):
    h = Ledger()
    w = h.watch_patterns(**QUESTION)
    samples = []
    for j in range(copies):
        for k, facts, gaps in rows:
            h.add(str(j)+"/"+k, "appeal", "projection/"+k,
                  facts=dict(facts,story=str(j)+"/"+facts["story"]), gaps=gaps)
        if j==0:
            before = w.pairwise(PAIRS)
            fingerprint = pin(encode(before))
        start = perf_counter()
        after = w.pairwise(PAIRS)
        if j:
            samples.append(perf_counter()-start)
    require(pin(encode(before))==fingerprint, "early answer mutated")
    require(after==h.watch_patterns(**QUESTION).pairwise(PAIRS),"incremental and cold disagree")
    return samples,after


def measure(h,scale):
    rows = [(r["id"],r["facts"],r["gaps"]) for r in h.rows() if r["kind"]=="appeal"]
    # Verify late arrival on the real order, including a reading which
    # completes a formerly unresolved pair. Retain the earlier result.
    actual = Ledger()
    watch = actual.watch_patterns(**QUESTION)
    samples = []
    for k,f,g in rows:
        start = perf_counter()
        actual.add(k,"appeal","projection",facts=f,gaps=g)
        answer = watch.pairwise(PAIRS)
        if len(actual)==3:
            before = answer
        samples.append(1e6*(perf_counter()-start))
    require(before["cases"]["unresolved"]==1 and answer==actual.watch_patterns(**QUESTION).pairwise(PAIRS),
            "late observation differs")
    require(answer["pairs"]==h.watch_patterns(**QUESTION).pairwise(PAIRS)["pairs"],"wrong projection")
    print("One row and six comparisons (µs), median",round(median(samples),2),
          "p95",round(sorted(samples)[95*len(samples)//100],2))
    if scale:
        start = perf_counter()
        times,counts = [],Counter()
        for _ in range(25):
            latency,chunk = replay(rows,25)
            times.extend(latency)
            counts.update(chunk["cases"])
        print("Replicated readings",len(rows)*625,"complete-case batches",dict(counts),
              "seconds including cold checks",round(perf_counter()-start,2),
              "median update per",len(rows),"rows (ms)",round(1000*median(times),2))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary")
    parser.add_argument("--scale",action="store_true")
    args = parser.parse_args()
    ledger,data = load()
    if args.binary:
        routes(ledger,data,args.binary)
    measure(ledger,args.scale)
