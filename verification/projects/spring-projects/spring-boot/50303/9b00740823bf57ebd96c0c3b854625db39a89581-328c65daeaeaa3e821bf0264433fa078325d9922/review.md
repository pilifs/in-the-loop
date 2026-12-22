# Proof Workflow review

Spring Boot #50303 · Read application settings inside a structured log printer

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U22.1 to U22.4 are the brief’s. Rows U22.5 to U22.6 were added by this run and registered with them, before any measurement. The observations are of StructuredLogFormatterFactory called directly on the two pinned spring-boot-project/spring-boot archives (3.5.15-SNAPSHOT) and Temurin 17.0.21+9, with a MockEnvironment of two properties. A logging system, an application context, the common formats and a printer loaded by another class loader are outside them. The messages of the parent’s failure are Boot’s own and are compared as whole strings. Both builds resolved released Spring Framework 6.2.18 jars.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `9b00740823bf`.** The original JVM observation was `{"return": "get threw java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$PrinterFormatter [java.lang.Object] <- java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$EnvPrinter [org.springframework.boot.logging.StackTracePrinter] <- java.lang.IllegalAccessException: Class [PublicCaller$EnvPrinter] has no suitable constructor / then the same factory formats bare/hold"}`.

**Landed revision `328c65daeaea`.** The original JVM observation was `{"return": "get returned / format=east/hold"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/9b00740823bf57ebd96c0c3b854625db39a89581...328c65daeaeaa3e821bf0264433fa078325d9922) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/50303) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U22.1

`get` fails with `IllegalArgumentException` for an unsatisfied constructor → the returned formatter emits `east/hold`.

Set `demo.tag=east`, obtain the formatter and format `hold`.

Only the factory’s environment contains `east`. The printer defines the exact string for that event.

Falsifier — The merge cannot construct the formatter, passes null or prints another tag.

Alternative implementation — The merge cannot construct the formatter, passes null or prints another tag.

Distinguishing public observation — Set `demo.tag=east`, obtain the formatter and format `hold`. `get` fails with `IllegalArgumentException` for an unsatisfied constructor → the returned formatter emits `east/hold`.

Independent control — U22.3 — This constructor needs the already supported standard delegate alone.

Independent control — U22.3

- **parent** · finite original JVM · matched. {"return": "get threw java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$PrinterFormatter [java.lang.Object] <- java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$EnvPrinter [org.springframework.boot.logging.StackTracePrinter] <- java.lang.IllegalAccessException: Class [PublicCaller$EnvPrinter] has no suitable constructor / then the same factory formats bare/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)
- **fix** · finite original JVM · matched. {"return": "get returned / format=east/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)

### Variation · U22.2

The same construction failure → `west/hold`.

Change only `demo.tag` to `west` in a fresh fixture.

The event is identical. The environment supplies the only changing part.

Falsifier — The first tag survives or the message changes on the merge.

Alternative implementation — The first tag survives or the message changes on the merge.

Distinguishing public observation — Change only `demo.tag` to `west` in a fresh fixture. The same construction failure → `west/hold`.

Independent control — U22.3 — This constructor needs the already supported standard delegate alone.

Independent control — U22.3

- **parent** · finite original JVM · matched. {"return": "get threw java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$PrinterFormatter [java.lang.Object] <- java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$EnvPrinter [org.springframework.boot.logging.StackTracePrinter] <- java.lang.IllegalAccessException: Class [PublicCaller$EnvPrinter] has no suitable constructor / then the same factory formats bare/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)
- **fix** · finite original JVM · matched. {"return": "get returned / format=west/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)

### Control · U22.3

Both emit `plain/hold`.

Select a printer requiring only `StandardStackTracePrinter`, checking it is non-null and printing `plain/` plus the message.

This constructor needs the already supported standard delegate alone.

Falsifier — The old extension point stops resolving or a default stack trace replaces the chosen output.

Alternative implementation — The old extension point stops resolving or a default stack trace replaces the chosen output.

Distinguishing public observation — Select a printer requiring only `StandardStackTracePrinter`, checking it is non-null and printing `plain/` plus the message. Both emit `plain/hold`.

Independent control — This constructor needs the already supported standard delegate alone.

Independent control — U22.3

- **parent** · finite original JVM · matched. {"return": "get returned / format=plain/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)
- **fix** · finite original JVM · matched. {"return": "get returned / format=plain/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)

### Challenge · U22.4

Neither factory can supply that formatter before. On the merge read `east/hold`, `west/hold`, `east/hold` in order.

Keep the `east` formatter while creating a `west` formatter. Format `hold` through the first, second and first again.

The two printer instances read separate environments and retain their own caller’s scope.

Falsifier — Creating the second formatter changes the first one’s output or both print the same tag.

Alternative implementation — The environment could be kept in one place for every factory, or read once when the first printer is made. Both formatters would then print one tag, and a single factory would never show it.

Distinguishing public observation — Record what `get` returned or threw. For a returned formatter record the complete text it formats for `hold`. For a failure record the class and message of the exception and of each cause, and then what the same factory formats through a formatter that needs no printer.

Independent control — U22.3 — This constructor needs the already supported standard delegate alone.

Independent control — U22.3

- **parent** · finite original JVM · matched. {"return": "east: get threw java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$PrinterFormatter [java.lang.Object] <- java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$EnvPrinter [org.springframework.boot.logging.StackTracePrinter] <- java.lang.IllegalAccessException: Class [PublicCaller$EnvPrinter] has no suitable constructor / then the same factory formats bare/hold / west: get threw java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$PrinterFormatter [java.lang.Object] <- java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$EnvPrinter [org.springframework.boot.logging.StackTracePrinter] <- java.lang.IllegalAccessException: Class [PublicCaller$EnvPrinter] has no suitable constructor / then the same factory formats bare/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=east/hold / second=west/hold / first again=east/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)

### Variation · U22.5

The same construction failure, naming this printer → the formatter emits `env-only same environment east/hold`: the printer received the very environment the factory was given.

Select a printer whose only constructor takes the `Environment` and nothing else, with `demo.tag=east`.

The merged printer factory offers the environment as a constructor argument in its own right, so a constructor that asks for it alone can be satisfied. The parent offers the standard printer only.

Falsifier — The merge fails for a constructor without the standard printer, or passes an environment that is not the factory’s.

Alternative implementation — The environment could be passed only as a second argument beside the standard printer, or as a copy. A printer that needs settings and no delegate would then still fail, or would read another object.

Distinguishing public observation — Select a printer whose only constructor takes the `Environment` and nothing else, with `demo.tag=east`. The same construction failure, naming this printer → the formatter emits `env-only same environment east/hold`: the printer received the very environment the factory was given.

Independent control — U22.3 — This constructor needs the already supported standard delegate alone.

Independent control — U22.3

- **parent** · finite original JVM · matched. {"return": "get threw java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$PrinterFormatter [java.lang.Object] <- java.lang.IllegalArgumentException: Unable to instantiate PublicCaller$EnvOnlyPrinter [org.springframework.boot.logging.StackTracePrinter] <- java.lang.IllegalAccessException: Class [PublicCaller$EnvOnlyPrinter] has no suitable constructor / then the same factory formats bare/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)
- **fix** · finite original JVM · matched. {"return": "get returned / format=env-only same environment east/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)

### Challenge · U22.6

Parent uses the one-argument constructor and emits `one-argument/hold` → merge uses the two-argument one and emits `two-argument east/hold`.

Select a printer with two public constructors, one taking `StandardStackTracePrinter` and one taking `StandardStackTracePrinter` and `Environment`, with `demo.tag=east`.

Boot tries the constructor with the most parameters first and takes the first it can satisfy. The parent cannot supply an environment, so it falls back to the shorter one.

Falsifier — The merge still calls the one-argument constructor, or the parent fails.

Alternative implementation — The merge could keep the constructor the parent chose. A printer written to work before and after the change would then never see the environment, and the two revisions would print alike.

Distinguishing public observation — Select a printer with two public constructors, one taking `StandardStackTracePrinter` and one taking `StandardStackTracePrinter` and `Environment`, with `demo.tag=east`. Parent uses the one-argument constructor and emits `one-argument/hold` → merge uses the two-argument one and emits `two-argument east/hold`.

Independent control — U22.3 — This constructor needs the already supported standard delegate alone.

Independent control — U22.3

- **parent** · finite original JVM · matched. {"return": "get returned / format=one-argument/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)
- **fix** · finite original JVM · matched. {"return": "get returned / format=two-argument east/hold"} [Evidence](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json)

## Preservation and coverage

Registered controls include U22.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 30.0 minutes after submission.

[`20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5` job specification](../../../../../jobs/2026/12/22/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/fresh-builds.json)

- fix spring-boot-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/execution.json)

examples/626-boot-ecs-nonfinite-values/caller/PublicCaller.java (as of 6b3d80f838e6), the fixture the brief names, reads what a structured formatter wrote for one event. That boundary is kept: each row reads the string the formatter returns for one event. Its Spring application, console capture and Jackson reader are not used, because this formatter hands its text to the caller. No observation or verdict of that example is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup. For this 3.5.x pair setup used JDK 17, and the caller is compiled and run on the same JDK.

[Job states, qualified conclusions and reproduction details](review.json)
