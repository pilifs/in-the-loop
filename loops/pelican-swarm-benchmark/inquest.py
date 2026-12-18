"""Let each peer open one original ballot before arguing about a rewrite."""
from pathlib import Path

import accord
import board
import charter
import duet
import quorum
import recount
import treaty
import witness
import witness_review
from itl_inference import require

SEED = 587403
PARENTS = ("witness",*witness.PARENTS)
ARM = "inquest"
BALLOT = "inquestvote"
ARMS = ("raw","named")
PEERS = witness.PEERS
POSITIONS = tuple(map(str,range(1,9)))
OPTIONS = ("BRIEF","FILE","UNKNOWN")
OPENING = ("askcritic","askdefender","replycritic","replydefender","bargain",*charter.VOTERS)
GUIDE = witness.GUIDE+"Then the author's reply. "
SHARED = GUIDE+("Next are the critic and defender's separate ballot requests, then their answers "
                "in the same order. The source votes themselves are withheld here. ")
key = accord.key


def maximum(size):
    crews = {10:2,1000:100}[size]
    return witness.maximum(size)+crews*(2+len(OPENING)-len(witness.OPENING))


def form(turn):
    if turn.stage.startswith("ainquestseek"):
        return "note:"+",".join(POSITIONS)
    if turn.stage.startswith("inquestaudit"):
        return "note:"+",".join(OPTIONS)
    return accord.form(turn)


def lookup(i,peer):
    return key(ARM,"seek"+peer,0,i)


def audits(i,arm,peer):
    return [f"inquestaudit{arm}{peer}{n}-{i}" for n in (1,2)]


def checked(i,peer):
    return f"checked{peer}-{i}"


def label(card,position):
    return dict(ballot=int(position),checked_pick=card["manuscripts_in_vote_order"][int(position)-1])


class Inquest(recount.Recount):
    workflow, ballot_stage, displays = ARM,BALLOT,ARMS

    def memo(self,i):
        return self.parent.memo(i)

    def prior(self,i):
        author = key(witness.ARM,"answer",0,i)
        return [*self.parent.posts[author].parents,author]

    def post(self,*args,**kwargs):
        k = super().post(*args,**kwargs)
        for j,ref in enumerate(self.posts[k].parents):
            if ref.startswith(("verifiedtotal-","checkedcritic-","checkeddefender-")):
                self.pending[k].parents[j] = self.answers[ref]
        return k

    def open_vote(self,i,j,peer):
        request = lookup(i,peer)
        position = self.posts[request].code
        parents = [*self.logs[ARM,i],request]
        task = GUIDE+"As "+peer+" inspect your lookup request. "
        if position in POSITIONS:
            vote = duet.reads("before",i)[int(position)-1]
            parents.append(vote)
            ref = checked(i,peer)
            card = self.answers[f"tallycard-{i}"].value
            self.answers[ref] = board.studio.Contribution(ref,label(card,position),"")
            task += (f"Next is original ballot {position}. On this ballot 1 means "+
                     ("Brief and 2 means File. " if position in "1256" else "File and 2 means Brief. "))
        else:
            task += "The lookup failed. No original vote supplied. "
        task += ("Which book did that one ballot pick? Answer BRIEF or FILE, UNKNOWN if unavailable. "
                 "In reason challenge one earlier claim using a scene and put a question to your opponent.")
        for arm in ARMS:
            extra = [ref] if position in POSITIONS and arm=="named" else []
            for k in audits(i,arm,peer):
                self.post(k.split("-")[0],i,self.members[i][j],task,parents+extra,[i],
                          options=OPTIONS,controls=[*self.controls[i],request])

    def opening(self):
        for i in self.active:
            self.logs[ARM,i] = self.prior(i)
            for j,peer in enumerate(PEERS,1):
                self.say(ARM,i,0,"seek"+peer,j,GUIDE+duet.GUIDE+"As "+peer+" choose ONE ballot "
                         "to inspect before you argue. In choice give its number from 1 to 8. "
                         "Say what you hope to learn and why it matters for a particular scene.",POSITIONS)
        self.send()
        for i in self.active:
            for j,peer in enumerate(PEERS,1):
                self.open_vote(i,j,peer)
        self.send()
        for i in self.active:
            log = self.logs[ARM,i]
            log.extend(lookup(i,s) for s in PEERS)
            log.extend(audits(i,self.shown[i],s)[0] for s in PEERS)
        for step,task in (
                ("ask","Answer your opponent's question. Challenge their use of the ballot. "
                 "What would you risk changing in the ending? Demand one concession."),
                ("reply","The last two entries are the critic and defender's challenges. "
                 "Answer your opponent. Offer a concession and show how to test it across the book.")):
            for i in self.active:
                for j,peer in enumerate(PEERS,1):
                    self.say(ARM,i,0,step+peer,j,SHARED+"As "+peer+" "+task)
                self.logs[ARM,i].extend(key(ARM,step+s,0,i) for s in PEERS)
            self.send()
        for i in self.active:
            self.logs[ARM,i].append(self.say(ARM,i,0,"bargain",0,SHARED+"As author weigh the two "
                "challenges and replies. Negotiate a compromise between scenes, reject one demand "
                "and ask both peers to defend the cost of their preferred ending."))
        self.send()
        for i in self.active:
            for j,s in enumerate(charter.VOTERS[:2],1):
                self.say(ARM,i,0,s,j,SHARED+"As "+PEERS[j-1]+" answer the author's final proposal. "
                         "Vote KEEP Brief or TAKE File to rewrite. Challenge one cost of your "
                         "opponent's ending. Explain how much the evidence deserves to matter.",accord.VOTES)
        self.send()
        for i in self.active:
            log = self.logs[ARM,i]
            log.extend(key(ARM,s,0,i) for s in charter.VOTERS[:2])
            log.append(self.say(ARM,i,0,"chair",3,SHARED+"As worker mediator weigh the last two votes. "
                                "Vote KEEP Brief or TAKE File. Dispute an assumption both peers may "
                                "share. Set a test for the rewrite.",accord.VOTES))
            self.history[i] = log.copy()
        self.send()
        self.decide([(ARM,i) for i in self.active],0)


def run(root,kit,size,workers,parent,expected,*earlier):
    require(1<=workers<=108,"choose 1 to 108 concurrent calls")
    review = witness_review.Review(parent,expected,*earlier)
    review.check()

    class Live(Inquest):
        parallel = workers

    study = Path(__file__).with_name("inquest-study")
    board.dispatch(root,kit,size,SEED,workers,maximum(size)*11//10,review.contract["deadline"],
                   review,expected,Live,maximum,ARM,13,form,
                   (__file__,witness.__file__,witness_review.__file__,recount.__file__,duet.__file__,
                    quorum.__file__,charter.__file__,accord.__file__,treaty.__file__,
                    study/"plan.md",study/"forecast.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,min(args.workers,108),paths[0],args.pin,*paths[1:])
