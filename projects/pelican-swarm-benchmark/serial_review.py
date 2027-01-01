"""Twelve linked editorial sessions on a frozen workshop. Only 'run' calls models."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import time
from uuid import uuid4

from meter import Meter
from packet import dump, pin as file_pin
import press_history as history
import production
from production import Contribution
import replay
import workshop
from itl_inference import decode, encode, pin, require

SEATS = 12
PAGES = range(1, 13)


def sources(directory):
    h, base, manifest, events = workshop.locked(directory)
    require(base["profile"] == "mixed" and base.get("workshop"), "expected a mixed workshop")
    agents = [production.Agent(**a) for a in manifest["contributors"] if a["role"] == "worker"][:SEATS]
    expected = [a for a in production.roster("mixed", "swarm", 1000) if a.role == "worker"][:SEATS]
    require(agents == expected, "expected the mixed production roster")
    card = history._checked(directory / "assignment.md", h["assignment"]["facts"]["sha256"])
    final = events[manifest["final_event"]]
    proposals = sorted((e for e in events.values() if e["ok"] and e["stage"] == "response"
                        and e["agent"] not in {a.name for a in agents}), key=lambda e: e["agent"])
    def source(event, field):
        value = production.parse(history._checked(directory / "calls" / (event["id"] + ".out"),
                                 event["output_sha256"]).decode(), event["form"])[1]
        item = Contribution(event["id"], value, "", field)
        require(pin(production.compact(value).encode()) == h[f'field/{item.id}/{field}']["facts"]["sha256"],
                "source changed")
        return item
    shelf = dict(book=source(final, "book"), draft=source(events[final["parents"][0]], "book"))
    for page in PAGES:
        choices = [e for e in proposals if e["spread"] == page]
        require(len(choices) >= 2, "need two other proposals per spread")
        shelf[page] = [source(e, "choice") for e in choices[:2]]
        if page == 1 and len(choices) > 2:
            shelf["first"] = source(choices[2], "choice")
    return h, base, events, agents, card, shelf


def plans(shelf, lookups):
    """Yield a barrier for each spread and one optional round of targeted requests."""
    memory = [[] for _ in range(SEATS)]
    for page in PAGES:
        turns = {}
        for i, prior in enumerate(memory):
            peer = memory[i-1][-1] if page > 1 else (shelf["first"] if lookups else shelf[1][0])
            task = (f"Separate editorial branch. Review spread {page} for read-aloud continuity. "
                    f"Inputs are the complete frozen book, your {page-1} previous decisions in order, "
                    "then a peer's last decision (on page one, an earlier worker's proposal). ")
            if lookups:
                task += ("Before deciding, choose ONE additional source to inspect. Begin choice with DRAFT "
                         "for the original manuscript or IDEAS for two other worker proposals about this "
                         "spread. Include the specific question to check. Defer the edit until you see the source.")
            else:
                task += ("Start choice with KEEP or EDIT and the concrete decision. If uncertain, first ask "
                         "by starting choice with DRAFT for the original manuscript or IDEAS for two other "
                         "worker proposals about this spread. Ask when the extra information could change your edit.")
            turns[i] = (task, [shelf["book"], *prior, peer], "read")
        answers = yield page, turns
        requests = {}
        for i, answer in answers.items():
            match = re.match(r"^\s*(DRAFT|IDEAS)\b", answer.value, re.ASCII | re.I)
            if match:
                route = match[1].lower()
                extra = [shelf["draft"]] if route == "draft" else shelf[page]
                task = (f"Decide spread {page} now. Inputs are the frozen book, your {page-1} decisions, "
                        f"a peer's view, your question, then the requested {route}. "
                        "Start choice with KEEP or EDIT and give the concrete decision.")
                requests[i] = (task, [*turns[i][1], answer, *extra], route)
        if requests:
            answers.update((yield page, requests))
        for i, answer in answers.items():
            memory[i].append(answer)


def dispatch(shelf, call, lookups):
    rounds = plans(shelf, lookups)
    page, turns = next(rounds)
    while True:
        answers = call(page, turns)
        require(answers.keys() == turns.keys(), "incomplete spread")
        try:
            page, turns = rounds.send(answers)
        except StopIteration:
            return


def run(directory, branch, credits, deadline, lookups=False):
    require(credits >= SEATS * len(PAGES) and deadline > 0, "invalid limits")
    require(not branch.resolve().is_relative_to(Path(__file__).resolve().parents[2]) and
            not branch.resolve().is_relative_to(directory.resolve()), "use a new private branch")
    h, base, events, agents, card, shelf = sources(directory)
    require(not lookups or "first" in shelf, "need a distinct opening peer")
    branch.mkdir(mode=0o700)
    contract = dict(schema="pelican-serial/v1", id=uuid4().hex, parent=h.revision, start=base["start"],
                    profile="mixed", workflow="serial", vehicle=base["vehicle"], agents=SEATS, effort="low",
                    roster=[vars(a) for a in agents], credits=credits, deadline=deadline,
                    sources={path.name: file_pin(path) for path in map(Path, (
                        __file__, production.__file__, production.providers.__file__))})
    if lookups:
        contract["lookups"] = True
    dump(branch / "contract.json", contract)
    with Meter(branch) as meter, ThreadPoolExecutor(max_workers=SEATS) as pool:
        studio = production.Studio(branch, contract, card.decode(), [], meter, time.monotonic()+deadline)
        def batch(page, turns):
            def invoke(i):
                task, parents, route = turns[i]
                return i, studio.call(agents[i], task, "note", parents, spread=page,
                                      phase=f"-serial-{page}-{route}", stage="serial", route=route)
            return dict(pool.map(invoke, turns))
        dispatch(shelf, batch, lookups)
    result = dict(contract_sha256=file_pin(branch / "contract.json"), events_sha256=file_pin(branch / "events.jsonl"),
                  calls=len(studio.events), routes=Counter(e["route"] for e in studio.events if e["ok"]))
    dump(branch / "run.json", result)
    print(encode(result).decode())


def verify(directory, branch, export=None, browse=None, expected=None):
    """Replay the barriers, routing decisions and exact handoffs without new calls."""
    h, base, events, agents, card, shelf = sources(directory)
    require(not (branch / "calls").is_symlink() and not (branch / "run.json").is_symlink(), "unexpected link")
    receipt = decode((branch / "run.json").read_bytes())
    contract = decode(history._checked(branch / "contract.json", receipt["contract_sha256"]))
    lines = history._checked(branch / "events.jsonl", receipt["events_sha256"]).splitlines(keepends=True)
    require(expected is None or expected == receipt["events_sha256"], "different branch")
    require(contract["schema"] == "pelican-serial/v1" and contract["parent"] == h.revision and
            contract["roster"] == [vars(a) for a in agents] and contract["start"] == base["start"] and
            len(lines) == receipt["calls"] <= contract["credits"], "inconsistent serial contract")
    h.add("serial", "branch", "serial/contract.json", facts=dict(parent=h.revision,
          contract_sha256=receipt["contract_sha256"], run=contract["id"]))
    previous, values = {}, {}
    seats = {a.name: i for i, a in enumerate(agents)}
    routes, labels = Counter(), Counter()

    def batch(page, turns):
        answers, attempts = {}, Counter()
        while len(answers) < len(turns):
            n = len(previous)
            require(n < len(lines), "unfinished spread")
            event = decode(lines[n])
            i = seats[event["agent"]]
            require(i in turns and i not in answers, "out of order decision")
            task, parents, route = turns[i]
            agent = agents[i]
            attempts[i] += 1
            key = f"{agent.name}-serial-{page}-{route}-{attempts[i]}"
            require(event["id"] == key and event["run"] == contract["id"] and
                    (event["spread"], event["stage"], event["route"]) == (page, "serial", route) and
                    (event["model"], event["cli"], event["role"]) == (agent.model, agent.cli, agent.role) and
                    event["effort"] == "low" and event["form"] == "note" and not event["evidence"] and
                    event["ok"] is (not event["error"]) and event["attempt"] == attempts[i] and
                    event["task_sha256"] == pin(task.encode()), "unexpected serial call")
            inputs, retries = history._handoffs(event, previous)
            require(inputs == [f"field/{p.id}/{p.field}" for p in parents] and
                    (not retries or event["parents"][-1] == key[:-1] + str(attempts[i]-1)),
                    "serial handoff differs")
            for field, parent in zip(inputs, parents):
                values[field] = production.compact(parent.value).encode()
            prompt = history._checked(branch / "calls" / (key + ".in"), event["input_sha256"])
            output = history._checked(branch / "calls" / (key + ".out"), event["output_sha256"])
            prepared = history._prompt(h, event, card, base["start"], values, inputs, prompt)
            history._attempt(h, event, f"serial/events.jsonl:{n+1}#{pin(lines[n])}",
                             [("uses", prepared, "client input"), ("references", "serial", "branch"), *retries])
            previous[key] = event
            if event["ok"]:
                history._fields(h, event, output, values)
                field = "field/" + key + "/choice"
                value = decode(values[field])
                answers[i] = Contribution(key, value, event["reason"])
                routes[route] += 1
                match = re.match(r"^\s*(KEEP|EDIT|DRAFT|IDEAS)\b", value, re.ASCII | re.I)
                label = match[1].lower() if match else "unclear"
                labels[route + "/" + label] += 1
                h.add("label/" + key, "serial-label", "serial/keyword-v1", mode="derived",
                      facts=dict(label=label, route=route, spread=page, agent=agent.name, model=agent.model),
                      links=[("uses", field, "leading keyword")])
        return answers

    dispatch(shelf, batch, contract.get("lookups", False))
    require(len(previous) == len(lines) and routes == receipt["routes"], "unexpected branch tail")
    if export:
        workshop.private(export, h.export())
    if browse:
        # Line numbers and browser pins refer to the concatenation, parent then branch.
        combined = list(events.values()) + list(previous.values())
        merged = pin(b"".join((production.compact(e) + "\n").encode() for e in combined))
        data = dict(run=dict(contract, status="parent + serial"), events=combined, events_sha256=merged)
        workshop.private(browse, replay.viewer(data, template="live_view.html", marker="__REVIEW_DATA__").encode())
    print(encode(dict(**receipt, revision=h.revision, labels=labels)).decode())
    return h


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["run", "verify"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("branch", type=Path)
    parser.add_argument("--credits", type=int, default=330)
    parser.add_argument("--deadline", type=int, default=600)
    parser.add_argument("--lookups", action="store_true", help="direct each first turn to choose a source")
    parser.add_argument("--history", type=Path)
    parser.add_argument("--browse", type=Path)
    parser.add_argument("--pin", help="expected serial events digest for offline verification")
    args = parser.parse_args()
    if args.action == "run":
        run(args.directory, args.branch, args.credits, args.deadline, args.lookups)
    else:
        verify(args.directory, args.branch, args.history, args.browse, args.pin)


if __name__ == "__main__":
    main()
