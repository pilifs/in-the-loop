# Proof Workflow review

Spring Boot #50779 · Preserving an application’s JUL bridge during logging cleanup

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `U16.5` · Both revisions are predicted to remove the replacement, losing the application’s sole bridge. Both revisions returned `empty=0[] / beforeInitialize=1[boot:SLF4JBridgeHandler] / replace=1[replacement:SLF4JBridgeHandler] / cleanUp=0[]`. [Claim](#remaining-defect--u165) · [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json) · candidate [`RC-6c3b5df6bd`](../../../../../review-candidates.md#rc-6c3b5df6bd)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U16.1 to U16.5 are the brief’s. Rows U16.6 to U16.9 were added by this run and registered with them, before any measurement. The observations are of LogbackLoggingSystem and Log4J2LoggingSystem called directly, on the two pinned core/spring-boot archives and Temurin 25.0.5+8, with the JDK’s standard log manager and a root emptied first. Each backend has a class path of its own: Logback 1.5.34 with jul-to-slf4j 2.0.18, and Log4j Core 2.25.4 with log4j-jul 2.25.4. Shutdown timing (issue #33697), an application context, the Log4j log manager and a root that still holds the JDK’s console handler are outside them. Both builds resolved released Spring Framework 7.0.8 jars.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `2eedeabe9ac1`.** The original JVM observation was `{"return": "empty=0[] / install=1[app:SLF4JBridgeHandler] / beforeInitialize=1[app:SLF4JBridgeHandler] / cleanUp=0[]"}`.

**Landed revision `b75932f259cc`.** The original JVM observation was `{"return": "empty=0[] / install=1[app:SLF4JBridgeHandler] / beforeInitialize=1[app:SLF4JBridgeHandler] / cleanUp=1[app:SLF4JBridgeHandler]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d...b75932f259ccabfa8d2c628e82c8f0ce854fb225) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/50779) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U16.1

One unchanged application handler before cleanup on both. Cleanup leaves no bridge → the original handler remains alone.

Install the application bridge before Boot initializes.

Boot had no reason to install a bridge on a root already managed by the application. The saved object identifies the owner.

Falsifier — The merge removes or replaces the existing handler, or duplicates it.

Alternative implementation — The merge removes or replaces the existing handler, or duplicates it.

Distinguishing public observation — Install the application bridge before Boot initializes. One unchanged application handler before cleanup on both. Cleanup leaves no bridge → the original handler remains alone.

Independent control — U16.3 — The logging system owns the bridge created during this lifecycle.

Independent control — U16.3

- **parent** · finite original JVM · matched. {"return": "empty=0[] / install=1[app:SLF4JBridgeHandler] / beforeInitialize=1[app:SLF4JBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=0[] / install=1[app:SLF4JBridgeHandler] / beforeInitialize=1[app:SLF4JBridgeHandler] / cleanUp=1[app:SLF4JBridgeHandler]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)

### Variation · U16.2

Both produce one Boot handler then two distinct handlers, followed by no bridge after cleanup.

Reverse only installation order. Call `beforeInitialize()` first, then `SLF4JBridgeHandler.install()`, then clean up.

The second installation adds another instance. Both revisions use the class-wide uninstall operation after a Boot installation.

Falsifier — The second install is ignored or cleanup preserves either handler.

Alternative implementation — The second install is ignored or cleanup preserves either handler.

Distinguishing public observation — Reverse only installation order. Call `beforeInitialize()` first, then `SLF4JBridgeHandler.install()`, then clean up. Both produce one Boot handler then two distinct handlers, followed by no bridge after cleanup.

Independent control — U16.3 — The logging system owns the bridge created during this lifecycle.

Independent control — U16.3

- **parent** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:SLF4JBridgeHandler] / install=2[boot:SLF4JBridgeHandler,app:SLF4JBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:SLF4JBridgeHandler] / install=2[boot:SLF4JBridgeHandler,app:SLF4JBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)

### Control · U16.3

Both go from zero to one bridge after `beforeInitialize()` and back to zero after `cleanUp()`.

Omit the application install.

The logging system owns the bridge created during this lifecycle.

Falsifier — Suppressing cleanup unconditionally leaves the Boot bridge behind.

Alternative implementation — Suppressing cleanup unconditionally leaves the Boot bridge behind.

Distinguishing public observation — Omit the application install. Both go from zero to one bridge after `beforeInitialize()` and back to zero after `cleanUp()`.

Independent control — The logging system owns the bridge created during this lifecycle.

Independent control — U16.3

- **parent** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:SLF4JBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:SLF4JBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)

### Challenge · U16.4

Both start cleanup with the sole application bridge. None remains → that exact handler remains.

Use `Log4J2LoggingSystem` with `Log4jBridgeHandler.install(false, null, true)` before `beforeInitialize()`. Keep the standard JUL log manager.

The alternate logging backend has an independent cleanup path with the same ownership distinction.

Falsifier — Only the Logback path preserves the original object.

Alternative implementation — The repair could be made in the Logback system alone. The Log4j2 system has a cleanup of its own, which would then still remove a bridge the application installed, and a check on the Logback path, or a count of bridges of either class, would not show it.

Distinguishing public observation — After each step read the JUL root’s handlers in order: how many there are, the class of each, and whether each is the very object an earlier step left. The application’s handler and Spring Boot’s are told apart by identity, never by class.

Independent control — U16.6 — The Log4j2 system owns the bridge it installs in this lifecycle, as the Logback system does in U16.3. This is the unchanged behaviour on the path U16.4 and U16.8 take.

Independent control — U16.6

- **parent** · finite original JVM · matched. {"return": "empty=0[] / install=1[app:Log4jBridgeHandler] / beforeInitialize=1[app:Log4jBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=0[] / install=1[app:Log4jBridgeHandler] / beforeInitialize=1[app:Log4jBridgeHandler] / cleanUp=1[app:Log4jBridgeHandler]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)

### Remaining defect · U16.5

Both revisions are predicted to remove the replacement, losing the application’s sole bridge.

After Boot installs its sole SLF4J bridge, remove that object from the root and install a fresh application bridge before cleanup. Verify there is only the replacement.

A record that Boot installed something earlier cannot identify the current handler. Class-wide removal still reaches a replacement Boot never installed.

Falsifier — Either revision retains the replacement by identity after cleanup.

Alternative implementation — A cleanup that asks whether this system installed a bridge could also ask which one. It would then remove the handler it installed and no other, and the replacement would survive.

Distinguishing public observation — After Boot installs its sole SLF4J bridge, remove that object from the root and install a fresh application bridge before cleanup. Verify there is only the replacement. Both revisions are predicted to remove the replacement, losing the application’s sole bridge.

Independent control — U16.3 — The logging system owns the bridge created during this lifecycle.

Independent control — U16.3

- **parent** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:SLF4JBridgeHandler] / replace=1[replacement:SLF4JBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:SLF4JBridgeHandler] / replace=1[replacement:SLF4JBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)

### Control · U16.6

Both go from zero to one `Log4jBridgeHandler` after `beforeInitialize()` and back to zero after `cleanUp()`.

Use `Log4J2LoggingSystem` with no application install: `beforeInitialize()`, then `cleanUp()`, on the standard JUL log manager.

The Log4j2 system owns the bridge it installs in this lifecycle, as the Logback system does in U16.3. This is the unchanged behaviour on the path U16.4 and U16.8 take.

Falsifier — Either revision installs no bridge on an empty root, or leaves its own behind: U16.4 would then say nothing about ownership on this backend.

Alternative implementation — Either revision installs no bridge on an empty root, or leaves its own behind: U16.4 would then say nothing about ownership on this backend.

Distinguishing public observation — Use `Log4J2LoggingSystem` with no application install: `beforeInitialize()`, then `cleanUp()`, on the standard JUL log manager. Both go from zero to one `Log4jBridgeHandler` after `beforeInitialize()` and back to zero after `cleanUp()`.

Independent control — The Log4j2 system owns the bridge it installs in this lifecycle, as the Logback system does in U16.3. This is the unchanged behaviour on the path U16.4 and U16.8 take.

Independent control — U16.6

- **parent** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:Log4jBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:Log4jBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)

### Challenge · U16.7

Both end the first lifecycle with no bridge and enter the second cleanup with the application’s handler alone. None remains → that exact handler remains.

On one `LogbackLoggingSystem`, run a first lifecycle with no application bridge (`beforeInitialize()`, `cleanUp()`), then call `SLF4JBridgeHandler.install()` and run `beforeInitialize()` and `cleanUp()` again.

After its first cleanup the system owns no bridge. A bridge installed afterwards is the application’s, whatever the system installed before.

Falsifier — The landing removes the application’s handler in the second cleanup, or the parent keeps it.

Alternative implementation — The record that Boot installed a bridge could outlive the cleanup that removed it. A later cleanup of the same system would then take a bridge the application installed in between, and a single lifecycle would never show it.

Distinguishing public observation — On one `LogbackLoggingSystem`, run a first lifecycle with no application bridge (`beforeInitialize()`, `cleanUp()`), then call `SLF4JBridgeHandler.install()` and run `beforeInitialize()` and `cleanUp()` again. Both end the first lifecycle with no bridge and enter the second cleanup with the application’s handler alone. None remains → that exact handler remains.

Independent control — U16.3 — The logging system owns the bridge created during this lifecycle.

Independent control — U16.3

- **parent** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:SLF4JBridgeHandler] / cleanUp=0[] / install=1[app:SLF4JBridgeHandler] / beforeInitialize2=1[app:SLF4JBridgeHandler] / cleanUp2=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:SLF4JBridgeHandler] / cleanUp=0[] / install=1[app:SLF4JBridgeHandler] / beforeInitialize2=1[app:SLF4JBridgeHandler] / cleanUp2=1[app:SLF4JBridgeHandler]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)

### Variation · U16.8

Both revisions are predicted to remove the replacement.

Repeat U16.5 on `Log4J2LoggingSystem`: after Boot installs its sole `Log4jBridgeHandler`, remove that object from the root and call `Log4jBridgeHandler.install(false, null, true)` before `cleanUp()`.

Once the system has installed a bridge, the Log4j2 cleanup removes every `Log4jBridgeHandler` on the root, as the Logback cleanup uninstalls class-wide.

Falsifier — Either revision retains the replacement by identity after cleanup.

Alternative implementation — The loss of a replaced bridge in U16.5 could belong to SLF4J’s class-wide uninstall alone. The Log4j2 system removes handlers one by one, and could have kept one it did not install.

Distinguishing public observation — Repeat U16.5 on `Log4J2LoggingSystem`: after Boot installs its sole `Log4jBridgeHandler`, remove that object from the root and call `Log4jBridgeHandler.install(false, null, true)` before `cleanUp()`. Both revisions are predicted to remove the replacement.

Independent control — U16.6 — The Log4j2 system owns the bridge it installs in this lifecycle, as the Logback system does in U16.3. This is the unchanged behaviour on the path U16.4 and U16.8 take.

Independent control — U16.6

- **parent** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:Log4jBridgeHandler] / replace=1[replacement:Log4jBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:Log4jBridgeHandler] / replace=1[replacement:Log4jBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)

### Challenge · U16.9

The second system’s cleanup removes Boot’s bridge → leaves it. After the first system’s own cleanup no bridge remains on either.

Let one `LogbackLoggingSystem` install Boot’s bridge with `beforeInitialize()`. Call `cleanUp()` on a second, new `LogbackLoggingSystem` of the same class loader, read the root, then call `cleanUp()` on the first.

The landing records the installation in the system that made it. Another system has no such record, and the parent removed bridges class-wide whoever asked.

Falsifier — The landing’s second system removes the bridge, or the first system’s own cleanup leaves it.

Alternative implementation — Ownership could be recorded once for the JVM and not in each system. Any system’s cleanup would then remove Boot’s bridge, as on the parent.

Distinguishing public observation — Let one `LogbackLoggingSystem` install Boot’s bridge with `beforeInitialize()`. Call `cleanUp()` on a second, new `LogbackLoggingSystem` of the same class loader, read the root, then call `cleanUp()` on the first. The second system’s cleanup removes Boot’s bridge → leaves it. After the first system’s own cleanup no bridge remains on either.

Independent control — U16.3 — The logging system owns the bridge created during this lifecycle.

Independent control — U16.3

- **parent** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:SLF4JBridgeHandler] / cleanUpByOther=0[] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)
- **fix** · finite original JVM · matched. {"return": "empty=0[] / beforeInitialize=1[boot:SLF4JBridgeHandler] / cleanUpByOther=1[boot:SLF4JBridgeHandler] / cleanUp=0[]"} [Evidence](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json)

## Preservation and coverage

Registered controls include U16.3, U16.6.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 37.3 minutes after submission.

[`20261221-233646-boot-u16-u20-logging-u16-525504a6` job specification](../../../../../jobs/2026/12/21/20261221-233646-boot-u16-u20-logging-u16-525504a6.json)

[Execution record and original classpath](runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/execution.json)

examples/624-boot-jul-paused-context/caller/PublicCaller.java (as of c679a48e3aac), the JUL fixture the brief names, asks which handler a java.util.logging event reaches after a lifecycle step. That question is kept and asked of the root’s handler list, by identity (EW-1, EW-3). Its Logback list appender, its application contexts and its child JVM are not kept: these histories call the logging system directly. No observation or verdict of that example is reused. JulState.java is new in this registration and byte-identical in U16, U17, U18 and U19: it reads the JUL root and the system properties before a history and puts them back after its last observation (EW-2 of the brief). Backends.java is new in this registration and byte-identical in U16 and U18: it gives one logging system on the class path of its own backend (EW-1). The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the build JDK and the conditional buildSrc rule at setup.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
