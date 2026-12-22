# Proof Workflow review

Spring Boot #52507 · Encode a missing Logback message as GELF text

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `U24.6` · First event: `short_message` is null → `(blank)`, and on both `full_message` begins with the text `null` before the exception line. Second event: on both `_error_message` is present with JSON null. The parent `ada21161199a` returned `null message, exception with a message: formatted=null / $={12} / $.version="1.1" / $.short_message=null / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name="INFO" / $._process_thread_name="main" / $.host="cart" / $._log_…`. The merge `0b8c2a7ef227` returned `null message, exception with a message: formatted=null / $={12} / $.version="1.1" / $.short_message="(blank)" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name="INFO" / $._process_thread_name="main" / $.host="cart" / $.…`. [Claim](#remaining-defect--u246) · [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json) · candidate [`RC-3f71ce296c`](../../../../../review-candidates.md#rc-3f71ce296c)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U24.1 to U24.4 are the brief’s. Rows U24.5 to U24.6 were added by this run and registered with them, before any measurement. The observations are of the Logback StructuredLogEncoder with format `gelf` on the two pinned core/spring-boot archives (4.0.10-SNAPSHOT), Logback 1.5.38 and Temurin 25.0.5+8, for an event built by hand with a fixed instant. No Graylog server reads the records, so whether a server accepts one is outside them. The Log4j2 formatter, MDC values and key-value pairs, markers, a custom stack trace printer and `logging.structured.json` settings are outside them too. Both builds resolved released Spring Framework 7.0.10 jars.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `ada21161199a`.** The original JVM observation was `{"return": "formatted=null / $={8} / $.version=\"1.1\" / $.short_message=null / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\""}`.

**Landed revision `0b8c2a7ef227`.** The original JVM observation was `{"return": "formatted=null / $={8} / $.version=\"1.1\" / $.short_message=\"(blank)\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\""}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/ada21161199a13bab8044c4898915f6f08af1ddc...0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52507) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U24.1

Parent emits a present `short_message` with JSON null → merge emits the string `(blank)`.

Encode an event with a null formatted message and no exception.

The PR records Graylog rejecting null. The existing blank-text policy supplies a specific nonempty fallback.

Falsifier — The merged key is absent, null, empty or a string other than `(blank)`.

Alternative implementation — The merged key is absent, null, empty or a string other than `(blank)`.

Distinguishing public observation — Encode an event with a null formatted message and no exception. Parent emits a present `short_message` with JSON null → merge emits the string `(blank)`.

Independent control — U24.3 — A user-provided string has content even if its spelling resembles a JSON token.

Independent control — U24.3

- **parent** · finite original JVM · matched. {"return": "formatted=null / $={8} / $.version=\"1.1\" / $.short_message=null / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)
- **fix** · finite original JVM · matched. {"return": "formatted=null / $={8} / $.version=\"1.1\" / $.short_message=\"(blank)\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)

### Variation · U24.2

Both serialize `short_message` as `(blank)`.

Change only the message from null to one space.

Whitespace contains no message text and already qualifies for the fallback.

Falsifier — Either keeps a space or emits a null field.

Alternative implementation — Either keeps a space or emits a null field.

Distinguishing public observation — Change only the message from null to one space. Both serialize `short_message` as `(blank)`.

Independent control — U24.3 — A user-provided string has content even if its spelling resembles a JSON token.

Independent control — U24.3

- **parent** · finite original JVM · matched. {"return": "formatted=String(1)=  / $={8} / $.version=\"1.1\" / $.short_message=\"(blank)\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)
- **fix** · finite original JVM · matched. {"return": "formatted=String(1)=  / $={8} / $.version=\"1.1\" / $.short_message=\"(blank)\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)

### Control · U24.3

Both preserve the JSON string `null` as text.

Set the message to the literal four-character string `null`.

A user-provided string has content even if its spelling resembles a JSON token.

Falsifier — Either substitutes `(blank)` or writes a JSON null value.

Alternative implementation — Either substitutes `(blank)` or writes a JSON null value.

Distinguishing public observation — Set the message to the literal four-character string `null`. Both preserve the JSON string `null` as text.

Independent control — A user-provided string has content even if its spelling resembles a JSON token.

Independent control — U24.3

- **parent** · finite original JVM · matched. {"return": "formatted=String(4)=null / $={8} / $.version=\"1.1\" / $.short_message=\"null\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)
- **fix** · finite original JVM · matched. {"return": "formatted=String(4)=null / $={8} / $.version=\"1.1\" / $.short_message=\"null\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)

### Challenge · U24.4

Parent emits null → merge emits `(blank)` for `short_message`. Both retain `_error_type` equal to `java.lang.RuntimeException` and a stack trace in `full_message`.

Keep the null message and attach a `ThrowableProxy` for a message-less `RuntimeException`.

Exception metadata is independent of whether the caller supplied text. The throwable class gives the trace a known marker.

Falsifier — The merge loses the error type or trace, or emits a null short message only with an exception.

Alternative implementation — The placeholder could be chosen only on the path without an exception, or the repair could replace the exception’s fields along with the message. A record without an exception shows neither.

Distinguishing public observation — Read `getFormattedMessage()` before encoding. Then record every path of the encoded record in the order written, with the JSON type of each value: a string in quotes, a number, or the bare word null. A string that carries stack frames is shown as its text before the first frame, with whether that frame is the caller’s.

Independent control — U24.3 — A user-provided string has content even if its spelling resembles a JSON token.

Independent control — U24.3

- **parent** · finite original JVM · matched. {"return": "formatted=null / $={12} / $.version=\"1.1\" / $.short_message=null / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\" / $.full_message=trace[before the first frame=\"null\\u000A\\u000Ajava.lang.RuntimeException\" first frame in the caller=true] / $._error_type=\"java.lang.RuntimeException\" / $._error_stack_trace=trace[before the first frame=\"java.lang.RuntimeException\" first frame in the caller=true] / $._error_message=null"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)
- **fix** · finite original JVM · matched. {"return": "formatted=null / $={12} / $.version=\"1.1\" / $.short_message=\"(blank)\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\" / $.full_message=trace[before the first frame=\"null\\u000A\\u000Ajava.lang.RuntimeException\" first frame in the caller=true] / $._error_type=\"java.lang.RuntimeException\" / $._error_stack_trace=trace[before the first frame=\"java.lang.RuntimeException\" first frame in the caller=true] / $._error_message=null"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)

### Variation · U24.5

Both serialize `short_message` as `(blank)` for each event.

Encode an event whose message is the empty string, then one whose message is a tab and a line feed.

Neither message has text. The existing policy already covers a string that is not null and has no text.

Falsifier — Either revision keeps the empty or whitespace string, or emits null.

Alternative implementation — The merge moved the reading of the message into the placeholder method. It could have changed what counts as blank for a string that is not null.

Distinguishing public observation — Encode an event whose message is the empty string, then one whose message is a tab and a line feed. Both serialize `short_message` as `(blank)` for each event.

Independent control — U24.3 — A user-provided string has content even if its spelling resembles a JSON token.

Independent control — U24.3

- **parent** · finite original JVM · matched. {"return": "empty: formatted=String(0)= / $={8} / $.version=\"1.1\" / $.short_message=\"(blank)\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\" || tab and line feed: formatted=String(2)=\\u0009\\u000A / $={8} / $.version=\"1.1\" / $.short_message=\"(blank)\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty: formatted=String(0)= / $={8} / $.version=\"1.1\" / $.short_message=\"(blank)\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\" || tab and line feed: formatted=String(2)=\\u0009\\u000A / $={8} / $.version=\"1.1\" / $.short_message=\"(blank)\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\""} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)

### Remaining defect · U24.6

First event: `short_message` is null → `(blank)`, and on both `full_message` begins with the text `null` before the exception line. Second event: on both `_error_message` is present with JSON null.

Encode an event with a null message and `new RuntimeException("boom")`, then one with message `hold` and a message-less `RuntimeException`.

The full message joins the formatted message to the stack trace as text, and the merge changed `short_message` alone. The error message is the exception’s own, which is null here.

Falsifier — The merged `full_message` does not begin with `null`, or `_error_message` is absent or a string.

Alternative implementation — The repair could have covered every field that is built from a missing message. A reader that rejects or shows a null would then meet none after the merge.

Distinguishing public observation — Encode an event with a null message and `new RuntimeException("boom")`, then one with message `hold` and a message-less `RuntimeException`. First event: `short_message` is null → `(blank)`, and on both `full_message` begins with the text `null` before the exception line. Second event: on both `_error_message` is present with JSON null.

Independent control — U24.3 — A user-provided string has content even if its spelling resembles a JSON token.

Independent control — U24.3

- **parent** · finite original JVM · matched. {"return": "null message, exception with a message: formatted=null / $={12} / $.version=\"1.1\" / $.short_message=null / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\" / $.full_message=trace[before the first frame=\"null\\u000A\\u000Ajava.lang.RuntimeException: boom\" first frame in the caller=true] / $._error_type=\"java.lang.RuntimeException\" / $._error_stack_trace=trace[before the first frame=\"java.lang.RuntimeException: boom\" first frame in the caller=true] / $._error_message=\"boom\" || message, exception without one: formatted=String(4)=hold / $={12} / $.version=\"1.1\" / $.short_message=\"hold\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\" / $.full_message=trace[before the first frame=\"hold\\u000A\\u000Ajava.lang.RuntimeException\" first frame in the caller=true] / $._error_type=\"java.lang.RuntimeException\" / $._error_stack_trace=trace[before the first frame=\"java.lang.RuntimeException\" first frame in the caller=true] / $._error_message=null"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)
- **fix** · finite original JVM · matched. {"return": "null message, exception with a message: formatted=null / $={12} / $.version=\"1.1\" / $.short_message=\"(blank)\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\" / $.full_message=trace[before the first frame=\"null\\u000A\\u000Ajava.lang.RuntimeException: boom\" first frame in the caller=true] / $._error_type=\"java.lang.RuntimeException\" / $._error_stack_trace=trace[before the first frame=\"java.lang.RuntimeException: boom\" first frame in the caller=true] / $._error_message=\"boom\" || message, exception without one: formatted=String(4)=hold / $={12} / $.version=\"1.1\" / $.short_message=\"hold\" / $.timestamp=number:1767323045.678 / $.level=number:6 / $._level_name=\"INFO\" / $._process_thread_name=\"main\" / $.host=\"cart\" / $._log_logger=\"example.Cart\" / $.full_message=trace[before the first frame=\"hold\\u000A\\u000Ajava.lang.RuntimeException\" first frame in the caller=true] / $._error_type=\"java.lang.RuntimeException\" / $._error_stack_trace=trace[before the first frame=\"java.lang.RuntimeException\" first frame in the caller=true] / $._error_message=null"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json)

## Preservation and coverage

Registered controls include U24.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 29.9 minutes after submission.

[`20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313` job specification](../../../../../jobs/2026/12/22/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313.json)

[Execution record and original classpath](runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/execution.json)

examples/626-boot-ecs-nonfinite-values/caller/PublicCaller.java (as of 6b3d80f838e6), the fixture the brief names, captures a formatted event and reads it with an independent JSON reader. Both are kept. JsonPaths.java is new in this registration and byte-identical in U23 and U24. It keeps that example’s strict Jackson reader, which fails on trailing tokens and tells a string from a number and from a missing member. It adds that a repeated member name is refused, a decimal number is kept as written, and every path is listed in the order written with the member count of each object. EncodedEvent.java is new in this registration and byte-identical in U23 and U24: one hand-built Logback event with fixed values through Boot’s encoder, in a Logback context of its own. The formatter is GELF, and the event is built by hand so that its message can be null. No observation or verdict of that example is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
