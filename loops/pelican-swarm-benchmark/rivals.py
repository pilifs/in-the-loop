"""Give both peers the pen before a worker jury and a long revision."""
from pathlib import Path

import accord
import board
import charter
import pact
import pact_review
import quorum
import recount
import rooms
import treaty
from itl_inference import require

SEED = 396145
PARENTS = ("pact",*pact.PARENTS)
ARM, BALLOT = "rivals","rivalsvote"
ARMS = ("protect","change")
PEERS, OPENING = pact.PEERS,pact.OPENING
GUIDE = ("First the incumbent, critic's change request, defender's protection request, "
         "mediator's terms, defender's pledge and critic's counter. ")
SHARED = GUIDE+"Then two complete rivals, critic's draft first and defender's second. "
PRIORITY = dict(protect="preserving the defender's numbered spread word for word",
                change="rewriting the words on the critic's numbered spread")
key = accord.key


def maximum(size):
    return pact.maximum(size)+{10:2,1000:100}[size]*2*recount.LIMIT


def form(turn):
    if turn.stage.startswith("rivalsdraft"):
        return "manuscript"
    if turn.stage[:-1]=="arivalspledge":
        return "note:HOLD,RELEASE"
    if turn.stage[:-1]=="arivalscounter":
        return "note:INSIST,YIELD"
    return accord.form(turn)


def audits(i,arm,peer):
    return [f"rivalsdraft{arm}{peer}{copy}0-{i}" for copy in (1,2)]


def sources(parent,i):
    edit = parent.proposals[pact.ARM,4,i]
    return [parent.previous[edit],*(key(pact.ARM,s,4,i) for s in
                                    ("ask","defend","terms","pledge","counter"))]


