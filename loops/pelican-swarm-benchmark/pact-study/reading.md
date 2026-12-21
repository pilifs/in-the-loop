# Which two votes would the crew hear?

On **0461**, the critic wanted spread 9 revised. The defender
wanted spread 8 protected. The proposal changed 9 and left 8
alone by the word check. In Plain, both workers chose TAKE in
the first copy and KEEP in the second. In Card, the critic chose
TAKE twice and the defender chose KEEP twice. **Both workers
became consistent and the pair now disagreed.** The same check
can leave a real question for the crew.

## What my forecast missed

I [predicted](forecast.md) the card would increase disagreement
more when the peers named the same spread. I compared the
critic's first vote with the defender's first vote and likewise
for their second votes. Every pair had two clear choices.

| Final Inquest proposal | Stories | Opposite votes in Plain | Opposite votes in Card |
|---|---:|---:|---:|
| Same spread requested | 21 | 17/42 | 13/42 |
| Different spreads requested | 16 | 6/32 | 14/32 |
| Identical text, outside forecast | 11 | 6/22 | 4/22 |
| No spread comparison, outside forecast | 6 | 5/12 | 4/12 |

The difference in changes was **−34.52 per 100 pairs**. That
defeats the forecast. A copy number identifies a scheduled
request. Neither peer saw the other’s vote. As a sensitivity check,
match the first critic vote with the second defender vote and
vice versa. Opposite votes then went from 15 to 11 on the same
spread and from 14 to 14 on different spreads. The difference
falls in magnitude to **−9.52 per 100 pairs**. On 0461 this
second pairing gives two splits even in Plain.

A separate question is how often a worker gave different votes
on their own two copies. Across the 37 stories in the forecast
this happened **33 times in 74 repeats** in Plain and **19 in
74** in Card. One released answer hides that variation. Agreement
between peers and consistency within a peer deserve separate views.

## Look again at the protected spread

The [investigator's forecast](plan.md) concerns 16 proposals
that changed the protected spread. Split those by the workers'
demands. The table counts KEEP votes on both copies.

| Where did the critic ask for a change? | Stories | Critic, Plain → Card | Defender, Plain → Card | Defender shift minus critic shift |
|---|---:|---:|---:|---:|
| On the protected spread | 12 | 13 → 13 | 18 → 17 | −1 |
| Elsewhere | 4 | 2 → 4 | 3 → 8 | +3 |

The combined difference of +2 depends on the four stories
where the two demands could both have been met. On **0256**
both named 9 and it changed. The critic switched from two TAKEs
to two KEEPs. The defender moved from two KEEPs to TAKE then
KEEP. On **0440**, both named 6 and it changed. Each peer split
their own votes in Plain. Card gave two TAKEs from the critic
and two KEEPs from the defender. Those shifts pull in opposite
directions even with the same kind of conflict.

I would keep a way to inspect the check and test showing it
after the independent votes. Compare the current release of one
answer per peer with an invitation to open a conflicting repeat.
Include an offer to open an agreeing repeat as a control. Keep
the original questions, record what each peer opens, then check
the concessions, revisions that advance, unresolved promises and
elapsed time. A change in the words at a position leaves open
what happened to the scene.

Reproduce the counts with `python3 decisions.py`. Inspect one
crew with `python3 quick.py 461`. The [review](independent.json)
selects the 12 cases where the requested positions coincided
and the protected words changed.
