# Proof Workflow review

Does the landed store reject its own creator before it waits in every sequentially consistent schedule, while allowing a different actor to receive the value?

## What this review found

**Changed by the merge, and registered as a defect — 2.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `T6.7` · Both pins lack the property “recursive access reports the store’s precondition violation even if its key cannot be displayed.” Parent still reaches the self-wait. The fix rejects the access but formatting the diagnostic throws E, which escapes the inner and outer calls unchanged. The parent `12f007f53186` returned `A:getOrThrow[S1];A:task.get[T1:NORMAL];A:get[S1];A:task.get[T1:NORMAL];A:ordinary[computeIfAbsent(U)->V];A:ordinary[get(U)->V];A:creator(U)[S2,no runner field];A:get[S2];A:task.get[T2:NEW,runner=A];A:parked[on=T2:NEW,runner=A,waiters=A,insi…`. The merge `2805ce8946de` returned `A:getOrThrow[S1,runner=null];A:task.get[T1:NORMAL];A:get[S1,runner=null];A:task.get[T1:NORMAL];A:ordinary[computeIfAbsent(U)->V];A:ordinary[get(U)->V];A:creator(U)[S2,runner=A];A:get[S2,runner=A];A:threw[E=IllegalStateException@Undisplayabl…`. [Claim](#remaining-defect--t67) · [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json) · candidate [`RC-fea1677984`](../../../../../../../review-candidates.md#rc-fea1677984)
- `T6.12` · Both pins lack the property “a put that does not return normally leaves the store as it was.” A put for K made by K's creator replaces K's pending entry with X and only then evaluates the entry it displaced. The parent's actor then waits on its own task with X already stored. On the fix put throws the precondition violation with X stored, the outer call throws the same exception, and get then returns X. The parent `12f007f53186` returned `A:creator(K)[S1,no runner field];A:get[S1];A:task.get[T1:NEW,runner=A];A:parked[on=T1:NEW,runner=A,waiters=A,inside=T1,map={K:Value(X)}]|outcome=self-wait|fallback=0`. The merge `2805ce8946de` returned `A:creator(K)[S1,runner=A];A:get[S1,runner=A];A:threw[e1=PreconditionViolationException@Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.get];A:inner[put(K,X) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1…`. [Claim](#remaining-defect--t612) · [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json) · candidate [`RC-7648f054ed`](../../../../../../../review-candidates.md#rc-7648f054ed)

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `T6.13` · Both pins lack the property “a request that only a creator waiting for the requester could answer is rejected.” When A's creator for K asks for L while B's creator for L asks for K, each waits on the other's unfinished task, on the parent and on the fix. The pull request limits itself to simple self-waits; this is the nearest case it leaves. Both revisions returned `A:creator(K)[S1];B:creator(L)[S2];A:get[S2];A:task.get[T2:NEW,runner=B];A:parked[on=T2:NEW,runner=B,waiters=A,inside=T1,map={K:S1,L:S2}];B:get[S1];B:task.get[T1:NEW,runner=A];B:parked[on=T1:NEW,runner=A,waiters=B,inside=T2,map={K:S1,L:S2}]|…`. [Claim](#remaining-defect--t613) · [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json) · candidate [`RC-d302482aec`](../../../../../../../review-candidates.md#rc-d302482aec)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** First stop, `jdk-summary`: the call to java.lang.invoke.MethodHandle.linkToSpecial(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/invoke/MemberName;)I ran no Java frame and has no registered effect At `java.lang.invoke.DirectMethodHandle$Holder.invokeSpecial(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)I:11`, in run 0 of the exploration.

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 2** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-junit-framework-6261-f0a17aca1ea5-brief`), 2026-12-08T23:35:06Z: Registers the two schedule-cover questions before any job of this reassessment: schedule-cover.json names the scenario of T6.8 (OwnValueRequestRejectedBeforeWaiting, one actor) and of T6.15 (SecondRequesterReceivesTheCreatedValue, two actors) by source digest, with the allowed observations and side predictions the plan already held, and the route pins it (route.scheduleCover). The route's asset moves from the sealed first review's folder to this assessment's own public/, which holds byte-for-byte copies of the caller, its thirteen histories and the runtime manifest. The plan also says how the scenarios were shaped, what the job step reads from the run records, that both rows are expected to stay open at the controller's first refusal (from probes on cached archives, not evidence), and registers a diagnostic that is no row: the same explorations with the controller of this case's proposal. Why: Round 2 requires the scenario, its digest, the allowed observations and each side's prediction to be registered before the job that explores, and the first review's folder is sealed. The probes showed that the explorer as landed refuses the generated equals of the store's record key, so the expected measurement is registered beside the property's predictions, which are unchanged; and what the explorer would establish past that stop is asked as a separate, labelled diagnostic so that it cannot be mistaken for a row. Changes: check, control, observation, other, prediction. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`pr-junit-framework-6261-f0a17aca1ea5-brief`), 2026-12-08T23:53:55Z: Writes the plan's priorWork as one paragraph in place of a record with the same content (the predecessor review and its revision, its plan and digest, its first attempt, the thirteen retained caller questions, the byte-for-byte copies). No claim, prediction, allowed observation, scenario, route or environment changes. Why: The first job of this reassessment passed and was collected, and the publisher wrote review.json from it, but its page renderer failed: project_review.render appends the review's priorWork as a line of text and the generated plan held it as a record (TypeError: sequence item 296: expected str instance, dict found). This is the one diagnosed correction the round allows for a harness stop. A revised plan has another digest, so the same job runs again under it; the first job's records stay as that attempt's. Changes: other. [Record](plan-revisions/2.json)

## Maintainer input

- Is a put for the key whose value is being computed, made by that value's creator, meant to replace the pending entry before the call is rejected? On the fix put() throws the precondition violation after it has stored its value (T6.12).
- Can the frozen explorer bind the blocked parent task and the landed rejection before any inner wait?
- Can the two-actor cover demonstrate a transient product wait on each pin as well as its allowed returns?

**Parent `12f007f53186`.** The original JVM observation was `{"return": "A:creator(K)[S1,no runner field];A:get[S1];A:task.get[T1:NEW,runner=A];A:parked[on=T1:NEW,runner=A,waiters=A,inside=T1,map={K:S1}]|outcome=self-wait|fallback=0"}`.

**Landed revision `2805ce8946de`.** The original JVM observation was `{"return": "A:creator(K)[S1,runner=A];A:get[S1,runner=A];A:threw[e1=PreconditionViolationException@Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.get];A:inner[computeIfAbsent(K) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:outer[computeIfAbsent(K) threw e1];A:end|outcome=completed|fallback=0|message(e1)=Thread [<A>] can not get the stored value for [CompositeKey[namespace=extensions, key=K]] while computing it."}`.

[Landed comparison](https://github.com/junit-team/junit-framework/compare/12f007f531867169baefe4483b7d7e5dd15acc77...2805ce8946de27fb24add53fd842efcd9efd2940) · [Submitted PR](https://github.com/junit-team/junit-framework/pull/6261) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · T6.1

The parent lacks prompt rejection. A waits on the unfinished task whose runner is A. On the fix the inner call throws org.junit.platform.commons.PreconditionViolationException before any task wait. Its diagnostic identifies A and the namespace/key. The same exception escapes the outer call. The fallback never runs on either pin.

A enters its creator and makes the second call for K before it can return V. History compute-asks-compute: both calls are computeIfAbsent for K.

Only this creator can finish its own task, and the nested call must finish before the creator can return. The landed public regression asserts the exception and diagnostic.

Falsifier — Another runner owns the parent’s awaited task, the fix first waits, the inner call returns, a fallback runs, or the exception type, origin, identity or diagnostic differs.

Independent control — T6.3

- **parent** · finite original JVM · matched. {"return": "A:creator(K)[S1,no runner field];A:get[S1];A:task.get[T1:NEW,runner=A];A:parked[on=T1:NEW,runner=A,waiters=A,inside=T1,map={K:S1}]|outcome=self-wait|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "A:creator(K)[S1,runner=A];A:get[S1,runner=A];A:threw[e1=PreconditionViolationException@Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.get];A:inner[computeIfAbsent(K) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:outer[computeIfAbsent(K) threw e1];A:end|outcome=completed|fallback=0|message(e1)=Thread [<A>] can not get the stored value for [CompositeKey[namespace=extensions, key=K]] while computing it."} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Variation · T6.2

Both pins return V from the outer call, then V from the second call, then V from get("extensions", K). Fallback count is zero.

Reverse only the order of the second call and creator completion. A now makes that same call immediately after the outer call returns. History second-call-after-return, public calls only.

The documented operation returns an existing non-null mapping. The first call installed V.

Falsifier — Wrong return identity or order, an exception, or a fallback invocation on either pin.

Independent control — T6.3

- **parent** · finite original JVM · matched. {"return": "outer=V|second=V|get=V|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "outer=V|second=V|get=V|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Control · T6.3

Both pins enter K’s creator, enter L’s creator, return W from the inner call, then V from the outer call. Each creator runs once. Subsequent get calls for K then L return V then W.

Keep the nesting. Give the inner call an unequal key L whose hash also equals 42. Its creator returns W. History unequal-key-same-hash, public calls only: events lists the two creator entries and the two returns in order.

The store identifies entries by namespace and key equality. A hash collision can select the same map bucket for two different keys. The unchanged upstream test covers that distinction.

Falsifier — False rejection, either missing call, a swapped or missing value, or a different nested return order.

Independent control — T6.4

- **parent** · finite original JVM · matched. {"return": "events=enter(K),enter(L),inner->W,outer->V|get(K)=V|get(L)=W|creators=K:1,L:1"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "events=enter(K),enter(L),inner->W,outer->V|get(K)=V|get(L)=W|creators=K:1,L:1"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Control · T6.4

Both pins allow B to wait. After the creator returns V and the task publishes it, both public calls return V, B’s fallback count is zero, and a read after both calls returns V.

A’s creator is held before returning V. A second already-running actor B requests the same key with the counted fallback. Verify B is waiting on A’s actual pending task, then release A. Two histories, second-waiter-creator-first and second-waiter-waiter-first: in both A stands at the first statement of its creator while B is seen waiting; in the first A then returns before B goes on, in the second B returns while A stands at the entry of its own result read, after its task has published V. The read after both calls is made by the second JVM's main thread.

An independent creator can finish this task. The thread-safe store shares a single computation for the key. The pinned race test checks a single creator but does not require an observed wait.

Falsifier — B throws or returns while A is still held inside the creator, a second creator runs, or the published result differs. A confirmed wait with no path to resume after publication also refutes the claim.

Independent control — T6.3

- **parent** · finite original JVM · matched. {"return": "second-waiter-creator-first: A:creator(K)[S1,no runner field];B:get[S1];B:task.get[T1:NEW,runner=A];B:parked[on=T1:NEW,runner=A,waiters=B,inside=none,map={K:S1}];A:getOrThrow[S1];A:task.get[T1:NORMAL];A:get[S1];A:task.get[T1:NORMAL];A:outer[computeIfAbsent(K)->V];A:end;B:get[S1];B:task.get[T1:NORMAL];B:outer[computeIfAbsent(K)->V];B:end;main:read[get(K)->V]|outcome=completed|fallback=0 || second-waiter-waiter-first: A:creator(K)[S1,no runner field];B:get[S1];B:task.get[T1:NEW,runner=A];B:parked[on=T1:NEW,runner=A,waiters=B,inside=none,map={K:S1}];A:getOrThrow[S1];B:get[S1];B:task.get[T1:NORMAL];B:outer[computeIfAbsent(K)->V];B:end;A:task.get[T1:NORMAL];A:get[S1];A:task.get[T1:NORMAL];A:outer[computeIfAbsent(K)->V];A:end;main:read[get(K)->V]|outcome=completed|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "second-waiter-creator-first: A:creator(K)[S1,runner=A];B:get[S1,runner=A];B:task.get[T1:NEW,runner=A];B:parked[on=T1:NEW,runner=A,waiters=B,inside=none,map={K:S1}];A:getOrThrow[S1,runner=null];A:task.get[T1:NORMAL];A:get[S1,runner=null];A:task.get[T1:NORMAL];A:outer[computeIfAbsent(K)->V];A:end;B:get[S1,runner=null];B:task.get[T1:NORMAL];B:outer[computeIfAbsent(K)->V];B:end;main:read[get(K)->V]|outcome=completed|fallback=0 || second-waiter-waiter-first: A:creator(K)[S1,runner=A];B:get[S1,runner=A];B:task.get[T1:NEW,runner=A];B:parked[on=T1:NEW,runner=A,waiters=B,inside=none,map={K:S1}];A:getOrThrow[S1,runner=null];B:get[S1,runner=null];B:task.get[T1:NORMAL];B:outer[computeIfAbsent(K)->V];B:end;A:task.get[T1:NORMAL];A:get[S1,runner=null];A:task.get[T1:NORMAL];A:outer[computeIfAbsent(K)->V];A:end;main:read[get(K)->V]|outcome=completed|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Control · T6.5

Both pins return V then read back V on success. On failure the outer call throws E, get returns null and a fresh compute can install V. On the fix the supplier’s runner equals A inside the creator and is null on both exits, before the post-run result read. The parent lacks this supplier field.

On fresh stores let A’s creator return V or throw a specific ordinary exception E. Retain the identity of the running deferred supplier in each history. Two histories, creator-returns and creator-throws. The supplier is S1 in each; the retry after the failure makes S2.

The independent inputs V and E identify the two public outcomes. A passive read on the very same supplier distinguishes actual cleanup from the map replacing a successful entry.

Falsifier — Wrong public outcome on either pin, wrong owner inside the fixed creator, or a retained thread on either fixed exit.

Independent control — T6.3

- **parent** · finite original JVM · matched. {"return": "creator-returns: A:creator(K)[S1,no runner field];A:getOrThrow[S1];A:task.get[T1:NORMAL];A:get[S1];A:task.get[T1:NORMAL];A:outer[computeIfAbsent(K)->V];A:read[get(K)->V];A:end|outcome=completed|fallback=0 || creator-throws: A:creator(K)[S1,no runner field];A:threw[E=CreatorFailure@PendingValueRequests.fail<DeferredSupplier.run];A:getOrThrow[S1];A:task.get[T1:EXCEPTIONAL];A:outer[computeIfAbsent(K) threw E];A:get[S1];A:task.get[T1:EXCEPTIONAL];A:read[get(K)->null];A:get[S1];A:task.get[T1:EXCEPTIONAL];A:get[S1];A:task.get[T1:EXCEPTIONAL];A:creator(K)[S2,no runner field];A:getOrThrow[S2];A:task.get[T2:NORMAL];A:get[S2];A:task.get[T2:NORMAL];A:retry[computeIfAbsent(K)->V];A:read[get(K)->V];A:end|outcome=completed|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "creator-returns: A:creator(K)[S1,runner=A];A:getOrThrow[S1,runner=null];A:task.get[T1:NORMAL];A:get[S1,runner=null];A:task.get[T1:NORMAL];A:outer[computeIfAbsent(K)->V];A:read[get(K)->V];A:end|outcome=completed|fallback=0 || creator-throws: A:creator(K)[S1,runner=A];A:threw[E=CreatorFailure@PendingValueRequests.fail<DeferredSupplier.run];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:outer[computeIfAbsent(K) threw E];A:get[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:read[get(K)->null];A:get[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:get[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:creator(K)[S2,runner=A];A:getOrThrow[S2,runner=null];A:task.get[T2:NORMAL];A:get[S2,runner=null];A:task.get[T2:NORMAL];A:retry[computeIfAbsent(K)->V];A:read[get(K)->V];A:end|outcome=completed|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Challenge · T6.6

Parent reaches its own unfinished task at the inner read. On the fix the inner read rejects before waiting. The outer call, first post-failure read and removal throw the identical inner exception. The final read returns null.

Use the deprecated public getOrComputeIfAbsent for the outer call. Inside its creator call public get for K. Let any failure escape, then call get, remove, and get on K in that order. History older-compute-asks-get.

This crosses a second public boundary and exercises the other deferred-read method. The older API preserves creator failures. Removing the entry lets the final read test the resulting state independently.

Falsifier — A different owner on parent, or on fix a wait, a lost or substituted exception, or an entry surviving removal.

Independent control — T6.3

- **parent** · finite original JVM · matched. {"return": "A:creator(K)[S1,no runner field];A:getOrThrow[S1];A:task.get[T1:NEW,runner=A];A:parked[on=T1:NEW,runner=A,waiters=A,inside=T1,map={K:S1}]|outcome=self-wait|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "A:creator(K)[S1,runner=A];A:getOrThrow[S1,runner=A];A:threw[e1=PreconditionViolationException@Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.getOrThrow];A:inner[get(K) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:outer[getOrComputeIfAbsent(K) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:read[get(K) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:read[remove(K) threw e1];A:read[get(K)->null];A:end|outcome=completed|fallback=0|message(e1)=Thread [<A>] can not get the stored value for [CompositeKey[namespace=extensions, key=K]] while computing it."} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Remaining defect · T6.7

Both pins lack the property “recursive access reports the store’s precondition violation even if its key cannot be displayed.” Parent still reaches the self-wait. The fix rejects the access but formatting the diagnostic throws E, which escapes the inner and outer calls unchanged.

Repeat T6.1 with a key whose toString() throws a particular IllegalStateException E. Keep its identity, equality and hash behavior valid. An ordinary compute and read with this key must work on a fresh store. Record identities without formatting the key. History undisplayable-key: the ordinary compute and read use a second fresh store, on the same actor, before the measured call.

The public API accepts a non-null Object key. The guard formats its composite record before Commons constructs the precondition exception. This is a diagnostic robustness prediction outside the ordinary-key core claim.

Falsifier — A matched parent history yields the specified rejection, or the fix returns, waits, throws the precondition exception, or throws a different object from E.

Independent control — T6.3

- **parent** · finite original JVM · matched. {"return": "A:getOrThrow[S1];A:task.get[T1:NORMAL];A:get[S1];A:task.get[T1:NORMAL];A:ordinary[computeIfAbsent(U)->V];A:ordinary[get(U)->V];A:creator(U)[S2,no runner field];A:get[S2];A:task.get[T2:NEW,runner=A];A:parked[on=T2:NEW,runner=A,waiters=A,inside=T2,map={U:S2}]|outcome=self-wait|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "A:getOrThrow[S1,runner=null];A:task.get[T1:NORMAL];A:get[S1,runner=null];A:task.get[T1:NORMAL];A:ordinary[computeIfAbsent(U)->V];A:ordinary[get(U)->V];A:creator(U)[S2,runner=A];A:get[S2,runner=A];A:threw[E=IllegalStateException@UndisplayableKey.toString<DeferredSupplier.lambda$rejectSimpleDeadlock$0<Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.get];A:inner[computeIfAbsent(U) threw E];A:getOrThrow[S2,runner=null];A:task.get[T2:EXCEPTIONAL];A:outer[computeIfAbsent(U) threw E];A:end|outcome=completed|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Formal obligation · T6.8

Parent admits the self-wait edge, reproducible on its original JVM. On every registered fixed path the inner precondition exception precedes any task wait and the fallback cannot run.

T6.1 on original compiled classes, with one already-running actor, one nested call, empty store, ordinary key and sequential consistency. No external interruption or cancellation.

The nested caller is the only actor that can finish its pending computation. A blocked-terminal receipt binds that task and its creator frame. The independent cover checker verifies enabled schedules and terminal replays. T6.3 and T6.15 distinguish a different key and a different actor.

Falsifier — A legal fixed path waits or runs the fallback. Complete parent coverage excluding its self-wait refutes the parent prediction. Missing transitions leave coverage open.

Independent control — T6.15

- **parent** · open · open. First stop, `jdk-summary`: the call to java.lang.invoke.MethodHandle.linkToSpecial(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/invoke/MemberName;)I ran no Java frame and has no registered effect At `java.lang.invoke.DirectMethodHandle$Holder.invokeSpecial(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)I:11`, in run 0 of the exploration. [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/schedule-cover/T6.8/parent/receipt.json)
- **fix** · open · open. First stop, `jdk-summary`: the call to java.lang.invoke.MethodHandle.linkToSpecial(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/invoke/MemberName;)I ran no Java frame and has no registered effect At `java.lang.invoke.DirectMethodHandle$Holder.invokeSpecial(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)I:11`, in run 0 of the exploration. [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/schedule-cover/T6.8/fix/receipt.json)

### Variation · T6.9

The four other pairings of the two public compute methods with a nested compute or read for the same key behave as T6.1 and T6.6 do: on the parent the creator waits on its own unfinished task, and on the fix the nested call is rejected before any wait and the outer call throws the same exception.

Four histories on fresh stores, each for K with a counted fallback where the nested call takes one: computeIfAbsent whose creator calls getOrComputeIfAbsent (compute-asks-older-compute), computeIfAbsent whose creator calls get (compute-asks-get), getOrComputeIfAbsent whose creator calls computeIfAbsent (older-compute-asks-compute), and getOrComputeIfAbsent whose creator calls getOrComputeIfAbsent (older-compute-asks-older-compute).

computeIfAbsent installs a DeferredOptionalValue, whose presence check evaluates through DeferredSupplier.get(); getOrComputeIfAbsent installs a DeferredValue, which every later call evaluates through getOrThrow(). The change guards both reads, so the pairing decides only which read rejects.

Falsifier — A pairing on the parent returns or throws without a wait on the actor's own task, or on the fix waits, returns, runs a fallback, rejects in the other read, or lets a different exception escape the outer call.

Independent control — T6.3

- **parent** · finite original JVM · matched. {"return": "compute-asks-older-compute: A:creator(K)[S1,no runner field];A:get[S1];A:task.get[T1:NEW,runner=A];A:parked[on=T1:NEW,runner=A,waiters=A,inside=T1,map={K:S1}]|outcome=self-wait|fallback=0 || compute-asks-get: A:creator(K)[S1,no runner field];A:get[S1];A:task.get[T1:NEW,runner=A];A:parked[on=T1:NEW,runner=A,waiters=A,inside=T1,map={K:S1}]|outcome=self-wait|fallback=0 || older-compute-asks-compute: A:creator(K)[S1,no runner field];A:getOrThrow[S1];A:task.get[T1:NEW,runner=A];A:parked[on=T1:NEW,runner=A,waiters=A,inside=T1,map={K:S1}]|outcome=self-wait|fallback=0 || older-compute-asks-older-compute: A:creator(K)[S1,no runner field];A:getOrThrow[S1];A:task.get[T1:NEW,runner=A];A:parked[on=T1:NEW,runner=A,waiters=A,inside=T1,map={K:S1}]|outcome=self-wait|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "compute-asks-older-compute: A:creator(K)[S1,runner=A];A:get[S1,runner=A];A:threw[e1=PreconditionViolationException@Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.get];A:inner[getOrComputeIfAbsent(K) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:outer[computeIfAbsent(K) threw e1];A:end|outcome=completed|fallback=0|message(e1)=Thread [<A>] can not get the stored value for [CompositeKey[namespace=extensions, key=K]] while computing it. || compute-asks-get: A:creator(K)[S1,runner=A];A:get[S1,runner=A];A:threw[e1=PreconditionViolationException@Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.get];A:inner[get(K) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:outer[computeIfAbsent(K) threw e1];A:end|outcome=completed|fallback=0|message(e1)=Thread [<A>] can not get the stored value for [CompositeKey[namespace=extensions, key=K]] while computing it. || older-compute-asks-compute: A:creator(K)[S1,runner=A];A:getOrThrow[S1,runner=A];A:threw[e1=PreconditionViolationException@Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.getOrThrow];A:inner[computeIfAbsent(K) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:outer[getOrComputeIfAbsent(K) threw e1];A:end|outcome=completed|fallback=0|message(e1)=Thread [<A>] can not get the stored value for [CompositeKey[namespace=extensions, key=K]] while computing it. || older-compute-asks-older-compute: A:creator(K)[S1,runner=A];A:getOrThrow[S1,runner=A];A:threw[e1=PreconditionViolationException@Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.getOrThrow];A:inner[getOrComputeIfAbsent(K) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:outer[getOrComputeIfAbsent(K) threw e1];A:end|outcome=completed|fallback=0|message(e1)=Thread [<A>] can not get the stored value for [CompositeKey[namespace=extensions, key=K]] while computing it."} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Caller consequence · T6.10

A creator running for a root store that asks a child of that store for the same key meets the root's pending value: the parent waits on its own task through the child, and the fix rejects the child's call.

History child-asks-for-root-value: A makes child = root.newChild(), then calls root.computeIfAbsent for K; the creator calls child.computeIfAbsent for K with a counted fallback. map is the root's.

A store that holds no present value for a key reads its parent store's entry (getStoredValue), so the child's call evaluates the root's DeferredSupplier. The store is hierarchical by its public API (newChild(), getParent()).

Falsifier — On either pin the child's call returns or runs its fallback; the parent's wait is on another task than the root's; or the fix waits or lets a different exception escape.

Independent control — T6.3

- **parent** · finite original JVM · matched. {"return": "A:creator(K)[S1,no runner field];A:get[S1];A:task.get[T1:NEW,runner=A];A:parked[on=T1:NEW,runner=A,waiters=A,inside=T1,map={K:S1}]|outcome=self-wait|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "A:creator(K)[S1,runner=A];A:get[S1,runner=A];A:threw[e1=PreconditionViolationException@Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.get];A:inner[child.computeIfAbsent(K) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:outer[computeIfAbsent(K) threw e1];A:end|outcome=completed|fallback=0|message(e1)=Thread [<A>] can not get the stored value for [CompositeKey[namespace=extensions, key=K]] while computing it."} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Variation · T6.11

The request is also recognised two creators deep on one thread: K's creator computes L, and L's creator asks for K. The parent waits on K's task; the fix rejects the innermost call, and the same exception fails L's computation and then K's.

History two-levels: A calls computeIfAbsent for K; its creator calls computeIfAbsent for L; L's creator calls computeIfAbsent for K with a counted fallback. Each creator lets a failure through unchanged.

K's supplier keeps A as its runner while A runs L's creator, and the innermost call reads K's supplier, not L's.

Falsifier — On the fix the innermost call waits or returns, the call for L is the one rejected, or a different exception escapes either enclosing call; on the parent A is not seen waiting on K's task while inside both tasks.

Independent control — T6.3

- **parent** · finite original JVM · matched. {"return": "A:creator(K)[S1,no runner field];A:creator(L)[S2,no runner field];A:get[S1];A:task.get[T1:NEW,runner=A];A:parked[on=T1:NEW,runner=A,waiters=A,inside=T2+T1,map={K:S1,L:S2}]|outcome=self-wait|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "A:creator(K)[S1,runner=A];A:creator(L)[S2,runner=A];A:get[S1,runner=A];A:threw[e1=PreconditionViolationException@Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.get];A:inner[computeIfAbsent(K) threw e1];A:getOrThrow[S2,runner=null];A:task.get[T2:EXCEPTIONAL];A:inner[computeIfAbsent(L) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:outer[computeIfAbsent(K) threw e1];A:end|outcome=completed|fallback=0|message(e1)=Thread [<A>] can not get the stored value for [CompositeKey[namespace=extensions, key=K]] while computing it."} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Remaining defect · T6.12

Both pins lack the property “a put that does not return normally leaves the store as it was.” A put for K made by K's creator replaces K's pending entry with X and only then evaluates the entry it displaced. The parent's actor then waits on its own task with X already stored. On the fix put throws the precondition violation with X stored, the outer call throws the same exception, and get then returns X.

History compute-puts: A calls computeIfAbsent for K; its creator calls put(extensions, K, X) and lets a failure through; after the outer call A calls get for K. On the parent the store's map is read while A waits.

put() stores the new value with ConcurrentMap.put and then evaluates the previous StoredValue to return it. For a pending DeferredOptionalValue that evaluation is DeferredSupplier.get(), where the parent waits and the fix's guard throws. The guard's message says the thread cannot get the stored value; it does not say that the value was replaced.

Falsifier — Either pin leaves K's pending entry in the map when put does not return; the parent's put returns or throws; or the fix's put returns normally, waits, or leaves anything other than X for get to return.

Independent control — T6.14

- **parent** · finite original JVM · matched. {"return": "A:creator(K)[S1,no runner field];A:get[S1];A:task.get[T1:NEW,runner=A];A:parked[on=T1:NEW,runner=A,waiters=A,inside=T1,map={K:Value(X)}]|outcome=self-wait|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "A:creator(K)[S1,runner=A];A:get[S1,runner=A];A:threw[e1=PreconditionViolationException@Preconditions.condition<DeferredSupplier.rejectSimpleDeadlock<DeferredSupplier.get];A:inner[put(K,X) threw e1];A:getOrThrow[S1,runner=null];A:task.get[T1:EXCEPTIONAL];A:outer[computeIfAbsent(K) threw e1];A:read[get(K)->X];A:end|outcome=completed|fallback=0|message(e1)=Thread [<A>] can not get the stored value for [CompositeKey[namespace=extensions, key=K]] while computing it."} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Remaining defect · T6.13

Both pins lack the property “a request that only a creator waiting for the requester could answer is rejected.” When A's creator for K asks for L while B's creator for L asks for K, each waits on the other's unfinished task, on the parent and on the fix. The pull request limits itself to simple self-waits; this is the nearest case it leaves.

History two-creators: A calls computeIfAbsent for K and B computeIfAbsent for L on one store. Each stands at the first statement of its creator until both are there. Then A's creator calls computeIfAbsent for L and, once A is seen waiting, B's creator calls computeIfAbsent for K, each with a counted fallback. The line leaves the supplier's own runner field out on both pins, so the two revisions are predicted to give the same line. On the fix the task.get stop is at bytecode index 8, after the guard has returned.

rejectSimpleDeadlock() rejects only when the supplier's runner is the calling thread. Here each supplier's runner is the other actor, so both calls pass the guard and reach FutureTask.get() on a task that only the other actor can finish.

Falsifier — On either pin one of the nested calls throws, returns or runs its fallback, or a wait is on a task whose runner is not the other actor.

Independent control — T6.4

- **parent** · finite original JVM · matched. {"return": "A:creator(K)[S1];B:creator(L)[S2];A:get[S2];A:task.get[T2:NEW,runner=B];A:parked[on=T2:NEW,runner=B,waiters=A,inside=T1,map={K:S1,L:S2}];B:get[S1];B:task.get[T1:NEW,runner=A];B:parked[on=T1:NEW,runner=A,waiters=B,inside=T2,map={K:S1,L:S2}]|outcome=wait-cycle|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "A:creator(K)[S1];B:creator(L)[S2];A:get[S2];A:task.get[T2:NEW,runner=B];A:parked[on=T2:NEW,runner=B,waiters=A,inside=T1,map={K:S1,L:S2}];B:get[S1];B:task.get[T1:NEW,runner=A];B:parked[on=T1:NEW,runner=A,waiters=B,inside=T2,map={K:S1,L:S2}]|outcome=wait-cycle|fallback=0"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Control · T6.14

A put for K after K's computation has returned gives back V and stores X on both pins.

History put-after-return, public calls only: A calls computeIfAbsent for K (the creator returns V), then put(extensions, K, X), then get.

The same put on a completed value: the previous entry evaluates with no wait and no guard. It shows that the put of T6.12 fails for the pending entry, not for the key or the value.

Falsifier — put returns anything but V or throws, or get returns anything but X, on either pin.

Independent control — T6.5

- **parent** · finite original JVM · matched. {"return": "outer=V|put=V|get=X"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)
- **fix** · finite original JVM · matched. {"return": "outer=V|put=V|get=X"} [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/observations.json)

### Control · T6.15

On both revisions the independent requester receives the published V. In every completed schedule A and B return V, a subsequent get returns V and the fallback count is zero. On each revision at least one explored schedule must show B waiting for the unfinished store task owned by A and then resuming after publication.

Sequential consistency, two already-running actors and an initially empty store. A computes K and opens a one-way admission gate inside its creator. B makes one compute for K after the gate opens. A is free to publish V without any action by B. Explore all enabled schedules from that initial state. No interruptions, cancellation or other writers.

A has already installed the mapping before B can enter. Only A can publish V. Match the original task and actor identities in the wait and completion records. A late cache hit also returns V. The directed T6.4 histories establish the distinguishing intermediate state independently.

Falsifier — Either revision rejects B, runs its fallback, allows an early result, yields a different reference or reaches a genuine terminal with B still waiting for the published value. Missing evidence of an actual product wait leaves that part open.

Independent control — T6.4

- **parent** · open · open. First stop, `jdk-summary`: the call to java.lang.invoke.MethodHandle.linkToSpecial(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/invoke/MemberName;)I ran no Java frame and has no registered effect At `java.lang.invoke.DirectMethodHandle$Holder.invokeSpecial(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)I:11`, in run 0 of the exploration. [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/schedule-cover/T6.15/parent/receipt.json)
- **fix** · open · open. First stop, `jdk-summary`: the call to java.lang.invoke.MethodHandle.linkToSpecial(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/invoke/MemberName;)I ran no Java frame and has no registered effect At `java.lang.invoke.DirectMethodHandle$Holder.invokeSpecial(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)I:11`, in run 0 of the exploration. [Evidence](runs/20261208-181053-pr-junit-framework-6-review-d8901165/schedule-cover/T6.15/fix/receipt.json)

## Preservation and coverage

Registered controls include T6.3, T6.4, T6.5, T6.14, T6.15.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 3 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 339.0 minutes after submission.

Attempt `20261208-181053-pr-junit-framework-6-review-e8fa692f` used an earlier registration. [Original execution](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/execution.json)

Attempt `20261208-181053-pr-junit-framework-6-review-e8fa692f` ran under revision 1 of the plan, and is graded against it: none of its 26 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261208-181053-pr-junit-framework-6-review-e8fa692f` job specification](../../../../../../../jobs/2026/12/08/20261208-181053-pr-junit-framework-6-review-e8fa692f.json)

