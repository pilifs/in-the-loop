"""Reconstruct the editorial board from four tables. Only the private path reads manuscripts."""
import argparse
import gc
from pathlib import Path
from time import perf_counter

import board
import board_check
import clinic_review
import council_review
import replay
import room_review as room
from itl_inference import pin, require
from workshop import private

HEADER = "id,attempts,code,leading,identities,beats,open,middle,close,stale,changes,bytes"


def movement(before, after):
    parts = [text.split("|") for text in (before, after)]
    if any(len(row) != 12 or not all(x.strip() for x in row) for row in parts):
        return "-"
    return "".join(str(int(room.words(a) != room.words(b))) for a,b in zip(*parts))


def extract(review, parent):
    p = review.plan
    rows = [f"board/v1,{p.seed},{pin(parent)}", HEADER]
    for k,post in p.posts.items():
        a = p.answers[k]
        i,stage = post.stories[0],post.turn.stage
        cells = [k,review.events[a.id]["attempt"],post.code,room.leading(a.value,post.options)]
        shape = "-"
        if stage.startswith("read"):
            shape = room.identities(p.answers[f"{s}{stage[-1]}-{i}"].value for s in board.EDITS)
        cells.append(shape)
        if k in p.previous:
            before = p.answers[p.previous[k]].value
            old = p.parent.parent.parent.word[i]
            cells.extend(council_review.measure(before,a.value,p.word[i],old)[:5])
            first = a.id.rsplit("-",1)[0]+"-1"
            cells.extend((movement(before,a.value),review.h["prompt/"+first]["facts"]["bytes"]))
        else:
            cells.extend(["-"]*7)
        rows.append(",".join(map(str,cells)))
    return ("\n".join(rows)+"\n").encode("ascii")


def tables(review):
    old = review.parent
    original = room.extract(old.parent.original)
    council = council_review.extract(old.parent,original)
    clinic = clinic_review.extract(old,council)
    return extract(review,clinic),clinic,council,original


def decode_rows(raw, parent, council, original):
    return project(*reconstruct(raw, parent, council, original), pin(raw))


def reconstruct(raw, parent, council, original):
    lines = raw.decode("ascii").split("\n")
    version,seed,prior = lines[0].split(",")
    require(version=="board/v1" and lines[1]==HEADER and lines[-1]=="", "invalid board table")
    require(pin(parent)==prior,"wrong clinic table")
    h,data,previous,posts = clinic_review.reconstruct(parent,council,original)
    h,data = clinic_review.project(h,data,previous,posts,prior)
    return h, data, *schedule(lines[2:-1], 12, previous, seed, board.Board)


def schedule(lines, width, previous, seed, scheduler, *, missing=()):
    """Regenerate all dispatch decisions on the exact ordered table."""
    agents = board.studio.roster("mixed","swarm",len(previous.stories))
    table = {}
    for n,line in enumerate(lines,3):
        parts = line.split(",")
        require(len(parts)==width and parts[0] not in table and (parts[1] in ("1","2","3")
                or (parts[1]=="0" and parts[0] in missing)),
                "bad or duplicate post")
        table[parts[0]] = (n,parts[1:])

    def batch(turns):
        answers = {}
        for k in turns:
            require(k in table, "missing turn")
            code = table[k][1][1]
            options = p.posts[k].options
            require(code in (*options,"?") if options else code=="-", "unexpected vote")
            if k not in missing:
                answers[k] = board.studio.Contribution(k,code,"")
        if len(answers) != len(turns):
            from desk import IncompleteBatch
            raise IncompleteBatch(answers)
        return answers

    p = scheduler(agents,previous,int(seed),batch)
    p.play()
    require(list(table)==list(p.posts),"unexpected or reordered turn")
    return p, table


def debate(p, i, n):
    def code(stage):
        return p.posts[f"{stage}{n}-{i}"].code
    return dict(n=n, base=p.previous[f"brief{n}-{i}"], target=code("objectboard"),
                protect=code("stand"), memo=code("digest"), pick=p.picks[n,i],
                left=code("left"), right=code("right"), again=n<p.rounds[i])


