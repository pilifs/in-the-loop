# Spring Boot U21–U25 · Console and diagnostic output

**5 merged pull requests · 20 claims · spring-projects/spring-boot**

## Objective

Check what a terminal user or a consumer of structured logs and thread dumps can read. Distinguish a missing field, a field with a null value, an empty container and a value under the wrong name.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **U21** | [#49571](https://github.com/spring-projects/spring-boot/pull/49571) | Detect ANSI color on the two newly recognized Windows names |
| **U22** | [#50303](https://github.com/spring-projects/spring-boot/pull/50303) | Read application settings inside a structured log printer |
| **U23** | [#52495](https://github.com/spring-projects/spring-boot/pull/52495) | Omit empty ECS service objects while preserving named nodes |
| **U24** | [#52507](https://github.com/spring-projects/spring-boot/pull/52507) | Encode a missing Logback message as GELF text |
| **U25** | [#52509](https://github.com/spring-projects/spring-boot/pull/52509) | Distinguish monitor waits from parking in Actuator text dumps |

## Setup and shared fixtures

Isolate global console detection and restore system properties. Keep a raw event and the formatted output together. Use an independent JSON reader for structured records. For the dump, identify the selected thread by ID and capture its state before checking the line of text.

Use the Gradle wrapper at each pin. Start with `jobs/profiles/spring-projects/spring-boot.json` for the build JDK and the conditional buildSrc rule. Record any toolchain or dependency mismatch before using an alternative. Where the scenario requires a particular runtime or environment, verify it inside the observation process.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

Use fixed values for fields unrelated to a claim. Compare parsed paths for U23 and U24. Preserve the distinction between absent and null fields. Valid JSON alone cannot establish the expected schema.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## U21 · spring-projects/spring-boot#49571 — Detect ANSI color on the two newly recognized Windows names

With a console available, automatic detection should produce color for `Windows 11` and `Windows Server 2025`.

**Merged [#49571](https://github.com/spring-projects/spring-boot/pull/49571)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/27b4a3fc343952530e099344d41baaf57484d1b2...194250375f4086c3b315ecacd7e843ee29091d78) · [Routing](#comparison-index)

Parent `27b4a3fc343952530e099344d41baaf57484d1b2` → landed `194250375f4086c3b315ecacd7e843ee29091d78`

**Public scenario.** For each input set `os.name` before initializing an isolated copy of Boot’s ANSI classes. In that copy call `AnsiOutput.setEnabled(Enabled.DETECT)`, `setConsoleAvailable(true)` then `AnsiOutput.toString(AnsiColor.RED, "ok")`. Compare the returned characters exactly. The colored result is `\u001b[31mok\u001b[0;39m` where each `\u001b` is one escape character.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U21.1 · Intent | Use `os.name=Windows 11`. | Plain `ok` → the exact colored result. | The PR identifies the new client OS. Red is code `31` and the existing encoding example ends with reset `0;39`. | The merge still emits plain text, chooses a different color or omits the trailing reset. |
| U21.2 · Variation | Change only `os.name` to `Windows Server 2025`. | Plain `ok` → the same colored result. | The second explicitly recognized name must yield the same rendering for the same console input. | Only the desktop name produces color on the merge. |
| U21.3 · Control | Use `os.name=Windows 10`. | Both return exactly `ok`. | This name lies outside the two cases selected by the landed change. | Either revision adds an escape sequence or loses the payload. |
| U21.4 · Challenge | Keep `Windows 11` but mark the console unavailable before first detection. Render in `DETECT`, then `ALWAYS`, then `NEVER`. | Both produce plain, colored, plain in that order. | Console absence suppresses automatic styling. Explicit modes independently supply reference strings for enabled and disabled output. | An OS match overrides the unavailable console, or a cached decision overrides a later explicit mode. |

**Evidence and limits.** The existing `AnsiOutputTests` forces `ALWAYS` and verifies rendering. The PR adds no detection test. The exact spellings come from the merged source and make no prediction for later Windows versions or physical terminal capabilities. Forcing color alone bypasses detection.

**Technical notes.** Use `core/spring-boot`. Run serially, save and restore `os.name` in `finally`, and load the probe plus Boot ANSI classes afresh in an isolated class loader per row. Both the OS name and the detection result are cached. No terminal or child process is needed.

**Earlier work and fixture.** `examples/638-boot-console-style-order` — Reuse the exact colour string check. Replace forced colour with automatic detection and control the operating system name.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/27b4a3fc343952530e099344d41baaf57484d1b2/core/spring-boot/src/main/java/org/springframework/boot/ansi/AnsiOutput.java) · [AnsiOutput.java](https://github.com/spring-projects/spring-boot/blob/194250375f4086c3b315ecacd7e843ee29091d78/core/spring-boot/src/main/java/org/springframework/boot/ansi/AnsiOutput.java) · [AnsiOutputTests.java](https://github.com/spring-projects/spring-boot/blob/194250375f4086c3b315ecacd7e843ee29091d78/core/spring-boot/src/test/java/org/springframework/boot/ansi/AnsiOutputTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/194250375f4086c3b315ecacd7e843ee29091d78/core/spring-boot/build.gradle)

**Implementation Git blobs.** `22f7afffd107fe7a73651fd256ae9b2d34d656a0` → `c0d9f272f0b0e239ce2ebff65fb5e8772efbb176`

## U22 · spring-projects/spring-boot#50303 — Read application settings inside a structured log printer

A custom stack trace printer can receive the formatter factory’s `Environment` alongside the standard printer.

**Merged [#50303](https://github.com/spring-projects/spring-boot/pull/50303)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/9b00740823bf57ebd96c0c3b854625db39a89581...328c65daeaeaa3e821bf0264433fa078325d9922) · [Routing](#comparison-index)

Parent `9b00740823bf57ebd96c0c3b854625db39a89581` → landed `328c65daeaeaa3e821bf0264433fa078325d9922`

**Public scenario.** In a `MockEnvironment`, set `logging.structured.json.stacktrace.printer` to the binary name of a public `StackTracePrinter` with one constructor taking `StandardStackTracePrinter` and `Environment`. Require both arguments and have `printStackTrace` append `env.getRequiredProperty("demo.tag")`, `/` and the exception message. Create `new StructuredLogFormatterFactory<>(String.class, env, null, formats -> {})`. Call `get` with the binary name of a public `StructuredLogFormatter<String>` whose sole constructor accepts `StackTracePrinter` and whose `format(s)` returns `printer.printStackTraceToString(new IllegalStateException(s))`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U22.1 · Intent | Set `demo.tag=east`, obtain the formatter and format `hold`. | `get` fails with `IllegalArgumentException` for an unsatisfied constructor → the returned formatter emits `east/hold`. | Only the factory’s environment contains `east`. The printer defines the exact string for that event. | The merge cannot construct the formatter, passes null or prints another tag. |
| U22.2 · Variation | Change only `demo.tag` to `west` in a fresh fixture. | The same construction failure → `west/hold`. | The event is identical. The environment supplies the only changing part. | The first tag survives or the message changes on the merge. |
| U22.3 · Control | Select a printer requiring only `StandardStackTracePrinter`, checking it is non-null and printing `plain/` plus the message. | Both emit `plain/hold`. | This constructor needs the already supported standard delegate alone. | The old extension point stops resolving or a default stack trace replaces the chosen output. |
| U22.4 · Challenge | Keep the `east` formatter while creating a `west` formatter. Format `hold` through the first, second and first again. | Neither factory can supply that formatter before. On the merge read `east/hold`, `west/hold`, `east/hold` in order. | The two printer instances read separate environments and retain their own caller’s scope. | Creating the second formatter changes the first one’s output or both print the same tag. |

**Evidence and limits.** The upstream test passes an environment to the internal printer factory for a custom line separator. The public factory path and its pre-merge failure are predictions from constructor resolution. Checking a printer’s class alone misses incorrect environment selection.

**Technical notes.** Use the 3.5.x `spring-boot` logging classes with Spring Test for `MockEnvironment`. Make both fixture classes loadable by name and use a concrete `String` type parameter. The public factory binds the JSON properties and resolves printer arguments, so no logging backend is needed.

**Earlier work and fixture.** `examples/626-boot-ecs-nonfinite-values` — Reuse the formatted event boundary. Add a printer constructed with an environment and record the injected value.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/9b00740823bf57ebd96c0c3b854625db39a89581/spring-boot-project/spring-boot/src/main/java/org/springframework/boot/logging/structured/StructuredLoggingJsonProperties.java) · [StructuredLoggingJsonProperties.java](https://github.com/spring-projects/spring-boot/blob/328c65daeaeaa3e821bf0264433fa078325d9922/spring-boot-project/spring-boot/src/main/java/org/springframework/boot/logging/structured/StructuredLoggingJsonProperties.java) · [StructuredLoggingJsonPropertiesTests.java](https://github.com/spring-projects/spring-boot/blob/328c65daeaeaa3e821bf0264433fa078325d9922/spring-boot-project/spring-boot/src/test/java/org/springframework/boot/logging/structured/StructuredLoggingJsonPropertiesTests.java) · [spring-boot-project/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/328c65daeaeaa3e821bf0264433fa078325d9922/spring-boot-project/spring-boot/build.gradle) · [StructuredLogFormatterFactory.java](https://github.com/spring-projects/spring-boot/blob/328c65daeaeaa3e821bf0264433fa078325d9922/spring-boot-project/spring-boot/src/main/java/org/springframework/boot/logging/structured/StructuredLogFormatterFactory.java)

**Implementation Git blobs.** `87380ccfb7edc7c26d0b03a45cf27eb4c5a64c8d` → `5cef73c8f975c3194ebea4c78f293eabb4385595`

## U23 · spring-projects/spring-boot#52495 — Omit empty ECS service objects while preserving named nodes

Structured ECS output should omit `service.node` without a node name and omit the entire `service` member when all service fields are empty.

**Merged [#52495](https://github.com/spring-projects/spring-boot/pull/52495)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/85031779a747cdd95626cddf8375319835fc926b...b7f4c7d4e08cdd4a7b76b7e1f295f24afbebcb3c) · [Routing](#comparison-index)

Parent `85031779a747cdd95626cddf8375319835fc926b` → landed `b7f4c7d4e08cdd4a7b76b7e1f295f24afbebcb3c`

**Public scenario.** Build `ElasticCommonSchemaProperties p` from its nested `Service(name, version, environment, nodeName)` record. Create `JsonWriter<ElasticCommonSchemaProperties> writer = JsonWriter.of(p::jsonMembers)` for each fixture, call `writer.writeToString(p)` and inspect JSON tokens with an independent reader. Distinguish missing paths from JSON null and empty objects, and retain the emitted field sequence.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U23.1 · Intent | Write `Service("cart", null, null, null)`. | Parent emits `service.name` equal to `cart` followed by an empty `service.node` → merge emits only `service.name` under `service`. | The supplied name is the only nonempty value. An object with no node name carries no node detail. | The merge emits a null or empty node, or loses `cart`. |
| U23.2 · Variation | Change only the service name from `cart` to null. | Parent writes `service` containing only an empty `node` → merge writes the empty root object `{}`. | No supplied service field remains. The reader can check the root member count independently. | The merge retains a `service` key in any form. |
| U23.3 · Control | Populate all four fields with `cart`, `2`, `test`, `west`. | Both write `service` members in order `name`, `version`, `environment`, `node` with the first three strings unchanged and `node.name` equal to `west`. | The existing full-output regression fixes the nesting and writer sequence. Nonempty strings provide the value oracle. | Any value disappears, moves to a different path or appears in a different emitted order. |
| U23.4 · Challenge | Bind only `logging.structured.ecs.service.node-name=west` via `ElasticCommonSchemaProperties.get(environment)`, then serialize the result. | Both emit only `service.node.name` with string `west`, retaining both containing objects. | A node alone is meaningful service data. Property binding and serialization must agree on the nested path. | The merge drops a node-only service, flattens the path or adds an unset service name. |

**Evidence and limits.** The PR reports the empty structures and adds exact-output tests for absent node and absent service. The node-only binding history extends those tests. Checking the text for `cart` could leave an empty object undetected.

**Technical notes.** Use `core/spring-boot`, its public `org.springframework.boot.json.JsonWriter` and a separate JSON parser. For binding, use an otherwise empty Spring `MockEnvironment` so `spring.application.name` and `spring.application.version` cannot supply defaults.

**Earlier work and fixture.** `examples/626-boot-ecs-nonfinite-values` — Retain the independent ECS reader. Inspect the service and node objects, including key presence.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/85031779a747cdd95626cddf8375319835fc926b/core/spring-boot/src/main/java/org/springframework/boot/logging/structured/ElasticCommonSchemaProperties.java) · [ElasticCommonSchemaProperties.java](https://github.com/spring-projects/spring-boot/blob/b7f4c7d4e08cdd4a7b76b7e1f295f24afbebcb3c/core/spring-boot/src/main/java/org/springframework/boot/logging/structured/ElasticCommonSchemaProperties.java) · [ElasticCommonSchemaPropertiesTests.java](https://github.com/spring-projects/spring-boot/blob/b7f4c7d4e08cdd4a7b76b7e1f295f24afbebcb3c/core/spring-boot/src/test/java/org/springframework/boot/logging/structured/ElasticCommonSchemaPropertiesTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/b7f4c7d4e08cdd4a7b76b7e1f295f24afbebcb3c/core/spring-boot/build.gradle)

**Implementation Git blobs.** `ea033b2cff0a486a36375bc56ee6293d56a9b1e9` → `6191481c6b02dd6416c2ef83afbe47899bbd7e0c`

## U24 · spring-projects/spring-boot#52507 — Encode a missing Logback message as GELF text

A Logback event whose formatted message is null should carry the same nonempty GELF `short_message` placeholder as a blank message.

**Merged [#52507](https://github.com/spring-projects/spring-boot/pull/52507)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/ada21161199a13bab8044c4898915f6f08af1ddc...0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7) · [Routing](#comparison-index)

Parent `ada21161199a13bab8044c4898915f6f08af1ddc` → landed `0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7`

**Public scenario.** In a fresh Logback `LoggerContext`, call `putObject(Environment.class.getName(), env)` with a Spring environment naming `spring.application.name=cart`. Set this context on Boot’s `StructuredLogEncoder`, select `setFormat("gelf")` and start it. For each call create a `LoggingEvent` with a fixed instant, level `INFO`, thread `main`, logger `example.Cart`, an empty MDC map and the specified message. Verify `getFormattedMessage()` before `encode(event)`, parse the UTF-8 output independently, then stop the encoder and context.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U24.1 · Intent | Encode an event with a null formatted message and no exception. | Parent emits a present `short_message` with JSON null → merge emits the string `(blank)`. | The PR records Graylog rejecting null. The existing blank-text policy supplies a specific nonempty fallback. | The merged key is absent, null, empty or a string other than `(blank)`. |
| U24.2 · Variation | Change only the message from null to one space. | Both serialize `short_message` as `(blank)`. | Whitespace contains no message text and already qualifies for the fallback. | Either keeps a space or emits a null field. |
| U24.3 · Control | Set the message to the literal four-character string `null`. | Both preserve the JSON string `null` as text. | A user-provided string has content even if its spelling resembles a JSON token. | Either substitutes `(blank)` or writes a JSON null value. |
| U24.4 · Challenge | Keep the null message and attach a `ThrowableProxy` for a message-less `RuntimeException`. | Parent emits null → merge emits `(blank)` for `short_message`. Both retain `_error_type` equal to `java.lang.RuntimeException` and a stack trace in `full_message`. | Exception metadata is independent of whether the caller supplied text. The throwable class gives the trace a known marker. | The merge loses the error type or trace, or emits a null short message only with an exception. |

**Evidence and limits.** The PR reports a rejected null field and successful decoding after the fix. The regression reaches the formatter with null, empty and whitespace values and with a throwable. The public encoder and the literal `null` control remain predictions. Valid JSON by itself cannot distinguish these cases.

**Technical notes.** Use `core/spring-boot` with its managed `ch.qos.logback:logback-classic` and Boot’s `org.springframework.boot.logging.logback.StructuredLogEncoder`. Keep the context local, set `LoggingEvent.setMDCPropertyMap` explicitly and inspect JSON types without running Graylog. Log4j2 formats the null input differently.

**Earlier work and fixture.** `examples/626-boot-ecs-nonfinite-values` — Keep the event capture and JSON reader. Switch the formatter to GELF and record the JSON type of the message.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/ada21161199a13bab8044c4898915f6f08af1ddc/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/GraylogExtendedLogFormatStructuredLogFormatter.java) · [GraylogExtendedLogFormatStructuredLogFormatter.java](https://github.com/spring-projects/spring-boot/blob/0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/GraylogExtendedLogFormatStructuredLogFormatter.java) · [GraylogExtendedLogFormatStructuredLogFormatterTests.java](https://github.com/spring-projects/spring-boot/blob/0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/core/spring-boot/src/test/java/org/springframework/boot/logging/logback/GraylogExtendedLogFormatStructuredLogFormatterTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/core/spring-boot/build.gradle) · [StructuredLogEncoder.java](https://github.com/spring-projects/spring-boot/blob/0b8c2a7ef227e008fdc3dc397f8987bf4c90f5f7/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/StructuredLogEncoder.java)

**Implementation Git blobs.** `a09410cbf1091389eb26f8e358c1ccf056c98c4e` → `819e5e7b85019f57bde9d340e3b0909ee13a401e`

## U25 · spring-projects/spring-boot#52509 — Distinguish monitor waits from parking in Actuator text dumps

A thread in `Object.wait()` should be reported as waiting on its monitor when the JDK exposes `Object.wait0` as its top frame.

**Merged [#52509](https://github.com/spring-projects/spring-boot/pull/52509)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b...fc1dc39b342644ada72cc43f39ad7abde976ac67) · [Routing](#comparison-index)

Parent `5ee8f7edb16522881c9b37ae06bdda3d7ddd173b` → landed `fc1dc39b342644ada72cc43f39ad7abde976ac67`

**Public scenario.** On OpenJDK 25 start a uniquely named platform thread that loops in a synchronized block on a plain `Object` and calls `wait(0L)` until released. Use a bounded `ThreadMXBean` check for the worker ID, `WAITING`, the monitor identity and `java.lang.Object.wait0` on top. Call `new ThreadDumpEndpoint().textThreadDump()` and inspect only the block identified by that name and ID, from state through top frame to its following lock line. Release and join in cleanup. If the expected frame is absent within the deadline, report an unmet fixture condition and include the observed frame.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U25.1 · Intent | Read the lock line below the worker's `Object.wait0` frame. | Parent says `parking to wait for` → merge says `waiting on`, followed by the monitor's hexadecimal identity and `java.lang.Object`. | The worker explicitly entered a monitor wait. Compare with `Integer.toHexString(System.identityHashCode(monitor))` and the independent management snapshot. | The merged block retains the park label, misses the line or names another object. |
| U25.2 · Variation | Change only the `wait` timeout from 0 to 60,000 milliseconds. Require `TIMED_WAITING` with the same top method before sampling. | Parent still says `parking to wait for` → merge reports `waiting on` for this monitor immediately below the frame. | A timeout changes the thread state while the wait still releases the same monitor. | The merge fixes only indefinite waits or prints the wrong state. |
| U25.3 · Control | Use `LockSupport.park(blocker)` with a plain object and verify the worker has no lock owner and the expected blocker. Unpark during cleanup. | Both describe `parking to wait for` with the blocker's identity. | A parked worker really is waiting via `LockSupport`. Its blocker is supplied by the caller. | Either calls this an object monitor wait or reports another blocker. |
| U25.4 · Challenge | While the original wait is stable, match the text against `threadDump().getThreads()` by ID on the same endpoint. | Both structured snapshots show `WAITING`, `Object.wait0` and the same `LockInfo` identity. Only the merged text should describe this as a monitor wait. | The structured endpoint exposes JVM `ThreadInfo` independently of text formatting. | The text uses a different identity, or structured data for the stable worker loses the monitor. |

**Evidence and limits.** The PR reports the misleading label on Java 25 and contrasts it with `jstack`. The tightened regression checks for a monitor wait line. Timed waits and correlation across endpoints remain predictions. Searching the whole dump for `waiting on` could match another thread.

**Technical notes.** Use `module/spring-boot-actuator` and `java.management` on a runtime supporting monitor and synchronizer dumps. Call the endpoint directly. A JDK that reports `Object.wait` already takes the working branch. Retry samples only while establishing a stable state, with a bounded deadline and no assumptions about thread enumeration order.

**Earlier work and fixture.** No prior thread dump fixture matched. Capture a worker with a known monitor and verify the top frame before interpreting the line.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/5ee8f7edb16522881c9b37ae06bdda3d7ddd173b/module/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/management/PlainTextThreadDumpFormatter.java) · [PlainTextThreadDumpFormatter.java](https://github.com/spring-projects/spring-boot/blob/fc1dc39b342644ada72cc43f39ad7abde976ac67/module/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/management/PlainTextThreadDumpFormatter.java) · [ThreadDumpEndpointTests.java](https://github.com/spring-projects/spring-boot/blob/fc1dc39b342644ada72cc43f39ad7abde976ac67/module/spring-boot-actuator/src/test/java/org/springframework/boot/actuate/management/ThreadDumpEndpointTests.java) · [module/spring-boot-actuator/build.gradle](https://github.com/spring-projects/spring-boot/blob/fc1dc39b342644ada72cc43f39ad7abde976ac67/module/spring-boot-actuator/build.gradle) · [ThreadDumpEndpoint.java](https://github.com/spring-projects/spring-boot/blob/fc1dc39b342644ada72cc43f39ad7abde976ac67/module/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/management/ThreadDumpEndpoint.java)

**Implementation Git blobs.** `71e0baec5a273063340fd18112170b45afe4e4f7` → `c1f77337bdeb712a80f338a13fa7883f3b5db59b`

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| U21 | `subject-af0190bfc1b8` | 1 | `2c117a226b49001028c9aada544daaee5d65f77aeaadd0b8807ea2ffb6a9be4b` |
| U22 | `subject-af0190bfc1b8` | 3 | `319edb7083ec763e9c3d65e0af3fc7e2c3d0b32fd1ea4614994a540cf30d4adf` |
| U23 | `subject-af0190bfc1b8` | 2 | `8f49900606279ca89b67c5053714da53cd68fee25f16b234ff2593d2927e7347` |
| U24 | `subject-af0190bfc1b8` | 3 | `58cb5de9570ebc625449108082d99f39705a37f1889f51aa9951fe6809c9238a` |
| U25 | `subject-af0190bfc1b8` | 2 | `8968c11995c6e49cda85bdf669f26622a85a225c0b301eb4334dda7ed17785e5` |

## Stopping point

Account for all five comparisons and all 20 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
