# Proof Workflow review

Spring Boot #50908 · Ordering JSON converter callbacks for GraphQL WebSocket handlers

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U46.1 to U46.4 are the brief’s. Rows U46.5 to U46.7 were added by this run and registered with them, before any measurement. The observations are of `GraphQlWebMvcAutoConfiguration` in the two pinned module/spring-boot-graphql archives (4.0.8-SNAPSHOT) with Spring Framework 7.0.8 and Spring GraphQL 2.0.4 on Temurin 25.0.5+8. The class path is the module’s testRuntimeClasspath as setup recorded it (its J2 and J5): the runtime scope does not hold Boot Test’s context runners. The same names stand in the same order on both sides, and the changed module’s own jar is first. No JUnit engine runs in a history, and no mocking library is called. The context holds `GraphQlWebMvcAutoConfiguration` alone, with a stub `ExecutionGraphQlService` and bound `GraphQlProperties`. The MVC and HTTP converter auto-configurations are left out, as the brief asks, so every `customize` call in a trace comes from the WebSocket handler’s converter. A trace counts the distinct builders by identity. U46.5 reads which converter the auto-configuration picks for the handler from the question it asks of each converter on the built list. The handler keeps its converter in a private field, and no message is read or written through it. U46.6 uses the form of the landed test, `@Order` on two bean methods of one configuration class; that test ran at setup and failed on the parent’s code. A WebSocket connection, the reactive and RSocket transports and the converters of the HTTP handler are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `d849df08b6c4`.** The original JVM observation was `{"return": "customize called [late, early] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"}`.

