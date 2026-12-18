#!/usr/bin/env bash
# Compare two ordinary commands that produce the same number from disjoint ballots.
set -eu
umask 077
study=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/witness-session.XXXXXXXX")
echo "Journal and working files in $work"
export XDG_STATE_HOME="$work/state"
export PYTHONPATH="$study"

# Produce two different selections from the public evidence.
panel=$(itl id)
report=$(itl id)
for kind in panel report; do
    itl run --once "${!kind}" --output "$work/$kind" -- python3 - "$kind" "$work/$kind" <<'PY'
from pathlib import Path
import sys
from quick import ballot, load
index, rows = load()
case = next(c for c in index["cases"] if c["id"]=="story-0390")
audit = rows["witnessauditlatecritic1-389"][1]["code"]
labels = ballot(case) if sys.argv[1]=="panel" else audit
Path(sys.argv[2]).write_text(labels)
PY
done

# Both invocations run the same counter.
first=$(itl id)
second=$(itl id)
count_ballots() {
    itl run --once "$1" --input "$2" "$work/$3" --output "$work/$4" -- \
        sh -c 'tr -cd B < "$1" | wc -c > "$2"' sh "$work/$3" "$work/$4"
}
count_ballots "$first" "$panel" panel one
count_ballots "$second" "$report" report two
cmp "$work/one" "$work/two"
test "$(cat "$work/one")" = 4
itl inference
itl python --inference "$work"
export PYTHONPATH="$work"
python3 - "$work" "$panel" "$report" "$first" "$second" <<'PY'
from pathlib import Path
import sys
from itl_inference import Ledger, require

work = Path(sys.argv[1])
a,b,first,second = sys.argv[2:]
h = Ledger.local()
with h.native() as engine:
    result = engine.origins(first,second)
    require(result["left_only"]==[a] and result["right_only"]==[b],"unexpected producers")
values = []
for name,key in (("panel",a),("report",b)):
    labels = (work/name).read_text()
    values.append(labels)
    print(name,"selected",*[i for i,x in enumerate(labels,1) if x=="B"])
for i,(x,y) in enumerate(zip(*values,strict=True),1):
    h.add("vote/"+str(i),"comparison","witness/0390",mode="derived",
          facts=dict(story=390,panel=x,report=y),links=[("from",a,"panel"),("from",b,"report")])
check = h.watch_overlap(kind="comparison",by=["story"],left=dict(field="panel",op="eq",value="B"),
                        right=dict(field="report",op="eq",value="B"))
case = check.answer()["groups"][0]
require(case["status"]=="equal_count" and len(values[0])==8 and
        all(x!=y for x,y in zip(*values)),"different comparison")
with (work/"history.jsonl").open("xb") as f:
    h.write(f)
print("All eight attributions differ. Both totals are four.")
print("Combined history",h.revision)
PY
