"""Replay a memo with and without six direct reports, then cross-examine the votes."""
from pathlib import Path

import accord
import board
import charter
import charter_review
import hearing
import rooms
import treaty

SEED = 360182
ARMS = ("closed","open")
SLOTS = ("old",*ARMS)
PARENTS = ("charter",*charter.PARENTS)
INITIAL = ("scout","guard","judge")
VOTERS = charter.VOTERS
key = charter.key
LIMIT = charter.LIMIT
BALLOT = "caucusvote"


def maximum(size):
    chiefs,heads,chairs,_ = board.studio.SIZES[size]
    groups = {10:2,1000:100}[size]
    # Eight reconsideration turns, two full rounds including hidden
    # trios and one extra blind trio on each required rewrite.
    return groups*(2*(8+LIMIT*14+3)+4)+chairs+3*(heads//2)+chiefs//2


def form(turn):
    if turn.stage[:-1].endswith(INITIAL):
        return "note:KEEP,TAKE"
    return charter.form(turn)


class Caucus(charter.Charter):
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
        self.base,self.candidate = parent.base,parent.candidate
        self.grades,self.repeat = {},{}
        for i in self.active:
            initial = parent.posts[key("marks","left",0,i)]
            self.history[i] = initial.parents.copy()
            self.controls[i] = initial.controls.copy()
            self.orders[i] = self.rng.sample(SLOTS,3)
            for book in (self.base[i],self.candidate[i]):
                self.grades[book] = parent.grades[book]
                self.repeat[book] = parent.repeat[book]
            for a in ARMS:
                self.logs[a,i] = self.history[i].copy()
                self.gates[a,i] = self.controls[i].copy()
                self.books[a,i] = [self.base[i]]
                self.proposals[a,0,i] = self.candidate[i]

    def grade(self,a,n,i,book,controls):
        task = self.parent.posts[self.repeat[self.base[i]][0]].turn.task
        self.grades[book] = charter.readings(a,n,i)
        self.repeat[book] = charter.readings(a+"again",n,i) if n==1 else []
        for trio in (self.grades[book],self.repeat[book]):
            if trio:
                for name,reader in zip(trio,self.readers[i],strict=True):
                    k = self.post(name.split("-")[0],i,reader,task,[self.objection[i],book],[i],
                                  options=hearing.YES_NO,controls=controls)
                    self.pending[k].parents[-1] = self.answers[book]

    def reopen(self,active):
        for stage,original in zip(INITIAL,VOTERS,strict=True):
            for a,i in active:
                old = self.parent.posts[key("marks",original,0,i)]
                inputs = self.logs[a,i].copy()
                if stage!="judge" and a=="open":
                    inputs[-1:-1] = self.grades[self.base[i]]+self.grades[self.candidate[i]]
                self.post(f"a{a}{stage}0",i,old.turn.agent,old.turn.task,inputs,[i],
                          options=old.options,controls=self.gates[a,i])
            if stage=="scout":
                continue
            self.send()
            for a,i in active:
                self.logs[a,i].extend(key(a,s,0,i) for s in
                                      (INITIAL[:2] if stage=="guard" else INITIAL[2:]))
        for stage,role,task in (
                ("challenge",1,"As critic cross-examine the last three votes. Identify an assumption "
                 "that could overturn the majority. Ask the defender to resolve a concrete conflict "
                 "between scenes. Explain what would make you change your mind."),
                ("answer",2,"As defender answer the critic. Reconstruct the disputed events for a child. "
                 "Concede a weakness of your side and ask which cost the other side would accept.")):
            for a,i in active:
                self.logs[a,i].append(self.say(a,i,0,stage,role,task))
            self.send()
        for a,i in active:
            for s,role,name in (("left",1,"critic"),("right",2,"defender")):
                self.say(a,i,0,s,role,"As "+name+" vote again after cross-examination. Answer the "
                         "hardest objection to your position with a scene. Explain any change of mind. "
                         "KEEP incumbent or TAKE proposal. This vote counts.",accord.VOTES)
        self.send()
        for a,i in active:
            log = self.logs[a,i]
            log.extend(key(a,s,0,i) for s in VOTERS[:2])
            log.append(self.say(a,i,0,"chair",3,"As mediator cast a binding third vote. KEEP incumbent "
                                "or TAKE proposal. Audit the last two arguments against the memo, cite "
                                "a decisive scene and leave one uncertainty explicit.",accord.VOTES))
        self.send()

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
            endpoints = dict(old=self.parent.books["marks",i][1])
            endpoints.update({a:self.books[a,i][-1] for a in ARMS})
            self.ballot(BALLOT,j,self.members[i][4],[i]*3,[endpoints[a] for a in self.orders[i]],
                        list(dict.fromkeys(k for a in ARMS for k in self.gates[a,i])))
        self.send()
        self.finalists = list(self.active)
        for j,i in enumerate(self.active):
            vote = f"{BALLOT}-{j}"
            self.picks[i] = self.pick(vote,self.orders[i])
            self.last[i] = self.pick(vote,self.posts[vote].parents)
            cut = len(self.history[i])
            for a in ARMS:
                self.history[i].extend(self.logs[a,i][cut:])
            self.history[i].extend([*self.posts[vote].parents,vote,self.last[i]])
        self.panel(prefix="caucus",ballot=BALLOT)


def run(root,kit,size,workers,parent,expected,*earlier):
    review = charter_review.Review(parent,expected,*earlier)
    review.check()
    board.dispatch(root,kit,size,SEED,workers,review.contract["credits"],review.contract["deadline"],
                   review,expected,Caucus,maximum,"caucus",13,form,
                   (__file__,charter.__file__,accord.__file__,charter_review.__file__,treaty.__file__,hearing.__file__,
                    Path(__file__).with_name("caucus-study")/"plan.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,args.workers,paths[0],args.pin,*paths[1:])
