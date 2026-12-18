"""Project decision reminders onto the verified history, preserving the earlier ending."""
from collections import Counter

import appeal_review
import placement
import production
from itl_inference import pin, require

VIEWS = ("original",*placement.VIEWS)
QUESTION = dict(kind="reminder",by=["story","branch","role"],arm="view",arms=list(VIEWS),measure="clear")


def project(raw,h,data,expected):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"placement/v1,{placement.SEED},{expected}",placement.HEADER] and lines[-1]==""
            and data["revision"]==h.revision, "wrong placement source")
    digest = pin(raw)
    cases,events = data["cases"],data["events"]
    active = sorted((c for c in cases if "recall" in c),key=lambda c:c["group"])
    require(len(lines)==3+len(active)*18,"missing or extra reminder")
    pos = 2
    for c in active:
        for arm,b in c["recall"]["branches"].items():
            for role in placement.ROLES:
                original = b["lookup"] if role=="mediator" else b["votes"][role]["linked"]
                row = events[original]
                require(h["post/"+original]["source"].endswith("#"+expected),"wrong decision inventory")
                reminder = production.reminder(row["options"])
                versions = {v:original if v=="original" else v+original for v in VIEWS}
                for v,k in versions.items():
                    if k==original:
                        source = h["post/"+k]["source"]
                        e = row
                    else:
                        key,code,leading,size,status = lines[pos].split(",")
                        pos += 1
                        source = f"placement.csv:{pos}#{digest}"
                        require(key==k and (code in row["options"] and code==leading or
                                code=="?" and leading in (*row["options"],"?")), "unexpected reminder reply")
                        seq = status.split("+")
                        require(1<=len(seq)<=3 and seq[-1]=="ok" and
                                all(t in appeal_review.ERRORS for t in seq[:-1]),"invalid attempts")
                        added = 0 if v=="plain" else len(reminder.encode())+1
                        require(size==str(row["bytes"]+added),"reminder byte count differs")
                        stage = v+row["stage"]
                        e = events[k] = {name:row[name] for name in
                            ("agent","model","story","parents","controls","fields","feedback","options")}
                        e.update(id=k,code=code,leading=leading,bytes=int(size),status=status,
                                 attempts=len(seq),stage=stage,task=row["task"])
                        c["events"].append(k)
                        prompt = h["prompt/"+original]
                        h.add("prompt/"+k,"prompt",source,mode="derived",links=prompt["links"],
                              facts=dict(prompt["facts"],stage=stage,bytes=int(size),position=v,
                                         reminder=reminder if added else ""),gaps=prompt["gaps"])
                        h.add("post/"+k,"post",source,
                              facts=dict(h["post/"+original]["facts"],stage=stage,code=code,
                                         leading=leading,attempts=len(seq)),
                              links=[("uses","prompt/"+k,"prepared fields"),
                                     *(("uses","post/"+p,"dispatch control") for p in e["controls"])],
                              gaps=dict(text="private contribution"))
                    e.update(replays=versions,position=v,reminder=reminder)
                    h.add("reminder/"+k,"reminder",source,mode="derived",
                          facts=dict(story=c["id"],room=c["room"],branch=arm,role=role,view=v,
                                     code=e["code"],clear=e["code"]!="?",bytes=e["bytes"],
                                     attempts=e["attempts"],retrieved=bool(b["opened"])),
                          links=[("from","post/"+k,"response"),("uses","prompt/"+original,"fixed task")])
    data["placement"] = h.revision


def report(h,data,story=None):
    print("Placement inventory",h.revision,len(h),"observations")
    for role in placement.ROLES:
        w = h.watch_patterns(**QUESTION,where={"role":role})
        print(role,w.summary()["cases"])
        counts = {v:Counter() for v in VIEWS}
        replies = []
        for c in data["cases"]:
            if "recall" not in c or story and c["id"]!=f"story-{story:04}":
                continue
            for arm in c["recall"]["branches"]:
                key = dict(story=c["id"],branch=arm,role=role)
                group = w.case(key)
                answers = []
                for v in VIEWS:
                    f = h[group["slots"][v][0]["id"]]["facts"]
                    counts[v][f["code"]] += 1
                    answers.append(f["code"])
                replies.append(dict(zip(VIEWS,answers)))
                if story:
                    print(c["id"],arm,role,replies[-1])
        if story:
            continue
        for v,results in counts.items():
            print(v,dict(results))
        for a,b in (("original","plain"),("plain","front"),("front","end")):
            pairs = Counter()
            for response in replies:
                x,y = response[a],response[b]
                category = ("neither" if y=="?" else "gain") if x=="?" else (
                    "loss" if y=="?" else "same" if x==y else "switch")
                pairs[category] += 1
            print(a,b,dict(pairs))
    if story:
        return
    for v in VIEWS:
        states = Counter()
        for c in data["cases"]:
            if "recall" not in c:
                continue
            for b in c["recall"]["branches"].values():
                events = data["events"]
                pair = [events[events[votes["linked"]]["replays"][v]]["code"] for votes in b["votes"].values()]
                states["MORE" if "MORE" in pair else "unclear" if "?" in pair else "DONE"] += 1
        print("Worker pairs with original packet held fixed",v,dict(states))
