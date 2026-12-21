"""Change the stop point and the second edit supplied for two kinds of first revision."""
from itertools import product


OPTIONS = ("full","short","repeat","blind")


def replay(data, early=False, passing="keep", missing="short"):
    if type(early) is not bool or passing not in (*OPTIONS,"keep") or missing not in OPTIONS:
        raise ValueError("unknown handoff")
    events = data["events"]
    for c in data["cases"]:
        thread = {events[k]["stage"]:events[k] for k in c["events"]}
        stages = ["draft"]
        choice = "draft"
        if not early or not thread["draft"]["check"]["passed"]:
            stages.extend(["object1","reply1","edit1"])
            route = passing if thread["edit1"]["check"]["passed"] else missing
            choice = "edit1"
            if route!="keep":
                stages.extend(["object2","reply2"])
                if route=="blind":
                    stages.extend([*OPTIONS[:-1],"blind"])
                    choice = "full" if c["pick"]=="?" else c["pick"]
                else:
                    choice = route
                    stages.append(route)
        row = thread[choice]
        yield dict(story=c["id"], source=row["id"], passed=row["check"]["passed"],
                   calls=sum(thread[s]["attempts"] for s in stages),
                   inputs=sum(len(thread[s]["parents"])*thread[s]["attempts"] for s in stages))


def report(data, early=False, passing="keep", missing="short"):
    def totals(e,p,m):
        rows = list(replay(data,e,p,m))
        return dict(early=e,passing=p,missing=m,
                    **{field:sum(x[field] for x in rows) for field in ("calls","inputs","passed")})
    selected = list(replay(data,early,passing,missing))
    return dict(revision=data["revision"],selected=totals(early,passing,missing),stories=selected,
                policies=[totals(*params) for params in product((False,True),("keep",*OPTIONS),OPTIONS)])
