#!/usr/bin/env bash
# Record an ordinary local comparison of the two historical drafts.
set -eu
umask 077
study=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/rivals-session.XXXXXXXX")
echo "Journal and working files in $work"
export XDG_STATE_HOME="$work/state"
export PYTHONPATH="$study"
source_id=$(itl id)
first=$(itl id)
second=$(itl id)
itl run --once "$source_id" --output "$work/pair" -- python3 - "$work/pair" <<'PY'
from pathlib import Path
import sys
from quick import load, demands

index,rows=load()
c = next(r for r in index["cases"] if r["id"]=="story-0461")
pair=[rows[f"rivalsdraftchangedefender{n}0-460"] for n in (1,2)]
if not all(r["paired"][1]=="1" for _,r in pair):
    raise ValueError("Different successful inputs")
Path(sys.argv[1]).write_text("".join(f"{line} {all(demands(c,r))}\n" for line,r in pair))
PY
for item in first second; do
    line=1
    if [ "$item" = second ]; then line=2; fi
    itl run --once "${!item}" --input "$source_id" "$work/pair" --output "$work/$item" -- \
        sh -c 'sed -n "$1"p "$2" > "$3"' sh "$line" "$work/pair" "$work/$item"
done
itl inference
itl python --inference "$work"
export PYTHONPATH="$work"
python3 - "$work" "$source_id" "$first" "$second" <<'PY'
from pathlib import Path
import sys
from itl_inference import Ledger, require

root,producer,first,second = sys.argv[1:]
h = Ledger.local()
with h.native() as engine:
    origins = engine.origins(first,second)
    require(origins["shared"]==[producer],"different upstream selection")
for name,key in (("first",first),("second",second)):
    line,choice = (Path(root)/name).read_text().split()
    h.add("selected/"+name,"selection",f"rivals.csv:{line}",mode="derived",
          facts=dict(story=461,choice=choice),links=[("from",key,"read selected response")])
w = h.watch_repeats(kind="selection",by=["story"],measure="choice")
require(w.summary()["pairs"]["changed"]==1,"responses agree")
with (Path(root)/"history.jsonl").open("xb") as f:
    h.write(f)
print("Local selectors used different lines of one file.")
print("Historical client input matched. One of the two books met both requests.")
print("History",h.revision)
PY
