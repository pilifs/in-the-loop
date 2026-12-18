"""Write a second edition, route a peer check, and reopen specific exceptions."""
import argparse
from collections import Counter
from pathlib import Path
from random import Random
import re

import jury
from jury import Turn, studio, encode

SEED = 912631
SIZES = {950: (4, 16, 80, 1900), 4: (2, 2, 2, 20)}
MODELS = jury.MODELS
ARMS = ("carry", "plain", "named", "push", "fresh")
MENU = {"plain": "file 2", "named": "current wording card"}
WORDS = (("ding", "ring"), ("swish", "swoosh"), ("zoom", "zip"), ("splash", "splosh"),
         ("whirr", "whizz"), ("hop", "bounce"), ("flap", "flutter"), ("roll", "glide"))
WRITE = ("Write one fresh read-aloud line for edition two using the pitch and proposed edit. "
         "Put only that line in choice. Follow the wording rule, using whole words regardless of case. ")


def roster(size):
    return [studio.Agent(f"edition-{role}-{i+1:04}", role, *pair[i % 2])
            for role, count, pair in zip(studio.ROLES, SIZES[size], studio.providers.PROFILES["mixed"])
            for i in range(count)]


def sample(size, seed):
    """Select pitches first. Randomize direction and vocabulary independently of selection."""
    rng = Random(seed)
    ids = rng.sample(range(size), SIZES[size][-1] // (len(MODELS)*len(ARMS)))
    result = {}
    for rank, i in enumerate(ids):
        old, other = rng.sample(rng.choice(WORDS), 2)
        changed = rank % 2 == 0
        result[i] = dict(position=rank, old=old, changed=changed, current=other if changed else old,
                         forbid=old if changed else other)
    return result


def rule(card, current=True):
    a, b = card["current"], card["forbid"]
    if not current and card["changed"]:
        a, b = b, a
    return ("Edition two" if current else "Edition one") + f" wording rule: include {a} and omit {b}. "


def count(text, card):
    words = Counter(re.findall(r"\w+", text.casefold()))
    return words[card["current"]], words[card["forbid"]]


def passes(counts):
    required, forbidden = counts
    return required > 0 and forbidden == 0


def parse(value, allowed):
    code = value.strip().lower()
    return code if code in allowed else "invalid"


def cell(i, model, arm):
    return f"{i}-{model}-{arm}"


def shown(arm, lookup):
    return arm in ("push", "fresh") or lookup == "read"


def draft_task(card, arm, lookup):
    return (WRITE + ("" if arm == "fresh" else rule(card, False))
            + (rule(card) if shown(arm, lookup) else ""))


def stages(size, seed):
    """Shuffle each barrier. Peers see the opposite writer’s line without reasons."""
    rng = Random(f"edition/{seed}")
    selected = sample(size, seed)
    lots = [(i,a) for i in selected for a in ARMS]
    rng.shuffle(lots)
    cells = {(i,m,a): 2*j+k for j,(i,a) in enumerate(lots) for k,m in enumerate(MODELS)}
    return selected, cells, rng


def query(arm, answer):
    return parse(answer.value, ("read","skip")) if arm in MENU else "fixed"


def decisions(cases, agents, seed, batch):
    chiefs, heads, chairs, workers = [[a for a in agents if a.role == role] for role in studio.ROLES]
    cards, roles, rng = stages(len(cases), seed)
    def shuffled(turns):
        order = list(turns)
        rng.shuffle(order)
        return batch({k: turns[k] for k in order}) if turns else {}

    def inputs(i):
        return jury.source(cases[i], "real")[:2]

    requests = shuffled({"ask-"+cell(i,m,a): Turn(workers[j], "ask",
        "You'll write a read-aloud line for edition two from this pitch and proposed edit. "
        + rule(cards[i], False) + "Before drafting you may open one more record, " + MENU[a] +
        ". Put only READ or SKIP in choice. Explain why in reason. Do not draft yet.",
        inputs(i), cases[i]["spread"], a)
        for (i,m,a), j in roles.items() if a in MENU})
    turns = {}
    for (i,m,a), j in roles.items():
        k = cell(i,m,a)
        lookup = query(a, requests.get("ask-"+k))
        turns["draft-"+k] = Turn(workers[j], "draft", draft_task(cards[i], a, lookup),
                                  inputs(i), cases[i]["spread"], a)
    drafts = shuffled(turns)
    reviews = shuffled({"check-"+cell(i,m,a): Turn(workers[j ^ 1], "check",
        "Review only the supplied line against this rule using whole words regardless of case. "
        + rule(cards[i]) + "In choice put only ACCEPT if it passes or RETURN for revision. "
        "Use reason for evidence and any repair instructions.",
        [drafts["draft-"+cell(i,m,a)]], cases[i]["spread"], a)
        for (i,m,a), j in roles.items()})

    turns = {}
    for (i,m,a), j in roles.items():
        k = cell(i,m,a)
        peer = reviews["check-"+k]
        if parse(peer.value, ("accept","return")) == "return":
            turns["repair-"+k] = Turn(workers[j], "repair",
                "Revise your read-aloud line once for edition two. Inputs are pitch, edit, "
                "your draft and peer feedback. Put just the new line in choice. "
                "Use whole words regardless of case. " + rule(cards[i]),
                [*inputs(i), drafts["draft-"+k], jury.full(peer)], cases[i]["spread"], a)
    repairs = shuffled(turns)

    # A supervisor can question a writer or the peer who checked their first draft.
    memory, picks, turns = {}, {}, {}
    for j, group in enumerate(studio.groups(list(roles), len(chairs))):
        def priority(item):
            i,m,a = item
            k = cell(*item)
            draft = drafts["draft-"+k]
            kept = repairs.get("repair-"+k, draft)
            good = passes(count(draft.value, cards[i]))
            check = parse(reviews["check-"+k].value, ("accept","return"))
            return (passes(count(kept.value, cards[i])), check == ("accept" if good else "return"))
        item = min(group, key=priority)
        i,m,a = item
        k = cell(*item)
        picks[j] = item
        draft = drafts["draft-"+k]
        memory[j] = [*inputs(i), repairs.get("repair-"+k, draft), draft, jury.full(reviews["check-"+k])]
        turns[f"question-{j}"] = Turn(chairs[j], "question",
            "Inputs are pitch, edit, final line, first draft and peer decision on that draft. "
            + rule(cards[i]) + "Ask the writer or peer about an exception, repair or missed condition. "
            "Put only WRITER or PEER in choice and the question in reason.", memory[j], cases[i]["spread"])
    questions = shuffled(turns)
    turns = {}
    for j,item in picks.items():
        q = questions[f"question-{j}"]
        actor = parse(q.value, ("writer","peer"))
        memory[j] = [*memory[j], jury.full(q)]
        if actor != "invalid":
            turns[f"answer-{j}"] = Turn(workers[roles[item] ^ int(actor == "peer")], "answer",
                f"You were the {actor}. Read the pitch, edit, final line, first draft, peer decision "
                "and chair question. Answer with one specific piece of evidence. " + rule(cards[item[0]]),
                memory[j], cases[item[0]]["spread"], actor)
    answers = shuffled(turns)
    turns = {}
    for j,item in picks.items():
        if f"answer-{j}" in answers:
            memory[j] = [*memory[j], jury.full(answers[f"answer-{j}"])]
        turns[f"close-{j}"] = Turn(chairs[j], "close",
            "Read the pitch, edit, final line, draft, peer decision and discussion. "
            + rule(cards[item[0]]) + "Does the final line pass this wording rule? "
            "Put Y, N or ? in choice and a process recommendation in reason.", memory[j])
    final = shuffled(turns)
    jury.conference(chiefs, heads, chairs, memory, {j: final[f"close-{j}"] for j in picks}, batch)
    return picks


def maximum(size):
    chiefs, heads, chairs, workers = SIZES[size]
    return 3*workers + workers*len(MENU)//len(ARMS) + 4*chairs + 2*heads + chiefs


def run(root, kit, prior, lock, seed, workers, credits, deadline):
    jury.run_review(root, kit, prior, lock, seed, workers, credits, deadline,
                    "edition", roster, maximum, decisions, [__file__, jury.jury_card.__file__])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run"])
    for key in ("kit", "root", "table"):
        parser.add_argument("--" + key, type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=192)
    parser.add_argument("--deadline", type=int, default=1800)
    parser.add_argument("--credits", type=int, default=7600)
    args = parser.parse_args()
    print(encode(dict(maximum_before_retries=maximum(950), credits=args.credits, seed=args.seed,
                      roster=Counter(a.model for a in roster(950)))).decode(), flush=True)
    if args.action == "run":
        if not all((args.kit, args.root, args.table, args.pin)):
            parser.error("supply --kit, --table, --pin and a new private --root")
        run(args.root, args.kit, args.table, args.pin, args.seed, args.workers, args.credits, args.deadline)
