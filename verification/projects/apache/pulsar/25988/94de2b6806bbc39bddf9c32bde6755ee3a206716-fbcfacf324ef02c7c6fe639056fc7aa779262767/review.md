# Proof Workflow review

Which threshold triggers share the pending eviction, and what happens when the worker, periodic pass or size threshold moves between calls?

## What this review found

**Left in place by the pull request — 3.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `T2.7` · Both lack pending-job coalescing across the periodic pass: both inserts return true, size becomes 101, and two threshold jobs are pending in order [A,B]. Exclude the periodic pass from that count. Both revisions returned `inserted=[true,true]|sizeAfterTimer=100|finalSize=101|thresholdJobsStarted=0|thresholdJobsPending=[A,B]`. [Claim](#remaining-defect--t27) · [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json) · candidate [`RC-153b6e4e8d`](../../../../../review-candidates.md#rc-153b6e4e8d)
- `T2.8` · On both, the documented ability to obtain the in-progress future is absent at the new threshold. B returns empty, A's future is still incomplete and the log is [A]. Draining A completes its original future normally. Both revisions returned `secondPresent=false|firstStillPending=true|jobs=[A]|firstCompletedNormallyOnDrain=true`. [Claim](#remaining-defect--t28) · [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json) · candidate [`RC-ad7f9728d7`](../../../../../review-candidates.md#rc-ad7f9728d7)
- `T2.11` · Both lose the trigger of an insertion that meets a completed, uncleared marker: C's insert returns true at size 100, the executor accepts no job for it, a trigger there returns A's already completed future, and when A's job ends no threshold job is pending at 100 bytes. The same insertion after clearing is accepted, [A,D]. Both revisions returned `inserted=[true,true]|sizeInWindow=100|jobsInWindow=[A]|windowHandle=same-completed|pendingAfterWorker=[]|sizeAfterWorker=100|jobsAfterClearing=[A,D]|gate=completed-not-cleared`. [Claim](#remaining-defect--t211) · [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json) · candidate [`RC-c91e199513`](../../../../../review-candidates.md#rc-c91e199513)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** First stop, `jdk-summary`: `java/util/concurrent/atomic/AtomicReference.get:()Ljava/lang/Object;` at bytecode index 27 of `triggerEvictionWhenNeeded()Ljava/util/Optional;`, the marker read. The frozen compiled-interval route (`examples/tools/targets/frame_transfer.py`) answers "unsupported frame transfer at triggerEvictionWhenNeeded PC 27": it steps a local reference store and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of a `java.util.concurrent` class. Of the 37 instructions of the entry it steps 3, and from the entry it first refuses bytecode index 0 (`aload_0`). The monitor route does not admit the entry either ("counter requires entry descriptor ()I, found ()Ljava/util/Optional;"). No schedule was covered and no witness produced (0 states, 0 transitions).

| Subject | Registered method |
|---|---|
| shipped-runtime | controlled-schedule |

[Pinned source and consumers](routing.json)

**Plan in force: revision 2** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`single-pr-pulsar-25988-5088fbc04987-brief`), 2026-12-08T09:31:14Z: The predicted tuples of T2.1, T2.2 and T2.6 end with the schedule event their observer must have seen (gate=both-read-empty, gate=selected-then-cleared), and the route pins the caller's launch manifest, public/runtime.json, by its SHA-256. Why: The brief and the plan's fixture require the prefix of these three histories to be witnessed at the original method's own instructions and a trial that misses it to be rejected. The observer stops A and then B at the first instruction of the empty-marker branch of triggerEvictionWhenNeeded (line 145 on both pins) and reads that the marker and each thread's local are null, or stops B at the return (line 152) holding the marker's own object and reads the marker empty after A's work ran. With the event in the predicted tuple a matching observation carries its witness, and a history whose prefix was not seen cannot match on either pin. The manifest writes out the ordered class path of module managed-ledger as receipt 9552c2c0497a records it (python3 jobs/classpath.py write 9552c2c0497a --module managed-ledger): 143 entries a side. No claim, domain, control or falsifier changes. No history has run and no job exists. Changes: observation, prediction. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`single-pr-pulsar-25988-5088fbc04987-brief`), 2026-12-08T11:16:06Z: A further claim, T2.11 (Remaining defect), with its maintainer question: on both revisions an insertion that arrives after a threshold job completed its future and before it cleared the marker gets no eviction cycle. Its history, domain, control (T2.4), falsifier and predicted tuple are registered; no other claim changes. Why: The code under change gives the reason. The job's body ends with evictionCompletionFuture.complete(null) and then evictionInProgress.set(null) (line 165 and line 166 of both pins; bytecode index 6 and index 15 of lambda$triggerEvictionToMakeSpace$0). Between them the marker still names the completed future, and triggerEvictionWhenNeeded on both pins returns a non-null marker without submitting. The job has by then finished its eviction, so an insertion there is above the threshold with no cycle that looks at the cache after it, and when the job clears the marker nothing is pending. T2.6 does not read this: there B selected the handle before the job ran. The observer stops the worker at the first instruction the class file records for line 166 of the job's body (index 10), reads through the debugger that the marker's future has a result, and reads again before releasing the worker that the marker still holds that future. The first job (20261207-223121-pr-pulsar-25988-5088-review-a9f129ca) measured T2.1 to T2.8 and the frozen library's first stop for T2.9 and T2.10; its review is kept as review-under-revision-1.md. Nothing of T2.11 has run: its history was written and compiled only. Changes: question. **Made after results were collected** for what it registers (`20261207-223121-pr-pulsar-25988-5088-review-a9f129ca`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/2.json)

