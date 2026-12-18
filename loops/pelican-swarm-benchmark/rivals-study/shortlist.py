"""Ask which of the eight drafts were worth another look. Uses the small pinned excerpt."""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

if not Path(__file__).with_name("itl_inference.py").exists():
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"engine/python"))
from itl_inference import Ledger, encode, require

PIN = "3989d12266ec7117321b1257c8a946d182b1f2629a90ad004b166f3e7c03f537"
PRIORITIES = ("protect","change")
SLOTS = ["/".join(v) for v in product(PRIORITIES,("critic","defender"),("first","second"))]


def compare(h,extra,room=None):
    """Count additional crews with a full word match, retaining each assignment separately."""
    reports = {}
    for shown,other in (PRIORITIES,PRIORITIES[::-1]):
        where = dict(conflict=False,shown=shown)
        if room is not None:
            where["room"] = room
        w = h.watch_patterns(kind="rivals-draft",by=["story"],arm="slot",arms=SLOTS,measure="both",where=where)
        shared = [shown+"/critic/first",other+"/defender/first"]
        options = {"all":SLOTS,"repeat":shared+[k.replace("first","second") for k in shared],
                   "swap":SLOTS[::2]}
        reports[shown] = w.any_match(shared,options[extra],bounds=True)
    return reports


def check(parent,part):
    """Only the inventory and row count may differ from an answer on the complete recording."""
    for extra in ("all","repeat","swap"):
        expected = compare(parent,extra)
        for k,v in compare(part,extra).items():
            require(expected[k]==dict(v,revision=parent.revision,through=len(parent)),
                    "shortlist differs on the excerpt")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("history",nargs="?",type=Path,default=Path(__file__).with_name("drafts.jsonl"))
    parser.add_argument("--add",choices=("all","repeat","swap"),default="all")
    parser.add_argument("--room",type=int,choices=range(1,11))
    parser.add_argument("--json",action="store_true")
    args = parser.parse_args()
    with args.history.open("rb") as src:
        h = Ledger.read(src,expected=PIN)
    out = compare(h,args.add,args.room)
    if args.json:
        print(encode(out).decode())
    else:
        n = sum(sum(r["cases"].values()) for r in out.values())
        print(n,"crews with different requested positions")
        for label,side in (("Debated pair","left"),("Expanded selection","right")):
            a,b = (sum(r["matches"][side][k] for r in out.values()) for k in ("low","high"))
            print(label,"·",a,"to",b,"with a draft meeting both requests")
        print("Additional crews",sum(r["low"] for r in out.values()),"to",sum(r["high"] for r in out.values()))
        for r in out.values():
            for cell in r["cells"]:
                if cell["high"]:
                    print("Example",cell["example"]["story"],"·",cell["cases"],
                          "certain" if cell["low"] else "possible","additional")
