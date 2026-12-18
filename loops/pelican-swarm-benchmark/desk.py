"""Reconstruct the private roundtable, including negative decisions. No model access."""
import argparse
from collections import Counter
from pathlib import Path
import time

import press_history as history
from itl_inference import Ledger, decode, encode, pin, require
from production import Contribution, compact, roster
import replay
import roundtable as table
import workshop


def projected(h, values, answer, stage):
    """The neutral treatment retains length. The empty treatment needs only the edit."""
    key = "field/" + answer.id + "/"
    if stage == "peer":
        extra = [table.masked(answer, arm) for arm in ("absent", "neutral")]
    elif stage == "response":
        extra = [Contribution(answer.id, table.body(answer.value), "", "body")]
    else:
        return
    for item in extra:
        data = compact(item.value).encode()
        links = [("from", key + "choice", "strip opening label" if item.field == "body" else "edit")]
        if item.field == "neutral":
            links.append(("uses", key + "reason", "UTF-8 length only"))
        h.add(key + item.field, "field", "roundtable/projection-v1", mode="derived",
              facts=dict(field=item.field, sha256=pin(data), bytes=len(data)), links=links)
        values[key + item.field] = data


class IncompleteBatch(Exception):
    """An explicit interrupted recording ended before this barrier closed."""
    def __init__(self, answers):
        super().__init__("unfinished batch")
        self.answers = answers


