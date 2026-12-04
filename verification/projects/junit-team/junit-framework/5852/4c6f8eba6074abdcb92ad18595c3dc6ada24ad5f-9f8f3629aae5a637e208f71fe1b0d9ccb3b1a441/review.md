# Proof Workflow review

Each CsvSource value-array element should supply an independent CSV input, even when a quote would continue across the join between elements.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `4c6f8eba6074`.** The original JVM returned `{"return": "1/0|[[a, b\nc, d]]"}`.

**Landed revision `9f8f3629aae5`.** The original JVM returned `{"return": "2/0|[[a, b], [c', d]]"}`.

The additional runtime on both original revisions passed its offline setup operation `bca94f21da3a`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/junit-team/junit-framework/compare/4c6f8eba6074abdcb92ad18595c3dc6ada24ad5f...9f8f3629aae5a637e208f71fe1b0d9ccb3b1a441) · [Submitted PR](https://github.com/junit-team/junit-framework/pull/5852) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent invokes once with `[a, b\nc, d]` (three fields). Merge invokes twice with `[a,b]`, then `[c',d]`.

Supply `@CsvSource({"a, 'b", "c', d"})`.

The parent joins the source strings with LF. A parser reset between documents ends the unterminated quote after `b`. The quote after unquoted `c` is literal.

Falsifier — The merge combines invocations, drops a field, changes its text, or reports a different order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/change-plan/receipts/a11446f5672fa3870dc4f9ae788835292b2644b0ce495d3086dc88db7ad60951.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1/0|[[a, b\nc, d]]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/observations.json)
- **fix** · finite original JVM · matched. {"return": "2/0|[[a, b], [c', d]]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/observations.json)

### Variation · q2

Both invoke twice, first `[c',d]`, then `[a,b]`.

Reverse only the two `value[]` elements.

The trailing unmatched opening quote is now at the end of the aggregate input as well as at the end of its own document.

Falsifier — Either revision produces a cross-record newline or changes row order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/change-plan/receipts/6a0c44f4dc270939f4d05467b4d034d8352cf1a61ea53d4c5016cd750128d3da.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2/0|[[c', d], [a, b]]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/observations.json)
- **fix** · finite original JVM · matched. {"return": "2/0|[[c', d], [a, b]]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/observations.json)

### Control · q3

Both invoke twice with `[a,b]`, then `[c,d]`.

Use two balanced values `"a, 'b'"` and `"c, d"`.

A closed quote ends before the boundary under either scope rule.

Falsifier — Rows combine, reorder or retain quote delimiters.

Independent control — Independent expected readback: A closed quote ends before the boundary under either scope rule.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/change-plan/receipts/65bf5d0ca8dd07909250d814b7c6663aea3f39c80aff7f794e5cef65a42431b8.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2/0|[[a, b], [c, d]]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/observations.json)
- **fix** · finite original JVM · matched. {"return": "2/0|[[a, b], [c, d]]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/observations.json)

### Challenge · q4

Both invoke once with `[a, b\nc, d]`.

Place the original character sequence in a single `value[]` element `"a, 'b\nc', d"`.

Here the newline is inside one quoted field in one document. No annotation-element boundary interrupts it.

Falsifier — The merge splits at LF inside a single quoted value, rejects it, or loses a column.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/change-plan/receipts/146e7f47beab0dd938c414ea9de2e5e20702b62ee3ace84eaba15468bfe08c72.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1/0|[[a, b\nc, d]]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/observations.json)
- **fix** · finite original JVM · matched. {"return": "1/0|[[a, b\nc, d]]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/observations.json)

### Formal obligation · general

Each CsvSource value-array element should supply an independent CSV input, even when a quote would continue across the join between elements.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR attributes cross-element quoting to JUnit 6’s switch to FastCSV and the LF that joined annotation elements into one input. `CsvArgumentsProviderTests` asserts two exact rows on the merge and multiple records in one element. Merely counting successful tests, or binding two arguments while ignoring a third, would conceal the parent’s field shape.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 55.2 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/fresh-builds.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-junit-framework-5852-2b2f86f5/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
