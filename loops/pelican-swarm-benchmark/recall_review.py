"""Verify a private continuation and reconstruct the same dispatch from public counts."""
import argparse
import gc
from pathlib import Path
from time import perf_counter

import appeal_review
import board_review
import focus
import focus_review
import forum
import forum_review
import hearing_check
import hearing_review
import recall
import room_review
from itl_inference import pin, require

QUESTION = dict(kind="recall-decision", by=["story","branch","speaker"], arm="view",
                arms=list(recall.VIEWS), measure="more")
HEADER = appeal_review.HEADER+",copied,triples"


ARGUMENTS = ("object","guard","answer","mediate")


def triples(*fields):
    """Distinct triples. Do not join adjacent fields or cross spread boundaries."""
    found = set()
    for field in fields:
        for part in field.split("|"):
            words = room_review.words(part)
            found.update(zip(words,words[1:],words[2:]))
    return found


def matches(p,k):
    """Assign text overlaps to the first supplied contribution with that phrase."""
    # The author receives all earlier posts, four arguments, then the old book again.
    inputs = p.posts[k].parents
    require(inputs[-1]==p.previous[k] and inputs[-1] in inputs[:-5],"missing earlier draft")
    remaining = triples(p.answers[k].value)
    counts = []
    for j,source in enumerate(inputs[:-1]):
        a = p.answers[source]
        seen = triples(a.value,a.reason)
        if j>=len(inputs)-5:
            counts.append(len(remaining & seen))
        remaining -= seen
    return "+".join(map(str,counts))


def record_phrases(h,k,e,source,text):
    if "check" not in e:
        require(text=="-","unexpected phrase comparison")
        return
    counts = [room_review.number(v) for v in text.split("+")]
    require(len(counts)==4 and sum(counts)<=max(0,e["check"]["words"]-2),"bad phrase counts")
    by_turn = e["check"]["phrases"] = dict(zip(ARGUMENTS,counts))
    h.add("overlap/"+k,"overlap",source,mode="derived",facts=dict(**by_turn,story=e["story"]),
          links=[("from","post/"+k,"rewrite"),("uses","prompt/"+k,"prior contributions"),
                 *(("uses","post/"+s,role) for s,role in zip(e["parents"][-5:-1],ARGUMENTS,strict=True))],
          gaps=dict(text="word triples counted on private inputs"))


