"""Reopen a disputed manuscript. The author's request controls exactly one edit."""
import argparse
from collections import Counter
from pathlib import Path
from random import Random

import board
import board_check
import clinic
import production as studio
import rooms
from itl_inference import encode

SEED = 851032
EDITS = ("memo", "link", "push")
VERSIONS = ("base", *EDITS)
TOPICS = ("a missing cause for the ending", "the cost or difficulty of the rider's choice",
          "whether a child can anticipate a surprise", "the strongest surviving objection")
YES_NO = ("YES", "NO")


def maximum(size):
    chiefs, heads, chairs, _ = studio.SIZES[size]
    pairs = {10:2, 1000:100}[size]
    return pairs * (2 * 14 * len(TOPICS) + 4) + chairs + 3 * heads + chiefs


def form(turn):
    return "manuscript" if turn.stage[:-1] in EDITS else "note"


class Hearing(rooms.Rooms):
    def __init__(self, agents, parent, seed, batch):
        super().__init__(agents, parent.parent.parent.parent.seed, batch)
        self.parent, self.seed, self.rng = parent, seed, Random(seed)
        self.answers.update(parent.answers)
        self.matches, self.active, self.members = parent.matches, parent.active, parent.members
        self.word, self.old = parent.word, parent.parent.parent.parent.word
        self.base, self.last = parent.last.copy(), parent.last.copy()
        self.feedback, self.previous, self.orders, self.picks = {}, {}, {}, {}
        self.rounds = dict.fromkeys(self.stories, 0)
        for i in self.active:
            # The board's match and panel are absent even on a board winner.
            prior = parent.history[i]
            self.history[i] = prior[:-2] if i in parent.finalists else prior.copy()
            self.controls[i] = parent.controls[i].copy()

    def consult(self, key, i):
        source = self.feedback[key] = self.last[i]
        counts = clinic.inspect(self.answers[source].value, self.word[i], self.old[i])
        text = clinic.report(counts, self.word[i], self.old[i])
        self.pending[key].parents.append(studio.Contribution("literal-"+source, text, ""))

    def debate(self, active, n):
        def key(stage, i):
            return f"{stage}{n}-{i}"

        def speak(stage, i, role, task, options, *, check=False):
            k = self.post(stage+str(n), i, self.members[i][role], task, self.history[i],
                          [i], options=options, controls=self.controls[i])
            if check:
                self.consult(k, i)
            self.history[i].append(k)

        for i in active:
            speak("raise", i, 1,
                  "Challenge the last story on " + TOPICS[n-1] + ". Confront an earlier compromise. "
                  "Which spread most needs rewriting? Put ONLY its number (1 to 12) in choice. "
                  "In reason ask a specific question and propose a testable change to the story. "
                  "The last input checks only word placement and structure.", board.POSITIONS, check=True)
        self.send()
        for i in active:
            speak("save", i, 2,
                  "Answer the last critic. Which spread must be protected verbatim? In choice put ONLY "
                  "its number (1 to 12). In reason debate the proposed fix, name the cost of accepting it "
                  "and offer an alternative elsewhere in the story.", board.POSITIONS)
        self.send()
        for i in active:
            speak("letter", i, 3,
                  "Write a memo on the last dispute for the author. In choice put ONLY one spread "
                  "number (1 to 12) to preserve. In reason explain the hardest disagreement, propose a "
                  "resolution and name one risk. The author can reopen the two original arguments.",
                  board.POSITIONS)
        self.send()
        for i in active:
            k = self.post("lookup"+str(n), i, self.members[i][0],
                          "Before rewriting the whole story, decide whether you need to open the original "
                          "challenge and defense behind this memo. You have the memo, manuscript and a "
                          "literal check. Put only OPEN or SKIP in choice. What is missing or settled?",
                          [key("letter",i), self.last[i]], [i], options=("OPEN","SKIP"), controls=self.controls[i])
            self.consult(k,i)
        self.send()
        for i in active:
            lookup = key("lookup",i)
            self.orders[n,i] = self.rng.sample(EDITS,3)
            rules = self.parent.parent.parent.rules(i).replace("2-3 words", "7-10 words of vivid prose")
            for arm in EDITS:
                opened = arm=="push" or (arm=="link" and self.posts[lookup].code=="OPEN")
                args = [key("raise",i), key("save",i)] if opened else []
                k = self.post(arm+str(n), i, self.members[i][0],
                              "Rewrite the entire story as twelve connected scenes with a setup, difficult "
                              "choice and earned payoff. The last three inputs are the mediator memo "
                              "(number to preserve), current text and a literal check of that text. Earlier "
                              "inputs if present are the original challenge and defense. Use judgment. "
                              "Explain a concession in reason. " + rules,
                              [*args, key("letter",i), self.last[i]], [i],
                              controls=[*self.controls[i],lookup] if arm=="link" else self.controls[i])
                self.previous[k] = self.last[i]
                self.consult(k,i)
        self.send()
        for i in active:
            for arm in VERSIONS:
                candidate = self.last[i] if arm=="base" else key(arm,i)
                k = self.post("rate"+arm+str(n), i, self.members[i][4],
                              "First a critic's objection (spread number and reason), then a manuscript. "
                              "Does this manuscript resolve the underlying objection? It may do so another "
                              "way. Put ONLY YES or NO in choice. In reason cite decisive words and defend "
                              "your judgment. Ignore formatting and the author's intentions.",
                              [key("raise",i),candidate], [i], options=YES_NO, controls=self.controls[i])
                # Withhold the author's explanation even on the untouched manuscript.
                self.pending[k].parents[-1] = self.answers[candidate]
            self.ballot("poll"+str(n), i, self.members[i][4], [i]*3,
                        [key(s,i) for s in self.orders[n,i]], self.controls[i])
        self.send()
        more = []
        for i in active:
            ballot = key("poll",i)
            arm = self.picks[n,i] = self.pick(ballot, self.orders[n,i])
            self.last[i] = key(arm,i)
            self.rounds[i] = n
            self.controls[i].append(ballot)
            self.history[i].extend([key("lookup",i), *self.posts[ballot].parents, ballot,
                                    key("rate"+arm,i), self.last[i]])
            for role,stage in ((1,"insist"),(2,"yield")):
                k = self.post(stage+str(n), i, self.members[i][role],
                              "As " + board.ROLES[role] + ", reconsider the tradeoff. The last four inputs "
                              "are the reader's vote, a separate verdict on the objection, the chosen story "
                              "and its literal check. Challenge the verdict or defend it with two concrete "
                              "examples. In choice put only MORE to demand further debate or DONE to advance.",
                              self.history[i], [i], options=("MORE","DONE"), controls=self.controls[i])
                self.consult(k,i)
        self.send()
        for i in active:
            replies = [key(s,i) for s in ("insist","yield")]
            self.history[i].extend([*replies, self.last[i]])
            self.controls[i].extend(replies)
            if n<2 or (n<len(TOPICS) and any(self.posts[k].code=="MORE" for k in replies)):
                more.append(i)
        return more

    def play(self):
        active = self.active
        for n in range(1,len(TOPICS)+1):
            active = self.debate(active,n)
            if not active:
                break
        for j,pair in enumerate(self.matches):
            self.ballot("duel", j, self.parent.readers[j], pair, [self.last[i] for i in pair],
                        [k for i in pair for k in self.controls[i]])
        self.send()
        self.finalists = [self.pick(f"duel-{j}", pair) for j,pair in enumerate(self.matches)]
        self.panel()

    def panel(self, prefix="", ballot="duel"):
        desks = studio.groups(self.finalists,len(self.chairs))
        owners = {i:j for j,group in enumerate(desks) for i in group}
        for j,i in enumerate(self.finalists):
            k = self.post(prefix+"grill", i, self.chairs[owners[i]],
                          "Question one worker about how an earlier dispute changed the final story, "
                          "repeated before the literal check. In choice put only AUTHOR, CRITIC, DEFENDER, "
                          "MEDIATOR or READER. Challenge a specific compromise across two drafts in reason.",
                          self.history[i], [i], options=board.ROLES, controls=[f"{ballot}-{j}"])
            self.consult(k,i)
            self.history[i].append(k)
        self.send()
        for i in self.finalists:
            role = self.posts[f"{prefix}grill-{i}"].code
            k = self.post(prefix+"justifyhearing", i, self.members[i][board.ROLES.index(role) if role in board.ROLES else 0],
                          "Answer the supervisor's final question by citing competing proposals and tracing "
                          "a gain or loss. Is there still a reason to withhold this story?",
                          self.history[i], [i], controls=[f"{prefix}grill-{i}"])
            self.consult(k,i)
            self.history[i].append(k)
        self.send()
        for i in self.finalists:
            k = self.post(prefix+"ruling", i, self.chairs[owners[i]],
                          "Consider the last reply and the check of the most recent manuscript. Would "
                          "you recommend this version? Put only YES or NO in choice. Name a weakness.",
                          self.history[i], [i], options=YES_NO)
            self.consult(k,i)
        self.send()
        for j,g in enumerate(desks):
            self.post(prefix+"list", j, self.chairs[j],
                      f"First {len(g)} manuscripts, then your judgments in order. " + rooms.PICK,
                      [self.last[i] for i in g]+[f"{prefix}ruling-{i}" for i in g], g,
                      options=map(str,range(1,len(g)+1)))
        self.send()
        slate = [self.pick(f"{prefix}list-{j}",g) for j,g in enumerate(desks)]
        groups = studio.groups(slate,len(self.heads))
        for j,g in enumerate(groups):
            self.ballot(prefix+"appoint", j, self.heads[j], g, [self.last[i] for i in g],
                        [f"{prefix}list-{owners[i]}" for i in g])
        self.send()
        books = [self.pick(f"{prefix}appoint-{j}",g) for j,g in enumerate(groups)]
        for j,i in enumerate(books):
            k = self.post(prefix+"doubt", j, self.heads[j-1],
                          "Challenge this selection on a reader risk. Cite a conflict between the story, "
                          "vote, worker testimony, ruling or literal check. Ask the choosing head a question.",
                          [self.last[i], f"{prefix}appoint-{j}", f"{prefix}justifyhearing-{i}", f"{prefix}ruling-{i}"], [i],
                          controls=[f"{prefix}appoint-{j}"])
            self.consult(k,i)
        self.send()
        for j,i in enumerate(books):
            k = f"{prefix}doubt-{j}"
            a = self.post(prefix+"explain", j, self.heads[j], "Answer the challenge and admit one limitation.",
                          [*self.posts[k].parents,k], [i])
            self.consult(a,i)
        self.send()
        for j,agent in enumerate(self.chiefs):
            self.post(prefix+"recommendhearing", j, agent,
                      f"First {len(books)} books, then each challenge and reply in order. " +
                      rooms.PICK + "This is advice only.",
                      [self.last[i] for i in books]+[f"{s}-{b}" for b in range(len(books)) for s in (prefix+"doubt",prefix+"explain")],
                      books, options=map(str,range(1,len(books)+1)), controls=[f"{prefix}appoint-{b}" for b in range(len(books))])
        self.send()


def run(root, kit, size, seed, workers, credits, deadline, parent, expected, prior, council, original):
    review = board_check.Review(parent, expected, prior, council, original)
    review.check()
    board.dispatch(root, kit, size, seed, workers, credits, deadline, review, expected,
                   Hearing, maximum, "hearing", 9, form, (__file__,board_check.__file__))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "run"])
    for name in ("root", "kit", "parent", "clinic", "council", "original"):
        parser.add_argument("--"+name, type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--workers", type=int, default=288)
    parser.add_argument("--deadline", type=int, default=3600)
    parser.add_argument("--credits", type=int, default=maximum(1000)*11//10)
    args = parser.parse_args()
    agents = studio.roster("mixed","swarm",1000)
    print(encode(dict(maximum_before_retries=maximum(1000), credits=args.credits, seed=args.seed,
                      roster=Counter(a.model for a in agents))).decode(), flush=True)
    if args.action == "run":
        if not all((args.kit,args.root,args.parent,args.pin,args.clinic,args.council,args.original)):
            parser.error("supply --original, --council, --clinic, --parent, --pin, --kit and a new --root")
        run(args.root,args.kit,1000,args.seed,args.workers,args.credits,args.deadline,
            args.parent,args.pin,args.clinic,args.council,args.original)
