"""Test when to disclose a checked total to two workers auditing the same memo."""
from itertools import product
from pathlib import Path

import accord
import board
import charter
import duet
import quorum
import recount
import recount_review
import treaty
from itl_inference import require

SEED = 631975
PARENTS = ("recount",*recount.PARENTS)
ARM = "witness"
BALLOT = "witnessvote"
ARMS = ("early","late")
PEERS = ("critic","defender")
LABELS = tuple(map("".join,product("BF",repeat=8)))
OPENING = ("answer","challenge","respond","check",*charter.VOTERS)
REPORT = ("In choice give exactly eight letters with no spaces. For each ballot in order use "
          "B if the vote picked Brief or F if it picked File. Count even identical writing. ")
GUIDE = ("First Brief and File, the mediator's memo with its claimed number of Brief votes, "
         "the critic and defender's eight picks (B Brief, F File), then a checked Brief total. ")
key = accord.key


def maximum(size):
    crews = {10:2,1000:100}[size]
    return recount.maximum(size)+crews*(8+len(OPENING)-4-len(recount.OPENING))


def form(turn):
    if turn.stage.startswith("witnessaudit") or turn.stage in {
            "awitnesschallenge0","awitnessrespond0","awitnesscheck0"}:
        return "note"
    return accord.form(turn)


def audits(i,arm,role):
    return [f"witnessaudit{arm}{role}{n}-{i}" for n in (1,2)]


def total(card):
    names = card["manuscripts_in_vote_order"]
    return dict(checked_Brief_votes=names.count("Brief") if "unclear" not in names else None)


class Witness(recount.Recount):
    workflow, ballot_stage, displays = ARM,BALLOT,ARMS

    def memo(self,i):
        return recount.audits(i,self.parent.shown[i])[0]

    def post(self,*args,**kwargs):
        k = super().post(*args,**kwargs)
        # Calculations are plain inputs. No invented worker or rationale.
        for j,ref in enumerate(self.posts[k].parents):
            if ref.startswith(("verifiedtotal-","tallycard-")):
                self.pending[k].parents[j] = self.answers[ref]
        return k

    def reports(self):
        for i in self.active:
            names,number = f"tallycard-{i}",f"verifiedtotal-{i}"
            card = recount.card(self.parent.parent,i)
            for ref,value in ((names,card),(number,total(card))):
                self.answers[ref] = board.studio.Contribution(ref,value,"")
            for arm in ARMS:
                for j,peer in enumerate(PEERS,1):
                    for k in audits(i,arm,peer):
                        self.post(k.split("-")[0],i,self.members[i][j],duet.GUIDE+
                                  "After both books comes a mediator memo claiming a Brief total, "
                                  "then the eight votes with reasons, then their manuscript names. "+
                                  REPORT+"As "+peer+" challenge one inference from these votes. "
                                  "Ask your opponent about a specific scene that could change your mind.",
                                  [*self.logs[ARM,i],*duet.reads("before",i),names]+
                                  ([number] if arm=="early" else []),[i],options=LABELS,controls=self.controls[i])
        self.send()

    def opening(self):
        self.reports()
        for i in self.active:
            log = self.logs[ARM,i]
            log.extend(audits(i,self.shown[i],s)[0] for s in PEERS)
            log.append(f"verifiedtotal-{i}")
            log.append(self.say(ARM,i,0,"answer",0,GUIDE+"As author cross-examine both reports. "
                                "Answer both questions, challenge one assumption and demand a test "
                                "of a specific change to the ending."))
        self.send()
        for i in self.active:
            for j,s in enumerate(OPENING[1:3],1):
                self.say(ARM,i,0,s,j,GUIDE+"The author replies last. As "+PEERS[j-1]+
                         " answer the other peer, defend or correct your picks and demand a concession "
                         "using a scene. "+REPORT,LABELS)
        self.send()
        for i in self.active:
            log = self.logs[ARM,i]
            log.extend(key(ARM,s,0,i) for s in OPENING[1:3])
            log.append(self.say(ARM,i,0,"check",3,GUIDE+"Then author and both updated reports. "
                                "As worker mediator reconstruct the votes. "+REPORT+
                                "Admit an uncertainty, challenge your original memo and propose "
                                "a test of a disputed scene.",LABELS))
        self.send()
        for i in self.active:
            for j,s in enumerate(charter.VOTERS[:2],1):
                self.say(ARM,i,0,s,j,GUIDE+"Then author, revised reports and mediation. As "+
                         PEERS[j-1]+" answer your opponent's last challenge. Vote KEEP Brief "
                         "or TAKE File to rewrite. Defend your choice against the strongest objection "
                         "even if the vote count favors you.",accord.VOTES)
        self.send()
        for i in self.active:
            log = self.logs[ARM,i]
            log.extend(key(ARM,s,0,i) for s in charter.VOTERS[:2])
            log.append(self.say(ARM,i,0,"chair",3,GUIDE+"As worker mediator weigh the final two "
                                "votes. KEEP Brief or TAKE File? Explain how much weight to give "
                                "the reader and which argument a rewrite must confront.",accord.VOTES))
            self.history[i] = log.copy()
        self.send()
        self.decide([(ARM,i) for i in self.active],0)


def run(root,kit,size,workers,parent,expected,*earlier):
    require(1<=workers<=108,"choose 1 to 108 concurrent calls")
    review = recount_review.Review(parent,expected,*earlier)
    review.check()

    class Live(Witness):
        parallel = workers

    study = Path(__file__).with_name("witness-study")
    board.dispatch(root,kit,size,SEED,workers,maximum(size)*11//10,review.contract["deadline"],
                   review,expected,Live,maximum,ARM,13,form,
                   (__file__,recount.__file__,recount_review.__file__,duet.__file__,quorum.__file__,
                    charter.__file__,accord.__file__,treaty.__file__,study/"plan.md",study/"forecast.md"))


if __name__=="__main__":
    args,paths = treaty.arguments(PARENTS)
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,min(args.workers,108),paths[0],args.pin,*paths[1:])
