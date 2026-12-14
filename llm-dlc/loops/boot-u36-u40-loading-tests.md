# Spring Boot U36–U40 · Class loading, DevTools and test contexts

**5 merged pull requests · 21 claims · spring-projects/spring-boot**

## Objective

Check how class names, the visible web stack, removed files and test annotations change what a caller can load or query. Keep failures during test wiring separate from failures during application startup.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **U36** | [#52284](https://github.com/spring-projects/spring-boot/pull/52284) | Load package metadata and recover runtime package annotations |
| **U37** | [#51708](https://github.com/spring-projects/spring-boot/pull/51708) | Showing the DevTools logging hint for reactive applications |
| **U38** | [#51841](https://github.com/spring-projects/spring-boot/pull/51841) | Avoiding repeated resource lookups during DevTools deletion filtering |
| **U39** | [#51489](https://github.com/spring-projects/spring-boot/pull/51489) | Combining test slice exclusions from a subclass and its base |
| **U40** | [#50456](https://github.com/spring-projects/spring-boot/pull/50456) | Distinguish a missing context supplier from startup failure |

## Setup and shared fixtures

Separate the caller class loader from the fixture loader. Record resource names, class visibility and actual loaded types. Dispose of each context and class loader after use. Keep optional web libraries off the parent classpath when checking whether they are visible.

Use the Gradle wrapper at each pin. Start with `jobs/profiles/spring-projects/spring-boot.json` for the build JDK and the conditional buildSrc rule. Record any toolchain or dependency mismatch before using an alternative. Where the scenario requires a particular runtime or environment, verify it inside the observation process.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

Record what the fixture class loader can see before invoking Boot. Use a fresh test configuration for each variation. For the deletion history retain the first resource and count actual existence checks separately from the final resources.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## U36 · spring-projects/spring-boot#52284 — Load package metadata and recover runtime package annotations

Boot’s JAR class loader should accept JVM binary names such as `package-info`, whose hyphen makes them invalid Java source identifiers.

**Merged [#52284](https://github.com/spring-projects/spring-boot/pull/52284)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/6d94aa43a2289d117055aed5fd4ee70a46eaf052...1434d2112bb979f6464e283d7a17ab728bf40ce4) · [Routing](#comparison-index)

Parent `6d94aa43a2289d117055aed5fd4ee70a46eaf052` → landed `1434d2112bb979f6464e283d7a17ab728bf40ce4`

**Public scenario.** Compile `demo.Marker` and a `demo/package-info.java` declaring `@Deprecated(since="probe") package demo;` into one small JAR. Keep it off the test class path. Use an empty concrete subclass of `JarUrlClassLoader` constructed with the JAR’s single file URL and `ClassLoader.getPlatformClassLoader()` as parent. Check the fixture first with an ordinary `URLClassLoader` using the same parent. Use a fresh loader for each history and close it afterward.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U36.1 · Intent | Call `loadClass("demo.package-info")` and inspect the returned binary name and defining loader. | Parent throws `ClassNotFoundException` → merge returns `demo.package-info` defined by this loader. | The annotated package declaration produces a class file that the independent JDK loader can load. The hyphen is valid in this binary name. | The merge rejects the class or obtains it from a different loader. |
| U36.2 · Variation | Change only the binary name to `demo.Marker`. | Both return the fixture's `demo.Marker` defined by the requested loader. | This ordinary Java identifier and its class file exercise the same delegation and JAR lookup. | Either cannot load the ordinary class or delegates it to the parent. |
| U36.3 · Control | Request `demo.Missing`, which is absent from the JAR and the parent. | Both throw `ClassNotFoundException`. | The independently checked archive has no such class. | Either returns a class or reports an unrelated failure. |
| U36.4 · Challenge | Without first loading package metadata explicitly, load `demo.Marker`, then call `getPackage().getAnnotation(Deprecated.class)` and read `since()` if present. | Parent returns null for the annotation → merge returns the runtime annotation with `since()` equal to `probe`. | The annotation was placed on the package. Compare with reflection through the independent JDK loader. A separate loader avoids cached annotation state. | The merge loads `package-info` explicitly but reflection through the ordinary class still loses the annotation. |

**Evidence and limits.** The landed test exercises the internal name predicate. Related PR #52283 reports package annotation loss. The public class load and reflection history are predictions. Finding `demo/package-info.class` as a resource would leave class loading and reflective access untested.

**Technical notes.** Use `loader/spring-boot-loader` and the JDK compiler and JAR APIs. Ensure compilation emitted `demo/package-info.class` and finish writing the archive before opening it. This tests the shared name check through a file URL. Nested-archive transport and executable application launch are outside this claim.

**Earlier work and fixture.** `examples/631-boot-nested-package-version` — Reuse a packaged class and its isolated loader. Replace the version read with a runtime annotation lookup on the package.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/6d94aa43a2289d117055aed5fd4ee70a46eaf052/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/net/protocol/jar/JarUrlClassLoader.java) · [JarUrlClassLoader.java](https://github.com/spring-projects/spring-boot/blob/1434d2112bb979f6464e283d7a17ab728bf40ce4/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/net/protocol/jar/JarUrlClassLoader.java) · [LoadableNamesTests.java](https://github.com/spring-projects/spring-boot/blob/1434d2112bb979f6464e283d7a17ab728bf40ce4/loader/spring-boot-loader/src/test/java/org/springframework/boot/loader/net/protocol/jar/LoadableNamesTests.java) · [loader/spring-boot-loader/build.gradle](https://github.com/spring-projects/spring-boot/blob/1434d2112bb979f6464e283d7a17ab728bf40ce4/loader/spring-boot-loader/build.gradle) · [LoadableNames.java](https://github.com/spring-projects/spring-boot/blob/1434d2112bb979f6464e283d7a17ab728bf40ce4/loader/spring-boot-loader/src/main/java/org/springframework/boot/loader/net/protocol/jar/LoadableNames.java) · [Related #52283](https://github.com/spring-projects/spring-boot/issues/52283)

**Implementation Git blobs.** `0aad597470b67aac455c4d89cb4fdcd20ecd1d8b` → `a58d38b9062489b08b36168e52f99d43443a2591`

## U37 · spring-projects/spring-boot#51708 — Showing the DevTools logging hint for reactive applications

DevTools should suggest web logging for a local reactive environment that has no explicit web log level. The suggestion should leave the effective log level untouched.

**Merged [#51708](https://github.com/spring-projects/spring-boot/pull/51708)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/96f5c74b03045d83367d09908f1194c30bd4af4e...252dce0361dd91c6283181150377189017dd420f) · [Routing](#comparison-index)

Parent `96f5c74b03045d83367d09908f1194c30bd4af4e` → landed `252dce0361dd91c6283181150377189017dd420f`

**Public scenario.** Use a fresh `StandardReactiveWebEnvironment` with no `remoteUrl` source and no `logging.level.web` property. Set `spring.devtools.add-properties=false` to isolate the message. On a plain thread call `new DevToolsPropertyDefaultsPostProcessor().postProcessEnvironment(env, app)` with `new SpringApplication()` and join it. Deliver an `ApplicationPreparedEvent` to the DevTools log listener, capture INFO messages for this processor, then read `env.getProperty("logging.level.web")`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U37.1 · Intent | Run once for the unconfigured local reactive environment. | Zero hints → exactly one hint recommending `DEBUG` for `logging.level.web`. The property stays absent on both. | A reactive environment is a web environment. A logging recommendation has no authority to change the level. | The merge stays silent after replay, repeats the hint or sets the level itself. |
| U37.2 · Variation | Change only the environment type to `StandardServletEnvironment`. | Both give one identical hint and leave the property unset. | The established servlet case is the reference for format and delivery. | Servlet output vanishes, differs from the merged reactive recommendation or changes the level. |
| U37.3 · Control | Use a plain `StandardEnvironment` with the original properties. | Both yield no web logging hint and no web log level. | No web environment contract is present. | A revision offers web logging advice to this non-web caller. |
| U37.4 · Challenge | Add a highest-priority property source with `logging.level.web=WARN` to the original reactive input. | Both suppress the hint and still resolve `WARN` after processing. | The advice is conditional on absence. Any explicit level satisfies that condition’s converse, even one unlike the suggested value. | Advice appears despite `WARN`, or reading the level gives `DEBUG`. |

**Evidence and limits.** The PR identifies a stale reactive interface name. The tests cover reactive, servlet, non-web and configured environments and explicitly replay the deferred logger. Delivery through the registered listener and a non-DEBUG override are proposed checks. Silence before replay proves little.

**Technical notes.** Use `module/spring-boot-devtools` with Boot’s `org.springframework.boot.web.context.reactive.StandardReactiveWebEnvironment`, Spring Web for the servlet case and an INFO-capable backend. Keep DevTools’ `META-INF/spring.factories`. Select `DevToolsLogFactory$Listener` from `app.getListeners()` and invoke its `ApplicationListener` method with a prepared event carrying a fresh `GenericApplicationContext`. Capture from before processing through replay. A plain worker avoids the test runner stack that disables DevTools.

**Earlier work and fixture.** `examples/603-boot-webflux-milestone-codecs` — Use the reactive-only classpath as a starting point. Capture the hint during environment processing before server startup.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/96f5c74b03045d83367d09908f1194c30bd4af4e/module/spring-boot-devtools/src/main/java/org/springframework/boot/devtools/env/DevToolsPropertyDefaultsPostProcessor.java) · [DevToolsPropertyDefaultsPostProcessor.java](https://github.com/spring-projects/spring-boot/blob/252dce0361dd91c6283181150377189017dd420f/module/spring-boot-devtools/src/main/java/org/springframework/boot/devtools/env/DevToolsPropertyDefaultsPostProcessor.java) · [DevToolsPropertyDefaultsPostProcessorTests.java](https://github.com/spring-projects/spring-boot/blob/252dce0361dd91c6283181150377189017dd420f/module/spring-boot-devtools/src/test/java/org/springframework/boot/devtools/env/DevToolsPropertyDefaultsPostProcessorTests.java) · [module/spring-boot-devtools/build.gradle](https://github.com/spring-projects/spring-boot/blob/252dce0361dd91c6283181150377189017dd420f/module/spring-boot-devtools/build.gradle)

**Implementation Git blobs.** `8f4d3e949c7a224afb557c17d57b4c4c03ea1583` → `4e2927bc820d7b18c6a05009b53ace02c49ccbba`

## U38 · spring-projects/spring-boot#51841 — Avoiding repeated resource lookups during DevTools deletion filtering

Each existing resource should need at most one existence check and one URI lookup per resolution while preserving the effect of deletions across source directories.

**Merged [#51841](https://github.com/spring-projects/spring-boot/pull/51841)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/76cc14590082c0badd0d74bf921ea5b0499266c7...f4fb05920474541c58b66d92dc57c6b067d4ba96) · [Routing](#comparison-index)

Parent `76cc14590082c0badd0d74bf921ea5b0499266c7` → landed `f4fb05920474541c58b66d92dc57c6b067d4ba96`

**Public scenario.** Set a recording `ResourceLoader` on a root `GenericApplicationContext`. Its `getResource("candidate")` returns a stable `Resource` with `exists()` true and URI `file:/classes/c.class`. Add three `ClassLoaderFile(Kind.DELETED, null)` entries named `a.class`, `b.class`, `c.class` to `ClassLoaderFiles` in distinct source directories in that order. Give these files to `Restarter.getInstance().addClassLoaderFiles`, then deliver `ApplicationPreparedEvent` to `RestartApplicationListener`. Call `context.getResource("candidate")` and snapshot the candidate’s callback trace before inspecting the result. For each resolution retain the candidate identity, the ordered callbacks and the returned resource identity before calling any methods on the returned resource.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U38.1 · Intent | Resolve the existing candidate matching the third deletion. | Both return a different, non-existing resource. The candidate trace goes from three `exists, getURI` pairs to one pair. | The ordered distinct names force three suffix comparisons. Each compares against the same URI and the third matches. | The merge returns the original resource or reads its URI more than once. |
| U38.2 · Variation | Reverse only the deletion registration sequence to `c.class`, `b.class`, `a.class` in a fresh fixture. | Both return a non-existing substitute after one `exists, getURI` pair. | The first suffix matches. Further inspections cannot change the result. | A version continues inspecting after the match or misses the deletion. |
| U38.3 · Control | Use an added file alone with no deletions. | Both return the candidate by identity with no candidate callbacks during resolution. | An addition cannot hide a previously resolved resource through deletion filtering. | The resolver eagerly probes even without a deletion. |
| U38.4 · Challenge | Use the original list and resolve twice. Between calls, change the candidate URI from `file:/classes/c.class` to `file:/classes/live.class`. | Both hide the first and return the original second. Each call produces three pairs on the parent and one on the merge. | The resource may change between requests. The once-per-call guarantee cannot justify retaining an earlier URI across calls. | The second result is hidden or uses no fresh URI read. |
| U38.5 · Remaining defect | Keep all three deletions but have the candidate consistently report `exists()` false. | Both return the candidate unchanged after three existence checks and zero URI reads. The advertised single check remains absent for missing resources. | The merge uses null both before probing and after a miss. Each remaining deletion can therefore repeat the same unsuccessful check. | A single existence check on the merge, or any URI read on a missing candidate, contradicts the prediction. |

**Evidence and limits.** The PR describes avoiding repeated probes after #46289. The tests use the package-local resolver with an existing candidate or no deleted entries. The public event route and the missed-resource limitation are predictions. Timing a restart or checking only the final resource would obscure the callback counts.

**Technical notes.** Use `module/spring-boot-devtools` and Spring Context. Start each fixture with a fresh singleton via `Restarter.initialize(new String[0], false, thread -> new URL[0], false)`. Send `new ApplicationPreparedEvent(new SpringApplication(), new String[0], context)` through `new RestartApplicationListener().onApplicationEvent`. Close the context, clear the fixture singleton with `Restarter.clearInstance()` and restore the thread’s uncaught exception handler. No application restart, disk files or remote service are needed.

**Earlier work and fixture.** `examples/632-boot-nested-classpath-roots` — Keep the resource resolver and record existence and URI callbacks separately. Add deleted entries in a known order.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/76cc14590082c0badd0d74bf921ea5b0499266c7/module/spring-boot-devtools/src/main/java/org/springframework/boot/devtools/restart/ClassLoaderFilesResourcePatternResolver.java) · [ClassLoaderFilesResourcePatternResolver.java](https://github.com/spring-projects/spring-boot/blob/f4fb05920474541c58b66d92dc57c6b067d4ba96/module/spring-boot-devtools/src/main/java/org/springframework/boot/devtools/restart/ClassLoaderFilesResourcePatternResolver.java) · [ClassLoaderFilesResourcePatternResolverTests.java](https://github.com/spring-projects/spring-boot/blob/f4fb05920474541c58b66d92dc57c6b067d4ba96/module/spring-boot-devtools/src/test/java/org/springframework/boot/devtools/restart/ClassLoaderFilesResourcePatternResolverTests.java) · [module/spring-boot-devtools/build.gradle](https://github.com/spring-projects/spring-boot/blob/f4fb05920474541c58b66d92dc57c6b067d4ba96/module/spring-boot-devtools/build.gradle) · [Related #46289](https://github.com/spring-projects/spring-boot/issues/46289) · [RestartApplicationListener.java](https://github.com/spring-projects/spring-boot/blob/f4fb05920474541c58b66d92dc57c6b067d4ba96/module/spring-boot-devtools/src/main/java/org/springframework/boot/devtools/restart/RestartApplicationListener.java) · [Restarter.java](https://github.com/spring-projects/spring-boot/blob/f4fb05920474541c58b66d92dc57c6b067d4ba96/module/spring-boot-devtools/src/main/java/org/springframework/boot/devtools/restart/Restarter.java)

**Implementation Git blobs.** `7541b0947c455084da17ff73aa529f6100ec0436` → `bae72960264cbedfd58243b963e0fbdd65906c88`

## U39 · spring-projects/spring-boot#51489 — Combining test slice exclusions from a subclass and its base

A test class should retain exclusions declared higher in its hierarchy when it also declares a local filter. Each distinct filter should be instantiated once.

**Merged [#51489](https://github.com/spring-projects/spring-boot/pull/51489)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/133572f6cb31ae096241405255705e7181ac7144...9581d49f66f19eb7bebca116aaed537d44b48100) · [Routing](#comparison-index)

Parent `133572f6cb31ae096241405255705e7181ac7144` → landed `9581d49f66f19eb7bebca116aaed537d44b48100`

**Public scenario.** Define `TypeExcludeFilter` subclasses A and B with class-based equality and hash codes. Record construction and `match` calls. A recognizes only the class name of fixture X, B only Y. Put `@TypeExcludeFilters(A.class)` on the test class and `@TypeExcludeFilters(B.class)` on its base. Obtain Boot’s `TypeExcludeFiltersContextCustomizerFactory` through Spring’s `ContextCustomizerFactory` SPI, call `createContextCustomizer(testClass, List.of())`, customize a fresh `AnnotationConfigApplicationContext` and refresh it. Read the `TypeExcludeFilter` bean and call `match` on metadata for X, Y, then unrelated Z.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U39.1 · Intent | Use local A and inherited B. Record a separate callback trace for each match. | Results `[true, false, false]` → `[true, true, false]`. Parent traces are `[A]` each. Merge traces are `[A]`, `[A,B]`, `[A,B]`. | Local declarations precede inherited ones in this hierarchy. A positive exclusion ends the search. Only B recognizes Y. | Y is admitted on the merge, Z is excluded or B runs before A. |
| U39.2 · Variation | Reverse only the placement of A and B between subclass and base. | Results `[false, true, false]` → `[true, true, false]`. Parent visits B alone. Merge traces are `[B,A]`, `[B]`, `[B,A]`. | Reversing proximity changes which predicate is consulted first, while the union of accepted exclusions is unchanged. | The merge loses X or keeps A first despite its move to the base. |
| U39.3 · Control | Use a single local `@TypeExcludeFilters({A.class, B.class})` with an unannotated base. | Both give `[true, true, false]` and traces `[A]`, `[A,B]`, `[A,B]`. | A single annotation already expresses this union in a defined array order. | Either version discards the second array element or calls it after A succeeds. |
| U39.4 · Challenge | Keep local A and put `{A.class, B.class}` on the base. Count constructor calls and match Z. | Parent constructs A once and visits `[A]` → merge constructs A then B once each and visits `[A,B]`. Both return false. | Duplicate declarations of A describe one filter class. Z forces every active predicate to run. | A is constructed twice even if the bean later deduplicates it, or the second distinct class disappears. |

**Evidence and limits.** Issue #50862 describes first-annotation selection. The factory tests cover hierarchy traversal and duplicate filters. The ordered public predicate traces are predictions based on nearest-first discovery, insertion order and short-circuit matching. Checking for a non-null customizer would pass with one filter missing.

**Technical notes.** Use `core/spring-boot-test` and Spring Test with generated AOT artifacts disabled. Retain `META-INF/spring.factories` and select the named implementation from `SpringFactoriesLoader.forDefaultResourceLocation().load(ContextCustomizerFactory.class)`. Supply a stub `MergedContextConfiguration` and obtain metadata with `MetadataReaderFactory.create(new DefaultResourceLoader())`. Use a fresh context and counters per hierarchy.

**Earlier work and fixture.** `examples/598-boot-fallback-bean-order` — Borrow the ordered callback trace for filter visits. Use the Boot test customizer through its normal factory discovery mechanism.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/133572f6cb31ae096241405255705e7181ac7144/core/spring-boot-test/src/main/java/org/springframework/boot/test/context/filter/annotation/TypeExcludeFiltersContextCustomizerFactory.java) · [TypeExcludeFiltersContextCustomizerFactory.java](https://github.com/spring-projects/spring-boot/blob/9581d49f66f19eb7bebca116aaed537d44b48100/core/spring-boot-test/src/main/java/org/springframework/boot/test/context/filter/annotation/TypeExcludeFiltersContextCustomizerFactory.java) · [TypeExcludeFiltersContextCustomizerFactoryTests.java](https://github.com/spring-projects/spring-boot/blob/9581d49f66f19eb7bebca116aaed537d44b48100/core/spring-boot-test/src/test/java/org/springframework/boot/test/context/filter/annotation/TypeExcludeFiltersContextCustomizerFactoryTests.java) · [core/spring-boot-test/build.gradle](https://github.com/spring-projects/spring-boot/blob/9581d49f66f19eb7bebca116aaed537d44b48100/core/spring-boot-test/build.gradle) · [Related #50862](https://github.com/spring-projects/spring-boot/issues/50862) · [TypeExcludeFilters.java](https://github.com/spring-projects/spring-boot/blob/9581d49f66f19eb7bebca116aaed537d44b48100/core/spring-boot-test/src/main/java/org/springframework/boot/test/context/filter/annotation/TypeExcludeFilters.java) · [StandardAnnotationCustomizableTypeExcludeFilter.java](https://github.com/spring-projects/spring-boot/blob/9581d49f66f19eb7bebca116aaed537d44b48100/core/spring-boot-test/src/main/java/org/springframework/boot/test/context/filter/annotation/StandardAnnotationCustomizableTypeExcludeFilter.java)

**Implementation Git blobs.** `04b91385e2e1fb21cfd3f4d4da864aa596187efc` → `87817eeeef29f1f34f251022579cbd00573c2f67`

## U40 · spring-projects/spring-boot#50456 — Distinguish a missing context supplier from startup failure

The AssertJ context provider factory should reject a missing supplier immediately and continue to expose failures thrown by real suppliers through the provider.

**Merged [#50456](https://github.com/spring-projects/spring-boot/pull/50456)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/3a37d166396b9dcf07cce48779462407d8d54fb0...596e9059e18e7ba3ba4f189209236284f46f251b) · [Routing](#comparison-index)

Parent `3a37d166396b9dcf07cce48779462407d8d54fb0` → landed `596e9059e18e7ba3ba4f189209236284f46f251b`

**Public scenario.** Define a public `Probe` interface extending `ApplicationContextAssertProvider<ApplicationContext>`. Call `ApplicationContextAssertProvider.get(Probe.class, ApplicationContext.class, supplier)`. Separately record a synchronous exception from `get` or, on success, `getStartupFailure()` and the source context when started. Close any returned provider.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U40.1 · Intent | Pass a null `Supplier<ApplicationContext>`. | A provider carrying a `NullPointerException` → an immediate `IllegalArgumentException` naming `'contextSupplier' must not be null`, with no provider returned. | A missing factory argument fails before an application can start. The old handler catches runtime failures during supplier invocation. | A returned failed provider on the merge or an exception that identifies another argument. |
| U40.2 · Variation | Change only the optional interface list by adding a public empty `Marker` interface to the varargs overload. | The proxy implements `Marker` and carries the same null failure → the same immediate argument error. | A legal extra proxy interface supplies no context factory. | The overload allows null through or fails for an unrelated proxy constraint. |
| U40.3 · Control | Supply a lambda returning a refreshed `GenericApplicationContext` held by the caller. | Both return a provider with null startup failure and the identical context from `getSourceApplicationContext()`. | The caller retains the exact object passed back from the supplier. | A failure is recorded or a different context is returned. |
| U40.4 · Challenge | Pass a non-null supplier that increments a counter then throws a preconstructed `NullPointerException`. | Both return a provider after one invocation. `getStartupFailure()` must be the same exception by identity. | An actual startup attempt occurred. Matching the exception class alone cannot distinguish this case from a missing supplier. | The factory rejects the real supplier, calls it twice or wraps its exception. |

**Evidence and limits.** The pinned test covers argument rejection. The existing invocation handler catches `RuntimeException` from `supplier.get()`, supporting the historical prediction. Issue #40134 concerns soft assertions and explains how the author noticed this gap. Checking merely that an exception is observable loses the boundary at which it appears.

**Technical notes.** Use 3.5.x `spring-boot-test`, AssertJ Core and Spring Context. Keep the public proxy interfaces visible to the thread context class loader. Exercise the shipped test-support API directly.

**Earlier work and fixture.** `examples/598-boot-fallback-bean-order` — Adapt the narrow context fixture. Separate supplier validation, context creation and the first assertion.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/3a37d166396b9dcf07cce48779462407d8d54fb0/spring-boot-project/spring-boot-test/src/main/java/org/springframework/boot/test/context/assertj/ApplicationContextAssertProvider.java) · [ApplicationContextAssertProvider.java](https://github.com/spring-projects/spring-boot/blob/596e9059e18e7ba3ba4f189209236284f46f251b/spring-boot-project/spring-boot-test/src/main/java/org/springframework/boot/test/context/assertj/ApplicationContextAssertProvider.java) · [ApplicationContextAssertProviderTests.java](https://github.com/spring-projects/spring-boot/blob/596e9059e18e7ba3ba4f189209236284f46f251b/spring-boot-project/spring-boot-test/src/test/java/org/springframework/boot/test/context/assertj/ApplicationContextAssertProviderTests.java) · [spring-boot-project/spring-boot-test/build.gradle](https://github.com/spring-projects/spring-boot/blob/596e9059e18e7ba3ba4f189209236284f46f251b/spring-boot-project/spring-boot-test/build.gradle) · [Related #40134](https://github.com/spring-projects/spring-boot/issues/40134)

**Implementation Git blobs.** `1d4910a77101c37317665fa8d8ed7ee308e36f83` → `1d5a1208cf54a49c7f50743fada7d59ee0fffc31`

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| U36 | `subject-af0190bfc1b8` | 3 | `7eab9bc5b3a0cb38dccd3c7399799cafc089b1caa0ed0a48e10bc6560d578d1f` |
| U37 | `subject-af0190bfc1b8` | 2 | `9e3761c70bfbca9053dcde3bc2d40f8e508bb7181eed65b78e1e6b26d4f92188` |
| U38 | `subject-af0190bfc1b8` | 2 | `6700c6f327824702d3713e5e9d6227c6a45391369c956f1a6cb5d675061fb27f` |
| U39 | `subject-af0190bfc1b8` | 3 | `ea1a77f39caae38348336dbcf349e4da79c3ba990d054ac978fdc364be277094` |
| U40 | `subject-af0190bfc1b8` | 2 | `590b3eff1b3a38a95e9821e50c98b1010ee0b20314d0ff11aea6b3f25d5c3837` |

## Stopping point

Account for all five comparisons and all 21 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
