"""Reopen the clinic offline, using checked originals or the three portable tables."""
import argparse
import gc
import os
from pathlib import Path
from time import perf_counter

import clinic
import clinic_check
import council
import council_review
import replay
import room_review as room
from itl_inference import pin, require
from workshop import private

HEADER = "id,attempts,code,leading,identities,beats,open,middle,close,stale,changed,interior,identical"
FIELDS = ("beats", "open", "middle", "close", "stale", "passed")


def interior(before, after):
    """A positional comparison of the ten interior spreads needs comparable manuscripts."""
    a, b = before.split("|"), after.split("|")
    if len(a) != 12 or len(b) != 12 or not all(t.strip() for t in a+b):
        return "-"
    return sum(room.words(x) != room.words(y) for x, y in zip(a[1:-1], b[1:-1]))


def extract(review, parent):
    p = review.plan
    rows = [f"clinic/v1,{p.seed},{pin(parent)}", HEADER]
    for k, post in p.posts.items():
        a = p.answers[k]
        i = post.stories[0]
        cells = [k, review.events[a.id]["attempt"], post.code, room.leading(a.value, post.options)]
        shape = "-"
        if post.turn.stage == "choose":
            shape = room.identities(p.answers[f"{s}-{i}"].value for s in clinic.EDITS)
        cells.append(shape)
        if k in p.previous:
            before = p.answers[p.previous[k]].value
            cells.extend(council_review.measure(before, a.value, p.word[i], p.parent.parent.word[i]))
            cells.extend((interior(before, a.value), int(before == a.value)))
        else:
            cells.extend(["-"] * 8)
        rows.append(",".join(map(str, cells)))
    return ("\n".join(rows)+"\n").encode("ascii")


def counts(fields, changed):
    n, start, inside, end, stale = map(room.number, fields[:5])
    require(n != 1 or (start == end and inside == 0), "invalid single spread counts")
    require(n != 2 or inside == 0, "invalid interior")
    require(not stale or changed, "unexpected stale count")
    return dict(beats=n, open=start, middle=inside, close=end, stale=stale,
                passed=n == 12 and start > 0 and end > 0 and not inside and not stale)


def reconstruct(raw, parent, original):
    lines = raw.decode("ascii").split("\n")
    version, seed, prior = lines[0].split(",")
    require(version == "clinic/v1" and lines[1] == HEADER and lines[-1] == "", "invalid clinic table")
    require(pin(parent) == prior, "wrong council table")
    h, data, previous, posts = council_review.reconstruct(parent, original)
    h, data = council_review.project(h, data, previous, posts, prior)
    agents = clinic.studio.roster("mixed", "swarm", len(previous.stories))
    table = {}
    for n, line in enumerate(lines[2:-1], 3):
        parts = line.split(",")
        require(len(parts) == 13 and parts[0] not in table and parts[1] in ("1","2","3"),
                "bad or duplicate post")
        table[parts[0]] = (n, parts[1:])

    def batch(turns):
        answers = {}
        for key in turns:
            require(key in table, "missing clinic turn")
            code = table[key][1][1]
            options = p.posts[key].options
            require(code in (*options, "?") if options else code == "-", "unexpected vote")
            answers[key] = clinic.studio.Contribution(key, code, "")
        return answers

    def measure(key, i):
        if key == p.base[i]:
            return data["events"][key]["check"]
        return counts(table[key][1][4:], p.word[i] != previous.parent.word[i])

    p = clinic.Clinic(agents, previous, int(seed), batch, measure=measure)
    p.play()
    require(list(table) == list(p.posts), "unexpected, missing or reordered clinic turn")
    return h, data, p, table


def decode_rows(raw, parent, original):
    return project(*reconstruct(raw, parent, original), pin(raw))


def public_key(key):
    # In rooms, defend-0 names a department head. A new worker defense
    # must not shadow it even though both private stages are named defend.
    return "worker-" + key if key.startswith("defend-") else key


