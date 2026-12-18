"""Check the two editions offline. Private verification is required to export line counts."""
import argparse
from pathlib import Path
import re
from time import perf_counter

import edition_trial as trial
from edition_trial import ARMS, MODELS, cell, shown, passes
import jury_review
import replay
import scorecard
from itl_inference import encode, pin, require
from workshop import private

COLUMNS = [(m,a) for m in MODELS for a in ARMS]
FIELDS = ("lookup", "required", "forbidden", "review", "after_required", "after_forbidden", "attempts")
LOOKUPS = ("read", "skip", "invalid")
CHECKS = ("accept", "return", "invalid")


def inventory(h, cases, seed, source):
    cards = trial.sample(len(cases), seed)
    result = []
    for i,c in enumerate(cases):
        key = f"pitch-{i+1:03}"
        row = dict(id=key, spread=c["spread"], selected=i in cards)
        result.append(row)
        h.add("sample/"+key, "edition-sample", source, mode="derived",
              facts=dict(case=key, seed=seed, spread=c["spread"], selected=i in cards),
              links=[("references", c["prior"], "pitch and proposed edit from roundtable")])
        if i not in cards:
            continue
        row.update(cards[i], votes={m:{} for m in MODELS})
        for current, edition in enumerate(("old", "current")):
            card = trial.rule(row, current)
            h.add(edition+"/"+key, "card", source, mode="derived",
                  facts=dict(case=key, edition=edition, text=card),
                  links=[("uses", "sample/"+key, "edition vocabulary and rank")])
    return result


def metrics(arm, lookup, initial, review, final, attempts):
    require(lookup in (LOOKUPS if arm in trial.MENU else ("fixed",))
            and review in CHECKS, "invalid routing decision")
    start = 1 + (arm in trial.MENU)
    repair = review == "return"
    require((repair or initial == final) and len(attempts) == start + 1 + repair
            and set(attempts) <= set("123"), "unexpected revision or attempts")
    require(all(type(n) is int and 0 <= n <= 99999 for n in (*initial, *final)), "invalid word counts")
    return dict(lookup=lookup, shown=shown(arm,lookup), review=review, repair=repair,
                initial=passes(initial), final=passes(final), required=initial[0], forbidden=initial[1],
                after_required=final[0], after_forbidden=final[1], attempts=attempts,
                draft_calls=sum(map(int,attempts[:start])), calls=sum(map(int,attempts)))


def task_cards(key, arm, stage, lookup):
    if stage in ("draft","ask") and arm != "fresh":
        yield ("uses", "old/"+key, "edition one rule in task")
    if stage != "ask" and (stage != "draft" or shown(arm,lookup)):
        yield ("uses", "current/"+key, "edition two rule in task")


def record(h, c, model, arm, vote, source, *, fields=None):
    """The checker has its own path to the rule, even if the draft never saw it."""
    key = c["id"]
    row = f"edition/{key}-{model}-{arm}"
    gaps = dict(line="private", request="client boundary only")
    common = dict(case=key, spread=c["spread"], changed=c["changed"], model=model, arm=arm)
    def add(stage, facts, links):
        if fields is not None:
            links.append(("from", fields[stage], "verified choice field"))
        return h.add(stage+"/"+row, "edition-"+stage, source, facts=dict(**common, **facts),
                     gaps=gaps, mode="derived" if fields else "external", links=links)
    lookup = vote["lookup"]
    links = [("uses", "sample/"+key, "assigned pitch"), *task_cards(key, arm, "draft", lookup)]
    if arm in trial.MENU:
        ask = add("ask", dict(lookup=lookup),
                  [*task_cards(key, arm, "ask", lookup),
                   ("selected" if lookup == "read" else "available", "current/"+key, trial.MENU[arm])])
        links.append(("uses", ask, "selection controls task, reply withheld"))
    draft = add("draft", dict(required=vote["required"], forbidden=vote["forbidden"]), links)
    check = add("check", dict(review=vote["review"]),
                [("uses", draft, "draft line"), *task_cards(key, arm, "check", lookup)])
    kept = draft
    if vote["repair"]:
        kept = add("repair", dict(required=vote["after_required"], forbidden=vote["after_forbidden"]),
                   [("uses", draft, "draft line"), ("uses", check, "peer feedback"),
                    *task_cards(key, arm, "repair", lookup)])
    h.add(row, "edition", "edition/words-v1", mode="derived", facts=dict(**common, **vote),
          links=[("uses", x, role) for x, role in ((draft,"first line"), (check,"disposition"),
                 (kept,"last line"), ("current/"+key, "literal test"))])
    c["votes"][model][arm] = dict(vote, id=row)
    return c["votes"][model][arm]


