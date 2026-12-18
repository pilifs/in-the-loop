"""Recheck input order, missing slots, and updates with the public reader."""
import argparse
from collections import Counter
from time import perf_counter
from review import load
from itl_inference import Ledger, encode, pin, require


def compare(h, data, binary):
    events = data["events"]
    first = perf_counter()
    with h.native(binary) as index:
        sample = [("prompt/bare-0","prompt/recall-0")]
        old = index.align(sample)
        print("Index and first answer (ms)",round((perf_counter()-first)*1000,3))
        for a,b in (("bare","copy"),("bare","recall"),("forward","same"),("forward","reverse")):
            pairs = [(f"prompt/{a}-{i}", f"prompt/{b}-{i}") for i in range(len(data["cases"]))]
            start = perf_counter()
            result = index.align(pairs)
            elapsed = (perf_counter()-start)*1000
            counts = Counter()
            for i,c in enumerate(data["cases"]):
                row = result["comparisons"][i]["alignment"]
                for target,side in zip(pairs[i],("left","right")):
                    parents = events[target.removeprefix("prompt/")]["parents"]
                    require(row[side]==["post/"+p for p in parents],"ordered parents changed")
                actual = (tuple(row["positions"]),tuple(row["added"]))
                if b=="reverse":
                    expected = ((1,0),())
                elif b=="recall" and c["request"] in ("LOGIC","RHYTHM"):
                    expected = ((2,),(0,1))
                else:
                    expected = (tuple(range(len(row["left"]))),())
                require(actual==expected,"unexpected positions")
                counts[actual] += 1
            print(a,b,dict(counts),"ms",round(elapsed,3))
        require(old==index.align(sample),"first answer changed")
        cases = [c for c in data["cases"] if c["selected"]]
        pairs = [("prompt/dispute4-"+c["base"].split("-")[-1],"prompt/query-"+c["base"].split("-")[-1])
                 for c in cases]
        longest = 0
        for result in index.align(pairs)["comparisons"]:
            alignment = result["alignment"]
            longest = max(longest,len(alignment["right"]))
            left = alignment["left"]
            require(left[-1] in left[:-1] and alignment["positions"]==list(range(len(left))),
                    "second occurrence of chosen edit lost")
        print(len(cases),"supervisor questions with repeated input, longest",longest)
        changes = ["post/"+s+"-0" for s in ("object1","reply1","edit1")]
        print("Changed",changes,"first stops",index.plan(changes)["stops"])


def update(h):
    q = dict(kind="ballot",by=["story"],arm="stage",arms=["forward","reverse","same"],measure="picked")
    ledger = Ledger()
    w = ledger.watch_patterns(**q)
    last = max(i for i,r in enumerate(h.rows()) if r["kind"]=="ballot")
    for i,r in enumerate(h.rows()):
        if i==last:
            previous = w.answer()
            digest = pin(encode(previous))
            require(ledger.patterns(**q)==previous,"earlier comparison differs")
            start = perf_counter()
        ledger.add(**r)
        if r["kind"]=="ballot":
            summary = w.directions()
            if i==last:
                print("Add final ballot and update (µs)",round((perf_counter()-start)*1e6,2))
                print("Before",previous["revision"],len(previous["unresolved"]),"unresolved")
                print("After",summary["revision"],summary["cases"])
    require(w.answer()==h.patterns(**q) and pin(encode(previous))==digest,"changed snapshot or replay")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary",default="itl")
    h,data = load()
    compare(h,data,parser.parse_args().binary)
    update(h)
