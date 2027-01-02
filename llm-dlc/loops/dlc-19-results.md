# Subtracting time spans in one pass (19)

A turn's split takes the spans of one kind of call away from those of another
([`session_costs._minus`](../../build/orchestration/runs/session_costs.py)). At `dc56e90a0a8e952a5621626a32fc37d33b9a8c4e` it went through the second list
again for every span of the first. Both lists are merged and in order, so it now goes through each of them once. The results are the same.

| Made-up spans | Before | After |
| --- | --- | --- |
| 1,000 against 1,000, each inside one of the first | 16.2 ms | 0.15 ms |
| 208 against 24, as many as in the largest turn on record | 0.08 ms | 0.01 ms |

This happens once per turn, so nobody will notice the difference today. It only keeps a much larger turn cheap.

## Checks and stopping point

The old and the new function were compared once, with a script:

- all 262,144 pairs of sets on nine cells
- 100,000 random pairs with decimal fractions, the same to the last digit
- 10,000 whole splits of random turns, the same as JSON

Two tests stay in [the split's tests](../tools/test_turn_split.py). One checks all 4,096 pairs of sets of six seconds against what is left of the
sets themselves. The other counts comparisons for 200 spans against 200, so it doesn't depend on the time a machine takes. The old code needs
60,900 there, and the test allows 4,000.

The implementation is "Subtract time spans in one pass". The quick tests that it reaches pass
(`python3 lib/tools/test_costs.py run --changed`), and so do the replays, lint and guide links. The slower tests that this selection leaves
out haven't been judged. No real session log was read.
