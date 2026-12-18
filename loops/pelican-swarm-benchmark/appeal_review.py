"""Rebuild the four-reader trial from six tables or check a private recording."""
import argparse
import gc
from pathlib import Path
from time import perf_counter

import appeal
import appeal_check
import hearing_review as prior
import room_review as room
from itl_inference import pin, require
from workshop import private

TABLES = ("appeal", *prior.TABLES)


def editions(p, i):
    return [p.base[i], *(f"rework{n}-{i}" for n in range(1, p.rounds[i]+1))]


HEADER = prior.HEADER+",status"
ERRORS = ("invalid response","timeout","provider limit","other failure")


def attempts(review,k):
    p = review.plan
    post = p.posts[k]
    base = f"{post.turn.agent.name}-{k}-"
    status = []
    for n in range(1,4):
        event = review.events.get(base+str(n))
        if event:
            error = event["error"]
            status.append("ok" if event["ok"] else error if error in ERRORS else "other failure")
    size = review.h["prompt/"+base+"1"]["facts"]["bytes"] if status else 0
    leading = room.leading(p.answers[k].value,post.options) if k in p.answers else "?"
    return status,size,leading


def tables(review):
    parent = prior.tables(review.parent)
    p = review.plan
    schema = "appeal-interruption" if review.interrupted else "appeal"
    rows = [f"{schema}/v1,{p.seed},{pin(parent[0])}", HEADER]
    for k,post in p.posts.items():
        i = post.stories[0]
        status, size, leading = attempts(review,k)
        shape = "-"
        if k in p.previous:
            keys = editions(p,i)[:int(post.turn.stage[-1])+1]
            shape = room.identities(p.answers[j].value for j in keys)
        row = [k,len(status),post.code,leading,size,shape,*prior.metrics(p,k,i),"+".join(status) or "unobserved"]
        rows.append(",".join(map(str,row)))
    return ("\n".join(rows)+"\n").encode("ascii"), *parent


def debate(p, i, n):
    def read(version):
        return {s:p.posts[f"{s}{version}-{i}"].code for s in appeal.SLOTS}

    def vote(stage):
        post = p.posts.get(f"{stage}{n}-{i}")
        return post.code if post else None

    edit = f"rework{n}-{i}"
    return dict(n=n, base=p.previous[edit], edit=edit, before=read(n-1), after=read(n),
                target=vote("clash"), protect=vote("guard"), left=vote("protest"),
                right=vote("concede"), again=n<p.rounds[i] if vote("protest") else None)


def assess(h, events, p, c, i, table, digest):
    shape, lengths = "1", []
    versions = editions(p, i)
    for n, manuscript in enumerate(versions):
        keys = [f"{s}{n}-{i}" for s in appeal.SLOTS]
        sizes = {events[k]["bytes"] for k in keys if k in events}
        require(len(sizes)<=1, "different input lengths for one version")
        lengths.append(next(iter(sizes),None))
        check = events[manuscript]["check"]
        if n:
            updated = table[manuscript][1][4]
            require(updated[:-1]==shape and room.identities(updated)==updated, "bad version identities")
            shape = updated
            r = c["rounds"][n-1]
            r["identical"] = shape[n-1]==shape[n]
            if r["identical"]:
                require(not check["changed"], "different spreads on unchanged manuscript")
            first = shape.index(shape[n])
            if first < n:
                other = events[versions[first]]["check"]
                require((not lengths[n] or lengths[first]==lengths[n]) and all(other[k]==check[k] for k in
                        (*prior.clinic_review.FIELDS,"words")), "identical versions differ")
        for s, k in zip(appeal.SLOTS, keys, strict=True):
            line, columns = table[k]
            source = f"appeal.csv:{line}#{digest}"
            e = events.get(k)
            observed = k in p.answers
            shown = observed and k not in p.pending and (c["access"]=="four" or s==c["lead"])
            facts = dict(story=c["id"], room=c["room"], group=c["group"], author=c["model"],
                         version=n, slot=s, reader=room.MODELS[p.readers[i,s].model], status=columns[-1],
                         attempts=int(columns[0]), access=c["access"], disclosed=shown,
                         passed=check["passed"], manuscript=manuscript, text_group=shape[n])
            gaps = {}
            links = [("uses","post/"+manuscript,"planned version"), ("uses","post/"+c["issue"],"fixed test")]
            if e:
                links.append(("from","post/"+k,"recorded result"))
            if observed:
                facts["grade"] = e["code"]
                if e["code"]=="?":
                    gaps["yes"] = "unclear judgment"
                else:
                    facts["yes"] = e["code"]=="YES"
            else:
                gaps["yes"] = e["error"] if e else "no recorded attempt"
            if c["last"]:
                facts["chosen"] = c["last"]==manuscript
                links.append(("uses",f"post/recallvote-{i}","subsequent ballot"))
            else:
                gaps["chosen"] = "no worker ballot"
            h.add("reading/"+k, "appeal", source, mode="derived" if observed else "gap",
                  facts=facts, gaps=gaps, links=links)
    c["identities"] = shape


