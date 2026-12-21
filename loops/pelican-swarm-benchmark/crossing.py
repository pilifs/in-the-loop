"""Give only the first writer access to the dispute behind a worker handoff."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import accord
import board
import charter
import hearing
import quorum
import quorum_review
import recall
import rooms
import treaty
from itl_inference import require

SEED = 319846
ARMS = ("brief","file")
SLOTS = ("base",*ARMS)
PARENTS = ("quorum",*quorum.PARENTS)
BALLOT = "crossingvote"
LIMIT = 3
key = accord.key
form = accord.form
COMMON = "crossing"
REPEAT = "double"


def maximum(size):
    chiefs,heads,chairs,_ = board.studio.SIZES[size]
    # Four shared turns, an unchanged edit, two debates, three readings
    # per submission and four final turns per eligible crew.
    crews = {10:2,1000:100}[size]
    return crews*(4+1+2*(8+11*(LIMIT-1))+3*(2+2*LIMIT)+4)+chairs+3*(heads//2)+chiefs//2


def polls(parent,i,a):
    return [key(a,s,parent.rounds[a,i],i) for s in recall.SPEAKERS]


def eligible(parent,i):
    return [a for a in quorum.ARMS if parent.rounds[a,i]==quorum.LIMIT
            and all(parent.posts[k].code=="MORE" for k in polls(parent,i,a))]


def proposals(p,i):
    yield "home",0,p.base[i]
    yield REPEAT,1,key(REPEAT,"edit",1,i)
    for a in ARMS:
        for n in range(1,p.rounds[a,i]+1):
            yield a,n,p.proposals[a,n,i]


class Crossing(quorum.Quorum):
    def __init__(self,agents,parent,seed,batch):
        rooms.Rooms.__init__(self,agents,seed,batch)
        self.parent = parent
        self.answers.update(parent.answers)
        self.members,self.word,self.old = parent.members,parent.word,parent.old
        self.objection,self.readers = parent.objection,parent.readers
        self.active,self.paths,self.archive = [],{},{}
        self.feedback,self.previous,self.last = {},{},{}
        self.logs,self.gates,self.rounds = {},{},{}
        self.books,self.proposals,self.orders,self.picks = {},{},{},{}
        self.base,self.rejected,self.grades = {},{},{}
        for i in parent.active:
            choices = eligible(parent,i)
            if not choices:
                continue
            self.active.append(i)
            a = self.paths[i] = self.rng.choice(choices)
            self.controls[i] = list(dict.fromkeys(k for b in quorum.ARMS for k in
                                   [*parent.gates[b,i],*polls(parent,i,b)]))
            base = self.base[i] = parent.books[a,i][-1]
            old,new = parent.books[a,i][-2],parent.proposals[a,quorum.LIMIT,i]
            self.rejected[i] = old if base==new else new
            self.archive[i] = [old,new,*(key(a,s,quorum.LIMIT,i)
                                         for s in ("casekeep","casetake",*charter.VOTERS))]
            self.orders[i] = self.rng.sample(SLOTS,3)
            self.books[COMMON,i] = [base]
            self.logs[COMMON,i] = self.history[i] = [self.objection[i],base]
            self.gates[COMMON,i] = self.controls[i]
        require(self.active,"no joint requests at the cap")
        self.chairs = self.chairs[:len(self.active)]
        self.heads = parent.heads[:len(self.chairs)]
        self.chiefs = parent.chiefs

    def opening(self):
        for i in self.active:
            k = self.post("crossingmemo",i,self.members[i][3],
                          "As worker mediator hand over this unresolved dispute. The last two "
                          "entries demand another round. Recover one powerful detail from the losing "
                          "version, why it lost and a condition under which it would be worth saving. "
                          "Name a risk neither side has settled. Your peers get only your memo, the "
                          "opening objection and the advanced manuscript.",
                          self.parent.logs[self.paths[i],i],[i],controls=self.controls[i])
            self.history[i].append(k)
        self.send()
        for stage,role,task in (
            ("ask",1,"As critic challenge the memo. Which spread most needs changing? Question "
             "one assumption about what a child can infer from the ending."),
            ("defend",2,"As defender answer the critic. Which spread must be protected? Propose "
             "a way to recover what was lost without giving up the child's discovery."),
            ("terms",3,"As worker mediator concede a flaw in the memo and bargain across three "
             "scenes. Give the author a test that could overturn your recommendation.")):
            for i in self.active:
                self.history[i].append(self.say(COMMON,i,1,stage,role,task,
                                                board.POSITIONS if stage!="terms" else ()))
            self.send()
        for i in self.active:
            rules = rooms.FORMAT.format(word=self.word[i]).replace("2-3 words","7-10 words of vivid prose")
            if self.old[i]!=self.word[i]:
                rules += f"Do not use the old word {self.old[i]} anywhere. "
            self.history[i].append(self.base[i])
            for a in (*ARMS,REPEAT):
                self.logs[a,i] = (self.archive[i] if a=="file" else [])+self.history[i]
                self.gates[a,i] = self.controls[i].copy()
                self.books[a,i] = [self.base[i]]
                k = self.say(a,i,1,"edit",0,"Rewrite the entire manuscript immediately before the "
                             "check. The seven entries before that check are objection, current story, "
                             "memo, challenge, defense, bargain and current story again. Any earlier "
                             "entries are an old incumbent, rival, arguments and votes. Restore or "
                             "reject a lost detail. Earn a different ending across at least three "
                             "scenes and explain a concession. "+rules,check=True)
                self.previous[k] = self.base[i]
                self.proposals[a,1,i] = k
                self.logs[a,i] = [*self.history[i],k]
        self.send()

    def debate_path(self,a,i):
        active = [(a,i)]
        for n in range(1,LIMIT+1):
            if n>1:
                self.propose(active,n)
            self.argue(active,n)
            # Charter applies the votes and polls both peers. The first
            # poll here is advisory. Only the second controls admission.
            self.decide(active,n)
            if n==1:
                del self.gates[a,i][-2:]
            if n==2:
                poll = self.logs[a,i][-2:]
                self.gates[a,i].extend(poll)
                if not all(self.posts[k].code=="MORE" for k in poll):
                    break

    def finish(self):
        for j,i in enumerate(self.active):
            for a,n,book in proposals(self,i):
                self.grades[book] = accord.readings(a,n,i)
                for name,reader in zip(self.grades[book],self.readers[i],strict=True):
                    k = self.post(name.split("-")[0],i,reader,quorum.READ,[self.objection[i],book],[i],
                                  options=hearing.YES_NO,controls=self.gates[a,i] if n else self.controls[i])
                    self.pending[k].parents[-1] = self.answers[book]
            endpoints = dict(base=self.base[i],**{a:self.books[a,i][-1] for a in ARMS})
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
        self.panel(prefix="crossing",ballot=BALLOT)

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
    require(1<=workers<=108,"choose 1 to 108 concurrent calls")
    review = quorum_review.Review(parent,expected,*earlier)
    review.check()

    class Live(Crossing):
        parallel = workers

    board.dispatch(root,kit,size,SEED,workers,maximum(size)*11//10,review.contract["deadline"],
                   review,expected,Live,maximum,"crossing",13,form,
                   (__file__,quorum.__file__,quorum_review.__file__,charter.__file__,accord.__file__,
                    treaty.__file__,hearing.__file__,Path(__file__).with_name("crossing-study")/"plan.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,min(args.workers,108),paths[0],args.pin,*paths[1:])
