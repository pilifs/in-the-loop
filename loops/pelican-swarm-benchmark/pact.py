"""Reopen a whole-book bargain and give the workers authority to release their demands."""
from pathlib import Path

import accord
import board
import board_review
import charter
import inquest
import inquest_review
import quorum
import recount
import rooms
import treaty
from itl_inference import require

SEED = 642381
PARENTS = ("inquest",*inquest.PARENTS)
ARM = "pact"
BALLOT = "pactvote"
ARMS = ("plain","card")
PEERS = inquest.PEERS
OPENING = inquest.OPENING
PLEDGE = ("HOLD","RELEASE")
COUNTER = ("INSIST","YIELD")
GUIDE = ("First the incumbent story, critic's request for change, defender's request for "
         "protection, mediator's terms and proposed rewrite. ")
SHARED = GUIDE+"Then the critic and defender's opening votes and reasons in order. "
key = accord.key


def maximum(size):
    crews = {10:2,1000:100}[size]
    return recount.maximum(size)+crews*(8+len(OPENING)-4-len(recount.OPENING)+2*recount.LIMIT)


def form(turn):
    if turn.stage.startswith("pactaudit"):
        return "note:KEEP,TAKE"
    if turn.stage[:-1]=="apactpledge":
        return "note:HOLD,RELEASE"
    if turn.stage[:-1]=="apactcounter":
        return "note:INSIST,YIELD"
    return accord.form(turn)


def audits(i,arm,peer):
    return [f"pactaudit{arm}{peer}{n}-{i}" for n in (1,2)]


def card(i):
    return f"pactcard-{i}"


def sources(parent,i):
    n = parent.rounds[inquest.ARM,i]
    edit = parent.proposals[inquest.ARM,n,i]
    return [parent.previous[edit],*(key(inquest.ARM,s,n,i) for s in ("ask","defend","terms")),edit]


def report(target,protect,changed):
    return dict(requested_change=target,requested_protection=protect,
                changed_spreads=changed if changed is not None else "unavailable")


def measure(parent,i):
    base,ask,defend,_,edit = sources(parent,i)
    mask = board_review.movement(parent.answers[base].value,parent.answers[edit].value)
    changed = None if mask=="-" else [j for j,v in enumerate(mask,1) if v=="1"]
    return report(parent.posts[ask].code,parent.posts[defend].code,changed)


