"""Rebuild paired debates from seven public tables, or check the private recording."""
import argparse
import gc
from pathlib import Path
from time import perf_counter

import appeal_review as appeal
import forum
import forum_check
import hearing_review as prior
import room_review as room
from itl_inference import pin, require
from workshop import private

TABLES = ("forum", *appeal.TABLES)


def versions(p,i):
    return dict(base=p.base[i], **{arm:p.books[arm,i] for arm in forum.ARMS})


def tables(review):
    parent = review.parent.tables
    p = review.plan
    schema = "forum-interruption" if review.interrupted else "forum"
    rows = [f"{schema}/v1,{p.seed},{pin(parent[0])}", appeal.HEADER]
    for k,post in p.posts.items():
        i = post.stories[0]
        status, size, leading = appeal.attempts(review,k)
        shape = "-"
        if post.turn.stage=="forumshortlist":
            shape = room.identities(p.answers[j].value for j in versions(p,i).values())
        metrics = prior.metrics(p,k,i) if k in p.answers else ["-"]*7
        row = [k,len(status),post.code,leading,size,shape,*metrics,"+".join(status) or "unobserved"]
        rows.append(",".join(map(str,row)))
    return ("\n".join(rows)+"\n").encode("ascii"), *parent


def debate(p,arm,i,n):
    def vote(stage):
        k = f"{arm}{stage}{n}-{i}"
        return p.posts[k].code if k in p.answers else None

    edit = f"{arm}draft{n}-{i}"
    return dict(n=n, base=p.previous[edit], edit=edit, target=vote("press"), protect=vote("resist"),
                left=vote("rebut"), right=vote("defend"), again=n<p.rounds[arm,i])


def outcome(p, c, i, j, table):
    grades = set(c["rounds"][0]["before"].values())
    split = True if {"YES","NO"}<=grades else None if "?" in grades else False
    branches = {a:[debate(p,a,i,n) for n in range(1,p.rounds.get((a,i),0)+1)
                   if f"{a}draft{n}-{i}" in p.answers] for a in forum.ARMS}
    result = dict(base=p.base[i], split=split, branches=branches, ballots={})
    shortlist = f"forumshortlist-{j}"
    if shortlist not in p.posts:
        return result
    shape = table[shortlist][1][4]
    require(len(shape)==3 and room.identities(shape)==shape, "invalid finalist identities")
    result.update(identities=shape, identical=shape[1]==shape[2])
    for slot,order in p.orders[i].items():
        k = shortlist if slot=="shortlist" else f"forum{slot}-{i}"
        pick = p.pick(k,order) if k in p.answers and p.posts[k].code!="?" else None
        result["ballots"][slot] = dict(id=k,order=order,pick=pick)
    if shortlist not in p.pending:
        result.update(chosen=p.pick(shortlist,p.orders[i]["shortlist"]),last=p.last[i])
    ruling = f"forumruling-{i}"
    if ruling in p.answers:
        result["ruling"] = p.posts[ruling].code
    return result


def assess(h,events,p,c,i,source):
    f = c["forum"]
    common = dict(story=c["id"],room=c["room"])
    gaps = {}
    if f["split"] is None:
        gaps["split"] = "unclear initial review"
    else:
        common["split"] = f["split"]
    grades = [("uses",f"post/{s}0-{i}","starting judgment") for s in c["order"]]
    for arm,rounds in f["branches"].items():
        if not rounds:
            continue
        last = rounds[-1]["edit"]
        check = events[last]["check"]
        h.add(f"branch/{arm}-{i}", "revision", source(last), mode="derived",
              facts=dict(**common,arm=arm,rounds=len(rounds),version=last,passed=check["passed"],
                         words=check["words"],reviews=1 if arm=="hold" else 4),
              links=[("from","post/"+last,"latest observed edit"),
                     ("uses","post/"+f["base"],"starting version"),*grades], gaps=gaps)
    if not f["ballots"]:
        return
    texts = list(versions(p,i).values())
    shape = f["identities"]
    for j,key in enumerate(texts):
        a,b = events[key]["check"],events[texts[shape.index(shape[j])]]["check"]
        require(all(a[t]==b[t] for t in (*prior.clinic_review.FIELDS,"words")),
                "same manuscript, different measurements")
    links = [*grades, *(("uses", "post/"+k, "candidate identity") for k in texts)]
    common["identical"] = f["identical"]
    if "chosen" in f:
        common.update(chosen=f["chosen"], passed=events[f["last"]]["check"]["passed"])
        links.append(("uses","post/"+f["ballots"]["shortlist"]["id"],"separate selection"))
    else:
        gaps.update(chosen="incomplete ballot wave",passed="no selection")
    if "ruling" in f:
        common["ruling"] = f["ruling"]
        links.append(("uses",f"post/forumruling-{i}","subsequent review"))
    else:
        gaps["ruling"] = "no supervisor response"
    sizes = set()
    for slot in forum.SLOTS:
        vote = f["ballots"][slot]
        k = vote["id"]
        facts = dict(common, slot=slot, first=vote["order"][0])
        unknown = gaps.copy()
        e = events.get(k)
        facts["attempts"] = e["attempts"] if e else 0
        if e:
            sizes.add(e["bytes"])
        if vote["pick"]:
            facts.update(pick=vote["pick"],position=int(e["code"]))
        else:
            reason = e.get("error","unclear vote") if e else "no observed attempt"
            unknown.update(pick=reason,position=reason)
        h.add(f"ballot/{slot}-{i}","forum",source(k),mode="derived",facts=facts,gaps=unknown,
              links=([("from","post/"+k,"anonymous ballot")] if e else [])+links)
    require(len(sizes)<=1,"different paired ballot lengths")


