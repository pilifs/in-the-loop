"""Reopen the same two slots with an optional replacement before the debate."""
from pathlib import Path

import accord
import board
import charter
import hearing
import pact
import quorum
import recount
import rivals
import rivals_review
import treaty
from itl_inference import require

SEED = 418627
PARENTS = ("rivals",*rivals.PARENTS)
ARM, BALLOT = "reserve","reservevote"
ARMS = ("plain","repeat","swap")
PEERS, OPENING = rivals.PEERS,rivals.OPENING
key = accord.key


def maximum(size):
    # Up to eight private turns replace eight drafts. Add two openings and six readings.
    return rivals.maximum(size)+{10:2,1000:100}[size]*(2*len(OPENING)+6)


def form(turn):
    s = turn.stage[:-1]
    if s.endswith(("requestcritic","requestdefender")):
        return "note:OPEN,SKIP"
    if s.endswith(("choosecritic","choosedefender")):
        return "note:KEEP,TAKE"
    if s=="areservepledge":
        return "note:HOLD,RELEASE"
    if s=="areservecounter":
        return "note:INSIST,YIELD"
    return accord.form(turn)


def branch(a,s,i):
    return key(ARM+a,s,0,i)


def offer(parent,i,a,peer):
    first = parent.original[i][PEERS.index(peer)]
    for priority in rivals.ARMS:
        pair = rivals.audits(i,priority,peer)
        if (pair[0]==first)==(a=="repeat"):
            return pair[int(a=="repeat")],priority


class Reserve(recount.Recount):
    workflow, ballot_stage = ARM,BALLOT
    propose, argue = pact.Pact.propose,rivals.Rivals.argue

    def memo(self,i):
        return self.parent.original[i][0]

    def __init__(self,agents,parent,seed,batch):
        super().__init__(agents,parent,seed,batch)
        self.nominations,self.invites = {},{}
        self.paths = [(a,i) for i in self.active for a in ARMS]
        for j,i in enumerate(self.shown):
            self.shown[i] = ARMS[j%len(ARMS)]
        for a,i in self.paths:
            opening = parent.posts[key("rivals",OPENING[0],0,i)]
            self.gates[a,i] = opening.controls.copy()
            self.logs[a,i] = opening.parents.copy()
            self.nominations[a,i] = self.original[i].copy()
            self.invites[a,i] = {}

    def speak(self,a,i,s,agent,task,options=(),extra=(),controls=()):
        return self.post("a"+ARM+a+s+"0",i,agent,task,[*self.logs[a,i],*extra],[i],
                         options=options,controls=[*self.gates[a,i],*controls])

    def invite(self):
        for a,i in self.paths:
            if a=="plain":
                continue
            for j,peer in enumerate(PEERS,1):
                extra,priority = offer(self.parent,i,a,peer)
                kind = "another attempt at the same priority" if a=="repeat" else "the opposite priority"
                k = self.speak(a,i,"request"+peer,self.members[i][j],rivals.SHARED+"As "+peer+
                    " you can inspect one more book of your own before committing your slot. It uses "+
                    kind+", prioritizing "+rivals.PRIORITY[priority]+". OPEN if worth inspecting or "
                    "SKIP to commit your current draft now. Name a test that could overturn your choice.",
                    ("OPEN","SKIP"))
                self.invites[a,i][peer] = dict(offer=extra,request=k,decision=None)
        self.send()
        for a,i in self.paths:
            for j,(peer,invite) in enumerate(self.invites[a,i].items(),1):
                k = invite["request"]
                if self.posts[k].code=="OPEN":
                    invite["decision"] = self.speak(a,i,"choose"+peer,self.members[i][j],
                        rivals.SHARED+"Last are your request and the reserve draft. "
                        "As "+peer+" KEEP your original slot or TAKE the reserve in its place. "
                        "Apply your test. Cite a loss and explain which book earns its ending.",
                        accord.VOTES,[k,invite["offer"]],[k])
        if self.pending:
            self.send()
        for a,i in self.paths:
            for j,invite in enumerate(self.invites[a,i].values()):
                self.gates[a,i].append(invite["request"])
                k = invite["decision"]
                if k:
                    self.gates[a,i].append(k)
                    if self.posts[k].code=="TAKE":
                        self.nominations[a,i][j] = invite["offer"]
            self.logs[a,i][-2:] = self.nominations[a,i]

    def opening(self):
        self.invite()
        # Reuse exact tasks. Simultaneous speakers only receive each
        # other's answers in the next wave.
        for steps in (OPENING[:2],OPENING[2:4],OPENING[4:5],OPENING[5:7],OPENING[7:]):
            for a,i in self.paths:
                for s in steps:
                    old = self.parent.posts[key("rivals",s,0,i)]
                    self.speak(a,i,s,old.turn.agent,old.turn.task,old.options)
                self.logs[a,i].extend(branch(a,s,i) for s in steps)
            self.send()
        for a,i in self.paths:
            x,y = self.nominations[a,i]
            self.books[a,i],self.proposals[a,0,i] = [x],y
        self.decide(self.paths,0)
        for a,i in self.paths:
            winner = self.books[a,i][1]
            for s in ("one","two"):
                k = self.post("a"+ARM+a+s+"0",i,self.members[i][4],quorum.READ,
                              [self.objection[i],winner],[i],options=hearing.YES_NO,controls=self.gates[a,i])
                self.pending[k].parents[-1] = self.answers[winner]
            if a==self.shown[i]:
                self.history[i] = self.logs[a,i].copy()
                self.logs[ARM,i] = self.history[i].copy()
                self.books[ARM,i] = self.books[a,i].copy()
                self.gates[ARM,i] = self.gates[a,i].copy()
        self.send()


def run(root,kit,size,workers,parent,expected,*earlier):
    require(1<=workers<=108,"choose 1 to 108 concurrent calls")
    review = rivals_review.Review(parent,expected,*earlier)
    review.check()

    class Live(Reserve):
        parallel = workers

    study = Path(__file__).with_name("reserve-study")
    board.dispatch(root,kit,size,SEED,workers,maximum(size)*11//10,review.contract["deadline"],
                   review,expected,Live,maximum,ARM,13,form,
                   (__file__,rivals.__file__,rivals_review.__file__,pact.__file__,recount.__file__,
                    quorum.__file__,charter.__file__,accord.__file__,treaty.__file__,
                    study/"plan.md",study/"forecast.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,min(args.workers,108),paths[0],args.pin,*paths[1:])