class Rivals(recount.Recount):
    workflow, ballot_stage, displays = ARM,BALLOT,ARMS

    def memo(self,i):
        return sources(self.parent,i)[-1]

    def __init__(self,agents,parent,seed,batch):
        super().__init__(agents,parent,seed,batch)
        self.original = {}
        for i in self.active:
            self.logs[ARM,i] = sources(parent,i)
            self.gates[ARM,i] = parent.posts[self.memo(i)].controls.copy()
            other = ARMS[1-ARMS.index(self.shown[i])]
            x,y = self.original[i] = [audits(i,self.shown[i],PEERS[0])[0],audits(i,other,PEERS[1])[0]]
            self.books[ARM,i],self.proposals[ARM,0,i] = [x],y

    def opening(self):
        for i in self.active:
            log = self.logs[ARM,i]
            rules = rooms.FORMAT.format(word=self.word[i]).replace("2-3 words","7-10 words of vivid prose")
            if self.old[i]!=self.word[i]:
                rules += f"Do not use the old word {self.old[i]} anywhere. "
            for arm in ARMS:
                for j,peer in enumerate(PEERS,1):
                    task = (GUIDE+"As "+peer+" write a rival book. Give priority to "+PRIORITY[arm]+
                            " even after a concession. Try to meet both requests. You may refuse. "
                            "Earn a new ending through three linked scenes. Explain a tradeoff in reason. "+rules)
                    for k in audits(i,arm,peer):
                        self.post(k.split("-")[0],i,self.members[i][j],task,log,[i],controls=self.gates[ARM,i])
                        self.previous[k] = log[0]
        self.send()
        for i in self.active:
            self.logs[ARM,i].extend(self.original[i])
        for step,task in (
                ("ask","Challenge your opponent's complete draft with a specific read-aloud test. "
                 "Ask them to defend a loss and offer one scene from your book instead."),
                ("reply","Next are the critic and defender's challenges. Answer your opponent's "
                 "test. Admit a weakness in your book and ask for a concession in return.")):
            for i in self.active:
                for j,peer in enumerate(PEERS,1):
                    self.say(ARM,i,0,step+peer,j,SHARED+"As "+peer+" "+task)
                self.logs[ARM,i].extend(key(ARM,step+s,0,i) for s in PEERS)
            self.send()
        for i in self.active:
            self.logs[ARM,i].append(self.say(ARM,i,0,"bargain",0,SHARED+"As author question both "
                "answers. Show how the losing draft could rescue the winner and demand a test "
                "each worker must meet before you revise the whole story."))
        self.send()
        for i in self.active:
            for j,s in enumerate(charter.VOTERS[:2],1):
                self.say(ARM,i,0,s,j,SHARED+"As "+PEERS[j-1]+" answer the author. Vote KEEP "
                         "critic's draft or TAKE defender's draft. You may switch sides. Defend a "
                         "specific compromise across both books.",accord.VOTES)
        self.send()
        for i in self.active:
            log = self.logs[ARM,i]
            log.extend(key(ARM,s,0,i) for s in charter.VOTERS[:2])
            log.append(self.say(ARM,i,0,"chair",3,SHARED+"As worker mediator vote KEEP critic's "
                                "draft or TAKE defender's draft. Challenge the two votes and "
                                "name a risk the next rewrite must resolve.",accord.VOTES))
            self.history[i] = log.copy()
        self.send()
        self.decide([(ARM,i) for i in self.active],0)

    def propose(self,active,n):
        # Run Pact's full bargaining protocol under this workflow.
        pact.Pact.propose(self,active,n)

    def argue(self,active,n):
        for a,i in active:
            for step,j,task in (
                ("casekeep",2,"As defender make the case for keeping the incumbent. "
                 "Name what a child would lose. Demand an answer from the critic."),
                ("casetake",1,"As critic make the case for the rewrite. Trace a gain across "
                 "scenes. Ask the defender to explain a cost of doing nothing.")):
                self.say(a,i,n,step,j,"Last two are incumbent and rewrite. Compare actual words. "
                         "Flag identical drafts. "+task)
        self.send()
        for a,i in active:
            self.logs[a,i].extend(key(a,s,n,i) for s in ("casekeep","casetake"))
        for step,j,task in (
            ("challenge",2,"As defender answer the critic's argument. Name an earlier promise "
             "worth breaking and demand a better way to protect its intent."),
            ("answer",1,"As critic answer the defender's challenge. Offer one concrete compromise. "
             "Use evidence from the opening rivals to expose an unintended consequence.")):
            for a,i in active:
                self.logs[a,i].append(self.say(a,i,n,step,j,task))
            self.send()
        for a,i in active:
            for s,j,peer in (("left",1,"critic"),("right",2,"defender")):
                self.say(a,i,n,s,j,"As "+peer+" vote KEEP incumbent or TAKE rewrite after the "
                         "exchange. You may switch sides. Test the latest compromise against "
                         "the words actually on the page.",accord.VOTES)
        self.send()
        for a,i in active:
            self.logs[a,i].extend(key(a,s,n,i) for s in ("left","right"))
            self.logs[a,i].append(self.say(a,i,n,"chair",3,"As worker mediator vote KEEP incumbent "
                "or TAKE rewrite. Challenge a premise of the last two votes. Trace an unresolved "
                "cost through three scenes.",accord.VOTES))
        self.send()


def run(root,kit,size,workers,parent,expected,*earlier):
    require(1<=workers<=108,"choose 1 to 108 concurrent calls")
    review = pact_review.Review(parent,expected,*earlier)
    review.check()

    class Live(Rivals):
        parallel = workers

    study = Path(__file__).with_name("rivals-study")
    board.dispatch(root,kit,size,SEED,workers,maximum(size)*11//10,review.contract["deadline"],
                   review,expected,Live,maximum,ARM,13,form,
                   (__file__,pact.__file__,pact_review.__file__,recount.__file__,quorum.__file__,
                    charter.__file__,accord.__file__,treaty.__file__,study/"plan.md",study/"forecast.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,min(args.workers,108),paths[0],args.pin,*paths[1:])
