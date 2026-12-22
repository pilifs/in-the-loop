# Spring Boot U21–U25 · Console and diagnostic output

**All five merges did what the brief predicted, on every row. Two rows this run added show what two of them leave beside their purpose: #52507 repairs one GELF field and leaves two nulls next to it, and after #52509 a thread that is blocked after a notify reads as waiting. Both are held.** The callers ran 31 histories on both original revisions: the brief's 20 rows and 11 that this run added and registered with them, before any measurement. All 62 observations matched the registered predictions, the two predicted problems included. Nineteen histories changed and 12 stayed the same, seven of them independent controls. Of the brief's 20 rows, twelve changed and eight stayed the same. Nothing differed unexpectedly.

| Finding | Parent | Landing | What it means |
|---|---|---|---|
| [U25.6 · A notified thread that waits to get its monitor back](#u25--waiting-parking-and-getting-a-monitor-back) · `RC-19e660450e` | `waiting to lock`, with the owning thread | `waiting on`, with no owner | New with #52509 on Java 19 and later, and what older JDKs already showed. The JDK's own stack printer says `waiting to re-lock in wait()`. No upstream report was found. Held. |
| [U24.6 · Two nulls beside `short_message`](#u24--a-message-that-is-not-there) · `RC-3f71ce296c` | `full_message` begins with the text `null`. `_error_message` is a JSON null | The same | Older than #52507, whose description names the first. No consumer was found that rejects either. Held. |

Each of the two was investigated once on the recorded evidence. Nothing is prepared for upstream, and no entry was added to the register of bugs to report.

The brief asks which behaviour changed as intended, which stayed fixed and which differed unexpectedly.

- **Changed as intended:** 18 rows. The brief's U21.1, U21.2, U22.1, U22.2, U22.4, U23.1, U23.2, U24.1, U24.4, U25.1, U25.2 and U25.4, and the added U22.5, U22.6, U23.5, U23.6, U24.6 and U25.7. In U24.6 the part that changed is `short_message`, and the two nulls beside it stayed.
- **Changed as predicted, and not what the change was for:** one row, the added U25.6.
- **Stayed fixed:** 12 rows. The seven controls, and U21.4, U21.6, U23.4, U24.2 and U24.5.
- **Differed unexpectedly:** none.

Each kind of result is reported on its own:

- **Bounded proof:** none. No symbolic attempt was made, by judgment and not because a checker stopped ([why](#no-symbolic-attempt)).
- **Counterexample from a checker:** none.
- **Finite JVM observation:** all 31 rows on both sides. Each row is one history on named inputs, and says nothing about its neighbours.
- **Open question:** none registered and none raised by an observation. What each comparison leaves outside its evidence is listed under its *Scope and reuse*.

Each table marks its unchanged control. The linked plan holds the full revisions, the claim boundaries, the falsifiers and the alternative each challenge can tell apart. The review pages are staged and will be published when this line lands ([state of publication](#state-of-publication)).

## U21 · Two Windows names

[#49571 review](../../verification/projects/spring-projects/spring-boot/49571/27b4a3fc343952530e099344d41baaf57484d1b2-194250375f4086c3b315ecacd7e843ee29091d78/review.md) · `27b4a3fc3439` → `194250375f40` · [Plan](../../verification/projects/spring-projects/spring-boot/49571/27b4a3fc343952530e099344d41baaf57484d1b2-194250375f4086c3b315ecacd7e843ee29091d78/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/49571/27b4a3fc343952530e099344d41baaf57484d1b2-194250375f4086c3b315ecacd7e843ee29091d78/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/49571/27b4a3fc343952530e099344d41baaf57484d1b2-194250375f4086c3b315ecacd7e843ee29091d78/runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/49571/27b4a3fc343952530e099344d41baaf57484d1b2-194250375f4086c3b315ecacd7e843ee29091d78/runs/20261222-020556-boot-u21-u25-diagnos-u21-680911f3/runtime.json)

Each row runs in a JVM of its own. The caller sets `os.name`, and only then uses Boot's `AnsiOutput` for the first time, so the class reads that name when the JVM initializes it. It selects `DETECT`, declares the console available and renders one red `ok`. `C` below is the complete colored text: the escape character, `[31m`, `ok`, the escape character and `[0;39m`. The registered values write the escape character as `\u001B`.

| Row | `os.name` | Parent | Landing |
|---|---|---|---|
| U21.1 | `Windows 11` | `ok` | `C` |
| U21.2 | `Windows Server 2025` | `ok` | `C` |
| U21.3 · Control | `Windows 10` | `ok` | `ok` |
| U21.4 | `Windows 11`, with the console declared unavailable. `DETECT`, then `ALWAYS`, then `NEVER` | `ok`, `C`, `ok` | The same |
| U21.5 · added Control | `Linux` | `C` | `C` |
| U21.6 · added | `Windows Server 2022` | `ok` | `ok` |

The landing colors the two names the pull request lists and no other name tried. U21.5 gives the reference string for a detected console on both builds, so the parent's plain `ok` for the two names is about Windows and not about the caller. U21.6 shows that the server name is matched whole: a name that differs from a listed one in its last digit stays plain. In U21.4 a missing console wins over the recognized name, and each explicit mode wins over the earlier detection, on both builds.

**Scope and reuse.** The exact color string check of [`examples/638-boot-console-style-order`](../../examples/638-boot-console-style-order/example.json) is the one of [case T01 of the t01-t10 campaign](../../verification/merged-pr-links/t01-t10/callers/T01/PublicCaller.java), as of `5b30a9df589c`: the whole rendered text, escape character included, compared as one string. That check is kept. Its forced `ALWAYS` mode is replaced by detection under a name the caller sets, and its Logback layout is not used. No observation or verdict of that example or campaign was reused. `Recorder.java` is reused byte for byte from [#52179's caller](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java), registered at `94c1a335194c`, here and in the four other cases. A new JVM for each row stands in for the isolated class loader the brief's note describes. Outside the evidence: a Windows machine, a terminal, `System.console()`, and every name other than the five tried.

## U22 · A printer that reads settings

[#50303 review](../../verification/projects/spring-projects/spring-boot/50303/9b00740823bf57ebd96c0c3b854625db39a89581-328c65daeaeaa3e821bf0264433fa078325d9922/review.md) · `9b00740823bf` → `328c65daeaea` · [Plan](../../verification/projects/spring-projects/spring-boot/50303/9b00740823bf57ebd96c0c3b854625db39a89581-328c65daeaeaa3e821bf0264433fa078325d9922/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/50303/9b00740823bf57ebd96c0c3b854625db39a89581-328c65daeaeaa3e821bf0264433fa078325d9922/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/50303/9b00740823bf57ebd96c0c3b854625db39a89581-328c65daeaeaa3e821bf0264433fa078325d9922/runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/50303/9b00740823bf57ebd96c0c3b854625db39a89581-328c65daeaeaa3e821bf0264433fa078325d9922/runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/runtime.json)

Each row builds a `MockEnvironment` with `logging.structured.json.stacktrace.printer` set to a printer class and `demo.tag` set to a tag, creates `new StructuredLogFormatterFactory<>(String.class, env, null, formats -> {})`, asks it for the brief's formatter by class name and formats `hold`. This pair is on the 3.5.x line, and the caller is compiled and run on Temurin 17.0.21+9, the JDK setup used for it.

| Row | Printer and tag | Parent | Landing |
|---|---|---|---|
| U22.1 | The brief's printer, which needs the standard printer and the environment. `east` | `get` throws `IllegalArgumentException` | `east/hold` |
| U22.2 | The same, `west` | The same failure | `west/hold` |
| U22.3 · Control | A printer that needs the standard printer alone | `plain/hold` | `plain/hold` |
| U22.4 | An `east` factory and a `west` factory. Format through the first, the second and the first again | Both `get` calls fail | `east/hold`, `west/hold`, `east/hold` |
| U22.5 · added | A printer whose only constructor takes the environment. `east` | The same failure, naming this printer | `env-only same environment east/hold`: the printer was given the very environment object the factory holds |
| U22.6 · added | A printer with both constructors. `east` | `one-argument/hold` | `two-argument east/hold` |

The parent's failure has three layers, and the row compares each class and message: `IllegalArgumentException`, *Unable to instantiate* the formatter; caused by `IllegalArgumentException`, *Unable to instantiate* the printer; caused by `IllegalAccessException`, the printer class *has no suitable constructor*. After each failure the same factory still returned a formatter that needs no printer and formatted `hold` through it, so the failed lookup leaves the factory usable. In U22.4 each formatter kept its own environment after the other was created.

U22.5 shows the environment is offered as a constructor argument in its own right, and is the factory's object and not a copy. U22.6 is what an upgrade does to a printer that already had both constructors: Boot tries the longest constructor it can satisfy, so the same class is built through another constructor after the merge. No such printer was looked for outside this caller.

**Scope and reuse.** [`examples/626-boot-ecs-nonfinite-values`](../../examples/626-boot-ecs-nonfinite-values/caller/PublicCaller.java), as of `6b3d80f838e6`, reads what a structured formatter wrote for one event. That boundary is kept: each row reads the string the formatter returns for one event. Its Spring application, console capture and Jackson reader are not used here, because this formatter hands its text to the caller. No observation or verdict of that example was reused. Outside the evidence: a logging system, an application context, the common formats and a printer loaded by another class loader.

## U23 · An empty service

[#52495 review](../../verification/projects/spring-projects/spring-boot/52495/85031779a747cdd95626cddf8375319835fc926b-b7f4c7d4e08cdd4a7b76b7e1f295f24afbebcb3c/review.md) · `85031779a747` → `b7f4c7d4e08c` · [Plan](../../verification/projects/spring-projects/spring-boot/52495/85031779a747cdd95626cddf8375319835fc926b-b7f4c7d4e08cdd4a7b76b7e1f295f24afbebcb3c/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52495/85031779a747cdd95626cddf8375319835fc926b-b7f4c7d4e08cdd4a7b76b7e1f295f24afbebcb3c/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52495/85031779a747cdd95626cddf8375319835fc926b-b7f4c7d4e08cdd4a7b76b7e1f295f24afbebcb3c/runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52495/85031779a747cdd95626cddf8375319835fc926b-b7f4c7d4e08cdd4a7b76b7e1f295f24afbebcb3c/runs/20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e/runtime.json)

Rows 1 to 5 write `ElasticCommonSchemaProperties` with `JsonWriter.of(p::jsonMembers)`. The caller records the raw text and reads it again with a strict Jackson reader that takes no part in writing it. That reading lists every path in the order written and counts the members of each object, so a missing path, an empty object and a null would each look different.

| Row | Service | Parent | Landing |
|---|---|---|---|
| U23.1 | `Service("cart", null, null, null)` | `{"service":{"name":"cart","node":{}}}` | `{"service":{"name":"cart"}}` |
| U23.2 | All four null | `{"service":{"node":{}}}` | `{}` |
| U23.3 · Control | `cart`, `2`, `test`, `west` | `{"service":{"name":"cart","version":"2","environment":"test","node":{"name":"west"}}}` | The same |
| U23.4 | Bound from `logging.structured.ecs.service.node-name=west` alone | `{"service":{"node":{"name":"west"}}}` | The same |
| U23.5 · added | Four empty strings | `{"service":{"node":{}}}` | `{}` |
| U23.6 · added | One whole ECS log line through the Logback encoder: with no service property, then with the node name alone | `service` holds only an empty `node`. With the node name, `service.node.name` is `west` | No `service` member. With the node name, the same as the parent |

On the landing no row has an empty object left: `service` appears only with a member, and `node` only with a name. The members that are written keep their order, `name`, `version`, `environment`, `node` (U23.3). In U23.4 the binder gave a service with the node name alone, and both builds kept the two containing objects. U23.5 shows an empty string counts as absent, like null. U23.6 is what a log consumer receives: the line has six members on the parent and five on the landing, and the other five are the same on both, `@timestamp`, `log`, `process`, `message` and `ecs`, in that order.

**Scope and reuse.** [`examples/626-boot-ecs-nonfinite-values`](../../examples/626-boot-ecs-nonfinite-values/caller/PublicCaller.java), as of `6b3d80f838e6`, has the independent ECS reader the brief names: a strict Jackson reader that fails on trailing tokens and tells a string from a number and from a missing member. It is kept in `JsonPaths.java`, which is new here and the same file in U23 and U24. It adds that a repeated member name is refused, a decimal number is kept as written, and every path is listed in order with member counts. That example's Spring application and console capture are not used. No observation or verdict of it was reused. `EncodedEvent.java` is new here and shared with U24. Outside the evidence: the Log4j2 formatter, which writes the same properties, an event with an exception, MDC values or markers, `logging.structured.json` settings, and combinations of set and empty fields other than the five tried.

## U24 · A message that is not there

[#52507 review](../../verification/projects/spring-projects/spring-boot/52507/ada21161199a13bab8044c4898915f6f08af1ddc-0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/review.md) · `ada21161199a` → `0b8c2a7ef227` · [Plan](../../verification/projects/spring-projects/spring-boot/52507/ada21161199a13bab8044c4898915f6f08af1ddc-0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52507/ada21161199a13bab8044c4898915f6f08af1ddc-0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52507/ada21161199a13bab8044c4898915f6f08af1ddc-0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52507/ada21161199a13bab8044c4898915f6f08af1ddc-0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/runs/20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313/runtime.json) · [Notes on U24.6](../../verification/projects/spring-projects/spring-boot/52507/ada21161199a13bab8044c4898915f6f08af1ddc-0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/evidence-notes.md)

Each row creates a new Logback `LoggerContext` that holds an environment with `spring.application.name=cart`, starts Boot's `StructuredLogEncoder` on format `gelf`, and encodes one hand-built event: a fixed instant, level INFO, thread `main`, logger `example.Cart`, an empty MDC map. The caller reads `getFormattedMessage()` first and then every path of the record with the reader of U23. A record without an exception has eight members on both builds, and one with an exception twelve.

| Row | Message | Parent's `short_message` | Landing's `short_message` |
|---|---|---|---|
| U24.1 | null | JSON null | `"(blank)"` |
| U24.2 | One space | `"(blank)"` | `"(blank)"` |
| U24.3 · Control | The four letters `null` | `"null"` | `"null"` |
| U24.4 | null, with a `RuntimeException` that has no message | JSON null | `"(blank)"` |
| U24.5 · added | The empty string, then a tab and a line feed | `"(blank)"` for each | `"(blank)"` for each |
| U24.6 · added, Remaining defect | null with `RuntimeException("boom")`, then `hold` with a `RuntimeException` that has no message | JSON null, then `"hold"` | `"(blank)"`, then `"hold"` |

The key is present in every record, and what changes is its JSON type: null on the parent, a string on the landing. A user's own text `null` stays a string on both (U24.3), and every blank string already got the placeholder (U24.2, U24.5). In U24.4 both builds keep `_error_type` equal to `java.lang.RuntimeException`, and `full_message` and `_error_stack_trace` carry a trace whose first frame is the caller's. The seven other members are the same in every row: `version`, `timestamp` as the number `1767323045.678`, `level` as the number 6, `_level_name`, `_process_thread_name`, `host` and `_log_logger`.

**The finding, investigated once.** U24.6 was added by this run from a reading of the landing's source, registered as a defect the change would leave in place, and it matched on both builds (`RC-3f71ce296c`). Its two events separate two leftovers. `full_message` is the formatted message joined to the stack trace as text, so for a null message it begins with the word `null`. `_error_message` is the exception's own message, and for an exception without one it is a JSON null, by the same mechanism the pull request describes for `short_message`. U24.4 shows both in one record.

The pull request states the first leftover itself, and reports that Graylog's decoder accepts the merged record. Read from the source of `graylog2-server` 7.2.1, that decoder skips a null additional field. The GELF payload specification gives an additional field the type string or number, which is the reading for a defect. No Graylog server was run here, `main` has the same lines on 22 December 2026, and a search of the project's issues and pull requests found no report. The assessment is ambiguous on a public API, impact not demonstrated, older than the pull request, no upstream match, held. [The notes](../../verification/projects/spring-projects/spring-boot/52507/ada21161199a13bab8044c4898915f6f08af1ddc-0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/evidence-notes.md) give the reproduction, the source lines and the search.

**Scope and reuse.** [`examples/626-boot-ecs-nonfinite-values`](../../examples/626-boot-ecs-nonfinite-values/caller/PublicCaller.java), as of `6b3d80f838e6`, captures a formatted event and reads it with an independent JSON reader. Both are kept, in `EncodedEvent.java` and `JsonPaths.java` as in U23. The formatter is GELF, and the event is built by hand so that its message can be null. No observation or verdict of that example was reused. Outside the evidence: a Graylog server, the Log4j2 formatter, MDC values and key-value pairs, markers, a custom stack trace printer and `logging.structured.json` settings.

## U25 · Waiting, parking and getting a monitor back

[#52509 review](../../verification/projects/spring-projects/spring-boot/52509/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b-fc1dc39b342644ada72cc43f39ad7abde976ac67/review.md) · `5ee8f7edb165` → `fc1dc39b3426` · [Plan](../../verification/projects/spring-projects/spring-boot/52509/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b-fc1dc39b342644ada72cc43f39ad7abde976ac67/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/52509/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b-fc1dc39b342644ada72cc43f39ad7abde976ac67/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/52509/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b-fc1dc39b342644ada72cc43f39ad7abde976ac67/runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/52509/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b-fc1dc39b342644ada72cc43f39ad7abde976ac67/runs/20261222-020556-boot-u21-u25-diagnos-u25-528d68ce/runtime.json) · [Notes on U25.6](../../verification/projects/spring-projects/spring-boot/52509/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b-fc1dc39b342644ada72cc43f39ad7abde976ac67/evidence-notes.md)

Each row starts one uniquely named platform thread on OpenJDK 25 and brings it to a known state. Before the caller reads a dump, the JDK's own management bean must report that state three times in a row: the thread state, the top frame, the object the thread waits for and who owns it. The caller then calls `new ThreadDumpEndpoint().textThreadDump()`, finds the worker's block by its name and id, and records the state line, the top frame and the line below that frame. It asks the bean again after the dump, and every row found the state unchanged. `<monitor>` is the identity hash of the worker's monitor, and `<caller>` the name and id of the calling thread.

| Row | The worker | State line | Parent, below the top frame | Landing, below the top frame |
|---|---|---|---|---|
| U25.1 | In `wait()`. Top frame `Object.wait0` | `WAITING` | `parking to wait for <monitor>` | `waiting on <monitor>` |
| U25.2 | In `wait(60000)`. Top frame `Object.wait0` | `TIMED_WAITING` | `parking to wait for <monitor>` | `waiting on <monitor>` |
| U25.3 · Control | In `LockSupport.park(blocker)` | `WAITING` | `parking to wait for <blocker>` | The same |
| U25.4 | As U25.1, with the structured dump of the same endpoint read first | `WAITING` | `parking to wait for <monitor>` | `waiting on <monitor>` |
| U25.5 · added Control | Trying to enter a monitor the caller holds | `BLOCKED` | `waiting to lock <monitor> owned by <caller>` | The same |
| U25.6 · added, Remaining defect | In `wait()`, notified by the caller, which keeps the monitor. Top frame `Object.wait0` | `BLOCKED` | `waiting to lock <monitor> owned by <caller>` | `waiting on <monitor>` |
| U25.7 · added | In `wait()`, not notified, while the caller holds the monitor | `WAITING` | `waiting to lock <monitor> owned by <caller>` | `waiting on <monitor>` |

Every line names `java.lang.Object` as the class of the object and the identity the caller computed. The landing calls both waits a monitor wait (U25.1, U25.2) and leaves a parked thread parked (U25.3). In U25.4 the structured dump of the same endpoint gave the worker's state, top frame and monitor as the management bean did, on both builds, so only the text differs.

U25.7 shows the parent's wrong line is not always the parking one. The JDK reports an owner for the monitor of a waiting thread whenever some thread holds it, and the parent then prints the contention line for a thread that is merely waiting. The landing says `waiting on` either way.

**The finding, investigated once.** U25.6 was added by this run from a reading of the landing's source, registered as a defect the change would introduce on Java 25, and it matched (`RC-19e660450e`). A notified thread stays inside `wait0` until it gets its monitor back, and the JDK reports it as `BLOCKED` by the thread that holds the monitor. Both revisions choose the line from the top frame without reading the thread state. On Java 25 the parent did not recognize `wait0`, fell through to its owner test and named the owner. The landing recognizes `wait0` and says `waiting on` for a blocked thread too. U25.5 bounds the row: for a thread that never entered the monitor the landing still names the owner.

The pull request says the output matches Java 17 again, and by source reading both revisions wrote this same line there, so under that reading the row is the restored behaviour. The pull request's own yardstick is `jstack`, and for this state the stack printer of OpenJDK 25 says `waiting to re-lock in wait()`. The state line still says `BLOCKED`, and the owner can still be found in the dump, because the owning thread's block lists the monitor as locked. `main` has the same lines on 22 December 2026, and a search of the project's issues and pull requests found no report. The assessment is ambiguous on a public API, impact plausible and not shown, new with this change on Java 19 and later and older than it on earlier JDKs, no upstream match, held. [The notes](../../verification/projects/spring-projects/spring-boot/52509/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b-fc1dc39b342644ada72cc43f39ad7abde976ac67/evidence-notes.md) give the reproduction, the source lines and the search.

**Scope and reuse.** The brief found no earlier thread dump fixture, and this run reused none. `ThreadFixture.java` is new here and uses the JDK alone. Outside the evidence: a JDK whose top frame is `Object.wait`, virtual threads, an HTTP request to the endpoint, and the JSON form of the dump beyond the one worker of U25.4.

## Inputs, attempts and limits

[Commission](../../briefs/accepted/boot-u21-u25-diagnostics.md) · [Ordered comparisons](../../verification/project-submissions/5c49e9b4d0d4015ab8d3e61b53af04ba7b6ec777835212239d8c9a6417abf97f/24c7322884a731458d34a4774a90961968b54a8a747ec8fd85245c5a5808e96e.json) · [Setup](../../verification/setups/boot-u21-u25-diagnostics/setup-record.md) · [Input lock](../../verification/setups/boot-u21-u25-diagnostics/input-lock.json) · [Caller manifest](../../verification/experiments/boot-u21-u25-diagnostics/observations.manifest.json) · [Job history](../../verification/batches/boot-u21-u25-diagnostics-observations.json)

All five source decisions match the brief's SHA-256 values, and the main-source blobs match its *Implementation Git blobs*. For U22 the brief names the properties record, and the formatter factory changed with it. Each landing is its pull request's merge commit, and registration checked the parent and the landing on the first-parent chain and both trees against the input lock. Setup had made every case ready on 22 December with the task `landed-tests`, and this run changed none of it.

The [Spring Boot profile](../../jobs/profiles/spring-projects/spring-boot.json) at `65afffa51d89` supplied the build JDK for four cases. U22 is on the 3.5.x line, whose Gradle 8.14.4 does not run on Java 25, and setup built and tested it on Temurin 17.0.21+9. The wrapper chose Gradle 9.4.1 for U21 and 9.8.1 for U23, U24 and U25. Every dependency was resolved at a released version: Spring Framework 7.0.6 for U21, 6.2.18 for U22 and 7.0.10 for the other three, with Logback 1.5.38 and Jackson 3.1.7 on the paths of U23 and U24.

Each deployment is the whole runtime class path that setup recorded for the changed module, with nothing left out. Within each pair every entry but the changed module's own archive is the same bytes in the same order on both sides.

| Case | Module | Tests setup executed | Landed tests transplanted onto the parent | Launch entries a side | Changed class files in the archive |
|---|---|---:|---|---:|---:|
| U21 | `core/spring-boot` | 2 | 1, which passes | 34 | 2 |
| U22 | `spring-boot-project/spring-boot` | 38 | Does not compile | 220 | 7 |
| U23 | `core/spring-boot` | 16 | 9, of which 2 fail | 34 | 2 |
| U24 | `core/spring-boot` | 96 | 50, of which 2 fail | 34 | 1 |
| U25 | `module/spring-boot-actuator` | 4 | 2, of which 1 fails | 92 | 1 |
| **Total** | | **156** | | **414** | **13** |

For U21 the pull request adds no test, and setup ran the existing `AnsiOutputTests`, which forces color and passes on both sides: no upstream test tells these two builds apart, and the rows here do. For U22 the landed test calls a method that takes no argument on the parent, so it cannot be compiled there. The five transplant failures of U23, U24 and U25 are the upstream regressions for the three changes. Of 4,366 corresponding members across the five archive pairs, 13 changed, all class files of the changed sources, and none was added or removed. The archive comparison describes the build output. It measures no branch coverage.

The plans and callers at `68d1f575a5d0` precede measurement. Each job took the archives setup had built and kept and rebuilt nothing. It compiled its caller once against the landing and used that one compiled caller on both sides. The launcher started a new JVM for each row and side with a 256 MB heap, its own temporary folder and a UTF-8 locale: Eclipse Temurin 25.0.5+8-LTS, and 17.0.21+9 for U22.

| Case | Observation job | Collected receipt SHA-256 | Requested step | Preparation | Total attempt | Peak memory |
|---|---|---|---:|---:|---:|---:|
| U21 | `20261222-020556-boot-u21-u25-diagnos-u21-680911f3` | `ad1c1180664387229bd7c54afcf50cf2418d0617a3dbdacaf1cdb61abc291751` | 2.4 s | 45.1 s | 47 s | 199 MiB |
| U22 | `20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5` | `4756df05f4e2b0a36461a8574377cfe0f5f7224218214f9c39b13fd18c8c09b5` | 9.1 s | 47.5 s | 57 s | 371 MiB |
| U23 | `20261222-020556-boot-u21-u25-diagnos-u23-d5afcd3e` | `9130495b28dbf92a88b5fcf560ea4a9701129cd0799c1e4fa85f59acb1406e86` | 6.7 s | 45.6 s | 52 s | 202 MiB |
| U24 | `20261222-020556-boot-u21-u25-diagnos-u24-e0ee4313` | `66041a47cbadc50bc5e63d4a92774fd08bbaa583208f94bd96501f35a99a5dd4` | 9.3 s | 45.4 s | 55 s | 201 MiB |
| U25 | `20261222-020556-boot-u21-u25-diagnos-u25-528d68ce` | `58a0ac2651c35535ec7143293b449de7041df2fa4510a45bf39ff10a95293dac` | 4.2 s | 46.5 s | 51 s | 224 MiB |
| **Total** | | | **31.7 s** | **230.1 s** | **262 s** | |

The three times are the receipt's `timing.requestedSteps`, `timing.preparation` and `timing.elapsed`, each measured on the runner's clock. All five jobs passed on their first attempt, and the watcher collected them in `2bdc77683238`. They started about two minutes after they were written to the queue. The job generator's estimate of 6 GiB a job was sixteen to thirty-one times the peak.

### Checks on the evidence

- **Every side against its prediction.** A script compared three readings of each of the 62 outcomes with the values registered in the plans: the collected `observations.json`, the rows of `execution.json` and the staged review. All are equal. Every row is `established` as a finite original-JVM observation, every job's fulfilment is complete, and no review lists an unexpected difference or a contradicted property.
- **The bytes that ran.** The 828 ordered launch entries of the five jobs have the names setup recorded, and 826 have its digests. The two others are U22's own archives. Their bytes differ from the digests setup recorded for that module, and the run bound them entry by entry instead: all 1,269 members of each have the digests of setup's record, and no member differs ([build differences](../../verification/projects/spring-projects/spring-boot/50303/9b00740823bf57ebd96c0c3b854625db39a89581-328c65daeaeaa3e821bf0264433fa078325d9922/runs/20261222-020556-boot-u21-u25-diagnos-u22-ae4e03c5/fresh-builds.json)). The 3.5.x build does not give the same archive bytes twice, and the 4.x builds here did. The launcher checks from each JVM's class-loading log that every named provider class came from its registered entry: Boot's classes from the pinned archive at position 0, and Spring's `Assert` and `MockEnvironment`, Jackson's `JsonMapper` and Logback's `LoggerContext` from their own archives.
- **Callers that compile on both sides.** Before registration all five callers compiled against the landing's and the parent's class paths. No caller was run on a pinned archive outside the jobs.
- **Facts of the JDK alone.** A stand-in with no Spring class, on the same Temurin 25.0.5, brought the registered thread fixture to its six states before registration: waiting, waiting with a time limit, parked, blocked on entering, waiting while another thread holds the monitor, and blocked after a notify. In each the management bean reported the state, top frame, object and owner that the rows later required.
- **The reader on its own.** `JsonPaths.java` gave the written result for 13 hand-written documents before registration, among them a repeated member name, text after the document and a value that is not JSON, which it refuses.
- **A prediction corrected before registration.** Logback 1.5.38 prints an exception without a message as its class name alone, where a first reading expected the class name followed by `: null`. The source of that release settled it, and the registered values of U24.4 and U24.6 follow the source.
- **Staging again.** The five reviews were staged a second time after the commit that added the evidence notes. U21's, U22's and U23's `review.md` and `review.json` kept their digests. U24's and U25's changed in one way, as intended: each gained its link to the notes.

### No symbolic attempt

No bounded proof was tried, and that is a judgment about cost, not a stop a checker reported. Each change here acts on something the strict checker has no model for on this route: a class initializer that reads a system property (U21), constructors chosen and called by reflection from a class name in a property (U22), a JSON writer built from nested lambdas together with Logback's event and throwable classes (U23, U24), and the JVM's own account of thread states and monitors (U25). A proof under stand-ins for those would be a proof about the stand-ins. U23 is the one case with a small finite domain worth sweeping, each of four fields null, empty or set, and this run observed five of those 81 combinations and did not sweep the rest. A reader who wants the universal claim, *the merged writer never emits an empty service object*, would need that sweep or a checked model of the writer.

### State of publication

The five reviews are staged from the collected receipts and verified, in the private cache `verification/.state/staged-reviews/`. Maintenance publishes the canonical `review.md` and `review.json` beside each plan after this line lands, and the review links above resolve then. The collected run records under each `runs/` folder are in the collector's commit `2bdc77683238` on the canonical line and join this line at the same landing. Until then the ordered report says that no published review binds the plans, which is the expected state of an unlanded private workspace.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| U21 | `7cfa086e3389f38c7a8cf4a18cf4202df63724592d4da62254c14bbbf6f534f6` | `9ae587654d35c3feeafdfbd1893668140a06b79fb2e453c36204440cbc6db1e2` |
| U22 | `79aa20ea8340aa0c41156763b39833c462443923fd7b61ec29b90cf833ec93a7` | `4f62a04888b87cfa2b455bd1dfbf6b97506bff451208633c0d3e055dbe917f19` |
| U23 | `264af57acc460e9cdead50e3b01e87ad78de9e8aa675cbfecc28e9d9fdf5b0b0` | `776fa2b94903315058ed46325d07295df7b6f0cebec87b4716e0e34550518aa5` |
| U24 | `f37aec5c704ce7cafb27c9e06d3cbc1da5f7b21ca795282b3040718a53c08eb4` | `d21a124d200d7fb323c6009a001b5ee993a0a5596ae85374c49b83680eba5c98` |
| U25 | `ca8bb8068abb36fa3d99e86c31d06ffd2874de87cfd61aabd5fa4b01dab8ca59` | `7365b4faca7d30dc9e239d4c6542b31172403739e57d539c498eeba541333bb8` |

Reopen the ordered results with the following command, once the reviews are published.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/5c49e9b4d0d4015ab8d3e61b53af04ba7b6ec777835212239d8c9a6417abf97f/24c7322884a731458d34a4774a90961968b54a8a747ec8fd85245c5a5808e96e.json
```

### What waits for the watcher or the user

- **Landing and publication.** The run's agent pushes nothing. The watcher lands this line after review, and maintenance then publishes the five reviews.
- **The two assessments.** Each preview validated against the prepared case, and each frozen request is in the private cache for the watcher to record from integration after this evidence lands, with `python3 llm-dlc/tools/review_candidates.py record FILE`.

  | Candidate | Decision | Frozen request |
  |---|---|---|
  | `RC-19e660450e` · U25.6 | Reviewed. Ambiguous, impact plausible, new on Java 19 and later and older on earlier JDKs, no upstream match. Held | `~/.cache/in-the-loop/u21-u25/confirmation/U25-RC-19e660450e/request.json` |
  | `RC-3f71ce296c` · U24.6 | Reviewed. Ambiguous, impact not demonstrated, older than the change, no upstream match. Held | `~/.cache/in-the-loop/u21-u25/confirmation/U24-RC-3f71ce296c/request.json` |

- **Nothing to file.** Neither finding is recommended as a report. If the user wants to raise U25.6 with the maintainers as a suggestion, the reproduction and the JDK's own wording are in [the notes](../../verification/projects/spring-projects/spring-boot/52509/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b-fc1dc39b342644ada72cc43f39ad7abde976ac67/evidence-notes.md). An agent files nothing.
- **Checks nobody ran.** The U25.6 history on a JDK older than 19, and the U24.6 records read by a Graylog server. Each needs its own setup and a successor assessment, outside these five comparisons.
- **Setup's profile proposal.** Setup proposed a rule for the build profile, JDK 17 for the 3.5.x line, in [`profile-proposal.json`](../../verification/setups/boot-u21-u25-diagnostics/profile-proposal.json). Only a product change promotes it.
- **Scratch.** The allocation `eace0f10ab7c2836a3f352a5a8efcd30` under `/srv/in-the-loop/proof-data/scratch/boot-u21-u25-diagnostics/` is reviewed and not released. It holds the scripts that wrote the plans, laid out the class paths for the compile check and audited the staged reviews. No evidence lives only there.

## Stopping point

Reached for all five comparisons and all 20 rows of the brief, and for the 11 rows added. Every row has the strongest result this run could justify: a finite original-JVM observation on both pinned revisions, with its control, its pins and its receipt. There are zero bounded proofs, zero checker counterexamples, zero unexpected differences and zero disagreements with the brief's predictions. Two added rows matched the prediction of a problem and each is investigated once. No row awaits a measurement retry and no prerequisite is unmet.

No result extends to later Spring Boot revisions, released archives, other JDKs, other operating systems or untested inputs. For U21 that means no Windows machine and no terminal took part. Later repairs and every other change after the five landings stay outside these comparisons.