[`20261208-181053-pr-junit-framework-6-review-d8901165` job specification](../../../../../../../jobs/2026/12/08/20261208-181053-pr-junit-framework-6-review-d8901165.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261208-181053-pr-junit-framework-6-review-d8901165/fresh-builds.json)

- fix junit-platform-commons-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- fix junit-platform-engine-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent junit-platform-commons-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF
- parent junit-platform-engine-6.2.0-SNAPSHOT.jar: changed META-INF/MANIFEST.MF

[Execution record and original classpath](runs/20261208-181053-pr-junit-framework-6-review-d8901165/execution.json)

Assisted reassessment, round 2, assessor version 2. Its predecessor is the first review of this comparison, verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/review.md at repository revision 475cb61c16bce5b6e0cde6ee341a836af859ea2d, with its plan verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/plan.json (SHA-256 5e3162be6689290f6c25f4f0a8354e0e9676d3d6653a6dcba6a975173131e6f5) and its first attempt verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/first-attempt.json. Retain the 13 original caller questions and their exact predicted readings on each pin. The predecessor recorded 26 matches and zero states or transitions on the formal route. The caller's two sources, its thirteen histories (public/comparison.json) and the runtime manifest are byte-for-byte copies under this assessment's public/ folder, which the route's asset now names; the sealed first review's folder is read and not written.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
