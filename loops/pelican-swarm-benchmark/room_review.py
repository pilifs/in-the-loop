"""Check a private writing room or reconstruct its text-free decisions and comparisons."""
import argparse
from collections import Counter
from pathlib import Path
import re
from time import perf_counter

import replay
import room_check
import rooms
from itl_inference import Ledger, encode, pin, require
from workshop import private

MANUSCRIPTS = ("draft", "edit1", *rooms.ARMS, "edit3", "edit4", "edit5", "edit6")
MODELS = {model: name for pair,names in zip(rooms.studio.providers.PROFILES["mixed"],
          (("Astra","Fable"),("Sol","Sonnet"),("Terra","Hydrogen"),("Haiku","Luna")))
          for (_,model),name in zip(pair,names)}
HEADER = "id,attempts,vote,beats,open,middle,close,earlier,reused,within,changed,challenger,defender,both,edits,leading"


def words(text):
    return re.findall(r"\w+", text.casefold())


def check(text, word):
    parts = text.split("|")
    n = len(parts) if all(part.strip() for part in parts) else 0
    counts = [words(part).count(word) for part in parts]
    return n, counts[0], sum(counts[1:-1]), counts[-1]


def pairs(*fields):
    result = set()
    for field in fields:
        tokens = words(field)
        result.update(zip(tokens,tokens[1:]))
    return result


def resurfacing(plan, i):
    def seen(*stages):
        return set().union(*(pairs(a.value,a.reason) for a in
                             (plan.answers[f"{s}-{i}"] for s in stages)))
    return seen("object1","reply1") - seen("draft","edit1","object2","reply2")


def previous(plan, post):
    return next(k for k in reversed(post.parents) if plan.posts[k].turn.stage in MANUSCRIPTS)


def movement(plan, key):
    """Compare adjacent manuscripts and the two immediately preceding arguments."""
    post = plan.posts[key]
    old = plan.answers[previous(plan,post)]
    challenge,reply = (plan.answers[k] for k in post.parents[-2:])
    new = plan.answers[key]
    def spreads(answer):
        return [words(t) for t in answer.value.split("|")]
    left,right = spreads(old),spreads(new)
    changed = max(len(left),len(right))-sum(a==b for a,b in zip(left,right))
    added = pairs(*new.value.split("|")) - pairs(old.value,old.reason)
    critic = added & pairs(challenge.value,challenge.reason)
    defense = added & pairs(reply.value,reply.reason)
    return changed,len(critic-defense),len(defense-critic),len(critic & defense)


LABELS = "123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def label(seen, value):
    """One character per version, even with ten or more distinct alternatives."""
    n = seen.setdefault(value,len(seen))
    require(n<len(LABELS),"too many versions for a single label")
    return LABELS[n]


def identities(values):
    """Label exact choice strings by first occurrence in the anonymous ballot."""
    seen = {}
    return "".join(label(seen,value) for value in values)


def leading(answer, options):
    """A proposed alternative parser. The original strict ballot alone controls the schedule."""
    if not options:
        return "-"
    word = re.match(r"\w+", answer.strip().upper())
    return word[0] if word and word[0] in options else "?"


def extract(review):
    """After checking the original attempts, release only bounded fields and counts."""
    p = review.plan
    candidates = {i:resurfacing(p,i) for i in p.stories}
    rows = [f"room-posts/v1,{len(p.stories)},{p.seed}", HEADER]
    for key,post in p.posts.items():
        a = p.answers[key]
        cells = [key, review.events[a.id]["attempt"], post.code]
        if post.turn.stage in MANUSCRIPTS:
            i = post.stories[0]
            cells.extend(check(a.value,p.word[i]))
        else:
            cells.extend(["-"]*4)
        if post.turn.stage in rooms.ARMS:
            eligible = candidates[i]
            cells.extend((len(eligible),len(eligible & pairs(a.value)),
                          len(eligible & pairs(*a.value.split("|")))))
        else:
            cells.extend(["-"]*3)
        cells.extend(movement(p,key) if post.turn.stage in MANUSCRIPTS[1:] else ["-"]*4)
        cells.append(identities(a.value for a in post.turn.parents) if post.turn.stage=="blind" else "-")
        cells.append(leading(a.value,post.options))
        rows.append(",".join(map(str,cells)))
    return ("\n".join(rows)+"\n").encode("ascii")


