"""Check selections, incremental edits and paths with the same offline reader."""
from collections import Counter
from statistics import median
from time import perf_counter

from review import duet, questions, view
from itl_inference import Ledger, encode, require
from quick import books, load, panel, switches


def check_compact(h,data):
    index,rows = load()
    require(h.revision==index["revision"]==data["duet"],"different quick revision")
    for when in view.WHEN:
        counts = {a:Counter() for a in duet.FACTORS}
        for c in index["cases"]:
            i = int(c["id"][-4:])-1
            ids,_ = books(c,rows)
            same = ids[c[when][0]]==ids[c[when][1]]
            names = ("Brief","File") if when=="before" else ("Start","End")
            picks = []
            for (value,line,code),k in zip(panel(c,rows,when),duet.reads(when,i),strict=True):
                row = h["duet/read/"+k]
                facts = row["facts"]
                pick = None if value=="?" else names.index(value)+1
                require(facts.get("pick")==pick and facts["identical"]==same
                        and row["source"].startswith(f"duet.csv:{line}#")
                        and code==h["post/"+k]["facts"]["code"],"different compact vote")
                picks.append(value)
            for axis,group in switches(picks):
                counts[axis].update(group)
        summary = h.watch_patterns(**questions.selection(when)).crossed(duet.FACTORS)
        for row in summary["factors"]:
            require(counts[row["field"]]==Counter(row["edges"]),"different compact comparison")
    policies = questions.compare(data)
    actual = questions.replay(data)
    require(len(policies)==72 and actual["selected"]["retained"]==len(data["cases"]),"wrong policy")
    print("Compact votes and comparisons match. Observed policy",actual["selected"])


def incremental(h,data):
    stream = Ledger()
    watch = stream.watch_patterns(**view.DESIGN)
    times = []

    def append(row):
        start = perf_counter()
        stream.add(row["id"],row["kind"],row["source"],facts=row["facts"],gaps=row["gaps"])
        result = watch.crossed(duet.FACTORS)
        times.append((perf_counter()-start)*1e6)
        return result

    def check(snapshot):
        require(snapshot==stream.watch_patterns(**view.DESIGN).crossed(duet.FACTORS),
                "different full and incremental results")
        require(watch.answer()==stream.patterns(**view.DESIGN),"different complete cases")

    withheld = None
    for c in data["cases"]:
        for when in view.WHEN:
            for k in c["duet"][when]["reads"]:
                row = h["duet/read/"+k]
                if withheld is None and "pick" in row["facts"]:
                    withheld = row
                else:
                    append(row)
    before = watch.crossed(duet.FACTORS)
    frozen = encode(before)
    check(before)
    restored = append(withheld)
    check(restored)
    def counts(x):
        return [r["edges"] for r in x["factors"]]
    require(counts(restored)==counts(h.watch_patterns(**view.DESIGN).crossed(duet.FACTORS)),
            "different restored counts")
    duplicate = append(dict(withheld,id="another-vote"))
    check(duplicate)
    require(encode(before)==frozen and counts(duplicate)==counts(before),"late vote changed old result")
    for a,b in zip(counts(before),counts(restored),strict=True):
        require(a["unresolved"]==1+b["unresolved"],"unexpected number of affected comparisons")
    print("Withheld",withheld["id"],before["cases"],"restored",restored["cases"],
          "late duplicate",duplicate["cases"])
    print(len(times),"projection updates + summary µs median",round(median(times),2),
          "p95",round(sorted(times)[len(times)*95//100],2))


def routes(engine,data):
    # Omit schedule edges. Holding every handoff post fixed isolates
    # direct reopening from alternative paths through the participants.
    triples,held,opens,late,targets = [],[],[],[],[]
    for c in data["cases"]:
        t = c["duet"]
        held.extend("post/"+k for k in t["opening"])
        late.extend("post/"+k for k in t["after"]["reads"])
        targets.extend("prompt/"+k for k in c["events"])
        for r in t["rounds"]:
            for k in t["before"]["reads"]:
                triples.append(("post/"+k,"post/"+t["opening"][-1],"prompt/"+r["edit"]))
                opens.append(data["events"][r["lookup"]]["code"]=="OPEN")
    require(not any(engine.occurrences(late,targets,counts=True)["counts"].values()),"late votes leaked")
    omit = ["dispatch control"]
    baseline = engine.bypass(triples,exclude_labels=omit)["comparisons"]
    require(all(r["through"] and r["bypass"] for r in baseline),"missing opening exchange")
    direct = engine.occurrences([s for s,_,_ in triples],[t for _,_,t in triples])["occurrences"]
    for (s,_,t),opened in zip(triples,opens,strict=True):
        require([x["id"] for x in direct[t]].count(s)==int(opened),"different direct access")

    # Hold all six opening posts. The only remaining entry point for
    # the readings is an OPEN. A previous rewrite can carry them into
    # a later round whose author declined to fetch them again.
    subset,expected = [],[]
    for c in data["cases"]:
        t = c["duet"]
        prior = False
        for r in t["rounds"]:
            opened = data["events"][r["lookup"]]["code"]=="OPEN"
            for k in t["before"]["reads"]:
                subset.append(("post/"+k,"post/"+r["lookup"],"prompt/"+r["edit"]))
                expected.append((prior,opened))
            prior |= opened
    gated = engine.bypass(subset,hold=held,exclude_labels=omit)["comparisons"]
    for row,(prior,opened) in zip(gated,expected,strict=True):
        require(row["through"]==prior and (row["through"] or row["bypass"])==(prior or opened),
                "different earlier exposure")
    print(len(triples),"reader and author pairs · all through and around the mediator")
    print(sum(opens),"directly supplied ·",expected.count((True,False)),
          "earlier route despite no new retrieval ·",expected.count((False,False)),"no route after holds")


if __name__=="__main__":
    from review import load as rebuild
    h,data = rebuild()
    check_compact(h,data)
    incremental(h,data)
