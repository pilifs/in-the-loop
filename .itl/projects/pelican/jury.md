# Would losing a reader make more cases look settled?

For a separate editorial exercise, [decide which provisional citations
survive a second reading](#which-provisional-citations-survive-a-second-reading).
Already have two models? [Find which citations to qualify](#which-two-model-citations-need-a-correction).

Start anywhere in the checkout with the installed `itl`. Use fresh save names
each time. The portable sample contains the first 20 public jury pitches in
scorecard order. It illustrates disagreements and is too small to estimate
their rate. Keep the printed answer pins separately.

```sh
itl ask pelican/condition --case pitch-002 --save complete
itl questions impact complete --by-origin
itl questions impact complete --case pitch-017
itl questions impact complete --by-origin --case pitch-017
itl ask pelican/condition --without-origin Luna --save haiku
itl ask pelican/condition --without-origin Haiku --save luna
itl questions compare complete haiku
itl questions compare haiku luna
itl questions compare haiku luna --case pitch-002
itl questions verify complete --show
```

Look at [line 3](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L3).
The second character of each mark describes the condition. Haiku recorded X twice
(no condition seen). Luna recorded Y twice (condition retained). N would mean
the condition was lost and `?` would mean unknown. Keep X distinct from Y.
Both yield a favorable combined verdict here, which would conceal the dispute.

The [question](questions/condition.json) accepts one or more models and
requires every legible reading to agree. Both readings from one model count
as one origin. Either one can supply a contradiction. With all the evidence,
seven cases resolve. With either model withheld, 16 resolve. Thirteen of
those cases resolve in both views. Seven of the thirteen change value.
At `pitch-017`, [line 18](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L18),
both Haiku condition marks are missing. Restoring Luna would recover a Y.
Recovering Luna at `pitch-002` would reveal a conflict.

## Try a stricter rule

```sh
draft=$(itl questions copy pelican/condition two)
printf '%s\n' "$draft"
```

In that private file set `rule.minimum` to 2 and change the assumptions to
require both models. Leave the other fields alone. In the same shell run

```sh
itl questions challenge haiku --with "$draft" --case pitch-001
itl ask pelican/condition --draft two --save both-models
itl questions compare both-models haiku --cross --case pitch-017
itl questions impact both-models --by-origin
itl questions diff pelican/condition two --as corroborated --input jury-sample \
  --check pitch-001 --check pitch-017 --check pitch-002
```

The two Haiku readings at `pitch-001` cannot meet that minimum alone.
With both models present, six cases meet it. The last command prints the
declaration and three case checks for review. No withdrawal becomes
part of the proposed rule.

Compare your edits with [a proposal based on a reader's challenge](../../examples/corroborated.patch).
After review, try it in a disposable checkout. From that checkout's root run

```sh
git apply --check .itl/examples/corroborated.patch
git apply .itl/examples/corroborated.patch
itl questions check pelican/corroborated
itl ask pelican/corroborated --save agreed
itl questions impact agreed --by-origin
```

Pitch 1 qualifies. Pitch 17 lacks a second reader and pitch 2 has a
contradiction. Losing either model now costs all six determinations.
Five of those six losses for each model escape single-mark testing.
A fork inherits the checks and the small fixture. The full inventory
below needs a separate binding in each worktree.

## Check all 950 pitches

Review [the projector](python/project_jury.py) first. Run this once from the
repository root, with Python 3.11+ and a private cache outside Git. The script
requires the pinned public CSV. It takes the `real` reading for the first view,
then also the `duplicate` reading of the same text. The `repeat` column is
another rewrite. Panel verdicts, earlier scores and private text stay out.

```sh
mkdir -p "$HOME/.cache"
reading=$(mktemp -d "$HOME/.cache/itl-jury.XXXXXXXX")
itl python --inference "$reading"
itl python --support "$reading"
python3 -I -S -B .itl/projects/pelican/python/project_jury.py \
  loops/pelican-swarm-benchmark/jury-study/votes.csv "$reading"
itl questions bind pelican "$reading/jury-first.jsonl" --input jury-first
itl questions bind pelican "$reading/jury.jsonl" --input jury
itl ask pelican/condition --input jury-first --without-origin Luna --save early
itl ask pelican/condition --input jury --without-origin Luna --save later
itl questions compare early later
itl ask pelican/condition --input jury --save whole
itl questions impact whole --by-origin
itl questions impact whole --case pitch-017
itl questions compare whole later
python3 -I -S -B .itl/tests/verify_jury.py
```

Keep the two inventories for replay. Binding one leaves the other independent.
To try a different inventory, ask again with `--input`. A challenge always
reopens its saved input. Use an absolute path for a proposal outside the
checkout, with no `..` components.

| Condition readings | Intact | Without Luna | Without Haiku | Both models required, intact |
|---|---:|---:|---:|---:|
| First | 464 | 901 | 945 | 410 |
| First and duplicate | 317 | 751 | 769 | 305 |

Adding duplicate readings with Luna still withheld makes 33 cases answerable
and 183 unresolved. With both readings included, withdrawing Luna makes 446
answerable and costs 12 answers. The same request hides 950 records in the
first view and 1,900 in the second, including attributed gaps.

With both readings, **no single mark costs an answer**. All twelve
losses from withdrawing Luna require losing both marks at the affected
pitch. Compare that with 49 losses when the inventory contains only the
first readings. Losing Haiku with both readings costs no answers and
makes 452 previously unresolved cases look settled. Of these gains,
309 require removing both Haiku marks. The corresponding count for
Luna is 344 of 446. A gain here can conceal dissent.

The [check](../../tests/verify_jury.py) uses the [original reader](../../../loops/pelican-swarm-benchmark/jury_card.py)
and its parent scorecard to check every mark, gap and decision. A reader
model is a grouping choice. The [study](../../../loops/pelican-swarm-benchmark/jury.md)
cannot establish statistical independence, provider state or the truth of a
judgment from these public codes. A withdrawal leaves the records intact.

## Why did the reading stay unresolved?

Use the disposable checkout with the reviewed patch and both full
inventories above. Compare what the teams would investigate next.

```sh
itl ask pelican/corroborated --input jury-first --save once
itl ask pelican/corroborated --input jury --save twice
itl questions compare once twice --upstream
itl questions compare once twice --upstream --case pitch-048
itl questions compare once twice --case pitch-005
itl questions compare once twice --case pitch-299
itl questions challenge twice --with "$(git rev-parse --show-toplevel)/.itl/projects/pelican/questions/condition.json"
itl questions verify twice --case pitch-048
```

All 950 cases gain readings. Each keeps both original marks in order,
including any unknowns. None of those records changed.
Of 950 pitches, 291 qualify twice, 119 lose support, 14 gain it
and **526 stay unresolved**. In 28 of those 526 the obstacle changes
from too few readers to a conflict. At [pitch 48](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L49),
Haiku has two question marks. Luna first says X, then Y.
Finding another reader alone cannot settle that contradiction.

| New disagreement on the 28 | Pitches | Example |
| --- | ---: | --- |
| Within a model only | 4 | pitch-048 |
| Between models only | 16 | pitch-052 |
| Both | 8 | pitch-299 |

In another 186 cases there was already a disagreement between models.
At [pitch 5](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L6),
Haiku's X becomes Y on rereading. Luna reads Y both times.
A reviewer checking consistency within each model would learn something
here even though the stated reason stays the same.

The challenge accepts one named model. It settles 12 more cases on
the full evidence. It leaves all 633 conflicts unresolved. No score
or reader recommendation here establishes the correct interpretation.

## Which twelve pitches?

Start with `once` and `twice` above. Compare another reading under
the existing rule with accepting a single model on the full input.
Use the maintained one-model declaration directly. The challenge
keeps the input from `twice`, even though the declaration defaults
to the smaller sample.

```sh
rule="$(git rev-parse --show-toplevel)/.itl/projects/pelican/questions/condition.json"
itl questions compare once twice --roster
itl questions compare once twice --members 5
itl questions compare once twice --case pitch-013 --upstream
itl questions verify twice --roster
itl questions challenge twice --with "$rule" --roster
itl questions challenge twice --with "$rule" --members 3
itl questions challenge twice --with "$rule" --case pitch-935
```

Group 5 of the comparison and group 3 of the challenge both go from
one model to a determined Y. **The lists have no pitch in common.**

* With two models required, 12 pitches gain a Y when the second
  readings arrive. At [pitch 13](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L14)
  Luna's first condition mark was unknown. The second supplies Y
  alongside Haiku's Y. Two other pitches gain N and X respectively.
* On the full evidence 12 pitches still lack a second model. Allowing
  one model settles those 12 as Y. At [pitch 935](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L936)
  both Haiku marks are unknown. Luna's two Y marks count once.

The ID lists identify which decisions to review. The numbers next
to the groups apply only to these commands and these inputs.

## Which provisional citations survive a second reading?

An editor provisionally wrote “One model marked the condition kept.
No known condition mark disagreed.” This is an invented policy.
Use all 950 public pitches. The 20-pitch sample cannot answer this question.

For **017, 020 and 075**, the first readings are identical. `Haiku.real`
is **Y?** and `Luna.real` is **YY**. Read only the second character.
Y means kept, N lost, X no condition seen and ? unknown. Count each
model with a known mark once. Every known mark must agree, even two
from the same model. The editor provisionally accepts one model.
To cite both requires known support from each.

Before looking below, decide what a second Haiku reading would have
to say to **cite both**, **keep only one** or **withdraw the claim of
uncontested support**. Suppose Luna repeats YY. Can another unknown
supply the second model? What if Haiku sees no condition?

<details>
<summary>Reveal the duplicate readings and check all 42 citations</summary>

Keep the first marks and add `duplicate` on the same rewrite. Leave out
`repeat` (a different rewrite), the other rewrites and the panel.

| Pitch | Haiku.real | Luna.real | Haiku.duplicate | Luna.duplicate | Decision |
|---|---|---|---|---|---|
| [020](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L21) | Y? | YY | YY | YY | Cite both |
| [017](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L18) | Y? | YY | Y? | YY | Keep only Luna |
| [075](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L76) | Y? | YY | YN | YY | Withdraw |

On 017 Luna's two Y marks count once. On 075 the N conflicts with Y.
An X would also conflict with Y. Withdraw the **uncontested** wording
without erasing the first citation. The records establish model judgments
only. They cannot establish truth, independence or actual publication.

The first readings supported Y on 411 pitches with one model required
and 369 with two. The 42 in the difference had exactly one Y and one ?.
Choose an ID to open its line in the public CSV. Use the four column
names above to check the marks.

| After the duplicate | Count | Pitch IDs |
|---|---:|---|
| Cite both | 12 | [013](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L14) · [020](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L21) · [088](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L89) · [099](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L100) · [138](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L139) · [180](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L181) · [259](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L260) · [283](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L284) · [460](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L461) · [522](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L523) · [529](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L530) · [730](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L731) |
| Keep one | 12 | [017](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L18) · [063](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L64) · [124](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L125) · [162](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L163) · [222](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L223) · [432](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L433) · [647](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L648) · [748](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L749) · [778](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L779) · [781](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L782) · [851](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L852) · [935](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L936) |
| Withdraw | 18 | [075](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L76) · [094](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L95) · [142](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L143) · [342](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L343) · [433](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L434) · [464](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L465) · [480](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L481) · [492](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L493) · [510](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L511) · [531](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L532) · [543](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L544) · [598](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L599) · [687](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L688) · [731](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L732) · [779](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L780) · [836](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L837) · [859](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L860) · [930](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L931) |

The first two rows match [the two earlier lists](#which-twelve-pitches)
pitch for pitch. The last row appears in neither. With two models required
throughout, those 18 look unresolved both times. The reason changes
from a missing second model to disagreement. On [935](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L936), Luna alone
still supports Y. Exclude [048](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L49) at the start because the known mark was X.

From the checkout root, run the [independent check](../../tests/verify_jury.py)
with Python 3.11 or later. It verifies both full inventories, both thresholds
and the IDs and citations here without installing anything.

```sh
python3 -I -S -B .itl/tests/verify_jury.py
```

If you already saved `once` and `twice` on the full inputs above, challenge
the first answer with the one-model rule to recover all 42. Substitute
any listed ID in the last command to see what the second reading added.

```sh
rule="$(git rev-parse --show-toplevel)/.itl/projects/pelican/questions/condition.json"
itl questions challenge once --with "$rule" --roster
itl questions challenge once --with "$rule" --members 4
itl questions compare once twice --case pitch-075 --upstream
```

</details>

## Which two-model citations need a correction?

“Both models marked the condition kept **on the first reading**” is
accurate for 369 of the 950 pitches. That first reading stands. Before
citing 23 or 508 more broadly, ask two questions. Do the two named models
still support kept without a contrary mark across both readings? Did
both explicitly mark kept **again**?

Read the second character only. Y means kept, N lost, X no explicit
condition seen and ? unknown. Add `duplicate` to `real` on the same
rewrite. Leave out `repeat`, other rewrites and panel decisions.

| What the duplicate adds | Pitches | Example | Haiku.duplicate | Luna.duplicate |
|---|---:|---|---|---|
| Two more Ys | 273 | [001](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L2) | YY | YY |
| Gap without conflict | 10 | [023](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L24) | Y? | YY |
| X without N | 60 | [508](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L509) | YX | YX |
| N without X | 24 | [079](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L80) | YN | YY |
| Both N and X | 2 | [027](../../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L28) | NN | YX |

**283 retain uncontested support.** On 23 Haiku's gap adds neither
another Y nor a contradiction. Only 273 support “both said Y again.”
**Qualify the 86 conflicting cases** when citing both readings. For
example, “On 508 both models marked the condition kept at first. On
rereading, both saw no explicit condition.” Neither marked it lost.
Even four overall yeses can hide a conflict, as they do for 56 of the 86.

The [12 gains from the provisional list](#which-provisional-citations-survive-a-second-reading)
bring 283 to 295. A net drop of 74 hides 12 of the 86 withdrawals.
Pitch 20 joins only as a gain. Pitch 8 starts in the 369 because
Haiku's first `?Y` records a Y on the condition.

From the checkout root, use Python 3.11 or later to list the five
groups or inspect any pitch by number. Try `8`, `pitch-020` or another ID.
The [offline check](../../tests/verify_jury.py)
uses the pinned full table and prints the CSV line and four raw cells.

```sh
python3 -I -S -B .itl/tests/verify_jury.py --citations
python3 -I -S -B .itl/tests/verify_jury.py --citations 508
```

These are model judgments. The counts cannot tell us whether a
condition survived, whether the judgments were independent, what
caused a change or which model to prefer.
