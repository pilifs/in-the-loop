# Proof Workflow review

Spring Boot #50273 · Report the user’s settings through a class-based proxy

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Rows U33.1 to U33.4 are the brief’s. Rows U33.5 to U33.7 were added by this run and registered with them, before any measurement. The observations are of `ConfigurationPropertiesReportEndpoint` in the two pinned spring-boot-actuator archives (3.5.15-SNAPSHOT) with Spring Framework 6.2.18 and Jackson 2.21.3 on Temurin 17.0.21+9. The pins are on the 3.5.x line, whose Gradle 8.14.4 does not run on Java 25, so setup built and tested them on Temurin 17.0.21+9 (its J4), and the caller is compiled and run on that JDK too. The proxies are made with `ProxyFactory` and `setProxyTargetClass(true)`, as in the upstream regression. A scoped proxy, which is how a refresh scope wraps such a bean and what the linked issue reports, is not among the rows: its target source holds the bean factory, and what the parent’s serializer makes of that was not predicted. An interface-based proxy, the `inputs` map, sanitizing and the JSON form of the report are outside the rows as well. The settings classes are in the package `sample.settings`. The endpoint reports a property without a setter when its type is in the bean’s own package, so in the unnamed package the parent would show further proxy properties of primitive type. U33.6 counts calls on a target source of the caller’s own; the count of four on the parent is two properties read twice each by this endpoint’s serializer. The class path is the module’s `testRuntimeClasspath` as setup recorded it (its J2 and J5): one resolution by the build itself, which brings the context runner and AssertJ. The sibling jars built from the same two pins differ between the sides in their bytes and not in their entries (setup’s J8); the changed module’s jar alone differs in what it holds. It holds jffi 1.3.9 as two files, the jar and its native classifier, and no library at two versions. It holds Spring GraphQL 1.4.6-SNAPSHOT as repo.spring.io served it on 2026-06-10, the same file on both sides (setup’s J7); the caller names no class of it.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `328c65daeaea`.** The original JVM observation was `{"return": "foo {bar={name=\"123456\"}, exposeProxy=false, name=\"fern\", preFiltered=false, targetSource={target={bar={name=\"123456\"}, name=\"fern\"}}}; AOP keys: targetSource present exposeProxy present preFiltered present"}`.

