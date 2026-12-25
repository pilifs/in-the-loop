# Proof Workflow review

S12 · Spring Boot #52557 · Microsecond output keeps the full signed range

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `7c1bef5e4d7d`.** The original JVM observation was `{"return": "print threw java.lang.ArithmeticException cause=null"}`.

**Landed revision `9ef5b48b9a07`.** The original JVM observation was `{"return": "9223372036854775807us"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/7c1bef5e4d7d74642eca5defe24beec37f57810f...9ef5b48b9a077778763fc95224136c3aec843144) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52557) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · S12.1

`ArithmeticException` → `9223372036854775807us`.

Take `m = Long.MAX_VALUE`.

The requested count fits exactly even though multiplying it by 1,000 exceeds `long`.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Round negative microseconds down.

Distinguishing public observation — Take `m = Long.MAX_VALUE`. Compare the complete registered return or exception.

Independent control — S12.3

Independent control — S12.3

- **parent** · finite original JVM · matched. {"return": "print threw java.lang.ArithmeticException cause=null"} [Evidence](runs/20261215-095519-pr-spring-boot-52557-review-406da010/observations.json)
- **fix** · finite original JVM · matched. {"return": "9223372036854775807us"} [Evidence](runs/20261215-095519-pr-spring-boot-52557-review-406da010/observations.json)

### Variation · S12.2

`ArithmeticException` → `-9223372036854775808us`.

Change only `m` to `Long.MIN_VALUE`.

The negative endpoint is a valid signed count in its own right.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Round negative microseconds down.

Distinguishing public observation — Change only `m` to `Long.MIN_VALUE`. Compare the complete registered return or exception.

Independent control — S12.3

Independent control — S12.3

- **parent** · finite original JVM · matched. {"return": "print threw java.lang.ArithmeticException cause=null"} [Evidence](runs/20261215-095519-pr-spring-boot-52557-review-406da010/observations.json)
- **fix** · finite original JVM · matched. {"return": "-9223372036854775808us"} [Evidence](runs/20261215-095519-pr-spring-boot-52557-review-406da010/observations.json)

### Control · S12.3

Both return `-1us`.

Print `Duration.ofNanos(-1999)` in the same unit.

Discarding a fractional microsecond truncates toward zero.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Round negative microseconds down.

Distinguishing public observation — Print `Duration.ofNanos(-1999)` in the same unit. Compare the complete registered return or exception.

Independent control — S12.3

Independent control — S12.3

- **parent** · finite original JVM · matched. {"return": "-1us"} [Evidence](runs/20261215-095519-pr-spring-boot-52557-review-406da010/observations.json)
- **fix** · finite original JVM · matched. {"return": "-1us"} [Evidence](runs/20261215-095519-pr-spring-boot-52557-review-406da010/observations.json)

### Challenge · S12.4

Parent throws in both prints. Merge round-trips the first to exactly `m` microseconds and throws `ArithmeticException` on the second.

Add 999 ns to the positive endpoint, print and parse. Separately add 1,000 ns to that original endpoint and print.

The final representable bucket spans 1,000 consecutive nanosecond counts. The next whole microsecond is out of range.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Round negative microseconds down.

Distinguishing public observation — Add 999 ns to the positive endpoint, print and parse. Separately add 1,000 ns to that original endpoint and print. Compare the complete registered return or exception.

Independent control — S12.3

Independent control — S12.3

- **parent** · finite original JVM · matched. {"return": "+999ns print threw java.lang.ArithmeticException cause=null / +1000ns print threw java.lang.ArithmeticException cause=null"} [Evidence](runs/20261215-095519-pr-spring-boot-52557-review-406da010/observations.json)
- **fix** · finite original JVM · matched. {"return": "+999ns 9223372036854775807us parsedAsEndpoint=true / +1000ns print threw java.lang.ArithmeticException cause=null"} [Evidence](runs/20261215-095519-pr-spring-boot-52557-review-406da010/observations.json)

### Challenge · S12.5

-999ns print threw java.lang.ArithmeticException cause=null / -1000ns print threw java.lang.ArithmeticException cause=null to -999ns -9223372036854775808us parsedAsEndpoint=true / -1000ns print threw java.lang.ArithmeticException cause=null

Mirror the last two outward displacements at the minimum.

Mirror the last two outward displacements at the minimum. The expected readback is computed from the card's independent model.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Round negative microseconds down.

Distinguishing public observation — Mirror the last two outward displacements at the minimum. Compare the complete registered return or exception.

Independent control — S12.3

Independent control — S12.3

- **parent** · finite original JVM · matched. {"return": "-999ns print threw java.lang.ArithmeticException cause=null / -1000ns print threw java.lang.ArithmeticException cause=null"} [Evidence](runs/20261215-095519-pr-spring-boot-52557-review-406da010/observations.json)
- **fix** · finite original JVM · matched. {"return": "-999ns -9223372036854775808us parsedAsEndpoint=true / -1000ns print threw java.lang.ArithmeticException cause=null"} [Evidence](runs/20261215-095519-pr-spring-boot-52557-review-406da010/observations.json)

## Preservation and coverage

Registered controls include S12.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 288.3 minutes after submission.

[`20261215-095519-pr-spring-boot-52557-review-406da010` job specification](../../../../../../../jobs/2026/12/15/20261215-095519-pr-spring-boot-52557-review-406da010.json)

[Execution record and original classpath](runs/20261215-095519-pr-spring-boot-52557-review-406da010/execution.json)

verification/projects/spring-projects/spring-boot/52557/7c1bef5e4d7d74642eca5defe24beec37f57810f-9ef5b48b9a077778763fc95224136c3aec843144/review.md supplies the original histories. Only the registered child domain is in scope.

[Job states, qualified conclusions and reproduction details](review.json)