def project(h, parent, p, table, digest):
    # Retain all observations in h. Only include the earlier branch through
    # the first vote in this edition's display. Each prompt lists exact inputs.
    initial = ("draft", "object1", "reply1", "edit1", "object2", "reply2", *room.rooms.ARMS,
               "blind", "request", *council.EDITS, "forward")
    events = {k:e for k,e in parent["events"].items() if e["stage"] in initial}
    cases, reported = [], set()
    for i, old in enumerate(parent["cases"]):
        chosen = f"{p.picks[i]}-{i}"
        cases.append(dict(id=old["id"], room=old["room"], theme=old["theme"], model=old["model"],
                          old=old["old"], word=p.word[i], base=p.base[i], ask=p.posts[f"fault-{i}"].code,
                          pick=p.picks[i], chosen=chosen, appeal=p.posts[f"appeal-{i}"].code,
                          reopened=i in p.reopened, events=[k for k in old["events"] if k in events],
                          selected=i in p.finalists, rounds=p.rounds[i], last=p.last[i]))

    for k, post in p.posts.items():
        line, (attempts, code, leading, shape, *values) = table[k]
        job = k
        k = public_key(job)
        source = f"clinic.csv:{line}#{digest}"
        agent, stage = post.turn.agent, post.turn.stage
        for i in dict.fromkeys(post.stories):
            cases[i]["events"].append(k)
        i = post.stories[0]
        case = cases[i]
        fields = [item.field for item in post.turn.parents[:len(post.parents)]]
        facts = dict(agent=agent.name, model=room.MODELS[agent.model], stage=stage, attempts=int(attempts))
        e = events[k] = dict(id=k, **facts, parents=list(map(public_key,post.parents)), fields=fields, code=code,
                             controls=post.controls, options=list(post.options),
                             story=case["id"] if len(set(post.stories)) == 1 else None)
        if e["story"]:
            facts.update(story=e["story"], room=case["room"])
        if post.options:
            facts["code"] = code
        require(leading == code if code != "?" else leading in (*post.options, "?"), "invalid leading word")
        parents = [("from", "post/"+key, f"{j+1} {field}") for j,(key,field) in
                   enumerate(zip(e["parents"], fields, strict=True))]
        if k in p.feedback:
            ref = e["feedback"] = p.feedback[k]
            if ref not in reported:
                reported.add(ref)
                checked = {name:events[ref]["check"][name] for name in FIELDS}
                h.add("test/"+ref, "check", "clinic/literal-v1", mode="derived",
                      facts=dict(**checked, story=case["id"], old=case["old"], word=case["word"],
                                 report=clinic.report(checked, case["word"], case["old"])),
                      links=[("from", "post/"+ref, "whole manuscript, counts from private projection")],
                      gaps=dict(text="manuscript withheld"))
            parents.append(("from", "test/"+ref, "literal check supplied last"))
        prompt = h.add("prompt/"+k, "prompt", source, mode="derived", links=parents,
                       facts=dict(stage=stage, capture="prepared", fields=fields+(["check"] if k in p.feedback else [])),
                       gaps=dict(request="private client input", delivery="not observed"))
        links = [("uses", prompt, "prepared fields")]
        links.extend(("uses", "post/"+key, "dispatch control") for key in post.controls)
        links.extend(("uses", "test/"+ref, "reopen on miss or FIX") for ref in clinic_check.gates(p,job))
        post_id = h.add("post/"+k, "post", source, facts=facts, links=links,
                        gaps=dict(text="private contribution"))
        cited = [("from", post_id, "recorded contribution")]
        if post.options:
            facts["leading"] = e["leading"] = leading
        if k in p.previous:
            before = p.previous[k]
            base = events[case["base"]]["check"]
            facts.update(ask=case["ask"], swapped=case["word"]!=case["old"], base_passed=base["passed"])
            checked = counts(values, facts["swapped"])
            old, new = events[before]["check"]["beats"], checked["beats"]
            change = room.number(values[5])
            if old and new:
                require(abs(new-old) <= change <= max(new,old), "impossible spread movement")
            require(values[7] in ("0","1"), "invalid identity flag")
            if values[7] == "1":
                require(change == 0 and all(checked[f] == events[before]["check"][f] for f in FIELDS),
                        "identical manuscript differs")
            checked.update(previous=before, changed=change, identical=values[7] == "1")
            if old == new == 12:
                middle = room.number(values[6])
                require(middle <= 10 and middle <= change <= middle+2, "impossible interior movement")
                checked.update(interior=middle)
            else:
                require(values[6] == "-", "incomparable interiors")
            e["check"] = checked
            facts.update(checked, word=case["word"], old=case["old"])
            cited.extend([("uses", "post/"+before, "compare spread positions"),
                          ("uses", "post/"+case["base"], "starting manuscript"),
                          ("uses", f"post/fault-{i}", "group by critic request")])
        else:
            require(values == ["-"]*8, "unexpected manuscript counts")
        if stage == "choose":
            require(shape in ("111","112","121","122","123"), "invalid manuscript identities")
            checks = [events[f"{s}-{i}"]["check"] for s in clinic.EDITS]
            for j, check in enumerate(checks):
                require(check == checks[shape.index(shape[j])], "identical text has different checks")
            require(len({label for label,c in zip(shape,checks) if c["identical"]}) <= 1,
                    "duplicate labels for the same original")
            case["identities"] = facts["identities"] = shape
            facts.update(picked=case["pick"], distinct=shape[0]!=shape[2])
            cited.extend(("uses", f"post/{s}-{i}", "compare exact manuscript text") for s in clinic.EDITS)
        else:
            require(shape == "-", "unexpected identities")
        if stage == "appeal":
            facts["reopened"] = case["reopened"]
            cited.append(("uses", "test/"+case["chosen"], "reopen on miss or FIX"))
        h.add(k, "revision" if k in p.previous else "clinic", source, mode="derived",
              facts=facts, links=cited)
    return h, dict(revision=h.revision, seed=p.seed, cases=cases, events=events)


