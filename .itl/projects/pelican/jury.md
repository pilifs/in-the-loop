# Would losing a reader make more cases look settled?

Start anywhere in the checkout with the installed `itl`. Use fresh save names
each time. The portable sample contains the first 20 public jury pitches in
scorecard order. It illustrates disagreements and is too small to estimate
their rate. Keep the printed answer pins separately.

```sh
itl ask pelican/condition --case pitch-002 --save complete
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
itl questions diff pelican/condition two --as corroborated
```

The two Haiku readings at `pitch-001` cannot meet that minimum alone.
With both models present, six cases meet it. The last command prints the
declaration for review. No withdrawal becomes part of the proposed rule.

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

The [check](../../tests/verify_jury.py) uses the [original reader](../../../loops/pelican-swarm-benchmark/jury_card.py)
and its parent scorecard to check every mark, gap and decision. A reader
model is a grouping choice. The [study](../../../loops/pelican-swarm-benchmark/jury.md)
cannot establish statistical independence, provider state or the truth of a
judgment from these public codes. A withdrawal leaves the records intact.
