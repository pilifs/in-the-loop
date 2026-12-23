# Proof Workflow review

Spring Boot #52898 · Keep reactive Redis timeouts when the nested configuration becomes independent

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows V07.1 to V07.4 are the brief’s. Rows V07.5 to V07.8 were added by this run and registered with them, before any measurement. The observations are of the two pinned module/spring-boot-session-data-redis archives (4.0.11-SNAPSHOT) with Spring Framework 7.0.11, Spring Session 4.0.6 and Spring Data Redis 4.0.9 on Temurin 25.0.5+8. The class path is the module’s testRuntimeClasspath as setup recorded it, because the runtime scope holds neither Boot Test’s context runners nor Spring Test’s mock exchange. The same names stand in the same order on both sides, and the changed module’s own jar is first. No JUnit engine runs in a history. Where the brief says a mock connection factory, the caller uses a hand-written double, a JDK dynamic proxy that records every call by name, so no mocking library or agent runs in the observation JVM. No session is saved, no response is committed and no Redis server takes part. The indexed repository type is outside the rows: ReactiveRedisIndexedSessionRepository subscribes to Redis events when it is created, so a context with it attempts a connection. The servlet branch, a session that expires and a native image are outside the rows too. Setup prepared this case as a build. No upstream test ran in it, and none tells the two sides apart.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `79d3cc265096`.** The original JVM observation was `{"return": "isIndependent false; ReactiveSessionRepository beans [org.springframework.session.data.redis.ReactiveRedisSessionRepository]; a new session's interval is 45 s and 0 ns; calls on the connection factory []"}`.

