# Proof Workflow review

Merge duplicate syslog structured-data IDs with deterministic field precedence

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent fails merging that bare ID. Landed is predicted to emit ctx.Amount followed by ctx.login, losing the event-specific prefix. The parent `5077b39cefdd` returned `NullPointerException`. The merge `0abfa7ded449` returned `ctx.Amount="1" ctx.login="joe"`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/observations.json) · candidate [`RC-4b224ebde5`](../../../../../review-candidates.md#rc-4b224ebde5)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `5077b39cefdd`.** The original JVM observation was `{"return": "NullPointerException"}`.

**Landed revision `0abfa7ded449`.** The original JVM observation was `{"return": "[Transfer@32473 A=\"x\" B=\"y\" Key=\"two\"]"}`.

The additional runtime on both original revisions passed its offline setup operation `bccc2bfee304`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/apache/logging-log4j2/compare/5077b39cefdd83aaddff50d01a4d737ccb318e07...0abfa7ded449895129656ad80b946b3bb2869606) · [Submitted PR](https://github.com/apache/logging-log4j2/pull/4420) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent fails at merge with NullPointerException. Landed emits [Transfer@32473 A="x" B="y" Key="two"] once.

Messages [A,B].

The later map overwrites Key, the default enterprise number qualifies the ID, and serialization sorts parameter names.

Falsifier — Two elements, wrong final Key, changed order or an exception on the landed pin.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/change-plan/receipts/37d821101370b6e37944e9429cbeec8df1e7b273b34ebc00f6d25e4361395162.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/observations.json)
- **fix** · finite original JVM · matched. {"return": "[Transfer@32473 A=\"x\" B=\"y\" Key=\"two\"]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/observations.json)

### Variation · q2

Parent again fails. Landed emits [Transfer@32473 A="x" B="y" Key="one"] once.

Reverse only the message order to [B,A].

Reversal changes key precedence while preserving alphabetical parameter order.

Falsifier — Key remains two or the parameters are emitted in insertion order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/change-plan/receipts/08d04b49d67a90eb89d1e17205b1574f181872cad26d2a7cedce88fa61e1435f.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/observations.json)
- **fix** · finite original JVM · matched. {"return": "[Transfer@32473 A=\"x\" B=\"y\" Key=\"one\"]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/observations.json)

### Control · q3

Both emit [Transfer@32473 A="x" Key="one"] once.

Use A alone.

A single element requires formatting but no union.

Falsifier — Either revision loses a field or changes its output order.

Independent control — Independent expected readback: A single element requires formatting but no union.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/change-plan/receipts/6ccfe3fd6e2bfa82b98ab985d10c2f138cc801cf9d0f5019647c8e96f01e4347.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[Transfer@32473 A=\"x\" Key=\"one\"]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/observations.json)
- **fix** · finite original JVM · matched. {"return": "[Transfer@32473 A=\"x\" Key=\"one\"]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/observations.json)

### Challenge · q4

Parent raises UnsupportedOperationException. Landed emits the original expected element and leaves both inputs unchanged.

On the original history use explicit ID Transfer@32473 for both messages. Read both input maps again after formatting.

The spelling now already contains the enterprise number. An immutable message map must be copied before union.

Falsifier — The landed string depends on ID spelling, or formatting mutates either source.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/change-plan/receipts/9190c8a599ce4479a286431b717ce08ecb1035ffea1074da26f4bb4e701357bd.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "UnsupportedOperationException|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/observations.json)
- **fix** · finite original JVM · matched. {"return": "[Transfer@32473 A=\"x\" B=\"y\" Key=\"two\"]|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/observations.json)

### Remaining defect · q5

Parent fails merging that bare ID. Landed is predicted to emit ctx.Amount followed by ctx.login, losing the event-specific prefix.

Put login=joe into event context data, use message ID mdc with Amount=1, and set mdcPrefix="ctx." and eventPrefix="evt.".

The builder documents distinct sources for those two prefixes. The merged element retains a single prefix from its MDC predecessor.

Falsifier — The merged output uses evt.Amount and ctx.login exactly once each.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/change-plan/receipts/37ff3e08fb11ae12a8801a5c103292d70f67489a17338b03f8768cb856d78148.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/observations.json)
- **fix** · finite original JVM · matched. {"return": "ctx.Amount=\"1\" ctx.login=\"joe\""} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/observations.json)

### Formal obligation · general

Merge duplicate syslog structured-data IDs with deterministic field precedence

All supported public inputs, configurations and operation histories at this entry.

The PR reports two exception types under a reflection-based run with assertion stand-ins. The landed tests cover distinct fields, both ID spellings and an MDC collision. A substring test of two disjoint fields cannot establish repeated-key precedence or source-specific prefixes.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 39.1 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4420-2053f1cc/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
