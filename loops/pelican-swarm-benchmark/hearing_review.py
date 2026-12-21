"""Rebuild the hearing from portable evidence, or verify client inputs privately."""
import argparse
import gc
from pathlib import Path
from time import perf_counter

import board_review as board
import clinic
import clinic_review
import hearing
import hearing_check
import replay
import room_review as room
from itl_inference import pin, require
from workshop import private

HEADER = "id,attempts,code,leading,bytes,identities,beats,open,middle,close,stale,changes,words"
TABLES = ("hearing", "board", "clinic", "council", "posts")


def versions(p, suffix):
    return [p.previous["memo"+suffix], *(s+suffix for s in hearing.EDITS)]


def tables(review):
    parent = board.tables(review.parent)
    p = review.plan
    rows = [f"hearing/v1,{p.seed},{pin(parent[0])}", HEADER]
    for k,post in p.posts.items():
        a = p.answers[k]
        i = post.stories[0]
        first = a.id.rsplit("-",1)[0]+"-1"
        cells = [k, review.events[a.id]["attempt"], post.code, room.leading(a.value,post.options),
                 review.h["prompt/"+first]["facts"]["bytes"]]
        if k.startswith("poll"):
            cells.append(room.identities(p.answers[j].value for j in versions(p,k[4:])))
        else:
            cells.append("-")
        cells.extend(metrics(p,k,i))
        rows.append(",".join(map(str,cells)))
    return ("\n".join(rows)+"\n").encode("ascii"), *parent


def metrics(p, k, i):
    if k not in p.previous:
        return ["-"]*7
    before, after = p.answers[p.previous[k]].value, p.answers[k].value
    counts = clinic.inspect(after,p.word[i],p.old[i])
    return [*(counts[f] for f in clinic_review.FIELDS[:-1]),
            board.movement(before,after),len(room.words(after))]


def debate(p, i, n):
    suffix = f"{n}-{i}"

    def code(stage):
        return p.posts[stage+suffix].code

    return dict(n=n, base=p.previous["memo"+suffix], target=code("raise"), protect=code("save"),
                memo=code("letter"), request=code("lookup"), pick=p.picks[n,i],
                left=code("insist"), right=code("yield"), again=n<p.rounds[i],
                grades={a:code("rate"+a) for a in hearing.VERSIONS})


def decode_rows(raw, *before):
    return project(*reconstruct(raw,*before),pin(raw))


def reconstruct(raw, parent, *before):
    lines = raw.decode("ascii").split("\n")
    version,seed,prior = lines[0].split(",")
    require(version=="hearing/v1" and lines[1]==HEADER and lines[-1]=="", "invalid hearing table")
    require(pin(parent)==prior, "wrong board table")
    h,data,previous,posts = board.reconstruct(parent,*before)
    h,data = board.project(h,data,previous,posts,prior)
    p,table = board.schedule(lines[2:-1],13,previous,seed,hearing.Hearing)
    return h,data,p,table


def opening(parent, p):
    """Fork the visible manuscripts before the match. Leave the old ledger intact."""
    cases, events = [], {}
    for i,old in enumerate(parent["cases"]):
        keys = old["events"].copy()
        if old["active"]:
            keys = keys[:keys.index(f"match-{old['group']}")]
        events.update((k,parent["events"][k]) for k in keys)
        cases.append(dict(old, events=keys, board=old["rounds"], base=p.base[i], last=p.last[i],
                          finalist=i in p.finalists, rounds=[debate(p,i,n) for n in range(1,p.rounds[i]+1)]))
    return cases, events


def record(h, events, p, k, c, source, columns, *, error=None):
    post = p.posts[k]
    attempts, code, leading, size, shape, *values = columns
    if error:
        require(leading=="?" and code==("?" if post.options else "-"), "unexpected failed vote")
    else:
        require(leading==code if code!="?" else leading in (*post.options,"?"), "invalid leading word")
    agent, stage = post.turn.agent, post.turn.stage
    parents = list(map(clinic_review.public_key,post.parents))
    fields = [t.field for t in post.turn.parents[:len(parents)]]
    facts = dict(agent=agent.name, model=room.MODELS[agent.model], stage=stage, attempts=int(attempts))
    e = events[k] = dict(id=k, **facts, parents=parents, controls=post.controls, fields=fields,
                         code=code, leading=leading, options=list(post.options), feedback=p.feedback.get(k),
                         bytes=room.number(size), story=c["id"] if len(set(post.stories))==1 else None)
    require(e["bytes"]>0, "empty input")
    if e["story"]:
        facts.update(story=e["story"],room=c["room"])
    if post.options:
        facts.update(code=code,leading=leading)
    links = [("from","post/"+key,f"{j} {field}") for j,(key,field) in
             enumerate(zip(parents,fields,strict=True),1)]
    if k in p.feedback:
        ref = p.feedback[k]
        if "literal" not in events[ref]:
            checked = {name:events[ref]["check"][name] for name in clinic_review.FIELDS}
            events[ref]["literal"] = h.add("literal/"+ref, "check", "clinic/literal-v1", mode="derived",
                facts=dict(**checked,story=c["id"],word=c["word"],old=c["old"],
                           report=clinic.report(checked,c["word"],c["old"])),
                links=[("from","post/"+ref,"whole manuscript, counts from private projection")],
                gaps=dict(text="manuscript withheld"))
        links.append(("from","literal/"+ref,"literal check supplied last"))
    prompt = h.add("prompt/"+k,"prompt",source,mode="derived",links=links,
                   facts=dict(stage=stage, capture="prepared", bytes=e["bytes"],
                              fields=fields+(["check"] if k in p.feedback else [])),
                   gaps=dict(request="private initial client input",delivery="not observed"))
    if error:
        e.update(missing=True,error=error)
        facts.update(error=error)
        if post.options:
            del facts["code"], facts["leading"]
    h.add("post/"+k,"post",source,facts=facts,mode="gap" if error else "external",
          gaps=dict(text=error or "private contribution"),
          links=[("uses",prompt,"prepared fields"),*(("uses","post/"+x,"dispatch control") for x in post.controls)])
    if k in p.previous and not error:
        r = c.get("comparison") or c["rounds"][int(stage[-1])-1]
        counts = clinic_review.counts(values,c["word"]!=c["old"])
        before = events[r["base"]]["check"]
        e["check"] = board.compare(counts,before,values[5],r)
        words = e["check"]["words"] = room.number(values[6])
        require(words>=max(counts["open"],counts["close"])+counts["middle"]+counts["stale"],
                "too few manuscript words")
    else:
        require(values==["-"]*7, "unexpected manuscript fields")
    if stage.startswith("poll"):
        return shape
    require(shape=="-", "unexpected identities")


