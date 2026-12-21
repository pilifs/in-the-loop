"""Two sides of a writing dispute and the memo that carries it to the next editor."""
import argparse
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random
import subprocess
import time
from uuid import uuid4

import clinic
import clinic_check
import meter
import packet
import production as studio
import rooms
from itl_inference import encode, require

SEED = 493651
EDITS = ("brief", "echo", "file")
ROLES = ("AUTHOR", "CRITIC", "DEFENDER", "MEDIATOR", "READER")
POSITIONS = tuple(str(i) for i in range(1, 13))
TOPICS = ("an unearned payoff", "continuity of the rider and bicycle", "rhythm when read aloud",
          "a moment too hard to illustrate", "a child's reason to demand another reading")


def maximum(size):
    chiefs, heads, chairs, _ = studio.SIZES[size]
    pairs = {10: 2, 1000: 100}[size]
    return pairs * (2 * 9 * len(TOPICS) + 1 + 3) + chairs + 3 * heads + chiefs


class Board(rooms.Rooms):
    def __init__(self, agents, parent, seed, batch):
        super().__init__(agents, parent.parent.parent.seed, batch)
        self.parent, self.seed, self.rng = parent, seed, Random(seed)
        self.word = parent.word.copy()
        self.answers.update(parent.answers)
        self.base, self.last, self.orders, self.matches = {}, {}, {}, []
        self.rounds, self.previous, self.picks = {}, {}, {}
        for j, (group, winner) in enumerate(zip(parent.groups, parent.finalists, strict=True)):
            rival = self.rng.choice([i for i in group if i != winner])
            self.matches.append(self.rng.sample([winner, rival], 2))
            for i in group:
                # End the inherited discussion before either old finalist debate or panel.
                end = ("revise5" if i in parent.reopened else "appeal") + f"-{i}"
                history = parent.history[i]
                self.history[i] = history[:history.index(end)+1]
                self.controls[i] = [f"advance-{j}"]
                self.base[i] = self.last[i] = "revise5-"+str(i) if i in parent.reopened else f"{parent.picks[i]}-{i}"
                self.rounds[i] = 0
                if end != self.last[i]:
                    self.history[i].append(self.last[i])
        self.active = [i for pair in self.matches for i in pair]
        # Reassign peers across rooms. Fill unused seats before reusing an author.
        workers = [a for a in agents if a.role == "worker"]
        self.rng.shuffle(workers)
        authors = {self.members[i][0] for i in self.active}
        queue = deque(sorted(workers, key=lambda a: a in authors))

        def next_peer(exclude):
            for _ in range(len(queue)):
                peer = queue.popleft()
                queue.append(peer)
                if peer not in exclude:
                    return peer
            return queue[0]  # four-worker test roster

        for i in self.active:
            crew = self.members[i][:1]
            for _ in range(4):
                crew.append(next_peer(crew))
            self.members[i] = crew
        self.readers = [next_peer(self.members[a]+self.members[b]) for a,b in self.matches]

    def debate(self, active, n):
        def key(stage, i):
            return f"{stage}{n}-{i}"

        def speak(stage, i, role, task, options, *, parents=None, remember=True):
            k = self.post(stage+str(n), i, self.members[i][role], task,
                          self.history[i] if parents is None else parents, [i],
                          options=options, controls=self.controls[i])
            if remember:
                self.history[i].append(k)
            return k

        for i in active:
            speak("objectboard", i, 1,
                  "The final entry repeats the current whole story. Challenge it on " + TOPICS[n-1] +
                  ". Confront a past compromise. In choice put ONLY the spread number (1 to 12) "
                  "that most needs changing. In reason quote it, propose new words and ask a question.",
                  POSITIONS)
        self.send()
        for i in active:
            speak("stand", i, 2,
                  "Answer the last challenge on the preceding story. Which spread must survive verbatim? "
                  "You may defend the very one under attack. Put ONLY its number (1 to 12) in choice. "
                  "In reason quote it, explain the cost of losing it and offer a compromise.", POSITIONS)
        self.send()
        for i in active:
            speak("digest", i, 3,
                  "Mediate the last two opposing arguments on the preceding story. Send the author a memo. "
                  "In choice put ONLY the one spread number (1 to 12) you recommend preserving verbatim. "
                  "In reason reconcile the demands and explain a concrete edit and its risks. "
                  "A worker may see only your memo and the manuscript.", POSITIONS)
        self.send()
        for i in active:
            self.orders[n, i] = self.rng.sample(["brief","file"], 2)
            for arm in EDITS:
                context = [key("objectboard",i), key("stand",i)] if arm == "file" else []
                k = speak(arm, i, 0,
                          "Revise the entire final manuscript. Immediately before it is a mediator memo "
                          "(choice is one spread proposed for verbatim retention). Earlier entries if "
                          "present are the original challenge and defense. Use editorial judgment. "
                          "Explain a concession or disagreement in reason. " + self.parent.parent.rules(i),
                          (), parents=[*context, key("digest",i), self.last[i]], remember=False)
                self.previous[k] = self.last[i]
        self.send()
        for i in active:
            self.ballot("read"+str(n), i, self.members[i][4], [i,i],
                        [key(s,i) for s in self.orders[n,i]], self.controls[i])
        self.send()
        for i in active:
            ballot = key("read",i)
            chosen = self.picks[n,i] = self.pick(ballot, self.orders[n,i])
            self.last[i] = key(chosen,i)
            self.rounds[i] = n
            self.controls[i].append(ballot)
            self.history[i].extend([*self.posts[ballot].parents, ballot, self.last[i]])
            for seat, stage in ((1,"left"),(2,"right")):
                speak(stage, i, seat,
                      "As the " + ROLES[seat] + ", test the winning edit (repeated last) against your "
                      "argument and the memo. Did it answer the objection? In choice put ONLY MORE "
                      "to demand another debate or DONE to advance. In reason cite a specific gain "
                      "or loss and challenge an unresolved point.", ("MORE","DONE"), remember=False)
        self.send()
        more = []
        for i in active:
            replies = [key(s,i) for s in ("left","right")]
            self.history[i].extend([*replies, self.last[i]])
            self.controls[i].extend(replies)
            if n < 2 or (n < len(TOPICS) and any(self.posts[k].code=="MORE" for k in replies)):
                more.append(i)
        return more

    def play(self):
        active = self.active
        for n in range(1, len(TOPICS)+1):
            active = self.debate(active, n)
            if not active:
                break
        for j, pair in enumerate(self.matches):
            self.ballot("match", j, self.readers[j], pair, [self.last[i] for i in pair],
                        [k for i in pair for k in self.controls[i]])
        self.send()
        self.finalists = [self.pick(f"match-{j}", pair) for j,pair in enumerate(self.matches)]
        self.panel()

    def panel(self):
        desks = studio.groups(self.finalists, len(self.chairs))
        owners = {i:j for j,group in enumerate(desks) for i in group}
        for j,i in enumerate(self.finalists):
            k = self.post("probe", i, self.chairs[owners[i]],
                          "Read the dispute, memos and two last reactions. The final manuscript is "
                          "repeated last. Who should account for a lost condition or needless concession? "
                          "In choice put only AUTHOR, CRITIC, DEFENDER, MEDIATOR or READER. "
                          "In reason question that person's decision, citing two versions.",
                          self.history[i], [i], options=ROLES, controls=[f"match-{j}"])
            self.history[i].append(k)
        self.send()
        for i in self.finalists:
            q = f"probe-{i}"
            role = self.posts[q].code
            k = self.post("testify", i, self.members[i][ROLES.index(role) if role in ROLES else 0],
                          "Answer the chair's final question directly. Trace a specific sacrifice to a "
                          "disputed spread. Defend or retract the edit.", self.history[i], [i], controls=[q])
            self.history[i].append(k)
        self.send()
        for i in self.finalists:
            self.post("assessboard", i, self.chairs[owners[i]],
                      "Judge the reply and compare the first and last manuscripts. Recommend the last "
                      "for family reading? In choice put only YES or NO. Cite the strongest objection.",
                      self.history[i], [i], options=("YES","NO"))
        self.send()
        for j, group in enumerate(desks):
            self.post("slateboard", j, self.chairs[j],
                      f"First {len(group)} stories, then your judgments in the same order. " + rooms.PICK,
                      [self.last[i] for i in group] + [f"assessboard-{i}" for i in group], group,
                      options=map(str, range(1, len(group)+1)))
        self.send()
        slate = [self.pick(f"slateboard-{j}", g) for j, g in enumerate(desks)]
        groups = studio.groups(slate, len(self.heads))
        for j, group in enumerate(groups):
            self.ballot("selectboard", j, self.heads[j], group, [self.last[i] for i in group],
                        [f"slateboard-{owners[i]}" for i in group])
        self.send()
        books = [self.pick(f"selectboard-{j}", g) for j, g in enumerate(groups)]
        for j, i in enumerate(books):
            self.post("counter", j, self.heads[j-1],
                      "Question the department choice against the worker's defense and supervisor's "
                      "judgment. Press the choosing head to justify a specific weakness.",
                      [self.last[i], f"selectboard-{j}", f"testify-{i}", f"assessboard-{i}"], [i],
                      controls=[f"selectboard-{j}"])
        self.send()
        for j, i in enumerate(books):
            k = f"counter-{j}"
            self.post("answerboard", j, self.heads[j],
                      "Answer the challenge. Defend or retract your vote. Admit one limitation.",
                      [*self.posts[k].parents, k], [i])
        self.send()
        for j, agent in enumerate(self.chiefs):
            self.post("advice", j, agent,
                      f"First {len(books)} stories, then each challenge and reply in order. " +
                      rooms.PICK + "This is advice only.",
                      [self.last[i] for i in books] +
                      [f"{s}-{b}" for b in range(len(books)) for s in ("counter","answerboard")],
                      books, options=map(str, range(1, len(books)+1)),
                      controls=[f"selectboard-{b}" for b in range(len(books))])
        self.send()


