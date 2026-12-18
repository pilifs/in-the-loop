# Why did a correct count change after review?

A mediator said five. Both peers checked the votes and said six. The
mediator accepted six. Follow **0699** from the evidence to the story
that reached the supervisor. Python 3.11 or later is enough. These
commands run locally with no accounts or model calls.

```sh
study=loops/pelican-swarm-benchmark/recount-study
python3 "$study/quick.py"
python3 "$study/quick.py" 257
python3 "$study/quick.py" 530
```

Each book has two names to track. **Brief** and **File** identify the
two starting drafts. **1** and **2** identify where they appeared to
the reader, who saw the manuscripts in both orders. On 0699, count the
Brief votes yourself. Then look at what each worker reported. On
0257 the shared count was off by one and the mediator corrected it.

For a small portable example keep [quick.py](recount-study/quick.py),
[recount.csv](recount-study/recount.csv) and
[selection.json](recount-study/selection.json) together. The index
contains the eight earlier choices and their line numbers. The
reader checks the two file digests. A full rebuild below regenerates
the index from the previous tables and checks it against the ledger.

## Open the evidence and send a question

```sh
python3 "$study/decisions.py"
python3 "$study/challenge.py"
python3 "$study/review.py" --out "$HOME/pelican-recount"
```

Allow several GB of memory for the last command. Use a new directory.
Open **recount.html** and load [question.json](recount-study/question.json).
Compare the two turns. The first includes the original choices, the
reasons and a list of manuscript names. The second includes reports
from the critic and defender. The original eight votes reach it through
earlier work. The page shows the arguments' sources and decisions.
Manuscripts and workers' explanations stay private.

Use **Pin turn** and **Ask about this** to share your own comparison.
The recipient needs the same page. The question records your words,
two references and the filters. The example list is for navigation.
The totals use all stories in scope. The recipient can independently
check a question from the same revision with

```sh
python3 "$study/review.py" --question "$study/question.json"
python3 "$study/review.py" --question "$study/question.json" --binary itl
```

The second version adds a native comparison of ordered inputs and
cited routes for the eight votes through and around the chosen memo.
Use an [installed itl](../../engine/cli/README.md) from this revision.

## Challenge a decision

In [Duet](duet.md) ten rooms had already drafted 100 complete stories
each. This trial follows all 54 crews from that study, including five
with identical writing. The other 946 stories are outside this
comparison. The [plan](recount-study/plan.md) and independent
[forecast](recount-study/forecast.md) were frozen before the live
trial. An earlier panel of eight choices came from one model reader
comparing both books for retelling and rereading in both orders,
twice. These are repeated judgments by one seat.

Each worker mediator got two copies of the raw ballots with reasons
and two more with a list of the chosen names. All four requests had
the order guide. Each pair had identical initial client inputs.
The shared memo was the first scheduled copy of one display, assigned
in advance. Every other copy stayed out of the debate. Only mediators
in the named condition got the extra list. No worker got a calculated
total. The [second reader](recount-study/reading.md) would ask peers
for the supporting ballot numbers before showing the checked count.
The [investigator](recount-study/investigator.json) would show both
together immediately. Neither intervention has been tried here.

Read the decision table with `decisions.py`. Change the reviewer
drafts on your own copies. The two supplied assessments have pins
in [review.py](recount-study/review.py). Its default run verifies
both. For new drafts use `--drafts first.json second.json` and
`--out` to save the comparison and new pins. Changing an assessment
leaves the observations intact.

## Change three variables

```sh
python3 "$study/review.py" --story 699 --memo raw --access never --poll both
python3 "$study/review.py" --story 699 --access always --keep single --cap 4
```

Each replay keeps a prefix of recorded responses. Look at
`unsupported` for the first requests needing fresh evidence. The
replay distinguishes source identities even on identical writing.
A changed early vote can require a new reaction from both peers.
A shorter debate requires a fresh selection. No missing response
or supervisor ruling is predicted. See `policies.json` for all
324 combinations.

| Setting | Choices |
|---|---|
| `--memo` | Keep the seeded allocation with `chosen`, or always use `raw` or `named`. |
| `--access` | Honor each worker's choice with `chosen`, grant `always` or `never`. |
| `--keep` | Require a `majority`, a `single` veto or a `unanimous` vote to keep the incumbent. |
| `--poll` | After four rounds, `staged` requires either peer for a fifth, then both. Alternatively require `either` or `both` throughout the optional rounds. |
| `--cap` | End after at most four to seven rounds. |

