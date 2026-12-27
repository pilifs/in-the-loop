# Rechecking provisional Pelican citations

The [editor's exercise](../../.itl/projects/pelican/jury.md#which-provisional-citations-survive-a-second-reading)
starts from agreement by one named model. The [check](../../.itl/tests/verify_jury.py)
reopens the [950 pitches](../../loops/pelican-swarm-benchmark/jury-study/votes.csv)
at the first reading and after the duplicate. Run it from the checkout root.

```sh
python3 -I -S -B .itl/tests/verify_jury.py
```

| Condition marked kept | One model suffices | Both required |
| --- | ---: | ---: |
| First readings | 411 | 369 |
| First and duplicate | 307 | 295 |

The first difference gives 42 provisional citations. Following those same IDs
shows 12 with two models, 12 with one and 18 with a contradiction. The last
18 never qualify under the stricter rule, so looking only for changes from
unresolved to determined misses them.

[Pitch 492](../../loops/pelican-swarm-benchmark/jury-study/votes.csv#L493)
started with Haiku N? and Luna NY. Only the second character counts.
Haiku's duplicate NN and Luna's ?X contradict Luna's first Y. A citation
claiming uncontested support must be withdrawn under either rule.

The comparison groups matched all 42 linked lines. Rotating just Haiku's
duplicate among 17, 20 and 75 in a synthetic copy moved the three decisions
and retained the totals. The normal projector refused that copy. These
checks concern the recorded judgments. No reader trial took place.
