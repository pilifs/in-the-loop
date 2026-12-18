"""Provisional, text-free answers while the studio is still writing. No model access."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
import time

import press_history
import room_review
import rooms
from itl_inference import Ledger, decode, encode, require

STAGES = ("draft","edit1",*rooms.ARMS)


class Watch:
    def __init__(self, contract):
        size = contract["agents"]
        require(contract["schema"]=="rooms/v1" and size in (10,1000), "wrong production")
        agents = rooms.studio.roster("mixed","swarm",size)
        require(contract["roster"]==[vars(a) for a in agents],"wrong roster")
        self.plan = rooms.Rooms(agents, contract["seed"], None)
        self.run = contract["id"]
        self.lines = self.failed = 0
        self.digest = sha256()
        self.h = Ledger()
        self.posts, self.passes = Counter(), Counter()
        self.views = {f"{a}/{b}":self.h.watch_pairs(kind="manuscript",by=["story"],arm="stage",
                      left=a,right=b,measure="passed") for a,b in
                      (("draft","edit1"),("edit1","full"),("full","short"),("full","repeat"))}

    def accept(self, line):
        row = decode(line)
        require(row["run"]==self.run and row["ok"] is (not row["error"]), "wrong run or status")
        self.digest.update(line)
        self.lines += 1
        stage = row["stage"]
        if not row["ok"]:
            self.failed += 1
            return
        self.posts[stage] += 1
        if stage not in STAGES:
            return
        i = int(row["id"].split("-")[-2])
        require(0<=i<len(self.plan.stories),"unknown story")
        key = f"{stage}-{i}"
        author = self.plan.members[i][0]
        require(row["agent"]==author.name and row["model"]==author.model and
                row["id"]==f"{author.name}-{key}-{row['attempt']}","wrong manuscript")
        facts = dict(story=room_review.story(i),stage=stage,model=room_review.MODELS[author.model])
        gaps = dict(request="unverified events log")
        if len(row["choice"])>=800:
            gaps["passed"] = "possible display truncation"
        else:
            n,x,y,z = room_review.check(row["choice"],self.plan.word[i])
            facts["passed"] = n==12 and x>0 and y==0 and z>0
            self.passes[stage] += int(facts["passed"])
        self.h.add(key,"manuscript",f"events.jsonl:{self.lines}",facts=facts,gaps=gaps)

    def report(self):
        size = len(self.plan.stories)
        comparisons = {}
        for name, view in self.views.items():
            result = view.directions()
            result["neither"] = size-sum(result["cases"].values())
            comparisons[name] = result
        return dict(provisional=True,events=self.lines,sha256=self.digest.hexdigest(),failed=self.failed,
                    posts=dict(self.posts),passes=dict(self.passes),comparisons=comparisons)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pin",required=True,help="contract.json SHA-256")
    parser.add_argument("--follow",action="store_true")
    args = parser.parse_args()
    w = Watch(decode(press_history._checked(args.directory/"contract.json",args.pin)))
    last = -1
    with (args.directory/"events.jsonl").open("rb") as f:
        while True:
            done = (args.directory/"resources.json").exists()
            while True:
                offset = f.tell()
                line = f.readline()
                if not line.endswith(b"\n"):
                    f.seek(offset)
                    break
                w.accept(line)
            if w.lines!=last:
                print(encode(w.report()).decode(),flush=True)
                last = w.lines
            if not args.follow or done:
                break
            time.sleep(2)


if __name__=="__main__":
    main()
