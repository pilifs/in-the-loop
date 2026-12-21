"""Give both sides of a continuing worker debate the chance to write the book."""
import argparse
from pathlib import Path

import board
import forum
import hearing
import placement
import recall
import rooms

SEED = 813674
VERSIONS = ("base","author","rival")
TOPICS = ("the moment the rider must decide", "the price paid for the ending",
          "a child asking why the rider bothers", "the strongest unanswered objection")
VIEWS = ("first","repeat","reverse","again")


def maximum(size):
    chiefs,heads,chairs,_ = board.studio.SIZES[size]
    groups = {10:2,1000:100}[size]
    return groups*(19*len(TOPICS)+4)+chairs+3*(heads//2)+chiefs//2


def form(turn):
    stage = turn.stage[:-1]
    if stage in ("xauthor","xrival"):
        return "manuscript"
    if stage in ("xobject","xguard"):
        return "note:"+",".join(board.POSITIONS)
    if stage.startswith("xgrade"):
        return "note:YES,NO"
    for v in VIEWS:
        if stage in ("x"+v+"critic","x"+v+"defender"):
            return "note:MORE,DONE" if v in VIEWS[:2] else "note:DONE,MORE"
    return "note"


class Exchange(hearing.Hearing):
    def __init__(self, agents, parent, seed, batch):
        rooms.Rooms.__init__(self,agents,seed,batch)
        self.parent,prior = parent,parent.parent
        self.answers.update(parent.answers)
        self.active,self.members = prior.active,prior.members
        self.word,self.old = prior.word,prior.old
        self.heads,self.chiefs = prior.heads,prior.chiefs
        self.previous,self.feedback,self.rounds = {},{},{}
        self.lookup,self.opened,self.last,self.testers = {},{},{},{}
        arms = list(forum.ARMS)*(len(self.active)//2)
        self.branch = dict(zip(self.active,self.rng.sample(arms,len(arms)),strict=True))
        self.ballots,self.used,self.winners,self.picks = {},{},{},{}
        for j,i in enumerate(self.active):
            arm = self.branch[i]
            lookup = self.lookup[i] = f"end{arm}lookup-{i}"
            request = parent.posts[lookup]
            packet = self.opened[i] = prior.archive(arm,i,request.code)
            self.history[i] = [*packet,*request.parents,lookup]
            self.controls[i] = [*request.controls,lookup]
            self.last[i] = f"{arm}draft3-{i}"
            self.winners[i] = [self.last[i]]
            self.testers[i] = self.members[self.active[j-1]][4]
            for n in range(1,len(TOPICS)+1):
                self.ballots[n,i] = self.rng.sample(VERSIONS,3)
                self.used[n,i] = dict(zip(recall.SPEAKERS,self.rng.sample(("first","reverse"),2)))

    def versions(self,n,i):
        return dict(base=self.winners[i][n-1],author=f"xauthor{n}-{i}",rival=f"xrival{n}-{i}")

    def debate(self,active,n):
        def key(stage,i):
            return f"x{stage}{n}-{i}"

        def ask(i,stage,role,task,options=(),*,check=False,append=True):
            k = self.post("x"+stage+str(n),i,self.members[i][role],task,self.history[i],[i],
                          options=options,controls=self.controls[i])
            if check:
                self.consult(k,i)
            if append:
                self.history[i].append(k)
            return k

        for i in active:
            self.history[i].append(self.last[i])
            ask(i,"object",1,"Challenge the current manuscript repeated before the check on "+TOPICS[n-1]+
                ". Confront the last compromise or mediator question. Pick one spread (1 to 12) to change. "
                "In reason make a falsifiable objection, ask the defender a question and offer exact words.",
                board.POSITIONS,check=True)
        self.send()
        for stage,role,task,options in (
            ("guard",2,"Answer the critic's question. Pick one spread to protect verbatim (1 to 12). "
             "In reason offer a competing solution with a cost and cross-examine the critic.",board.POSITIONS),
            ("answer",1,"Answer the defense directly. Test its alternative against two moments in the story. "
             "What do you concede and which change do you still demand? Ask one hard question.",()),
            ("counter",2,"Respond to the critic. Show a consequence they missed, and propose a concrete "
             "counteroffer for the whole story. Say what evidence would change your mind.",()),
            ("mediate",3,"Adjudicate the last four exchanges. Specify a test for both new manuscripts. "
             "Name a demand to refuse and an unresolved risk to bring back after reading them.",())):
            for i in active:
                ask(i,stage,role,task,options)
            self.send()

        for i in active:
            rules = rooms.FORMAT.format(word=self.word[i]).replace("2-3 words","7-10 words of vivid prose")
            if self.old[i]!=self.word[i]:
                rules += f"Do not use the old word {self.old[i]} anywhere. "
            self.history[i].append(self.last[i])
            for who,role,brief in (("author",0,"Build the strongest case for the critic's proposal."),
                                   ("rival",2,"As defender, demonstrate your counteroffer.")):
                k = ask(i,who,role,brief+" Rewrite the whole manuscript repeated before the literal check. "
                        "Change the action across several scenes, preserving a coherent arc. Test the result "
                        "against the mediator's condition. In reason explain one concession. "+rules,
                        check=True,append=False)
                self.previous[k] = self.last[i]
        self.send()
        for i in active:
            versions = self.versions(n,i)
            order = self.ballots[n,i]
            self.ballot("xread"+str(n),i,self.members[i][4],[i]*3,[versions[s] for s in order],self.controls[i])
            for s,k in versions.items():
                test = self.post("xgrade"+s+str(n),i,self.testers[i],
                     "Given a critic's objection and one anonymous manuscript, does the text resolve "
                     "the underlying problem? It may solve it a different way. Cite decisive words "
                     "in reason and give YES or NO.",[key("object",i),k],[i],
                     options=hearing.YES_NO,controls=self.controls[i])
                self.pending[test].parents[-1] = self.answers[k]
        self.send()
        for i in active:
            read = key("read",i)
            order = self.ballots[n,i]
            pick = self.picks[n,i] = self.pick(read,order)
            versions = self.versions(n,i)
            self.last[i] = versions[pick]
            self.winners[i].append(self.last[i])
            self.rounds[i] = n
            self.history[i].extend([*(versions[s] for s in order),read,self.last[i]])
            self.controls[i].append(read)
            for role,s in enumerate(recall.SPEAKERS,1):
                for v in VIEWS:
                    ask(i,v+s,role,"As "+s+", assess the last three candidates, reader vote and chosen text "
                        "repeated before the check. Test it against the mediator's demand. Answer the opposing "
                        "case with specific words. Demand another debate (MORE) or advance (DONE).",
                        recall.VOTES,check=True,append=False)
        self.send()
        more = []
        for i in active:
            pair = [key(v+s,i) for s,v in self.used[n,i].items()]
            self.history[i].extend(pair)
            if 2<=n<len(TOPICS):
                self.controls[i].extend(pair)
            if n<2 or n<len(TOPICS) and any(self.posts[k].code=="MORE" for k in pair):
                more.append(i)
        return more

    def play(self):
        active = self.active
        for n in range(1,len(TOPICS)+1):
            if not active:
                break
            active = self.debate(active,n)
        for j,i in enumerate(self.active):
            choices = self.winners[i]
            self.ballot("exchangevote",j,self.members[i][4],[i]*len(choices),
                        self.rng.sample(choices,len(choices)),self.controls[i])
        self.send()
        self.finalists = list(self.active)
        for j,i in enumerate(self.active):
            ballot = f"exchangevote-{j}"
            self.last[i] = self.pick(ballot,self.posts[ballot].parents)
            self.history[i].extend([ballot,self.last[i]])
        self.panel(prefix="exchange",ballot="exchangevote")


def run(root,kit,size,workers,parent,expected,*earlier):
    r = placement.Review(parent,expected,*earlier)
    r.check()
    board.dispatch(root,kit,size,SEED,workers,maximum(size)*11//10,3600,r,expected,Exchange,maximum,
                   "exchange",13,form,(__file__,placement.__file__,recall.__file__,hearing.__file__,
                                       Path(__file__).with_name("exchange-study")/"plan.md"))


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root","placement","recall","focus","forum","appeal","hearing","board","clinic","council","original"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--workers",type=int,default=224)
    parser.add_argument("--kit",type=Path)
    parser.add_argument("--out",type=Path)
    a = parser.parse_args()
    return a,(a.placement,a.recall,a.focus,a.forum,a.appeal,a.hearing,a.board,a.clinic,a.council,a.original)


if __name__=="__main__":
    args,paths = arguments()
    if not args.kit:
        raise SystemExit("supply --kit")
    run(args.root,args.kit,1000,args.workers,paths[0],args.pin,*paths[1:])