Each round covers the whole manuscript. The critic and defender
negotiate a change with the mediator. The author rewrites all twelve
spreads. Both peers argue, then reply to one another with binding
votes. The mediator votes and both peers can demand another debate.
The opening disagreement and the previous round return as explicit
inputs. A separate worker chooses between the original starting
draft and the last one to advance. An unclear selection falls back
to the first slot. Only after the workers finish do supervisors
question them. Department heads review nominations. Executive advice
has no publication authority.

## Verify the history

```sh
python3 "$study/check.py"
python3 "$study/volume.py" --repeat 5000
python3 "$study/scale.py" --history "$HOME/pelican-recount/history.jsonl" \
  --spool "$HOME/pelican-recount" --binary itl
```

The first checks every count against the portable example, withholds
a report, restores it, appends a duplicate and compares incremental
answers with fresh ones. The volume check repeats the same 432 ballots in
5,000 batches. That measures throughput without adding any new
judgments. The last command uses disk-backed rows and
[streamed assessment checks](../../engine/python/inference.md#compare-drafts-that-cite-overlapping-paths).
It compares all earlier same-story posts with the new single-story
requests and checks paths with the shared memo held fixed. Scheduled
dependencies are excluded from these routes. Prepared inputs leave
provider delivery, private memory and causal influence open.

For another application, [challenge.py](recount-study/challenge.py)
checks the manuscript names against ballot positions, then compares a
letter on a Java menu with what that letter retrieved. Use
[`watch_overlap`](../../engine/python/inference.md#did-two-rules-select-the-same-records)
to try other rules. On incomplete evidence a group can have equal
observed counts and still be unresolved.

## Try it on a local session

Run `itl inference` after two recorded commands in your own worktree.
The first difference in declared inputs is often a useful place to
start. Here is a four-command example from this checkout. Use an
installed `itl` in Bash. The subshell puts the journal in a fresh
private directory and prints its location.

On 0530 the model reader chose the first slot seven times. Five votes
were for Brief. Reproduce both counts from the same eight choices.
The second counter receives the extra file telling it which slot
held Brief. The commands also differ. This comparison cannot tell
us how the mediator reached its answer.

```sh
(
set -eu
umask 077
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/recount.XXXXXXXX")
echo "$work"
export XDG_STATE_HOME="$work/state"
export PYTHONPATH=loops/pelican-swarm-benchmark/duet-study
votes=$(itl id)
map=$(itl id)
first=$(itl id)
second=$(itl id)
itl run --once "$votes" --output "$work/choices" -- python3 - "$work/choices" <<'PY'
from quick import load,panel
from pathlib import Path
import sys
index,rows=load()
c=next(c for c in index["cases"] if c["id"]=="story-0530")
Path(sys.argv[1]).write_text("".join(v for _,_,v in panel(c,rows,"before")))
PY
itl run --once "$map" --output "$work/positions" -- sh -c 'printf 11221122 > "$1"' sh "$work/positions"
itl run --once "$first" --input "$votes" "$work/choices" --output "$work/old" -- sh -c 'tr -cd 1 < "$1" | wc -c > "$2"' sh "$work/choices" "$work/old"
itl run --once "$second" --input "$votes" "$work/choices" --input "$map" "$work/positions" --output "$work/new" -- python3 - "$work/choices" "$work/positions" "$work/new" <<'PY'
from pathlib import Path
import sys
a,b,c=map(Path,sys.argv[1:])
c.write_text(str(sum(x==y for x,y in zip(a.read_text(),b.read_text(),strict=True))))
PY
test "$(cat "$work/old")" = 7
test "$(cat "$work/new")" = 5
itl inference
itl python --inference "$work"
head=$(python3 "$work/itl_inference.py" "$work/ledger" --local)
python3 "$work/itl_inference.py" "$work/ledger" --pin "$head" --origins "$first" "$second"
)
```

The first producer should be shared, and the position file should
appear only on the second side. Use your own invocation IDs to
trace earlier dependencies in another journal.
