# Spring Boot U16–U20 · Logger ownership, levels and colour

**All five merges did what the brief predicted, on every row. A row this run added shows that one of them, #52826, also introduced a failure, and three release tags carry that code.** The callers ran 36 histories on both original revisions: the brief's 22 rows and 14 that this run added and registered with them, before any measurement. All 72 observations matched the registered predictions, the predicted failures included. Twenty-one histories changed and 15 stayed the same, six of them independent controls. Of the brief's 22 rows, eleven changed and eleven stayed the same. Nothing differed unexpectedly.

| Finding | Parent | Landing | What it means |
|---|---|---|---|
| [U17.8 · A listed name whose logger is gone](#u17--the-root-and-a-name-nobody-registered) · `RC-096bb4d998` | The list of loggers, twice | `NullPointerException`, then the list | Introduced by #52826. By source reading the 4.0.11, 4.1.4 and 4.2.1 tags carry it, and no upstream report was found. [Entry 38 of VF-065](../../verification/findings.md#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report), for the user to report or dismiss. |
| [U16.5 · A bridge installed in place of Boot's](#u16--whose-bridge-it-is) · `RC-6c3b5df6bd` | Removed at cleanup | Removed at cleanup | Older than #50779 and outside what it set out to repair. Held: no supported caller was found. |
| [U20.5 · A converter started twice](#u20--colours-across-events-and-restarts) · `RC-f5d62f2bdb` | Yellow after the second start | Bold red after the second start | Introduced by #52228 on a history that a pattern layout does not produce (U20.7). Held. |

Each of the three was investigated once on the recorded evidence. No question for the maintainers was drafted.

The brief asks which behaviour changed as intended, which stayed fixed and which differed unexpectedly.

- **Changed as intended:** 18 rows. The brief's U16.1, U16.4, U17.1, U17.2, U17.4, U18.1, U18.2, U19.1, U19.2 and U19.4, and the added U16.7, U16.9, U17.5, U17.7, U18.5, U18.6, U19.5 and U19.6.
- **Changed as predicted, and not what the change was for:** three rows. The brief's U20.5 with the added U20.6, and the added U17.8.
- **Stayed fixed:** 15 rows. The six controls, and U16.2, U16.5, U16.8, U17.6, U18.4, U20.1, U20.2, U20.4 and U20.7. In U16.5 and U16.8 what stayed is the removal the brief registered as a remaining defect.
- **Differed unexpectedly:** none.

Each kind of result is reported on its own:

- **Bounded proof:** none. No symbolic attempt was made, by judgment and not because a checker stopped ([why](#no-symbolic-attempt)).
- **Counterexample from a checker:** none.
- **Finite JVM observation:** all 36 rows on both sides. One added row covers a whole finite domain in one process a side: U19.5, every Unicode scalar value from U+0080 up. U17.7 and U18.6 cover all seven `LogLevel` constants. A row about one input says nothing about its neighbours.
- **Open question:** none registered and none raised by an observation. What each comparison leaves outside its evidence is listed under its *Scope and reuse*.

Each table marks its unchanged control. The linked plan holds the full revisions, the claim boundaries, the falsifiers and the alternative each challenge can tell apart. The review pages are staged and will be published when this line lands ([state of publication](#state-of-publication)).

## U16 · Whose bridge it is

[#50779 review](../../verification/projects/spring-projects/spring-boot/50779/2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d-b75932f259ccabfa8d2c628e82c8f0ce854fb225/review.md) · `2eedeabe9ac1` → `b75932f259cc` · [Plan](../../verification/projects/spring-projects/spring-boot/50779/2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d-b75932f259ccabfa8d2c628e82c8f0ce854fb225/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/50779/2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d-b75932f259ccabfa8d2c628e82c8f0ce854fb225/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/50779/2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d-b75932f259ccabfa8d2c628e82c8f0ce854fb225/runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/50779/2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d-b75932f259ccabfa8d2c628e82c8f0ce854fb225/runs/20261221-233646-boot-u16-u20-logging-u16-525504a6/runtime.json) · [Notes on U16.5](../../verification/projects/spring-projects/spring-boot/50779/2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d-b75932f259ccabfa8d2c628e82c8f0ce854fb225/evidence-notes.md)

Every row starts from an emptied JUL root and a new logging system on the class path of its own backend. After each step the caller reads the root's handlers: how many there are, the class of each, and whether each is the same object as at an earlier step. *The application's handler* is the object the application's own `install()` call left, and *Boot's* the one `beforeInitialize()` left. Rows 1, 2, 3, 5, 7 and 9 use `LogbackLoggingSystem` with `SLF4JBridgeHandler`; rows 4, 6 and 8 use `Log4J2LoggingSystem` with `Log4jBridgeHandler`.

| Row | History | Parent | Landing |
|---|---|---|---|
| U16.1 | The application installs, then `beforeInitialize()`, `cleanUp()` | Cleanup leaves no handler | Cleanup leaves the application's handler, the same object |
| U16.2 | `beforeInitialize()`, then the application installs, `cleanUp()` | Boot's handler, then two distinct ones, then none | The same |
| U16.3 · Control | No application install | One of Boot's, then none | The same |
| U16.4 | Log4j2: the application installs first | Cleanup leaves no handler | Cleanup leaves the application's handler, the same object |
| U16.5 · Remaining defect | Boot's bridge is taken off the root and a new application bridge installed before cleanup | The replacement is removed | The replacement is removed |
| U16.6 · added Control | Log4j2: no application install | One of Boot's, then none | The same |
| U16.7 · added | One system, two lifecycles. The application installs between them | The second cleanup leaves no handler | The second cleanup leaves the application's handler |
| U16.8 · added | Log4j2: the history of U16.5 | The replacement is removed | The replacement is removed |
| U16.9 · added | Boot installs through one system. A second, new system cleans up, then the first | The second system's cleanup removes Boot's bridge | The second system's cleanup leaves it. The first system's own removes it |

The landing keeps what the application installed first, on both backends (U16.1, U16.4), and each backend has its own control on the same class path (U16.3, U16.6). In `beforeInitialize()` neither revision installs a second bridge beside the application's: the root held one handler before and after it. U16.7 asks whether the record that Boot installed a bridge outlives the cleanup that removed it. It does not: after a first lifecycle of its own, the same system leaves a bridge the application installed later. U16.9 shows where the landing keeps that record: in the system that installed. Another system of the same class loader no longer removes Boot's bridge, as it did on the parent, and the installing system still does. Which shipped caller, if any, cleans up with a system other than the one that installed was not traced.

**The finding, investigated once.** U16.5 is the brief's remaining-defect row and it matched on both builds (`RC-6c3b5df6bd`), as did U16.8 on Log4j2. The landing records that Boot installed a bridge and not which one, and both systems remove by class. A bridge the application installs in place of Boot's therefore goes with it, before and after the merge. The pull request says it tracks whether Boot installed a bridge. Under that reading this history is the designed removal, and under its other sentence, about a handler Boot never installed, it is not. No shipped caller was found that produces the history. The assessment is ambiguous on a public API, impact not demonstrated, older than the pull request, no upstream match, held. [The notes](../../verification/projects/spring-projects/spring-boot/50779/2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d-b75932f259ccabfa8d2c628e82c8f0ce854fb225/evidence-notes.md) give the reproduction, the source lines and the search.

**Scope and reuse.** [`examples/624-boot-jul-paused-context`](../../examples/624-boot-jul-paused-context/caller/PublicCaller.java), as of `c679a48e3aac`, asks which handler a JUL event reaches after a lifecycle step. That question is kept, asked of the root's handler list by identity (EW-1, EW-3); its list appender, application contexts and child JVM are not. No observation or verdict of that example was reused. `JulState.java` and `Backends.java` are new here. Outside the evidence: shutdown timing ([#33697](https://github.com/spring-projects/spring-boot/issues/33697)), an application context, the Log4j log manager, and a root that still holds the JDK's console handler.

## U17 · The root, and a name nobody registered

[#52826 review](../../verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/review.md) · `15845e127061` → `5367599f12c1` · [Plan](../../verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/runs/20261221-233646-boot-u16-u20-logging-u17-7c1b4447/runtime.json) · [Notes on U17.8](../../verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/evidence-notes.md)

Each row starts a new `JavaLoggingSystem` on a class path with no other logging backend, with Boot's packaged JUL defaults, and assigns a level to Boot's root name. Boot's answer is shown as (name, configured level, effective level). Beside it the caller reads the JDK's own registry with the lookup that never creates a logger.

| Row | History | Parent | Landing | The JDK's own reading |
|---|---|---|---|---|
| U17.1 | Root DEBUG, read `ROOT` | `(ROOT, null, DEBUG)` | `(ROOT, DEBUG, DEBUG)` | Root `FINE`. No logger named `ROOT` before the read |
| U17.2 | Root WARN, read `ROOT` | `(ROOT, null, WARN)` | `(ROOT, WARN, WARN)` | Root `WARNING` |
| U17.3 · Control | Root DEBUG, read the empty name | `(ROOT, DEBUG, DEBUG)` | `(ROOT, DEBUG, DEBUG)` | Root `FINE` |
| U17.4 | Read `brief.absent` | `(brief.absent, null, DEBUG)` | null | Absent before the read. After it, present on the parent and absent on the landing |
| U17.5 · added | A logger literally named `ROOT`, set to SEVERE and kept. Root DEBUG, read `ROOT` | `(ROOT, ERROR, ERROR)`, the literal logger | `(ROOT, DEBUG, DEBUG)`, the root | Literal logger `SEVERE`, root `FINE` |
| U17.6 · added | Root DEBUG, first record of the list | `(ROOT, DEBUG, DEBUG)`, listed once | The same | Root `FINE` |
| U17.7 · added | Each of the seven `LogLevel` constants assigned in turn | `(ROOT, null, L)` each time | `(ROOT, L, L)` each time | `FINEST`, `FINE`, `INFO`, `WARNING`, `SEVERE`, `SEVERE`, `OFF` |
| U17.8 · added, Remaining defect | A logger nobody holds is reclaimed. Its name is still listed. `getLoggerConfigurations()` twice | The list, twice, with `(brief.transient, null, DEBUG)` | `NullPointerException`, then a list without the name | The name is listed and the caller's weak reference is clear |

On the parent, `ROOT` was the name of a child the read itself created, which is why it had an effective level and no configured one. U17.5 makes that visible: with a real logger of that name present, the parent describes it and the landing describes the root. In U17.7 FATAL reads back as ERROR on both builds, because Boot maps both to the one JUL level `SEVERE`; every other level reads back as itself. U17.6 shows that the list already reached the real root before the change. In U17.4 the logger the parent's read created was still registered straight after the read. The row registered that the read creates it, not that it stays, because the JDK may reclaim it.

**The finding, investigated once.** U17.8 was added by this run from a reading of the landing's source, registered as a defect the change would introduce, and it matched (`RC-096bb4d998`). The JDK lists a reclaimed logger's name until something looks it up, and its documentation tells a caller of the lookup that creates nothing to check the answer for null. The merged list calls that lookup for every listed name and sorts the answers without the check. The first call threw `NullPointerException`. The failing lookup had cleared the stale name, so the second call returned. The parent's creating lookup never answers null. Actuator's loggers endpoint calls the same list method, in the deployment the pull request's own issue describes, and that endpoint was not started here.

Read from source on 22 December 2026, the 4.0.11, 4.1.4 and 4.2.1 tags carry the same code and 4.0.10 does not, and a search of the project's issues and pull requests found no report. None of those releases was run. The assessment is a breach on a public API, demonstrated on the landing, introduced by this change, no upstream match, and recommended as an issue for the user to file once the witness has run on a released archive. It is [entry 38 of VF-065](../../verification/findings.md#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report), and [the notes](../../verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/evidence-notes.md) give the reproduction, the source lines, the versions and the search.

**Scope and reuse.** [`examples/624-boot-jul-paused-context`](../../examples/624-boot-jul-paused-context/caller/PublicCaller.java), as of `c679a48e3aac`, isolates JUL state for one history. That is kept as a snapshot and a reset in one JVM for each history (EW-2); its appender and child JVM are not. No observation or verdict of that example was reused. `JulState.java` is new here. Outside the evidence: the Actuator endpoint itself, a JUL level outside the seven Boot maps, and clearing the root's level.

## U18 · One root in two views

[#52434 review](../../verification/projects/spring-projects/spring-boot/52434/8ae250cb6798ef6ebd18f71d14a10fd86a48080b-e0b90288665c06d4bead5624c61a32c2fa495895/review.md) · `8ae250cb6798` → `e0b90288665c` · [Plan](../../verification/projects/spring-projects/spring-boot/52434/8ae250cb6798ef6ebd18f71d14a10fd86a48080b-e0b90288665c06d4bead5624c61a32c2fa495895/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52434/8ae250cb6798ef6ebd18f71d14a10fd86a48080b-e0b90288665c06d4bead5624c61a32c2fa495895/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52434/8ae250cb6798ef6ebd18f71d14a10fd86a48080b-e0b90288665c06d4bead5624c61a32c2fa495895/runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52434/8ae250cb6798ef6ebd18f71d14a10fd86a48080b-e0b90288665c06d4bead5624c61a32c2fa495895/runs/20261221-233646-boot-u16-u20-logging-u18-7d98bc59/runtime.json)

Each row takes the system from `new Log4J2LoggingSystem.Factory().getLoggingSystem(loader)` on a class path without Logback, initializes it with Boot's packaged `log4j2.xml` and reads two views: the record for a name, and the matching record of the ordered list.

| Row | History | Parent: by name · in the list | Landing: by name · in the list |
|---|---|---|---|
| U18.1 | Default INFO root, read `ROOT` | null · `(ROOT, null, INFO)` | `(ROOT, INFO, INFO)` · `(ROOT, INFO, INFO)` |
| U18.2 | Root set to DEBUG through Boot | null · `(ROOT, null, DEBUG)` | `(ROOT, DEBUG, DEBUG)` · `(ROOT, DEBUG, DEBUG)` |
| U18.3 · Control | `brief.named` set to WARN | `(brief.named, WARN, WARN)` twice | The same |
| U18.4 | A live child `brief.child`, read before and after the root goes to DEBUG | `(brief.child, null, INFO)`, then `(brief.child, null, DEBUG)` | The same |
| U18.5 · added | Read the root by Log4j's own name, the empty string | `(ROOT, null, INFO)` | `(ROOT, INFO, INFO)` |
| U18.6 · added | Each of the seven `LogLevel` constants assigned in turn | null · `(ROOT, null, L)` each time | `(ROOT, L, L)` twice each time |

The change has two parts, and U18.5 separates them. On the parent the empty name already found the root's record, without its assigned level; Boot's name found nothing. On the landing both names find the record and it carries the level. The child in U18.4 keeps no level of its own on either build and follows the root, and the live Log4j logger itself reported DEBUG at the end. In U18.6 the root stayed first in the list at all seven levels.

**Scope and reuse.** [`examples/624-boot-jul-paused-context`](../../examples/624-boot-jul-paused-context/caller/PublicCaller.java), as of `c679a48e3aac`, cleans its logging state up after a history. That pattern is kept: the context is cleaned up and stopped and the JUL root put back (EW-1). No observation or verdict of that example was reused. `JulState.java` and `Backends.java` are new here. Outside the evidence: a logger literally named `ROOT`, custom Log4j levels, composite configurations and the Actuator endpoint.

## U19 · A path that is not ASCII

[#53029 review](../../verification/projects/spring-projects/spring-boot/53029/2de84614e20717e8c007826f880d2f9763c6c67c-5c7849c175e2c5e6db1329099887422e566c5e3e/review.md) · `2de84614e207` → `5c7849c175e2` · [Plan](../../verification/projects/spring-projects/spring-boot/53029/2de84614e20717e8c007826f880d2f9763c6c67c-5c7849c175e2c5e6db1329099887422e566c5e3e/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/53029/2de84614e20717e8c007826f880d2f9763c6c67c-5c7849c175e2c5e6db1329099887422e566c5e3e/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/53029/2de84614e20717e8c007826f880d2f9763c6c67c-5c7849c175e2c5e6db1329099887422e566c5e3e/runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/53029/2de84614e20717e8c007826f880d2f9763c6c67c-5c7849c175e2c5e6db1329099887422e566c5e3e/runs/20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa/runtime.json)

Each row runs in a JVM whose default and file-name encodings are UTF-8, which the caller checks first. It makes an ASCII root under the JVM's temporary folder with a two-line ASCII template (`handlers=` and `java.util.logging.FileHandler.pattern=${LOG_FILE}`), sets `logging.file.path` in a `MockEnvironment` and reads the installed pattern from the JDK's `LogManager`. Paths are shown below `<root>`, and every character outside printable ASCII as its code unit.

| Row | Directory | Parent's pattern | Landing's pattern |
|---|---|---|---|
| U19.1 | `café` | `<root>/caf\u00C3\u00A9/spring.log` | `<root>/caf\u00E9/spring.log` |
| U19.2 | `日志` | `<root>/\u00E6\u0097\u00A5\u00E5\u00BF\u0097/spring.log` | `<root>/\u65E5\u5FD7/spring.log` |
| U19.3 · Control | `cafe` | `<root>/cafe/spring.log` | `<root>/cafe/spring.log` |
| U19.4 | `café`, then a default `FileHandler` publishes `probe-31` | Opening throws `NoSuchFileException` for `<root>/caf\u00C3\u00A9/spring.log.lck`. No file at the chosen path | `café/spring.log` holds `probe-31` |
| U19.5 · added | Every scalar value from U+0080 to U+10FFFF, at most 1,024 to a name: 1,086 names, 1,111,936 code points | No name kept. All 1,086 patterns are the ISO-8859-1 reading of the path's UTF-8 bytes | All 1,086 names kept |
| U19.6 · added | `café` with Boot's packaged `logging-file.properties`, then `probe-32` through a logger | The root gets a console handler alone. The directory stays empty | A file handler and a console handler. `spring.log.0` holds one line with `probe-32` |

Every parent pattern was exactly what the JDK gives when it reads the path's UTF-8 bytes one byte to a character, and the caller computed that reading without any class under review. In U19.4 the harness read the file from outside the JVM as well: on the landing it holds nine bytes, `probe-31` and a newline, (SHA-256 `5776d22db89b…`), and on the parent neither the chosen path nor the misread one exists. U19.5 shows the two examples were not lucky ones. Of the 1,111,936 code points, 1,920 take two bytes in UTF-8, 61,440 three and 1,048,576 four, and the landing kept every one. U19.6 is what an application gets by setting `logging.file.path` alone: on the parent the JDK fails to create the file handler and logs to the console only, without telling the caller.

**Scope and reuse.** [`examples/624-boot-jul-paused-context`](../../examples/624-boot-jul-paused-context/caller/PublicCaller.java), as of `c679a48e3aac`, checks a Logback appender; here that check is a read of the configured path, compared as an exact string (EW-2). No observation or verdict of that example was reused. `Recorder.java` is reused byte for byte from [#52179's caller](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java), registered at `94c1a335194c`. Outside the evidence: Windows, where the pull request reports the failure, JDK 21, a JVM that is not UTF-8, a template that is not ASCII, and `logging.file.name`. U19.5 creates no directory and opens no file.

## U20 · Colours across events and restarts

[#52228 review](../../verification/projects/spring-projects/spring-boot/52228/43dfe6bb61d28ef0a4fae559d3984d77166b5757-4b6d48b07c615da0d0cd6a029ffc80307cda6531/review.md) · `43dfe6bb61d2` → `4b6d48b07c61` · [Plan](../../verification/projects/spring-projects/spring-boot/52228/43dfe6bb61d28ef0a4fae559d3984d77166b5757-4b6d48b07c615da0d0cd6a029ffc80307cda6531/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52228/43dfe6bb61d28ef0a4fae559d3984d77166b5757-4b6d48b07c615da0d0cd6a029ffc80307cda6531/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52228/43dfe6bb61d28ef0a4fae559d3984d77166b5757-4b6d48b07c615da0d0cd6a029ffc80307cda6531/runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52228/43dfe6bb61d28ef0a4fae559d3984d77166b5757-4b6d48b07c615da0d0cd6a029ffc80307cda6531/runs/20261221-233646-boot-u16-u20-logging-u20-3473cc72/runtime.json) · [Notes on U20.5](../../verification/projects/spring-projects/spring-boot/52228/43dfe6bb61d28ef0a4fae559d3984d77166b5757-4b6d48b07c615da0d0cd6a029ffc80307cda6531/evidence-notes.md)

Each row forces `AnsiOutput` on, gives a new Boot `ColorConverter` the literal child `in`, starts it on its options and calls the public `convert(event)`. `S(x)` is the complete text ESC `[` x `m` `in` ESC `[0;39m`. The registered values write the escape character as `\u001B`.

| Row | Options and events | Parent | Landing |
|---|---|---|---|
| U20.1 | `bold, red`, one WARN | `S(1;31)` | `S(1;31)` |
| U20.2 | `red, bold`, one WARN | `S(31;1)` | `S(31;1)` |
| U20.3 · Control | An empty list, one WARN | `S(33)` | `S(33)` |
| U20.4 | `unknown`; WARN, ERROR, WARN | `S(33)`, `S(31)`, `S(33)` | The same |
| U20.5 · Remaining defect | `bold, red`, WARN, then `stop()`, an empty list, `start()`, WARN | `S(1;31)`, then `S(33)` | `S(1;31)`, then `S(1;31)` |
| U20.6 · added | The restart of U20.5 on `blue`, on `unknown` and on a null list | `S(34)`, `S(33)`, `S(33)` after the restart | `S(34)`, `S(33)`, `S(1;31)` after the restart |
| U20.7 · added | A `PatternLayout` on `%clr(%msg){bold, red}`, stopped, set to `%clr(%msg)` and started again | `S(1;31)`, then `S(33)` | `S(1;31)`, then `S(33)` |

The pull request moves option parsing from every event to the converter's start, and for every history a pattern can produce the output is the same before and after. The highlight still follows each event's level (U20.4).

**The finding, investigated once.** U20.5 is the brief's remaining-defect row and it matched (`RC-f5d62f2bdb`). The landing stores the parsed options at start only when there are some and never clears them, so a converter started again on an empty list keeps its first style. U20.6 bounds this: a second start on `blue` or on an unknown word replaces the style on both builds, and a null list behaves as an empty one. U20.7 asks whether an ordinary pattern reload reaches it, and it does not: a layout makes new converters at every start, and both builds gave yellow. No caller was found that restarts a converter it holds. The assessment is ambiguous on a public API, impact not demonstrated, introduced by this change, no upstream match, held. [The notes](../../verification/projects/spring-projects/spring-boot/52228/43dfe6bb61d28ef0a4fae559d3984d77166b5757-4b6d48b07c615da0d0cd6a029ffc80307cda6531/evidence-notes.md) give the reproduction, the source lines and the search.

**Scope and reuse.** The style reader of [`examples/638-boot-console-style-order`](../../examples/638-boot-console-style-order/example.json) is the Logback half of [case T01 of the t01-t10 campaign](../../verification/merged-pr-links/t01-t10/callers/T01/PublicCaller.java), as of `5b30a9df589c`: a `PatternLayout` whose `clr` word is Boot's converter, an event with a level and the message `in`, and the whole laid-out text. U20.7 follows it and adds a second start of the layout. The other rows call the converter itself, as the brief's scenario does (EW-3, EW-4). No observation or verdict of that example or campaign was reused. `Recorder.java` is reused as in U19. Outside the evidence: timing, which is what the pull request is about, background colours, the Log4j2 converter and concurrent use of one converter.

## Inputs, attempts and limits

[Commission](../../briefs/accepted/boot-u16-u20-logging.md) · [Ordered comparisons](../../verification/project-submissions/1f203685f432a11fd9e5cf269acaab4fda0323fe3020c783065504d497169a1f/df213081cc33167cf8f5c769ca63bf8dba6b150ae305fb13d7e2e7923d13a7ef.json) · [Setup](../../verification/setups/boot-u16-u20-logging/setup-record.md) · [Input lock](../../verification/setups/boot-u16-u20-logging/input-lock.json) · [Caller manifest](../../verification/experiments/boot-u16-u20-logging/observations.manifest.json) · [Job history](../../verification/batches/boot-u16-u20-logging-observations.json)

All five source decisions match the brief's SHA-256 values, and the main-source blobs match its *Implementation Git blobs*. Each landing is its pull request's merge commit, and registration checked the parent and the landing on the first-parent chain and both trees against the input lock. Setup had made every case ready on 15 December, and this run changed none of it. For U16 and U18 setup withheld the `landed-tests` task, because those tests resolve artifacts from Maven Central inside the test JVM, and made `jars-offline` ready in its place.

The [Spring Boot profile](../../jobs/profiles/spring-projects/spring-boot.json) at `65afffa51d89` supplied the build JDK. The wrapper chose Gradle 9.6.1 for U16, 9.9.1 for U17, 9.8.1 for U18 and U20 and 9.9.2 for U19. U16 and U18 used released Spring Framework 7.0.8 and 7.0.10. U17, U19 and U20 resolved Framework snapshots (7.0.11, 7.0.12 and 7.0.10) with Reactor and Micrometer snapshots, as setup recorded: 38 timestamped modules for U17, the latest of 20 November 2026, 37 for U19, the latest of 15 December, and 41 for U20, the latest of 26 October. Historical CI could have resolved other snapshot bytes. The logging backends on the launch paths are Logback 1.5.34 and Log4j 2.25.4 with SLF4J 2.0.18 for U16, Log4j 2.25.5 for U18 and Logback 1.5.38 for U20.

Each deployment is the runtime class path that setup recorded for `core/spring-boot`, less the backends its question must not see. `logback` leaves out the three Log4j archives. `log4j2` leaves out the two Logback archives and `jul-to-slf4j`. `jul` leaves out all of those and `slf4j-api`. Within each pair the external entries are the same bytes in the same order on both sides.

| Case | Setup task | Tests setup executed | Landed tests transplanted onto the parent | Launch entries a side | Changed class files in the archive |
|---|---|---:|---|---:|---:|
| U16 | `jars-offline`, builds | not run | not run | 31 and 31 | 6 |
| U17 | `landed-tests` | 26 | 14, of which 2 fail | 27 | 2 |
| U18 | `jars-offline`, builds | not run | not run | 31 | 3 |
| U19 | `landed-tests` | 29 | 15, of which 1 fails | 27 | 2 |
| U20 | `landed-tests` | 64 | 32, none fails | 31 | 1 |
| **Total** | | **119** | **61, of which 3 fail** | **178** | **14** |

The three transplant failures show what the upstream regressions distinguish on the old code. U20's landed tests pass on its parent too, as expected of an optimization, so the brief's rows and not the upstream tests tell its two builds apart. Of 4,626 corresponding members across the five archive pairs, 14 changed, all class files of the changed sources, and none was added or removed. The archive comparison describes the build output. It measures no branch coverage.

The plans and callers at `54702dd83f4c` precede measurement. Each job took the archives setup had built and kept, checked every one against setup's record by SHA-256 and rebuilt nothing. It compiled its caller once against the landing and used that one compiled caller on both sides. The launcher started a new Eclipse Temurin 25.0.5+8-LTS JVM for each row and side with a 256 MB heap, its own temporary folder and a UTF-8 locale. Within a row only the registered history kept state, and every caller restores the JUL root, its handlers and level, the system properties and the ANSI setting, and fails the row if it cannot.

| Case | Observation job | Collected receipt SHA-256 | Requested step | Preparation | Total attempt | Peak memory |
|---|---|---|---:|---:|---:|---:|
| U16 | `20261221-233646-boot-u16-u20-logging-u16-525504a6` | `79275dc36fcab43092741f9b74eafbbdc2b8f3dc625dbea9491a54a09eed449e` | 6.7 s | 37 s | 44 s | 207 MiB |
| U17 | `20261221-233646-boot-u16-u20-logging-u17-7c1b4447` | `2a879130efb9a18e6c11e7c7ffc9634f076a477a0f4da6156f2098656410130e` | 4.4 s | 38 s | 43 s | 204 MiB |
| U18 | `20261221-233646-boot-u16-u20-logging-u18-7d98bc59` | `a0167c6f60e0319125b29f756731b92ee76885a98c48041964dbd5ee09a1621d` | 8.6 s | 35.8 s | 45 s | 199 MiB |
| U19 | `20261221-233646-boot-u16-u20-logging-u19-ed8fd3aa` | `5edd6e54679c5eb6a16311d931a842e2c60fda291713e4d55749e1ecbec37309` | 4.6 s | 38.6 s | 44 s | 263 MiB |
| U20 | `20261221-233646-boot-u16-u20-logging-u20-3473cc72` | `53cc0cc8900c16f383002ca7560e4e655c633c6985a39cba2ed0c9d5fef8a616` | 2.6 s | 18.9 s | 22 s | 206 MiB |
| **Total** | | | **26.9 s** | **168.3 s** | **198 s** | |

The three times are the receipt's `timing.requestedSteps`, `timing.preparation` and `timing.elapsed`, each measured on the runner's clock. All five jobs passed on their first attempt, and the watcher collected them in `07d2a150aade`. Four started 37 minutes after submission. U20 was deferred for shared memory capacity and started four minutes later. The estimate of 8 GiB a job was thirty to forty times the peak, so a later batch of this shape can ask for 1 GiB.

### What this run changed in the tools

Registration first refused the setup record: U16 and U18 each have two rows in it, the withheld task and the one made ready, and `project-register` required one row for each case. Commit `dea48c56063f` makes it take each case once, in the request's order, and still refuse a row with other revisions or a case the request does not name. It has a unit test and a sentence in [the guide](../project-proof.md#register-a-prepared-comparison-index-in-an-as-briefed-run). A reviewer should look at that change first, because every later step rests on it.

### Checks on the evidence

- **Every side against its prediction.** A script compared three readings of each of the 72 outcomes with the values registered in the plans: the collected `observations.json`, the rows of `execution.json` and the staged review. All are equal. Every row is `established` as a finite original-JVM observation, every job's fulfilment is complete, and no review lists an unexpected difference or a contradicted property.
- **The bytes that ran.** The 356 ordered launch entries of the five jobs have the names and digests the setup handoff recorded, the ten Spring Boot archives included. The launcher checks from each JVM's class-loading log that every named provider class came from its registered entry: Boot's classes from the pinned archive at position 0, and `SLF4JBridgeHandler`, `Log4jBridgeHandler`, Log4j's `LoggerContext`, `MockEnvironment` and Logback's `CompositeConverter` from their own archives.
- **Callers that compile on both sides.** Before registration all six pairs of caller and deployment compiled against the landing's and the parent's class paths with identical class files. No caller was run on a pinned archive outside the jobs.
- **Facts of the JDK alone.** A stand-in with no Spring class, on the same Temurin 25.0.5, confirmed before registration five facts the predictions rest on: a reclaimed logger's name stays listed until a lookup, a list with a null entry fails to sort, `Properties` reads UTF-8 bytes one byte to a character, a `FileHandler` on a missing directory throws `NoSuchFileException` for its lock file, and a root handler that cannot be created is skipped without an exception.
- **An independent recomputation.** Python agreed with U19.5's arithmetic: 1,111,936 scalar values from U+0080, of which 1,920 take two bytes in UTF-8, 61,440 three and 1,048,576 four, and none survives an ISO-8859-1 reading of its UTF-8 bytes. It gave the registered misreadings of `café` and `日志`, and `5776d22db89b…` for the nine bytes of U19.4's file.
- **Staging again.** The five reviews were staged a second time after the commit that added the evidence notes. U18's and U19's `review.md` and `review.json` kept their digests. U16's, U17's and U20's changed in one way, as intended: each gained its link to the notes.

### No symbolic attempt

No bounded proof was tried, and that is a judgment about cost, not a stop a checker reported. Every changed line here acts on what the strict checker has no models for on this route: the JDK's global `LogManager` with its weakly held loggers, the handler list of the JUL root, Logback's and Log4j's contexts, a charset decoder and the file system. A proof under stand-ins for those would be a proof about the stand-ins. U17.8 turns on the garbage collector, which no bounded model on this route represents. The sweep in U19.5 does the part of that work that is finite, on the original bytes. A reader who wants a universal claim, for instance *the list never throws whatever loggers come and go*, would need a checked model of the JDK's registry, and that is not built.

### State of publication

The five reviews are staged from the collected receipts and verified, in the private cache `verification/.state/staged-reviews/`. Maintenance publishes the canonical `review.md` and `review.json` beside each plan after this line lands, and the review links above resolve then. The collected run records under each `runs/` folder are in the collector's commit `07d2a150aade` on the canonical line and join this line at the same landing. Until then the ordered report says that no published review binds the plans, which is the expected state of an unlanded private workspace.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| U16 | `b8b7403a5c0cb2e1c9b59801a440dd93d9d5b0f9dd7c17185a24acf03f1932b4` | `19e19560297a514adba00596a6a614def1f09bf2e02ed7eb741413dba7c925f4` |
| U17 | `6209d9a6d04cc32f6ef2abf0e68109066b2ab8ed4678ac4dc3cd7253fbf7c7c3` | `282beb11c1f898f31f81922e7c25294286dad78145e652eba64feedf0c8e163a` |
| U18 | `5dab491488ddb86302d0849de59da7ea810764468c7142f4067631dec0cae4f5` | `4f350d4626a3b7b0fb8da475d4084f28d40a736de8350c84a4aa1aef9a57551d` |
| U19 | `d85a3d3c04b7de4a05948847ac214637e7e5496de6ed1ce165aeb07095e41680` | `868dbc5f2bf59589da1c585e2b95f1ee817c83e3e7c54ce79810d265fa248839` |
| U20 | `1145f48fafc3aab9a31560640eb797c52dd7ca0c95908f6ab14997ef61fb3a04` | `f21e863f1977e28ad78afe2152f59f6d4c7ccb20ef09b4fb511d7724ad3ab847` |

Reopen the ordered results with the following command, once the reviews are published.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/1f203685f432a11fd9e5cf269acaab4fda0323fe3020c783065504d497169a1f/df213081cc33167cf8f5c769ca63bf8dba6b150ae305fb13d7e2e7923d13a7ef.json
```

### What waits for the watcher or the user

- **Landing and publication.** The run's agent pushes nothing. The watcher lands this line after review, and maintenance then publishes the five reviews.
- **The three assessments.** Each preview validated against the prepared case, and each frozen request is in the private cache for the watcher to record from integration after this evidence lands, with `python3 llm-dlc/tools/review_candidates.py record FILE`.

  | Candidate | Decision | Frozen request |
  |---|---|---|
  | `RC-096bb4d998` · U17.8 | Reviewed. A breach on a public API, demonstrated, introduced, no upstream match. Recommended as an issue | `~/.cache/in-the-loop/u16-u20/confirmation/U17-RC-096bb4d998/request.json` |
  | `RC-6c3b5df6bd` · U16.5 | Reviewed. Ambiguous, impact not demonstrated, older than the change, no upstream match. Held | `~/.cache/in-the-loop/u16-u20/confirmation/U16-RC-6c3b5df6bd/request.json` |
  | `RC-f5d62f2bdb` · U20.5 | Reviewed. Ambiguous, impact not demonstrated, introduced, no upstream match. Held | `~/.cache/in-the-loop/u16-u20/confirmation/U20-RC-f5d62f2bdb/request.json` |

- **A report on U17.8, for the user.** An agent files nothing. No issue text was drafted, because a draft needs a public link to these results, and they are not published yet. The reproduction, the contract and the source lines are in [the notes](../../verification/projects/spring-projects/spring-boot/52826/15845e127061aeb72719ea9dbbd6680a8718c809-5367599f12c19caa933e79ccaf1a6dd296219aa0/evidence-notes.md).
- **A check nobody ran.** The U17.8 witness and its control on the released 4.0.11, 4.1.4 or 4.2.1 archives, and a read of the loggers endpoint of a started application on JUL. That needs its own setup and a successor assessment, outside these five comparisons. It is the step to take before filing.
- **Scratch.** The allocation `df895ae5b876fc5fb27f6043c82b1c54` under `/srv/in-the-loop/proof-data/scratch/boot-u16-u20-logging/` is reviewed and not released. It holds the scripts that wrote the plans, laid out the class paths for the compile check and audited the staged reviews. No evidence lives only there.

## Stopping point

Reached for all five comparisons and all 22 rows of the brief, and for the 14 rows added. Every row has the strongest result this run could justify: a finite original-JVM observation on both pinned revisions, with its control, its pins and its receipt, and for one added row an exhaustive sweep of a named finite domain. There are zero bounded proofs, zero checker counterexamples, zero unexpected differences and zero disagreements with the brief's predictions. Three rows matched the prediction of a problem and each is investigated once. No row awaits a measurement retry and no prerequisite is unmet.

No result extends to later Spring Boot revisions, released archives, other JDKs, other operating systems or untested inputs. That the U17.8 failure is in three releases is read from their source and was not run. Later repairs and every other change after the five landings stay outside these comparisons.
