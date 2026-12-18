"""Does the crew benefit from seeing more than one review of the same manuscript?"""
import argparse
from collections import Counter, deque
from pathlib import Path
from random import Random

import board
import board_check
import hearing
import hearing_check
import production as studio
import rooms
from itl_inference import encode

SEED = 761228
SLOTS = ("h1", "h2", "l1", "l2")
LIMIT = 3


def maximum(size):
    chiefs, heads, chairs, _ = studio.SIZES[size]
    pairs = {10: 2, 1000: 100}[size]
    return pairs * (2 * (6 + 10 * LIMIT) + 4) + chairs + 3 * heads + chiefs


def form(turn):
    return "manuscript" if turn.stage.startswith("rework") else "note"


class Appeal(hearing.Hearing):
    def __init__(self, agents, parent, seed, batch):
        rooms.Rooms.__init__(self, agents, parent.parent.parent.parent.parent.seed, batch)
        self.parent, self.seed, self.rng = parent, seed, Random(seed)
        self.answers.update(parent.answers)
        self.matches, self.active, self.members = parent.matches, parent.active, parent.members
        self.word, self.old = parent.word, parent.old
        self.base, self.last = parent.last.copy(), parent.last.copy()
        self.feedback, self.previous, self.order, self.access, self.readers = {}, {}, {}, {}, {}
        self.rounds = dict.fromkeys(self.stories, 0)
        for pair in self.matches:
            one, four = self.rng.sample(pair, 2)
            self.access[one], self.access[four] = "one", "four"

        # Keep readers across versions. Avoid crew members on this story
        # except on the four-worker test roster.
        pools = {}
        for letter, (_, model) in zip("hl", studio.providers.PROFILES["mixed"][-1], strict=True):
            workers = [a for a in agents if a.role == "worker" and a.model == model]
            self.rng.shuffle(workers)
            pools[letter] = deque(workers)
        for i in self.active:
            prior = parent.history[i]
            self.history[i] = prior[:-2] if i in parent.finalists else prior.copy()
            self.controls[i] = parent.controls[i].copy()
            self.order[i] = self.rng.sample(SLOTS, 4)
            for slot in SLOTS:
                pool = pools[slot[0]]
                if len(agents) > 10:
                    while pool[0] in self.members[i]:
                        pool.rotate(-1)
                self.readers[i, slot] = pool[0]
                pool.rotate(-1)

    def worker(self, stage, i, role, task, options=(), *, check=False):
        k = self.post(stage, i, self.members[i][role], task, self.history[i], [i],
                      options=options, controls=self.controls[i])
        if check:
            self.consult(k, i)
        return k

    def read(self, active, n):
        for i in active:
            for slot in SLOTS:
                k = self.post(slot+str(n), i, self.readers[i, slot],
                              "First a story question, then a manuscript. Does this text meet the test "
                              "in the question? Put only YES or NO in choice. Cite decisive words and "
                              "one risk in reason. Ignore formatting and author intentions.",
                              [f"issue-{i}", self.last[i]], [i], options=hearing.YES_NO,
                              controls=self.controls[i])
                self.pending[k].parents[-1] = self.answers[self.last[i]]
        self.send()
        for i in active:
            slots = self.order[i] if self.access[i] == "four" else self.order[i][:1]
            self.history[i].extend([f"issue-{i}", self.last[i], *(f"{s}{n}-{i}" for s in slots)])

    def debate(self, active, n):
        for stage, role, task in (
            ("clash", 1, "Challenge the latest reader feedback. The last entries are the fixed question, "
             "current text and review(s). In choice name ONLY one spread number (1 to 12) you want "
             "changed. In reason question an assumption, cite an exact phrase and propose a concrete fix."),
            ("guard", 2, "Answer that last challenge. Which spread would you protect against revision? "
             "Put ONLY its number (1 to 12) in choice. In reason dispute an interpretation of the "
             "reader feedback. Give a competing solution and explain what the critic's change costs."),
            ("broker", 3, "Arbitrate that dispute. Test both arguments against the latest review(s) "
             "and the repeated story question. Offer a compromise or take a side. In reason explain "
             "one danger and a way to check it against the whole plot.")):
            for i in active:
                k = self.worker(stage+str(n), i, role, task, () if role == 3 else board.POSITIONS)
                self.history[i].append(k)
            self.send()
        for i in active:
            rules = self.parent.parent.parent.parent.rules(i).replace("2-3 words", "7-10 words of vivid prose")
            k = self.worker("rework"+str(n), i, 0,
                            "Rewrite all twelve scenes in light of the latest three arguments. "
                            "Meet the fixed reader test while keeping the story delightful to reread. "
                            "In reason name a concession you refuse. The last two inputs repeat the "
                            "current version and check it. " + rules, check=True)
            self.pending[k].parents.insert(-1, self.answers[self.last[i]])
            self.posts[k].parents.append(self.last[i])
            self.previous[k], self.last[i] = self.last[i], k
            self.rounds[i] = n
        self.send()
        self.read(active, n)
        for i in active:
            for stage, role in (("protest",1), ("concede",2)):
                self.worker(stage+str(n), i, role,
                            "As " + board.ROLES[role] + ", confront the new review(s) immediately "
                            "before the literal check. Did the rewrite fix one thing by breaking another? "
                            "Cite evidence across versions and answer your opponent. In choice put only "
                            "MORE to reopen debate or DONE to move to the final ballot.", ("MORE","DONE"),
                            check=True)
        self.send()
        more = []
        for i in active:
            replies = [f"{s}{n}-{i}" for s in ("protest","concede")]
            self.history[i].extend(replies)
            if n == 1 or (n < LIMIT and any(self.posts[k].code == "MORE" for k in replies)):
                more.append(i)
            if n >= 2 and n < LIMIT:
                self.controls[i].extend(replies)
        return more

    def play(self):
        for i in self.active:
            self.worker("issue", i, 4,
                        "Read the latest story after the previous debates. Pose one hard yes/no test "
                        "of whether a young listener can follow the emotional cause of the ending. "
                        "In choice give the question. In reason specify what evidence would satisfy it. "
                        "Do not supply an answer. The last input is the current manuscript.")
        self.send()
        active = self.active
        self.read(active, 0)
        for n in range(1, LIMIT+1):
            active = self.debate(active, n)
            if not active:
                break

        for i in self.active:
            versions = [self.base[i], *(f"rework{n}-{i}" for n in range(1, self.rounds[i]+1))]
            self.rng.shuffle(versions)
            self.ballot("recallvote", i, self.members[i][4], [i]*len(versions), versions, self.controls[i])
        self.send()
        for i in self.active:
            vote = f"recallvote-{i}"
            self.last[i] = self.pick(vote, self.posts[vote].parents)
            self.history[i].extend([vote, self.last[i]])
        for j, pair in enumerate(self.matches):
            self.ballot("faceoff", j, self.parent.parent.readers[j], pair, [self.last[i] for i in pair],
                        [f"recallvote-{i}" for i in pair])
        self.send()
        self.finalists = [self.pick(f"faceoff-{j}", pair) for j, pair in enumerate(self.matches)]
        self.panel(prefix="senior", ballot="faceoff")


def run(root, kit, size, seed, workers, credits, deadline, parent, expected, *earlier):
    review = hearing_check.Review(parent, expected, *earlier)
    review.check()
    board.dispatch(root, kit, size, seed, workers, credits, deadline, review, expected,
                   Appeal, maximum, "appeal", 10, form,
                   (__file__, hearing.__file__, hearing_check.__file__, board_check.__file__))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run"])
    required = ("root","kit","parent","board","clinic","council","original")
    for name in required:
        parser.add_argument("--"+name, type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=288)
    parser.add_argument("--deadline", type=int, default=3600)
    parser.add_argument("--credits", type=int, default=maximum(1000)*11//10)
    args = parser.parse_args()
    print(encode(dict(maximum_before_retries=maximum(1000), credits=args.credits, seed=args.seed,
                      roster=Counter(a.model for a in studio.roster("mixed","swarm",1000)))).decode(), flush=True)
    if args.action == "run":
        if not args.pin or not all(getattr(args,name) for name in required):
            parser.error("supply --pin and all paths to run")
        run(args.root,args.kit,1000,args.seed,args.workers,args.credits,args.deadline,
            args.parent,args.pin,args.board,args.clinic,args.council,args.original)
