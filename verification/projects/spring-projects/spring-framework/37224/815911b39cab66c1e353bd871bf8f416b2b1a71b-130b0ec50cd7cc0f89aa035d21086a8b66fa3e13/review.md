# Proof Workflow review

Spring Framework #37224 · Read structured date headers in milliseconds and as instants

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `815911b39cab`.** The original JVM observation was `{"return": "millis=java.lang.IllegalArgumentException cause=null / instant=java.lang.IllegalArgumentException cause=null / retained=[@1, @-1]"}`.

**Landed revision `130b0ec50cd7`.** The original JVM observation was `{"return": "millis=1000 matched=true / instant=1970-01-01T00:00:01Z matched=true / retained=[@1, @-1]"}`.

[Landed comparison](https://github.com/spring-projects/spring-framework/compare/815911b39cab66c1e353bd871bf8f416b2b1a71b...130b0ec50cd7cc0f89aa035d21086a8b66fa3e13) · [Submitted PR](https://github.com/spring-projects/spring-framework/pull/37224) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · W10.1

Both calls throw `IllegalArgumentException` → 1000 ms and instant one second after the epoch.

Add `@1` then `@-1`.

The first entry is one second. Its short representation tests the parser’s minimum length.

Falsifier — The merge rejects `@1`, selects the second entry or treats seconds as milliseconds.

Alternative implementation — The merge rejects `@1`, selects the second entry or treats seconds as milliseconds.

Distinguishing public observation — Add `@1` then `@-1`. Both calls throw `IllegalArgumentException` → 1000 ms and instant one second after the epoch.

Independent control — W10.3 — The established HTTP date spelling already denotes that instant.

Independent control — W10.3

- **parent** · finite original JVM · matched. {"return": "millis=java.lang.IllegalArgumentException cause=null / instant=java.lang.IllegalArgumentException cause=null / retained=[@1, @-1]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w10-f2e5baa5/observations.json)
- **fix** · finite original JVM · matched. {"return": "millis=1000 matched=true / instant=1970-01-01T00:00:01Z matched=true / retained=[@1, @-1]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w10-f2e5baa5/observations.json)

### Variation · W10.2

Both calls throw `IllegalArgumentException` → −1000 ms and instant one second before the epoch.

Reverse only the value order to `@-1`, `@1`.

First-value selection must follow insertion order. Minus one second is distinct from the absent-header sentinel.

Falsifier — A positive instant, −1 ms, null or mismatch between readers.

Alternative implementation — A positive instant, −1 ms, null or mismatch between readers.

Distinguishing public observation — Reverse only the value order to `@-1`, `@1`. Both calls throw `IllegalArgumentException` → −1000 ms and instant one second before the epoch.

Independent control — W10.3 — The established HTTP date spelling already denotes that instant.

Independent control — W10.3

- **parent** · finite original JVM · matched. {"return": "millis=java.lang.IllegalArgumentException cause=null / instant=java.lang.IllegalArgumentException cause=null / retained=[@-1, @1]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w10-f2e5baa5/observations.json)
- **fix** · finite original JVM · matched. {"return": "millis=-1000 matched=true / instant=1969-12-31T23:59:59Z matched=true / retained=[@-1, @1]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w10-f2e5baa5/observations.json)

### Control · W10.3

Both return 1000 ms and the same instant as `Instant.ofEpochSecond(1)`.

Set just `Thu, 1 Jan 1970 00:00:01 GMT`.

The established HTTP date spelling already denotes that instant.

Falsifier — A classical date stops parsing or drifts with the local timezone.

Alternative implementation — A classical date stops parsing or drifts with the local timezone.

Distinguishing public observation — Set just `Thu, 1 Jan 1970 00:00:01 GMT`. Both return 1000 ms and the same instant as `Instant.ofEpochSecond(1)`.

Independent control — The established HTTP date spelling already denotes that instant.

Independent control — W10.3

- **parent** · finite original JVM · matched. {"return": "millis=1000 matched=true / instant=1970-01-01T00:00:01Z matched=true / retained=[Thu, 1 Jan 1970 00:00:01 GMT]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w10-f2e5baa5/observations.json)
- **fix** · finite original JVM · matched. {"return": "millis=1000 matched=true / instant=1970-01-01T00:00:01Z matched=true / retained=[Thu, 1 Jan 1970 00:00:01 GMT]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w10-f2e5baa5/observations.json)

### Challenge · W10.4

Both accessors throw `IllegalArgumentException` on both revisions.

Put invalid `@` first and valid `@1` second.

The first field needs a numeric payload. A usable later field cannot repair the first.

Falsifier — Either getter silently chooses the second or reports absence.

Alternative implementation — A reader might skip an invalid first value and silently accept the later timestamp.

Distinguishing public observation — Read milliseconds and the zoned instant independently with separate catches and inspect the retained header order.

Independent control — W10.3 — The established HTTP date spelling already denotes that instant.

Independent control — W10.3

- **parent** · finite original JVM · matched. {"return": "millis=java.lang.IllegalArgumentException cause=null / instant=java.lang.IllegalArgumentException cause=null / retained=[@, @1]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w10-f2e5baa5/observations.json)
- **fix** · finite original JVM · matched. {"return": "millis=java.lang.IllegalArgumentException cause=null / instant=java.lang.IllegalArgumentException cause=null / retained=[@, @1]"} [Evidence](runs/20261214-155830-spring-02-web-observ-w10-f2e5baa5/observations.json)

## Preservation and coverage

Registered controls include W10.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 22.4 minutes after submission.

[`20261214-155830-spring-02-web-observ-w10-f2e5baa5` job specification](../../../../../jobs/2026/12/14/20261214-155830-spring-02-web-observ-w10-f2e5baa5.json)

[Execution record and original classpath](runs/20261214-155830-spring-02-web-observ-w10-f2e5baa5/execution.json)

Fresh fixture. Only the Spring build profile was reused, with no previous verdict.

[Job states, qualified conclusions and reproduction details](review.json)
