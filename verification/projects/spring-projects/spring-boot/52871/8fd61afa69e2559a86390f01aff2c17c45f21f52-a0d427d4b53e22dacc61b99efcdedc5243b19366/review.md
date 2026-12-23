# Proof Workflow review

Spring Boot #52871 · Apply MVC resource customizers in order on both mappings

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `V10.8` · `[CachingResourceResolver, OwnResolver, PathResourceResolver]` → `[CachingResourceResolver, PathResourceResolver]`, with `[C1, C2]` on both. The application’s resolver is dropped and nothing says so. The parent `8fd61afa69e2` returned `started, customize called [C1, C2], /webjars/** has useLastModified=true and [CachingResourceResolver, OwnResolver, PathResourceResolver], /** has useLastModified=true and [CachingResourceResolver, OwnResolver, PathResourceResolver]`. The merge `a0d427d4b53e` returned `started, customize called [C1, C2], /webjars/** has useLastModified=true and [CachingResourceResolver, PathResourceResolver], /** has useLastModified=true and [CachingResourceResolver, PathResourceResolver]`. [Claim](#remaining-defect--v108) · [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json) · candidate [`RC-576af1b270`](../../../../../review-candidates.md#rc-576af1b270)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows V10.1 to V10.4 are the brief’s. Rows V10.5 to V10.10 were added by this run and registered with them, before any measurement. The observations are of the two pinned builds of 4.2.1-SNAPSHOT with Spring Framework 7.1.0 on Temurin 25.0.5+8. Setup built both JARs from the pinned trees. No JAR is rebuilt here. The class path is the module’s testRuntimeClasspath as setup recorded it, because the runtime scope does not hold Boot Test’s runner. It has no webjars-locator-lite. Only the webmvc JAR differs between the sides. The context holds the four auto-configurations and the mock servlet factory of the pinned test. No test engine runs and no mock is created. Where a start is predicted to fail, the prediction fixes the last cause, its message and the empty trace. The types of the causes above it are recorded and not predicted. V10.10 uses MockMvc and opens no socket. Version strategies, compressed resources, a chain that is enabled by webjars-locator-lite and the reactive side are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `8fd61afa69e2`.** The original JVM observation was `{"return": "failed to start, customize called [], causes [UnsatisfiedDependencyException, BeanCreationException, BeanInstantiationException, NoUniqueBeanDefinitionException], the last says: No qualifying bean of type 'org.springframework.boot.webmvc.autoconfigure.ResourceHandlerRegistrationCustomizer' available: expected single matching bean but found 2: customizerB,customizerA"}`.

**Landed revision `a0d427d4b53e`.** The original JVM observation was `{"return": "started, customize called [A1, B1, A2, B2], /webjars/** has useLastModified=false and [PathResourceResolver], /** has useLastModified=false and [PathResourceResolver]"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/8fd61afa69e2559a86390f01aff2c17c45f21f52...a0d427d4b53e22dacc61b99efcdedc5243b19366) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52871) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · V10.1

Startup fails with `NoUniqueBeanDefinitionException` in the cause chain and no calls → startup succeeds with `[A1, B1, A2, B2]` and flags `[false, false]`.

Use both customizers with A ordered before B.

Boot registers WebJars before static resources. Lower order values run first. B’s final setting should be visible on each handler.

Falsifier — Only one customizer runs, B runs first, the two callbacks in one pair receive different registrations, or either final flag is true.

Alternative implementation — Each bean runs twice, but both callbacks attach to one registration or run in reverse order.

Distinguishing public observation — Use both customizers with A ordered before B. Startup fails with `NoUniqueBeanDefinitionException` in the cause chain and no calls → startup succeeds with `[A1, B1, A2, B2]` and flags `[false, false]`.

Independent control — V10.3 — One user bean is unambiguous and plain mappings need only the path resolver.

Independent control — V10.3

- **parent** · finite original JVM · matched. {"return": "failed to start, customize called [], causes [UnsatisfiedDependencyException, BeanCreationException, BeanInstantiationException, NoUniqueBeanDefinitionException], the last says: No qualifying bean of type 'org.springframework.boot.webmvc.autoconfigure.ResourceHandlerRegistrationCustomizer' available: expected single matching bean but found 2: customizerB,customizerA"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)
- **fix** · finite original JVM · matched. {"return": "started, customize called [A1, B1, A2, B2], /webjars/** has useLastModified=false and [PathResourceResolver], /** has useLastModified=false and [PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)

### Variation · V10.2

The same startup failure and empty trace → `[B1, A1, B2, A2]` and `[true, true]`.

Reverse only the priority by changing B’s order from 20 to 5. Keep bean registration order fixed.

The order reversal puts A last. A trace based solely on bean declaration order would be unchanged across the two inputs.

Falsifier — The landed trace fails to reverse for both registrations or either handler retains B’s setting.

Alternative implementation — The calls could follow bean registration, which is the same in both rows.

Distinguishing public observation — Reverse only the priority by changing B’s order from 20 to 5. Keep bean registration order fixed. The same startup failure and empty trace → `[B1, A1, B2, A2]` and `[true, true]`.

Independent control — V10.3 — One user bean is unambiguous and plain mappings need only the path resolver.

Independent control — V10.3

- **parent** · finite original JVM · matched. {"return": "failed to start, customize called [], causes [UnsatisfiedDependencyException, BeanCreationException, BeanInstantiationException, NoUniqueBeanDefinitionException], the last says: No qualifying bean of type 'org.springframework.boot.webmvc.autoconfigure.ResourceHandlerRegistrationCustomizer' available: expected single matching bean but found 2: customizerB,customizerA"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)
- **fix** · finite original JVM · matched. {"return": "started, customize called [B1, A1, B2, A2], /webjars/** has useLastModified=true and [PathResourceResolver], /** has useLastModified=true and [PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)

### Control · V10.3

Both start with `[B1, B2]`, flags `[false, false]` and only `PathResourceResolver` on each mapping.

Keep only B with the chain disabled.

One user bean is unambiguous and plain mappings need only the path resolver.

Falsifier — A callback is skipped or repeated, or a cache resolver appears without an enabled chain.

Alternative implementation — The fixture could call a customizer more than once per mapping, or put a cache in place without the property.

Distinguishing public observation — Keep only B with the chain disabled. Both start with `[B1, B2]`, flags `[false, false]` and only `PathResourceResolver` on each mapping.

Independent control — One user bean is unambiguous and plain mappings need only the path resolver.

Independent control — V10.3

- **parent** · finite original JVM · matched. {"return": "started, customize called [B1, B2], /webjars/** has useLastModified=false and [PathResourceResolver], /** has useLastModified=false and [PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)
- **fix** · finite original JVM · matched. {"return": "started, customize called [B1, B2], /webjars/** has useLastModified=false and [PathResourceResolver], /** has useLastModified=false and [PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)

### Challenge · V10.4

Parent startup fails with the same ambiguity and no B calls → merge produces `[B1, B2]`, flags `[false, false]` and `[CachingResourceResolver, PathResourceResolver]` per mapping.

Enable `spring.web.resources.chain.enabled=true` in the B-only control. Inspect the ordered resolver classes on both handlers.

Boot’s chain contributes caching while B controls the timestamp flag. Dropping either customizer could still let startup succeed.

Falsifier — A merged handler loses B’s flag, skips caching or resolves paths before consulting the cache.

Alternative implementation — The merge could call the user’s customizer and drop Boot’s, or the other way round. Either would start.

Distinguishing public observation — Enable `spring.web.resources.chain.enabled=true` in the B-only control. Inspect the ordered resolver classes on both handlers. Parent startup fails with the same ambiguity and no B calls → merge produces `[B1, B2]`, flags `[false, false]` and `[CachingResourceResolver, PathResourceResolver]` per mapping.

Independent control — V10.3 — One user bean is unambiguous and plain mappings need only the path resolver.

Independent control — V10.3

- **parent** · finite original JVM · matched. {"return": "failed to start, customize called [], causes [UnsatisfiedDependencyException, BeanCreationException, BeanInstantiationException, NoUniqueBeanDefinitionException], the last says: No qualifying bean of type 'org.springframework.boot.webmvc.autoconfigure.ResourceHandlerRegistrationCustomizer' available: expected single matching bean but found 2: customizerB,resourceHandlerRegistrationCustomizer"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)
- **fix** · finite original JVM · matched. {"return": "started, customize called [B1, B2], /webjars/** has useLastModified=false and [CachingResourceResolver, PathResourceResolver], /** has useLastModified=false and [CachingResourceResolver, PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)

### Variation · V10.5

`[A1, A2]` and `[true, true]` → `[A1, B1, A2, B2]` and `[false, false]`.

Register B and A as in V10.1 and mark A as primary.

A primary bean settles a lookup for one bean, so the parent starts and B is never called. An ordered stream of all beans takes no notice of primary.

Falsifier — The parent calls B, or the merge leaves B out or calls it first.

Alternative implementation — The merge could be read as changing only applications that failed to start. An application that had named a primary customizer started before and now gets another setting.

Distinguishing public observation — Register B and A as in V10.1 and mark A as primary. `[A1, A2]` and `[true, true]` → `[A1, B1, A2, B2]` and `[false, false]`.

Independent control — V10.3 — One user bean is unambiguous and plain mappings need only the path resolver.

Independent control — V10.3

- **parent** · finite original JVM · matched. {"return": "started, customize called [A1, A2], /webjars/** has useLastModified=true and [PathResourceResolver], /** has useLastModified=true and [PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)
- **fix** · finite original JVM · matched. {"return": "started, customize called [A1, B1, A2, B2], /webjars/** has useLastModified=false and [PathResourceResolver], /** has useLastModified=false and [PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)

### Variation · V10.6

`[B1, B2]`, `[false, false]` and only `PathResourceResolver` → the same calls and flags with `[CachingResourceResolver, PathResourceResolver]` per mapping.

Mark B as primary and set `spring.web.resources.chain.enabled=true`.

On the parent the primary bean displaces Boot’s own chain customizer, so the property has no effect and nothing says so.

Falsifier — The parent applies the chain, or the merge leaves it out.

Alternative implementation — The chain property could have worked for an application that had resolved the ambiguity with a primary bean.

Distinguishing public observation — Mark B as primary and set `spring.web.resources.chain.enabled=true`. `[B1, B2]`, `[false, false]` and only `PathResourceResolver` → the same calls and flags with `[CachingResourceResolver, PathResourceResolver]` per mapping.

Independent control — V10.3 — One user bean is unambiguous and plain mappings need only the path resolver.

Independent control — V10.3

- **parent** · finite original JVM · matched. {"return": "started, customize called [B1, B2], /webjars/** has useLastModified=false and [PathResourceResolver], /** has useLastModified=false and [PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)
- **fix** · finite original JVM · matched. {"return": "started, customize called [B1, B2], /webjars/** has useLastModified=false and [CachingResourceResolver, PathResourceResolver], /** has useLastModified=false and [CachingResourceResolver, PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)

### Control · V10.7

Both start with `[C1, C2]` and `[CachingResourceResolver, OwnResolver, PathResourceResolver]` per mapping.

With the chain property off, register only C, which calls `resourceChain(true)` on each registration and adds a resolver of its own.

C is the only customizer, so nothing else touches the chain. Spring MVC puts its cache first and the path resolver last.

Falsifier — Either revision loses the resolver, moves it or calls C more than once per mapping.

Alternative implementation — The resolver could be lost in this fixture whatever Boot does, and V10.8 would then say nothing about the merge.

Distinguishing public observation — With the chain property off, register only C, which calls `resourceChain(true)` on each registration and adds a resolver of its own. Both start with `[C1, C2]` and `[CachingResourceResolver, OwnResolver, PathResourceResolver]` per mapping.

Independent control — C is the only customizer, so nothing else touches the chain. Spring MVC puts its cache first and the path resolver last.

Independent control — V10.7

- **parent** · finite original JVM · matched. {"return": "started, customize called [C1, C2], /webjars/** has useLastModified=true and [CachingResourceResolver, OwnResolver, PathResourceResolver], /** has useLastModified=true and [CachingResourceResolver, OwnResolver, PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)
- **fix** · finite original JVM · matched. {"return": "started, customize called [C1, C2], /webjars/** has useLastModified=true and [CachingResourceResolver, OwnResolver, PathResourceResolver], /** has useLastModified=true and [CachingResourceResolver, OwnResolver, PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)

### Remaining defect · V10.8

`[CachingResourceResolver, OwnResolver, PathResourceResolver]` → `[CachingResourceResolver, PathResourceResolver]`, with `[C1, C2]` on both. The application’s resolver is dropped and nothing says so.

Mark C as primary and set `spring.web.resources.chain.enabled=true`.

Each call of `resourceChain` replaces the registration’s chain. Boot’s own customizer calls it too, states no order and so runs after every customizer that states one.

Falsifier — The merge keeps `OwnResolver` on either mapping, or the parent already loses it.

Alternative implementation — Calling every customizer could be read as keeping what each one sets. The calls are the same on both revisions, and the finished chain is what differs.

Distinguishing public observation — Mark C as primary and set `spring.web.resources.chain.enabled=true`. `[CachingResourceResolver, OwnResolver, PathResourceResolver]` → `[CachingResourceResolver, PathResourceResolver]`, with `[C1, C2]` on both. The application’s resolver is dropped and nothing says so.

Independent control — V10.7 — C is the only customizer, so nothing else touches the chain. Spring MVC puts its cache first and the path resolver last.

Independent control — V10.7

- **parent** · finite original JVM · matched. {"return": "started, customize called [C1, C2], /webjars/** has useLastModified=true and [CachingResourceResolver, OwnResolver, PathResourceResolver], /** has useLastModified=true and [CachingResourceResolver, OwnResolver, PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)
- **fix** · finite original JVM · matched. {"return": "started, customize called [C1, C2], /webjars/** has useLastModified=true and [CachingResourceResolver, PathResourceResolver], /** has useLastModified=true and [CachingResourceResolver, PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)

### Challenge · V10.9

Startup fails twice with `NoUniqueBeanDefinitionException` → both start with `[C1, C2]` and `[CachingResourceResolver, PathResourceResolver]` per mapping.

Set `spring.web.resources.chain.enabled=true` and register C without primary, once with order 10 and once with the lowest precedence.

Beans of equal order keep their registration order, and an application’s beans are registered before auto-configured ones. No order puts C after Boot’s customizer.

Falsifier — Either order keeps `OwnResolver` on the merge, or the parent starts.

Alternative implementation — An application could keep its resolver by giving its customizer a later order.

Distinguishing public observation — Set `spring.web.resources.chain.enabled=true` and register C without primary, once with order 10 and once with the lowest precedence. Startup fails twice with `NoUniqueBeanDefinitionException` → both start with `[C1, C2]` and `[CachingResourceResolver, PathResourceResolver]` per mapping.

Independent control — V10.7 — C is the only customizer, so nothing else touches the chain. Spring MVC puts its cache first and the path resolver last.

Independent control — V10.7

- **parent** · finite original JVM · matched. {"return": "order 10: failed to start, customize called [], causes [UnsatisfiedDependencyException, BeanCreationException, BeanInstantiationException, NoUniqueBeanDefinitionException], the last says: No qualifying bean of type 'org.springframework.boot.webmvc.autoconfigure.ResourceHandlerRegistrationCustomizer' available: expected single matching bean but found 2: customizerC,resourceHandlerRegistrationCustomizer; lowest precedence: failed to start, customize called [], causes [UnsatisfiedDependencyException, BeanCreationException, BeanInstantiationException, NoUniqueBeanDefinitionException], the last says: No qualifying bean of type 'org.springframework.boot.webmvc.autoconfigure.ResourceHandlerRegistrationCustomizer' available: expected single matching bean but found 2: customizerC,resourceHandlerRegistrationCustomizer"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)
- **fix** · finite original JVM · matched. {"return": "order 10: started, customize called [C1, C2], /webjars/** has useLastModified=true and [CachingResourceResolver, PathResourceResolver], /** has useLastModified=true and [CachingResourceResolver, PathResourceResolver]; lowest precedence: started, customize called [C1, C2], /webjars/** has useLastModified=true and [CachingResourceResolver, PathResourceResolver], /** has useLastModified=true and [CachingResourceResolver, PathResourceResolver]"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)

### Variation · V10.10

Neither context starts → with B last, no `Last-Modified` and 200 twice. With A last, `Last-Modified` and then 304.

Serve one static file from a folder with a fixed modification time, with the orders of V10.1 and then of V10.2. Ask for it once, and again with `If-Modified-Since` set to that time.

Spring MVC sends the file’s time and answers 304 only when the handler’s flag is true. The last customizer sets the flag.

Falsifier — The responses are the same for both orders, or B last sends the header.

Alternative implementation — The flag on the handler could be a detail that no response shows.

Distinguishing public observation — Serve one static file from a folder with a fixed modification time, with the orders of V10.1 and then of V10.2. Ask for it once, and again with `If-Modified-Since` set to that time. Neither context starts → with B last, no `Last-Modified` and 200 twice. With A last, `Last-Modified` and then 304.

Independent control — V10.3 — One user bean is unambiguous and plain mappings need only the path resolver.

Independent control — V10.3

- **parent** · finite original JVM · matched. {"return": "B last: failed to start, customize called [], causes [UnsatisfiedDependencyException, BeanCreationException, BeanInstantiationException, NoUniqueBeanDefinitionException], the last says: No qualifying bean of type 'org.springframework.boot.webmvc.autoconfigure.ResourceHandlerRegistrationCustomizer' available: expected single matching bean but found 2: customizerB,customizerA; A last: failed to start, customize called [], causes [UnsatisfiedDependencyException, BeanCreationException, BeanInstantiationException, NoUniqueBeanDefinitionException], the last says: No qualifying bean of type 'org.springframework.boot.webmvc.autoconfigure.ResourceHandlerRegistrationCustomizer' available: expected single matching bean but found 2: customizerB,customizerA"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)
- **fix** · finite original JVM · matched. {"return": "B last: started, customize called [A1, B1, A2, B2], GET gives 200 'note' with Last-Modified null, and with If-Modified-Since 200; A last: started, customize called [B1, A1, B2, A2], GET gives 200 'note' with Last-Modified Fri, 02 Jan 2026 03:04:05 GMT, and with If-Modified-Since 304"} [Evidence](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/observations.json)

## Preservation and coverage

Registered controls include V10.3, V10.7.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 19.9 minutes after submission.

[`20261223-074211-boot-v09-v10-liquiba-v10-82b5b884` job specification](../../../../../jobs/2026/12/23/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884.json)

[Execution record and original classpath](runs/20261223-074211-boot-v09-v10-liquiba-v10-82b5b884/execution.json)

examples/598-boot-fallback-bean-order/caller/PublicCaller.java (as of 6b3d80f838e6) registers configurations in a stated sequence and reads which bean the context selects. What is kept is that separation of registration order from effective order. The observation moves to the sequence of callbacks and to both finished handlers. No file, observation or verdict of it is reused.

[Job states, qualified conclusions and reproduction details](review.json)
