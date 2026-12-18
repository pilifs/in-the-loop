"""Cross authors and readers, then check what survived. Only run invokes live clients."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from random import Random
import re
import subprocess
import time
from uuid import uuid4

import meter
import packet
import production as studio
from production import Contribution
import workshop
from itl_inference import encode, require

ARMS = ("real", "repeat", "neutral", "absent")
BLIND = ("Inputs are the original pitch, a proposed change, then four resulting pitches. "
         "For each in order, does it implement the specific proposed change, including its conditions? "
         "Y for yes, N for no, ? if ambiguous. Put ONLY four letters or question marks in choice "
         'like "YN?N". Use reason to cite your hardest call. Ignore writing quality. ')


def placeholder(reason):
    """Fixed vocabulary and equal UTF-8 length before JSON escaping. Token counts may differ."""
    size = len(reason.encode())
    phrase = "Review on file. "
    return phrase * (size // len(phrase)) + "." * (size % len(phrase))


def body(choice):
    return re.sub(r"^\s*(KEEP|EDIT|OTHER)\b[\s.:,–—-]*", "", choice, flags=re.ASCII | re.I)


def ratings(choice):
    marks = re.sub(r"\s", "", choice.upper())
    return marks if re.fullmatch("[YN?]{4}", marks) else "????"


@dataclass
class Turn:
    agent: studio.Agent
    stage: str
    task: str
    parents: list
    page: int | None = None
    route: str = ""


def assign(workers, supervisors, seed):
    """Distribute both models over pages. Give every worker one other pitch to read."""
    rng = Random(seed)
    seats = list(range(len(workers)))
    pages = {}
    for model in sorted({a.model for a in workers}):
        group = [i for i in seats if workers[i].model == model]
        rng.shuffle(group)
        offset = len(pages)
        for n, i in enumerate(group):
            pages[i] = (offset + n) % 12 + 1
    readers = seats.copy()
    while True:
        rng.shuffle(readers)
        if all(i != j for i,j in enumerate(readers)):
            break
    orders = {i: rng.sample(ARMS, len(ARMS)) for i in seats}
    rng.shuffle(seats)
    return pages, readers, orders, studio.groups(seats, len(supervisors))


def masked(review, arm):
    reason = review.reason
    if arm == "neutral":
        reason = placeholder(reason)
    elif arm == "absent":
        reason = ""
    field = "review" if arm in ("real", "repeat") else arm
    return Contribution(review.id, dict(choice=review.value, reason=reason), "", field)


def decisions(agents, seed, batch):
    """One protocol for live dispatch and offline reconstruction. Each batch is a barrier."""
    executives, heads, judges, workers = [[a for a in agents if a.role == role] for role in studio.ROLES]
    pages, readers, orders, teams = assign(workers, judges, seed)
    rng = Random(f"schedule/{seed}")
    seats = list(range(len(workers)))
    rng.shuffle(seats)
    pitches = batch({f"pitch-{i}": Turn(workers[i], "pitch",
                     f"Pitch one memorable moment for spread {pages[i]}. "
                     "Include a concrete line to read aloud and a stage direction.", [], pages[i]) for i in seats})
    peers = batch({f"peer-{i}": Turn(workers[readers[i]], "peer",
                   f"Propose one specific change to a peer's pitch for spread {pages[i]}. "
                   "Put only the actionable change in choice and its justification only in reason.",
                   [pitches[f"pitch-{i}"]], pages[i]) for i in seats})
    schedule = [(i, arm) for i in seats for arm in ARMS]
    rng.shuffle(schedule)
    replies = batch({f"response-{i}-{arm}": Turn(workers[i], "response",
                     f"Revisit spread {pages[i]}. First input is your pitch, second a peer review. "
                     "Begin choice with KEEP if keeping your pitch, EDIT if adopting their change, "
                     "or OTHER for a third solution. Include the resulting pitch in choice.",
                     [pitches[f"pitch-{i}"], masked(peers[f"peer-{i}"], arm)], pages[i], arm)
                     for i, arm in schedule})

    def blind(i):
        values = [replies[f"response-{i}-{arm}"] for arm in orders[i]]
        return [pitches[f"pitch-{i}"], peers[f"peer-{i}"],
                *[Contribution(x.id, body(x.value), "", "body") for x in values]]

    notes = [[] for _ in judges]
    audits = {}
    for n in range(max(map(len, teams))):
        turns = {}
        for j, team in enumerate(teams):
            if n < len(team):
                i = team[n]
                turns[f"audit-{i}"] = Turn(judges[j], "audit", BLIND +
                    f"Following those six inputs are {n} earlier notes from your session for calibration.",
                    [*blind(i), *notes[j]], pages[i])
        answers = batch(turns)
        audits.update(answers)
        for j, team in enumerate(teams):
            if n < len(team):
                note = answers[f"audit-{team[n]}"]
                notes[j].append(Contribution(note.id, note.reason, "", "reason"))

    # Challenge the first disagreement or uncertainty per desk, not just positive cases.
    appeals = {}
    for j, team in enumerate(teams):
        for i in team:
            marks = ratings(audits[f"audit-{i}"].value)
            if "?" in marks or len(set(marks)) > 1:
                appeals[j] = i
                break
    seconds = batch({f"second-{i}": Turn(judges[(j+1) % len(judges)], "second",
                     BLIND, blind(i), pages[i]) for j,i in appeals.items()}) if appeals else {}
    memos = {}
    for j, judge in enumerate(judges):
        parents = list(notes[j])
        task = "Summarize a recurring risk when evaluating edits from your earlier notes."
        if j in appeals:
            i = appeals[j]
            parents.extend([*blind(i), masked(audits[f"audit-{i}"], "real"), masked(seconds[f"second-{i}"], "real")])
            task += (" The final eight inputs are one pitch, an edit, four rewrites, your scores and a "
                     "second reader's scores. Resolve or explain the remaining uncertainty.")
        memos[f"memo-{j}"] = Turn(judge, "memo", task, parents, route="challenged" if j in appeals else "closed")
    summaries = batch(memos)
    groups = studio.groups([summaries[k] for k in memos], len(heads))
    proposals = batch({f"policy-{i}": Turn(a, "policy",
                       "Given these desk reports, propose one check to use before claiming an edit was taken. "
                       "State one exception.", groups[i]) for i,a in enumerate(heads)})
    options = [proposals[f"policy-{i}"] for i in range(len(heads))]
    policy = batch({"recommend": Turn(executives[0], "recommend",
                    "Weigh these checks. Recommend a practice and identify one objection.", options)})
    batch({"challenge": Turn(executives[1], "challenge",
           "Read the options and the final recommendation. Challenge its assumptions and name a "
           "discriminating experiment. No policy is authorized here.", [*options, masked(policy["recommend"], "real")])})
    return pages, readers, orders, teams, appeals


def run(root, kit, size, seed, workers, credits, deadline):
    require(not root.resolve().is_relative_to(Path(__file__).resolve().parents[2]), "use private scratch")
    agents = studio.roster("mixed", "swarm", size)
    require(1 <= workers <= 64 and deadline > 0 and credits >= maximum(size), "invalid limits")
    root.mkdir(mode=0o700)
    directory = root / "table"
    directory.mkdir(mode=0o700)
    contract = dict(schema="roundtable/v1", id=uuid4().hex, start=3, vehicle="bicycle", effort="low",
                    seed=seed, agents=size, workers=workers, profile="mixed", workflow="roundtable",
                    credits=credits, deadline=deadline, research=False, roster=[vars(a) for a in agents],
                    sources={p.name: packet.pin(p) for p in map(Path, (
                        __file__, studio.__file__, studio.providers.__file__, packet.__file__))})
    with meter.Meter(directory) as resources:
        card, _ = packet.prepare(kit, directory, contract)
        contract["versions"] = {cli: subprocess.check_output([cli, "--version"], text=True, timeout=10,
                                cwd=directory).strip() for cli in sorted({a.cli for a in agents})}
        packet.dump(directory / "contract.json", contract)
        desk = studio.Studio(directory, contract, card, [], resources, time.monotonic()+deadline)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            def batch(turns):
                def invoke(key):
                    t = turns[key]
                    return key, desk.call(t.agent, t.task, "note", t.parents, phase="-"+key,
                                          spread=t.page, stage=t.stage, route=t.route)
                return dict(pool.map(invoke, turns))
            decisions(agents, seed, batch)
    receipt = {name: packet.pin(directory / name) for name in
               ("contract.json", "events.jsonl", "resources.json", "samples.jsonl")}
    packet.dump(directory / "lock.json", receipt)
    print("Roundtable", packet.pin(directory / "lock.json"), len(desk.events), "calls")


def maximum(size):
    chiefs, heads, judges, workers = studio.SIZES[size]
    return chiefs + heads + 2 * judges + 7 * workers


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run"])
    parser.add_argument("--kit", type=Path)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--size", type=int, choices=studio.SIZES, default=1000)
    parser.add_argument("--seed", type=int, default=71431)
    parser.add_argument("--workers", type=int, default=56)
    parser.add_argument("--deadline", type=int, default=2400)
    parser.add_argument("--credits", type=int)
    args = parser.parse_args()
    credits = args.credits if args.credits is not None else maximum(args.size) * 11 // 10
    agents = studio.roster("mixed", "swarm", args.size)
    print(encode(dict(maximum_before_retries=maximum(args.size), credits=credits, seed=args.seed,
                      roster=Counter(a.model for a in agents))).decode(), flush=True)
    if args.action == "run":
        if not args.kit or not args.root:
            parser.error("supply --kit and a new private --root")
        run(args.root, args.kit, args.size, args.seed, args.workers, credits, args.deadline)
