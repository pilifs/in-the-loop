---
format: durable-brief/v1
briefId: boot-u46-u50-customization
revision: 7
definitionSha256: 0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589
predecessor: 97865383dba548b716ca954f8ec07563441d00fe96c19293e54ac98995d340a6
recordKind: runnable
---

# Spring Boot U46–U50 · Customizers and timeout precision

**5 merged pull requests · 20 claims · spring-projects/spring-boot**

## Objective

Follow ordered customizers, a user observation convention and time limits from registration to use. Check the callback sequence and the units seen at the receiving API, including the special meaning of zero.

Every expected outcome is a prediction for the stated inputs. Record each side separately. A result on a later Spring revision cannot settle a claim here.

| Case | Merged PR | What the caller should be able to observe |
|---|---|---|
| **U46** | [#50908](https://github.com/spring-projects/spring-boot/pull/50908) | Ordering JSON converter callbacks for GraphQL WebSocket handlers |
| **U47** | [#49730](https://github.com/spring-projects/spring-boot/pull/49730) | Keep a user-supplied gRPC observation interceptor unique |
| **U48** | [#51509](https://github.com/spring-projects/spring-boot/pull/51509) | Rejecting a missing HTTP client customizer at registration |
| **U49** | [#50225](https://github.com/spring-projects/spring-boot/pull/50225) | Preserve milliseconds in scheduler shutdown limits |
| **U50** | [#52878](https://github.com/spring-projects/spring-boot/pull/52878) | Pass an unlimited export timeout to OpenTelemetry |

## Setup and shared fixtures

Use narrow application contexts or standalone builders. Trace callback identity, count and order before reading the final object. Capture duration values at the target precision. Record the environment seen by the observation JVM.

Use the Gradle wrapper at each pin. Start with `jobs/profiles/spring-projects/spring-boot.json` for the build JDK and the conditional buildSrc rule. Record any toolchain or dependency mismatch before using an alternative. Where the scenario requires a particular runtime or environment, verify it inside the observation process.

Use the original module on each side with the same independently compiled caller wherever the API permits. Record the ordered classpath, compiler and runtime JDKs, artifact digests and resources. Reuse a deployment only when its pins and inputs match. Isolate static or thread-local state between histories. A fallback or partial build needs an explicit coverage limit.

For an imported whole brief, register any missing comparisons inside the owning setup workspace, using the exact URLs and pins in these sections. Use one setup request with distinct case identities. Preserve the first stop on any withheld position and continue independent cases.

Use an event list for the first three histories. For U49 and U50 use numeric comparisons in milliseconds and nanoseconds respectively. Elapsed wall time would conflate scheduling and conversion.

## Evidence to return

Register every claim, control and challenge before measurement. Keep a fresh receiver per row except where a history explicitly retains state. Read sequences in the specified order. Capture exception type, cause and subsequent state separately. Record the plausible alternative that each challenge can distinguish.

Report bounded proof, counterexample, finite JVM observation and open question separately. A test result or isolated example cannot establish a universal property. Report which behavior changed as intended, which stayed fixed, which differed unexpectedly and what remains outside the evidence. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

## U46 · spring-projects/spring-boot#50908 — Ordering JSON converter callbacks for GraphQL WebSocket handlers

The servlet GraphQL WebSocket handler should apply converter customizers in Spring priority order even when the beans were registered in the opposite order.

**Merged [#50908](https://github.com/spring-projects/spring-boot/pull/50908)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/d849df08b6c48d98af7c6596e61596b2637ca76f...d2b538be086aa7af6c16a3d157a19ee76ee6499e) · [Routing](#comparison-index)

Parent `d849df08b6c48d98af7c6596e61596b2637ca76f` → landed `d2b538be086aa7af6c16a3d157a19ee76ee6499e`

**Public scenario.** Create a servlet `WebApplicationContextRunner` with `GraphQlWebMvcAutoConfiguration`, `spring.graphql.websocket.path=/ws`, a stub `ExecutionGraphQlService` and bound `GraphQlProperties`. Register named `ServerHttpMessageConvertersCustomizer` beans with `withBean` in the specified sequence. Each implements `Ordered` and appends its label and builder identity when called. Read the trace on refresh and obtain the `GraphQlWebSocketHandler`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U46.1 · Intent | Register `late` with order 20 then `early` with order −10. | `[late, early]` → `[early, late]`, exactly once each on one builder, with one WebSocket handler on both. | Spring assigns lower order values higher priority. A provider iterated in registration order observes the opposite sequence in this fixture. | The merge produces the original sequence, repeats a callback or never creates the handler. |
| U46.2 · Variation | Reverse only registration to `early` then `late`. | Both call `[early, late]` on one builder and create the handler. | Registration and requested precedence now coincide. | The merge reverses all input indiscriminately or drops one bean. |
| U46.3 · Control | Leave out the WebSocket path with the original two beans. | Both expose the HTTP handler, no WebSocket handler and an empty callback trace in the isolated context. | Only the WebSocket configuration in this fixture needs this converter builder. | A callback fires without a WebSocket path or the HTTP handler disappears. |
| U46.4 · Challenge | Register a third bean `middle` of order 0 after `late` and `early`. Compare callback order with the context’s `getBeanProvider(ServerHttpMessageConvertersCustomizer.class).orderedStream()` labels. | Trace `[late, early, middle]` → `[early, middle, late]`. The provider independently gives `[early, middle, late]` on both. | Three distinct priorities distinguish true ordering from just reversing the sequence. | The merge puts `middle` first or last, or the trace diverges from the provider. |

**Evidence and limits.** The PR supplies no description. Its change and the two `@Order` beans in `GraphQlWebMvcAutoConfigurationTests` support the priority requirement. Parent traces are predictions for explicit registration in this runner. Finding a handler alone cannot establish callback order.

**Technical notes.** Use `module/spring-boot-graphql` with Boot Test, `spring-boot-http-converter`, Spring MVC, Spring WebSocket, Jakarta Servlet and WebSocket APIs and Jackson for a default JSON converter. Register `@EnableConfigurationProperties(GraphQlProperties.class)`. Keep general MVC and HTTP converter auto-configuration out of the fixture to avoid unrelated callback invocations. No connection or schema query is required.

**Earlier work and fixture.** `examples/598-boot-fallback-bean-order` — Keep registration order and effective order as separate observations. Move the trace to the GraphQL converter builder.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/d849df08b6c48d98af7c6596e61596b2637ca76f/module/spring-boot-graphql/src/main/java/org/springframework/boot/graphql/autoconfigure/servlet/GraphQlWebMvcAutoConfiguration.java) · [GraphQlWebMvcAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/d2b538be086aa7af6c16a3d157a19ee76ee6499e/module/spring-boot-graphql/src/main/java/org/springframework/boot/graphql/autoconfigure/servlet/GraphQlWebMvcAutoConfiguration.java) · [GraphQlWebMvcAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/d2b538be086aa7af6c16a3d157a19ee76ee6499e/module/spring-boot-graphql/src/test/java/org/springframework/boot/graphql/autoconfigure/servlet/GraphQlWebMvcAutoConfigurationTests.java) · [module/spring-boot-graphql/build.gradle](https://github.com/spring-projects/spring-boot/blob/d2b538be086aa7af6c16a3d157a19ee76ee6499e/module/spring-boot-graphql/build.gradle)

**Implementation Git blobs.** `e759dd505d75cf1fc353f71856df3f7283d76945` → `a8fad3d1e5090c5e4b29d4c37d2bd06efb9a19ff`

## U47 · spring-projects/spring-boot#49730 — Keep a user-supplied gRPC observation interceptor unique

When an application provides an `ObservationGrpcServerInterceptor`, server observation auto-configuration should leave that instance as the sole candidate of its type.

**Merged [#49730](https://github.com/spring-projects/spring-boot/pull/49730)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/d413cc93ec8c3885b7ab4a83782c4282bfc0635c...3898a88eeff3fb914bd9379e634b29c21412e766) · [Routing](#comparison-index)

Parent `d413cc93ec8c3885b7ab4a83782c4282bfc0635c` → landed `3898a88eeff3fb914bd9379e634b29c21412e766`

**Public scenario.** Use `ApplicationContextRunner` with `AutoConfigurations.of(GrpcServerObservationAutoConfiguration.class)` and a bean returning `ObservationRegistry.create()`. Register a caller-owned `ObservationGrpcServerInterceptor` under `customMetrics`, declared with that concrete type and no primary designation. Read `getBeansOfType(ObservationGrpcServerInterceptor.class)` then call `getBean` by that type, comparing identities with the original instance.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U47.1 · Intent | Register `customMetrics` alongside enabled server observations. | Two candidates and a `NoUniqueBeanDefinitionException` on type lookup → only `customMetrics` and a lookup returning the user instance. | A caller supplying the precise interceptor type needs a unique injectable bean. The PR explicitly introduces conditional registration. | The merge still creates a second interceptor, replaces the user object or leaves type lookup ambiguous. |
| U47.2 · Variation | Change only the caller’s bean name to `manualObservation`. | Two candidates and ambiguity → a single candidate named `manualObservation`, identical to the supplied one. | The replacement contract depends on type. Neither chosen name collides with Boot’s default. | Backoff depends on the original name or lookup returns a different object. |
| U47.3 · Control | Omit the application interceptor and keep the registry. | Both supply exactly one `ObservationGrpcServerInterceptor`, also available under `grpcServerObservationInterceptor`. | The default bean serves applications without a replacement. | No default, two defaults or a type lookup inconsistent with the named bean. |
| U47.4 · Challenge | In the default-only control, add a lazy `GrpcServerObservationConvention` bean whose supplier increments a counter and returns a mock. Resolve only the interceptor and read the counter. | One default interceptor on both. Convention creations are `0` → `1`. | The PR also promises a supplied convention to the default interceptor. A lazy factory reveals resolution without requesting the convention directly. | The merge ignores the convention, creates it repeatedly or suppresses the default because a different bean type is present. |

**Evidence and limits.** The upstream test inspects a convention field on the default interceptor. It does not exercise the user replacement. A successful context start alone can hide two candidates. Lazy creation establishes resolution, while actual observation naming remains outside this case.

**Technical notes.** Use `module/spring-boot-grpc-server`, Spring gRPC Core, gRPC API, Micrometer Core and Observation, plus Boot Test. Mark the convention definition lazy with a bean definition customizer. Restrict lookups to the concrete interceptor type so optional coroutine interceptors cannot affect counts. No server is started.

**Earlier work and fixture.** `examples/602-boot-late-meter-ownership` — Keep the bean ownership check. Resolve the observation interceptor by type and check identity against the user bean.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/d413cc93ec8c3885b7ab4a83782c4282bfc0635c/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/GrpcServerObservationAutoConfiguration.java) · [GrpcServerObservationAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/3898a88eeff3fb914bd9379e634b29c21412e766/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/GrpcServerObservationAutoConfiguration.java) · [GrpcServerObservationAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/3898a88eeff3fb914bd9379e634b29c21412e766/module/spring-boot-grpc-server/src/test/java/org/springframework/boot/grpc/server/autoconfigure/GrpcServerObservationAutoConfigurationTests.java) · [module/spring-boot-grpc-server/build.gradle](https://github.com/spring-projects/spring-boot/blob/3898a88eeff3fb914bd9379e634b29c21412e766/module/spring-boot-grpc-server/build.gradle)

**Implementation Git blobs.** `19d2da8c2acfabf64fc10b9b5be82982898e7ec7` → `6fc6a7527a89434471c3ca66406f633b54a34c6a`

## U48 · spring-projects/spring-boot#51509 — Rejecting a missing HTTP client customizer at registration

A caller passing a null callback to `withCustomizer` should get a parameter-specific `IllegalArgumentException` from both the blocking and reactive builder APIs.

**Merged [#51509](https://github.com/spring-projects/spring-boot/pull/51509)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/fea4844b1a9893e164568957db2063460d3d3f03...f0e7cd9c5e997173bda5d13720e299833933d6dd) · [Routing](#comparison-index)

Parent `fea4844b1a9893e164568957db2063460d3d3f03` → landed `f0e7cd9c5e997173bda5d13720e299833933d6dd`

**Public scenario.** Keep the builder from `ClientHttpRequestFactoryBuilder.jdk()`. Call `withCustomizer(null)` without building first. Record the exception type, message and point of failure, then call `build()` on the saved builder. A valid callback records the object passed to it for an identity comparison with the build result.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U48.1 · Intent | Pass null to the single-callback method. | `NullPointerException` → `IllegalArgumentException` with `'customizer' must not be null`. Both reject during registration and the original builder still builds a `JdkClientHttpRequestFactory`. | The caller supplied an invalid argument. The PR and builder tests identify the diagnostic, and the method promises a separate builder for a successful registration. | The merge waits until build time, names the collection instead, or leaves the receiver unusable. |
| U48.2 · Variation | Change only the argument to a recording consumer and build the returned builder, then the original. | Both perform no callback during registration, pass the first build result to the consumer once, and leave the count at one after the original builds. | The callback customizes a built factory and belongs to the returned builder. | Either version calls it early, calls it twice or supplies a different factory. |
| U48.3 · Control | Use `withCustomizers(Collections.singletonList(null))` on a fresh JDK builder. | Both throw `IllegalArgumentException` with `'customizers' must not contain null elements` at registration. | An existing collection containing one invalid element has a distinct diagnostic from a missing single argument. | A revision accepts the element or gives the single-argument diagnostic. |
| U48.4 · Challenge | Repeat the null call on `ClientHttpConnectorBuilder.jdk()` and on lambda implementations of both builder interfaces whose `build(settings)` counts invocations. | All three give `NullPointerException` → the same singular `IllegalArgumentException` and message. Neither lambda runs. | Implementations inheriting the default method and concrete reactive builders expose the same single-callback contract through different code paths. | The merge corrects the JDK request factory but one of these paths still fails with a null pointer or starts building. |

**Evidence and limits.** The PR traces the parent failure to `List.of`. Both abstract builder test suites cover the singular diagnostic. The default-method checks extend that coverage. The landed diff omits the unrelated message edits mentioned in the description. Catching any exception would pass on the parent.

**Technical notes.** Use `module/spring-boot-http-client`, Spring Web, JDK HTTP support and the module’s WebFlux test dependencies for reactive types. Type the lambdas as `ClientHttpRequestFactoryBuilder<JdkClientHttpRequestFactory>` and `ClientHttpConnectorBuilder<JdkClientHttpConnector>`. No request is sent.

**Earlier work and fixture.** `examples/603-boot-webflux-milestone-codecs` — Separate connector construction from HTTP traffic. Register on one builder and follow the original independently.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/fea4844b1a9893e164568957db2063460d3d3f03/module/spring-boot-http-client/src/main/java/org/springframework/boot/http/client/AbstractClientHttpRequestFactoryBuilder.java) · [AbstractClientHttpRequestFactoryBuilder.java](https://github.com/spring-projects/spring-boot/blob/f0e7cd9c5e997173bda5d13720e299833933d6dd/module/spring-boot-http-client/src/main/java/org/springframework/boot/http/client/AbstractClientHttpRequestFactoryBuilder.java) · [AbstractClientHttpRequestFactoryBuilderTests.java](https://github.com/spring-projects/spring-boot/blob/f0e7cd9c5e997173bda5d13720e299833933d6dd/module/spring-boot-http-client/src/test/java/org/springframework/boot/http/client/AbstractClientHttpRequestFactoryBuilderTests.java) · [module/spring-boot-http-client/build.gradle](https://github.com/spring-projects/spring-boot/blob/f0e7cd9c5e997173bda5d13720e299833933d6dd/module/spring-boot-http-client/build.gradle) · [ClientHttpRequestFactoryBuilder.java](https://github.com/spring-projects/spring-boot/blob/f0e7cd9c5e997173bda5d13720e299833933d6dd/module/spring-boot-http-client/src/main/java/org/springframework/boot/http/client/ClientHttpRequestFactoryBuilder.java) · [AbstractClientHttpConnectorBuilder.java](https://github.com/spring-projects/spring-boot/blob/f0e7cd9c5e997173bda5d13720e299833933d6dd/module/spring-boot-http-client/src/main/java/org/springframework/boot/http/client/reactive/AbstractClientHttpConnectorBuilder.java) · [ClientHttpConnectorBuilder.java](https://github.com/spring-projects/spring-boot/blob/f0e7cd9c5e997173bda5d13720e299833933d6dd/module/spring-boot-http-client/src/main/java/org/springframework/boot/http/client/reactive/ClientHttpConnectorBuilder.java)

**Implementation Git blobs.** `07c1c4c8fc107f73472b114ae79c98f1aec82dc7` → `fb34423aed2f55f40c9fcd336a97c6dc98c6b7d5`

## U49 · spring-projects/spring-boot#50225 — Preserve milliseconds in scheduler shutdown limits

A caller configuring a task scheduler through the builder should retain the full millisecond portion of the shutdown wait period.

**Merged [#50225](https://github.com/spring-projects/spring-boot/pull/50225)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/37186284e411489c96455cf627c53c69aa44b7b9...fa8765717de572ca9db3fb27f50e8fbe1046ef56) · [Routing](#comparison-index)

Parent `37186284e411489c96455cf627c53c69aa44b7b9` → landed `fa8765717de572ca9db3fb27f50e8fbe1046ef56`

**Public scenario.** Pass a recording `ThreadPoolTaskScheduler` subclass to `new ThreadPoolTaskSchedulerBuilder().awaitTerminationPeriod(Duration.ofMillis(n)).configure(recorder)`. Override the public seconds and milliseconds setters to record an effective duration in milliseconds, multiplying seconds by `1000L`. Use an unset sentinel distinct from zero and check the returned scheduler’s identity.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U49.1 · Intent | Configure `n = 50`. | The recorder receives `0` → `50` ms. | Fifty milliseconds is a positive interval shorter than one whole second. | The merged call leaves the recorder unset or records zero. |
| U49.2 · Variation | Change only `n` to `1050`. | The effective limit is `1000` → `1050` ms. | The extra second contributes exactly 1000 ms and leaves the original 50 ms remainder. | The merge records `1000`, `50` or a seconds-scaled value. |
| U49.3 · Control | Use `n = 2000`. | Both record `2000` ms and return the supplied scheduler. | Two seconds is exactly representable through either unit. | A changed whole-second limit or a replacement scheduler. |
| U49.4 · Challenge | Keep the builder for `50`, derive a second with `awaitTerminationPeriod(Duration.ofMillis(2050))` and configure fresh recorders from the derived builder then the first. | The readbacks are `[2000, 0]` → `[2050, 50]` ms in call order. | The builder returns a new configuration. Changing its period must leave the retained configuration usable. | The first builder takes on the derived setting, or only one merged configuration preserves its remainder. |

**Evidence and limits.** The PR identifies truncation and changes the upstream example from one minute to 50 ms. Its field assertion supports the example. Observing the public recipient also tests unit conversion without relying on field names. A whole-second example alone passes before the fix.

**Technical notes.** Use 3.5.x `spring-boot` and its Spring Context scheduler. Capture `setAwaitTerminationSeconds(int)` and `setAwaitTerminationMillis(long)` without starting the scheduler or timing shutdown. The claim concerns only the configured duration.

**Earlier work and fixture.** `examples/639-boot-retry-policy-budget` — Reuse a duration boundary comparison. Observe the scheduler setting in milliseconds before any shutdown wait.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/37186284e411489c96455cf627c53c69aa44b7b9/spring-boot-project/spring-boot/src/main/java/org/springframework/boot/task/ThreadPoolTaskSchedulerBuilder.java) · [ThreadPoolTaskSchedulerBuilder.java](https://github.com/spring-projects/spring-boot/blob/fa8765717de572ca9db3fb27f50e8fbe1046ef56/spring-boot-project/spring-boot/src/main/java/org/springframework/boot/task/ThreadPoolTaskSchedulerBuilder.java) · [ThreadPoolTaskSchedulerBuilderTests.java](https://github.com/spring-projects/spring-boot/blob/fa8765717de572ca9db3fb27f50e8fbe1046ef56/spring-boot-project/spring-boot/src/test/java/org/springframework/boot/task/ThreadPoolTaskSchedulerBuilderTests.java) · [spring-boot-project/spring-boot/build.gradle](https://github.com/spring-projects/spring-boot/blob/fa8765717de572ca9db3fb27f50e8fbe1046ef56/spring-boot-project/spring-boot/build.gradle)

**Implementation Git blobs.** `8b7852ba79852044a1c0db5d0059072ee2344b8f` → `07e72d3cdc36930630979636492acd4eb11ce71c`

## U50 · spring-projects/spring-boot#52878 — Pass an unlimited export timeout to OpenTelemetry

A zero timeout should map to the largest duration the SDK can represent in signed nanoseconds, so constructing a batch processor can complete.

**Merged [#52878](https://github.com/spring-projects/spring-boot/pull/52878)** · [Full comparison](https://github.com/spring-projects/spring-boot/compare/cfdaceca6eba4bc587ef71950ef6f9e48068babc...7af5fd93030caeb1216c75819b49ee162bf73953) · [Routing](#comparison-index)

Parent `cfdaceca6eba4bc587ef71950ef6f9e48068babc` → landed `7af5fd93030caeb1216c75819b49ee162bf73953`

**Public scenario.** Start the verification runner with `OTEL_BLRP_EXPORT_TIMEOUT=0`, `OTEL_BSP_EXPORT_TIMEOUT=0` and `OTEL_EXPORTER_OTLP_LOGS_TIMEOUT=250` and no competing settings. Call `new OpenTelemetryEnvironmentVariableEnvironmentPostProcessor(new DeferredLogs()).postProcessEnvironment(env, new SpringApplication())` on a fresh `StandardEnvironment`. Read each property with `getRequiredProperty`, retain its value, parse with `Duration.parse` and call `toNanos()`.

### Claims

| ID and role | Input or history | Expected before → after, or relation on both | Independent basis | What would refute it |
|---|---|---|---|---|
| U50.1 · Intent | Read `management.opentelemetry.logging.export.timeout`. | Parent maps to `Long.MAX_VALUE` seconds and `toNanos()` throws `ArithmeticException` → merge converts successfully to exactly `Long.MAX_VALUE` nanoseconds. | Zero means unlimited per the PR. A signed long cannot hold its maximum value multiplied by a billion. Its maximum nanosecond count is representable. | The merge overflows, returns zero or truncates the limit. |
| U50.2 · Variation | Change only the property selector to `management.opentelemetry.tracing.export.timeout` in the same environment. | Parent overflows on conversion → merge returns `Long.MAX_VALUE` nanoseconds. | The span and log processors have the same zero-timeout convention and both received zero. | The span timeout is missing or the merged conversion differs from the log timeout. |
| U50.3 · Control | Select `management.opentelemetry.logging.export.otlp.timeout` for the finite exporter setting. | Both return 250,000,000 nanoseconds. | The exporter received 250 milliseconds. Each millisecond contributes one million nanoseconds. | Either maps the exporter to infinity or scales it by a different unit. |
| U50.4 · Challenge | Feed the original mapped log processor string directly to `ApplicationContextRunner.withPropertyValues` for the same key with `OpenTelemetrySdkAutoConfiguration` and `OpenTelemetryLoggingAutoConfiguration`. Inspect startup and request `BatchLogRecordProcessor`. | Parent startup fails with an arithmetic overflow in the cause chain → merge starts and exposes one processor. | The SDK needs a duration it can consume. Successful parsing alone leaves the failing conversion untested. | The merged context fails to start with the mapped timeout, or starts without the expected processor. |

**Evidence and limits.** The PR reports overflow for the log processor. The post-processor regression checks mapped strings for multiple signals. The SDK regression supplies a duration independently. Following the actual mapped value into the SDK and checking the span conversion are proposed observations.

**Technical notes.** Use `module/spring-boot-opentelemetry`, its managed OpenTelemetry SDK logs dependency and Boot's test context runner. Set the variables on the runner itself because the public constructor reads `System.getenv`. The processor and context run in process with no export traffic. This tests representability, without waiting for a timeout.

**Earlier work and fixture.** `examples/623-boot-otlp-signal-defaults` — Keep signal-specific settings separate. Replace the collector with a check of the SDK processor and its input duration.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/cfdaceca6eba4bc587ef71950ef6f9e48068babc/module/spring-boot-opentelemetry/src/main/java/org/springframework/boot/opentelemetry/autoconfigure/OpenTelemetryEnvironmentVariables.java) · [OpenTelemetryEnvironmentVariables.java](https://github.com/spring-projects/spring-boot/blob/7af5fd93030caeb1216c75819b49ee162bf73953/module/spring-boot-opentelemetry/src/main/java/org/springframework/boot/opentelemetry/autoconfigure/OpenTelemetryEnvironmentVariables.java) · [OpenTelemetryEnvironmentVariableEnvironmentPostProcessorTests.java](https://github.com/spring-projects/spring-boot/blob/7af5fd93030caeb1216c75819b49ee162bf73953/module/spring-boot-opentelemetry/src/test/java/org/springframework/boot/opentelemetry/autoconfigure/OpenTelemetryEnvironmentVariableEnvironmentPostProcessorTests.java) · [module/spring-boot-opentelemetry/build.gradle](https://github.com/spring-projects/spring-boot/blob/7af5fd93030caeb1216c75819b49ee162bf73953/module/spring-boot-opentelemetry/build.gradle) · [OpenTelemetryEnvironmentVariableEnvironmentPostProcessor.java](https://github.com/spring-projects/spring-boot/blob/7af5fd93030caeb1216c75819b49ee162bf73953/module/spring-boot-opentelemetry/src/main/java/org/springframework/boot/opentelemetry/autoconfigure/OpenTelemetryEnvironmentVariableEnvironmentPostProcessor.java)

**Implementation Git blobs.** `45addd2461bdba34b18ab0c1df5818bc5ab2cca0` → `35284a075b5d5f51d84b36a65b5cde27c8c8d421`

## Comparison index

Every behavioral row targets `shipped-runtime` for callers of the shipped API. The route is `build-proof`. Its minimum input is the original module, ordered dependencies and observation JVM. Tests and documentation supply evidence about intent. Unobserved branches, secondary modules and broader performance effects remain outside the claims. The case order and decision digests identify the corresponding entries in the accompanying routing record.

| Case | Runtime subject | Files in comparison | Decision SHA-256 |
|---|---|---:|---|
| U46 | `subject-af0190bfc1b8` | 2 | `735c3d0b0a0c9fdd818e01e59566db8994c0f5fa497d100e24f31a63cde3c02a` |
| U47 | `subject-af0190bfc1b8` | 2 | `f908fecc1cd7ffbdfa2d27fa2d27bba38626d7e31a2c790b8b33b3f13f14a767` |
| U48 | `subject-af0190bfc1b8` | 6 | `bb04e393eedbe602262cf6bee7cae541d2b5f35d35be53e64c0bced9399be05c` |
| U49 | `subject-af0190bfc1b8` | 2 | `fab8ddb6477a9fb78282b016f2b226c31725cf9e578dc5fed2439169aad3091a` |
| U50 | `subject-af0190bfc1b8` | 4 | `beadb9109ff20a4b5a21b5a936ba6b9a405300971d178f766c8513e0ecd7b102` |

## Stopping point

Account for all five comparisons and all 20 rows. For each, publish the strongest justified result with its pins, bounds, controls and evidence path, or name the first unmet prerequisite and what would make a retry useful. Preserve disagreements with the predictions. Keep later repairs and unrelated changes outside these comparisons.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boot-u46-u50-customization",
    "family": null,
    "intent": "pull-requests",
    "lineage": {
      "copyPath": "llm-dlc/loops/boot-u46-u50-customization.md",
      "kind": "legacy-import"
    },
    "predecessor": "97865383dba548b716ca954f8ec07563441d00fe96c19293e54ac98995d340a6",
    "queueName": "boot-u46-u50-customization",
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

- **Brief ID:** `boot-u46-u50-customization` · **Revision:** `7` · **Record kind:** `runnable`
- **Definition SHA-256:** `0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589` · **Predecessor:** `97865383dba548b716ca954f8ec07563441d00fe96c19293e54ac98995d340a6`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `a8da209ce379d7d4cb6537eafdd19fbc09adf090`

Domain run boot-u46-u50-customization landed at a8da209ce379d7d4cb6537eafdd19fbc09adf090.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| setup | 1 | original | established | claude / claude-opus-5-6 (high) | `3bb364d1-378` | $3.71 | `0b511bca5b8d` |
| domain | 1 | original | established | claude / claude-fable-5-2 (xhigh) | `32b29a4a-e6c` | $30.93 | `a8da209ce379` |
| review | 1 | original | established | agy / gemini-4-neon (xhigh) | `029b5685-639` | $3.37 | `a8da209ce379` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | completed | new | phase-start | `3bb364d1-3782-487e-b6d7-813681bb702a` | — |
| domain | completed | previous | phase-start | `32b29a4a-e6cb-40be-96fe-241a08dda1a8` | — |
| review | inactive | disabled | admission | `—` | — |
| review | completed | previous | phase-start | `029b5685-639c-4802-9f10-08b49720162b` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-15T06:13:48Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Record the previous settings before the reviewed update |
| 2026-12-15T06:13:48Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.artifacts.enabled, settings.execution.earlySetup, settings.origins.earlySetup | The user enabled early setup for the remaining briefs that support it |
| 2026-12-15T09:32:24Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | runtimeRules.phases.domain.session.scope.client, settings.origins.client, settings.origins.effort, settings.origins.model, settings.phases.d… | The user moved the remaining Boot U briefs' domain work to Claude Fable 5.2 at xhigh after boot-u01's Codex filter stop (VF-061). |
| 2026-12-15T17:59:40Z | 3 → 4 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.earlySetup | The user turned early setup off for future briefs; ordinary setup runs on each brief's turn. |
| 2026-12-21T13:10:34Z | 4 → 5 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | prompts.review.continue, prompts.review.continueInline, prompts.review.first, prompts.review.firstInline, prompts.review.inlineContinue, pro… | The user added a pre-landing review to the remaining Boot briefs: Gemini 4 Neon at xhigh on agy, one cycle. |
| 2026-12-21T22:21:37Z | 5 → 6 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.ending, settings.origins.setup, settings.phases.setup.model | Use Opus 5.6 for setup (the user, 2026-12-21) |
| 2026-12-21T23:18:15Z | 6 → 7 | settings-change | Claude Code session 7d663278-cddd-41c6-8982-a4bd1f388931 | prompts.review.continue, prompts.review.continueInline, prompts.review.first, prompts.review.firstInline, prompts.review.inlineContinue, pro… | Use the current reviewer instructions, which run the indirect tests once before a landing. |
| 2026-12-22T12:15:52Z | 7 → 7 | setup-handoff | boot-u46-u50-customization-setup | annotations.setupRecord | Attached setup record annotation from llm-dlc/loops/boot-u46-u50-customization-setup.md |
| 2026-12-22T13:26:55Z | 7 → 7 | review-notes | boot-u46-u50-customization-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from boot-u46-u50-customization-review |
| 2026-12-22T13:29:34Z | 7 → 7 | result-recorded | brief_queue.py | result-recorded | Landed boot-u46-u50-customization at a8da209ce379d7d4cb6537eafdd19fbc09adf090 |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-22T12:15:52Z",
      "causalOrder": [
        "2026-12-22T12:15:52Z",
        "setup-ann-4995e8207ed6cf96"
      ],
      "digest": "4995e8207ed6cf961253b483132ef2316d3c677aeb88fad8580c8c818d016a96",
      "eventId": "setup-ann-4995e8207ed6cf96",
      "kind": "setup-annotation",
      "record": "llm-dlc/loops/boot-u46-u50-customization-setup.md",
      "setupRun": "boot-u46-u50-customization-setup"
    },
    {
      "at": "2026-12-22T13:26:55Z",
      "causalOrder": [
        "2026-12-22T13:26:55Z",
        "review-notes-boot-u46-u50-customization-review-82ee86d1128b"
      ],
      "eventId": "review-notes-boot-u46-u50-customization-review-82ee86d1128b",
      "kind": "review-notes",
      "reviewRun": "boot-u46-u50-customization-review",
      "sha256": "82ee86d1128b44e7791b8ad3ece04e440d3dea99685b3fa80a4cfd09902b9bc3",
      "text": "## Review & Fixer Notes\n\n- **Fixes applied:** None. Reviewed all four commits `f61f38f50636..e2ae47984aee` (`ovukonus..mxqrkmsu`) against `briefs/accepted/boot-u46-u50-customization.md` and found no bugs, regressions, lost constraints, copied defaults, inventory drift, or broken links/digests:\n  - Audited the shared `\"environment\"` deployment option in `examples/tools/targets/public_comparison.py`, its test in `examples/tools/targets/test_upgrade_review.py`, `lib/tests/costs.json`, `llm-dlc/project-proof.md`, `llm-dlc/tools/project_schedule_cover.py`, and its change-log entry `itl/changes/2026/12/deployment-environment-variables-c03adcd10d0b34d5.md` (all 5 evidence SHA-256 digests and relative links verified; `verify_public_runtime` and `project_reuse.py` preserve/bind `\"environment\"` via `deployments` equality and `runtime.json` hashing).\n  - Read all five `PublicCaller.java` files (U46 `#50908`, U47 `#49730`, U48 `#51509`, U49 `#50225`, U50 `#52878`), verified byte-exact reuse of `Recorder.java` (`#52179` at `94c1a335194c`) and `Starts.java` (`#52562` at `47c473de4db4`), and programmatically reconciled `llm-dlc/loops/boot-u46-u50-customization-results.md` against the plans, twice-staged reviews in `verification/.state/staged-reviews/`, and collector commit `c71a9c83e1ef` (68/68 observations matched, 25 changed / 9 unchanged / 5 controls, 1,874 launch classpath entries with 2 entry-bound on U49, 1,602 archive members with 11 byte-changed class files, timings `54.3s` requestedSteps / `235.7s` preparation / `293.0s` elapsed, peak memory `293/268/249/386/278 MiB`, all 5 `plan.json` and staged `review.md` SHA-256s, and all 47 local/anchor/collector/unpublished-review links).\n  - Verification run:\n    - `python3 lib/tools/test_costs.py run --changed --from c2f8d786294f --indirect`: `253/253` suites passed (`3,999` executed, `6` skipped, `clean-pass`, run `b16b2f0b061f4876ba51e53099618070`).\n    - `python3 examples/tools/targets/test_upgrade_review.py -v` (`12/12` OK), `python3 -m unittest llm-dlc/tools/test_project_schedule_cover.py -v` (`16/16` OK), `python3 lib/tools/test_costs.py lint` (OK), `python3 llm-dlc/tools/project_plan.py check` for all five PRs (all OK), `python3 llm-dlc/tools/test_change_log.py -v` (OK), `python3 llm-dlc/tools/doc_links.py --from c2f8d786294f` and `--result briefs/accepted/boot-u46-u50-customization.md` (OK), `python3 jobs/test_script_inventory.py` (OK), `python3 llm-dlc/tools/retired.py check` (OK), `python3 llm-dlc/tools/finding_numbers.py check` (OK), `python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/d059e460876831ef94c0df0b57c3661bdad70cacec78d99425664f492d4b8343/914d3b97e21d56dac930dfaf5a620c227ba2fa0669c34d5eb6d98d9b8e1ea8ed.json` (OK), and `python3 llm-dlc/tools/sync.py check` (`0` errors, `0` warnings for a person to judge).\n- **Notes / follow-ups:**\n  - `examples/tools/targets/public_comparison.py` (`LAUNCH_ENVIRONMENT`, `LAUNCH_ENVIRONMENT_PREFIXES`) and `llm-dlc/tools/project_schedule_cover.py`: the per-deployment `\"environment\"` option cleanly guards HotSpot/Linux launch and service variables (`PATH`, `HOME`, `TMPDIR`, `TZ`, `LANG`, `LANGUAGE`, `CLASSPATH`, `_JAVA_OPTIONS`, `JAVA_*`, `JDK_*`, `LD_*`, `LC_*`, `PUBLIC_COMPARISON_*`) and is refused by schedule exploration. Minor non-blocking follow-ups if this option expands later: `llm-dlc/tools/test_project_schedule_cover.py` does not yet have a dedicated test asserting the `\"environment\"` refusal, and non-Linux/non-HotSpot loader variables (`DYLD_*`, `IBM_JAVA_OPTIONS`, `OPENJ9_JAVA_OPTIONS`) are outside the current denylist (not applicable on this Linux HotSpot/Temurin runner).\n  - `verification/projects/spring-projects/spring-boot/49730/d413cc93ec8c3885b7ab4a83782c4282bfc0635c-3898a88eeff3fb914bd9379e634b29c21412e766/public/caller/PublicCaller.java` and `llm-dlc/loops/boot-u46-u50-customization-results.md`: U47.4 used a hand-written `GrpcServerObservationConvention` stand-in instead of a mock so no mocking agent runs in the observation JVM; already flagged in the results page for the brief owner.\n  - `llm-dlc/loops/boot-u46-u50-customization-results.md`: the five canonical `review.md` links await post-landing publication by maintenance, the ten `runs/` links resolve in collector commit `c71a9c83e1ef` at landing, and the outside-the-rows `ThreadPoolTaskExecutorBuilder` sub-second `keepAlive` candidate was checked only with the JDK alone and awaits a successor Boot comparison before any upstream report."
    }
  ],
  "appliedEvents": {
    "ev-10f97125239bd46c": {
      "at": "2026-12-15T17:59:40Z",
      "kind": "settings-change"
    },
    "ev-22c518937f5070f4": {
      "at": "2026-12-21T13:10:34Z",
      "kind": "settings-change"
    },
    "ev-5e78e89dbc203388": {
      "at": "2026-12-15T06:13:48Z",
      "kind": "created"
    },
    "ev-9964be17e117bd15": {
      "at": "2026-12-15T09:32:24Z",
      "kind": "settings-change"
    },
    "ev-acc396e5a2b4e0c2": {
      "at": "2026-12-21T23:18:15Z",
      "kind": "settings-change"
    },
    "ev-b1d96b10223883d6": {
      "at": "2026-12-21T22:21:37Z",
      "kind": "settings-change"
    },
    "ev-bf72a45d5c8ad551": {
      "at": "2026-12-15T06:13:48Z",
      "kind": "settings-change"
    },
    "land-bind-3645f143a24770": {
      "at": "2026-12-22T12:15:52Z",
      "causalOrder": [
        "2026-12-22T12:15:52Z",
        "1-land",
        "3645f143a24770"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-9657787c757568": {
      "at": "2026-12-22T13:29:34Z",
      "causalOrder": [
        "2026-12-22T13:29:34Z",
        "1-land",
        "9657787c757568"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-fd5d461d4cbad0": {
      "at": "2026-12-22T13:29:34Z",
      "causalOrder": [
        "2026-12-22T13:29:34Z",
        "1-land",
        "fd5d461d4cbad0"
      ],
      "kind": "runtime-binding"
    },
    "land-res-fd5d461d4cbad0": {
      "at": "2026-12-22T13:29:34Z",
      "causalOrder": [
        "2026-12-22T13:29:34Z",
        "land-res-fd5d461d4cbad0"
      ],
      "kind": "result-recorded"
    },
    "land-run-3645f143a24770": {
      "at": "2026-12-22T12:15:52Z",
      "causalOrder": [
        "2026-12-22T12:15:52Z",
        "1-land",
        "3645f143a24770"
      ],
      "kind": "run-recorded"
    },
    "land-run-9657787c757568": {
      "at": "2026-12-22T13:29:34Z",
      "causalOrder": [
        "2026-12-22T13:29:34Z",
        "1-land",
        "9657787c757568"
      ],
      "kind": "run-recorded"
    },
    "land-run-fd5d461d4cbad0": {
      "at": "2026-12-22T13:29:34Z",
      "causalOrder": [
        "2026-12-22T13:29:34Z",
        "1-land",
        "fd5d461d4cbad0"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-09a9682c8937b6": {
      "at": "2026-12-22T12:16:10Z",
      "causalOrder": [
        "2026-12-22T12:16:10Z",
        "0-launch",
        "09a9682c8937b6"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-65e3db9c2ad4ae": {
      "at": "2026-12-22T13:09:38Z",
      "causalOrder": [
        "2026-12-22T13:09:38Z",
        "0-launch",
        "65e3db9c2ad4ae"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-b2f9ae9209f7ef": {
      "at": "2026-12-22T11:26:04Z",
      "causalOrder": [
        "2026-12-22T11:26:04Z",
        "0-launch",
        "b2f9ae9209f7ef"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-09a9682c8937b6": {
      "at": "2026-12-22T12:16:10Z",
      "causalOrder": [
        "2026-12-22T12:16:10Z",
        "0-launch",
        "09a9682c8937b6"
      ],
      "kind": "run-recorded"
    },
    "launch-run-65e3db9c2ad4ae": {
      "at": "2026-12-22T13:09:38Z",
      "causalOrder": [
        "2026-12-22T13:09:38Z",
        "0-launch",
        "65e3db9c2ad4ae"
      ],
      "kind": "run-recorded"
    },
    "launch-run-b2f9ae9209f7ef": {
      "at": "2026-12-22T11:26:04Z",
      "causalOrder": [
        "2026-12-22T11:26:04Z",
        "0-launch",
        "b2f9ae9209f7ef"
      ],
      "kind": "run-recorded"
    },
    "review-notes-boot-u46-u50-customization-review-82ee86d1128b": {
      "at": "2026-12-22T13:26:55Z",
      "causalOrder": [
        "2026-12-22T13:26:55Z",
        "review-notes-boot-u46-u50-customization-review-82ee86d1128b"
      ],
      "kind": "annotation"
    },
    "setup-ann-4995e8207ed6cf96": {
      "at": "2026-12-22T12:15:52Z",
      "causalOrder": [
        "2026-12-22T12:15:52Z",
        "setup-ann-4995e8207ed6cf96"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "boot-u46-u50-customization",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-15T06:13:48Z",
      "changes": [],
      "eventId": "ev-5e78e89dbc203388",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "2c1f6398c04afca99008085d71cc84f0af4ae57f8b0ec3b93f13481cc2ae8749",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Record the previous settings before the reviewed update"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.artifacts.enabled",
        "settings.execution.earlySetup",
        "settings.origins.earlySetup"
      ],
      "at": "2026-12-15T06:13:48Z",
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
      "eventId": "ev-bf72a45d5c8ad551",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "850c892ee6c612a76a0ba8f7638cfee5bf53be3ee62a177dc00e0d21fde52174",
      "newRevision": 2,
      "priorDefinitionSha256": "2c1f6398c04afca99008085d71cc84f0af4ae57f8b0ec3b93f13481cc2ae8749",
      "priorRevision": 1,
      "reason": "The user enabled early setup for the remaining briefs that support it"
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
      "at": "2026-12-15T09:32:24Z",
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
      "eventId": "ev-9964be17e117bd15",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "1e204e4f3a13e1589b66d111cf5243dcce0624b640aadda1b620e42eea627b69",
      "newRevision": 3,
      "priorDefinitionSha256": "850c892ee6c612a76a0ba8f7638cfee5bf53be3ee62a177dc00e0d21fde52174",
      "priorRevision": 2,
      "reason": "The user moved the remaining Boot U briefs' domain work to Claude Fable 5.2 at xhigh after boot-u01's Codex filter stop (VF-061)."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.execution.earlySetup"
      ],
      "at": "2026-12-15T17:59:40Z",
      "changes": [
        {
          "after": "no",
          "before": "yes",
          "field": "settings.execution.earlySetup"
        }
      ],
      "eventId": "ev-10f97125239bd46c",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "c11f4e634611e0e11a14e2c5cf6e5df01ce422d24e8fc19ae194e98cebebbcd7",
      "newRevision": 4,
      "priorDefinitionSha256": "1e204e4f3a13e1589b66d111cf5243dcce0624b640aadda1b620e42eea627b69",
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
      "at": "2026-12-21T13:10:34Z",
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
      "eventId": "ev-22c518937f5070f4",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "48ba93ef4d4750059223fe8781e9af4c93416647217a50efe2a65c24b06b824b",
      "newRevision": 5,
      "priorDefinitionSha256": "c11f4e634611e0e11a14e2c5cf6e5df01ce422d24e8fc19ae194e98cebebbcd7",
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
      "at": "2026-12-21T22:21:37Z",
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
      "eventId": "ev-b1d96b10223883d6",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "97865383dba548b716ca954f8ec07563441d00fe96c19293e54ac98995d340a6",
      "newRevision": 6,
      "priorDefinitionSha256": "48ba93ef4d4750059223fe8781e9af4c93416647217a50efe2a65c24b06b824b",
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
      "at": "2026-12-21T23:18:15Z",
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
      "eventId": "ev-acc396e5a2b4e0c2",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "newRevision": 7,
      "priorDefinitionSha256": "97865383dba548b716ca954f8ec07563441d00fe96c19293e54ac98995d340a6",
      "priorRevision": 6,
      "reason": "Use the current reviewer instructions, which run the indirect tests once before a landing."
    },
    {
      "actor": "boot-u46-u50-customization-setup",
      "affected": [
        "annotations.setupRecord"
      ],
      "at": "2026-12-22T12:15:52Z",
      "causalOrder": [
        "2026-12-22T12:15:52Z",
        "setup-ann-4995e8207ed6cf96"
      ],
      "changes": [],
      "eventId": "setup-ann-4995e8207ed6cf96",
      "eventRef": "4995e8207ed6cf961253b483132ef2316d3c677aeb88fad8580c8c818d016a96",
      "kind": "setup-handoff",
      "newDefinitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "newRevision": 7,
      "priorDefinitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "priorRevision": 7,
      "reason": "Attached setup record annotation from llm-dlc/loops/boot-u46-u50-customization-setup.md"
    },
    {
      "actor": "boot-u46-u50-customization-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-22T13:26:55Z",
      "causalOrder": [
        "2026-12-22T13:26:55Z",
        "review-notes-boot-u46-u50-customization-review-82ee86d1128b"
      ],
      "changes": [],
      "eventId": "review-notes-boot-u46-u50-customization-review-82ee86d1128b",
      "eventRef": "boot-u46-u50-customization-review",
      "kind": "review-notes",
      "newDefinitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "newRevision": 7,
      "priorDefinitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "priorRevision": 7,
      "reason": "Recorded pre-landing review & fixer notes from boot-u46-u50-customization-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-22T13:29:34Z",
      "causalOrder": [
        "2026-12-22T13:29:34Z",
        "land-res-fd5d461d4cbad0"
      ],
      "changes": [],
      "eventId": "land-res-fd5d461d4cbad0",
      "eventRef": "land-res-fd5d461d4cbad0",
      "kind": "result-recorded",
      "newDefinitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "newRevision": 7,
      "priorDefinitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "priorRevision": 7,
      "reason": "Landed boot-u46-u50-customization at a8da209ce379d7d4cb6537eafdd19fbc09adf090"
    }
  ],
  "definitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-22T13:29:34Z",
        "land-res-fd5d461d4cbad0"
      ],
      "consumedRevision": [
        "2026-12-22T13:29:34Z",
        "land-res-fd5d461d4cbad0"
      ],
      "publicationState": [
        "2026-12-22T13:29:34Z",
        "land-res-fd5d461d4cbad0"
      ],
      "resultRevision": [
        "2026-12-22T13:29:34Z",
        "land-res-fd5d461d4cbad0"
      ],
      "status": [
        "2026-12-22T13:29:34Z",
        "land-res-fd5d461d4cbad0"
      ],
      "summary": [
        "2026-12-22T13:29:34Z",
        "land-res-fd5d461d4cbad0"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
    "consumedRevision": 7,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "a8da209ce379d7d4cb6537eafdd19fbc09adf090",
    "scope": null,
    "status": "completed",
    "summary": "Domain run boot-u46-u50-customization landed at a8da209ce379d7d4cb6537eafdd19fbc09adf090."
  },
  "runs": [
    {
      "at": "2026-12-22T12:15:52Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "msspqlrnprvzkopymwtmxsolpwklsrlv",
      "briefRevision": 7,
      "causalOrder": [
        "2026-12-22T12:15:52Z",
        "1-land",
        "3645f143a24770"
      ],
      "client": "claude",
      "definitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "effort": "high",
      "endedAt": "2026-12-22T12:15:17Z",
      "eventId": "land-run-3645f143a24770",
      "landedRevision": "0b511bca5b8df053d2f9b924ffc15edda40f16e2",
      "model": "claude-opus-5-6",
      "phase": "setup",
      "runId": "boot-u46-u50-customization-setup",
      "session": "3bb364d1-3782-487e-b6d7-813681bb702a",
      "startedAt": "2026-12-22T11:26:04Z",
      "status": "established",
      "usage": {
        "source": "single-boot-u46-u50-customization-setup/turns.jsonl",
        "unknownTurns": 0,
        "usd": 3.7072
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T13:29:34Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "mrvunxnvqlxmzxumwspmzvttokqmrtpn",
      "briefRevision": 7,
      "causalOrder": [
        "2026-12-22T13:29:34Z",
        "1-land",
        "fd5d461d4cbad0"
      ],
      "client": "claude",
      "definitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "effort": "xhigh",
      "endedAt": "2026-12-22T13:09:21Z",
      "eventId": "land-run-fd5d461d4cbad0",
      "landedRevision": "a8da209ce379d7d4cb6537eafdd19fbc09adf090",
      "model": "claude-fable-5-2",
      "phase": "domain",
      "runId": "boot-u46-u50-customization",
      "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8",
      "startedAt": "2026-12-22T12:16:10Z",
      "status": "established",
      "usage": {
        "source": "single-boot-u46-u50-customization/turns.jsonl",
        "unknownTurns": 0,
        "usd": 30.9312
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T13:29:34Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "mxqrkmsunloqulsvummutwvttnqloyop",
      "briefRevision": 7,
      "causalOrder": [
        "2026-12-22T13:29:34Z",
        "1-land",
        "9657787c757568"
      ],
      "client": "agy",
      "definitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "effort": "xhigh",
      "endedAt": "2026-12-22T13:28:50Z",
      "eventId": "land-run-9657787c757568",
      "landedRevision": "a8da209ce379d7d4cb6537eafdd19fbc09adf090",
      "model": "gemini-4-neon",
      "phase": "review",
      "runId": "boot-u46-u50-customization-review",
      "session": "029b5685-639c-4802-9f10-08b49720162b",
      "startedAt": "2026-12-22T13:09:38Z",
      "status": "established",
      "usage": {
        "source": "single-boot-u46-u50-customization-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 3.3666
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
      "at": "2026-12-22T12:15:52Z",
      "attempt": 1,
      "baseRevision": "msspqlrnprvzkopymwtmxsolpwklsrlv",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T12:15:52Z",
        "1-land",
        "3645f143a24770"
      ],
      "client": "claude",
      "definitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "effort": "high",
      "eventId": "land-bind-3645f143a24770",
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
      "landedRevision": "0b511bca5b8df053d2f9b924ffc15edda40f16e2",
      "model": "claude-opus-5-6",
      "phase": "setup",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": false,
        "client": "claude",
        "session": "3bb364d1-3782-487e-b6d7-813681bb702a"
      },
      "revision": 7,
      "run": "boot-u46-u50-customization-setup",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-22T13:29:34Z",
      "attempt": 1,
      "baseRevision": "mrvunxnvqlxmzxumwspmzvttokqmrtpn",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T13:29:34Z",
        "1-land",
        "fd5d461d4cbad0"
      ],
      "client": "claude",
      "definitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "effort": "xhigh",
      "eventId": "land-bind-fd5d461d4cbad0",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 76770,
        "did": "nothing",
        "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8",
        "setting": "compact",
        "threshold": 450000,
        "why": "76,770 tokens of context, under the 450,000-token threshold at launch"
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
      "landedRevision": "a8da209ce379d7d4cb6537eafdd19fbc09adf090",
      "model": "claude-fable-5-2",
      "phase": "domain",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": true,
        "client": "claude",
        "session": "32b29a4a-e6cb-40be-96fe-241a08dda1a8"
      },
      "revision": 7,
      "run": "boot-u46-u50-customization",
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
      "at": "2026-12-22T13:29:34Z",
      "attempt": 1,
      "baseRevision": "mxqrkmsunloqulsvummutwvttnqloyop",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-22T13:29:34Z",
        "1-land",
        "9657787c757568"
      ],
      "client": "agy",
      "definitionSha256": "0a781805751446d15b9f1e9e4bc14ec5d129f57c0b42562f74bab673a7204589",
      "effort": "xhigh",
      "eventId": "land-bind-9657787c757568",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 500747,
        "did": "compact-first",
        "session": "029b5685-639c-4802-9f10-08b49720162b",
        "setting": "compact",
        "threshold": 450000,
        "why": "500,747 tokens of context, at or over the 450,000-token threshold at launch. The queue requests compaction before the first text. The loop records the outcome"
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
      "landedRevision": "a8da209ce379d7d4cb6537eafdd19fbc09adf090",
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
      "run": "boot-u46-u50-customization-review",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
