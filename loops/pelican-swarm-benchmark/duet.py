"""Let peers cross-examine repeated readings before choosing what to rewrite."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

import accord
import board
import charter
import crossing
import crossing_review
import quorum
import rooms
import treaty
from itl_inference import require

SEED = 462893
PARENTS = ("crossing",*crossing.PARENTS)
LIMIT = 4
BALLOT = "duetvote"
ARM = "duet"
SLOTS = ("start","end")
key = accord.key
FACTORS = dict(question=["retell","reread"],order=["direct","reverse"],repeat=["first","second"])
CELLS = tuple(product(*FACTORS.values()))
QUESTIONS = dict(retell="a child could more easily retell, from the rider's decision to the payoff",
                 reread="a family would more eagerly read again, from the rider's decision to the payoff")
GUIDE = ("The two original stories are Brief and File, in order. The same reader cast eight "
         "anonymous votes. First four ask which is easier for a child to retell, last four which "
         "a family would rather reread. Within EACH four, 1 means Brief and 2 File for votes one "
         "and two. For votes three and four, 1 means File and 2 Brief. ")
OPENING = ("probe","answer","rebut",*charter.VOTERS)


def maximum(size):
    chiefs,heads,chairs,_ = board.studio.SIZES[size]
    crews = {10:2,1000:100}[size]
    return crews*(2*len(CELLS)+len(OPENING)+LIMIT*12+4)+chairs+3*(heads//2)+chiefs//2


def form(turn):
    if turn.stage.startswith(("duetbefore","duetafter")):
        return "note:1,2"
    if turn.stage.startswith("aduetlookup"):
        return "note:OPEN,SKIP"
    return accord.form(turn)


def reads(when,i):
    return [f"duet{when}{j}-{i}" for j in range(1,len(CELLS)+1)]


class Duet(quorum.Quorum):
    def __init__(self,agents,parent,seed,batch):
        rooms.Rooms.__init__(self,agents,seed,batch)
        self.parent = parent
        self.answers.update(parent.answers)
        self.active,self.members = parent.active,parent.members
        self.word,self.old = parent.word,parent.old
        self.heads,self.chiefs,self.chairs = parent.heads,parent.chiefs,parent.chairs
        self.objection,self.readers = parent.objection,parent.readers
        self.feedback,self.previous,self.last = {},{},{}
        self.logs,self.gates,self.rounds = {},{},{}
        self.books,self.proposals,self.orders,self.picks = {},{},{},{}
        self.original = {}
        for i in self.active:
            self.orders[i] = self.rng.sample(SLOTS,2)
            self.original[i] = [parent.books[a,i][-1] for a in crossing.ARMS]
            self.controls[i] = list(dict.fromkeys(k for a in crossing.ARMS for k in parent.gates[a,i]))
            self.gates[ARM,i] = self.controls[i].copy()
            self.books[ARM,i] = [self.original[i][0]]
            self.proposals[ARM,0,i] = self.original[i][1]

    def pair(self,when,i):
        if when=="before":
            return self.original[i]
        books = self.books[ARM,i]
        return [books[1],books[-1]]

    def panel_reads(self,when):
        for i in self.active:
            pair = self.pair(when,i)
            for k,(q,order,_) in zip(reads(when,i),CELLS,strict=True):
                self.ballot(k.split("-")[0],i,self.readers[i][0],[i,i],
                            pair if order=="direct" else pair[::-1],self.gates[ARM,i],
                            "Choose the story "+QUESTIONS[q]+". Vote 1 or 2. Compare exact scenes "
                            "and give the strongest objection to your choice. If identical say so.")
        self.send()

    def opening(self):
        self.panel_reads("before")
        for i in self.active:
            self.logs[ARM,i] = [*self.original[i],*reads("before",i)]
        for s,role,task in (
            ("probe",1,"As critic audit the votes. Test whether order or a repeat undermines a "
             "conclusion. Challenge the defender about one scene."),
            ("answer",2,"As defender answer the critic. Check their count and offer another account "
             "of what the reader wants. Ask the author to defend a risky choice."),
            ("rebut",0,"As author answer both challenges. Dispute a premise in the questions. "
             "Name a detail worth saving from each story and a way to test the ending.")):
            for i in self.active:
                self.logs[ARM,i].append(self.say(ARM,i,0,s,role,GUIDE+task))
            self.send()
        for i in self.active:
            for s,role,name in (("left",1,"critic"),("right",2,"defender")):
                self.say(ARM,i,0,s,role,GUIDE+"As "+name+" answer the author's objection. Vote "
                         "KEEP Brief or TAKE File as the basis for revision. Concede one cost.",accord.VOTES)
        self.send()
        active = [(ARM,i) for i in self.active]
        for i in self.active:
            log = self.logs[ARM,i]
            log.extend(key(ARM,s,0,i) for s in charter.VOTERS[:2])
            log.append(self.say(ARM,i,0,"chair",3,GUIDE+"As worker mediator vote KEEP Brief or TAKE "
                                "File. Write a handoff memo for peers who will lose the direct votes "
                                "from the anonymous reader. Preserve the strongest contrary example, "
                                "any instability and an open question about the ending.",accord.VOTES))
        self.send()
        self.decide(active,0)
        for i in self.active:
            self.history[i] = [*self.original[i],*self.logs[ARM,i][-len(OPENING):]]
            self.logs[ARM,i] = self.history[i].copy()

    def debate_path(self,a,i):
        active = [(a,i)]
        boundary = len(self.history[i])
        for n in range(1,LIMIT+1):
            log = self.logs[a,i]
            # Revisit the opening clash plus just the most recent debate.
            log[:] = self.history[i]+log[boundary:]
            boundary = len(log)
            k = self.say(a,i,n,"lookup",0,"The first two entries are Brief then File. Entries "
                         "three to eight record our exchange ending with the mediator's memo. "
                         "Later entries show the previous debate if any. Before drafting, do you "
                         "need the eight original reader votes and reasons? OPEN them for your next "
                         "rewrite or SKIP them. Identify a question that matters to your edit.",
                         ("OPEN","SKIP"))
            self.send()
            log.append(k)
            self.propose(active,n)
            self.argue(active,n)
            self.decide(active,n)
            if n==1:
                del self.gates[a,i][-2:]
            if n==LIMIT-1:
                poll = log[-2:]
                self.gates[a,i].extend(poll)
                if not any(self.posts[k].code=="MORE" for k in poll):
                    break

    def say(self,a,i,n,s,role,task,options=(),*,check=False):
        if s!="edit":
            return super().say(a,i,n,s,role,task,options,check=check)
        lookup = key(a,"lookup",n,i)
        opened = self.posts[lookup].code=="OPEN"
        extra = reads("before",i) if opened else []
        prompt = (("The eight anonymous votes precede the two originals. " if opened else
                   "Only the handoff is available. The originals come first. ")+GUIDE+
                  "Test a claim about retelling against the cost of losing a reason to reread. "+task)
        k = self.post(f"a{a}edit{n}",i,self.members[i][role],prompt,extra+self.logs[a,i],[i],
                      controls=[*self.gates[a,i],lookup])
        self.last[i] = self.books[a,i][-1]
        self.consult(k,i)
        return k

    def finish(self):
        self.panel_reads("after")
        for j,i in enumerate(self.active):
            pair = dict(zip(SLOTS,self.pair("after",i),strict=True))
            self.ballot(BALLOT,j,self.members[i][4],[i,i],[pair[s] for s in self.orders[i]],self.gates[ARM,i])
        self.send()
        self.finalists = list(self.active)
        for j,i in enumerate(self.active):
            vote = f"{BALLOT}-{j}"
            self.picks[i] = self.pick(vote,self.orders[i])
            self.last[i] = self.pick(vote,self.posts[vote].parents)
            self.history[i] = [*self.logs[ARM,i],*self.posts[vote].parents,vote,self.last[i]]
        self.panel(prefix="duet",ballot=BALLOT)

    def play(self):
        self.opening()
        paths = [(ARM,i) for i in self.active]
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
    review = crossing_review.Review(parent,expected,*earlier)
    review.check()

    class Live(Duet):
        parallel = workers

    board.dispatch(root,kit,size,SEED,workers,maximum(size)*11//10,review.contract["deadline"],
                   review,expected,Live,maximum,"duet",13,form,
                   (__file__,crossing.__file__,crossing_review.__file__,quorum.__file__,charter.__file__,
                    accord.__file__,treaty.__file__,Path(__file__).with_name("duet-study")/"plan.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,min(args.workers,108),paths[0],args.pin,*paths[1:])
