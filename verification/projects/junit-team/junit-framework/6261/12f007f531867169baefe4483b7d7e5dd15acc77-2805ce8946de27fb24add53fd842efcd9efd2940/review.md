# Proof Workflow review

When does a caller waiting for a namespaced store value depend on its own unfinished computation?

**Primary intent — open on both revisions.** its file is in the working copy and in no commit of the queue: commit it to queue it

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 2** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-junit-framework-6261-eae66ae90e00-brief`), 2026-12-08T15:00:17Z: Six claims are added (T6.9 to T6.14), the seven measured claims of the brief get the line their observer must return, the caller's class path is pinned with three providers, and one question for the maintainers is added. Why: Registered before any history ran and before any job, from the two original store classes read index by index and from the two pinned sources. (1) T6.1 to T6.7 keep their statements, bases and falsifiers; their expected values, which were descriptions, are now the exact line of the observer: every stop of the actor at the supplier's two reads and at the FutureTask.get() inside them, the first throw of a tracked exception with the frames under it, each public call's result by identity, and for a wait the task the actor is parked on, that task's runner and wait list, and the store's map. A line that matches therefore shows that the wait or the rejection was seen where the claim says. T6.4 runs both orders of return after publication, and T6.5 both exits. (2) T6.9: the four other pairings of the two public compute methods with a nested compute or read, since the change guards two reads and the brief's rows exercise one pairing each. (3) T6.10: the nested call made on a child store, which reads the root's pending value. (4) T6.11: the request made two creators deep on one thread. (5) T6.12, Remaining defect, with its control T6.14: put() stores its value before it evaluates the entry it displaced, so a put for the key being computed changes the store and then waits (parent) or throws (fix). (6) T6.13, Remaining defect: two creators that ask for each other's key wait on each other on both pins; the guard compares one supplier's runner with the calling thread. Its control is T6.4. (7) The class path is the receipt's three entries a side in their order, written out because the handoff names no sides, with the store, its DeferredSupplier and Commons' Preconditions as providers. (8) One question: whether a put for the key being computed is meant to take effect before the call is rejected. T6.8 is unchanged. Changes: check, control, observation, prediction, question. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`pr-junit-framework-6261-eae66ae90e00-brief`), 2026-12-08T15:21:48Z: T6.13's registered line no longer carries the supplier's runner field, so it is the same line on both revisions. No other claim changes. Why: Registered after job 20261207-224406-pr-junit-framework-6-review-7a5f0e13, which observed T6.13 as revision 1 registered it on both pins: A waits on L's task, whose runner is B, and B waits on K's task, whose runner is A. The two registered lines differed in one reading only, the supplier's own runner field, which the fix's class declares and the parent's does not (creator(K)[S1,runner=A] against creator(K)[S1,no runner field], get[S2,runner=B] against get[S2]). A review reads any difference between the two observations of a Remaining defect as a change made by the merge and heads it as a candidate regression; for T6.13 that would be wrong, since the pull request leaves this wait as it was. The behaviour predicted is unchanged. The history two-creators now leaves that field out of its stops on both pins; the runner FutureTask itself records, which both pins have, stays in the line, and on the fix the task.get stop still lies after the guard. T6.7 and T6.12 keep their lines: there the two revisions do differ, the parent waits and the fix throws. The caller changes with the line, so every history runs again in a new job. Changes: check, prediction, question. **Made after results were collected** for what it registers (`20261207-224406-pr-junit-framework-6-review-7a5f0e13`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/2.json)

## Maintainer input

- Is a put for the key whose value is being computed, made by that value's creator, meant to replace the pending entry before the call is rejected? On the fix put() throws the precondition violation after it has stored its value (T6.12).

**Parent `12f007f53186`.** Open. its file is in the working copy and in no commit of the queue: commit it to queue it

**Landed revision `2805ce8946de`.** Open. its file is in the working copy and in no commit of the queue: commit it to queue it

[Landed comparison](https://github.com/junit-team/junit-framework/compare/12f007f531867169baefe4483b7d7e5dd15acc77...2805ce8946de27fb24add53fd842efcd9efd2940) · [Submitted PR](https://github.com/junit-team/junit-framework/pull/6261) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · T6.1

The parent lacks prompt rejection. A waits on the unfinished task whose runner is A. On the fix the inner call throws org.junit.platform.commons.PreconditionViolationException before any task wait. Its diagnostic identifies A and the namespace/key. The same exception escapes the outer call. The fallback never runs on either pin.

A enters its creator and makes the second call for K before it can return V. History compute-asks-compute: both calls are computeIfAbsent for K.

Only this creator can finish its own task, and the nested call must finish before the creator can return. The landed public regression asserts the exception and diagnostic.

Falsifier — Another runner owns the parent’s awaited task, the fix first waits, the inner call returns, a fallback runs, or the exception type, origin, identity or diagnostic differs.

Independent control — T6.3

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Variation · T6.2

Both pins return V from the outer call, then V from the second call, then V from get("extensions", K). Fallback count is zero.

Reverse only the order of the second call and creator completion. A now makes that same call immediately after the outer call returns. History second-call-after-return, public calls only.

The documented operation returns an existing non-null mapping. The first call installed V.

Falsifier — Wrong return identity or order, an exception, or a fallback invocation on either pin.

Independent control — T6.3

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Control · T6.3

Both pins enter K’s creator, enter L’s creator, return W from the inner call, then V from the outer call. Each creator runs once. Subsequent get calls for K then L return V then W.

Keep the nesting. Give the inner call an unequal key L whose hash also equals 42. Its creator returns W. History unequal-key-same-hash, public calls only: events lists the two creator entries and the two returns in order.

The store identifies entries by namespace and key equality. A hash collision can select the same map bucket for two different keys. The unchanged upstream test covers that distinction.

Falsifier — False rejection, either missing call, a swapped or missing value, or a different nested return order.

Independent control — T6.4

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Control · T6.4

Both pins allow B to wait. After the creator returns V and the task publishes it, both public calls return V, B’s fallback count is zero, and a read after both calls returns V.

A’s creator is held before returning V. A second already-running actor B requests the same key with the counted fallback. Verify B is waiting on A’s actual pending task, then release A. Two histories, second-waiter-creator-first and second-waiter-waiter-first: in both A stands at the first statement of its creator while B is seen waiting; in the first A then returns before B goes on, in the second B returns while A stands at the entry of its own result read, after its task has published V. The read after both calls is made by the second JVM's main thread.

An independent creator can finish this task. The thread-safe store shares a single computation for the key. The pinned race test checks a single creator but does not require an observed wait.

Falsifier — B throws or returns while A is still held inside the creator, a second creator runs, or the published result differs. A confirmed wait with no path to resume after publication also refutes the claim.

Independent control — T6.3

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Control · T6.5

Both pins return V then read back V on success. On failure the outer call throws E, get returns null and a fresh compute can install V. On the fix the supplier’s runner equals A inside the creator and is null on both exits, before the post-run result read. The parent lacks this supplier field.

On fresh stores let A’s creator return V or throw a specific ordinary exception E. Retain the identity of the running deferred supplier in each history. Two histories, creator-returns and creator-throws. The supplier is S1 in each; the retry after the failure makes S2.

The independent inputs V and E identify the two public outcomes. A passive read on the very same supplier distinguishes actual cleanup from the map replacing a successful entry.

Falsifier — Wrong public outcome on either pin, wrong owner inside the fixed creator, or a retained thread on either fixed exit.

Independent control — T6.3

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Challenge · T6.6

Parent reaches its own unfinished task at the inner read. On the fix the inner read rejects before waiting. The outer call, first post-failure read and removal throw the identical inner exception. The final read returns null.

Use the deprecated public getOrComputeIfAbsent for the outer call. Inside its creator call public get for K. Let any failure escape, then call get, remove, and get on K in that order. History older-compute-asks-get.

This crosses a second public boundary and exercises the other deferred-read method. The older API preserves creator failures. Removing the entry lets the final read test the resulting state independently.

Falsifier — A different owner on parent, or on fix a wait, a lost or substituted exception, or an entry surviving removal.

Independent control — T6.3

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Remaining defect · T6.7

Both pins lack the property “recursive access reports the store’s precondition violation even if its key cannot be displayed.” Parent still reaches the self-wait. The fix rejects the access but formatting the diagnostic throws E, which escapes the inner and outer calls unchanged.

Repeat T6.1 with a key whose toString() throws a particular IllegalStateException E. Keep its identity, equality and hash behavior valid. An ordinary compute and read with this key must work on a fresh store. Record identities without formatting the key. History undisplayable-key: the ordinary compute and read use a second fresh store, on the same actor, before the measured call.

The public API accepts a non-null Object key. The guard formats its composite record before Commons constructs the precondition exception. This is a diagnostic robustness prediction outside the ordinary-key core claim.

Falsifier — A matched parent history yields the specified rejection, or the fix returns, waits, throws the precondition exception, or throws a different object from E.

Independent control — T6.3

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Formal obligation · T6.8

Parent admits the self-wait edge, reproducible on its original JVM. On every registered fixed path the inner precondition exception precedes any task wait and the fallback cannot run.

T6.1 on original compiled classes, with one already-running actor, one nested call, empty store, ordinary key and sequential consistency. No external interruption or cancellation.

The waiter, task and completing actor have identities independent of the clock. T6.3 tests task identity and T6.4 tests actor identity.

Falsifier — A legal fixed path waits or runs the fallback. Complete parent coverage excluding its self-wait refutes the parent prediction. Missing transitions leave coverage open.

Independent control — T6.3

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Variation · T6.9

The four other pairings of the two public compute methods with a nested compute or read for the same key behave as T6.1 and T6.6 do: on the parent the creator waits on its own unfinished task, and on the fix the nested call is rejected before any wait and the outer call throws the same exception.

Four histories on fresh stores, each for K with a counted fallback where the nested call takes one: computeIfAbsent whose creator calls getOrComputeIfAbsent (compute-asks-older-compute), computeIfAbsent whose creator calls get (compute-asks-get), getOrComputeIfAbsent whose creator calls computeIfAbsent (older-compute-asks-compute), and getOrComputeIfAbsent whose creator calls getOrComputeIfAbsent (older-compute-asks-older-compute).

computeIfAbsent installs a DeferredOptionalValue, whose presence check evaluates through DeferredSupplier.get(); getOrComputeIfAbsent installs a DeferredValue, which every later call evaluates through getOrThrow(). The change guards both reads, so the pairing decides only which read rejects.

Falsifier — A pairing on the parent returns or throws without a wait on the actor's own task, or on the fix waits, returns, runs a fallback, rejects in the other read, or lets a different exception escape the outer call.

Independent control — T6.3

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Caller consequence · T6.10

A creator running for a root store that asks a child of that store for the same key meets the root's pending value: the parent waits on its own task through the child, and the fix rejects the child's call.

History child-asks-for-root-value: A makes child = root.newChild(), then calls root.computeIfAbsent for K; the creator calls child.computeIfAbsent for K with a counted fallback. map is the root's.

A store that holds no present value for a key reads its parent store's entry (getStoredValue), so the child's call evaluates the root's DeferredSupplier. The store is hierarchical by its public API (newChild(), getParent()).

Falsifier — On either pin the child's call returns or runs its fallback; the parent's wait is on another task than the root's; or the fix waits or lets a different exception escape.

Independent control — T6.3

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Variation · T6.11

The request is also recognised two creators deep on one thread: K's creator computes L, and L's creator asks for K. The parent waits on K's task; the fix rejects the innermost call, and the same exception fails L's computation and then K's.

History two-levels: A calls computeIfAbsent for K; its creator calls computeIfAbsent for L; L's creator calls computeIfAbsent for K with a counted fallback. Each creator lets a failure through unchanged.

K's supplier keeps A as its runner while A runs L's creator, and the innermost call reads K's supplier, not L's.

Falsifier — On the fix the innermost call waits or returns, the call for L is the one rejected, or a different exception escapes either enclosing call; on the parent A is not seen waiting on K's task while inside both tasks.

Independent control — T6.3

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Remaining defect · T6.12

Both pins lack the property “a put that does not return normally leaves the store as it was.” A put for K made by K's creator replaces K's pending entry with X and only then evaluates the entry it displaced. The parent's actor then waits on its own task with X already stored. On the fix put throws the precondition violation with X stored, the outer call throws the same exception, and get then returns X.

History compute-puts: A calls computeIfAbsent for K; its creator calls put(extensions, K, X) and lets a failure through; after the outer call A calls get for K. On the parent the store's map is read while A waits.

put() stores the new value with ConcurrentMap.put and then evaluates the previous StoredValue to return it. For a pending DeferredOptionalValue that evaluation is DeferredSupplier.get(), where the parent waits and the fix's guard throws. The guard's message says the thread cannot get the stored value; it does not say that the value was replaced.

Falsifier — Either pin leaves K's pending entry in the map when put does not return; the parent's put returns or throws; or the fix's put returns normally, waits, or leaves anything other than X for get to return.

Independent control — T6.14

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Remaining defect · T6.13

Both pins lack the property “a request that only a creator waiting for the requester could answer is rejected.” When A's creator for K asks for L while B's creator for L asks for K, each waits on the other's unfinished task, on the parent and on the fix. The pull request limits itself to simple self-waits; this is the nearest case it leaves.

History two-creators: A calls computeIfAbsent for K and B computeIfAbsent for L on one store. Each stands at the first statement of its creator until both are there. Then A's creator calls computeIfAbsent for L and, once A is seen waiting, B's creator calls computeIfAbsent for K, each with a counted fallback. The line leaves the supplier's own runner field out on both pins, so the two revisions are predicted to give the same line. On the fix the task.get stop is at bytecode index 8, after the guard has returned.

rejectSimpleDeadlock() rejects only when the supplier's runner is the calling thread. Here each supplier's runner is the other actor, so both calls pass the guard and reach FutureTask.get() on a task that only the other actor can finish.

Falsifier — On either pin one of the nested calls throws, returns or runs its fallback, or a wait is on a task whose runner is not the other actor.

Independent control — T6.4

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

### Control · T6.14

A put for K after K's computation has returned gives back V and stores X on both pins.

History put-after-return, public calls only: A calls computeIfAbsent for K (the creator returns V), then put(extensions, K, X), then get.

The same put on a completed value: the previous entry evaluates with no wait and no guard. It shows that the put of T6.12 fails for the pending entry, not for the key or the value.

Falsifier — put returns anything but V or throws, or get returns anything but X, on either pin.

Independent control — T6.5

- **parent** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it
- **fix** · open · open. its file is in the working copy and in no commit of the queue: commit it to queue it

## Preservation and coverage

Registered controls include T6.3, T6.4, T6.5, T6.14.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

3 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 993.1 minutes after submission.

Earlier stop in `20261207-224406-pr-junit-framework-6-review-8a25fe46`. declared output verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/runs was not produced

[`20261207-224406-pr-junit-framework-6-review-8a25fe46` job specification](../../../../../jobs/2026/12/07/20261207-224406-pr-junit-framework-6-review-8a25fe46.json)

Attempt `20261207-224406-pr-junit-framework-6-review-7a5f0e13` used an earlier registration. [Original execution](runs/20261207-224406-pr-junit-framework-6-review-7a5f0e13/execution.json)

Attempt `20261207-224406-pr-junit-framework-6-review-7a5f0e13` ran under revision 1 of the plan, and is graded against it: none of its 26 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[First failed operation](runs/20261207-224406-pr-junit-framework-6-review-7a5f0e13/first-stop.json)

[`20261207-224406-pr-junit-framework-6-review-7a5f0e13` job specification](../../../../../jobs/2026/12/07/20261207-224406-pr-junit-framework-6-review-7a5f0e13.json)

Earlier stop in `20261207-224406-pr-junit-framework-6-review-e584a0fc`. its file is in the working copy and in no commit of the queue: commit it to queue it

[Execution record and original classpath](runs/20261207-224406-pr-junit-framework-6-review-7a5f0e13/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
