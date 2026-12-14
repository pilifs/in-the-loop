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
