"""Reconstruct a two-run Pelican review in one inventory without calling a model."""
import argparse
from collections import Counter
from pathlib import Path
from random import Random
from time import perf_counter

import desk
import jury
import jury_card
import press_history
import replay
import workshop
from itl_inference import decode, encode, pin, require


def teams(count, seed):
    seats = list(range(count))
    Random(seed).shuffle(seats)
    return jury.studio.groups(seats, jury.SIZES[count][2])


def check_selection(cases, seed):
    """Repeat the panel sample from shareable votes, without reading creative text."""
    seen = set()
    for j, group in enumerate(teams(len(cases), seed)):
        candidates = {}
        for i in group:
            for arm in jury.ARMS:
                marks = {cases[i]["votes"][m][arm]["verdict"] for m in jury.MODELS}
                trigger = "uncertain" if "?" in marks else "split" if len(marks) > 1 else "control"
                candidates.setdefault(trigger, (i, arm))
        priority = ("control", "split", "uncertain") if j % 5 == 0 else ("split", "uncertain", "control")
        trigger = next(k for k in priority if k in candidates)
        i, arm = candidates[trigger]
        panel = cases[i]["panel"]
        require(panel and panel["arm"] == arm and panel["trigger"] == trigger, "panel sample differs")
        seen.add(i)
    require(seen == {i for i, c in enumerate(cases) if c["panel"]}, "extra panel")
    return len(seen)


class Reopened(desk.Review):
    combine_fields = True

    def __init__(self, directory, expected, table, workflow, roster):
        self.assignment = workflow + "/assignment"
        self.directory = directory
        require(not (directory / "calls").is_symlink(), "unexpected link")
        lock = decode(press_history._checked(directory / "lock.json", expected))
        def checked(name):
            return press_history._checked(directory / name, lock[name])
        c = self.contract = decode(checked("contract.json"))
        original = desk.Review(table, c["parent"])
        self.cases = original.check()["cases"]
        self.h, self.values = original.h, original.values
        self.agents = roster(len(self.cases))
        require(self.h.revision == c["inventory"] and c["schema"] == workflow + "/v1" and
                c["profile"] == "mixed" and c["workflow"] == workflow and c["effort"] == "low" and
                c["research"] is False and c["start"] == 4 and c["agents"] == len(self.agents) and
                c["roster"] == [vars(a) for a in self.agents], "review contract differs")
        self.lines = checked("events.jsonl").splitlines(keepends=True)
        stats = decode(checked("resources.json"))
        require(stats["calls"] == len(self.lines) <= c["credits"] and stats["exception"] is None
                and len(checked("samples.jsonl").splitlines()) == stats["samples"], "incomplete log")
        self.card = press_history._checked(directory / "assignment.md", c["inputs"]["assignment"])
        self.h.add(self.assignment, "assignment", workflow + "/assignment.md", facts=dict(
            sha256=pin(self.card), contract_sha256=lock["contract.json"], lock=expected,
            parent=c["parent"], inventory=c["inventory"], seed=c["seed"],
            sources=c["sources"], versions=c["versions"]))
        self.events, self.answers, self.initial = {}, {}, {}


