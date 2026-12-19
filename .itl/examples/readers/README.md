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
