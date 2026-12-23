# Proof Workflow review

Spring Boot #52925 · Preserve Tomcat connector settings after the generic type cleanup

**Primary intent — the property holds on the parent and on the merge.** Rows V06.1 to V06.4 are the brief’s. Rows V06.5 to V06.9 were added by this run and registered with them, before any measurement. The observations are of `TomcatWebServerFactoryCustomizer` in the two pinned module/spring-boot-tomcat archives (4.0.11-SNAPSHOT) with Tomcat 11.0.27 and Spring Framework 7.0.11 on Temurin 25.0.5+8. The class path is the module’s testRuntimeClasspath as setup recorded it (its J2), 133 entries a side, because `MockEnvironment` is in Spring Test. Only the module’s own archive differs between the sides. In it one class file of 88 members differs, and the two versions are equal byte for byte once the source lines in their LineNumberTables are set to zero (verification/experiments/boot-v05-v06-servlet-tomcat/source-checks.json). **The brief predicts 31 for the tenth value, and these plans predict 1.** By its class file, Tomcat 11.0.27’s `AbstractEndpoint.getMaxKeepAliveRequests()` returns 1 until the endpoint’s socket is bound, whatever was configured, and the brief keeps the connector unstarted. So every row reads the endpoint’s stored number beside the eleven getters, by reflection on a private field of Tomcat. V06.6 binds the socket and reads the getter again. No connector is started in any row. V06.6 opens a listening socket on a free loopback port and closes it, and nothing connects. Pool startup, network behaviour, the HTTP/2 upgrade, the APR library and the five callbacks that set connector properties are outside the rows.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Parent `685e40924f3d`.** The original JVM observation was `{"return": "16 callbacks; getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; connector NEW"}`.

**Landed revision `891261b19b11`.** The original JVM observation was `{"return": "16 callbacks; getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; connector NEW"}`.