## Maintainer input

- Does the return documentation promise the in-progress handle even if a configuration change raises the threshold above the current size (T2.8)?
- Is an insertion above the threshold that meets a completed, not yet cleared marker meant to get no eviction cycle of its own, until the next insertion or periodic pass (T2.11)?

**Parent `94de2b6806bb`.** The original JVM observation was `{"return": "present=both|owners=[A,B]|same=false|done=[false,false]|jobs=[A,B]|gate=both-read-empty"}`.

**Landed revision `fbcfacf324ef`.** The original JVM observation was `{"return": "present=both|owners=[A,A]|same=true|done=[false,false]|jobs=[A]|gate=both-read-empty"}`.

[Landed comparison](https://github.com/apache/pulsar/compare/94de2b6806bbc39bddf9c32bde6755ee3a206716...fbcfacf324ef02c7c6fe639056fc7aa779262767) · [Submitted PR](https://github.com/apache/pulsar/pull/25988) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · T2.1

Parent lacks single ownership and returns two present, distinct pending futures and [A,B]. Fix: two present references to A's one pending future and [A].

Both callers have read empty. Release A, then B. Read both optionals and the executor log.

One pending cycle needs one submission and one completion handle. On the parent B's update can clear A's marker and B can then install its own.

Falsifier — With the prefix witnessed, a different ordered admission log, a missing or completed future, or the wrong reference equality on either side.

Independent control — T2.5

- **parent** · finite original JVM · matched. {"return": "present=both|owners=[A,B]|same=false|done=[false,false]|jobs=[A,B]|gate=both-read-empty"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)
- **fix** · finite original JVM · matched. {"return": "present=both|owners=[A,A]|same=true|done=[false,false]|jobs=[A]|gate=both-read-empty"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)

### Variation · T2.2

Parent: two distinct pending futures and [B,A]. Fix: both receive B's one pending future and the log is [B].

Repeat T2.1, changing only release order to B, then A.

The first installer owns the job. The receiver, size, earlier reads and worker gate are identical.

Falsifier — In the witnessed reversal the wrong caller submits, a future is absent or complete, or identity or job count differs from the prediction.

Independent control — T2.5

- **parent** · finite original JVM · matched. {"return": "present=both|owners=[A,B]|same=false|done=[false,false]|jobs=[B,A]|gate=both-read-empty"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)
- **fix** · finite original JVM · matched. {"return": "present=both|owners=[B,B]|same=true|done=[false,false]|jobs=[B]|gate=both-read-empty"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)

### Control · T2.3

Both return empty, leave size 97 and accept zero jobs.

Prime 97 bytes and lower the maximum to 100 as above. Call the adapter once with no pending job.

A fresh idle cache at 97 is below the 98-byte threshold.

Falsifier — A present optional, a submission, or a size change.

Independent control — T2.5

- **parent** · finite original JVM · matched. {"return": "present=false|size=97|jobs=[]"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)
- **fix** · finite original JVM · matched. {"return": "present=false|size=97|jobs=[]"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)

### Control · T2.4

Both: A's pending future completes normally, size stays 99, B receives a distinct pending future and the cumulative log is [A,B].

At 99 bytes call A, run its queued runnable all the way through real cleanup, then call B.

Completion followed by clearing ends A's ownership. The next above-threshold call can own a new cycle.

Falsifier — A fails to complete, B reuses A's future, or B fails to submit exactly one new job after cleanup.

Independent control — T2.3

- **parent** · finite original JVM · matched. {"return": "firstPending=true|firstCompletedNormally=true|sizeAfterWorker=99|freshPending=true|same=false|jobs=[A,B]"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)
- **fix** · finite original JVM · matched. {"return": "firstPending=true|firstCompletedNormally=true|sizeAfterWorker=99|freshPending=true|same=false|jobs=[A,B]"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)

### Control · T2.5

Both return true twice. At size 98 the log is [], then at 99 it is [Y].

Start at 97 of 100 bytes. Use only public inserts at two new positions. X adds one byte, then Y adds one. Read the size and cumulative executor log at each return.

The threshold is strict. The executor records actual admissions independently of any returned future.

Falsifier — A false insertion, a different size, admission at equality, or anything other than Y's one job after crossing.

Independent control — T2.3

- **parent** · finite original JVM · matched. {"return": "inserted=[true,true]|sizes=[98,99]|jobsAt98=[]|jobsAt99=[Y]"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)
- **fix** · finite original JVM · matched. {"return": "inserted=[true,true]|sizes=[98,99]|jobsAt98=[]|jobsAt99=[Y]"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)

### Challenge · T2.6

Both: B returns A's identical, now normally completed future, size is 99 and the log stays [A].

A owns a pending job at 99 bytes. Pause B after it reads A's non-null future. Run A's real worker to completion and through marker clearing, then let B return.

B already selected the completion handle. Ending the cycle before B returns changes the state of that same object.

Falsifier — A fresh or empty result from B, an incomplete or exceptional future, or a second submission.

Independent control — T2.4

- **parent** · finite original JVM · matched. {"return": "same=true|completedNormally=true|size=99|jobs=[A]|gate=selected-then-cleared"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)
- **fix** · finite original JVM · matched. {"return": "same=true|completedNormally=true|size=99|jobs=[A]|gate=selected-then-cleared"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)

### Remaining defect · T2.7

Both lack pending-job coalescing across the periodic pass: both inserts return true, size becomes 101, and two threshold jobs are pending in order [A,B]. Exclude the periodic pass from that count.

A periodic pass is already first in the executor queue. Before running it, A publicly inserts one byte at size 99. Run only that periodic pass. Check size is still 100 and A's threshold job has never run. B publicly inserts one byte at a new position.

While A's job is queued, the periodic method installs its own future and clears the marker on exit. The executor ledger independently establishes that A's job is still outstanding.

Falsifier — Given fresh entries, size 100 after the pass, and zero threshold-job starts, B joins the existing work and leaves only [A], or the predicted two admissions cannot occur in this order.

Independent control — T2.5

- **parent** · finite original JVM · matched. {"return": "inserted=[true,true]|sizeAfterTimer=100|finalSize=101|thresholdJobsStarted=0|thresholdJobsPending=[A,B]"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)
- **fix** · finite original JVM · matched. {"return": "inserted=[true,true]|sizeAfterTimer=100|finalSize=101|thresholdJobsStarted=0|thresholdJobsPending=[A,B]"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)

### Remaining defect · T2.8

On both, the documented ability to obtain the in-progress future is absent at the new threshold. B returns empty, A's future is still incomplete and the log is [A]. Draining A completes its original future normally.

A owns a pending job at 99 bytes. Raise the maximum from 100 to 200, then call B through the adapter before running A.

The method's return documentation includes eviction already in progress. Raising the threshold to 196 changes eligibility for new work while leaving accepted work pending. This concerns the package-level return contract.

Falsifier — B receives A's future while below the new threshold, the update settles A, or another job appears.

Independent control — T2.4

- **parent** · finite original JVM · matched. {"return": "secondPresent=false|firstStillPending=true|jobs=[A]|firstCompletedNormallyOnDrain=true"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)
- **fix** · finite original JVM · matched. {"return": "secondPresent=false|firstStillPending=true|jobs=[A]|firstCompletedNormallyOnDrain=true"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)

### Formal obligation · T2.9

Parent lacks universal coalescing, with a replayable T2.1 or T2.2 witness. On the fix every complete schedule returns one shared pending future and admits exactly the installer's job.

Two already-running actors, one above-threshold trigger each, no timer or cleanup. Cover every enabled sequentially consistent (SC) schedule of the bound original method. Read both results and every admission.

Match the observer's trace and exact references to the installer in the executed path. A serial pair must still coalesce on the parent.

Falsifier — A legal fix schedule with a different readback or stuck calls, a missing enabled edge in a claimed cover, or a claimed parent witness that fails on original Java.

Independent control — T2.5

- **parent** · open · open. First stop, `jdk-summary`: `java/util/concurrent/atomic/AtomicReference.get:()Ljava/lang/Object;` at bytecode index 27 of `triggerEvictionWhenNeeded()Ljava/util/Optional;`, the marker read. The frozen compiled-interval route (`examples/tools/targets/frame_transfer.py`) answers "unsupported frame transfer at triggerEvictionWhenNeeded PC 27": it steps a local reference store and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of a `java.util.concurrent` class. Of the 37 instructions of the entry it steps 3, and from the entry it first refuses bytecode index 0 (`aload_0`). The monitor route does not admit the entry either ("counter requires entry descriptor ()I, found ()Ljava/util/Optional;"). No schedule was covered and no witness produced (0 states, 0 transitions). [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/shared-eviction-coverage/parent.json)
- **fix** · open · open. First stop, `jdk-summary`: `java/util/concurrent/atomic/AtomicReference.get:()Ljava/lang/Object;` at bytecode index 27 of `triggerEvictionWhenNeeded()Ljava/util/Optional;`, the marker read. The frozen compiled-interval route (`examples/tools/targets/frame_transfer.py`) answers "unsupported frame transfer at triggerEvictionWhenNeeded PC 27": it steps a local reference store and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of a `java.util.concurrent` class. Of the 41 instructions of the entry it steps 3, and from the entry it first refuses bytecode index 0 (`aload_0`). The monitor route does not admit the entry either ("counter requires entry descriptor ()I, found ()Ljava/util/Optional;"). No schedule was covered and no witness produced (0 states, 0 transitions). [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/shared-eviction-coverage/fix.json)

### Induction · T2.10

Parent violates the invariant within one epoch. On the fix only the installer may submit, the marker names that future until its owner's cleanup clears it, and a caller that selected it returns it even if it has since completed. Predict this for arbitrarily many successive epochs with the registered actors.

Start empty. Reuse two already-running callers over successive epochs, letting the executor run accepted work once. Distinguish installation, submission, observation, completion and clearing. No timer or external writer.

Define an epoch from successful installation through its owner's clearing. Check each original transition against the ownership rule, including completion while the marker is still set. T2.4 and T2.6 read across both boundaries.

Falsifier — A non-owner submission or clear, a different selected handle at return, or a certificate verifier that accepts the parent's losing write as a valid fix step.

Independent control — T2.4

- **parent** · open · open. First stop, `jdk-summary`: `java/util/concurrent/atomic/AtomicReference.updateAndGet:(Ljava/util/function/UnaryOperator;)Ljava/lang/Object;` at bytecode index 47 of `triggerEvictionWhenNeeded()Ljava/util/Optional;`, the conditional update. The frozen compiled-interval route (`examples/tools/targets/frame_transfer.py`) answers "unsupported frame transfer at triggerEvictionWhenNeeded PC 47": it steps a local reference store and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of a `java.util.concurrent` class. The per-installation rule (`lib/python/slot_permission.py`, `slot_refinement.py`) checks a concrete successor graph, and none can be built from this class while its installation, submission, completion and clearing are refused. No certificate was produced, so no bound was removed: neither the history bound nor the actor bound. [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/shared-eviction-coverage/parent.json)
- **fix** · open · open. First stop, `jdk-summary`: `java/util/concurrent/atomic/AtomicReference.compareAndSet:(Ljava/lang/Object;Ljava/lang/Object;)Z` at bytecode index 54 of `triggerEvictionWhenNeeded()Ljava/util/Optional;`, the conditional update. The frozen compiled-interval route (`examples/tools/targets/frame_transfer.py`) answers "unsupported frame transfer at triggerEvictionWhenNeeded PC 54": it steps a local reference store and the compare-and-set and exchange of an `Object[]` element through a VarHandle, and no method of a `java.util.concurrent` class. The per-installation rule (`lib/python/slot_permission.py`, `slot_refinement.py`) checks a concrete successor graph, and none can be built from this class while its installation, submission, completion and clearing are refused. No certificate was produced, so no bound was removed: neither the history bound nor the actor bound. [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/shared-eviction-coverage/fix.json)

### Remaining defect · T2.11

Both lose the trigger of an insertion that meets a completed, uncleared marker: C's insert returns true at size 100, the executor accepts no job for it, a trigger there returns A's already completed future, and when A's job ends no threshold job is pending at 100 bytes. The same insertion after clearing is accepted, [A,D].

A owns a pending job at 99 bytes. Run A's job and hold it after it completed A's future and before it clears the marker. C publicly inserts one byte, then calls the adapter. Let A's job end. D publicly inserts one byte at a new position. No timer.

The job's body ends with complete(null) and then set(null). Between the two the marker still names the completed future, and both revisions return a non-null marker without submitting. The job has finished its eviction, so no cycle examines the cache after C's insertion. The recorder counts admissions independently of any returned future.

Falsifier — With the worker witnessed between completion and clearing, C's insertion is accepted as a second job, a trigger there returns empty or a future other than A's completed one, threshold work is pending when A's job ends, or D's insertion after clearing is not accepted.

Independent control — T2.4

- **parent** · finite original JVM · matched. {"return": "inserted=[true,true]|sizeInWindow=100|jobsInWindow=[A]|windowHandle=same-completed|pendingAfterWorker=[]|sizeAfterWorker=100|jobsAfterClearing=[A,D]|gate=completed-not-cleared"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)
- **fix** · finite original JVM · matched. {"return": "inserted=[true,true]|sizeInWindow=100|jobsInWindow=[A]|windowHandle=same-completed|pendingAfterWorker=[]|sizeAfterWorker=100|jobsAfterClearing=[A,D]|gate=completed-not-cleared"} [Evidence](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/observations.json)

## Preservation and coverage

Registered controls include T2.3, T2.4, T2.5.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 2 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 746.1 minutes after submission.

Attempt `20261207-223121-pr-pulsar-25988-5088-review-a9f129ca` used an earlier registration. [Original execution](runs/20261207-223121-pr-pulsar-25988-5088-review-a9f129ca/execution.json)

Attempt `20261207-223121-pr-pulsar-25988-5088-review-a9f129ca` ran under revision 1 of the plan, and is graded against it: none of its 16 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[First failed operation](runs/20261207-223121-pr-pulsar-25988-5088-review-a9f129ca/first-stop.json)

[`20261207-223121-pr-pulsar-25988-5088-review-a9f129ca` job specification](../../../../../jobs/2026/12/07/20261207-223121-pr-pulsar-25988-5088-review-a9f129ca.json)

[First failed operation](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/first-stop.json)

[`20261207-223121-pr-pulsar-25988-5088-review-8c9acb04` job specification](../../../../../jobs/2026/12/07/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04.json)

[Execution record and original classpath](runs/20261207-223121-pr-pulsar-25988-5088-review-8c9acb04/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