**Landed revision `d2b538be086a`.** The original JVM observation was `{"return": "customize called [early, late] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/d849df08b6c48d98af7c6596e61596b2637ca76f...d2b538be086aa7af6c16a3d157a19ee76ee6499e) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/50908) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U46.1

`[late, early]` → `[early, late]`, exactly once each on one builder, with one WebSocket handler on both.

Register `late` with order 20 then `early` with order −10.

Spring assigns lower order values higher priority. A provider iterated in registration order observes the opposite sequence in this fixture.

Falsifier — The merge produces the original sequence, repeats a callback or never creates the handler.

Alternative implementation — The merge produces the original sequence, repeats a callback or never creates the handler.

Distinguishing public observation — Register `late` with order 20 then `early` with order −10. `[late, early]` → `[early, late]`, exactly once each on one builder, with one WebSocket handler on both.

Independent control — U46.3 — Only the WebSocket configuration in this fixture needs this converter builder.

Independent control — U46.3

- **parent** · finite original JVM · matched. {"return": "customize called [late, early] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)
- **fix** · finite original JVM · matched. {"return": "customize called [early, late] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)

### Variation · U46.2

Both call `[early, late]` on one builder and create the handler.

Reverse only registration to `early` then `late`.

Registration and requested precedence now coincide.

Falsifier — The merge reverses all input indiscriminately or drops one bean.

Alternative implementation — The merge reverses all input indiscriminately or drops one bean.

Distinguishing public observation — Reverse only registration to `early` then `late`. Both call `[early, late]` on one builder and create the handler.

Independent control — U46.3 — Only the WebSocket configuration in this fixture needs this converter builder.

Independent control — U46.3

- **parent** · finite original JVM · matched. {"return": "customize called [early, late] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)
- **fix** · finite original JVM · matched. {"return": "customize called [early, late] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)

### Control · U46.3

Both expose the HTTP handler, no WebSocket handler and an empty callback trace in the isolated context.

Leave out the WebSocket path with the original two beans.

Only the WebSocket configuration in this fixture needs this converter builder.

Falsifier — A callback fires without a WebSocket path or the HTTP handler disappears.

Alternative implementation — A callback fires without a WebSocket path or the HTTP handler disappears.

Distinguishing public observation — Leave out the WebSocket path with the original two beans. Both expose the HTTP handler, no WebSocket handler and an empty callback trace in the isolated context.

Independent control — Only the WebSocket configuration in this fixture needs this converter builder.

Independent control — U46.3

- **parent** · finite original JVM · matched. {"return": "customize called [] on 0 builders; GraphQlWebSocketHandler beans 0; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)
- **fix** · finite original JVM · matched. {"return": "customize called [] on 0 builders; GraphQlWebSocketHandler beans 0; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)

### Challenge · U46.4

Trace `[late, early, middle]` → `[early, middle, late]`. The provider independently gives `[early, middle, late]` on both.

Register a third bean `middle` of order 0 after `late` and `early`. Compare callback order with the context’s `getBeanProvider(ServerHttpMessageConvertersCustomizer.class).orderedStream()` labels.

Three distinct priorities distinguish true ordering from just reversing the sequence.

Falsifier — The merge puts `middle` first or last, or the trace diverges from the provider.

Alternative implementation — The merge could reverse the registration sequence, which also turns `[late, early]` into `[early, late]`. With three distinct priorities registered out of order, a reversal gives `[middle, early, late]` and an ordering gives `[early, middle, late]`. The context’s own ordered stream is read apart from the handler, so the trace is compared with the container and not with this caller’s expectation alone.

Distinguishing public observation — Register `late`, `early` and then `middle`, with orders 20, −10 and 0, start the context, read the trace of `customize` calls with the builder each call was handed, and then read the labels of `getBeanProvider(ServerHttpMessageConvertersCustomizer.class).orderedStream()` on the same context.

Independent control — U46.3 — Only the WebSocket configuration in this fixture needs this converter builder.

Independent control — U46.3

- **parent** · finite original JVM · matched. {"return": "customize called [late, early, middle] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1; the context's orderedStream() gives [early, middle, late]; afterwards customize called [late, early, middle] on 1 builder"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)
- **fix** · finite original JVM · matched. {"return": "customize called [early, middle, late] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1; the context's orderedStream() gives [early, middle, late]; afterwards customize called [early, middle, late] on 1 builder"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)

### Challenge · U46.5

The converter that `early` set is asked, once → the converter that `late` set is asked, once. One WebSocket handler on both.

Register `late` and then `early` as in U46.1. Each customizer also calls `withJsonConverter` on the builder with a converter that carries its label. Read which converter is asked whether it reads a JSON `Map` when the handler is built.

The builder keeps one JSON converter, so the customizer that is called last decides it. The auto-configuration gives the handler the first converter on the built list that reads a `Map` from JSON.

Falsifier — Both revisions pick the same converter, a converter is asked twice, or both converters are asked.

Alternative implementation — The call order could be a detail with no effect on the handler. Two customizers that set the same thing show what the order decides: on the parent the bean registered last wins, and on the merge the bean of lowest priority does.

Distinguishing public observation — Register `late` and then `early` as in U46.1. Each customizer also calls `withJsonConverter` on the builder with a converter that carries its label. Read which converter is asked whether it reads a JSON `Map` when the handler is built. The converter that `early` set is asked, once → the converter that `late` set is asked, once. One WebSocket handler on both.

Independent control — U46.3 — Only the WebSocket configuration in this fixture needs this converter builder.

Independent control — U46.3

- **parent** · finite original JVM · matched. {"return": "customize called [late, early] on 1 builder; converters asked whether they read a JSON Map: [early]; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)
- **fix** · finite original JVM · matched. {"return": "customize called [early, late] on 1 builder; converters asked whether they read a JSON Map: [late]; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)

### Variation · U46.6

`[after, before]` → `[before, after]`, on one builder, with one WebSocket handler on both.

Declare the two customizers as bean methods of one configuration class, as the landed test does: `after` with `@Order(1)` first and `before` with `@Order(-1)` second. Neither class implements `Ordered`.

Spring reads a priority from an `@Order` annotation on a bean method as well as from the `Ordered` interface. The bean methods of a class are registered in the order they are declared.

Falsifier — The merge calls `after` first, or the parent calls `before` first.

Alternative implementation — The merge could honour the `Ordered` interface alone, which the brief’s rows use. An annotation on the bean method is a second way to state an order, and the one the upstream test uses.

Distinguishing public observation — Declare the two customizers as bean methods of one configuration class, as the landed test does: `after` with `@Order(1)` first and `before` with `@Order(-1)` second. Neither class implements `Ordered`. `[after, before]` → `[before, after]`, on one builder, with one WebSocket handler on both.

Independent control — U46.3 — Only the WebSocket configuration in this fixture needs this converter builder.

Independent control — U46.3

- **parent** · finite original JVM · matched. {"return": "customize called [after, before] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)
- **fix** · finite original JVM · matched. {"return": "customize called [before, after] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)

### Variation · U46.7

`[plainB, tieB, tieA, plainA]` → `[tieB, tieA, plainB, plainA]`.

Register `plainB`, `tieB`, `tieA` and `plainA` in this sequence. `tieB` and `tieA` both have order 5, and the two `plain` customizers state no order.

A bean without an order has the lowest priority. A sort of an ordered stream is stable, so beans of equal priority keep the order of their registration.

Falsifier — The merge puts a customizer without an order first, or changes the order of two customizers of equal priority.

Alternative implementation — The merge could order equal priorities by bean name, or place a bean that states no order ahead of the ordered ones. Most customizers an application writes state no order, so this is the common case.

Distinguishing public observation — Register `plainB`, `tieB`, `tieA` and `plainA` in this sequence. `tieB` and `tieA` both have order 5, and the two `plain` customizers state no order. `[plainB, tieB, tieA, plainA]` → `[tieB, tieA, plainB, plainA]`.

Independent control — U46.3 — Only the WebSocket configuration in this fixture needs this converter builder.

Independent control — U46.3

- **parent** · finite original JVM · matched. {"return": "customize called [plainB, tieB, tieA, plainA] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)
- **fix** · finite original JVM · matched. {"return": "customize called [tieB, tieA, plainB, plainA] on 1 builder; GraphQlWebSocketHandler beans 1; GraphQlHttpHandler beans 1"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/observations.json)

## Preservation and coverage

Registered controls include U46.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 32.0 minutes after submission.

[`20261222-121722-boot-u46-u50-customi-u46-7fdd3a92` job specification](../../../../../jobs/2026/12/22/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92.json)

[Execution record and original classpath](runs/20261222-121722-boot-u46-u50-customi-u46-7fdd3a92/execution.json)

examples/598-boot-fallback-bean-order/caller/PublicCaller.java (as of 6b3d80f838e6), the fixture the brief names, starts an `ApplicationContextRunner` with configurations in a stated sequence and reads which bean each sequence leaves. What is kept is that separation: the sequence of registration is the caller’s input, and the effective order is read from the started context. The trace moves to the GraphQL converter builder, and the runner is the servlet one. No observation or verdict of it is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit. Starts.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52562/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153-ab3e42a3ea45fa3b8291325e181c980ac8aea789/public/caller/Starts.java (registered at 47c473de4d, SHA-256 e8e2f75d597a): it writes a failed context start as its chain of causes, which no row here predicts. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
