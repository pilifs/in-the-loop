# Fix-only findings on reassessment

## Finding lists

For the [recorded omission](../regressions/esc-c312d03379804646bddfa577ac13abc8.json),
the [test](../tools/test_review_findings.py) gives claim `q2` only a fix
side. It predicts a remaining defect and the merge returns the predicted
value. The same answer is recorded under two names. The lists below show
the claim IDs, with `?` for a maintainer question.

| Reader | `conclusion` | `outcome` |
|---|---|---|
| `d495c31a181d` | q6, q5, q2, ?, q8 | q6, q5, ?, q8 |
| Corrected | q6, q5, q2, ?, q8 | q6, q5, q2, ?, q8 |

The new guard failed against the earlier reader and passed after the change.
It compares entire findings, including identity, observation, evidence and
position. An explicit `conclusion` wins even when null. Open and withheld
answers on the fix alone add no finding.

A [bounded comparison](../../lib/tools/experiment.py) varied 12 answers,
two roles, presence of an observation and presence of a parent. The two
field names now agree in all 96 invented cases. All canonical lists stayed
the same. Six reassessed lists gained only `q2`. For `matched`,
`matched on every replayed input` and `observed only`, the finding is
`one-side` with a value and `not-observed` without one. No real review
was examined or changed.