def number(text):
    require(re.fullmatch(r"0|[1-9][0-9]{0,8}", text), "expected a small nonnegative count")
    return int(text)


def story(i):
    return f"story-{i+1:04}"


def reconstruct(raw):
    """Regenerate the plan and all conditional selections. Never execute a source record."""
    lines = raw.decode("ascii").split("\n")
    schema, size, seed = lines[0].split(",")
    size, seed = number(size), int(seed)
    require(schema=="room-posts/v1" and size in (10,1000) and lines[1]==HEADER and lines[-1]=="",
            "unexpected room format")
    table = {}
    for line,s in enumerate(lines[2:-1],3):
        fields = s.split(",")
        require(len(fields)==16 and fields[0] not in table and fields[1] in ("1","2","3"),
                "malformed or repeated post")
        table[fields[0]] = (line,fields[1:])
    def batch(turns):
        answers = {}
        for k in turns:
            require(k in table, "missing room turn")
            code = table[k][1][1]
            options = p.posts[k].options
            require(code in (*options, "?") if options else code=="-", "unexpected vote")
            answers[k] = rooms.studio.Contribution(k, code, "")
        return answers
    p = rooms.Rooms(rooms.studio.roster("mixed","swarm",size), seed, batch)
    p.play()
    require(list(table)==list(p.posts), "unexpected, missing or reordered room turn")
    return p, table


def decode_rows(raw):
    return project(*reconstruct(raw),pin(raw))


