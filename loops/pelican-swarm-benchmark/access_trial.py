"""Compare routing a question before judgment with offering a lookup alongside judgment."""
import argparse
from collections import Counter
from pathlib import Path
from random import Random
import re

import jury
from jury import Turn, Contribution, studio, jury_card, encode

# Each selected rewrite receives independent reviewers in every model x access cell.
SIZES = {950: (8, 32, 160, 3800), 4: (2, 2, 2, 20)}
ARMS = ("closed", "peer", "author", "bundled", "separate")
MODELS = jury.MODELS
SEED = 594782
BASE = ("Inputs are a pitch, a proposed edit and one rewrite. Review whether the rewrite "
        "implements the action and preserves its explicit conditions. Ignore writing quality. ")
SCORE = ("Judge the rewrite itself. Give just TWO characters in choice. First, action taken? "
         "Y yes, N no, ? unclear. Second, explicit conditions of the edit met? "
         "Y yes, N no, ? unclear, X the edit has none. Cite evidence in reason.")
MENU = {"peer": "PEER for the edit proposer's reasoning",
        "author": "AUTHOR for the rewrite author's reasoning"}
SUFFIX = {"closed": "", "peer": "The fourth input is the edit proposer's reasoning. ",
          "author": "The fourth input is the rewrite author's reasoning. "}


def roster(size):
    return [studio.Agent(f"access-{role}-{i+1:04}", role, *pair[i % 2])
            for role, count, pair in zip(studio.ROLES, SIZES[size], studio.providers.PROFILES["mixed"])
            for i in range(count)]


def seats(size, seed):
    return Random(seed).sample(range(size), SIZES[size][-1] // (len(ARMS)*len(MODELS)))


def cell(i, model, arm):
    return f"rate-{i}-{model}-{arm}"


def route(arm, text):
    if arm in SUFFIX:
        return "fixed"
    code = text.strip().lower()
    if code in MENU:
        return code
    if arm == "separate":
        return "skip" if code == "skip" else "invalid"
    return "direct" if re.fullmatch(r"[YN?][YN?X]", re.sub(r"\s", "", text.upper())) else "invalid"


def task(arm, order):
    if arm in SUFFIX:
        return BASE + SUFFIX[arm] + SCORE
    options = " or ".join(MENU[k] for k in order)
    if arm == "bundled":
        return BASE + SCORE + " Alternatively, to read one record before deciding, put only " + options + " in choice."
    return (BASE + "Before scoring, choose whether to read one record. Put only " + options +
            " or SKIP to proceed without either in choice. Explain the selection in reason. Do not score yet.")


def inputs(case, arm):
    items = jury.source(case, "real")
    if arm == "peer":
        items.append(Contribution(case["peer_id"], case["reason"], "", "reason"))
    if arm == "author":
        work = case["arms"]["real"]
        items.append(Contribution(work["id"], work["reason"], "", "reason"))
    return items


def decisions(cases, agents, seed, batch):
    chiefs, heads, chairs, workers = [[a for a in agents if a.role == r] for r in studio.ROLES]
    rng = Random(f"access/{seed}")
    selected = seats(len(cases), seed)
    rank = {i: j for j, i in enumerate(selected)}
    lots = [(i, arm) for i in selected for arm in ARMS]
    rng.shuffle(lots)
    first = {}
    for j, (i, arm) in enumerate(lots):
        for k, model in enumerate(MODELS):
            order = list(MENU)
            if (rank[i] + k) % 2:
                order.reverse()
            first[cell(i, model, arm)] = Turn(workers[j*2+k], "initial", task(arm, order),
                inputs(cases[i], arm), cases[i]["spread"], arm)
    order = list(first)
    rng.shuffle(order)
    initial = batch({k: first[k] for k in order})
    finish = {}
    for key, turn in first.items():
        chosen = route(turn.route, initial[key].value)
        if turn.route == "separate" or chosen in MENU:
            source = chosen if chosen in MENU else "closed"
            i = int(key.split("-")[1])
            # A clean decision with the exact text of a fixed arm, even after a skip.
            finish["finish-" + key] = Turn(turn.agent, "finish", task(source, ()),
                                             inputs(cases[i], source), turn.page, source)
    later = batch(finish)
    votes = {key: later.get("finish-" + key, answer) for key, answer in initial.items()}

    # Each chair asks a substantive question. Its choice determines who gets to answer.
    memory, turns, pairs = {}, {}, {}
    for j, group in enumerate(studio.groups(selected, len(chairs))):
        model = MODELS[j % 2]
        def pair(i):
            return [cell(i, model, a) for a in ("bundled", "separate")]
        def agrees(i):
            a,b = pair(i)
            return jury.codes(votes[a].value) == jury.codes(votes[b].value)
        i = min(group, key=agrees)
        keys = pair(i)
        rng.shuffle(keys)
        pairs[j] = keys
        memory[j] = [*inputs(cases[i], "closed"), *[jury.full(votes[key]) for key in keys]]
        turns[f"ask-{j}"] = Turn(chairs[j], "ask",
            "Read the pitch, edit, rewrite and two assessments. Which assessment needs a closer "
            "look? Put only 1 or 2 in choice. In reason ask that reviewer one precise question "
            "about a possible missed condition or unsupported assumption.", memory[j], cases[i]["spread"])
    questions = batch(turns)
    turns = {}
    for j, keys in pairs.items():
        q = questions[f"ask-{j}"]
        memory[j].append(jury.full(q))
        if q.value.strip() in ("1", "2"):
            key = keys[int(q.value.strip())-1]
            t = finish.get("finish-" + key, first[key])
            turns[f"reply-{j}"] = Turn(t.agent, "reply",
                "Reconsider your evidence. Your original inputs are followed by your score and "
                "a chair's question in reason. Answer it. State whether you would revise the score.",
                [*t.parents, jury.full(votes[key]), jury.full(q)], t.page)
    replies = batch(turns) if turns else {}
    turns = {}
    for j, a in enumerate(chairs):
        answer = replies.get(f"reply-{j}")
        if answer:
            memory[j].append(jury.full(answer))
        turns[f"close-{j}"] = Turn(a, "close",
            "The pitch, edit and rewrite precede two assessments and your question. " +
            ("The last input is the selected reader's answer. " if answer else "No answer was routed. ")
            + jury.RESOLVE, memory[j])
    final = batch(turns)
    jury.conference(chiefs, heads, chairs, memory, {j: final[f"close-{j}"] for j in pairs}, batch)
    return pairs


def maximum(size):
    chiefs, heads, chairs, workers = SIZES[size]
    return workers + 4 * len(seats(size, SEED)) + 4 * chairs + 2 * heads + chiefs


def run(root, kit, prior, lock, seed, workers, credits, deadline):
    jury.run_review(root, kit, prior, lock, seed, workers, credits, deadline,
                    "access", roster, maximum, decisions, [__file__, jury_card.__file__])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run"])
    for key in ("kit", "root", "table"):
        parser.add_argument("--" + key, type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=160)
    parser.add_argument("--deadline", type=int, default=1800)
    parser.add_argument("--credits", type=int, default=6800)
    args = parser.parse_args()
    print(encode(dict(maximum_before_retries=maximum(950), credits=args.credits, seed=args.seed,
                      roster=Counter(a.model for a in roster(950)))).decode(), flush=True)
    if args.action == "run":
        if not all((args.kit, args.root, args.table, args.pin)):
            parser.error("supply --kit, --table, --pin and a new private --root")
        run(args.root, args.kit, args.table, args.pin, args.seed, args.workers, args.credits, args.deadline)
