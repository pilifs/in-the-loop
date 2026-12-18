"""Ask for an older source and give the worker dispute a new ending."""
import argparse
from pathlib import Path

import board
import focus
import forum
import hearing
import rooms

SEED = 275041
VIEWS = ("short", "echo", "linked")
SPEAKERS = ("critic", "defender")
VOTES = ("MORE", "DONE")
TOPICS = ("a reader's unanswered question", "the cost of the last concession",
          "a moment a child might misunderstand")
SLOTS = ("hold3", "open3", *forum.ARMS)


def maximum(size):
    chiefs, heads, chairs, _ = board.studio.SIZES[size]
    groups = {10:2, 1000:100}[size]
    return groups * (2 * (1 + 6 + len(TOPICS)*7) + 4) + chairs + 3*(heads//2) + chiefs//2


def form(turn):
    return "manuscript" if turn.stage[:-1] in ("holdrewrite","openrewrite") else "note"


class Recall(hearing.Hearing):
    maximum = staticmethod(maximum)

    def __init__(self, agents, parent, seed, batch):
        rooms.Rooms.__init__(self, agents, seed, batch)
        self.parent, prior = parent, parent.parent
        self.answers.update(parent.answers)
        self.word, self.old = prior.word, prior.old
        self.active, self.members = prior.active, prior.members
        self.heads, self.chiefs = prior.heads, prior.chiefs
        self.orders = {i:self.rng.sample(SLOTS,4) for i in self.active}
        self.feedback, self.previous, self.last = {}, {}, {}
        self.logs, self.books, self.gates, self.opened, self.rounds = {}, {}, {}, {}, {}
        for i in self.active:
            for arm in forum.ARMS:
                branch = arm,i
                source = prior.posts[f"{arm}rebut3-{i}"]
                recent = focus.recent(source.parents,arm,i)
                self.books[branch] = recent[-1]
                self.logs[branch] = recent + [f"recent{arm}{side}3-{i}" for side in focus.SIDES]
                self.gates[branch] = list(source.controls)
                self.rounds[branch] = 0

    def archive(self, arm, i, choice):
        prior = self.parent.parent
        if choice == "READERS":
            return [f"issue-{i}",prior.parent.base[i],*(f"{s}0-{i}" for s in prior.parent.order[i])]
        if choice == "FIRST":
            return [prior.base[i],*(f"{arm}{s}1-{i}" for s in ("press","resist","cross","settle","draft"))]
        return []

    def ask(self, branch, stage, role, task, parents, options=(), *, check=False):
        arm,i = branch
        k = self.post(arm+stage,i,self.members[i][role],task,parents,[i],
                      options=options,controls=self.gates[branch])
        if check:
            self.last[i] = self.books[branch]
            self.consult(k,i)
        return k

    def reopen(self):
        for b,log in self.logs.items():
            k = self.ask(b,"lookup",3,
                         "Mediate the critic and defender's last responses to draft three. Ask the archive "
                         "for ONE packet that could settle this dispute. In choice put ONLY READERS for "
                         "the original question, old text and all four reader reviews, FIRST for the "
                         "first round's two texts and arguments, or PASS to proceed without either. "
                         "In reason ask a specific question of both sides.",log,("READERS","FIRST","PASS"))
            log.append(k)
        self.send()
        for (arm,i),log in self.logs.items():
            b = arm,i
            packet = self.opened[b] = self.archive(arm,i,self.posts[log[-1]].code)
            for role,s in enumerate(SPEAKERS,1):
                for view in VIEWS:
                    self.ask(b,view+s,role,
                             "As the "+s+", answer your opponent and the mediator. Last before check "
                             "are draft three, two reactions and the mediator's request. Any archive "
                             "packet precedes draft two and concerns OLDER work. Cite specific evidence "
                             "and a remaining risk in reason. Put ONLY MORE to demand another full rewrite "
                             "or DONE to advance in choice.",packet+log if view=="linked" else log,
                             VOTES,check=True)
        self.send()
        active = []
        for (arm,i),log in self.logs.items():
            log[:0] = self.opened[arm,i]
            if self.continue_debate((arm,i), "linked", ""):
                active.append((arm,i))
        return active

    def continue_debate(self,b,prefix,suffix):
        arm,i = b
        pair = [f"{arm}{prefix}{s}{suffix}-{i}" for s in SPEAKERS]
        self.logs[b].extend(pair)
        if self.rounds[b] == len(TOPICS):
            return False
        self.gates[b].extend(pair)
        return any(self.posts[k].code!="DONE" for k in pair)

    def debate(self,active,n):
        council = self.parent.parent.parent.parent.parent.parent.parent
        for stage,role,task,options in (
            ("object",1,"Reopen the dispute on "+TOPICS[n-1]+". Answer the defender's last objection. "
             "In choice put ONLY one spread number (1 to 12) to change. In reason ask a question "
             "that would make you retract and propose exact new words.",board.POSITIONS),
            ("guard",2,"Respond to the critic's last question. Argue for a competing solution, cite a "
             "cost elsewhere and press for an answer. Put ONLY one spread number to protect (1 to 12) "
             "in choice.",board.POSITIONS),
            ("answer",1,"Answer the defense directly. Concede one point or refute it with evidence from "
             "two versions. Propose a precise change that could satisfy both sides.",()),
            ("mediate",3,"Decide which demand the author should refuse. Test the proposed compromise "
             "against a prior objection. State one condition to check after revision.",()),
            ("rewrite",0,"As author, rewrite the whole manuscript repeated before the check. Resolve "
             "the last four arguments. In reason name one sacrifice and who objected to it. ",())):
            for arm,i in active:
                b = arm,i
                log = self.logs[b]
                current = self.books[b]
                extra = council.rules(i).replace("2-3 words","7-10 words of vivid prose") if stage=="rewrite" else ""
                k = self.ask(b,stage+str(n),role,task+extra,log+[current] if extra else log,
                             options,check=stage in ("object","rewrite"))
                log.append(k)
                if stage=="rewrite":
                    self.previous[k], self.books[b], self.rounds[b] = current,k,n
            self.send()
        for b in active:
            for role,s in enumerate(SPEAKERS,1):
                self.ask(b,s+str(n),role,
                         "As "+s+", test the last rewrite against the mediator's condition. Answer the "
                         "opposing case with a quote from this version. In choice put ONLY MORE to "
                         "keep debating or DONE to advance.",self.logs[b],VOTES,check=True)
        self.send()
        return [b for b in active if self.continue_debate(b,"",str(n))]

    def versions(self,i):
        return {s:f"{s[:-1]}draft3-{i}" if s.endswith("3") else self.books[s,i] for s in SLOTS}

    def play(self):
        active = self.reopen()
        for n in range(1,len(TOPICS)+1):
            if not active:
                break
            active = self.debate(active,n)
        for j,i in enumerate(self.active):
            versions = self.versions(i)
            gates = list(dict.fromkeys(k for a in forum.ARMS for k in self.gates[a,i]))
            self.ballot("recallvote",j,self.members[i][4],[i]*4,
                        [versions[s] for s in self.orders[i]],gates)
        self.send()
        self.finalists = list(self.active)
        for j,i in enumerate(self.active):
            k = f"recallvote-{j}"
            chosen = self.pick(k,self.orders[i])
            self.last[i] = self.versions(i)[chosen]
            log = self.logs[chosen.removesuffix("3"),i]
            if chosen.endswith("3"):
                log = log[:log.index(self.last[i])+1]
            self.history[i] = [*log,k,self.last[i]]
        self.panel(prefix="recall",ballot="recallvote")


def run(root,kit,size,workers,parent,expected,*earlier):
    r = focus.Review(parent,expected,*earlier)
    r.check()
    board.dispatch(root,kit,size,SEED,workers,maximum(size)*11//10,3600,r,expected,
                   Recall,maximum,"recall",12,form,
                   (__file__,focus.__file__,forum.__file__,hearing.__file__,
                    Path(__file__).with_name("recall-study")/"plan.md"))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("kit","root","focus","forum","appeal","hearing","board","clinic","council","original"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--workers",type=int,default=200)
    args = parser.parse_args()
    run(args.root,args.kit,1000,args.workers,args.focus,args.pin,args.forum,args.appeal,args.hearing,
        args.board,args.clinic,args.council,args.original)
