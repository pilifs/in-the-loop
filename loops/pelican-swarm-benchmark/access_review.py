"""Reopen an evidence access trial offline. Only public score codes leave the private reader."""
import argparse
from pathlib import Path
import re
from time import perf_counter

import access_trial as trial
from access_trial import ARMS, MODELS, cell
import jury
import jury_review
import replay
import scorecard
from itl_inference import encode, pin, require
from workshop import private

COLUMNS = [(m,a) for m in MODELS for a in ARMS]
REQUESTS = {"closed": {"fixed"}, "peer": {"fixed"}, "author": {"fixed"},
            "bundled": {"peer", "author", "direct", "invalid"},
            "separate": {"peer", "author", "skip", "invalid"}}


def rating(arm, request, marks, calls):
    require(request in REQUESTS[arm] and len(marks) == 2 and
            (arm != "bundled" or request != "invalid" or marks == "??"), "invalid access route")
    turns = 2 if arm == "separate" or request in trial.MENU else 1
    require(turns <= calls <= 3*turns, "invalid attempt count")
    shown = arm if arm in trial.MENU else request if request in trial.MENU else "none"
    return dict(action=marks[0], condition=marks[1], verdict=trial.jury_card.verdict(*marks),
                turns=turns, calls=calls, request=request, shown=shown)


def sample(h, cases, seed, source):
    selected = trial.seats(len(cases), seed)
    rank = {i: j for j, i in enumerate(selected)}
    for i, c in enumerate(cases):
        c["selected"] = i in rank
        facts = dict(selected=i in rank, case=c["id"], seed=seed)
        if i in rank:
            facts["position"] = rank[i]
            c["votes"] = {m: {} for m in MODELS}
            c["position"] = rank[i]
            c.update(asked="-", chair="-")
        c["source_id"] = h.add("sample/" + c["id"], "access-sample", source, facts=facts,
            links=[("references", c["prior"], "existing rewrite, original scores withheld")], mode="derived")
    return selected


def record(h, case, model, arm, value, source, *, links=None):
    key = f'access/{case["id"]}-{model}-{arm}'
    facts = {k: case[k] for k in ("spread", "reader", "author")}
    facts.update(case=case["id"], model=model, arm=arm)
    if arm in ("bundled", "separate"):
        value = dict(value, first=("peer","author")[(case["position"] + MODELS.index(model)) % 2])
    gaps = {}
    if links is None:
        gaps.update(text="private", prompt="unavailable in scorecard")
        links = [("uses", case["source_id"], "selected pitch")]
    for k,v in value.items():
        if v == "?":
            gaps[k] = "unclear or unreadable"
        else:
            facts[k] = v
    h.add(key, "access", source, facts=facts, gaps=gaps, links=links,
          mode="external" if "prompt" in gaps else "derived")
    case["votes"][model][arm] = dict(value, id=key)
    return case["votes"][model][arm]


def panel_cases(cases, selected):
    groups = trial.studio.groups(selected, trial.SIZES[len(cases)][2])
    for j, group in enumerate(groups):
        model = MODELS[j % 2]
        def marks(i, arm):
            vote = cases[i]["votes"][model][arm]
            return vote["action"] + vote["condition"]
        def same(i):
            return marks(i, "bundled") == marks(i, "separate")
        i = min(group, key=same)
        yield j, i, group, model, same(i)


def panels(h, cases, selected):
    """Which pitch reached a chair can be checked from public ratings alone."""
    for j, i, group, model, same in panel_cases(cases, selected):
        cases[i]["panel_model"] = model
        h.add(f"desk/{j}", "desk", "access/desk-v1", mode="derived",
              facts=dict(case=cases[i]["id"], model=model, same=same),
              links=[("uses", cases[k]["votes"][model][a]["id"], "candidate score")
                     for k in group for a in ("bundled", "separate")])


