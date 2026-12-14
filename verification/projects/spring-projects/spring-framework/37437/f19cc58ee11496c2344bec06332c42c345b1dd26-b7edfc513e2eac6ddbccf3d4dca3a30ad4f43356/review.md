# Proof Workflow review

Spring Framework #37437 · Retry policy text shows only active timeouts

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `f19cc58ee114`.** The original JVM observation was `{"return": "getter=PT0.042S omitted=true active=false B=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3] text=DefaultRetryPolicy[backOff=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3]]"}`.

**Landed revision `b7edfc513e2e`.** The original JVM observation was `{"return": "getter=PT0.042S omitted=false active=true B=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3] text=DefaultRetryPolicy[timeout=PT0.042S, backOff=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3]]"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/f19cc58ee11496c2344bec06332c42c345b1dd26...b7edfc513e2eac6ddbccf3d4dca3a30ad4f43356) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37437) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · C06.1

`DefaultRetryPolicy[backOff=B] → DefaultRetryPolicy[timeout=PT0.042S, backOff=B]`.

Set `d = Duration.ofMillis(42)`.

42 milliseconds is 0.042 seconds. Use the duration’s ISO rendering.

Falsifier — The merge loses the fraction or omits or duplicates the field.

Alternative implementation — The merge loses the fraction or omits or duplicates the field.

Distinguishing public observation — Set `d = Duration.ofMillis(42)`. `DefaultRetryPolicy[backOff=B] → DefaultRetryPolicy[timeout=PT0.042S, backOff=B]`.

Independent control — C06.3 — Default and explicitly disabled describe the same configuration.

Independent control — C06.3

- **parent** · finite original JVM · matched. {"return": "getter=PT0.042S omitted=true active=false B=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3] text=DefaultRetryPolicy[backOff=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3]]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c06-3fc68215/observations.json)
- **fix** · finite original JVM · matched. {"return": "getter=PT0.042S omitted=false active=true B=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3] text=DefaultRetryPolicy[timeout=PT0.042S, backOff=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3]]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c06-3fc68215/observations.json)

### Variation · C06.2

Both give `DefaultRetryPolicy[backOff=B]` with zero from the timeout getter.

Change only `d` to `Duration.ZERO`.

Zero disables the timeout and should have no diagnostic field.

Falsifier — Either renders `timeout=PT0S` or changes the getter.

Alternative implementation — Either renders `timeout=PT0S` or changes the getter.

Distinguishing public observation — Change only `d` to `Duration.ZERO`. Both give `DefaultRetryPolicy[backOff=B]` with zero from the timeout getter.

Independent control — C06.3 — Default and explicitly disabled describe the same configuration.

Independent control — C06.3

- **parent** · finite original JVM · matched. {"return": "getter=PT0S omitted=true active=false B=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3] text=DefaultRetryPolicy[backOff=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3]]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c06-3fc68215/observations.json)
- **fix** · finite original JVM · matched. {"return": "getter=PT0S omitted=true active=false B=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3] text=DefaultRetryPolicy[backOff=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3]]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c06-3fc68215/observations.json)

### Control · C06.3

Both have zero timeout and render `DefaultRetryPolicy[backOff=B]`.

Leave the builder at defaults, with no `timeout` call.

Default and explicitly disabled describe the same configuration.

Falsifier — Default output and explicit-zero output differ on either side.

Alternative implementation — Default output and explicit-zero output differ on either side.

Distinguishing public observation — Leave the builder at defaults, with no `timeout` call. Both have zero timeout and render `DefaultRetryPolicy[backOff=B]`.

Independent control — Default and explicitly disabled describe the same configuration.

Independent control — C06.3

- **parent** · finite original JVM · matched. {"return": "getter=PT0S omitted=true active=false B=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3] text=DefaultRetryPolicy[backOff=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3]]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c06-3fc68215/observations.json)
- **fix** · finite original JVM · matched. {"return": "getter=PT0S omitted=true active=false B=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3] text=DefaultRetryPolicy[backOff=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3]]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c06-3fc68215/observations.json)

### Challenge · C06.4

Both return true. Both start with `DefaultRetryPolicy[includes=[java.io.IOException], ` then the parent has `backOff=B]` and the merge has `timeout=PT0.042S, backOff=B]`.

Add `.includes(IOException.class)` before the original timeout and call `shouldRetry(new IOException())` after rendering.

Enabled filters precede the timeout, which precedes the backoff. Reporting must leave the inclusion active.

Falsifier — Missing filter, reordered fields or the included exception no longer qualifies.

Alternative implementation — A stored timeout is invisible, zero is printed, or displaying the policy disrupts its live filter.

Distinguishing public observation — Compare the complete description with the backoff from this instance and query the IOException filter afterward.

Independent control — C06.3 — Default and explicitly disabled describe the same configuration.

Independent control — C06.3

- **parent** · finite original JVM · matched. {"return": "getter=PT0.042S omitted=true active=false retry=true B=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3] text=DefaultRetryPolicy[includes=[java.io.IOException], backOff=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3]]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c06-3fc68215/observations.json)
- **fix** · finite original JVM · matched. {"return": "getter=PT0.042S omitted=false active=true retry=true B=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3] text=DefaultRetryPolicy[includes=[java.io.IOException], timeout=PT0.042S, backOff=ExponentialBackOff[initialInterval=1000, jitter=0, multiplier=1.0, maxInterval=9223372036854775807, maxElapsedTime=9223372036854775807, maxAttempts=3]]"} [Evidence](runs/20261214-130541-spring-01-core-obser-c06-3fc68215/observations.json)

## Preservation and coverage

Registered controls include C06.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 47.8 minutes after submission.

Earlier stop in `20261214-130541-spring-01-core-obser-c06-f90e9b2e`. prepare the runtime dependency reactor-core-3.9.0-SNAPSHOT.jar at its registered digest

[`20261214-130541-spring-01-core-obser-c06-f90e9b2e` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c06-f90e9b2e.json)

[`20261214-130541-spring-01-core-obser-c06-3fc68215` job specification](../../../../../jobs/2026/12/14/20261214-130541-spring-01-core-obser-c06-3fc68215.json)

[Execution record and original classpath](runs/20261214-130541-spring-01-core-obser-c06-3fc68215/execution.json)

Fresh policy per history. No earlier caller or verdict reused.

[Job states, qualified conclusions and reproduction details](review.json)