**Landed revision `906029c2a9b3`.** The original JVM observation was `{"return": "isIndependent true; ReactiveSessionRepository beans [org.springframework.session.data.redis.ReactiveRedisSessionRepository]; a new session's interval is 45 s and 0 ns; calls on the connection factory []"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/79d3cc26509620e47d9f3db445795b4984b6f567...906029c2a9b33ef5052141a91eac5de8177ede9d) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52898) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · V07.1

`false` → `true` for independence. Both contexts start with exactly one `ReactiveRedisSessionRepository` and return 45 seconds.

Read independence, then create the first session with the explicit 45-second limit.

A static nested type requires no outer instance. The explicit Spring Session setting takes precedence over the web server fallback.

Falsifier — The merge still requires an outer instance, or either side fails to start, chooses a different repository or gives 120 seconds.

Alternative implementation — The merge still requires an outer instance, or either side fails to start, chooses a different repository or gives 120 seconds.

Distinguishing public observation — Read independence, then create the first session with the explicit 45-second limit. `false` → `true` for independence. Both contexts start with exactly one `ReactiveRedisSessionRepository` and return 45 seconds.

Independent control — V07.3 — The reactive branch requires a connection factory even when the Redis classes are present.

Independent control — V07.3

- **parent** · finite original JVM · matched. {"return": "isIndependent false; ReactiveSessionRepository beans [org.springframework.session.data.redis.ReactiveRedisSessionRepository]; a new session's interval is 45 s and 0 ns; calls on the connection factory []"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)
- **fix** · finite original JVM · matched. {"return": "isIndependent true; ReactiveSessionRepository beans [org.springframework.session.data.redis.ReactiveRedisSessionRepository]; a new session's interval is 45 s and 0 ns; calls on the connection factory []"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)

### Variation · V07.2

Independence stays `false` → `true`. Both select the same repository type and return exactly 60 seconds.

Change only `spring.session.timeout` from `45s` to `1m`.

One minute is 60 seconds. This distinguishes propagation of the bound property from a fixed 45-second value.

Falsifier — The interval remains 45 seconds or falls back to 120 seconds on either side.

Alternative implementation — The interval remains 45 seconds or falls back to 120 seconds on either side.

Distinguishing public observation — Change only `spring.session.timeout` from `45s` to `1m`. Independence stays `false` → `true`. Both select the same repository type and return exactly 60 seconds.

Independent control — V07.3 — The reactive branch requires a connection factory even when the Redis classes are present.

Independent control — V07.3

- **parent** · finite original JVM · matched. {"return": "isIndependent false; ReactiveSessionRepository beans [org.springframework.session.data.redis.ReactiveRedisSessionRepository]; a new session's interval is 60 s and 0 ns; calls on the connection factory []"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)
- **fix** · finite original JVM · matched. {"return": "isIndependent true; ReactiveSessionRepository beans [org.springframework.session.data.redis.ReactiveRedisSessionRepository]; a new session's interval is 60 s and 0 ns; calls on the connection factory []"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)

### Control · V07.3

Both contexts start with zero `ReactiveSessionRepository` beans.

Omit only the connection factory from the original context.

The reactive branch requires a connection factory even when the Redis classes are present.

Falsifier — A repository is created without a factory or the context tries to instantiate the missing provider.

Alternative implementation — A repository is created without a factory or the context tries to instantiate the missing provider.

Distinguishing public observation — Omit only the connection factory from the original context. Both contexts start with zero `ReactiveSessionRepository` beans.

Independent control — The reactive branch requires a connection factory even when the Redis classes are present.

Independent control — V07.3

- **parent** · finite original JVM · matched. {"return": "the context started; ReactiveSessionRepository beans []; WebSessionManager beans 0"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)
- **fix** · finite original JVM · matched. {"return": "the context started; ReactiveSessionRepository beans []; WebSessionManager beans 0"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)

### Challenge · V07.4

Both report 120 seconds through the repository and then 120 seconds through WebFlux.

Remove only `spring.session.timeout`. After the repository read, get a session from the context’s `WebSessionManager` for an empty mock request and read its idle time.

The explicit fallback is two minutes. A manager that used an unrelated default session store could pass a repository-only check.

Falsifier — Both repositories agree but a web session reports a different interval, or either path fails to supply a session.

Alternative implementation — Both repositories agree but a web session reports a different interval, or either path fails to supply a session.

Distinguishing public observation — Remove only `spring.session.timeout`. After the repository read, get a session from the context’s `WebSessionManager` for an empty mock request and read its idle time. Both report 120 seconds through the repository and then 120 seconds through WebFlux.

Independent control — V07.3 — The reactive branch requires a connection factory even when the Redis classes are present.

Independent control — V07.3

- **parent** · finite original JVM · matched. {"return": "ReactiveSessionRepository beans [org.springframework.session.data.redis.ReactiveRedisSessionRepository]; a new session's interval is 120 s and 0 ns; a new WebFlux session's idle time is 120 s and 0 ns; calls on the connection factory []"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)
- **fix** · finite original JVM · matched. {"return": "ReactiveSessionRepository beans [org.springframework.session.data.redis.ReactiveRedisSessionRepository]; a new session's interval is 120 s and 0 ns; a new WebFlux session's idle time is 120 s and 0 ns; calls on the connection factory []"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)

### Challenge · V07.5

Both give 45 seconds through the context’s manager and 1800 seconds through the exchange’s own.

Keep both settings of V07.1 and read the idle time through the context’s `WebSessionManager`. Then read it from a mock exchange’s own default session manager.

The Spring Session setting wins over the server’s wherever a session is made. An exchange that is given no session manager makes its own, with a store whose sessions last 30 minutes. That reading shows what a manager with an unrelated store would answer.

Falsifier — WebFlux gives 120 or 1800 seconds on either side, or the exchange’s own store also gives 45 seconds and so tells nothing apart.

Alternative implementation — WebFlux gives 120 or 1800 seconds on either side, or the exchange’s own store also gives 45 seconds and so tells nothing apart.

Distinguishing public observation — Keep both settings of V07.1 and read the idle time through the context’s `WebSessionManager`. Then read it from a mock exchange’s own default session manager. Both give 45 seconds through the context’s manager and 1800 seconds through the exchange’s own.

Independent control — V07.3 — The reactive branch requires a connection factory even when the Redis classes are present.

Independent control — V07.3

- **parent** · finite original JVM · matched. {"return": "a new WebFlux session's idle time is 45 s and 0 ns; the exchange's own default store gives 1800 s and 0 ns; calls on the connection factory []"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)
- **fix** · finite original JVM · matched. {"return": "a new WebFlux session's idle time is 45 s and 0 ns; the exchange's own default store gives 1800 s and 0 ns; calls on the connection factory []"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)

### Variation · V07.6

One bean of the nested class on both. Its dependencies are `[SessionDataRedisAutoConfiguration]` → `[]`.

In the context of V07.1, find the bean of the nested class and ask the bean factory’s `getDependenciesForBean` what it was created with.

An inner class takes its outer instance as a constructor argument, which the container injects and records as a dependency of the bean. A static nested class takes none.

Falsifier — The merged bean still depends on the outer configuration, or the parent’s does not.

Alternative implementation — The merged bean still depends on the outer configuration, or the parent’s does not.

Distinguishing public observation — In the context of V07.1, find the bean of the nested class and ask the bean factory’s `getDependenciesForBean` what it was created with. One bean of the nested class on both. Its dependencies are `[SessionDataRedisAutoConfiguration]` → `[]`.

Independent control — V07.3 — The reactive branch requires a connection factory even when the Redis classes are present.

Independent control — V07.3

- **parent** · finite original JVM · matched. {"return": "beans of the nested class 1; created with [org.springframework.boot.session.data.redis.autoconfigure.SessionDataRedisAutoConfiguration]"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)
- **fix** · finite original JVM · matched. {"return": "beans of the nested class 1; created with []"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)

### Variation · V07.7

Parent throws `BeanInstantiationException`, caused by `NoSuchMethodException` → merge returns an instance.

Call `BeanUtils.instantiateClass` on the nested class with no context and no outer instance.

Spring’s `BeanUtils.instantiateClass(Class)` needs a constructor without parameters. An inner class has none, because its constructor takes the outer instance.

Falsifier — The merge reports independence and still cannot be constructed alone, or the parent can.

Alternative implementation — The merge reports independence and still cannot be constructed alone, or the parent can.

Distinguishing public observation — Call `BeanUtils.instantiateClass` on the nested class with no context and no outer instance. Parent throws `BeanInstantiationException`, caused by `NoSuchMethodException` → merge returns an instance.

Independent control — V07.3 — The reactive branch requires a connection factory even when the Redis classes are present.

Independent control — V07.3

- **parent** · finite original JVM · matched. {"return": "org.springframework.beans.BeanInstantiationException caused by java.lang.NoSuchMethodException"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)
- **fix** · finite original JVM · matched. {"return": "created an instance of the nested class: true"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)

### Preservation · V07.8

Both keep the supplied repository as the only one, create no bean of the nested class and return 1800 seconds.

Add one `ReactiveMapSessionRepository` of the application to the context of V07.1.

The changed class carries `@ConditionalOnMissingBean(ReactiveSessionRepository.class)`. A repository of the application keeps its own default of 30 minutes, because no Boot customizer reaches it.

Falsifier — Either side adds the Redis repository beside the supplied one or applies the 45 seconds to it.

Alternative implementation — Either side adds the Redis repository beside the supplied one or applies the 45 seconds to it.

Distinguishing public observation — Add one `ReactiveMapSessionRepository` of the application to the context of V07.1. Both keep the supplied repository as the only one, create no bean of the nested class and return 1800 seconds.

Independent control — V07.3 — The reactive branch requires a connection factory even when the Redis classes are present.

Independent control — V07.3

- **parent** · finite original JVM · matched. {"return": "ReactiveSessionRepository beans [org.springframework.session.ReactiveMapSessionRepository]; it is the supplied one true; beans of the nested class 0; a new session's interval is 1800 s and 0 ns; calls on the connection factory []"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)
- **fix** · finite original JVM · matched. {"return": "ReactiveSessionRepository beans [org.springframework.session.ReactiveMapSessionRepository]; it is the supplied one true; beans of the nested class 0; a new session's interval is 1800 s and 0 ns; calls on the connection factory []"} [Evidence](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/observations.json)

## Preservation and coverage

Registered controls include V07.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 14.2 minutes after submission.

[`20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00` job specification](../../../../../jobs/2026/12/23/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00.json)

[Execution record and original classpath](runs/20261223-074121-boot-v07-v08-redis-a-v07-c2f3db00/execution.json)

examples/640-boot-session-timeout-provider (as of c998f984f008), which the brief names, looks up the SessionTimeout beans of servlet and reactive contexts and says which source wins. What is kept is the question of competing timeout sources in a reactive context. Its caller, its user-supplied provider and its JDBC test are not used: this caller creates a session of the Redis repository and of WebFlux. No observation or verdict of it is reused. Recorder.java and Starts.java come from the case of Spring Boot #50908 and Doubles.java from that of #52592, all three unchanged. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
