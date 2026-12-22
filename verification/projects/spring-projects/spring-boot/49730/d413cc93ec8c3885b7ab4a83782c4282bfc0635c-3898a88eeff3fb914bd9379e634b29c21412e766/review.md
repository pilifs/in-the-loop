# Proof Workflow review

Spring Boot #49730 · Keep a user-supplied gRPC observation interceptor unique

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U47.1 to U47.4 are the brief’s. Rows U47.5 to U47.6 were added by this run and registered with them, before any measurement. The observations are of `GrpcServerObservationAutoConfiguration` in the two pinned module/spring-boot-grpc-server archives (4.1.0-SNAPSHOT) with Spring Framework 7.0.6, Micrometer 1.17.0-M3, Spring gRPC 1.1.0-M1 and gRPC 1.78.0 on Temurin 25.0.5+8. The class path is the module’s testRuntimeClasspath as setup recorded it (its J2 and J5): the runtime scope does not hold Boot Test’s context runners. The same names stand in the same order on both sides, and the changed module’s own jar is first. No JUnit engine runs in a history, and no mocking library is called. The class path also holds grpc-kotlin-stub and context-propagation, so Boot creates a coroutine interceptor beside the observed one (setup’s J6). Every lookup names the concrete type `ObservationGrpcServerInterceptor`, which that interceptor is not. The convention is a hand-written implementation of the interface where the brief says a mock: no mocking library and no agent runs in the observation JVM, and the counter is in the bean’s supplier either way. Bean names in an answer are sorted. U47.6 sends one call through the default interceptor with a hand-written `ServerCall` and reads the name each observation has when it starts, through an `ObservationHandler` on the registry. No server is started, no message is marshalled and the call is not completed. The landed test, which reads the interceptor’s private `customConvention` field, ran at setup and failed on the parent’s code. A started gRPC server, the order of global interceptors, the client side and the coroutine interceptor are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `d413cc93ec8c`.** The original JVM observation was `{"return": "ObservationGrpcServerInterceptor beans [customMetrics = the supplied instance, grpcServerObservationInterceptor = an instance Boot created]; getBean by type throws org.springframework.beans.factory.NoUniqueBeanDefinitionException for 2 beans [customMetrics, grpcServerObservationInterceptor]"}`.

