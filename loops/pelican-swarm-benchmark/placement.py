"""Repeat an unanswered question with the same reminder before or after the evidence."""
import argparse
from pathlib import Path

import appeal_review
import board
import hearing
import hearing_check
import production
import recall
import recall_review
import rooms
from itl_inference import pin, require

SEED = 794325
VIEWS = ("plain","front","end")
ROLES = ("mediator",*recall.SPEAKERS)
HEADER = "id,code,leading,bytes,status"


def maximum(size):
    return {10:2,1000:100}[size]*2*len(ROLES)*len(VIEWS)


def sources(p):
    for arm,i in p.logs:
        for role in ROLES:
            stage = "lookup" if role=="mediator" else "linked"+role
            yield arm,i,role,f"{arm}{stage}-{i}"


def form(turn):
    if not turn.stage.startswith("end"):
        return "note"
    return "note:READERS,FIRST,PASS" if turn.stage.endswith("lookup") else "note:MORE,DONE"


class Placement(hearing.Hearing):
    maximum = staticmethod(maximum)

    def __init__(self,agents,parent,seed,batch):
        rooms.Rooms.__init__(self,agents,seed,batch)
        self.parent = parent
        self.answers.update(parent.answers)
        self.word,self.old = parent.word,parent.old
        self.feedback,self.last = {},{}

    def play(self):
        for _,i,_,source in sources(self.parent):
            original = self.parent.posts[source]
            instruction = production.reminder(original.options)
            for view in VIEWS:
                task = original.turn.task
                if view=="front":
                    task += "\n"+instruction
                key = self.post(view+original.turn.stage,i,original.turn.agent,task,original.parents,[i],
                                options=original.options,controls=original.controls)
                if source in self.parent.feedback:
                    self.last[i] = self.parent.feedback[source]
                    self.consult(key,i)
                if view=="end":
                    require(production.response_rule(form(self.pending[key]))==production.NOTE+"\n"+instruction,
                            "inconsistent reminder")
        self.send()


class Source(recall_review.Review):
    def check(self):
        p = super().check()
        self.digest = pin(self.table())
        return p


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "placement", 12, Placement, Source
    form = staticmethod(form)

    def check(self):
        require(self.contract["seed"]==SEED,"unexpected placement seed")
        p = self.plan = Placement(self.agents,self.parent.plan,SEED,self.batch)
        p.play()
        require(len(self.lines)==len(self.events),"extra placement attempts")
        for _,_,_,k in sources(p.parent):
            answer = p.answers[k].id.rsplit("-",1)[0]+"-1"
            first = self.h["prompt/"+answer]["facts"]["sha256"]
            plain,front,end = [self.initial[v+k] for v in VIEWS]
            require(plain==first and len({plain,front,end})==3,"placement control differs")
        return p

    def table(self):
        rows = [f"placement/v1,{SEED},{self.parent.digest}",HEADER]
        for k,post in self.plan.posts.items():
            attempts,size,leading = appeal_review.attempts(self,k)
            rows.append(",".join((k,post.code,leading,str(size),"+".join(attempts))))
        return ("\n".join(rows)+"\n").encode("ascii")


def run(root,kit,size,workers,parent,expected,*earlier):
    r = recall_review.Review(parent,expected,*earlier)
    r.check()
    board.dispatch(root,kit,size,SEED,workers,r.contract["credits"],r.contract["deadline"],r,expected,
                   Placement,maximum,"placement",r.contract["start"],form,
                   (__file__,recall.__file__,recall_review.__file__,hearing_check.__file__,
                    hearing.__file__,recall_review.forum_review.__file__,
                    Path(__file__).with_name("recall-study")/"placement.md"))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("run","verify"))
    for name in ("root","recall","focus","forum","appeal","hearing","board","clinic","council","original"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--workers",type=int,default=160)
    parser.add_argument("--kit",type=Path)
    parser.add_argument("--out",type=Path)
    a = parser.parse_args()
    earlier = a.focus,a.forum,a.appeal,a.hearing,a.board,a.clinic,a.council,a.original
    if a.action=="run":
        require(a.kit,"supply --kit")
        run(a.root,a.kit,1000,a.workers,a.recall,a.pin,*earlier)
    else:
        require(a.out and not a.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
                "use private scratch")
        r = Review(a.root/"placement",a.pin,a.recall,*earlier)
        r.check()
        a.out.mkdir(mode=0o700)
        table = r.table()
        (a.out/"placement.csv").write_bytes(table)
        with (a.out/"attempts.jsonl").open("xb") as f:
            r.h.write(f)
        print("New attempts",len(r.events),"table",pin(table),"observations",len(r.h),"revision",r.h.revision)
