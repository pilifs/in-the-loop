---
format: durable-brief/v1
briefId: boot-v01-v10-organic
revision: 11
definitionSha256: 5b12da4423b934db435edfcc1809e8fcb51957a16a6018a137981e56c8802c21
predecessor: 224f4042af65e6c6a685f6d358807345b5e01223b4f2c80dfe4a8b22f3acbfd4
recordKind: runnable
---

# Spring Boot V01–V10 · Recent merges, newest first

**10 merged pull requests · 45 claims · 21 November–11 December 2026 UTC**

## Start here

**Ordinary setup needs only this file.** Read [Setup and evidence](#setup-and-evidence), then select a case in the [PR table](#objective). Use the [comparison index](#comparison-index) for routing decisions and the [stopping point](#stopping-point) for the handoff checklist.

**Companion package** · [spring-boot-organic.zip](spring-boot-organic.zip)

For whole-brief import or machine-readable records, use the ZIP above or a local copy beside this file. If already extracted, start in `spring-boot-organic/`. The records folder is `records/boot-v01-v10-organic/`.

| Task | Where to look |
|---|---|
| Import the whole brief | Open `README.md` at the package root. Keep `boot-v01-v10-organic.import.json`, `briefs/` and `records/` together. |
| Check PR order, revisions or routing | In the records folder, use `roster.json`, `pins.json`, `comparisons.json` and `routing.json`. |
| Prepare a case | Match its V-number in `claim-register.json`, then check `earlier-work.json` for reusable evidence. [V09](#v09) also uses `metadata-types.json`. |
| Review selection and generation checks | See `selection.json` and `generation.md` in the records folder. |

## Objective

What can a caller establish about the next ten eligible changes in Spring Boot’s merge history? Preserve the mix of behavior changes, source cleanups, generated metadata and packaged resources. An unchanged value can be the intended result. Check the public result, the state left behind and the closest plausible way a faulty implementation could pass a weaker assertion.

The roster follows descending merge time across target branches. It excludes prior cases, documentation, test-only edits, build or dependency maintenance alone and changes centered on credential or identity configuration. The first ten eligible changes remain in place regardless of their expected proof difficulty. Each before-and-after result below is a prediction unless explicitly identified as an authoring check.

| Case | Merged UTC | Target | PR | Behavior to check |
|---|---|---|---|---|
| [**V01**](#v01) | 2026-12-11 | `4.1.x` | [#52984](https://github.com/spring-projects/spring-boot/pull/52984) | Create a named in-process channel with two transports available |
| [**V02**](#v02) | 2026-12-11 | `main` | [#52802](https://github.com/spring-projects/spring-boot/pull/52802) | Apply inbound size limits before Netty builds a gRPC server |
| [**V03**](#v03) | 2026-12-01 | `4.0.x` | [#53003](https://github.com/spring-projects/spring-boot/pull/53003) | Keep empty query options out of MongoDB connection strings |
| [**V04**](#v04) | 2026-12-01 | `4.0.x` | [#53001](https://github.com/spring-projects/spring-boot/pull/53001) | Keep Lombok’s static collections out of configuration metadata |
| [**V05**](#v05) | 2026-12-01 | `4.0.x` | [#52994](https://github.com/spring-projects/spring-boot/pull/52994) | Preserve resource precedence in the mock servlet context |
| [**V06**](#v06) | 2026-11-27 | `4.0.x` | [#52925](https://github.com/spring-projects/spring-boot/pull/52925) | Preserve Tomcat connector settings after the generic type cleanup |
| [**V07**](#v07) | 2026-11-26 | `4.0.x` | [#52898](https://github.com/spring-projects/spring-boot/pull/52898) | Keep reactive Redis timeouts when the nested configuration becomes independent |
| [**V08**](#v08) | 2026-11-26 | `main` | [#52819](https://github.com/spring-projects/spring-boot/pull/52819) | Decode the AMQP virtual host once when the port is omitted |
| [**V09**](#v09) | 2026-11-26 | `4.0.x` | [#52810](https://github.com/spring-projects/spring-boot/pull/52810) | Carry a deprecated Liquibase label list into its replacement key |
| [**V10**](#v10) | 2026-11-21 | `main` | [#52871](https://github.com/spring-projects/spring-boot/pull/52871) | Apply MVC resource customizers in order on both mappings |

## Setup and evidence

Use the exact parent and merge commits in each section. All ten merges have the submitted head as second parent. Each first-parent comparison matches the aggregate PR file paths, patches and landed blob IDs. V04 and V09 each include two submitted commits. Keep the submitted head and the recorded target tip as provenance.

Use the wrapper at each pin and the build profile in `jobs/profiles/spring-projects/spring-boot.json`. It selects JDK 25 and allows the buildSrc test exclusion only when its path condition holds. Record the compiler and observation JVM, module outputs, ordered classpaths, resource origins and artifact digests on both sides. Use a separately compiled caller against each deployment. A changed dependency, overlay or fallback needs a stated evidence limit.

For whole-brief setup use one request with a distinct position per PR. Resolve any missing comparison in its owning workspace. The first-registration paths below identify the expected individual requests if new. A registered project’s actual setup reference takes precedence. Keep registration, build output and observations separate. A blocked prerequisite on one position should leave independent cases available.

The earlier-work lookup proposed no shared fixture. Reuse the small context runner and callback recorder across V01, V02, V07, V08 and V10 where useful. Create independent contexts, transports and loaders at the pinned versions. V04 needs the Java compiler. V09 consumes generated resources from the packaged modules. Keep compilation and artifact discovery separate from runtime assertions.

Register each prediction, domain, falsifier and independent control before measuring. Retain exact callback and value order, exception type and cause, and post-failure state. Distinguish bounded proofs, finite JVM observations, source checks and open questions. A successful test, mock interaction or build supports only the property it observed. For each case, record in the results page what earlier evidence or fixture the run reused, from which path and at which revision, or that it reused none.

<a id="v01" name="v01"></a>

## V01 · spring-projects/spring-boot#52984 — Create a named in-process channel with two transports available

The in-process factory now resolves a logical channel name before selecting a transport and creating its builder. An application customizer can still replace this mapping.

**Merged [#52984](https://github.com/spring-projects/spring-boot/pull/52984)** · 2026-12-11 · `4.1.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/05c8ed6977e1f6efe40897da09f94992bee503bf...f28642af3ed7ec3480af952a7eda2eb90e54b7e4) · [Routing](#comparison-index)

Parent `05c8ed6977e1f6efe40897da09f94992bee503bf` → landed `f28642af3ed7ec3480af952a7eda2eb90e54b7e4`

Expected request on first registration · `verification/setups/pr-spring-boot-52984-5ee4fd7c1488/request.json`

**Public scenario.** Start a fresh `ApplicationContextRunner` with `AutoConfigurations.of(GrpcClientAutoConfiguration.class, SslAutoConfiguration.class, CompositeChannelFactoryAutoConfiguration.class)` and `spring.grpc.client.channel.local.target=in-process:test`. Require both Netty and in-process factories and a primary composite. Supply a `GrpcChannelBuilderCustomizer<InProcessChannelBuilder>` bean that appends the target argument to a list. On the selected receiver call `supports(name)`, then `createChannel(name)` even if support was false. Record the boolean, exception or live channel, and callback list. Shut down each returned channel in cleanup.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V01.1 · Intent | Request `local` from `context.getBean(GrpcChannelFactory.class)`. | Parent gives `false`, `IllegalStateException` naming the unsupported target and `[]` → merge gives `true`, an open channel and `[local]`. | The property selects an in-process transport. The composite delegates to the first supporting factory and the builder callback receives the logical name. | A failure, a missing or repeated callback, or a resolved URI in place of `local` on the merge. |
| V01.2 · Variation | Change only the lookup type to `InProcessGrpcChannelFactory.class`. Still request `local`. | Parent gives `false`, `StringIndexOutOfBoundsException` and `[]` → merge gives `true`, an open channel and `[local]`. | Direct creation bypasses the composite. The five-character alias is too short for a factory that assumes it has already received the eleven-character scheme prefix. | The merge fails direct creation, or the parent error occurs only in composite selection. |
| V01.3 · Control | Use the composite and request the direct target `in-process:test`. | Both give `true`, an open channel and exactly `[in-process:test]`. | A literal target supplies its own transport independently of any alias. | Either revision rejects it or passes a different name to the callback. |
| V01.4 · Challenge | Register a `GrpcChannelFactoryCustomizer` that, only on the in-process factory, records `supports("local")` then calls `setVirtualTargets` with a function mapping only `custom` to `in-process:test` and returning every other input unchanged. After refresh, query this factory for `local` then `custom`. Finally call `createChannel("custom")` directly on that in-process factory. | The three booleans are `[false, false, true]` → `[true, false, true]`. Both create the channel and report `[custom]`. | The application must see the Boot mapping before replacing it. Testing before and after replacement distinguishes missing defaults from defaults that overwrite the application’s choice. | The merge lacks the mapping during customization, retains `local` after replacement or loses `custom`. |

**Alternative to distinguish.** A fallback transport accepts the name but bypasses the in-process builder.

**Evidence and limits.** The PR reports distinct failures for composite and standalone creation. The landed tests check composite creation, custom mapping and literal resolution. Direct lookup in a two-factory context and the ordered callback trace are predictions. A non-null channel alone could hide the wrong transport. This does not establish delivery to a particular server.

**Technical notes.** Use `module/spring-boot-grpc-client` with Boot Test, `grpc-stub`, `grpc-inprocess` and unshaded `grpc-netty`. Leave shaded Netty out. No RPC or server is needed. Check the [property mapping](https://github.com/spring-projects/spring-boot/blob/f28642af3ed7ec3480af952a7eda2eb90e54b7e4/module/spring-boot-grpc-client/src/main/java/org/springframework/boot/grpc/client/autoconfigure/PropertiesVirtualTargets.java), [Spring gRPC 1.1.2 pin](https://github.com/spring-projects/spring-boot/blob/f28642af3ed7ec3480af952a7eda2eb90e54b7e4/gradle.properties), [composite dispatch](https://github.com/spring-projects/spring-grpc/blob/47102ca40a90aeb41dba3bb97b1079cebabeb703/spring-grpc-core/src/main/java/org/springframework/grpc/client/CompositeGrpcChannelFactory.java), [prefix handling](https://github.com/spring-projects/spring-grpc/blob/47102ca40a90aeb41dba3bb97b1079cebabeb703/spring-grpc-core/src/main/java/org/springframework/grpc/client/InProcessGrpcChannelFactory.java) and [builder callbacks](https://github.com/spring-projects/spring-grpc/blob/47102ca40a90aeb41dba3bb97b1079cebabeb703/spring-grpc-core/src/main/java/org/springframework/grpc/client/DefaultGrpcChannelFactory.java).

**Earlier work and fixture.** `examples/598-boot-fallback-bean-order` shows how to inspect a context’s selected bean and its alternatives. Add the transport-specific builder callback and shut the channel down after observing it.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/05c8ed6977e1f6efe40897da09f94992bee503bf/module/spring-boot-grpc-client/src/main/java/org/springframework/boot/grpc/client/autoconfigure/InProcessGrpcClientConfiguration.java) · [InProcessGrpcClientConfiguration.java](https://github.com/spring-projects/spring-boot/blob/f28642af3ed7ec3480af952a7eda2eb90e54b7e4/module/spring-boot-grpc-client/src/main/java/org/springframework/boot/grpc/client/autoconfigure/InProcessGrpcClientConfiguration.java) · [GrpcClientAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/f28642af3ed7ec3480af952a7eda2eb90e54b7e4/module/spring-boot-grpc-client/src/test/java/org/springframework/boot/grpc/client/autoconfigure/GrpcClientAutoConfigurationTests.java) · [module/spring-boot-grpc-client/build.gradle](https://github.com/spring-projects/spring-boot/blob/f28642af3ed7ec3480af952a7eda2eb90e54b7e4/module/spring-boot-grpc-client/build.gradle)

**Primary Git blobs.** `5cbaa0bdd5352a9bb311f9a03713b5f5973c5642` → `18f34b6d7612d28574c8b3b3a5061ff1cec6d21b`

<a id="v02" name="v02"></a>

## V02 · spring-projects/spring-boot#52802 — Apply inbound size limits before Netty builds a gRPC server

Server configuration should map the special value `-1` and counts above the signed 32-bit maximum to `2147483647` bytes for messages and metadata. Other negative sizes should fail during configuration.

**Merged [#52802](https://github.com/spring-projects/spring-boot/pull/52802)** · 2026-12-11 · `main` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/9787e53cbc00107478564624ff1ff08b390f761b...effdb9c2a66597b2e648336a672157aefd3d84e1) · [Routing](#comparison-index)

Parent `9787e53cbc00107478564624ff1ff08b390f761b` → landed `effdb9c2a66597b2e648336a672157aefd3d84e1`

Expected request on first registration · `verification/setups/pr-spring-boot-52802-438de3f79283/request.json`

**Public scenario.** Use `ApplicationContextRunner` with `GrpcServerAutoConfiguration` and `SslAutoConfiguration`, a `BindableService` returning `ServerServiceDefinition.builder("probe").build()` and a mock `GrpcServerLifecycle` bean named `nettyGrpcServerLifecycle` to prevent startup. Select only unshaded Netty, set `spring.grpc.server.port=0` and bind the two byte counts at `spring.grpc.server.inbound.message.max-size` and `spring.grpc.server.inbound.metadata.max-size`. Verify the bound `GrpcServerProperties` first. Register a `ServerBuilderCustomizer<NettyServerBuilder>` that counts calls. Invoke the single `GrpcServerFactory.createServer()` once, recording exception type, message and callback count. Shut down any returned server without starting it.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V02.1 · Intent | Set message to `-1` and metadata to `8192`. | Parent throws `IllegalArgumentException` from the message setter with `-1` and zero callbacks → merge builds an unstarted server with one callback. | The documented sentinel means the highest possible limit. Netty rejects negative message sizes before subsequent customizers run. | The merged factory fails or skips the application callback. |
| V02.2 · Variation | Change only the message count to `2147483648`. | Parent throws `IllegalArgumentException` with `-2147483648` and zero callbacks → merge builds with one callback. | The first count above the positive int range has only the sign bit set when narrowed. Saturation should instead allow construction. | The merge still throws, the parent accepts the count, or the callback runs on a failed conversion. |
| V02.3 · Control | Use message `2147483647` and metadata `8192`. | Both build with one callback on the Netty builder. | The largest representable count needs no special conversion and meets the transport’s input check. | An exception or a callback count other than one. |
| V02.4 · Challenge | Set message to `4294967303` and metadata to `-1`. Repeat the factory call on a fresh context with a recording Netty builder substituted at its public factory method. Trace only the message setter, metadata setter, application callback and build. | With a non-validating recorder, `[message(7), metadata(-1), callback, build]` → `[message(2147483647), metadata(2147483647), callback, build]`. | The message count is 4,294,967,296 plus seven. Simply accepting the request could hide a positive truncated value. The second setter checks the independent metadata path. | A successful merge that forwards seven, forwards a negative number, omits a setter or changes the sequence. |
| V02.5 · Boundary | With real Netty, use message `1024` and metadata `-2`. | Parent throws `IllegalArgumentException` at Netty’s metadata setter → merge throws `IllegalStateException` with `Unsupported max size value -2B`. No application callback on either. | Only `-1` is a sentinel. Other negatives must be rejected before the merged configuration calls the transport setter. | Construction succeeds or the merge still relies on Netty to reject the value. |

**Alternative to distinguish.** An overflowing count wraps to seven and still builds successfully.

**Evidence and limits.** The landed tests call a package-local customizer with mocked builders. They support the numeric expectations. The public factory results and callback order extend those examples. Construction alone cannot distinguish a correct maximum from a small positive wraparound. This case makes no claim about traffic or payload enforcement.

**Technical notes.** Use `module/spring-boot-grpc-server`, Boot Test, `grpc-netty` and Mockito. Follow the [context fixture](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/src/test/java/org/springframework/boot/grpc/server/autoconfigure/GrpcServerAutoConfigurationTests.java) and [callback ordering](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/GrpcServerBuilderCustomizers.java). For the challenge only, use a scoped Mockito static stub for `NettyServerBuilder.forPort(int, ServerCredentials)` returning a recording mock with fluent setters and `build()` returning a mock `Server`. Confirm the substitution occurred and close it after the call. Keep genuine Netty for all other rows. See the [Spring gRPC 1.1.2 builder entry](https://github.com/spring-projects/spring-grpc/blob/47102ca40a90aeb41dba3bb97b1079cebabeb703/spring-grpc-core/src/main/java/org/springframework/grpc/server/NettyGrpcServerFactory.java), [gRPC Java version](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/platform/spring-boot-dependencies/build.gradle) and [Netty 1.84.1 setter preconditions](https://github.com/grpc/grpc-java/blob/c0ba89f3492e448c4a9bb5f43832d1d06422a299/netty/src/main/java/io/grpc/netty/NettyServerBuilder.java).

**Earlier work and fixture.** `examples/607-boot-webserver-restart-drain` separates constructing a server from its lifecycle. Here stop at construction. The unstarted Netty object and the independent recording builder answer different questions.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/9787e53cbc00107478564624ff1ff08b390f761b/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/PropertiesServerBuilderCustomizer.java) · [PropertiesServerBuilderCustomizer.java](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/PropertiesServerBuilderCustomizer.java) · [PropertiesServerBuilderCustomizerTests.java](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/src/test/java/org/springframework/boot/grpc/server/autoconfigure/PropertiesServerBuilderCustomizerTests.java) · [module/spring-boot-grpc-server/build.gradle](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/build.gradle) · [GrpcServerProperties.java](https://github.com/spring-projects/spring-boot/blob/effdb9c2a66597b2e648336a672157aefd3d84e1/module/spring-boot-grpc-server/src/main/java/org/springframework/boot/grpc/server/autoconfigure/GrpcServerProperties.java)

**Primary Git blobs.** `156fc14d5bd600f4fd7016b3d3de6a00a528fe8b` → `f72194e6e783a08acf1773b6671c977db8fcebab`

<a id="v03" name="v03"></a>

## V03 · spring-projects/spring-boot#53003 — Keep empty query options out of MongoDB connection strings

With no replica set and no other options, Boot should render the database path without a trailing question mark. The driver can return the same database name for both spellings.

**Merged [#53003](https://github.com/spring-projects/spring-boot/pull/53003)** · 2026-12-01 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/e27cc0d10a1d2ae929429e8c0b690a74c4229078...aaae5bb09c4f38c0038c9390c1f51727cbd9ee04) · [Routing](#comparison-index)

Parent `e27cc0d10a1d2ae929429e8c0b690a74c4229078` → landed `aaae5bb09c4f38c0038c9390c1f51727cbd9ee04`

Expected request on first registration · `verification/setups/pr-spring-boot-53003-df182720007c/request.json`

**Public scenario.** Start with `new MongoProperties()`, set host `db.example` and database `orders` and leave the URI unset. Pass it to `new PropertiesMongoConnectionDetails(properties, null)`. Call `getConnectionString()` on the details, then `getConnectionString()` on the returned MongoDB driver object for the original text. Also read `getDatabase()`, `getHosts()` and `getRequiredReplicaSetName()` in that order. Write `U` for `mongodb://db.example/orders`. Keep other option sources unset.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V03.1 · Intent | Leave the replica set unset. Read the exact string and parsed fields. | `U?` → `U`. Both give `orders`, the one-element host list `[db.example]` and a null replica set. | There are zero option pairs to introduce. Compare against the literal URI assembled from the supplied host and database. | A trailing delimiter on the merge, a missing path or a driver field inconsistent with the fixture. |
| V03.2 · Variation | Set only the replica set name to three ASCII spaces. | `U?` → `U`. The replica set remains null on both. | Whitespace-only text supplies no usable replica set name. The blank input and absence should have the same effect. | A whitespace option or a delimiter survives on the merge, or this input differs from absence. |
| V03.3 · Control | Set the replica set name to `rs0`. | Both give `U?replicaSet=rs0`, database `orders` and required name `rs0`. | One actual option requires a separator and the driver independently exposes the name. | A missing, doubled or misplaced delimiter, or a null or different required name. |
| V03.4 · Challenge | Keep the same details object. Obtain A with `rs0`, clear the name using `setReplicaSetName(null)` and obtain B. Reread A after B. Feed B’s text to `java.net.URI.create(...).getRawQuery()`. | On both, A keeps its first text and `rs0`. B loses the replica set on both. Its raw query is the empty string → null. | An empty query and an absent query have different URI representations. A captured driver object should preserve its earlier values while the next call sees the new properties. | A changes, B retains the old option, or the merged raw query is present even though the parsed replica set is null. |

**Alternative to distinguish.** The driver accepts the URI while the rendered text retains an empty query.

**Evidence and limits.** The report describes the dangling separator. The regression asserts raw text as well as driver fields for default and empty cases. The changed-properties history and the independent URI read are predictions. Checking only the parsed database cannot distinguish the two revisions. This case covers the no-option branch and one genuine option.

**Technical notes.** Use the Boot MongoDB module and its managed `org.mongodb` driver. [MongoProperties](https://github.com/spring-projects/spring-boot/blob/aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/module/spring-boot-mongodb/src/main/java/org/springframework/boot/mongodb/autoconfigure/MongoProperties.java) is mutable. Use the public adapter directly and keep the construction branch separate from an explicit URI. This requires no database connection.

**Earlier work and fixture.** `examples/615-boot-compose-postgres-database` pairs connection detail construction with a second reader. Use the MongoDB driver and a generic URI reader in place of JDBC. Keep the original text as well as parsed values.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/e27cc0d10a1d2ae929429e8c0b690a74c4229078/module/spring-boot-mongodb/src/main/java/org/springframework/boot/mongodb/autoconfigure/PropertiesMongoConnectionDetails.java) · [PropertiesMongoConnectionDetails.java](https://github.com/spring-projects/spring-boot/blob/aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/module/spring-boot-mongodb/src/main/java/org/springframework/boot/mongodb/autoconfigure/PropertiesMongoConnectionDetails.java) · [PropertiesMongoConnectionDetailsTests.java](https://github.com/spring-projects/spring-boot/blob/aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/module/spring-boot-mongodb/src/test/java/org/springframework/boot/mongodb/autoconfigure/PropertiesMongoConnectionDetailsTests.java) · [module/spring-boot-mongodb/build.gradle](https://github.com/spring-projects/spring-boot/blob/aaae5bb09c4f38c0038c9390c1f51727cbd9ee04/module/spring-boot-mongodb/build.gradle)

**Primary Git blobs.** `03c1aabf44f5f7081b9dc7474343f89b6b377a47` → `263017d8bd5ca12194770d99f435a4f7d6da217b`

<a id="v04" name="v04"></a>

## V04 · spring-projects/spring-boot#53001 — Keep Lombok’s static collections out of configuration metadata

An IDE reading generated properties should offer the instance collection and the scalar, while omitting a class-wide default that has no instance getter.

**Merged [#53001](https://github.com/spring-projects/spring-boot/pull/53001)** · 2026-12-01 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2...d93dbb17cbffa7d5e76f27efcb7cd79a009250cd) · [Routing](#comparison-index)

Parent `9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2` → landed `d93dbb17cbffa7d5e76f27efcb7cd79a009250cd`

Expected request on first registration · `verification/setups/pr-spring-boot-53001-990fb52764f8/request.json`

**Public scenario.** Compile one public `probe.Options` annotated with `@ConfigurationProperties("data")` and `lombok.Data` via `ToolProvider.getSystemJavaCompiler().getTask(...)`. Declare three private fields in order, a static final `List<String> defaults` initialized with `List.of("sample")`, a final `List<String> items` initialized with a fresh `ArrayList<>` and a mutable `String name`. Use a fresh output directory per compilation. Select only Boot’s `ConfigurationMetadataAnnotationProcessor` with `task.setProcessors` so that Boot reads the source annotations directly. Require `task.call()` to succeed. Parse `META-INF/spring-configuration-metadata.json` independently, preserving property array order. Record the `data` group, each full property name, `sourceType` and type. Below, names omit the common `data.` prefix. Each list has type `java.util.List<java.lang.String>` and `name` has type `java.lang.String`.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V04.1 · Intent | Compile the declared fixture and read the generated properties. | `[defaults, items, name]` → `[items, name]`. All entries belong to `probe.Options`. | A static list is shared by the class. The instance list can receive values through its getter and the scalar has a setter. | The merge still advertises `data.defaults`, loses a live property or changes its type. |
| V04.2 · Variation | Reverse only field declaration order to `name, items, defaults`. | Again `[defaults, items, name]` → `[items, name]` with the original types. | The same three fields have the same modifiers. The [metadata writer](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/src/main/java/org/springframework/boot/configurationprocessor/metadata/JsonConverter.java) sorts these non-deprecated keys by name. | The order follows declaration position or one entry appears twice. |
| V04.3 · Control | Remove only `static` from `defaults`, leaving it a final collection. | Both emit `[defaults, items, name]`, each exactly once. | The two collection fields are now instance properties of the same declared type. The check concerns discoverability, independent of list mutability. | The merge suppresses the instance declaration as well or either list loses its generic argument. |
| V04.4 · Challenge | Compile the original source again in an isolated output directory with Lombok alone processing annotations. Load that class and use `Class.getMethod` for `getDefaults`, `getItems` and `getName` in sequence. Compare their presence with the Boot metadata from the first compilation. | Both Lombok runs give `[absent, present, present]`. The parent advertises one property with no accessor → the merge advertises exactly the two with getters. | The independently generated class establishes which accessors a consumer can actually invoke. | The class supplies `getDefaults`, lacks an expected getter or merged metadata disagrees with its public accessors. |

**Alternative to distinguish.** Disabling processing removes the unwanted entry but drops legitimate properties too.

**Evidence and limits.** Issue #52995 reports the extra entry for a static set. The regression compiles a [sample](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/src/test/java/org/springframework/boot/configurationsample/lombok/LombokSimpleDataProperties.java) with a test annotation. The public processor, reversed declarations and independent Lombok compilation are predictions. A missing property alone would also pass if processing never ran.

**Technical notes.** Use a full JDK with `jdk.compiler`, the original configuration processor JAR, Boot’s annotations and [managed Lombok 1.18.48](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/platform/spring-boot-dependencies/build.gradle). Put Lombok on the compile classpath in both runs. For the challenge use only its JAR on the processor path with `-proc:full`. Keep the processor path explicit and isolate compiler class loaders between revisions. The [public processor](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/src/main/java/org/springframework/boot/configurationprocessor/ConfigurationMetadataAnnotationProcessor.java) is invoked in process. No application startup is needed.

**Earlier work and fixture.** `examples/597-boot-gradle-incremental-descriptions` records generated metadata from compilation. Capture compiler inputs and the resulting resource separately. Use fresh outputs and explicit processor selection for this comparison.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/9c0ca3fc0a7264c729d6f305243b5b16dfd8eed2/configuration-metadata/spring-boot-configuration-processor/src/main/java/org/springframework/boot/configurationprocessor/TypeElementMembers.java) · [TypeElementMembers.java](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/src/main/java/org/springframework/boot/configurationprocessor/TypeElementMembers.java) · [LombokMetadataGenerationTests.java](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/src/test/java/org/springframework/boot/configurationprocessor/LombokMetadataGenerationTests.java) · [configuration-metadata/spring-boot-configuration-processor/build.gradle](https://github.com/spring-projects/spring-boot/blob/d93dbb17cbffa7d5e76f27efcb7cd79a009250cd/configuration-metadata/spring-boot-configuration-processor/build.gradle) · [Issue #52995](https://github.com/spring-projects/spring-boot/issues/52995)

**Primary Git blobs.** `28724d505a2e09b6a7bdfab747256ff08fa5c974` → `8d74d76dd271837de8787f21f2836f5fcba383ee`

<a id="v05" name="v05"></a>

## V05 · spring-projects/spring-boot#52994 — Preserve resource precedence in the mock servlet context

The shorthand array rewrite spans 46 files. One shipping array decides which file a web test sees when several locations contain the same name. The question is whether the rewrite preserves the winner and every fallback.

**Merged [#52994](https://github.com/spring-projects/spring-boot/pull/52994)** · 2026-12-01 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/494e3a1ae58f14d1956cf131752bf0d1a102c9fa...7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c) · [Routing](#comparison-index)

Parent `494e3a1ae58f14d1956cf131752bf0d1a102c9fa` → landed `7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c`

Expected request on first registration · `verification/setups/pr-spring-boot-52994-c4a2813055f1/request.json`

**Public scenario.** Prepare four temporary classpath roots M, R, S and P. In each, put `card.txt` under `META-INF/resources/`, `resources/`, `static/` and `public/`, respectively, containing just that root’s letter. Supply a parentless `URLClassLoader` with directory URLs in order `[P,S,R,M]`. Construct `new SpringBootMockServletContext("classpath:site", new DefaultResourceLoader(loader))`. For each path call `getResource(path)`, read the selected URL and independently read `getResourceAsStream(path)`. Compare file paths and UTF-8 text with the files the caller wrote. Close streams and loader.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V05.1 · Intent | Look up `/card.txt` with all four roots available and no `site/card.txt`. | Both select M’s `META-INF/resources/card.txt` and read `M` twice. | The documented Boot locations and the parent’s lookup order put META-INF resources first. Each marker identifies a unique file. | Either reader returns P, another fallback, null or a URL outside the M fixture. |
| V05.2 · Variation | Reverse only the class loader URL order to `[M,R,S,P]`. | Both still select M and read `M` through both APIs. | No two roots provide the same full classpath name. Changing root enumeration cannot change which location has priority. | A different selected file or disagreement between URL and stream after reversal. |
| V05.3 · Control | Keep the original four files and add `site/card.txt` with text `B` in P. | Both select that base file and return `B` twice. | The configured servlet base is searched before the default array. | A default masks the explicit file or either read misses it. |
| V05.4 · Challenge | Under the original prefixes, add `r.txt` to R, S and P, `s.txt` to S and P, and `p.txt` only to P. Give each copy its root marker. Request `/r.txt`, `/s.txt`, `/p.txt`, `/absent.txt`, then `/card.txt` on one receiver. | Both APIs on both pins select `[R,S,P,null,M]` in that order. For the missing name, expect both URL and stream to be null. | Removing earlier choices separately exposes a swapped middle pair, a skipped terminal location or a previous result reused after a miss. | Any wrong marker, a result for the absent name or a final lookup that fails to select M. |
| V05.5 · Preservation | Read `new GraphQlProperties().getSchema()` through `getLocations()` and `getFileExtensions()`. Then read `new FreeMarkerProperties().getTemplateLoaderPath()`. | Both pins return `[classpath:graphql/**/]`, `[.graphqls, .gqls]` in that order, then `[classpath:/templates/]`. | The supplied configuration is empty. Compare the public defaults against the independently recorded original arrays, including trailing slashes. | A missing default, changed location or reversed extension preference. |
| V05.6 · Preservation | Read `new Compression().getMimeTypes()`. From `new WebProperties().getResources().getChain().getStrategy()` read `getFixed().getPaths()` then `getContent().getPaths()`. | Both return `[text/html, text/xml, text/plain, text/css, text/javascript, application/javascript, application/json, application/xml]` and two separate singleton results `[/**]`. | The rewrite preserves all literal values and their declared order. Separate strategy reads guard against an uninitialized branch. | A missing or reordered MIME type, an extra value or either strategy losing its default pattern. |

**Alternative to distinguish.** The first matching classpath URL wins, even when its configured location has lower priority.

**Evidence and limits.** The author describes a mechanical rewrite. The existing servlet test exercises each location individually. The collision and repeated reads are predictions. Finding a non-null URL alone would miss a precedence change. The proposed calls cover five of 15 changed main Java files. Plugin and archive handling, Actuator caching, DevTools, Compose and the 30 repository tests remain outside the claims. The classifier leaves `config/checkstyle/checkstyle.xml` unresolved. Determine which build step consumes it before making any claim about style enforcement. Keep that question separate from the JVM observations.

**Technical notes.** Use `core/spring-boot-test` with Spring Web and the Jakarta Servlet API. The [pinned build versions](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/gradle.properties) select Spring Framework 7.0.11. Its [MockServletContext](https://github.com/spring-projects/spring-framework/blob/2670e4282413a8eade2d90aa5c01c6e3b3544b68/spring-test/src/main/java/org/springframework/mock/web/MockServletContext.java) routes both reads through the Boot location override. Construct the loader and context directly without a servlet container. For the last two checks include the matching modules for [GraphQlProperties](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/module/spring-boot-graphql/src/main/java/org/springframework/boot/graphql/autoconfigure/GraphQlProperties.java), [FreeMarkerProperties](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/module/spring-boot-freemarker/src/main/java/org/springframework/boot/freemarker/autoconfigure/FreeMarkerProperties.java), [Compression](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/module/spring-boot-web-server/src/main/java/org/springframework/boot/web/server/Compression.java), [WebProperties](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/core/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/web/WebProperties.java). These are independent object constructions. Record their coverage separately if a module is unavailable.

**Earlier work and fixture.** `examples/632-boot-nested-classpath-roots` observes classpath precedence. Adapt its resource markers to four ordinary directories so the servlet context’s own location order is observable.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/494e3a1ae58f14d1956cf131752bf0d1a102c9fa/core/spring-boot-test/src/main/java/org/springframework/boot/test/mock/web/SpringBootMockServletContext.java) · [SpringBootMockServletContext.java](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/core/spring-boot-test/src/main/java/org/springframework/boot/test/mock/web/SpringBootMockServletContext.java) · [SpringBootMockServletContextTests.java](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/core/spring-boot-test/src/test/java/org/springframework/boot/test/mock/web/SpringBootMockServletContextTests.java) · [core/spring-boot-test/build.gradle](https://github.com/spring-projects/spring-boot/blob/7d8baaa1572e056a88254d2ae16bc6e1d1f87b4c/core/spring-boot-test/build.gradle)

**Primary Git blobs.** `b58b0256e4367c613a1a466b3dee2e7f56930a62` → `71e94ed58bc10e0d3f261f72c1a6b173c77a7371`

<a id="v06" name="v06"></a>

## V06 · spring-projects/spring-boot#52925 — Preserve Tomcat connector settings after the generic type cleanup

Wildcard method references replace raw references for eleven Tomcat setters. Check whether each configured value reaches the right handler property and whether a temporarily capped thread count can recover.

**Merged [#52925](https://github.com/spring-projects/spring-boot/pull/52925)** · 2026-11-27 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/685e40924f3df4340d4e2e868baa8b39e245e090...891261b19b118605bb91bd5d279c21392ed0beb8) · [Routing](#comparison-index)

Parent `685e40924f3df4340d4e2e868baa8b39e245e090` → landed `891261b19b118605bb91bd5d279c21392ed0beb8`

Expected request on first registration · `verification/setups/pr-spring-boot-52925-1addeb7b8926/request.json`

**Public scenario.** Create `ServerProperties` with a request header limit of 4097 bytes and `TomcatServerProperties` with a response header limit of 6145 bytes. Set the Tomcat thread maximum, minimum spare threads and queue capacity to 41, 5 and 73, accept count to 17, processor cache to 29, maximum connections to 127, connection timeout to 1501 ms, maximum keep-alive requests to 31 and maximum swallow size to 8193 bytes. Construct `TomcatWebServerFactoryCustomizer` with a fresh `MockEnvironment`, those two objects in that order and `new WebProperties()`. Call `customize` on a new `TomcatServletWebServerFactory(0)`. Wrap a fresh `Http11NioProtocol` in `new Connector(handler)` and apply each `factory.getConnectorCustomizers()` callback to it in iteration order. Read the eleven values from the handler in the order above, using `getMaxQueueSize()` for queue capacity.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V06.1 · Intent | Read the complete handler tuple after applying all callbacks once. | Both give `[4097,6145,41,5,73,17,29,127,1501,31,8193]` in the stated order. | The independently chosen settings use distinct values. Header and swallow limits are bytes and the connection timeout uses milliseconds. | Any missing or swapped setter, rounding of the timeout, or a protocol type error on either revision. |
| V06.2 · Variation | Change only the configured thread maximum from 41 to 3 while retaining five requested spare threads. | Both show `(maxThreads,minSpareThreads) = (3,3)`. The other nine values stay fixed. | Tomcat reports the lesser of the requested spare count and the current maximum. | The readback is `(3,5)`, the maximum remains 41 or an unrelated setting changes. |
| V06.3 · Control | With the original positive thread settings, seed the handler’s response header limit to 3333 before applying callbacks and set the requested response limit to zero. | Both preserve 3333 for the response, still set the request limit to 4097 and keep the other nine original results. | The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default. | Zero, a default or the request setting replaces 3333, or the request stops being customized. |
| V06.4 · Challenge | On the same handler as the capped variation, call `setMaxThreads(41)` directly and read all settings again without reapplying Boot. | Both return the complete original tuple, including five spare threads. | The underlying endpoint retains the requested minimum even while its getter caps the displayed value. An implementation storing only three would have passed the variation. | The minimum remains three, reverts to an unrelated default or another property changes. |

**Alternative to distinguish.** A method reference reaches the wrong setter, or the temporary spare-thread cap overwrites the requested value.

**Evidence and limits.** The PR changes one class and adds no tests. Existing tests inspect individual settings, including ignored nonpositive header limits. The combined tuple and recovery sequence are predictions. Successful compilation and callback counts cannot establish that the values reached their intended setters. Actual pool startup and network behavior remain unexamined.

**Technical notes.** Use `module/spring-boot-tomcat`, Spring Test and [Tomcat 11.0.27](https://github.com/spring-projects/spring-boot/blob/891261b19b118605bb91bd5d279c21392ed0beb8/gradle.properties). Set sizes with `DataSize.ofBytes` and the timeout with `Duration.ofMillis`. Keep the connector unstarted with its own executor settings. The [factory](https://github.com/spring-projects/spring-boot/blob/891261b19b118605bb91bd5d279c21392ed0beb8/module/spring-boot-tomcat/src/main/java/org/springframework/boot/tomcat/TomcatWebServerFactory.java) exposes the callbacks. Tomcat’s [endpoint](https://github.com/apache/tomcat/blob/52f3b364e5882a5dbcfc42cb8313a7c2ae532c64/java/org/apache/tomcat/util/net/AbstractEndpoint.java) explains the spare-thread cap and [HTTP protocol](https://github.com/apache/tomcat/blob/52f3b364e5882a5dbcfc42cb8313a7c2ae532c64/java/org/apache/coyote/http11/AbstractHttp11Protocol.java) exposes both header limits.

**Earlier work and fixture.** `examples/606-boot-tomcat-relative-location` establishes a Boot-managed Tomcat fixture. Retain the pinned Tomcat dependencies and read the connector configuration before any traffic.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/685e40924f3df4340d4e2e868baa8b39e245e090/module/spring-boot-tomcat/src/main/java/org/springframework/boot/tomcat/autoconfigure/TomcatWebServerFactoryCustomizer.java) · [TomcatWebServerFactoryCustomizer.java](https://github.com/spring-projects/spring-boot/blob/891261b19b118605bb91bd5d279c21392ed0beb8/module/spring-boot-tomcat/src/main/java/org/springframework/boot/tomcat/autoconfigure/TomcatWebServerFactoryCustomizer.java) · [TomcatWebServerFactoryCustomizerTests.java](https://github.com/spring-projects/spring-boot/blob/891261b19b118605bb91bd5d279c21392ed0beb8/module/spring-boot-tomcat/src/test/java/org/springframework/boot/tomcat/autoconfigure/TomcatWebServerFactoryCustomizerTests.java) · [module/spring-boot-tomcat/build.gradle](https://github.com/spring-projects/spring-boot/blob/891261b19b118605bb91bd5d279c21392ed0beb8/module/spring-boot-tomcat/build.gradle)

**Primary Git blobs.** `51bf904964b711877a94d60a50d1bfe840679abb` → `33fd95f6e8b461b379ec9488915836b8328e098e`

<a id="v07" name="v07"></a>

## V07 · spring-projects/spring-boot#52898 — Keep reactive Redis timeouts when the nested configuration becomes independent

Boot makes its reactive Redis configuration a static nested class. Spring should report it as independently constructible while preserving repository selection and the timeout a new session receives.

**Merged [#52898](https://github.com/spring-projects/spring-boot/pull/52898)** · 2026-11-26 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/79d3cc26509620e47d9f3db445795b4984b6f567...906029c2a9b33ef5052141a91eac5de8177ede9d) · [Routing](#comparison-index)

Parent `79d3cc26509620e47d9f3db445795b4984b6f567` → landed `906029c2a9b33ef5052141a91eac5de8177ede9d`

Expected request on first registration · `verification/setups/pr-spring-boot-52898-ef2d3a9b69e6/request.json`

**Public scenario.** In `SessionDataRedisAutoConfiguration.class.getDeclaredClasses()` select the member named `ReactiveRedisSessionConfiguration`. Read `AnnotationMetadata.introspect(member).isIndependent()`. Start a fresh `ReactiveWebApplicationContextRunner` with `AutoConfigurations.of(WebSessionIdResolverAutoConfiguration.class, SessionDataRedisAutoConfiguration.class, SessionAutoConfiguration.class)`, one mock `ReactiveRedisConnectionFactory`, `spring.session.timeout=45s` and `server.reactive.session.timeout=2m`. Leave the repository type unset. Look up `ReactiveSessionRepository<?>` by type and record its concrete class. Call `createSession().block(Duration.ofSeconds(5))` on that public interface, then read `Session.getMaxInactiveInterval()`.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V07.1 · Intent | Read independence, then create the first session with the explicit 45-second limit. | `false` → `true` for independence. Both contexts start with exactly one `ReactiveRedisSessionRepository` and return 45 seconds. | A static nested type requires no outer instance. The explicit Spring Session setting takes precedence over the web server fallback. | The merge still requires an outer instance, or either side fails to start, chooses a different repository or gives 120 seconds. |
| V07.2 · Variation | Change only `spring.session.timeout` from `45s` to `1m`. | Independence stays `false` → `true`. Both select the same repository type and return exactly 60 seconds. | One minute is 60 seconds. This distinguishes propagation of the bound property from a fixed 45-second value. | The interval remains 45 seconds or falls back to 120 seconds on either side. |
| V07.3 · Control | Omit only the connection factory from the original context. | Both contexts start with zero `ReactiveSessionRepository` beans. | The reactive branch requires a connection factory even when the Redis classes are present. | A repository is created without a factory or the context tries to instantiate the missing provider. |
| V07.4 · Challenge | Remove only `spring.session.timeout`. After the repository read, call the context’s `WebSessionManager.getSession` on `MockServerWebExchange.from(MockServerHttpRequest.get("/").build())`, block with the same bound and read `WebSession.getMaxIdleTime()`. | Both report 120 seconds through the repository and then 120 seconds through WebFlux. | The explicit fallback is two minutes. A manager that used an unrelated default session store could pass a repository-only check. | Both repositories agree but a web session reports a different interval, or either path fails to supply a session. |

**Alternative to distinguish.** Reflection reports an independent class while the session manager silently uses a different timeout.

**Evidence and limits.** The PR changes one declaration and reports no runtime failure. The existing reactive Docker tests cover each timeout source separately by inspecting the repository setting. These public reads and simultaneous settings are predictions. The class modifier alone cannot show whether the context still installs a usable repository.

**Technical notes.** Use `spring-boot-session-data-redis`, Boot Test, WebFlux, Spring Test and the managed reactive Redis dependencies. The [metadata contract](https://github.com/spring-projects/spring-framework/blob/2670e4282413a8eade2d90aa5c01c6e3b3544b68/spring-core/src/main/java/org/springframework/core/type/ClassMetadata.java) defines independence. [WebFlux configuration](https://github.com/spring-projects/spring-boot/blob/906029c2a9b33ef5052141a91eac5de8177ede9d/module/spring-boot-webflux/src/main/java/org/springframework/boot/webflux/autoconfigure/WebSessionIdResolverAutoConfiguration.java) enables the server properties consumed by [Boot’s timeout selection](https://github.com/spring-projects/spring-boot/blob/906029c2a9b33ef5052141a91eac5de8177ede9d/module/spring-boot-session/src/main/java/org/springframework/boot/session/autoconfigure/SessionAutoConfiguration.java). Spring Session 4.0.6 [creates the unsaved session locally](https://github.com/spring-projects/spring-session/blob/69be4b521a3ad9d5e6749c8cec687d71a8ae3457/spring-session-data-redis/src/main/java/org/springframework/session/data/redis/ReactiveRedisSessionRepository.java). Keep the mock request empty, skip save and response commit, and record any attempted Redis connection. No Redis server is needed. The existing test uses a Docker source set. Its environment is unnecessary for this unsaved-session history.

**Earlier work and fixture.** `examples/640-boot-session-timeout-provider` follows competing sources of a session timeout. Add the reactive Redis repository and a WebFlux read of a new unsaved session.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/79d3cc26509620e47d9f3db445795b4984b6f567/module/spring-boot-session-data-redis/src/main/java/org/springframework/boot/session/data/redis/autoconfigure/SessionDataRedisAutoConfiguration.java) · [SessionDataRedisAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/906029c2a9b33ef5052141a91eac5de8177ede9d/module/spring-boot-session-data-redis/src/main/java/org/springframework/boot/session/data/redis/autoconfigure/SessionDataRedisAutoConfiguration.java) · [SessionDataRedisReactiveAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/906029c2a9b33ef5052141a91eac5de8177ede9d/module/spring-boot-session-data-redis/src/dockerTest/java/org/springframework/boot/session/data/redis/autoconfigure/SessionDataRedisReactiveAutoConfigurationTests.java) · [module/spring-boot-session-data-redis/build.gradle](https://github.com/spring-projects/spring-boot/blob/906029c2a9b33ef5052141a91eac5de8177ede9d/module/spring-boot-session-data-redis/build.gradle)

**Primary Git blobs.** `52701a9790caf9ada68327e9d023a519bfe60d95` → `4908da285c2be24e734d18971dea0ab7a32d9133`

<a id="v08" name="v08"></a>

## V08 · spring-projects/spring-boot#52819 — Decode the AMQP virtual host once when the port is omitted

A virtual host selected by a URI path should have the same value whether the address contains the default port explicitly or leaves it implicit.

**Merged [#52819](https://github.com/spring-projects/spring-boot/pull/52819)** · 2026-11-26 · `main` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/702af5e07240a15435e07c5ffee42d1103986187...61c339f1b03494b64048c5dc378e8c5bd90b3e5f) · [Routing](#comparison-index)

Parent `702af5e07240a15435e07c5ffee42d1103986187` → landed `61c339f1b03494b64048c5dc378e8c5bd90b3e5f`

Expected request on first registration · `verification/setups/pr-spring-boot-52819-8a14b3811199/request.json`

**Public scenario.** Run `ApplicationContextRunner` with `AutoConfigurations.of(AmqpRabbitAutoConfiguration.class)`. Provide a mock `com.rabbitmq.client.amqp.Environment` so the real environment builder backs off. Bind `spring.amqp.rabbitmq.virtual-host=fallback` and set `spring.amqp.rabbitmq.address` to the full URI for each row. Obtain the single `AmqpRabbitConnectionDetails` bean. Read `getAddress().host()`, `getAddress().port()` and `getVirtualHost()` twice. Expect `mq.example` and `5672` in every row. The fixture contains only a host and a virtual path.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V08.1 · Intent | Use `amqp://mq.example/shop%2Fwest`. | The virtual host is `shop%2Fwest` → `shop/west` on each read. | The path after the leading separator encodes one slash inside the virtual host. An explicit 5672 selects the same address. | The merge preserves the escape, drops a segment, uses the fallback or changes the address. |
| V08.2 · Variation | Change only the port from implicit to explicit in `amqp://mq.example:5672/shop%2Fwest`. | Both return `shop/west`. The first two histories disagree on the parent and agree on the merge. | An explicit default port affects the parser branch while preserving both the endpoint and raw path. | The explicit form fails on either side, or the merged pair disagrees. |
| V08.3 · Control | Use `amqp://mq.example` with no path at all. | Both return `fallback` on both reads. | The URI contributes no virtual host. The independently configured fallback remains observable. | A null, default slash or empty host replaces the configured fallback. |
| V08.4 · Challenge | Use `amqp://mq.example/team+west%252Fblue`. Compute `URI.create(input).getPath().substring(1)` independently before reading the bean twice. | Parent repeats `team+west%252Fblue` → merge repeats `team+west%2Fblue`. The independent value is `team+west%2Fblue`. | One decoding pass turns the encoded percent into a literal percent and leaves a path plus sign intact. A second decoding would introduce a slash. | The merge introduces a space or slash, leaves the encoded percent intact or changes across reads. |

**Alternative to distinguish.** The reader uses form decoding, converts plus to a space or decodes the path twice.

**Evidence and limits.** Issue #52818 describes differing path decoding. The landed regression exercises the package-local parser and corrects a fallback assertion. These public bean histories and the double-escape check are predictions. Comparing only the address or only a plain path would miss the discrepancy. This covers virtual-host selection alone.

**Technical notes.** Use the AMQP 1.0 module with Spring RabbitMQ AMQP support, its RabbitMQ client, Boot Test and Mockito. Keep the listener infrastructure idle. The public [AmqpRabbitConnectionDetails](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/AmqpRabbitConnectionDetails.java) is supplied by [AmqpRabbitAutoConfiguration](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/AmqpRabbitAutoConfiguration.java). The [PropertiesAmqpRabbitConnectionDetails](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/PropertiesAmqpRabbitConnectionDetails.java) implementation reads [AmqpRabbitProperties](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/AmqpRabbitProperties.java) at lookup. No broker or connection attempt is required.

**Earlier work and fixture.** `examples/616-boot-compose-rabbit-vhost` checks the selected virtual host. Use the AMQP 1.0 connection details bean at these pins, with the URI supplied directly. No Compose lifecycle is needed.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/702af5e07240a15435e07c5ffee42d1103986187/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/RabbitUri.java) · [RabbitUri.java](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/main/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/RabbitUri.java) · [RabbitUriTests.java](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/src/test/java/org/springframework/boot/amqp/rabbitmq/autoconfigure/RabbitUriTests.java) · [module/spring-boot-amqp-rabbitmq/build.gradle](https://github.com/spring-projects/spring-boot/blob/61c339f1b03494b64048c5dc378e8c5bd90b3e5f/module/spring-boot-amqp-rabbitmq/build.gradle) · [Issue #52818](https://github.com/spring-projects/spring-boot/issues/52818)

**Primary Git blobs.** `9f03649fdac05cab8e108ed3276ed8f771352360` → `df5ba04ced4bc33705ac8d83f783551a2dda0b2c`

<a id="v09" name="v09"></a>

## V09 · spring-projects/spring-boot#52810 — Carry a deprecated Liquibase label list into its replacement key

An application using `spring.liquibase.labels` should retain its ordered labels when the properties migrator translates the key to `spring.liquibase.label-filter`. The change supplies the old key’s missing type in packaged metadata.

**Merged [#52810](https://github.com/spring-projects/spring-boot/pull/52810)** · 2026-11-26 · `4.0.x` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/fbf092964d437bb92ffa7b75c3c6c0f405c8b666...94454de261456c8f81d8f2b14904c3627250f813) · [Routing](#comparison-index)

Parent `fbf092964d437bb92ffa7b75c3c6c0f405c8b666` → landed `94454de261456c8f81d8f2b14904c3627250f813`

Expected request on first registration · `verification/setups/pr-spring-boot-52810-569251d8eaa1/request.json`

**Public scenario.** Open the built `spring-boot-liquibase` JAR. Parse `META-INF/spring-configuration-metadata.json` and locate both keys, the old key’s replacement and their type strings. Run a fresh `SpringApplication` with a plain empty `@Configuration` source, `WebApplicationType.NONE`, no auto-configuration and the properties migrator on the classpath. Supply only the specified application properties via `setDefaultProperties` unless a row specifies command-line input. In the returned context call `getEnvironment().getProperty` for the replacement and `Binder.get(env).bind("spring.liquibase.label-filter", Bindable.listOf(String.class))`. Record presence before reading the list. Close the context. Exclude ambient Liquibase settings and duplicate metadata providers. For the final artifact check derive the 30 names by comparing the two supplemental `properties` arrays by name. The package also includes the checked list in `metadata-types.json`.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V09.1 · Intent | Set only `spring.liquibase.labels=a,b`. | Old type absent → `java.util.List<java.lang.String>`, equal to the replacement type. The new key goes from null and unbound → `a,b` and `[a, b]`. | The replacement is a [list of strings](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/module/spring-boot-liquibase/src/main/java/org/springframework/boot/liquibase/autoconfigure/LiquibaseProperties.java). A rename should preserve both original values and positions. | The metadata disagrees, no copy reaches the environment or the binder drops or reorders an element. |
| V09.2 · Variation | Reverse only the legacy input to `b,a`. | Null and unbound → `b,a` and `[b, a]`. | The new spelling cannot justify sorting the supplied list. | The merge gives `[a, b]` again or binds a single comma-containing item. |
| V09.3 · Control | Set only the current key `spring.liquibase.label-filter=a,b`. | Both return `a,b` and bind `[a, b]`. | The direct spelling needs no migration and gives an independent reference for the intended output. | Either revision loses the direct value or changes its order. |
| V09.4 · Challenge | Keep the original legacy defaults. Add `--spring.liquibase.label-filter=live` as a command-line argument to `run`. Then inspect the replacement in the environment and separately in `migrate-defaultProperties`. | Both resolve `live` and bind `[live]`. The migration source is absent → present with `a,b` below the command-line source and immediately before `defaultProperties`. | The command line outranks defaults. The [reporter](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/core/spring-boot-properties-migrator/src/main/java/org/springframework/boot/context/properties/migrator/PropertiesMigrationReporter.java) inserts a migrated value next to its original source. Reading the lower value distinguishes successful migration from a skipped copy. | The migrated default masks the command line, the merge skips the lower copy, or it changes source order. |
| V09.5 · Remaining defect | Put both spellings in the same default map, legacy `a,b` and explicit replacement `live`. Read the resolved list and the original map entry separately. | Predicted `[live]` → `[a, b]` even though the original source still stores `live` for the current key. | The migrator adds a higher-priority source for compatible old values without checking for a competing explicit replacement in that source. This may override an intentional setting. | The merge keeps `live` effective, or the parent already overrides it. |
| V09.6 · Artifact | Open each module’s generated `META-INF/spring-configuration-metadata.json` individually. For the 30 names whose supplemental metadata gained a type, record the owning JAR, name, type and replacement. In particular inspect `spring.reactor.stacktrace-mode.enabled`. | The parent supplemental entries omit type. On the merge expect all 30 packaged type strings to equal those specified by the landed entries, including `java.lang.Boolean` for Reactor. Record any types already inferred in the parent JAR separately. | An independent JSON comparison of the pinned sources found 30 added type fields and no other parsed changes. The counts are ActiveMQ 1, Actuator 3, Artemis 1, Cassandra 10, Groovy 12, Liquibase 1, Reactor 1 and web server 1. | Any expected key missing from its merged artifact, a conflicting duplicate, a changed replacement or a type that differs from the supplied value. |

**Alternative to distinguish.** The new key resolves from a higher source even though migration never produced a value in the lower one.

**Evidence and limits.** The PR reports the incompatible-type error on 4.0.9 and a successful copy in a reporter probe. No test was added. Exact pinned outcomes and the conflict case are predictions. Same-source precedence is a compatibility question with no explicit promise in the report. Reading only the source JSON would miss packaging or discovery failures. Only Liquibase receives the full migration history. The PR also says Reactor was left unchanged, although the [landed Reactor entry](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/module/spring-boot-reactor/src/main/resources/META-INF/additional-spring-configuration-metadata.json) gains a Boolean type. The extra artifact check below tests this discrepancy separately.

**Technical notes.** Build `module/spring-boot-liquibase` with its normal metadata processing and include the same revision’s `core/spring-boot-properties-migrator` and runtime dependencies. Verify [listener registration](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/core/spring-boot-properties-migrator/src/main/resources/META-INF/spring.factories) and the [metadata lookup](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/core/spring-boot-properties-migrator/src/main/java/org/springframework/boot/context/properties/migrator/PropertiesMigrationListener.java). The [compatibility check](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/core/spring-boot-properties-migrator/src/main/java/org/springframework/boot/context/properties/migrator/PropertyMigration.java) needs both types. No Liquibase execution, database, web server or direct call to the package-private reporter is required. For the artifact check, build the modules containing the eight changed metadata files. Inspect each JAR separately before any combined classpath lookup. Keep these extra JARs off the Liquibase-only classpath.

**Earlier work and fixture.** `examples/596-boot-migrator-startup-threshold` supplies a migrator startup pattern. Use `verification/projects/spring-projects/spring-boot/52368/215ec656c80b8d24852b9b9489226d2bc205b0f3-b4e4837b73228444f6437f50349ea873c1d80b92/review.md` for per-JAR metadata ownership. Add the ordered list and explicit override checks here.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/fbf092964d437bb92ffa7b75c3c6c0f405c8b666/module/spring-boot-liquibase/src/main/resources/META-INF/additional-spring-configuration-metadata.json) · [additional-spring-configuration-metadata.json](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/module/spring-boot-liquibase/src/main/resources/META-INF/additional-spring-configuration-metadata.json) · [module/spring-boot-liquibase/build.gradle](https://github.com/spring-projects/spring-boot/blob/94454de261456c8f81d8f2b14904c3627250f813/module/spring-boot-liquibase/build.gradle)

**Primary Git blobs.** `bc0ba126fbb194d2cd7017723ee37085688a5634` → `584de142f2f96e62dcb212e1331013f3034a194f`

<a id="v10" name="v10"></a>

## V10 · spring-projects/spring-boot#52871 — Apply MVC resource customizers in order on both mappings

An application should be able to register multiple resource customizers or combine one with Boot’s resource chain. The order should determine the settings that reach the finished handlers.

**Merged [#52871](https://github.com/spring-projects/spring-boot/pull/52871)** · 2026-11-21 · `main` · [Full comparison](https://github.com/spring-projects/spring-boot/compare/8fd61afa69e2559a86390f01aff2c17c45f21f52...a0d427d4b53e22dacc61b99efcdedc5243b19366) · [Routing](#comparison-index)

Parent `8fd61afa69e2559a86390f01aff2c17c45f21f52` → landed `a0d427d4b53e22dacc61b99efcdedc5243b19366`

Expected request on first registration · `verification/setups/pr-spring-boot-52871-b1167263c680/request.json`

**Public scenario.** Start a fresh `WebApplicationContextRunner` with `AutoConfigurations.of(WebMvcAutoConfiguration.class, DispatcherServletAutoConfiguration.class, HttpMessageConvertersAutoConfiguration.class, PropertyPlaceholderAutoConfiguration.class)` and `spring.web.resources.chain.enabled=false`. Register two named `ResourceHandlerRegistrationCustomizer` beans implementing `Ordered`, neither primary. Register B first with order 20 and A second with order 10. Each records its label and the registration identity, then calls `setUseLastModified` with `false` for B or `true` for A. On failure capture the cause chain. Otherwise fetch `resourceHandlerMapping` as `SimpleUrlHandlerMapping`, look up `/webjars/**` then `/**` in `getHandlerMap()`, and read each `ResourceHttpRequestHandler.isUseLastModified()` and `getResourceResolvers()`. Let 1 and 2 denote the first and second distinct registrations seen.

### Claims

| ID and role | Input or call sequence | Parent → landed, or both | Independent basis | What would refute it |
|---|---|---|---|---|
| V10.1 · Intent | Use both customizers with A ordered before B. | Startup fails with `NoUniqueBeanDefinitionException` in the cause chain and no calls → startup succeeds with `[A1, B1, A2, B2]` and flags `[false, false]`. | Boot registers WebJars before static resources. Lower order values run first. B’s final setting should be visible on each handler. | Only one customizer runs, B runs first, the two callbacks in one pair receive different registrations, or either final flag is true. |
| V10.2 · Variation | Reverse only the priority by changing B’s order from 20 to 5. Keep bean registration order fixed. | The same startup failure and empty trace → `[B1, A1, B2, A2]` and `[true, true]`. | The order reversal puts A last. A trace based solely on bean declaration order would be unchanged across the two inputs. | The landed trace fails to reverse for both registrations or either handler retains B’s setting. |
| V10.3 · Control | Keep only B with the chain disabled. | Both start with `[B1, B2]`, flags `[false, false]` and only `PathResourceResolver` on each mapping. | One user bean is unambiguous and plain mappings need only the path resolver. | A callback is skipped or repeated, or a cache resolver appears without an enabled chain. |
| V10.4 · Challenge | Enable `spring.web.resources.chain.enabled=true` in the B-only control. Inspect the ordered resolver classes on both handlers. | Parent startup fails with the same ambiguity and no B calls → merge produces `[B1, B2]`, flags `[false, false]` and `[CachingResourceResolver, PathResourceResolver]` per mapping. | Boot’s chain contributes caching while B controls the timestamp flag. Dropping either customizer could still let startup succeed. | A merged handler loses B’s flag, skips caching or resolves paths before consulting the cache. |

**Alternative to distinguish.** Each bean runs twice, but both callbacks attach to one registration or run in reverse order.

**Evidence and limits.** The author reports ambiguity on the parent. The landed tests count two invocations per user customizer and check resolver membership on the default static mapping when the chain is on. Counts alone would miss reversed order or two visits to the same registration. The priority reversal and final settings test those alternatives.

**Technical notes.** Use `spring-boot-webmvc`, Boot Test, Spring MVC, the servlet API and the pinned test’s mock servlet factory configuration. Keep `webjars-locator-lite` absent, both default patterns enabled, chain caching at its default and version strategies off. No socket is needed. See the public [customizer](https://github.com/spring-projects/spring-boot/blob/a0d427d4b53e22dacc61b99efcdedc5243b19366/module/spring-boot-webmvc/src/main/java/org/springframework/boot/webmvc/autoconfigure/ResourceHandlerRegistrationCustomizer.java), the [handler construction](https://github.com/spring-projects/spring-framework/blob/f2e4863de60e6a20e827a0aa3c524ffb3ae96ad4/spring-webmvc/src/main/java/org/springframework/web/servlet/config/annotation/ResourceHandlerRegistration.java) and the [resolver order](https://github.com/spring-projects/spring-framework/blob/f2e4863de60e6a20e827a0aa3c524ffb3ae96ad4/spring-webmvc/src/main/java/org/springframework/web/servlet/config/annotation/ResourceChainRegistration.java).

**Earlier work and fixture.** `examples/598-boot-fallback-bean-order` shows the difference between candidate beans and the object the context selects. Extend the observation to the sequence of callbacks and to both finished mappings.

**Sources.** [Parent source](https://github.com/spring-projects/spring-boot/blob/8fd61afa69e2559a86390f01aff2c17c45f21f52/module/spring-boot-webmvc/src/main/java/org/springframework/boot/webmvc/autoconfigure/WebMvcAutoConfiguration.java) · [WebMvcAutoConfiguration.java](https://github.com/spring-projects/spring-boot/blob/a0d427d4b53e22dacc61b99efcdedc5243b19366/module/spring-boot-webmvc/src/main/java/org/springframework/boot/webmvc/autoconfigure/WebMvcAutoConfiguration.java) · [WebMvcAutoConfigurationTests.java](https://github.com/spring-projects/spring-boot/blob/a0d427d4b53e22dacc61b99efcdedc5243b19366/module/spring-boot-webmvc/src/test/java/org/springframework/boot/webmvc/autoconfigure/WebMvcAutoConfigurationTests.java) · [module/spring-boot-webmvc/build.gradle](https://github.com/spring-projects/spring-boot/blob/a0d427d4b53e22dacc61b99efcdedc5243b19366/module/spring-boot-webmvc/build.gradle)

**Primary Git blobs.** `9904076e2d175fc6c2b9b186d0007446b0a6e686` → `53a92eae5822b2e993dfd5d83f869cba1d3adf89`

## Comparison index

The subject ID belongs to its own comparison. Nine cases target callers of the shipped Java API through `original-jvm`. Prepare the original module, ordered dependencies and observation JVM. V09 uses `artifact-check` for consumers of the packaged resources and requires the original JARs and their reader. Tests and documentation supply evidence of intent. V05’s unresolved Checkstyle consumer remains outside its runtime decision.

| Case | Subject ID | Route | Changed paths | Decision SHA-256 |
|---|---|---|---:|---|
| V01 | `subject-af0190bfc1b8` | `build-proof` | 2 | `a6e27e30083ea8650293c16d8e09f95c2e4e57d371f592ec59095b725b5fd1ce` |
| V02 | `subject-af0190bfc1b8` | `build-proof` | 3 | `96ae6f529322b399469a02ed25098a462ef6ee7820dd71249f411cf38c2a9191` |
| V03 | `subject-af0190bfc1b8` | `build-proof` | 2 | `69c7d87fa5d1171acda10ccd2b56c5e4dd73861c6eba78ad71cbb78338c0e63d` |
| V04 | `subject-af0190bfc1b8` | `build-proof` | 3 | `1c044211597d1a0051b592bc80899474dc5f71484657d3d70359f81f155d1453` |
| V05 | `subject-af0190bfc1b8` | `build-proof` | 46 | `7c6ffab86f0f95f2f6018bd6e81ca600316839c3550fa1d0683c9e9907b02a5b` |
| V06 | `subject-af0190bfc1b8` | `build-proof` | 1 | `d7cb69f608824828f22cf7a324902c620717a6e270b76d0d5bb6463c5fe5b87e` |
| V07 | `subject-af0190bfc1b8` | `build-proof` | 1 | `a2b64f075c76957d11bf6f276f2ce14c4f11936082baa705ae4ad6699e38dafb` |
| V08 | `subject-af0190bfc1b8` | `build-proof` | 2 | `7d458e926fb176680d98be32efe10a73451f0144631839c6f663af3d38e3c135` |
| V09 | `subject-0dc5bf881f19` | `focused` | 8 | `97af1c607426f1a0b62a02d37f74dc65f8e7f638194b041a98613ffac3f858e4` |
| V10 | `subject-af0190bfc1b8` | `build-proof` | 2 | `da4eee6cc27d3f4c61f77ba49c42b92d6176208a80f778b53ef57fb8ceb2e48e` |

## Stopping point

Account for all ten positions and 45 rows. For each, state what was expected to change, what should stay fixed, the strongest result on each pin, the exact evidence path and anything unexamined. Preserve unexpected differences and unsuccessful controls. Report V09’s same-source precedence question as a prediction until the pinned comparison and intended precedence have been checked. For a withheld case record the first unmet prerequisite, owner and a concrete retry condition.

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "boot-v01-v10-organic",
    "family": null,
    "intent": "pull-requests",
    "lineage": {
      "copyPath": "llm-dlc/loops/boot-v01-v10-organic.md",
      "kind": "legacy-import"
    },
    "predecessor": "224f4042af65e6c6a685f6d358807345b5e01223b4f2c80dfe4a8b22f3acbfd4",
    "queueName": "boot-v01-v10-organic",
    "revision": 11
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
          "rule": "new",
          "scope": {
            "client": "claude",
            "kind": "pull-requests"
          },
          "value": "new"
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
      "earlySetup": "yes",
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
      "session": "amended",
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
        "model": "claude-opus-5-6",
        "prompt": "aspirational",
        "proofMode": "as-briefed",
        "session": "new"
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

- **Brief ID:** `boot-v01-v10-organic` · **Revision:** `11` · **Record kind:** `runnable`
- **Definition SHA-256:** `5b12da4423b934db435edfcc1809e8fcb51957a16a6018a137981e56c8802c21` · **Predecessor:** `224f4042af65e6c6a685f6d358807345b5e01223b4f2c80dfe4a8b22f3acbfd4`

### Runs and Results

**Status:** `open` · **Publication:** `pending-publication`

Not yet executed.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| setup | 3 | continuation | established | claude / claude-opus-5-6 (high) | `f01ec6b4-723` | $10.62 | `e0dba543cd72` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | completed | new | phase-start | `f01ec6b4-7234-48c4-ab43-fce58e47e5a4` | — |
| domain | deferred | previous | phase-start | `previous` | — |
| review | inactive | disabled | admission | `—` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-15T06:14:04Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.artifacts.enabled, settings.execution.earlySetup, settings.origins.earlySetup | The user enabled early setup for the remaining briefs that support it |
| 2026-12-15T06:14:04Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Record the previous settings before the reviewed update |
| 2026-12-15T09:33:08Z | 2 → 3 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | runtimeRules.phases.domain.session.scope.client, settings.origins.client, settings.origins.effort, settings.origins.model, settings.phases.d… | The user moved boot-v01's domain work to Gemini Carbon at high after boot-u01's Codex filter stop (VF-061). |
| 2026-12-15T18:00:02Z | 3 → 4 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.earlySetup | The user turned early setup off for future briefs; ordinary setup runs on each brief's turn. |
| 2026-12-21T13:10:44Z | 4 → 5 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | prompts.review.continue, prompts.review.continueInline, prompts.review.first, prompts.review.firstInline, prompts.review.inlineContinue, pro… | The user added a pre-landing review to the remaining Boot briefs: Gemini 4 Neon at xhigh on agy, one cycle. |
| 2026-12-21T13:30:24Z | 5 → 6 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | runtimeRules.phases.review.session.scope.reviewClient, settings.phases.review.client, settings.phases.review.effort, settings.phases.review.… | The user chose a Codex Astra 6.3 max review (one cycle) for Boot v01-v10, from the opposing family to its Gemini domain. |
| 2026-12-21T22:21:49Z | 6 → 7 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.ending, settings.origins.setup, settings.phases.setup.model | Use Opus 5.6 for setup (the user, 2026-12-21) |
| 2026-12-21T23:18:49Z | 7 → 8 | settings-change | Claude Code session 7d663278-cddd-41c6-8982-a4bd1f388931 | prompts.review.continue, prompts.review.continueInline, prompts.review.first, prompts.review.firstInline, prompts.review.inlineContinue, pro… | Use the current reviewer instructions, which run the indirect tests once before a landing. |
| 2026-12-22T14:14:57Z | 8 → 9 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | body | Correct V05's comparison digest: the changed file is mode 100755 in both pinned trees |
| 2026-12-22T14:18:01Z | 9 → 10 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | runtimeRules.phases.domain.session.rule, runtimeRules.phases.domain.session.scope.client, runtimeRules.phases.domain.session.value, runtimeR… | User's choice: Opus 5.6 xhigh in a new session for the domain, Gemini Neon high for the review |
| 2026-12-22T14:34:46Z | 10 → 11 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | settings.execution.earlySetup | User's choice: prepare the setup of boot-v01-v10-organic before its turn |
| 2026-12-23T03:41:35Z | 11 → 11 | setup-handoff | prep-boot-v01-v10-organic-7e07bfde013f | annotations.setupRecord | Attached setup record annotation from llm-dlc/loops/boot-v01-v10-organic-setup.md |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-23T03:41:35Z",
      "causalOrder": [
        "2026-12-23T03:41:35Z",
        "setup-ann-93f3538f34f1be74"
      ],
      "digest": "93f3538f34f1be7403196358942b0c01f15b2db4dfce8d92faf52d9cc72488e2",
      "eventId": "setup-ann-93f3538f34f1be74",
      "kind": "setup-annotation",
      "record": "llm-dlc/loops/boot-v01-v10-organic-setup.md",
      "setupRun": "prep-boot-v01-v10-organic-7e07bfde013f"
    }
  ],
  "appliedEvents": {
    "ev-13571b3f4105028a": {
      "at": "2026-12-15T06:14:04Z",
      "kind": "settings-change"
    },
    "ev-1b8fceb612f3f62c": {
      "at": "2026-12-21T13:30:24Z",
      "kind": "settings-change"
    },
    "ev-1d63e84265cace43": {
      "at": "2026-12-21T23:18:49Z",
      "kind": "settings-change"
    },
    "ev-312ed3b89f2ce5a1": {
      "at": "2026-12-22T14:18:01Z",
      "kind": "settings-change"
    },
    "ev-71b04206b0da1518": {
      "at": "2026-12-15T06:14:04Z",
      "kind": "created"
    },
    "ev-828a94e06f7dce12": {
      "at": "2026-12-15T18:00:02Z",
      "kind": "settings-change"
    },
    "ev-8965d5b00e8c28c7": {
      "at": "2026-12-21T13:10:44Z",
      "kind": "settings-change"
    },
    "ev-9d22a7393941ecea": {
      "at": "2026-12-21T22:21:49Z",
      "kind": "settings-change"
    },
    "ev-b69dbc444c8c847d": {
      "at": "2026-12-22T14:14:57Z",
      "kind": "settings-change"
    },
    "ev-bfd9592019511f3b": {
      "at": "2026-12-22T14:34:46Z",
      "kind": "settings-change"
    },
    "ev-fc964c87e6ecdb73": {
      "at": "2026-12-15T09:33:08Z",
      "kind": "settings-change"
    },
    "land-bind-375c484a0d2e7c": {
      "at": "2026-12-23T03:41:35Z",
      "causalOrder": [
        "2026-12-23T03:41:35Z",
        "1-land",
        "375c484a0d2e7c"
      ],
      "kind": "runtime-binding"
    },
    "land-run-375c484a0d2e7c": {
      "at": "2026-12-23T03:41:35Z",
      "causalOrder": [
        "2026-12-23T03:41:35Z",
        "1-land",
        "375c484a0d2e7c"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-b233a300b5aca6": {
      "at": "2026-12-22T14:35:19Z",
      "causalOrder": [
        "2026-12-22T14:35:19Z",
        "0-launch",
        "b233a300b5aca6"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-b233a300b5aca6": {
      "at": "2026-12-22T14:35:19Z",
      "causalOrder": [
        "2026-12-22T14:35:19Z",
        "0-launch",
        "b233a300b5aca6"
      ],
      "kind": "run-recorded"
    },
    "setup-ann-93f3538f34f1be74": {
      "at": "2026-12-23T03:41:35Z",
      "causalOrder": [
        "2026-12-23T03:41:35Z",
        "setup-ann-93f3538f34f1be74"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "boot-v01-v10-organic",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.artifacts.enabled",
        "settings.execution.earlySetup",
        "settings.origins.earlySetup"
      ],
      "at": "2026-12-15T06:14:04Z",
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
      "eventId": "ev-13571b3f4105028a",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "9a612efa0307ca370dc83e1b4936e45a6f171ad5358253001138340e8ce97f05",
      "newRevision": 2,
      "priorDefinitionSha256": "8e1f487ad9b15918265935258c46d5b8213a91131408df6c1bb08e76d74009ec",
      "priorRevision": 1,
      "reason": "The user enabled early setup for the remaining briefs that support it"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-15T06:14:04Z",
      "changes": [],
      "eventId": "ev-71b04206b0da1518",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "8e1f487ad9b15918265935258c46d5b8213a91131408df6c1bb08e76d74009ec",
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
      "at": "2026-12-15T09:33:08Z",
      "changes": [
        {
          "after": "agy",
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
          "after": "agy",
          "before": "codex",
          "field": "settings.phases.domain.client"
        },
        {
          "after": "high",
          "before": "max",
          "field": "settings.phases.domain.effort"
        },
        {
          "after": "gemini-4-carbon",
          "before": "gpt-6.3-astra",
          "field": "settings.phases.domain.model"
        }
      ],
      "eventId": "ev-fc964c87e6ecdb73",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "f85ce4756d0ffb078062a8002f51070f289ec1ef48011636159da6c35782c988",
      "newRevision": 3,
      "priorDefinitionSha256": "9a612efa0307ca370dc83e1b4936e45a6f171ad5358253001138340e8ce97f05",
      "priorRevision": 2,
      "reason": "The user moved boot-v01's domain work to Gemini Carbon at high after boot-u01's Codex filter stop (VF-061)."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.execution.earlySetup"
      ],
      "at": "2026-12-15T18:00:02Z",
      "changes": [
        {
          "after": "no",
          "before": "yes",
          "field": "settings.execution.earlySetup"
        }
      ],
      "eventId": "ev-828a94e06f7dce12",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "22450f9222f38c834588005ea36aaad893d10b36890648386ee1d5fc3f4bef18",
      "newRevision": 4,
      "priorDefinitionSha256": "f85ce4756d0ffb078062a8002f51070f289ec1ef48011636159da6c35782c988",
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
      "at": "2026-12-21T13:10:44Z",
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
      "eventId": "ev-8965d5b00e8c28c7",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "52abcb1ac64c61b3e58fbb85ae33d1da55c7b1fdfb844d0e68a43c8131a32f1c",
      "newRevision": 5,
      "priorDefinitionSha256": "22450f9222f38c834588005ea36aaad893d10b36890648386ee1d5fc3f4bef18",
      "priorRevision": 4,
      "reason": "The user added a pre-landing review to the remaining Boot briefs: Gemini 4 Neon at xhigh on agy, one cycle."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "runtimeRules.phases.review.session.scope.reviewClient",
        "settings.phases.review.client",
        "settings.phases.review.effort",
        "settings.phases.review.model",
        "settings.phases.review.raw.client",
        "settings.phases.review.raw.effort",
        "settings.phases.review.raw.model"
      ],
      "at": "2026-12-21T13:30:24Z",
      "changes": [
        {
          "after": "codex",
          "before": "agy",
          "field": "runtimeRules.phases.review.session.scope.reviewClient"
        },
        {
          "after": "codex",
          "before": "agy",
          "field": "settings.phases.review.client"
        },
        {
          "after": "max",
          "before": "xhigh",
          "field": "settings.phases.review.effort"
        },
        {
          "after": "gpt-6.3-astra",
          "before": "gemini-4-neon",
          "field": "settings.phases.review.model"
        },
        {
          "after": "codex",
          "before": "agy",
          "field": "settings.phases.review.raw.client"
        },
        {
          "after": "max",
          "before": "xhigh",
          "field": "settings.phases.review.raw.effort"
        },
        {
          "after": "gpt-6.3-astra",
          "before": "gemini-4-neon",
          "field": "settings.phases.review.raw.model"
        }
      ],
      "eventId": "ev-1b8fceb612f3f62c",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "11043e3995733c7b754443f641d7dddb7f857e14dd462b628d88acd8c8cc925a",
      "newRevision": 6,
      "priorDefinitionSha256": "52abcb1ac64c61b3e58fbb85ae33d1da55c7b1fdfb844d0e68a43c8131a32f1c",
      "priorRevision": 5,
      "reason": "The user chose a Codex Astra 6.3 max review (one cycle) for Boot v01-v10, from the opposing family to its Gemini domain."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.execution.ending",
        "settings.origins.setup",
        "settings.phases.setup.model"
      ],
      "at": "2026-12-21T22:21:49Z",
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
      "eventId": "ev-9d22a7393941ecea",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "220118eaf3e6e2667aa051975f1a2682be0581095087552728ef01087be36ae1",
      "newRevision": 7,
      "priorDefinitionSha256": "11043e3995733c7b754443f641d7dddb7f857e14dd462b628d88acd8c8cc925a",
      "priorRevision": 6,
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
      "at": "2026-12-21T23:18:49Z",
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
      "eventId": "ev-1d63e84265cace43",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "f30d07c62d1ff63be6aab8ccabb97bcca60ffa3f0b334e53c11280b632dca0f2",
      "newRevision": 8,
      "priorDefinitionSha256": "220118eaf3e6e2667aa051975f1a2682be0581095087552728ef01087be36ae1",
      "priorRevision": 7,
      "reason": "Use the current reviewer instructions, which run the indirect tests once before a landing."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "body"
      ],
      "at": "2026-12-22T14:14:57Z",
      "bodyDiff": [
        "--- rev-8",
        "+++ rev-9",
        "@@ -413,7 +413,7 @@",
        " | V02 | `subject-af0190bfc1b8` | `build-proof` | 3 | `96ae6f529322b399469a02ed25098a462ef6ee7820dd71249f411cf38c2a9191` |",
        " | V03 | `subject-af0190bfc1b8` | `build-proof` | 2 | `69c7d87fa5d1171acda10ccd2b56c5e4dd73861c6eba78ad71cbb78338c0e63d` |",
        " | V04 | `subject-af0190bfc1b8` | `build-proof` | 3 | `1c044211597d1a0051b592bc80899474dc5f71484657d3d70359f81f155d1453` |",
        "-| V05 | `subject-af0190bfc1b8` | `build-proof` | 46 | `c54797a4cf16a46ad674824a9ddee3f24dd3d2e39e58b0883c7010a3ebb37133` |",
        "+| V05 | `subject-af0190bfc1b8` | `build-proof` | 46 | `7c6ffab86f0f95f2f6018bd6e81ca600316839c3550fa1d0683c9e9907b02a5b` |",
        " | V06 | `subject-af0190bfc1b8` | `build-proof` | 1 | `d7cb69f608824828f22cf7a324902c620717a6e270b76d0d5bb6463c5fe5b87e` |",
        " | V07 | `subject-af0190bfc1b8` | `build-proof` | 1 | `a2b64f075c76957d11bf6f276f2ce14c4f11936082baa705ae4ad6699e38dafb` |",
        " | V08 | `subject-af0190bfc1b8` | `build-proof` | 2 | `7d458e926fb176680d98be32efe10a73451f0144631839c6f663af3d38e3c135` |"
      ],
      "changes": [],
      "eventId": "ev-b69dbc444c8c847d",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "7f6eecf539a3aefa4275f5c3e78152ac6b2be01695f9c919912afc332a5786ec",
      "newRevision": 9,
      "priorDefinitionSha256": "f30d07c62d1ff63be6aab8ccabb97bcca60ffa3f0b334e53c11280b632dca0f2",
      "priorRevision": 8,
      "reason": "Correct V05's comparison digest: the changed file is mode 100755 in both pinned trees"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "runtimeRules.phases.domain.session.rule",
        "runtimeRules.phases.domain.session.scope.client",
        "runtimeRules.phases.domain.session.value",
        "runtimeRules.phases.review.session.scope.reviewClient",
        "settings.origins.session",
        "settings.phases.domain.client",
        "settings.phases.domain.effort",
        "settings.phases.domain.model",
        "settings.phases.domain.session",
        "settings.phases.review.client",
        "settings.phases.review.effort",
        "settings.phases.review.model",
        "settings.phases.review.raw.client",
        "settings.phases.review.raw.effort",
        "settings.phases.review.raw.model"
      ],
      "at": "2026-12-22T14:18:01Z",
      "changes": [
        {
          "after": "new",
          "before": "previous",
          "field": "runtimeRules.phases.domain.session.rule"
        },
        {
          "after": "claude",
          "before": "agy",
          "field": "runtimeRules.phases.domain.session.scope.client"
        },
        {
          "after": "new",
          "before": "previous",
          "field": "runtimeRules.phases.domain.session.value"
        },
        {
          "after": "agy",
          "before": "codex",
          "field": "runtimeRules.phases.review.session.scope.reviewClient"
        },
        {
          "after": "amended",
          "before": "kind pull-requests",
          "field": "settings.origins.session"
        },
        {
          "after": "claude",
          "before": "agy",
          "field": "settings.phases.domain.client"
        },
        {
          "after": "xhigh",
          "before": "high",
          "field": "settings.phases.domain.effort"
        },
        {
          "after": "claude-opus-5-6",
          "before": "gemini-4-carbon",
          "field": "settings.phases.domain.model"
        },
        {
          "after": "new",
          "before": "previous",
          "field": "settings.phases.domain.session"
        },
        {
          "after": "agy",
          "before": "codex",
          "field": "settings.phases.review.client"
        },
        {
          "after": "high",
          "before": "max",
          "field": "settings.phases.review.effort"
        },
        {
          "after": "gemini-4-neon",
          "before": "gpt-6.3-astra",
          "field": "settings.phases.review.model"
        },
        {
          "after": "agy",
          "before": "codex",
          "field": "settings.phases.review.raw.client"
        },
        {
          "after": "high",
          "before": "max",
          "field": "settings.phases.review.raw.effort"
        },
        {
          "after": "gemini-4-neon",
          "before": "gpt-6.3-astra",
          "field": "settings.phases.review.raw.model"
        }
      ],
      "eventId": "ev-312ed3b89f2ce5a1",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "224f4042af65e6c6a685f6d358807345b5e01223b4f2c80dfe4a8b22f3acbfd4",
      "newRevision": 10,
      "priorDefinitionSha256": "7f6eecf539a3aefa4275f5c3e78152ac6b2be01695f9c919912afc332a5786ec",
      "priorRevision": 9,
      "reason": "User's choice: Opus 5.6 xhigh in a new session for the domain, Gemini Neon high for the review"
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "settings.execution.earlySetup"
      ],
      "at": "2026-12-22T14:34:46Z",
      "changes": [
        {
          "after": "yes",
          "before": "no",
          "field": "settings.execution.earlySetup"
        }
      ],
      "eventId": "ev-bfd9592019511f3b",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "5b12da4423b934db435edfcc1809e8fcb51957a16a6018a137981e56c8802c21",
      "newRevision": 11,
      "priorDefinitionSha256": "224f4042af65e6c6a685f6d358807345b5e01223b4f2c80dfe4a8b22f3acbfd4",
      "priorRevision": 10,
      "reason": "User's choice: prepare the setup of boot-v01-v10-organic before its turn"
    },
    {
      "actor": "prep-boot-v01-v10-organic-7e07bfde013f",
      "affected": [
        "annotations.setupRecord"
      ],
      "at": "2026-12-23T03:41:35Z",
      "causalOrder": [
        "2026-12-23T03:41:35Z",
        "setup-ann-93f3538f34f1be74"
      ],
      "changes": [],
      "eventId": "setup-ann-93f3538f34f1be74",
      "eventRef": "93f3538f34f1be7403196358942b0c01f15b2db4dfce8d92faf52d9cc72488e2",
      "kind": "setup-handoff",
      "newDefinitionSha256": "5b12da4423b934db435edfcc1809e8fcb51957a16a6018a137981e56c8802c21",
      "newRevision": 11,
      "priorDefinitionSha256": "5b12da4423b934db435edfcc1809e8fcb51957a16a6018a137981e56c8802c21",
      "priorRevision": 11,
      "reason": "Attached setup record annotation from llm-dlc/loops/boot-v01-v10-organic-setup.md"
    }
  ],
  "definitionSha256": "5b12da4423b934db435edfcc1809e8fcb51957a16a6018a137981e56c8802c21",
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
  "runs": [
    {
      "at": "2026-12-23T03:41:35Z",
      "attempt": 3,
      "attemptKind": "continuation",
      "baseRevision": "zpknrsvtsxvnvppnwlxplqlunpntosml",
      "briefRevision": 11,
      "causalOrder": [
        "2026-12-23T03:41:35Z",
        "1-land",
        "375c484a0d2e7c"
      ],
      "client": "claude",
      "definitionSha256": "5b12da4423b934db435edfcc1809e8fcb51957a16a6018a137981e56c8802c21",
      "effort": "high",
      "endedAt": "2026-12-22T17:19:43Z",
      "eventId": "land-run-375c484a0d2e7c",
      "landedRevision": "e0dba543cd727b645bfba3050fc40fa758c8ff09",
      "model": "claude-opus-5-6",
      "phase": "setup",
      "runId": "prep-boot-v01-v10-organic-7e07bfde013f",
      "session": "f01ec6b4-7234-48c4-ab43-fce58e47e5a4",
      "startedAt": "2026-12-22T14:35:19Z",
      "status": "established",
      "usage": {
        "source": "single-prep-boot-v01-v10-organic-7e07bfde013f/turns.jsonl",
        "unknownTurns": 0,
        "usd": 10.6249
      },
      "workspace": "early-setup-7e07bfde013f467686911abdbd0baa37"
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
      "at": "2026-12-23T03:41:35Z",
      "attempt": 3,
      "baseRevision": "zpknrsvtsxvnvppnwlxplqlunpntosml",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-23T03:41:35Z",
        "1-land",
        "375c484a0d2e7c"
      ],
      "client": "claude",
      "definitionSha256": "5b12da4423b934db435edfcc1809e8fcb51957a16a6018a137981e56c8802c21",
      "effort": "high",
      "eventId": "land-bind-375c484a0d2e7c",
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
      "landedRevision": "e0dba543cd727b645bfba3050fc40fa758c8ff09",
      "model": "claude-opus-5-6",
      "phase": "setup",
      "requestedSession": "new",
      "resolvedSession": {
        "availableOnHost": true,
        "client": "claude",
        "session": "f01ec6b4-7234-48c4-ab43-fce58e47e5a4"
      },
      "revision": 11,
      "run": "prep-boot-v01-v10-organic-7e07bfde013f",
      "selectionRule": "new",
      "state": "completed",
      "workspace": "early-setup-7e07bfde013f467686911abdbd0baa37"
    },
    {
      "bindingPoint": "phase-start",
      "client": "codex",
      "effort": "max",
      "model": "gpt-6.3-astra",
      "phase": "domain",
      "requestedSession": "previous",
      "selectionRule": "previous",
      "state": "deferred"
    },
    {
      "bindingPoint": "admission",
      "phase": "review",
      "selectionRule": "disabled",
      "state": "inactive"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
