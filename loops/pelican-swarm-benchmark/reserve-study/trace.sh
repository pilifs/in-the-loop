#!/usr/bin/env bash
# Record an ordinary local comparison with the installed reader.
set -eu
umask 077
study=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/reserve-session.XXXXXXXX")
echo "Journal and working files in $work"
export XDG_STATE_HOME="$work/state"
export PYTHONPATH="$study"
source_id=$(itl id)
first=$(itl id)
second=$(itl id)
itl run --once "$source_id" --output "$work/crew" -- python3 - "$work/crew" <<'PY'
from pathlib import Path
import sys
from quick import load,timeline

index,rows=load()
c = next(r for r in index["cases"] if r["id"]=="story-0151")
b = timeline(c,rows)["branches"]
if b["plain"]["books"]!=b["swap"]["books"]:
    raise ValueError("Nominations differ")
Path(sys.argv[1]).write_text("".join(f"{a} {b[a]['start']}\n" for a in ("plain","swap")))
PY
for item in first second; do
    line=1
    if [ "$item" = second ]; then line=2; fi
    itl run --once "${!item}" --input "$source_id" "$work/crew" --output "$work/$item" -- \
        sh -c 'sed -n "$1"p "$2" > "$3"' sh "$line" "$work/crew" "$work/$item"
done
itl inference
itl python --inference "$work"
export PYTHONPATH="$work:$study"
python3 - "$work" "$source_id" "$first" "$second" <<'PY'
from pathlib import Path
import sys
from itl_inference import Ledger, require
from quick import load, match, timeline

root,producer,first,second = sys.argv[1:]
h = Ledger.local()
with h.native() as engine:
    require(engine.origins(first,second)["shared"]==[producer],"different upstream selection")
index,rows = load()
crew = next(r for r in index["cases"] if r["id"]=="story-0151")
winners = {}
for name,key in (("first",first),("second",second)):
    arm,book = (Path(root)/name).read_text().split()
    winners[arm]=(book,key)
for peer,k in zip(("critic","defender"),timeline(crew,rows)["original"]):
    h.add("option/"+peer,"option","rivals.csv:"+str(crew["drafts"][k]["line"]),mode="derived",
          facts=dict(story=151,peer=peer,match=match(crew,k),**{arm:book==k for arm,(book,_) in winners.items()}),
          links=[("from",key,arm+" selection") for arm,(_,key) in winners.items()])
w=h.watch_patterns(kind="option",by=["story"],arm="peer",arms=["critic","defender"],measure="match")
r=w.selected_match("plain","swap",bounds=True)
require(r["low"]==r["high"]==-1,"unexpected matches")
with (Path(root)/"history.jsonl").open("xb") as f:
    h.write(f)
print("Same pair, two winners. Only the Plain winner met both requests.")
print("History",h.revision)
PY
