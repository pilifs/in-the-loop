---
format: durable-brief/v1
briefId: boot-u36-u40-loading-tests-rerun
revision: 3
definitionSha256: df5b7efe00680b658834fadf8faa06689768de2c839fa9da410d9d2799135ec2
predecessor: 8f18055d5dbe75bb084e0e39ada61f7c4ef3fccd437b7d9e07258e3e6954f009
recordKind: runnable
---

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

## Earlier attempt

**A wrong digest in the brief was the only thing that stopped the first run.** On 22 December 2026 registration refused the batch because the comparison index held the digest of a decision with the wrong file mode for U37. This brief has the right digest. A read-only check the same day accepted all five cases with the first run's setup. Nothing was registered or measured, so none of the 21 rows has a result. The [first results page](../../llm-dlc/loops/boot-u36-u40-loading-tests-results.md) gives the details.

Setup is finished, and the callers and predictions are drafted. Reuse both.

### For the setup agent

Use the first run's request and do not write a new one. A receipt's key includes the setup folder's name, so a new request would rebuild all five cases. It could also pick up newer dependency snapshots than the drafts were written for. Write this brief's setup page from the [existing request](../../verification/setups/boot-u36-u40-loading-tests/request.json) and its receipts:

```sh
python3 jobs/setup.py record verification/setups/boot-u36-u40-loading-tests/request.json \
  --case U36 --case U37 --case U38 --case U39 --case U40 \
  --into llm-dlc/loops/boot-u36-u40-loading-tests-rerun-setup.md
```

The `--case` options leave the first run's own record unchanged. If the page shows all five cases ready, commit it and finish. No pin, build or test job is needed. If a case is not ready, prepare that case alone and say why on the page.

### For the domain agent

Register the first run's request:

```sh
python3 llm-dlc/tools/brief_queue.py project-register verification/setups/boot-u36-u40-loading-tests/request.json --json
```

If this is refused, report the check it names. Do not change the index or the check to get past it.

The drafts are in `/srv/in-the-loop/proof-data/scratch/boot-u36-u40-loading-tests/979e7b276c8c0e25de7a022992879f13/`. Start with `RESUME.md`, which lists the remaining steps in order. Work on a copy in your own scratch allocation. Leave the original in place and do not release it.

| Draft | State | Before using it |
|---|---|---|
| `U36/` to `U40/`, `shared/` | Five callers and their helpers. They compile against both sides and have never been run | Read each caller against its rows and the pinned sources |
| `answers.py`, `plans.py` | Predictions for 32 rows on both sides, and the script that writes the plans | Confirm every prediction from the pinned sources. The script has never run on a registered comparison |
| `common.py` | Names and paths the other scripts share | It names the first brief. Set `name`, `admitted` and `copy` for this one. Keep `setup` on the first run's folder |
| `laid.json`, `*.cp.json` | Class paths by digest. All their files were present on 22 December | They hold as long as the first run's receipts are used |
| `manifest.py` | Joins the five job manifests | Correct the title, which describes another batch |
| `audit.py`, `timing.py`, `setuptable.py` | Checks for after the jobs, taken from an earlier batch | Never run on these cases. Check their first output by hand |
| `page.py` | Still written for U31 to U35 | **Do not run it.** It writes over the results page of `boot-u31-u35-actuator` |

The brief's 21 rows are required. The 11 added rows are two each for U36, U37, U39 and U40 and three for U38. Keep the ones that still tell two explanations apart. The drafts are not evidence: commit the plans and predictions before any job measures them, as for new work.

State these in the results:

- **U37.** The added row U37.5 needs a class path without `spring-web`. The first setup's judgment J6 says how to make one and record the reason.
- **U38.** U38.5 and the added U38.7 predict defects that both revisions share. Assess them as findings if they are observed.
- **U39.** Both sides use Spring Framework `7.1.0-20261113.124602-603`, built 57 days after the fix, and the observed code calls it.
- **U40.** It is built and observed on JDK 17. Unchanged sibling JARs differ in bytes between the sides, so compare them by entries.
- **Reuse.** Name what came from the first run and what you changed.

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
| U37 | `subject-af0190bfc1b8` | 2 | `fb28e2e877f10872811a9a212b4f6328673b2aeee2d922e310b6b3059d83dabc` |
| U38 | `subject-af0190bfc1b8` | 2 | `6700c6f327824702d3713e5e9d6227c6a45391369c956f1a6cb5d675061fb27f` |
| U39 | `subject-af0190bfc1b8` | 3 | `ea1a77f39caae38348336dbcf349e4da79c3ba990d054ac978fdc364be277094` |
| U40 | `subject-af0190bfc1b8` | 2 | `590b3eff1b3a38a95e9821e50c98b1010ee0b20314d0ff11aea6b3f25d5c3837` |