def extract(data, scores):
    header = f"pitch@{pin(scores)}@{data['seed']}"
    lines = [",".join([header, *(m+"."+a for m,a in COLUMNS), "asked", "chair"])]
    for i, c in enumerate(data["cases"]):
        if not c["selected"]:
            continue
        row = [str(i+1)]
        for m,a in COLUMNS:
            v = c["votes"][m][a]
            row.append(f'{v["request"]}.{v["action"]}{v["condition"]}.{v["calls"]}')
        row += [c.get("asked","-"), c.get("chair","-")]
        lines.append(",".join(row))
    raw = ("\n".join(lines)+"\n").encode("ascii")
    decode_rows(raw, scores)
    return raw


def decode_rows(raw, scores):
    lines = raw.decode("ascii").split("\n")
    heading, *names = lines[0].split(",")
    tag, digest, seed = heading.split("@")
    require(tag == "pitch" and digest == pin(scores) and
            names == [*(m+"."+a for m,a in COLUMNS), "asked", "chair"], "unexpected columns or parent pin")
    h, data = scorecard.decode_rows(scores)
    cases = data["cases"]
    require(len(cases) in trial.SIZES and re.fullmatch("-?[0-9]+", seed), "invalid access sample")
    seed = int(seed)
    for c in cases:
        c["prior"] = "reading/" + c["arms"]["real"]["id"]
    digest = pin(raw)
    selected = sample(h, cases, seed, "access:1#"+digest)
    require(lines[-1] == "" and len(lines) == len(selected)+2, "incomplete access sample")
    sources = {}
    for n, i in enumerate(sorted(selected), 1):
        row = lines[n].split(",")
        require(row[0] == str(i+1) and len(row) == len(names)+1, "wrong access row")
        source = sources[i] = f"access:{n+1}#{digest}"
        for (m,a), code in zip(COLUMNS, row[1:]):
            req, marks, calls = code.split(".")
            require(calls in "123456" and len(calls) == 1, "invalid attempt count")
            record(h, cases[i], m, a, rating(a, req, marks, int(calls)), source)
        cases[i].update(asked=row[-2], chair=row[-1])
    panels(h, cases, selected)
    sent = set()
    for j, i, group, model, same in panel_cases(cases, selected):
        sent.add(i)
        c = cases[i]
        asked, chair = c["asked"], c["chair"]
        require(asked in ("bundled","separate","invalid") and chair in jury.jury_card.MARKS, "invalid panel")
        facts = dict(case=c["id"], asked=asked, model=model)
        gaps = dict(question="private", reply="not routed" if asked == "invalid" else "private")
        if chair == "?":
            gaps["verdict"] = "unclear or unreadable"
        else:
            facts["verdict"] = chair
        h.add("chair/"+c["id"], "chair", sources[i], facts=facts, gaps=gaps,
              links=[("uses", f"desk/{j}", "panel assignment")])
    require(all(cases[i]["asked"] == cases[i]["chair"] == "-" for i in set(selected)-sent),
            "unexpected panel")
    data.update(seed=seed, revision=h.revision, trial=digest)
    return h, data