def compare(counts, before, mask, row):
    """Unknown preservation when a version or the numbered demand is unclear."""
    changed = None
    if before["beats"] == counts["beats"] == 12:
        require(len(mask)==12 and set(mask)<={"0","1"}, "invalid change mask")
        changed = [j for j,v in enumerate(mask,1) if v=="1"]
        for positions,field in (([1],"open"),(range(2,12),"middle"),([12],"close"),(range(1,13),"stale")):
            require(any(j in changed for j in positions) or before[field]==counts[field],
                    "different count on unchanged spreads")
    else:
        require(mask=="-", "incomparable manuscripts")
    target, protect = row["target"],row["protect"]
    return dict(**counts, changed=changed,
                kept=None if changed is None or protect=="?" else int(protect) not in changed,
                addressed=None if changed is None or target=="?" else int(target) in changed)


def project(h, parent, p, table, digest):
    # Include only the earlier branch to the election in the page. The ledger
    # keeps both branches. The match can have the same winner as the election.
    prior = parent["events"]
    groups = {i:j for j,g in enumerate(p.parent.groups) for i in g}
    cases,events = [],{}
    for i,old in enumerate(parent["cases"]):
        keys = old["events"][:old["events"].index(f"advance-{groups[i]}")+1]
        events.update((k,prior[k]) for k in keys)
        cases.append(dict(id=old["id"], room=old["room"], theme=old["theme"], model=old["model"],
                          word=old["word"], old=old["old"], selected=old["selected"], active=i in p.active,
                          group=groups[i], finalist=i in p.finalists, base=p.base[i], last=p.last[i],
                          events=keys, rounds=[debate(p,i,n) for n in range(1,p.rounds[i]+1)]))

    for k,post in p.posts.items():
        line,(attempts,code,leading,shape,*values) = table[k]
        source = f"board.csv:{line}#{digest}"
        i = post.stories[0]
        c = cases[i]
        for j in dict.fromkeys(post.stories):
            cases[j]["events"].append(k)
        agent,stage = post.turn.agent,post.turn.stage
        require(leading==code if code!="?" else leading in (*post.options,"?"), "invalid leading word")
        facts = dict(agent=agent.name,model=room.MODELS[agent.model],stage=stage,attempts=int(attempts))
        parents = list(map(clinic_review.public_key,post.parents))
        fields = [v.field for v in post.turn.parents]
        e = events[k] = dict(id=k,**facts,parents=parents,fields=fields,code=code,leading=leading,
                             controls=post.controls,options=list(post.options),
                             story=c["id"] if len(set(post.stories))==1 else None)
        if e["story"]:
            facts.update(story=e["story"],room=c["room"])
        if post.options:
            facts.update(code=code,leading=leading)
        links = [("from","post/"+key,f"{j} {field}") for j,(key,field) in
                 enumerate(zip(parents,fields,strict=True),1)]
        prompt = h.add("prompt/"+k,"prompt",source,mode="derived",links=links,
                       facts=dict(stage=stage,capture="prepared",fields=fields),
                       gaps=dict(request="private client input",delivery="not observed"))
        controls = [("uses","post/"+key,"dispatch control") for key in post.controls]
        item = h.add("post/"+k,"post",source,facts=facts,
                     links=[("uses",prompt,"prepared fields"),*controls],gaps=dict(text="private contribution"))
        if k in p.previous:
            n = int(stage[-1])
            row = c["rounds"][n-1]
            checked = clinic_review.counts(values,c["old"]!=c["word"])
            before = events[row["base"]]["check"]
            e["check"] = compare(checked,before,values[5],row)
            e["bytes"] = room.number(values[6])
            require(e["bytes"]>0, "empty prepared input")
            facts.update(arm=stage[:-1],round=n,selected=c["selected"],base=row["base"],
                         base_passed=before["passed"],bytes=e["bytes"])
            gaps = {}
            if "?" not in (row["target"],row["protect"]):
                facts["conflict"] = row["target"]==row["protect"]
            else:
                gaps["conflict"] = "unclear critic or defender position"
            if "?" not in (row["protect"],row["memo"]):
                facts["relayed"] = row["protect"]==row["memo"]
            else:
                gaps["relayed"] = "unclear defense or memo position"
            for field,value in e["check"].items():
                if value is None:
                    gaps[field] = "incomparable texts" if e["check"]["changed"] is None else "unclear position"
                else:
                    facts[field] = value
            h.add(k,"retention",source,mode="derived",facts=facts,gaps=gaps,links=[
                ("from",item,"edited manuscript"), ("uses","post/"+row["base"],"previous version"),
                ("uses",f"post/objectboard{n}-{i}","requested change"), ("uses",f"post/stand{n}-{i}","defense"),
                ("uses",f"post/digest{n}-{i}","memo position"), ("uses",f"post/advance-{c['group']}","election")])
        else:
            require(values==["-"]*7, "unexpected edit data")
        if stage.startswith("read"):
            require(shape in ("111","112","121","122","123"), "invalid manuscript identities")
            n = int(stage[-1])
            edits = [events[f"{s}{n}-{i}"] for s in board.EDITS]
            require(edits[0]["bytes"]==edits[1]["bytes"]<edits[2]["bytes"], "different control sizes")
            for j,edit in enumerate(edits):
                require(edit["check"]==edits[shape.index(shape[j])]["check"], "different identical edits")
            c["rounds"][n-1]["identities"] = shape
            h.add(k,"ballot",source,mode="derived",facts=dict(story=c["id"],round=n,identities=shape,
                  pick=p.picks[n,i]),links=[("from",item,"reader ballot"),
                  *(("uses","post/"+x["id"],"exact manuscript identity") for x in edits)])
        else:
            require(shape=="-", "unexpected identities")
    return h,dict(revision=h.revision,seed=p.seed,cases=cases,events=events)


