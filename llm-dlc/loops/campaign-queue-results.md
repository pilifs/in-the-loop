# CAM-04 · campaign queue rehearsal · 27 December 2026

The [queue](../../factory/campaign-queue.md) ran under one invented parent
in the disposable CAM-01 repository. The ownership journal, atomic updates
and recovery reads used ITL Work. The commission, participants, human
rulings, delivery facts and both history providers were stand-ins.
No live authority, branch integration, job, dispatcher or canonical admission
was involved.

## Three pairs and one parent

At `dc4960f47164f62de7ad425aec787645cf809a68`, one manager recorded 41 queue
entries for Q801. The journal had one campaign admission and zero ordinary
delivery commands. The first three required outcomes were layout, chart
and legend. The manager discovered swatch while layout needed a decision.

| Observation | Active / allocated | Reserved for tasks | Working | Review | On branch | Open |
|---|---:|---:|---:|---:|---:|---:|
| Ash blocked on the layout check | 0 / 3 | 1 | 0 | 0 | 0 | 4 |
| Birch delivery uncertain after retry | 0 / 3 | 2 | 0 | 0 | 0 | 4 |
| Birch working on swatch | 1 / 3 | 2 | 1 | 0 | 0 | 4 |
| Swatch reviewed | 1 / 3 | 2 | 0 | 1 | 0 | 4 |
| Swatch accepted | 0 / 3 | 1 | 0 | 0 | 1 | 3 |
| Cedar working on chart | 1 / 3 | 2 | 1 | 0 | 1 | 3 |
| Only legend missing | 0 / 3 | 0 | 0 | 0 | 3 | 1 |
| Ready for consolidation | 0 / 3 | 0 | 0 | 0 | 4 | 0 |

Reopening the queue and repeating Birch's selection returned its original
decision ID and one attempt. Two inspections preserved the journal head.
The layout question stayed pending. No receipt from delivery alone released
the pair.

A review alone and the digest of a swatch receipt under a second campaign,
Q802, both left chart waiting. The current private history had to include
the exact reviewed result. Only after acceptance did Cedar receive chart.
Its recorded prerequisite matched the digest of Birch's result.

An invented ruling retained the layout check. With all three planned tasks
accepted and no pair working, the missing fourth task still prevented
consolidation. Planning, reviewing and accepting legend enabled one finish
decision. CAM-01 moved to consolidation, with all three pairs still allocated.
The context removed its temporary repository and journal.

## Reshaping and recovery

A second disposable exercise split one required outcome across an API
and its documentation. Two teams used round 7 concurrently with disjoint
paths. Both local receipts were present. The original check was still
outstanding. A separate assembly observation with both receipts, the
original criteria, review and check references enabled consolidation.

The [focused checks](../../factory/test_campaign_queue.py) also covered
a lost reply after recording, two simultaneous selections, changes of
manager and input, an unresolved delivery, cancellation and inspection
after all teams were released. The [saved example](../../replays/campaign-queue/made-up-pending.json)
checks the selection and refusals at intermediate steps. See
[the strategy](../regressions/strategies/campaign-queue.json) for the
separate journal and rule checks.

Reconstruction reopened clients over the same journal. There was no
machine restart. The fixture models inclusion as an observed set of
receipt digests or canonical revisions. It does not prove ancestry.
The delivery and integration owners must replace the stand-ins and
rehearse the complete workflow before considering real use.

## Findings after the first handoff

The reviewer reproduced the following cases against
`d088c573bf17d03715086f011285eeba21cc04eb` in the isolated campaign fixture.
The four new guards failed on the original rules in quick run
`d9a646c914724685bc202b3d22e4c301`. They passed together on the repaired
rules in `026c6110e3b345c68af79bbd375b4a13`.

### External settlement

After an external CAM-01 settlement, the task refused even verified withdrawal
and a missing queue marker stopped all progress. Recovery now requires evidence
of withdrawal and explicit reconciliation. This retires the attempt without
settling the old item twice. A separate restoration opens a new marker once.

### Retiring optional groups

A split or combination prevented retirement even for an optional discovery.
Retirement checks the replacements of the named task. The fixture retired an
unused split and recombination together and refused to retire a required part.

### Negative scope rulings

A scope refusal could not end an optional prerequisite with a waiting consumer.
The same edge now stops discretionary retirement but an explicit negative
ruling removes it and reopens the consumer with its original acceptance check.

### Folder refinement

Splitting an API directory between two files failed. Each half can now name a
distinct child path. A similar prefix still fails and a task sharing the entire
folder still waits for both halves.

### Combined check

At `de883de52fe4ea00ec83b8eca5ffe38a7738dd22` the three-pair exercise again
produced the counts above. A separate disposable journal exercised all four
repairs together. Recovery restored the marker and left a reissued item with
its new owner. A negative scope ruling retired a split discovery too broadly,
as described below. Two pairs then took distinct paths in one directory.
Consolidation still required the original check and left no reservation open.

## One part of a discovery

At `8fdb59b03e94d8540c0603a780e558fc336fc2d5`, the reviewer split an
optional discovery in two and rejected the first part. This also retired the
second part. If the second part was already accepted, neither an outside
ruling nor ordinary retirement of the first part could proceed.

Both new checks failed on the handed-off rules in
`ad6262e5adc941b497c002a86e11038f`. In one, the dependent became
selectable before the assembly check. Both passed in
`92f496cef0c44c568a37de868ec845a4`. The new rule follows only
the named replacements and ends a source when its last part goes.

In a disposable journal, a refusal before work began kept the other part
selectable. A second refusal and a manager retirement each succeeded with a
sibling already accepted. Each split still needed its original check over the
surviving receipt. The dependent pinned just that receipt. The campaign
entered consolidation with no outstanding reservations.
