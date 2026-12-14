# Proof Workflow review

Spring Boot #52557 · Microsecond output keeps the full signed range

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

### Intent · B05.1

`ArithmeticException` → `9223372036854775807us`.

Take `m = Long.MAX_VALUE`.

The requested count fits exactly even though multiplying it by 1,000 exceeds `long`.

Falsifier — The merge throws, wraps around or prints a different unit.

Alternative implementation — The merge throws, wraps around or prints a different unit.

Distinguishing public observation — Take `m = Long.MAX_VALUE`. `ArithmeticException` → `9223372036854775807us`.

Independent control — B05.3 — Discarding a fractional microsecond truncates toward zero.

Independent control — B05.3

- **parent** · finite original JVM · matched. {"return": "print threw java.lang.ArithmeticException cause=null"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b05-03aa4909/observations.json)
- **fix** · finite original JVM · matched. {"return": "9223372036854775807us"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b05-03aa4909/observations.json)

### Variation · B05.2

`ArithmeticException` → `-9223372036854775808us`.

Change only `m` to `Long.MIN_VALUE`.

The negative endpoint is a valid signed count in its own right.

Falsifier — The merged result clips the endpoint or loses the sign.

Alternative implementation — The merged result clips the endpoint or loses the sign.

Distinguishing public observation — Change only `m` to `Long.MIN_VALUE`. `ArithmeticException` → `-9223372036854775808us`.

Independent control — B05.3 — Discarding a fractional microsecond truncates toward zero.

Independent control — B05.3

- **parent** · finite original JVM · matched. {"return": "print threw java.lang.ArithmeticException cause=null"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b05-03aa4909/observations.json)
- **fix** · finite original JVM · matched. {"return": "-9223372036854775808us"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b05-03aa4909/observations.json)

### Control · B05.3

Both return `-1us`.

Print `Duration.ofNanos(-1999)` in the same unit.

Discarding a fractional microsecond truncates toward zero.

Falsifier — The result is `-2us`, unsigned or fractional.

Alternative implementation — The result is `-2us`, unsigned or fractional.

Distinguishing public observation — Print `Duration.ofNanos(-1999)` in the same unit. Both return `-1us`.

Independent control — Discarding a fractional microsecond truncates toward zero.

Independent control — B05.3

- **parent** · finite original JVM · matched. {"return": "-1us"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b05-03aa4909/observations.json)
- **fix** · finite original JVM · matched. {"return": "-1us"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b05-03aa4909/observations.json)

### Challenge · B05.4

Parent throws in both prints. Merge round-trips the first to exactly `m` microseconds and throws `ArithmeticException` on the second.

Add 999 ns to the positive endpoint, print and parse. Separately add 1,000 ns to that original endpoint and print.

The final representable bucket spans 1,000 consecutive nanosecond counts. The next whole microsecond is out of range.

Falsifier — The merge rounds up early, silently saturates, or emits text that cannot be parsed back.

Alternative implementation — A saturating or rounding implementation could print the maximum for both neighbors.

Distinguishing public observation — Compare signed endpoint strings, print and parse the last fractional bucket, and exercise the first out-of-range microsecond separately.

Independent control — B05.3 — Discarding a fractional microsecond truncates toward zero.

Independent control — B05.3

- **parent** · finite original JVM · matched. {"return": "+999ns print threw java.lang.ArithmeticException cause=null / +1000ns print threw java.lang.ArithmeticException cause=null"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b05-03aa4909/observations.json)
- **fix** · finite original JVM · matched. {"return": "+999ns 9223372036854775807us parsedAsEndpoint=true / +1000ns print threw java.lang.ArithmeticException cause=null"} [Evidence](runs/20261214-201315-spring-03-boot-obser-b05-03aa4909/observations.json)

## Preservation and coverage

Registered controls include B05.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 16.7 minutes after submission.

[`20261214-201315-spring-03-boot-obser-b05-03aa4909` job specification](../../../../../jobs/2026/12/14/20261214-201315-spring-03-boot-obser-b05-03aa4909.json)

[Execution record and original classpath](runs/20261214-201315-spring-03-boot-obser-b05-03aa4909/execution.json)

Fresh caller. The shared Spring Boot profile at 3aff3aa005fa supplied the conditional build settings. No earlier verdict was reused.

[Job states, qualified conclusions and reproduction details](review.json)
