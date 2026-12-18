"""Audit a reader handoff and let workers challenge it before a long revision."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import accord
import board
import charter
import duet
import duet_review
import quorum
import rooms
import treaty
from itl_inference import require

SEED = 879231
PARENTS = ("duet",*duet.PARENTS)
ARM = "recount"
BALLOT = "recountvote"
ARMS = ("raw","named")
LIMIT = 7
DIGITS = tuple(map(str,range(9)))
SEEK = ("OPEN","SKIP")
OPENING = ("seek1","seek2","count1","count2","answer","check",*charter.VOTERS)
POSITIONS = ("Brief","File")
COUNT = ("In choice give the number of votes for Brief as one digit from 0 through 8. "
         "Count all eight even if the stories are identical. ")
key = accord.key


def maximum(size):
    chiefs,heads,chairs,_ = board.studio.SIZES[size]
    crews = {10:2,1000:100}[size]
    return crews*(4+len(OPENING)+11*LIMIT+4)+chairs+3*(heads//2)+chiefs//2


def form(turn):
    stage = turn.stage
    if stage.startswith(("recountaudit","arecountcount","arecountcheck")):
        return "note:"+",".join(DIGITS)
    if stage.startswith("arecountseek"):
        return "note:OPEN,SKIP"
    return accord.form(turn)


def audits(i,arm):
    return [f"recountaudit{arm}{n}-{i}" for n in (1,2)]


def card(parent,i):
    """Identify each vote by the actual order supplied to the reader."""
    names = []
    for key,(_,order,_) in zip(duet.reads("before",i),duet.CELLS,strict=True):
        vote = parent.posts[key]
        step = 1 if order=="direct" else -1
        require(vote.parents==parent.original[i][::step],"reader order differs")
        # The two slots may refer to the very same submission.
        names.append("unclear" if vote.code=="?" else POSITIONS[::step][int(vote.code)-1])
    return dict(manuscripts_in_vote_order=names)


def threshold(n):
    return 0 if n<4 else 1 if n==4 else 2


class Recount(quorum.Quorum):
    workflow, ballot_stage, displays = ARM, BALLOT, ARMS

    def memo(self,i):
        return audits(i,self.shown[i])[0]

    def __init__(self,agents,parent,seed,batch):
        rooms.Rooms.__init__(self,agents,seed,batch)
        self.parent = parent
        self.answers.update(parent.answers)
        self.active,self.members = parent.active,parent.members
        self.word,self.old = parent.word,parent.old
        self.heads,self.chiefs,self.chairs = parent.heads,parent.chiefs,parent.chairs
        self.objection,self.original = parent.objection,parent.original
        self.feedback,self.previous,self.last = {},{},{}
        self.logs,self.gates,self.rounds = {},{},{}
        self.books,self.proposals,self.orders,self.picks = {},{},{},{}
        self.shown = {}
        for j,i in enumerate(self.rng.sample(self.active,len(self.active))):
            self.shown[i] = self.displays[j%2]
            self.orders[i] = self.rng.sample(duet.SLOTS,2)
            self.controls[i] = parent.controls[i].copy()
            self.gates[self.workflow,i] = self.controls[i].copy()
            self.books[self.workflow,i] = [self.original[i][0]]
            self.proposals[self.workflow,0,i] = self.original[i][1]
            self.logs[self.workflow,i] = [*self.original[i],self.memo(i)]

    def reports(self):
        for i in self.active:
            for arm in ARMS:
                for k in audits(i,arm):
                    self.post(k.split("-")[0],i,self.members[i][3],duet.GUIDE+COUNT+
                              "As worker mediator leave a memo for the crew. Challenge an inference "
                              "from the tally and ask what a child might miss in a specific scene.",
                              [*self.original[i],*duet.reads("before",i)],[i],
                              options=DIGITS,controls=self.controls[i])
                    if arm=="named":
                        ref = f"tallycard-{i}"
                        self.posts[k].parents.append(ref)
                        self.pending[k].parents.append(board.studio.Contribution(ref,card(self.parent,i),""))
        self.send()

    def opening(self):
        self.reports()
        for i in self.active:
            for role,name in enumerate(("critic","defender"),1):
                self.say(ARM,i,0,f"seek{role}",role,"First Brief, then File, then a mediator's count "
                         "of votes for Brief out of eight and their memo. As "+name+" decide whether "
                         "to OPEN the eight original votes and reasons or SKIP them. Name one risk "
                         "you want your opponent to answer.",SEEK)
        self.send()
        for i in self.active:
            for role,name in enumerate(("critic","defender"),1):
                seek = key(ARM,f"seek{role}",0,i)
                opened = self.posts[seek].code=="OPEN"
                task = ("First Brief, File, the mediator's count for Brief and your lookup. "+
                        ("The eight original votes follow. "+duet.GUIDE if opened else
                         "The original votes are unavailable. Use your best estimate. ")+
                        COUNT+"As "+name+" challenge the memo. Name a scene that supports starting "
                        "from a draft even if it lost. Ask your opponent a specific question.")
                self.post(f"a{ARM}count{role}0",i,self.members[i][role],task,
                          [*self.logs[ARM,i],seek,*(duet.reads("before",i) if opened else [])],
                          [i],options=DIGITS,controls=[*self.controls[i],seek])
            self.logs[ARM,i].extend(key(ARM,s,0,i) for s in OPENING[:4])
        self.send()
        guide = ("First Brief, File, mediator's count for Brief, two lookup decisions and two "
                 "peer counts with challenges. ")
        for s,j,task,options in (
            ("answer",0,"As author answer both questions. Challenge a reading of the evidence "
             "and defend a different ending. Give each peer a test for their position.",()),
            ("check",3,"As mediator revisit the count after the author's reply. "+COUNT+
             "Resolve a conflict or identify a blind spot. State an objection to your own account.",DIGITS)):
            for i in self.active:
                self.logs[ARM,i].append(self.say(ARM,i,0,s,j,guide+task,options))
            self.send()
        for i in self.active:
            for role,s in enumerate(charter.VOTERS[:2],1):
                self.say(ARM,i,0,s,role,guide+"Next are the author's response and a recount. As "+
                         ("critic" if role==1 else "defender")+" answer the other peer and the "
                         "author's test. Vote KEEP Brief or TAKE File as a starting draft. Explain "
                         "how much weight to give the readings.",accord.VOTES)
        self.send()
        for i in self.active:
            log = self.logs[ARM,i]
            log.extend(key(ARM,s,0,i) for s in charter.VOTERS[:2])
            log.append(self.say(ARM,i,0,"chair",3,guide+"As worker mediator challenge the last two "
                                "votes. Vote KEEP Brief or TAKE File as the basis for a rewrite. "
                                "Leave a concrete unresolved tradeoff for the next debate.",accord.VOTES))
            self.history[i] = log.copy()
        self.send()
        self.decide([(ARM,i) for i in self.active],0)

    def debate_path(self,a,i):
        active = [(a,i)]
        boundary = len(self.history[i])
        log = self.logs[a,i]
        for n in range(1,LIMIT+1):
            log[:] = self.history[i]+log[boundary:]
            boundary = len(log)
            self.propose(active,n)
            self.argue(active,n)
            self.decide(active,n)
            if n==1:  # Charter dispatches on the first poll. Here it is advisory.
                del self.gates[a,i][-2:]
            if threshold(n) and n<LIMIT:
                self.gates[a,i].extend(log[-2:])
                if sum(self.posts[k].code=="MORE" for k in log[-2:])<threshold(n):
                    break

    def play(self):
        self.opening()
        paths = [(self.workflow,i) for i in self.active]
        self.rng.shuffle(paths)
        if self.parallel:
            with ThreadPoolExecutor(max_workers=self.parallel) as pool:
                list(pool.map(self.lane,paths))
        else:
            for path in paths:
                self.lane(path)
        self.finalists = list(self.active)
        for j,i in enumerate(self.active):
            books = self.books[self.workflow,i]
            pair = dict(start=books[1],end=books[-1])
            self.ballot(self.ballot_stage,j,self.members[i][4],[i,i],[pair[s] for s in self.orders[i]],self.gates[self.workflow,i])
        self.send()
        for j,i in enumerate(self.active):
            vote = f"{self.ballot_stage}-{j}"
            self.picks[i] = self.pick(vote,self.orders[i])
            self.last[i] = self.pick(vote,self.posts[vote].parents)
            self.history[i] = [*self.logs[self.workflow,i],*self.posts[vote].parents,vote,self.last[i]]
        self.panel(prefix=self.workflow,ballot=self.ballot_stage)


def run(root,kit,size,workers,parent,expected,*earlier):
    require(1<=workers<=108,"choose 1 to 108 concurrent calls")
    review = duet_review.Review(parent,expected,*earlier)
    review.check()

    class Live(Recount):
        parallel = workers

    board.dispatch(root,kit,size,SEED,workers,maximum(size)*11//10,review.contract["deadline"],
                   review,expected,Live,maximum,ARM,13,form,
                   (__file__,duet.__file__,duet_review.__file__,quorum.__file__,charter.__file__,
                    accord.__file__,treaty.__file__,Path(__file__).with_name("recount-study")/"plan.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,min(args.workers,108),paths[0],args.pin,*paths[1:])
