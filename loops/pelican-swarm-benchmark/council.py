"""Branch from the writing rooms' first ballot. Only 'run' starts live clients."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random
import subprocess
import time
from uuid import uuid4

import meter
import packet
import production as studio
import room_check
import rooms
from itl_inference import encode, require

SEED = 731625
EDITS = ("bare", "copy", "recall")
READS = ("forward", "reverse", "same")
DEBATES = {"LOGIC": ("object1", "reply1"), "RHYTHM": ("object2", "reply2")}
TOPICS = ("a cost of the winning edit compared with its rival", "cause and effect across page turns",
          "a moment a child could act out", "a risk of an unearned ending",
          "the tension between surprise and predictability", "a remaining reader objection")
VOTES = ("SEND", "AGAIN")


def maximum(size):
    chiefs, heads, chairs, _ = studio.SIZES[size]
    winners = {10: 2, 1000: 100}[size]
    # Election, six four-turn debates, four possible clarifications, three chair turns.
    return 7 * size + 32 * winners + chairs + 3 * heads + chiefs


class Council(rooms.Rooms):
    def __init__(self, agents, parent, seed, batch):
        super().__init__(agents, parent.seed, batch)
        self.seed, self.rng = seed, Random(seed)
        self.parent = parent
        self.answers.update(parent.answers)
        self.base, self.picks, self.positions = {}, {}, {}
        self.last, self.requests = {}, {}
        for room in self.rooms:
            changed = set(self.rng.sample(room, len(room)//2))
            for i in room:
                if i in changed:
                    self.word[i] = self.rng.choice([w for w in rooms.ECHO if w != parent.word[i]])
                self.positions[i] = self.rng.sample(["bare", "recall"], 2)
                self.base[i] = parent.history[i][6]
                self.controls[i] = [f"blind-{i}"]
                self.rounds[i] = 3

    def rules(self, i):
        old = self.parent.word[i]
        change = f"Do not use the old word {old} anywhere. " if self.word[i] != old else ""
        return rooms.FORMAT.format(word=self.word[i]) + change

    def branch(self):
        for i in self.stories:
            self.post("request", i, self.members[i][0],
                      "Before revising this story you can reopen one earlier debate. "
                      "Which would help? In choice put only LOGIC for motivation, RHYTHM for sound, "
                      "or SKIP for neither. State your unresolved question in reason.",
                      [self.base[i]], [i], options=(*DEBATES, "SKIP"), controls=self.controls[i])
        self.send()
        for i in self.stories:
            k = f"request-{i}"
            code = self.requests[i] = self.posts[k].code
            earlier = [f"{s}-{i}" for s in DEBATES.get(code, ())]
            for stage in EDITS:
                self.post(stage, i, self.members[i][0],
                          "Revise your whole story, the last input. Preserve its strongest idea. "
                          "If present, the two preceding messages are a past objection and rebuttal. "
                          "Judge their relevance yourself. Follow this edition's rules. " + self.rules(i),
                          [*(earlier if stage == "recall" else []), self.base[i]], [i],
                          controls=[*self.controls[i], k] if stage == "recall" else self.controls[i])
        self.send()
        for i in self.stories:
            for stage in READS:
                order = self.positions[i]
                if stage == "reverse":
                    order = order[::-1]
                self.ballot(stage, i, self.members[i][3], [i, i], [f"{s}-{i}" for s in order], [])
        self.send()
        for i in self.stories:
            k = f"forward-{i}"
            code = self.posts[k].code
            self.picks[i] = "bare" if code == "?" else self.positions[i][int(code)-1]
            self.last[i] = f"{self.picks[i]}-{i}"
            self.controls[i].append(k)
            self.history[i] = [*self.parent.history[i][:7], *self.posts[k].parents,
                               *[f"{s}-{i}" for s in READS], self.last[i]]

    def elect(self):
        groups = []
        for room in self.rooms:
            for group in studio.groups(self.rng.sample(room, len(room)), 10 if len(room)==100 else 2):
                names = {self.members[i][0].name for i in group}
                reader = next((self.members[i][0] for i in room if self.members[i][0].name
                               not in names), self.members[group[0]][1])
                self.ballot("shortlist", len(groups), reader, group, [self.last[i] for i in group],
                            [f"forward-{i}" for i in group])
                groups.append(group)
        self.send()
        self.finalists = []
        for j, group in enumerate(groups):
            k = f"shortlist-{j}"
            winner = self.pick(k, group)
            self.finalists.append(winner)
            self.controls[winner].append(k)

    def discuss(self, active, n):
        for i in active:
            self.post(f"dispute{n}", i, self.members[i][1],
                      "The ledger begins with seven historical entries, then two alternatives, three ballots "
                      "(middle ballot saw reversed alternatives), then the working text and subsequent debate. "
                      f"As critic, question {TOPICS[n-4]}. Cite the latest text and an earlier argument. "
                      "Press for one change and ask a pointed question.",
                      self.history[i], [i], controls=self.controls[i])
        self.send()
        for i in active:
            self.history[i].append(f"dispute{n}-{i}")
            self.post(f"answer{n}", i, self.members[i][2],
                      "Answer the critic's final question directly. Defend the strongest choice in the "
                      "latest manuscript. Argue from a conflicting reading and propose a compromise.",
                      self.history[i], [i])
        self.send()
        for i in active:
            self.history[i].append(f"answer{n}-{i}")
            self.post(f"write{n}", i, self.members[i][0], rooms.EDIT + self.rules(i), self.history[i], [i])
        self.send()
        for i in active:
            self.last[i] = f"write{n}-{i}"
            self.rounds[i] = n
            self.history[i].append(self.last[i])
            self.post(f"decide{n}", i, self.members[i][3],
                      "Has the author resolved the most serious objection? In choice put only AGAIN "
                      "for another worker debate or SEND for supervisor review. Name a remaining risk in reason.",
                      self.history[i], [i], options=VOTES)
        self.send()
        for i in active:
            k = f"decide{n}-{i}"
            self.history[i].append(k)
            if 5 <= n < 9:
                self.controls[i].append(k)
                if self.posts[k].code == "?":
                    self.post(f"clarify{n}", i, self.members[i][3],
                              "Your final vote was unclear. Confirm what you want next. In choice put exactly "
                              "one word, AGAIN for another worker debate or SEND for supervisor review.",
                              self.history[i], [i], options=VOTES, controls=[k])
        if self.pending:
            self.send()
        more = []
        for i in active:
            k = f"clarify{n}-{i}"
            if k in self.posts:
                self.history[i].append(k)
                self.controls[i].append(k)
            if n == 4 or (n < 9 and self.posts[self.history[i][-1]].code == "AGAIN"):
                more.append(i)
        return more

    def panel(self):
        desks = studio.groups(self.finalists, len(self.chairs))
        owner = {i: j for j,group in enumerate(desks) for i in group}
        roles = ("AUTHOR", "CRITIC", "DEFENDER", "READER")
        for i in self.finalists:
            self.post("query", i, self.chairs[owner[i]],
                      "Read the debate. Challenge a compromise that may have buried an earlier insight. "
                      "In choice name only AUTHOR, CRITIC, DEFENDER or READER. In reason ask that participant "
                      "a concrete question about the latest edit.",
                      self.history[i], [i], controls=self.controls[i], options=roles)
        self.send()
        for i in self.finalists:
            k = f"query-{i}"
            role = self.posts[k].code
            seat = roles.index(role) if role in roles else 0
            self.post("respond", i, self.members[i][seat],
                      f"Answer the supervisor as {roles[seat]}. Name two conflicting positions and "
                      "what the final draft preserved or lost.", [*self.history[i], k], [i], controls=[k])
        self.send()
        for i in self.finalists:
            self.post("ready", i, self.chairs[owner[i]],
                      "Is this version ready? Put YES or NO in choice. Cite one beat and explain whether "
                      "the participant answered your objection.", [*self.history[i], f"query-{i}", f"respond-{i}"],
                      [i], options=("YES", "NO"))
        self.send()
        for j, group in enumerate(desks):
            self.post("nominate", j, self.chairs[j],
                      f"First {len(group)} manuscripts, then your assessments in the same order. " + rooms.PICK,
                      [self.last[i] for i in group] + [f"ready-{i}" for i in group],
                      group, options=map(str, range(1,len(group)+1)))
        self.send()
        slate = [self.pick(f"nominate-{j}", g) for j,g in enumerate(desks)]
        groups = studio.groups(slate, len(self.heads))
        for j, group in enumerate(groups):
            self.ballot("select", j, self.heads[j], group, [self.last[i] for i in group],
                        [f"nominate-{owner[i]}" for i in group])
        self.send()
        books = [self.pick(f"select-{j}", g) for j,g in enumerate(groups)]
        for j,i in enumerate(books):
            self.post("criticize", j, self.heads[j-1],
                      "Examine the manuscript, department vote, supervisory judgment and worker answer. "
                      "What did this choice overlook? Press for a reconsideration.",
                      [self.last[i], f"select-{j}", f"ready-{i}", f"respond-{i}"], [i], controls=[f"select-{j}"])
        self.send()
        for j,i in enumerate(books):
            k = f"criticize-{j}"
            self.post("justify", j, self.heads[j],
                      "Answer the final challenge. Defend or retract your choice with one specific concession.",
                      [*self.posts[k].parents, k], [i])
        self.send()
        for j,a in enumerate(self.chiefs):
            self.post("recommend", j, a,
                      f"First {len(books)} manuscripts, then challenge and reply pairs in the same order. "
                      + rooms.PICK + "This is advice only.",
                      [self.last[i] for i in books] +
                      [f"{s}-{b}" for b in range(len(books)) for s in ("criticize","justify")],
                      books, options=map(str,range(1,len(books)+1)), controls=[f"select-{b}" for b in range(len(books))])
        self.send()

    def play(self):
        self.branch()
        self.elect()
        active = self.finalists
        for n in range(4,10):
            active = self.discuss(active, n)
            if not active:
                break
        self.panel()

def run(root, kit, size, seed, workers, credits, deadline, parent, expected):
    original = room_check.Review(parent, expected)
    plan = original.check()
    require(len(plan.stories) == size, "wrong parent size")
    require(not root.resolve().is_relative_to(Path(__file__).resolve().parents[2]), "use private scratch")
    agents = studio.roster("mixed", "swarm", size)
    require(1 <= workers <= 192 and deadline > 0 and credits >= maximum(size), "invalid limits")
    root.mkdir(mode=0o700)
    directory = root / "council"
    directory.mkdir(mode=0o700)
    contract = dict(schema="council/v1", id=uuid4().hex, start=6, parent=expected, inventory=original.h.revision, vehicle="bicycle", effort="low",
                    seed=seed, agents=size, workers=workers, profile="mixed", workflow="council",
                    credits=credits, deadline=deadline, research=False, roster=[vars(a) for a in agents],
                    sources={p.name: packet.pin(p) for p in map(Path, (
                        __file__, studio.__file__, studio.providers.__file__, packet.__file__, rooms.__file__, rooms.roundtable.__file__, room_check.__file__))})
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
        Council(agents, plan, seed, batch).play()
    receipt = {name: packet.pin(directory / name) for name in
               ("contract.json", "events.jsonl", "resources.json", "samples.jsonl")}
    packet.dump(directory / "lock.json", receipt)
    print("Council", packet.pin(directory / "lock.json"), len(desk.events), "calls")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run"])
    parser.add_argument("--kit", type=Path)
    parser.add_argument("--parent", type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--root", type=Path)
    parser.add_argument("--size", type=int, choices=(1000,), default=1000)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=192)
    parser.add_argument("--deadline", type=int, default=3600)
    parser.add_argument("--credits", type=int)
    args = parser.parse_args()
    credits = args.credits if args.credits is not None else maximum(args.size) * 11 // 10
    agents = studio.roster("mixed", "swarm", args.size)
    print(encode(dict(maximum_before_retries=maximum(args.size), credits=credits, seed=args.seed,
                      roster=Counter(a.model for a in agents))).decode(), flush=True)
    if args.action == "run":
        if not args.kit or not args.root or not args.parent or not args.pin:
            parser.error("supply --parent, --pin, --kit and a new private --root")
        run(args.root, args.kit, args.size, args.seed, args.workers, credits, args.deadline, args.parent, args.pin)