class Review:
    """Replay the turn barriers and exact payload projections, including the audit order."""
    def __init__(self, directory, expected):
        self.directory = directory
        require(not (directory / "calls").is_symlink(), "unexpected link")
        lock = decode(history._checked(directory / "lock.json", expected))
        def checked(name):
            return history._checked(directory / name, lock[name])
        c = self.contract = decode(checked("contract.json"))
        self.agents = roster("mixed", "swarm", c["agents"])
        self.workers = [a for a in self.agents if a.role == "worker"]
        self.judges = [a for a in self.agents if a.role == "supervisor"]
        require(c["schema"] == "roundtable/v1" and c["profile"] == "mixed" and
                c["workflow"] == "roundtable" and c["effort"] == "low" and c["research"] is False and
                c["roster"] == [vars(a) for a in self.agents], "roundtable contract differs")
        self.card = history._checked(directory / "assignment.md", c["inputs"]["assignment"])
        self.lines = checked("events.jsonl").splitlines(keepends=True)
        stats = decode(checked("resources.json"))
        require(stats["calls"] == len(self.lines) <= c["credits"] and stats["exception"] is None
                and len(checked("samples.jsonl").splitlines()) == stats["samples"], "incomplete log")
        self.h = Ledger()
        self.h.add("assignment", "assignment", "assignment.md", facts=dict(
            sha256=pin(self.card), contract_sha256=lock["contract.json"], lock=expected,
            seed=c["seed"], sources=c["sources"], versions=c["versions"]))
        self.events, self.answers, self.values = {}, {}, {}
        self.initial = {}
        self.pages, self.readers, self.orders, self.teams = table.assign(self.workers, self.judges, c["seed"])
        self.dispatch = {}

    def route(self, j):
        # Selection is observable even when dispatch was declined. It is not prompt text.
        if j not in self.dispatch:
            links, case = [], None
            for i in self.teams[j]:
                answer = self.answers[f"audit-{i}"]
                links.append(("uses", f"field/{answer.id}/choice", "first mixed or uncertain score"))
                marks = table.ratings(answer.value)
                if "?" in marks or len(set(marks)) > 1:
                    case = self.workers[i].name
                    break
            self.dispatch[j] = self.h.add(f"route/{j}", "challenge", "roundtable/trigger-v1",
                                           mode="derived", facts=dict(case=case, sent=case is not None), links=links)
        return self.dispatch[j]

    assignment = "assignment"
    combine_fields = False

    interrupted = False

    def controls(self, job, t):
        if t.stage in ("second", "memo"):
            j = self.judges.index(t.agent)
            if t.stage == "second":
                j = (j-1) % len(self.judges)
            yield ("uses", self.route(j), "dispatch control, withheld from prompt")

    def form(self, turn):
        return "note"

    def line_number(self, n):
        """One-based source location, including for readers visiting independent paths."""
        return n+1

    def batch(self, turns):
        """One success per logical turn in any completion order. Track each retry separately."""
        by_key = {t.agent.name + "-" + k: k for k,t in turns.items()}
        answers, attempts = {}, Counter()
        while len(answers) < len(turns):
            n = len(self.events)
            if n == len(self.lines) and self.interrupted:
                raise IncompleteBatch(answers)
            require(n < len(self.lines), "unfinished roundtable")
            line = self.lines[n]
            event = decode(line)
            key = event["id"]
            base = key.rsplit("-", 1)[0]
            require(base in by_key and by_key[base] not in answers, "unexpected roundtable turn")
            job = by_key[base]
            t = turns[job]
            attempts[job] += 1
            attempt = attempts[job]
            require(key == f"{base}-{attempt}" and event["attempt"] == attempt and
                    event["run"] == self.contract["id"] and event["agent"] == t.agent.name and
                    (event["role"], event["cli"], event["model"]) == (t.agent.role, t.agent.cli, t.agent.model)
                    and (event["stage"], event["route"], event["spread"]) == (t.stage, t.route, t.page)
                    and event["task_sha256"] == pin(t.task.encode()) and event["form"] == self.form(t)
                    and event["effort"] == "low" and event["evidence"] == [] and
                    event["ok"] is (not event["error"]), "turn differs from plan")
            inputs, retries = history._handoffs(event, self.events, extra_fields=("body", "neutral", "absent"))
            require(inputs == [f"field/{p.id}/{p.field}" for p in t.parents] and
                    (not retries or event["parents"][-1] == f"{base}-{attempt-1}"), "ordered handoff differs")
            raw = history._checked(self.directory / "calls" / (key + ".in"), event["input_sha256"])
            out = history._checked(self.directory / "calls" / (key + ".out"), event["output_sha256"])
            self.initial.setdefault(job, pin(raw))
            prompt = history._prompt(self.h, event, self.card, self.contract["start"],
                                     self.values, inputs, raw, assignment=self.assignment)
            links = [("uses", prompt, "client input"), *retries, *self.controls(job, t)]
            history._attempt(self.h, event, f"events.jsonl:{self.line_number(n)}#{pin(line)}", links)
            self.events[key] = event
            if event["ok"]:
                history._fields(self.h, event, out, self.values, combine=self.combine_fields)
                answer = Contribution(key, decode(self.values[f"field/{key}/choice"]), event["reason"])
                projected(self.h, self.values, answer, t.stage)
                answers[job] = answer
        self.answers.update(answers)
        return answers

    def check(self):
        *_, appeals = table.decisions(self.agents, self.contract["seed"], self.batch)
        require(len(self.events) == len(self.lines), "extra events")
        cases = [self.case(i, i in appeals.values()) for i in range(len(self.workers))]
        policy = [self.note(k) for k in ("recommend", "challenge")]
        return dict(revision=self.h.revision, cases=cases, policy=policy)

    def note(self, job):
        answer = self.answers[job]
        return dict(id=answer.id, choice=answer.value, reason=answer.reason,
                    model=self.events[answer.id]["model"])

    def case(self, i, appealed):
        agent = self.workers[i].name
        pitch, peer, audit = [self.note(f"{stage}-{i}") for stage in ("pitch", "peer", "audit")]
        second = None
        if appealed:
            second = self.note(f"second-{i}")
            second.update(judge=second["model"], ratings=table.ratings(second["choice"]))
        common = dict(author=pitch["model"], reader=peer["model"], spread=self.pages[i], judge=audit["model"])
        require(self.initial[f"response-{i}-real"] == self.initial[f"response-{i}-repeat"],
                "control request changed")
        arms = {}
        for arm in table.ARMS:
            a = arms[arm] = self.note(f"response-{i}-{arm}")
            event = self.events[a["id"]]
            k = self.orders[i].index(arm)
            score = table.ratings(audit["choice"])[k]
            metrics = workshop.compare(pitch["choice"], peer["choice"], a["choice"])
            a.update(metrics, verdict=score, position=k+1, input_sha256=event["input_sha256"],
                     output_sha256=event["output_sha256"])
            facts = dict(metrics, **common, case=agent, arm=arm, position=k+1, verdict=score,
                         attempt=event["attempt"], reason_bytes=len(peer["reason"].encode()))
            gaps = {}
            links = [("uses", f'field/{x["id"]}/choice', role) for x,role in
                     ((pitch,"pitch"), (peer,"edit"), (a,"response"), (audit,f"blind score {k+1}"))]
            if second:
                facts["second"] = second["ratings"][k]
                links.append(("uses", f'field/{second["id"]}/choice', f"second score {k+1}"))
            else:
                gaps["second"] = "not selected for a second reading"
            for field, missing, basis in (("label", "unclear", "unrecognized label"),
                                          ("repeats", None, "no eligible phrase"),
                                          ("verdict", "?", "ambiguous or unrecognized score"),
                                          ("second", "?", "ambiguous or unrecognized second score")):
                if field in facts and facts[field] == missing:
                    del facts[field]
                    gaps[field] = basis
            self.h.add("reading/" + a["id"], "reading", "roundtable/reading-v1",
                       mode="derived", facts=facts, gaps=gaps, links=links)
        def same(key):
            return arms["real"][key] == arms["repeat"][key]
        return dict(id=agent, **common, pitch=pitch["choice"], pitch_id=pitch["id"], edit=peer["choice"],
                    reason=peer["reason"], peer_id=peer["id"], neutral=table.placeholder(peer["reason"]),
                    arms=arms, audit=audit, second=second, same_input=same("input_sha256"),
                    same_output=same("output_sha256"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", type=Path)
    parser.add_argument("--pin", required=True, help="SHA-256 of lock.json at completion")
    parser.add_argument("--browse", type=Path)
    parser.add_argument("--history", type=Path)
    parser.add_argument("--scores", type=Path, help="separate text-free scorecard")
    args = parser.parse_args()
    start = time.perf_counter()
    review = Review(args.table, args.pin)
    data = review.check()
    stats = dict(revision=review.h.revision, seconds=time.perf_counter()-start,
                 observations=len(review.h), stages=Counter(e["stage"] for e in review.events.values()),
                 same_input=sum(c["same_input"] for c in data["cases"]),
                 same_output=sum(c["same_output"] for c in data["cases"]))
    if args.scores:
        import scorecard
        raw = scorecard.extract(data["cases"])
        workshop.private(args.scores, raw)
        stats["scores_sha256"] = pin(raw)
    if args.history:
        workshop.private(args.history, review.h.export())
    if args.browse:
        raw = replay.viewer(data, template="desk.html", marker="__DESK_DATA__").encode()
        workshop.private(args.browse, raw)
        stats["page_sha256"] = pin(raw)
    print(encode(stats).decode())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, IndexError, OSError, TypeError, RecursionError):
        raise SystemExit("Could not reconstruct the review. Check the pin, production files and output paths.") from None
