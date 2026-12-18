"""Let writers petition for prior readings before a new round of bargaining."""
from pathlib import Path

import board
import hearing
import recall
import rooms
import treaty
import treaty_review

SEED = 186453
ARMS = ("sealed","choice")
SLOTS = ("base",*ARMS)
ACCESS = ("OPEN","SKIP")
LIMIT = 3


def maximum(size):
    chiefs, heads, chairs, _ = board.studio.SIZES[size]
    groups = {10:2, 1000:100}[size]
    return groups*(3+3+2*10*LIMIT+4)+chairs+3*(heads//2)+chiefs//2


def form(turn):
    if turn.stage in ("petitioncritic","petitiondefender","petitionauthor"):
        return "note:OPEN,SKIP"
    if turn.stage[:-1].endswith(("one","two","three")):
        return "note:YES,NO"
    return treaty.form(turn)


def readings(a,n,i):
    return [f"j{a}{s}{n}-{i}" for s in ("one","two","three")]


class Petition(hearing.Hearing):
    def __init__(self,agents,parent,seed,batch):
        rooms.Rooms.__init__(self,agents,seed,batch)
        self.parent = parent
        self.answers.update(parent.answers)
        self.active,self.members = parent.active,parent.members
        self.word,self.old = parent.word,parent.old
        self.heads,self.chiefs = parent.heads,parent.chiefs
        self.feedback,self.previous,self.last = {},{},{}
        self.logs,self.gates,self.books,self.rounds = {},{},{},{}
        self.base,self.advice,self.objection,self.orders,self.picks = {},{},{},{},{}
        self.petitions,self.opened,self.readers = {},{},{}
        for j,i in enumerate(self.active):
            self.base[i] = parent.books["plain",i][-1]
            self.objection[i] = parent.objection[i]
            self.advice[i] = treaty.readings("plain",parent.rounds["plain",i],i)
            self.orders[i] = self.rng.sample(SLOTS,3)
            self.history[i] = parent.logs["plain",i].copy()
            self.controls[i] = list(dict.fromkeys([*parent.gates["plain",i],*self.history[i][-2:]]))
            self.readers[i] = [self.members[self.active[(j+r)%len(self.active)]][4] for r in (7,17,37)]
            self.petitions[i] = []

    def grade(self,a,n,i):
        task = self.parent.posts[self.advice[i][0]].turn.task
        book = self.base[i] if a=="base" else self.books[a,i][-1]
        for key,reader in zip(readings(a,n,i),self.readers[i],strict=True):
            k = self.post(key.split("-")[0],i,reader,task,[self.objection[i],book],[i],
                          options=hearing.YES_NO,controls=self.controls[i] if a=="base" else self.gates[a,i])
            self.pending[k].parents[-1] = self.answers[book]

    def petition(self):
        for i in self.active:
            self.grade("base",0,i)
            self.history[i].extend([self.objection[i],self.base[i]])
            for role,name in enumerate(("critic","defender"),1):
                self.petitions[i].append(self.post("petition"+name,i,self.members[i][role],
                    "As "+name+", two earlier outside readings of the final manuscript against the "
                    "objection immediately before it are on file. Should the crew request both with reasons "
                    "(OPEN) or negotiate unaided (SKIP)? Identify one unanswered question and the risk of "
                    "taking this advice.",self.history[i],[i],options=ACCESS,controls=self.controls[i]))
        self.send()
        for i in self.active:
            log = self.history[i]
            log.extend(self.petitions[i])
            k = self.post("petitionauthor",i,self.members[i][0],
                "As author settle the last two petitions from critic and defender. Request the two "
                "outside readings on this draft (OPEN) or proceed without them (SKIP). Explain what "
                "would change your mind. Requests may be declined.",log,[i],options=ACCESS,
                controls=self.controls[i])
            self.petitions[i].append(k)
            log.append(k)
        self.send()
        for i in self.active:
            k = self.petitions[i][-1]
            self.opened[i] = self.posts[k].code=="OPEN"
            for a in ARMS:
                self.books[a,i] = [self.base[i]]
                self.gates[a,i] = [*self.controls[i],k]
                self.logs[a,i] = self.history[i].copy()
                if a=="choice" and self.opened[i]:
                    self.logs[a,i].extend(self.advice[i])

    def debate(self,active,n):
        def say(a,i,s,role,task,options=(),*,check=False):
            self.last[i] = self.books[a,i][-1]
            k = self.post("j"+a+s+str(n),i,self.members[i][role],task,self.logs[a,i],[i],
                          options=options,controls=self.gates[a,i])
            if check:
                self.consult(k,i)
            return k

        for a,i in active:
            log = self.logs[a,i]
            log.extend([self.objection[i],self.books[a,i][-1]])
            log.append(say(a,i,"ask",1,
                "As critic challenge the current manuscript just before the literal check. Two YES/NO "
                "readings if present after the OPEN/SKIP petitions concern the draft at petition time. "
                "Test their relevance or argue unaided. Choose one spread, demand a structural change "
                "and ask a question about its cost.",board.POSITIONS,check=True))
        self.send()
        for s,role,task,options in (
            ("defend",2,"As defender choose one spread to protect. Answer the critic, expose one "
             "assumption and propose a competing plot with a different ending. Demand a concession.",
             board.POSITIONS),
            ("reply",1,"As critic stage the two endings side by side. Accept or reject the concession "
             "with a concrete reason. What would let you withdraw?",()),
            ("terms",3,"Mediate the last exchange. Write an actionable bargain for three separate "
             "scenes and a test the author can fail. Leave one disagreement explicit.",())):
            for a,i in active:
                self.logs[a,i].append(say(a,i,s,role,task,options))
            self.send()
        for a,i in active:
            rules = rooms.FORMAT.format(word=self.word[i]).replace("2-3 words","7-10 words of vivid prose")
            if self.old[i]!=self.word[i]:
                rules += f"Do not use the old word {self.old[i]} anywhere. "
            self.logs[a,i].append(self.books[a,i][-1])
            k = say(a,i,"edit",0,"Rewrite the entire manuscript repeated before the check. Turn the "
                    "bargain into a fresh chain of events. Change at least three scenes and defend "
                    "one departure from the bargain in reason. "+rules,check=True)
            self.previous[k] = self.last[i]
            self.books[a,i].append(k)
            self.logs[a,i].append(k)
        self.send()
        pairs = {}
        for a,i in active:
            self.grade(a,n,i)
            pairs[a,i] = [say(a,i,s,j,"As "+s+", apply the negotiated test to the last draft. "
                          "Withdraw (DONE) or insist on another debate (MORE). Quote decisive words. "
                          "Identify what remains at stake.",recall.VOTES,check=True)
                          for j,s in enumerate(recall.SPEAKERS,1)]
        self.send()
        more = []
        for a,i in active:
            pair = pairs[a,i]
            self.logs[a,i].extend(pair)
            self.rounds[a,i] = n
            if n==2:
                self.gates[a,i].extend(pair)
            if n<2 or n<LIMIT and all(self.posts[k].code=="MORE" for k in pair):
                more.append((a,i))
        return more

    def play(self):
        self.petition()
        active = [(a,i) for i in self.active for a in ARMS]
        for n in range(1,LIMIT+1):
            if not active:
                break
            active = self.debate(active,n)
        for j,i in enumerate(self.active):
            endpoints = dict(base=self.base[i],**{a:self.books[a,i][-1] for a in ARMS})
            self.ballot("petitionvote",j,self.members[i][4],[i]*3,[endpoints[a] for a in self.orders[i]],
                        list(dict.fromkeys(k for a in ARMS for k in self.gates[a,i])))
        self.send()
        self.finalists = list(self.active)
        for j,i in enumerate(self.active):
            vote = f"petitionvote-{j}"
            self.picks[i] = self.pick(vote,self.orders[i])
            self.last[i] = self.pick(vote,self.posts[vote].parents)
            cut = len(self.history[i])
            self.history[i].extend([*self.logs["sealed",i][cut:],*self.logs["choice",i][cut:],
                                    *self.posts[vote].parents,vote,self.last[i]])
        self.panel(prefix="petition",ballot="petitionvote")


def run(root,kit,size,workers,parent,expected,*earlier):
    review = treaty_review.Review(parent,expected,*earlier)
    review.check()
    board.dispatch(root,kit,size,SEED,workers,review.contract["credits"],review.contract["deadline"],
                   review,expected,Petition,maximum,"petition",13,form,
                   (__file__,treaty.__file__,treaty_review.__file__,hearing.__file__,
                    Path(__file__).with_name("petition-study")/"plan.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(("treaty",))
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,args.workers,paths[0],args.pin,*paths[1:])
