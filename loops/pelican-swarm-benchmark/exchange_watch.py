"""Provisional comparisons on completed event lines, including the effect of retries."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import time

import exchange
import press_history
import room_review
from itl_inference import Ledger, decode, encode, require

VOTE = re.compile(r"x(first|repeat|reverse|again)(critic|defender)([1-4])")
GRADE = re.compile(r"xgrade(base|author|rival)([1-4])")


def comparisons(h):
    common = dict(arm="slot",measure="decision")
    return dict(votes=h.watch_patterns(kind="vote",by=["story","round","speaker"],
                                       arms=exchange.VIEWS,**common),
                grades=h.watch_patterns(kind="grade",by=["story","round"],
                                        arms=exchange.VERSIONS,**common))


class Watch:
    """Event order. Only replies that could be forwarded enter the comparisons."""
    def __init__(self,contract):
        require(contract["schema"]=="exchange/v1" and contract["agents"] in (10,1000),"wrong contract")
        self.run,self.size = contract["id"],contract["agents"]
        self.h,self.digest = Ledger(),sha256()
        self.questions = comparisons(self.h)
        self.count,self.failed,self.pending,self.done = 0,Counter(),{},set()

    def accept(self,line):
        event = decode(line)
        require(event["run"]==self.run and event["ok"] is (not event["error"]),"wrong run or status")
        stage,attempt = event["stage"],event["attempt"]
        i = int(event["id"].split("-")[-2])
        key = f"{stage}-{i}"
        require(0<=i<self.size and type(attempt) is int and 1<=attempt<=3 and
                event["id"]==f"{event['agent']}-{key}-{attempt}" and key not in self.done and
                self.pending.get(key,(event["agent"],0))==(event["agent"],attempt-1),"unexpected attempt")
        self.count += 1
        self.digest.update(line)
        if not event["ok"]:
            self.pending[key] = event["agent"],attempt
            error = event["error"]
            self.failed[error if error in ("invalid response","timeout","provider limit") else "other"] += 1
            return
        self.pending.pop(key,None)
        self.done.add(key)
        match = VOTE.fullmatch(stage) or GRADE.fullmatch(stage)
        if not match:
            return
        vote = match.re is VOTE
        facts = dict(story=room_review.story(i),slot=match[1],round=int(match[3 if vote else 2]),
                     prepared=event["input_sha256"],attempts=attempt)
        if vote:
            facts["speaker"] = match[2]
        options = ("MORE","DONE") if vote else ("YES","NO")
        code = event["choice"].strip().upper()
        gaps = {}
        if code in options:
            facts["decision"] = code
        else:
            gaps["decision"] = "unrecognized choice"
        self.h.add(key,"vote" if vote else "grade",f"events.jsonl:{self.count}",facts=facts,gaps=gaps)

    def poll(self,stream):
        while True:
            offset = stream.tell()
            line = stream.readline()
            if not line.endswith(b"\n"):
                stream.seek(offset)
                return
            self.accept(line)

    def report(self):
        return dict(provisional=True,events=self.count,sha256=self.digest.hexdigest(),failed=dict(self.failed),
                    pending_failures=len(self.pending),answered=len(self.done),
                    **{key:w.joint_agreements("prepared") for key,w in self.questions.items()})


def compare(report,h,votes,grades):
    """Reconcile provisional and verified equivalence classes, independent of arrival order."""
    def tally(answer):
        return [(c["pattern"],c["other"],c["cases"]) for c in answer["joint"]]

    for key,q in (("votes",votes),("grades",grades)):
        final = h.watch_patterns(**q).joint_agreements("prepared")
        require(tally(report[key])==tally(final),"final prepared input comparisons differ")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("--pin",required=True,help="contract.json SHA-256")
    parser.add_argument("--follow",action="store_true")
    args = parser.parse_args()
    w = Watch(decode(press_history._checked(args.directory/"contract.json",args.pin)))
    last = -1
    with (args.directory/"events.jsonl").open("rb") as f:
        while True:
            end = (args.directory/"resources.json").exists()
            w.poll(f)
            if w.count!=last:
                print(encode(w.report()).decode(),flush=True)
                last = w.count
            if end or not args.follow:
                break
            time.sleep(3)
