"""Reopen both sides of a worker dispute, with and without an outside verdict."""
import argparse
from pathlib import Path

import board
import exchange
import exchange_review
import hearing
import recall
import rooms

SEED = 374619
ARMS = ("plain", "shared")
SLOTS = ("base", *ARMS)
LIMIT = 3


def maximum(size):
    chiefs, heads, chairs, _ = board.studio.SIZES[size]
    groups = {10:2, 1000:100}[size]
    return groups*(2+2*9*LIMIT+4)+chairs+3*(heads//2)+chiefs//2


def form(turn):
    stage = turn.stage[:-1]
    if stage.endswith("edit"):
        return "manuscript"
    if stage.endswith(("ask","defend")):
        return "note:"+",".join(board.POSITIONS)
    if stage.endswith(("critic","defender")):
        return "note:MORE,DONE"
    if stage.endswith(("grade","echo")):
        return "note:YES,NO"
    return "note"


def readings(arm,n,i):
    return [f"t{arm}{s}{n}-{i}" for s in ("grade","echo")]


class Treaty(hearing.Hearing):
    def __init__(self, agents, parent, seed, batch):
        rooms.Rooms.__init__(self,agents,seed,batch)
        self.parent = parent
        self.answers.update(parent.answers)
        self.active,self.members = parent.active,parent.members
        self.word,self.old = parent.word,parent.old
        self.heads,self.chiefs = parent.heads,parent.chiefs
        self.feedback,self.previous,self.last = {},{},{}
        self.logs,self.gates,self.books,self.rounds = {},{},{},{}
        self.base,self.advice,self.objection,self.orders,self.picks = {},{},{},{},{}
        for i in self.active:
            n = parent.rounds[i]
            self.base[i] = parent.winners[i][-1]
            self.advice[i] = f"xgrade{parent.picks[n,i]}{n}-{i}"
            self.objection[i] = f"xobject{n}-{i}"
            self.orders[i] = self.rng.sample(SLOTS,3)
            end = f"x{parent.used[n,i]['defender']}defender{n}-{i}"
            history = parent.history[i]
            self.history[i] = history[:history.index(end)+1]
            for arm in ARMS:
                self.books[arm,i] = [self.base[i]]
                self.logs[arm,i] = ([self.advice[i]] if arm=="shared" else [])+self.history[i]
                self.gates[arm,i] = parent.controls[i].copy()

    def grade(self,arm,n,i):
        prior = self.parent.posts[self.advice[i]]
        book = self.base[i] if arm=="base" else self.books[arm,i][-1]
        for key in readings(arm,n,i):
            k = self.post(key.split("-")[0],i,prior.turn.agent,prior.turn.task,
                          [self.objection[i],book],[i],options=hearing.YES_NO,
                          controls=self.parent.controls[i] if arm=="base" else self.gates[arm,i])
            self.pending[k].parents[-1] = self.answers[book]

    def debate(self,active,n):
        def say(arm,i,stage,role,task,options=(),*,check=False):
            self.last[i] = self.books[arm,i][-1]
            k = self.post("t"+arm+stage+str(n),i,self.members[i][role],task,self.logs[arm,i],
                          [i],options=options,controls=self.gates[arm,i])
            if check:
                self.consult(k,i)
            return k

        for a,i in active:
            log = self.logs[a,i]
            log.extend([self.objection[i],self.books[a,i][-1]])
            log.append(say(a,i,"ask",1,
                "As critic return to the fixed objection and current book immediately before the check. "
                "Challenge the last compromise. If input one is a YES or NO outside reading of the opening "
                "version you may dispute it. Pick one spread to change. In reason give exact new words, "
                "a condition for withdrawing the objection and a question for the defender.",
                board.POSITIONS,check=True))
            if n==1 and a=="plain":
                self.grade("base",0,i)
        self.send()
        for stage,role,task,options in (
            ("defend",2,"As defender answer the question and dispute the proposed remedy. Pick a spread "
             "to protect. In reason offer a competing sequence of events, a condition for conceding, "
             "and a question the critic must answer.",board.POSITIONS),
            ("reply",1,"As critic answer that question and test the proposed sequence against the ending. "
             "Revise your demand or explain why it stands. Negotiate a concrete trade.",()),
            ("terms",3,"Mediate these claims. State a testable bargain for the author across the beginning, "
             "turning point and ending. Identify a concession and an unanswered objection.",())):
            for a,i in active:
                self.logs[a,i].append(say(a,i,stage,role,task,options))
            self.send()
        for a,i in active:
            rules = rooms.FORMAT.format(word=self.word[i]).replace("2-3 words","7-10 words of vivid prose")
            if self.old[i]!=self.word[i]:
                rules += f"Do not use the old word {self.old[i]} anywhere. "
            self.logs[a,i].append(self.books[a,i][-1])
            k = say(a,i,"edit",0,"Rewrite the entire manuscript repeated before the check. "
                    "Enact the negotiated bargain across several scenes. Surprise us with a new solution "
                    "to the fixed objection. Defend one refusal in reason. "+rules,check=True)
            self.previous[k] = self.last[i]
            self.books[a,i].append(k)
            self.logs[a,i].append(k)
        self.send()
        pairs = {}
        for a,i in active:
            self.grade(a,n,i)
            pairs[a,i] = [say(a,i,s,j,"As "+s+", test the rewrite immediately before the check "
                          "against both withdrawal conditions. Quote a decisive change or omission. "
                          "Demand more negotiation (MORE) or let the book advance (DONE).",
                          recall.VOTES,check=True) for j,s in enumerate(recall.SPEAKERS,1)]
        self.send()
        more = []
        for a,i in active:
            pair = pairs[a,i]
            self.logs[a,i].extend(pair)
            self.rounds[a,i] = n
            if n==2:
                self.gates[a,i].extend(pair)
            if n<2 or n<LIMIT and any(self.posts[k].code=="MORE" for k in pair):
                more.append((a,i))
        return more

    def play(self):
        active = [(a,i) for i in self.active for a in ARMS]
        for n in range(1,LIMIT+1):
            if not active:
                break
            active = self.debate(active,n)
        for j,i in enumerate(self.active):
            endpoints = dict(base=self.base[i],**{a:self.books[a,i][-1] for a in ARMS})
            self.ballot("treatyvote",j,self.members[i][4],[i]*3,[endpoints[a] for a in self.orders[i]],
                        list(dict.fromkeys(k for a in ARMS for k in self.gates[a,i])))
        self.send()
        self.finalists = list(self.active)
        for j,i in enumerate(self.active):
            vote = f"treatyvote-{j}"
            self.picks[i] = self.pick(vote,self.orders[i])
            self.last[i] = self.pick(vote,self.posts[vote].parents)
            cut = len(self.history[i])
            self.history[i].extend([*self.logs["plain",i][cut:],*self.logs["shared",i][cut+1:],
                                    *self.posts[vote].parents,vote,self.last[i]])
        self.panel(prefix="treaty",ballot="treatyvote")


def run(root,kit,size,workers,parent,expected,*earlier):
    review = exchange_review.Review(parent,expected,*earlier)
    review.check()
    # Retain the exact assignment and start number for historical reader controls.
    board.dispatch(root,kit,size,SEED,workers,review.contract["credits"],review.contract["deadline"],
                   review,expected,Treaty,maximum,"treaty",13,form,
                   (__file__,exchange.__file__,exchange_review.__file__,hearing.__file__,
                    Path(__file__).with_name("treaty-study")/"plan.md"))


def arguments(prefix=()):
    parser = argparse.ArgumentParser(description=__doc__)
    names = (*prefix,"exchange","placement","recall","focus","forum","appeal","hearing","board","clinic","council","original")
    for name in ("root",*names):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--workers",type=int,default=176)
    parser.add_argument("--kit",type=Path)
    parser.add_argument("--out",type=Path)
    a = parser.parse_args()
    return a,tuple(getattr(a,name) for name in names)


if __name__=="__main__":
    args,paths = arguments()
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,args.workers,paths[0],args.pin,*paths[1:])
