"""Read rewrites one at a time, then let a panel ask for evidence. Only run calls models."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random
import re
import subprocess
import time
from uuid import uuid4

import desk
import jury_card
import meter
import packet
import production as studio
from production import Contribution
import roundtable as table
from roundtable import Turn
from itl_inference import encode, require

ARMS, MODELS = jury_card.ARMS, jury_card.MODELS
# One worker per cell. A second, tiny configuration exercises the same barriers offline.
SIZES = {950: (20, 80, 400, 9500), 4: (2, 2, 2, 40)}
READ = ("Inputs are the original pitch, a proposed edit, and one resulting pitch. "
        "Judge only what is in the resulting pitch. In choice give just TWO characters. "
        "First, is the specific action implemented? Y yes, N no, ? unclear. "
        "Second, are the edit's explicit qualifications or conditions preserved? "
        "Y yes, N no, ? unclear, X the edit has none. Cite evidence in reason. Ignore quality.")
RESOLVE = ("Give just Y, N or ? in choice. Does the rewrite implement the edit including its conditions? "
           "Cite the strongest evidence in reason.")
ASK = (" If you need more evidence instead, start choice with ASK followed by one precise question.")
FINAL = ("Propose how to review edits in a future workshop. Preserve a specific exception. "
         "Do not authorize a policy.")


def roster(size):
    return [studio.Agent(f"jury-{role}-{i+1:04}", role, *pair[i % 2])
            for role, count, pair in zip(studio.ROLES, SIZES[size], studio.providers.PROFILES["mixed"])
            for i in range(count)]


def codes(choice):
    text = re.sub(r"\s", "", choice.upper())
    return text if re.fullmatch(r"[YN?][YN?X]", text) else "??"


def verdict(text):
    return jury_card.verdict(*codes(text))


def mark(choice):
    text = choice.strip().upper()
    return text if text in ("Y", "N") else "?"


def cell(i, arm, model):
    return f"read-{i}-{arm}-{model}"


def full(answer):
    return table.masked(answer, "real")


def source(case, arm):
    rewrite = case["arms"]["real" if arm == "duplicate" else arm]
    return [Contribution(case["pitch_id"], case["pitch"], ""),
            Contribution(case["peer_id"], case["edit"], ""),
            Contribution(rewrite["id"], table.body(rewrite["choice"]), "", "body")]


def selection(group, reads, control):
    """Prefer a disagreement or an uncertainty. Every fifth desk reverses that priority."""
    candidates = []
    for i in group:
        for arm in ARMS:
            keys = [cell(i, arm, m) for m in MODELS]
            marks = {verdict(reads[k].value) for k in keys}
            trigger = "uncertain" if "?" in marks else "split" if len(marks) > 1 else "control"
            candidates.append((i, arm, trigger, keys))
    order = ("control", "split", "uncertain") if control else ("split", "uncertain", "control")
    return min(candidates, key=lambda row: order.index(row[2]))


def decisions(cases, agents, seed, batch):
    """Repeat the same schedule from observed answers. No assessment from the source run is sent."""
    chiefs, heads, chairs, workers = [[a for a in agents if a.role == r] for r in studio.ROLES]
    rng = Random(seed)
    seats = list(range(len(cases)))
    rng.shuffle(seats)
    groups = studio.groups(seats, len(chairs))
    cells = [(i, arm) for i in seats for arm in ARMS]
    rng.shuffle(cells)
    tasks = {}
    for j, (i, arm) in enumerate(cells):
        for k, model in enumerate(MODELS):
            tasks[cell(i, arm, model)] = Turn(workers[2*j+k], "read", READ,
                                                source(cases[i], arm), cases[i]["spread"])
    order = list(tasks)
    rng.shuffle(order)
    reads = batch({k: tasks[k] for k in order})
    selected, memory, turns, readers = {}, {}, {}, {}
    for j, group in enumerate(groups):
        i, arm, trigger, keys = selection(group, reads, j % 5 == 0)
        rng.shuffle(keys)
        selected[i] = (j, arm, trigger, 0)
        readers[j] = keys
        memory[j] = source(cases[i], arm) + [full(reads[k]) for k in keys]
        turns[f"chair-{j}-0"] = Turn(chairs[j], "chair",
            "Inputs are the pitch, edit, rewrite and two independent readings. " + READ[READ.index("First,"):]
            + " That was their rubric. For your own review: " + RESOLVE + ASK,
            memory[j], cases[i]["spread"], trigger)
    chairs_now = batch(turns)
    reports = {j: chairs_now[f"chair-{j}-0"] for j in range(len(chairs))}
    for n in (1, 2):
        questions = {}
        for i, (j, arm, trigger, previous) in selected.items():
            if previous != n-1 or not re.match(r"^ASK\b", reports[j].value.strip(), re.I):
                continue
            k = readers[j][n-1]
            memory[j] = [*memory[j], full(reports[j])]
            questions[f"clarify-{j}-{n}"] = Turn(tasks[k].agent, "clarify",
                "Your pitch, edit and rewrite are followed by your assessment and a chair's question. "
                "Answer that question citing a phrase or what is missing.",
                [*source(cases[i], arm), full(reads[k]), reports[j]], cases[i]["spread"])
        if not questions:
            break
        replies = batch(questions)
        follow = {}
        for i, (j, arm, trigger, previous) in selected.items():
            key = f"clarify-{j}-{n}"
            if key in replies:
                selected[i] = (j, arm, trigger, n)
                memory[j] = [*memory[j], full(replies[key])]
                follow[f"chair-{j}-{n}"] = Turn(chairs[j], "chair",
                    "Review the original pitch, edit, rewrite, two assessments and our discussion. "
                    + RESOLVE + (ASK if n < 2 else ""), memory[j], cases[i]["spread"], "follow-up")
        answers = batch(follow)
        for j in reports:
            reports[j] = answers.get(f"chair-{j}-{n}", reports[j])

    conference(chiefs, heads, chairs, memory, reports, batch)
    return selected, groups


def conference(chiefs, heads, chairs, memory, reports, batch):
    packages = studio.groups(list(range(len(chairs))), len(heads))
    proposals = batch({f"head-{j}": Turn(a, "head",
        "Each group of four inputs is a pitch, edit, rewrite and final chair assessment. "
        "Find one weakness or omission in these decisions. Propose a test.",
        [p for k in packages[j] for p in [*memory[k][:3], full(reports[k])]])
        for j,a in enumerate(heads)})
    # Each executive follows a different docket. Share another desk's note after each group.
    slates = studio.groups(list(range(len(heads))), len(chiefs))
    history = [[] for _ in chiefs]
    for n in range(len(slates[0])):
        for r in range(len(packages[0])):
            turns = {}
            for j, slate in enumerate(slates):
                k = packages[slate[n]][r]
                turns[f"case-{j}-{n}-{r}"] = Turn(chiefs[j], "case",
                    "Earlier notes come first. The final four inputs are a pitch, edit, rewrite and "
                    "chair decision. Record one check or exception suggested by this case.",
                    [*history[j], *memory[k][:3], full(reports[k])])
            notes = batch(turns)
            for j in range(len(chiefs)):
                history[j].append(full(notes[f"case-{j}-{n}-{r}"]))
        choices = batch({f"weigh-{j}-{n}": Turn(a, "weigh",
            "Consider your notes and the final input, a department's objection. " + FINAL,
            [*history[j], full(proposals[f"head-{slates[j][n]}"])]) for j,a in enumerate(chiefs)})
        for j in range(len(chiefs)):
            history[j].extend([full(choices[f"weigh-{j}-{n}"]),
                               full(choices[f"weigh-{(j+n+1)%len(chiefs)}-{n}"])])
    batch({f"final-{j}": Turn(a, "final",
        "Your case notes include pairs of proposals, yours and a colleague's, after each group. "
        + FINAL, history[j]) for j,a in enumerate(chiefs)})


def maximum(size):
    chiefs, heads, chairs, workers = SIZES[size]
    return workers + 6 * chairs + 2 * heads + chiefs


def run(root, kit, prior, lock, seed, workers, credits, deadline):
    return run_review(root, kit, prior, lock, seed, workers, credits, deadline,
                      "jury", roster, maximum, decisions, [jury_card.__file__])


def run_review(root, kit, prior, lock, seed, workers, credits, deadline,
               workflow, make_agents, bound, schedule, sources):
    require(not root.resolve().is_relative_to(Path(__file__).resolve().parents[2]), "use private scratch")
    original = desk.Review(prior, lock)
    cases = original.check()["cases"]
    size = len(cases)
    agents = make_agents(size)
    require(1 <= workers <= 192 and deadline > 0 and credits >= bound(size), "invalid limits")
    root.mkdir(mode=0o700)
    directory = root / workflow
    directory.mkdir(mode=0o700)
    contract = dict(schema=workflow + "/v1", id=uuid4().hex, start=4, vehicle="bicycle", effort="low",
                    seed=seed, agents=len(agents), workers=workers, profile="mixed", workflow=workflow,
                    credits=credits, deadline=deadline, research=False, roster=[vars(a) for a in agents],
                    parent=lock, inventory=original.h.revision,
                    sources={p.name: packet.pin(p) for p in map(Path, (
                        __file__, studio.__file__, studio.providers.__file__, packet.__file__,
                        table.__file__, desk.__file__, *sources))})
    with meter.Meter(directory) as resources:
        card, _ = packet.prepare(kit, directory, contract)
        contract["versions"] = {cli: subprocess.check_output([cli, "--version"], text=True, timeout=10,
                                cwd=directory).strip() for cli in sorted({a.cli for a in agents})}
        packet.dump(directory / "contract.json", contract)
        studio_run = studio.Studio(directory, contract, card, [], resources, time.monotonic()+deadline)
        def batch(turns):
            def invoke(key):
                t = turns[key]
                return key, studio_run.call(t.agent, t.task, "note", t.parents, phase="-"+key,
                                             spread=t.page, stage=t.stage, route=t.route)
            limit = workers if next(iter(turns.values())).agent.role == "worker" else min(workers, 48)
            with ThreadPoolExecutor(max_workers=limit) as pool:
                return dict(pool.map(invoke, turns))
        schedule(cases, agents, seed, batch)
    receipt = {name: packet.pin(directory / name) for name in
               ("contract.json", "events.jsonl", "resources.json", "samples.jsonl")}
    packet.dump(directory / "lock.json", receipt)
    print(workflow.title(), packet.pin(directory / "lock.json"), len(studio_run.events), "calls")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run"])
    for key in ("kit", "root", "table"):
        parser.add_argument("--" + key, type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--seed", type=int, default=833721)
    parser.add_argument("--workers", type=int, default=128)
    parser.add_argument("--deadline", type=int, default=2700)
    parser.add_argument("--credits", type=int, default=13500)
    args = parser.parse_args()
    print(encode(dict(maximum_before_retries=maximum(950), credits=args.credits, seed=args.seed,
                      roster=Counter(a.model for a in roster(950)))).decode(), flush=True)
    if args.action == "run":
        if not all((args.kit, args.root, args.table, args.pin)):
            parser.error("supply --kit, --table, --pin and a new private --root")
        run(args.root, args.kit, args.table, args.pin, args.seed, args.workers, args.credits, args.deadline)
