"""Replay one real worker decision with a shorter history. Never change the forum."""
import argparse
from pathlib import Path

import appeal_review
import board
import forum
import forum_check
import forum_review
import hearing_check
import rooms
from itl_inference import pin, require

SEED = 928715
VIEWS = ("original","repeat","recent")
SIDES = ("rebut","defend")
HEADER = "id,code,leading,bytes,status,parts,copy"


def maximum(size):
    return {10:2,1000:100}[size] * 2 * 2 * 2


def decisions(active):
    for i in active:
        for arm in forum.ARMS:
            for side in SIDES:
                yield i,arm,side,f"{arm}{side}3-{i}"


def recent(parents,arm,i):
    keys = [f"{arm}draft2-{i}"] + [f"{arm}{s}3-{i}" for s in ("press","resist","cross","settle","draft")]
    require(parents[-6:]==keys and len(parents)>6,"unexpected decision inputs")
    return keys


class Focus(forum.Forum):
    maximum = staticmethod(maximum)

    def __init__(self,agents,parent,seed,batch):
        rooms.Rooms.__init__(self,agents,seed,batch)
        self.parent = parent
        self.answers.update(parent.answers)
        self.word, self.old = parent.word,parent.old
        self.feedback, self.last = {}, {}

    def play(self):
        for i,arm,_,original in decisions(self.parent.active):
            source = self.parent.posts[original]
            self.last[i] = self.parent.feedback[original]
            for view in VIEWS[1:]:
                parents = source.parents if view=="repeat" else recent(source.parents,arm,i)
                k = self.post(view+source.turn.stage,i,source.turn.agent,source.turn.task,
                              parents,[i],options=source.options,controls=source.controls)
                self.consult(k,i)
        self.send()


class Source(forum_check.Review):
    def check(self):
        p = super().check()
        self.table_pin = pin(forum_review.tables(self)[0])
        return p


class Review(hearing_check.Review):
    workflow, start, scheduler, predecessor = "focus", 11, Focus, Source

    def form(self,turn):
        return "note"

    def check(self):
        p = self.plan = Focus(self.agents,self.parent.plan,self.contract["seed"],self.batch)
        p.play()
        require(len(self.events)==len(self.lines),"extra focus attempts")
        for _,_,_,k in decisions(p.parent.active):
            first = p.answers[k].id.rsplit("-",1)[0]+"-1"
            digest = self.h["prompt/"+first]["facts"]["sha256"]
            require(digest==self.initial["repeat"+k]!=self.initial["recent"+k],
                    "repeat did not match the original request")
        return p

    def table(self):
        rows = [f"focus/v1,{self.contract['seed']},{self.parent.table_pin}",HEADER]
        for _,_,_,original in decisions(self.plan.parent.active):
            draft = self.plan.answers[self.plan.parent.feedback[original]].value
            for view in VIEWS:
                k = original if view=="original" else view+original
                if view=="original":
                    fields = [k,"-","-","-","-"]
                else:
                    status,size,leading = appeal_review.attempts(self,k)
                    fields = [k,self.plan.posts[k].code,leading,str(size),"+".join(status)]
                value = self.plan.answers[k].value
                parts = value.split("|")
                n = len(parts) if all(x.strip() for x in parts) else 0
                rows.append(",".join([*fields,str(n),str(int(value==draft))]))
        return ("\n".join(rows)+"\n").encode("ascii")


def run(root,kit,size,workers,parent,expected,*earlier):
    r = forum_check.Review(parent,expected,*earlier)
    r.check()
    board.dispatch(root,kit,size,SEED,workers,r.contract["credits"],r.contract["deadline"],r,expected,
                   Focus,maximum,"focus",r.contract["start"],lambda t:"note",
                   (__file__,forum.__file__,forum_check.__file__,hearing_check.__file__,
                    Path(__file__).with_name("forum-study")/"focus.md"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["run","verify"])
    for name in ("root","forum","appeal","hearing","board","clinic","council","original"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--kit",type=Path)
    parser.add_argument("--workers",type=int,default=160)
    parser.add_argument("--out",type=Path)
    a = parser.parse_args()
    earlier = a.appeal,a.hearing,a.board,a.clinic,a.council,a.original
    if a.action=="run":
        require(a.kit,"supply --kit")
        run(a.root,a.kit,1000,a.workers,a.forum,a.pin,*earlier)
    else:
        require(a.out and not a.out.resolve().is_relative_to(Path(__file__).resolve().parents[2]),
                "supply --out in new private scratch")
        r = Review(a.root/"focus",a.pin,a.forum,*earlier)
        r.check()
        a.out.mkdir(mode=0o700)
        table = r.table()
        (a.out/"focus.csv").write_bytes(table)
        with (a.out/"attempts.jsonl").open("xb") as stream:
            r.h.write(stream)
        print("New calls",len(r.events),"table",pin(table),"observations",len(r.h),"pin",r.h.revision)


if __name__=="__main__":
    main()
