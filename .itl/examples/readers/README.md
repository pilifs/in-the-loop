# Did the verdict change when the reason shown stayed the same?

In the [Access trial](../../../loops/pelican-swarm-benchmark/access.md),
one policy offers a lookup while rating a rewrite. The other asks for
a lookup decision first. Start at [line 6 of the public table](../../../loops/pelican-swarm-benchmark/access-study/ratings.csv#L6).
On pitch 9, Luna's two ratings were `direct.YN.1` and `skip.YY.2`.
The action mark stayed positive. The condition mark switched from no
to yes, so the verdict changed. Neither rating included a reason from
the menu. The instructions and number of turns also differed.

## Use the public inventory

From a trusted source checkout with Python 3.11+ and the new `itl` on
PATH, run the original public reader explicitly. Its inputs are the
published codes and the parent scorecard. Use a disposable Git project
to receive the [manifest](project.toml) and bind the result privately.

```sh
mkdir -p "$HOME/.cache"
work=$(mktemp -d "$HOME/.cache/access.XXXXXXXX")
loop=loops/pelican-swarm-benchmark
python3 -B "$loop/access_review.py" "$loop/access-study/ratings.csv" \
  --pin 95168211d0485541f5e85ecea089d274097669c092d5f17b72873310d1526e4a \
  --history "$work/ratings.jsonl"
git init -q "$work/repo"
cp -R .itl/examples/readers "$work/repo/.itl"
cd "$work/repo"
itl questions bind readers "$work/ratings.jsonl"
```

A recipient with the permitted inventory can start at the binding step.
The expected digest is in the manifest. Opening the catalog never runs
a source reader.

## Make the first question

```sh
itl questions fields --project readers
itl questions fields --project readers --values access arm
itl questions fields --project readers --values access model
itl questions fields --project readers --template access verdict \
  --by case --by model --pair arm bundled separate --also shown \
  --draft access-pair trial
itl ask readers/access-pair --draft trial --save verdict
itl ask readers/access-pair --draft trial --measure shown --save shown
itl questions compare verdict shown --case '["pitch-009","Luna"]'
itl questions compare verdict shown --case '["pitch-008","Haiku"]'
itl questions diff readers/access-pair trial > "$work/proposed.patch"
```

The field `model` identifies the requested reviewer. The field `reader`
comes from the earlier pitch study. Using just `--by case` gives duplicate
readings for all 380 pitches. Keep the model in the key to see 760 pairs.
An unclear mark can leave the verdict unresolved, as on line 5 for
Haiku. A negative mark on either question settles the verdict as no.
An action marked yes with condition yes or no explicit condition gives yes.

| Verdict | Same reason shown | Different reason shown |
| --- | ---: | ---: |
| Same | 523 | 73 |
| Different | 91 | 26 |
| Unresolved | 45 | 2 |

For this comparison `shown` means which reason the public codes indicate
the adapter prepared, including `none`. Even on the 26 pairs with both
differences, the table cannot establish what a model received or used.
These are different invocations. The ratings need no assumption that the
same worker or the same underlying model version answered both.

## Challenge the population and review the patch

Try only the cases where the peer option came first. The menu order
was assigned before the ratings. The filter applies separately to
each observation. Filtering on the choice made by the reviewer would
ask a different question.

```sh
itl questions fields --project readers --template access verdict \
  --by case --by model --pair arm bundled separate --also shown \
  --where first '"peer"' > "$work/peer.json"
itl questions challenge verdict --with "$work/peer.json"
```

This retains 380 pairs, with 67 changed verdicts and 18 unresolved.
Change `peer` to `author` for the other 380, with 50 changed and 29
unresolved. The menu position is tied to sample order and model.
The split alone cannot identify a causal effect.

The [proposed patch](access-pair.patch) is a fresh reader's declaration.
Review the names, eligibility rule, examples above and inventory pin.
To rehearse adoption in the disposable project, run

```sh
cmp "$work/proposed.patch" .itl/access-pair.patch
git apply --check .itl/access-pair.patch
git apply .itl/access-pair.patch
itl ask readers/access-pair --case '["pitch-009","Luna"]'
itl questions verify verdict
```

In the full source checkout, run
`python3 -I -S -B .itl/examples/readers/check.py "$(command -v itl)"`.
The [check](check.py) reconstructs the inventory, derives the sample,
menu order and marks independently from the CSV and checks every ID
and source line. It compares the proposed patch, applies it in an
empty project, removes the draft, checks the two menu orders, then
replays the first answer outside Git with its pin.

## Does an invalid choice count as a skip?

Both lead to scoring without a reason. Only a skip records the explicit
choice. Compare the separate lookup policy with the closed preset.
Start after binding the [public inventory](#use-the-public-inventory).

```sh
itl questions fields --project readers --values access request
itl questions fields --project readers --template access verdict \
  --by case --by model --pair arm separate closed \
  --when separate request '"skip"' --draft skip-closed trial
itl ask readers/skip-closed --draft trial --save skipped
itl questions diff readers/skip-closed trial > "$work/skip.patch"
cmp "$work/skip.patch" .itl/skip-closed.patch
```

The [proposed patch](skip-closed.patch) keeps both ratings when the
separate reviewer chose to skip. A filter of `--where request '"skip"'`
would discard every closed rating, because its request is `fixed`.
Of 760 observed pitch and model combinations, 632 qualify and 128 are
excluded. Of the 600 resolved comparisons, 59 verdicts differ and 541
agree. The remaining 32 have an unclear rating. Check Luna on
[pitch 19](../../../loops/pelican-swarm-benchmark/access-study/ratings.csv#L10).
The separate rating was `skip.YY.2` and the closed rating was `fixed.YN.1`.
On [pitch 2](../../../loops/pelican-swarm-benchmark/access-study/ratings.csv#L3)
Haiku's closed action mark was unclear.

Try changing the standard to any separate rating prepared without
a reason. Review the extra cases before deciding which question to keep.

```sh
itl questions fields --project readers --template access verdict \
  --by case --by model --pair arm separate closed \
  --when separate shown '"none"' > "$work/none.json"
itl questions challenge skipped --with "$work/none.json"
itl questions challenge skipped --with "$work/none.json" --case '["pitch-782","Haiku"]'
itl questions verify skipped
```

All 27 newly eligible choices were invalid. Three have changed verdicts,
22 agree and two are unresolved. For [pitch 782](../../../loops/pelican-swarm-benchmark/access-study/ratings.csv#L310),
Haiku gave `invalid.YY.2` under the separate policy and `fixed.NN.1`
under the preset. Both marks differ. Nothing establishes that this
reviewer *wanted* to skip. The public codes also cannot establish
that the initial scoring requests reached a provider unchanged.

To rehearse adoption in the disposable project, review the patch, then
use `git apply --check .itl/skip-closed.patch`, `git apply .itl/skip-closed.patch`
and `itl ask readers/skip-closed`. The [check](check.py) exercises this
path and replays the adopted reading outside Git.

## Which pitch did the chair review?

A reviewer finds `sample/pitch-572` in a chair's history. Did the chair
review that pitch? Start after [binding the public inventory](#use-the-public-inventory).
Check the assignment recorded for each chair against the single desk
record linked by `uses` with the label `panel assignment`.

```sh
itl questions fields --project readers --template chair case \
  --matches uses 'panel assignment' case --group-by model --draft assignment trial
itl ask readers/assignment --draft trial --save assignments
itl questions where sample/pitch-572 --answer assignments
itl questions where desk/111 --answer assignments
itl questions challenge assignments --template --case chair/pitch-782
```

The first lookup finds a path through Luna's bundled rating to
`desk/111` and then `chair/pitch-782`. The second finds the record
consulted by the comparison. The desk and chair both name pitch 782.
The observation ID at the start of a path can differ from the case ID
you need for `--case`.

Read the [public ratings](../../../loops/pelican-swarm-benchmark/access-study/ratings.csv#L310)
using the [citation guide](sources.md). The desk takes the first pitch
whose two ratings differ on either mark. Here are its candidates in order.

| CSV line | Pitch | Luna bundled | Luna separate | Asked | Chair |
| --- | --- | --- | --- | --- | --- |
| 310 | 782 | direct.NY.1 | author.NN.2 | bundled | N |
| 228 | 572 | direct.YY.1 | skip.YY.2 | – | – |
| 363 | 913 | direct.YY.1 | skip.YY.2 | – | – |

At 782 the condition marks differ, though the verdicts are both N.
All 380 sampled pitches contribute candidates. Only 160 reach their own
chair review. Each chair record agrees with its assignment, 80 for each
reviewer model. Both fields come from the same projection. The separate
[check](check.py) reconstructs every desk from the CSV and sample seed,
including which pitch actually has chair columns. Nothing here establishes
what the chair saw or why a reviewer chose a particular mark.

To check another interpretation, try `itl questions where sample/pitch-782
--answer skipped` from [the earlier trial](#does-an-invalid-choice-count-as-a-skip).
Ten ratings use the sample. Four belong to that comparison. Neither
pair qualifies because the separate requests were invalid and author.

### Give a colleague the evidence

Find the private answer directory with `itl questions inspect`. Share
only the permitted `assignments.json` as `answer.json`, the inventory
as `ratings.jsonl`, [sources.md](sources.md) and the public CSV as
`ratings.csv`. Give the answer pin separately. With that pin in
`expected`, the recipient can run these commands without Git.

```sh
itl questions where sample/pitch-572 --file answer.json --pin "$expected" --inventory ratings.jsonl
itl questions where desk/111 --file answer.json --pin "$expected" --inventory ratings.jsonl
sha256sum ratings.csv
sed -n '1p;228p;310p;363p' ratings.csv
```

For adoption compare `itl questions diff readers/assignment trial` with
[assignment.patch](assignment.patch). The reviewed version adds the
example and explains the shared source. After review in a disposable
project, run `git apply --check .itl/assignment.patch`, then
`git apply .itl/assignment.patch` and `itl ask readers/assignment`.
The check above also tests a separate simulated inventory. Misrouting
the link for pitch 1 flags a disagreement. Removing the link for pitch
782 leaves that case unresolved. The old packet rejects the altered
inventory and still works with the original.

### Can another candidate change without changing the assignment?

Try a **simulation** on a new copy of the public table. Start at the
trusted source checkout root with `work` from the [binding step](#use-the-public-inventory)
and the [assignment patch](assignment.patch) applied in the disposable project.
Change Luna's bundled action mark on pitch 572 only. Keep the original intact.

```sh
loop=loops/pelican-swarm-benchmark
sed '228s/direct.YY.1,skip.YY.2,-,-$/direct.NY.1,skip.YY.2,-,-/' \
  "$loop/access-study/ratings.csv" > "$work/changed.csv"
python3 -B "$loop/access_review.py" "$work/changed.csv" \
  --pin 06330d8dcb0cb9791e54fb55123652752a988ed46a65bf7251f808e3a578099e \
  --history "$work/changed.jsonl"
cd "$work/repo"
cat >> .itl/project.toml <<'TOML'

[projects.readers.inputs.simulation]
source = "scenario"
sha256 = "2a63d3b38857c53a311363fa2b583b09d0ec5e1009d018fe053568808bf50e83"
TOML
itl questions bind readers "$work/changed.jsonl" --input simulation
itl ask readers/assignment --save original
itl ask readers/assignment --input simulation --save simulated
itl questions compare original simulated --upstream
itl questions compare original simulated --case chair/pitch-782 --upstream \
  --values-for access/pitch-572-Luna-bundled
```

All 160 chair assignments agree. The first comparison separates 159
cases with citation changes alone from the one with a changed record.
Inspect the **changed record** on line 228. Its action and verdict
changed from Y to N.
It reaches the chair through desk 111. Line 310 still records the
first differing pair at pitch 782. The later candidate's changed mark
therefore leaves the desk's selection alone. The whole CSV digest
changes every CSV citation. Only one of the eleven records behind
this case has different facts. The [check](check.py) repeats the edit
in memory and reopens the original reading.

### Does a positive action mark suffice for a positive verdict?

On the original and [simulated inputs](#can-another-candidate-change-without-changing-the-assignment),
inspect all 3,800 ratings. Count each pitch, reviewer model and policy
once per input. Here the two inputs are versions of the same table.

```sh
itl questions fields --project readers --template access action \
  --by case --by model --by arm --expect '"Y"' --draft action pass
itl questions fields --project readers --template access verdict \
  --by case --by model --by arm --expect '"Y"' --draft verdict pass
itl ask readers/action --draft pass --save actions
itl ask readers/verdict --draft pass --input simulation --save verdicts
itl questions compare actions verdicts --cross
itl questions compare actions verdicts --cross --case '["pitch-572","Luna","bundled"]'
```

Of 3,518 ratings with a positive action mark in both versions, 3,121
have a positive verdict in both. Another 311 have two negative verdicts
and 86 have an unresolved verdict. The edited rating falls outside
those 3,518 because its action mark changed. It is the only rating
whose classification changes across inputs under either question.
For a comparison across separate calls, try the [ballot project](../ballots/README.md).
