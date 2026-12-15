# Proof Workflow review

Spring Batch #5282 · Preserve the original JSON resource failure during cleanup

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Record both failure phases with reference identity for e. The successful empty-array control reads the final closed flag without imposing a close count. No malformed input or failure after acquisition.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`spring-04-batch`), 2026-12-15T00:37:15Z: Pin the compiled caller from the first measurement and each participating Batch class. Keep all inputs, controls, predictions and bounds. Why: The Jackson-only call reaches no Gson reader. Bind the JsonObjectReader interface as the common project type, and keep the per-call provider and library checks with class digests. Changes: check, control, observation, prediction. **Made after results were collected** for what it registers (`20261215-000136-spring-04-batch-obse-j06-20257527`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/1.json)

**Parent `ed3b2a9f55f8`.** The original JVM observation was `{"return": "Gson(open=java.io.IOException=e, close=java.lang.NullPointerException, attempts=1, closed=false)"}`.

**Landed revision `28b7509e25bc`.** The original JVM observation was `{"return": "Gson(open=java.io.IOException=e, close=ok, attempts=1, closed=false)"}`.

[Landed comparison](https://github.com/spring-projects/spring-batch/compare/ed3b2a9f55f811ce7b589559150a16626633c44e...28b7509e25bc29282a7eafc66efd51f174670457) · [Submitted PR](https://github.com/spring-projects/spring-batch/pull/5282) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · J06.1

Both expose `e` on open after one attempt. Close throws `NullPointerException` → returns normally.

Fail acquisition on the Gson reader.

No resource was handed out, so cleanup has nothing to release.

Falsifier — A second attempt, loss of `e`, or a merge cleanup exception.

Alternative implementation — A second attempt, loss of `e`, or a merge cleanup exception.

Distinguishing public observation — Fail acquisition on the Gson reader. Both expose `e` on open after one attempt. Close throws `NullPointerException` → returns normally.

Independent control — J06.3 — For each provider open an in-memory `[]` with a stream that records whether it was closed. Read once and close. An empty array has no items, but its stream is owned by the reader.

Independent control — J06.3

- **parent** · finite original JVM · matched. {"return": "Gson(open=java.io.IOException=e, close=java.lang.NullPointerException, attempts=1, closed=false)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/observations.json)
- **fix** · finite original JVM · matched. {"return": "Gson(open=java.io.IOException=e, close=ok, attempts=1, closed=false)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/observations.json)

### Variation · J06.2

Same `e` on open and same `NullPointerException` → normal close.

Change only the reader provider to `JacksonJsonObjectReader<Map>(Map.class)`.

The acquisition failure precedes parser-specific work.

Falsifier — Only one provider tolerates cleanup.

Alternative implementation — Only one provider tolerates cleanup.

Distinguishing public observation — Change only the reader provider to `JacksonJsonObjectReader<Map>(Map.class)`. Same `e` on open and same `NullPointerException` → normal close.

Independent control — J06.3 — For each provider open an in-memory `[]` with a stream that records whether it was closed. Read once and close. An empty array has no items, but its stream is owned by the reader.

Independent control — J06.3

- **parent** · finite original JVM · matched. {"return": "Jackson(open=java.io.IOException=e, close=java.lang.NullPointerException, attempts=1, closed=false)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/observations.json)
- **fix** · finite original JVM · matched. {"return": "Jackson(open=java.io.IOException=e, close=ok, attempts=1, closed=false)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/observations.json)

### Control · J06.3

Both read `null`, finish normally and leave the stream closed.

For each provider open an in-memory `[]` with a stream that records whether it was closed. Read once and close.

An empty array has no items, but its stream is owned by the reader.

Falsifier — A phantom item or a leaked stream.

Alternative implementation — A phantom item or a leaked stream.

Distinguishing public observation — For each provider open an in-memory `[]` with a stream that records whether it was closed. Read once and close. Both read `null`, finish normally and leave the stream closed.

Independent control — For each provider open an in-memory `[]` with a stream that records whether it was closed. Read once and close. An empty array has no items, but its stream is owned by the reader.

Independent control — J06.3

- **parent** · finite original JVM · matched. {"return": "Gson(open=ok, read=null, close=ok, attempts=1, closed=true) / Jackson(open=ok, read=null, close=ok, attempts=1, closed=true)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/observations.json)
- **fix** · finite original JVM · matched. {"return": "Gson(open=ok, read=null, close=ok, attempts=1, closed=true) / Jackson(open=ok, read=null, close=ok, attempts=1, closed=true)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/observations.json)

### Challenge · J06.4

Both opens throw `ItemStreamException` caused by `e`. Close throws `ItemStreamException` caused by `NullPointerException` → returns normally.

Wrap each failing provider in `new JsonItemReader<>(resource, provider)`. Open with an empty `ExecutionContext`, then close separately.

The public wrapper reports each phase separately. An opening error cannot require a second failure.

Falsifier — Wrong cause, swallowed opening failure or a second exception on the merge.

Alternative implementation — Wrong cause, swallowed opening failure or a second exception on the merge.

Distinguishing public observation — Wrap each failing provider in `new JsonItemReader<>(resource, provider)`. Open with an empty `ExecutionContext`, then close separately. Both opens throw `ItemStreamException` caused by `e`. Close throws `ItemStreamException` caused by `NullPointerException` → returns normally.

Independent control — J06.3 — For each provider open an in-memory `[]` with a stream that records whether it was closed. Read once and close. An empty array has no items, but its stream is owned by the reader.

Independent control — J06.3

- **parent** · finite original JVM · matched. {"return": "Gson(open=org.springframework.batch.infrastructure.item.ItemStreamException>java.io.IOException=e, close=org.springframework.batch.infrastructure.item.ItemStreamException>java.lang.NullPointerException, attempts=1, closed=false) / Jackson(open=org.springframework.batch.infrastructure.item.ItemStreamException>java.io.IOException=e, close=org.springframework.batch.infrastructure.item.ItemStreamException>java.lang.NullPointerException, attempts=1, closed=false)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/observations.json)
- **fix** · finite original JVM · matched. {"return": "Gson(open=org.springframework.batch.infrastructure.item.ItemStreamException>java.io.IOException=e, close=ok, attempts=1, closed=false) / Jackson(open=org.springframework.batch.infrastructure.item.ItemStreamException>java.io.IOException=e, close=ok, attempts=1, closed=false)"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/observations.json)

## Preservation and coverage

Registered controls include J06.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.6 minutes after submission.

Attempt `20261215-000136-spring-04-batch-obse-j06-20257527` used an earlier registration. [Original execution](runs/20261215-000136-spring-04-batch-obse-j06-20257527/execution.json)

Attempt `20261215-000136-spring-04-batch-obse-j06-20257527` ran under the plan as frozen, and is graded against it: none of its 8 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261215-000136-spring-04-batch-obse-j06-20257527` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j06-20257527.json)

[`20261215-000136-spring-04-batch-obse-j06-018dd41f` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j06-018dd41f.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/fresh-builds.json)

- fix spring-batch-infrastructure-6.0.4-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-batch-infrastructure-6.0.4-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-000136-spring-04-batch-obse-j06-018dd41f/execution.json)

Fresh caller and inputs. No earlier verdict or caller reused. The material comes from verification/setups/spring-04-batch at e1514b7bc219.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