class Review(Reopened):
    def __init__(self, directory, expected, table):
        super().__init__(directory, expected, table, "jury", jury.roster)
        self.teams = teams(len(self.cases), self.contract["seed"])

    def controls(self, job, t):
        if t.stage == "chair" and job.endswith("-0"):
            yield ("uses", "sample/" + job.split("-")[1], "which case to read, withheld from prompt")

    def batch(self, turns):
        answers = super().batch(turns)
        if next(iter(turns.values())).stage == "read":
            self.votes()
            for j, group in enumerate(self.teams):
                i, arm, trigger, _ = jury.selection(group, answers, j % 5 == 0)
                links = [("uses", self.cases[k]["votes"][m][a]["id"], "candidate")
                         for k in group for a in jury.ARMS for m in jury.MODELS]
                self.h.add(f"sample/{j}", "sample", "jury/selection-v1", mode="derived", links=links,
                           facts=dict(case=self.cases[i]["id"], arm=arm, trigger=trigger,
                                      prefer_control=j % 5 == 0))
        return answers

    def votes(self):
        for i, c in enumerate(self.cases):
            votes = c["votes"] = {m: {} for m in jury.MODELS}
            for model, arm in jury_card.COLUMNS:
                task = jury.cell(i, arm, model)
                answer = self.answers[task]
                a, b = jury.codes(answer.value)
                vote = votes[model][arm] = dict(action=a, condition=b, verdict=jury_card.verdict(a, b))
                original = c["arms"]["real" if arm == "duplicate" else arm]
                links = [("uses", f"field/{answer.id}/choice", "two-position rating"),
                         ("references", "reading/" + original["id"], "earlier assessment, withheld")]
                key = f'vote/{c["id"]}-{model}-{arm}'
                values = dict(vote, arm=arm, model=model, original=original["verdict"])
                facts = {k: c[k] for k in ("author", "reader", "judge", "spread")}
                facts.update(case=c["id"], attempt=self.events[answer.id]["attempt"])
                gaps = {}
                for k,v in values.items():
                    if v == "?":
                        gaps[k] = "ambiguous or unrecognized rating"
                    else:
                        facts[k] = v
                self.h.add(key, "vote", "jury/rubric-v1", mode="derived", links=links,
                           facts=facts, gaps=gaps)
                vote.update(id=key, reason=answer.reason)
            # Even if the second attempt needs a corrective instruction, the first
            # attempt must match across both models and both copies of the rewrite.
            require(len({self.initial[jury.cell(i, arm, m)] for m in jury.MODELS
                         for arm in ("real", "duplicate")}) == 1, "duplicate prompt differs")

    def check(self):
        selected, groups = jury.decisions(self.cases, self.agents, self.contract["seed"], self.batch)
        require(len(self.events) == len(self.lines) and groups == self.teams, "unexpected jury events")
        for j, group in enumerate(groups):
            for i in group:
                c = self.cases[i]
                key = "panel/" + c["id"]
                links = [("uses", f"sample/{j}", "desk selection")]
                facts = dict(sent=i in selected, case=c["id"])
                gaps, c["panel"] = {}, None
                if i in selected:
                    _, arm, trigger, rounds = selected[i]
                    answer = self.answers[f"chair-{j}-{rounds}"]
                    links.append(("uses", f"field/{answer.id}/choice", "final assessment"))
                    verdict = jury.mark(answer.value)
                    facts.update(arm=arm, trigger=trigger, rounds=rounds)
                    c["panel"] = dict(facts, verdict=verdict, reason=answer.reason, id=key)
                    if verdict == "?":
                        gaps["verdict"] = "unresolved"
                    else:
                        facts["verdict"] = verdict
                else:
                    gaps["verdict"] = "not selected"
                self.h.add(key, "panel", "jury/panel-v1", mode="derived", facts=facts, gaps=gaps, links=links)
        check_selection(self.cases, self.contract["seed"])
        return dict(revision=self.h.revision, cases=self.cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jury", type=Path)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--table", type=Path, required=True)
    parser.add_argument("--history", type=Path)
    parser.add_argument("--browse", type=Path)
    parser.add_argument("--votes", type=Path, help="text-free export")
    args = parser.parse_args()
    start = perf_counter()
    review = Review(args.jury, args.pin, args.table)
    data = review.check()
    stats = dict(revision=review.h.revision, seconds=perf_counter()-start, observations=len(review.h),
                 stages=Counter(e["stage"] for e in review.events.values()))
    if args.votes:
        raw = jury_card.extract(data["cases"])
        workshop.private(args.votes, raw)
        stats["jury_sha256"] = pin(raw)
    if args.history:
        workshop.private(args.history, review.h.export())
    if args.browse:
        raw = replay.viewer(data, template="jury.html", marker="__JURY_DATA__").encode()
        workshop.private(args.browse, raw)
        stats["page_sha256"] = pin(raw)
    print(encode(stats).decode())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, IndexError, OSError, TypeError, RecursionError):
        raise SystemExit("Cannot verify jury. Check both productions, completion pin and output paths.") from None