def panels(h, cases, seed):
    """Replay every chair selection including the alternatives, from counts alone."""
    _, roles, _ = trial.stages(len(cases), seed)
    def vote(item):
        i,m,a = item
        return cases[i]["votes"][m][a]
    def priority(item):
        v = vote(item)
        return v["final"], v["review"] == ("accept" if v["initial"] else "return")
    groups = trial.studio.groups(list(roles), trial.SIZES[len(cases)][2])
    for j, group in enumerate(groups):
        selected = min(group, key=priority)
        links = [("uses", vote(x)["id"], "candidate") for x in group]
        h.add(f"desk/{j}", "edition-desk", "edition/selection-v1", mode="derived",
              facts=dict(selected=vote(selected)["id"]), links=links)
        yield j,selected


def close(h, vote, j, asked, verdict, source, links=()):
    require(asked in ("peer","writer","invalid") and verdict in ("Y","N","?"), "invalid discussion")
    vote["panel"] = dict(desk=j, asked=asked, verdict=verdict)
    h.add(f"close/{j}", "edition-panel", source,
          facts=dict(selected=vote["id"], **vote["panel"]),
          gaps=dict(question="private", reply="unrouted" if asked == "invalid" else "private"),
          links=[("uses", f"desk/{j}", "panel selection"), *links])


def header(scores, seed):
    return ",".join([f"pitch@{pin(scores)}@{seed}", *(f"{m}.{a}" for m,a in COLUMNS)])


def extract(data, scores):
    rows = [header(scores, data["seed"])]
    for n,c in enumerate(data["cases"], 1):
        if c["selected"]:
            row = [str(n)]
            for m,a in COLUMNS:
                v = c["votes"][m][a]
                p = v.get("panel")
                panel = [p["asked"], p["verdict"]] if p else ["-", "-"]
                row.append(".".join([*(str(v[k]) for k in FIELDS), *panel]))
            rows.append(",".join(row))
    raw = ("\n".join(rows)+"\n").encode("ascii")
    decode_rows(raw, scores)
    return raw


def decode_rows(raw, scores):
    lines = raw.decode("ascii").split("\n")
    seed = int(lines[0].split(",")[0].split("@")[-1])
    require(lines[0] == header(scores, seed) and lines[-1] == "", "wrong study or scorecard")
    h, original = scorecard.decode_rows(scores)
    require(len(original["cases"]) in trial.SIZES, "unknown trial size")
    digest = pin(raw)
    for c in original["cases"]:
        c["prior"] = c["id"]
    cases = inventory(h, original["cases"], seed, "edition:1#"+digest)
    selected = [i for i,c in enumerate(cases) if c["selected"]]
    require(len(lines) == len(selected)+2, "incomplete sample")
    questions = {}
    for n,i in enumerate(selected, 1):
        seq, *cells = lines[n].split(",")
        require(seq == str(i+1) and len(cells) == len(COLUMNS), "different sample")
        source = f"edition:{n+1}#{digest}"
        for (m,a), code in zip(COLUMNS,cells):
            lookup,x,y,review,u,v,attempts,asked,verdict = code.split(".")
            require(all(re.fullmatch("0|[1-9][0-9]{0,4}", z) for z in (x,y,u,v)), "invalid count")
            vote = metrics(a, lookup, (int(x),int(y)), review, (int(u),int(v)), attempts)
            record(h, cases[i], m, a, vote, source)
            if (asked,verdict) != ("-","-"):
                questions[i,m,a] = asked,verdict,source
    for j,item in panels(h, cases, seed):
        require(item in questions, "missing panel")
        i,m,a = item
        close(h, cases[i]["votes"][m][a], j, *questions.pop(item))
    require(not questions, "extra panel")
    return h, dict(revision=h.revision, seed=seed, cases=cases)


