# Did two supervisors see the same edit?

Look at [scorecard line 157](../../../loops/pelican-swarm-benchmark/roundtable-study/scores.csv#L157).
On the repeat rewrite the code starts with `ENY`. The author labeled
it EDIT. The first supervisor said **N** and the second said **Y**
when asked whether the suggestion was present. How often did the
supervisors disagree?

## Use the public scorecard

From a trusted source checkout with Git, Python 3.11+ and `itl` on PATH,
run the existing [scorecard reader](../../../loops/pelican-swarm-benchmark/scorecard.py)
explicitly. It omits the private text. Only the manifest travels into
the disposable project.

```sh
umask 077
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/second-review.XXXXXXXX")
loop=loops/pelican-swarm-benchmark
python3 -B "$loop/scorecard.py" "$loop/roundtable-study/scores.csv" \
  --pin ad54ac33a39a9b33ff00f489e7174ebed23b05ecb492a4123a2e1119dacd8f3f \
  --history "$work/scores.jsonl"
git init -q "$work/repo"
mkdir "$work/repo/.itl" "$work/repo/service"
cp .itl/examples/roundtable/project.toml "$work/repo/.itl/"
cp .itl/examples/roundtable/disagreement.patch "$work/"
cd "$work/repo/service"
itl questions bind desk "$work/scores.jsonl"
```

## Compare two fields on one rewrite

Each pitch has four rewrites, each with its own reading. Follow the
record ID. The link to the pitch leads to the assignment. Both
supervisors' judgments are fields on the reading itself.

```sh
itl questions fields --project desk --id reading/pitch-156-repeat
itl questions fields --project desk --template reading verdict --same-as second \
  --group-by arm --draft disagreement trial
itl ask desk/disagreement --draft trial --save first
itl questions where reading/pitch-048-absent --answer first
itl questions where reading/pitch-001-absent --answer first
itl questions verify first --show
itl questions diff desk/disagreement trial
```

The draft expects agreement. **Nine of 126 definite pairs disagree**.
Five went from N to Y, four from Y to N. At pitch 048 in the absent
condition, the second judgment is uncertain. At pitch 001 nobody
requested a second judgment. Neither case supplies a comparison.

| Condition | Disagree | Agree | Uncertain on either side after selection | No second review |
| --- | ---: | ---: | ---: | ---: |
| Real | 1 | 30 | 9 | 910 |
| Repeat | 5 | 27 | 8 | 910 |
| Neutral | 0 | 34 | 6 | 910 |
| Absent | 3 | 26 | 11 | 910 |

To see how disagreements cluster, use `--group-by case` in place of
`--group-by arm` in a new draft. Each rewrite still counts once. Three
disagreements belong to pitch 508. Nine disagreements concern seven
pitches. The [selection rule](../../../loops/pelican-swarm-benchmark/roundtable.py#L129)
targets the first divided or uncertain pitch per desk. The selected
40 pitches cannot establish a general disagreement rate or tell us
which supervisor was right.

## Review and adopt

The [patch](disagreement.patch) keeps the private trial's calculation,
explains the selection and adds three illustrative IDs. Review it from
the root of this disposable project.

```sh
cd "$work/repo"
git apply --check "$work/disagreement.patch"
git apply "$work/disagreement.patch"
itl questions list
itl ask desk/disagreement --save reviewed
itl questions compare first reviewed
itl ask desk/disagreement --case reading/pitch-508-real
```

In the trusted source checkout, run
`python3 -I -S -B .itl/examples/roundtable/check.py "$(command -v itl)"`.
It reads both ratings, omissions and citations directly from the CSV,
applies the patch in another project without bindings, checks every
case and replays the original answer outside Git. This checks the
projection against the public cells. The underlying text is private.