**Landed revision `3898a88eeff3`.** The original JVM observation was `{"return": "ObservationGrpcServerInterceptor beans [customMetrics = the supplied instance]; getBean by type returns the bean customMetrics, the supplied instance"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/d413cc93ec8c3885b7ab4a83782c4282bfc0635c...3898a88eeff3fb914bd9379e634b29c21412e766) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/49730) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U47.1

Two candidates and a `NoUniqueBeanDefinitionException` on type lookup → only `customMetrics` and a lookup returning the user instance.

Register `customMetrics` alongside enabled server observations.

A caller supplying the precise interceptor type needs a unique injectable bean. The PR explicitly introduces conditional registration.

Falsifier — The merge still creates a second interceptor, replaces the user object or leaves type lookup ambiguous.

Alternative implementation — The merge still creates a second interceptor, replaces the user object or leaves type lookup ambiguous.

Distinguishing public observation — Register `customMetrics` alongside enabled server observations. Two candidates and a `NoUniqueBeanDefinitionException` on type lookup → only `customMetrics` and a lookup returning the user instance.

Independent control — U47.3 — The default bean serves applications without a replacement.

Independent control — U47.3

- **parent** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [customMetrics = the supplied instance, grpcServerObservationInterceptor = an instance Boot created]; getBean by type throws org.springframework.beans.factory.NoUniqueBeanDefinitionException for 2 beans [customMetrics, grpcServerObservationInterceptor]"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)
- **fix** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [customMetrics = the supplied instance]; getBean by type returns the bean customMetrics, the supplied instance"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)

### Variation · U47.2

Two candidates and ambiguity → a single candidate named `manualObservation`, identical to the supplied one.

Change only the caller’s bean name to `manualObservation`.

The replacement contract depends on type. Neither chosen name collides with Boot’s default.

Falsifier — Backoff depends on the original name or lookup returns a different object.

Alternative implementation — Backoff depends on the original name or lookup returns a different object.

Distinguishing public observation — Change only the caller’s bean name to `manualObservation`. Two candidates and ambiguity → a single candidate named `manualObservation`, identical to the supplied one.

Independent control — U47.3 — The default bean serves applications without a replacement.

Independent control — U47.3

- **parent** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [grpcServerObservationInterceptor = an instance Boot created, manualObservation = the supplied instance]; getBean by type throws org.springframework.beans.factory.NoUniqueBeanDefinitionException for 2 beans [grpcServerObservationInterceptor, manualObservation]"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)
- **fix** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [manualObservation = the supplied instance]; getBean by type returns the bean manualObservation, the supplied instance"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)

### Control · U47.3

Both supply exactly one `ObservationGrpcServerInterceptor`, also available under `grpcServerObservationInterceptor`.

Omit the application interceptor and keep the registry.

The default bean serves applications without a replacement.

Falsifier — No default, two defaults or a type lookup inconsistent with the named bean.

Alternative implementation — No default, two defaults or a type lookup inconsistent with the named bean.

Distinguishing public observation — Omit the application interceptor and keep the registry. Both supply exactly one `ObservationGrpcServerInterceptor`, also available under `grpcServerObservationInterceptor`.

Independent control — The default bean serves applications without a replacement.

Independent control — U47.3

- **parent** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [grpcServerObservationInterceptor = an instance Boot created]; getBean by type returns the bean grpcServerObservationInterceptor, an instance Boot created; the same object as getBean(\"grpcServerObservationInterceptor\"): true"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)
- **fix** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [grpcServerObservationInterceptor = an instance Boot created]; getBean by type returns the bean grpcServerObservationInterceptor, an instance Boot created; the same object as getBean(\"grpcServerObservationInterceptor\"): true"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)

### Challenge · U47.4

One default interceptor on both. Convention creations are `0` → `1`.

In the default-only control, add a lazy `GrpcServerObservationConvention` bean whose supplier increments a counter and returns a mock. Resolve only the interceptor and read the counter.

The PR also promises a supplied convention to the default interceptor. A lazy factory reveals resolution without requesting the convention directly.

Falsifier — The merge ignores the convention, creates it repeatedly or suppresses the default because a different bean type is present.

Alternative implementation — The merge could add the condition on a missing bean and leave the convention unread, or could ask for it more than once. A lazy bean is created only when something resolves it, so the counter tells apart never, once and repeatedly without reading a field of the interceptor.

Distinguishing public observation — In the context without a supplied interceptor, register a `GrpcServerObservationConvention` as a lazy bean whose supplier counts its calls, resolve `ObservationGrpcServerInterceptor` by type and read the counter. Nothing asks the context for the convention.

Independent control — U47.3 — The default bean serves applications without a replacement.

Independent control — U47.3

- **parent** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [grpcServerObservationInterceptor = an instance Boot created]; getBean by type returns the bean grpcServerObservationInterceptor, an instance Boot created; the convention's supplier ran 0 time(s)"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)
- **fix** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [grpcServerObservationInterceptor = an instance Boot created]; getBean by type returns the bean grpcServerObservationInterceptor, an instance Boot created; the convention's supplier ran 1 time(s)"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)

### Variation · U47.5

Two candidates and an ambiguous lookup → `customMetrics` alone, returned by the lookup. The convention’s supplier runs `0` times on both.

Register `customMetrics` as in U47.1 together with the lazy counting convention of U47.4, and resolve the interceptor by type.

With a supplied interceptor Boot creates none, so nothing of Boot reads the convention. Boot does not change an interceptor the application supplied.

Falsifier — The merge creates the convention, or keeps two candidates because a convention is present.

Alternative implementation — The merge could apply a supplied convention to whichever interceptor the context holds. A supplied interceptor then would be changed by Boot, and the lazy bean would be created.

Distinguishing public observation — Register `customMetrics` as in U47.1 together with the lazy counting convention of U47.4, and resolve the interceptor by type. Two candidates and an ambiguous lookup → `customMetrics` alone, returned by the lookup. The convention’s supplier runs `0` times on both.

Independent control — U47.3 — The default bean serves applications without a replacement.

Independent control — U47.3

- **parent** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [customMetrics = the supplied instance, grpcServerObservationInterceptor = an instance Boot created]; getBean by type throws org.springframework.beans.factory.NoUniqueBeanDefinitionException for 2 beans [customMetrics, grpcServerObservationInterceptor]; the convention's supplier ran 0 time(s)"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)
- **fix** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [customMetrics = the supplied instance]; getBean by type returns the bean customMetrics, the supplied instance; the convention's supplier ran 0 time(s)"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)

### Challenge · U47.6

One observation starts under the name `grpc.server` → one starts under `caller.convention`, the name the supplied convention gives.

In the default-only context register the convention as an ordinary bean, give the registry a handler that records each started observation’s name, and send one call for `caller.Echo/Say` through the default interceptor’s `interceptCall`.

The interceptor starts one observation for a call and names it from its custom convention when it has one, and from Micrometer’s default otherwise. The default convention’s name is `grpc.server`.

Falsifier — The merge still names the observation `grpc.server`, no observation starts, or more than one starts.

Alternative implementation — Creating the convention bean, which U47.4 shows, does not show that the interceptor uses it. The name of an observation that a call starts is where an application sees the convention.

Distinguishing public observation — In the default-only context register the convention as an ordinary bean, give the registry a handler that records each started observation’s name, and send one call for `caller.Echo/Say` through the default interceptor’s `interceptCall`. One observation starts under the name `grpc.server` → one starts under `caller.convention`, the name the supplied convention gives.

Independent control — U47.3 — The default bean serves applications without a replacement.

Independent control — U47.3

- **parent** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [grpcServerObservationInterceptor = an instance Boot created]; one call to caller.Echo/Say returned a listener: true; observations started under the names [grpc.server]"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)
- **fix** · finite original JVM · matched. {"return": "ObservationGrpcServerInterceptor beans [grpcServerObservationInterceptor = an instance Boot created]; one call to caller.Echo/Say returned a listener: true; observations started under the names [caller.convention]"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/observations.json)

## Preservation and coverage

Registered controls include U47.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 32.0 minutes after submission.

[`20261222-121722-boot-u46-u50-customi-u47-0b4944e3` job specification](../../../../../jobs/2026/12/22/20261222-121722-boot-u46-u50-customi-u47-0b4944e3.json)

[Execution record and original classpath](runs/20261222-121722-boot-u46-u50-customi-u47-0b4944e3/execution.json)

examples/602-boot-late-meter-ownership/caller/PublicCaller.java (as of 6b3d80f838e6), the fixture the brief names, starts a context with `MetricsAutoConfiguration`, registers meter registries of its own and checks by identity which of them the global registry holds. What is kept is that ownership check: the beans of one type are compared by identity with the instance the caller supplied. The type is the observation interceptor here, and it is resolved by type. No observation or verdict of it is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit. Starts.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52562/5d159c7acd57ea5ee9caf4a7be7274c6d5cd8153-ab3e42a3ea45fa3b8291325e181c980ac8aea789/public/caller/Starts.java (registered at 47c473de4d, SHA-256 e8e2f75d597a): it writes a failed context start as its chain of causes, which no row here predicts. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
