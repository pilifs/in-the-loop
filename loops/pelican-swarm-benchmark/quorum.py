"""Compare independent and informed replies, letting each debate proceed at its own pace."""
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from pathlib import Path
from random import Random

import accord
import board
import caucus
import caucus_review
import charter
import hearing
import rooms
import treaty
from itl_inference import require

SEED = 710291
ARMS = ("solo","reply")
SLOTS = ("first",*ARMS)
PARENTS = ("caucus",*caucus.PARENTS)
BALLOT = "quorumvote"
LIMIT = charter.LIMIT
key = accord.key
LEAD = "quorumlead"
ECHO = "quorumecho"
OPENING = ("scout","challenge","answer",*charter.VOTERS)
TASK = ("The first entry is a reader objection. Two dossiers follow, each consisting of "
        "an incumbent, a criticism, a defense, terms and a rewrite. Compare the two rewrites. "
        "KEEP the first or TAKE the second. If identical, weigh the bargains behind them. ")
READ = ("Test this anonymous manuscript against the opening concern. Could a child retell how "
        "the rider's decision earned the ending? YES or NO. Cite a cause and its consequence.")


def maximum(size):
    chiefs,heads,chairs,_ = board.studio.SIZES[size]
    groups = {10:2,1000:100}[size]
    return groups*(4+2*(5+LIMIT*11)+3*(2+2*LIMIT)+4)+chairs+3*(heads//2)+chiefs//2


def form(turn):
    if turn.stage in (LEAD,ECHO) or turn.stage.endswith("scout0"):
        return "note:KEEP,TAKE"
    return accord.form(turn)


class Quorum(charter.Charter):
    parallel = 0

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
        self.base,self.candidate,self.grades = {},{},{}
        for i in self.active:
            self.orders[i] = self.rng.sample(SLOTS,3)
            first,second = self.rng.sample(caucus.ARMS,2)
            self.base[i],self.candidate[i] = (parent.proposals[b,1,i] for b in (first,second))
            self.history[i] = [self.objection[i]]
            for b in (first,second):
                self.history[i].extend([parent.books[b,i][1],*(key(b,s,1,i) for s in ("ask","defend","terms","edit"))])
            for a in ARMS:
                self.gates[a,i] = []
                self.books[a,i] = [self.base[i]]
                self.proposals[a,0,i] = self.candidate[i]

    def opening(self):
        for i in self.active:
            self.post(LEAD,i,self.members[i][1],TASK+"As critic, expose a missing link between "
                      "two scenes and challenge the defender to justify a sacrifice.",
                      self.history[i],[i],options=accord.VOTES)
        self.send()
        for i in self.active:
            for s in ("asoloscout0",ECHO,"areplyscout0"):
                extra = [f"{LEAD}-{i}"] if s=="areplyscout0" else []
                self.post(s,i,self.members[i][2],TASK+"As defender, take a position. Examine any "
                          "appended criticism. Cite the strongest reason to doubt your choice "
                          "and ask the critic a concrete question.",self.history[i]+extra,[i],options=accord.VOTES)
        self.send()

    def grade(self,*args):
        # Accord normally sends grades alongside the two opposing arguments.
        # Here all readings are deferred until every path closes.
        pass

    def debate_path(self,a,i):
        log = self.logs[a,i] = [*self.history[i],f"{LEAD}-{i}",key(a,"scout",0,i)]
        for s,role,task in (
            ("challenge",1,"As critic answer the defender. Trace a risk of their bargain across "
             "three scenes. Ask what evidence could make them change sides."),
            ("answer",2,"As defender answer the critic. Name a cost to a child of each ending, "
             "concede one flaw, then demand a specific remedy.")):
            log.append(self.say(a,i,0,s,role,TASK+task))
            self.send()
        for s,role,name in (("left",1,"critic"),("right",2,"defender")):
            self.say(a,i,0,s,role,TASK+"As "+name+" cast a binding vote after the exchange. "
                     "Explain what changed or held up, citing a scene.",accord.VOTES)
        self.send()
        log.extend(key(a,s,0,i) for s in ("left","right"))
        log.append(self.say(a,i,0,"chair",3,TASK+"As worker mediator cast a binding third vote. "
                            "Challenge a premise in the last two votes and leave one risk open.",accord.VOTES))
        self.send()
        active = [(a,i)]
        self.decide(active,0)
        for n in range(1,LIMIT+1):
            self.propose(active,n)
            self.argue(active,n)
            if not self.decide(active,n):
                break

    def lane(self,path):
        # Shared dictionaries have disjoint path keys. The mutable pending
        # batch, check target and random stream belong to one path alone.
        local = copy(self)
        local.pending,local.last,local.rng = {},{},Random(f"{self.seed}/{path}")
        if self.parallel:
            # At most one in-flight call per path. Both ballot inputs are
            # frozen before either is sent.
            local.batch = lambda turns:{k:self.batch({k:t})[k] for k,t in turns.items()}
        local.debate_path(*path)

    def finish(self):
        for j,i in enumerate(self.active):
            for a,n,book in (("first",0,self.base[i]),("second",0,self.candidate[i]),
                             *((a,n,self.proposals[a,n,i]) for a in ARMS
                               for n in range(1,self.rounds[a,i]+1))):
                self.grades[book] = accord.readings(a,n,i)
                for name,reader in zip(self.grades[book],self.readers[i],strict=True):
                    k = self.post(name.split("-")[0],i,reader,READ,[self.objection[i],book],[i],
                                  options=hearing.YES_NO,controls=self.gates[a,i] if n else ())
                    self.pending[k].parents[-1] = self.answers[book]
            endpoints = dict(first=self.base[i],**{a:self.books[a,i][-1] for a in ARMS})
            self.ballot(BALLOT,j,self.members[i][4],[i]*3,[endpoints[a] for a in self.orders[i]],
                        [k for a in ARMS for k in self.gates[a,i]])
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
        self.panel(prefix="quorum",ballot=BALLOT)

    def play(self):
        self.opening()
        paths = [(a,i) for i in self.active for a in ARMS]
        self.rng.shuffle(paths)
        if self.parallel:
            with ThreadPoolExecutor(max_workers=self.parallel) as pool:
                list(pool.map(self.lane,paths))
        else:
            for path in paths:
                self.lane(path)
        self.finish()


def run(root,kit,size,workers,parent,expected,*earlier):
    require(1<=workers<=144,"choose 1 to 144 concurrent calls")
    review = caucus_review.Review(parent,expected,*earlier)
    review.check()

    class Live(Quorum):
        parallel = workers

    board.dispatch(root,kit,size,SEED,workers,review.contract["credits"],review.contract["deadline"],
                   review,expected,Live,maximum,"quorum",13,form,
                   (__file__,caucus.__file__,caucus_review.__file__,charter.__file__,accord.__file__,
                    treaty.__file__,hearing.__file__,Path(__file__).with_name("quorum-study")/"plan.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,min(args.workers,144),paths[0],args.pin,*paths[1:])
