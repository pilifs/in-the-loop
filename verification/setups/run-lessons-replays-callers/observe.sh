#!/bin/bash
# A caller observed on a class path taken from a readiness receipt (jobs/classpath.py), with no jar named by hand.
#
#   observe.sh DOCUMENT CALLER-DIR JAVA-HOME HISTORY...
#
# For a job on the bundle the document's receipt names, in the same step as the task's own two builds of the jars
# (CASE_JARS_TO): each step of such a job has a /tmp of its own, and jars kept there by one step are gone for the
# next. It lays each entry of the document, held to the receipt, compiles the caller of an earlier
# review as it is (CALLER-DIR: its PublicCaller.java, and the fixtures folder beside it where it has one), and runs
# each history at each side on that class path alone. One line a side and history; a history that throws ends the
# step, which is what all six of Tika #3543's observations did on a list written by hand.
set -euo pipefail
document=$1; caller=$(realpath "$2"); java_home=$3; shift 3
here=$(cd "$(dirname "$0")" && pwd)
name=$(basename "$document" .json)
to=/tmp/observe/$name
rm -rf "$to"; mkdir -p "$to"
python3 jobs/classpath.py lay "$document" --jars "${CASE_JARS_TO:-/tmp/jars}" --m2 "$ITL_READINESS_M2" ${OBSERVE_VIEW:+--view "$OBSERVE_VIEW"} --to "$to/lib" --json > "$to/laid.json"
python3 - "$to/laid.json" <<'PY'
import json, sys
laid = json.load(open(sys.argv[1]))
for side, rows in laid["bound"].items():
    by = {}
    for row in rows:
        by[row["boundBy"]] = by.get(row["boundBy"], 0) + 1
    print(f"class path {side}: {len(rows)} entries from receipt {laid['receipt'][:12]}, " + ", ".join(f"{n} bound by {level}" for level, n in sorted(by.items()))
          + (f"; {len(laid['exceptions'])} declared exception(s)" if laid["exceptions"] else "; no exception"))
PY
for side in $(python3 -c 'import json,sys; print(" ".join(json.load(open(sys.argv[1]))["classPath"]))' "$to/laid.json"); do
  cp=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["classPath"][sys.argv[2]])' "$to/laid.json" "$side")
  mkdir -p "$to/classes/$side"
  "$java_home/bin/javac" -nowarn -cp "$cp" -d "$to/classes/$side" "$caller/caller/PublicCaller.java" "$here/Observe.java"
  for history in "$@"; do
    ( cd "$caller" && "$java_home/bin/java" -cp "$to/classes/$side:$cp" Observe "$name" "$side" "$history" )
  done
done
