# Recorded answers on reassessment (Q81)

## Which answer survives

The [assessment writer](../tools/project_assessment.py) copies each side's
`conclusion` to `outcome`. In the [second review of Guava #8882](../../verification/projects/google/guava/8882/9d7e29c251d8ad9ae0401a5b21f795409661c99c-616f95b51edc6814c33d2d9e465049bd605f9327/assessments/routing-1/review.json),
`q1` has `outcome` set to `matched` on both sides. On `b179311b833a`
the [shared reader](../tools/viewer_export/readers.py) returned two nulls.
Reading that document in isolation now returns two matches. This check
measures one review. It gives no new count of affected changes or visitors.

The [tests](../tools/test_viewer_snapshot_evidence.py) compare the snapshot
and the affected-change read separately with rows written from invented
inputs. Each later review repeats the earlier claim ID on different revisions.

| Later parent and fix outcomes | Earlier reader | Corrected reader |
|---|---|---|
| matched, matched | null, null | matched, matched |
| matched, open | null, null | matched, open |
| matched, fix absent | null, fix absent | matched, fix absent |

A present `conclusion` wins, even when it is null or disagrees with
`outcome`. The reader preserves that conflict's canonical value without
judging it. It recognizes the prediction and observation terms used by
[`standing`](../tools/review_findings.py) and an explicit `open`.
Unknown values, withheld evidence, enclosing verdicts and a status alone
cannot supply an answer. The canonical sibling, sides, revision pair and
paths are checked in place. Run-local copies and unreported reviews stay
out. A simulated withdrawal of the selected tree during a read stops it.

## Refresh needed later

An edit to the reader alone selects no affected change ID. An incremental
cycle with no other trigger leaves the stored nulls in place. With the
corrected reader, a later authorized **full records reconciliation**
(`--full-scan`) or a fresh snapshot from approved inputs rereads those
reviews. The tests used the [incremental reader's](../tools/viewer_export/records_engine.py)
path selection and stored dates in memory. No edition was rebuilt or published.

## Review order

Before the change, on `b179311b833a`, two invented reviews of one change
had the same claim ID and different revisions. The path `first` was
introduced on 1 December, `again` on 2 December. Each summary was the
name of its path. Both readers kept the verification date of 1 December.

| Read | Review order | Title |
|---|---|---|
| Snapshot using introduction dates | first, again | again |
| Affected change with a stored verification date | again, first | first |

The [ordering difference](../regressions/esc-32b96e4b6b3d4820b95ed5f0f2d0555f.json)
predates the answer repair. When all requested change IDs already have
dates, the reader skips the lookup that supplies the review sort keys too.
The repair leaves that behavior alone.