**Landed revision `c66ea4136776`.** The original JVM observation was `{"return": "foo {bar={name=\"123456\"}, name=\"fern\"}; AOP keys: targetSource absent exposeProxy absent preFiltered absent"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/328c65daeaeaa3e821bf0264433fa078325d9922...c66ea4136776e91022faf8f0e9e1ac3b1b71f474) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/50273) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · U33.1

Expect extra AOP keys before → exactly `name=fern` and a `bar` map containing only `name=123456`. Check for `targetSource`, `exposeProxy` and `preFiltered` explicitly.

Bind `foo.name=fern` through one class-based proxy.

The fixture declares two writable application properties. The proxy implements the management interface independently of that schema.

Falsifier — A management key survives on the merge, or the endpoint replaces a real setting with an error.

Alternative implementation — A management key survives on the merge, or the endpoint replaces a real setting with an error.

Distinguishing public observation — Bind `foo.name=fern` through one class-based proxy. Expect extra AOP keys before → exactly `name=fern` and a `bar` map containing only `name=123456`. Check for `targetSource`, `exposeProxy` and `preFiltered` explicitly.

Independent control — U33.3 — This direct instance supplies the reference schema and values without AOP.

Independent control — U33.3

- **parent** · finite original JVM · matched. {"return": "foo {bar={name=\"123456\"}, exposeProxy=false, name=\"fern\", preFiltered=false, targetSource={target={bar={name=\"123456\"}, name=\"fern\"}}}; AOP keys: targetSource present exposeProxy present preFiltered present"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)
- **fix** · finite original JVM · matched. {"return": "foo {bar={name=\"123456\"}, name=\"fern\"}; AOP keys: targetSource absent exposeProxy absent preFiltered absent"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)

### Variation · U33.2

Expect proxy metadata alongside `elm` → the same two clean fields with `name=elm` and unchanged `bar.name`.

Change only `foo.name` to `elm`.

Only one binding value changed. The nested default comes from the independent `Bar` instance.

Falsifier — The merged response shows `fern`, loses the nested default or includes proxy metadata.

Alternative implementation — The merged response shows `fern`, loses the nested default or includes proxy metadata.

Distinguishing public observation — Change only `foo.name` to `elm`. Expect proxy metadata alongside `elm` → the same two clean fields with `name=elm` and unchanged `bar.name`.

Independent control — U33.3 — This direct instance supplies the reference schema and values without AOP.

Independent control — U33.3

- **parent** · finite original JVM · matched. {"return": "foo {bar={name=\"123456\"}, exposeProxy=false, name=\"elm\", preFiltered=false, targetSource={target={bar={name=\"123456\"}, name=\"elm\"}}}; AOP keys: targetSource present exposeProxy present preFiltered present"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)
- **fix** · finite original JVM · matched. {"return": "foo {bar={name=\"123456\"}, name=\"elm\"}; AOP keys: targetSource absent exposeProxy absent preFiltered absent"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)

### Control · U33.3

Both return just `name=fern` and `bar` with `name=123456`.

Return the plain `Foo` for `foo.name=fern`.

This direct instance supplies the reference schema and values without AOP.

Falsifier — The unproxied report differs in keys or bound values.

Alternative implementation — The unproxied report differs in keys or bound values.

Distinguishing public observation — Return the plain `Foo` for `foo.name=fern`. Both return just `name=fern` and `bar` with `name=123456`.

Independent control — This direct instance supplies the reference schema and values without AOP.

Independent control — U33.3

- **parent** · finite original JVM · matched. {"return": "foo {bar={name=\"123456\"}, name=\"fern\"}; AOP keys: targetSource absent exposeProxy absent preFiltered absent"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)
- **fix** · finite original JVM · matched. {"return": "foo {bar={name=\"123456\"}, name=\"fern\"}; AOP keys: targetSource absent exposeProxy absent preFiltered absent"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)

### Challenge · U33.4

Expect extra AOP properties before → full map equality with the plain control on the merge.

Wrap the original proxy in a second class-based proxy and compare the map with the plain control.

A second delegate layer adds no writable user setting. Equality against the plain result also catches missing nested data.

Falsifier — The single wrapper passes but the double wrapper leaves an extra key, omits a value or produces an error descriptor.

Alternative implementation — The merge could unwrap one proxy layer only. A single wrapper would then pass while the inner proxy’s management properties appear one level down, under the outer proxy’s target.

Distinguishing public observation — Wrap the proxy in a second class-based proxy and read the properties map of `foo`. Start a second context with the plain bean, read its map, and compare the two maps with `equals`.

Independent control — U33.3 — This direct instance supplies the reference schema and values without AOP.

Independent control — U33.3

- **parent** · finite original JVM · matched. {"return": "two proxies: foo {bar={name=\"123456\"}, exposeProxy=false, name=\"fern\", preFiltered=false, targetSource={target={bar={name=\"123456\"}, exposeProxy=false, name=\"fern\", preFiltered=false, targetSource={target={bar={name=\"123456\"}, name=\"fern\"}}}}}; AOP keys: targetSource present exposeProxy present preFiltered present | plain: foo {bar={name=\"123456\"}, name=\"fern\"} | the two maps are equal: false"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)
- **fix** · finite original JVM · matched. {"return": "two proxies: foo {bar={name=\"123456\"}, name=\"fern\"}; AOP keys: targetSource absent exposeProxy absent preFiltered absent | plain: foo {bar={name=\"123456\"}, name=\"fern\"} | the two maps are equal: true"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)

### Challenge · U33.5

Only `targetSource`, `exposeProxy` and `preFiltered`, with no setting → only `error`, with the text `Cannot serialize 'foo'`.

Return a class-based proxy whose target source knows the class `Foo` and throws `IllegalStateException` from `getTarget()`. Set no `foo` property.

The merge serializes the target that the proxy’s target source hands out. When none can be obtained there is no settings object to report, and the endpoint’s existing answer for a bean it cannot serialize is an error entry.

Falsifier — The merge still reports the proxy’s management properties, omits the bean, or the endpoint call fails.

Alternative implementation — The merge could fall back to serializing the proxy when no target is available; its description speaks of falling back to the existing behaviour. The management properties would then return for exactly the beans whose target is missing.

Distinguishing public observation — Return a class-based proxy whose target source knows the class `Foo` and throws `IllegalStateException` from `getTarget()`. Set no `foo` property. Only `targetSource`, `exposeProxy` and `preFiltered`, with no setting → only `error`, with the text `Cannot serialize 'foo'`.

Independent control — U33.3 — This direct instance supplies the reference schema and values without AOP.

Independent control — U33.3

- **parent** · finite original JVM · matched. {"return": "foo {exposeProxy=false, preFiltered=false, targetSource={}}; AOP keys: targetSource present exposeProxy present preFiltered present"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)
- **fix** · finite original JVM · matched. {"return": "foo {error=\"Cannot serialize 'foo'\"}; AOP keys: targetSource absent exposeProxy absent preFiltered absent"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)

### Variation · U33.6

Both reads follow the current target on both revisions. Each read shows the three AOP keys and obtains and releases a target four times → each read shows the two settings alone and obtains and releases a target once.

Return a class-based proxy on a target source of the application’s own that counts `getTarget()` and `releaseTarget()` and whose target can be replaced. Bind `foo.name=fern` and read the report. Replace the target by a `Foo` with `name=elm` and `bar.name=654321` and read again. Count per read.

A proxy with a replaceable target is what a refresh scope uses. The parent reads each setting through the proxy, twice per property, and every such call obtains and releases the target. The merge asks the target source once and hands the target back.

Falsifier — The merged report shows the first target after the swap, or obtains a target without releasing it.

Alternative implementation — The merge could keep the first target it unwrapped, or take a target from the source and never hand it back. A proxy with a fixed target shows neither.

Distinguishing public observation — Return a class-based proxy on a target source of the application’s own that counts `getTarget()` and `releaseTarget()` and whose target can be replaced. Bind `foo.name=fern` and read the report. Replace the target by a `Foo` with `name=elm` and `bar.name=654321` and read again. Count per read. Both reads follow the current target on both revisions. Each read shows the three AOP keys and obtains and releases a target four times → each read shows the two settings alone and obtains and releases a target once.

Independent control — U33.3 — This direct instance supplies the reference schema and values without AOP.

Independent control — U33.3

- **parent** · finite original JVM · matched. {"return": "first read: foo {bar={name=\"123456\"}, exposeProxy=false, name=\"fern\", preFiltered=false, targetSource={}} (obtained 4, released 4) | after the swap: foo {bar={name=\"654321\"}, exposeProxy=false, name=\"elm\", preFiltered=false, targetSource={}} (obtained 4, released 4)"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)
- **fix** · finite original JVM · matched. {"return": "first read: foo {bar={name=\"123456\"}, name=\"fern\"} (obtained 1, released 1) | after the swap: foo {bar={name=\"654321\"}, name=\"elm\"} (obtained 1, released 1)"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)

### Variation · U33.7

`[third, first, second]` → `[first, second, third]`.

Register three settings beans named `first`, `second` and `third` in that order, without a proxy, and read the keys of the report’s bean map in the order the map gives them.

The same commit replaces the hash map the descriptors were collected into by an insertion-ordered one. The three names fall into buckets 14, 15 and 4 of a 16-bucket hash table, so the old order is third, first, second.

Falsifier — The key order is the same on both revisions.

Alternative implementation — The change to how the descriptors are collected could be invisible to a consumer. The JSON report writes the beans in this map’s order, so the order is part of what a consumer receives.

Distinguishing public observation — Register three settings beans named `first`, `second` and `third` in that order, without a proxy, and read the keys of the report’s bean map in the order the map gives them. `[third, first, second]` → `[first, second, third]`.

Independent control — U33.3 — This direct instance supplies the reference schema and values without AOP.

Independent control — U33.3

- **parent** · finite original JVM · matched. {"return": "registered first, second, third; report keys in the report's order: [third, first, second]; first {name=\"first\"}"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)
- **fix** · finite original JVM · matched. {"return": "registered first, second, third; report keys in the report's order: [first, second, third]; first {name=\"first\"}"} [Evidence](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/observations.json)

## Preservation and coverage

Registered controls include U33.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 44.5 minutes after submission.

[`20261222-054808-boot-u31-u35-actuato-u33-eecc924e` job specification](../../../../../jobs/2026/12/22/20261222-054808-boot-u31-u35-actuato-u33-eecc924e.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/fresh-builds.json)

- fix spring-boot-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix spring-boot-actuator-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix spring-boot-autoconfigure-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix spring-boot-test-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- fix spring-boot-test-support-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-actuator-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-autoconfigure-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-test-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-boot-test-support-3.5.15-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261222-054808-boot-u31-u35-actuato-u33-eecc924e/execution.json)

examples/621-boot-jersey-management-json/caller/PublicCaller.java (as of 34da303ab808), the fixture the brief names, reads a management report and picks one entry out of it by name. What is kept is that reader, applied to configuration properties: the map of the bean named `foo` is printed with every nested key and the type of every value. Its HTTP transport, Jersey, Tomcat and beans are not used, and no observation or verdict of it is reused. The settings classes are written for this registration after `Foo` and `Bar` of the upstream test, in a named package of their own. Starts.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52524/4f67ceb843a890b56bf37cdcd0144729c1f553de-ada21161199a13bab8044c4898915f6f08af1ddc/public/caller/Starts.java (registered at 47c473de4db4, SHA-256 e8e2f75d597a): it reports a context that failed to start, which no row predicts. Recorder.java is reused byte for byte from verification/projects/spring-projects/spring-boot/52179/686fa06c0e1d285a87dc13c8669f04b1fb7716f3-a6332d94a1f07bbe302db96c7e03022f95f238c9/public/caller/Recorder.java (registered at 94c1a335194c, SHA-256 b68e670b1c15): it writes a text with every character outside printable ASCII as its code unit, and a value with its class. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
