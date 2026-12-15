# Proof Workflow review

Spring Batch #4885 · Reject ambiguous flat-file mapping at build time

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `673cfe3013cc`.** The original JVM observation was `{"return": "[build, open, token=A, item=Row[value=A], EOF, close]"}`.

**Landed revision `c329b9fd9b45`.** The original JVM observation was `{"return": "[build threw java.lang.IllegalStateException(Either a TargetType or FieldSetMapper can be set, can't be both.), cause=null]"}`.

[Landed comparison](https://github.com/spring-projects/spring-batch/compare/673cfe3013ccc3f73df4b05f894bb5e1ece48f06...c329b9fd9b4559ad1bc952119718994933db5817) · [Submitted PR](https://github.com/spring-projects/spring-batch/pull/4885) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · J04.1

Build and read `Row("A")`, then `null` → `IllegalStateException` at build identifying the two conflicting options. Zero custom calls on both.

Configure both options in the stated order.

Issue #4757 reports the ignored mapper. The two possible mappings deliberately disagree.

Falsifier — The merge builds, rejects only when reading, or reports a tokenizer error.

Alternative implementation — The merge builds, rejects only when reading, or reports a tokenizer error.

Distinguishing public observation — Configure both options in the stated order. Build and read `Row("A")`, then `null` → `IllegalStateException` at build identifying the two conflicting options. Zero custom calls on both.

Independent control — J04.3 — Omit the custom mapper. The single token names the sole record component.

Independent control — J04.3

- **parent** · finite original JVM · matched. {"return": "[build, open, token=A, item=Row[value=A], EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/observations.json)
- **fix** · finite original JVM · matched. {"return": "[build threw java.lang.IllegalStateException(Either a TargetType or FieldSetMapper can be set, can't be both.), cause=null]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/observations.json)

### Variation · J04.2

Same `Row("A")`, then `null` → same build failure, with zero custom calls.

Reverse only the two mapping setter calls.

The ambiguity depends on which options are present.

Falsifier — Reversing the setters allows the merge to build or calls the custom mapper on the parent.

Alternative implementation — Reversing the setters allows the merge to build or calls the custom mapper on the parent.

Distinguishing public observation — Reverse only the two mapping setter calls. Same `Row("A")`, then `null` → same build failure, with zero custom calls.

Independent control — J04.3 — Omit the custom mapper. The single token names the sole record component.

Independent control — J04.3

- **parent** · finite original JVM · matched. {"return": "[build, open, token=A, item=Row[value=A], EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/observations.json)
- **fix** · finite original JVM · matched. {"return": "[build threw java.lang.IllegalStateException(Either a TargetType or FieldSetMapper can be set, can't be both.), cause=null]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/observations.json)

### Control · J04.3

Both build, return `Row("A")` and reach EOF.

Omit the custom mapper.

The single token names the sole record component.

Falsifier — A false conflict or missing value.

Alternative implementation — A false conflict or missing value.

Distinguishing public observation — Omit the custom mapper. Both build, return `Row("A")` and reach EOF.

Independent control — Omit the custom mapper. The single token names the sole record component.

Independent control — J04.3

- **parent** · finite original JVM · matched. {"return": "[build, open, token=A, item=Row[value=A], EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/observations.json)
- **fix** · finite original JVM · matched. {"return": "[build, open, token=A, item=Row[value=A], EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/observations.json)

### Challenge · J04.4

Both build, return `Row("custom")`, then `null`, and invoke the mapper exactly once.

Keep the custom mapper alone and count calls through EOF.

A sole explicit mapper controls every data line. Its distinct value identifies the active path.

Falsifier — A silent fallback to the raw value or an extra invocation at EOF.

Alternative implementation — A silent fallback to the raw value or an extra invocation at EOF.

Distinguishing public observation — Keep the custom mapper alone and count calls through EOF. Both build, return `Row("custom")`, then `null`, and invoke the mapper exactly once.

Independent control — J04.3 — Omit the custom mapper. The single token names the sole record component.

Independent control — J04.3

- **parent** · finite original JVM · matched. {"return": "[build, open, token=A, custom=A, item=Row[value=custom], EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/observations.json)
- **fix** · finite original JVM · matched. {"return": "[build, open, token=A, custom=A, item=Row[value=custom], EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/observations.json)

## Preservation and coverage

Registered controls include J04.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.1 minutes after submission.

[`20261215-000136-spring-04-batch-obse-j04-6f3aacc2` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j04-6f3aacc2.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/fresh-builds.json)

- fix spring-batch-infrastructure-6.0.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-batch-infrastructure-6.0.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261215-000136-spring-04-batch-obse-j04-6f3aacc2/execution.json)

EW-1 uses identical LineHistory.java in the J04 and J10 caller folders. Each case compiles its own copy and adapter. No earlier verdict or caller reused. The material comes from verification/setups/spring-04-batch at e1514b7bc219.

[Job states, qualified conclusions and reproduction details](review.json)
