# Proof Workflow review

Spring Boot #51509 · Rejecting a missing HTTP client customizer at registration

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U48.1 to U48.4 are the brief’s. Rows U48.5 to U48.6 were added by this run and registered with them, before any measurement. The observations are of `ClientHttpRequestFactoryBuilder`, `ClientHttpConnectorBuilder` and their abstract base classes in the two pinned module/spring-boot-http-client archives (4.0.9-SNAPSHOT) with Spring Framework 7.0.9 on Temurin 25.0.5+8. The class path is the module’s testRuntimeClasspath as setup recorded it (its J2 and J5): the runtime scope does not hold Boot Test’s context runners. The same names stand in the same order on both sides, and the changed module’s own jar is first. No JUnit engine runs in a history, and no mocking library is called. The scope adds Spring WebFlux and the Apache, Jetty and Reactor Netty clients, which U48.5 needs to construct the other builders. An answer says where a call was refused as the first stack frame whose class is in `org.springframework.boot`, without a line number. A `NullPointerException` from `List.of` has no message on this JDK (checked with the JDK alone). The reactive Apache builder has no `withCustomizer` of its own at either pin and takes the interface’s default method, which U48.5 shows by its frame. The ten landed tests that failed on the parent’s code at setup are this null check, inherited by each concrete builder’s test class. `withCustomizers(null)`, the settings passed to `build`, a request through a built factory and the auto-configuration are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `fea4844b1a98`.** The original JVM observation was `{"return": "ClientHttpRequestFactoryBuilder.jdk().withCustomizer(null) throws java.lang.NullPointerException(no message), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers; nothing was built before that; the saved builder then builds org.springframework.http.client.JdkClientHttpRequestFactory"}`.

