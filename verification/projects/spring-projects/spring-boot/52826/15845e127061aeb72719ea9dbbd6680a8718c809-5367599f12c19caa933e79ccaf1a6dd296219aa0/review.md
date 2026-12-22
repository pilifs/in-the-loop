# Proof Workflow review

Spring Boot #52826 · Read the JUL root without creating a logger

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `U17.8` · Parent returns the list both times, with `(brief.transient, null, DEBUG)` in it. Merge: the first call is predicted to throw `NullPointerException`, and the second to return a list without the name. The parent `15845e127061` returned `reclaimed=true nameListed=true / list returned (brief.transient, null, DEBUG) / again returned (brief.transient, null, DEBUG)`. The merge `5367599f12c1` returned `reclaimed=true nameListed=true / list threw java.lang.NullPointerException cause=null / again returned entries:0`. [Claim](#remaining-defect--u178) · [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json) · candidate [`RC-096bb4d998`](../../../../../review-candidates.md#rc-096bb4d998)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U17.1 to U17.4 are the brief’s. Rows U17.5 to U17.8 were added by this run and registered with them, before any measurement. The observations are of JavaLoggingSystem called directly on the two pinned core/spring-boot archives and Temurin 25.0.5+8, on a class path with no other logging backend, with Boot’s packaged JUL defaults. The Actuator endpoint, a JUL level outside the seven Boot maps, and a null level are outside them. U17.4 leaves open whether the logger the parent creates is still registered afterwards, as the brief does. U17.8 needs the JVM to reclaim an unheld logger and checks that it did. Both builds resolved 38 timestamped Spring Framework 7.0.11 snapshot modules (latest 2026-11-20), as setup recorded.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `15845e127061`.** The original JVM observation was `{"return": "literalBefore=absent / boot=(ROOT, null, DEBUG) / nativeRoot=FINE"}`.

**Landed revision `5367599f12c1`.** The original JVM observation was `{"return": "literalBefore=absent / boot=(ROOT, DEBUG, DEBUG) / nativeRoot=FINE"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/15845e127061aeb72719ea9dbbd6680a8718c809...5367599f12c19caa933e79ccaf1a6dd296219aa0) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52826) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U17.1

`(ROOT, null, DEBUG)` → `(ROOT, DEBUG, DEBUG)`. Native root is `FINE` on both.

Read `ROOT` with DEBUG assigned and no literal JUL child named `ROOT`.

An inheriting child can have the correct effective level. The actual root owns its assignment.

Falsifier — The merge still lacks a configured level or disagrees with JUL.

Alternative implementation — The merge still lacks a configured level or disagrees with JUL.

Distinguishing public observation — Read `ROOT` with DEBUG assigned and no literal JUL child named `ROOT`. `(ROOT, null, DEBUG)` → `(ROOT, DEBUG, DEBUG)`. Native root is `FINE` on both.

Independent control — U17.3 — The JDK names the root with the empty string. Boot presents it as `ROOT`.

Independent control — U17.3

- **parent** · finite original JVM · matched. {"return": "literalBefore=absent / boot=(ROOT, null, DEBUG) / nativeRoot=FINE"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)
- **fix** · finite original JVM · matched. {"return": "literalBefore=absent / boot=(ROOT, DEBUG, DEBUG) / nativeRoot=FINE"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)

### Variation · U17.2

`(ROOT, null, WARN)` → `(ROOT, WARN, WARN)`. Native root is `WARNING` on both.

Change only the assigned level to `WARN`.

The independently inspected root now owns a different level.

Falsifier — Merged lookup still reports DEBUG or an inherited WARN.

Alternative implementation — Merged lookup still reports DEBUG or an inherited WARN.

Distinguishing public observation — Change only the assigned level to `WARN`. `(ROOT, null, WARN)` → `(ROOT, WARN, WARN)`. Native root is `WARNING` on both.

Independent control — U17.3 — The JDK names the root with the empty string. Boot presents it as `ROOT`.

Independent control — U17.3

- **parent** · finite original JVM · matched. {"return": "literalBefore=absent / boot=(ROOT, null, WARN) / nativeRoot=WARNING"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)
- **fix** · finite original JVM · matched. {"return": "literalBefore=absent / boot=(ROOT, WARN, WARN) / nativeRoot=WARNING"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)

### Control · U17.3

Both return `(ROOT, DEBUG, DEBUG)`.

After assigning DEBUG, query the native empty name `""`.

The JDK names the root with the empty string. Boot presents it as `ROOT`.

Falsifier — Either revision loses the assignment or exposes an empty display name.

Alternative implementation — Either revision loses the assignment or exposes an empty display name.

Distinguishing public observation — After assigning DEBUG, query the native empty name `""`. Both return `(ROOT, DEBUG, DEBUG)`.

Independent control — The JDK names the root with the empty string. Boot presents it as `ROOT`.

Independent control — U17.3

- **parent** · finite original JVM · matched. {"return": "boot=(ROOT, DEBUG, DEBUG) / nativeRoot=FINE"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)
- **fix** · finite original JVM · matched. {"return": "boot=(ROOT, DEBUG, DEBUG) / nativeRoot=FINE"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)

### Challenge · U17.4

Parent returns `(brief.absent, null, DEBUG)` from Boot. Merge returns null and the native lookup remains null.

With root DEBUG, confirm `LogManager.getLogger("brief.absent")` on the manager instance returns null, query that name through Boot, then repeat the native lookup.

A read should preserve an absent entry. The parent invokes a creating lookup. JUL can reclaim that logger, so its later retention is not required.

Falsifier — The merged Boot result describes a logger or the native registry gains an entry.

Alternative implementation — The merge could return the right root and still create a logger for every unknown name it is asked about, as the parent does. The registry would grow with each read, and the Boot result alone would show a plausible record.

Distinguishing public observation — Record what Spring Boot’s lookup returns as (name, configured level, effective level) or null, and beside it the JDK’s own answer for the same logger: the root’s level read from LogManager, and whether the registry holds the name, read with the lookup that never creates.

Independent control — U17.3 — The JDK names the root with the empty string. Boot presents it as `ROOT`.

Independent control — U17.3

- **parent** · finite original JVM · matched. {"return": "before=absent / boot=(brief.absent, null, DEBUG) / after=present"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)
- **fix** · finite original JVM · matched. {"return": "before=absent / boot=null / after=absent"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)

### Challenge · U17.5

Parent describes the literal logger, `(ROOT, ERROR, ERROR)` → merge describes the root, `(ROOT, DEBUG, DEBUG)`. The literal logger stays SEVERE and the native root is `FINE` on both.

Create a JUL logger literally named `ROOT`, set it to SEVERE and keep it. Assign DEBUG to the root through Boot and read `ROOT`.

Boot’s root name stands for the JDK’s root, whose own name is the empty string. A logger that merely carries the same four letters has a level of its own.

Falsifier — The merge answers with the literal logger’s level, or the parent with the root’s.

Alternative implementation — The merge could keep looking up the name `ROOT` and copy the root’s level onto what it finds. Without a logger of that name the answer is the same, and with one it is not.

Distinguishing public observation — Create a JUL logger literally named `ROOT`, set it to SEVERE and keep it. Assign DEBUG to the root through Boot and read `ROOT`. Parent describes the literal logger, `(ROOT, ERROR, ERROR)` → merge describes the root, `(ROOT, DEBUG, DEBUG)`. The literal logger stays SEVERE and the native root is `FINE` on both.

Independent control — U17.3 — The JDK names the root with the empty string. Boot presents it as `ROOT`.

Independent control — U17.3

- **parent** · finite original JVM · matched. {"return": "boot=(ROOT, ERROR, ERROR) / literal=SEVERE / nativeRoot=FINE"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)
- **fix** · finite original JVM · matched. {"return": "boot=(ROOT, DEBUG, DEBUG) / literal=SEVERE / nativeRoot=FINE"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)

### Variation · U17.6

Both list `(ROOT, DEBUG, DEBUG)` first, and once.

After assigning DEBUG, read the first record of `getLoggerConfigurations()` and count the records named `ROOT`, before any lookup by name.

The list is built from the JDK’s own names, where the root is the empty string. The parent’s lookup by that name already reached the real root (U17.3).

Falsifier — Either revision lists the root without its level, twice, or not first.

Alternative implementation — The change could have reached the list as well as the lookup by name. The list is what the Actuator’s loggers endpoint returns, so a change there would reach more callers than the pull request names.

Distinguishing public observation — After assigning DEBUG, read the first record of `getLoggerConfigurations()` and count the records named `ROOT`, before any lookup by name. Both list `(ROOT, DEBUG, DEBUG)` first, and once.

Independent control — U17.3 — The JDK names the root with the empty string. Boot presents it as `ROOT`.

Independent control — U17.3

- **parent** · finite original JVM · matched. {"return": "first=(ROOT, DEBUG, DEBUG) / namedROOT=1 / nativeRoot=FINE"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)
- **fix** · finite original JVM · matched. {"return": "first=(ROOT, DEBUG, DEBUG) / namedROOT=1 / nativeRoot=FINE"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)

### Challenge · U17.7

Parent: `(ROOT, null, L)` after every assignment → merge: `(ROOT, L, L)`, where L is the level assigned, except that FATAL reads back as ERROR on both. The native root is FINEST, FINE, INFO, WARNING, SEVERE, SEVERE, OFF on both.

Assign each of the seven `LogLevel` constants to the root in their declared order, and read `ROOT` and the native root after each.

Boot maps ERROR and FATAL to the one JUL level SEVERE, which reads back as ERROR. Each other level has a JUL level of its own.

Falsifier — The merge misses the configured level for some level, or the native root differs from the list.

Alternative implementation — DEBUG and WARN could be the only levels that read back correctly. A lookup wrong for OFF, or for the two levels that share SEVERE, would pass U17.1 and U17.2.

Distinguishing public observation — Assign each of the seven `LogLevel` constants to the root in their declared order, and read `ROOT` and the native root after each. Parent: `(ROOT, null, L)` after every assignment → merge: `(ROOT, L, L)`, where L is the level assigned, except that FATAL reads back as ERROR on both. The native root is FINEST, FINE, INFO, WARNING, SEVERE, SEVERE, OFF on both.

Independent control — U17.3 — The JDK names the root with the empty string. Boot presents it as `ROOT`.

Independent control — U17.3

- **parent** · finite original JVM · matched. {"return": "TRACE:(ROOT, null, TRACE)|FINEST DEBUG:(ROOT, null, DEBUG)|FINE INFO:(ROOT, null, INFO)|INFO WARN:(ROOT, null, WARN)|WARNING ERROR:(ROOT, null, ERROR)|SEVERE FATAL:(ROOT, null, ERROR)|SEVERE OFF:(ROOT, null, OFF)|OFF"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)
- **fix** · finite original JVM · matched. {"return": "TRACE:(ROOT, TRACE, TRACE)|FINEST DEBUG:(ROOT, DEBUG, DEBUG)|FINE INFO:(ROOT, INFO, INFO)|INFO WARN:(ROOT, WARN, WARN)|WARNING ERROR:(ROOT, ERROR, ERROR)|SEVERE FATAL:(ROOT, ERROR, ERROR)|SEVERE OFF:(ROOT, OFF, OFF)|OFF"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)

### Remaining defect · U17.8

Parent returns the list both times, with `(brief.transient, null, DEBUG)` in it. Merge: the first call is predicted to throw `NullPointerException`, and the second to return a list without the name.

Assign DEBUG to the root. Create a logger named `brief.transient`, keep no reference to it, and collect garbage until a weak reference of the caller’s own shows it reclaimed. Confirm the JDK still lists the name, then call `getLoggerConfigurations()` twice.

The JDK lists a reclaimed logger’s name until something looks it up, and its documentation tells callers to check that lookup for null. The merged lookup no longer creates a logger, so the list receives a null entry, and its comparator reads every entry’s name. The parent’s creating lookup never returned null.

Falsifier — The merge returns a list on the first call, or the parent fails.

Alternative implementation — The merged list could skip a name whose logger is gone. Only a logger that was listed and then reclaimed tells the two apart: no row with live loggers can.

Distinguishing public observation — Assign DEBUG to the root. Create a logger named `brief.transient`, keep no reference to it, and collect garbage until a weak reference of the caller’s own shows it reclaimed. Confirm the JDK still lists the name, then call `getLoggerConfigurations()` twice. Parent returns the list both times, with `(brief.transient, null, DEBUG)` in it. Merge: the first call is predicted to throw `NullPointerException`, and the second to return a list without the name.

Independent control — U17.3 — The JDK names the root with the empty string. Boot presents it as `ROOT`.

Independent control — U17.3

- **parent** · finite original JVM · matched. {"return": "reclaimed=true nameListed=true / list returned (brief.transient, null, DEBUG) / again returned (brief.transient, null, DEBUG)"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)
- **fix** · finite original JVM · matched. {"return": "reclaimed=true nameListed=true / list threw java.lang.NullPointerException cause=null / again returned entries:0"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json)

## Preservation and coverage

Registered controls include U17.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 37.3 minutes after submission.

[`20261221-233646-boot-u16-u20-logging-u17-7c1b4447` job specification](../../../../../jobs/2026/12/21/20261221-233646-boot-u16-u20-logging-u17-7c1b4447.json)

[Execution record and original classpath](runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/execution.json)

examples/624-boot-jul-paused-context/caller/PublicCaller.java (as of c679a48e3aac), the JUL fixture the brief names, isolates JUL state for one history. That is kept as a snapshot and a reset in one JVM for each history (EW-2); its Logback appender and child JVM are not. No observation or verdict of that example is reused. JulState.java is new in this registration and byte-identical in U16, U17, U18 and U19: it reads the JUL root and the system properties before a history and puts them back after its last observation (EW-2 of the brief). The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
