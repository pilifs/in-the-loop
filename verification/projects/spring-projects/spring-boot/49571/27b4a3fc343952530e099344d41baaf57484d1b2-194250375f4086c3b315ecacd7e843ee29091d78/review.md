# Proof Workflow review

Spring Boot #49571 · Detect ANSI color on the two newly recognized Windows names

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U21.1 to U21.4 are the brief’s. Rows U21.5 to U21.6 were added by this run and registered with them, before any measurement. The observations are of AnsiOutput on the two pinned core/spring-boot archives (4.1.0-SNAPSHOT) and Temurin 25.0.5+8 on Linux, with `os.name` set by the caller and the console declared through `setConsoleAvailable`. No Windows machine, terminal or `System.console()` takes part, so whether a terminal there shows color is outside them. A new JVM for each row and side stands in for the isolated class loader of the brief’s note: AnsiOutput reads `os.name` once, when the JVM initializes the class, and the caller sets the name before its first use. Names other than the five tried are outside the rows. Both builds resolved released Spring Framework 7.0.6 jars.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `27b4a3fc3439`.** The original JVM observation was `{"return": "os.name=Windows 11 / detect=ok"}`.

**Landed revision `194250375f40`.** The original JVM observation was `{"return": "os.name=Windows 11 / detect=\\u001B[31mok\\u001B[0;39m"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/27b4a3fc343952530e099344d41baaf57484d1b2...194250375f4086c3b315ecacd7e843ee29091d78) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/49571) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U21.1

Plain `ok` → the exact colored result.

Use `os.name=Windows 11`.

The PR identifies the new client OS. Red is code `31` and the existing encoding example ends with reset `0;39`.

Falsifier — The merge still emits plain text, chooses a different color or omits the trailing reset.

Alternative implementation — The merge still emits plain text, chooses a different color or omits the trailing reset.

Distinguishing public observation — Use `os.name=Windows 11`. Plain `ok` → the exact colored result.

Independent control — U21.3 — This name lies outside the two cases selected by the landed change.

Independent control — U21.3

- **parent** · finite original JVM · matched. {"return": "os.name=Windows 11 / detect=ok"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)
- **fix** · finite original JVM · matched. {"return": "os.name=Windows 11 / detect=\\u001B[31mok\\u001B[0;39m"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)

### Variation · U21.2

Plain `ok` → the same colored result.

Change only `os.name` to `Windows Server 2025`.

The second explicitly recognized name must yield the same rendering for the same console input.

Falsifier — Only the desktop name produces color on the merge.

Alternative implementation — Only the desktop name produces color on the merge.

Distinguishing public observation — Change only `os.name` to `Windows Server 2025`. Plain `ok` → the same colored result.

Independent control — U21.3 — This name lies outside the two cases selected by the landed change.

Independent control — U21.3

- **parent** · finite original JVM · matched. {"return": "os.name=Windows Server 2025 / detect=ok"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)
- **fix** · finite original JVM · matched. {"return": "os.name=Windows Server 2025 / detect=\\u001B[31mok\\u001B[0;39m"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)

### Control · U21.3

Both return exactly `ok`.

Use `os.name=Windows 10`.

This name lies outside the two cases selected by the landed change.

Falsifier — Either revision adds an escape sequence or loses the payload.

Alternative implementation — Either revision adds an escape sequence or loses the payload.

Distinguishing public observation — Use `os.name=Windows 10`. Both return exactly `ok`.

Independent control — This name lies outside the two cases selected by the landed change.

Independent control — U21.3

- **parent** · finite original JVM · matched. {"return": "os.name=Windows 10 / detect=ok"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)
- **fix** · finite original JVM · matched. {"return": "os.name=Windows 10 / detect=ok"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)

### Challenge · U21.4

Both produce plain, colored, plain in that order.

Keep `Windows 11` but mark the console unavailable before first detection. Render in `DETECT`, then `ALWAYS`, then `NEVER`.

Console absence suppresses automatic styling. Explicit modes independently supply reference strings for enabled and disabled output.

Falsifier — An OS match overrides the unavailable console, or a cached decision overrides a later explicit mode.

Alternative implementation — A recognized Windows name could switch color on whether or not a console is there, or the first detection could be kept and outlive a later explicit mode. One rendering in one mode shows neither.

Distinguishing public observation — Set `os.name`, then use Boot’s `AnsiOutput` for the first time in that JVM and record the complete text of one red `ok`, the escape character written as its code unit. In U21.4 each mode is read before the next is set.

Independent control — U21.3 — This name lies outside the two cases selected by the landed change.

Independent control — U21.3

- **parent** · finite original JVM · matched. {"return": "os.name=Windows 11 / detect=ok / always=\\u001B[31mok\\u001B[0;39m / never=ok"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)
- **fix** · finite original JVM · matched. {"return": "os.name=Windows 11 / detect=ok / always=\\u001B[31mok\\u001B[0;39m / never=ok"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)

### Control · U21.5

Both return the exact colored result.

Use `os.name=Linux`, with the console declared available.

A name without `win` in it takes the branch the change left as it was. It gives the reference string for a detected console on both revisions.

Falsifier — Either revision returns plain text. The plain results of U21.1 and U21.2 on the parent would then say nothing about Windows.

Alternative implementation — Either revision returns plain text. The plain results of U21.1 and U21.2 on the parent would then say nothing about Windows.

Distinguishing public observation — Use `os.name=Linux`, with the console declared available. Both return the exact colored result.

Independent control — A name without `win` in it takes the branch the change left as it was. It gives the reference string for a detected console on both revisions.

Independent control — U21.5

- **parent** · finite original JVM · matched. {"return": "os.name=Linux / detect=\\u001B[31mok\\u001B[0;39m"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)
- **fix** · finite original JVM · matched. {"return": "os.name=Linux / detect=\\u001B[31mok\\u001B[0;39m"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)

### Challenge · U21.6

Both return exactly `ok`.

Use `os.name=Windows Server 2022`.

The landed list holds two whole names. A server name that differs from one of them in its last digit is not in the list.

Falsifier — The merge colors a name that it does not list.

Alternative implementation — The merge could match by prefix, so that every `Windows Server 20…` name gets color. `Windows 10` shares only `Windows 1` with a listed name and would not show that.

Distinguishing public observation — Use `os.name=Windows Server 2022`. Both return exactly `ok`.

Independent control — U21.3 — This name lies outside the two cases selected by the landed change.

Independent control — U21.3

- **parent** · finite original JVM · matched. {"return": "os.name=Windows Server 2022 / detect=ok"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)
- **fix** · finite original JVM · matched. {"return": "os.name=Windows Server 2022 / detect=ok"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json)

## Preservation and coverage

Registered controls include U21.3, U21.5.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 29.8 minutes after submission.

[`20261222-020556-boot-u21-u25-diagnos-u21-680911f3` job specification](../../../../../jobs/2026/12/22/20261222-020556-boot-u21-u25-diagnos-u21-680911f3.json)

[Execution record and original classpath](runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/execution.json)

The exact color string check of examples/638-boot-console-style-order is the one of verification/merged-pr-links/t01-t10/callers/T01/PublicCaller.java (as of 5b30a9df589c): the whole rendered text, escape character included, compared as one string. That check is kept. Its forced `ALWAYS` mode is replaced by detection under a name the caller sets, and its Logback layout is not used. No observation or verdict of that example or campaign is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
