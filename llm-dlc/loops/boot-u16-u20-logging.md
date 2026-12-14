# Spring Boot U16–U20 · Logger ownership, levels and colour

**5 merged pull requests · 22 claims · spring-projects/spring-boot**

## Objective

Which handler, level, file or style will the next log event use? Compare root lookup with the configured state and check which state survives cleanup or a second start.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **U16** | [#50779](https://github.com/spring-projects/spring-boot/pull/50779) | Preserving an application’s JUL bridge during logging cleanup |
| **U17** | [#52826](https://github.com/spring-projects/spring-boot/pull/52826) | Read the JUL root without creating a logger |
| **U18** | [#52434](https://github.com/spring-projects/spring-boot/pull/52434) | Reconcile individual and listed Log4j2 root levels |
| **U19** | [#53029](https://github.com/spring-projects/spring-boot/pull/53029) | Retain a Unicode log path when JUL reads Boot configuration |
| **U20** | [#52228](https://github.com/spring-projects/spring-boot/pull/52228) | Keep Logback colours correct across events and restarts |

## Setup and shared fixtures

Use separate backend classpaths. Capture the original root handlers, levels, ANSI setting and system properties. Restore them even on failure. Use a fresh logger context per independent history and keep all operations on one receiver within a restart history.

Use the Gradle wrapper at each pin. Start with `jobs/profiles/spring-projects/spring-boot.json` for the build JDK and the conditional buildSrc rule. Record any toolchain or dependency mismatch before using an alternative. Where the scenario requires a particular runtime or environment, verify it inside the observation process.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

**EW-1.** U16 and U18 share the isolated Log4j2 context and root configuration. **EW-2.** U17 and U19 share the JUL state snapshot and reset. Never reset before the last observation of a history.

**EW-3 and EW-4.** Use the Logback event and context setup for U16 and U20. For U20 adapt the style output reader from `examples/638-boot-console-style-order`. U16 needs a handler identity check and U20 needs successive formatted events.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## U16 · spring-projects/spring-boot#50779 — Preserving an application’s JUL bridge during logging cleanup

Logging cleanup should leave a preinstalled application bridge in place and remove a bridge installed by the logging system itself.

**Merged [#50779](https://github.com/spring-projects/spring-boot/pull/50779)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d...b75932f259ccabfa8d2c628e82c8f0ce854fb225) · [Routing](#comparison-index)

Parent `2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d` → landed `b75932f259ccabfa8d2c628e82c8f0ce854fb225`

**Public scenario.** Start with an empty JUL root handler list and fresh `LogbackLoggingSystem` constructed with the fixture class loader. Call `SLF4JBridgeHandler.install()`, save the handler object from `Logger.getLogger("").getHandlers()`, call `beforeInitialize()` and then `cleanUp()`. Compare counts and object identities at each step.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U16.1 · Intent | Install the application bridge before Boot initializes. | One unchanged application handler before cleanup on both. Cleanup leaves no bridge → the original handler remains alone. | Boot had no reason to install a bridge on a root already managed by the application. The saved object identifies the owner. | The merge removes or replaces the existing handler, or duplicates it. |
| U16.2 · Variation | Reverse only installation order. Call `beforeInitialize()` first, then `SLF4JBridgeHandler.install()`, then clean up. | Both produce one Boot handler then two distinct handlers, followed by no bridge after cleanup. | The second installation adds another instance. Both revisions use the class-wide uninstall operation after a Boot installation. | The second install is ignored or cleanup preserves either handler. |
| U16.3 · Control | Omit the application install. | Both go from zero to one bridge after `beforeInitialize()` and back to zero after `cleanUp()`. | The logging system owns the bridge created during this lifecycle. | Suppressing cleanup unconditionally leaves the Boot bridge behind. |
| U16.4 · Challenge | Use `Log4J2LoggingSystem` with `Log4jBridgeHandler.install(false, null, true)` before `beforeInitialize()`. Keep the standard JUL log manager. | Both start cleanup with the sole application bridge. None remains → that exact handler remains. | The alternate logging backend has an independent cleanup path with the same ownership distinction. | Only the Logback path preserves the original object. |
| U16.5 · Remaining defect | After Boot installs its sole SLF4J bridge, remove that object from the root and install a fresh application bridge before cleanup. Verify there is only the replacement. | Both revisions are predicted to remove the replacement, losing the application’s sole bridge. | A record that Boot installed something earlier cannot identify the current handler. Class-wide removal still reaches a replacement Boot never installed. | Either revision retains the replacement by identity after cleanup. |

**Evidence and limits.** The PR and both logging system tests cover preinstalled bridges. Issue #33697 also discusses shutdown timing, which this history does not decide. Reverse installation and late replacement are predictions. Checking only for a bridge class after cleanup misses a substituted handler.

**Technical notes.** Use `core/spring-boot` with `jul-to-slf4j` and Logback for the first history. Isolate Log4j Core and `log4j-jul` from Logback for the alternate backend as the tests do. Serialize access to the JUL root, save handlers and levels, and restore them in a finally block. No application shutdown or child JVM is needed.

**Earlier work and fixture.** `examples/624-boot-jul-paused-context` — EW-1 and EW-3 add the identity of a bridge installed by the application or by Boot and record what survives cleanup.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/2eedeabe9ac1b70e7cbe7db012fbc1332ac9ef1d/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/LogbackLoggingSystem.java) · [LogbackLoggingSystem.java](https://github.com/spring-projects/spring-boot/blob/b75932f259ccabfa8d2c628e82c8f0ce854fb225/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/LogbackLoggingSystem.java) · [LogbackLoggingSystemTests.java](https://github.com/spring-projects/spring-boot/blob/b75932f259ccabfa8d2c628e82c8f0ce854fb225/core/spring-boot/src/test/java/org/springframework/boot/logging/logback/LogbackLoggingSystemTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/b75932f259ccabfa8d2c628e82c8f0ce854fb225/core/spring-boot/build.gradle) · [Related #33697](https://github.com/spring-projects/spring-boot/issues/33697) · [Log4J2LoggingSystem.java](https://github.com/spring-projects/spring-boot/blob/b75932f259ccabfa8d2c628e82c8f0ce854fb225/core/spring-boot/src/main/java/org/springframework/boot/logging/log4j2/Log4J2LoggingSystem.java)

**Implementation Git blobs.** `3c991980ad59991d97cc037948c2fae9acd1a598` → `b772c0885e366815a8572ff49be6ea915ab8e010`

## U17 · spring-projects/spring-boot#52826 — Read the JUL root without creating a logger

A lookup by Boot’s root name should return the actual Java Util Logging root. Looking up an unknown name should report absence and leave the registry alone.

**Merged [#52826](https://github.com/spring-projects/spring-boot/pull/52826)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/15845e127061aeb72719ea9dbbd6680a8718c809...5367599f12c19caa933e79ccaf1a6dd296219aa0) · [Routing](#comparison-index)

Parent `15845e127061aeb72719ea9dbbd6680a8718c809` → landed `5367599f12c19caa933e79ccaf1a6dd296219aa0`

**Public scenario.** Construct `JavaLoggingSystem` with the application class loader. Call `beforeInitialize()` and `initialize(new LoggingInitializationContext(null), null, null)`, then `setLogLevel(LoggingSystem.ROOT_LOGGER_NAME, LogLevel.DEBUG)`. Read `getLoggerConfiguration("ROOT")` and record `(getName(), getConfiguredLevel(), getEffectiveLevel())` or absence. Independently read the existing native root with `LogManager.getLogManager().getLogger("").getLevel()`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U17.1 · Intent | Read `ROOT` with DEBUG assigned and no literal JUL child named `ROOT`. | `(ROOT, null, DEBUG)` → `(ROOT, DEBUG, DEBUG)`. Native root is `FINE` on both. | An inheriting child can have the correct effective level. The actual root owns its assignment. | The merge still lacks a configured level or disagrees with JUL. |
| U17.2 · Variation | Change only the assigned level to `WARN`. | `(ROOT, null, WARN)` → `(ROOT, WARN, WARN)`. Native root is `WARNING` on both. | The independently inspected root now owns a different level. | Merged lookup still reports DEBUG or an inherited WARN. |
| U17.3 · Control | After assigning DEBUG, query the native empty name `""`. | Both return `(ROOT, DEBUG, DEBUG)`. | The JDK names the root with the empty string. Boot presents it as `ROOT`. | Either revision loses the assignment or exposes an empty display name. |
| U17.4 · Challenge | With root DEBUG, confirm `LogManager.getLogger("brief.absent")` on the manager instance returns null, query that name through Boot, then repeat the native lookup. | Parent returns `(brief.absent, null, DEBUG)` from Boot. Merge returns null and the native lookup remains null. | A read should preserve an absent entry. The parent invokes a creating lookup. JUL can reclaim that logger, so its later retention is not required. | The merged Boot result describes a logger or the native registry gains an entry. |

**Evidence and limits.** The linked issue reports both root aliasing and unwanted creation. The new tests assert configured and effective levels and a null result for an unknown name. The native reads extend those examples. Effective level alone cannot distinguish the real root from an inheriting child.

**Technical notes.** Use `spring-boot` with the JDK’s `java.logging` manager and Boot’s default JUL resources. Keep the namespace free of competing loggers, run cases serially and restore global logging state after cleanup. A direct logging system call exposes both results without an Actuator server.

**Earlier work and fixture.** `examples/624-boot-jul-paused-context` — Reuse JUL isolation. EW-2 also queries the root and tracks whether the lookup creates a new logger.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/15845e127061aeb72719ea9dbbd6680a8718c809/core/spring-boot/src/main/java/org/springframework/boot/logging/java/JavaLoggingSystem.java) · [JavaLoggingSystem.java](https://github.com/spring-projects/spring-boot/blob/5367599f12c19caa933e79ccaf1a6dd296219aa0/core/spring-boot/src/main/java/org/springframework/boot/logging/java/JavaLoggingSystem.java) · [JavaLoggingSystemTests.java](https://github.com/spring-projects/spring-boot/blob/5367599f12c19caa933e79ccaf1a6dd296219aa0/core/spring-boot/src/test/java/org/springframework/boot/logging/java/JavaLoggingSystemTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/5367599f12c19caa933e79ccaf1a6dd296219aa0/core/spring-boot/build.gradle) · [Related #52646](https://github.com/spring-projects/spring-boot/issues/52646)

**Implementation Git blobs.** `24892c5c5e2f15d2b849e3f46e3a56745f2f07ea` → `f35909eb5bb692038ae829019546ea0790784767`

## U18 · spring-projects/spring-boot#52434 — Reconcile individual and listed Log4j2 root levels

Callers should be able to look up the root by Boot’s public name and see its assigned level in both the individual record and the ordered list.

**Merged [#52434](https://github.com/spring-projects/spring-boot/pull/52434)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/8ae250cb6798ef6ebd18f71d14a10fd86a48080b...e0b90288665c06d4bead5624c61a32c2fa495895) · [Routing](#comparison-index)

Parent `8ae250cb6798ef6ebd18f71d14a10fd86a48080b` → landed `e0b90288665c06d4bead5624c61a32c2fa495895`

**Public scenario.** With Log4j Core available, obtain the system from `new Log4J2LoggingSystem.Factory().getLoggingSystem(loader)` and require a non-null Log4j2 provider. Call `beforeInitialize()` and `initialize(new LoggingInitializationContext(new StandardEnvironment()), null, null)` using Boot defaults. Read `getLoggerConfiguration("ROOT")`, then `getLoggerConfigurations().get(0)`. For each, record absence or `(name, configured level, effective level)`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U18.1 · Intent | Read both views with Boot’s default INFO root. | Before, the single result is null and the first listed record is `(ROOT, null, INFO)`. After, both are `(ROOT, INFO, INFO)`. | The native root owns INFO. The first listed name must identify that same record in a direct lookup. | The merge resolves only one view, loses the assignment or moves the root from first place. |
| U18.2 · Variation | Change only the root level using `setLogLevel("ROOT", LogLevel.DEBUG)` before both reads. | Before, null then `(ROOT, null, DEBUG)`. After, `(ROOT, DEBUG, DEBUG)` twice. | A successful public write supplies an independent expectation for the next read. | The merge keeps INFO in either view or reports inherited DEBUG. |
| U18.3 · Control | Assign `LogLevel.WARN` to `brief.named`. Read that name and its matching list entry. | Both return `(brief.named, WARN, WARN)` in both views. | A named logger’s explicit assignment is independent of the root alias. | A named assignment disappears from either result. |
| U18.4 · Challenge | With root INFO, create an otherwise unconfigured child via `LogManager.getLogger("brief.child")` and keep it live. Read it, change the root to DEBUG and read it again. | Both give `(brief.child, null, INFO)` followed by `(brief.child, null, DEBUG)`. | A real descendant inherits the effective setting. Only its parent owns the setting. | Either read invents a child assignment or the child fails to follow the root. |

**Evidence and limits.** The author reports a missing per-name result and an incomplete list record, and the regression tests cover those two INFO observations. The dynamic change and child readback test the distinction independently. Seeing INFO alone would miss both the alias and the ownership of the level.

**Technical notes.** Use `spring-boot` with `log4j-api` and `log4j-core`, Boot’s default Log4j2 resources and no application overrides. Keep the logger context isolated, without a literal named `ROOT` child. Clean up and stop it after each history. The provider factory avoids the package-private constructor.

**Earlier work and fixture.** `examples/624-boot-jul-paused-context` — Borrow the state cleanup pattern. EW-1 compares the individual and enumerated Log4j2 root levels.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/8ae250cb6798ef6ebd18f71d14a10fd86a48080b/core/spring-boot/src/main/java/org/springframework/boot/logging/log4j2/Log4J2LoggingSystem.java) · [Log4J2LoggingSystem.java](https://github.com/spring-projects/spring-boot/blob/e0b90288665c06d4bead5624c61a32c2fa495895/core/spring-boot/src/main/java/org/springframework/boot/logging/log4j2/Log4J2LoggingSystem.java) · [Log4J2LoggingSystemTests.java](https://github.com/spring-projects/spring-boot/blob/e0b90288665c06d4bead5624c61a32c2fa495895/core/spring-boot/src/test/java/org/springframework/boot/logging/log4j2/Log4J2LoggingSystemTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/e0b90288665c06d4bead5624c61a32c2fa495895/core/spring-boot/build.gradle)

**Implementation Git blobs.** `7fa31e361143b13182c7340f2080ec0850520246` → `0a88e62f2fdeef8326014f36cabe52cebb157251`

## U19 · spring-projects/spring-boot#53029 — Retain a Unicode log path when JUL reads Boot configuration

A path substituted for `${LOG_FILE}` should reach Java Util Logging with its original Unicode characters intact.

**Merged [#53029](https://github.com/spring-projects/spring-boot/pull/53029)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/2de84614e20717e8c007826f880d2f9763c6c67c...5c7849c175e2c5e6db1329099887422e566c5e3e) · [Routing](#comparison-index)

Parent `2de84614e20717e8c007826f880d2f9763c6c67c` → landed `5c7849c175e2c5e6db1329099887422e566c5e3e`

**Public scenario.** Use a UTF-8 JVM, an ASCII temporary root and an existing directory `café` beneath it. Set `logging.file.path` to that directory in a `MockEnvironment`. Supply an ASCII properties resource with `handlers=` and `java.util.logging.FileHandler.pattern=${LOG_FILE}` on separate lines. Create `JavaLoggingSystem` with the caller class loader, call `beforeInitialize()` and then `initialize(new LoggingInitializationContext(env), resourceUrl, LogFile.get(env))`. Read the pattern from `LogManager.getLogManager().getProperty("java.util.logging.FileHandler.pattern")`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U19.1 · Intent | Read the substituted pattern for directory `café`. | Parent uses `cafÃ©` → merge uses `café`. Both end in `/spring.log` with normalized separators. | Compare with the selected directory joined to `spring.log`. Reading UTF-8 as Latin-1 accounts for the parent's two characters in place of `é`. | The merged pattern is missing, retains a placeholder or differs from the intended path. |
| U19.2 · Variation | Change only the directory component to `日志`, creating it under the same root. | Parent returns the path decoded as Latin-1 from its UTF-8 bytes → merge preserves both characters and `/spring.log`. | Neither character belongs to Latin-1. Compare the directory component to the original Java string. | The merged pattern contains replacement characters, escaped text or a different directory. |
| U19.3 · Control | Use directory `cafe` with the same configuration. | Both produce the normalized path ending `/cafe/spring.log`. | ASCII path characters survive the properties byte encoding on both sides. | Either revision changes the path or fails to substitute. |
| U19.4 · Challenge | After reading the `café` pattern, create a default JUL `FileHandler`, publish an INFO `LogRecord` containing `probe-31`, close it and inspect the intended file. Leave the misdecoded directory absent. | Parent should fail to open the misdirected path and leave the intended file absent → merge should write `probe-31` in the requested `spring.log`. | A handler consumes the installed pattern. A direct read at the originally chosen path checks the actual destination. | The merged configuration looks correct yet no record reaches that file. |

**Evidence and limits.** The PR reports an incorrect path and a Windows JDK 25 file-writing regression. Its description mentions a Reader, while the landed code loads properties from an input stream. The ASCII template isolates substitution from resource encoding. Console output alone cannot establish the destination.

**Technical notes.** Use `core/spring-boot`, Spring Test and standard `java.logging` on JDK 21 or 25, with a UTF-8 filesystem and a clean JUL configuration. Supply an explicit resource URL string and a fresh path without JUL pattern tokens. Keep JUL tests serial, close handlers, invoke the shutdown handler and clean up logging state.

**Earlier work and fixture.** `examples/624-boot-jul-paused-context` — EW-2 replaces the appender check with a read of the configured path and keeps an exact string comparison.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/2de84614e20717e8c007826f880d2f9763c6c67c/core/spring-boot/src/main/java/org/springframework/boot/logging/java/JavaLoggingSystem.java) · [JavaLoggingSystem.java](https://github.com/spring-projects/spring-boot/blob/5c7849c175e2c5e6db1329099887422e566c5e3e/core/spring-boot/src/main/java/org/springframework/boot/logging/java/JavaLoggingSystem.java) · [JavaLoggingSystemTests.java](https://github.com/spring-projects/spring-boot/blob/5c7849c175e2c5e6db1329099887422e566c5e3e/core/spring-boot/src/test/java/org/springframework/boot/logging/java/JavaLoggingSystemTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/5c7849c175e2c5e6db1329099887422e566c5e3e/core/spring-boot/build.gradle)

**Implementation Git blobs.** `808d492c0ade908feed92768fc5bf2d1912bb388` → `743f0b06e01375f7b000e971642eeff7e9eb2a5e`

## U20 · spring-projects/spring-boot#52228 — Keep Logback colours correct across events and restarts

Parsing colour options at converter startup should preserve the style sequence, payload, reset code and per-event highlighting seen by a log consumer.

**Merged [#52228](https://github.com/spring-projects/spring-boot/pull/52228)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/43dfe6bb61d28ef0a4fae559d3984d77166b5757...4b6d48b07c615da0d0cd6a029ffc80307cda6531) · [Routing](#comparison-index)

Parent `43dfe6bb61d28ef0a4fae559d3984d77166b5757` → landed `4b6d48b07c615da0d0cd6a029ffc80307cda6531`

**Public scenario.** Enable `AnsiOutput.Enabled.ALWAYS`. Give a new Boot `ColorConverter` a Logback `LiteralConverter<ILoggingEvent>("in")` via `setChildConverter`, call `setOptionList(List.of("bold, red"))` and `start()`. Pass a `LoggingEvent` with level WARN to public `convert(event)`. Here `S(x)` denotes the complete string ESC, `[`, the parameter text `x`, `min`, ESC, `[0;39m`, with ESC one U+001B character. Snapshot the exact output before mutating the converter again.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U20.1 · Intent | Convert WARN with one option string `bold, red`. | Both return `S(1;31)`. | ANSI bold is 1 and red is 31. The option order, literal and trailing reset are observable independently. | A missing style, reversed pair, altered payload or missing reset. |
| U20.2 · Variation | Reverse only the option order to `red, bold`. | Both return `S(31;1)`. | The converter preserves the supplied token sequence, even when the final visual effect is similar. | The sequence stays `1;31` or either element vanishes. |
| U20.3 · Control | Start with an empty option list and convert WARN. | Both return `S(33)`. | Boot’s unstyled WARN highlight is yellow. | WARN has a fixed explicit style or no colour. |
| U20.4 · Challenge | Start once with the unrecognized option `unknown`. Convert WARN, ERROR and WARN successively. | Both return `[S(33), S(31), S(33)]` in order. | With no recognized style, the current event determines the highlight. A cached first colour fails on the middle event. | A repeated yellow result for ERROR or stale red on the final WARN. |
| U20.5 · Remaining defect | After the original conversion, call `stop()`, `setOptionList(List.of())`, `start()` on the same instance and convert WARN again. | `[S(1;31), S(33)]` → `[S(1;31), S(1;31)]` predicted. The second start can retain stale styles. | A fresh empty list gives yellow. Logback replaces the list, but merged startup assigns cached elements only for nonempty options. | The restarted merge matches the fresh empty control, or the parent retains the old style. |

**Evidence and limits.** The PR reports an optimization. Its tests exercise protected `transform` and specify exact ANSI strings. The public conversion sequence and restart are predictions. Logback exposes the lifecycle, although a standard pattern reload may create a new instance. Comparing stripped text or using a timing threshold would miss stale styling.

**Technical notes.** Use `spring-boot` with [managed Logback 1.5.38](https://github.com/spring-projects/spring-boot/blob/4b6d48b07c615da0d0cd6a029ffc80307cda6531/platform/spring-boot-dependencies/build.gradle). Logback’s [CompositeConverter](https://github.com/qos-ch/logback/blob/d04984a41fce42977466f45a2f076f0ee5cc4207/logback-core/src/main/java/ch/qos/logback/core/pattern/CompositeConverter.java) runs the child before transformation and [DynamicConverter](https://github.com/qos-ch/logback/blob/d04984a41fce42977466f45a2f076f0ee5cc4207/logback-core/src/main/java/ch/qos/logback/core/pattern/DynamicConverter.java) exposes the restart calls. Restore the global ANSI setting after each history.

**Earlier work and fixture.** `examples/638-boot-console-style-order` — EW-3 and EW-4 add successive events and a second start of the same converter. Keep complete escape sequences in the comparison.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/43dfe6bb61d28ef0a4fae559d3984d77166b5757/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/ColorConverter.java) · [ColorConverter.java](https://github.com/spring-projects/spring-boot/blob/4b6d48b07c615da0d0cd6a029ffc80307cda6531/core/spring-boot/src/main/java/org/springframework/boot/logging/logback/ColorConverter.java) · [ColorConverterTests.java](https://github.com/spring-projects/spring-boot/blob/4b6d48b07c615da0d0cd6a029ffc80307cda6531/core/spring-boot/src/test/java/org/springframework/boot/logging/logback/ColorConverterTests.java) · [core/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/4b6d48b07c615da0d0cd6a029ffc80307cda6531/core/spring-boot/build.gradle)

**Implementation Git blobs.** `12d489a408633fc52c7eadcf581d2fd4add1d2d8` → `b311859f2fc29c34436d776db9199a5721c6acdb`

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| U16 | `subject-af0190bfc1b8` | 4 | `f2e88219fc031ea7997f58eb6a12f871bcbddde1eaa24bc4cb32eeeebc7ba462` |
| U17 | `subject-af0190bfc1b8` | 2 | `a1fe6e2b6610a802816a1f697e38f60144ce7aa376ed9475cc6fc16e71375fd3` |
| U18 | `subject-af0190bfc1b8` | 2 | `20040d578017ba3612b4b5d017f9b261fdd754f03cc0bcad178c38b72753f724` |
| U19 | `subject-af0190bfc1b8` | 2 | `ac672e447c3b885a6879c44330decf6e9907dd6d281a67b07438346cea523012` |
| U20 | `subject-af0190bfc1b8` | 2 | `acee0d70a25b43574800fab9e8f3f4cb7255f82e91d2549078392a0a10dc2c3d` |

## Stopping point

Account for all five comparisons and all 22 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
