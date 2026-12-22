# Spring Boot U31–U35 · Actuator reports and health checks

**All five merges did what the brief predicted, on every row. One row this run added shows what #50799 leaves a client of the gRPC health service with: when overall health is disabled, the overall name `""` is still answered, and always with `SERVING`, even while an indicator reports `DOWN`. It is held.** The callers ran 30 histories on both original revisions: the brief's 20 rows and 10 that this run added and registered with them, before any measurement. All 60 observations matched the registered predictions, the predicted problem included. Twenty-one histories changed and nine stayed the same, seven of them independent controls. Of the brief's 20 rows, 13 changed and seven stayed the same. Nothing differed unexpectedly.

| Finding | Parent | Landing | What it means |
|---|---|---|---|
| [U35.5 · The overall name always answers `SERVING`](#u35--overall-grpc-health-disabled) · `RC-d45a747ada` | The property is ignored. With `orders` down, `check("")` answers `NOT_SERVING` | Nothing is sent for `""`, so `check("")` keeps gRPC Java's first value, `SERVING` | Whether that is a defect depends on what *disable the overall server status health* promises a client that asks the overall name. A Kubernetes gRPC probe asks it by default. No upstream report was found. Held. |

It was investigated once on the recorded evidence. Nothing is prepared for upstream, and no entry was added to the register of bugs to report.

The brief's objective asks what an operator can now do.

- **Reconstruct the context hierarchy.** After #50373 a walk from the leaf by the report's own parent IDs visits `L`, `C` and `P` and ends. Before, every child named itself (U31).
- **Tell a bad filter from a failing endpoint.** After #49942 the environment endpoint throws its own request exception with the parser's diagnosis as the cause, and the Spring MVC adapter turns that into an exception with status 400. Before, the parser's exception left the handler as it was (U32). No HTTP status line was read.
- **Read the application's settings.** After #50273 the configuration properties report shows a proxied bean's own settings and nothing of the proxy (U33).
- **Trust the health summary.** After #51441 a successful LDAP read without a protocol version is `UP` (U34). After #50799 disabling overall gRPC health stops the overall update and the calls to unrelated indicators (U35), with the finding above for a client that asks the overall name.

The brief also asks which behaviour changed as intended, which stayed fixed and which differed unexpectedly.

- **Changed as intended:** 19 rows. The brief's U31.1, U31.2, U31.4, U32.1, U32.2, U32.4, U33.1, U33.2, U33.4, U34.1, U34.4, U35.1 and U35.4, and the added U31.5, U32.5, U32.6, U33.5, U33.6 and U34.5.
- **Changed as predicted, and not what the change was for:** two rows, the added U33.7 and U35.5.
- **Stayed fixed:** nine rows. The seven controls, U34.2 and U35.2.
- **Differed unexpectedly:** none.

Each kind of result is reported on its own:

- **Bounded proof:** none. No symbolic attempt was made, by judgment and not because a checker stopped ([why](#no-symbolic-attempt)).
- **Counterexample from a checker:** none.
- **Finite JVM observation:** all 30 rows on both sides. Each row is one history on named inputs, and says nothing about its neighbours.
- **Open question:** none registered and none raised by an observation. What each comparison leaves outside its evidence is listed under its *Scope and reuse*.

Each table marks its unchanged control. The linked plan holds the full revisions, the claim boundaries, the falsifiers and the alternative each challenge can tell apart. The review pages are staged and will be published when this line lands ([state of publication](#state-of-publication)).

Every row runs in a JVM of its own and reads an endpoint, an indicator or a health service in process. No server, directory, channel or scheduler takes part. Where the brief names a recording double, the callers use a JDK dynamic proxy whose answers are written in the caller, so that no agent runs in the observation JVM.

## U31 · Parent links in the mappings report

[#50373 review](../../verification/projects/spring-projects/spring-boot/50373/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a-9b00740823bf57ebd96c0c3b854625db39a89581/review.md) · `f6ef0c1f69ae` → `9b00740823bf` · [Plan](../../verification/projects/spring-projects/spring-boot/50373/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a-9b00740823bf57ebd96c0c3b854625db39a89581/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/50373/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a-9b00740823bf57ebd96c0c3b854625db39a89581/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/50373/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a-9b00740823bf57ebd96c0c3b854625db39a89581/runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/50373/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a-9b00740823bf57ebd96c0c3b854625db39a89581/runs/20261222-054808-boot-u31-u35-actuato-u31-3b82642d/runtime.json) · [Landed test](../../verification/projects/spring-projects/spring-boot/50373/f6ef0c1f69ae9ae0b4d6c7066c670f3cde5c1b6a-9b00740823bf57ebd96c0c3b854625db39a89581/public/caller/org/springframework/boot/actuate/web/mappings/MappingsEndpointTests.java)

Each row builds refreshed `GenericApplicationContext` instances with the IDs shown and calls `new MappingsEndpoint(List.of(), context).mappings().getContexts()` on the lowest one. The report is a map keyed by context ID. The caller reads each descriptor by its own ID, and prints beside it the chain of the live contexts by `getParent()`, which it reads without the endpoint.

| Row | History | Parent | Landing |
|---|---|---|---|
| U31.1 | `C` under `P`, asked on `C` | Keys `[C, P]`. Under `C` the parent ID is `C` | Keys `[C, P]`. Under `C` the parent ID is `P` |
| U31.2 | The link reversed: `P` under `C`, asked on `P` | Under `P` the parent ID is `P` | Under `P` the parent ID is `C` |
| U31.3 · Control | `P` alone | One descriptor, under `P`, with a null parent ID | The same |
| U31.4 | `L` under `C` under `P`, asked on `L`. Follow the returned IDs from `L` | Keys `[C, L, P]`. The walk is `L → L`, a repeat at its first step | Keys `[C, L, P]`. The walk is `L → C → P → null` |
| U31.5 · added | The landing's own regression test, `MappingsEndpointTests`, run by the JUnit Platform launcher | 1 test found and started, 0 succeeded, 1 failed: an `AssertionError` in `mappingsParentIdMatchesParentContextId()` | 1 test found and started, 1 succeeded, 0 failed |
| U31.6 · added Control | The tree of U31.4, and `BeansEndpoint` asked on `L` as well | Both reports have the keys `[C, L, P]`. The walk through the beans report is `L → C → P → null` | The same |

The parent gives every context that has a parent its own ID as the parent ID. The landing gives the ID of the immediate parent, and reversing the one link reverses the answer (U31.1, U31.2). In U31.1 to U31.3 the root's descriptor has a null parent ID on both builds. In every row the live chain is the one the row built, and all its contexts have a descriptor on both builds. Counting the returned contexts would therefore not have told the builds apart, as the brief says. The walk of U31.4 does: on the parent it cannot leave `L`, and on the landing it has exactly the two edges the live chain has.

U31.5 closes the gap setup left. The landing adds its test under `module/`, a path the 3.5.x build does not compile, so no setup task ran it and the transplant's verdict was about another class (setup's J3 and J6). This run registered the landed file as it is at the landing, Git blob `1f1522e62ebe`, compiled it with the caller and ran it on both builds with the JUnit engine of the module's own test class path. It fails on the parent and passes on the landing, so this pair too has an upstream test that tells its builds apart.

U31.6 is a reading of the same hierarchy that does not pass through the changed class. The beans endpoint of the same module links each context to its parent correctly on both builds, and its walk equals the landing's walk through the mappings report.

**Scope and reuse.** [`examples/621-boot-jersey-management-json`](../../examples/621-boot-jersey-management-json/caller/PublicCaller.java), as of `34da303ab808`, is the fixture the brief names. It reads a management report by its own keys, a context and then a named bean, and not by position. That way of reading is kept: every descriptor is looked up by ID, and the walk stops at null, at an ID without a descriptor or at the first repeat. Its Jersey and Tomcat application, its HTTP client and its mapper are not used, and no observation or verdict of it was reused. `Recorder.java` is reused byte for byte from [#52179's caller](../../verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java), registered at `94c1a335194c`, here and in the four other cases. The landed test is the upstream file at `9b00740823bf`, unchanged. Outside the evidence: a mapping description provider, the HTTP and JMX forms of the report, and a context whose ID equals its parent's.

## U32 · A malformed filter on the environment endpoint

[#49942 review](../../verification/projects/spring-projects/spring-boot/49942/b36edad27d3139cbb0971de1224454311cf20bd4-a35de55979193dc307e136d457a53e8fdc4f8aae/review.md) · `b36edad27d31` → `a35de5597919` · [Plan](../../verification/projects/spring-projects/spring-boot/49942/b36edad27d3139cbb0971de1224454311cf20bd4-a35de55979193dc307e136d457a53e8fdc4f8aae/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/49942/b36edad27d3139cbb0971de1224454311cf20bd4-a35de55979193dc307e136d457a53e8fdc4f8aae/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/49942/b36edad27d3139cbb0971de1224454311cf20bd4-a35de55979193dc307e136d457a53e8fdc4f8aae/runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/49942/b36edad27d3139cbb0971de1224454311cf20bd4-a35de55979193dc307e136d457a53e8fdc4f8aae/runs/20261222-054808-boot-u31-u35-actuato-u32-1644282a/runtime.json)

Every row adds a `MapPropertySource` named `sample` with `demo.a=red` and `demo.b=blue` to a `StandardEnvironment` and builds `new EnvironmentEndpoint(env, List.of(), Show.ALWAYS)`. A call returns a report, of which only the source named `sample` is read, or it throws, and the thrown object is described by its type, message, reason and cause separately. Below, *the parser's exception* is `java.util.regex.PatternSyntaxException`, and *the request exception* is Boot's `InvalidEndpointRequestException`.

| Row | Call | Parent | Landing |
|---|---|---|---|
| U32.1 | `environment("[")` | The parser's exception: pattern `[`, description `Unclosed character class`, index 0, no cause | The request exception: message `Failed to parse regular expression: [`, reason `Invalid regular expression`. Its cause is the parser's exception with the same pattern, description and index |
| U32.2 | `environment("(")` | The parser's exception: pattern `(`, description `Unclosed group`, index 1 | The request exception naming `(`, with that parser's exception as its cause |
| U32.3 · Control | `environment("^demo[.]a$")` | `sample` holds `demo.a` alone, with the value `red` | The same |
| U32.4 | One endpoint, three calls: `^demo[.]b$`, `[`, `^demo[.]a$` | `demo.b=blue` alone, then the parser's exception for `[`, then `demo.a=red` alone | The same two reports. Between them the request exception, with the parser's exception for `[` as its cause |
| U32.5 · added | `EnvironmentEndpointWebExtension.environment(SecurityContext.NONE, pattern)` with `[`, then `^demo[.]a$` | The parser's exception, then `demo.a=red` | The request exception with its cause, then `demo.a=red` |
| U32.6 · added | The handler that `WebMvcEndpointHandlerMapping` registers for `GET /actuator/env`, called with `pattern=[`, then `pattern=^demo[.]a$` | The parser's exception leaves the handler. Then `demo.a=red` | A `ResponseStatusException` with status `400 BAD_REQUEST` and reason `Invalid regular expression`. Its cause is the request exception, whose cause is the parser's. Then `demo.a=red` |

The landing classifies both grammar errors as a request error and keeps the parser's diagnosis: the pattern, the description and the index can all be read from the cause (U32.1, U32.2). A valid filter returns the same report on both builds, and a failed call leaves nothing behind for the next one (U32.3, U32.4).

U32.5 and U32.6 follow the failure towards the web, which the brief's rows leave open: *These calls do not establish an HTTP status.* The web extension is what a web request reaches, and it passes the endpoint's exception on unchanged. For U32.6 the endpoint and its extension are discovered as an application's are, and the caller invokes the handler Spring MVC would call, with a request double that carries the query parameter. On the landing that handler throws an exception that carries status 400 and the reason, which is how Boot's adapter answers every request exception. On the parent the parser's exception leaves the handler without a status. The pull request and issue #49884 report that as a 500 response. No servlet container ran here, so neither status line was read.

**Scope and reuse.** [`examples/621-boot-jersey-management-json`](../../examples/621-boot-jersey-management-json/caller/PublicCaller.java), as of `34da303ab808`, is the fixture the brief names, for its observation boundary. That boundary is kept: the exception the endpoint throws is read first, and the adapter's exception is a separate row. Its server and HTTP client are not used, and no observation or verdict of it was reused. `Doubles.java`, used for the request double, is reused byte for byte from [#52524's caller](../../verification/projects/spring-projects/spring-boot/52524/4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc/public/caller/Doubles.java), registered at `47c473de4db4`. Outside the evidence: a servlet container, the status line and the response body, the WebFlux and Jersey adapters, JMX, sanitized values and the single-entry operation of the endpoint.

## U33 · Configuration properties behind a proxy

[#50273 review](../../verification/projects/spring-projects/spring-boot/50273/328c65daeaeaa3e821bf0264433fa078325d9922-c66ea4136776e91022faf8f0e9e1ac3b1b71f474/review.md) · `328c65daeaea` → `c66ea4136776` · [Plan](../../verification/projects/spring-projects/spring-boot/50273/328c65daeaeaa3e821bf0264433fa078325d9922-c66ea4136776e91022faf8f0e9e1ac3b1b71f474/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/50273/328c65daeaeaa3e821bf0264433fa078325d9922-c66ea4136776e91022faf8f0e9e1ac3b1b71f474/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/50273/328c65daeaeaa3e821bf0264433fa078325d9922-c66ea4136776e91022faf8f0e9e1ac3b1b71f474/runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/50273/328c65daeaeaa3e821bf0264433fa078325d9922-c66ea4136776e91022faf8f0e9e1ac3b1b71f474/runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/runtime.json) · [Settings class](../../verification/projects/spring-projects/spring-boot/50273/328c65daeaeaa3e821bf0264433fa078325d9922-c66ea4136776e91022faf8f0e9e1ac3b1b71f474/public/caller/sample/settings/Foo.java)

Each row starts an `ApplicationContextRunner` with `@EnableConfigurationProperties`, a bean named `foo` bound to the prefix `foo`, and `new ConfigurationPropertiesReportEndpoint(List.of(), Show.ALWAYS)`. `Foo` has two writable properties, `name` and `bar`, and `bar.name` is `123456`. A proxy is a class-based `ProxyFactory` proxy. The caller reads the properties map the report gives for `foo` and prints it with sorted keys and typed values, nested maps included. It also checks for the keys `targetSource`, `exposeProxy` and `preFiltered` by name.

| Row | History | Parent | Landing |
|---|---|---|---|
| U33.1 | One proxy, `foo.name=fern` | `name`, `bar` and all three proxy keys: `exposeProxy=false`, `preFiltered=false` and a `targetSource` that holds the target's `name` and `bar` a second time | Exactly `name="fern"` and `bar={name="123456"}`. All three keys are absent |
| U33.2 | `foo.name=elm` | The same shape, with `elm` in both places | `name="elm"`, `bar` unchanged, no proxy key |
| U33.3 · Control | The plain `Foo`, no proxy | `name="fern"` and `bar={name="123456"}` | The same |
| U33.4 | A proxy of the proxy. Compare its map with the plain bean's | The proxy keys at two levels: the `targetSource` holds the inner proxy with its own three keys. Not equal to the plain map | Equal to the plain map |
| U33.5 · added | A proxy whose target source cannot hand out a target | `{exposeProxy=false, preFiltered=false, targetSource={}}`: proxy keys and no setting | `{error="Cannot serialize 'foo'"}` |
| U33.6 · added | A counting target source whose target the application replaces between two reads | Both reads show the settings with the proxy keys. Each read obtains the target 4 times and hands it back 4 times. The second read shows the new target's values | Both reads show the settings alone. Each read obtains the target once and hands it back once. The second read shows the new target's values |
| U33.7 · added | Three plain settings beans registered as `first`, `second`, `third` | The report lists `[third, first, second]` | The report lists `[first, second, third]` |

The landing reports the target's two settings and nothing of the proxy, through one wrapper and through two (U33.1, U33.2, U33.4). The parent's report holds the proxy's management properties beside the settings, and under `targetSource` the whole target again. The plain bean reads the same on both builds (U33.3), and the equality of U33.4 is with that plain map, so a missing nested value would have shown.

U33.5 is the case the pull request's description speaks of: *any failure to obtain the target falls back to the existing behaviour*. The merged code does something else. The merge includes a maintainer's polish commit, and with it a target that cannot be obtained gives the endpoint's error entry. The merged test `aopProxyWithUnresolvableTarget` asserts that entry, so the observation agrees with the merge and not with the sentence. The existing behaviour would have been the parent's column: proxy keys without a single setting.

U33.6 reads what happens between the report and the proxy's target source. The report follows the current target on both builds. The parent reaches the target through the proxy's getters, four times a read. The landing asks the target source once and hands the target back, which a pooling target source depends on. U33.7 is a change the description does not name: the merge collects a context's beans into a `LinkedHashMap`, where the parent used a `HashMap`. The report now lists beans in the order the context gives them. In the JSON form the order of an object's members carries no meaning.

**Scope and reuse.** [`examples/621-boot-jersey-management-json`](../../examples/621-boot-jersey-management-json/caller/PublicCaller.java), as of `34da303ab808`, is the fixture the brief names, for its report reader. The reader is kept in spirit and written anew for this report: the bean is found by name and every nested key is printed, so nothing is merged or left out. No observation or verdict of that example was reused. `Starts.java` is reused byte for byte from [#52524's caller](../../verification/projects/spring-projects/spring-boot/52524/4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc/public/caller/Starts.java), registered at `47c473de4db4`, here and in U35. The settings classes are in a named package, as an application's are, because the report treats a property type from the bean's own package differently. The class path holds the Spring GraphQL 1.4.6 snapshot that setup's J7 records, the same file on both sides, as U31's does. No row names a class of it, and which classes each JVM loaded beyond the named providers was not kept. Outside the evidence: a scoped proxy such as the `@RefreshScope` bean of issue #50231, a JDK interface proxy, sanitized values, the HTTP form of the report and the 4.x line with Jackson 3.

## U34 · LDAP health without a protocol version

[#51441 review](../../verification/projects/spring-projects/spring-boot/51441/67d7523f522a6925ea4357da12ea3531ed18f628-fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220/review.md) · `67d7523f522a` → `fcd2c9a98d7a` · [Plan](../../verification/projects/spring-projects/spring-boot/51441/67d7523f522a6925ea4357da12ea3531ed18f628-fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/51441/67d7523f522a6925ea4357da12ea3531ed18f628-fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/51441/67d7523f522a6925ea4357da12ea3531ed18f628-fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220/runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/51441/67d7523f522a6925ea4357da12ea3531ed18f628-fcd2c9a98d7a6a9ab5b48559a57e4ffb2d504220/runs/20261222-054808-boot-u31-u35-actuato-u34-28948c97/runtime.json)

Each row passes a provider double to `new LdapHealthIndicator(operations)` and calls `health()`. The result is printed as its status and its details separately, and the calls the double received are printed in the order they arrived.

| Row | Provider | Parent | Landing |
|---|---|---|---|
| U34.1 | `executeReadOnly` returns null | `UNKNOWN`, no details, one read | `UP`, no details, one read |
| U34.2 | It returns the string `"3"` | `UP`, `version` is the string `3`, one read | The same |
| U34.3 · Control | It throws Spring LDAP's `CommunicationException` around a JNDI one with the message `Connection failed` | `DOWN`. `error` is `org.springframework.ldap.CommunicationException: Connection failed`. No version, one read | The same |
| U34.4 | One indicator, two calls. The double runs the indicator's executor on a `DirContext` whose environment has version `3` at the first call and none at the second | `UP` with `version=3`, then `UNKNOWN` without details. Each call reads the environment once | `UP` with `version=3`, then `UP` without details. Each call reads the environment once |
| U34.5 · added | A real `LdapTemplate` on a `ContextSource` double. The context's environment has no version | `UNKNOWN`, no details. The template asks for a read-only context, reads its environment and closes it | `UP`, no details. The same three calls |
| U34.6 · added Control | The same template. `getEnvironment()` throws a JNDI `CommunicationException` | `DOWN` with the `error` text of U34.3. The same three calls, the close included | The same |

The landing reports `UP` when the read completes, with or without a version, and adds the detail only when there is one (U34.1, U34.2). The version keeps its value and its type. A failed read is `DOWN` on both builds, with the exception in the details (U34.3). The second call of U34.4 does not keep the first call's version on either build: the parent turns `UNKNOWN`, the landing stays `UP`, and the detail is gone on both.

The brief's rows replace `LdapOperations`, so the code that runs the executor is the double's. U34.5 and U34.6 put Spring LDAP 4.1.1's own `LdapTemplate` between the indicator and the directory context. The template obtains a read-only context, hands it to the indicator's executor and closes it, also when the read fails, and it translates the JNDI exception into the one the indicator reports. The status changes there exactly as in U34.1, and the failure stays `DOWN`.

**Scope and reuse.** [`examples/622-boot-mongo-health-commands`](../../examples/622-boot-mongo-health-commands/caller/PublicCaller.java), as of `6b3d80f838e6`, is the fixture the brief names. It counts the commands a health indicator issues to recording clients and reads the status and the details together. That recorder is adapted to LDAP: the provider's calls are listed in order beside the status and the details, for one call and for the next call on the same indicator. Its Mockito mocks are replaced by the doubles of `Doubles.java`, the file U32 uses. No observation or verdict of that example was reused. Outside the evidence: a directory server, a real JNDI context, a pooled context source, authentication, and how the health endpoint aggregates or maps `UNKNOWN`.

## U35 · Overall gRPC health disabled

[#50799 review](../../verification/projects/spring-projects/spring-boot/50799/d107f342f06ba4cc6b95cacc0e1bf91d646406d1-ace30667b88cb92237105522fc48e8d9fbe1ca5c/review.md) · `d107f342f06b` → `ace30667b88c` · [Plan](../../verification/projects/spring-projects/spring-boot/50799/d107f342f06ba4cc6b95cacc0e1bf91d646406d1-ace30667b88cb92237105522fc48e8d9fbe1ca5c/plan.json) · [Caller](../../verification/projects/spring-projects/spring-boot/50799/d107f342f06ba4cc6b95cacc0e1bf91d646406d1-ace30667b88cb92237105522fc48e8d9fbe1ca5c/public/caller/PublicCaller.java) · [Both JVMs](../../verification/projects/spring-projects/spring-boot/50799/d107f342f06ba4cc6b95cacc0e1bf91d646406d1-ace30667b88cb92237105522fc48e8d9fbe1ca5c/runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/observations.json) · [Runtime](../../verification/projects/spring-projects/spring-boot/50799/d107f342f06ba4cc6b95cacc0e1bf91d646406d1-ace30667b88cb92237105522fc48e8d9fbe1ca5c/runs/20261222-054808-boot-u31-u35-actuato-u35-96f6585d/runtime.json) · [Notes on U35.5](../../verification/projects/spring-projects/spring-boot/50799/d107f342f06ba4cc6b95cacc0e1bf91d646406d1-ace30667b88cb92237105522fc48e8d9fbe1ca5c/evidence-notes.md)

Each row starts an `ApplicationContextRunner` with `HealthContributorRegistryAutoConfiguration` and `GrpcServerHealthAutoConfiguration`, the property `spring.grpc.server.health.enabled=true`, and two counting `HealthIndicator` beans named `orders` and `mail`. It reads the `HealthCheckedGrpcComponents` bean, sets the counters to zero and calls `GrpcServerHealth.update` once. In U35.1 to U35.4 both indicators report `UP`, the update goes to a recording consumer, and no indicator had been asked before the update on either build.

| Row | Settings | Parent | Landing |
|---|---|---|---|
| U35.1 | `include-overall-health=false` | A server component with both indicators as members. The update sends `("", SERVING)` and asks each indicator once | `getServer()` is null. The update sends nothing and asks no indicator |
| U35.2 | `include-overall-health=true` | A server component. `("", SERVING)`, each indicator once | The same |
| U35.3 · Control | The property is not set | A server component. `("", SERVING)`, each indicator once | The same |
| U35.4 | `false`, and `service.checkout.include=orders` | `checkout` has `orders` as a member and not `mail`. The update sends `("", SERVING)`, then `("checkout", SERVING)`, and asks each indicator once | The same membership. The update sends `("checkout", SERVING)` alone, asks `orders` once and never asks `mail` |
| U35.5 · added, Remaining defect | As U35.4, with `orders` reporting `DOWN`. The update goes to the context's own `HealthStatusManager`, and its health service is asked for `""` and for `checkout` | Before any update `""` answers `SERVING` and `checkout` is `NOT_FOUND`. After one update `""` answers `NOT_SERVING` and `checkout` `NOT_SERVING`. Each indicator is asked once | Before any update the same. After one update `""` answers `SERVING` and `checkout` `NOT_SERVING`. `orders` is asked once and `mail` never |

On the parent the property is bound and ignored. The landing makes it take effect: no server component, no update for the overall name and no call to an indicator that no named service includes (U35.1, U35.4). The counters are what the brief adds to the upstream tests, which would also pass if every indicator were evaluated and the result discarded. An explicit `true` and an omitted property behave alike on both builds (U35.2, U35.3). A named service keeps its membership and its update, and within one update an indicator is asked once even where two components include it, as the parent's column of U35.4 shows.

**The finding, investigated once.** U35.5 was added by this run from a reading of the landing and of gRPC Java 1.81.0, registered as a defect that remains after the change, and it matched (`RC-d45a747ada`). The rows above give the update a consumer of their own. U35.5 gives it the status manager that Boot registers and asks that manager's health service what a client would be told. With overall health disabled the landing never sends a status for `""`. The manager starts with `""` set to `SERVING`, and Boot does not clear that entry, so the overall name answers `SERVING` for as long as the server runs, here with `orders` down. On the parent the same settings answer `NOT_SERVING`, because the property had no effect.

The reference documentation of the landing says the property can be set to `false` *to disable the overall server status health if you only want to provide service-specific health*, and the gRPC health checking protocol answers `NOT_FOUND` for a name a server has not registered. That is the reading for a defect: the overall name is still answered, and the answer is healthy. The reading against one is the pull request's stated purpose, that scheduled updates stop evaluating every contributor, which the change achieves, and that `SERVING` for the empty name is gRPC Java's documented default for a server that never sets a status. Neither the documentation nor the property's description says what a client that asks the overall name is then told, and the merged tests read the update and not the manager.

It needs an application that sets the property to `false` and a client that asks the empty name. A Kubernetes gRPC probe asks it unless a service is named. No such deployment was looked for, and no client, channel or probe was run. Spring Boot's `main` has the same statement and the same two documentation sentences on 22 December 2026, by reading. The change shipped in 4.1.1, and a search of the project's issues and pull requests found no report. The related issue #50791 is still open and asks for something else, a way to keep an indicator from being invoked at all. The assessment is ambiguous on a public interface, impact plausible and not shown, introduced by this change, no upstream match, held. [The notes](../../verification/projects/spring-projects/spring-boot/50799/d107f342f06ba4cc6b95cacc0e1bf91d646406d1-ace30667b88cb92237105522fc48e8d9fbe1ca5c/evidence-notes.md) give the reproduction, the source lines and the search.

**Scope and reuse.** [`examples/618-boot-liveness-group-status`](../../examples/618-boot-liveness-group-status/caller/PublicCaller.java), as of `34da303ab808`, is the fixture the brief names. It tells an overall aggregate from a named group while an indicator of the application's own changes state. That distinction is kept: the overall name and the named service are read separately, with indicator beans whose answer the row sets, and updates and indicator calls are counted apart. Its HTTP application and its liveness group are not used, and no observation or verdict of it was reused. Outside the evidence: a started gRPC server, a channel, the `watch` method, Boot's scheduler, a status manager or a components bean of the application's own, and a reactive health contributor.

## Inputs, attempts and limits

[Commission](../../briefs/accepted/boot-u31-u35-actuator.md) · [Ordered comparisons](../../verification/project-submissions/8cb09822eae3abe022d286398bf8b6ba8fcfaeb9cf8d0bafc6c6636f7e9e479e/a53e1478f8597dcca11f53d112a8ccd4bd84531b971a6c6b4ca8d80e486e3f5a.json) · [Setup](../../verification/setups/boot-u31-u35-actuator/setup-record.md) · [Input lock](../../verification/setups/boot-u31-u35-actuator/input-lock.json) · [Caller manifest](../../verification/experiments/boot-u31-u35-actuator/observations.manifest.json) · [Job history](../../verification/batches/boot-u31-u35-actuator-observations.json)

All five source decisions match the brief's SHA-256 values, and the main-source blobs match its *Implementation Git blobs*. Registration checked each parent as the first parent of its landing in the local mirror. Setup had made every case ready on 22 December with the task `landed-tests`, and this run changed none of it.

The [Spring Boot profile](../../jobs/profiles/spring-projects/spring-boot.json) at `65afffa51d89` names JDK 25 for the build. U31, U32 and U33 are on the 3.5.x line, whose wrapper names Gradle 8.14.4, which does not run on Java 25, so setup built and tested them on Temurin 17.0.21+9 (its J4). Their callers were compiled and run on the same JDK. U34 and U35 are on 4.1.x with Gradle 9.7.0 and 9.6.1 and ran on Temurin 25.0.5+8. Setup resolved every dependency at a released version except Spring GraphQL in U31 and U33, where the pins name `1.4.6-SNAPSHOT` (its J7).

Setup kept two class paths for four of the cases: the changed module's runtime scope, and its `testRuntimeClasspath`, which holds the context runner, AssertJ and the JUnit engine (its J2). Until this run the proof stage could read only the runtime scope. The second commit of this run, `35671ff40c35`, lets a caller's deployment name another scope the task kept. It has a test in which the host and an isolated worker expand the same class path, and the [jobs guide](../../jobs/README.md) describes the option. U31, U33 and U35 launch on the test scope, and their run records name it. U32 and U34 need no test library and launch on the runtime scope. Either way a class path is one resolution by the pinned build itself, with the same names in the same order on both sides and no library at two versions.

| Case | Module | JDK | Tests setup executed | Landed tests transplanted onto the parent | Scope launched | Launch entries a side | Changed class files |
|---|---|---|---:|---|---|---:|---:|
| U31 | `spring-boot-project/spring-boot-actuator` | 17 | 8 | 4, none fails. The landed file was not among them | Test | 287 | 3 |
| U32 | `spring-boot-project/spring-boot-actuator` | 17 | 33 | 17, of which 1 fails | Runtime | 206 | 7 |
| U33 | `spring-boot-project/spring-boot-actuator` | 17 | 27 | 15, of which 3 fail | Test | 287 | 8 |
| U34 | `module/spring-boot-ldap` | 25 | 5 | 3, of which 1 fails | Runtime | 36 | 1, and 1 removed |
| U35 | `module/spring-boot-grpc-server` | 25 | 96 | 49, of which 2 fail | Test | 129 | 1 |
| **Total** | | | **169** | | | **945** | **20, and 1 removed** |

In U32 to U35 the transplant failures are the upstream regressions for the change, so each of those pairs has an upstream test that tells its two builds apart. U31 had none until row U31.5. The rows here go beyond those tests: the reversed link and the three-level walk, the second grammar error and the web adapter, the unresolvable and the swapped target, the real LDAP template, the indicator counters and the status manager. Of 1,961 members across the five archive pairs, 20 class files changed and one was removed, a nested class of the LDAP indicator that the landing replaces with a lambda. In U31 two of the three, in U32 six of the seven and in U33 seven of the eight are nested classes of the one changed source file. The archive comparison describes the build output. It measures no branch coverage.

The plans and callers at `89e4e10e6195` precede measurement. Each job took the archives setup had built and kept and rebuilt nothing. It compiled its caller once against the landing and used that one compiled caller on both sides. The launcher started a new JVM for each row and side with a 256 MB heap, its own temporary folder and a UTF-8 locale.

| Case | Observation job | Collected receipt SHA-256 | Requested step | Preparation | Total attempt | Peak memory |
|---|---|---|---:|---:|---:|---:|
| U31 | `20261222-054808-boot-u31-u35-actuato-u31-3b82642d` | `4ef51b1f62c0060a161d309bf9ae9516acf977aef79c40f6fe5a76eb24527b53` | 8.5 s | 55.4 s | 65 s | 467 MiB |
| U32 | `20261222-054808-boot-u31-u35-actuato-u32-1644282a` | `c6fe57ddd12c38cf8b37cba12f10d56b869bbb345136c487a60dfc3b68e90456` | 6.2 s | 55.8 s | 62 s | 446 MiB |
| U33 | `20261222-054808-boot-u31-u35-actuato-u33-eecc924e` | `3887970dcb9cf600ced0cd54b3a30472cd6622c9d12ff6276ab81182fc063f04` | 14.8 s | 56.1 s | 71 s | 487 MiB |
| U34 | `20261222-054808-boot-u31-u35-actuato-u34-28948c97` | `6ff41d67a361d91573754d733f337032bc38f1d326bf9008e6b4f3ed6092d716` | 4.3 s | 45.5 s | 50 s | 256 MiB |
| U35 | `20261222-054808-boot-u31-u35-actuato-u35-96f6585d` | `456f11b21cbab8bd513e1fe5a77c59e36a355502b9ba0078d1a85129466c2619` | 9.7 s | 48.1 s | 58 s | 282 MiB |
| **Total** | | | **43.5 s** | **260.9 s** | **306 s** | |

The three times are the receipt's `timing.requestedSteps`, `timing.preparation` and `timing.elapsed`, each measured on the runner's clock. All five jobs passed on their first attempt, and the watcher collected them in `2511e612b16d`. By the receipts they started 74 or 75 seconds after they were written to the queue. The job generator's estimate of 6 GiB a job was 13 to 24 times the peak.

### Checks on the evidence

- **Every side against its prediction.** A script compared three readings of each of the 60 outcomes with the values registered in the plans: the collected `observations.json`, the rows of `execution.json` and the staged review. All are equal. Every row is `established` as a finite original-JVM observation, every job's fulfilment is complete, and no review lists an unexpected difference or a contradicted property.
- **The bytes that ran.** Of the 1,890 ordered launch entries of the five jobs, 1,866 have the names and the digests setup recorded. The other 24 are Boot's own archives on the three 3.5.x cases, 10 in U31, 4 in U32 and 10 in U33. The archive setup kept has other container bytes than the digest in its receipt, and the job bound each one entry by entry: the same member names and member contents, and no changed class. That fits setup's J8, which found the 3.5.x build writing the same entries into archives of different bytes. The launcher checks from each JVM's class-loading log that every named provider class came from its registered entry: Boot's changed class from the pinned archive at position 0, the context runner from `spring-boot-test`, and the JUnit launcher, Spring's `ProxyFactory`, `LdapTemplate` and gRPC's `HealthStatusManager` from their own archives.
- **What differs between the two sides.** Within each pair the changed module's archive at position 0 differs in its entries, and no other archive does. On the 3.5.x cases 9 unchanged sibling archives, 4 in U31, 1 in U32 and 4 in U33, also differ between the sides in their container bytes: each has one digest over its entries on both sides. Every dependency is the same bytes in the same position on both sides, and in U34 and U35 so is every sibling.
- **Callers that compile on both sides.** Before registration all five callers compiled against the landing's and the parent's class paths, U31 to U33 on Temurin 17.0.21+9 and U34 and U35 on 25.0.5+8. No caller was run on a pinned archive outside the jobs.
- **Predictions from the sources.** Every predicted value was derived before registration from the pinned Boot sources and from the class files of the pinned archives: Spring Framework 6.2.17 and 6.2.18, Jackson 2.21, Spring LDAP 4.1.1 and gRPC Java 1.81.0. The second copy of the target under `targetSource`, the four target lookups a read, the parent's bean order, the class of the 400 exception, the template's three calls and the `SERVING` of U35.5 came from that reading and were not in the brief.
- **Staging again.** The five reviews were staged again after the commit that added the evidence notes and after each commit of this page. The `review.md` and `review.json` of U31 to U34 kept their digests throughout. U35's changed once, in one way, as intended: it gained its link to the notes.

### No symbolic attempt

No bounded proof was tried, and that is a judgment about cost, not a stop a checker reported. Four of the five changes sit in code whose visible behaviour is decided elsewhere: Jackson's bean serialization and Spring's proxies in U33, condition evaluation and property binding in U35, the servlet adapter in U32 and the context hierarchy in U31. A proof under stand-ins for those would be a proof about the stand-ins. U34 is the one case with a small closed domain: the read returns null, returns a version or throws, and the landing's method is five lines. The rows observe each of the three outcomes on a double, and the null and the failure again through the real template. A reader who wants a universal claim, such as *every context's descriptor names its immediate parent, for any tree*, would need a checked model of the endpoint's loop over the parent chain.

### State of publication

The five reviews are staged from the collected receipts and verified, in the private cache `verification/.state/staged-reviews/`. Maintenance publishes the canonical `review.md` and `review.json` beside each plan after this line lands, and the review links above resolve then. The collected run records under each `runs/` folder are in the collector's commit `2511e612b16d` on the canonical line and join this line at the same landing. Until then the ordered report says that no published review binds the plans, which is the expected state of an unlanded private workspace.

| Case | Staged `review.md` SHA-256 | Plan SHA-256 |
|---|---|---|
| U31 | `964d3346295ca4670675e6f133c024239291b34860a234f7633c09a3d92c5900` | `8184676eb127a227fa53385d12da0bfaaeb989658852ed887268f6f1136225e1` |
| U32 | `3892e0fd6f7b6e61cd12972596f0a9b4b62882815830840a3a6b8a83dbc25e5e` | `0fec693cabb195f3de62bf7cee92b808e4b90168734e15fb572835d2c6f1c00d` |
| U33 | `ca401014cc72aa0e2d483cf96b230b17b323f0a9dc82cc5be21cc74b50dee1e7` | `4d45dc8998eb02f8d3c18a31ce002aa464e9094096d1630b3f5eba7f74950ad2` |
| U34 | `1d76f0e8a5740dbfb289ded6b22248b322c6f66730dbb7be8b44cc972fab1478` | `c6c615ea515d0b3b75f63671319fdb02d8e7e68c90d83527b55d1bdeafaf15a7` |
| U35 | `9eea27bb10d27d4a02ea6217e88fa058b04c7eb5de482f9309a55f698414cc53` | `8fc5d5a2fbdf180babdddc5be4ab12d4afbed0856ce91b3d26b9e5d2fc120c96` |

Reopen the ordered results with the following command, once the reviews are published.

```sh
python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/8cb09822eae3abe022d286398bf8b6ba8fcfaeb9cf8d0bafc6c6636f7e9e479e/a53e1478f8597dcca11f53d112a8ccd4bd84531b971a6c6b4ca8d80e486e3f5a.json
```

### What waits for the watcher or the user

- **Landing and publication.** The run's agent pushes nothing. The watcher lands this line after review, and maintenance then publishes the five reviews.
- **The assessment.** The preview validated against the prepared case, and the frozen request is in the private cache for the watcher to record from integration after this evidence lands, with `python3 llm-dlc/tools/review_candidates.py record FILE`.

  | Candidate | Decision | Frozen request |
  |---|---|---|
  | `RC-d45a747ada` · U35.5 | Reviewed. Ambiguous on a public interface, impact plausible, introduced by the change, no upstream match. Held | `~/.cache/in-the-loop/u31-u35/confirmation/U35-RC-d45a747ada/request.json` |

- **A choice for the user.** The finding is not recommended as a bug report. If the user wants to put the question to the maintainers, what the overall name should answer when overall health is disabled, the reproduction and both readings are in [the notes](../../verification/projects/spring-projects/spring-boot/50799/d107f342f06ba4cc6b95cacc0e1bf91d646406d1-ace30667b88cb92237105522fc48e8d9fbe1ca5c/evidence-notes.md). An agent files nothing.
- **The scope option.** The change that lets a deployment name a kept class path scope is shared code under `llm-dlc/tools/`, with its test and its guide line. It is small, and it is the reviewer's to judge with the rest of this line.
- **Checks nobody ran.** A request through a servlet container for U32, a scoped proxy for U33, a directory server for U34, and a health check over a channel to a started gRPC server for U35. Each needs its own setup and a successor assessment, outside these five comparisons.
- **Scratch.** The allocation `6e1bccc5ab5721c236ea909451ee27fe` under `/srv/in-the-loop/proof-data/scratch/boot-u31-u35-actuator/` is reviewed and not released. It holds the scripts that wrote the plans, laid out the class paths for the compile check and audited the staged reviews. No evidence lives only there.

## Stopping point

Reached for all five comparisons and all 20 rows of the brief, and for the 10 rows added. Every row has the strongest result this run could justify: a finite original-JVM observation on both pinned revisions, with its control, its pins and its receipt. There are zero bounded proofs, zero checker counterexamples, zero unexpected differences and zero disagreements with the brief's predictions. One added row matched the prediction of a problem and is investigated once. No row awaits a measurement retry and no prerequisite is unmet.

No result extends to later Spring Boot revisions, released archives, other JDKs or untested inputs, and none involves a server, a directory or a network. Later repairs and every other change after the five landings stay outside these comparisons.
