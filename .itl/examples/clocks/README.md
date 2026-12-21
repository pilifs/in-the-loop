# Which jobs took longer than ten minutes?

Copy this folder as `.itl` in an empty Git project. Start with the text
report from an installed `itl` and Python 3.11+. Run these commands from
anywhere in the project. Pick fresh save names if you repeat them.

```sh
itl questions list
itl ask timing/limit --group-by arm --group-by trial --save whole
```

The [question](projects/timing/questions/limit.json) counts one job per
row in the published timing table. The ten minutes include preparation
and exclude queue time. Each arm names a method and each trial names
the circumstances in which it ran. The default groups by arm. Repeating
`--group-by` asks for the combination. The answer keeps all 27 groups.
Use `--json` for the full lists after looking at the text.

## Does the choice of clock matter?

For a direct comparison on each job, try

```sh
itl questions fields --project timing --template job withinWhole --same-as withinCommand --draft clocks trial
itl ask timing/clocks --draft trial --save commands-only
itl questions fields --project timing --template job withinWhole --same-as withinStep --draft steps trial
itl questions challenge commands-only --draft timing/steps trial --save steps
itl questions compare commands-only steps --case 20261205-070248-formal-stream-method-ranges-eof-bom-d919857f
```

The command clock disagrees with the whole job on 12 of 56 comparable
jobs. All 41 jobs missing command times become comparable with the
step clock. Four of them disagree, including the job above. Across
the original 56, no agreement changes. To propose a check, review
the `questions diff` command printed after asking the private draft.
It creates a patch on standard output. The checks are independent of
the draft's list of illustrative cases.

### Change the clock on the maintained question

Inspect one flagged job. Then make a private copy.

```sh
job=20261205-070248-formal-stream-method-ranges-eof-bom-d919857f
itl ask timing/limit --case "$job"
itl questions copy timing/limit command
```

In the printed file change `question.measure` from `withinWhole` to
`withinCommand`. Keep `expected` as `[true]`. Change the assumptions to
“Use only the recorded command time. Missing times stay unresolved.”
Save the file, then run the following.

```sh
itl ask timing/limit --draft command --group-by arm --group-by trial --save command
itl questions compare whole command
itl questions compare whole command --case "$job"
itl questions verify whole
```

