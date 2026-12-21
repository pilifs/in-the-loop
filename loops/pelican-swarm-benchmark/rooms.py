"""Replay the writing rooms from recorded choices or explicitly run them live."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from random import Random
import subprocess
import time
from uuid import uuid4

import meter
import packet
import production as studio
import roundtable
from roundtable import Turn, masked
from itl_inference import encode, require

SEED = 315879
ARMS = ("full", "short", "repeat")
ECHO = ("ding", "whirr", "swish", "hop", "zoom", "splash", "ring", "roll", "whoosh", "hush")
THEMES = ("a promise", "a race lost", "a sound goes missing", "a shy friend", "finding home",
          "a storm", "a mistaken delivery", "a tiny passenger", "a surprise detour", "a night ride")
FOCUS = ("story logic and motivation", "read-aloud rhythm and surprise", "illustratable action",
         "emotional payoff", "what a child could predict", "the opening and ending together")
FORMAT = ("In choice write the WHOLE story as 12 short spread texts separated by | (11 bars), "
          "no title or numbering. Aim for 2-3 words per spread. "
          "Include the whole word {word} in spreads 1 and 12 only, ignoring case. ")
EDIT = ("You are the author. Revise the latest story in light of the last objection and rebuttal. "
        "Earlier entries if present are history. You may reject either argument. "
        "Explain the tradeoff in reason. ")
PICK = ("Choose the most promising complete story for a family to read again. "
        "In choice put ONLY its 1-based number. Cite the decisive moment and strongest rival in reason. ")


def maximum(size):
    chiefs, heads, chairs, _ = studio.SIZES[size]
    finalists = {10: 2, 1000: 100}[size]
    return 10*size + 20*finalists + chairs + 3*heads + chiefs


@dataclass
class Post:
    turn: Turn
    parents: list
    controls: list
    stories: list
    options: tuple
    code: str = "-"


class Rooms:
    """Append posts in stage order. A barrier admits only completed replies."""
    def __init__(self, agents, seed, batch):
        self.chiefs, self.heads, self.chairs, workers = [
            [a for a in agents if a.role == role] for role in studio.ROLES]
        self.seed, self.batch = seed, batch
        self.rng = Random(seed)
        self.posts, self.answers, self.pending = {}, {}, {}
        self.stories = list(range(len(agents)))
        self.rooms = studio.groups(self.stories, {10:1, 1000:10}[len(agents)])
        self.rooms_by_id, self.members, self.word, self.order = {}, {}, {}, {}
        for r, (room, members) in enumerate(zip(self.rooms, studio.groups(workers, len(self.rooms)))):
            self.rng.shuffle(members)
            for n,i in enumerate(room):
                self.rooms_by_id[i] = r
                self.members[i] = [members[(n+k) % len(members)] for k in range(4)]
                self.word[i] = self.rng.choice(ECHO)
                self.order[i] = self.rng.sample(ARMS, 3)
        self.history = {i: [] for i in self.stories}
        self.controls = {i: [] for i in self.stories}
        self.rounds = {i: 2 for i in self.stories}

    def post(self, stage, index, agent, task, parents, stories, *, options=(), bare=False, controls=()):
        key = f"{stage}-{index}"
        require(key not in self.posts, "duplicate room post")
        inputs = [self.answers[k] if bare else masked(self.answers[k], "real") for k in parents]
        t = Turn(agent, stage, task, inputs)
        self.posts[key] = Post(t, list(parents), list(controls), list(stories), tuple(options))
        self.pending[key] = t
        return key

    def send(self):
        keys = list(self.pending)
        self.rng.shuffle(keys)
        answers = self.batch({k: self.pending[k] for k in keys})
        for k in keys:
            p = self.posts[k]
            if p.options:
                value = answers[k].value.strip().upper()
                p.code = value if value in p.options else "?"
        self.answers.update(answers)
        self.pending.clear()

    def pick(self, k, options):
        code = self.posts[k].code
        return options[0 if code == "?" else int(code)-1]

    def ballot(self, stage, j, agent, group, parents, controls, task=PICK):
        return self.post(stage, j, agent, task, parents, group, bare=True, controls=controls,
                         options=map(str, range(1, len(group)+1)))

    def debate(self, active, n):
        for i in active:
            question = ("As challenger, dispute the latest whole draft on " + FOCUS[n-1] +
                        ". Cite an exact beat, press a specific change and ask a hard question. "
                        "If earlier arguments are present, confront the last compromise.")
            self.post(f"object{n}", i, self.members[i][1], question, self.history[i], [i],
                      controls=self.controls[i])
        self.send()
        for i in active:
            self.history[i].append(f"object{n}-{i}")
            self.post(f"reply{n}", i, self.members[i][2],
                      "Defend the strongest choice in the latest draft against the final objection. "
                      "Answer its question directly. Cite a beat. Offer a competing edit or defend keeping it.",
                      self.history[i], [i])
        self.send()
        for i in active:
            history = self.history[i]
            history.append(f"reply{n}-{i}")
            for stage in ARMS if n == 2 else (f"edit{n}",):
                self.post(stage, i, self.members[i][0], EDIT + FORMAT.format(word=self.word[i]),
                          history[-3:] if stage == "short" else history, [i])
        self.send()
        if n != 2:
            for i in active:
                self.history[i].append(f"edit{n}-{i}")
                self.rounds[i] = n

    def shortlist(self):
        for i in self.stories:
            self.ballot("blind", i, self.members[i][3], [i]*3,
                        [f"{a}-{i}" for a in self.order[i]], [])
        self.send()
        for i in self.stories:
            k = f"blind-{i}"
            chosen = self.pick(k, self.order[i]) if self.posts[k].code != "?" else "full"
            self.history[i].append(f"{chosen}-{i}")
            self.rounds[i] = 2
            self.controls[i].append(k)

        groups = []
        for room in self.rooms:
            shuffled = self.rng.sample(room, len(room))
            for group in studio.groups(shuffled, 10 if len(room) == 100 else 2):
                j = len(groups)
                groups.append(group)
                names = {self.members[i][0].name for i in group}
                reader = next((self.members[i][0] for i in room if self.members[i][0].name
                               not in names), self.members[group[0]][1])
                self.ballot("elect", j, reader, group, [self.history[i][-1] for i in group],
                            [f"blind-{i}" for i in group])
        self.send()
        finalists = []
        for j, group in enumerate(groups):
            k = f"elect-{j}"
            i = self.pick(k, group)
            finalists.append(i)
            self.controls[i].append(k)
        return finalists

    def play(self):
        for i in self.stories:
            task = ("Draft a complete original pelican bicycle story with a problem, turn and payoff about "
                    + THEMES[self.rooms_by_id[i]] + ". " + FORMAT.format(word=self.word[i]))
            self.history[i].append(self.post("draft", i, self.members[i][0], task, [], [i]))
        self.send()
        for n in (1, 2):
            self.debate(self.stories, n)
        active = self.finalists = self.shortlist()
        for n in range(3, 7):
            self.debate(active, n)
            for i in active:
                self.post(f"vote{n}", i, self.members[i][3],
                          "Read the whole debate. Has the latest draft answered the strongest challenge? "
                          "Put SEND or AGAIN in choice. Explain the remaining risk or a specific next edit.",
                          self.history[i], [i], options=("SEND", "AGAIN"))
            self.send()
            more = []
            for i in active:
                k = f"vote{n}-{i}"
                if n == 3 or (n < 6 and self.posts[k].code == "AGAIN"):
                    self.history[i].append(k)
                    more.append(i)
                    if n > 3:
                        self.controls[i].append(k)
            active = more
            if not active:
                break
        self.panel()

    def panel(self):
        desks = studio.groups(self.finalists, len(self.chairs))
        owner = {i: j for j,group in enumerate(desks) for i in group}
        for i in self.finalists:
            n = self.rounds[i]
            k = f"vote{n}-{i}"
            self.post("question", i, self.chairs[owner[i]],
                      "Read the worker debate and its last vote. Question a weak compromise before "
                      "this book advances. Put AUTHOR, CRITIC or DEFENDER in choice and your question in reason.",
                      [*self.history[i], k], [i], options=("AUTHOR", "CRITIC", "DEFENDER"),
                      controls=[f"vote{r}-{i}" for r in range(4,min(5,n)+1)])
        self.send()
        for i in self.finalists:
            k = f"question-{i}"
            role = {"CRITIC":1, "DEFENDER":2}.get(self.posts[k].code, 0)
            self.post("answer", i, self.members[i][role],
                      "Answer the supervisor's final question as the " + ("author", "critic", "defender")[role]
                      + ". Cite one earlier argument and a specific consequence in the latest story.",
                      [*self.posts[k].parents, k], [i], controls=[k])
        self.send()
        for i in self.finalists:
            k = f"answer-{i}"
            self.post("assess", i, self.chairs[owner[i]],
                      "Given the full debate and your exchange, is the story ready? Give YES or NO in choice. "
                      "Cite the decisive objection or resolution in reason.",
                      [*self.posts[k].parents, k], [i], options=("YES", "NO"))
        self.send()
        for j, group in enumerate(desks):
            self.ballot("screen", j, self.chairs[j], group,
                        [self.history[i][-1] for i in group] + [f"assess-{i}" for i in group], [],
                        f"First {len(group)} inputs are stories followed by your YES/NO marks in order. " + PICK)
        self.send()
        slate = [self.pick(f"screen-{j}", g) for j,g in enumerate(desks)]
        packages = studio.groups(slate, len(self.heads))
        for j, group in enumerate(packages):
            self.ballot("head", j, self.heads[j], group, [self.history[i][-1] for i in group],
                        [f"screen-{owner[i]}" for i in group])
        self.send()
        books = [self.pick(f"head-{j}", g) for j,g in enumerate(packages)]
        for j,i in enumerate(books):
            self.post("challenge", j, self.heads[j-1],
                      "Question the winning story, department choice and chair assessment. "
                      "Identify an overlooked reader risk and ask for a defense.",
                      [self.history[i][-1], f"head-{j}", f"assess-{i}"], [i], controls=[f"head-{j}"])
        self.send()
        for j,i in enumerate(books):
            k = f"challenge-{j}"
            self.post("defend", j, self.heads[j],
                      "Address the other department's challenge to your choice. Concede a real limitation.",
                      [*self.posts[k].parents, k], [i])
        self.send()
        for j,a in enumerate(self.chiefs):
            self.post("final", j, a,
                      f"First {len(books)} inputs are finalists. Then pairs of challenge and defense in order. "
                      + PICK + "This recommendation does not authorize publication.",
                      [self.history[i][-1] for i in books] +
                      [f"{s}-{b}" for b in range(len(books)) for s in ("challenge","defend")],
                      books, options=map(str,range(1,len(books)+1)), controls=[f"head-{b}" for b in range(len(books))])
        self.send()


def run(root, kit, size, seed, workers, credits, deadline):
    require(not root.resolve().is_relative_to(Path(__file__).resolve().parents[2]), "use private scratch")
    agents = studio.roster("mixed", "swarm", size)
    require(1 <= workers <= 192 and deadline > 0 and credits >= maximum(size), "invalid limits")
    root.mkdir(mode=0o700)
    directory = root / "rooms"
    directory.mkdir(mode=0o700)
    contract = dict(schema="rooms/v1", id=uuid4().hex, start=5, vehicle="bicycle", effort="low",
                    seed=seed, agents=size, workers=workers, profile="mixed", workflow="rooms",
                    credits=credits, deadline=deadline, research=False, roster=[vars(a) for a in agents],
                    sources={p.name: packet.pin(p) for p in map(Path, (
                        __file__, studio.__file__, studio.providers.__file__, packet.__file__, roundtable.__file__))})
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
        Rooms(agents, seed, batch).play()
    receipt = {name: packet.pin(directory / name) for name in
               ("contract.json", "events.jsonl", "resources.json", "samples.jsonl")}
    packet.dump(directory / "lock.json", receipt)
    print("Rooms", packet.pin(directory / "lock.json"), len(desk.events), "calls")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run"])
    parser.add_argument("--kit", type=Path)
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
        if not args.kit or not args.root:
            parser.error("supply --kit and a new private --root")
        run(args.root, args.kit, args.size, args.seed, args.workers, credits, args.deadline)
