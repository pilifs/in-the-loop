# Proof Workflow review

Repeat the revision-1 finite JVM observations on both Pulsar managed-ledger deployments. Under the witnessed empty reads, compare the returned eviction futures and the ordered executor admissions. Check the independent insertion control in the same receipt.

## What this review found

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `T2.7` · Both lack pending-job coalescing across the periodic pass: both inserts return true, size becomes 101, and two threshold jobs are pending in order [A,B]. Exclude the periodic pass from that count. Both revisions returned `inserted=[true,true]|sizeAfterTimer=100|finalSize=101|thresholdJobsStarted=0|thresholdJobsPending=[A,B]`. [Claim](#remaining-defect--t27) · [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json) · candidate [`RC-153b6e4e8d`](../../../../../../../review-candidates.md#rc-153b6e4e8d)
- `T2.8` · On both, the documented ability to obtain the in-progress future is absent at the new threshold. B returns empty, A's future is still incomplete and the log is [A]. Draining A completes its original future normally. Both revisions returned `secondPresent=false|firstStillPending=true|jobs=[A]|firstCompletedNormallyOnDrain=true`. [Claim](#remaining-defect--t28) · [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json) · candidate [`RC-ad7f9728d7`](../../../../../../../review-candidates.md#rc-ad7f9728d7)

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | controlled-schedule |

[Pinned source and consumers](routing.json)

## Maintainer input

- Does the return documentation promise the in-progress handle even if a configuration change raises the threshold above the current size (T2.8)?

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

- **parent** · finite original JVM · matched. {"return": "present=both|owners=[A,B]|same=false|done=[false,false]|jobs=[A,B]|gate=both-read-empty"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "present=both|owners=[A,A]|same=true|done=[false,false]|jobs=[A]|gate=both-read-empty"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)

### Variation · T2.2

Parent: two distinct pending futures and [B,A]. Fix: both receive B's one pending future and the log is [B].

Repeat T2.1, changing only release order to B, then A.

The first installer owns the job. The receiver, size, earlier reads and worker gate are identical.

Falsifier — In the witnessed reversal the wrong caller submits, a future is absent or complete, or identity or job count differs from the prediction.

Independent control — T2.5

- **parent** · finite original JVM · matched. {"return": "present=both|owners=[A,B]|same=false|done=[false,false]|jobs=[B,A]|gate=both-read-empty"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "present=both|owners=[B,B]|same=true|done=[false,false]|jobs=[B]|gate=both-read-empty"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)

### Control · T2.3

Both return empty, leave size 97 and accept zero jobs.

Prime 97 bytes and lower the maximum to 100 as above. Call the adapter once with no pending job.

A fresh idle cache at 97 is below the 98-byte threshold.

Falsifier — A present optional, a submission, or a size change.

Independent control — T2.5

- **parent** · finite original JVM · matched. {"return": "present=false|size=97|jobs=[]"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "present=false|size=97|jobs=[]"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)

### Control · T2.4

Both: A's pending future completes normally, size stays 99, B receives a distinct pending future and the cumulative log is [A,B].

At 99 bytes call A, run its queued runnable all the way through real cleanup, then call B.

Completion followed by clearing ends A's ownership. The next above-threshold call can own a new cycle.

Falsifier — A fails to complete, B reuses A's future, or B fails to submit exactly one new job after cleanup.

Independent control — T2.3

- **parent** · finite original JVM · matched. {"return": "firstPending=true|firstCompletedNormally=true|sizeAfterWorker=99|freshPending=true|same=false|jobs=[A,B]"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "firstPending=true|firstCompletedNormally=true|sizeAfterWorker=99|freshPending=true|same=false|jobs=[A,B]"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)

### Control · T2.5

Both return true twice. At size 98 the log is [], then at 99 it is [Y].

Start at 97 of 100 bytes. Use only public inserts at two new positions. X adds one byte, then Y adds one. Read the size and cumulative executor log at each return.

The threshold is strict. The executor records actual admissions independently of any returned future.

Falsifier — A false insertion, a different size, admission at equality, or anything other than Y's one job after crossing.

Independent control — T2.3

- **parent** · finite original JVM · matched. {"return": "inserted=[true,true]|sizes=[98,99]|jobsAt98=[]|jobsAt99=[Y]"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "inserted=[true,true]|sizes=[98,99]|jobsAt98=[]|jobsAt99=[Y]"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)

### Challenge · T2.6

Both: B returns A's identical, now normally completed future, size is 99 and the log stays [A].

A owns a pending job at 99 bytes. Pause B after it reads A's non-null future. Run A's real worker to completion and through marker clearing, then let B return.

B already selected the completion handle. Ending the cycle before B returns changes the state of that same object.

Falsifier — A fresh or empty result from B, an incomplete or exceptional future, or a second submission.

Independent control — T2.4

- **parent** · finite original JVM · matched. {"return": "same=true|completedNormally=true|size=99|jobs=[A]|gate=selected-then-cleared"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "same=true|completedNormally=true|size=99|jobs=[A]|gate=selected-then-cleared"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)

### Remaining defect · T2.7

Both lack pending-job coalescing across the periodic pass: both inserts return true, size becomes 101, and two threshold jobs are pending in order [A,B]. Exclude the periodic pass from that count.

A periodic pass is already first in the executor queue. Before running it, A publicly inserts one byte at size 99. Run only that periodic pass. Check size is still 100 and A's threshold job has never run. B publicly inserts one byte at a new position.

While A's job is queued, the periodic method installs its own future and clears the marker on exit. The executor ledger independently establishes that A's job is still outstanding.

Falsifier — Given fresh entries, size 100 after the pass, and zero threshold-job starts, B joins the existing work and leaves only [A], or the predicted two admissions cannot occur in this order.

Independent control — T2.5

- **parent** · finite original JVM · matched. {"return": "inserted=[true,true]|sizeAfterTimer=100|finalSize=101|thresholdJobsStarted=0|thresholdJobsPending=[A,B]"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "inserted=[true,true]|sizeAfterTimer=100|finalSize=101|thresholdJobsStarted=0|thresholdJobsPending=[A,B]"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)

### Remaining defect · T2.8

On both, the documented ability to obtain the in-progress future is absent at the new threshold. B returns empty, A's future is still incomplete and the log is [A]. Draining A completes its original future normally.

A owns a pending job at 99 bytes. Raise the maximum from 100 to 200, then call B through the adapter before running A.

The method's return documentation includes eviction already in progress. Raising the threshold to 196 changes eligibility for new work while leaving accepted work pending. This concerns the package-level return contract.

Falsifier — B receives A's future while below the new threshold, the update settles A, or another job appears.

Independent control — T2.4

- **parent** · finite original JVM · matched. {"return": "secondPresent=false|firstStillPending=true|jobs=[A]|firstCompletedNormallyOnDrain=true"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)
- **fix** · finite original JVM · matched. {"return": "secondPresent=false|firstStillPending=true|jobs=[A]|firstCompletedNormallyOnDrain=true"} [Evidence](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/observations.json)

## Preservation and coverage

Registered controls include T2.3, T2.4, T2.5.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 33.0 minutes after submission.

[`20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9` job specification](../../../../../../../jobs/2026/12/09/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9.json)

[Execution record and original classpath](runs/20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
