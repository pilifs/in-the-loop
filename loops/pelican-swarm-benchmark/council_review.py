"""Check a continuation of the writing rooms or open its text-free tables offline."""
import argparse
from collections import Counter
from pathlib import Path
from time import perf_counter

import council
import council_check
import replay
import room_review as room
from itl_inference import pin, require
from workshop import private

HEADER = "id,attempts,code,leading,identities,beats,open,middle,close,stale,changed"


def revision(stage):
    return stage in council.EDITS or stage.startswith("write")


def last_edit(plan, i, stage):
    if stage in council.EDITS:
        return plan.base[i]
    n = int(stage[5:])
    return f"{plan.picks[i]}-{i}" if n == 4 else f"write{n-1}-{i}"


def measure(before, after, word, old):
    def beats(text):
        return [room.words(t) for t in text.split("|")]
    a,b = beats(before), beats(after)
    changed = max(len(a),len(b)) - sum(x==y for x,y in zip(a,b))
    stale = 0 if word == old else room.words(after).count(old)
    return (*room.check(after, word), stale, changed)


def extract(review, parent):
    p = review.plan
    rows = [f"council/v1,{p.seed},{pin(parent)}", HEADER]
    for k,post in p.posts.items():
        a = p.answers[k]
        i,stage = post.stories[0],post.turn.stage
        cells = [k, review.events[a.id]["attempt"], post.code, room.leading(a.value,post.options)]
        shape = "-"
        if stage=="forward":
            shape = room.identities(p.answers[f"{s}-{i}"].value for s in council.EDITS)
        cells.append(shape)
        if revision(stage):
            before = p.answers[last_edit(p,i,stage)].value
            cells.extend(measure(before, a.value, p.word[i], p.parent.word[i]))
        else:
            cells.extend(["-"] * 6)
        rows.append(",".join(map(str,cells)))
    return ("\n".join(rows)+"\n").encode("ascii")


def decode_rows(raw, parent):
    h, data, p, table = reconstruct(raw, parent)
    return project(h,data,p,table,pin(raw))


def reconstruct(raw, parent):
    lines = raw.decode("ascii").split("\n")
    version, seed, prior = lines[0].split(",")
    require(version=="council/v1" and lines[1]==HEADER and lines[-1]=="", "invalid council table")
    require(pin(parent)==prior, "wrong writing room table")
    original, previous = room.reconstruct(parent)
    h, data = room.project(original,previous,prior)
    agents = council.studio.roster("mixed", "swarm", len(original.stories))
    table = {}
    for n,line in enumerate(lines[2:-1],3):
        parts = line.split(",")
        require(len(parts)==11 and parts[0] not in table and parts[1] in ("1","2","3"),
                "bad or duplicate post")
        table[parts[0]] = (n,parts[1:])

    def batch(turns):
        answers = {}
        for key in turns:
            require(key in table,"missing council turn")
            code = table[key][1][1]
            options = p.posts[key].options
            require(code in (*options,"?") if options else code=="-", "unexpected vote")
            answers[key] = council.studio.Contribution(key,code,"")
        return answers

    p = council.Council(agents,original,int(seed),batch)
    p.play()
    require(list(table)==list(p.posts),"unexpected, missing or reordered council turn")
    return h, data, p, table


