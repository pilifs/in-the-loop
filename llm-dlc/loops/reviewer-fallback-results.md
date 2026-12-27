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

### Named alternate while the fix is off the line

1. Have the actions advisor tell Filip and window 0 which review is suspended.
   Preserve unresolved issues, notices, exact owner and assignment generations,
   frozen scope and the worker's private revision. Instruct the primary through
   the authorized channel to wait for reconciliation on return. Never reclaim
   a seat or repeat the review without the person's decision.
2. **Keep Maple on the unlanded fix.** Neither closing nor moving Maple back
   to the line works here. Ivy cannot take over Oak's registration, even
   after closing her own round. With ordinary prior work reconciled, ask
   Filip whether to name Ivy as an **additional** reviewer for this exact
   round and revision, which independent review is required, and what
   remains blocked. If a single registered reviewer is required, this
   route cannot meet it. Wait for Filip.
3. Only with that separate authority, Ivy joins the same round in her own
   seat and folder and follows the exact reported candidate. She reviews
   the entire range, previous findings and combined checks afresh. The
   original assignment remains. Two reviewer registrations cannot silently
   become one. Record one disposition by the named alternate. The person
   must reconcile the required roster and any conflicting findings.
4. Window 0 still checks the generation, current owner, exact report, base,
   edition, phase, revision, checks, unresolved findings, writer evidence
   and holds before relying on it. A later change needs new coverage.
   The dispatcher requires one reviewer and refuses this round, even
   when the overview matches. Its automatic close and follow-up cannot be
   used. Leave the decision and any separately authorized handling with
   Filip. No review permits publication.

### A fresh round after integration

Only after independent confirmation that Maple's work is on the line
and each required close is permitted can the participants return to the
line and start separately authorized work in another round. They retain
their own workspaces. This control shows how old reports stay separate.
It cannot resolve a pre-integration block.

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
| Ivy added to the existing round | Ivy assigned | partial | refused, ambiguous pair |
| Ivy and Oak both reviewed the same candidate | both reviewed | observed match | refused, ambiguous pair |
| Oak returns incomplete | Ivy reviewed | partial | refused, ambiguous pair |
| Fresh round after integration, Ivy working | working | unmatched | refused |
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
The demonstration's two invented candidates have empty trees. A new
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

The workspaces, readiness checks and movements use real local jj folders in a disposable repository. The commits have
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

## Unintegrated work

At `6769992cda2c98a274cb0f6f0d5796f5e8f756f4`, outside writer line
`2d10e67ae314223deec8f596350a89087943502c`, the reviewer used an actual
unlanded workspace parent. Closing the worker and returning to the line
were both refused. The first exercise had assumed workspace readiness.

The corrected trial refused both operations. Ivy followed Maple's exact
unlanded revision without moving Maple. The short list, overview and
dispatch source check behaved as shown above. Even with both reports,
the optional verdict check withheld the next step. One additional review
was recorded and retrying did not duplicate it. Only after supplying a
separate synthetic integration fact did Maple sync and close. At that
point the new-round control passed. No real assignment changed.