class Review(jury_review.Reopened):
    """Replay only from the checked table and the observed, ordered attempts."""
    def __init__(self, directory, expected, table):
        super().__init__(directory, expected, table, "access", trial.roster)
        self.seed = self.contract["seed"]
        self.view = [dict(id=f"pitch-{i+1:03}", spread=c["spread"],
                          author=scorecard.ARTISTS[c["author"]], reader=scorecard.ARTISTS[c["reader"]],
                          prior="reading/" + c["arms"]["real"]["id"])
                     for i,c in enumerate(self.cases)]
        self.selected = sample(self.h, self.view, self.seed, self.assignment)
        self.pitch = {cell(i,m,a): i for i in self.selected for m,a in COLUMNS}

    def controls(self, job, t):
        if t.stage == "initial":
            yield ("uses", self.view[self.pitch[job]]["source_id"], "assigned rewrite")
        if t.stage == "finish":
            yield ("uses", "lookup/" + job.removeprefix("finish-"), "lookup only, answer withheld")
        if t.stage == "ask":
            yield ("uses", "desk/" + job.split("-")[1], "panel selection, withheld")
        if t.stage == "close":
            ask = self.answers["ask-" + job.split("-")[1]]
            yield ("uses", f"field/{ask.id}/choice", "which reply was requested")

    def batch(self, turns):
        answers = super().batch(turns)
        stage = next(iter(turns.values())).stage
        if stage == "initial":
            for key,t in turns.items():
                if t.route in trial.SUFFIX:
                    continue
                answer = answers[key]
                request = trial.route(t.route, answer.value)
                links = [("uses", f"field/{answer.id}/choice", "lookup code")]
                for source in trial.MENU:
                    item = trial.inputs(self.cases[self.pitch[key]], source)[-1]
                    relation = "selected" if request == source else "available"
                    links.append((relation, f"field/{item.id}/reason", source))
                self.h.add("lookup/" + key, "lookup", "access/menu-v1", mode="derived",
                           links=links, facts=dict(request=request, arm=t.route))
        if stage == "finish":
            self.votes()
            panels(self.h, self.view, self.selected)
        return answers

    def votes(self):
        for i in sorted(self.selected):
            c, original = self.view[i], self.cases[i]
            c.update(pitch=original["pitch"], edit=original["edit"], peer_reason=original["reason"],
                     rewrite=trial.inputs(original,"closed")[2].value, author_reason=original["arms"]["real"]["reason"])
            for m,a in COLUMNS:
                key = cell(i,m,a)
                start = self.answers[key]
                request = trial.route(a, start.value)
                last = "finish-" + key if "finish-" + key in self.answers else key
                answer = self.answers[last]
                calls = self.events[start.id]["attempt"]
                links = [("uses", f"field/{answer.id}/choice", "rating")]
                if a not in trial.SUFFIX:
                    links.append(("uses", "lookup/" + key, "access decision"))
                if last != key:
                    calls += self.events[answer.id]["attempt"]
                    control = cell(i,m,request if request in trial.MENU else "closed")
                    require(self.initial[control] == self.initial[last], "different prepared control")
                    links.append(("references", c["votes"][m][control.split("-")[-1]]["id"],
                                  "identical initial scoring prompt, verdict withheld"))
                value = rating(a, request, jury.codes(answer.value), calls)
                require(value["turns"] == 1 + (last != key), "wrong number of turns")
                vote = record(self.h, c, m, a, value, "access/rubric-v1", links=links)
                vote["reason"] = answer.reason

    def check(self):
        pairs = trial.decisions(self.cases, self.agents, self.seed, self.batch)
        require(len(self.events) == len(self.lines), "extra attempts")
        for j, i, group, m, same in panel_cases(self.view, self.selected):
            c = self.view[i]
            keys = pairs[j]
            require(set(keys) == {cell(i,m,a) for a in ("bundled","separate")}, "panel selection differs")
            q = self.answers[f"ask-{j}"].value.strip()
            c["asked"] = keys[int(q)-1].split("-")[-1] if q in ("1","2") else "invalid"
            c["chair"] = jury.mark(self.answers[f"close-{j}"].value)
        return dict(cases=self.view, revision=self.h.revision, seed=self.seed)


def comparison(h, left="bundled", right="separate", measure="shown", **where):
    return h.watch_pairs(kind="access", by=["case","model"], arm="arm",
                         left=left, right=right, measure=measure, where=where).directions()


def page(data):
    return replay.viewer(data, template="access.html", marker="__ACCESS_DATA__").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="public table, or private directory with --table")
    parser.add_argument("--pin", required=True)
    parser.add_argument("--scores", type=Path, default=Path(__file__).parent / "roundtable-study/scores.csv")
    parser.add_argument("--table", type=Path, help="verify against original private production")
    parser.add_argument("--export", type=Path, help="write text-free access CSV after private verification")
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
            private(args.export, raw)
            print("Access table SHA-256", pin(raw))
    else:
        if args.export:
            parser.error("--export requires --table")
        raw = args.source.read_bytes()
        require(pin(raw) == args.pin, "access pin mismatch")
        h, data = decode_rows(raw, args.scores.read_bytes())
    elapsed = perf_counter()-tick
    if args.history:
        private(args.history, h.export())
    if args.browse:
        private(args.browse, page(data))
    print(encode(dict(revision=h.revision, seconds=elapsed, observations=len(h),
                      shown=comparison(h)["directions"])).decode())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError, IndexError, RecursionError):
        raise SystemExit("Could not verify access study. Check both inputs, completion pin and output paths.") from None
