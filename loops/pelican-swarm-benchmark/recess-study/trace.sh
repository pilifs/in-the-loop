#!/usr/bin/env bash
# Use the installed reader on a fresh journal of two local analysis steps.
set -eu
umask 077
study=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/recess-session.XXXXXXXX")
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

index,rows = load()
c = next(r for r in index["cases"] if r["id"]=="story-0503")
t = timeline(c,rows)
lines = []
for a in ("marks","notes"):
    for peer in ("critic","defender"):
        for k in t["audits"][a][peer]:
            line,r = rows[k]
            lines.append(f"{a} {peer} {line} {r['code']}\n")
if len({t["ids"][k] for k in t["books"]})!=1:
    raise ValueError("Different books")
Path(sys.argv[1]).write_text("".join(lines))
PY
for item in first second; do
    arm=marks
    if [ "$item" = second ]; then arm=notes; fi
    itl run --once "${!item}" --input "$source_id" "$work/crew" --output "$work/$item" -- \
        sh -c 'grep "^$1 " "$2" > "$3"' sh "$arm" "$work/crew" "$work/$item"
done
itl inference
itl python --inference "$work"
export PYTHONPATH="$work:$study"
python3 - "$work" "$source_id" "$first" "$second" <<'PY'
from pathlib import Path
import sys
from itl_inference import Ledger, require

root,producer,first,second = sys.argv[1:]
h = Ledger.local()
with h.native() as engine:
    require(engine.origins(first,second)["shared"]==[producer],"different upstream selection")
arms = []
for name,key in (("first",first),("second",second)):
    for j,line in enumerate((Path(root)/name).read_text().splitlines()):
        a,peer,n,choice = line.split()
        slot = a+str(j)
        arms.append(slot)
        h.add("analysis/"+slot,"decision","recess.csv:"+n,mode="derived",
              facts=dict(story=503,slot=slot,peer=peer,vote=choice),
              links=[("from",key,"local selection")])
w = h.watch_patterns(kind="decision",by=["story"],arm="slot",arms=arms,measure="vote")
r = w.threshold_match(arms[:4],arms[4:],minimum=4,bounds="KEEP")
require(r["low"]==r["high"]==-1,"unexpected count")
print("0503 · four KEEP votes with Marks, none with Notes. The competing texts were identical.")
with (Path(root)/"history.jsonl").open("xb") as f:
    h.write(f)
print("History",h.revision)
PY
