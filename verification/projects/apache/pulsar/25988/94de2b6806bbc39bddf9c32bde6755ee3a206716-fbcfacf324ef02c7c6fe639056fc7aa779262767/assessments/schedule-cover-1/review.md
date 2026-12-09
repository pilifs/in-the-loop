# Proof Workflow review

Do all sequentially consistent orders of two above-threshold calls on the landed manager return one pending future and admit one job, and can the same explorer witness two on the parent?

## What this review found

**Left in place by the pull request — 3.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `T2.7` · Both lack coalescing across the pass. Both inserts succeed, final size is 101, and two threshold jobs remain queued in order [A,B]. Both revisions returned `inserted=[true,true]|sizeAfterTimer=100|finalSize=101|thresholdJobsStarted=0|thresholdJobsPending=[A,B]`. [Claim](#remaining-defect--t27) · [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json) · candidate [`RC-153b6e4e8d`](../../../../../../../review-candidates.md#rc-153b6e4e8d)
- `T2.8` · Both lack access to the in-progress handle below the new threshold. B gets empty while A is pending. Jobs stay [A], and A completes normally on drain. Both revisions returned `secondPresent=false|firstStillPending=true|jobs=[A]|firstCompletedNormallyOnDrain=true`. [Claim](#remaining-defect--t28) · [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json) · candidate [`RC-ad7f9728d7`](../../../../../../../review-candidates.md#rc-ad7f9728d7)
- `T2.11` · Both lack fresh work for C’s insertion. At size 100 C succeeds, gets A’s completed handle from the adapter, and jobs stay [A]. After A exits there is no pending work at 100. D succeeds after clearing and the cumulative log becomes [A,D]. Both revisions returned `inserted=[true,true]|sizeInWindow=100|jobsInWindow=[A]|windowHandle=same-completed|pendingAfterWorker=[]|sizeAfterWorker=100|jobsAfterClearing=[A,D]|gate=completed-not-cleared`. [Claim](#remaining-defect--t211) · [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json) · candidate [`RC-c91e199513`](../../../../../../../review-candidates.md#rc-c91e199513)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** No induction was attempted in this reassessment, and no certificate exists. Its route, the schedule explorer, covers one initial state and one call an actor, which is one eviction epoch of two callers: the T2.9 cover removes neither the history bound nor the actor bound. The first review's first stop for this row stands (the frozen routes refused the conditional update of `triggerEvictionWhenNeeded`).

| Subject | Registered method |
|---|---|
| shipped-runtime | controlled-schedule |

[Pinned source and consumers](routing.json)

**Plan in force: revision 2** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-pulsar-25988-5c13e2602dd2-brief`), 2026-12-08T20:23:18Z: Registers the schedule questions of this reassessment before any job: route.scheduleCover pins schedule-cover.json, which names three case-owned scenario classes by digest, their allowed observations, each side's prediction and run limit. T2.9 (two triggers above the threshold, OneEvictionForTwoTriggers): parent refuted, landing established, parent limit 3,000 runs. New T2.12 (Control, two triggers below the threshold, NoEvictionBelowThreshold): established on both. New T2.13 (Formal obligation, two public inserts above the threshold, OneEvictionForTwoInserts): the T2.9 property through the public call, expected to stay open at the explorer's stop on a run that does not repeat. The route's asset becomes this assessment's own public/ folder, which holds byte-for-byte copies of the first review's caller, question file and runtime manifest beside the scenarios and the job step. scheduleCoverage gains what was shaped in the scenarios, the parent run limit and the installer check the job step records. Why: Round 2 asks what the schedule explorer, as landed, establishes on the card's property, registered before its job. The brief's T2.9 calls the method through the package adapter; the public insert is the call a user of the cache makes, so the same property is registered for it as the broader obligation (T2.13) and is expected to stay open: a probe on the setup's cached archives (not evidence) showed two runs of one schedule differ inside ConcurrentSkipListMap.doPut, whose index levels the JDK draws at random. T2.12 gives the cover a control in its own method: the same fixture and readback below the threshold, one allowed observation on both revisions. The parent run limit bounds the job's time: the same kind of probe made 140 runs of the parent exploration in 257 seconds without finishing, after finding both two-job observations in its first five runs. The first review's folder is sealed, so the files this job reads and the scenario and step it adds live under the assessment, and the asset names them there. No prediction of the nine caller histories changes. Changes: check, control, observation, other, question. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`pr-pulsar-25988-5c13e2602dd2-brief`), 2026-12-08T22:55:33Z: Raises the registered run limit of T2.9's exploration on the parent archives from 3,000 to 6,000 runs (runLimits in schedule-cover.json, pinned again under route.scheduleCover) and registers what the second job's exploration of the parent is predicted to show: complete within the limit, expected between about 3,030 and 3,300 runs; refuted; exactly the four observations the first job saw; each first schedule repeated by the explorer itself; no run in which the installer check differs. The claim's prediction, scenario, digest, allowed observations and domain are unchanged, and so is every other claim. Why: This revision is made after the first job's evidence for T2.9 and says so. That job (20261208-180907-pr-pulsar-25988-5c13-review-476ff335) stopped the parent's exploration at the 3,000 runs revision 1 had registered as its time bound: refuted as predicted, with the two-job schedule found at runs 1 and 4, but not complete, so the explorer repeated no schedule itself and the full set of the parent's outcomes stayed open. The brief asks for the explorer to find the parent's duplicate and run the same schedule twice, and the round allows up to 20,000 runs and three jobs. The first job's run records give a reason to expect the search to end soon after 3,000 runs: its runs come in blocks of 126 by how many passes of the loop each actor makes, and the search's shallowest switches before run 1,515 return in the opposite order after it. A second job with a higher limit tests that prediction on the same scenario and archives. Changes: check. **Made after results were collected** for what it registers (`20261208-180907-pr-pulsar-25988-5c13-review-476ff335`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/2.json)

## Maintainer input

- Does the return documentation promise the in-progress handle even if a configuration change raises the threshold above the current size (T2.8)?
- Is an insertion above the threshold that meets a completed, not yet cleared marker meant to get no eviction cycle of its own, until the next insertion or periodic pass (T2.11)?

**Parent `94de2b6806bb`.** The original JVM observation was `{"return": "present=both|owners=[A,B]|same=false|done=[false,false]|jobs=[A,B]|gate=both-read-empty"}`.

**Landed revision `fbcfacf324ef`.** The original JVM observation was `{"return": "present=both|owners=[A,A]|same=true|done=[false,false]|jobs=[A]|gate=both-read-empty"}`.

[Landed comparison](https://github.com/apache/pulsar/compare/94de2b6806bbc39bddf9c32bde6755ee3a206716...fbcfacf324ef02c7c6fe639056fc7aa779262767) · [Submitted PR](https://github.com/apache/pulsar/pull/25988) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · T2.1

Parent lacks single ownership. A and B return distinct pending handles, with jobs [A,B]. On the landing both return A’s pending handle, with jobs [A].

Both triggers read empty. Release A, then B. Read both returns and the admission log before dispatch.

While A is still pending, an insertion requesting the same cycle should join its owner. The executor separately records who submitted.

Falsifier — A missing or completed handle, different equality, or a different ordered log after the witnessed prefix on either side.

Independent control — T2.5

- **parent** · finite original JVM · matched. {"return": "present=both|owners=[A,B]|same=false|done=[false,false]|jobs=[A,B]|gate=both-read-empty"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)
- **fix** · finite original JVM · matched. {"return": "present=both|owners=[A,A]|same=true|done=[false,false]|jobs=[A]|gate=both-read-empty"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)

### Variation · T2.2

On the parent each returns its own pending handle, with jobs [B,A]. On the landing both return B’s pending handle, with jobs [B].

Repeat T2.1, releasing B through return, then A. Keep the initial read order, receiver, inputs and worker gate fixed.

Reversing who can install first changes the owner’s identity. The same owner rule applies.

Falsifier — A returns a different handle from B on the landing, or either revision differs in submitter order, handle presence, identity or completion.

Independent control — T2.5

- **parent** · finite original JVM · matched. {"return": "present=both|owners=[A,B]|same=false|done=[false,false]|jobs=[B,A]|gate=both-read-empty"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)
- **fix** · finite original JVM · matched. {"return": "present=both|owners=[B,B]|same=true|done=[false,false]|jobs=[B]|gate=both-read-empty"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)

### Control · T2.3

Both return empty, retain size 97 and admit zero jobs.

At 97 bytes with maximum 100 and no pending job, call the trigger once.

97 is below the strict threshold of 98.

Falsifier — A present optional, a submission or a size change.

Independent control — T2.5

- **parent** · finite original JVM · matched. {"return": "present=false|size=97|jobs=[]"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)
- **fix** · finite original JVM · matched. {"return": "present=false|size=97|jobs=[]"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)

### Control · T2.4

Both complete A’s future normally. Size stays 99. B receives a fresh pending future, with cumulative jobs [A,B].

At 99 bytes trigger A, run its queued job through cleanup, then trigger B.

After clearing, the marker is available for a new cycle. The admission log witnesses the second cycle.

Falsifier — A stays incomplete or completes exceptionally, B returns A’s future, the size changes, or the log differs.

Independent control — T2.3

- **parent** · finite original JVM · matched. {"return": "firstPending=true|firstCompletedNormally=true|sizeAfterWorker=99|freshPending=true|same=false|jobs=[A,B]"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)
- **fix** · finite original JVM · matched. {"return": "firstPending=true|firstCompletedNormally=true|sizeAfterWorker=99|freshPending=true|same=false|jobs=[A,B]"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)

### Control · T2.5

Both return true twice. At 98 bytes the log is []. At 99 it is [Y].

From 97 bytes, X and then Y each publicly insert one byte at a new position. Read size and admissions at each return.

The public boundary crosses the strict threshold only on Y’s insert.

Falsifier — A false return, a wrong size, an admission at equality or missing Y’s single admission.

Independent control — T2.3

- **parent** · finite original JVM · matched. {"return": "inserted=[true,true]|sizes=[98,99]|jobsAt98=[]|jobsAt99=[Y]"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)
- **fix** · finite original JVM · matched. {"return": "inserted=[true,true]|sizes=[98,99]|jobsAt98=[]|jobsAt99=[Y]"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)

### Challenge · T2.6

On both, B returns A’s identical, now normally completed future. Size is 99 and jobs stay [A].

At 99 bytes, A owns a pending job. Hold B after it has selected A’s non-null handle. Finish A’s worker through clearing, then let B return.

Completion changes the selected object’s state. Clearing the marker cannot change the reference B has already read.

Falsifier — B returns empty, a fresh or incomplete handle, or a second job is accepted.

Independent control — T2.4

- **parent** · finite original JVM · matched. {"return": "same=true|completedNormally=true|size=99|jobs=[A]|gate=selected-then-cleared"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)
- **fix** · finite original JVM · matched. {"return": "same=true|completedNormally=true|size=99|jobs=[A]|gate=selected-then-cleared"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)

### Remaining defect · T2.7

Both lack coalescing across the pass. Both inserts succeed, final size is 101, and two threshold jobs remain queued in order [A,B].

Queue an already-due periodic pass. A publicly inserts one byte at size 99. Run only the periodic pass, keeping entries fresh. At size 100 with zero threshold-job starts, B inserts one byte.

The periodic call writes its own marker and clears it on exit. The executor still holds A’s original job.

Falsifier — With the stated intermediate size and zero starts, B joins A and only [A] remains, or the predicted ordered readbacks differ.

Independent control — T2.5

- **parent** · finite original JVM · matched. {"return": "inserted=[true,true]|sizeAfterTimer=100|finalSize=101|thresholdJobsStarted=0|thresholdJobsPending=[A,B]"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)
- **fix** · finite original JVM · matched. {"return": "inserted=[true,true]|sizeAfterTimer=100|finalSize=101|thresholdJobsStarted=0|thresholdJobsPending=[A,B]"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)

### Remaining defect · T2.8

Both lack access to the in-progress handle below the new threshold. B gets empty while A is pending. Jobs stay [A], and A completes normally on drain.

A triggers at 99. Raise maximum from 100 to 200. Before dispatch, call the trigger as B, then drain A’s job.

The method’s return documentation includes an eviction already in progress. Raising the threshold to 196 leaves the accepted job pending.

Falsifier — B receives A’s handle, A is already settled, another job appears, or A fails to complete normally on drain.

Independent control — T2.4

- **parent** · finite original JVM · matched. {"return": "secondPresent=false|firstStillPending=true|jobs=[A]|firstCompletedNormallyOnDrain=true"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)
- **fix** · finite original JVM · matched. {"return": "secondPresent=false|firstStillPending=true|jobs=[A]|firstCompletedNormallyOnDrain=true"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)

### Formal obligation · T2.9

Parent lacks universal coalescing. The explorer should find a two-admission, distinct-handle schedule. Every landed schedule should return normally with the same pending handle and just the installer’s job. Serial A then B coalesces on both.

Cover two already-running actors, one trigger each at size 99, in every enabled SC order. No threshold changes, timer, worker or other writer. Read both returns and the executor ledger.

Check the actual submissions independently of future identity. An independent checker must account for dependent transition orders on the original classes and verify terminal replays.

Falsifier — A qualifying contrary terminal on the landing, or a complete checked parent cover permitting only coalescence. Missing coverage or an unreplayed witness leaves the corresponding conclusion open.

Independent control — T2.5

- **parent** · schedule counterexample · matched. A schedule of 2 actor(s) of `OneEvictionForTwoTriggers` under sequential consistency: 3785 run(s), 1292615 transitions, 3237840 instructions of the original classes ends in `A=pending B=pending handles=distinct jobs=[B,A] started=0` (complete), outside the allowed observations. The explorer found it and ran it a second time on the original classes (358 transitions, run 1). Predicted: refuted. Original archive SHA-256 `197a3d5245010fae74bdb45090e6481117a15e10b424ef865e2662c5feb54c08`, `1a42b0e0276b3b2e3f04062ca50e4eb7905ec4289594e42c3e8f94bc93ab5d05`, `ea5e70785971962e348794ace66c70aeb08cc0df1e65b6392dabf3fa7306cfdd`, `7fc8fda4378e788bb4baeb9086952aee802148f94db749713507e2a310d09eaf`, `a0e18652b30f3f27b3a1c60a415448f839d0843466cfd9868369961e747374ef`, `c644e4122544d44fe15d9052138d12511e6ab8e6457994e7e0b7b30b0e4e2832`. [Exploration receipt](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/schedule-cover/T2.9/parent/receipt.json) [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/schedule-cover/T2.9/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `OneEvictionForTwoTriggers` under sequential consistency: 22 run(s), 3798 transitions, 9054 instructions of the original classes ends in an allowed observation (`A=pending B=pending handles=same jobs=[A] started=0`, `A=pending B=pending handles=same jobs=[B] started=0`). Predicted: established. Original archive SHA-256 `a9e3f69ffdec9ad4a1cb2b167d43078c1043945e06cc798f4b20b788319470d9`, `1a42b0e0276b3b2e3f04062ca50e4eb7905ec4289594e42c3e8f94bc93ab5d05`, `ea5e70785971962e348794ace66c70aeb08cc0df1e65b6392dabf3fa7306cfdd`, `7fc8fda4378e788bb4baeb9086952aee802148f94db749713507e2a310d09eaf`, `a0e18652b30f3f27b3a1c60a415448f839d0843466cfd9868369961e747374ef`, `c644e4122544d44fe15d9052138d12511e6ab8e6457994e7e0b7b30b0e4e2832`. [Exploration receipt](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/schedule-cover/T2.9/fix/receipt.json) [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/schedule-cover/T2.9/fix/receipt.json)

### Induction · T2.10

Parent violates ownership within one epoch. On the landing, only the installer submits, its marker persists until owner cleanup, and a caller returns the handle it selected even if cleanup intervenes. This is a separate prediction over arbitrarily many epochs.

Across successive epochs with the same two callers, admit each submitted job once and execute its real cleanup. Separate installation, submission, selection, completion and clearing. Exclude timer, external mutation and configuration changes.

Check each original transition against the ownership invariant. T2.4 and T2.6 exercise both cleanup boundaries. The certificate checker must reject the parent’s losing write.

Falsifier — A non-owner submission or clear, a substituted selected handle, or acceptance of the parent write as preserving the invariant.

Independent control — T2.4

- **parent** · open · open. No induction was attempted in this reassessment, and no certificate exists. Its route, the schedule explorer, covers one initial state and one call an actor, which is one eviction epoch of two callers: the T2.9 cover removes neither the history bound nor the actor bound. The first review's first stop for this row stands (the frozen routes refused the conditional update of `triggerEvictionWhenNeeded`). [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/induction-open.json)
- **fix** · open · open. No induction was attempted in this reassessment, and no certificate exists. Its route, the schedule explorer, covers one initial state and one call an actor, which is one eviction epoch of two callers: the T2.9 cover removes neither the history bound nor the actor bound. The first review's first stop for this row stands (the frozen routes refused the conditional update of `triggerEvictionWhenNeeded`). [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/induction-open.json)

### Remaining defect · T2.11

Both lack fresh work for C’s insertion. At size 100 C succeeds, gets A’s completed handle from the adapter, and jobs stay [A]. After A exits there is no pending work at 100. D succeeds after clearing and the cumulative log becomes [A,D].

Pause A’s worker after it completes its future and before it clears the marker at size 99. C publicly inserts one byte and calls the adapter. Finish A, then have D insert one byte at a new position.

A finished its size check before C inserted. The still-present handle is complete. D witnesses the same public boundary after clearing.

Falsifier — With that window witnessed, a submission for C, another handle, work still pending after A exits, or failure of D to submit.

Independent control — T2.4

- **parent** · finite original JVM · matched. {"return": "inserted=[true,true]|sizeInWindow=100|jobsInWindow=[A]|windowHandle=same-completed|pendingAfterWorker=[]|sizeAfterWorker=100|jobsAfterClearing=[A,D]|gate=completed-not-cleared"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)
- **fix** · finite original JVM · matched. {"return": "inserted=[true,true]|sizeInWindow=100|jobsInWindow=[A]|windowHandle=same-completed|pendingAfterWorker=[]|sizeAfterWorker=100|jobsAfterClearing=[A,D]|gate=completed-not-cleared"} [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/observations.json)

### Control · T2.12

Below the threshold two overlapping triggers start no eviction on either revision: in every schedule both calls return an empty optional and the eviction executor accepts nothing.

Cover two already-running actors, one triggerEvictionWhenNeeded() each through the package adapter, at size 97 with maximum 100, threshold 98 and an empty marker, in every enabled SC order. No threshold change, timer, worker or other writer. Scenario NoEvictionBelowThreshold; the only allowed observation is `A=empty B=empty handles=none jobs=[] started=0`.

97 is below the strict threshold of 98 (T2.3 observes one such call). The change touches only the branch above the threshold, so the same scenario fixture and readback that T2.9 uses must give this one observation on both revisions; the recorder counts admissions independently of the returned optionals.

Falsifier — A terminal with a present optional or an accepted job on either revision, or an exploration the independent checker does not accept as complete.

Independent control — T2.3

- **parent** · schedule cover · matched. Every schedule of 2 actor(s) of `NoEvictionBelowThreshold` under sequential consistency: 1 run(s), 32 transitions, 52 instructions of the original classes ends in an allowed observation (`A=empty B=empty handles=none jobs=[] started=0`). Predicted: established. Original archive SHA-256 `197a3d5245010fae74bdb45090e6481117a15e10b424ef865e2662c5feb54c08`, `1a42b0e0276b3b2e3f04062ca50e4eb7905ec4289594e42c3e8f94bc93ab5d05`, `ea5e70785971962e348794ace66c70aeb08cc0df1e65b6392dabf3fa7306cfdd`, `7fc8fda4378e788bb4baeb9086952aee802148f94db749713507e2a310d09eaf`, `a0e18652b30f3f27b3a1c60a415448f839d0843466cfd9868369961e747374ef`, `c644e4122544d44fe15d9052138d12511e6ab8e6457994e7e0b7b30b0e4e2832`. [Exploration receipt](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/schedule-cover/T2.12/parent/receipt.json) [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/schedule-cover/T2.12/parent/receipt.json)
- **fix** · schedule cover · matched. Every schedule of 2 actor(s) of `NoEvictionBelowThreshold` under sequential consistency: 1 run(s), 32 transitions, 52 instructions of the original classes ends in an allowed observation (`A=empty B=empty handles=none jobs=[] started=0`). Predicted: established. Original archive SHA-256 `a9e3f69ffdec9ad4a1cb2b167d43078c1043945e06cc798f4b20b788319470d9`, `1a42b0e0276b3b2e3f04062ca50e4eb7905ec4289594e42c3e8f94bc93ab5d05`, `ea5e70785971962e348794ace66c70aeb08cc0df1e65b6392dabf3fa7306cfdd`, `7fc8fda4378e788bb4baeb9086952aee802148f94db749713507e2a310d09eaf`, `a0e18652b30f3f27b3a1c60a415448f839d0843466cfd9868369961e747374ef`, `c644e4122544d44fe15d9052138d12511e6ab8e6457994e7e0b7b30b0e4e2832`. [Exploration receipt](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/schedule-cover/T2.12/fix/receipt.json) [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/schedule-cover/T2.12/fix/receipt.json)

### Formal obligation · T2.13

Through the public call alone: two overlapping EntryCache.insert calls above the threshold queue one eviction job on the landing in every schedule, and on the parent some schedule queues two.

Cover two already-running actors, one public EntryCache.insert of a one-byte entry each at positions of their own, at size 99 with maximum 100, threshold 98 and an empty marker, in every enabled SC order. The entries are made in setup. No threshold change, timer, worker or other writer. Scenario OneEvictionForTwoInserts; allowed are `A=inserted B=inserted size=101 jobs=[A] started=0` and the same with `jobs=[B]`.

Each insert adds its byte and calls the trigger above the threshold, so the property of T2.9 should hold for the public call, observed by the recorder's admissions alone. This is the broader obligation: T2.9 calls the method through the package adapter. A probe on the setup's cached landed archive before this registration (not evidence) completed one run and then stopped: the explorer requires a run to repeat the instructions of the run it continues, and two runs of one schedule differed inside java.util.concurrent.ConcurrentSkipListMap.doPut, which RangeCache's put reaches and whose index levels the JDK draws at random. The row is therefore expected to stay open at that stop on both revisions, and is registered so that the job records the first failed operation with a receipt.

Falsifier — A terminal with two accepted jobs, a refused insert or another size on the landing; or a complete checked parent cover with one job in every schedule. An exploration that stops before completing leaves the claim open on that side.

Independent control — T2.5

- **parent** · open · open. First stop, `harness`: the exploration of `OneEvictionForTwoInserts` on this side wrote no receipt. Stop: run 2 did not repeat the instructions of the run it continues: the scenario is not deterministic under a schedule. The first schedule, run again by the explorer's controller, executed the same instructions for 1308 transitions and then other ones, from `java.util.concurrent.ConcurrentSkipListMap.doPut(Ljava/lang/Object;Ljava/lang/Object;Z)Ljava/lang/Object;:540` on. [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/schedule-cover/T2.13/parent/check.json)
- **fix** · open · open. First stop, `harness`: the exploration of `OneEvictionForTwoInserts` on this side wrote no receipt. ValueError: run 2 did not follow the schedule it was given [Evidence](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/schedule-cover/T2.13/fix/check.json)

## Preservation and coverage

Registered controls include T2.3, T2.4, T2.5, T2.12.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 2 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 228.7 minutes after submission.

Attempt `20261208-180907-pr-pulsar-25988-5c13-review-476ff335` used an earlier registration. [Original execution](runs/20261208-180907-pr-pulsar-25988-5c13-review-476ff335/execution.json)

Attempt `20261208-180907-pr-pulsar-25988-5c13-review-476ff335` ran under revision 1 of the plan, and is graded against it: none of its 18 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261208-180907-pr-pulsar-25988-5c13-review-476ff335` job specification](../../../../../../../jobs/2026/12/08/20261208-180907-pr-pulsar-25988-5c13-review-476ff335.json)

[`20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60` job specification](../../../../../../../jobs/2026/12/08/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60.json)

[Execution record and original classpath](runs/20261208-180907-pr-pulsar-25988-5c13-review-f2b94b60/execution.json)

Assisted reassessment of the same revisions. The previous public caller, nine finite histories, classpath and observation strings are retained. The initial compiled route explored zero states. See [the preceding review](../../review.md) and [first attempt](../../first-attempt.json). The caller, its nine histories, the runtime manifest and the question file are byte-for-byte copies under this assessment's public/ folder, which the route's asset now names; the sealed first review's folder is read and not written.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
