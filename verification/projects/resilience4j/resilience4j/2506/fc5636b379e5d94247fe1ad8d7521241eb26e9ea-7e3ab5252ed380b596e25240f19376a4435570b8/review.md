# Proof Workflow review

Which waiter owns the one permit after cancellation, grant or expiry?

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `X4.18` · Both pins lack the property “a caller whose acquirePermission() threw holds no permit.” With a permitted listener that throws, the synchronous entry throws the listener's exception after it has taken the permit: the count stays 0 and the next caller is rejected. The pull request leaves this as it was; X4.9 is the same boundary on the entry it adds. Both revisions returned `first=IllegalStateException sameException=true available=0 second=BulkheadFullException events=P,R | start[available=1 events=] first->threw(IllegalStateException,the listener's own)[available=0 events=P] second->threw(BulkheadFullException…`. [Claim](#remaining-defect--x418) · [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json) · candidate [`RC-745718cc5b`](../../../../../review-candidates.md#rc-745718cc5b)

**Registered as a defect, and observed on one revision only — 5.** Nothing says yet what the other revision does.

- `X4.8` · Parent N/A for a queued future. The fix should hand the returned permit to W1 even if the listener throws. Predict H sees the identical exception, events [F], W1 still pending and 1 permit idle. The parent `fc5636b379e5` was not observed. The merge `7e3ab5252ed3` returned `sameException=true W1=pending available=1 events=F | queued[W1=pending available=0 events=] onComplete->threw(IllegalStateException,the listener's own)[W1=pending available=1 events=F] withdraw(W1)->true[W1=cancelled available=1 events=F]`. [Claim](#remaining-defect--x48) · [Parent evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json) · [Fix-side evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json) · candidate [`RC-83929cfb7c`](../../../../../review-candidates.md#rc-83929cfb7c)
- `X4.9` · Parent N/A for the async call. A caller who received no grant should leave the credit available. Predict the fix throws the listener exception directly, returns no first future, reports 0, then returns a failed future with BulkheadFullException as the join cause. Events [P, R]. The parent `fc5636b379e5` was not observed. The merge `7e3ab5252ed3` returned `sameException=true first=no-future available=0 second=BulkheadFullException events=P,R | start[available=1 events=] first->threw(IllegalStateException,the listener's own)[available=0 events=P] second->future(rejected(BulkheadFullException))…`. [Claim](#remaining-defect--x49) · [Parent evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json) · [Fix-side evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json) · candidate [`RC-65a17b2ac7`](../../../../../review-candidates.md#rc-65a17b2ac7)
- `X4.10` · Parent N/A. H should receive the registered listener failure after both grants. Predict H instead catches a different IllegalArgumentException. Both futures join with null, the row 5 callback order holds, and the final capacity is 1. The parent `fc5636b379e5` was not observed. The merge `7e3ab5252ed3` returned `release=IllegalArgumentException sameException=false W1=granted W2=granted trace=P,enter,exit,P,W2-success available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalArgumentExceptio…`. [Claim](#remaining-defect--x410) · [Parent evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json) · [Fix-side evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json) · candidate [`RC-79823b344c`](../../../../../review-candidates.md#rc-79823b344c)
- `X4.12` · Parent N/A. The fix lacks the property “a request queued after a drain has failed is still granted when a permit is returned.” After row 10's release has thrown the IllegalArgumentException, a later holder H2 returns the permit while W3 is queued: W3 should be granted. Predict W3 stays pending with one permit idle, a further request W4 queues behind it and stays pending, and both can only be withdrawn. The parent `fc5636b379e5` was not observed. The merge `7e3ab5252ed3` returned `first-release=IllegalArgumentException W3=pending available=1 W4=pending settled-available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalArgumentException:Self-suppression not per…`. [Claim](#remaining-defect--x412) · [Parent evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json) · [Fix-side evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json) · candidate [`RC-bc70cd3077`](../../../../../review-candidates.md#rc-bc70cd3077)
- `X4.15` · Parent N/A. The fix lacks the property “a caller whose acquirePermissionAsync() threw has no request left in the queue.” When the call's own drain rethrows a listener's failure, the call throws after its request was queued and returns no future. The request should be withdrawn with the call. Predict it stays queued and is granted when W1 returns its permit: the count stays 0 and no retained future holds the permit. The parent `fc5636b379e5` was not observed. The merge `7e3ab5252ed3` returned `second-call=IllegalStateException future=none available=0,0 owners-after-W1-returns=none events=F,P,P | queued[W1=pending available=0 events=] onComplete->threw(IllegalStateException,the listener's own)[W1=pending available=1 events=F] seco…`. [Claim](#remaining-defect--x415) · [Parent evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json) · [Fix-side evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json) · candidate [`RC-2ed4dfe906`](../../../../../review-candidates.md#rc-2ed4dfe906)

**Primary intent — open on the parent; the property holds on the merge.** Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller.

| Subject | Registered method |
|---|---|
| shipped-runtime | controlled-schedule |
| documentation | pinned-source |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-resilience4j-2506-a7c08dc8d669-brief`), 2026-12-08T16:14:27Z: Route the case as a public comparison under public/ with its launch manifest pinned; replace each summary prediction of X4.1 to X4.5 and X4.7 to X4.11 with the exact line its history returns; name X4.7's three subjects by class digest; add X4.12 to X4.18 (two remaining defects of the fix with a control each, a variation, a paired caller consequence and a remaining defect both pins share); replace the two research questions with one question for the maintainers; record the observer, the class path and the bound class digests. Why: Before any evidence. The frozen plan names a numbered target under target/ that no phase wrote: there is no target.json, example or captured build. A numbered target's tasks are run by the strict checker from a driver, and at the frozen baseline every full driver stops at Thread.<init>()V and no class of java.util.concurrent has a qualified summary (registration, open list), so each task would stop before its first instruction of the bulkhead. The round's other cases run the public comparison on the original archives and ask the frozen routes for their first stop in the same job; this case does the same, so its first stop is comparable with theirs, and the per-claim task names go with the target. The frozen predictions are summaries ("all three terminal alternatives and their ordered projections hold"): each is kept as the head of its line where it was exact, and X4.4 and X4.7 get the stops of each scripted history, so that a matching line shows the gate was reached and what was read there. X4.7's diagnostic class is compiled from the fix's pinned source by the caller, and an unchanged recompilation is added as a control of the compilation. Reading SemaphoreBulkhead at the fix gave reason for more predictions: the drain's in-progress count is not taken back when the loop is left by an exception (X4.12 after row 10's IllegalArgumentException, X4.14 after a listener's Error, X4.13 the control), acquirePermissionAsync() runs the drain after queueing its request and before returning its future (X4.15, control X4.16), and the synchronous entry publishes after taking the permit on both pins (X4.18, the boundary X4.9 has on the new entry). X4.17 is the paired observation the async rows lack: what a second caller's thread does on each pin while the permit is held. The two questions of the frozen plan are answered by claims (the checker's binding by X4.6, the listener histories by X4.8 to X4.11) and are not for the maintainers; the one question that an interpretation of intent decides replaces them. Changes: check, control, observation, prediction, question. [Record](plan-revisions/1.json)

## Maintainer input

- When an event listener throws outside the grant loop, is the permit meant to stay with the bulkhead's waiters? The grant loop is documented to finish its drain before it rethrows a listener's failure. onComplete() publishes the finished event before it starts the loop (X4.8: the returned permit stays idle beside a queued request), and acquirePermissionAsync() publishes the permitted event, or runs the loop, before it returns a future (X4.9, X4.15: the caller gets an exception and no future, and the permit that was taken or later granted has no owner).

**Parent `fc5636b379e5`.** Open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller.

**Landed revision `7e3ab5252ed3`.** The original JVM observation was `{"return": "cancel=true W1=cancelled W2=granted available=0,1 events=P | queued[W1=pending W2=pending available=0 events=] cancel->true[W1=cancelled W2=pending available=0 events=] release[W1=cancelled W2=granted available=0 events=P] return(W2)[W1=cancelled W2=granted available=1 events=P]"}`.

[Landed comparison](https://github.com/resilience4j/resilience4j/compare/fc5636b379e5d94247fe1ad8d7521241eb26e9ea...7e3ab5252ed380b596e25240f19376a4435570b8) · [Submitted PR](https://github.com/resilience4j/resilience4j/pull/2506) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · X4.1

Parent N/A. On the fix cancellation returns true. W1 is cancelled, W2 joins with null, and availability goes from 0 with W2 to 1 after its return. Events [P].

Let W1.cancel(false) return before H calls releasePermission(). After both calls return, read both futures. In both histories return each successful grant in waiter order, checking capacity and W2 after each return.

A withdrawn request owns nothing. W2 is the oldest eligible waiter and H returned exactly one permit.

Falsifier — W1 succeeds, cancellation emits R, W2 is still pending after the drain, or the final count differs from 1.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "cancel=true W1=cancelled W2=granted available=0,1 events=P | queued[W1=pending W2=pending available=0 events=] cancel->true[W1=cancelled W2=pending available=0 events=] release[W1=cancelled W2=granted available=0 events=P] return(W2)[W1=cancelled W2=granted available=1 events=P]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Variation · X4.2

Parent N/A. On the fix W1 joins with null, cancellation returns false, and W2 is pending at 0. W1 releases, W2 joins with null at 0, then W2 releases to 1. Events [P, P], for W1 then W2.

Reverse only those two calls. H releases before W1.cancel(false). Keep W1 then W2 as the enqueue order and use the same successful-grantee cleanup.

FIFO gives the first live waiter the sole permit. A completed grant still belongs to its caller after an unsuccessful cancellation.

Falsifier — Cancellation succeeds after the grant, W2 completes before W1 returns its permit, or the futures, event sequence or capacity differ.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "cancel=false W1=granted W2=pending,granted available=0,0,1 events=P,P | queued[W1=pending W2=pending available=0 events=] release[W1=granted W2=pending available=0 events=P] cancel->false[W1=granted W2=pending available=0 events=P] return(W1)[W1=granted W2=granted available=0 events=P,P] return(W2)[W1=granted W2=granted available=1 events=P,P]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Control · X4.3

Both pins return normally. Capacity reads [1, 0, 1, 0, 1] and events [P, P].

Start empty on each pin. Attach recorders before acquiring. Read capacity, call acquirePermission(), read again, call releasePermission(), then read again. Repeat that pair once.

Two acquisitions each use the same single credit. Returning an unused permission is eventless. Reacquiring independently checks that the first release restored a usable permit.

Falsifier — Either pin throws, emits an extra event, fails to reacquire, or reports a different count at any read.

Independent control — X4.3

- **parent** · finite original JVM · matched. {"return": "available=1,0,1,0,1 events=P,P | start[available=1 events=] acquire[available=0 events=P] release[available=1 events=P] acquire[available=0 events=P,P] release[available=1 events=P,P]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "available=1,0,1,0,1 events=P,P | start[available=1 events=] acquire[available=0 events=P] release[available=1 events=P] acquire[available=0 events=P,P] release[available=1 events=P,P]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Challenge · X4.4

Parent N/A. On the fix a grant or cancellation winner has the row 2 or row 1 outcome respectively. If expiry wins, cancel returns false, W1.join() throws CompletionException with BulkheadFullException as cause, W2 alone succeeds at 0, and W2 releases to 1. When expiry finishes first the events are [R, P].

Enable the actual scheduled W1 expiry at its logical deadline alongside cancellation and H’s release. Keep W2’s expiry gated until cleanup. Cover all three winners, including the history in which expiry finishes before cancellation and release.

One waiter can be withdrawn, rejected by the deadline, or admitted. A rejection owns no credit. Observe the future, event stream and metric independently.

Falsifier — Two decisions for W1, a rejection on cancellation, an expired W1 returning null, a wrong event count or a missing credit after cleanup.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "expiry, cancel, release: queued[W1=pending W2=pending available=0 events=];T:expiry(scheduled task)[W1=rejected(BulkheadFullException) W2=pending available=0 events=R];C:cancel->false[W1=rejected(BulkheadFullException) W2=pending available=0 events=R];H:release[W1=rejected(BulkheadFullException) W2=granted available=0 events=R,P];drained[owners=W2 available=0];return(W2)[W1=rejected(BulkheadFullException) W2=granted available=1 events=R,P];end[owners=none available=1] || cancel, expiry, release: queued[W1=pending W2=pending available=0 events=];C:cancel->true[W1=cancelled W2=pending available=0 events=];T:expiry(cancelled task: no action)[W1=cancelled W2=pending available=0 events=];H:release[W1=cancelled W2=granted available=0 events=P];drained[owners=W2 available=0];return(W2)[W1=cancelled W2=granted available=1 events=P];end[owners=none available=1] || release, expiry, cancel: queued[W1=pending W2=pending available=0 events=];H:release[W1=granted W2=pending available=0 events=P];T:expiry(cancelled task: no action)[W1=granted W2=pending available=0 events=P];C:cancel->false[W1=granted W2=pending available=0 events=P];drained[owners=W1 available=0];return(W1)[W1=granted W2=granted available=0 events=P,P];return(W2)[W1=granted W2=granted available=1 events=P,P];end[owners=none available=1] || expiry decided, then cancel and release, then expiry completes: queued[W1=pending W2=pending available=0 events=];T:at completeExceptionally(W1) in the timeout action[state=EXPIRED queued=W1,W2 permits=0];C:cancel->false[W1=pending W2=pending available=0 events=];H:release[W1=pending W2=granted available=0 events=P];T:expiry(scheduled task)[W1=rejected(BulkheadFullException) W2=granted available=0 events=P,R];drained[owners=W2 available=0];return(W2)[W1=rejected(BulkheadFullException) W2=granted available=1 events=P,R];end[owners=none available=1] || release polled W1, then expiry and cancel, then release resumes: queued[W1=pending W2=pending available=0 events=];H:at tryGrant(W1) in the drain of releasePermission[state=PENDING queued=W2 permits=0];T:expiry(scheduled task)[W1=rejected(BulkheadFullException) W2=pending available=0 events=R];C:cancel->false[W1=rejected(BulkheadFullException) W2=pending available=0 events=R];H:release[W1=rejected(BulkheadFullException) W2=granted available=0 events=R,P];drained[owners=W2 available=0];return(W2)[W1=rejected(BulkheadFullException) W2=granted available=1 events=R,P];end[owners=none available=1] || cancel decided, then expiry and release, then cancel completes: queued[W1=pending W2=pending available=0 events=];C:at super.cancel(W1)[state=CANCELLED queued=W1,W2 permits=0];T:expiry(scheduled task)[W1=pending W2=pending available=0 events=];H:release[W1=pending W2=granted available=0 events=P];C:cancel->true[W1=cancelled W2=granted available=0 events=P];drained[owners=W2 available=0];return(W2)[W1=cancelled W2=granted available=1 events=P];end[owners=none available=1]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Challenge · X4.5

Parent N/A. On the fix the log is [P, enter, exit, P, W2-success]. Both joins return null, cancellation returns false, and availability is 0 with W2 and 1 after its release.

Use the grant-first history. Before H releases, register W1.thenRun with an inline callback that records enter, returns W1’s permit with releasePermission(), then records exit. Register an inline W2 success marker. Cancel W1 after H returns, and return W2’s permit once.

W1’s grant event precedes its success continuation. Its release gives the sole credit back inside the active drain. That drain defers W2’s grant until W1’s callback returns.

Falsifier — A second grant before exit, a missing success, another invocation of W1’s callback, a different event prefix or a count other than 1 at the end.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "trace=P,enter,exit,P,W2-success cancel=false available=0,1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->returned[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] cancel->false[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] return(W2)[W1=granted W2=granted available=1 trace=P,enter,exit,P,W2-success]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Formal obligation · X4.6

Parent N/A. On the original fix every drained history has exactly one W1 decision and the corresponding row 1 or 2 grant order. Available plus outstanding successful holdings equals 1 at each quiescent checkpoint, ending at 1 with no owner.

Cover every enabled SC interleaving of W1.cancel(false) and H.releasePermission() on the registered two-waiter state. Include overlap inside the drain. Close each history with exactly the successful grants’ releases.

The initial capacity and a ledger of successful future results give an oracle independent of the semaphore counter. The schedule cover must account for all enabled original operations.

Falsifier — A reachable illegal outcome or a wrong ledger balance refutes the property. A missing edge, unbound operation or undistinguished mutant leaves it open.

Independent control — X4.7

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · open · open. First stop, `jdk-summary`: `java/util/concurrent/Semaphore.release:()V` at bytecode index 4 of `SemaphoreBulkhead.releasePermission`, the holder's return of the permit to the semaphore, the first registered step of the holder. The frozen compiled-interval route (`examples/tools/targets/frame_transfer.py`) answers "unsupported frame transfer at releasePermission PC 4": it steps a store to a private local and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of `Semaphore`, `ConcurrentLinkedQueue`, `AtomicInteger` or `CompletableFuture`. The other actor stops at its first registered step as well: `java/util/concurrent/atomic/AtomicInteger.compareAndSet:(II)Z` at index 6 of `PendingPermission.cancel` (`jdk-summary`), the canceller's decision. Of the 151 instructions of the 9 methods on the three actors' paths the route steps 3; from the holder's entry it first refuses bytecode index 0 (`aload_0`). The instruction X4.7's diagnostic class leaves out is `java/util/concurrent/Semaphore.release:()V` at index 61 of `grantPendingPermissions` (`jdk-summary`), the drain's return of a permit reserved for a request that lost its grant: the route has no step that could tell a drain with it from a drain without it, so the same route does not distinguish X4.7 either. X4.4's third actor stops at `java/util/concurrent/atomic/AtomicInteger.compareAndSet:(II)Z` at index 6 of `tryExpire` (`jdk-summary`), the expiry's decision. The monitor route does not admit either entry ("counter requires entry descriptor ()I, found ()V"; "counter requires entry descriptor ()I, found (Z)Z"). No interleaving was covered and no witness produced (0 states, 0 transitions). [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/fix.json)

### Control · X4.7

Parent N/A. On the original, W1 is cancelled, W2 succeeds, [P] is emitted and returning W2 restores 1. On the mutant, W1 is cancelled, W2 is pending, events are empty and availability is 0 with no owner after the drain. Keep expiry gated through the read.

Gate the drain after it reserves the permit and polls W1 but before W1’s grant decision. Finish W1.cancel(false), then resume the drain. Compare original fix and a separately identified fix mutant omitting the reserved permit’s return on the lost grant.

The one reserved credit has no grantee when W1 cancels in that interval. The remaining live waiter and the ownership ledger independently distinguish a returned credit from a lost one.

Falsifier — An original that loses the credit, a mutant that grants W2 on this schedule, or equal observations from the two. A gate that misses the interval leaves the control unmeasured.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "original SemaphoreBulkhead.class=03100db05a929bd5429e7add5e25e244495cc722f0933b669eb21a819765a21e: queued[W1=pending W2=pending available=0 events=];H:at tryGrant(W1) in the drain of releasePermission[state=PENDING queued=W2 permits=0];C:cancel->true[W1=cancelled W2=pending available=0 events=];H:release[W1=cancelled W2=granted available=0 events=P];drained[owners=W2 available=0];return(W2)[W1=cancelled W2=granted available=1 events=P];end[owners=none available=1] || recompiled-unchanged SemaphoreBulkhead.class=07c91052b23d33c484365bddc0ba62a63bfea4b67fe3728525289055fe8b6f23: queued[W1=pending W2=pending available=0 events=];H:at tryGrant(W1) in the drain of releasePermission[state=PENDING queued=W2 permits=0];C:cancel->true[W1=cancelled W2=pending available=0 events=];H:release[W1=cancelled W2=granted available=0 events=P];drained[owners=W2 available=0];return(W2)[W1=cancelled W2=granted available=1 events=P];end[owners=none available=1] || lost-reserved-permit SemaphoreBulkhead.class=b3f910077caa2260fe54b80c8de1c9256649a7dbf6bbac4969df7e87f4d612cf: queued[W1=pending W2=pending available=0 events=];H:at tryGrant(W1) in the drain of releasePermission[state=PENDING queued=W2 permits=0];C:cancel->true[W1=cancelled W2=pending available=0 events=];H:release[W1=cancelled W2=pending available=0 events=];drained[owners=none available=0];end[owners=none available=0]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Remaining defect · X4.8

Parent N/A for a queued future. The fix should hand the returned permit to W1 even if the listener throws. Predict H sees the identical exception, events [F], W1 still pending and 1 permit idle.

After H acquires, enqueue just W1. Use a single onCallFinished recorder that appends F and throws a retained IllegalStateException. Have H finish real work with onComplete(). Catch the listener exception and immediately sample W1 and the metric, before expiry or any further grant trigger.

The holder has returned its credit. The PR promises progress after a consumer failure in the grant loop. This row asks whether that protection extends to the finished event. onComplete publishes F between the return and the drain, and the event dispatcher propagates the listener exception. The API gives no general exception-isolation promise for event listeners.

Falsifier — W1 has already joined with null and used the credit when H catches the exception, or the recorded exception, events or capacity differ.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "sameException=true W1=pending available=1 events=F | queued[W1=pending available=0 events=] onComplete->threw(IllegalStateException,the listener's own)[W1=pending available=1 events=F] withdraw(W1)->true[W1=cancelled available=1 events=F]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Remaining defect · X4.9

Parent N/A for the async call. A caller who received no grant should leave the credit available. Predict the fix throws the listener exception directly, returns no first future, reports 0, then returns a failed future with BulkheadFullException as the join cause. Events [P, R].

Start empty with one permit and Duration.ZERO. Use a single onCallPermitted recorder that appends P and throws a retained IllegalStateException, plus a nonthrowing rejection recorder. Call acquirePermissionAsync(), record whether the caller obtains a future, then read capacity and make a second acquisition.

The caller can return only a grant it received. The immediate path takes the semaphore and publishes P before constructing the success future. This is a different ownership boundary from an already queued grant. The API gives no general exception-isolation promise for event listeners.

Falsifier — The call delivers a usable grant, capacity returns to 1 after the throw, the second call succeeds, or the exception identity or event sequence differs.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "sameException=true first=no-future available=0 second=BulkheadFullException events=P,R | start[available=1 events=] first->threw(IllegalStateException,the listener's own)[available=0 events=P] second->future(rejected(BulkheadFullException))[available=0 events=P,R]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Remaining defect · X4.10

Parent N/A. H should receive the registered listener failure after both grants. Predict H instead catches a different IllegalArgumentException. Both futures join with null, the row 5 callback order holds, and the final capacity is 1.

Use the two-waiter reentrant history of row 5. Have the P recorder throw the same retained IllegalStateException on both invocations. Catch the exception from H.releasePermission(), read both futures and release W2 once.

The drain retains the first exception and adds subsequent exceptions to it as suppressed. Java forbids suppressing the same exception instance. Each granted future is still completed in a finally block.

Falsifier — H catches the retained listener exception, a grant fails or the callback sequence or final count differs.

Independent control — X4.11

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "release=IllegalArgumentException sameException=false W1=granted W2=granted trace=P,enter,exit,P,W2-success available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalArgumentException:Self-suppression not permitted,cause=the listener's own)[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] return(W2)[W1=granted W2=granted available=1 trace=P,enter,exit,P,W2-success]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Control · X4.11

Parent N/A. H catches the identical retained IllegalStateException. Both futures join with null, the row 5 callback order holds and W2’s release restores capacity to 1.

Repeat row 10 with the same recorder and exception object. The recorder throws only on the first grant and returns normally on the second.

With one failure there is no second exception to aggregate. Identity distinguishes propagating the listener failure from constructing a different exception.

Falsifier — H returns normally or receives a different exception, either grant is missing, or the event order or final capacity changes.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "release=IllegalStateException sameException=true W1=granted W2=granted trace=P,enter,exit,P,W2-success available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalStateException,the listener's own)[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] return(W2)[W1=granted W2=granted available=1 trace=P,enter,exit,P,W2-success]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Remaining defect · X4.12

Parent N/A. The fix lacks the property “a request queued after a drain has failed is still granted when a permit is returned.” After row 10's release has thrown the IllegalArgumentException, a later holder H2 returns the permit while W3 is queued: W3 should be granted. Predict W3 stays pending with one permit idle, a further request W4 queues behind it and stays pending, and both can only be withdrawn.

History later-waiter-after-two-throws: row 10's history through W2's return of its permit (the permitted recorder throws on its first two invocations only). Then H2 takes the permit with acquirePermission(), W3 is queued with acquirePermissionAsync(), H2 calls releasePermission(), and W4 is queued. Read the futures and the count after each call; afterwards return every grant and withdraw every request still pending.

grantPendingPermissions() counts the calls folded into a running drain in grantsInProgress and takes the count back only after its loop. The IllegalArgumentException of row 10 leaves the loop from the catch block (Throwable.addSuppressed, bytecode index 101), past the addAndGet at index 133, so the count stays above zero and every later call returns at its first test without draining. The method's own comment says a failing consumer must not leave the drain stuck.

Falsifier — W3 is granted when H2 returns the permit, W4 is granted, the count after H2's release is not 1, or the first release does not throw the IllegalArgumentException.

Independent control — X4.13

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "first-release=IllegalArgumentException W3=pending available=1 W4=pending settled-available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalArgumentException:Self-suppression not permitted,cause=the listener's own)[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] return(W2)[W1=granted W2=granted available=1 trace=P,enter,exit,P,W2-success] H2:acquire[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success,P] W3 queued[W1=granted W2=granted W3=pending available=0 trace=P,enter,exit,P,W2-success,P] H2:release->returned[W1=granted W2=granted W3=pending available=1 trace=P,enter,exit,P,W2-success,P] W4 queued[W1=granted W2=granted W3=pending W4=pending available=1 trace=P,enter,exit,P,W2-success,P] withdraw(W3)->true[W1=granted W2=granted W3=cancelled W4=pending available=1 trace=P,enter,exit,P,W2-success,P] withdraw(W4)->true[W1=granted W2=granted W3=cancelled W4=cancelled available=1 trace=P,enter,exit,P,W2-success,P]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Control · X4.13

Parent N/A. After row 11's release has thrown the listener's own exception once, the drain still serves later requests: W3 is granted when H2 returns the permit, W4 waits behind it and is granted when W3 returns its permit.

History later-waiter-after-one-throw: row 11's history through W2's return of its permit, then the same continuation as X4.12.

With one failure the loop finishes, takes its count back and rethrows afterwards, so the next release drains again. The same continuation and recorder as X4.12, one throw fewer.

Falsifier — W3 or W4 stays pending after the permit it waits for is returned, a count differs, or the first release throws anything but the listener's exception.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "first-release=IllegalStateException W3=granted available=0 W4=pending settled-available=1 | at-exit[W2=pending available=1] queued[W1=pending W2=pending available=0 trace=] release->threw(IllegalStateException,the listener's own)[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success] return(W2)[W1=granted W2=granted available=1 trace=P,enter,exit,P,W2-success] H2:acquire[W1=granted W2=granted available=0 trace=P,enter,exit,P,W2-success,P] W3 queued[W1=granted W2=granted W3=pending available=0 trace=P,enter,exit,P,W2-success,P] H2:release->returned[W1=granted W2=granted W3=granted available=0 trace=P,enter,exit,P,W2-success,P,P] W4 queued[W1=granted W2=granted W3=granted W4=pending available=0 trace=P,enter,exit,P,W2-success,P,P] return(W3)[W1=granted W2=granted W3=granted W4=granted available=0 trace=P,enter,exit,P,W2-success,P,P,P] return(W4)[W1=granted W2=granted W3=granted W4=granted available=1 trace=P,enter,exit,P,W2-success,P,P,P]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Variation · X4.14

Parent N/A. The stuck drain of X4.12 does not need a second failure: one listener that throws an Error on W1's grant leaves it stuck. Predict H's release throws that Error, W1 is granted, and W2 stays pending while W1 holds the permit and after W1 returns it, with one permit idle.

History permitted-listener-error: H holds the permit, W1 and W2 are queued, and the permitted recorder throws one retained AssertionError on its first invocation. H calls releasePermission(); then W1's owner returns its permit. W2 is read after each and withdrawn at the end.

The drain catches RuntimeException only. An Error from the listener passes the finally block that completes W1 and leaves the loop before grantsInProgress is taken back, as in X4.12.

Falsifier — W2 is granted in H's drain or when W1 returns its permit, H's release returns normally or throws another object, or a count differs.

Independent control — X4.11

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "release=AssertionError sameError=true W1=granted W2=pending,pending available=0,1 events=P | queued[W1=pending W2=pending available=0 events=] release->threw(AssertionError,the listener's own)[W1=granted W2=pending available=0 events=P] return(W1)[W1=granted W2=pending available=1 events=P] withdraw(W2)->true[W1=granted W2=cancelled available=1 events=P]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Remaining defect · X4.15

Parent N/A. The fix lacks the property “a caller whose acquirePermissionAsync() threw has no request left in the queue.” When the call's own drain rethrows a listener's failure, the call throws after its request was queued and returns no future. The request should be withdrawn with the call. Predict it stays queued and is granted when W1 returns its permit: the count stays 0 and no retained future holds the permit.

History caller-without-future: row 8's history to its sample (W1 pending, one permit idle), with a permitted recorder that throws a retained IllegalStateException on its first invocation and a rejection recorder. A second caller then calls acquirePermissionAsync(), and W1's owner then returns its permit. Read the count and the retained futures after each call.

On the queued path acquirePermissionAsync() schedules the timeout, queues the request and then runs grantPendingPermissions() before it returns the future. With a permit idle that drain grants W1 and publishes its event; the listener's exception is rethrown after the drain and leaves the method with the new request still queued. The method's own comment on a refused timeout says a request nobody holds would be granted a permit later and leak it.

Falsifier — The second call returns a future, the count is 1 after W1 returns its permit, or the permitted event is not published a second time.

Independent control — X4.16

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "second-call=IllegalStateException future=none available=0,0 owners-after-W1-returns=none events=F,P,P | queued[W1=pending available=0 events=] onComplete->threw(IllegalStateException,the listener's own)[W1=pending available=1 events=F] second-call->threw(IllegalStateException,the listener's own)[W1=granted available=0 events=F,P] return(W1)[W1=granted available=0 events=F,P,P]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Control · X4.16

Parent N/A. With a permitted recorder that does not throw, the second caller gets its future W2 pending, W1 is granted by that call's drain, W2 is granted when W1 returns its permit, and W2's return restores 1.

History caller-with-future: X4.15's history with a permitted recorder that never throws; W2's owner returns its permit at the end.

The same calls in the same state. The one difference from X4.15 is that the caller holds the future of the request the drain later grants.

Falsifier — The second call throws, W2 is not granted by W1's return, or the count after W2's return is not 1.

Independent control — X4.3

- **parent** · open · open. Not applicable to the parent: its `Bulkhead` and `SemaphoreBulkhead` declare no `acquirePermissionAsync()` and the archive holds no `SemaphoreBulkhead$PendingPermission`, so this history cannot be made there. X4.17 is the paired row for what the parent offers a second caller. [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/permit-handoff-coverage/parent.json)
- **fix** · finite original JVM · matched. {"return": "second-call=returned future=W2 available=0,0 owners-after-W1-returns=W2 events=F,P,P | queued[W1=pending available=0 events=] onComplete->threw(IllegalStateException,the listener's own)[W1=pending available=1 events=F] second-call->future[W1=granted W2=pending available=0 events=F,P] return(W1)[W1=granted W2=granted available=0 events=F,P,P] return(W2)[W1=granted W2=granted available=1 events=F,P,P]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Caller consequence · X4.17

While the holder has the permit and the wait is positive, a second caller's thread is held inside acquirePermission() on the parent, which declares no other entry. On the fix acquirePermissionAsync() gives the thread back with a pending future, which is granted when the holder returns the permit.

History second-caller, on each pin: H holds the permit of the scenario's bulkhead (one day's wait) and the recorders are attached. A second caller on a thread of its own asks for a permit by acquirePermissionAsync() where Bulkhead declares it, and by acquirePermission() where it does not. Its thread is sampled (state and stack) until it has returned or is inside the call. H then calls releasePermission(), and the second caller returns its permit.

The issue the change answers is a thread waiting inside a timed semaphore acquisition. The parent's Bulkhead declares no asynchronous entry, and its tryEnterBulkhead() waits in Semaphore.tryAcquire for up to the wait duration. The fix adds the entry and queues the request instead.

Falsifier — The parent declares the entry or its caller returns while H holds the permit; the fix's caller is still inside its call, or its future is not pending while H holds and granted after H's release; or a count or the events differ.

Independent control — X4.3

- **parent** · finite original JVM · matched. {"return": "async-entry=absent wait=acquirePermission caller-while-held=TIMED_WAITING(in SemaphoreBulkhead.tryEnterBulkhead) after-release=caller-returned available=0,0,1 events=P | while-held[available=0 events=] after-release[available=0 events=P] second-caller-returns-permit[available=1 events=P]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "async-entry=present wait=acquirePermissionAsync caller-while-held=returned(future=pending) after-release=future-granted available=0,0,1 events=P | while-held[available=0 events=] after-release[available=0 events=P] second-caller-returns-permit[available=1 events=P]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

### Remaining defect · X4.18

Both pins lack the property “a caller whose acquirePermission() threw holds no permit.” With a permitted listener that throws, the synchronous entry throws the listener's exception after it has taken the permit: the count stays 0 and the next caller is rejected. The pull request leaves this as it was; X4.9 is the same boundary on the entry it adds.

History sync-listener-throws, on each pin: an idle bulkhead with one permit and zero wait, a permitted recorder that appends P and throws a retained IllegalStateException, and a rejection recorder. Call acquirePermission() twice, reading the count after each.

tryAcquirePermission() takes the semaphore in tryEnterBulkhead() and then publishes the event, on both pins; the pull request changes neither method. A caller can return only a permission it received.

Falsifier — On either pin the first call returns normally or throws another object, the count is 1 after it, or the second call is permitted.

Independent control — X4.3

- **parent** · finite original JVM · matched. {"return": "first=IllegalStateException sameException=true available=0 second=BulkheadFullException events=P,R | start[available=1 events=] first->threw(IllegalStateException,the listener's own)[available=0 events=P] second->threw(BulkheadFullException)[available=0 events=P,R]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=IllegalStateException sameException=true available=0 second=BulkheadFullException events=P,R | start[available=1 events=] first->threw(IllegalStateException,the listener's own)[available=0 events=P] second->threw(BulkheadFullException)[available=0 events=P,R]"} [Evidence](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/observations.json)

## Preservation and coverage

Registered controls include X4.3, X4.7, X4.11, X4.13, X4.16.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 1044.2 minutes after submission.

[First failed operation](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/first-stop.json)

[`20261207-225446-pr-resilience4j-2506-review-45edff1f` job specification](../../../../../jobs/2026/12/07/20261207-225446-pr-resilience4j-2506-review-45edff1f.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/fresh-builds.json)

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

[Execution record and original classpath](runs/20261207-225446-pr-resilience4j-2506-review-45edff1f/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
