"""Share a proposal and debate, then vary whether the crew can reject a rewrite."""
from pathlib import Path

import board
import hearing
import petition
import petition_review
import recall
import rooms
import treaty

SEED = 275106
ARMS = ("adopt","vote")
SLOTS = ("base",*ARMS)
LIMIT = 3
VOTES = ("KEEP","TAKE")
PARENTS = ("petition","treaty")


def maximum(size):
    chiefs,heads,chairs,_ = board.studio.SIZES[size]
    groups = {10:2,1000:100}[size]
    # Six opening grades, five arguments, two polls per arm. Each later
    # round adds four drafting turns, five arguments, two polls and three grades.
    return groups*(6+5+4+2*(LIMIT-1)*14+6+4)+chairs+3*(heads//2)+chiefs//2


def form(turn):
    if turn.stage[:-1].endswith(("left","right","chair")):
        return "note:KEEP,TAKE"
    return petition.form(turn)


def readings(a,n,i):
    return [f"a{a}{s}{n}-{i}" for s in ("one","two","three")]


def key(a,s,n,i):
    return f"a{a}{s}{n}-{i}"


class Accord(hearing.Hearing):
    def __init__(self,agents,parent,seed,batch):
        rooms.Rooms.__init__(self,agents,seed,batch)
        self.parent = parent
        self.answers.update(parent.answers)
        self.active,self.members = parent.active,parent.members
        self.word,self.old = parent.word,parent.old
        self.heads,self.chiefs = parent.heads,parent.chiefs
        self.base,self.objection,self.readers = parent.base,parent.objection,parent.readers
        self.feedback,self.previous,self.last = {},{},{}
        self.logs,self.gates,self.rounds = {},{},{}
        self.books,self.proposals,self.orders,self.picks = {},{},{},{}
        for i in self.active:
            self.orders[i] = self.rng.sample(SLOTS,3)
            edit = f"jchoiceedit1-{i}"
            self.history[i] = [*parent.posts[edit].parents,edit]
            self.controls[i] = parent.posts[edit].controls.copy()
            self.logs["shared",i] = self.history[i]
            self.gates["shared",i] = self.controls[i]
            self.proposals["shared",1,i] = edit
            self.books["shared",i] = [self.base[i]]

    def grade(self,a,n,i,book,controls):
        task = self.parent.posts[petition.readings("base",0,i)[0]].turn.task
        for name,reader in zip(readings(a,n,i),self.readers[i],strict=True):
            k = self.post(name.split("-")[0],i,reader,task,[self.objection[i],book],[i],
                          options=hearing.YES_NO,controls=controls)
            self.pending[k].parents[-1] = self.answers[book]

    def say(self,a,i,n,s,role,task,options=(),*,check=False):
        k = self.post(f"a{a}{s}{n}",i,self.members[i][role],task,self.logs[a,i],[i],
                      options=options,controls=self.gates[a,i])
        if check:
            self.last[i] = self.books[a,i][-1]
            self.consult(k,i)
        return k

    def propose(self,active,n):
        for a,i in active:
            self.logs[a,i].extend([self.objection[i],self.books[a,i][-1]])
        for s,j,task,options in (
            ("ask",1,"As critic reopen the advanced manuscript before the check. Confront the last "
             "vote. Name one spread that most needs a change and ask a question about the ending.",
             board.POSITIONS),
            ("defend",2,"As defender answer that question. Name one spread to protect, identify a "
             "risk in the proposed fix and offer a competing chain of events.",board.POSITIONS),
            ("terms",3,"Mediate. Negotiate a testable bargain across three scenes. Cite a concession "
             "each side owes and leave one precise question open.",())):
            for a,i in active:
                self.logs[a,i].append(self.say(a,i,n,s,j,task,options,check=s=="ask"))
            self.send()
        for a,i in active:
            rules = rooms.FORMAT.format(word=self.word[i]).replace("2-3 words","7-10 words of vivid prose")
            if self.old[i]!=self.word[i]:
                rules += f"Do not use the old word {self.old[i]} anywhere. "
            self.logs[a,i].append(self.books[a,i][-1])
            k = self.say(a,i,n,"edit",0,"Rewrite the entire manuscript immediately before the check. "
                         "Propose a different ending and change three scenes to earn it. Resolve or "
                         "challenge the bargain and explain an objection you rejected. "+rules,check=True)
            self.previous[k] = self.books[a,i][-1]
            self.proposals[a,n,i] = k
            self.logs[a,i].append(k)
        self.send()

    def argue(self,active,n):
        for a,i in active:
            proposal = self.proposals[a,n,i]
            self.grade(a,n,i,proposal,self.gates[a,i])
            for s,j,task in (
                ("casekeep",2,"As defender make the strongest case for keeping the incumbent. "
                 "Trace one loss in the rewrite and demand an answer from the critic."),
                ("casetake",1,"As critic make the strongest case for taking the new proposal. "
                 "Trace a gain and challenge the defender about one cost of doing nothing.")):
                self.say(a,i,n,s,j,"Last two entries are incumbent then proposal. "+task+
                         " Compare exact scenes. Call out an identical draft if so.")
        self.send()
        for a,i in active:
            self.logs[a,i].extend(key(a,s,n,i) for s in ("casekeep","casetake"))
            for s,j,role in (("left",1,"critic"),("right",2,"defender")):
                self.say(a,i,n,s,j,"As "+role+", answer your opponent's challenge. You may switch "
                         "sides. Vote KEEP for incumbent or TAKE for proposal. Test the hardest "
                         "tradeoff with specific words from both.",VOTES)
        self.send()
        for a,i in active:
            self.logs[a,i].extend(key(a,s,n,i) for s in ("left","right"))
            self.logs[a,i].append(self.say(a,i,n,"chair",3,"As worker mediator cast a third vote. "
                "KEEP incumbent or TAKE proposal? Test the last two votes against the negotiated "
                "bargain and explain a reason to dissent.",VOTES))
        self.send()

    def decide(self,active,n):
        for a,i in active:
            if n==1:
                self.logs[a,i] = self.history[i].copy()
                self.gates[a,i] = self.controls[i].copy()
                self.books[a,i] = [self.base[i]]
                self.proposals[a,n,i] = self.proposals["shared",n,i]
            log = self.logs[a,i]
            votes = log[-3:]
            keep = a=="vote" and sum(self.posts[k].code=="KEEP" for k in votes)>=2
            if a=="vote":
                self.gates[a,i].extend(votes)
            book = self.books[a,i][-1] if keep else self.proposals[a,n,i]
            self.books[a,i].append(book)
            log.append(book)
            for role,s in enumerate(recall.SPEAKERS,1):
                self.say(a,i,n,s,role,"As "+s+", the manuscript repeated before the check has "
                         "advanced, even if you disagree. Challenge or defend that result against "
                         "the alternative. Cite decisive evidence. Demand another debate (MORE) or "
                         "let it stand (DONE).",recall.VOTES,check=True)
        self.send()
        more = []
        for a,i in active:
            poll = [key(a,s,n,i) for s in recall.SPEAKERS]
            self.logs[a,i].extend(poll)
            self.rounds[a,i] = n
            if n==2:
                self.gates[a,i].extend(poll)
            if n<2 or n<LIMIT and all(self.posts[k].code=="MORE" for k in poll):
                more.append((a,i))
        return more

    def play(self):
        for i in self.active:
            self.grade("base",0,i,self.base[i],self.controls[i])
        self.argue([("shared",i) for i in self.active],1)
        active = self.decide([(a,i) for i in self.active for a in ARMS],1)
        for n in range(2,LIMIT+1):
            if not active:
                break
            self.propose(active,n)
            self.argue(active,n)
            active = self.decide(active,n)
        for j,i in enumerate(self.active):
            endpoints = dict(base=self.base[i])
            for a in ARMS:
                endpoints[a] = self.books[a,i][-1]
                self.grade(a,0,i,endpoints[a],self.gates[a,i])
            self.ballot("accordvote",j,self.members[i][4],[i]*3,[endpoints[a] for a in self.orders[i]],
                        list(dict.fromkeys(k for a in ARMS for k in self.gates[a,i])))
        self.send()
        self.finalists = list(self.active)
        for j,i in enumerate(self.active):
            vote = f"accordvote-{j}"
            self.picks[i] = self.pick(vote,self.orders[i])
            self.last[i] = self.pick(vote,self.posts[vote].parents)
            cut = len(self.history[i])
            self.history[i].extend([*self.logs["adopt",i][cut:],*self.logs["vote",i][cut:],
                                    *self.posts[vote].parents,vote,self.last[i]])
        self.panel(prefix="accord",ballot="accordvote")


def run(root,kit,size,workers,parent,expected,*earlier):
    review = petition_review.Review(parent,expected,*earlier)
    review.check()
    board.dispatch(root,kit,size,SEED,workers,review.contract["credits"],review.contract["deadline"],
                   review,expected,Accord,maximum,"accord",13,form,
                   (__file__,petition.__file__,petition_review.__file__,treaty.__file__,hearing.__file__,
                    Path(__file__).with_name("accord-study")/"plan.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,args.workers,paths[0],args.pin,*paths[1:])
