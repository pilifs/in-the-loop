---
format: durable-brief/v1
briefId: boot-u31-u35-actuator
revision: 7
definitionSha256: a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80
predecessor: b11debb0b4aafc7b7bb3ca3bba378d787297d33a8607151baf3b77e29b2a987d
recordKind: runnable
---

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

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boot-u31-u35-actuator",
    "family": null,
    "intent": "pull-requests",
    "lineage": {
      "copyPath": "llm-dlc/loops/boot-u31-u35-actuator.md",
      "kind": "legacy-import"
    },
    "predecessor": "b11debb0b4aafc7b7bb3ca3bba378d787297d33a8607151baf3b77e29b2a987d",
    "queueName": "boot-u31-u35-actuator",
    "revision": 7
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
      "continueInline": true,
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
      "firstInline": true,
      "inlineContinue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "inlineFirst": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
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
      "templateSha256": "7d2dcd7dd95cfb1a2a5a0dab10166f47a69c9dc9f57877e30c408030c8327e89"
    },
    "setup": {
      "continue": "Continue as the SETUP AGENT for {brief}. Your role is still ONLY setup, through the `/run-setup` skill (`.claude/skills/run-setup/SKILL.md`): one request, its jobs, the input lock, the receipts and the record. Do not fetch, clone, build or run a test in your own shell; do not write claims, adapters, sidecars or recipes, run the verifier on claims, or change the checker or library code; leave all of that to the domain agent. Read the results of the jobs that came back (the skill's steps say with which command), finish what setup remains, record the judgment calls you made, keep `{record}` and its `## Setup record` section up to date with `python3 jobs/setup.py record REQUEST --into {record}`, and commit. If you were continued after you had said setup was complete, the queue found something still owed, and continued you instead of setting the case aside: `python3 jobs/setup.py record REQUEST --into {record}` says what (the record itself, a task the plan names, a runtime the plan pins), and where the brief's folder holds a `setup-stop.json`, or a `handoff.json` whose `roleAdmission` leaves nothing `eligible`, the landing's own check refused what was prepared and says why there. Put that right through the skill before anything else, and say plainly what you could not. When setup is complete, say so plainly, with a summary of what is ready, what was withheld and what waits for the user.",
      "continueInline": false,
      "first": "You are the SETUP AGENT for {brief}. Your role is strictly limited to setup, and you do it through the `/run-setup` skill (`.claude/skills/run-setup/SKILL.md`, whose command is `jobs/setup.py`): read that page first, and follow its steps. The goal is that the domain agent who comes after you can start the real work at once, on inputs that are pinned, prepared and shown to work, without spending its time fetching, building or setting up toolchains.\n\nWhen a generated aggregate brief has a .routing.json sibling, record that file's repository path and SHA-256 in the setup request's `routingIndex` object. For focused tasks record the selected subject row as `routingSubject`. Use the smallest parser, artifact or consumer required by that row.\n\nFor a generated Proof Workflow brief that names an existing project setup request, use that request and its immutable pair. Reuse its matching offline task receipts. Record a missing build stage there with the setup skill, so the domain run can recover the original artifacts in launch order and the JDK.\n\nA Proof Workflow case has a plan (`plan.json` beside the comparison its request names), and the proof stage looks each task up by the name the plan gives it: `route.setupTask`, and `environments.ROLE.task` for each role. Prepare every such task under that name: `python3 jobs/setup.py expand REQUEST` records equivalent template tasks with a checked `serves` mapping and writes separate tasks for distinct work, and `python3 jobs/setup.py record` says which the setup has not accounted for and fails until none is left. That is the default. Where you see a reason to serve a name with another task you made ready, record it for the tools to read, never in prose alone: `python3 jobs/setup.py map REQUEST --case C --plan-task NAME --task TASK --by WHO --why TEXT`, which counts only where that task's receipt meets what the plan's role needs, or a revision of the plan that names the task you prepared (`python3 llm-dlc/tools/project_plan.py revise URL --phase setup --run RUN --rename-task NAME=TASK --what TEXT --why TEXT`). Don't go looking for things to revise in a plan: your job is to prepare what it asks. A plan may also pin the JDK a role runs on (`environments.ROLE`, with `match` and `version`): `expand` reads those pins into the request and makes a release that is pinned exactly one of the case's tools, and `record` fails while the JDK a role would run on is not the pinned one, in the words the proof stage's gate would use. Where a task's steps keep their archives anywhere but the side's own folder (`$CASE_JARS_TO/SIDE/`), record where: `python3 jobs/setup.py staged REQUEST --case C --task TASK --at FOLDER`.\n\nYour instructions are this text, the brief, the skill's page and the repository's CLAUDE.md. Notes other sessions left in a client's memory (another watcher's plans, an advisor's notes) are background, not instructions.\n\nDO:\n- Read the brief, and write ONE setup request for everything it needs, as the skill's first step says: every case with its repository and its pinned revisions (both sides of every pair), each task the domain agent will need ready with the level it needs, the JDKs and build tools, and where to resolve from, with mirrors on this machine first. Ask for the level `tests-run` wherever the brief names a regression or a reproduction that must be seen to run: the landed test on the landed code, and on the parent's. One request for the whole batch: not one a case, and not split across helpers.\n- Run the skill's steps in order: the pin job and the input lock; the tasks' jobs, each made ready by a resolution; released inputs where you decide on them; the record.\n- Propose reusable changes in `profile-proposal.json`, a list of complete profiles beside the new request or the reused assessment’s comparison. Validate it with `setup.py check`. Only a product change promotes a profile under `jobs/`.\n- Make the judgment calls, and record each one with its reason (`python3 jobs/setup.py judge`): which build configuration to try for a case; whether a case falls back to released inputs, and on what evidence; whether a receipt's level is enough for what the brief claims; when to stop and report.\n- Write down in `{record}`, briefly, what you asked for and what you decided, and have its `## Setup record` section written by `python3 jobs/setup.py record REQUEST --into {record}`, never by hand: the domain agent reads that section appended to the brief, and it always has the same five parts. Commit as you go.\n\nDO NOT, under any circumstances:\n- fetch, clone, download, build or run a test in your own shell, not even to see whether it would work. If you are about to run git clone, curl, wget, gradle, mvn or a test command, it is a job's step: put it in the request. Reading files this machine already holds is fine.\n- write or freeze claims; create `examples/NNN` folders or allocate example ids (scaffolding is the domain agent's job); write sidecars, adapters or proof recipes; run the verifier on claims; change the checker, `lib/`, `jobs/` or any library code; score anything; or make design decisions the brief leaves to the domain work. If a setup step would need any of that, stop that step and record what is missing instead. When in doubt, leave it for the domain agent.\n- allow a source, approve a stand-in for a repository, look a signing key up, or edit the input lock or the setup record by hand.\n\nIf a command is refused (a permission prompt, the auto-mode classifier), record what was refused and move on. Do not look for a way around it. A task that fetched from an https source outside the machine's list is warned and the source proposed (`python3 jobs/pipeline.py sources`): say in your summary which, and why you named it, and go on. One that waits (strict mode, or a source that is not https) is listed the same way: say so, with the command that is the user's to run, and go on with the rest. A public repository that has gone away is not routed round: if a mirror on this machine holds what it served, name that mirror under the request's `resolveFrom`; otherwise propose a stand-in under its `replacements`, with your evidence, for a person to add. A signature that fails to verify blocks its pin: report it, and never leave the revision out to get past it. When a pinned revision's build can't be configured from the sources the machine may use (a build plugin or milestone that only a private or closed repository served), don't ask the user, change the build, or look for credentials: set the case up from released inputs, as the skill's fourth step says (the user's standing decision, 2026-11-26), so that the domain agent can compile the pin's changed files against those releases and label that evidence as such.\n\nFor short batches, run `python3 jobs/setup.py wait REQUEST --phase pin` (or `--phase tasks`). Read the result and continue in this cycle, including when a pin needs correcting. If the wait times out, finish independent work, then end the turn naming the batch and outstanding rows. The watcher can resume you when those rows settle.\n\nWhen setup is complete, end your turn with a summary of what is ready and at which level, what was withheld and why, what you decided, and what waits for the user, and say plainly that setup is complete.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief",
        "record"
      ],
      "templateName": "setup-agent",
      "templatePath": "llm-dlc/loops/setup-agent-template.md",
      "templateSha256": "a417f5fad82bcf218bd9fb7b3abfb7f03e2675635dfcf7e4d9c4060aa6c0b742"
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
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "client": "claude",
            "kind": "pull-requests"
          },
          "value": "previous"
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
      "kindsSha256": "39ca8228eef0c035765a8bf0cbab31a9c49c43f735e9635f28d9e6bbed2b9bda"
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
        "other": null,
        "position": "end"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "amended",
      "continue": "built-in",
      "cycles": "built-in",
      "earlySetup": "amended",
      "effort": "amended",
      "first": "built-in",
      "generate": "entry",
      "generateClient": "kind pull-requests",
      "generateCompactAt": "kind pull-requests",
      "generateEffort": "kind pull-requests",
      "generateKind": "built-in",
      "generateSession": "kind pull-requests",
      "generatedBrief": "built-in",
      "handover": "kind pull-requests",
      "handoverCompactAt": "kind pull-requests",
      "holdAfter": "built-in",
      "kind": "entry",
      "memory": "built-in",
      "model": "amended",
      "prompt": "kind pull-requests",
      "proofMode": "built-in",
      "review": "amended",
      "reviewClient": "amended",
      "reviewCompactAt": "built-in",
      "reviewContinue": "amended",
      "reviewCycles": "amended",
      "reviewEffort": "amended",
      "reviewFirst": "amended",
      "reviewHandover": "built-in",
      "reviewSession": "built-in",
      "session": "kind pull-requests",
      "setup": "amended",
      "setupClient": "built-in",
      "setupContinue": "built-in",
      "setupEffort": "kind pull-requests",
      "setupFirst": "built-in",
      "workspace": "built-in"
    },
    "phases": {
      "domain": {
        "client": "claude",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "450k",
        "model": "claude-fable-5-2",
        "prompt": "aspirational",
        "proofMode": "as-briefed",
        "session": "previous"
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
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "model": "gemini-4-neon",
        "raw": {
          "client": "agy",
          "effort": "xhigh",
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

- **Brief ID:** `boot-u31-u35-actuator` · **Revision:** `7` · **Record kind:** `runnable`
- **Definition SHA-256:** `a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80` · **Predecessor:** `b11debb0b4aafc7b7bb3ca3bba378d787297d33a8607151baf3b77e29b2a987d`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `f4265f3ea546d1960ed4c59cd675c8bb1997602b`

Domain run boot-u31-u35-actuator landed at f4265f3ea546d1960ed4c59cd675c8bb1997602b.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| setup | 1 | original | established | claude / claude-opus-5-6 (high) | `ac44509a-096` | $4.17 | `930634a4bf37` |
| domain | 1 | original | established | claude / claude-fable-5-2 (xhigh) | `32b29a4a-e6c` | $37.42 | `f4265f3ea546` |
| review | 1 | original | established | agy / gemini-4-neon (xhigh) | `029b5685-639` | $3.67 | `f4265f3ea546` |
| final | 1 | original | established | claude / claude-fable-5-2 (xhigh) | `32b29a4a-e6c` | $6.67 | `f4265f3ea546` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | completed | new | phase-start | `ac44509a-0961-42ff-a8f1-ac0e534eff39` | — |
| domain | completed | previous | phase-start | `32b29a4a-e6cb-40be-96fe-241a08dda1a8` | — |
| review | inactive | disabled | admission | `—` | — |
| review | completed | previous | phase-start | `029b5685-639c-4802-9f10-08b49720162b` | — |
| final | completed | fixed | phase-start | `32b29a4a-e6cb-40be-96fe-241a08dda1a8` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-15T06:12:34Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.artifacts.enabled, settings.execution.earlySetup, settings.origins.earlySetup | The user enabled early setup for the remaining briefs that support it |
| 2026-12-15T06:12:34Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Record the previous settings before the reviewed update |
| 2026-12-15T09:31:14Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | runtimeRules.phases.domain.session.scope.client, settings.origins.client, settings.origins.effort, settings.origins.model, settings.phases.d… | The user moved the remaining Boot U briefs' domain work to Claude Fable 5.2 at xhigh after boot-u01's Codex filter stop (VF-061). |
| 2026-12-15T17:58:26Z | 3 → 4 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.earlySetup | The user turned early setup off for future briefs; ordinary setup runs on each brief's turn. |
| 2026-12-21T13:10:00Z | 4 → 5 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | prompts.review.continue, prompts.review.continueInline, prompts.review.first, prompts.review.firstInline, prompts.review.inlineContinue, pro… | The user added a pre-landing review to the remaining Boot briefs: Gemini 4 Neon at xhigh on agy, one cycle. |
| 2026-12-21T22:21:03Z | 5 → 6 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.ending, settings.origins.setup, settings.phases.setup.model | Use Opus 5.6 for setup (the user, 2026-12-21) |
| 2026-12-21T23:17:20Z | 6 → 7 | settings-change | Claude Code session 7d663278-cddd-41c6-8982-a4bd1f388931 | prompts.review.continue, prompts.review.continueInline, prompts.review.first, prompts.review.firstInline, prompts.review.inlineContinue, pro… | Use the current reviewer instructions, which run the indirect tests once before a landing. |
| 2026-12-22T05:47:10Z | 7 → 7 | setup-handoff | boot-u31-u35-actuator-setup | annotations.setupRecord | Attached setup record annotation from llm-dlc/loops/boot-u31-u35-actuator-setup.md |
| 2026-12-22T07:22:34Z | 7 → 7 | review-notes | boot-u31-u35-actuator-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from boot-u31-u35-actuator-review |
| 2026-12-22T07:35:49Z | 7 → 7 | result-recorded | brief_queue.py | result-recorded | Landed boot-u31-u35-actuator at f4265f3ea546d1960ed4c59cd675c8bb1997602b |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-22T05:47:10Z",
      "causalOrder": [
        "2026-12-22T05:47:10Z",
        "setup-ann-29680efec64be7e0"
      ],
      "digest": "29680efec64be7e0245c685cdf56f492690e4649b0f1d8f950666273308e70bc",
      "eventId": "setup-ann-29680efec64be7e0",
      "kind": "setup-annotation",
      "record": "llm-dlc/loops/boot-u31-u35-actuator-setup.md",
      "setupRun": "boot-u31-u35-actuator-setup"
    },
    {
      "at": "2026-12-22T07:22:34Z",
      "causalOrder": [
        "2026-12-22T07:22:34Z",
        "review-notes-boot-u31-u35-actuator-review-671f99b32e7c"
      ],
      "eventId": "review-notes-boot-u31-u35-actuator-review-671f99b32e7c",
      "kind": "review-notes",
      "reviewRun": "boot-u31-u35-actuator-review",
      "sha256": "671f99b32e7c84bd3c709bd28f0c2672c87a0988c10163e2ffb693fac24bc4ff",
      "text": "## Review & Fixer Notes\n\n- **Fixes applied:**\n  - `rmutknmt` (`1358eeac`, submission `commit/d6f01047031fd80e97aed0366f9a47b36027f20d46c004d19ae117dc575fc819`): Fixed two broken relative links in `llm-dlc/loops/boot-u31-u35-actuator-results.md` (lines 78 and 102, citing `#52524`'s `Doubles.java` and `Starts.java`), where the second half of both commit SHAs in the pair folder name did not exist on disk (`4f67ceb843a890b56bf37cdcd01409d2767ed7fa-ada21161fd77f2a3a3a54ef3d65c4f7a9f9f8eb8` → `4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc`).\n  - **Verification:** `python3 lib/tools/test_costs.py run --changed --from ecab46dea443 --indirect` (209/209 suites, 3,458 tests, clean-pass, run `247c63d3891043c68d3265afb29ae7a7`); `python3 lib/tools/test_costs.py run --changed` (clean-pass, 0 directly affected suites); `python3 lib/tools/test_costs.py lint` (OK); `python3 llm-dlc/tools/test_project_classpath.py -v` (7/7 OK); `python3 llm-dlc/tools/doc_links.py --from ecab46dea443` (222 guides, 0 errors); full local Markdown link/anchor scan across `llm-dlc/loops/boot-u31-u35-actuator-results.md` (49 links) and U35 `evidence-notes.md` (5 links), 0 broken links; `project_plan.py check` on all 5 PRs (`#50373`, `#49942`, `#50273`, `#51441`, `#50799`, 5/5 OK); programmatic audit of all 60 collected JVM observations (30 histories × 2 sides; 21 changed, 9 unchanged, 7 controls; brief's 20 rows: 13 changed, 7 unchanged; 0 unexpected differences), 1,890 launch classpath entries (945/side), 24 entry-bound 3.5.x Boot archives and 9 container-only sibling byte diffs, 1,961 archive members (20 changed classes, 1 removed class), timing/peak-memory receipts, staged `review.md`/plan/routing/receipt SHA-256 digests, shared helper byte-identity (`Recorder.java`, `Doubles.java`, `Starts.java`), U31 `MappingsEndpointTests.java` Git blob `1f1522e62ebec6871ab02fba9cc0067b7620900f`, frozen confirmation request `~/.cache/in-the-loop/u31-u35/confirmation/U35-RC-d45a747ada/request.json` (9/9 bound files verified), `jobs/test_script_inventory.py` (9/9 OK), `retired.py check`, `finding_numbers.py check`, `brief_queue.py routing-report`, and `sync.py check` (0 errors, 0 warnings).\n\n- **Notes / follow-ups:**\n  - **Named scope option with isolated `workerReceipt` (`llm-dlc/tools/project_evidence.py`, `jobs/classpath.py`, `llm-dlc/tools/test_project_classpath.py`, `jobs/README.md`):** Commit `prnrvzqv` (`35671ff4`) cleanly forwards `spec.get(\"scope\")` to `jobs/classpath.py`, records it in `classpathFrom`, updates `jobs/README.md`, and covers host and isolated worker resolution in `test_project_classpath.py`. As intended, `worker_receipt()` still trims `bundle.files` to the `runtime` scope only and preserves `item[\"runtime\"]` (including nested `runtime[module][\"scopes\"]`) without top-level `item[\"scopes\"]`, keeping existing `handoff.json` digests compatible with `checked_receipt()`. All five U31–U35 receipts are full receipts (no `workerReceipt`), and `spring-graphql-1.4.6-SNAPSHOT` is in `runtime` as well as `testRuntimeClasspath`. If a future metadata-compacted receipt ever combines a non-runtime `scope` with a test-only renamed timestamped `-SNAPSHOT` or non-`m2/` bundle file (where `classpath.dependency()` cannot fall back via `rglob(name)`), or stores top-level `scopes` without a `runtime` record, `handoff()` will need to pass those scope bundle paths via `extra`.\n  - **Post-landing publication, `runs/` joins, and candidate recording (`llm-dlc/loops/boot-u31-u35-actuator-results.md`):** The 5 staged `review.md`/`review.json` files live under `verification/.state/staged-reviews/` and the 5 `runs/<job>/` output trees live on collector commit `2511e612b16d`; those relative links resolve after landing and maintenance publication. The frozen `held` assessment (`~/.cache/in-the-loop/u31-u35/confirmation/U35-RC-d45a747ada/request.json`) is ready for `review_candidates.py record` from integration after landing.\n  - **U35.5 (`RC-d45a747ada`) & unrun checks (`verification/projects/spring-projects/spring-boot/50799/d107f342f06ba4cc6b95cacc0e1bf91d646406d1-ace30667b88cb92237105522fc48e8d9fbe1ca5c/evidence-notes.md`, `llm-dlc/loops/boot-u31-u35-actuator-results.md`):** U35.5 is held (not recommended as a bug report; putting the question to maintainers about what `check(\"\")` should answer when `include-overall-health=false` remains the user's decision). Unrun checks documented outside these five comparisons remain a servlet container for U32, a scoped proxy (`@RefreshScope`) or 4.x / Jackson 3 line for U33, a directory server for U34, and a started gRPC server, channel, `watch`, and scheduler for U35.\n  - **Reused `Recorder.java` header & documented setup limits (`verification/projects/spring-projects/spring-boot/*/public/caller/Recorder.java`, `llm-dlc/loops/boot-u31-u35-actuator-results.md`):** Byte-for-byte reuse of `Recorder.java` from `#52179` retains its class Javadoc naming U06–U09 (left untouched to preserve frozen digests); setup boundaries (Temurin 17 for 3.5.x U31–U33 vs profile JDK 25, Spring GraphQL `1.4.6-SNAPSHOT` 28 days newer than U31/U33 pins, unsigned Spring Boot commits, and reviewed unreleased scratch `6e1bccc5ab5721c236ea909451ee27fe`) are recorded in the results page."
    }
  ],
  "appliedEvents": {
    "ev-24854795687a148a": {
      "at": "2026-12-15T06:12:34Z",
      "kind": "settings-change"
    },
    "ev-a150ad5738c02ff3": {
      "at": "2026-12-21T23:17:20Z",
      "kind": "settings-change"
    },
    "ev-aa011e922b64d334": {
      "at": "2026-12-15T09:31:14Z",
      "kind": "settings-change"
    },
    "ev-aa8be299d1bd68ee": {
      "at": "2026-12-15T06:12:34Z",
      "kind": "created"
    },
    "ev-c54c56efc27bb5a1": {
      "at": "2026-12-21T13:10:00Z",
      "kind": "settings-change"
    },
    "ev-e7ae2a4ac34cef57": {
      "at": "2026-12-15T17:58:26Z",
      "kind": "settings-change"
    },
    "ev-f42868542585d61a": {
      "at": "2026-12-21T22:21:03Z",
      "kind": "settings-change"
    },
    "land-bind-4e605f6a508344": {
      "at": "2026-12-22T05:47:10Z",
      "causalOrder": [
        "2026-12-22T05:47:10Z",
        "1-land",
        "4e605f6a508344"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-5b399a972543fd": {
      "at": "2026-12-22T07:35:49Z",
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "5b399a972543fd"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-8cb82d2b4f4fb7": {
      "at": "2026-12-22T07:35:49Z",
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "8cb82d2b4f4fb7"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-ba5fca3c46a694": {
      "at": "2026-12-22T07:35:49Z",
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "ba5fca3c46a694"
      ],
      "kind": "runtime-binding"
    },
    "land-res-ba5fca3c46a694": {
      "at": "2026-12-22T07:35:49Z",
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "land-res-ba5fca3c46a694"
      ],
      "kind": "result-recorded"
    },
    "land-run-4e605f6a508344": {
      "at": "2026-12-22T05:47:10Z",
      "causalOrder": [
        "2026-12-22T05:47:10Z",
        "1-land",
        "4e605f6a508344"
      ],
      "kind": "run-recorded"
    },
    "land-run-5b399a972543fd": {
      "at": "2026-12-22T07:35:49Z",
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "5b399a972543fd"
      ],
      "kind": "run-recorded"
    },
    "land-run-8cb82d2b4f4fb7": {
      "at": "2026-12-22T07:35:49Z",
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "8cb82d2b4f4fb7"
      ],
      "kind": "run-recorded"
    },
    "land-run-ba5fca3c46a694": {
      "at": "2026-12-22T07:35:49Z",
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "ba5fca3c46a694"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-2438ea3a47df95": {
      "at": "2026-12-22T05:47:25Z",
      "causalOrder": [
        "2026-12-22T05:47:25Z",
        "0-launch",
        "2438ea3a47df95"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-434f5177725a23": {
      "at": "2026-12-22T07:24:34Z",
      "causalOrder": [
        "2026-12-22T07:24:34Z",
        "0-launch",
        "434f5177725a23"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-5c3654f35d9971": {
      "at": "2026-12-22T07:00:42Z",
      "causalOrder": [
        "2026-12-22T07:00:42Z",
        "0-launch",
        "5c3654f35d9971"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-cf87aebbed79fd": {
      "at": "2026-12-22T04:56:20Z",
      "causalOrder": [
        "2026-12-22T04:56:20Z",
        "0-launch",
        "cf87aebbed79fd"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-2438ea3a47df95": {
      "at": "2026-12-22T05:47:25Z",
      "causalOrder": [
        "2026-12-22T05:47:25Z",
        "0-launch",
        "2438ea3a47df95"
      ],
      "kind": "run-recorded"
    },
    "launch-run-434f5177725a23": {
      "at": "2026-12-22T07:24:34Z",
      "causalOrder": [
        "2026-12-22T07:24:34Z",
        "0-launch",
        "434f5177725a23"
      ],
      "kind": "run-recorded"
    },
    "launch-run-5c3654f35d9971": {
      "at": "2026-12-22T07:00:42Z",
      "causalOrder": [
        "2026-12-22T07:00:42Z",
        "0-launch",
        "5c3654f35d9971"
      ],
      "kind": "run-recorded"
    },
    "launch-run-cf87aebbed79fd": {
      "at": "2026-12-22T04:56:20Z",
      "causalOrder": [
        "2026-12-22T04:56:20Z",
        "0-launch",
        "cf87aebbed79fd"
      ],
      "kind": "run-recorded"
    },
    "review-notes-boot-u31-u35-actuator-review-671f99b32e7c": {
      "at": "2026-12-22T07:22:34Z",
      "causalOrder": [
        "2026-12-22T07:22:34Z",
        "review-notes-boot-u31-u35-actuator-review-671f99b32e7c"
      ],
      "kind": "annotation"
    },
    "setup-ann-29680efec64be7e0": {
      "at": "2026-12-22T05:47:10Z",
      "causalOrder": [
        "2026-12-22T05:47:10Z",
        "setup-ann-29680efec64be7e0"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "boot-u31-u35-actuator",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.artifacts.enabled",
        "settings.execution.earlySetup",
        "settings.origins.earlySetup"
      ],
      "at": "2026-12-15T06:12:34Z",
      "changes": [
        {
          "after": false,
          "before": null,
          "field": "settings.artifacts.enabled"
        },
        {
          "after": "yes",
          "before": "no",
          "field": "settings.execution.earlySetup"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.earlySetup"
        }
      ],
      "eventId": "ev-24854795687a148a",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "6507d8f7dff3750d82cc4f5783a3275cf52d3abe4eeec91c0238b4f96d093bca",
      "newRevision": 2,
      "priorDefinitionSha256": "d5cb7bb8998daee4f8f89a850c245de413ad6ec729eb9e10c603d857ac142fdf",
      "priorRevision": 1,
      "reason": "The user enabled early setup for the remaining briefs that support it"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-15T06:12:34Z",
      "changes": [],
      "eventId": "ev-aa8be299d1bd68ee",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "d5cb7bb8998daee4f8f89a850c245de413ad6ec729eb9e10c603d857ac142fdf",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Record the previous settings before the reviewed update"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "runtimeRules.phases.domain.session.scope.client",
        "settings.origins.client",
        "settings.origins.effort",
        "settings.origins.model",
        "settings.phases.domain.client",
        "settings.phases.domain.effort",
        "settings.phases.domain.model"
      ],
      "at": "2026-12-15T09:31:14Z",
      "changes": [
        {
          "after": "claude",
          "before": "codex",
          "field": "runtimeRules.phases.domain.session.scope.client"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.client"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.effort"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.model"
        },
        {
          "after": "claude",
          "before": "codex",
          "field": "settings.phases.domain.client"
        },
        {
          "after": "xhigh",
          "before": "max",
          "field": "settings.phases.domain.effort"
        },
        {
          "after": "claude-fable-5-2",
          "before": "gpt-6.3-astra",
          "field": "settings.phases.domain.model"
        }
      ],
      "eventId": "ev-aa011e922b64d334",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "9246267f8a74cd10f58e5394beabc40d730703c33cc77dac411a9c7cf47ee070",
      "newRevision": 3,
      "priorDefinitionSha256": "6507d8f7dff3750d82cc4f5783a3275cf52d3abe4eeec91c0238b4f96d093bca",
      "priorRevision": 2,
      "reason": "The user moved the remaining Boot U briefs' domain work to Claude Fable 5.2 at xhigh after boot-u01's Codex filter stop (VF-061)."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.execution.earlySetup"
      ],
      "at": "2026-12-15T17:58:26Z",
      "changes": [
        {
          "after": "no",
          "before": "yes",
          "field": "settings.execution.earlySetup"
        }
      ],
      "eventId": "ev-e7ae2a4ac34cef57",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "a31616132046971a4ca547c6cdaa3baa447f7b783fe8de06d5073e85eb6f7c12",
      "newRevision": 4,
      "priorDefinitionSha256": "9246267f8a74cd10f58e5394beabc40d730703c33cc77dac411a9c7cf47ee070",
      "priorRevision": 3,
      "reason": "The user turned early setup off for future briefs; ordinary setup runs on each brief's turn."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "prompts.review.continue",
        "prompts.review.continueInline",
        "prompts.review.first",
        "prompts.review.firstInline",
        "prompts.review.inlineContinue",
        "prompts.review.inlineFirst",
        "prompts.review.placeholders",
        "prompts.review.templateName",
        "prompts.review.templatePath",
        "prompts.review.templateSha256",
        "runtimeRules.phases.review.enabled",
        "runtimeRules.phases.review.profile.rule",
        "runtimeRules.phases.review.session.scope.reviewClient",
        "settings.origins.review",
        "settings.origins.reviewClient",
        "settings.origins.reviewCycles",
        "settings.origins.reviewEffort",
        "settings.phases.review.client",
        "settings.phases.review.effort",
        "settings.phases.review.enabled",
        "settings.phases.review.model",
        "settings.phases.review.raw.client",
        "settings.phases.review.raw.effort",
        "settings.phases.review.raw.model"
      ],
      "at": "2026-12-21T13:10:00Z",
      "changes": [
        {
          "after": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
          "before": null,
          "field": "prompts.review.continue"
        },
        {
          "after": false,
          "before": null,
          "field": "prompts.review.continueInline"
        },
        {
          "after": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, inventory/doc drift (`lib/tests/costs.json`, `ARCHITECTURE.md`), or unmet brief requirements in this single cycle without stalling landing:\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "before": null,
          "field": "prompts.review.first"
        },
        {
          "after": false,
          "before": null,
          "field": "prompts.review.firstInline"
        },
        {
          "after": "",
          "before": null,
          "field": "prompts.review.inlineContinue"
        },
        {
          "after": "",
          "before": null,
          "field": "prompts.review.inlineFirst"
        },
        {
          "after": [
            "brief",
            "base",
            "head",
            "commits",
            "domain_run",
            "section"
          ],
          "before": null,
          "field": "prompts.review.placeholders"
        },
        {
          "after": "review-agent",
          "before": null,
          "field": "prompts.review.templateName"
        },
        {
          "after": "llm-dlc/loops/review-agent-template.md",
          "before": null,
          "field": "prompts.review.templatePath"
        },
        {
          "after": "7d2dcd7dd95cfb1a2a5a0dab10166f47a69c9dc9f57877e30c408030c8327e89",
          "before": null,
          "field": "prompts.review.templateSha256"
        },
        {
          "after": true,
          "before": false,
          "field": "runtimeRules.phases.review.enabled"
        },
        {
          "after": "explicit",
          "before": "disabled",
          "field": "runtimeRules.phases.review.profile.rule"
        },
        {
          "after": "agy",
          "before": "auto",
          "field": "runtimeRules.phases.review.session.scope.reviewClient"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.review"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewClient"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewCycles"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewEffort"
        },
        {
          "after": "agy",
          "before": "auto",
          "field": "settings.phases.review.client"
        },
        {
          "after": "xhigh",
          "before": "auto",
          "field": "settings.phases.review.effort"
        },
        {
          "after": true,
          "before": false,
          "field": "settings.phases.review.enabled"
        },
        {
          "after": "gemini-4-neon",
          "before": "none",
          "field": "settings.phases.review.model"
        },
        {
          "after": "agy",
          "before": "auto",
          "field": "settings.phases.review.raw.client"
        },
        {
          "after": "xhigh",
          "before": "auto",
          "field": "settings.phases.review.raw.effort"
        },
        {
          "after": "gemini-4-neon",
          "before": "none",
          "field": "settings.phases.review.raw.model"
        }
      ],
      "eventId": "ev-c54c56efc27bb5a1",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "2edbbe266edc139fdef57050be957dbd93747ea9df7d055688c29c42d73725a8",
      "newRevision": 5,
      "priorDefinitionSha256": "a31616132046971a4ca547c6cdaa3baa447f7b783fe8de06d5073e85eb6f7c12",
      "priorRevision": 4,
      "reason": "The user added a pre-landing review to the remaining Boot briefs: Gemini 4 Neon at xhigh on agy, one cycle."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.execution.ending",
        "settings.origins.setup",
        "settings.phases.setup.model"
      ],
      "at": "2026-12-21T22:21:03Z",
      "changes": [
        {
          "after": "bounded",
          "before": null,
          "field": "settings.execution.ending"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.setup"
        },
        {
          "after": "claude-opus-5-6",
          "before": "claude-opus-5-5",
          "field": "settings.phases.setup.model"
        }
      ],
      "eventId": "ev-f42868542585d61a",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "b11debb0b4aafc7b7bb3ca3bba378d787297d33a8607151baf3b77e29b2a987d",
      "newRevision": 6,
      "priorDefinitionSha256": "2edbbe266edc139fdef57050be957dbd93747ea9df7d055688c29c42d73725a8",
      "priorRevision": 5,
      "reason": "Use Opus 5.6 for setup (the user, 2026-12-21)"
    },
    {
      "actor": "Claude Code session 7d663278-cddd-41c6-8982-a4bd1f388931",
      "affected": [
        "prompts.review.continue",
        "prompts.review.continueInline",
        "prompts.review.first",
        "prompts.review.firstInline",
        "prompts.review.inlineContinue",
        "prompts.review.inlineFirst",
        "settings.origins.reviewContinue",
        "settings.origins.reviewFirst"
      ],
      "at": "2026-12-21T23:17:20Z",
      "changes": [
        {
          "after": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
          "before": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
          "field": "prompts.review.continue"
        },
        {
          "after": true,
          "before": false,
          "field": "prompts.review.continueInline"
        },
        {
          "after": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "before": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, inventory/doc drift (`lib/tests/costs.json`, `ARCHITECTURE.md`), or unmet brief requirements in this single cycle without stalling landing:\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "field": "prompts.review.first"
        },
        {
          "after": true,
          "before": false,
          "field": "prompts.review.firstInline"
        },
        {
          "after": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Recheck changed instructions for missing constraints and copied defaults. Leave unrelated prose alone. Do not push, promote or start runs. Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
          "before": "",
          "field": "prompts.review.inlineContinue"
        },
        {
          "after": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, drift in `lib/tests/costs.json` or the affected guide, or unmet brief requirements in this single cycle without stalling landing:\n\nCheck the changed scope for a copied default, a lost constraint, a misleading comment or an unnecessary required read. Leave useful explanations alone. A review can need no edits beyond its notes.\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Run the indirect tests once.** The commits were tested only with the tests that use each change directly. When your fixes are in, run `python3 lib/tools/test_costs.py run --changed --from {base} --indirect`. Fix a failure these commits caused, or note it when the fix is uncertain.\n4. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
          "before": "",
          "field": "prompts.review.inlineFirst"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewContinue"
        },
        {
          "after": "amended",
          "before": "built-in",
          "field": "settings.origins.reviewFirst"
        }
      ],
      "eventId": "ev-a150ad5738c02ff3",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "newRevision": 7,
      "priorDefinitionSha256": "b11debb0b4aafc7b7bb3ca3bba378d787297d33a8607151baf3b77e29b2a987d",
      "priorRevision": 6,
      "reason": "Use the current reviewer instructions, which run the indirect tests once before a landing."
    },
    {
      "actor": "boot-u31-u35-actuator-setup",
      "affected": [
        "annotations.setupRecord"
      ],
      "at": "2026-12-22T05:47:10Z",
      "causalOrder": [
        "2026-12-22T05:47:10Z",
        "setup-ann-29680efec64be7e0"
      ],
      "changes": [],
      "eventId": "setup-ann-29680efec64be7e0",
      "eventRef": "29680efec64be7e0245c685cdf56f492690e4649b0f1d8f950666273308e70bc",
      "kind": "setup-handoff",
      "newDefinitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "newRevision": 7,
      "priorDefinitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "priorRevision": 7,
      "reason": "Attached setup record annotation from llm-dlc/loops/boot-u31-u35-actuator-setup.md"
    },
    {
      "actor": "boot-u31-u35-actuator-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-22T07:22:34Z",
      "causalOrder": [
        "2026-12-22T07:22:34Z",
        "review-notes-boot-u31-u35-actuator-review-671f99b32e7c"
      ],
      "changes": [],
      "eventId": "review-notes-boot-u31-u35-actuator-review-671f99b32e7c",
      "eventRef": "boot-u31-u35-actuator-review",
      "kind": "review-notes",
      "newDefinitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "newRevision": 7,
      "priorDefinitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "priorRevision": 7,
      "reason": "Recorded pre-landing review & fixer notes from boot-u31-u35-actuator-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-22T07:35:49Z",
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "land-res-ba5fca3c46a694"
      ],
      "changes": [],
      "eventId": "land-res-ba5fca3c46a694",
      "eventRef": "land-res-ba5fca3c46a694",
      "kind": "result-recorded",
      "newDefinitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "newRevision": 7,
      "priorDefinitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "priorRevision": 7,
      "reason": "Landed boot-u31-u35-actuator at f4265f3ea546d1960ed4c59cd675c8bb1997602b"
    }
  ],
  "definitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-22T07:35:49Z",
        "land-res-ba5fca3c46a694"
      ],
      "consumedRevision": [
        "2026-12-22T07:35:49Z",
        "land-res-ba5fca3c46a694"
      ],
      "publicationState": [
        "2026-12-22T07:35:49Z",
        "land-res-ba5fca3c46a694"
      ],
      "resultRevision": [
        "2026-12-22T07:35:49Z",
        "land-res-ba5fca3c46a694"
      ],
      "status": [
        "2026-12-22T07:35:49Z",
        "land-res-ba5fca3c46a694"
      ],
      "summary": [
        "2026-12-22T07:35:49Z",
        "land-res-ba5fca3c46a694"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
    "consumedRevision": 7,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "f4265f3ea546d1960ed4c59cd675c8bb1997602b",
    "scope": null,
    "status": "completed",
    "summary": "Domain run boot-u31-u35-actuator landed at f4265f3ea546d1960ed4c59cd675c8bb1997602b."
  },
  "runs": [
    {
      "at": "2026-12-22T05:47:10Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "tmzwzxnouxnyplxmplmxvlryxyunqtzk",
      "briefRevision": 7,
      "causalOrder": [
        "2026-12-22T05:47:10Z",
        "1-land",
        "4e605f6a508344"
      ],
      "client": "claude",
      "definitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "effort": "high",
      "endedAt": "2026-12-22T05:46:30Z",
      "eventId": "land-run-4e605f6a508344",
      "landedRevision": "930634a4bf37c70f8fb989a2933cad8686bc516e",
      "model": "claude-opus-5-6",
      "phase": "setup",
      "runId": "boot-u31-u35-actuator-setup",
      "session": "ac44509a-0961-42ff-a8f1-ac0e534eff39",
      "startedAt": "2026-12-22T04:56:20Z",
      "status": "established",
      "usage": {
        "source": "single-boot-u31-u35-actuator-setup/turns.jsonl",
        "unknownTurns": 0,
        "usd": 4.1725
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T07:35:49Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "nzzqnswqtwkorknmszsslukpptwyktvv",
      "briefRevision": 7,
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "ba5fca3c46a694"
      ],
      "client": "claude",
      "definitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "effort": "xhigh",
      "endedAt": "2026-12-22T07:00:20Z",
      "eventId": "land-run-ba5fca3c46a694",
      "landedRevision": "f4265f3ea546d1960ed4c59cd675c8bb1997602b",
      "model": "claude-fable-5-2",
      "phase": "domain",
      "runId": "boot-u31-u35-actuator",
      "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8",
      "startedAt": "2026-12-22T05:47:25Z",
      "status": "established",
      "usage": {
        "source": "single-boot-u31-u35-actuator/turns.jsonl",
        "unknownTurns": 0,
        "usd": 37.4238
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T07:35:49Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "krmrvkopwpsknpqzvwnoxupwyuulqstn",
      "briefRevision": 7,
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "5b399a972543fd"
      ],
      "client": "agy",
      "definitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "effort": "xhigh",
      "endedAt": "2026-12-22T07:24:05Z",
      "eventId": "land-run-5b399a972543fd",
      "landedRevision": "f4265f3ea546d1960ed4c59cd675c8bb1997602b",
      "model": "gemini-4-neon",
      "phase": "review",
      "runId": "boot-u31-u35-actuator-review",
      "session": "029b5685-639c-4802-9f10-08b49720162b",
      "startedAt": "2026-12-22T07:00:42Z",
      "status": "established",
      "usage": {
        "source": "single-boot-u31-u35-actuator-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 3.6686
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T07:35:49Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "kzkqmwtmwxvwyzzwqztvmpqlsylowuxl",
      "briefRevision": 7,
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "8cb82d2b4f4fb7"
      ],
      "client": "claude",
      "definitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "effort": "xhigh",
      "endedAt": "2026-12-22T07:34:53Z",
      "eventId": "land-run-8cb82d2b4f4fb7",
      "landedRevision": "f4265f3ea546d1960ed4c59cd675c8bb1997602b",
      "model": "claude-fable-5-2",
      "phase": "final",
      "runId": "boot-u31-u35-actuator-final",
      "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8",
      "startedAt": "2026-12-22T07:24:34Z",
      "status": "established",
      "usage": {
        "source": "single-boot-u31-u35-actuator-final/turns.jsonl",
        "unknownTurns": 0,
        "usd": 6.6652
      },
      "workspace": "foundation-domain-streams"
    }
  ],
  "runtimeBindings": [
    {
      "bindingPoint": "admission",
      "phase": "generate",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-22T05:47:10Z",
      "attempt": 1,
      "baseRevision": "tmzwzxnouxnyplxmplmxvlryxyunqtzk",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T05:47:10Z",
        "1-land",
        "4e605f6a508344"
      ],
      "client": "claude",
      "definitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "effort": "high",
      "eventId": "land-bind-4e605f6a508344",
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "20G"
        }
      },
      "landedRevision": "930634a4bf37c70f8fb989a2933cad8686bc516e",
      "model": "claude-opus-5-6",
      "phase": "setup",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "claude",
        "session": "ac44509a-0961-42ff-a8f1-ac0e534eff39"
      },
      "revision": 7,
      "run": "boot-u31-u35-actuator-setup",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T07:35:49Z",
      "attempt": 1,
      "baseRevision": "nzzqnswqtwkorknmszsslukpptwyktvv",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "ba5fca3c46a694"
      ],
      "client": "claude",
      "definitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "effort": "xhigh",
      "eventId": "land-bind-ba5fca3c46a694",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 85970,
        "did": "nothing",
        "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8",
        "setting": "compact",
        "threshold": 450000,
        "why": "85,970 tokens of context, under the 450,000-token threshold at launch"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "20G"
        }
      },
      "landedRevision": "f4265f3ea546d1960ed4c59cd675c8bb1997602b",
      "model": "claude-fable-5-2",
      "phase": "domain",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": true,
        "client": "claude",
        "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8"
      },
      "revision": 7,
      "run": "boot-u31-u35-actuator",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "bindingPoint": "admission",
      "phase": "review",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-22T07:35:49Z",
      "attempt": 1,
      "baseRevision": "krmrvkopwpsknpqzvwnoxupwyuulqstn",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "5b399a972543fd"
      ],
      "client": "agy",
      "definitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "effort": "xhigh",
      "eventId": "land-bind-5b399a972543fd",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 57659,
        "did": "nothing",
        "session": "029b5685-639c-4802-9f10-08b49720162b",
        "setting": "compact",
        "threshold": 450000,
        "why": "57,659 tokens of context, under the 450,000-token threshold at launch"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": 1,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "1",
          "memory": "20G"
        }
      },
      "landedRevision": "f4265f3ea546d1960ed4c59cd675c8bb1997602b",
      "model": "gemini-4-neon",
      "phase": "review",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/029b5685-639c-4802-9f10-08b49720162b.json",
        "client": "agy",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "029b5685-639c-4802-9f10-08b49720162b",
        "threadOrConversationId": "7eefbf4a-3afb-4e33-a741-004cf4e16f0a"
      },
      "revision": 7,
      "run": "boot-u31-u35-actuator-review",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T07:35:49Z",
      "attempt": 1,
      "baseRevision": "kzkqmwtmwxvwyzzwqztvmpqlsylowuxl",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T07:35:49Z",
        "1-land",
        "8cb82d2b4f4fb7"
      ],
      "client": "claude",
      "definitionSha256": "a34e4effaf0a7ef8854240ed3b3db48df6755675a64b8713daf91cfae2e5cf80",
      "effort": "xhigh",
      "eventId": "land-bind-8cb82d2b4f4fb7",
      "hostAdmission": {
        "admitted": {
          "cycles": 1,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "1",
          "memory": "20G"
        }
      },
      "landedRevision": "f4265f3ea546d1960ed4c59cd675c8bb1997602b",
      "model": "claude-fable-5-2",
      "phase": "final",
      "resolvedSession": {
        "availableOnHost": true,
        "client": "claude",
        "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8"
      },
      "revision": 7,
      "run": "boot-u31-u35-actuator-final",
      "selectionRule": "fixed",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