def page(data):
    return replay.viewer(data,template="board.html",marker="__BOARD_DATA__").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path,help="board.csv or private board directory")
    parser.add_argument("--parent",type=Path,required=True,help="clinic table or private directory")
    parser.add_argument("--council",type=Path,required=True)
    parser.add_argument("--original",type=Path,required=True)
    parser.add_argument("--pin",required=True,help="board.csv or private board lock digest")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--private",action="store_true",help="include manuscripts and private history")
    args = parser.parse_args()
    require(not args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
            "use new private scratch outside the checkout")
    tick = perf_counter()
    if args.source.is_dir():
        r = board_check.Review(args.source,args.pin,args.parent,args.council,args.original)
        r.check()
        raw = tables(r)
        print("Checked",len(r.events),"new attempts in",round(perf_counter()-tick,3),"s",flush=True)
        args.out.mkdir(mode=0o700)
        if args.private:
            with (args.out/"attempts.jsonl").open("xb") as f:
                r.h.write(f)
            print("Attempts inventory",r.h.revision,"observations",len(r.h))
            answers = r.plan.answers.copy()
        del r
        gc.collect()
    else:
        require(not args.private,"private input required")
        raw = [path.read_bytes() for path in (args.source,args.parent,args.council,args.original)]
        require(pin(raw[0])==args.pin,"wrong board table")
    h,data = decode_rows(*raw)
    if not args.source.is_dir():
        args.out.mkdir(mode=0o700)
    print("Table",pin(raw[0]),"parent",pin(raw[1]),"inventory",h.revision,"observations",len(h))
    for name,body in zip(("board","clinic","council","posts"),raw,strict=True):
        private(args.out/(name+".csv"),body)
    private(args.out/"history.jsonl",h.export())
    private(args.out/"board.html",page(data))
    if args.private:
        for k,event in data["events"].items():
            a = answers[k.removeprefix("worker-")]
            event.update(choice=a.value,reason=a.reason)
        private(args.out/"private.html",page(data))
    print("Seconds",round(perf_counter()-tick,3))


if __name__=="__main__":
    main()