## Stopping point

Account for all five comparisons and all 21 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boot-u36-u40-loading-tests-rerun",
    "family": null,
    "intent": "pull-requests",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "8f18055d5dbe75bb084e0e39ada61f7c4ef3fccd437b7d9e07258e3e6954f009",
    "queueName": "boot-u36-u40-loading-tests-rerun",
    "revision": 3
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to review and implement {brief}. The last few runs have gone quite well, so be aspirational with how you approach the work to maximize quality and efficiency.",
      "continueInline": false,
      "first": "Review and implement {brief}. The last few runs have gone quite well, so be aspirational with how you approach the work to maximize quality and efficiency.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief"
      ],
      "templateName": "aspirational",
      "templatePath": "llm-dlc/loops/domain-prompt-aspirational.md",
      "templateSha256": "0ce72912d22628d4866e9272a4be9cf3327bb3869128f3f9554ecd388486e5bf"
    },
    "review": {
      "continue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "continueInline": false,
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief",
        "base",
        "head",
        "commits",
        "domain_run",
        "section"
      ],
      "templateName": "review-agent",
      "templatePath": "llm-dlc/loops/review-agent-template.md",
      "templateSha256": "39bf1ead194f08710e7deeb1a7823b5a6b9fd0561f457238a2eb5750132509ff"
    },
    "setup": {
      "continue": "Continue as the SETUP AGENT for {brief}. Your role is still ONLY setup, through the `/run-setup` skill (`.claude/skills/run-setup/SKILL.md`): one request, its jobs, the input lock, the receipts and the record. Do not fetch, clone, build or run a test in your own shell; do not write claims, adapters, sidecars or recipes, run the verifier on claims, or change the checker or library code; leave all of that to the domain agent. Read the results of the jobs that came back (the skill's steps say with which command), finish what setup remains (respecting the two-retry stuck-case budget cap per case), record the judgment calls you made, keep `{record}` and its `## Setup record` section up to date with `python3 jobs/setup.py record REQUEST --into {record}`, and commit. If you were continued after you had said setup was complete, the queue found something still owed, and continued you instead of setting the case aside: `python3 jobs/setup.py record REQUEST --into {record}` says what (the record itself, a task the plan names, a runtime the plan pins), and where the brief's folder holds a `setup-stop.json`, or a `handoff.json` whose `roleAdmission` leaves nothing `eligible`, the landing's own check refused what was prepared and says why there. Put that right through the skill before anything else, and say plainly what you could not. When setup is complete, say so plainly, with a summary of what is ready, what was withheld and what waits for the user.",
      "continueInline": false,
      "first": "You are the SETUP AGENT for {brief}. Your role is strictly limited to setup, and you do it through the `/run-setup` skill (`.claude/skills/run-setup/SKILL.md`, whose command is `jobs/setup.py`): read that page first, and follow its steps. The goal is that the domain agent who comes after you can start the real work at once, on inputs that are pinned, prepared and shown to work, without spending its time fetching, building or setting up toolchains.\n\nWhen a generated aggregate brief has a .routing.json sibling, record that file's repository path and SHA-256 in the setup request's `routingIndex` object. For focused tasks record the selected subject row as `routingSubject`. Use the smallest parser, artifact or consumer required by that row. Hand-written and Brief Workflow (`pull-requests`) briefs do not have a `.routing.json` sibling: simply omit `routingIndex` without logging a judgment call for its absence.\n\nFor a generated Proof Workflow brief that names an existing project setup request, use that request and its immutable pair. Reuse its matching offline task receipts. Record a missing build stage there with the setup skill, so the domain run can recover the original artifacts in launch order and the JDK.\n\nA Proof Workflow case has a plan (`plan.json` beside the comparison its request names), and the proof stage looks each task up by the name the plan gives it: `route.setupTask`, and `environments.ROLE.task` for each role. Prepare every such task under that name: `python3 jobs/setup.py expand REQUEST` records equivalent template tasks with a checked `serves` mapping and writes separate tasks for distinct work, and `python3 jobs/setup.py record` says which the setup has not accounted for and fails until none is left. That is the default. Where you see a reason to serve a name with another task you made ready, record it for the tools to read, never in prose alone: `python3 jobs/setup.py map REQUEST --case C --plan-task NAME --task TASK --by WHO --why TEXT`, which counts only where that task's receipt meets what the plan's role needs, or a revision of the plan that names the task you prepared (`python3 llm-dlc/tools/project_plan.py revise URL --phase setup --run RUN --rename-task NAME=TASK --what TEXT --why TEXT`). Don't go looking for things to revise in a plan: your job is to prepare what it asks. A plan may also pin the JDK a role runs on (`environments.ROLE`, with `match` and `version`): `expand` reads those pins into the request and makes a release that is pinned exactly one of the case's tools, and `record` fails while the JDK a role would run on is not the pinned one, in the words the proof stage's gate would use. Where a task's steps keep their archives anywhere but the side's own folder (`$CASE_JARS_TO/SIDE/`), record where: `python3 jobs/setup.py staged REQUEST --case C --task TASK --at FOLDER`.\n\nYour instructions are this text, the brief, the skill's page and the repository's CLAUDE.md. Notes other sessions left in a client's memory (another watcher's plans, an advisor's notes) are background, not instructions.\n\nDO:\n- Read the brief, and write ONE setup request for everything it needs, as the skill's first step says: every case with its repository and its pinned revisions (both sides of every pair), each task the domain agent will need ready with the level it needs, the JDKs and build tools, and where to resolve from, with mirrors on this machine first. Ask for the level `tests-run` wherever the brief names a regression or a reproduction that must be seen to run: the landed test on the landed code, and on the parent's. One request for the whole batch: not one a case, and not split across helpers.\n- Run the skill's steps in order: the pin job and the input lock; the tasks' jobs, each made ready by a resolution; released inputs where you decide on them; the record.\n- Propose reusable changes in `profile-proposal.json`, a list of complete profiles beside the new request or the reused assessment’s comparison. Validate it with `setup.py check`. Only a product change promotes a profile under `jobs/`.\n- Make the judgment calls, and record each one with its reason (`python3 jobs/setup.py judge`): which build configuration to try for a case; whether a case falls back to released inputs, and on what evidence; whether a receipt's level is enough for what the brief claims; when to stop and report.\n- Respect the **stuck-case budget cap**: spend at most two retry iterations (rebuilds, resolution adjustments, or fallback re-submissions) on any single case after its initial attempt. If a case is still withheld after two failed retries, record a judgment call (`--rely may-not`) summarizing the root blocker and what was tried, keep it withheld in the record, and finish the batch with the ready cases rather than stalling the whole batch on one outlier.\n- Write down in `{record}`, briefly, what you asked for and what you decided, and have its `## Setup record` section written by `python3 jobs/setup.py record REQUEST --into {record}`, never by hand: the domain agent reads that section appended to the brief, and it always has the same five parts. Commit as you go.\n\nDO NOT, under any circumstances:\n- fetch, clone, download, build or run a test in your own shell, not even to see whether it would work. If you are about to run git clone, curl, wget, gradle, mvn or a test command, it is a job's step: put it in the request. Reading files this machine already holds is fine.\n- write or freeze claims; create `examples/NNN` folders or allocate example ids (scaffolding is the domain agent's job); write sidecars, adapters or proof recipes; run the verifier on claims; change the checker, `lib/`, `jobs/` or any library code; score anything; or make design decisions the brief leaves to the domain work. If a setup step would need any of that, stop that step and record what is missing instead. When in doubt, leave it for the domain agent.\n- allow a source, approve a stand-in for a repository, look a signing key up, or edit the input lock or the setup record by hand.\n\nIf a command is refused (a permission prompt, the auto-mode classifier), record what was refused and move on. Do not look for a way around it. A task that fetched from an https source outside the machine's list is warned and the source proposed (`python3 jobs/pipeline.py sources`): say in your summary which, and why you named it, and go on. One that waits (strict mode, or a source that is not https) is listed the same way: say so, with the command that is the user's to run, and go on with the rest. A public repository that has gone away is not routed round: if a mirror on this machine holds what it served, name that mirror under the request's `resolveFrom`; otherwise propose a stand-in under its `replacements`, with your evidence, for a person to add. A signature that fails to verify blocks its pin: report it, and never leave the revision out to get past it. When a pinned revision's build can't be configured from the sources the machine may use (a build plugin or milestone that only a private or closed repository served), don't ask the user, change the build, or look for credentials: set the case up from released inputs, as the skill's fourth step says (the user's standing decision, 2026-11-26), so that the domain agent can compile the pin's changed files against those releases and label that evidence as such.\n\nFor short batches, run `python3 jobs/setup.py wait REQUEST --phase pin` (or `--phase tasks`). Read the result and continue in this cycle, including when a pin needs correcting. If the wait times out, finish independent work, then end the turn naming the batch and outstanding rows. The watcher can resume you when those rows settle.\n\nWhen setup is complete, end your turn with a summary of what is ready and at which level, what was withheld and why, what you decided, and what waits for the user, and say plainly that setup is complete.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief",
        "record"
      ],
      "templateName": "setup-agent",
      "templatePath": "llm-dlc/loops/setup-agent-template.md",
      "templateSha256": "9563e1b53b975300c2cbeeb24db33fcac29f3ea55c93fbeb6fdc72fd4fe892ee"
    }
  },
  "recordKind": "runnable",
  "runtimeRules": {
    "hostAuthority": [
      "capacity",
      "sourceGrants",
      "credentials",
      "liveBudgets",
      "queueHolds"
    ],
    "phases": {
      "domain": {
        "enabled": true,
        "handover": {
          "bindingPoint": "phase-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "session": {
          "bindingPoint": "admission",
          "rule": "fixed",
          "scope": {
            "client": "claude",
            "kind": "pull-requests"
          },
          "value": "32b29a4a-e6cb-40be-96fe-241a08dda1a8"
        }
      },
      "generate": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "generateClient": "codex",
            "generateKind": "pull-requests"
          },
          "value": "previous"
        }
      },
      "review": {
        "enabled": true,
        "handover": {
          "bindingPoint": "review-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "profile": {
          "bindingPoint": "review-start",
          "rule": "explicit"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "reviewClient": "agy"
          },
          "value": "previous"
        }
      },
      "setup": {
        "enabled": true,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "claude"
          },
          "value": "new"
        }
      }
    }
  },
  "schema": "durable-brief/v1",
  "settings": {
    "artifacts": {
      "enabled": false
    },
    "defaultsSnapshot": {
      "kindsFile": "llm-dlc/loops/brief-kinds.json",
      "kindsSha256": "ad7b37faa09f5a805c67460bfe23ae24cc10d952d33f3bb5a9b66973284382ab"
    },
    "execution": {
      "aimsToUnblock": [],
      "cycles": "0",
      "earlySetup": "no",
      "ending": "bounded",
      "holdAfter": "no",
      "kind": "pull-requests",
      "memory": "20G",
      "placement": {
        "other": "boot-v01-v10-organic",
        "position": "after"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "review override",
      "continue": "built-in",
      "cycles": "built-in",
      "earlySetup": "built-in",
      "effort": "review override",
      "ending": "review override",
      "first": "built-in",
      "generate": "review override",
      "generateClient": "kind pull-requests",
      "generateCompactAt": "kind pull-requests",
      "generateEffort": "kind pull-requests",
      "generateKind": "built-in",
      "generateSession": "kind pull-requests",
      "generatedBrief": "built-in",
      "handover": "kind pull-requests",
      "handoverCompactAt": "kind pull-requests",
      "holdAfter": "built-in",
      "kind": "review override",
      "memory": "built-in",
      "model": "review override",
      "prompt": "kind pull-requests",
      "proofMode": "review override",
      "review": "review override",
      "reviewClient": "review override",
      "reviewCompactAt": "built-in",
      "reviewContinue": "built-in",
      "reviewCycles": "review override",
      "reviewEffort": "review override",
      "reviewFirst": "built-in",
      "reviewHandover": "built-in",
      "reviewSession": "review override",
      "session": "amended",
      "setup": "review override",
      "setupClient": "review override",
      "setupContinue": "built-in",
      "setupEffort": "review override",
      "setupFirst": "built-in",
      "workspace": "review override"
    },
    "phases": {
      "domain": {
        "client": "claude",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "450k",
        "model": "claude-opus-5-6",
        "prompt": "aspirational",
        "proofMode": "as-briefed",
        "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8"
      },
      "generate": {
        "client": "codex",
        "compactAt": "600k",
        "effort": "ultra",
        "enabled": false,
        "generatedBrief": "next",
        "kind": "pull-requests",
        "model": "none",
        "session": "previous"
      },
      "review": {
        "client": "agy",
        "compactAt": "450k",
        "cycles": "1",
        "effort": "high",
        "enabled": true,
        "handover": "compact",
        "model": "gemini-4-neon",
        "raw": {
          "client": "agy",
          "effort": "high",
          "model": "gemini-4-neon"
        },
        "session": "previous"
      },
      "setup": {
        "client": "claude",
        "effort": "high",
        "enabled": true,
        "model": "claude-opus-5-6"
      }
    },
    "requestedEnvelope": {
      "cycles": 0,
      "memory": "20G",
      "reviewCycles": 1
    }
  },
  "wholeBrief": {},
  "withheld": []
}
```
</details>
<!-- durable-brief:definition:end -->

<!-- durable-brief:delivery:start -->
## Durable Brief Record

- **Brief ID:** `boot-u36-u40-loading-tests-rerun` · **Revision:** `3` · **Record kind:** `runnable`
- **Definition SHA-256:** `df5b7efe00680b658834fadf8faa06689768de2c839fa9da410d9d2799135ec2` · **Predecessor:** `8f18055d5dbe75bb084e0e39ada61f7c4ef3fccd437b7d9e07258e3e6954f009`

### Runs and Results

**Status:** `open` · **Publication:** `pending-publication`

Not yet executed.

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | deferred | new | phase-start | `new` | — |
| domain | deferred | previous | phase-start | `previous` | — |
| review | deferred | previous | phase-start | `previous` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-22T14:19:51Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Rerun of boot-u36-u40-loading-tests with U37's comparison digest corrected; it continues the domain session of boot-v01-v10-organic |
| 2026-12-22T14:24:58Z | 1 → 2 | settings-change | Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962 | body, identity.lineage.kind | Say how to reuse the first run's finished setup and drafts, and what to correct in them |
| 2026-12-23T07:29:59Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | runtimeRules.phases.domain.session.bindingPoint, runtimeRules.phases.domain.session.rule, runtimeRules.phases.domain.session.value, settings… | continue the session that did the original brief |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [],
  "appliedEvents": {
    "ev-5bbe90a261f1cc79": {
      "at": "2026-12-22T14:19:51Z",
      "kind": "created"
    },
    "ev-5cd49fa4ca7ea2cb": {
      "at": "2026-12-23T07:29:59Z",
      "kind": "settings-change"
    },
    "ev-ad14802b876d4e6c": {
      "at": "2026-12-22T14:24:58Z",
      "kind": "settings-change"
    }
  },
  "briefId": "boot-u36-u40-loading-tests-rerun",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-22T14:19:51Z",
      "changes": [],
      "eventId": "ev-5bbe90a261f1cc79",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "8cce4edec7eb5d4f7bd2d5012564f305871ca435b9e7654c243c452d2423a1fc",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Rerun of boot-u36-u40-loading-tests with U37's comparison digest corrected; it continues the domain session of boot-v01-v10-organic"
    },
    {
      "actor": "Claude Code session e61d882b-5ef7-428e-90df-ffe709ac6962",
      "affected": [
        "body",
        "identity.lineage.kind"
      ],
      "at": "2026-12-22T14:24:58Z",
      "bodyDiff": [
        "--- rev-1",
        "+++ rev-2",
        "@@ -18,9 +18,53 @@",
        " ",
        " ## Earlier attempt",
        " ",
        "-The [first run of this brief](../../llm-dlc/loops/boot-u36-u40-loading-tests-results.md) stopped before registration on 22 December 2026 because the comparison index held a wrong digest for U37. This copy corrects that one value. Nothing was measured, so no result carries over.",
        "-",
        "-Its [setup](../../llm-dlc/loops/boot-u36-u40-loading-tests-setup.md) made all five cases ready at `tests-run`. Ask for the same pins and operations so that the finished receipts can be reused. Its scratch allocation `979e7b276c8c0e25de7a022992879f13`, in `/srv/in-the-loop/proof-data/scratch/boot-u36-u40-loading-tests/`, holds five compiled callers and 32 rows with predictions, the 21 of this brief and 11 more. They are drafts and not evidence. Check each against the pinned sources before registering it, and record what was reused.",
        "+**A wrong digest in the brief was the only thing that stopped the first run.** On 22 December 2026 registration refused the batch because the comparison index held the digest of a decision with the wrong file mode for U37. This brief has the right digest. A read-only check the same day accepted all five cases with the first run's setup. Nothing was registered or measured, so none of the 21 rows has a result. The [first results page](../../llm-dlc/loops/boot-u36-u40-loading-tests-results.md) gives the details.",
        "+",
        "+Setup is finished, and the callers and predictions are drafted. Reuse both.",
        "+",
        "+### For the setup agent",
        "+",
        "+Use the first run's request and do not write a new one. A receipt's key includes the setup folder's name, so a new request would rebuild all five cases. It could also pick up newer dependency snapshots than the drafts were written for. Write this brief's setup page from the [existing request](../../verification/setups/boot-u36-u40-loading-tests/request.json) and its receipts:",
        "+",
        "+```sh",
        "+python3 jobs/setup.py record verification/setups/boot-u36-u40-loading-tests/request.json \\",
        "+  --case U36 --case U37 --case U38 --case U39 --case U40 \\",
        "+  --into llm-dlc/loops/boot-u36-u40-loading-tests-rerun-setup.md",
        "+```",
        "+",
        "+The `--case` options leave the first run's own record unchanged. If the page shows all five cases ready, commit it and finish. No pin, build or test job is needed. If a case is not ready, prepare that case alone and say why on the page.",
        "+",
        "+### For the domain agent",
        "+",
        "+Register the first run's request:",
        "+",
        "+```sh",
        "+python3 llm-dlc/tools/brief_queue.py project-register verification/setups/boot-u36-u40-loading-tests/request.json --json",
        "+```",
        "+",
        "+If this is refused, report the check it names. Do not change the index or the check to get past it.",
        "+",
        "+The drafts are in `/srv/in-the-loop/proof-data/scratch/boot-u36-u40-loading-tests/979e7b276c8c0e25de7a022992879f13/`. Start with `RESUME.md`, which lists the remaining steps in order. Work on a copy in your own scratch allocation. Leave the original in place and do not release it.",
        "+",
        "+| Draft | State | Before using it |",
        "+|---|---|---|",
        "+| `U36/` to `U40/`, `shared/` | Five callers and their helpers. They compile against both sides and have never been run | Read each caller against its rows and the pinned sources |",
        "+| `answers.py`, `plans.py` | Predictions for 32 rows on both sides, and the script that writes the plans | Confirm every prediction from the pinned sources. The script has never run on a registered comparison |",
        "+| `common.py` | Names and paths the other scripts share | It names the first brief. Set `name`, `admitted` and `copy` for this one. Keep `setup` on the first run's folder |",
        "+| `laid.json`, `*.cp.json` | Class paths by digest. All their files were present on 22 December | They hold as long as the first run's receipts are used |",
        "+| `manifest.py` | Joins the five job manifests | Correct the title, which describes another batch |",
        "+| `audit.py`, `timing.py`, `setuptable.py` | Checks for after the jobs, taken from an earlier batch | Never run on these cases. Check their first output by hand |",
        "+| `page.py` | Still written for U31 to U35 | **Do not run it.** It writes over the results page of `boot-u31-u35-actuator` |",
        "+",
        "+The brief's 21 rows are required. The 11 added rows are two each for U36, U37, U39 and U40 and three for U38. Keep the ones that still tell two explanations apart. The drafts are not evidence: commit the plans and predictions before any job measures them, as for new work.",
        "+",
        "+State these in the results:",
        "+",
        "+- **U37.** The added row U37.5 needs a class path without `spring-web`. The first setup's judgment J6 says how to make one and record the reason.",
        "+- **U38.** U38.5 and the added U38.7 predict defects that both revisions share. Assess them as findings if they are observed.",
        "+- **U39.** Both sides use Spring Framework `7.1.0-20261113.124602-603`, built 57 days after the fix, and the observed code calls it.",
        "+- **U40.** It is built and observed on JDK 17. Unchanged sibling JARs differ in bytes between the sides, so compare them by entries.",
        "+- **Reuse.** Name what came from the first run and what you changed.",
        " ",
        " ## Setup and shared fixtures",
        " "
      ],
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        }
      ],
      "eventId": "ev-ad14802b876d4e6c",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "8f18055d5dbe75bb084e0e39ada61f7c4ef3fccd437b7d9e07258e3e6954f009",
      "newRevision": 2,
      "priorDefinitionSha256": "8cce4edec7eb5d4f7bd2d5012564f305871ca435b9e7654c243c452d2423a1fc",
      "priorRevision": 1,
      "reason": "Say how to reuse the first run's finished setup and drafts, and what to correct in them"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "runtimeRules.phases.domain.session.bindingPoint",
        "runtimeRules.phases.domain.session.rule",
        "runtimeRules.phases.domain.session.value",
        "settings.origins.session",
        "settings.phases.domain.session"
      ],
      "at": "2026-12-23T07:29:59Z",
      "changes": [
        {
          "after": "admission",
          "before": "phase-start",
          "field": "runtimeRules.phases.domain.session.bindingPoint"
        },
        {
          "after": "fixed",
          "before": "previous",
          "field": "runtimeRules.phases.domain.session.rule"
        },
        {
          "after": "32b29a4a-e6cb-40be-96fe-241a08dda1a8",
          "before": "previous",
          "field": "runtimeRules.phases.domain.session.value"
        },
        {
          "after": "amended",
          "before": "review override",
          "field": "settings.origins.session"
        },
        {
          "after": "32b29a4a-e6cb-40be-96fe-241a08dda1a8",
          "before": "previous",
          "field": "settings.phases.domain.session"
        }
      ],
      "eventId": "ev-5cd49fa4ca7ea2cb",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "df5b7efe00680b658834fadf8faa06689768de2c839fa9da410d9d2799135ec2",
      "newRevision": 3,
      "priorDefinitionSha256": "8f18055d5dbe75bb084e0e39ada61f7c4ef3fccd437b7d9e07258e3e6954f009",
      "priorRevision": 2,
      "reason": "continue the session that did the original brief"
    }
  ],
  "definitionSha256": "df5b7efe00680b658834fadf8faa06689768de2c839fa9da410d9d2799135ec2",
  "results": {
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": null,
    "consumedRevision": null,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": null,
    "scope": null,
    "status": "open",
    "summary": "Not yet executed."
  },
  "runs": [],
  "runtimeBindings": [
    {
      "bindingPoint": "admission",
      "phase": "generate",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "bindingPoint": "phase-start",
      "client": "claude",
      "effort": "high",
      "model": "claude-opus-5-6",
      "phase": "setup",
      "requestedSession": "new",
      "selectionRule": "new",
      "state": "deferred"
    },
    {
      "bindingPoint": "phase-start",
      "client": "claude",
      "effort": "xhigh",
      "model": "claude-opus-5-6",
      "phase": "domain",
      "requestedSession": "previous",
      "selectionRule": "previous",
      "state": "deferred"
    },
    {
      "bindingPoint": "phase-start",
      "client": "agy",
      "effort": "high",
      "model": "gemini-4-neon",
      "phase": "review",
      "requestedSession": "previous",
      "selectionRule": "previous",
      "state": "deferred"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
