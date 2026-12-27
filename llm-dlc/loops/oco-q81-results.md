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
| matched, withheld at routing | null, null | matched, null |

A present `conclusion` wins, even when it is null or disagrees with
`outcome`. The reader preserves that conflict's canonical value without
judging it. It recognizes the prediction and observation terms used by
[`standing`](../tools/review_findings.py) and an explicit `open`.
Unknown values, withheld evidence, enclosing verdicts and a status alone
cannot supply an answer. The canonical sibling, sides, revision pair and
paths are checked in place. Run-local copies and unreported reviews stay
out. A simulated withdrawal of the selected tree during a read stops it.
The [missing answer](../regressions/esc-285cfe8e936846ffb09d7052e969d74d.json) has its own record.
Its two guards fail on `b179311b833a` and pass on `5d21d30a7f24`.

## Refresh needed later

An edit to the reader alone selects no affected change ID. We tried this in
the real [records engine](../tools/viewer_export/records_engine.py) with a
throwaway store. The first cut was made with the old reader and an invented
review that has only `outcome`.

| Next step with the corrected reader | Stored answers |
|---|---|
| A cycle with nothing new | null, unchanged |
| A checkpoint that changes another review | null, unchanged |
| A full scan (`--full-scan`) | corrected |
| Protected publication, nothing new | null, unchanged |
| Protected publication of an unrelated page | corrected |

**The corrected answers can go out without a separate step.** Once an exporter
runs this reader, `serve` makes a full scan by itself after each
`--full-scan-interval`, one hour by default. On the protected path, the next
publication of any file rereads every change. To hold these rows back, keep the
exporter on the earlier code. We did not check whether one is running.
Otherwise the refresh is one authorized full scan or a fresh snapshot.
No edition was rebuilt or published here.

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

The same test also names the earlier path `01-first` so it sorts before
`again`. In a bounded experiment the reader copied the last matching fix
forward by claim ID in file order. With `again` first the test missed the
mistake. With `01-first` it caught both the missing and the withheld fix
in both reads. The unchanged reader passed in both orders.

The order matters for the answer. The Viewer lets the last review of a claim ID
win, so the earlier answer can stand in for a later one, for example a match in
front of a later difference. In the throwaway store, a full scan put both
reviews back in date order.

### Order repaired

The user decided on 27 December 2026 that each review keeps its introduction date
also when an existing change is refreshed. The reader now always looks the
dates up. On this repository that took 0.8 seconds for an update with changes.

The real update engine ran on an invented repository with a second and a third
review, a later edit, two reviews of the same date, one removed and one added
again. Each update was compared with a full scan of the same commit.

| Reader | Differences in 19 checks |
|---|---|
| `804ed2845e2e` | 14, in order, title and the internal dates |
| with the repair | 0 |

The [new test](../tools/test_viewer_snapshot_evidence.py) fails with the
earlier condition put back. It also noticed five other deliberate faults, each
alone in a throwaway copy. A stored verification date stays, also when it is
earlier than every review. Rows stored before the repair change with the next
update of their change or a full scan. No export ran.

## Another reader of the same field

[`findings`](../tools/review_findings.py) accepts either name in most places.
For a claim that has only a fix side it looks at `conclusion` alone. We gave it
the same invented `Remaining defect` claim twice, with `matched` on the fix.

| Name of the field | Findings |
|---|---|
| `conclusion` | one, `one-side` |
| `outcome` | none |

A reassessment could drop such a finding from the list of candidates. This is
[recorded](../regressions/esc-c312d03379804646bddfa577ac13abc8.json) and not repaired. We did not search the real
reviews for a case.
