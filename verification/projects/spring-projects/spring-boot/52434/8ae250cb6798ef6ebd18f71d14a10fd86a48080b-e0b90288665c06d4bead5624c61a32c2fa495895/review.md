# Proof Workflow review

Spring Boot #52434 · Reconcile individual and listed Log4j2 root levels

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U18.1 to U18.4 are the brief’s. Rows U18.5 to U18.6 were added by this run and registered with them, before any measurement. The observations are of the Log4J2LoggingSystem the public factory returns, on the two pinned core/spring-boot archives, Log4j Core 2.25.5 and Temurin 25.0.5+8, on a class path without Logback, with Boot’s packaged log4j2.xml. A logger literally named ROOT, custom Log4j levels, composite configurations and the Actuator endpoint are outside them. Both builds resolved released Spring Framework 7.0.10 jars.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `8ae250cb6798`.** The original JVM observation was `{"return": "single=null / first=(ROOT, null, INFO)"}`.

**Landed revision `e0b90288665c`.** The original JVM observation was `{"return": "single=(ROOT, INFO, INFO) / first=(ROOT, INFO, INFO)"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/8ae250cb6798ef6ebd18f71d14a10fd86a48080b...e0b90288665c06d4bead5624c61a32c2fa495895) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52434) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U18.1

Before, the single result is null and the first listed record is `(ROOT, null, INFO)`. After, both are `(ROOT, INFO, INFO)`.

Read both views with Boot’s default INFO root.

The native root owns INFO. The first listed name must identify that same record in a direct lookup.

Falsifier — The merge resolves only one view, loses the assignment or moves the root from first place.

Alternative implementation — The merge resolves only one view, loses the assignment or moves the root from first place.

Distinguishing public observation — Read both views with Boot’s default INFO root. Before, the single result is null and the first listed record is `(ROOT, null, INFO)`. After, both are `(ROOT, INFO, INFO)`.

Independent control — U18.3 — A named logger’s explicit assignment is independent of the root alias.

Independent control — U18.3

- **parent** · finite original JVM · matched. {"return": "single=null / first=(ROOT, null, INFO)"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)
- **fix** · finite original JVM · matched. {"return": "single=(ROOT, INFO, INFO) / first=(ROOT, INFO, INFO)"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)

### Variation · U18.2

Before, null then `(ROOT, null, DEBUG)`. After, `(ROOT, DEBUG, DEBUG)` twice.

Change only the root level using `setLogLevel("ROOT", LogLevel.DEBUG)` before both reads.

A successful public write supplies an independent expectation for the next read.

Falsifier — The merge keeps INFO in either view or reports inherited DEBUG.

Alternative implementation — The merge keeps INFO in either view or reports inherited DEBUG.

Distinguishing public observation — Change only the root level using `setLogLevel("ROOT", LogLevel.DEBUG)` before both reads. Before, null then `(ROOT, null, DEBUG)`. After, `(ROOT, DEBUG, DEBUG)` twice.

Independent control — U18.3 — A named logger’s explicit assignment is independent of the root alias.

Independent control — U18.3

- **parent** · finite original JVM · matched. {"return": "single=null / first=(ROOT, null, DEBUG)"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)
- **fix** · finite original JVM · matched. {"return": "single=(ROOT, DEBUG, DEBUG) / first=(ROOT, DEBUG, DEBUG)"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)

### Control · U18.3

Both return `(brief.named, WARN, WARN)` in both views.

Assign `LogLevel.WARN` to `brief.named`. Read that name and its matching list entry.

A named logger’s explicit assignment is independent of the root alias.

Falsifier — A named assignment disappears from either result.

Alternative implementation — A named assignment disappears from either result.

Distinguishing public observation — Assign `LogLevel.WARN` to `brief.named`. Read that name and its matching list entry. Both return `(brief.named, WARN, WARN)` in both views.

Independent control — A named logger’s explicit assignment is independent of the root alias.

Independent control — U18.3

- **parent** · finite original JVM · matched. {"return": "single=(brief.named, WARN, WARN) / listed=(brief.named, WARN, WARN)"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)
- **fix** · finite original JVM · matched. {"return": "single=(brief.named, WARN, WARN) / listed=(brief.named, WARN, WARN)"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)

### Challenge · U18.4

Both give `(brief.child, null, INFO)` followed by `(brief.child, null, DEBUG)`.

With root INFO, create an otherwise unconfigured child via `LogManager.getLogger("brief.child")` and keep it live. Read it, change the root to DEBUG and read it again.

A real descendant inherits the effective setting. Only its parent owns the setting.

Falsifier — Either read invents a child assignment or the child fails to follow the root.

Alternative implementation — The merge could report the effective level as the configured one for every logger it finds. That makes the root right, and gives a child that only inherits a level of its own.

Distinguishing public observation — Record the individual record for a name and the matching record of the ordered list, each as (name, configured level, effective level) or null, and read the live Log4j logger’s own level where the history keeps one.

Independent control — U18.3 — A named logger’s explicit assignment is independent of the root alias.

Independent control — U18.3

- **parent** · finite original JVM · matched. {"return": "rootInfo=(brief.child, null, INFO) / rootDebug=(brief.child, null, DEBUG) / childLevel=DEBUG"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)
- **fix** · finite original JVM · matched. {"return": "rootInfo=(brief.child, null, INFO) / rootDebug=(brief.child, null, DEBUG) / childLevel=DEBUG"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)

### Variation · U18.5

Parent returns `(ROOT, null, INFO)` → merge returns `(ROOT, INFO, INFO)`.

Read the root by Log4j’s own name, the empty string, with Boot’s default INFO root.

The empty name reaches the root’s record on both revisions. Whether that record carries its assignment does not depend on which name asked.

Falsifier — The merge reports no configured level for the empty name, or the parent reports one.

Alternative implementation — The repair could map Boot’s name to Log4j’s and leave the record as it was. `ROOT` would then find what the empty name finds on the parent: the root, still without its assigned level.

Distinguishing public observation — Read the root by Log4j’s own name, the empty string, with Boot’s default INFO root. Parent returns `(ROOT, null, INFO)` → merge returns `(ROOT, INFO, INFO)`.

Independent control — U18.3 — A named logger’s explicit assignment is independent of the root alias.

Independent control — U18.3

- **parent** · finite original JVM · matched. {"return": "single=(ROOT, null, INFO)"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)
- **fix** · finite original JVM · matched. {"return": "single=(ROOT, INFO, INFO)"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)

### Challenge · U18.6

Parent: null and `(ROOT, null, L)` after every assignment → merge: `(ROOT, L, L)` twice, for every level L.

Assign each of the seven `LogLevel` constants to `ROOT` in their declared order, and read both views after each.

Log4j has a level of its own for each of Boot’s seven, so each assignment reads back as itself.

Falsifier — Either view misses a level on the merge, or the two views disagree.

Alternative implementation — INFO and DEBUG could be the only levels on which both views agree. A view wrong for OFF, or for FATAL, would pass U18.1 and U18.2.

Distinguishing public observation — Assign each of the seven `LogLevel` constants to `ROOT` in their declared order, and read both views after each. Parent: null and `(ROOT, null, L)` after every assignment → merge: `(ROOT, L, L)` twice, for every level L.

Independent control — U18.3 — A named logger’s explicit assignment is independent of the root alias.

Independent control — U18.3

- **parent** · finite original JVM · matched. {"return": "TRACE:null|(ROOT, null, TRACE) DEBUG:null|(ROOT, null, DEBUG) INFO:null|(ROOT, null, INFO) WARN:null|(ROOT, null, WARN) ERROR:null|(ROOT, null, ERROR) FATAL:null|(ROOT, null, FATAL) OFF:null|(ROOT, null, OFF)"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)
- **fix** · finite original JVM · matched. {"return": "TRACE:(ROOT, TRACE, TRACE)|(ROOT, TRACE, TRACE) DEBUG:(ROOT, DEBUG, DEBUG)|(ROOT, DEBUG, DEBUG) INFO:(ROOT, INFO, INFO)|(ROOT, INFO, INFO) WARN:(ROOT, WARN, WARN)|(ROOT, WARN, WARN) ERROR:(ROOT, ERROR, ERROR)|(ROOT, ERROR, ERROR) FATAL:(ROOT, FATAL, FATAL)|(ROOT, FATAL, FATAL) OFF:(ROOT, OFF, OFF)|(ROOT, OFF, OFF)"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json)

## Preservation and coverage

Registered controls include U18.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 37.3 minutes after submission.

[`20261221-233646-boot-u16-u20-logging-u18-7d98bc59` job specification](../../../../../jobs/2026/12/21/20261221-233646-boot-u16-u20-logging-u18-7d98bc59.json)

[Execution record and original classpath](runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/execution.json)

examples/624-boot-jul-paused-context/caller/PublicCaller.java (as of c679a48e3aac), the JUL fixture the brief names, cleans its logging state up after a history. That pattern is kept: the context is cleaned up and stopped and the JUL root put back (EW-1). No observation or verdict of that example is reused. JulState.java is new in this registration and byte-identical in U16, U17, U18 and U19: it reads the JUL root and the system properties before a history and puts them back after its last observation (EW-2 of the brief). Backends.java is new in this registration and byte-identical in U16 and U18: it gives one logging system on the class path of its own backend (EW-1). The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
