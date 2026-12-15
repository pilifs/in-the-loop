# Proof Workflow review

Spring Batch #733 · Treat hash-prefixed lines as data when comments are disabled

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Partial build. Compile the pinned builder and its transitive Batch sources with JDK 8 and Spring Context 5.2.0.RELEASE. The upstream plugin fetch remains open. Two UTF-8 lines only. The direct reader and the full Gradle deployment remain open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`spring-04-batch`), 2026-12-15T00:27:41Z: Pin the compiled caller from the first measurement and each participating Batch class. Keep all inputs, controls, predictions and bounds. Why: The publisher only qualifies original project providers from an explicit classpath. Keep the first resource provider check separately. Bind the caller, builder and reader by class bytes on the same receipt-derived order. Changes: check, control, observation, prediction. **Made after results were collected** for what it registers (`20261215-000136-spring-04-batch-obse-j10-8cdb6be1`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/1.json)

**Parent `5ee6699ce319`.** The original JVM observation was `{"return": "[build, open, map(B,2), item=B, EOF, close]"}`.

**Landed revision `e5855c7e6bfb`.** The original JVM observation was `{"return": "[build, open, map(#A,1), item=#A, map(B,2), item=B, EOF, close]"}`.

[Landed comparison](https://github.com/spring-projects/spring-batch/compare/5ee6699ce3197878daa2ae0de18fd3b1d5958d4b...e5855c7e6bfb70ed7aea359c8a297dd87a4e9b23) · [Submitted PR](https://github.com/spring-projects/spring-batch/pull/733) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · J10.1

`[(B,2)]` → `[(#A,1),(B,2)]`, followed by EOF.

Use `#A\nB\n` with the empty prefix list.

No line starts with any member of an empty set. Both input lines are data.

Falsifier — The merge skips `#A`, renumbers `B` or produces a trailing empty record.

Alternative implementation — The merge skips `#A`, renumbers `B` or produces a trailing empty record.

Distinguishing public observation — Use `#A\nB\n` with the empty prefix list. `[(B,2)]` → `[(#A,1),(B,2)]`, followed by EOF.

Independent control — J10.3 — Set `comments("#")` on the original input. The configured prefix excludes the first line but cannot change its physical position.

Independent control — J10.3

- **parent** · finite original JVM · matched. {"return": "[build, open, map(B,2), item=B, EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j10-2a15b148/observations.json)
- **fix** · finite original JVM · matched. {"return": "[build, open, map(#A,1), item=#A, map(B,2), item=B, EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j10-2a15b148/observations.json)

### Variation · J10.2

`[(B,1)]` → `[(B,1),(#A,2)]`, followed by EOF.

Reverse only the lines to `B\n#A\n`.

Moving a data line to the end must preserve its text.

Falsifier — A dropped last line or wrong physical index.

Alternative implementation — A dropped last line or wrong physical index.

Distinguishing public observation — Reverse only the lines to `B\n#A\n`. `[(B,1)]` → `[(B,1),(#A,2)]`, followed by EOF.

Independent control — J10.3 — Set `comments("#")` on the original input. The configured prefix excludes the first line but cannot change its physical position.

Independent control — J10.3

- **parent** · finite original JVM · matched. {"return": "[build, open, map(B,1), item=B, EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j10-2a15b148/observations.json)
- **fix** · finite original JVM · matched. {"return": "[build, open, map(B,1), item=B, map(#A,2), item=#A, EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j10-2a15b148/observations.json)

### Control · J10.3

Both return only `B` at line `2`, then EOF.

Set `comments("#")` on the original input.

The configured prefix excludes the first line but cannot change its physical position.

Falsifier — The comment leaks or `B` becomes line `1`.

Alternative implementation — The comment leaks or `B` becomes line `1`.

Distinguishing public observation — Set `comments("#")` on the original input. Both return only `B` at line `2`, then EOF.

Independent control — Set `comments("#")` on the original input. The configured prefix excludes the first line but cannot change its physical position.

Independent control — J10.3

- **parent** · finite original JVM · matched. {"return": "[build, open, map(B,2), item=B, EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j10-2a15b148/observations.json)
- **fix** · finite original JVM · matched. {"return": "[build, open, map(B,2), item=B, EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j10-2a15b148/observations.json)

### Challenge · J10.4

Parent gives `[(B,2)]` in both histories → merge gives `[(#A,1),(B,2)]` in both.

Omit the comments call and compare against an explicitly empty list on the original input.

The PR explicitly groups omitted and empty configuration. A conditional special case for explicit emptiness would separate them.

Falsifier — The two builder histories diverge or both keep filtering on the merge.

Alternative implementation — The two builder histories diverge or both keep filtering on the merge.

Distinguishing public observation — Omit the comments call and compare against an explicitly empty list on the original input. Parent gives `[(B,2)]` in both histories → merge gives `[(#A,1),(B,2)]` in both.

Independent control — J10.3 — Set `comments("#")` on the original input. The configured prefix excludes the first line but cannot change its physical position.

Independent control — J10.3

- **parent** · finite original JVM · matched. {"return": "omitted=[build, open, map(B,2), item=B, EOF, close] / empty=[build, open, map(B,2), item=B, EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j10-2a15b148/observations.json)
- **fix** · finite original JVM · matched. {"return": "omitted=[build, open, map(#A,1), item=#A, map(B,2), item=B, EOF, close] / empty=[build, open, map(#A,1), item=#A, map(B,2), item=B, EOF, close]"} [Evidence](runs/20261215-000136-spring-04-batch-obse-j10-2a15b148/observations.json)

## Preservation and coverage

Registered controls include J10.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 24.6 minutes after submission.

Attempt `20261215-000136-spring-04-batch-obse-j10-8cdb6be1` used an earlier registration. [Original execution](runs/20261215-000136-spring-04-batch-obse-j10-8cdb6be1/execution.json)

Attempt `20261215-000136-spring-04-batch-obse-j10-8cdb6be1` ran under the plan as frozen, and is graded against it: none of its 8 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261215-000136-spring-04-batch-obse-j10-8cdb6be1` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j10-8cdb6be1.json)

[`20261215-000136-spring-04-batch-obse-j10-2a15b148` job specification](../../../../../jobs/2026/12/15/20261215-000136-spring-04-batch-obse-j10-2a15b148.json)

## Setup limitation

Resolve io.spring.gradle:spring-io-plugin:0.0.5.RELEASE in the original Gradle build. The release matcher then stopped at its mirror lookup. Only the separate pinned source build ran.

- [First withheld fetch](../../../../../results/2026/12/14/20261214-211302-resolve-490f15a0c683-j10-build-the-jars/result.json)
- [Supplemental build and earlier release attempts](../../../../../setups/spring-04-batch/setup-record.md)

[Execution record and original classpath](runs/20261215-000136-spring-04-batch-obse-j10-2a15b148/execution.json)

EW-1 uses identical LineHistory.java in the J04 and J10 caller folders. Each case compiles its own copy and adapter. No earlier verdict or caller reused. The material comes from verification/setups/spring-04-batch at e1514b7bc219. Supplemental setup task at 3755f425b480.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