class Source(focus.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "recall", 12, recall, Source
    form = staticmethod(recall.form)

    def check(self):
        require(self.contract["seed"]==recall.SEED,"wrong recall seed")
        p = self.plan = recall.Recall(self.agents,self.parent.plan,recall.SEED,self.batch)
        p.play()
        require(len(self.events)==len(self.lines),"extra recall attempts")
        for arm,i in p.logs:
            for s in recall.SPEAKERS:
                short,echo,linked = (self.initial[f"{arm}{v}{s}-{i}"] for v in recall.VIEWS)
                require(short==echo and (linked!=short)==bool(p.opened[arm,i]),
                        "repeated inputs or retrieved packet differ")
        return p

    def table(self):
        p = self.plan
        rows = [f"recall/v1,{p.seed},{self.parent.digest}", HEADER]
        for k,post in p.posts.items():
            i = post.stories[0]
            statuses,size,leading = appeal_review.attempts(self,k)
            shape = copied = "-"
            if post.turn.stage=="recallvote":
                shape = room_review.identities(p.answers[j].value for j in p.versions(i).values())
            elif k in p.previous:
                shape = room_review.identities(p.answers[j].value for j in (p.previous[k],k))
            if post.options in (recall.VOTES, ("READERS","FIRST","PASS")):
                draft = p.feedback[k] if k in p.feedback else post.parents[5]
                copied = int(p.answers[k].value==p.answers[draft].value)
            cells = [k,len(statuses),post.code,leading,size,shape,*hearing_review.metrics(p,k,i),
                     "+".join(statuses),copied,matches(p,k) if k in p.previous else "-"]
            rows.append(",".join(map(str,cells)))
        return ("\n".join(rows)+"\n").encode("ascii")


def restore_focus(h,data,parent,raw,expected):
    """Restore the schedule after validating each decision in the compact table."""
    focus_review.project(raw,h,data,expected)
    agents = recall.board.studio.roster("mixed","swarm",len(parent.stories))

    def batch(turns):
        return {k:recall.board.studio.Contribution(k,h["post/"+k]["facts"]["code"],"") for k in turns}

    p = focus.Focus(agents,parent,focus.SEED,batch)
    p.play()
    for k,post in p.posts.items():
        i = post.stories[0]
        facts = h["post/"+k]["facts"]
        # The earlier clinic disambiguates its worker defense from the
        # department head's turn. Use the already projected public names.
        prompt = h["prompt/"+k]
        parents = [link[1].removeprefix("post/") for link in prompt["links"][:-1]]
        require(len(parents)==len(post.parents) and all(j in data["events"] for j in parents),
                "unknown earlier worker in the repeated history")
        data["cases"][i]["events"].append(k)
        data["events"][k] = dict(id=k, **facts, bytes=prompt["facts"]["bytes"],
                                 parents=parents, fields=["review"]*len(parents),
                                 task=post.turn.task, controls=post.controls, options=list(post.options),
                                 feedback=p.feedback[k])
    return p


def branch(p,arm,i):
    def code(stage,n):
        return p.posts[f"{arm}{stage}{n}-{i}"].code

    lookup = f"{arm}lookup-{i}"
    votes = {s:{v:f"{arm}{v}{s}-{i}" for v in recall.VIEWS} for s in recall.SPEAKERS}
    rounds = []
    for n in range(1,p.rounds[arm,i]+1):
        edit = f"{arm}rewrite{n}-{i}"
        rounds.append(dict(n=n,base=p.previous[edit],edit=edit,target=code("object",n),
                           protect=code("guard",n),left=code("critic",n),right=code("defender",n),
                           again=n<p.rounds[arm,i]))
    return dict(base=f"{arm}draft3-{i}", lookup=lookup, request=p.posts[lookup].code,
                opened=p.opened[arm,i], votes=votes, rounds=rounds, last=p.books[arm,i])


def assess(h,events,c,source):
    r = c["recall"]
    books = [r["branches"][s.removesuffix("3")]["base" if s.endswith("3") else "last"]
             for s in recall.SLOTS]
    shape = r["identities"]
    require(len(shape)==4 and room_review.identities(shape)==shape,"invalid text identities")
    for j,k in enumerate(books):
        other = books[shape.index(shape[j])]
        require(shape[j]==shape[books.index(k)] and all(events[k]["check"][f]==events[other]["check"][f]
                for f in (*hearing_review.clinic_review.FIELDS,"words")), "inconsistent ballot identities")
    for arm,b in r["branches"].items():
        for speaker,votes in b["votes"].items():
            sizes = [events[votes[v]]["bytes"] for v in recall.VIEWS]
            require(sizes[0]==sizes[1] and (sizes[2]>sizes[0] if b["opened"] else sizes[2]==sizes[0]),
                    "inconsistent archive sizes")
            for view,k in votes.items():
                e = events[k]
                facts = dict(story=c["id"],branch=arm,room=c["room"],speaker=speaker,view=view,
                             request=b["request"],retrieved=bool(b["opened"]),
                             included=bool(b["opened"]) and view=="linked",bytes=e["bytes"],
                             clear=e["code"]!="?",code=e["code"],copy=e["copy"],attempts=e["attempts"])
                gaps = {}
                if facts["clear"]:
                    facts["more"] = e["code"]=="MORE"
                else:
                    gaps["more"] = "no exact MORE or DONE"
                h.add("decision/"+k,"recall-decision",source(k),mode="derived",facts=facts,gaps=gaps,
                      links=[("from","post/"+k,"worker response"),("uses","post/"+b["lookup"],"request"),
                             ("uses","post/"+b["base"],"draft compared")])


def decode_rows(raw,parent,*before):
    return reconstruct(raw,parent,*before)[:2]


def reconstruct(raw,parent,*before):
    lines = raw.decode("ascii").split("\n")
    require(lines[:2]==[f"recall/v1,{recall.SEED},{pin(parent)}",HEADER] and lines[-1]=="",
            "wrong recall source")
    for line in lines[2:-1]:
        fields = line.split(",")
        require(len(fields)==16,"bad recall row")
        attempts = fields[-3].split("+")
        require(str(len(attempts))==fields[1] and attempts[-1]=="ok"
                and all(s in appeal_review.ERRORS for s in attempts[:-1]),"bad recall attempts")
    h,data,prior = forum_review.reconstruct(*before)
    previous = restore_focus(h,data,prior,parent,pin(before[0]))
    base = h.revision
    p,table = board_review.schedule(lines[2:-1],16,previous,recall.SEED,recall.Recall)
    cases,events = data["cases"],data["events"]
    digest = pin(raw)

    def source(k):
        return f"recall.csv:{table[k][0]}#{digest}"

    for j,i in enumerate(p.active):
        ballot = f"recallvote-{j}"
        cases[i]["recall"] = dict(branches={a:branch(p,a,i) for a in forum.ARMS},
                                  order=p.orders[i],chosen=p.pick(ballot,p.orders[i]),last=p.last[i],
                                  ballot=ballot,ruling=p.posts[f"recallruling-{i}"].code,
                                  identities=table[ballot][1][4])
    for k,post in p.posts.items():
        for j in dict.fromkeys(post.stories):
            cases[j]["events"].append(k)
        c = cases[post.stories[0]]
        *fields,status,copied,phrases = table[k][1]
        if post.turn.stage=="recallvote":
            fields[4] = "-"
        if k in p.previous:
            identities,fields[4] = fields[4],"-"
            require(identities in ("11","12"),"invalid rewrite identity")
            arm = next(a for a in forum.ARMS if k.startswith(a))
            c = dict(c,rounds=c["recall"]["branches"][arm]["rounds"])
        hearing_review.record(h,events,p,k,c,source(k),fields)
        e = events[k]
        record_phrases(h,k,e,source(k),phrases)
        if k in p.previous:
            check = e["check"]
            check["identical"] = identities=="11"
            if check["identical"]:
                before = events[p.previous[k]]["check"]
                require(not check["changed"] and not any(check["phrases"].values()) and
                        all(check[f]==before[f] for f in (*hearing_review.clinic_review.FIELDS,"words")),
                        "different measurements for unchanged draft")
            h.add("rewrite/"+k,"rewrite",source(k),mode="derived",
                  facts=dict(story=c["id"],branch=arm,round=int(post.turn.stage[-1]),
                             identical=check["identical"],passed=check["passed"],words=check["words"]),
                  links=[("from","post/"+k,"new response"),("from","post/"+p.previous[k],"previous draft"),
                         ("uses","overlap/"+k,"phrase counts")])
        e.update(task=post.turn.task,status=status)
        if post.options in (recall.VOTES,("READERS","FIRST","PASS")):
            require(copied in ("0","1"),"expected draft comparison")
            e["copy"] = copied=="1"
        else:
            require(copied=="-","unexpected draft comparison")
    for i in p.active:
        assess(h,events,cases[i],source)
    return h,dict(data,revision=h.revision,parent=base,seed=p.seed),p


def write_page(path,data):
    with path.open("x",encoding="utf-8") as out:
        out.writelines(hearing_review.replay.viewer_chunks(data,template="recall.html",marker="__RECALL_DATA__"))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source","focus","forum","appeal","hearing","board","clinic","council","original","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--private",action="store_true")
    a = parser.parse_args()
    require(not a.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]),"use private scratch")
    start = perf_counter()
    r = Review(a.source,a.pin,a.focus,a.forum,a.appeal,a.hearing,a.board,a.clinic,a.council,a.original)
    p = r.check()
    print("Checked",len(r.events),"new attempts in",round(perf_counter()-start,3),"seconds",flush=True)
    a.out.mkdir(mode=0o700)
    table = r.table()
    (a.out/"recall.csv").write_bytes(table)
    print("Table",pin(table),"parent",r.parent.digest,"observations",len(r.h),r.h.revision,flush=True)
    if a.private:
        with (a.out/"attempts.jsonl").open("xb") as stream:
            r.h.write(stream)
        answers = p.answers.copy()
        del r,p
        gc.collect()
        root = Path(__file__).resolve().parent
        raw = [(root/(s+"-study")/(s+".csv")).read_bytes() for s in forum_review.TABLES[:-1]]
        h,data = decode_rows(table,(root/"forum-study/focus.csv").read_bytes(),*raw,
                             (root/"room-study/posts.csv").read_bytes())
        for k,e in data["events"].items():
            if not e.get("missing"):
                ans = answers[k.removeprefix("worker-")]
                e.update(choice=ans.value,reason=ans.reason)
        write_page(a.out/"private.html",data)
        print("Public revision",h.revision,"observations",len(h),flush=True)
    print("Seconds",round(perf_counter()-start,3))
