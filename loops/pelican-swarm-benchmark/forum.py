"""Two worker ledgers from one closed edit. Only the three-way ballot dispatches."""
import argparse
from collections import deque
from pathlib import Path
from random import Random

import appeal
import appeal_check
import board
import board_check
import hearing
import hearing_check
import production as studio
import rooms
from itl_inference import encode

SEED = 481376
ARMS = ("hold", "open")
SLOTS = ("first", "repeat", "reverse", "again")
TOPICS = ("the cause of the final feeling", "a choice that costs the rider something",
          "what a listener can infer without an explanation", "a sacrifice that went too far",
          "the strongest remaining objection")


def maximum(size):
    chiefs, heads, chairs, _ = studio.SIZES[size]
    groups = {10: 2, 1000: 100}[size]
    return groups * (2 * 7 * len(TOPICS) + 5 + 3) + chairs + 3 * (heads//2) + chiefs//2


def form(turn):
    return "manuscript" if turn.stage[:-1] in ("holddraft", "opendraft") else "note"


class Interrupted(appeal_check.Review):
    def __init__(self, *args):
        super().__init__(*args, interrupted=True)


class Forum(hearing.Hearing):
    def __init__(self, agents, parent, seed, batch):
        rooms.Rooms.__init__(self, agents, seed, batch)
        self.parent, self.rng = parent, Random(seed)
        self.answers.update(parent.answers)
        self.word, self.old = parent.word, parent.old
        self.heads = [a for a in self.heads if a.cli == "codex"]
        self.chiefs = [a for a in self.chiefs if a.cli == "codex"]
        self.active = [i for i in parent.active if parent.access[i] == "one"]
        self.base = {i:parent.last[i] for i in self.active}
        self.last = self.base.copy()
        self.feedback, self.previous, self.orders = {}, {}, {}
        self.books, self.logs, self.gates, self.rounds = {}, {}, {}, {}
        workers = [a for a in agents if a.role == "worker" and a.cli == "codex"]
        self.rng.shuffle(workers)
        pool = deque(workers)
        for i in self.active:
            self.members[i] = []
            for _ in board.ROLES:
                self.members[i].append(pool[0])
                pool.rotate(-1)
            order = self.rng.sample(ARMS, 2)
            self.orders[i] = dict(first=order, repeat=order, reverse=order[::-1], again=order[::-1],
                                  shortlist=self.rng.sample(["base", *ARMS], 3))
            for arm in ARMS:
                # Insert old evidence where the lead appears. It never
                # appeared in the inherited crew's actual requests.
                history = parent.history[i].copy()
                lead, *rest = parent.order[i]
                at = history.index(f"{lead}0-{i}") + 1
                if arm == "open":
                    history[at:at] = [f"{s}0-{i}" for s in rest]
                history.append(self.base[i])
                self.logs[arm,i] = history
                self.books[arm,i] = self.base[i]
                self.gates[arm,i] = parent.controls[i].copy()

    def debate(self, active, n):
        def speak(stage, role, task, options=(), *, check=False, parallel=False):
            for arm,i in active:
                branch = arm,i
                current = self.last[i] = self.books[branch]
                history = self.logs[branch]
                text = task
                if stage == "draft":
                    council = self.parent.parent.parent.parent.parent
                    text += council.rules(i).replace("2-3 words", "7-10 words of vivid prose")
                k = self.post(arm+stage+str(n), i, self.members[i][role], text, history, [i],
                              options=options, controls=self.gates[branch])
                if check:
                    self.consult(k,i)
                if stage == "draft":
                    self.previous[k], self.books[branch] = current, k
                    self.rounds[branch] = n
                if not parallel:
                    history.append(k)
            self.send()

        speak("press", 1,
              "Reopen the whole story on " + TOPICS[n-1] + ". The last story precedes its literal check. "
              "Earlier reader reviews concern the OLD version beside the question and may be newly disclosed. Challenge one review "
              "or past compromise. In choice give ONLY a spread number to change (1 to 12). Ask a precise "
              "question and propose replacement words in reason.", board.POSITIONS, check=True)
        speak("resist", 2,
              "Answer the last question. Contest the critic's proposed words by tracing consequences "
              "elsewhere. In choice give ONLY one spread number (1 to 12) to protect verbatim. "
              "In reason give a competing edit and question the critic.", board.POSITIONS)
        speak("cross", 1,
              "Answer the defender's question and challenge your own earlier assumption. Quote the "
              "decisive moment. Suggest a concrete compromise or explain why neither proposal works.")
        speak("settle", 3,
              "Mediate this exchange. Compare both fixes to the early reader question. Which demand "
              "should the author reject? Cite the cost and give a way to test the next draft.")
        speak("draft", 0,
              "Revise the whole book after the last four arguments. Weigh the mediator's verdict against "
              "older feedback. Give the rider a difficult choice. In reason admit a tradeoff. The final "
              "input checks the current story before those four arguments. ", check=True)
        for role,stage in ((1,"rebut"), (2,"defend")):
            speak(stage, role,
                  "As " + board.ROLES[role] + ", compare your demand with the final rewrite before the "
                  "check. Answer the other side. Cite exact words and name a remaining risk. Put ONLY "
                  "MORE in choice to continue the dispute or DONE to advance.", ("MORE","DONE"),
                  check=True, parallel=True)
        more = []
        for arm,i in active:
            branch = arm,i
            keys = [f"{arm}{s}{n}-{i}" for s in ("rebut","defend")]
            self.logs[branch].extend([*keys,self.books[branch]])
            if n >= 3 and n < len(TOPICS):
                self.gates[branch].extend(keys)
            if n < 3 or (n < len(TOPICS) and any(self.posts[k].code=="MORE" for k in keys)):
                more.append(branch)
        return more

    def play(self):
        active = list(self.logs)
        for n in range(1,len(TOPICS)+1):
            active = self.debate(active,n)
            if not active:
                break
        for j,i in enumerate(self.active):
            controls = list(dict.fromkeys(k for a in ARMS for k in self.gates[a,i]))
            for slot, order in self.orders[i].items():
                books = [self.base[i] if a=="base" else self.books[a,i] for a in order]
                self.ballot("forum"+slot, j if slot=="shortlist" else i, self.members[i][4],
                            [i]*len(order), books, controls)
        self.send()
        self.finalists = self.active.copy()
        for j,i in enumerate(self.active):
            k = f"forumshortlist-{j}"
            arm = self.pick(k,self.orders[i]["shortlist"])
            self.last[i] = self.pick(k,self.posts[k].parents)
            if arm == "base":
                self.history[i] = [*self.parent.history[i],self.base[i]]
            else:
                self.history[i] = self.logs[arm,i].copy()
            self.history[i].extend([k,self.last[i]])
        self.panel(prefix="forum",ballot="forumshortlist")


def run(root, kit, size, seed, workers, credits, deadline, parent, expected, *earlier):
    review = Interrupted(parent, expected, *earlier)
    review.check()
    board.dispatch(root, kit, size, seed, workers, credits, deadline, review, expected,
                   Forum, maximum, "forum", 11, form,
                   (__file__, appeal.__file__, appeal_check.__file__, hearing.__file__,
                    hearing_check.__file__, board_check.__file__, Path(__file__).with_name("forum-study")/"plan.md"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["plan","run"])
    paths = ("root","kit","parent","hearing","board","clinic","council","original")
    for name in paths:
        parser.add_argument("--"+name,type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--workers",type=int,default=200)
    parser.add_argument("--deadline",type=int,default=3600)
    parser.add_argument("--credits",type=int,default=maximum(1000)*11//10)
    args = parser.parse_args()
    print(encode(dict(maximum_before_retries=maximum(1000),credits=args.credits,seed=SEED)).decode(),flush=True)
    if args.action=="run":
        if not args.pin or not all(getattr(args,n) for n in paths):
            parser.error("supply --pin and all paths to run")
        run(args.root,args.kit,1000,SEED,args.workers,args.credits,args.deadline,args.parent,
            args.pin,args.hearing,args.board,args.clinic,args.council,args.original)
