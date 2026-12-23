# Proof Workflow review

Spring Boot #52984 · Create a named in-process channel with two transports available

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `V01.9` · Both answer `true` and then throw `IllegalStateException`: `directServerAddress is set (test), which forbids the use of load-balancing policy`. No callback runs. Both revisions returned `getBean(GrpcChannelFactory) gives InProcessGrpcChannelFactory among {inProcessGrpcChannelFactory=InProcessGrpcChannelFactory}; supports(custom) = true; createChannel(custom) throws java.lang.IllegalStateException: directServerAddress is set…`. [Claim](#remaining-defect--v019) · [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json) · candidate [`RC-4f6b74999f`](../../../../../review-candidates.md#rc-4f6b74999f)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows V01.1 to V01.4 are the brief’s. Rows V01.5 to V01.11 were added by this run and registered with them, before any measurement. In V01.4 this run does not share the brief’s prediction for the last step and registers its own beside it. The observations are of `GrpcClientAutoConfiguration` in the two pinned module/spring-boot-grpc-client archives (4.1.4-SNAPSHOT) with Spring gRPC 1.1.2, gRPC 1.84.1, Spring Framework 7.0.12 build 20261210.155841-5 and Micrometer 1.17.4 build 20261211.190233-14 on Temurin 25.0.5+8. The class path is the module’s testRuntimeClasspath as setup recorded it, without `io.grpc:grpc-netty-shaded`: the brief asks for unshaded Netty alone. The same names stand in the same order on both sides, and the changed module’s own jar is first and the only one that differs. V01.5 to V01.7 call an in-process server inside the same JVM. No Netty channel is connected and no address is resolved. The brief needs no server and makes no claim about delivery. Those three rows add one for a named server in this JVM. V01.9 is registered as a remaining defect because `supports` and `createChannel` disagree about the same name. Whether Boot should skip the policy for such a name is for its maintainers. Client TLS, the coroutine stubs, health checks and a remote server are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `05c8ed6977e1`.** The original JVM observation was `{"return": "getBean(GrpcChannelFactory) gives CompositeGrpcChannelFactory among {compositeChannelFactory=CompositeGrpcChannelFactory, inProcessGrpcChannelFactory=InProcessGrpcChannelFactory, nettyGrpcChannelFactory=NettyGrpcChannelFactory}; supports(local) = false; createChannel(local) throws java.lang.IllegalStateException: No grpc channel factory found that supports target : local, without a cause, raised in org.springframework.grpc.client.CompositeGrpcChannelFactory.a lambda; in-process callbacks []"}`.

**Landed revision `f28642af3ed7`.** The original JVM observation was `{"return": "getBean(GrpcChannelFactory) gives CompositeGrpcChannelFactory among {compositeChannelFactory=CompositeGrpcChannelFactory, inProcessGrpcChannelFactory=InProcessGrpcChannelFactory, nettyGrpcChannelFactory=NettyGrpcChannelFactory}; supports(local) = true; createChannel(local) returns an open channel; in-process callbacks [local]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/05c8ed6977e1f6efe40897da09f94992bee503bf...f28642af3ed7ec3480af952a7eda2eb90e54b7e4) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52984) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · V01.1

Parent gives `false`, `IllegalStateException` naming the unsupported target and `[]` → merge gives `true`, an open channel and `[local]`.

Request `local` from `context.getBean(GrpcChannelFactory.class)`.

The property selects an in-process transport. The composite delegates to the first supporting factory and the builder callback receives the logical name.

Falsifier — A failure, a missing or repeated callback, or a resolved URI in place of `local` on the merge.

Alternative implementation — A failure, a missing or repeated callback, or a resolved URI in place of `local` on the merge.

Distinguishing public observation — Request `local` from `context.getBean(GrpcChannelFactory.class)`. Parent gives `false`, `IllegalStateException` naming the unsupported target and `[]` → merge gives `true`, an open channel and `[local]`.

Independent control — V01.3 — A literal target supplies its own transport independently of any alias.

Independent control — V01.3

- **parent** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives CompositeGrpcChannelFactory among {compositeChannelFactory=CompositeGrpcChannelFactory, inProcessGrpcChannelFactory=InProcessGrpcChannelFactory, nettyGrpcChannelFactory=NettyGrpcChannelFactory}; supports(local) = false; createChannel(local) throws java.lang.IllegalStateException: No grpc channel factory found that supports target : local, without a cause, raised in org.springframework.grpc.client.CompositeGrpcChannelFactory.a lambda; in-process callbacks []"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)
- **fix** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives CompositeGrpcChannelFactory among {compositeChannelFactory=CompositeGrpcChannelFactory, inProcessGrpcChannelFactory=InProcessGrpcChannelFactory, nettyGrpcChannelFactory=NettyGrpcChannelFactory}; supports(local) = true; createChannel(local) returns an open channel; in-process callbacks [local]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)

### Variation · V01.2

Parent gives `false`, `StringIndexOutOfBoundsException` and `[]` → merge gives `true`, an open channel and `[local]`.

Change only the lookup type to `InProcessGrpcChannelFactory.class`. Still request `local`.

Direct creation bypasses the composite. The five-character alias is too short for a factory that assumes it has already received the eleven-character scheme prefix.

Falsifier — The merge fails direct creation, or the parent error occurs only in composite selection.

Alternative implementation — The merge fails direct creation, or the parent error occurs only in composite selection.

Distinguishing public observation — Change only the lookup type to `InProcessGrpcChannelFactory.class`. Still request `local`. Parent gives `false`, `StringIndexOutOfBoundsException` and `[]` → merge gives `true`, an open channel and `[local]`.

Independent control — V01.3 — A literal target supplies its own transport independently of any alias.

Independent control — V01.3

- **parent** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives CompositeGrpcChannelFactory among {compositeChannelFactory=CompositeGrpcChannelFactory, inProcessGrpcChannelFactory=InProcessGrpcChannelFactory, nettyGrpcChannelFactory=NettyGrpcChannelFactory}; on InProcessGrpcChannelFactory supports(local) = false; createChannel(local) throws java.lang.StringIndexOutOfBoundsException: Range [11, 5) out of bounds for length 5, without a cause, raised in org.springframework.grpc.client.InProcessGrpcChannelFactory.newChannelBuilder; in-process callbacks []"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)
- **fix** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives CompositeGrpcChannelFactory among {compositeChannelFactory=CompositeGrpcChannelFactory, inProcessGrpcChannelFactory=InProcessGrpcChannelFactory, nettyGrpcChannelFactory=NettyGrpcChannelFactory}; on InProcessGrpcChannelFactory supports(local) = true; createChannel(local) returns an open channel; in-process callbacks [local]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)

### Control · V01.3

Both give `true`, an open channel and exactly `[in-process:test]`.

Use the composite and request the direct target `in-process:test`.

A literal target supplies its own transport independently of any alias.

Falsifier — Either revision rejects it or passes a different name to the callback.

Alternative implementation — Either revision rejects it or passes a different name to the callback.

Distinguishing public observation — Use the composite and request the direct target `in-process:test`. Both give `true`, an open channel and exactly `[in-process:test]`.

Independent control — A literal target supplies its own transport independently of any alias.

Independent control — V01.3

- **parent** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives CompositeGrpcChannelFactory among {compositeChannelFactory=CompositeGrpcChannelFactory, inProcessGrpcChannelFactory=InProcessGrpcChannelFactory, nettyGrpcChannelFactory=NettyGrpcChannelFactory}; supports(in-process:test) = true; createChannel(in-process:test) returns an open channel; in-process callbacks [in-process:test]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)
- **fix** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives CompositeGrpcChannelFactory among {compositeChannelFactory=CompositeGrpcChannelFactory, inProcessGrpcChannelFactory=InProcessGrpcChannelFactory, nettyGrpcChannelFactory=NettyGrpcChannelFactory}; supports(in-process:test) = true; createChannel(in-process:test) returns an open channel; in-process callbacks [in-process:test]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)

### Challenge · V01.4

The three booleans are `[false, false, true]` → `[true, false, true]`. The brief expects that both then create the channel and report `[custom]`. This run expects that on both `createChannel("custom")` throws `IllegalStateException` and no callback runs.

Register a `GrpcChannelFactoryCustomizer` that, only on the in-process factory, records `supports("local")` then calls `setVirtualTargets` with a function mapping only `custom` to `in-process:test` and returning every other input unchanged. After refresh, query this factory for `local` then `custom`. Finally call `createChannel("custom")` directly on that in-process factory.

The application must see the Boot mapping before replacing it. Testing before and after replacement distinguishes missing defaults from defaults that overwrite the application’s choice. For the last step the pinned classes decide: Boot’s property customizer sets a load-balancing policy for a name without a channel entry, and gRPC’s in-process builder refuses one. The landed test asks `supports("custom")` alone.

Falsifier — The merge lacks the mapping during customization, retains `local` after replacement or loses `custom`. Either revision creates the channel, as the brief expects.

Alternative implementation — The merge could set its mapping after the application’s customizers and overwrite theirs, or not offer it to them at all. Reading before and after the replacement tells these apart from the intended order.

Distinguishing public observation — Register a factory customizer that acts on the in-process factory alone. It reads `supports("local")` and then maps only `custom` to `in-process:test`. After refresh read `supports` for `local` and `custom` on that factory and call `createChannel("custom")` on it.

Independent control — V01.3 — A literal target supplies its own transport independently of any alias.

Independent control — V01.3

- **parent** · finite original JVM · matched. {"return": "in the customizer [supports(local) = false]; after refresh [supports(local) = false, supports(custom) = true]; createChannel(custom) throws java.lang.IllegalStateException: directServerAddress is set (test), which forbids the use of load-balancing policy, without a cause, raised in io.grpc.internal.ManagedChannelImplBuilder.defaultLoadBalancingPolicy; in-process callbacks []"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)
- **fix** · finite original JVM · matched. {"return": "in the customizer [supports(local) = true]; after refresh [supports(local) = false, supports(custom) = true]; createChannel(custom) throws java.lang.IllegalStateException: directServerAddress is set (test), which forbids the use of load-balancing policy, without a cause, raised in io.grpc.internal.ManagedChannelImplBuilder.defaultLoadBalancingPolicy; in-process callbacks []"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)

### Challenge · V01.5

No channel, as in V01.1 → the call is answered by `test`.

Start in-process servers named `test` and `other`, each answering one unary method with its own name. Request `local` from the composite as in V01.1 and make one call on the channel.

The property names the server after the prefix. A callback shows which builder was used. Only a reply shows which address the channel was built for.

Falsifier — The merge’s call fails or is answered by `other`.

Alternative implementation — The merge could select the in-process transport and build the channel for another address, such as the logical name. The callback and an open channel would look the same.

Distinguishing public observation — Start in-process servers named `test` and `other`, each answering one unary method with its own name. Request `local` from the composite as in V01.1 and make one call on the channel. No channel, as in V01.1 → the call is answered by `test`.

Independent control — V01.3 — A literal target supplies its own transport independently of any alias.

Independent control — V01.3

- **parent** · finite original JVM · matched. {"return": "supports(local) = false; createChannel(local) throws java.lang.IllegalStateException: No grpc channel factory found that supports target : local, without a cause, raised in org.springframework.grpc.client.CompositeGrpcChannelFactory.a lambda; in-process callbacks []"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)
- **fix** · finite original JVM · matched. {"return": "supports(local) = true; createChannel(local) returns an open channel, and a call on it is answered by the in-process server test after 1 byte(s); in-process callbacks [local]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)

### Variation · V01.6

`false`, an open channel, `[long-alias-other]` and an answer from `other` → `true`, an open channel, `[long-alias-other]` and an answer from `test`.

With the same two servers, configure `spring.grpc.client.channel.long-alias-other.target=in-process:test`. Request `long-alias-other` directly from the in-process factory and make one call.

The factory drops the first eleven characters of the target. V01.2’s name is shorter than that and fails. What is left of this longer name is the valid name of another server.

Falsifier — The parent refuses the name, or the merge reaches `other`.

Alternative implementation — An open channel and the right callback could be taken as success. On the parent this name gives both, for a channel to the wrong server.

Distinguishing public observation — With the same two servers, configure `spring.grpc.client.channel.long-alias-other.target=in-process:test`. Request `long-alias-other` directly from the in-process factory and make one call. `false`, an open channel, `[long-alias-other]` and an answer from `other` → `true`, an open channel, `[long-alias-other]` and an answer from `test`.

Independent control — V01.3 — A literal target supplies its own transport independently of any alias.

Independent control — V01.3

- **parent** · finite original JVM · matched. {"return": "on InProcessGrpcChannelFactory supports(long-alias-other) = false; createChannel(long-alias-other) returns an open channel, and a call on it is answered by the in-process server other after 1 byte(s); in-process callbacks [long-alias-other]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)
- **fix** · finite original JVM · matched. {"return": "on InProcessGrpcChannelFactory supports(long-alias-other) = true; createChannel(long-alias-other) returns an open channel, and a call on it is answered by the in-process server test after 1 byte(s); in-process callbacks [long-alias-other]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)

### Challenge · V01.7

Both give `true`, an open channel, `[in-process:test]` and an answer from `test`.

With the same two servers, give the literal target settings of its own: `spring.grpc.client.channel[in-process:test].user-agent=caller`. Request `in-process:test` from the composite and make one call.

Such an entry keeps the default target `static://localhost:9090`. A mapping that looked the literal up as a channel name would replace it by that address.

Falsifier — Either revision reaches no server or another one.

Alternative implementation — The merge could apply Boot’s mapping to every target, as the Netty factory does. V01.3 would not notice: the factory accepts any name with the prefix before it asks the mapping, and an open channel for the wrong address looks the same.

Distinguishing public observation — With the same two servers, give the literal target settings of its own: `spring.grpc.client.channel[in-process:test].user-agent=caller`. Request `in-process:test` from the composite and make one call. Both give `true`, an open channel, `[in-process:test]` and an answer from `test`.

Independent control — V01.3 — A literal target supplies its own transport independently of any alias.

Independent control — V01.3

- **parent** · finite original JVM · matched. {"return": "supports(in-process:test) = true; createChannel(in-process:test) returns an open channel, and a call on it is answered by the in-process server test after 1 byte(s); in-process callbacks [in-process:test]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)
- **fix** · finite original JVM · matched. {"return": "supports(in-process:test) = true; createChannel(in-process:test) returns an open channel, and a call on it is answered by the in-process server test after 1 byte(s); in-process callbacks [in-process:test]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)

### Variation · V01.8

Both give `true` on the composite and `false` on the in-process factory, an open channel, no in-process callback and `[remote]` from the Netty builder.

Configure `local` as before and `remote` with the target `static://localhost:9090`. Request `remote` from the composite, with a second recording customizer for the Netty builder.

The merge changes the in-process factory alone. A name whose target is a network address belongs to the other transport.

Falsifier — The merge’s in-process factory accepts `remote`, or Netty does not build the channel.

Alternative implementation — The merge could make the in-process factory accept every configured name.

Distinguishing public observation — Configure `local` as before and `remote` with the target `static://localhost:9090`. Request `remote` from the composite, with a second recording customizer for the Netty builder. Both give `true` on the composite and `false` on the in-process factory, an open channel, no in-process callback and `[remote]` from the Netty builder.

Independent control — V01.3 — A literal target supplies its own transport independently of any alias.

Independent control — V01.3

- **parent** · finite original JVM · matched. {"return": "supports(remote) = true; on InProcessGrpcChannelFactory supports(remote) = false; createChannel(remote) returns an open channel; in-process callbacks []; Netty callbacks [remote]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)
- **fix** · finite original JVM · matched. {"return": "supports(remote) = true; on InProcessGrpcChannelFactory supports(remote) = false; createChannel(remote) returns an open channel; in-process callbacks []; Netty callbacks [remote]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)

### Remaining defect · V01.9

Both answer `true` and then throw `IllegalStateException`: `directServerAddress is set (test), which forbids the use of load-balancing policy`. No callback runs.

Hide the Netty builder from the context, so that the in-process factory is its only `GrpcChannelFactory`. Register the customizer of V01.4 and no channel property. Ask the injected factory for `supports("custom")`, then `createChannel("custom")`.

Boot’s property customizer uses the default settings for a name without an entry. Their target is a network address, so it sets the `round_robin` policy, and gRPC refuses a policy on an in-process builder. The merge’s own test of this customization asks `supports` alone.

Falsifier — Either revision creates the channel.

Alternative implementation — The failure in V01.4 could come from the second transport or the composite. Neither is present here.

Distinguishing public observation — Hide the Netty builder from the context, so that the in-process factory is its only `GrpcChannelFactory`. Register the customizer of V01.4 and no channel property. Ask the injected factory for `supports("custom")`, then `createChannel("custom")`. Both answer `true` and then throw `IllegalStateException`: `directServerAddress is set (test), which forbids the use of load-balancing policy`. No callback runs.

Independent control — V01.3 — A literal target supplies its own transport independently of any alias.

Independent control — V01.3

- **parent** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives InProcessGrpcChannelFactory among {inProcessGrpcChannelFactory=InProcessGrpcChannelFactory}; supports(custom) = true; createChannel(custom) throws java.lang.IllegalStateException: directServerAddress is set (test), which forbids the use of load-balancing policy, without a cause, raised in io.grpc.internal.ManagedChannelImplBuilder.defaultLoadBalancingPolicy; in-process callbacks []"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)
- **fix** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives InProcessGrpcChannelFactory among {inProcessGrpcChannelFactory=InProcessGrpcChannelFactory}; supports(custom) = true; createChannel(custom) throws java.lang.IllegalStateException: directServerAddress is set (test), which forbids the use of load-balancing policy, without a cause, raised in io.grpc.internal.ManagedChannelImplBuilder.defaultLoadBalancingPolicy; in-process callbacks []"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)

### Variation · V01.10

Both answer `true`, create an open channel and report `[custom]`.

V01.9 with `spring.grpc.client.channel.custom.target=in-process:test` added.

With this entry Boot’s property customizer sees an in-process target and sets no policy. The application’s mapping is unchanged.

Falsifier — Either revision still throws.

Alternative implementation — The application’s mapping itself could be what gRPC refuses. One property that Boot reads and the mapping does not tells the two apart.

Distinguishing public observation — V01.9 with `spring.grpc.client.channel.custom.target=in-process:test` added. Both answer `true`, create an open channel and report `[custom]`.

Independent control — V01.3 — A literal target supplies its own transport independently of any alias.

Independent control — V01.3

- **parent** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives InProcessGrpcChannelFactory among {inProcessGrpcChannelFactory=InProcessGrpcChannelFactory}; supports(custom) = true; createChannel(custom) returns an open channel; in-process callbacks [custom]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)
- **fix** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives InProcessGrpcChannelFactory among {inProcessGrpcChannelFactory=InProcessGrpcChannelFactory}; supports(custom) = true; createChannel(custom) returns an open channel; in-process callbacks [custom]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)

### Variation · V01.11

On both the in-process factory supports `custom`, and Netty builds the channel: `[custom]` from the Netty builder and no in-process callback.

Keep both transports and the composite. Register the customizer of V01.4 and no channel property, and request `custom` from the composite, with the recording customizer for the Netty builder.

The composite takes the first factory that supports the name. The Netty factory accepts every name that its own mapping does not turn into an in-process target, and it does not see a mapping set on the other factory.

Falsifier — Either revision builds the channel in-process.

Alternative implementation — An open channel for `custom` from the injected factory could be taken as proof that the application’s mapping was used. The builder that was called says otherwise.

Distinguishing public observation — Keep both transports and the composite. Register the customizer of V01.4 and no channel property, and request `custom` from the composite, with the recording customizer for the Netty builder. On both the in-process factory supports `custom`, and Netty builds the channel: `[custom]` from the Netty builder and no in-process callback.

Independent control — V01.3 — A literal target supplies its own transport independently of any alias.

Independent control — V01.3

- **parent** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives CompositeGrpcChannelFactory among {compositeChannelFactory=CompositeGrpcChannelFactory, inProcessGrpcChannelFactory=InProcessGrpcChannelFactory, nettyGrpcChannelFactory=NettyGrpcChannelFactory}; on InProcessGrpcChannelFactory supports(custom) = true; createChannel(custom) returns an open channel; in-process callbacks []; Netty callbacks [custom]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)
- **fix** · finite original JVM · matched. {"return": "getBean(GrpcChannelFactory) gives CompositeGrpcChannelFactory among {compositeChannelFactory=CompositeGrpcChannelFactory, inProcessGrpcChannelFactory=InProcessGrpcChannelFactory, nettyGrpcChannelFactory=NettyGrpcChannelFactory}; on InProcessGrpcChannelFactory supports(custom) = true; createChannel(custom) returns an open channel; in-process callbacks []; Netty callbacks [custom]"} [Evidence](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/observations.json)

## Preservation and coverage

Registered controls include V01.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 23.7 minutes after submission.

[`20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea` job specification](../../../../../jobs/2026/12/23/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea.json)

[Execution record and original classpath](runs/20261223-074130-boot-v01-v02-grpc-ob-v01-7eaadaea/execution.json)

examples/598-boot-fallback-bean-order/caller/PublicCaller.java (as of 6b3d80f838e6), the fixture the brief names, starts an `ApplicationContextRunner` with configurations in a stated sequence and reads which bean each leaves. What is kept is that reading: an answer first names the bean the context selects and every alternative it holds. The builder callbacks, the channels and the calls are this caller’s. No observation or verdict of it is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15). Starts.java, which writes a failed context start as its chain of causes, is reused byte for byte from verification/projects/spring-projects/spring-boot/52562/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153-ab3e42a3ea45fa3b8291325e181c980ac8aea789/public/caller/Starts.java (registered at 47c473de4d, SHA-256 e8e2f75d597a). No row predicts such a failure. Outcome.java and Probe.java are new and are the same bytes in V01 and V02. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