def missing_slots(lines):
    missing = set()
    for line in lines:
        cells = line.split(",")
        require(len(cells)==14, "wrong appeal row width")
        k, attempts, code, leading, size, shape, *rest = cells
        status = [] if cells[-1]=="unobserved" else cells[-1].split("+")
        require(attempts==str(len(status)) and all(x in ERRORS for x in status[:-1])
                and (not status or status[-1] in (*ERRORS,"ok")), "invalid attempts")
        if not status or status[-1]!="ok":
            require(code==leading=="?" and shape=="-" and rest[:-1]==["-"]*7
                    and (bool(status) or size=="0"), "unexpected missing fields")
            missing.add(k)
    return missing


def decode_rows(*tables):
    h, data, _ = reconstruct(*tables)
    return h, data


def reconstruct(raw, parent, *before):
    lines = raw.decode("ascii").split("\n")
    version, seed, prev = lines[0].split(",")
    require(version in ("appeal/v1","appeal-interruption/v1") and lines[1]==HEADER and lines[-1]=="", "invalid appeal table")
    require(pin(parent)==prev, "wrong hearing table")
    h, old, plan, table = prior.reconstruct(parent, *before)
    h, old = prior.project(h, old, plan, table, prev)
    missing = missing_slots(lines[2:-1])
    interrupted = version=="appeal-interruption/v1"
    require(interrupted==bool(missing), "unexpected missing readings")
    p, table = prior.board.schedule(lines[2:-1], 14, plan, seed, appeal_check.Capture, missing=missing)
    require(p.missing==missing, "wrong stopping point")
    digest = pin(raw)
    cases, events = [], {}
    for i, earlier in enumerate(old["cases"]):
        keys = earlier["events"].copy()
        c = dict(earlier, events=keys, hearing=earlier["rounds"], rounds=[])
        if c["active"]:
            del keys[keys.index(f"duel-{c['group']}"):]
            c.update(base=p.base[i], last=None if interrupted else p.last[i], finalist=i in p.finalists,
                     access=p.access[i], order=p.order[i], lead=p.order[i][0], issue=f"issue-{i}",
                     rounds=[debate(p,i,n) for n in range(1,p.rounds[i]+1)])
        cases.append(c)
        events.update((k, old["events"][k]) for k in keys)
    for k, post in p.posts.items():
        i = post.stories[0]
        line, columns = table[k]
        source = f"appeal.csv:{line}#{digest}"
        if columns[-1]=="unobserved":
            continue
        for j in dict.fromkeys(post.stories):
            cases[j]["events"].append(k)
        fields = columns[:-1]
        if k in p.previous:
            fields[4] = "-"  # assessed across editions below
        error = columns[-1].split("+")[-1] if k in missing else None
        prior.record(h, events, p, k, cases[i], source, fields, error=error)
        events[k]["status"] = columns[-1]
    for i in p.active:
        assess(h, events, p, cases[i], i, table, digest)
    return h, dict(revision=h.revision, seed=p.seed, cases=cases, events=events, interrupted=interrupted), p


def write_page(path, data):
    with path.open("x", encoding="utf-8") as out:
        out.writelines(prior.replay.viewer_chunks(data, template="appeal.html", marker="__APPEAL_DATA__"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--interrupted", action="store_true")
    for key in ("parent","board","clinic","council","original","out"):
        parser.add_argument("--"+key, type=Path, required=True)
    parser.add_argument("--private", action="store_true")
    args = parser.parse_args()
    require(not args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
            "use new scratch outside the checkout")
    tick = perf_counter()
    r = appeal_check.Review(args.source, args.pin, args.parent, args.board, args.clinic,
                            args.council, args.original, interrupted=args.interrupted)
    r.check()
    print("Checked", len(r.events), "new attempts in", round(perf_counter()-tick,3), "s", flush=True)
    args.out.mkdir(mode=0o700)
    raw = tables(r)
    if args.private:
        with (args.out/"attempts.jsonl").open("xb") as f:
            r.h.write(f)
        print("Attempts inventory", r.h.revision, "observations", len(r.h))
        answers = r.plan.answers.copy()
    del r
    gc.collect()
    h, data = decode_rows(*raw)
    print("Interrupted" if args.interrupted else "Complete", "table", pin(raw[0]), "parent", pin(raw[1]), "inventory", h.revision, "observations", len(h))
    for name, body in zip(TABLES,raw,strict=True):
        private(args.out/(name+".csv"),body)
    with (args.out/"history.jsonl").open("xb") as f:
        h.write(f)
    del h
    gc.collect()
    write_page(args.out/"appeal.html",data)
    if args.private:
        for k,e in data["events"].items():
            if e.get("missing"):
                continue
            a = answers[k.removeprefix("worker-")]
            e.update(choice=a.value,reason=a.reason)
        write_page(args.out/"private.html",data)
    print("Seconds",round(perf_counter()-tick,3))


if __name__ == "__main__":
    main()