[Landed comparison](https://github.com/spring-projects/spring-boot/compare/685e40924f3df4340d4e2e868baa8b39e245e090...891261b19b118605bb91bd5d279c21392ed0beb8) · [Submitted PR](https://github.com/spring-projects/spring-boot/pull/52925) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · V06.1

Both give `[4097,6145,41,5,73,17,29,127,1501,1,8193]` through the getters in the stated order, with 31 stored as the keep-alive limit. The brief predicts 31 for the tenth getter. Tomcat answers 1 there until its socket is bound, on either revision.

Read the complete handler tuple after applying all callbacks once.

The independently chosen settings use distinct values. Header and swallow limits are bytes and the connection timeout uses milliseconds.

Falsifier — Any missing or swapped setter, rounding of the timeout, or a protocol type error on either revision.

Alternative implementation — Any missing or swapped setter, rounding of the timeout, or a protocol type error on either revision.

Distinguishing public observation — Read the complete handler tuple after applying all callbacks once. Both give `[4097,6145,41,5,73,17,29,127,1501,1,8193]` through the getters in the stated order, with 31 stored as the keep-alive limit. The brief predicts 31 for the tenth getter. Tomcat answers 1 there until its socket is bound, on either revision.

Independent control — V06.3 — The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default.

Independent control — V06.3

- **parent** · finite original JVM · matched. {"return": "16 callbacks; getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)
- **fix** · finite original JVM · matched. {"return": "16 callbacks; getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)

### Variation · V06.2

Both show `(maxThreads,minSpareThreads) = (3,3)`. The other nine values stay fixed. As in V06.1, the tenth getter reads 1 on the unbound endpoint and 31 is stored.

Change only the configured thread maximum from 41 to 3 while retaining five requested spare threads.

Tomcat reports the lesser of the requested spare count and the current maximum.

Falsifier — The readback is `(3,5)`, the maximum remains 41 or an unrelated setting changes.

Alternative implementation — The readback is `(3,5)`, the maximum remains 41 or an unrelated setting changes.

Distinguishing public observation — Change only the configured thread maximum from 41 to 3 while retaining five requested spare threads. Both show `(maxThreads,minSpareThreads) = (3,3)`. The other nine values stay fixed. As in V06.1, the tenth getter reads 1 on the unbound endpoint and 31 is stored.

Independent control — V06.3 — The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default.

Independent control — V06.3

- **parent** · finite original JVM · matched. {"return": "16 callbacks; getters [4097, 6145, 3, 3, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)
- **fix** · finite original JVM · matched. {"return": "16 callbacks; getters [4097, 6145, 3, 3, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)

### Control · V06.3

Both preserve 3333 for the response, still set the request limit to 4097 and keep the other nine original results. As in V06.1, the tenth getter reads 1 on the unbound endpoint and 31 is stored.

With the original positive thread settings, seed the handler’s response header limit to 3333 before applying callbacks and set the requested response limit to zero.

The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default.

Falsifier — Zero, a default or the request setting replaces 3333, or the request stops being customized.

Alternative implementation — Zero, a default or the request setting replaces 3333, or the request stops being customized.

Distinguishing public observation — With the original positive thread settings, seed the handler’s response header limit to 3333 before applying callbacks and set the requested response limit to zero. Both preserve 3333 for the response, still set the request limit to 4097 and keep the other nine original results. As in V06.1, the tenth getter reads 1 on the unbound endpoint and 31 is stored.

Independent control — The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default.

Independent control — V06.3

- **parent** · finite original JVM · matched. {"return": "15 callbacks; getters [4097, 3333, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)
- **fix** · finite original JVM · matched. {"return": "15 callbacks; getters [4097, 3333, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)

### Challenge · V06.4

Both return the complete original tuple, including five spare threads. As in V06.1, the tenth getter reads 1 on the unbound endpoint and 31 is stored.

On the same handler as the capped variation, call `setMaxThreads(41)` directly and read all settings again without reapplying Boot.

The underlying endpoint retains the requested minimum even while its getter caps the displayed value. An implementation storing only three would have passed the variation.

Falsifier — The minimum remains three, reverts to an unrelated default or another property changes.

Alternative implementation — A method reference could reach the wrong setter, or the temporary cap could overwrite the requested spare count. An implementation that stored three passes the capped variation and shows three after the maximum is raised.

Distinguishing public observation — On the handler of the capped variation call `setMaxThreads(41)` directly, without applying a Boot callback again, and read all eleven getters and the stored keep-alive limit.

Independent control — V06.3 — The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default.

Independent control — V06.3

- **parent** · finite original JVM · matched. {"return": "capped: getters [4097, 6145, 3, 3, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; after setMaxThreads(41) alone: getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)
- **fix** · finite original JVM · matched. {"return": "capped: getters [4097, 6145, 3, 3, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; after setMaxThreads(41) alone: getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)

### Challenge · V06.5

On both, eleven of the 16 callbacks change exactly one setting each, in the order of `customize`, and the five that set connector properties change none of them.

Read the fresh handler, then apply the callbacks of V06.1 one at a time and record which of the eleven readings, and whether the stored keep-alive limit, changed after each.

Each configured value differs from Tomcat’s own default, so each arrival shows as a change. The order is the order in which `customize` registers the callbacks.

Falsifier — A callback changes another reading than its own, changes two, or a setting arrives at another turn.

Alternative implementation — A callback could write a wrong property that a later one repairs. The tuple after all callbacks hides that, and the trace shows it.

Distinguishing public observation — Read the fresh handler, then apply the callbacks of V06.1 one at a time and record which of the eleven readings, and whether the stored keep-alive limit, changed after each. On both, eleven of the 16 callbacks change exactly one setting each, in the order of `customize`, and the five that set connector properties change none of them.

Independent control — V06.3 — The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default.

Independent control — V06.3

- **parent** · finite original JVM · matched. {"return": "fresh handler: getters [8192, 8192, 200, 10, 2147483647, 100, 200, 8192, 60000, 1, 2097152], stored maxKeepAliveRequests 100 | 1 maxThreads 200 to 41 | 2 minSpareThreads 10 to 5 | 3 maxQueueSize 2147483647 to 73 | 4 maxHttpRequestHeaderSize 8192 to 4097 | 5 maxHttpResponseHeaderSize 8192 to 6145 | 6 maxSwallowSize 2097152 to 8193 | 7 none of them | 8 none of them | 9 none of them | 10 none of them | 11 none of them | 12 connectionTimeout 60000 to 1501 | 13 maxConnections 8192 to 127 | 14 acceptCount 100 to 17 | 15 processorCache 200 to 29 | 16 stored maxKeepAliveRequests 100 to 31"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)
- **fix** · finite original JVM · matched. {"return": "fresh handler: getters [8192, 8192, 200, 10, 2147483647, 100, 200, 8192, 60000, 1, 2097152], stored maxKeepAliveRequests 100 | 1 maxThreads 200 to 41 | 2 minSpareThreads 10 to 5 | 3 maxQueueSize 2147483647 to 73 | 4 maxHttpRequestHeaderSize 8192 to 4097 | 5 maxHttpResponseHeaderSize 8192 to 6145 | 6 maxSwallowSize 2097152 to 8193 | 7 none of them | 8 none of them | 9 none of them | 10 none of them | 11 none of them | 12 connectionTimeout 60000 to 1501 | 13 maxConnections 8192 to 127 | 14 acceptCount 100 to 17 | 15 processorCache 200 to 29 | 16 stored maxKeepAliveRequests 100 to 31"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)

### Variation · V06.6

On both the tenth getter reads 1, then 31 while bound, then 1 again. The other ten do not change, and the connector stays new.

After the callbacks of V06.1 bind the handler’s socket to a free loopback port with `init()`, read the eleven getters, release it with `destroy()` and read them again.

Tomcat’s endpoint turns keep-alive off while its socket is not bound: its getter then answers 1. The stored limit is unaffected.

Falsifier — The getter shows 31 before the socket is bound, another number while it is bound, or another reading changes.

Alternative implementation — The stored field could be one that nothing uses. The public getter answers with the configured 31 as soon as the socket is bound, which is the complete tuple the brief predicts.

Distinguishing public observation — After the callbacks of V06.1 bind the handler’s socket to a free loopback port with `init()`, read the eleven getters, release it with `destroy()` and read them again. On both the tenth getter reads 1, then 31 while bound, then 1 again. The other ten do not change, and the connector stays new.

Independent control — V06.3 — The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default.

Independent control — V06.3

- **parent** · finite original JVM · matched. {"return": "getters before [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193]; bound to a local port true, getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 31, 8193]; after destroy [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193]; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)
- **fix** · finite original JVM · matched. {"return": "getters before [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193]; bound to a local port true, getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 31, 8193]; after destroy [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193]; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)

### Variation · V06.7

On both the seven change from Tomcat’s AJP defaults to `[41,5,73,17,29,127,1501]`, the stored keep-alive limit stays at Tomcat’s default of 100, and no callback throws.

Apply the callbacks of V06.1 to a connector around a fresh `AjpNioProtocol` and read the seven settings that every Tomcat protocol has, and the stored keep-alive limit.

Seven of the eleven references name `AbstractProtocol` and four name `AbstractHttp11Protocol`. A callback checks the handler’s type before it calls the setter.

Falsifier — A `ClassCastException`, one of the seven settings missing, or the HTTP/1.1 keep-alive limit written to an AJP handler.

Alternative implementation — A wildcard in the reference could have changed the type a callback checks against or casts to. A handler of the other family shows which callbacks apply to it.

Distinguishing public observation — Apply the callbacks of V06.1 to a connector around a fresh `AjpNioProtocol` and read the seven settings that every Tomcat protocol has, and the stored keep-alive limit. On both the seven change from Tomcat’s AJP defaults to `[41,5,73,17,29,127,1501]`, the stored keep-alive limit stays at Tomcat’s default of 100, and no callback throws.

Independent control — V06.3 — The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default.

Independent control — V06.3

- **parent** · finite original JVM · matched. {"return": "AjpNioProtocol fresh [200, 10, 2147483647, 100, 200, 8192, -1], stored maxKeepAliveRequests 100; after 16 callbacks [41, 5, 73, 17, 29, 127, 1501], stored maxKeepAliveRequests 100; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)
- **fix** · finite original JVM · matched. {"return": "AjpNioProtocol fresh [200, 10, 2147483647, 100, 200, 8192, -1], stored maxKeepAliveRequests 100; after 16 callbacks [41, 5, 73, 17, 29, 127, 1501], stored maxKeepAliveRequests 100; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)

### Variation · V06.8

On both 9 callbacks are registered, the seven guarded properties keep their seeds, and the other four read, or for the keep-alive limit store, minus one.

Seed all eleven properties of a fresh handler with values of their own. Set the seven settings that Boot guards to zero and the processor cache, connection timeout, keep-alive limit and swallow size to minus one. Apply the callbacks once.

`customize` registers a callback for seven of the settings only when the value is positive. The other four have no guard, and minus one is Tomcat’s way to say unlimited or infinite.

Falsifier — A zero reaches a guarded property, or a minus one is dropped.

Alternative implementation — The guard that V06.3 shows for the response limit could be missing from another setting, and a rule for all eleven could drop a legal minus one.

Distinguishing public observation — Seed all eleven properties of a fresh handler with values of their own. Set the seven settings that Boot guards to zero and the processor cache, connection timeout, keep-alive limit and swallow size to minus one. Apply the callbacks once. On both 9 callbacks are registered, the seven guarded properties keep their seeds, and the other four read, or for the keep-alive limit store, minus one.

Independent control — V06.3 — The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default.

Independent control — V06.3

- **parent** · finite original JVM · matched. {"return": "9 callbacks; getters [3331, 3333, 47, 7, 79, 19, -1, 131, -1, 1, -1], stored maxKeepAliveRequests -1; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)
- **fix** · finite original JVM · matched. {"return": "9 callbacks; getters [3331, 3333, 47, 7, 79, 19, -1, 131, -1, 1, -1], stored maxKeepAliveRequests -1; connector NEW"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)

### Challenge · V06.9

On both, Boot’s readings equal those of the right writes. Each fault changes a reading, and the keep-alive limit left out changes only the stored number.

Take the readings of V06.1 to V06.4 from Boot’s callbacks, and from the caller’s own direct writes: once right, and once with each of four faults.

The faulty writes are the caller’s own code and run no callback of Boot. What each must read follows from Tomcat’s setters.

Falsifier — A fault gives the readings of the right writes, or Boot’s differ from them.

Alternative implementation — The readings could be unable to notice a fault. The eleven getters alone would miss a keep-alive limit that never arrives, because the tenth reads 1 either way.

Distinguishing public observation — Take the readings of V06.1 to V06.4 from Boot’s callbacks, and from the caller’s own direct writes: once right, and once with each of four faults. On both, Boot’s readings equal those of the right writes. Each fault changes a reading, and the keep-alive limit left out changes only the stored number.

Independent control — V06.3 — The upstream zero-limit test supports skipping the response override. A sentinel distinguishes skipping from writing the ordinary default.

Independent control — V06.3

- **parent** · finite original JVM · matched. {"return": "Boot: complete getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; zero response limit 3333; capped [3, 3], then raised [41, 5] | no fault: complete getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; zero response limit 3333; capped [3, 3], then raised [41, 5] | accept count and connections swapped: complete getters [4097, 6145, 41, 5, 73, 127, 29, 17, 1501, 1, 8193], stored maxKeepAliveRequests 31; zero response limit 3333; capped [3, 3], then raised [41, 5] | keep-alive limit left out: complete getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 100; zero response limit 3333; capped [3, 3], then raised [41, 5] | zero limit written: complete getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; zero response limit 0; capped [3, 3], then raised [41, 5] | capped spare count stored: complete getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; zero response limit 3333; capped [3, 3], then raised [41, 3]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)
- **fix** · finite original JVM · matched. {"return": "Boot: complete getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; zero response limit 3333; capped [3, 3], then raised [41, 5] | no fault: complete getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; zero response limit 3333; capped [3, 3], then raised [41, 5] | accept count and connections swapped: complete getters [4097, 6145, 41, 5, 73, 127, 29, 17, 1501, 1, 8193], stored maxKeepAliveRequests 31; zero response limit 3333; capped [3, 3], then raised [41, 5] | keep-alive limit left out: complete getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 100; zero response limit 3333; capped [3, 3], then raised [41, 5] | zero limit written: complete getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; zero response limit 0; capped [3, 3], then raised [41, 5] | capped spare count stored: complete getters [4097, 6145, 41, 5, 73, 17, 29, 127, 1501, 1, 8193], stored maxKeepAliveRequests 31; zero response limit 3333; capped [3, 3], then raised [41, 3]"} [Evidence](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/observations.json)

## Preservation and coverage

Registered controls include V06.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.0 minutes after submission.

[`20261223-074139-boot-v05-v06-servlet-v06-c79eb703` job specification](../../../../../jobs/2026/12/23/20261223-074139-boot-v05-v06-servlet-v06-c79eb703.json)

[Execution record and original classpath](runs/20261223-074139-boot-v05-v06-servlet-v06-c79eb703/execution.json)

examples/606-boot-tomcat-relative-location/caller (as of c679a48e3a), the fixture the brief names, starts a Boot application on embedded Tomcat and reads the `Location` header of a redirect. What is kept is the pinned Tomcat that Boot manages, read through Boot’s own factory. The connector here is the caller’s, and it is read before any traffic. No file, observation or verdict of it is reused, and no earlier record of this repository concerns this class. The Spring Boot build profile (jobs/profiles/spring-projects/spring-boot.json) supplied the conditional buildSrc rule at setup.

[Job states, qualified conclusions and reproduction details](review.json)