def project(h, original, p, table, digest):
    # The original ledger remains an intact prefix. Only the common history
    # through the first blind vote belongs in the new conversation.
    initial = ("draft","object1","reply1","edit1","object2","reply2",*room.rooms.ARMS,"blind")
    events = {k:e for k,e in original["events"].items() if e["stage"] in initial}
    cases = []
    for i,old in enumerate(original["cases"]):
        cases.append(dict(id=old["id"],room=old["room"],theme=old["theme"],model=old["model"],
                          old=old["word"],word=p.word[i],base=p.base[i],request=p.requests[i],
                          events=[k for k in old["events"] if k in events],pick=p.picks[i],
                          selected=i in p.finalists,rounds=p.rounds[i],last=p.last[i]))

    for k,post in p.posts.items():
        line,(attempts,code,leading,shape,*counts) = table[k]
        source = f"council.csv:{line}#{digest}"
        agent,stage = post.turn.agent,post.turn.stage
        ids = list(dict.fromkeys(post.stories))
        for i in ids:
            cases[i]["events"].append(k)
        i = ids[0]
        case = cases[i]
        fields = [item.field for item in post.turn.parents]
        facts = dict(agent=agent.name,model=room.MODELS[agent.model],stage=stage,attempts=int(attempts))
        e = events[k] = dict(id=k,**facts,parents=post.parents,fields=fields,code=code,
                             controls=post.controls,story=case["id"] if len(ids)==1 else None)
        if e["story"]:
            facts.update(story=e["story"],room=case["room"])
        if post.options:
            facts["code"] = code
        require(leading==code if code!="?" else leading in (*post.options,"?"), "invalid leading word")
        parents = [("from","post/"+key,f"{j+1} {field}") for j,(key,field) in
                   enumerate(zip(post.parents,fields,strict=True))]
        prompt = h.add("prompt/"+k,"prompt",source,mode="derived",links=parents,
                       facts=dict(stage=stage,capture="prepared",fields=fields),
                       gaps=dict(request="private client input",delivery="not observed"))
        links = [("uses",prompt,"prepared fields")] + [
            ("uses","post/"+key,"dispatch control") for key in post.controls]
        post_id = h.add("post/"+k,"post",source,facts=facts,links=links,
                        gaps=dict(text="private contribution"))
        cited = [("from",post_id,"recorded contribution")]
        gaps = {}
        if post.options:
            facts["leading"] = e["leading"] = leading
        if e["story"] and stage!="request":
            facts.update(request=case["request"],swapped=case["word"]!=case["old"])
            cited.append(("uses",f"post/request-{i}","group by request in analysis"))
        if revision(stage):
            n,start,inside,end,stale,changed = map(room.number,counts)
            require(n!=1 or (start==end and inside==0), "invalid single spread counts")
            require(n!=2 or inside==0, "invalid interior")
            require(not stale or facts["swapped"], "unexpected stale count")
            before = last_edit(p,i,stage)
            old = events[before]["check"]["beats"]
            if old and n:
                require(abs(n-old)<=changed<=max(n,old), "impossible spread movement")
            e["check"] = dict(beats=n,open=start,middle=inside,close=end,changed=changed,
                              previous=before,stale=stale,passed=n==12 and start>0 and end>0 and not inside and not stale)
            facts.update(e["check"],word=case["word"],old=case["old"])
            cited.append(("uses","post/"+before,"compare spread positions"))
        else:
            require(counts==["-"]*6, "unexpected manuscript counts")
        if stage=="forward":
            require(shape in ("111","112","121","122","123"), "invalid manuscript identities")
            checks = [events[f"{s}-{i}"]["check"] for s in council.EDITS]
            for j,c in enumerate(checks):
                require(c==checks[shape.index(shape[j])], "identical text has different checks")
            case["identities"] = shape
        else:
            require(shape=="-", "unexpected identities")
        if stage in council.READS:
            shape = case["identities"]
            facts.update(identities=shape,distinct=shape[0]!=shape[2])
            cited.extend(("uses",f"post/{s}-{i}","compare exact manuscript text") for s in council.EDITS)
            if code!="?":
                facts.update(position=int(code),picked=events[post.parents[int(code)-1]]["stage"])
            else:
                gaps.update(position="unclear ballot",picked="unclear ballot")
        kind = "revision" if revision(stage) else "ballot" if stage in council.READS else "council"
        h.add(k,kind,source,mode="derived",facts=facts,gaps=gaps,links=cited)
    return h, dict(revision=h.revision,seed=p.seed,cases=cases,events=events)


def page(data):
    return replay.viewer(data,template="council.html",marker="__COUNCIL_DATA__").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="council.csv or a private council directory")
    parser.add_argument("--parent", required=True, type=Path, help="posts.csv or the private rooms directory")
    parser.add_argument("--pin", required=True, help="digest of council.csv or the council lock")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--private", action="store_true", help="include the writing and full attempt ledger")
    args = parser.parse_args()
    tick = perf_counter()
    if args.source.is_dir():
        review = council_check.Review(args.source,args.pin,args.parent)
        p = review.check()
        parent = room.extract(review.original)
        raw = extract(review,parent)
        print("Checked",len(review.events),"new attempts in",round(perf_counter()-tick,3),"s",flush=True)
    else:
        raw = args.source.read_bytes()
        require(not args.private and pin(raw)==args.pin,"wrong public pin or private input required")
        parent = args.parent.read_bytes()
    h,data = decode_rows(raw,parent)
    print("Table",pin(raw),"parent",pin(parent),"inventory",h.revision,"observations",len(h),flush=True)
    print("Worker rounds",dict(Counter(c["rounds"] for c in data["cases"])))
    args.out.mkdir(mode=0o700)
    private(args.out/"council.csv",raw)
    private(args.out/"posts.csv",parent)
    private(args.out/"history.jsonl",h.export())
    private(args.out/"council.html",page(data))
    if args.private:
        for key,e in data["events"].items():
            a = p.answers[key]
            e.update(choice=a.value,reason=a.reason)
        private(args.out/"private.html",page(data))
        private(args.out/"attempts.jsonl",review.h.export())
        print("Attempts inventory",review.h.revision,"observations",len(review.h))
    print("Seconds",round(perf_counter()-tick,3))


if __name__=="__main__":
    main()