def run(root, kit, size, seed, workers, credits, deadline, parent, expected, council, original):
    review = clinic_check.Review(parent, expected, council, original)
    review.check()
    dispatch(root, kit, size, seed, workers, credits, deadline, review, expected,
             Board, maximum, "board", 8, lambda t: "note")


def dispatch(root, kit, size, seed, workers, credits, deadline, review, expected,
             scheduler, budget, workflow, start, form, sources=()):
    """A verified parent, a scheduler and a response format per turn."""
    plan = review.plan
    require(len(plan.stories) == size, "wrong parent size")
    require(not root.resolve().is_relative_to(Path(__file__).resolve().parents[2]), "use private scratch")
    agents = studio.roster("mixed", "swarm", size)
    require(1 <= workers <= 320 and deadline > 0 and credits >= budget(size), "invalid limits")
    root.mkdir(mode=0o700)
    directory = root / workflow
    directory.mkdir(mode=0o700)
    modules = (studio, studio.providers, packet, rooms, rooms.roundtable, clinic_check, clinic,
               clinic.council_check, clinic.council_check.council, clinic.room_review, clinic.council_check.room_check)
    contract = dict(schema=workflow+"/v1", id=uuid4().hex, start=start, parent=expected, inventory=review.h.revision,
                    vehicle="bicycle", effort="low", seed=seed, agents=size, workers=workers, profile="mixed",
                    workflow=workflow, credits=credits, deadline=deadline, research=False,
                    roster=[vars(a) for a in agents],
                    sources={p.name: packet.pin(p) for p in map(Path, [__file__, *sources, *[m.__file__ for m in modules]])})
    with meter.Meter(directory) as resources:
        card, _ = packet.prepare(kit, directory, contract)
        contract["versions"] = {cli: subprocess.check_output([cli, "--version"], text=True, timeout=10,
                                cwd=directory).strip() for cli in sorted({a.cli for a in agents})}
        packet.dump(directory / "contract.json", contract)
        desk = studio.Studio(directory, contract, card, [], resources, time.monotonic()+deadline)

        def batch(turns):
            def invoke(key):
                t = turns[key]
                return key, desk.call(t.agent, t.task, form(t), t.parents, phase="-"+key,
                                      spread=t.page, stage=t.stage, route=t.route)
            limit = workers if next(iter(turns.values())).agent.role == "worker" else min(workers, 48)
            with ThreadPoolExecutor(max_workers=limit) as pool:
                return dict(pool.map(invoke, turns))

        scheduler(agents, plan, seed, batch).play()
    receipt = {name: packet.pin(directory / name) for name in
               ("contract.json", "events.jsonl", "resources.json", "samples.jsonl")}
    packet.dump(directory / "lock.json", receipt)
    print(workflow.capitalize(), packet.pin(directory / "lock.json"), len(desk.events), "calls")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run"])
    parser.add_argument("--kit", type=Path)
    parser.add_argument("--parent", type=Path)
    parser.add_argument("--original", type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--council", type=Path)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=320)
    parser.add_argument("--deadline", type=int, default=3600)
    parser.add_argument("--credits", type=int)
    args = parser.parse_args()
    size = 1000
    credits = args.credits if args.credits is not None else maximum(size) * 11 // 10
    agents = studio.roster("mixed", "swarm", size)
    print(encode(dict(maximum_before_retries=maximum(size), credits=credits, seed=args.seed,
                      roster=Counter(a.model for a in agents))).decode(), flush=True)
    if args.action == "run":
        if not all((args.kit, args.root, args.parent, args.pin, args.council, args.original)):
            parser.error("supply --original, --council, --parent, --pin, --kit and a new private --root")
        run(args.root, args.kit, size, args.seed, args.workers, credits, args.deadline,
            args.parent, args.pin, args.council, args.original)