def page(data):
    return replay.viewer(data, template="clinic.html", marker="__CLINIC_DATA__").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="clinic.csv or private clinic directory")
    parser.add_argument("--parent", type=Path, required=True, help="council.csv or private council directory")
    parser.add_argument("--original", type=Path, required=True, help="posts.csv or private rooms directory")
    parser.add_argument("--pin", required=True, help="clinic.csv digest or clinic lock digest")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--private", action="store_true", help="include the writing and attempt ledger")
    args = parser.parse_args()
    require(not args.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
            "keep reviews outside the checkout")
    tick = perf_counter()
    if args.source.is_dir():
        review = clinic_check.Review(args.source, args.pin, args.parent, args.original)
        p = review.check()
        original = room.extract(review.parent.original)
        parent = council_review.extract(review.parent, original)
        raw = extract(review, parent)
        print("Checked", len(review.events), "new attempts in", round(perf_counter()-tick,3), "s", flush=True)
        args.out.mkdir(mode=0o700)
        if args.private:
            # Keep only what we need for the page across the second reconstruction.
            with open(args.out/"attempts.jsonl", "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as stream:
                review.h.write(stream)
            print("Attempts inventory", review.h.revision, "observations", len(review.h))
            answers = dict(p.answers)
        del review, p
        gc.collect()
    else:
        raw = args.source.read_bytes()
        require(not args.private and pin(raw)==args.pin, "wrong public pin or private input required")
        parent, original = args.parent.read_bytes(), args.original.read_bytes()
    h, data = decode_rows(raw, parent, original)
    if not args.source.is_dir():
        args.out.mkdir(mode=0o700)
    print("Table", pin(raw), "parent", pin(parent), "inventory", h.revision, "observations", len(h))
    for name, body in (("posts",original), ("council",parent), ("clinic",raw)):
        private(args.out/(name+".csv"), body)
    private(args.out/"history.jsonl", h.export())
    private(args.out/"clinic.html", page(data))
    if args.private:
        for key, event in data["events"].items():
            a = answers[key.removeprefix("worker-")]
            event.update(choice=a.value, reason=a.reason)
        private(args.out/"private.html", page(data))
    print("Seconds", round(perf_counter()-tick,3))


if __name__ == "__main__":
    main()
