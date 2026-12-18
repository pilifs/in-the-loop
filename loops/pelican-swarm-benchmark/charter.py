"""Open the same dispute with verdicts or full reviews available to one mediator."""
from pathlib import Path

import accord
import accord_review
import board
import hearing
import recall
import rooms
import treaty

SEED = 820374
ARMS = ("marks","notes")
SLOTS = ("old",*ARMS)
LIMIT = 2
PARENTS = ("accord",*accord.PARENTS)
VOTERS = ("left","right","chair")
key = accord.key
readings = accord.readings


def maximum(size):
    chiefs,heads,chairs,_ = board.studio.SIZES[size]
    groups = {10:2,1000:100}[size]
    # Two old panels, two four-turn reconsiderations, up to four full
    # rounds of 11 turns + 6 grades, preference and senior review.
    return groups*(6+2*(4+LIMIT*17)+4)+chairs+3*(heads//2)+chiefs//2


def form(turn):
    return "note:KEEP,TAKE" if turn.stage[:-1].endswith("memo") else accord.form(turn)


class Charter(accord.Accord):
    def __init__(self,agents,parent,seed,batch):
        rooms.Rooms.__init__(self,agents,seed,batch)
        self.parent = parent
        self.answers.update(parent.answers)
        self.active,self.members = parent.active,parent.members
        self.word,self.old = parent.word,parent.old
        self.heads,self.chiefs = parent.heads,parent.chiefs
        self.objection,self.readers = parent.objection,parent.readers
        self.feedback,self.previous,self.last = {},{},{}
        self.logs,self.gates,self.rounds = {},{},{}
        self.books,self.proposals,self.orders,self.picks = {},{},{},{}
        self.base,self.candidate,self.grades,self.repeat = {},{},{},{}
        for i in self.active:
            self.orders[i] = self.rng.sample(SLOTS,3)
            poll = parent.posts[key("vote","critic",2,i)]
            self.history[i] = poll.parents[:-1]
            self.controls[i] = poll.controls.copy()
            base = self.base[i] = parent.books["vote",i][1]
            edit = self.candidate[i] = parent.proposals["vote",2,i]
            self.grades[base] = readings("base",0,i) if base==parent.base[i] else readings("shared",1,i)
            self.grades[edit] = readings("vote",2,i)
            for a in ARMS:
                self.logs[a,i] = self.history[i].copy()
                self.gates[a,i] = self.controls[i].copy()
                self.books[a,i] = [base]
                self.proposals[a,0,i] = edit

    def grade(self,a,n,i,book,controls):
        task = self.parent.posts[self.grades[self.base[i]][0]].turn.task
        panels = [self.repeat.setdefault(book,readings(a+"again",n,i))]
        if n:
            self.grades[book] = readings(a,n,i)
            panels.insert(0,self.grades[book])
        for group in panels:
            for name,reader in zip(group,self.readers[i],strict=True):
                k = self.post(name.split("-")[0],i,reader,task,[self.objection[i],book],[i],
                              options=hearing.YES_NO,controls=controls)
                self.pending[k].parents[-1] = self.answers[book]

    def reopen(self,active):
        for i in self.active:
            self.grade("start",0,i,self.base[i],self.controls[i])
            self.grade("offer",0,i,self.candidate[i],self.controls[i])
        for a,i in active:
            old,new = self.base[i],self.candidate[i]
            reports = self.grades[old]+self.grades[new]
            k = self.post("a"+a+"memo0",i,self.members[i][3],
                          "As worker mediator reconsider the last three votes. The final nine entries "
                          "are a fixed objection, incumbent, proposal, three verdicts on the incumbent "
                          "and three on the proposal. Test these verdicts against exact words. Write "
                          "a memo for peers who cannot see them. Preserve a caveat and pose a hard "
                          "question. Recommend KEEP incumbent or TAKE proposal.",
                          [*self.history[i],self.objection[i],old,new,*reports],[i],
                          options=accord.VOTES,controls=self.controls[i])
            if a=="marks":
                self.pending[k].parents[-6:] = [self.answers[r] for r in reports]
            self.logs[a,i].append(k)
        self.send()
        for a,i in active:
            for s,role,name,position in (("left",1,"critic","taking the proposal"),
                                         ("right",2,"defender","keeping the incumbent")):
                self.say(a,i,0,s,role,"As "+name+", answer the mediator's final memo and dispute "
                         "one inference. Make the case for "+position+" with a concrete consequence "
                         "for a child. Then cast your actual vote KEEP incumbent or TAKE proposal. "
                         "You may change sides.",accord.VOTES)
        self.send()
        for a,i in active:
            log = self.logs[a,i]
            log.extend(key(a,s,0,i) for s in VOTERS[:2])
            log.append(self.say(a,i,0,"chair",3,"As worker mediator answer both challenges to "
                                "your memo. Admit what the verdicts cannot settle. Cite the decisive "
                                "scene. Vote KEEP incumbent or TAKE proposal.",accord.VOTES))
        self.send()

    def decide(self,active,n):
        for a,i in active:
            log = self.logs[a,i]
            votes = log[-3:]
            keep = sum(self.posts[k].code=="KEEP" for k in votes)>=2
            self.gates[a,i].extend(votes)
            self.books[a,i].append(self.books[a,i][-1] if keep else self.proposals[a,n,i])
            if not n:
                continue
            log.append(self.books[a,i][-1])
            for role,s in enumerate(recall.SPEAKERS,1):
                self.say(a,i,n,s,role,"As "+s+", the manuscript before the check has advanced. "
                         "Where did the bargain help or hurt? Challenge a vote with exact words. "
                         "Demand another debate (MORE) or let it stand (DONE).",recall.VOTES,check=True)
        if not n:
            return
        self.send()
        more = []
        for a,i in active:
            poll = [key(a,s,n,i) for s in recall.SPEAKERS]
            self.logs[a,i].extend(poll)
            self.rounds[a,i] = n
            if n<LIMIT:
                self.gates[a,i].extend(poll)
                if all(self.posts[k].code=="MORE" for k in poll):
                    more.append((a,i))
        return more

    def play(self):
        active = [(a,i) for i in self.active for a in ARMS]
        self.reopen(active)
        self.decide(active,0)
        for n in range(1,LIMIT+1):
            if not active:
                break
            self.propose(active,n)
            self.argue(active,n)
            active = self.decide(active,n)
        for j,i in enumerate(self.active):
            endpoints = dict(old=self.parent.books["vote",i][2])
            endpoints.update({a:self.books[a,i][-1] for a in ARMS})
            self.ballot("chartervote",j,self.members[i][4],[i]*3,[endpoints[a] for a in self.orders[i]],
                        list(dict.fromkeys(k for a in ARMS for k in self.gates[a,i])))
        self.send()
        self.finalists = list(self.active)
        for j,i in enumerate(self.active):
            vote = f"chartervote-{j}"
            self.picks[i] = self.pick(vote,self.orders[i])
            self.last[i] = self.pick(vote,self.posts[vote].parents)
            cut = len(self.history[i])
            for a in ARMS:
                self.history[i].extend(self.logs[a,i][cut:])
            self.history[i].extend([*self.posts[vote].parents,vote,self.last[i]])
        self.panel(prefix="charter",ballot="chartervote")


def run(root,kit,size,workers,parent,expected,*earlier):
    review = accord_review.Review(parent,expected,*earlier)
    review.check()
    board.dispatch(root,kit,size,SEED,workers,review.contract["credits"],review.contract["deadline"],
                   review,expected,Charter,maximum,"charter",13,form,
                   (__file__,accord.__file__,accord_review.__file__,treaty.__file__,hearing.__file__,
                    Path(__file__).with_name("charter-study")/"plan.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,args.workers,paths[0],args.pin,*paths[1:])
