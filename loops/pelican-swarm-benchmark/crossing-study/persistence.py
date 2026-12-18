"""Follow the same hidden reader question through votes, later polls and a different ballot."""
from argparse import ArgumentParser
from collections import Counter

from quick import ARMS, code, describe, load, majority


def report(story=None):
    index,rows = load()
    print("Crossing",index["revision"])
    results = Counter()
    examples = []
    for name,t in index["stories"].items():
        if "path" not in t:
            continue
        i = int(name[-4:])-1
        grades,ids,paths,_,spreads = describe(rows,t,i)
        def verdict(book):
            return majority(rows,grades[book])
        def votes(keys):
            return "/".join(code(rows,k) for k in keys)
        def show(book):
            return f"text {ids[book]} {votes(grades[book])}"
        selected = code(rows,t["final"])
        pick = t["order"][0 if selected=="?" else int(selected)-1]
        final = {a:paths[a][-1]["last"] for a in ARMS}
        distinct = len({ids[t["base"]],*(ids[k] for k in final.values())})==3
        results["stories"] += 1
        results["distinct ballot"] += distinct
        if i+1==story:
            print(name,"· original",show(t["base"]),"· selected",pick,"· ballot line",rows[t["final"]][0])
        for a,path in paths.items():
            for j,r in enumerate(path,1):
                poll = votes([f"a{a}{s}{j}-{i}" for s in ("critic","defender")])
                if j==1:
                    first = poll
                if i+1==story:
                    print(a,j,"· proposed",show(r["edit"]),"· matching spreads",spreads[r["edit"]],
                          "· line",rows[r["votes"][0]][0],votes(r["votes"]),poll,"→",show(r["last"]))
            if first=="DONE/DONE":
                results["both done after one"] += 1
                results["then different text"] += ids[path[0]["last"]]!=ids[final[a]]
                results["then third debate"] += len(path)==3
            if len(path)==3 and poll=="MORE/MORE":
                results["still asking at three"] += 1
                results["vetoed every proposal"] += all(r["kept"] for r in path)
        for stage,n,field in (("proposed",0,"edit"),("advanced",0,"last"),("final",-1,"last")):
            pair = tuple(verdict(paths[a][n][field]) for a in ARMS)
            results[stage,pair] += 1
            if stage=="final" and "?" not in pair and pair[0]!=pair[1]:
                results["split",pick] += 1
                if distinct:
                    results["distinct split",pick] += 1
                examples.append(name[-4:])
    print("Stories",results["stories"],"· three different texts on ballot",results["distinct ballot"])
    for stage in ("proposed","advanced","final"):
        print(stage,"· Brief and File majorities",dict((k[1],v) for k,v in results.items() if k[0]==stage))
    for key in ("split","distinct split"):
        print(key,"· ballot slots chosen",
              {a:results[key,a] for a in ("base",*ARMS)})
    print("Different final majorities",*examples)
    for key in ("both done after one","then different text","then third debate",
                "still asking at three","vetoed every proposal"):
        print(key,results[key])


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--story",type=int)
    report(p.parse_args().story)
