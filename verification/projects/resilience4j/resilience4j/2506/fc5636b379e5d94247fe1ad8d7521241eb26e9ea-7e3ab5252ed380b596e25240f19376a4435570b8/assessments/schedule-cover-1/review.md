# Proof Workflow review

Does a single permit remain owned exactly once through every registered overlap of cancellation and release, and does the same explorer distinguish a lost return?

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `X4.18` · Both pins lack permit recovery when the synchronous call throws. The first caller catches the identical listener exception. Count is 0, the second call throws BulkheadFullException, and the events are [P,R]. Both revisions returned `first=IllegalStateException sameException=true available=0 second=BulkheadFullException events=P,R | start[available=1 events=] first->threw(IllegalStateException,the listener's own)[available=0 events=P] second->threw(BulkheadFullException…`. [Claim](#remaining-defect--x418) · [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json) · candidate [`RC-745718cc5b`](../../../../../../../review-candidates.md#rc-745718cc5b)

**Registered as a defect, and observed on one revision only — 6.** Nothing says yet what the other revision does.

- `X4.8` · Async entry absent on parent. Fix lacks handoff on return from this failed notification. H catches the identical exception, W1 is still pending with one idle permit, events [F]. The parent `fc5636b379e5` was not observed. The merge `7e3ab5252ed3` returned `sameException=true W1=pending available=1 events=F | queued[W1=pending available=0 events=] onComplete->threw(IllegalStateException,the listener's own)[W1=pending available=1 events=F] withdraw(W1)->true[W1=cancelled available=1 events=F]`. [Claim](#remaining-defect--x48) · [Parent evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json) · [Fix-side evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json) · candidate [`RC-83929cfb7c`](../../../../../../../review-candidates.md#rc-83929cfb7c)
- `X4.9` · Async entry absent on parent. Fix fails to preserve available capacity when acquisition throws before giving the caller a future. First call throws that same object, leaves 0 and gives no future. Second gives a future whose join() has BulkheadFullException as cause. Events [P,R]. The parent `fc5636b379e5` was not observed. The merge `7e3ab5252ed3` returned `sameException=true first=no-future available=0 second=BulkheadFullException events=P,R | start[available=1 events=] first->threw(IllegalStateException,the listener's own)[available=0 events=P] second->future(rejected(BulkheadFullException))…`. [Claim](#remaining-defect--x49) · [Parent evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json) · [Fix-side evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json) · candidate [`RC-65a17b2ac7`](../../../../../../../review-candidates.md#rc-65a17b2ac7)
- `X4.10` · Async entry absent on parent. Fix fails to propagate the listener’s original exception as the thrown object. H catches a distinct IllegalArgumentException caused by the retained exception. Both futures succeed, the X4.5 callback trace holds, and cleanup restores 1. The parent `fc5636b379e5` was not observed. The merge `7e3ab5252ed3` returned `release=IllegalArgumentException sameException=false W1=granted W2=granted trace=P,enter,exit,P,W2-success available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalArgumentExceptio…`. [Claim](#remaining-defect--x410) · [Parent evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json) · [Fix-side evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json) · candidate [`RC-79823b344c`](../../../../../../../review-candidates.md#rc-79823b344c)
- `X4.12` · Async entry absent on parent. Fix lacks progress on a subsequent grant after the duplicate listener failure. W3 remains pending beside one idle permit after H2’s release. W4 then stays pending too. Both withdrawals succeed and count stays 1. The parent `fc5636b379e5` was not observed. The merge `7e3ab5252ed3` returned `first-release=IllegalArgumentException W3=pending available=1 W4=pending settled-available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalArgumentException:Self-suppression not per…`. [Claim](#remaining-defect--x412) · [Parent evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json) · [Fix-side evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json) · candidate [`RC-bc70cd3077`](../../../../../../../review-candidates.md#rc-bc70cd3077)
- `X4.14` · Async entry absent on parent. Fix lacks grant progress after one listener Error. H catches that exact error, W1 succeeds, W2 remains pending through W1’s return, with one idle permit and [P]. The parent `fc5636b379e5` was not observed. The merge `7e3ab5252ed3` returned `release=AssertionError sameError=true W1=granted W2=pending,pending available=0,1 events=P | queued[W1=pending W2=pending available=0 events=] release->threw(AssertionError,the listener's own)[W1=granted W2=pending available=0 events=P] ret…`. [Claim](#remaining-defect--x414) · [Parent evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json) · [Fix-side evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json) · candidate [`RC-ea0258ec86`](../../../../../../../review-candidates.md#rc-ea0258ec86)
- `X4.15` · Async entry absent on parent. Fix lacks withdrawal of the second caller’s request when its call throws. That caller gets its own listener’s exception and no future. W1 succeeds. Its return delivers a second P, leaves 0 available, and no retained future owns a permit. Events [F,P,P]. The parent `fc5636b379e5` was not observed. The merge `7e3ab5252ed3` returned `second-call=IllegalStateException future=none available=0,0 owners-after-W1-returns=none events=F,P,P | queued[W1=pending available=0 events=] onComplete->threw(IllegalStateException,the listener's own)[W1=pending available=1 events=F] seco…`. [Claim](#remaining-defect--x415) · [Parent evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json) · [Fix-side evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json) · candidate [`RC-2ed4dfe906`](../../../../../../../review-candidates.md#rc-2ed4dfe906)

[Previous assessment](../../review.md)

**Primary intent — open on the parent; the property holds on the merge.** Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller.

| Subject | Registered method |
|---|---|
| shipped-runtime | controlled-schedule |
| documentation | pinned-source |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 2** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-resilience4j-2506-5b07519d9213-brief`), 2026-12-09T01:13:33Z: Registers the three schedule-cover questions before any job of this reassessment: schedule-cover.json names the scenario of X4.6 (OnePermitOwnedOnceByCancelAndRelease, two actors), of X4.19 (OnePermitOwnedOnceByCancelReleaseAndExpiry, three actors) and of X4.20 (OnePermitOwnedOnceWithInlineReturn, two actors) by source digest, with the allowed observations and the fix-only prediction the plan already held and a run limit for each, and the route pins it (route.scheduleCover). The route's asset and the source fixture's path move from the sealed first review's folder to this assessment's own public/, which holds byte-for-byte copies of the caller, its seventeen histories, the runtime manifest and the fixture. The plan also says how the scenarios were shaped (logical time: a JDK scheduler that makes no thread in the bulkhead's scheduler field), what the job step reads from the run records, that all three rows are expected to stop unfinished at their run limits with only allowed observations (from probes on cached archives, not evidence), and registers three diagnostics that are no rows: the unshaped state on the bulkhead's own scheduler, the lost-return control X4.7 on the diagnostic class, and the explorations again with the controller of this case's proposal. Why: Round 2 requires the scenario, its digest, the allowed observations and the prediction to be registered before the job that explores, and the first review's folder is sealed. The probes showed that the explorer as landed admits the three scenarios once no scheduler worker lives, and that its search cannot end within a bound this job can keep, because the controller reports the fields of the bulkhead's lambda classes without their object; so the expected measurement and the run limits are registered beside the property's prediction, which is unchanged. What the state looks like to the explorer with nothing shaped, whether the same explorer shows the lost return on the diagnostic class, and what the search does with those fields resolved are asked as separate, labelled diagnostics so that none can be mistaken for a row. Changes: check, observation. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`pr-resilience4j-2506-5b07519d9213-brief`), 2026-12-09T02:19:33Z: Adds to the plan's account of prior work that job 20261208-181125-pr-resilience4j-2506-review-b556d961 ran under revision 1 and passed, and that its rows could not be published because the job step left X4.7's finite row beside the open row that was to replace it. Nothing else changes: the claims, their predictions and controls, the three schedule-cover questions, their run limits, the diagnostics, the route and the fixture are as revision 1 registered them. Why: The publisher reads every passed attempt made under the plan in force, and the first job's execution holds two rows for X4.7 on the fix that disagree, so no review could be published while that job counted as an attempt under the plan in force. The fault is in the case's own job step and not in a measurement: this is the one corrected attempt the round allows for a harness failure. With the revision on record the first job is listed as an attempt under revision 1 and graded against it, and the corrected step runs as a second job under revision 2. Changes: other. [Record](plan-revisions/2.json)

## Maintainer input

- Can the explorer admit the positive-wait starting state and check all registered schedules before the budget expires? The real scheduler may start a worker that is not one of the registered actors.
- Will it produce the dropped-return witness using the same domain and oracle?
- What isolation does the public API intend when a user's event listener throws outside the drain? The finite observations are already recorded.

**Parent `fc5636b379e5`.** Open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller.

**Landed revision `7e3ab5252ed3`.** The original JVM observation was `{"return": "cancel=true W1=cancelled W2=granted available=0,1 events=P | queued[W1=pending W2=pending available=0 events=] cancel->true[W1=cancelled W2=pending available=0 events=] release[W1=cancelled W2=granted available=0 events=P] return(W2)[W1=cancelled W2=granted available=1 events=P]"}`.

[Landed comparison](https://github.com/resilience4j/resilience4j/compare/fc5636b379e5d94247fe1ad8d7521241eb26e9ea...7e3ab5252ed380b596e25240f19376a4435570b8) · [Submitted PR](https://github.com/resilience4j/resilience4j/pull/2506) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · X4.1

Parent lacks a cancellable pending acquisition. Fix returns true from cancel. W1 is cancelled, W2 alone joins with null at availability 0, and its return restores 1. Events [P].

Finish W1.cancel(false) before H calls releasePermission(). Then return each successful waiter's permit in enqueue order.

A withdrawn request owns nothing. W2 is the first eligible waiter for H’s one credit.

Falsifier — W1 succeeds, cancellation emits R, W2 stays pending after release, or the final credit is missing.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "cancel=true W1=cancelled W2=granted available=0,1 events=P | queued[W1=pending W2=pending available=0 events=] cancel->true[W1=cancelled W2=pending available=0 events=] release[W1=cancelled W2=granted available=0 events=P] return(W2)[W1=cancelled W2=granted available=1 events=P]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Variation · X4.2

Async entry absent on parent. Fix grants W1, cancel returns false, and W2 stays pending at 0. W1’s return grants W2 at 0. W2’s return restores 1. Events [P,P], first W1 then W2.

Reverse only the order of the same two calls. H finishes releasing before W1 calls cancel(false). Keep enqueues, deadline, recorders, reads and owner-only cleanup identical.

FIFO identifies the owner before cancellation. An unsuccessful cancellation leaves its grant with W1.

Falsifier — W2 receives the first grant, W1 cancels successfully, or W2 succeeds before W1’s return.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "cancel=false W1=granted W2=pending,granted available=0,0,1 events=P,P | queued[W1=pending W2=pending available=0 events=] release[W1=granted W2=pending available=0 events=P] cancel->false[W1=granted W2=pending available=0 events=P] return(W1)[W1=granted W2=granted available=0 events=P,P] return(W2)[W1=granted W2=granted available=1 events=P,P]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Control · X4.3

Both pins return normally, with capacities [1,0,1,0,1] and events [P,P].

Start idle. Attach recorders first. Read capacity, then read after each call of acquirePermission(), releasePermission(), acquirePermission(), releasePermission().

The second acquisition spends the same single credit restored by the first return.

Falsifier — Either acquisition fails, a read differs, or a return of unused permission emits an event.

Independent control — X4.3

- **parent** · finite original JVM · matched. {"return": "available=1,0,1,0,1 events=P,P | start[available=1 events=] acquire[available=0 events=P] release[available=1 events=P] acquire[available=0 events=P,P] release[available=1 events=P,P]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)
- **fix** · finite original JVM · matched. {"return": "available=1,0,1,0,1 events=P,P | start[available=1 events=] acquire[available=0 events=P] release[available=1 events=P] acquire[available=0 events=P,P] release[available=1 events=P,P]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Challenge · X4.4

Async entry absent on parent. On the fix grant and cancellation give the X4.2 and X4.1 outcomes. If expiry wins, cancel is false, W1’s join() throws CompletionException with BulkheadFullException as cause, W2 succeeds at 0 and returns to 1. Expiry completed first gives [R,P]. Overlap permits the two ordered traces specified below.

Add W1’s actual timeout runnable as actor T at its logical deadline. Gate W2’s expiry through cleanup. Reuse the six serial and overlapping schedules of the finite caller.

Expiry rejects only W1. Read its exception and W2’s grant independently of event delivery.

Falsifier — A cancelled W1 is rejected, an expired W1 owns the credit, either terminal event is missing, or cleanup leaves available ≠ 1.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "expiry, cancel, release: queued[W1=pending W2=pending available=0 events=];T:expiry(scheduled task)[W1=rejected(BulkheadFullException) W2=pending available=0 events=R];C:cancel->false[W1=rejected(BulkheadFullException) W2=pending available=0 events=R];H:release[W1=rejected(BulkheadFullException) W2=granted available=0 events=R,P];drained[owners=W2 available=0];return(W2)[W1=rejected(BulkheadFullException) W2=granted available=1 events=R,P];end[owners=none available=1] || cancel, expiry, release: queued[W1=pending W2=pending available=0 events=];C:cancel->true[W1=cancelled W2=pending available=0 events=];T:expiry(cancelled task: no action)[W1=cancelled W2=pending available=0 events=];H:release[W1=cancelled W2=granted available=0 events=P];drained[owners=W2 available=0];return(W2)[W1=cancelled W2=granted available=1 events=P];end[owners=none available=1] || release, expiry, cancel: queued[W1=pending W2=pending available=0 events=];H:release[W1=granted W2=pending available=0 events=P];T:expiry(cancelled task: no action)[W1=granted W2=pending available=0 events=P];C:cancel->false[W1=granted W2=pending available=0 events=P];drained[owners=W1 available=0];return(W1)[W1=granted W2=granted available=0 events=P,P];return(W2)[W1=granted W2=granted available=1 events=P,P];end[owners=none available=1] || expiry decided, then cancel and release, then expiry completes: queued[W1=pending W2=pending available=0 events=];T:at completeExceptionally(W1) in the timeout action[state=EXPIRED queued=W1,W2 permits=0];C:cancel->false[W1=pending W2=pending available=0 events=];H:release[W1=pending W2=granted available=0 events=P];T:expiry(scheduled task)[W1=rejected(BulkheadFullException) W2=granted available=0 events=P,R];drained[owners=W2 available=0];return(W2)[W1=rejected(BulkheadFullException) W2=granted available=1 events=P,R];end[owners=none available=1] || release polled W1, then expiry and cancel, then release resumes: queued[W1=pending W2=pending available=0 events=];H:at tryGrant(W1) in the drain of releasePermission[state=PENDING queued=W2 permits=0];T:expiry(scheduled task)[W1=rejected(BulkheadFullException) W2=pending available=0 events=R];C:cancel->false[W1=rejected(BulkheadFullException) W2=pending available=0 events=R];H:release[W1=rejected(BulkheadFullException) W2=granted available=0 events=R,P];drained[owners=W2 available=0];return(W2)[W1=rejected(BulkheadFullException) W2=granted available=1 events=R,P];end[owners=none available=1] || cancel decided, then expiry and release, then cancel completes: queued[W1=pending W2=pending available=0 events=];C:at super.cancel(W1)[state=CANCELLED queued=W1,W2 permits=0];T:expiry(scheduled task)[W1=pending W2=pending available=0 events=];H:release[W1=pending W2=granted available=0 events=P];C:cancel->true[W1=cancelled W2=granted available=0 events=P];drained[owners=W2 available=0];return(W2)[W1=cancelled W2=granted available=1 events=P];end[owners=none available=1]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Challenge · X4.5

Async entry absent on parent. Fix yields [P,enter,exit,P,W2-success]. At exit W2 is pending with 1 available. After H returns, both joins yield null, cancel is false, W2 holds at 0 and its return restores 1.

In X4.2 install W1.thenRun to log enter, return its grant, sample W2 and availability, then log exit. W2’s inline continuation logs success. H releases, then W1 cancels, then W2 returns its grant.

W1 receives P before its callback. Its nested release is folded into the outer drain, which grants W2 after the callback finishes.

Falsifier — W2 succeeds inside the W1 callback, a marker repeats, cancellation wins, or either checkpoint differs.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "trace=P,enter,exit,P,W2-success cancel=false available=0,1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->returned[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] cancel->false[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] return(W2)[W1=granted W2=granted available=1 trace=P,enter,exit,P,W2-success]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Formal obligation · X4.6

Async entry absent on parent. On the original fix every completed schedule has exactly one W1 decision and follows the entire X4.1 or X4.2 branch, including FIFO and cleanup. At each quiescent read, available plus successful holdings still outstanding equals 1.

From the held one-permit state with W1 then W2 pending, let H return its permission and C cancel W1, one call per actor. Explore inside both calls under SC, with expiry outside the interval.

Count owners from the two future results and their returns, independently of the public metric. Check both ordered controls and the lost-return control X4.7.

Falsifier — An original execution strands or duplicates a permit, grants W2 out of turn, gives two W1 decisions or emits a different trace. Incomplete coverage leaves the universal claim open.

Independent control — X4.7

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · open · open. The exploration stopped short: 600 runs made and a further order still asked for. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/schedule-cover/X4.6/fix/receipt.json)

### Control · X4.7

Async entry absent on parent. On the original fix W1 is cancelled, W2 succeeds, events [P], availability 0 then 1 on W2’s return. In the diagnostic build W1 is cancelled, W2 stays pending, events [], and availability is 0 with no owner.

Let H reserve a permit and poll W1. Complete C’s cancellation before the grant decision. Compare the original with a separately identified diagnostic build omitting the return of that reservation after a lost grant.

A reserved credit belongs to nobody when its queued recipient withdraws. The other future and the owner count reveal whether that credit was returned.

Falsifier — The gated original strands W2, or the same explorer cannot distinguish the diagnostic lost permit. Record a missed window as unmeasured.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · open · open. No row for original archives alone. X4.7 compares the original class with two recompilations of the fix's source, and the caller's observation holds the three in one line; that line is kept whole in `runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/lost-return-finite.json`. What the explorer makes of the lost return (X4.6's scenario on the diagnostic class, and one directed schedule on the three subjects) is in `runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/schedule-diagnostics.json` and in `repaired-attempt.json`; X4.6's row is the original's side of it. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/lost-return-finite.json)

### Remaining defect · X4.8

Async entry absent on parent. Fix lacks handoff on return from this failed notification. H catches the identical exception, W1 is still pending with one idle permit, events [F].

With H holding and only W1 queued, attach a finished listener that logs F and throws a retained IllegalStateException. H calls onComplete(). Read before another drain or deadline.

H has finished real work and returned the only credit. W1 is already eligible for it.

Falsifier — W1 has acquired at the catch, the count differs from 1 or another event or failure appears.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "sameException=true W1=pending available=1 events=F | queued[W1=pending available=0 events=] onComplete->threw(IllegalStateException,the listener's own)[W1=pending available=1 events=F] withdraw(W1)->true[W1=cancelled available=1 events=F]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Remaining defect · X4.9

Async entry absent on parent. Fix fails to preserve available capacity when acquisition throws before giving the caller a future. First call throws that same object, leaves 0 and gives no future. Second gives a future whose join() has BulkheadFullException as cause. Events [P,R].

Start idle with zero wait. The P listener logs then throws a retained IllegalStateException. Call acquirePermissionAsync() twice and sample availability after the first call.

A caller can release only a grant it received. A second zero-wait acquisition independently tests the credit.

Falsifier — The first call hands out a future, capacity recovers, or the second call obtains the credit.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "sameException=true first=no-future available=0 second=BulkheadFullException events=P,R | start[available=1 events=] first->threw(IllegalStateException,the listener's own)[available=0 events=P] second->future(rejected(BulkheadFullException))[available=0 events=P,R]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Remaining defect · X4.10

Async entry absent on parent. Fix fails to propagate the listener’s original exception as the thrown object. H catches a distinct IllegalArgumentException caused by the retained exception. Both futures succeed, the X4.5 callback trace holds, and cleanup restores 1.

Use X4.5’s two queued futures and inline continuations. The P listener logs and throws the same retained IllegalStateException on both grants. Catch H’s release failure, then return W2’s credit.

Java forbids adding an exception to itself as suppressed. Each grant still completes its future in a finally block.

Falsifier — H catches the original exception, either future lacks its grant, or the callback trace or final count changes.

Independent control — X4.11

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "release=IllegalArgumentException sameException=false W1=granted W2=granted trace=P,enter,exit,P,W2-success available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalArgumentException:Self-suppression not permitted,cause=the listener's own)[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] return(W2)[W1=granted W2=granted available=1 trace=P,enter,exit,P,W2-success]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Control · X4.11

Async entry absent on parent. Fix throws the identical IllegalStateException to H after both futures succeed. The X4.5 callback trace and final capacity 1 are preserved.

Repeat X4.10 with the same listener and exception object. Throw only on the first grant.

One failure needs no suppression. Exception identity tests the difference independently of grant completion.

Falsifier — H returns normally, catches a different object, or either grant, its order or the final credit is lost.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "release=IllegalStateException sameException=true W1=granted W2=granted trace=P,enter,exit,P,W2-success available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalStateException,the listener's own)[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] return(W2)[W1=granted W2=granted available=1 trace=P,enter,exit,P,W2-success]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Remaining defect · X4.12

Async entry absent on parent. Fix lacks progress on a subsequent grant after the duplicate listener failure. W3 remains pending beside one idle permit after H2’s release. W4 then stays pending too. Both withdrawals succeed and count stays 1.

After X4.10 and W2’s return, let H2 acquire, enqueue W3, release H2, then enqueue W4. The listener now always returns. Sample before withdrawing pending requests.

H2 restored usable capacity. The self-suppression exception can leave the active-drain count set, so even a later, independent release can miss W3.

Falsifier — W3 receives H2’s credit, W4 is granted, or the count is different from 1 while both wait.

Independent control — X4.13

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "first-release=IllegalArgumentException W3=pending available=1 W4=pending settled-available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalArgumentException:Self-suppression not permitted,cause=the listener's own)[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] return(W2)[W1=granted W2=granted available=1 trace=P,enter,exit,P,W2-success] H2:acquire[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success,P] W3 queued[W1=granted W2=granted W3=pending available=0 trace=P,enter,exit,P,W2-success,P] H2:release->returned[W1=granted W2=granted W3=pending available=1 trace=P,enter,exit,P,W2-success,P] W4 queued[W1=granted W2=granted W3=pending W4=pending available=1 trace=P,enter,exit,P,W2-success,P] withdraw(W3)->true[W1=granted W2=granted W3=cancelled W4=pending available=1 trace=P,enter,exit,P,W2-success,P] withdraw(W4)->true[W1=granted W2=granted W3=cancelled W4=cancelled available=1 trace=P,enter,exit,P,W2-success,P]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Control · X4.13

Async entry absent on parent. Fix grants W3 on H2’s return. W4 is pending until W3 returns, then W4 succeeds. W4’s return restores 1.

Append X4.12’s H2, W3, W4 calls to X4.11, where only the first P callback threw. Release each success once.

The first drain can finish its bookkeeping before propagating a single exception. Subsequent calls use the same FIFO rule.

Falsifier — Either later future is stranded, their grant order changes, or capacity fails to recover.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "first-release=IllegalStateException W3=granted available=0 W4=pending settled-available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalStateException,the listener's own)[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] return(W2)[W1=granted W2=granted available=1 trace=P,enter,exit,P,W2-success] H2:acquire[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success,P] W3 queued[W1=granted W2=granted W3=pending available=0 trace=P,enter,exit,P,W2-success,P] H2:release->returned[W1=granted W2=granted W3=granted available=0 trace=P,enter,exit,P,W2-success,P,P] W4 queued[W1=granted W2=granted W3=granted W4=pending available=0 trace=P,enter,exit,P,W2-success,P,P] return(W3)[W1=granted W2=granted W3=granted W4=granted available=0 trace=P,enter,exit,P,W2-success,P,P,P] return(W4)[W1=granted W2=granted W3=granted W4=granted available=1 trace=P,enter,exit,P,W2-success,P,P,P]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Remaining defect · X4.14

Async entry absent on parent. Fix lacks grant progress after one listener Error. H catches that exact error, W1 succeeds, W2 remains pending through W1’s return, with one idle permit and [P].

Queue W1 then W2 behind H. The P listener logs and throws one retained AssertionError on W1’s grant. Catch H’s releasePermission() failure, return W1’s credit, and read W2 before withdrawing it.

Completing W1 in finally gives it a credit to return. The drain catches RuntimeException, so the Error can bypass its bookkeeping on the way out.

Falsifier — W1 fails to acquire, W2 is granted when that credit returns, or H receives a different failure.

Independent control — X4.11

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "release=AssertionError sameError=true W1=granted W2=pending,pending available=0,1 events=P | queued[W1=pending W2=pending available=0 events=] release->threw(AssertionError,the listener's own)[W1=granted W2=pending available=0 events=P] return(W1)[W1=granted W2=pending available=1 events=P] withdraw(W2)->true[W1=granted W2=cancelled available=1 events=P]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Remaining defect · X4.15

Async entry absent on parent. Fix lacks withdrawal of the second caller’s request when its call throws. That caller gets its own listener’s exception and no future. W1 succeeds. Its return delivers a second P, leaves 0 available, and no retained future owns a permit. Events [F,P,P].

From X4.8’s idle permit beside pending W1, call acquirePermissionAsync() with a P listener that throws once on W1’s grant. Read the second caller’s return or exception, then return W1’s grant.

The second call queues its request before it drains W1. Its exception prevents the requester obtaining a handle. Count grant events separately from retained owners.

Falsifier — The second call returns its future, no second P arrives, or W1’s return restores availability to 1.

Independent control — X4.16

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "second-call=IllegalStateException future=none available=0,0 owners-after-W1-returns=none events=F,P,P | queued[W1=pending available=0 events=] onComplete->threw(IllegalStateException,the listener's own)[W1=pending available=1 events=F] second-call->threw(IllegalStateException,the listener's own)[W1=granted available=0 events=F,P] return(W1)[W1=granted available=0 events=F,P,P]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Control · X4.16

Async entry absent on parent. Fix gives caller two its pending W2 handle, while W1 gets the idle credit. W1’s return grants W2. Returning W2 restores 1. Events [F,P,P].

Repeat X4.15 with the same finished-listener failure and a P listener that always returns. Release W2 after it succeeds.

The second requester can now account for and return the credit seen in the event stream.

Falsifier — Caller two throws, receives a settled W2 while W1 holds, or either owner’s return has a different effect.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · finite original JVM · matched. {"return": "second-call=returned future=W2 available=0,0 owners-after-W1-returns=W2 events=F,P,P | queued[W1=pending available=0 events=] onComplete->threw(IllegalStateException,the listener's own)[W1=pending available=1 events=F] second-call->future[W1=granted W2=pending available=0 events=F,P] return(W1)[W1=granted W2=granted available=0 events=F,P,P] return(W2)[W1=granted W2=granted available=1 events=F,P,P]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Caller consequence · X4.17

Parent caller uses acquirePermission() and is TIMED_WAITING in tryEnterBulkhead. Fix returns from acquirePermissionAsync() with a pending future while H holds. After release the parent caller returns and the fix future joins with null. Both give [0,0,1] and [P].

With H holding, have a second thread call the acquisition available on its pin. While H still holds, read thread state and stack or its returned future. Then H releases and the second caller returns its credit.

A positive waiting stack on the parent and an actually returned future on the fix distinguish a parked thread from queued work.

Falsifier — The parent returns while H holds, the fix caller is parked in acquisition, or the post-release grant or count differs.

Independent control — X4.3

- **parent** · finite original JVM · matched. {"return": "async-entry=absent wait=acquirePermission caller-while-held=TIMED_WAITING(in SemaphoreBulkhead.tryEnterBulkhead) after-release=caller-returned available=0,0,1 events=P | while-held[available=0 events=] after-release[available=0 events=P] second-caller-returns-permit[available=1 events=P]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)
- **fix** · finite original JVM · matched. {"return": "async-entry=present wait=acquirePermissionAsync caller-while-held=returned(future=pending) after-release=future-granted available=0,0,1 events=P | while-held[available=0 events=] after-release[available=0 events=P] second-caller-returns-permit[available=1 events=P]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Remaining defect · X4.18

Both pins lack permit recovery when the synchronous call throws. The first caller catches the identical listener exception. Count is 0, the second call throws BulkheadFullException, and the events are [P,R].

Use X4.9’s idle one-permit, zero-wait fixture and throwing P listener. Call the synchronous acquirePermission() twice on each pin.

The second caller independently tests whether the first unsuccessful call left a usable slot. The synchronous code acquires before publishing P on both pins.

Falsifier — Either side reports 1, permits the second caller, or gives a different exception identity or event sequence.

Independent control — X4.3

- **parent** · finite original JVM · matched. {"return": "first=IllegalStateException sameException=true available=0 second=BulkheadFullException events=P,R | start[available=1 events=] first->threw(IllegalStateException,the listener's own)[available=0 events=P] second->threw(BulkheadFullException)[available=0 events=P,R]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=IllegalStateException sameException=true available=0 second=BulkheadFullException events=P,R | start[available=1 events=] first->threw(IllegalStateException,the listener's own)[available=0 events=P] second->threw(BulkheadFullException)[available=0 events=P,R]"} [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/observations.json)

### Formal obligation · X4.19

Async entry absent on parent. Every original-fix terminal satisfies X4.1, X4.2 or the expiry branch of X4.4. Only one decision settles W1, all successful owners return once and end at 1.

Explore H’s release, C’s cancellation and the real scheduled W1 timeout T as three actors from X4.4’s state. W2’s expiry is held beyond cleanup.

Three distinct terminal results can be identified directly by join(), the cancellation result and the event trace. The six earlier gated histories exercise the boundary orders.

Falsifier — An extra grant or rejection, missing credit, blocked terminal, or expiry that still leaves W1 eligible.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · open · open. The exploration stopped short: 200 runs made and a further order still asked for. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/schedule-cover/X4.19/fix/receipt.json)

### Formal obligation · X4.20

Async entry absent on parent. On the original fix cancel-first gives [P,W2-success] and no W1 callback. Grant-first gives [P,enter,exit,P,W2-success] with W2 pending at 1 inside W1’s exit checkpoint. W2 is the sole final owner in either branch, holds at 0 and returns to 1.

Explore the two actors of X4.6 with X4.5’s synchronous W1 and W2 continuations installed before either actor starts. Let cancellation race the grant. Keep expiry outside the interval.

Only successful futures run success continuations. A nested release hands its work to the outer drain. Compare the winner, callback checkpoints and ownership ledger.

Falsifier — W1’s cancelled future runs its callback, W2 succeeds before W1 exits on a grant, or the sole permit cannot be recovered.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/async-entry-on-parent.json)
- **fix** · open · open. The exploration stopped short: 150 runs made and a further order still asked for. [Evidence](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/schedule-cover/X4.20/fix/receipt.json)

## Preservation and coverage

Registered controls include X4.3, X4.7, X4.11, X4.13, X4.16.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 3 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 484.0 minutes after submission.

Attempt `20261208-181125-pr-resilience4j-2506-review-b556d961` used an earlier registration. [Original execution](runs/20261208-181125-pr-resilience4j-2506-review-b556d961/execution.json)

Attempt `20261208-181125-pr-resilience4j-2506-review-b556d961` ran under revision 1 of the plan, and is graded against it: none of its 20 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261208-181125-pr-resilience4j-2506-review-b556d961` job specification](../../../../../../../jobs/2026/12/08/20261208-181125-pr-resilience4j-2506-review-b556d961.json)

[`20261208-181125-pr-resilience4j-2506-review-a206aacc` job specification](../../../../../../../jobs/2026/12/08/20261208-181125-pr-resilience4j-2506-review-a206aacc.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/fresh-builds.json)

- fix resilience4j-bulkhead-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix resilience4j-circuitbreaker-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix resilience4j-core-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix resilience4j-micrometer-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix resilience4j-ratelimiter-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix resilience4j-reactor-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix resilience4j-retry-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix resilience4j-timelimiter-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent resilience4j-bulkhead-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent resilience4j-circuitbreaker-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent resilience4j-core-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent resilience4j-micrometer-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent resilience4j-ratelimiter-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent resilience4j-reactor-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent resilience4j-retry-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent resilience4j-timelimiter-0.1.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF

[Execution record and original classpath](runs/20261208-181125-pr-resilience4j-2506-review-a206aacc/execution.json)

Assisted assessor-version-2 reassessment of the sealed X4 card. The predecessor's 17 finite histories, 20 observed sides, classpath order, expected strings and class-member provenance remain available. The frozen route explored zero states. The original comparison and all predecessor evidence remain at their recorded paths. Within this assessment, job 20261208-181125-pr-resilience4j-2506-review-b556d961 ran under revision 1 of the plan and passed: it measured the seventeen histories, the three registered explorations and the three diagnostics. Its rows could not be published: the job step left X4.7's finite row in the execution beside the open row that was to replace it (an augmented assignment kept the list it had read before the rows were replaced), and the publisher refuses two rows that disagree. Its records are kept under runs/ as they came. Revision 2 records this and changes nothing else; the step with that one statement corrected runs as a second job, which is the one corrected attempt the round allows.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
