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

## Check the projection

From the full trusted source checkout, use the following to run
[check.py](check.py) explicitly. It rebuilds the inventory from the pinned
table. Separately, it reads the [job index](../../../verification/experiments/formal-verification-opportunities/collected.json)
and verifies the 97 receipts and evidence archives against its pins.
It checks each group against the assigned tasks, arms and trials in the
index, both runner clocks in each receipt and the command time or its
absence in each archived attempt.
Three other receipts for reopening the experiment are outside the table.
The installed question reads only the pinned inventory. It runs no jobs.

```sh
mkdir -p "$HOME/.cache"
modules=$(mktemp -d "$HOME/.cache/clock-reader.XXXXXXXX")
itl python --inference "$modules"
itl python --questions "$modules"
python3 -I -S -B .itl/examples/clocks/check.py "$PWD" "$modules"
```
