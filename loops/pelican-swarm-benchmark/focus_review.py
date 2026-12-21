"""Inspect simulated worker reactions. Only the original governed the recorded branch."""
from collections import Counter
from statistics import median

import appeal_review
import focus
from itl_inference import pin, require

QUESTION = dict(kind="reaction",by=["story","branch","speaker"],arm="view",
                arms=list(focus.VIEWS),measure="clear")


def project(raw,h,data,expected):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"focus/v1,{focus.SEED},{expected}",focus.HEADER] and lines[-1]==""
            and not data["interrupted"] and h.revision==data["revision"], "wrong focus source")
    cases,events = data["cases"],data["events"]
    active = sorted((i for i,c in enumerate(cases) if "forum" in c),key=lambda i:cases[i]["group"])
    require(len(lines)==3+12*len(active),"missing or extra reaction")
    digest = pin(raw)
    n = 2
    for i,arm,side,original in focus.decisions(active):
        e = events[original]
        require(h["post/"+original]["source"].endswith("#"+expected),"wrong decision source")
        c = cases[i]
        check = e["feedback"]
        for view in focus.VIEWS:
            k,code,leading,size,status,parts,copy = lines[n].split(",")
            n += 1
            source = f"focus.csv:{n}#{digest}"
            require(k==(original if view=="original" else view+original),"unexpected reaction")
            if view=="original":
                require((code,leading,size,status)==("-","-","-","-"),"cannot change the original")
                code,size,attempts = e["code"],e["bytes"],e["attempts"]
            else:
                sequence = status.split("+")
                attempts = len(sequence)
                require(1<=attempts<=3 and sequence[-1]=="ok"
                        and all(s in appeal_review.ERRORS for s in sequence[:-1]),"bad attempt sequence")
                require(code in ("MORE","DONE","?") and (leading==code or
                        code=="?" and leading in ("MORE","DONE")),"unexpected reaction vote")
                parents = e["parents"] if view=="repeat" else focus.recent(e["parents"],arm,i)
                size = appeal_review.room.number(size)
                require(size==e["bytes"] if view=="repeat" else 0<size<e["bytes"],"wrong input length")
                refs = [("from","post/"+p,f"{j} review") for j,p in enumerate(parents,1)]
                refs.append(("from","literal/"+check,"literal check supplied last"))
                h.add("prompt/"+k,"prompt",source,mode="derived",links=refs,
                      facts=dict(stage=view+e["stage"],bytes=size,capture="prepared",
                                 fields=["review"]*len(parents)+["check"]),
                      gaps=dict(request="private initial client input",delivery="not observed"))
                h.add("post/"+k,"post",source,links=[("uses","prompt/"+k,"prepared fields"),
                      *(("uses","post/"+p,"dispatch control") for p in e["controls"])],
                      facts=dict(code=code,leading=leading,agent=e["agent"],model=e["model"],
                                 status=status,attempts=attempts,stage=view+e["stage"],story=c["id"],room=c["room"]),
                      gaps=dict(text="private contribution"))
            count = appeal_review.room.number(parts)
            require(copy in ("0","1") and (copy=="0" or count==events[check]["check"]["beats"])
                    and (code=="?" or count==1),"inconsistent reaction shape")
            facts = dict(story=c["id"],branch=arm,speaker=side,view=view,bytes=size,attempts=attempts,
                         code=code,clear=code!="?",parts=count,copy=copy=="1",stage=e["stage"],
                         words=events[check]["check"]["words"])
            gaps = {}
            if code=="?":
                gaps["more"] = "no exact MORE or DONE"
            else:
                facts["more"] = code=="MORE"
            h.add("reaction/"+k,"reaction",source,mode="derived",facts=facts,gaps=gaps,
                  links=[("from","post/"+k,"reaction"),("uses","post/"+check,"version compared")])
    return h


def report(h,story=None,*,start=0):
    print("Reaction inventory",h.revision,len(h),"observations")
    records = [row for row in h.rows(start) if row["kind"]=="reaction"]
    if story is not None:
        selected = [r for r in records if r["facts"]["story"]==f"story-{story:04}"]
        if not selected:
            print("Outside the forum")
        for r in selected:
            f = r["facts"]
            print(r["id"],f["code"],f["bytes"],"bytes",f["parts"],"parts",
                  "matches draft",f["copy"],r["source"])
        return
    decisions = {}
    for view in focus.VIEWS:
        rows = [r["facts"] for r in records if r["facts"]["view"]==view]
        print(view,dict(Counter(f["code"] for f in rows)),"median bytes",median(f["bytes"] for f in rows),
              "twelve parts",sum(f["parts"]==12 for f in rows),"copies",sum(f["copy"] for f in rows),
              "retried",sum(f["attempts"]>1 for f in rows))
        by_crew = {}
        for f in rows:
            by_crew.setdefault((f["story"],f["branch"]),[]).append(f["code"])
        decisions[view] = {k:"MORE" if "MORE" in pair else "unclear" if "?" in pair else "DONE"
                           for k,pair in by_crew.items()}
        print("Crew votes",dict(Counter(decisions[view].values())))
    for measure in ("clear","more"):
        for left,right in (("original","repeat"),("repeat","recent")):
            result = h.watch_pairs(kind="reaction",by=QUESTION["by"],arm="view",left=left,right=right,
                                   measure=measure).directions()
            print(measure,left,right,result["directions"],"unresolved",result["cases"]["unresolved"])
    print("Clarity patterns",h.watch_patterns(**QUESTION).agreements()["agreements"])
    print("Repeat to recent",dict(Counter((v,decisions["recent"][k]) for k,v in decisions["repeat"].items())))
    print("Different continuation from recorded",sum((v=="MORE")!=(decisions["recent"][k]=="MORE")
          for k,v in decisions["original"].items()))


def for_page(h,*,start=0):
    reactions = {}
    for row in h.rows(start):
        if row["kind"]=="reaction":
            f = row["facts"]
            key = row["id"].split("/")[1].removeprefix(f["view"])
            reactions.setdefault(key,{})[f["view"]] = dict(f,id=row["id"])
    return dict(revision=h.revision,reactions=reactions)
