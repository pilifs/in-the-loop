"""Resume the council vote and let the writing crews consult a literal checker."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random
import subprocess
import time
from uuid import uuid4

import council_check
import meter
import packet
import production as studio
import room_review
import rooms
from itl_inference import encode, require

SEED = 227417
EDITS = ("quiet", "twin", "report")
TOPICS = ("the reader's reservation", "a choice the rejected alternative got right",
          "a visual contradiction across pages", "a line that begs to be spoken aloud",
          "a costly compromise", "a reason to turn the final page")
ROLES = ("AUTHOR", "CRITIC", "DEFENDER", "READER")


def maximum(size):
    chiefs, heads, chairs, _ = studio.SIZES[size]
    winners = {10: 2, 1000: 100}[size]
    # Seven initial messages and three on appeal. Election, five four-turn
    # debates, and three exchanges with a supervisor per winner.
    return 10 * size + 24 * winners + chairs + 3 * heads + chiefs


def inspect(text, word, old):
    beats, start, middle, end = room_review.check(text, word)
    stale = 0 if old == word else room_review.words(text).count(old)
    return dict(beats=beats, open=start, middle=middle, close=end, stale=stale,
                passed=beats == 12 and start > 0 and end > 0 and not middle and not stale)


def report(counts, word, old):
    stale = f" Forbidden '{old}' found {counts['stale']} times." if old != word else ""
    return ("Literal check on the current manuscript: " + ("PASS" if counts["passed"] else "MISS")
            + f". Spreads: {counts['beats']} (zero means an empty part). Matches of '{word}' in "
            + f"first/interior/last: {counts['open']}/{counts['middle']}/{counts['close']}." + stale)


class Clinic(rooms.Rooms):
    """Both the original and the portable reconstruction use these barriers."""

    def __init__(self, agents, parent, seed, batch, *, measure=None):
        super().__init__(agents, parent.parent.seed, batch)
        self.seed, self.rng = seed, Random(seed)
        self.parent, self.word = parent, parent.word.copy()
        self.answers.update(parent.answers)
        self.measure = measure or self.read
        self.feedback, self.checks, self.previous = {}, {}, {}
        self.base, self.last, self.picks, self.orders = {}, {}, {}, {}
        for i in self.stories:
            self.orders[i] = self.rng.sample(["quiet", "report"], 2)
            k = f"forward-{i}"
            self.base[i] = self.last[i] = f"{parent.picks[i]}-{i}"
            self.controls[i] = [k]
            self.history[i] = [*parent.parent.history[i][:7], *parent.posts[k].parents, k, self.last[i]]
            self.rounds[i] = 3

    def read(self, key, i):
        return inspect(self.answers[key].value, self.word[i], self.parent.parent.word[i])

    def check(self, key, i):
        if key not in self.checks:
            self.checks[key] = self.measure(key, i)
        return self.checks[key]

    def consult(self, key, i):
        # Append the check as a separate, reproducible input. It can also
        # drive dispatch without becoming a message in the shared discussion.
        source = self.feedback[key] = self.last[i]
        text = report(self.check(source, i), self.word[i], self.parent.parent.word[i])
        self.pending[key].parents.append(studio.Contribution("test-" + source, text, ""))

    def turn(self, stage, i, seat, task, options=(), *, feedback=False, remember=True):
        key = self.post(stage, i, self.members[i][seat], task, self.history[i], [i],
                        options=options, controls=self.controls[i])
        if feedback:
            self.consult(key, i)
        if remember:
            self.history[i].append(key)
        return key

    def compare(self):
        for i in self.stories:
            self.turn("fault", i, 1,
                      "Read the old drafts and arguments, two alternatives, the reader's vote and the "
                      "winning story (last). As critic, in reason dispute a compromise, cite the text "
                      "and ask a hard question. Would you request a mechanical word and spread check "
                      "before revision? In choice put only CHECK or SKIP.", ("CHECK", "SKIP"))
        self.send()
        for i in self.stories:
            self.turn("defend", i, 2,
                      "Answer the final critic's question directly. Defend the winning draft just before "
                      "that objection. Cite a past argument and suggest a competing edit.")
        self.send()
        for i in self.stories:
            for stage in EDITS:
                key = self.turn(stage, i, 0,
                                "Revise the whole winning manuscript which immediately precedes the critic's "
                                "CHECK or SKIP message and the defense. Weigh both arguments. If a check "
                                "follows it describes that manuscript. Explain a tradeoff in reason. "
                                + self.parent.rules(i), feedback=stage == "report", remember=False)
                self.previous[key] = self.base[i]
        self.send()
        for i in self.stories:
            self.ballot("choose", i, self.members[i][3], [i, i],
                        [f"{s}-{i}" for s in self.orders[i]], [])
        self.send()
        for i in self.stories:
            k = f"choose-{i}"
            self.picks[i] = self.pick(k, self.orders[i])
            self.last[i] = f"{self.picks[i]}-{i}"
            self.history[i].extend([*self.posts[k].parents, k, self.last[i]])
            self.controls[i].append(k)
            self.rounds[i] = 4
            self.turn("appeal", i, 3,
                      "Your last vote picked the manuscript just before the literal check. Reconsider "
                      "that choice against the alternative and earlier dispute. Put FIX to ask the crew "
                      "for a fresh debate or KEEP to stand by the edit in choice. State a risk in reason.",
                      ("FIX", "KEEP"), feedback=True)
        self.send()
        self.reopened = []
        for i in self.stories:
            k = f"appeal-{i}"
            self.controls[i].append(k)
            if not self.check(self.last[i], i)["passed"] or self.posts[k].code == "FIX":
                self.reopened.append(i)
        if self.reopened:
            self.debate(self.reopened, 5)

    def debate(self, active, n):
        for i in active:
            self.turn(f"attack{n}", i, 1,
                      f"Challenge the latest manuscript on {TOPICS[n-5]}. Revisit an earlier disagreement. "
                      "Ask the defender a pointed question and demand a specific alternative.")
        self.send()
        for i in active:
            self.turn(f"protect{n}", i, 2,
                      "Answer the latest question directly. Push back on a change that would weaken "
                      "the story. Offer a compromise grounded in the latest manuscript.")
        self.send()
        for i in active:
            key = self.turn(f"revise{n}", i, 0, rooms.EDIT + self.parent.rules(i) +
                            "The final check describes the version you are replacing.", feedback=True)
            self.previous[key] = self.last[i]
            self.last[i] = key
            self.rounds[i] += 1
        self.send()
        if n == 5:
            return
        for i in active:
            self.turn(f"settle{n}", i, 3,
                      "Does the latest edit answer the objection without losing the best idea? "
                      "Put SEND for supervisor review or AGAIN for more debate in choice. Identify "
                      "one unresolved risk.", ("SEND", "AGAIN"), feedback=True)
        self.send()
        more = []
        for i in active:
            k = f"settle{n}-{i}"
            if 7 <= n < 10:
                self.controls[i].append(k)
            if n == 6 or (n < 10 and self.posts[k].code == "AGAIN"):
                more.append(i)
        return more

    def elect(self):
        self.groups = []
        for room in self.rooms:
            for group in studio.groups(self.rng.sample(room, len(room)), 10 if len(room)==100 else 2):
                names = {self.members[i][0].name for i in group}
                reader = next((self.members[i][0] for i in room if self.members[i][0].name
                               not in names), self.members[group[0]][1])
                self.ballot("advance", len(self.groups), reader, group, [self.last[i] for i in group],
                            [f"appeal-{i}" for i in group])
                self.groups.append(group)
        self.send()
        self.finalists = []
        for j, group in enumerate(self.groups):
            k = f"advance-{j}"
            i = self.pick(k, group)
            self.finalists.append(i)
            self.controls[i].append(k)

    def panel(self):
        desks = studio.groups(self.finalists, len(self.chairs))
        owner = {i: j for j, group in enumerate(desks) for i in group}
        for i in self.finalists:
            k = self.post("inquire", i, self.chairs[owner[i]],
                          "Review the full debate and final check. Who should explain what the last "
                          "compromise lost? Put AUTHOR, CRITIC, DEFENDER or READER in choice. Ask that "
                          "person a precise question in reason. Compare two versions.",
                          self.history[i], [i], controls=self.controls[i], options=ROLES)
            self.consult(k, i)
            self.history[i].append(k)
        self.send()
        for i in self.finalists:
            k = f"inquire-{i}"
            self.controls[i].append(k)
            role = self.posts[k].code
            self.turn("witness", i, ROLES.index(role) if role in ROLES else 0,
                      "Answer the supervisor directly. Defend or retract a particular revision. "
                      "Cite what the workers argued for and the consequence for a child reader.")
        self.send()
        for i in self.finalists:
            k = self.post("judge", i, self.chairs[owner[i]],
                          "Consider the answer, the final draft and its check. Would you recommend this "
                          "story for a family reading? Put YES or NO in choice. Explain the tradeoff.",
                          self.history[i], [i], options=("YES", "NO"))
            self.consult(k, i)
        self.send()
        for j, group in enumerate(desks):
            self.post("promote", j, self.chairs[j],
                      f"First {len(group)} stories, then your judgments in the same order. " + rooms.PICK,
                      [self.last[i] for i in group] + [f"judge-{i}" for i in group], group,
                      options=map(str, range(1, len(group)+1)))
        self.send()
        slate = [self.pick(f"promote-{j}", g) for j, g in enumerate(desks)]
        groups = studio.groups(slate, len(self.heads))
        for j, group in enumerate(groups):
            self.ballot("prefer", j, self.heads[j], group, [self.last[i] for i in group],
                        [f"promote-{owner[i]}" for i in group])
        self.send()
        books = [self.pick(f"prefer-{j}", g) for j, g in enumerate(groups)]
        for j, i in enumerate(books):
            self.post("dissent", j, self.heads[j-1],
                      "Question the department choice against the worker's defense and supervisor's "
                      "judgment. Press the choosing head to justify a specific weakness.",
                      [self.last[i], f"prefer-{j}", f"witness-{i}", f"judge-{i}"], [i],
                      controls=[f"prefer-{j}"])
        self.send()
        for j, i in enumerate(books):
            k = f"dissent-{j}"
            self.post("respondent", j, self.heads[j],
                      "Answer the challenge. Defend or retract your vote. Admit one limitation.",
                      [*self.posts[k].parents, k], [i])
        self.send()
        for j, agent in enumerate(self.chiefs):
            self.post("endorse", j, agent,
                      f"First {len(books)} stories, then each challenge and reply in order. " +
                      rooms.PICK + "This is advice only.",
                      [self.last[i] for i in books] +
                      [f"{s}-{b}" for b in range(len(books)) for s in ("dissent","respondent")],
                      books, options=map(str, range(1, len(books)+1)),
                      controls=[f"prefer-{b}" for b in range(len(books))])
        self.send()

    def play(self):
        self.compare()
        self.elect()
        active = self.finalists
        for n in range(6, 11):
            active = self.debate(active, n)
            if not active:
                break
        self.panel()


def run(root, kit, size, seed, workers, credits, deadline, parent, expected, original):
    review = council_check.Review(parent, expected, original)
    plan = review.check()
    require(len(plan.stories) == size, "wrong parent size")
    require(not root.resolve().is_relative_to(Path(__file__).resolve().parents[2]), "use private scratch")
    agents = studio.roster("mixed", "swarm", size)
    require(1 <= workers <= 192 and deadline > 0 and credits >= maximum(size), "invalid limits")
    root.mkdir(mode=0o700)
    directory = root / "clinic"
    directory.mkdir(mode=0o700)
    modules = (studio, studio.providers, packet, rooms, rooms.roundtable, council_check,
               council_check.council, room_review, council_check.room_check)
    contract = dict(schema="clinic/v1", id=uuid4().hex, start=7, parent=expected, inventory=review.h.revision,
                    vehicle="bicycle", effort="low", seed=seed, agents=size, workers=workers, profile="mixed",
                    workflow="clinic", credits=credits, deadline=deadline, research=False,
                    roster=[vars(a) for a in agents],
                    sources={p.name: packet.pin(p) for p in map(Path, [__file__, *[m.__file__ for m in modules]])})
    with meter.Meter(directory) as resources:
        card, _ = packet.prepare(kit, directory, contract)
        contract["versions"] = {cli: subprocess.check_output([cli, "--version"], text=True, timeout=10,
                                cwd=directory).strip() for cli in sorted({a.cli for a in agents})}
        packet.dump(directory / "contract.json", contract)
        desk = studio.Studio(directory, contract, card, [], resources, time.monotonic()+deadline)

        def batch(turns):
            def invoke(key):
                t = turns[key]
                return key, desk.call(t.agent, t.task, "note", t.parents, phase="-"+key,
                                      spread=t.page, stage=t.stage, route=t.route)
            limit = workers if next(iter(turns.values())).agent.role == "worker" else min(workers, 48)
            with ThreadPoolExecutor(max_workers=limit) as pool:
                return dict(pool.map(invoke, turns))

        Clinic(agents, plan, seed, batch).play()
    receipt = {name: packet.pin(directory / name) for name in
               ("contract.json", "events.jsonl", "resources.json", "samples.jsonl")}
    packet.dump(directory / "lock.json", receipt)
    print("Clinic", packet.pin(directory / "lock.json"), len(desk.events), "calls")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run"])
    parser.add_argument("--kit", type=Path)
    parser.add_argument("--parent", type=Path)
    parser.add_argument("--original", type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--root", type=Path)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=192)
    parser.add_argument("--deadline", type=int, default=3600)
    parser.add_argument("--credits", type=int)
    args = parser.parse_args()
    size = 1000
    credits = args.credits if args.credits is not None else maximum(size) * 11 // 10
    agents = studio.roster("mixed", "swarm", size)
    print(encode(dict(maximum_before_retries=maximum(size), credits=credits, seed=args.seed,
                      roster=Counter(a.model for a in agents))).decode(), flush=True)
    if args.action == "run":
        if not all((args.kit, args.root, args.parent, args.pin, args.original)):
            parser.error("supply --original, --parent, --pin, --kit and a new private --root")
        run(args.root, args.kit, size, args.seed, args.workers, credits, args.deadline,
            args.parent, args.pin, args.original)
