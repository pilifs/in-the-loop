# Proof Workflow review

Spring Boot #52228 · Keep Logback colours correct across events and restarts

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `U20.5` · `[S(1;31), S(33)]` → `[S(1;31), S(1;31)]` predicted. The second start can retain stale styles. The parent `43dfe6bb61d2` returned `[\u001B[1;31min\u001B[0;39m, \u001B[33min\u001B[0;39m]`. The merge `4b6d48b07c61` returned `[\u001B[1;31min\u001B[0;39m, \u001B[1;31min\u001B[0;39m]`. [Claim](#remaining-defect--u205) · [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json) · candidate [`RC-f5d62f2bdb`](../../../../../review-candidates.md#rc-f5d62f2bdb)

**Primary intent — the property holds on the parent and on the merge.** Rows U20.1 to U20.5 are the brief’s. Rows U20.6 to U20.7 were added by this run and registered with them, before any measurement. The observations are of ColorConverter on the two pinned core/spring-boot archives, Logback 1.5.38 and Temurin 25.0.5+8, with AnsiOutput forced on and restored. Timing, which the pull request is about, is not measured. Background colours, the Log4j2 converter and concurrent use of one converter are outside them. Both builds resolved 41 timestamped Spring Framework 7.0.10 snapshot modules (latest 2026-10-26), as setup recorded.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `43dfe6bb61d2`.** The original JVM observation was `{"return": "\\u001B[1;31min\\u001B[0;39m"}`.

**Landed revision `4b6d48b07c61`.** The original JVM observation was `{"return": "\\u001B[1;31min\\u001B[0;39m"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/43dfe6bb61d28ef0a4fae559d3984d77166b5757...4b6d48b07c615da0d0cd6a029ffc80307cda6531) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52228) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U20.1

Both return `S(1;31)`.

Convert WARN with one option string `bold, red`.

ANSI bold is 1 and red is 31. The option order, literal and trailing reset are observable independently.

Falsifier — A missing style, reversed pair, altered payload or missing reset.

Alternative implementation — A missing style, reversed pair, altered payload or missing reset.

Distinguishing public observation — Convert WARN with one option string `bold, red`. Both return `S(1;31)`.

Independent control — U20.3 — Boot’s unstyled WARN highlight is yellow.

Independent control — U20.3

- **parent** · finite original JVM · matched. {"return": "\\u001B[1;31min\\u001B[0;39m"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)
- **fix** · finite original JVM · matched. {"return": "\\u001B[1;31min\\u001B[0;39m"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)

### Variation · U20.2

Both return `S(31;1)`.

Reverse only the option order to `red, bold`.

The converter preserves the supplied token sequence, even when the final visual effect is similar.

Falsifier — The sequence stays `1;31` or either element vanishes.

Alternative implementation — The sequence stays `1;31` or either element vanishes.

Distinguishing public observation — Reverse only the option order to `red, bold`. Both return `S(31;1)`.

Independent control — U20.3 — Boot’s unstyled WARN highlight is yellow.

Independent control — U20.3

- **parent** · finite original JVM · matched. {"return": "\\u001B[31;1min\\u001B[0;39m"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)
- **fix** · finite original JVM · matched. {"return": "\\u001B[31;1min\\u001B[0;39m"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)

### Control · U20.3

Both return `S(33)`.

Start with an empty option list and convert WARN.

Boot’s unstyled WARN highlight is yellow.

Falsifier — WARN has a fixed explicit style or no colour.

Alternative implementation — WARN has a fixed explicit style or no colour.

Distinguishing public observation — Start with an empty option list and convert WARN. Both return `S(33)`.

Independent control — Boot’s unstyled WARN highlight is yellow.

Independent control — U20.3

- **parent** · finite original JVM · matched. {"return": "\\u001B[33min\\u001B[0;39m"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)
- **fix** · finite original JVM · matched. {"return": "\\u001B[33min\\u001B[0;39m"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)

### Challenge · U20.4

Both return `[S(33), S(31), S(33)]` in order.

Start once with the unrecognized option `unknown`. Convert WARN, ERROR and WARN successively.

With no recognized style, the current event determines the highlight. A cached first colour fails on the middle event.

Falsifier — A repeated yellow result for ERROR or stale red on the final WARN.

Alternative implementation — A converter that parses its options once could also choose the colour once. The first event’s highlight would then be used for every later event, which one event, or several of one level, cannot show.

Distinguishing public observation — Record the complete converted text of each event in order, the escape character and every other control written as its code unit, and take each text before the converter is changed again.

Independent control — U20.3 — Boot’s unstyled WARN highlight is yellow.

Independent control — U20.3

- **parent** · finite original JVM · matched. {"return": "[\\u001B[33min\\u001B[0;39m, \\u001B[31min\\u001B[0;39m, \\u001B[33min\\u001B[0;39m]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\\u001B[33min\\u001B[0;39m, \\u001B[31min\\u001B[0;39m, \\u001B[33min\\u001B[0;39m]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)

### Remaining defect · U20.5

`[S(1;31), S(33)]` → `[S(1;31), S(1;31)]` predicted. The second start can retain stale styles.

After the original conversion, call `stop()`, `setOptionList(List.of())`, `start()` on the same instance and convert WARN again.

A fresh empty list gives yellow. Logback replaces the list, but merged startup assigns cached elements only for nonempty options.

Falsifier — The restarted merge matches the fresh empty control, or the parent retains the old style.

Alternative implementation — The merged start could clear what an earlier start cached before it reads the options again. The restarted converter would then match a new one, as on the parent.

Distinguishing public observation — After the original conversion, call `stop()`, `setOptionList(List.of())`, `start()` on the same instance and convert WARN again. `[S(1;31), S(33)]` → `[S(1;31), S(1;31)]` predicted. The second start can retain stale styles.

Independent control — U20.3 — Boot’s unstyled WARN highlight is yellow.

Independent control — U20.3

- **parent** · finite original JVM · matched. {"return": "[\\u001B[1;31min\\u001B[0;39m, \\u001B[33min\\u001B[0;39m]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\\u001B[1;31min\\u001B[0;39m, \\u001B[1;31min\\u001B[0;39m]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)

### Challenge · U20.6

Both give `[S(1;31), S(34)]` for `blue` and `[S(1;31), S(33)]` for `unknown`. For the null list the parent gives `[S(1;31), S(33)]` → the merge `[S(1;31), S(1;31)]`.

Repeat U20.5 on three new converters, with the second start on `blue`, on `unknown` and on a null option list.

A second start that names a style, or names none it knows, replaces what the first start cached. A list that is null or empty is the case the merged start skips, and a pattern without options gives a null list.

Falsifier — The merge keeps bold red after a restart on `blue` or `unknown`, or drops it after a restart on a null list.

Alternative implementation — The merged converter could read its options at the first start alone. A restart on another style would then keep the old one too, and the stale style of U20.5 would be one case of a wider one.

Distinguishing public observation — Repeat U20.5 on three new converters, with the second start on `blue`, on `unknown` and on a null option list. Both give `[S(1;31), S(34)]` for `blue` and `[S(1;31), S(33)]` for `unknown`. For the null list the parent gives `[S(1;31), S(33)]` → the merge `[S(1;31), S(1;31)]`.

Independent control — U20.3 — Boot’s unstyled WARN highlight is yellow.

Independent control — U20.3

- **parent** · finite original JVM · matched. {"return": "blue=[\\u001B[1;31min\\u001B[0;39m, \\u001B[34min\\u001B[0;39m] unknown=[\\u001B[1;31min\\u001B[0;39m, \\u001B[33min\\u001B[0;39m] null=[\\u001B[1;31min\\u001B[0;39m, \\u001B[33min\\u001B[0;39m]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)
- **fix** · finite original JVM · matched. {"return": "blue=[\\u001B[1;31min\\u001B[0;39m, \\u001B[34min\\u001B[0;39m] unknown=[\\u001B[1;31min\\u001B[0;39m, \\u001B[33min\\u001B[0;39m] null=[\\u001B[1;31min\\u001B[0;39m, \\u001B[1;31min\\u001B[0;39m]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)

### Variation · U20.7

Both return `[S(1;31), S(33)]`.

Lay out the same two WARN events through a Logback `PatternLayout` whose `clr` word is Boot’s converter: pattern `%clr(%msg){bold, red}`, then `stop()`, `setPattern("%clr(%msg)")` and `start()` on the same layout.

A layout compiles its pattern at every start and makes new converters for it, so no converter is started twice on this route.

Falsifier — The second text keeps bold red on the merge, or either revision loses the first style.

Alternative implementation — The stale style of U20.5 could reach an ordinary pattern reload. If a layout kept its converters across a restart, a pattern that drops its options would keep the old colours.

Distinguishing public observation — Lay out the same two WARN events through a Logback `PatternLayout` whose `clr` word is Boot’s converter: pattern `%clr(%msg){bold, red}`, then `stop()`, `setPattern("%clr(%msg)")` and `start()` on the same layout. Both return `[S(1;31), S(33)]`.

Independent control — U20.3 — Boot’s unstyled WARN highlight is yellow.

Independent control — U20.3

- **parent** · finite original JVM · matched. {"return": "[\\u001B[1;31min\\u001B[0;39m, \\u001B[33min\\u001B[0;39m]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\\u001B[1;31min\\u001B[0;39m, \\u001B[33min\\u001B[0;39m]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json)

## Preservation and coverage

Registered controls include U20.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 41.2 minutes after submission.

[`20261221-233646-boot-u16-u20-logging-u20-3473cc72` job specification](../../../../../jobs/2026/12/21/20261221-233646-boot-u16-u20-logging-u20-3473cc72.json)

[Execution record and original classpath](runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/execution.json)

The style reader of examples/638-boot-console-style-order is the Logback half of verification/merged-pr-links/t01-t10/callers/T01/PublicCaller.java (as of 5b30a9df589c): a PatternLayout whose clr word is Boot’s converter, an event with a level and the message "in", and the whole laid-out text. U20.7 follows it, and adds a second start of the layout; the other rows call the converter itself, as the brief’s scenario does (EW-3, EW-4). No observation or verdict of that example or campaign is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a33519, SHA-256 b68e670b1c15): it writes every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