def assess(h, events, p, c, suffix, shape, source):
    r = c["rounds"][int(suffix[0])-1]
    require(len(shape)==4 and shape==room.identities(shape), "invalid identities")
    r["identities"] = shape
    rows = [events[v] for v in versions(p,suffix)]
    base, memo, link, push = rows
    opened = r["request"]=="OPEN"
    require(memo["bytes"] < push["bytes"] and link["bytes"]==(push if opened else memo)["bytes"],
            "lookup control size differs")
    initial = base["check"]
    for j,(arm,e) in enumerate(zip(hearing.VERSIONS,rows,strict=True)):
        check = e["check"]
        earlier = shape.index(shape[j])
        if earlier<j:
            equal = rows[earlier]["check"]
            require(all(check[f]==equal[f] for f in clinic_review.FIELDS)
                    and ("words" not in equal or check["words"]==equal["words"])
                    and (not check["changed"] if earlier==0 else check["changed"]==equal["changed"]),
                    "inconsistent identical manuscripts")
        grade = r["grades"][arm]
        vote = "rate"+arm+suffix
        facts = dict(arm=arm, story=c["id"], room=c["room"], model=c["model"], round=r["n"],
                     base=r["base"], request=r["request"], version=e["id"], base_passed=initial["passed"],
                     passed=check["passed"], identical=shape[j]=="1", reader=events[vote]["model"],
                     selected=r["pick"]==arm, grade=grade)
        gaps = {}
        if grade=="?":
            gaps["resolved"] = "unclear reader answer"
        else:
            facts["resolved"] = grade=="YES"
        if "?" in (r["target"],r["protect"]):
            gaps["conflict"] = "unclear demand"
        else:
            facts["conflict"] = r["target"]==r["protect"]
        if j:
            facts.update(words=check["words"], bytes=e["bytes"], opened=arm=="push" or arm=="link" and opened)
            for f in ("kept","addressed","changed"):
                if check[f] is None:
                    gaps[f] = "incomparable version or demand"
                else:
                    facts[f] = check[f]
        h.add("rating/"+arm+suffix, "hearing", source, mode="derived", facts=facts, gaps=gaps, links=[
              ("from","post/"+vote,"blind reading"), ("uses","post/"+e["id"],"manuscript"),
              ("uses","post/"+r["base"],"original"), ("uses","post/lookup"+suffix,"request stratum"),
              ("uses","post/raise"+suffix,"objection"), ("uses","post/save"+suffix,"defense"),
              ("uses","post/poll"+suffix,"independent ballot")])


def project(h, parent, p, table, digest):
    cases, events = opening(parent,p)
    for k,post in p.posts.items():
        line,columns = table[k]
        source = f"hearing.csv:{line}#{digest}"
        c = cases[post.stories[0]]
        for j in dict.fromkeys(post.stories):
            cases[j]["events"].append(k)
        shape = record(h,events,p,k,c,source,columns)
        if shape is not None:
            assess(h,events,p,c,k[4:],shape,source)
    return h,dict(revision=h.revision, seed=p.seed, cases=cases, events=events)


def page(data):
    return replay.viewer(data,template="hearing.html",marker="__HEARING_DATA__").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path,help="verified private hearing directory")
    parser.add_argument("--pin",required=True,help="hearing lock digest")
    for arg in ("parent","clinic","council","original","out"):
        parser.add_argument("--"+arg, type=Path, required=True)
    parser.add_argument("--private",action="store_true",help="include writing and attempts")
    args = parser.parse_args()
    require(not args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
            "use new scratch outside the checkout")
    tick = perf_counter()
    r = hearing_check.Review(args.source,args.pin,args.parent,args.clinic,args.council,args.original)
    r.check()
    print("Checked",len(r.events),"new attempts in",round(perf_counter()-tick,3),"s",flush=True)
    args.out.mkdir(mode=0o700)
    raw = tables(r)
    if args.private:
        with (args.out/"attempts.jsonl").open("xb") as f:
            r.h.write(f)
        print("Attempts inventory",r.h.revision,"observations",len(r.h))
        answers = r.plan.answers.copy()
    del r
    gc.collect()
    h,data = decode_rows(*raw)
    print("Table",pin(raw[0]),"parent",pin(raw[1]),"inventory",h.revision,"observations",len(h))
    for name,body in zip(TABLES,raw,strict=True):
        private(args.out/(name+".csv"),body)
    with (args.out/"history.jsonl").open("xb") as out:
        h.write(out)
    private(args.out/"hearing.html",page(data))
    if args.private:
        for k,e in data["events"].items():
            a = answers[k.removeprefix("worker-")]
            e.update(choice=a.value,reason=a.reason)
        private(args.out/"private.html",page(data))
    print("Seconds",round(perf_counter()-tick,3))


if __name__=="__main__":
    main()