def project(p, table, digest):
    h = Ledger()
    events, cases, eligible = {}, [], {}
    for i in p.stories:
        r = p.rooms_by_id[i]
        k = f"blind-{i}"
        pick = p.pick(k,p.order[i]) if p.posts[k].code!="?" else "?"
        cases.append(dict(id=story(i), room=r+1, theme=rooms.THEMES[r], word=p.word[i],
                          model=MODELS[p.members[i][0].model], pick=pick, rounds=p.rounds[i],
                          selected=i in p.finalists, events=[]))
    for key,post in p.posts.items():
        line,(attempts,code,*counts) = table[key]
        first = counts.pop()
        shape = counts.pop()
        source = f"posts.csv:{line}#{digest}"
        agent,stage = post.turn.agent, post.turn.stage
        fields = [a.field for a in post.turn.parents]
        ids = list(dict.fromkeys(post.stories))
        for i in ids:
            cases[i]["events"].append(key)
        single = len(ids)==1
        i = ids[0]
        facts = dict(agent=agent.name,model=MODELS[agent.model],stage=stage,attempts=int(attempts))
        event = events[key] = dict(id=key, **facts, parents=post.parents, fields=fields,
                                   controls=post.controls, story=story(i) if single else None,
                                   code=cases[i]["pick"] if stage=="blind" else code)
        if single:
            facts.update(story=story(i),room=cases[i]["room"])
        if code!="-":
            facts["code"] = code
        if stage=="blind":
            facts["pick"] = event["code"]
        # Use separate roots for routing and the ordered client inputs. Keep
        # post IDs external, including judgments. Never send a measured check.
        parents = [("from","post/"+k,f"{j+1} {field}") for j,(k,field) in
                   enumerate(zip(post.parents, fields, strict=True))]
        prompt = h.add("prompt/"+key,"prompt",source,mode="derived",links=parents,
                       facts=dict(stage=stage, capture="prepared", fields=fields),
                       gaps=dict(request="private client input",delivery="not observed"))
        links = [("uses",prompt,"prepared fields")] + [
            ("uses","post/"+k,"dispatch control") for k in post.controls]
        post_id = h.add("post/"+key,"post",source,facts=facts,links=links,
                        gaps=dict(text="private contribution"))
        cited = [("from",post_id,"recorded contribution")]
        if stage in MANUSCRIPTS:
            n,start,inside,end = map(number,counts[:4])
            require(n!=1 or (start==end and inside==0), "one segment counted twice differently")
            require(n!=2 or inside==0, "unexpected interior")
            passed = n==12 and start>0 and end>0 and inside==0
            event["check"] = dict(beats=n,open=start,middle=inside,close=end,passed=passed)
            facts.update(event["check"],word=p.word[i])
        else:
            require(counts[:4]==["-"]*4,"unexpected spread counts")
        if stage in rooms.ARMS:
            earlier,reused,within = map(number,counts[4:7])
            require(eligible.setdefault(i,earlier)==earlier and within<=reused<=earlier,
                    "inconsistent earlier phrase inventory")
            facts.update(earlier=earlier,reused=reused,within=within,returned=reused>0)
            event["check"].update(earlier=earlier,reused=reused,within=within,returned=reused>0)
            cited.extend(("uses", "post/"+k, "offline phrase comparison only")
                         for k in p.posts[f"full-{i}"].parents)
        else:
            require(counts[4:7]==["-"]*3, "unexpected earlier phrase counts")
        if stage in MANUSCRIPTS[1:]:
            changed,critic,defense,both = map(number,counts[7:])
            before = previous(p,post)
            old = events[before]["check"]["beats"]
            if old and n:
                require(abs(n-old)<=changed<=max(n,old),"impossible changed spread count")
            delta = dict(previous=before,changed=changed,challenger=critic,defender=defense,both=both)
            facts.update(delta)
            event["check"].update(delta)
            if stage not in rooms.ARMS:
                cited.extend(("uses","post/"+k,"offline revision comparison")
                             for k in (before,*post.parents[-2:]))
        else:
            require(counts[7:]==["-"]*4,"unexpected revision counts")
        if stage=="blind":
            require(shape in ("111","112","121","122","123"), "invalid ballot identities")
            for j,a in enumerate(post.parents):
                for m in range(j):
                    if shape[m]==shape[j]:
                        require(events[a]["check"]==events[post.parents[m]]["check"],
                                "identical edits have different checks")
            facts.update(identities=shape,distinct=len(set(shape)))
            event.update(identities=shape,distinct=len(set(shape)))
            cited.extend(("uses","post/"+k,"compare choice text only") for k in post.parents)
        else:
            require(shape=="-", "unexpected ballot identities")
        require(first==code if code!="?" else first in (*post.options,"?"), "invalid leading vote")
        if post.options:
            facts["leading"] = event["leading"] = first
        if stage in ("vote4","vote5"):
            facts["extra_round"] = event["extra_round"] = first=="AGAIN" and code!="AGAIN"
        h.add(key,"manuscript" if stage in MANUSCRIPTS else "decision", source,
              mode="derived",facts=facts,links=cited)
    return h, dict(revision=h.revision,seed=p.seed,cases=cases,events=events)


def page(data):
    return replay.viewer(data, template="room.html", marker="__ROOM_DATA__").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("--pin",required=True,help="digest of lock.json or posts.csv")
    parser.add_argument("--out",type=Path,required=True,help="fresh directory outside checkout")
    parser.add_argument("--private",action="store_true",help="also write the private text page and attempt history")
    args = parser.parse_args()
    tick = perf_counter()
    directory = args.source.is_dir()
    if directory:
        review = room_check.Review(args.source,args.pin)
        plan = review.check()
        raw = extract(review)
        print("Checked",len(review.events),"attempts in",round(perf_counter()-tick,3),"s",flush=True)
    else:
        raw = args.source.read_bytes()
        require(not args.private and pin(raw)==args.pin,"wrong public pin or private input required")
    h,data = decode_rows(raw)
    print("Posts",pin(raw),"inventory",h.revision,"observations",len(h),flush=True)
    print("Worker rounds",dict(Counter(c["rounds"] for c in data["cases"])))
    args.out.mkdir(mode=0o700)
    private(args.out/"posts.csv",raw)
    private(args.out/"history.jsonl",h.export())
    private(args.out/"room.html",page(data))
    if args.private:
        for key,a in plan.answers.items():
            data["events"][key].update(choice=a.value,reason=a.reason)
        private(args.out/"private.html",page(data))
        private(args.out/"attempts.jsonl",review.h.export())
        print("Attempts inventory",review.h.revision,"observations",len(review.h))
    print("Seconds",round(perf_counter()-tick,3))


if __name__=="__main__":
    main()