**Landed revision `f0e7cd9c5e99`.** The original JVM observation was `{"return": "ClientHttpRequestFactoryBuilder.jdk().withCustomizer(null) throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers; nothing was built before that; the saved builder then builds org.springframework.http.client.JdkClientHttpRequestFactory"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/fea4844b1a9893e164568957db2063460d3d3f03...f0e7cd9c5e997173bda5d13720e299833933d6dd) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/51509) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U48.1

`NullPointerException` → `IllegalArgumentException` with `'customizer' must not be null`. Both reject during registration and the original builder still builds a `JdkClientHttpRequestFactory`.

Pass null to the single-callback method.

The caller supplied an invalid argument. The PR and builder tests identify the diagnostic, and the method promises a separate builder for a successful registration.

Falsifier — The merge waits until build time, names the collection instead, or leaves the receiver unusable.

Alternative implementation — The merge waits until build time, names the collection instead, or leaves the receiver unusable.

Distinguishing public observation — Pass null to the single-callback method. `NullPointerException` → `IllegalArgumentException` with `'customizer' must not be null`. Both reject during registration and the original builder still builds a `JdkClientHttpRequestFactory`.

Independent control — U48.3 — An existing collection containing one invalid element has a distinct diagnostic from a missing single argument.

Independent control — U48.3

- **parent** · finite original JVM · matched. {"return": "ClientHttpRequestFactoryBuilder.jdk().withCustomizer(null) throws java.lang.NullPointerException(no message), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers; nothing was built before that; the saved builder then builds org.springframework.http.client.JdkClientHttpRequestFactory"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)
- **fix** · finite original JVM · matched. {"return": "ClientHttpRequestFactoryBuilder.jdk().withCustomizer(null) throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers; nothing was built before that; the saved builder then builds org.springframework.http.client.JdkClientHttpRequestFactory"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)

### Variation · U48.2

Both perform no callback during registration, pass the first build result to the consumer once, and leave the count at one after the original builds.

Change only the argument to a recording consumer and build the returned builder, then the original.

The callback customizes a built factory and belongs to the returned builder.

Falsifier — Either version calls it early, calls it twice or supplies a different factory.

Alternative implementation — Either version calls it early, calls it twice or supplies a different factory.

Distinguishing public observation — Change only the argument to a recording consumer and build the returned builder, then the original. Both perform no callback during registration, pass the first build result to the consumer once, and leave the count at one after the original builds.

Independent control — U48.3 — An existing collection containing one invalid element has a distinct diagnostic from a missing single argument.

Independent control — U48.3

- **parent** · finite original JVM · matched. {"return": "withCustomizer(consumer) returns another builder: true; callbacks during registration 0; the returned builder builds org.springframework.http.client.JdkClientHttpRequestFactory and the consumer has been called 1 time(s), with that factory: true; the original builder then builds another factory: true, and the consumer has been called 1 time(s)"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)
- **fix** · finite original JVM · matched. {"return": "withCustomizer(consumer) returns another builder: true; callbacks during registration 0; the returned builder builds org.springframework.http.client.JdkClientHttpRequestFactory and the consumer has been called 1 time(s), with that factory: true; the original builder then builds another factory: true, and the consumer has been called 1 time(s)"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)

### Control · U48.3

Both throw `IllegalArgumentException` with `'customizers' must not contain null elements` at registration.

Use `withCustomizers(Collections.singletonList(null))` on a fresh JDK builder.

An existing collection containing one invalid element has a distinct diagnostic from a missing single argument.

Falsifier — A revision accepts the element or gives the single-argument diagnostic.

Alternative implementation — A revision accepts the element or gives the single-argument diagnostic.

Distinguishing public observation — Use `withCustomizers(Collections.singletonList(null))` on a fresh JDK builder. Both throw `IllegalArgumentException` with `'customizers' must not contain null elements` at registration.

Independent control — An existing collection containing one invalid element has a distinct diagnostic from a missing single argument.

Independent control — U48.3

- **parent** · finite original JVM · matched. {"return": "ClientHttpRequestFactoryBuilder.jdk().withCustomizers(singletonList(null)) throws java.lang.IllegalArgumentException('customizers' must not contain null elements), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers; the saved builder then builds org.springframework.http.client.JdkClientHttpRequestFactory"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)
- **fix** · finite original JVM · matched. {"return": "ClientHttpRequestFactoryBuilder.jdk().withCustomizers(singletonList(null)) throws java.lang.IllegalArgumentException('customizers' must not contain null elements), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers; the saved builder then builds org.springframework.http.client.JdkClientHttpRequestFactory"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)

### Challenge · U48.4

All three give `NullPointerException` → the same singular `IllegalArgumentException` and message. Neither lambda runs.

Repeat the null call on `ClientHttpConnectorBuilder.jdk()` and on lambda implementations of both builder interfaces whose `build(settings)` counts invocations.

Implementations inheriting the default method and concrete reactive builders expose the same single-callback contract through different code paths.

Falsifier — The merge corrects the JDK request factory but one of these paths still fails with a null pointer or starts building.

Alternative implementation — The merge could correct the abstract base class of the request factory builders alone. A builder that takes the interface’s default method, or the reactive base class, would then still fail with a null pointer. The first frame in Boot’s code says which of the four changed methods refused the call.

Distinguishing public observation — Call `withCustomizer(null)` on `ClientHttpConnectorBuilder.jdk()` and on a lambda implementation of each builder interface whose `build(settings)` counts its calls. Record the exception type, message and cause, the first stack frame in Boot’s own code, and each counter.

Independent control — U48.3 — An existing collection containing one invalid element has a distinct diagnostic from a missing single argument.

Independent control — U48.3

- **parent** · finite original JVM · matched. {"return": "ClientHttpConnectorBuilder.jdk().withCustomizer(null) throws java.lang.NullPointerException(no message), no cause, refused in AbstractClientHttpConnectorBuilder.mergedCustomizers | a lambda ClientHttpRequestFactoryBuilder.withCustomizer(null) throws java.lang.NullPointerException(no message), no cause, refused in ClientHttpRequestFactoryBuilder.withCustomizer, and its build(settings) ran 0 time(s) | a lambda ClientHttpConnectorBuilder.withCustomizer(null) throws java.lang.NullPointerException(no message), no cause, refused in ClientHttpConnectorBuilder.withCustomizer, and its build(settings) ran 0 time(s)"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)
- **fix** · finite original JVM · matched. {"return": "ClientHttpConnectorBuilder.jdk().withCustomizer(null) throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in AbstractClientHttpConnectorBuilder.mergedCustomizers | a lambda ClientHttpRequestFactoryBuilder.withCustomizer(null) throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in ClientHttpRequestFactoryBuilder.withCustomizer, and its build(settings) ran 0 time(s) | a lambda ClientHttpConnectorBuilder.withCustomizer(null) throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in ClientHttpConnectorBuilder.withCustomizer, and its build(settings) ran 0 time(s)"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)

### Challenge · U48.5

All seven throw `NullPointerException` → all seven throw `IllegalArgumentException` with `'customizer' must not be null`. The reactive `httpComponents()` builder is refused in the interface’s default method, and the other six in their abstract base class.

Call `withCustomizer(null)` on every other builder the two interfaces offer here: `httpComponents()`, `jetty()`, `reactor()` and `simple()` for request factories, and `httpComponents()`, `jetty()` and `reactor()` for connectors.

Each concrete builder passes the callback to its base class’s `mergedCustomizers`, except the reactive Apache builder, which has no `withCustomizer` of its own. The pull request changes both base classes and both default methods.

Falsifier — One of the seven still throws a null pointer on the merge, accepts null, or reports another parameter.

Alternative implementation — A concrete builder could check or copy the callback itself before it reaches the changed code, and so keep the old failure. The JDK builders of the brief’s rows say nothing about the other six.

Distinguishing public observation — Call `withCustomizer(null)` on every other builder the two interfaces offer here: `httpComponents()`, `jetty()`, `reactor()` and `simple()` for request factories, and `httpComponents()`, `jetty()` and `reactor()` for connectors. All seven throw `NullPointerException` → all seven throw `IllegalArgumentException` with `'customizer' must not be null`. The reactive `httpComponents()` builder is refused in the interface’s default method, and the other six in their abstract base class.

Independent control — U48.3 — An existing collection containing one invalid element has a distinct diagnostic from a missing single argument.

Independent control — U48.3

- **parent** · finite original JVM · matched. {"return": "request factory httpComponents() throws java.lang.NullPointerException(no message), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers | request factory jetty() throws java.lang.NullPointerException(no message), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers | request factory reactor() throws java.lang.NullPointerException(no message), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers | request factory simple() throws java.lang.NullPointerException(no message), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers | connector httpComponents() throws java.lang.NullPointerException(no message), no cause, refused in ClientHttpConnectorBuilder.withCustomizer | connector jetty() throws java.lang.NullPointerException(no message), no cause, refused in AbstractClientHttpConnectorBuilder.mergedCustomizers | connector reactor() throws java.lang.NullPointerException(no message), no cause, refused in AbstractClientHttpConnectorBuilder.mergedCustomizers"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)
- **fix** · finite original JVM · matched. {"return": "request factory httpComponents() throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers | request factory jetty() throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers | request factory reactor() throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers | request factory simple() throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers | connector httpComponents() throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in ClientHttpConnectorBuilder.withCustomizer | connector jetty() throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in AbstractClientHttpConnectorBuilder.mergedCustomizers | connector reactor() throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in AbstractClientHttpConnectorBuilder.mergedCustomizers"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)

### Variation · U48.6

The null call throws `NullPointerException` → `IllegalArgumentException`. On both, the later builder calls `[first, second]` in that order with its built factory, and the earlier builder calls `[first]` alone.

Build `jdk().withCustomizer(first)`, call `withCustomizer(null)` on it, then `withCustomizer(second)` on the same builder, and build both the two-customizer builder and the one that holds `first` alone.

A registration returns a new builder that holds the earlier callbacks followed by the new one, and a refused registration returns nothing and changes nothing.

Falsifier — The refused call loses `first`, a callback runs twice or out of order, or `second` reaches the earlier builder.

Alternative implementation — The null check could have been moved in a way that disturbs how callbacks accumulate, or a refused call could leave the receiver holding part of a registration. U48.1 uses a builder without callbacks, where neither would show.

Distinguishing public observation — Build `jdk().withCustomizer(first)`, call `withCustomizer(null)` on it, then `withCustomizer(second)` on the same builder, and build both the two-customizer builder and the one that holds `first` alone. The null call throws `NullPointerException` → `IllegalArgumentException`. On both, the later builder calls `[first, second]` in that order with its built factory, and the earlier builder calls `[first]` alone.

Independent control — U48.3 — An existing collection containing one invalid element has a distinct diagnostic from a missing single argument.

Independent control — U48.3

- **parent** · finite original JVM · matched. {"return": "on a builder that holds the customizer first, withCustomizer(null) throws java.lang.NullPointerException(no message), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers; withCustomizer(second) on the same builder, then build: callbacks [first, second], each with the built factory: true; the builder that holds first alone then builds another factory: true, with callbacks [first]"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)
- **fix** · finite original JVM · matched. {"return": "on a builder that holds the customizer first, withCustomizer(null) throws java.lang.IllegalArgumentException('customizer' must not be null), no cause, refused in AbstractClientHttpRequestFactoryBuilder.mergedCustomizers; withCustomizer(second) on the same builder, then build: callbacks [first, second], each with the built factory: true; the builder that holds first alone then builds another factory: true, with callbacks [first]"} [Evidence](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/observations.json)

## Preservation and coverage

Registered controls include U48.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 32.0 minutes after submission.

[`20261222-121722-boot-u46-u50-customi-u48-912e8a03` job specification](../../../../../jobs/2026/12/22/20261222-121722-boot-u46-u50-customi-u48-912e8a03.json)

[Execution record and original classpath](runs/20261222-121722-boot-u46-u50-customi-u48-912e8a03/execution.json)

examples/603-boot-webflux-milestone-codecs (as of 34da303ab808), the fixture the brief names, holds the record of a comparison of WebFlux codec configuration and no caller source of its own. What is taken from it is the separation of construction from traffic: a client object is built and inspected, and no request is sent. Registration on one builder and a separate read of the builder it was called on are this caller’s. No file, observation or verdict of it is reused. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
