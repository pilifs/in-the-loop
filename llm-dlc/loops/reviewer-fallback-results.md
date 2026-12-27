# A stopped publication reviewer

**Inactive rehearsal · Q228 · 27 December 2026.** The names, capacity,
approval, assignments and receipts below are invented. Nothing here activates
an alternate, lets a session switch clients or changes publication authority.

## Five checks before a long window

1. Identify the exact blocking repair, worker, primary reviewer and *one named*
   independent alternate on a different eligible provider and capacity pool.
   Verify the alternate has no authorship, schedule conflict, pause or campaign
   reservation. A second window can have the same limit.
2. Confirm the operator permits this provider, data class, cost and reviewer.
   Filip retains the real names and transfer decision. Availability alone
   grants nothing. Waiting is always an option.
3. Ask only for supported evidence the person supplies. Record its provider,
   pool, availability, observation time and expiry. Unknown, stale, future or
   wrong-pool evidence means unknown capacity. Never infer a balance or reset
   from an outage or an idle client. Keep account details out of the record.
4. Save the exact worker and reviewer assignments, current owners and
   generations, original workspace, base, phase, candidate, frozen scope,
   handoff, combined checks and unresolved findings. Identify the person
   checking delivery and the owner of each separate hold.
5. Confirm who will reconcile a stopped review. The actions advisor reports
   the gap to Filip. Only Filip can authorize this transfer. The watcher
   preserves all checks, holds and publication decisions while the review waits.

## Decide whether to wait

| Evidence | What the exercise does |
|---|---|
| Quiet window, timeout, a provider warning, a stop boundary alone or another session reaching quota | Wait. Inspect the [current review evidence](review-continuity-results.md) at a natural break. Age never authorizes replacement. |
| A confirmed stopped assignment with an uncertain offer or receipt | The original sender reconciles delivery with the responsible person. Do not repeat the offer, forward it, collect for another owner or treat an unknown outcome as empty. |
| Filter stop, an absent permission, unclear scope, unsupported provider, private evidence, no eligible alternate, a pause or reserved campaign seat | Keep the affected step blocked for Filip. Never retry a filter stop or switch clients. Preserve unrelated work. |
| A supported and independent alternate, exact consent, reconciled notices and confirmed stop | The person rechecks ownership, the exact grant and range at transfer. They may still wait. |

## Recovery record

**Invented case.** Maple owns the label fix. Oak is the reviewer on North.
Another North window shares the exhausted pool. Willow is an independent
reviewer on West in a separate pool. The invented status at minute 100
reports availability through minute 149. At minute 110 it is current.
At minute 150 or without that source, capacity is unknown. This observation
describes availability only. No amount, reset or right to spend is inferred.

The person confirms Oak has stopped, reconciles the earlier notice, confirms
eligibility, budget and privacy, and separately approves Willow for Oak's
exact seat and candidate. Preserve this record privately with the handoff.

| Field | Trial observation |
|---|---|
| Team, round, phase, scope | album, labels, repair, frozen album edition 1 |
| Worker and reviewer | Maple and Oak. The alternate is Willow. Each assignment ID is derived from its seat, team and round. |
| Base | `da058286cb920f1e6938e05a43263603a91c46f1` |
| First candidate | `2d56f1b94137778a0970725b532c704920a7d10e` |
| Later candidate | `e0218c70076f7176be25e097685f213f2c384896` |
| Transfer | Same registered review folder, assignment ID and role. Oak's owner generation changed from 1 to 2. Willow alone could report. |
| Dispositions | Oak's earlier clear became stale. Willow recorded a label issue. The later candidate required a fresh review of the prior finding, changed range and combined checks. Retrying each write kept one decision. |
| Remaining gates | The final clear allowed the next check only. Writer evidence, integration fault, preview, publication request and holds stayed separate. |

The [existing replacement path](../../factory/pairs.md#reuse-the-same-workspace)
uses the old logical seat, role, team, round and exact active assignment
from its original workspace. Verify the authorized owner and generation
immediately before and after the change. The assignment ID survives replacement.
The join argument alone cannot prove personal consent or fence a change since
the person checked it. Serialize the change with the person. On an intervening
owner, move or ambiguous result, stop and reconcile before another attempt.
The returning primary cannot reclaim the seat. Any later transfer needs a
fresh decision. Treat notice ownership separately and require current delivery
evidence. The replacement cannot inherit the predecessor's pending message.

The alternate reviews the exact frozen edition, full diff and combined result,
prior issues, check receipts and limitations. Preserve unresolved blockers.
A new candidate or changed phase, base, owner, edition, handoff or check record
requires reassessment and fresh coverage. Reconcile an unknown decision by its
original request and predecessor before appending anything. The ordinary
[handoff procedure](../../factory/pairs.md#review-and-handoff) still applies.

## Repeat on invented evidence

```sh
python3 lib/tools/experiment.py -- python3 -m factory.services.reviewer_fallback_lab
```

The [exercise](../../factory/services/reviewer_fallback_lab.py) uses disposable
Git objects, ITL Work, Pairs joins, reports and the [Q164 verdict rehearsal](../../factory/pair-verdicts.md).
It checks unchanged history through preflight, refusal of an incorrect assignment,
old clearance, old-owner writes and changed evidence. There is one active reviewer
and a chain of three distinct decisions. Exact retries append none. Even the
final answer has `authorized=false`.

Workspace discovery and initial readiness are stand-ins. The commits have
empty trees. The combined checks, decision contents, notice reconciliation,
supported status and personal authorization are scenario inputs. The exercise
cannot prove actual merit, remaining quota, delivery to a real replacement or
a live integration. No provider, protected mailbox, deployment or publication
is contacted. [Checklist controls](../../factory/test_reviewer_fallback.py)
vary each missing condition separately.
