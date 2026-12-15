# Proof Workflow review

Spring Batch #5540 · Close an idle paging reader without acquiring a manager

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `J07.5` · Predict that both revisions close m1 a second time after the failed reopen. No second manager is acquired. The second open must report e as its cause. Both revisions returned `[create(m1), open=ok, close(m1), close=ok, create#2 threw e, open2=org.springframework.batch.infrastructure.item.ItemStreamException>e, close(m1), close2=ok]`. [Claim](#remaining-defect--j075) · [Evidence](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json) · candidate [`RC-75fcad9b1e`](../../../../../review-candidates.md#rc-75fcad9b1e)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

## Maintainer input

- After closing a manager successfully and then failing to acquire another, may cleanup call close again on the previously released manager? J07.5 distinguishes a permitted repeat from an ownership defect.

**Parent `c15bfcea7356`.** The original JVM observation was `{"return": "[close=org.springframework.batch.infrastructure.item.ItemStreamException>java.lang.NullPointerException]"}`.

**Landed revision `2c02bb783ae8`.** The original JVM observation was `{"return": "[close=ok]"}`.

[Landed comparison](https://github.com/spring-projects/spring-batch/compare/c15bfcea73563f46fa030e1e978c50666b422019...2c02bb783ae8461c697ce47c1966a8da01ef2278) · [Submitted PR](https://github.com/spring-projects/spring-batch/pull/5540) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · J07.1

`ItemStreamException` caused by `NullPointerException` → normal return. No factory or manager calls on either.

Call `close()` without opening.

The reader has acquired no manager. The issue reports the parent wrapper and cause.

Falsifier — The merge allocates a manager, throws or calls a collaborator.

Alternative implementation — The merge allocates a manager, throws or calls a collaborator.

Distinguishing public observation — Call `close()` without opening. `ItemStreamException` caused by `NullPointerException` → normal return. No factory or manager calls on either.

Independent control — J07.3 — Open successfully once and close once. A successfully acquired manager must be released.

Independent control — J07.3

- **parent** · finite original JVM · matched. {"return": "[close=org.springframework.batch.infrastructure.item.ItemStreamException>java.lang.NullPointerException]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[close=ok]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json)

### Variation · J07.2

Both opens throw `ItemStreamException` caused by `e`. Close fails as above → returns normally. One acquisition attempt and zero manager closes on each.

Insert only a failed `open` before close. The factory throws a unique `IllegalStateException e` on its first call.

A failed creation also leaves no acquired manager.

Falsifier — The merge masks `e`, retries acquisition or fails cleanup.

Alternative implementation — The merge masks `e`, retries acquisition or fails cleanup.

Distinguishing public observation — Insert only a failed `open` before close. The factory throws a unique `IllegalStateException e` on its first call. Both opens throw `ItemStreamException` caused by `e`. Close fails as above → returns normally. One acquisition attempt and zero manager closes on each.

Independent control — J07.3 — Open successfully once and close once. A successfully acquired manager must be released.

Independent control — J07.3

- **parent** · finite original JVM · matched. {"return": "[create#1 threw e, open=org.springframework.batch.infrastructure.item.ItemStreamException>e, close=org.springframework.batch.infrastructure.item.ItemStreamException>java.lang.NullPointerException]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[create#1 threw e, open=org.springframework.batch.infrastructure.item.ItemStreamException>e, close=ok]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json)

### Control · J07.3

Both return normally with trace `[create(m1),close(m1)]`.

Open successfully once and close once.

A successfully acquired manager must be released.

Falsifier — An omitted or duplicate release.

Alternative implementation — An omitted or duplicate release.

Distinguishing public observation — Open successfully once and close once. Both return normally with trace `[create(m1),close(m1)]`.

Independent control — Open successfully once and close once. A successfully acquired manager must be released.

Independent control — J07.3

- **parent** · finite original JVM · matched. {"return": "[create(m1), open=ok, close(m1), close=ok]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[create(m1), open=ok, close(m1), close=ok]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json)

### Challenge · J07.4

Parent retry fails with `ItemStreamException` caused by `IllegalStateException` before a second factory call → merge acquires and closes `m2` exactly once on attempt two.

After the failed open and cleanup in the variation, retry open on the same reader with the factory now succeeding, then close if opened.

The paging base marks the reader initialized before acquisition. Its close resets that state, making a second open possible.

Falsifier — Parent can reopen, or merge returns normally from cleanup but rejects the next open.

Alternative implementation — Parent can reopen, or merge returns normally from cleanup but rejects the next open.

Distinguishing public observation — After the failed open and cleanup in the variation, retry open on the same reader with the factory now succeeding, then close if opened. Parent retry fails with `ItemStreamException` caused by `IllegalStateException` before a second factory call → merge acquires and closes `m2` exactly once on attempt two.

Independent control — J07.3 — Open successfully once and close once. A successfully acquired manager must be released.

Independent control — J07.3

- **parent** · finite original JVM · matched. {"return": "[create#1 threw e, open=org.springframework.batch.infrastructure.item.ItemStreamException>e, close=org.springframework.batch.infrastructure.item.ItemStreamException>java.lang.NullPointerException, open2=org.springframework.batch.infrastructure.item.ItemStreamException>java.lang.IllegalStateException]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[create#1 threw e, open=org.springframework.batch.infrastructure.item.ItemStreamException>e, close=ok, create(m2), open2=ok, close(m2), close2=ok]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json)

### Remaining defect · J07.5

Predict that both revisions close m1 a second time after the failed reopen. No second manager is acquired. The second open must report e as its cause.

Open successfully and close. On the same initialized reader fail acquisition two with e, then call close again. Both manager proxies accept and record every close.

The first acquisition has already been released. A throwing factory cannot assign a successor, and the previously closed reference is still held by the reader.

Falsifier — The reader avoids the second close, closes a different manager, loses e or fails the first lifecycle. No inference about a real provider’s reaction to repeated close.

Alternative implementation — The reader avoids the second close, closes a different manager, loses e or fails the first lifecycle. No inference about a real provider’s reaction to repeated close.

Distinguishing public observation — Open successfully and close. On the same initialized reader fail acquisition two with e, then call close again. Both manager proxies accept and record every close. Predict that both revisions close m1 a second time after the failed reopen. No second manager is acquired. The second open must report e as its cause.

Independent control — J07.3 — Open successfully once and close once. A successfully acquired manager must be released.

Independent control — J07.3

- **parent** · finite original JVM · matched. {"return": "[create(m1), open=ok, close(m1), close=ok, create#2 threw e, open2=org.springframework.batch.infrastructure.item.ItemStreamException>e, close(m1), close2=ok]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[create(m1), open=ok, close(m1), close=ok, create#2 threw e, open2=org.springframework.batch.infrastructure.item.ItemStreamException>e, close(m1), close2=ok]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/observations.json)

## Preservation and coverage

Registered controls include J07.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.4 minutes after submission.

[`20261215-000136-spring-04-batch-obse-j07-cf38313d` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j07-cf38313d.json)

[Execution record and original classpath](runs/20261215-000136-spring-04-batch-obse-j07-cf38313d/execution.json)

Fresh caller and inputs. No earlier verdict or caller reused. The material comes from verification/setups/spring-04-batch at e1514b7bc219.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