The ranges job on [line 39](../../../verification/experiments/formal-verification-opportunities/costs.csv#L39)
took 651 seconds. The table reports 594.641 seconds for the step and
leaves command time blank. The command question has to abstain here.
Try `withinStep` in another copy for the step clock. All elapsed times
are in seconds. Each rule accepts exactly 600.

| Clock | Within ten minutes | Over | Unresolved |
| --- | ---: | ---: | ---: |
| Whole job | 81 | 16 | 0 |
| Step | 97 | 0 | 0 |
| Measured command | 56 | 0 | 41 |

The whole-job overruns occurred in monolith first (8 of 12), monolith
setup-class (4 of 4) and ranges first (4 of 7). Of those 16, twelve
monolith jobs meet the command target. The other four have no command
time here. Before replacing the target, decide whether the time spent
outside the command matters. None of these clocks establishes whether
the work succeeded or another run would be faster.

## Did the same tasks meet the limit in a later trial?

Inspect the trial names for just one method. Use `--values` only when you
can display the selected values and record IDs.

```sh
itl questions fields --project timing --values job trial --where arm '"monolith"'
itl questions fields --project timing --template job withinWhole \
  --by task --pair trial first whole-job --where arm '"monolith"' \
  --also withinCommand --draft deadlines trial
itl ask timing/deadlines --draft trial --save jobs
itl ask timing/deadlines --draft trial --measure withinCommand --save commands
itl questions compare jobs commands --case eof-bom
itl ask timing/deadlines --draft trial --case chunks-1-14
```

The field `arm` names a method. Keep it fixed, and use `trial` for
the two sides. Of the 24 monolith observations, 12 are first trials and
four are whole-job trials. The other eight use different trial labels.

At `eof-bom`, the whole job went from 693 seconds to 591 seconds.
Both measured commands fit. The same change of classification occurred
at `eof-stream`, `units-bom` and `units-stream`. Eight tasks, including
`chunks-1-14`, have no whole-job trial. Its `whole-setup` record cannot
settle the question. The four matched pairs alone cannot establish an
improvement for all twelve tasks or whether any check succeeded.

The [maintained question](projects/timing/questions/change.json) adds
examples, the step clock and the definition of the limit. Try
`itl ask timing/change --measure withinStep` or inspect your own
proposal with `itl questions diff timing/deadlines trial`.

## Did another method meet the deadline?

Start with the first trial. Keep only tasks where monolith exceeded
600 seconds. Did transition meet that same limit? Try the [reviewed
patch](deadline.patch) from the root of the disposable Git project.

```sh
git apply --check .itl/deadline.patch
git apply .itl/deadline.patch
itl questions list
itl questions check timing/deadline
itl ask timing/deadline --case chunks-1-14 --save deadline
itl ask timing/deadline --case eof-bom
itl ask timing/deadline --case eof-separate
```

For `chunks-1-14` the two jobs took 691 and 91 seconds
([lines 3 and 6](../../../verification/experiments/formal-verification-opportunities/costs.csv#L3)).
The other two examples have no transition job. Only `eof-bom` needs
one to answer this question. Monolith finished `eof-separate` in 140
seconds, so it falls outside the eight overruns.

To build the question privately before adoption, use a fresh project
without the patch and run

```sh
itl questions fields --project timing --template job withinWhole \
  --by task --pair arm monolith transition --where trial '"first"' \
  --when monolith withinWhole false --also wholeSeconds --draft deadline trial
itl ask timing/deadline --draft trial --case chunks-1-14
itl questions diff timing/deadline trial \
  --check chunks-1-14 --check eof-bom --check eof-separate
```

The first filter selects observations on both arms. The second tests
the monolith result alone, after pairing. Of twelve tasks, eight lack
a transition job. Of the eight overruns, four lack a transition job.
The draft preview reports both denominators.

### Does a different elapsed time mean success?

Replace transition with ranges in a separate private question.

```sh
itl questions fields --project timing --template job withinWhole \
  --by task --pair arm monolith ranges --where trial '"first"' \
  --when monolith withinWhole false --also wholeSeconds --draft ranges trial
itl ask timing/ranges --draft trial --save limits
itl ask timing/ranges --draft trial --measure wholeSeconds --save seconds
itl questions compare limits seconds --case eof-bom
```

The ranges jobs cover the other four overruns. Every measured duration
differs from the monolith duration, yet all four jobs still missed the
limit. On [lines 38 and 39](../../../verification/experiments/formal-verification-opportunities/costs.csv#L38),
`eof-bom` took 693 seconds and 651 seconds. Changing the measure
leaves the original eight-task group fixed. Transition and ranges
covered disjoint sets of those tasks. These observations cannot tell
which method would be faster on the same eight tasks.

## Check the projection

From the full trusted source checkout, use the following to run
[check.py](check.py) explicitly. It rebuilds the inventory from the pinned
table. Separately, it reads the [job index](../../../verification/experiments/formal-verification-opportunities/collected.json)
and verifies the 97 receipts and evidence archives against its pins.
It checks each group against the assigned tasks, arms and trials in the
index, both runner clocks in each receipt and the command time or its
absence in each archived attempt. It also applies the proposed patch
with Git in an empty temporary folder and checks the two sets of paired
tasks directly against the registrations and receipts.
Three other receipts for reopening the experiment are outside the table.
The installed question reads only the pinned inventory. It runs no jobs.

```sh
mkdir -p "$HOME/.cache"
modules=$(mktemp -d "$HOME/.cache/clock-reader.XXXXXXXX")
itl python --inference "$modules"
itl python --questions "$modules"
python3 -I -S -B .itl/examples/clocks/check.py "$PWD" "$modules"
```
