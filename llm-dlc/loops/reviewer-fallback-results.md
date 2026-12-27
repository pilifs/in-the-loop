# A stopped publication reviewer

**Inactive rehearsal · Q228 · 27 December 2026.** The names, capacity,
approval, assignments and receipts below are invented. Nothing here activates
an alternate, lets a session switch clients or changes publication authority.

## Before opening the window

| Fill in | Invented example |
|---|---|
| Blocking repair, owner and exact range | Label counts, Maple, range below |
| Primary, provider and shared limit | Oak, North, North-shared exhausted |
| Independent alternate, provider and separate limit | Ivy, West, West-independent available |
| Evidence source and freshness | Supplied trial status, minute 100, expires at 150 |
| Who can approve the people, range and route | Filip alone |
| What stays blocked | Publication, integration and every existing hold |
| If any check is uncertain | Wait for Filip |

Compare **both** providers and pools. Another window can share the same
outage. No evidence, a stale observation or an unknown pool means unknown
capacity. Confirm independence, provider eligibility, cost, privacy, and
that the person is free of pauses, conflicting assignments and campaign
reservations. Do not inspect accounts or change settings.

## Decide whether to wait

| Evidence | What the exercise does |
|---|---|
| Quiet window, timeout, a provider warning, a stop boundary alone or another session reaching quota | Wait. Inspect the [current review evidence](review-continuity-results.md) at a natural break. Age never authorizes replacement. |
| A confirmed stopped assignment with an uncertain offer or receipt | The original sender reconciles delivery with the responsible person. Do not repeat the offer, forward it, collect for another owner or treat an unknown outcome as empty. |
| Filter stop, an absent permission, unclear scope, unsupported provider, private evidence, no eligible alternate, a pause or reserved campaign seat | Keep the affected step blocked for Filip. Never retry a filter stop or switch clients. Preserve unrelated work. |
| A supported and independent alternate, exact consent, reconciled notices and confirmed stop | The person rechecks ownership, the exact grant and range at transfer. They may still wait. |

## Recovery record

**Invented case.** A provider outage interrupted Oak. Ivy was already
registered on another team. Willow was a fresh session, used in a
separate same-seat control. At minute 110, West's supplied status was
current. Nothing inferred how much quota remained or when it would reset.

### A named alternate with a seat

1. Have the actions advisor tell Filip and window 0 precisely which old review
   is suspended. Keep publication blocked. Preserve the old report, receipt,
   exact assignment, generation, unresolved findings and delivery state.
   Tell the returning primary through the authorized coordination channel to
   wait for reconciliation and never reclaim a seat or start another review.
2. A named alternate cannot adopt Oak's registration, even after closing
   their prior round. Ask Filip for **separate explicit approval** of the new
   round, its worker, reviewer, work edition and exact range. Existing
   commitments, holds, all required reviewers and pauses still apply.
   Reconcile the earlier delivery and workspaces first. Neither a stop
   nor this checklist authorizes a close, move, new start or reuse of a grant.
   If closing or moving the worker with unintegrated work is not allowed,
   keep waiting for Filip. The exercise substitutes initial workspace readiness.
3. Only when independently permitted, finish the necessary prior assignments
   under the ordinary rules. Maple and Ivy use their own seats and registered
   folders for the fresh round. Require a new handoff and an independent
   full-range review including open findings, combined checks and any later
   changes. A late report in the old round counts only there.
4. Immediately before relying on the report, window 0 rechecks owner,
   generations, roster, exact phase, base, candidate, edition, current line,
   combined checks and remaining issues. Compare all evidence again before
   landing. On disagreement, keep the step blocked for Filip. An observed
   match grants no authority. Publication has its own authorization.

### Same-seat continuation control

The [existing replacement path](../../factory/pairs.md#reuse-the-same-workspace)
is for an eligible fresh session in the original registered workspace
when Filip expressly authorizes continuation of that same logical seat.
The assignment ID stays the same. It cannot prove a stopped owner,
consent or generation stability. Serialize the transfer with the person.
Check the owner and generation immediately before and after it. Reconcile
any uncertain result instead of trying again. The new owner must report
working immediately and alert window 0 that the old review no longer counts.
An earlier message does not transfer. Even a fresh report from that new
owner can disagree with the dispatch reader. Keep that route blocked.

| Moment | Short list | Current-owner overview | Dispatch source |
|---|---|---|---|
| Oak reviewed | reviewed | observed match | matches |
| Willow replaced Oak, no progress yet | reviewed | unmatched | matches the old report |
| Willow reports working | working | unmatched | refused |
| Willow reviews | reviewed | observed match | refused |
| Fresh round, Ivy working | working | unmatched | refused |
| Fresh round, Ivy reviewed | reviewed | observed match | matches |

The [Q164 verdict rehearsal](../../factory/pair-verdicts.md) separately
returned stale on replacement. It is inactive. Do not infer how the other
readers behave from it. Oak's ordinary writes failed after replacement,
but a separately authorized return with the same assignment ID changed
the owner **again**, to generation 3. That is why the returning primary
must wait for instructions and the watcher must recheck ownership.

| Field | Trial observation |
|---|---|
| Team, rounds, phase, scope | album, labels then labels-2, repair, frozen album edition 1 |
| Base | `da058286cb920f1e6938e05a43263603a91c46f1` |
| First candidate | `2d56f1b94137778a0970725b532c704920a7d10e` |
| Later candidate | `e0218c70076f7176be25e097685f213f2c384896` |
| Same-seat control | Oak → Willow → Oak, generations 1 → 2 → 3. The replacement required new review, and the return retired it again. |
| Fresh round | Maple and Ivy, only Ivy reviewing. A prior finding and stale combined checks prevented clearance until independently resolved. A repeated decision kept its original receipt. |
| Remaining gates | Integration fault, preview, authorization, publication and holds all separate. |

Keep the [ordinary handoff procedure](../../factory/pairs.md#review-and-handoff).
The landed-assignment shortcut from Q191 cannot finish an unlanded repair.
The demonstration's two unintegrated candidates have empty trees. A new
round for an actual blocked fix is conditional on existing workspace and
writer rules. The test authorizes no exception.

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

## Review corrections

The first reviewed handoff `7b065696d74b923b62fd2f2320e8c3c7c6c8d84f` was outside
the writer line `8535618d73943efcf8cbc4837271e8854f13982e` when the reviewer
reported four failures. A former owner could replace the session again.
An already registered alternate could not adopt the old seat. The short
list and dispatch source check still saw the earlier review after replacement.
The latter refused the new review. Finally the checklist compared only one
literal provider and pool. These are gaps in the exercise and its instructions.
No enforcement change is part of this review.

The corrected run used all three readers on actual disposable journal
events. It rejected the other seat both before and after closure and a
new session in the wrong folder. Four separate reconstructions checked
why the checklist must compare generations, keep the seat registration
after close, refuse a stale short report and compare a shared provider
other than North. The weaker answers were respectively current, continue
in the old seat, matching and independent. All four corrected answers
withheld those conclusions.