class Review(jury_review.Reopened):
    def __init__(self, directory, expected, table):
        super().__init__(directory, expected, table, "edition", trial.roster)
        self.seed = self.contract["seed"]
        for c in self.cases:
            c["prior"] = "field/"+c["pitch_id"]+"/choice"
        self.view = inventory(self.h, self.cases, self.seed, self.assignment)

    def controls(self, job, t):
        if t.stage in ("ask","draft","check","repair"):
            stage,i,m,a = job.split("-")
            key = self.view[int(i)]["id"]
            if stage == "ask":
                yield ("available", "current/"+key, trial.MENU[a])
                lookup = None
            else:
                answer = self.answers.get(f"ask-{i}-{m}-{a}")
                lookup = trial.query(a, answer)
                if answer and stage == "draft":
                    yield ("uses", f"field/{answer.id}/choice", "lookup only, reply withheld")
            yield from task_cards(key, a, stage, lookup)
        elif t.stage in ("question","answer","close"):
            j = int(job.split("-")[1])
            yield ("uses", f"desk/{j}", "assignment control")
            yield from task_cards(self.view[self.picks[j][0]]["id"], "", t.stage, None)

    def batch(self, turns):
        if next(iter(turns.values())).stage == "question":
            self.votes()
            self.picks = dict(panels(self.h, self.view, self.seed))
        return super().batch(turns)

    def votes(self):
        for i,c in enumerate(self.view):
            if not c["selected"]:
                continue
            for m,a in COLUMNS:
                k = cell(i,m,a)
                observed = {s:self.answers[s+"-"+k] for s in ("ask","draft","check","repair")
                            if s+"-"+k in self.answers}
                lookup = trial.query(a, observed.get("ask"))
                if a in trial.MENU:
                    fixed = "push" if lookup == "read" else "carry"
                    require(self.initial["draft-"+k] == self.initial["draft-"+cell(i,m,fixed)],
                            "different prepared draft control")
                draft = observed["draft"].value
                last = observed.get("repair", observed["draft"]).value
                review = trial.parse(observed["check"].value, CHECKS[:2])
                attempts = "".join(str(self.events[x.id]["attempt"]) for x in observed.values())
                metrics_row = metrics(a,lookup,trial.count(draft,c),review,trial.count(last,c),attempts)
                v = record(self.h, c, m, a, metrics_row, "edition/words-v1",
                           fields={s:"field/"+x.id+"/choice" for s,x in observed.items()})
                v.update(draft=draft, comment=observed["check"].reason)
                if "repair" in observed:
                    v["revision_text"] = last

    def check(self):
        picks = trial.decisions(self.cases, self.agents, self.seed, self.batch)
        require(len(self.events) == len(self.lines) and picks == self.picks, "different trial or panels")
        for j,(i,m,a) in picks.items():
            question, final = (self.answers[f"{stage}-{j}"] for stage in ("question","close"))
            asked = trial.parse(question.value, ("writer","peer"))
            close(self.h, self.view[i]["votes"][m][a], j, asked, trial.jury.mark(final.value),
                  "edition/panel-v1", [("uses", "field/"+final.id+"/choice", "chair disposition")])
        return dict(revision=self.h.revision, seed=self.seed, cases=self.view)


def page(data):
    return replay.viewer(data, template="edition.html", marker="__EDITION_DATA__").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--table", type=Path, help="private parent needed for an original trial directory")
    parser.add_argument("--scores", type=Path, default=Path(__file__).parent/"roundtable-study/scores.csv")
    parser.add_argument("--export", type=Path, help="new text-free table from verified private trial")
    parser.add_argument("--history", type=Path)
    parser.add_argument("--browse", type=Path)
    args = parser.parse_args()
    tick = perf_counter()
    if args.table:
        review = Review(args.source, args.pin, args.table)
        data = review.check()
        h = review.h
        if args.export:
            raw = extract(data, scorecard.extract(review.cases))
            private(args.export,raw)
            print("Counts SHA-256",pin(raw))
    else:
        if args.export:
            parser.error("--export needs --table")
        raw = args.source.read_bytes()
        require(pin(raw) == args.pin, "table pin mismatch")
        h,data = decode_rows(raw,args.scores.read_bytes())
    print("Verified",len(h),"observations in",round(perf_counter()-tick,3),"seconds",h.revision)
    if args.history:
        private(args.history,h.export())
    if args.browse:
        private(args.browse,page(data))


if __name__ == "__main__":
    try:
        main()
    except (KeyError,IndexError,ValueError,TypeError,OSError,RecursionError):
        raise SystemExit("Cannot verify editions. Check paths, pins and complete attempts.") from None
