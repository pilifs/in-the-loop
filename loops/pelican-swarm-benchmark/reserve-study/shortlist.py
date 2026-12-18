"""Which requests made it to debate? Use the verified excerpt with the installed inference reader."""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

if not Path(__file__).with_name("itl_inference.py").exists():
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"engine/python"))
from itl_inference import Ledger, encode, require

PIN = "10ed572f8b340588cdab667f6f97ec1607fbd8e12ba6d3561c9f57684a358374"
ARMS = ("plain","repeat","swap")
SLOTS = ["/".join(v) for v in product(("protect","change"),("critic","defender"),("first","second"))]


def compare(h,left,right,room=None,winners=False):
    """Ask the same question about the books debated or the books advanced."""
    where = dict(conflict=False)
    if room is not None:
        where["room"] = room
    w = h.watch_patterns(kind="reserve-draft",by=["story"],arm="slot",arms=SLOTS,measure="both",where=where)
    suffix = "_winner" if winners else ""
    return w.selected_match(left+suffix,right+suffix,bounds=True)


def check(parent,part):
    for left,right in (ARMS[:2], ARMS[::2], ARMS[1:]):
        for winners in (False,True):
            a,b = [compare(h,left,right,winners=winners) for h in (parent,part)]
            require(a==dict(b,revision=parent.revision,through=len(parent)),"different excerpt selection")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("history",nargs="?",type=Path,default=Path(__file__).with_name("drafts.jsonl"))
    parser.add_argument("--compare",nargs=2,choices=ARMS,default=ARMS[1:])
    parser.add_argument("--winners",action="store_true")
    parser.add_argument("--room",type=int,choices=range(1,11))
    parser.add_argument("--json",action="store_true")
    args = parser.parse_args()
    if len(set(args.compare))!=2:
        parser.error("choose two different debates")
    with args.history.open("rb") as src:
        h = Ledger.read(src,expected=PIN)
    a,b = args.compare
    r = compare(h,a,b,args.room,args.winners)
    if args.json:
        print(encode(r).decode())
    else:
        print(sum(r["cases"].values()),"crews with distinct requested positions")
        print("Checking","winners" if args.winners else "nominations")
        for label,side in ((a,"left"),(b,"right")):
            count = r["matches"][side]
            print(label,"·",count["low"],"to",count["high"],"with a draft meeting both requests")
        print(b,"minus",a,"·",r["low"],"to",r["high"])
        for cell in r["cells"]:
            if cell["low"] or cell["high"]:
                print(cell["cases"],"cases ·",cell["low"],"to",cell["high"],"each · including",cell["example"]["story"])