class Pact(recount.Recount):
    workflow, ballot_stage, displays = ARM,BALLOT,ARMS

    def memo(self,i):
        return sources(self.parent,i)[3]

    def __init__(self,agents,parent,seed,batch):
        super().__init__(agents,parent,seed,batch)
        self.original = {}
        for i in self.active:
            log = self.logs[ARM,i] = sources(parent,i)
            base,edit = self.original[i] = [log[0],log[-1]]
            self.books[ARM,i] = [base]
            self.proposals[ARM,0,i] = edit
            # Last-round selection also depends on any polls that stopped the crew.
            n = parent.rounds[inquest.ARM,i]
            gates = parent.posts[edit].controls.copy()
            if n<recount.LIMIT:
                gates.extend(key(inquest.ARM,s,n,i) for s in PEERS)
            self.gates[ARM,i] = gates
            self.answers[card(i)] = board.studio.Contribution(card(i),self.measure(parent,i),"")

    measure = staticmethod(measure)

    def opening(self):
        for i in self.active:
            for j,peer in enumerate(PEERS,1):
                task = GUIDE+("Where present, changed_spreads compares word sequences by position "
                    "ignoring case and punctuation. It cannot judge meaning. As "+peer+
                    " vote KEEP incumbent or TAKE rewrite. Test the other worker's demand against "
                    "the actual scenes. Challenge a hidden cost and ask them a hard question.")
                for arm in ARMS:
                    for k in audits(i,arm,peer):
                        extra = [card(i)] if arm=="card" else []
                        self.post(k.split("-")[0],i,self.members[i][j],task,
                                  self.logs[ARM,i]+extra,[i],options=accord.VOTES,controls=self.gates[ARM,i])
                        if extra:
                            self.pending[k].parents[-1] = self.answers[card(i)]
        self.send()
        for i in self.active:
            self.logs[ARM,i].extend(audits(i,self.shown[i],s)[0] for s in PEERS)
        for step,task in (
                ("ask","Answer your opponent's question. Show how to rescue a scene they would "
                 "sacrifice, and ask them to give up something else."),
                ("reply","The last two entries are the critic and defender's challenges. "
                 "Answer your opponent. Offer a concession and set a condition for accepting it.")):
            for i in self.active:
                for j,peer in enumerate(PEERS,1):
                    self.say(ARM,i,0,step+peer,j,SHARED+"As "+peer+" "+task)
                self.logs[ARM,i].extend(key(ARM,step+s,0,i) for s in PEERS)
            self.send()
        for i in self.active:
            self.logs[ARM,i].append(self.say(ARM,i,0,"bargain",0,SHARED+"As author weigh both "
                "challenges and replies. Offer a different chain of events that meets one condition. "
                "Challenge each peer to justify a remaining cost."))
        self.send()
        for i in self.active:
            for j,s in enumerate(charter.VOTERS[:2],1):
                self.say(ARM,i,0,s,j,SHARED+"As "+PEERS[j-1]+" answer the author. "
                         "Vote KEEP incumbent or TAKE rewrite to develop. Defend a concession "
                         "or explain why you refused it.",accord.VOTES)
        self.send()
        for i in self.active:
            log = self.logs[ARM,i]
            log.extend(key(ARM,s,0,i) for s in charter.VOTERS[:2])
            log.append(self.say(ARM,i,0,"chair",3,SHARED+"As worker mediator weigh the last two "
                                "votes. Vote KEEP incumbent or TAKE rewrite. Identify a shared blind "
                                "spot and set a test for the next draft.",accord.VOTES))
            self.history[i] = log.copy()
        self.send()
        self.decide([(ARM,i) for i in self.active],0)

    def propose(self,active,n):
        for a,i in active:
            self.logs[a,i].extend([self.objection[i],self.books[a,i][-1]])
        for s,j,task,options in (
            ("ask",1,"As critic challenge the last decision using the manuscript before the check. "
             "Name one spread to change. Ask what sacrifice could earn a different ending.",board.POSITIONS),
            ("defend",2,"As defender answer the critic. Name one spread to protect word for word. "
             "Offer a competing way to earn the ending.",board.POSITIONS),
            ("terms",3,"Mediate the competing demands. Test their compatibility and offer a bargain "
             "across three scenes. Name a cost each side must answer.",()),
            ("pledge",2,"As defender HOLD your protection or RELEASE the author from preserving "
             "those words. Confront the mediator's cost and demand a specific concession.",PLEDGE),
            ("counter",1,"As critic INSIST on changing your chosen spread or YIELD that demand. "
             "Answer the defender's last condition. Set a test for the new ending.",COUNTER)):
            for a,i in active:
                self.logs[a,i].append(self.say(a,i,n,s,j,task,options,check=s=="ask"))
            self.send()
        for a,i in active:
            rules = rooms.FORMAT.format(word=self.word[i]).replace("2-3 words","7-10 words of vivid prose")
            if self.old[i]!=self.word[i]:
                rules += f"Do not use the old word {self.old[i]} anywhere. "
            self.logs[a,i].append(self.books[a,i][-1])
            k = self.say(a,i,n,"edit",0,"Rewrite the entire manuscript immediately before the check. "
                         "Answer the peers' latest commitments. Change three scenes to earn a different "
                         "ending. Defend any broken promise in reason. "+rules,check=True)
            self.previous[k] = self.books[a,i][-1]
            self.proposals[a,n,i] = k
            self.logs[a,i].append(k)
        self.send()


def run(root,kit,size,workers,parent,expected,*earlier):
    require(1<=workers<=108,"choose 1 to 108 concurrent calls")
    review = inquest_review.Review(parent,expected,*earlier)
    review.check()

    class Live(Pact):
        parallel = workers

    study = Path(__file__).with_name("pact-study")
    board.dispatch(root,kit,size,SEED,workers,maximum(size)*11//10,review.contract["deadline"],
                   review,expected,Live,maximum,ARM,13,form,
                   (__file__,inquest.__file__,inquest_review.__file__,board_review.__file__,
                    recount.__file__,quorum.__file__,charter.__file__,accord.__file__,treaty.__file__,
                    study/"plan.md",study/"forecast.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,min(args.workers,108),paths[0],args.pin,*paths[1:])
