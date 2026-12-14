# Spring Boot U31–U35 · Actuator reports and health checks

**5 merged pull requests · 20 claims · spring-projects/spring-boot**

## Objective

Can an operator reconstruct the context hierarchy, tell a bad filter from a failing endpoint and trust the health summary? Read the returned report or status through the same entry that the application exposes.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **U31** | [#50373](https://github.com/spring-projects/spring-boot/pull/50373) | Follow the parent links in a mappings report |
| **U32** | [#49942](https://github.com/spring-projects/spring-boot/pull/49942) | Classify a malformed environment filter as a request error |
| **U33** | [#50273](https://github.com/spring-projects/spring-boot/pull/50273) | Report the user’s settings through a class-based proxy |
| **U34** | [#51441](https://github.com/spring-projects/spring-boot/pull/51441) | LDAP health when the protocol version is absent |
| **U35** | [#50799](https://github.com/spring-projects/spring-boot/pull/50799) | Disabling overall gRPC health while keeping named services |

## Setup and shared fixtures

Use in-process endpoints and real response descriptors. Use separate IDs for parent and child contexts. For provider-backed checks, change only the provider response and retain the public health calculation. No live directory service or gRPC listener is required to read these results.

Use the Gradle wrapper at each pin. Start with `jobs/profiles/spring-projects/spring-boot.json` for the build JDK and the conditional buildSrc rule. Record any toolchain or dependency mismatch before using an alternative. Where the scenario requires a particular runtime or environment, verify it inside the observation process.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

For reports, record the exact keys and paths before rendering or normalization. For health checks, record status and details separately. A green top-level status alone cannot identify which contributor or option supplied it.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## U31 · spring-projects/spring-boot#50373 — Follow the parent links in a mappings report

A caller reconstructing the application context hierarchy from the mappings endpoint should find the immediate parent’s ID on each child.

**Merged [#50373](https://github.com/spring-projects/spring-boot/pull/50373)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a...9b00740823bf57ebd96c0c3b854625db39a89581) · [Routing](#comparison-index)

Parent `f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a` → landed `9b00740823bf57ebd96c0c3b854625db39a89581`

**Public scenario.** Give two refreshed `GenericApplicationContext` instances distinct IDs `P` and `C`, setting `P` as the parent of `C` before refreshing the child. Call `new MappingsEndpoint(List.of(), child).mappings().getContexts()`. Resolve each descriptor by its own ID and compare `getParentId()` with the live context’s `getParent()` chain. Close children first.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U31.1 · Intent | Read the descriptor keyed by `C` with the link `C → P`. | The ID is `C` → `P`. Both keys must resolve. | The two instances have different IDs and `child.getParent().getId()` is `P`. | A missing descriptor, a null child link or a self-reference on the merge. |
| U31.2 · Variation | Reverse only the direction of the link, making `P` the reporting child of `C`. | The ID under `P` is `P` → `C`. | Reversing the single relationship exchanges the two roles while retaining the same names. | The merged link still points at `P` or disappears. |
| U31.3 · Control | Ask the endpoint on `P` alone with no parent. | Both return one descriptor under `P` with a null parent ID. | The root has no outgoing edge. | An invented ancestor or an absent root. |
| U31.4 · Challenge | Add a leaf `L` under `C` in the original tree. Start at `L` and follow returned IDs, stopping at null or the first repeat. | The walk repeats `L` immediately → visits `L`, `C`, `P` in that order and stops at null. | Walking the independently built context references gives exactly two parent edges. | A loop, a missing key or a direct jump from `L` to `P` on the merge. |

**Evidence and limits.** Issue #50368 reports the self-link. The added test checks two contexts. Its path is under `module/` while this branch builds the endpoint under `spring-boot-project/`, so discovery by that module is uncertain. Merely counting returned contexts misses the bad edge.

**Technical notes.** Use the 3.5.x `spring-boot-actuator` module with Spring Context. An empty mapping provider list isolates hierarchy reporting. The walk uses keyed lookups and is independent of the report’s `HashMap` iteration.

**Earlier work and fixture.** `examples/621-boot-jersey-management-json` — Reuse independent report traversal. Follow context IDs from the leaf and record the first repeated or absent parent.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a/spring-boot-project/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/web/mappings/MappingsEndpoint.java) · [MappingsEndpoint.java](https://github.com/spring-projects/spring-boot/blob/9b00740823bf57ebd96c0c3b854625db39a89581/spring-boot-project/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/web/mappings/MappingsEndpoint.java) · [MappingsEndpointTests.java](https://github.com/spring-projects/spring-boot/blob/9b00740823bf57ebd96c0c3b854625db39a89581/module/spring-boot-actuator/src/test/java/org/springframework/boot/actuate/web/mappings/MappingsEndpointTests.java) · [spring-boot-project/spring-boot-actuator/build.gradle](https://github.com/spring-projects/spring-boot/blob/9b00740823bf57ebd96c0c3b854625db39a89581/spring-boot-project/spring-boot-actuator/build.gradle) · [Related #50368](https://github.com/spring-projects/spring-boot/issues/50368)

**Implementation Git blobs.** `3cc5c7deeb5b28b761e31d5c29f55c838a3edb90` → `119c5a4b7cf3052127d0591445a83d7b587be220`

## U32 · spring-projects/spring-boot#49942 — Classify a malformed environment filter as a request error

The environment endpoint should report an invalid regular expression as an `InvalidEndpointRequestException` and preserve the parser’s diagnosis.

**Merged [#49942](https://github.com/spring-projects/spring-boot/pull/49942)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/b36edad27d3139cbb0971de1224454311cf20bd4...a35de55979193dc307e136d457a53e8fdc4f8aae) · [Routing](#comparison-index)

Parent `b36edad27d3139cbb0971de1224454311cf20bd4` → landed `a35de55979193dc307e136d457a53e8fdc4f8aae`

**Public scenario.** Add a `MapPropertySource` named `sample` containing `demo.a=red` and `demo.b=blue` to a `StandardEnvironment`. Construct `new EnvironmentEndpoint(env, List.of(), Show.ALWAYS)`. Call `environment(pattern)`, recording the thrown type and cause or locating `sample` by name in `getPropertySources()` and reading its `getProperties()`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U32.1 · Intent | Pass the unmatched bracket `[` as the pattern. | A direct `PatternSyntaxException` → `InvalidEndpointRequestException` whose message contains `Failed to parse regular expression: [` and whose direct cause is a `PatternSyntaxException`. | Java rejects an unclosed character class. The endpoint’s request exception distinguishes bad input for the web adapter. | A normal report, an unwrapped parser exception or a missing cause on the merge. |
| U32.2 · Variation | Change only the pattern to `(`. | The parser exception escapes → a request exception wraps it and names `(`. | An unclosed group is a separate grammar error in Java regular expressions. | Only the bracket case is classified correctly or the diagnostic names the wrong pattern. |
| U32.3 · Control | Pass `^demo[.]a$`. | On both revisions `sample` contributes only `demo.a`, with value `red`. | Only the first fixture key matches the anchored expression. | Missing `demo.a`, an incorrect value or leakage of `demo.b`. |
| U32.4 · Challenge | Reuse one endpoint for `^demo[.]b$`, `[`, then `^demo[.]a$`. Read `getPattern()` from the direct or wrapped parse failure. | Both return only `demo.b=blue` then only `demo.a=red` on the successful calls. The intervening `[` is available directly → through the cause. | Each request supplies its own pattern. The failure must describe its own input without changing the fixture. | A stale filter on the last call or a parser diagnostic that cannot recover `[`. |

**Evidence and limits.** Issue #49884 and the PR describe the HTTP symptom. The pinned test verifies the bracket case at the endpoint boundary. Any generic failure would satisfy a throws-only check. These calls do not establish an HTTP status.

**Technical notes.** Use 3.5.x `spring-boot-actuator` and Spring Core. Restrict assertions to the named property source and use `Show.ALWAYS` for the two synthetic values. No web adapter is required.

**Earlier work and fixture.** `examples/621-boot-jersey-management-json` — Keep the management observation boundary. Inspect the directly thrown endpoint exception before inferring any status code.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/b36edad27d3139cbb0971de1224454311cf20bd4/spring-boot-project/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/env/EnvironmentEndpoint.java) · [EnvironmentEndpoint.java](https://github.com/spring-projects/spring-boot/blob/a35de55979193dc307e136d457a53e8fdc4f8aae/spring-boot-project/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/env/EnvironmentEndpoint.java) · [EnvironmentEndpointTests.java](https://github.com/spring-projects/spring-boot/blob/a35de55979193dc307e136d457a53e8fdc4f8aae/spring-boot-project/spring-boot-actuator/src/test/java/org/springframework/boot/actuate/env/EnvironmentEndpointTests.java) · [spring-boot-project/spring-boot-actuator/build.gradle](https://github.com/spring-projects/spring-boot/blob/a35de55979193dc307e136d457a53e8fdc4f8aae/spring-boot-project/spring-boot-actuator/build.gradle) · [Related #49884](https://github.com/spring-projects/spring-boot/issues/49884)

**Implementation Git blobs.** `fe17f7a8477ca5f2a57a4347b7c57de541870d20` → `dcdfa70aa0abf64b979a7012820f1af534c3a792`

## U33 · spring-projects/spring-boot#50273 — Report the user’s settings through a class-based proxy

Consumers of `configprops` should see the target bean’s configuration fields without the management properties contributed by a Spring AOP proxy.

**Merged [#50273](https://github.com/spring-projects/spring-boot/pull/50273)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/328c65daeaeaa3e821bf0264433fa078325d9922...c66ea4136776e91022faf8f0e9e1ac3b1b71f474) · [Routing](#comparison-index)

Parent `328c65daeaeaa3e821bf0264433fa078325d9922` → landed `c66ea4136776e91022faf8f0e9e1ac3b1b71f474`

**Public scenario.** Use `ApplicationContextRunner` with `@EnableConfigurationProperties` and a `@Bean` named `foo` annotated `@ConfigurationProperties("foo")`. Give its non-final `Foo` class writable `name` and `bar` properties, with `bar.name` initially `123456`. Return a `ProxyFactory` class-based proxy of `Foo` and register `new ConfigurationPropertiesReportEndpoint(List.of(), Show.ALWAYS)`. Read `configurationProperties().getContexts().get(context.getId()).getBeans().get("foo").getProperties()`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U33.1 · Intent | Bind `foo.name=fern` through one class-based proxy. | Expect extra AOP keys before → exactly `name=fern` and a `bar` map containing only `name=123456`. Check for `targetSource`, `exposeProxy` and `preFiltered` explicitly. | The fixture declares two writable application properties. The proxy implements the management interface independently of that schema. | A management key survives on the merge, or the endpoint replaces a real setting with an error. |
| U33.2 · Variation | Change only `foo.name` to `elm`. | Expect proxy metadata alongside `elm` → the same two clean fields with `name=elm` and unchanged `bar.name`. | Only one binding value changed. The nested default comes from the independent `Bar` instance. | The merged response shows `fern`, loses the nested default or includes proxy metadata. |
| U33.3 · Control | Return the plain `Foo` for `foo.name=fern`. | Both return just `name=fern` and `bar` with `name=123456`. | This direct instance supplies the reference schema and values without AOP. | The unproxied report differs in keys or bound values. |
| U33.4 · Challenge | Wrap the original proxy in a second class-based proxy and compare the map with the plain control. | Expect extra AOP properties before → full map equality with the plain control on the merge. | A second delegate layer adds no writable user setting. Equality against the plain result also catches missing nested data. | The single wrapper passes but the double wrapper leaves an extra key, omits a value or produces an error descriptor. |

**Evidence and limits.** Issue #50231 describes a refresh-scoped bean on Boot 4.0.6. The 3.5.x regression uses local class proxies and checks both one and two wrappers. The exact older key mix is a prediction for this smaller fixture. Looking for `name` alone misses the unwanted fields.

**Technical notes.** Use 3.5.x `spring-boot-actuator` with Spring AOP, Boot Test and the module’s Jackson 2 mapper. Set `ProxyFactory.setProxyTargetClass(true)` for each layer. Neither Spring Cloud nor a web server is needed.

**Earlier work and fixture.** `examples/621-boot-jersey-management-json` — Apply the report reader to configuration properties and preserve the exact nested keys from the application object.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/328c65daeaeaa3e821bf0264433fa078325d9922/spring-boot-project/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/context/properties/ConfigurationPropertiesReportEndpoint.java) · [ConfigurationPropertiesReportEndpoint.java](https://github.com/spring-projects/spring-boot/blob/c66ea4136776e91022faf8f0e9e1ac3b1b71f474/spring-boot-project/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/context/properties/ConfigurationPropertiesReportEndpoint.java) · [ConfigurationPropertiesReportEndpointSerializationTests.java](https://github.com/spring-projects/spring-boot/blob/c66ea4136776e91022faf8f0e9e1ac3b1b71f474/spring-boot-project/spring-boot-actuator/src/test/java/org/springframework/boot/actuate/context/properties/ConfigurationPropertiesReportEndpointSerializationTests.java) · [spring-boot-project/spring-boot-actuator/build.gradle](https://github.com/spring-projects/spring-boot/blob/c66ea4136776e91022faf8f0e9e1ac3b1b71f474/spring-boot-project/spring-boot-actuator/build.gradle) · [Related #50231](https://github.com/spring-projects/spring-boot/issues/50231)

**Implementation Git blobs.** `f6b90d8498553c2ddc7e1ffc163445d75c665093` → `e0966be4a74eecc03d3ec19172576bf5c74fff30`

## U34 · spring-projects/spring-boot#51441 — LDAP health when the protocol version is absent

A successful LDAP lookup should report `UP` even when the optional JNDI protocol version is unavailable.

**Merged [#51441](https://github.com/spring-projects/spring-boot/pull/51441)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/67d7523f522a6925ea4357da12ea3531ed18f628...fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220) · [Routing](#comparison-index)

Parent `67d7523f522a6925ea4357da12ea3531ed18f628` → landed `fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220`

**Public scenario.** Pass a recording `LdapOperations` double to `new LdapHealthIndicator(operations)`. Complete `executeReadOnly` normally with null and call `health()`. Read `getStatus()` and `getDetails()` together and count read operations. Use a fresh result for each call.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U34.1 · Intent | Return null from one successful read. | `UNKNOWN` → `UP`, with one read and no `version` key on either side. | Success establishes that the operation completed. There is no version value to publish. | The merge remains unknown, fabricates a version or never performs the read. |
| U34.2 · Variation | Change only the read result to the string `"3"`. | Both make one read and return `UP` with `version` equal to the string `"3"`. | A reported protocol version is valid detail and must retain its value and type. | The merge omits the field or converts it to a number. |
| U34.3 · Control | Have the read throw Spring LDAP’s `CommunicationException` wrapping a JNDI communication error with message `Connection failed`. | Both report `DOWN` with `error` containing `Connection failed` and no version. | The indicator’s exception path must distinguish failure from an absent optional result. | An exception escapes, or a failed connection reports success. |
| U34.4 · Challenge | On one indicator make the double actually run the supplied `ContextExecutor` against a `DirContext` whose environment first contains `java.naming.ldap.version=3` and then lacks that key. Call `health()` twice. | `UP` with version then `UNKNOWN` without it → `UP` twice, with the detail only on the first call. Each call reads the environment. | The JNDI attribute is per lookup. The first response cannot supply a value for the next one. | The second result retains `3`, skips the executor or still reports `UNKNOWN` on the merge. |

**Evidence and limits.** The PR reports the parent’s default status and adds a null-return regression to `LdapHealthIndicatorTests`. Those tests also cover success and failure with a mocked template. The two-call executor history is an extension. Checking details alone misses the status change.

**Technical notes.** Use `module/spring-boot-ldap` with `org.springframework.ldap:spring-ldap-core`, the optional `spring-boot-health` module and JNDI. An in-memory `Hashtable` supplies the directory environment. The public indicator and executor require no LDAP server.

**Earlier work and fixture.** `examples/622-boot-mongo-health-commands` — Adapt the provider recorder to LDAP. Check details and the next call on one health indicator.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/67d7523f522a6925ea4357da12ea3531ed18f628/module/spring-boot-ldap/src/main/java/org/springframework/boot/ldap/health/LdapHealthIndicator.java) · [LdapHealthIndicator.java](https://github.com/spring-projects/spring-boot/blob/fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220/module/spring-boot-ldap/src/main/java/org/springframework/boot/ldap/health/LdapHealthIndicator.java) · [LdapHealthIndicatorTests.java](https://github.com/spring-projects/spring-boot/blob/fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220/module/spring-boot-ldap/src/test/java/org/springframework/boot/ldap/health/LdapHealthIndicatorTests.java) · [module/spring-boot-ldap/build.gradle](https://github.com/spring-projects/spring-boot/blob/fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220/module/spring-boot-ldap/build.gradle)

**Implementation Git blobs.** `df021b8430bb02680ed60eaeba14875d24bf271b` → `b2e03465d6bdffa342e8670b1a61d41954e22f5f`

## U35 · spring-projects/spring-boot#50799 — Disabling overall gRPC health while keeping named services

Turning off overall health should remove the server-wide update and stop it from evaluating unrelated contributors. Explicit service checks should keep working.

**Merged [#50799](https://github.com/spring-projects/spring-boot/pull/50799)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/d107f342f06ba4cc6b95cacc0e1bf91d646406d1...ace30667b88cb92237105522fc48e8d9fbe1ca5c) · [Routing](#comparison-index)

Parent `d107f342f06ba4cc6b95cacc0e1bf91d646406d1` → landed `ace30667b88cb92237105522fc48e8d9fbe1ca5c`

**Public scenario.** Use `ApplicationContextRunner` with `HealthContributorRegistryAutoConfiguration` and `GrpcServerHealthAutoConfiguration`. Set `spring.grpc.server.health.enabled=true` and `spring.grpc.server.health.include-overall-health=false`. Register only two counting `HealthIndicator` beans named `orders` and `mail`, both returning `UP`. Inspect `HealthCheckedGrpcComponents.getServer()`, reset counters, then call `GrpcServerHealth.update` once with a recording `BiConsumer`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U35.1 · Intent | Disable overall health with no named service entries. | A server component, one `("", SERVING)` callback and one call to each indicator → null server, no callback and zero calls to either indicator. | `getServer()` documents null for no overall health. With no named consumers there is no work requiring a contributor result. | The merge suppresses the callback but still invokes an indicator, or publishes the empty service name. |
| U35.2 · Variation | Change only `include-overall-health` to `true`. | Both have a server component, emit just `("", SERVING)` and invoke each indicator once. | The overall component includes every contributor. Both report `UP`. | The merge suppresses all reporting or evaluates a contributor twice. |
| U35.3 · Control | Leave the property unset with the same two indicators and no named services. | Both accept `orders` and `mail` via `getServer().isMember` and produce one `("", SERVING)` update. | Existing configuration defaults to overall health reporting. | Omitting the property behaves like explicit opt-out. |
| U35.4 · Challenge | Keep overall health disabled and set `spring.grpc.server.health.service.checkout.include=orders`. Read `getService("checkout")` and update once. | Both include `orders` and exclude `mail` for checkout. Parent emits `("", SERVING)` then `("checkout", SERVING)` and reads each indicator once. Merge emits only checkout, reads orders once and never reads mail. | Named service membership is independent of overall reporting. The updater shares results for the same contributor within a single pass. | The merge drops checkout or still consults mail, or the parent repeats the orders lookup. |

**Evidence and limits.** Issue #50791 reports unnecessary contributor calls. The PR adds checks for a null server and empty update output. Those assertions alone would miss an implementation that evaluates everything and discards the result. The counters and named service trace are additional predictions.

**Technical notes.** Use `module/spring-boot-grpc-server` with `spring-boot-health`, Spring gRPC Core, `io.grpc:grpc-services` and Boot Test. Leave scheduler auto-configuration out and invoke the update directly. No gRPC server, timer or mail connection is needed.

**Earlier work and fixture.** `examples/618-boot-liveness-group-status` — Reuse the distinction between an overall aggregate and a named group. Count gRPC health updates and provider calls independently.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/d107f342f06ba4cc6b95cacc0e1bf91d646406d1/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/health/AutoConfiguredHealthCheckedGrpcComponents.java) · [AutoConfiguredHealthCheckedGrpcComponents.java](https://github.com/spring-projects/spring-boot/blob/ace30667b88cb92237105522fc48e8d9fbe1ca5c/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/health/AutoConfiguredHealthCheckedGrpcComponents.java) · [GrpcServerHealthAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/ace30667b88cb92237105522fc48e8d9fbe1ca5c/module/spring-boot-grpc-server/src/test/java/org/springframework/boot/grpc/server/autoconfigure/health/GrpcServerHealthAutoConfigurationTests.java) · [module/spring-boot-grpc-server/build.gradle](https://github.com/spring-projects/spring-boot/blob/ace30667b88cb92237105522fc48e8d9fbe1ca5c/module/spring-boot-grpc-server/build.gradle) · [Related #50791](https://github.com/spring-projects/spring-boot/issues/50791)

**Implementation Git blobs.** `bdee841ba6655b97acbaa7f7b7a27fba2207f5db` → `cb088ecb0e939f3401d8205089e6f19d6b135a92`

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| U31 | `subject-af0190bfc1b8` | 2 | `e6210d9139ee3a32302ef03d420bc56acca6670db7c470000b73b6dc8bad6a16` |
| U32 | `subject-af0190bfc1b8` | 2 | `747bdb171c0f4f03bc34d7315a9f56c0516c0783d569cf60a8cf521b76e54ca1` |
| U33 | `subject-af0190bfc1b8` | 2 | `59f4269bb013aef9ed1b7a6a6d299adf70cbccecb24ca6b6dfc4dbc3ef7fde34` |
| U34 | `subject-af0190bfc1b8` | 2 | `f40ee1e5cc75bc2347f5c27b71b00f84262c7c313e4bfd5bf923ebd982c2f479` |
| U35 | `subject-af0190bfc1b8` | 3 | `4a58fc10f6d4eedbf865f66277e7184d1fe3b621a856a71c9e15c01a5f90bb43` |

## Stopping point

Account for all five comparisons and all 20 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.
