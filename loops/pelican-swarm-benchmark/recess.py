"""Reopen the first early agreement and separate blind ballots from debate."""
from copy import copy
from pathlib import Path

import accord
import board
import charter
import pact
import quorum
import recount
import reserve
import reserve_review
import rivals
import treaty
from itl_inference import require

SEED = 617523
PARENTS = ("reserve",*reserve.PARENTS)
ARM, BALLOT = "recess","recessvote"
ARMS = ("marks","notes")
TIMES = ("early","late")
PEERS, OPENING = pact.PEERS,pact.OPENING
key = accord.key
GUIDE = ("First the advanced book, then its rejected rival. Next the critic and defender's "
         "fresh votes. KEEP means the advanced book and TAKE means its rival. ")


def maximum(size):
    # Eight advisory votes, eight blind readings and one debate per eligible crew.
    return recount.maximum(size)+{10:2,1000:100}[size]*(16+len(OPENING)-4-len(recount.OPENING)+4*recount.LIMIT)


def form(turn):
    if turn.stage.startswith("recessread"):
        return "note:1,2"
    if turn.stage.startswith("recessaudit"):
        return "note:KEEP,TAKE"
    if turn.stage[:-1]=="arecesspledge":
        return "note:HOLD,RELEASE"
    if turn.stage[:-1]=="arecesscounter":
        return "note:INSIST,YIELD"
    if turn.stage[:-1] in {"arecess"+step for step in OPENING[:4]}:
        return "note"
    return accord.form(turn)


def audits(i,arm,peer):
    return [f"recessaudit{arm}{peer}{n}-{i}" for n in (1,2)]


def reads(i,when):
    return [f"recessread{when}{n}-{i}" for n in range(1,5)]


def polls(i,n):
    return [key(reserve.ARM,s,n,i) for s in PEERS]


def checkpoint(parent,i):
    return next((n for n in range(1,4)
                 if all(parent.posts[k].code=="DONE" for k in polls(i,n))),None)


class Recess(recount.Recount):
    workflow, ballot_stage, displays = ARM,BALLOT,ARMS
    propose, argue = pact.Pact.propose,rivals.Rivals.argue

    def memo(self,i):
        return self.parent.original[i][0]

    def __init__(self,agents,parent,seed,batch):
        selected = copy(parent)
        self.cuts = {i:n for i in parent.active if (n:=checkpoint(parent,i))}
        require(self.cuts,"no joint early stop")
        selected.active = list(self.cuts)
        super().__init__(agents,selected,seed,batch)
        self.parent = parent
        self.chairs = self.chairs[:(len(self.active)+1)//2]
        self.heads = self.heads[:len(self.chairs)]
        self.original,self.records = {},{}
        for i,n in self.cuts.items():
            base = parent.books[reserve.ARM,i][n]
            edit = parent.proposals[reserve.ARM,n,i]
            winner = parent.books[reserve.ARM,i][n+1]
            loser = edit if winner==base else base
            self.original[i] = [winner,loser]
            self.books[ARM,i],self.proposals[ARM,0,i] = [winner],loser
            self.logs[ARM,i] = [winner,loser]
            last = parent.posts[polls(i,n)[0]]
            self.gates[ARM,i] = last.controls+[k for j in range(1,n+1) for k in polls(i,j)]
            self.records[i] = [base,edit,*(key(reserve.ARM,s,n,i) for s in charter.VOTERS),*polls(i,n)]

    def survey(self):
        for i in self.active:
            for a in ARMS:
                for j,peer in enumerate(PEERS,1):
                    task = ("First incumbent and rewrite. Then critic, defender and mediator votes "
                            "(KEEP incumbent or TAKE rewrite), then both peers' stop polls. "
                            "Two KEEP votes advanced the incumbent, otherwise the rewrite advanced. "
                            "As "+peer+" reconsider after the joint stop. Now vote KEEP for the advanced "
                            "book or TAKE to revive the rejected one. Name a loss and ask your opponent "
                            "for evidence from a specific scene that could overturn your vote.")
                    for k in audits(i,a,peer):
                        self.post(k.split("-")[0],i,self.members[i][j],task,self.records[i],[i],
                                  options=accord.VOTES,controls=self.gates[ARM,i])
                        if a=="marks":
                            self.pending[k].parents[2:] = [self.answers[x] for x in self.records[i][2:]]
            books = self.parent.books[reserve.ARM,i]
            for when in TIMES:
                end,gates = ((self.original[i][0],self.gates[ARM,i]) if when=="early" else
                             (books[-1],self.parent.gates[reserve.ARM,i]))
                for j,k in enumerate(reads(i,when)):
                    pair = [books[1],end]
                    self.ballot(k.split("-")[0],i,self.members[i][4],[i,i],pair if j<2 else pair[::-1],gates)
        self.send()

    def opening(self):
        self.survey()
        for i in self.active:
            self.logs[ARM,i].extend(audits(i,self.shown[i],s)[0] for s in PEERS)
        for step,task in (
                ("ask","Challenge your opponent's reason. Give the losing book its strongest case. "
                 "Ask which scene would make the earlier agreement unsafe."),
                ("reply","Answer the other peer's latest challenge. Test their claim against the "
                 "words. Offer one concession and demand a concrete exchange.")):
            for i in self.active:
                for j,peer in enumerate(PEERS,1):
                    self.say(ARM,i,0,step+peer,j,GUIDE+"As "+peer+" "+task)
                self.logs[ARM,i].extend(key(ARM,step+s,0,i) for s in PEERS)
            self.send()
        for i in self.active:
            self.logs[ARM,i].append(self.say(ARM,i,0,"bargain",0,GUIDE+"As author challenge both "
                "concessions. Trace the cost of restoring a lost scene through the ending. "
                "Demand a test from each worker before revising."))
        self.send()
        for i in self.active:
            for j,s in enumerate(charter.VOTERS[:2],1):
                self.say(ARM,i,0,s,j,GUIDE+"As "+PEERS[j-1]+" answer the author. Vote KEEP or TAKE. "
                         "Explain any change of position and defend an unresolved cost.",accord.VOTES)
            self.logs[ARM,i].extend(key(ARM,s,0,i) for s in charter.VOTERS[:2])
        self.send()
        for i in self.active:
            log = self.logs[ARM,i]
            log.append(self.say(ARM,i,0,"chair",3,GUIDE+"As worker mediator question both votes. "
                                "Vote KEEP or TAKE. State a test for the next revision.",accord.VOTES))
            self.history[i] = log.copy()
        self.send()
        self.decide([(ARM,i) for i in self.active],0)


def run(root,kit,size,workers,parent,expected,*earlier):
    require(1<=workers<=108,"choose 1 to 108 concurrent calls")
    review = reserve_review.Review(parent,expected,*earlier)
    review.check()

    class Live(Recess):
        parallel = workers

    study = Path(__file__).with_name("recess-study")
    board.dispatch(root,kit,size,SEED,workers,maximum(size)*11//10,review.contract["deadline"],
                   review,expected,Live,maximum,ARM,13,form,
                   (__file__,reserve.__file__,reserve_review.__file__,rivals.__file__,pact.__file__,
                    recount.__file__,quorum.__file__,charter.__file__,accord.__file__,treaty.__file__,
                    study/"plan.md",study/"forecast.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,min(args.workers,108),paths[0],args.pin,*paths[1:])