def decode_rows(*tables):
    return reconstruct(*tables)[:2]


def reconstruct(raw, parent, *before):
    lines = raw.decode("ascii").split("\n")
    version,seed,prev = lines[0].split(",")
    require(version in ("forum/v1","forum-interruption/v1") and lines[1]==appeal.HEADER
            and lines[-1]=="","invalid forum table")
    require(pin(parent)==prev, "wrong appeal table")
    h,data,plan = appeal.reconstruct(parent,*before)
    require(data["interrupted"], "expected interrupted appeal")
    missing = set()
    for line in lines[2:-1]:
        cells = line.split(",")
        require(len(cells)==14,"bad forum row")
        status = [] if cells[-1]=="unobserved" else cells[-1].split("+")
        require(cells[1]==str(len(status)) and all(s in appeal.ERRORS for s in status[:-1])
                and (not status or status[-1] in (*appeal.ERRORS,"ok")),"bad attempt list")
        if not status or status[-1]!="ok":
            missing.add(cells[0])
            require(cells[2] in ("?","-") and cells[3]=="?" and (status or cells[4]=="0")
                    and cells[6:-1]==["-"]*7, "unexpected fields on missing response")
    p, table = prior.board.schedule(lines[2:-1],14,plan,seed,forum_check.Capture,missing=missing)
    require(p.missing==missing and bool(missing)==(version=="forum-interruption/v1"),
            "unexpected forum ending")
    digest = pin(raw)
    def source(k):
        return f"forum.csv:{table[k][0]}#{digest}"

    cases,events = data["cases"],data["events"]
    for j,i in enumerate(p.active):
        c = cases[i]
        c["forum"] = outcome(p,c,i,j,table)
    for k,post in p.posts.items():
        cols = table[k][1]
        fields = cols[:-1]
        if post.turn.stage=="forumshortlist":
            fields[4] = "-"
        if cols[-1]=="unobserved":
            require(fields[4]=="-", "unexpected identities")
            continue
        c = cases[post.stories[0]]
        for j in dict.fromkeys(post.stories):
            cases[j]["events"].append(k)
        error = cols[-1].split("+")[-1] if k in missing else None
        if k in p.previous:
            arm = next(a for a in forum.ARMS if k.startswith(a))
            c = dict(c,rounds=c["forum"]["branches"][arm])
        prior.record(h,events,p,k,c,source(k),fields,error=error)
        events[k]["status"] = cols[-1]
    for i in p.active:
        assess(h,events,p,cases[i],i,source)
    return h,dict(revision=h.revision,seed=p.seed,cases=cases,events=events,interrupted=bool(missing)),p


def write_page(path,data):
    with path.open("x",encoding="utf-8") as out:
        out.writelines(prior.replay.viewer_chunks(data,template="forum.html",marker="__FORUM_DATA__"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--interrupted",action="store_true")
    for key in ("parent","hearing","board","clinic","council","original","out"):
        parser.add_argument("--"+key,type=Path,required=True)
    parser.add_argument("--private",action="store_true")
    args = parser.parse_args()
    require(not args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
            "use new scratch outside the checkout")
    tick = perf_counter()
    r = forum_check.Review(args.source,args.pin,args.parent,args.hearing,args.board,args.clinic,
                           args.council,args.original,interrupted=args.interrupted)
    r.check()
    print("Checked",len(r.events),"new attempts in",round(perf_counter()-tick,3),"s",flush=True)
    args.out.mkdir(mode=0o700)
    raw = tables(r)
    if args.private:
        with (args.out/"attempts.jsonl").open("xb") as f:
            r.h.write(f)
        print("Attempts inventory",r.h.revision,"observations",len(r.h),flush=True)
        answers = r.plan.answers.copy()
    del r
    gc.collect()
    h,data = decode_rows(*raw)
    print("Table",pin(raw[0]),"parent",pin(raw[1]),"inventory",h.revision,"observations",len(h),flush=True)
    for name,body in zip(TABLES,raw,strict=True):
        private(args.out/(name+".csv"),body)
    with (args.out/"history.jsonl").open("xb") as f:
        h.write(f)
    del h
    gc.collect()
    write_page(args.out/"forum.html",data)
    if args.private:
        for k,e in data["events"].items():
            if not e.get("missing"):
                a = answers[k.removeprefix("worker-")]
                e.update(choice=a.value,reason=a.reason)
        write_page(args.out/"private.html",data)
    print("Seconds",round(perf_counter()-tick,3))


if __name__=="__main__":
    main()
